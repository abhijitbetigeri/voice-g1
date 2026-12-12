#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install the simulator and Bend, then run
# tests/trace_rack.py once per seed, in parallel processes, and print its lines. It measures
# whether the bar stays clear of the pickup rack after the lift check has passed; it
# changes nothing.
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="SEEDS=fast:2000-2023" \
#     cloud/job.sh cloud/rack.sh sim gate carry tests/__init__.py tests/trace_rack.py tests/test_scenarios.py
#
#   SEEDS   "fast:2000-2023;normal:2300-2307;scen:2400-2407" (no spaces). `fast` starts the
#           robots beside the pickup rack, `normal` uses the start positions in sim/world.py,
#           `scen` runs tests.test_scenarios with that seed under the same observer.
#   TREES   "base,new": run the same seeds in several copies of the code sent side by side
#           (SRC=<dir holding base/ and new/> cloud/job.sh cloud/rack.sh base new). Every
#           printed line is prefixed with the tree's name. Default: the repo itself.
#   VARS    "name:K=V,K2=V2;name2:K=V": run every seed once per variant, with those
#           environment variables set. For trying a change behind a switch; the code as
#           committed reads none. Default: one variant, nothing set.
#   TRACE   seeds (same form as SEEDS) that also print one TK line per tick.
#   PROCS   how many carries at once. Default: the number of CPUs, at most 8.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per carry
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/rack_logs
mkdir -p "$LOGS"
SEEDS="${SEEDS:-fast:2000-2003}"
TREES="${TREES:-.}"
VARS="${VARS:-plain:}"
TRACE="${TRACE:-}"
CPUS=$(env -u OMP_NUM_THREADS nproc)
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"

stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(uname -srm)"
for tree in ${TREES//,/ }; do
  ( cd "$WORK/$tree" && sha256sum sim/carry.py sim/carry_math.py sim/monitor.py sim/g1sim.py carry/steps.bend tests/trace_rack.py 2>/dev/null | cut -c1-16,65- | sed "s|^|CODE $tree |" )
done

stamp "pip install (the versions in the local Newton venv, as cloud/sim_test.sh)"
pip install -q --root-user-action=ignore --disable-pip-version-check \
  newton==1.8.0 warp-lang==1.19.0 mujoco==3.17.0 mujoco-warp==3.17.0 warp-nn==0.4.1 onnx==1.23.2 \
  numpy==2.5.5 scipy==1.18.1 trimesh==5.2.2 usd-core==26.8 newton-usd-schemas==0.8.0 \
  gitpython==3.2.1 pyglet==2.1.19 websockets==17.4 pyyaml==6.0.4 || { echo "pip install failed"; exit 2; }

stamp "install Bend"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version

first=${TREES%%,*}
stamp "warm-up in $first: fetch the robot model, compile the kernels"
( cd "$WORK/$first" && python -c "
from sim.world import World
w = World(seed=0)
for _ in range(5):
    w.tick()
print('warm-up ok; gate table rows:', len(w.gate.table))
" ) 2>&1 | tail -25
[ "${PIPESTATUS[0]}" = 0 ] || { echo "warm-up failed"; exit 2; }

expand() {  # "fast:2000-2003;normal:2300,2302" -> "<start> <seed>" lines
  local spec
  for spec in ${1//;/ }; do
    local start=${spec%%:*} part
    for part in $(echo "${spec#*:}" | tr ',' ' '); do
      if [ "${part#*-}" != "$part" ]; then seq "${part%-*}" "${part#*-}" | sed "s/^/$start /"; else echo "$start $part"; fi
    done
  done
}
expand "$SEEDS" > /tmp/seeds.txt
: > /tmp/traced.txt
[ -n "$TRACE" ] && expand "$TRACE" > /tmp/traced.txt
: > /tmp/runs.txt
for tree in ${TREES//,/ }; do
  for var in ${VARS//;/ }; do
    while read -r start seed; do echo "$tree ${var%%:*} ${var#*:} $start $seed" >> /tmp/runs.txt; done < /tmp/seeds.txt
  done
done
# a variant with nothing set has an empty third field: mark it
sed -i 's/^\([^ ]* [^ ]*\)  /\1 - /' /tmp/runs.txt

cat > /tmp/run_one.sh <<'SH'
#!/usr/bin/env bash
tree=$1 var=$2 envs=$3 start=$4 seed=$5
log="$LOGS/${tree//\//_}__${var}__${start}__${seed}"
cd "$WORK/$tree" || exit 1
if [ "$envs" != "-" ]; then for kv in ${envs//,/ }; do export "$kv"; done; fi
grep -qx "$start $seed" /tmp/traced.txt && export RACK_TRACE=1
t=$(date +%s)
python -m tests.trace_rack "$start" "$seed" > "$log.log" 2>&1
echo "$? $(( $(date +%s) - t ))" > "$log.rc"
SH
chmod +x /tmp/run_one.sh
export WORK LOGS

stamp "running $(wc -l < /tmp/runs.txt) carries, $PROCS at a time"
xargs -P "$PROCS" -L 1 /tmp/run_one.sh < /tmp/runs.txt
stamp "all carries finished"

fail=0
while read -r tree var envs start seed; do
  log="$LOGS/${tree//\//_}__${var}__${start}__${seed}"
  read -r rc secs < "$log.rc"
  echo "##### tree=$tree var=$var start=$start seed=$seed exit=$rc wall=${secs}s"
  if grep -q -e '^SUM ' -e '^SCEN ' "$log.log"; then
    grep -E '^(SUM|POST|SCEN|TKH|TK|FAIL) ' "$log.log" | sed "s|^|$tree $var |"
  else
    echo "NO SUM LINE; the end of its log:"
    grep -v -e '^Module ' -e '^$' "$log.log" | tail -n 30 | cut -c1-600
    fail=1
  fi
done < /tmp/runs.txt
stamp "done, exit $fail"
exit $fail
