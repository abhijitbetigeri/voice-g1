#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install Bend, check every law, print and
# check the tables the host loads (the command gate's, the carry's steps and the two
# robots' mode machine).
#   cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend tools tests/__init__.py tests/test_raw.py \
#     sim/__init__.py sim/steps.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py sim/fleet.py sim/gate.py sim/monitor.py \
#     lean/CarryProofs/Constants.lean
# (with only `gate carry LAWS.bend PROOF.bend` it checks the laws and the tables, and skips the
# threshold comparison and tests.test_raw, which need the other files)
#
#   JOB_ENV="SHOW=1"       also print the carry's step table and the mode table in full
#   JOB_ENV="DIRS=a,b,c"   check several copies of those paths, sent side by side, one after
#                          the other. This is how a law is broken on purpose without touching
#                          the repo: put a deliberately wrong copy in each of a/ b/ c/ under a
#                          scratch directory and run
#                            SRC=<scratch> JOB_ENV="DIRS=a,b,c" cloud/job.sh cloud/bend_check.sh a b c
#                          Each copy gets a RESULT line with the first law that failed.
#   JOB_ENV="BREAKS=f.json"  break many laws on purpose in one job, from one copy of the
#                          files. f.json (sent like any other path) is a list of
#                            {"name": .., "file": .., "old": .., "new": .., "expect": [..]}
#                          For each entry a copy of the sent files is made, the ONE place
#                          `old` occurs in `file` is replaced by `new`, and the copy is
#                          checked. Its RESULT line names the first proof that failed and
#                          says whether it is one of `expect` (the law's own proof, or a
#                          lemma of it). The job's exit status is then 0 only if every
#                          broken copy failed, and failed where expected.
#                            SRC=<scratch> JOB_ENV="BREAKS=breaks.json" cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend breaks.json
#
# The job's exit status is 0 only if every copy prints ALL PROOFS CHECK and its tables are whole.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version
plain() { sed 's/\x1b\[[0-9;]*m//g'; }
STEP_ROW='^[a-z_]+( [a-z_]+=[01])+ -> (clear|finish|abort [a-z_]+|go [a-z_]+ (same|engage|release))$'
# The mode machine's table (gate/fleet.bend): what each robot is doing, what happened, what each is doing then.
DOING='(idle|walking|walking\+following|coming|coming\+together|falling|down|getting_up|getting_up\+then_walk|carrying)'
HAPPENING='((alpha|bravo) (walk|stop|fall|get_up|get_up\+then_walk|call|call\+together|landed|steadied|stood|walk_ended|arrived|gave_up|toppled|follow_check)|carry|carry_over)'
FLEET_ROW="^$DOING $DOING \\| $HAPPENING -> $DOING $DOING\$"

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
  # ---- raw begin
  # The raw layer, for a carry/steps.bend that has one: the raw table (3463 rows, whole, and
  # `all` printing both tables), and, when the files are sent with the Bend ones,
  #   tools/check_thresholds.py   Bend, Python and Lean state the same thresholds
  #   tests/test_raw.py           the table lookup and the rounding against the Bend functions
  # Send everything with:
  #   cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend tools tests/__init__.py tests/test_raw.py \
  #     sim/__init__.py sim/steps.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py lean/CarryProofs/Constants.lean
  # Sent without them, the two are reported as NOT RUN and do not fail the job.
  if [ -f carry/steps.bend ] && grep -q '^def raw_table' carry/steps.bend; then
    local RAW_ROW='^raw [a-z_]+( [a-z_]+=[0-9]+)+ -> (clear|finish|yes|no|abort [a-z_]+|outside [a-z_]+|go [a-z_]+ (same|engage|release))$'
    if bend carry/steps.bend raw > /tmp/raw.txt 2> /tmp/raw.err; then
      local rrows rgood rkeys
      rrows=$(wc -l < /tmp/raw.txt)
      rgood=$(grep -c -E "$RAW_ROW" /tmp/raw.txt)
      rkeys=$(sed 's/ -> .*//' /tmp/raw.txt | sort -u | wc -l)
      echo "--- carry raw table: $rrows rows, $rgood well formed, $rkeys distinct cells (want 3463 3463 3463)"
      [ "$rrows" = 3463 ] && [ "$rgood" = 3463 ] && [ "$rkeys" = 3463 ] || rc=1
      [ "${SHOW:-0}" = 1 ] && cat /tmp/raw.txt
      if bend carry/steps.bend all 2> /dev/null | cmp -s - <(cat /tmp/steps.txt /tmp/raw.txt); then
        echo "--- bend carry/steps.bend all: the two tables, one after the other"
      else
        echo "--- bend carry/steps.bend all: NOT the two tables one after the other"; rc=1
      fi
    else
      echo "--- carry raw table: bend carry/steps.bend raw failed"; plain < /tmp/raw.err | head -40; rc=1
    fi
    if [ -f tools/check_thresholds.py ]; then
      if python3 tools/check_thresholds.py > /tmp/thresholds.txt 2>&1; then tail -n 1 /tmp/thresholds.txt; [ "${SHOW:-0}" = 1 ] && cat /tmp/thresholds.txt
      else cat /tmp/thresholds.txt; echo "--- thresholds: FAIL"; rc=1; fi
    else
      echo "--- thresholds: NOT RUN (tools was not sent; see the top of cloud/bend_check.sh)"
    fi
    if [ -f tests/test_raw.py ] && [ -f sim/steps.py ] && [ -f sim/carry_math.py ]; then
      if python3 -m tests.test_raw > /tmp/test_raw.txt 2>&1; then
        echo "--- tests.test_raw: $(grep -c '^PASS ' /tmp/test_raw.txt) checks passed"; grep -E 'probes|rounding is safe|differ' /tmp/test_raw.txt | grep -v '^     [a-z_]*: ' | cut -c1-230
      else
        tail -n 40 /tmp/test_raw.txt; echo "--- tests.test_raw: FAIL"; rc=1
      fi
    else
      echo "--- tests.test_raw: NOT RUN (tests/test_raw.py, sim/steps.py and sim/carry_math.py were not sent)"
    fi
  fi
  # ---- raw end
  if [ -f gate/fleet.bend ]; then
    if bend gate/fleet.bend > /tmp/fleet.txt 2> /tmp/fleet.err; then
      local lines starts frows fkeys
      lines=$(wc -l < /tmp/fleet.txt)
      starts=$(grep -c -x 'start idle idle' /tmp/fleet.txt)
      frows=$(grep -c -E "$FLEET_ROW" /tmp/fleet.txt)
      fkeys=$(grep -E "$FLEET_ROW" /tmp/fleet.txt | sed 's/ -> .*//' | sort -u | wc -l)
      echo "--- fleet mode table: $lines lines, $starts start line, $frows well-formed rows, $fkeys distinct (state, happening) pairs (want 3201 1 3200 3200)"
      [ "$lines" = 3201 ] && [ "$starts" = 1 ] && [ "$frows" = 3200 ] && [ "$fkeys" = 3200 ] || rc=1
      if [ "${SHOW:-0}" = 1 ]; then cat /tmp/fleet.txt; elif [ -z "${QUIET_TABLES:-}" ]; then
        echo "    (the first state's rows; SHOW=1 prints all of it)"; head -n 33 /tmp/fleet.txt | sed 's/^/    /'
      fi
    else
      echo "--- fleet mode table: bend gate/fleet.bend failed"; plain < /tmp/fleet.err | head -40; rc=1
    fi
  fi
  return $rc
}

if [ -n "${BREAKS:-}" ]; then
  HERE=$PWD
  python3 - "$BREAKS" <<'PY' || { echo "could not prepare the broken copies"; exit 2; }
import json, pathlib, shutil, sys
here = pathlib.Path('.').resolve()
out = pathlib.Path('/tmp/breaks')
shutil.rmtree(out, ignore_errors=True)
out.mkdir()
names = []
for b in json.load(open(sys.argv[1])):
    d = out / b['name']
    shutil.copytree(here, d, ignore=shutil.ignore_patterns('t_*.bend', '__pycache__'))
    f = d / b['file']
    text = f.read_text()
    if text.count(b['old']) != 1:
        sys.exit(f"{b['name']}: `old` occurs {text.count(b['old'])} times in {b['file']}, not once")
    f.write_text(text.replace(b['old'], b['new']))
    (d / 'CHANGE.txt').write_text(f"CHANGE in {b['file']}: {b['old']!r} -> {b['new']!r}\n" + (b.get('why', '') + '\n' if b.get('why') else ''))
    (d / 'EXPECT.txt').write_text(' '.join(b.get('expect', [])) + '\n')
    names.append(b['name'])
(out / 'names.txt').write_text('\n'.join(names) + '\n')
PY
  bad=0; n=0
  while read -r name; do
    n=$((n + 1))
    echo
    echo "=================== $name"
    cat "/tmp/breaks/$name/CHANGE.txt"
    expect=$(cat "/tmp/breaks/$name/EXPECT.txt")
    if (cd "/tmp/breaks/$name" && LINES_SHOWN=14 QUIET_TABLES=1 check) > /tmp/out.txt 2>&1; then
      cat /tmp/out.txt; bad=1
      echo "RESULT $name: ALL PROOFS CHECK (the change broke no law; expected: $expect)"
    else
      cat /tmp/out.txt
      first=$(grep -m1 '^Location:' /tmp/out.txt | sed 's/^Location: *//')
      hit=no; for e in $expect; do [ "$e" = "$first" ] && hit=yes; done
      [ -z "$expect" ] && hit=n/a
      [ "$hit" = no ] && bad=1
      echo "RESULT $name: SOME PROOFS FAIL; first failure: ${first:-(see above)}; one of the expected ($expect): $hit"
    fi
  done < /tmp/breaks/names.txt
  cd "$HERE"
  echo
  echo "--- $n broken copies checked; exit $bad (0: every one failed, and where expected)"
  exit $bad
fi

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
