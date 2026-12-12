#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install Bend and Lean, then recheck the proofs
# with Bend's small Lean-proven kernel (`bend PROOF.bend --verdict`).
#   FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/bend_verdict.sh gate carry LAWS.bend PROOF.bend
#
#   JOB_ENV="LEAN_VERSION=4.34.0"   Lean release to install. Unset: the version Bend names when
#                                   it is asked for a verdict with no Lean installed.
#   JOB_ENV="PROBE=1"               also print what `bend --help` and `bend guide` say about it.
#
# The job's exit status is the verdict's: 0 only if `bend PROOF.bend --verdict` exits 0.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$HOME/.elan/bin:$PATH"
T0=$(date +%s)
stamp() { echo "=== [$(( $(date +%s) - T0 ))s] $*"; }

stamp "install Bend"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version

if [ "${PROBE:-0}" = 1 ]; then
  stamp "bend --help (lines about verdict or Lean)"
  bend --help 2>&1 | grep -i -n -C2 -E 'verdict|lean' || echo "(nothing)"
  stamp "bend guide (lines about verdict or Lean)"
  bend guide 2>&1 | grep -i -n -C3 -E 'verdict|lean' || echo "(nothing)"
fi

stamp "bend PROOF.bend (Bend's own checker)"
bend PROOF.bend; echo "exit status: $?"

stamp "bend PROOF.bend --verdict with no Lean installed (to read which Lean it asks for)"
nolean=$(bend PROOF.bend --verdict 2>&1); rc=$?
printf '%s\n' "$nolean" | head -60
echo "exit status: $rc"

asked=$(printf '%s\n' "$nolean" | grep -i 'lean' | grep -oE '[0-9]+\.[0-9]+\.[0-9]+(-rc[0-9]+)?' | head -1)
LEAN_VERSION="${LEAN_VERSION:-${asked:-4.34.0}}"
stamp "install Lean $LEAN_VERSION with elan (Bend asked for: ${asked:-nothing readable})"
curl -sSf https://elan.lean-lang.org/elan-init.sh -o /tmp/elan-init.sh || { echo "elan download failed"; exit 2; }
if ! sh /tmp/elan-init.sh -y --default-toolchain "leanprover/lean4:v$LEAN_VERSION" 2>&1 | tail -15; then
  echo "elan could not install leanprover/lean4:v$LEAN_VERSION; latest Lean releases are:"
  curl -fsSL 'https://api.github.com/repos/leanprover/lean4/releases?per_page=15' | grep '"tag_name"'
  exit 2
fi
elan show 2>&1 | tail -8
lean --version || { echo "lean is not runnable"; exit 2; }
lake --version

stamp "bend PROOF.bend --verdict"
echo "----- verdict output begins"
bend PROOF.bend --verdict 2>&1; rc=$?
echo "----- verdict output ends"
echo "verdict exit status: $rc"
stamp "done"
exit $rc
