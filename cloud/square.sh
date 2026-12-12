#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install the simulator and Bend, then run
# tests/square_probe.py once per seed, in parallel processes, and print what it measured.
# For the "robots do not stand square at the pickup rack" work: it compares variants of the
# position hold on the same seeds. `run` and `wrap` only read; a variant is either a second
# copy of the repo sent beside the first, or constants overwritten for the run (SQ_SET).
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="RUNS=base:fast:2000-2023" \
#     cloud/job.sh cloud/square.sh sim gate carry tests/__init__.py tests/square_probe.py
#
#   RUNS    "variant:mode:seeds;variant:mode:seeds" (no spaces). seeds: "2000-2023" or "2000,2004".
#           mode: fast | normal   one carry from the fast start / the start positions of sim/world.py
#                 scen | tcarry   tests.test_scenarios / tests.test_carry with the observer on
#                 ymfast | ymnormal   the open-loop yaw experiment (tests/square_probe.py yawmap)
#                 smfast | smnormal   which commands move the standing policy (tests/square_probe.py stepmap)
#   V_<variant>   SQ_SET for that variant, e.g. V_k15=KI_W=1.5,C.SEAT_SETTLE=50 (default: none);
#                 tests/square_probe.py says which names it takes
#   T_<variant>   the directory that variant's copy of the repo is in (default: the repo itself);
#                 send copies with SRC=<dir holding them> cloud/job.sh cloud/square.sh base new
#   TRACE=1       a T line per tick as well (a few seeds only: the log gets long)
#   PROCS         how many at once. Default: the number of CPUs, at most 8.
#
# Each run's lines are printed when it finishes, under a `##### variant=... mode=... seed=...`
# header, so a job that hits its time limit still shows the runs that finished. Exit 0 if
# every run printed what it should; a carry that was called off is a result, not a failure.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per carry
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/square_logs
mkdir -p "$LOGS"
RUNS="${RUNS:-base:fast:2000-2003}"
CPUS=$(env -u OMP_NUM_THREADS nproc)
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"

stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(awk '/MemTotal/ {printf "%.0f GB", $2 / 1e6}' /proc/meminfo), $(uname -srm)"

# one line per run: variant mode seed tree set
: > /tmp/runs.txt
first_tree=.
for spec in ${RUNS//;/ }; do
  variant=${spec%%:*}; rest=${spec#*:}; mode=${rest%%:*}; seeds=${rest#*:}
  tvar="T_$variant"; svar="V_$variant"
  tree="${!tvar:-.}"; set_="${!svar:--}"
  [ -s /tmp/runs.txt ] || first_tree=$tree
  for part in $(echo "$seeds" | tr ',' ' '); do
    if [ "${part#*-}" != "$part" ]; then s=$(seq "${part%-*}" "${part#*-}"); else s=$part; fi
    for seed in $s; do echo "$variant $mode $seed $tree $set_" >> /tmp/runs.txt; done
  done
done
for tree in $(awk '{print $4}' /tmp/runs.txt | sort -u); do
  echo "CODE tree=$tree sha256 (first 16):"
  ( cd "$WORK/$tree" && sha256sum sim/carry.py sim/carry_math.py sim/g1sim.py sim/monitor.py sim/steps.py carry/steps.bend tests/square_probe.py | cut -c1-16,65- | sed 's/^/CODE   /' )
done
for v in $(awk '{print $1 "=" $5}' /tmp/runs.txt | sort -u); do echo "VARIANT $v"; done

stamp "pip install (the versions in the local Newton venv, as cloud/sim_test.sh)"
pip install -q --root-user-action=ignore --disable-pip-version-check \
  newton==1.8.0 warp-lang==1.19.0 mujoco==3.17.0 mujoco-warp==3.17.0 warp-nn==0.4.1 onnx==1.23.2 \
  numpy==2.5.5 scipy==1.18.1 trimesh==5.2.2 usd-core==26.8 newton-usd-schemas==0.8.0 \
  gitpython==3.2.1 pyglet==2.1.19 websockets==17.4 pyyaml==6.0.4 || { echo "pip install failed"; exit 2; }

stamp "install Bend"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version

stamp "warm-up in $first_tree: fetch the robot model, compile the kernels"
( cd "$WORK/$first_tree" && python -c "
from sim.world import World
w = World(seed=0)
for _ in range(5):
    w.tick()
print('warm-up ok; gate table rows:', len(w.gate.table))
" ) 2>&1 | tail -25
[ "${PIPESTATUS[0]}" = 0 ] || { echo "warm-up failed"; exit 2; }

cat > /tmp/run_one.sh <<'SH'
#!/usr/bin/env bash
variant=$1 mode=$2 seed=$3 tree=$4 set_=$5
log="$LOGS/${variant}_${mode}_${seed}"
cd "$WORK/$tree" || exit 1
[ "$set_" = "-" ] || export SQ_SET="$set_"
[ "${TRACE:-0}" = 1 ] && export SQ_TRACE=1
export VOICE_G1_MONITOR_LOG=
t=$(date +%s)
case "$mode" in
  fast|normal) python -m tests.square_probe run "$seed" "$mode" > "$log.log" 2>&1 ;;
  scen) python -m tests.square_probe wrap tests.test_scenarios "$seed" > "$log.log" 2>&1 ;;
  tcarry) python -m tests.square_probe wrap tests.test_carry "$seed" > "$log.log" 2>&1 ;;
  ymfast) python -m tests.square_probe yawmap "$seed" fast > "$log.log" 2>&1 ;;
  ymnormal) python -m tests.square_probe yawmap "$seed" normal > "$log.log" 2>&1 ;;
  smfast) python -m tests.square_probe stepmap "$seed" fast > "$log.log" 2>&1 ;;
  smnormal) python -m tests.square_probe stepmap "$seed" normal > "$log.log" 2>&1 ;;
  *) echo "unknown mode $mode" > "$log.log"; false ;;
esac
rc=$?
secs=$(( $(date +%s) - t ))
echo "$rc $secs" > "$log.rc"
{
  flock 9
  echo "##### variant=$variant mode=$mode seed=$seed exit=$rc wall=${secs}s"
  if grep -qE '^(SQ|YM) ' "$log.log"; then
    grep -E '^(SQ|SQP|SQM|SQPOST|SQSET|TCOLS|T|YM|PASS|FAIL) ' "$log.log" | cut -c1-16000
  else
    echo "NO SQ LINE; the end of its log:"
    grep -v -e '^Module ' -e '^$' "$log.log" | tail -n 40 | cut -c1-2000
  fi
} 9> /tmp/print.lock
SH
chmod +x /tmp/run_one.sh
export WORK LOGS

stamp "running $(wc -l < /tmp/runs.txt) runs, $PROCS at a time"
xargs -P "$PROCS" -L 1 /tmp/run_one.sh < /tmp/runs.txt
stamp "all runs finished"

fail=0
echo
stamp "summary"
while read -r variant mode seed tree set_; do
  log="$LOGS/${variant}_${mode}_${seed}"
  read -r rc secs < "$log.rc"
  sq=$(grep -m1 '^SQ ' "$log.log")
  grep -qE '^(SQ|YM) ' "$log.log" || fail=1
  echo "SUMMARY variant=$variant mode=$mode seed=$seed exit=$rc wall=${secs}s $(echo "$sq" | grep -o '"outcome":"[a-z_]*"' || echo 'no SQ line') $(echo "$sq" | grep -o '"why":"[^"]*"') checks_passed=$(grep -c '^PASS ' "$log.log") checks_failed=$(grep -c '^FAIL ' "$log.log")"
done < /tmp/runs.txt
stamp "done, exit $fail"
exit $fail
