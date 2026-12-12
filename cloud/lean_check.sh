#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): check that the Lean constants are the Python's,
# install Lean, fetch Mathlib's prebuilt cache, check every proof in lean/ and print what
# each headline theorem rests on.
#   FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/lean_check.sh lean tools sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py
# Fails if lean/CarryProofs/Constants.lean is not what tools/gen_lean_constants.py writes from
# the Python sources, if a proof does not check, if the sources contain sorry / admit /
# native_decide or declare an axiom, or if a headline theorem depends on anything but Lean's
# three standard axioms (propext, Classical.choice, Quot.sound). Mathlib is never compiled here.
# JOB_ENV="PRINT_MANIFEST=1" also prints lake-manifest.json (to save after changing the Mathlib version).
# JOB_ENV="KEEP_GOING=1" on a failed build, lists the errors of every file, not only the first.
# JOB_ENV="REGEN_CONSTANTS=1" rewrites Constants.lean from the Python first and prints it, to
#   copy back into the repo after changing a constant (no Python needs to run on the laptop).
set -euo pipefail
start=$(date +%s)

echo "--- 1/6 constants: the Lean numbers are the Python's"
for f in tools/gen_lean_constants.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py; do
  if [ ! -f "$f" ]; then
    echo "FAIL: $f was not sent, so the Lean constants cannot be checked against the Python."
    echo "Run: cloud/job.sh cloud/lean_check.sh lean tools sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py"
    exit 1
  fi
done
if [ -n "${REGEN_CONSTANTS:-}" ]; then
  python3 tools/gen_lean_constants.py
  echo "--- BEGIN lean/CarryProofs/Constants.lean"
  cat lean/CarryProofs/Constants.lean
  echo "--- END lean/CarryProofs/Constants.lean"
fi
python3 tools/gen_lean_constants.py --check

cd lean
echo "--- 2/6 source scan"
if grep -rnE --include='*.lean' '\b(sorry|admit|native_decide|axiom)\b' .; then
  echo "FAIL: forbidden word in the Lean sources (see the lines above)"
  exit 1
fi
echo "clean: $(find . -name '*.lean' | wc -l | tr -d ' ') files, none contains the word sorry, admit, native_decide or axiom"

echo "--- 3/6 toolchain: $(cat lean-toolchain)"
curl -sSfL https://elan.lean-lang.org/elan-init.sh -o /tmp/elan-init.sh ||
  curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o /tmp/elan-init.sh
sh /tmp/elan-init.sh -y --default-toolchain none > /dev/null
export PATH="$HOME/.elan/bin:$PATH"
lean --version
lake --version

echo "--- 4/6 Mathlib and its prebuilt cache"
lake exe cache get 2>&1 | tr '\r' '\n' | grep -v '^$' | tail -n 4
if ! find .lake/packages/mathlib/.lake/build -name 'Mathlib.olean' 2> /dev/null | grep -q .; then
  echo "FAIL: the Mathlib cache did not arrive; refusing to compile Mathlib from source"
  exit 1
fi
python3 - << 'PYEOF'
import json
for p in json.load(open("lake-manifest.json"))["packages"]:
    print(f"  {p['name']:<18} {p.get('inputRev') or '':<10} {p['rev']}")
PYEOF

if [ -n "${PRINT_MANIFEST:-}" ]; then
  echo "--- lake-manifest.json"
  cat lake-manifest.json
fi

echo "--- 5/6 lake build (every proof), then the runner of the differential test"
if ! lake build 2>&1 | sed '/^info: CarryProofs\/Axioms.lean/d'; then # (those lines are printed again below)
  if [ -n "${KEEP_GOING:-}" ]; then
    # Lake stops at the first file that fails. To list the errors of every file in one run,
    # elaborate each by hand in import order; a file with errors still leaves its other
    # declarations for the files after it.
    echo "--- build failed; KEEP_GOING: every file by hand"
    mkdir -p .lake/build/lib/lean/CarryProofs
    for m in Constants Derived Basic LoadSharing Integrator LiftGate Roll Envelope Exec ExecCorrect Axioms; do
      echo "--- file CarryProofs/$m.lean"
      lake env lean -o ".lake/build/lib/lean/CarryProofs/$m.olean" "CarryProofs/$m.lean" 2>&1 | head -n 150 || true
    done
    echo "--- file ModelMatch.lean"
    lake env lean ModelMatch.lean 2>&1 | head -n 60 || true
  fi
  echo "FAIL: lake build"
  exit 1
fi
lake env lean ModelMatch.lean
echo "ModelMatch.lean elaborates"

echo "--- 6/6 axioms behind each headline theorem"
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
echo "--- PASS: constants match the Python; build ok; $got theorems checked, all rest on propext, Classical.choice, Quot.sound only"
echo "--- $(lean --version | cut -c1-40); Mathlib $(python3 -c 'import json; print([p for p in json.load(open("lake-manifest.json"))["packages"] if p["name"] == "mathlib"][0]["inputRev"])'); $(($(date +%s) - start)) s"
