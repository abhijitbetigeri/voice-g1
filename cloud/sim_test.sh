#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install the simulator and Bend, then run the
# headless tests named in TESTS, in parallel processes, and print every log.
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 \
#   JOB_ENV="TESTS=tests.test_carry:201,202;tests.test_scenarios:211;tests.test_steps" \
#     cloud/job.sh cloud/sim_test.sh sim gate carry tests/__init__.py tests/test_carry.py tests/test_scenarios.py tests/test_steps.py
#
# Send the test files the TESTS list names and what they import, not all of tests/ (a payload
# that large is refused with HTTP 413).
#
#   TESTS   "module:seed,seed;module:seed;module"  (no spaces). A module with seeds runs as
#           `python -m module <seed>` once per seed; one without runs as `python -m module`.
#   TREES   "base new" (written base,new): run the same tests in several copies of the repo
#           sent side by side (SRC=<dir holding base/ and new/> cloud/job.sh ... base new),
#           on the same machine, and diff their carry traces. Default: the repo itself.
#   PROCS   how many tests at once. Default: the number of CPUs.
#
# Seeded tests run under a small observer that prints, without changing anything, a TRACE
# line whenever the carry changes step (tick number, bar position at full precision), the
# lift report in full, and every world event. Two runs took the same decisions if and only
# if their TRACE lines are the same.
#
# The job's exit status is 0 only if every test exits 0 (and, with TREES, every trace matches).
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per test
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/sim_test_logs
mkdir -p "$LOGS"
TESTS="${TESTS:-tests.test_carry:201}"
TREES="${TREES:-.}"
CPUS=$(env -u OMP_NUM_THREADS nproc)  # nproc obeys OMP_NUM_THREADS, which is 1 here
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"

stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(awk '/MemTotal/ {printf "%.0f GB", $2 / 1e6}' /proc/meminfo)"

stamp "pip install (the versions in the local Newton venv)"
pip install -q --root-user-action=ignore --disable-pip-version-check \
  newton==1.8.0 warp-lang==1.19.0 mujoco==3.17.0 mujoco-warp==3.17.0 warp-nn==0.4.1 onnx==1.23.2 \
  numpy==2.5.5 scipy==1.18.1 trimesh==5.2.2 usd-core==26.8 newton-usd-schemas==0.8.0 \
  gitpython==3.2.1 pyglet==2.1.19 websockets==17.4 pyyaml==6.0.4 || { echo "pip install failed"; exit 2; }

stamp "install Bend"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version

cat > /tmp/trace_run.py <<'PY'
"""Run `python -m <module> <seed>` with an observer on the carry. It only reads."""
import json
import os
import runpy
import sys

sys.path.insert(0, os.getcwd())
module, seed = sys.argv[1], sys.argv[2]

import sim.carry as carry  # noqa: E402
import sim.world as world  # noqa: E402

_tick = carry.CarryTask.tick
_event = world.World._event


def tick(self, dt):
    before = self.phase
    _tick(self, dt)
    w = self.w
    n = round(w.t * 50)
    if self.phase != before:
        bar = [float(v) for v in w.sim.beam_pose()[0]]
        print(f"TRACE tick {n} step {before} -> {self.phase} bar {bar!r} grips {len(w.sim.grips)}", flush=True)
    if self.lift_report is not None and not getattr(self, "_traced_lift", False):
        self._traced_lift = True
        print(f"TRACE tick {n} lift_report {json.dumps(self.lift_report, sort_keys=True, default=float)}", flush=True)
    if self.done and not getattr(self, "_traced_done", False):
        self._traced_done = True
        bar = [float(v) for v in w.sim.beam_pose()[0]]
        print(f"TRACE tick {n} ended in step {self.phase} bar {bar!r} grips {len(w.sim.grips)}: {self.result}", flush=True)


def event(self, robot, text):
    print(f"TRACE tick {round(self.t * 50)} event {robot}: {text}", flush=True)
    _event(self, robot, text)


carry.CarryTask.tick = tick
world.World._event = event
sys.argv = [module, seed]
runpy.run_module(module, run_name="__main__", alter_sys=True)
PY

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

# one line per run: tree module seed
: > /tmp/runs.txt
for tree in ${TREES//,/ }; do
  for spec in ${TESTS//;/ }; do
    mod=${spec%%:*}
    if [ "$spec" = "$mod" ]; then echo "$tree $mod -" >> /tmp/runs.txt; continue; fi
    for seed in $(echo "${spec#*:}" | tr ',' ' '); do echo "$tree $mod $seed" >> /tmp/runs.txt; done
  done
done

cat > /tmp/run_one.sh <<'SH'
#!/usr/bin/env bash
tree=$1 mod=$2 seed=$3
log="$LOGS/${tree//\//_}__${mod}__${seed}"
cd "$WORK/$tree" || exit 1
t=$(date +%s)
if [ ! -f "${mod//.//}.py" ]; then  # e.g. a test that the older of two trees does not have
  echo "this tree has no $mod" > "$log.log"; echo "skip 0" > "$log.rc"; exit 0
fi
if [ "$seed" = "-" ]; then python -m "$mod" > "$log.log" 2>&1; else python /tmp/trace_run.py "$mod" "$seed" > "$log.log" 2>&1; fi
echo "$? $(( $(date +%s) - t ))" > "$log.rc"
SH
chmod +x /tmp/run_one.sh
export WORK LOGS

stamp "running $(wc -l < /tmp/runs.txt) tests, $PROCS at a time"
xargs -P "$PROCS" -L 1 /tmp/run_one.sh < /tmp/runs.txt

fail=0
while read -r tree mod seed; do
  log="$LOGS/${tree//\//_}__${mod}__${seed}"
  read -r rc secs < "$log.rc"
  echo
  echo "##### tree=$tree test=$mod seed=$seed exit=$rc wall=${secs}s"
  grep -v -e '^Module ' -e '^$' "$log.log" | tail -n 150
  [ "$rc" = 0 ] || [ "$rc" = skip ] || fail=1
done < /tmp/runs.txt

echo
stamp "summary"
while read -r tree mod seed; do
  log="$LOGS/${tree//\//_}__${mod}__${seed}"
  read -r rc secs < "$log.rc"
  echo "SUMMARY tree=$tree test=$mod seed=$seed $(case "$rc" in 0) echo PASSED ;; skip) echo SKIPPED ;; *) echo FAILED ;; esac) exit=$rc wall=${secs}s checks_passed=$(grep -c '^PASS ' "$log.log") checks_failed=$(grep -c '^FAIL ' "$log.log")"
done < /tmp/runs.txt

if [ "$TREES" != "$first" ]; then
  echo
  stamp "trace comparison against $first"
  while read -r tree mod seed; do
    [ "$tree" = "$first" ] && continue
    [ "$seed" = "-" ] && continue
    a="$LOGS/${first//\//_}__${mod}__${seed}.log" b="$LOGS/${tree//\//_}__${mod}__${seed}.log"
    if d=$(diff <(grep -e '^TRACE ' -e '^PASS ' -e '^FAIL ' "$a" | grep -v ' ms, ') <(grep -e '^TRACE ' -e '^PASS ' -e '^FAIL ' "$b" | grep -v ' ms, ')); then
      echo "COMPARE test=$mod seed=$seed $first vs $tree: IDENTICAL ($(grep -c '^TRACE ' "$a") trace lines, $(grep -c -e '^PASS ' -e '^FAIL ' "$a") check lines)"
    else
      echo "COMPARE test=$mod seed=$seed $first vs $tree: DIFFERENT"
      printf '%s\n' "$d" | head -40
      fail=1
    fi
  done < /tmp/runs.txt
fi
stamp "done, exit $fail"
exit $fail
