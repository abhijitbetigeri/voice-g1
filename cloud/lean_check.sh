#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install Lean, fetch Mathlib's prebuilt cache,
# check every proof in lean/ and print what each headline theorem rests on.
#   FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/lean_check.sh lean
# Fails if a proof does not check, if the sources contain sorry / admit / native_decide or
# declare an axiom, or if a headline theorem depends on anything but Lean's three standard
# axioms (propext, Classical.choice, Quot.sound). Mathlib is never compiled here.
# JOB_ENV="PRINT_MANIFEST=1" also prints lake-manifest.json (to save after changing the Mathlib version).
set -euo pipefail
cd lean
start=$(date +%s)

echo "--- 1/5 source scan"
if grep -rnE --include='*.lean' '\b(sorry|admit|native_decide|axiom)\b' .; then
  echo "FAIL: forbidden word in the Lean sources (see the lines above)"
  exit 1
fi
echo "clean: $(find . -name '*.lean' | wc -l | tr -d ' ') files, none contains the word sorry, admit, native_decide or axiom"

echo "--- 2/5 toolchain: $(cat lean-toolchain)"
curl -sSfL https://elan.lean-lang.org/elan-init.sh -o /tmp/elan-init.sh ||
  curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o /tmp/elan-init.sh
sh /tmp/elan-init.sh -y --default-toolchain none > /dev/null
export PATH="$HOME/.elan/bin:$PATH"
lean --version
lake --version

echo "--- 3/5 Mathlib and its prebuilt cache"
lake exe cache get 2>&1 | tr '\r' '\n' | grep -v '^$' | tail -n 12
if ! find .lake/packages/mathlib/.lake/build -name 'Mathlib.olean' 2> /dev/null | grep -q .; then
  echo "FAIL: the Mathlib cache did not arrive; refusing to compile Mathlib from source"
  exit 1
fi
python3 - << 'EOF'
import json
for p in json.load(open("lake-manifest.json"))["packages"]:
    print(f"  {p['name']:<18} {p.get('inputRev') or '':<10} {p['rev']}")
EOF

if [ -n "${PRINT_MANIFEST:-}" ]; then
  echo "--- lake-manifest.json"
  cat lake-manifest.json
fi

echo "--- 4/5 lake build"
lake build 2>&1 | sed '/^info: CarryProofs\/Axioms.lean/d' # those lines are printed again below

echo "--- 5/5 axioms behind each headline theorem"
lake env lean CarryProofs/Axioms.lean 2>&1 | tee /tmp/axioms.txt
flat=$(tr '\n' ' ' < /tmp/axioms.txt)
want=$(grep -c '^#print axioms' CarryProofs/Axioms.lean)
got=$( (printf '%s' "$flat" | grep -oE 'depends on axioms:|does not depend on any axioms' || true) | wc -l | tr -d ' ')
other=$(printf '%s' "$flat" | grep -oE '\[[^]]*\]' | tr -d '[]' | tr ',' '\n' | tr -d ' ' |
  grep -vxE 'propext|Classical\.choice|Quot\.sound' | sort -u || true)
if [ "$got" != "$want" ]; then
  echo "FAIL: expected $want axiom reports, got $got"
  exit 1
fi
if [ -n "$other" ]; then
  echo "FAIL: non-standard axioms: $other"
  exit 1
fi
echo "--- PASS: build ok; $got theorems checked, all rest on propext, Classical.choice, Quot.sound only"
echo "--- $(lean --version | cut -c1-40); Mathlib $(python3 -c 'import json; print([p for p in json.load(open("lake-manifest.json"))["packages"] if p["name"] == "mathlib"][0]["inputRev"])'); $(($(date +%s) - start)) s"
