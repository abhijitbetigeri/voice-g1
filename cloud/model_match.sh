#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): is the Lean model the Python that runs?
#   FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/model_match.sh lean tools tests/test_model_match.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py
#
#   1. constants: lean/CarryProofs/Constants.lean is what tools/gen_lean_constants.py writes
#      from the Python sources (fails on any difference).
#   2. differential test: Lean evaluates the model's runnable twins (lean/CarryProofs/Exec.lean,
#      exact rational arithmetic) on a few thousand inputs; tests/test_model_match.py runs the
#      same inputs through sim/carry_math.py and compares (see its header for the tolerance).
#
# The proof that the twins equal the real-number definitions is checked by cloud/lean_check.sh,
# not here: this job builds only what it runs.
#
#   EXPECT_FAIL="dirA,dirB"   also check deliberately wrong copies, <dir>/sim/carry_math.py, sent
#                             from a scratch directory with SRC. Each must FAIL the differential
#                             test, or the job fails: a test that cannot fail shows nothing.
#                             (Whether each also fails the constants check is printed.)
set -uo pipefail
EXPECT_FAIL="${EXPECT_FAIL:-}"
start=$(date +%s)
fail=0

echo "--- 1/4 constants: the Lean numbers are the Python's"
for f in tools/gen_lean_constants.py tests/test_model_match.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py lean/ModelMatch.lean; do
  if [ ! -f "$f" ]; then
    echo "FAIL: $f was not sent."
    echo "Run: cloud/job.sh cloud/model_match.sh lean tools tests/test_model_match.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py"
    exit 1
  fi
done
python3 tools/gen_lean_constants.py --check || { echo "FAIL: constants"; exit 1; }

echo "--- 2/4 Lean and the twins"
curl -sSfL https://elan.lean-lang.org/elan-init.sh -o /tmp/elan-init.sh ||
  curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o /tmp/elan-init.sh
sh /tmp/elan-init.sh -y --default-toolchain none > /dev/null
export PATH="$HOME/.elan/bin:$PATH"
(
  set -e
  cd lean
  lean --version
  lake exe cache get 2>&1 | tr '\r' '\n' | grep -v '^$' | tail -n 2
  find .lake/packages/mathlib/.lake/build -name 'Mathlib.olean' 2> /dev/null | grep -q . ||
    { echo "the Mathlib cache did not arrive; refusing to compile Mathlib from source"; exit 1; }
  lake build CarryProofs.Exec
) || { echo "FAIL: could not build the twins"; exit 1; }

echo "--- 3/4 the same inputs through Lean (exact) and Python (floats)"
python3 tests/test_model_match.py gen /tmp/cases.txt || exit 1
(cd lean && lake env lean --run ModelMatch.lean /tmp/cases.txt > /tmp/lean_results.txt) || { echo "FAIL: the Lean runner"; exit 1; }
echo "Lean printed $(wc -l < /tmp/lean_results.txt | tr -d ' ') results; three of them:"
sed -n '1p;700p;3000p' /tmp/lean_results.txt | paste - <(sed -n '1p;700p;3000p' /tmp/cases.txt)
python3 tests/test_model_match.py check /tmp/cases.txt /tmp/lean_results.txt sim/carry_math.py || fail=1

echo "--- 4/4 deliberately wrong copies: ${EXPECT_FAIL:-none sent}"
for d in ${EXPECT_FAIL//,/ }; do
  echo "--- wrong copy $d: what was changed"
  diff sim/carry_math.py "$d/sim/carry_math.py" | grep '^[<>]' | head -n 8
  if python3 tools/gen_lean_constants.py --check --carry-math "$d/sim/carry_math.py" > /tmp/const.txt 2>&1; then
    echo "constants check on $d: passes (its constants are unchanged)"
  else
    echo "constants check on $d: FAILS, as it should: $(grep -m1 '^+def' /tmp/const.txt || head -n 1 /tmp/const.txt)"
  fi
  if python3 tests/test_model_match.py check /tmp/cases.txt /tmp/lean_results.txt "$d/sim/carry_math.py" > /tmp/wrong.txt 2>&1; then
    cat /tmp/wrong.txt
    echo "FAIL: the wrong copy $d PASSED the differential test"
    fail=1
  else
    grep -v '^NOTE' /tmp/wrong.txt | head -n 8
    echo "differential test on $d: FAILS, as it should"
  fi
done

if [ "$fail" = 0 ]; then
  echo "--- PASS: constants match; the Python and the Lean model agree on every case${EXPECT_FAIL:+; every wrong copy was caught}"
else
  echo "--- FAIL"
fi
echo "--- $(($(date +%s) - start)) s"
exit $fail
