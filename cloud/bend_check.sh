#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install Bend, check every law, print and
# check the tables the host loads (the command gate's and the carry's steps).
#   cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend
#
#   JOB_ENV="SHOW=1"       also print the carry's step table in full
#   JOB_ENV="DIRS=a,b,c"   check several copies of those paths, sent side by side, one after
#                          the other. This is how a law is broken on purpose without touching
#                          the repo: put a deliberately wrong copy in each of a/ b/ c/ under a
#                          scratch directory and run
#                            SRC=<scratch> JOB_ENV="DIRS=a,b,c" cloud/job.sh cloud/bend_check.sh a b c
#                          Each copy gets a RESULT line with the first law that failed.
#
# The job's exit status is 0 only if every copy prints ALL PROOFS CHECK and its tables are whole.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version
plain() { sed 's/\x1b\[[0-9;]*m//g'; }
STEP_ROW='^[a-z_]+( [a-z_]+=[01])+ -> (clear|finish|abort [a-z_]+|go [a-z_]+ (same|engage|release))$'

check() {
  local rc=0 out
  out=$(bend PROOF.bend 2>&1 | plain); [ "${PIPESTATUS[0]}" = 0 ] || rc=1
  printf '%s\n' "$out" | head -n "${LINES_SHOWN:-60}"
  printf '%s\n' "$out" | grep -q 'ALL PROOFS CHECK' || rc=1
  echo "--- laws: $(grep -c '^law ' LAWS.bend); proofs: $(grep -c '^def Laws\.' PROOF.bend)"
  echo "--- gate table: $(bend gate/gate.bend | wc -l) rows"
  if [ -f carry/steps.bend ]; then
    if bend carry/steps.bend > /tmp/steps.txt 2> /tmp/steps.err; then
      local rows good keys
      rows=$(wc -l < /tmp/steps.txt)
      good=$(grep -c -E "$STEP_ROW" /tmp/steps.txt)
      keys=$(sed 's/ -> .*//' /tmp/steps.txt | sort -u | wc -l)
      echo "--- carry step table: $rows rows, $good well formed, $keys distinct questions (want 102 102 102)"
      [ "$rows" = 102 ] && [ "$good" = 102 ] && [ "$keys" = 102 ] || rc=1
      [ "${SHOW:-0}" = 1 ] && cat /tmp/steps.txt
    else
      echo "--- carry step table: bend carry/steps.bend failed"; plain < /tmp/steps.err | head -40; rc=1
    fi
  fi
  return $rc
}

if [ -z "${DIRS:-}" ]; then
  check; exit $?
fi
fail=0
for d in ${DIRS//,/ }; do
  echo
  echo "=================== $d"
  [ -f "$d/CHANGE.txt" ] && cat "$d/CHANGE.txt"
  if (cd "$d" && LINES_SHOWN=25 check) > /tmp/out.txt 2>&1; then
    cat /tmp/out.txt; echo "RESULT $d: ALL PROOFS CHECK"
  else
    cat /tmp/out.txt; fail=1
    echo "RESULT $d: SOME PROOFS FAIL; first failure: $(grep -m1 '^Location:' /tmp/out.txt | sed 's/^Location: *//' || echo '(see above)')"
  fi
done
exit $fail
