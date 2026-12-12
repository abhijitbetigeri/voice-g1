#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): the gate fuzz and the path audit, on the real simulator.
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="SEEDS=401,402,403,404,405,406,407,408" \
#     cloud/job.sh cloud/fuzz.sh sim gate carry tests/__init__.py tests/test_gate_fuzz.py tests/test_agent_paths.py \
#       tests/test_server_holes.py tests/test_fleet.py tests/fixtures/gate_table.txt server.py setup_agent.py web/index.html
#
#   SEEDS       "401,402,..." (no spaces): tests.test_gate_fuzz, one process per seed. Empty: no fuzz.
#   RACK_SEEDS  seeds that start both robots beside the pickup rack (VOICE_G1_STARTS, the development aid
#               in sim/world.py), so more of the run is spent mid-carry. Default: every fourth seed.
#   AUDIT=1     also run tests.test_gate_fuzz --selftest, tests.test_agent_paths (the path audit) and
#               tests.test_server_holes (a named regression test for each hole the first two found).
#   TABLE=1     also print the gate table as Bend prints it, one "GATE_ROW ..." line per row
#               (tests/fixtures/gate_table.txt is those 49 rows).
#   FUZZ_TICKS, FUZZ_WALL, FUZZ_SEQS, FUZZ_SHRINK_S   passed on to the fuzz (see tests/test_gate_fuzz.py).
#   PROCS       how many seeds at once. Default: the number of CPUs, at most 8.
#   AGGREGATE=1 no simulator at all: add up the FUZZ_SUMMARY lines of earlier jobs' logs and print one report.
#               Save each job's log with `hf jobs logs <id> > <dir>/fuzzlogs/<id>.log`, copy
#               tests/test_gate_fuzz.py to <dir>/tests/, then
#                 SRC=<dir> JOB_ENV="AGGREGATE=1" cloud/job.sh cloud/fuzz.sh tests/test_gate_fuzz.py fuzzlogs
#
# Every seed's log ends with a "FUZZ_SUMMARY {json}" line; the report at the end of the job adds them up.
# The job's exit status is 0 only if the audit (if asked for) and every seed found nothing.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per seed
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/fuzz_logs
mkdir -p "$LOGS"

if [ "${AGGREGATE:-0}" = 1 ]; then
  # `hf jobs logs` cuts every line at 16384 characters, and a seed's summary can be longer (it holds the
  # reproducers). A cut summary runs on over the following lines until the seed's RESULT line: join it again.
  mkdir -p /tmp/joined
  for f in fuzzlogs/*.log; do
    awk '/^FUZZ_SUMMARY / { if (buf != "") print buf; buf = $0; next }
         buf != "" && !/^RESULT seed / && !/^##### / && !/^=== / { buf = buf $0; next }
         { if (buf != "") { print buf; buf = "" } }
         END { if (buf != "") print buf }' "$f" > "/tmp/joined/$(basename "$f")"
  done
  stamp "adding up $(cat /tmp/joined/*.log | grep -c '^FUZZ_SUMMARY ') seed summaries from $(ls fuzzlogs/*.log | wc -l) job logs"
  python tests/test_gate_fuzz.py --aggregate /tmp/joined/*.log
  rc=$?
  stamp "done, exit $rc"
  exit $rc
fi

CPUS=$(env -u OMP_NUM_THREADS nproc)
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"
SEEDS="${SEEDS:-}"
stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(awk '/MemTotal/ {printf "%.0f GB", $2 / 1e6}' /proc/meminfo)"

stamp "pip install (the versions in the local Newton venv, as cloud/sim_test.sh)"
pip install -q --root-user-action=ignore --disable-pip-version-check \
  newton==1.8.0 warp-lang==1.19.0 mujoco==3.17.0 mujoco-warp==3.17.0 warp-nn==0.4.1 onnx==1.23.2 \
  numpy==2.5.5 scipy==1.18.1 trimesh==5.2.2 usd-core==26.8 newton-usd-schemas==0.8.0 \
  gitpython==3.2.1 pyglet==2.1.19 websockets==17.4 pyyaml==6.0.4 || { echo "pip install failed"; exit 2; }

stamp "install Bend"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version

if [ "${TABLE:-0}" = 1 ]; then
  stamp "the gate table as Bend prints it"
  bend gate/gate.bend | sed 's/\x1b\[[0-9;]*m//g' | sed 's/^/GATE_ROW /'
fi

stamp "warm-up: fetch the robot model, compile the kernels"
python -c "
from sim.world import World
w = World(seed=0)
for _ in range(5):
    w.tick()
print('warm-up ok; gate table rows:', len(w.gate.table))
" 2>&1 | tail -25
[ "${PIPESTATUS[0]}" = 0 ] || { echo "warm-up failed"; exit 2; }

fail=0
if [ "${AUDIT:-0}" = 1 ]; then
  stamp "fuzz self-test: do the checks catch a deliberately broken world?"
  python -m tests.test_gate_fuzz --selftest > "$LOGS/selftest.log" 2>&1; rc=$?
  grep -v -e '^Module ' -e '^$' "$LOGS/selftest.log" | tail -n 60
  echo "##### selftest exit=$rc"; [ "$rc" = 0 ] || fail=1
  stamp "path audit"
  python -m tests.test_agent_paths > "$LOGS/paths.log" 2>&1; rc=$?
  grep -v -e '^Module ' -e '^$' "$LOGS/paths.log" | tail -n 400
  echo "##### path audit exit=$rc"; [ "$rc" = 0 ] || fail=1
  stamp "hole regression tests"
  python -m tests.test_server_holes > "$LOGS/holes.log" 2>&1; rc=$?
  grep -v -e '^Module ' -e '^$' "$LOGS/holes.log" | tail -n 150
  echo "##### hole regression tests exit=$rc"; [ "$rc" = 0 ] || fail=1
fi

if [ -n "$SEEDS" ]; then
  cat > /tmp/run_seed.sh <<'SH'
#!/usr/bin/env bash
seed=$1
cd "$WORK" || exit 1
rack=0
if [ -n "${RACK_SEEDS:-}" ]; then
  case ",$RACK_SEEDS," in *",$seed,"*) rack=1 ;; esac
elif [ $(( seed % 4 )) = 0 ]; then
  rack=1
fi
[ "$rack" = 1 ] && export VOICE_G1_STARTS="7.6,0,0;7.6,1,0"
t=$(date +%s)
python -m tests.test_gate_fuzz "$seed" > "$LOGS/seed_$seed.log" 2>&1
echo "$? $(( $(date +%s) - t ))" > "$LOGS/seed_$seed.rc"
SH
  chmod +x /tmp/run_seed.sh
  export WORK LOGS
  stamp "fuzzing seeds $SEEDS, $PROCS at a time"
  echo "$SEEDS" | tr ',' '\n' | xargs -P "$PROCS" -L 1 /tmp/run_seed.sh

  for seed in $(echo "$SEEDS" | tr ',' ' '); do
    read -r rc secs < "$LOGS/seed_$seed.rc"
    echo
    echo "##### seed=$seed exit=$rc wall=${secs}s"
    # the seed's own report is repeated in the totals below; here its progress, any crash, and the summary line
    grep -v -e '^Module ' -e '^$' "$LOGS/seed_$seed.log" | grep -e '^seed ' -e '^  seed ' -e '^RESULT' -e '^FAIL' -e '^NOTE' -e '^gate table' -e 'Traceback' -e 'Error' -e '^FUZZ_SUMMARY ' | tail -n 30
    grep -q '^FUZZ_SUMMARY ' "$LOGS/seed_$seed.log" || { echo "seed $seed did not finish; the end of its log:"; tail -n 40 "$LOGS/seed_$seed.log"; fail=1; }
    [ "$rc" = 0 ] || fail=1
  done

  echo
  stamp "totals over this job's seeds"
  python -m tests.test_gate_fuzz --aggregate "$LOGS"/seed_*.log || fail=1
fi
stamp "done, exit $fail"
exit $fail
