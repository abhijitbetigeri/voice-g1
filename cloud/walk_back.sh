#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install the simulator, then run
# tests/measure_walk_back.py once per seed, in parallel processes, and print its tables.
# It measures the walking policy in reverse and turning around; it changes nothing.
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="SEEDS=2600-2623" \
#     cloud/job.sh cloud/walk_back.sh sim gate carry tests/__init__.py tests/measure_walk_back.py
#
#   SEEDS   "2600-2623" or "2600,2604" (no spaces). Default: 2600-2603.
#   PARTS   such as "1", "23" or "123" (default): which parts of the measurement (see tests/measure_walk_back.py).
#   PROCS   how many seeds at once. Default: the number of CPUs, at most 8.
#   LINES=1 also print every run's "WB {json}" line (see the top of tests/measure_walk_back.py).
#
# The job exits 0 if every seed finished; a robot that fell is a result, not a failure.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per seed
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/walk_back_logs
mkdir -p "$LOGS"
SEEDS="${SEEDS:-2600-2603}"
CPUS=$(env -u OMP_NUM_THREADS nproc)  # nproc obeys OMP_NUM_THREADS, which is 1 here
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"

stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(awk '/MemTotal/ {printf "%.0f GB", $2 / 1e6}' /proc/meminfo), $(uname -srm)"
echo "CODE sha256 of the files measured:"
sha256sum sim/g1sim.py sim/world.py tests/measure_walk_back.py | sed 's/^/CODE /'

stamp "pip install (the versions in the local Newton venv, as cloud/sim_test.sh)"
pip install -q --root-user-action=ignore --disable-pip-version-check \
  newton==1.8.0 warp-lang==1.19.0 mujoco==3.17.0 mujoco-warp==3.17.0 warp-nn==0.4.1 onnx==1.23.2 \
  numpy==2.5.5 scipy==1.18.1 trimesh==5.2.2 usd-core==26.8 newton-usd-schemas==0.8.0 \
  gitpython==3.2.1 pyglet==2.1.19 websockets==17.4 pyyaml==6.0.4 || { echo "pip install failed"; exit 2; }

stamp "install Bend (sim/world.py's imports look for it)"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || echo "Bend install failed (not needed for this measurement)"

stamp "warm-up: fetch the robot model, compile the kernels"
python -c "
import numpy as np
from sim.g1sim import G1Sim
from sim.world import ICE, ICE_MU, SNOW_MU
s = G1Sim([(-3.0, 6.0, 0.0), (8.3, 0.0, 0.0)], [ICE], snow_mu=SNOW_MU, ice_mu=ICE_MU, seed=0)
for _ in range(5):
    s.step(np.zeros((2, 3), dtype=np.float32))
print('warm-up ok')
" 2>&1 | tail -25
[ "${PIPESTATUS[0]}" = 0 ] || { echo "warm-up failed"; exit 2; }

# "2600-2603,2610" -> one seed per line
: > /tmp/seeds.txt
for part in $(echo "$SEEDS" | tr ',' ' '); do
  if [ "${part#*-}" != "$part" ]; then seq "${part%-*}" "${part#*-}" >> /tmp/seeds.txt; else echo "$part" >> /tmp/seeds.txt; fi
done

cat > /tmp/run_seed.sh <<'SH'
#!/usr/bin/env bash
seed=$1
cd "$WORK" || exit 1
t=$(date +%s)
python -m tests.measure_walk_back "$seed" "${PARTS:-123}" > "$LOGS/seed_$seed.log" 2>&1
echo "$? $(( $(date +%s) - t ))" > "$LOGS/seed_$seed.rc"
SH
chmod +x /tmp/run_seed.sh
export WORK LOGS PARTS="${PARTS:-123}"

stamp "measuring $(wc -l < /tmp/seeds.txt) seeds, $PROCS at a time"
xargs -P "$PROCS" -L 1 /tmp/run_seed.sh < /tmp/seeds.txt

fail=0
while read -r seed; do
  read -r rc secs < "$LOGS/seed_$seed.rc"
  echo "##### seed=$seed exit=$rc wall=${secs}s runs=$(grep -c '^WB ' "$LOGS/seed_$seed.log")"
  if [ "$rc" != 0 ] || ! grep -q "^RESULT seed $seed: measured" "$LOGS/seed_$seed.log"; then
    echo "seed $seed did not finish; the end of its log:"; tail -n 30 "$LOGS/seed_$seed.log"; fail=1
  fi
  [ "${LINES:-0}" = 1 ] && grep '^WB ' "$LOGS/seed_$seed.log"
done < /tmp/seeds.txt

stamp "tables"
python -m tests.measure_walk_back --aggregate "$LOGS"/seed_*.log || fail=1
stamp "done, exit $fail"
exit $fail
