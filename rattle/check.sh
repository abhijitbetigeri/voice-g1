#!/usr/bin/env bash
# Checks everything in rattle/. Stops at the first thing that is wrong.
#   rattle/check.sh           needs Rattle 0.1.0-preview.3 on PATH (cargo-rattle and antt; Linux x86-64) and Python 3.11+.
#                             With Bend on PATH too, the decision tables are compared with the Bend ones.
# To run it on a cloud machine instead: see cloud/rattle_check.sh.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
command -v antt > /dev/null && command -v cargo-rattle > /dev/null || { echo "Rattle is not on PATH: see README.md, 'Run it'"; exit 2; }
ln -sfn "$(dirname "$(readlink -f "$(command -v antt)")")/lib" lib   # the libraries that geometry/antt-project.json names
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

echo "--- 1/5 no gaps in the sources"
if grep -rnwE 'unproved|axiom|assume|sorry|admit' --include='*.rt' --include='*.antt' gate steps fleet tables geometry | grep -vE ':[0-9]+: *(--|//)|-- .*axiom'; then echo "FAIL: see the lines above"; exit 1; fi
echo "none"

echo "--- 2/5 generated files are what the generators write"
cp -R steps fleet tables geometry "$tmp"
for g in gen_constants gen_casts gen_cosine gen_steps gen_fleet gen_tables; do python3 "gen/$g.py" > /dev/null; done
python3 gen/gen_match.py ../sim/carry_math.py 30 geometry/src/Match.antt > /dev/null
for d in steps fleet tables geometry; do diff -rq -x target "$tmp/$d" "$d" || { echo "FAIL: $d differs from its generator"; exit 1; }; done
echo "unchanged"

echo "--- 3/5 laws"
want=$(grep -c '^law ' ../LAWS.bend); have=0
for c in gate steps fleet; do
  (cd "$c" && cargo-rattle prove) > "$tmp/out" 2>&1 || { tail -40 "$tmp/out"; echo "FAIL: $c"; exit 1; }
  grep -q 'Proved' "$tmp/out" || { tail -40 "$tmp/out"; echo "FAIL: $c"; exit 1; }
  n=$(grep -oE 'ensures [A-Za-z0-9_]+ \{' "$c/src/lib.rt" | grep -vc 'ensures is {'); have=$((have + n)); echo "$c: $n laws proved"
done
[ "$have" = "$want" ] || { echo "FAIL: LAWS.bend has $want laws, the crates $have"; exit 1; }
diff <(grep -oE '^law [A-Za-z0-9_]+' ../LAWS.bend | cut -d' ' -f2 | sort) <(cat {gate,steps,fleet}/src/lib.rt | grep -oE 'ensures [A-Za-z0-9_]+ \{' | cut -d' ' -f2 | grep -vx is | sort) || { echo "FAIL: names differ"; exit 1; }
echo "all $have, under the names of LAWS.bend"

echo "--- 4/5 geometry"
(cd geometry && antt check --no-cache src) > "$tmp/out" 2>&1 || { grep -v warning "$tmp/out" | tail -40; echo "FAIL: geometry"; exit 1; }
grep -E '^antt-project.json: (1 library|axiom)' "$tmp/out" | sed 's/^antt-project.json: //'
[ "$(grep -c '^antt-project.json: axiom' "$tmp/out")" = 1 ] || { echo "FAIL: expected one axiom, excluded middle"; exit 1; }

echo "--- 5/5 decision tables"
(cd tables && cargo-rattle run) > "$tmp/rattle.txt" 2> "$tmp/out" || { tail -40 "$tmp/out"; echo "FAIL: tables"; exit 1; }
if command -v bend > /dev/null; then
  (cd ..; bend gate/gate.bend; bend carry/steps.bend; bend carry/steps.bend raw; bend gate/fleet.bend) > "$tmp/bend.txt"
  cmp "$tmp/bend.txt" "$tmp/rattle.txt" || { diff "$tmp/bend.txt" "$tmp/rattle.txt" | head -20; echo "FAIL: the tables differ"; exit 1; }
  echo "$(wc -l < "$tmp/rattle.txt" | tr -d ' ') lines, identical to Bend's"
else echo "$(wc -l < "$tmp/rattle.txt" | tr -d ' ') lines; NOT compared with Bend's: no bend on PATH"; fi
echo "--- PASS"
