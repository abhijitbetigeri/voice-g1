#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install the simulator and Bend, then run
# tests/measure_envelope.py once per seed, in parallel processes, and print its summaries.
# It measures the carry as it is in the files sent; it changes nothing.
#
#   FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="SEEDS=fast:1000-1023" \
#     cloud/job.sh cloud/measure.sh sim gate carry tests/__init__.py tests/measure_envelope.py
#
#   SEEDS   "fast:1000-1023;normal:1300-1307;fast:1100,1104" (no spaces). `fast` starts the
#           robots beside the pickup rack (VOICE_G1_STARTS="7.6,0,0;7.6,1,0"); `normal` uses
#           the start positions in sim/world.py. Default: fast:1000-1003.
#   CHECK   same form. These runs are repeated with nothing observed and the two sets of
#           step changes (tick and bar position at full precision) are compared: the
#           measurement must not change what the carry does. Default: none.
#   PROCS   how many carries at once. Default: the number of CPUs, at most 8.
#
# Jobs keep nothing, so everything is printed: per run, the RUN / TR / GRIP / ST / CONTACT /
# STRICT / REC / TAIL lines described at the top of tests/measure_envelope.py. A run that printed no
# RUN line has the end of its log printed instead. The job exits 0 if every run printed a
# RUN line and every CHECK matched; a carry that was called off is a result, not a failure.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1  # one core per carry
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }
WORK=$PWD
LOGS=/tmp/envelope_logs
mkdir -p "$LOGS"
SEEDS="${SEEDS:-fast:1000-1003}"
CHECK="${CHECK:-}"
CPUS=$(env -u OMP_NUM_THREADS nproc)  # nproc obeys OMP_NUM_THREADS, which is 1 here
PROCS="${PROCS:-$(( CPUS < 8 ? CPUS : 8 ))}"

stamp "machine: $CPUS CPUs,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs), $(awk '/MemTotal/ {printf "%.0f GB", $2 / 1e6}' /proc/meminfo), $(uname -srm)"
echo "CODE sha256 of the files measured:"
sha256sum sim/carry.py sim/g1sim.py sim/world.py sim/steps.py sim/gate.py carry/steps.bend gate/gate.bend tests/measure_envelope.py | sed 's/^/CODE /'

stamp "pip install (the versions in the local Newton venv, as cloud/sim_test.sh)"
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
w = World(seed=0)
for _ in range(5):
    w.tick()
print('warm-up ok; gate table rows:', len(w.gate.table))
" 2>&1 | tail -25
[ "${PIPESTATUS[0]}" = 0 ] || { echo "warm-up failed"; exit 2; }

# "fast:1000-1003;normal:1300,1302" -> one line per run: <what> <start> <seed>
expand() {
  local what=$1 spec
  for spec in ${2//;/ }; do
    local start=${spec%%:*} part
    for part in $(echo "${spec#*:}" | tr ',' ' '); do
      if [ "${part#*-}" != "$part" ]; then seq "${part%-*}" "${part#*-}" | sed "s/^/$what $start /"; else echo "$what $start $part"; fi
    done
  done
}
: > /tmp/runs.txt
expand run "$SEEDS" >> /tmp/runs.txt
[ -n "$CHECK" ] && { expand run "$CHECK"; expand plain "$CHECK"; } | sort -u > /tmp/check.txt
[ -n "$CHECK" ] && cat /tmp/check.txt >> /tmp/runs.txt
sort -u /tmp/runs.txt | sort -k1,1r -k3,3n > /tmp/runs.sorted && mv /tmp/runs.sorted /tmp/runs.txt

cat > /tmp/run_one.sh <<'SH'
#!/usr/bin/env bash
what=$1 start=$2 seed=$3
log="$LOGS/${what}_${start}_${seed}"
cd "$WORK" || exit 1
t=$(date +%s)
python -m tests.measure_envelope "$what" "$seed" "$start" > "$log.log" 2>&1
echo "$? $(( $(date +%s) - t ))" > "$log.rc"
SH
chmod +x /tmp/run_one.sh
export WORK LOGS

stamp "running $(wc -l < /tmp/runs.txt) carries, $PROCS at a time"
xargs -P "$PROCS" -L 1 /tmp/run_one.sh < /tmp/runs.txt
stamp "all carries finished"

fail=0
lines=0
while read -r what start seed; do
  log="$LOGS/${what}_${start}_${seed}"
  read -r rc secs < "$log.rc"
  if [ "$what" = plain ]; then
    echo "##### unobserved start=$start seed=$seed exit=$rc wall=${secs}s"
    continue
  fi
  echo "##### start=$start seed=$seed exit=$rc wall=${secs}s"
  if grep -q '^RUN ' "$log.log"; then
    grep -E '^(RUN|TR|GRIP|ST|CONTACT|STRICT|REC|TAIL|TRC) ' "$log.log"
    lines=$(( lines + $(grep -cE '^(RUN|TR|GRIP|ST|CONTACT|STRICT|REC|TAIL|TRC) ' "$log.log") ))
  else
    echo "NO RUN LINE; the end of its log:"
    grep -v -e '^Module ' -e '^$' "$log.log" | tail -n 40
    fail=1
  fi
done < /tmp/runs.txt

if [ -n "$CHECK" ]; then
  echo
  stamp "observed against unobserved"
  while read -r what start seed; do
    [ "$what" = plain ] || continue
    a="$LOGS/run_${start}_${seed}.log" b="$LOGS/plain_${start}_${seed}.log"
    if d=$(diff <(grep '^TRC ' "$a") <(grep '^TRC ' "$b")); then
      echo "COMPARE start=$start seed=$seed observed vs unobserved: IDENTICAL ($(grep -c '^TRC ' "$a") step-change lines)"
    else
      echo "COMPARE start=$start seed=$seed observed vs unobserved: DIFFERENT"
      printf '%s\n' "$d" | head -40
      fail=1
    fi
  done < /tmp/check.txt
fi

echo
stamp "summary"
while read -r what start seed; do
  [ "$what" = run ] || continue
  log="$LOGS/${what}_${start}_${seed}"
  read -r rc secs < "$log.rc"
  run=$(grep -m1 '^RUN ' "$log.log")
  echo "SUMMARY start=$start seed=$seed exit=$rc wall=${secs}s $(echo "$run" | grep -o '"outcome":"[a-z_]*"' || echo 'no RUN line') $(echo "$run" | grep -o '"why":"[^"]*"') $(echo "$run" | grep -o '"ticks":[0-9]*')"
done < /tmp/runs.txt
echo "LINES $lines"
stamp "done, exit $fail"
exit $fail
