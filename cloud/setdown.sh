#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install the simulator and Bend, then run
# tests/trace_setdown.py once per seed, in parallel processes, and print its lines.
# It traces the end of the walk and the set-down of the carry in the files sent; it only reads.
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="SEEDS=fast:2000-2023" \
#     cloud/job.sh cloud/setdown.sh sim gate carry tests/__init__.py tests/trace_setdown.py
#   (add tests/test_scenarios.py when SEEDS has a `scen:` part)
#
#   SEEDS   "fast:2000-2023;normal:2300-2307;scen:2400-2407" (no spaces). `fast` starts the
#           robots beside the pickup rack, `normal` at the start positions of sim/world.py,
#           `scen` runs tests.test_scenarios <seed> with its carry observed.
#   PROCS   how many carries at once. Default: the number of CPUs, at most 8.
#   TRACE_ALL=1  print the per-tick T lines for every carry, not only failed or overshooting ones.
#
# The job exits 0 if every run printed an SD line; a carry that was called off is a result.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per carry
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/setdown_logs
mkdir -p "$LOGS"
SEEDS="${SEEDS:-fast:2000-2003}"
CPUS=$(env -u OMP_NUM_THREADS nproc)
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"

stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(uname -srm)"
echo "CODE sha256 of the files traced:"
sha256sum sim/carry.py sim/carry_math.py sim/steps.py sim/monitor.py sim/g1sim.py sim/world.py carry/steps.bend tests/trace_setdown.py | cut -c1-16,65- | sed 's/^/CODE /'

stamp "pip install (the versions of cloud/sim_test.sh)"
pip install -q --root-user-action=ignore --disable-pip-version-check \
  newton==1.8.0 warp-lang==1.19.0 mujoco==3.17.0 mujoco-warp==3.17.0 warp-nn==0.4.1 onnx==1.23.2 \
  numpy==2.5.5 scipy==1.18.1 trimesh==5.2.2 usd-core==26.8 newton-usd-schemas==0.8.0 \
  gitpython==3.2.1 pyglet==2.1.19 websockets==17.4 pyyaml==6.0.4 || { echo "pip install failed"; exit 2; }

stamp "install Bend"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version

stamp "warm-up: fetch the robot model, compile the kernels"
python -c "
from sim.world import World
from sim.carry import steps_problem
w = World(seed=0)
for _ in range(5):
    w.tick()
print('warm-up ok; gate table rows:', len(w.gate.table), '; step table problem:', repr(steps_problem()))
" 2>&1 | tail -25
[ "${PIPESTATUS[0]}" = 0 ] || { echo "warm-up failed"; exit 2; }

: > /tmp/runs.txt
for spec in ${SEEDS//;/ }; do
  start=${spec%%:*}
  for part in $(echo "${spec#*:}" | tr ',' ' '); do
    if [ "${part#*-}" != "$part" ]; then seq "${part%-*}" "${part#*-}" | sed "s/^/$start /"; else echo "$start $part"; fi
  done
done >> /tmp/runs.txt

cat > /tmp/run_one.sh <<'SH'
#!/usr/bin/env bash
start=$1 seed=$2
log="$LOGS/${start}_${seed}"
cd "$WORK" || exit 1
t=$(date +%s)
if [ "$start" = scen ]; then python -m tests.trace_setdown scen "$seed" > "$log.log" 2>&1
else python -m tests.trace_setdown run "$seed" "$start" > "$log.log" 2>&1; fi
echo "$? $(( $(date +%s) - t ))" > "$log.rc"
SH
chmod +x /tmp/run_one.sh
export WORK LOGS

stamp "running $(wc -l < /tmp/runs.txt) carries, $PROCS at a time"
xargs -P "$PROCS" -L 1 /tmp/run_one.sh < /tmp/runs.txt
stamp "all carries finished"

fail=0
while read -r start seed; do
  log="$LOGS/${start}_${seed}"
  read -r rc secs < "$log.rc"
  echo "##### start=$start seed=$seed exit=$rc wall=${secs}s"
  if grep -q '^SD ' "$log.log"; then
    grep -E '^(SD|FIN|T|SCEN|PASS|FAIL) ' "$log.log" | cut -c1-16000
  else
    echo "NO SD LINE; the end of its log:"
    grep -v -e '^Module ' -e '^$' "$log.log" | tail -n 40 | cut -c1-2000
    fail=1
  fi
done < /tmp/runs.txt
stamp "done, exit $fail"
exit $fail
