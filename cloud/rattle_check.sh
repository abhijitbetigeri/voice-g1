#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): install Rattle and Bend, then check everything in rattle/.
#   FLAVOR=cpu-upgrade TIMEOUT=20m cloud/job.sh cloud/rattle_check.sh rattle LAWS.bend gate carry sim/carry_math.py lean/CarryProofs
# The laws the crates must hold are read from LAWS.bend, the constants from lean/CarryProofs/Constants.lean,
# and the tables are compared with the ones Bend prints.
set -euo pipefail
curl -fsSL https://rattlefoundation.org/install.sh -o /tmp/rattle.sh
sh /tmp/rattle.sh --version v0.1.0-preview.3 --no-modify-path > /tmp/rattle.log 2>&1 || { tail -5 /tmp/rattle.log; echo "Rattle install failed"; exit 2; }
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
export BEND_NO_TELEMETRY=1 PATH="$HOME/.rattle/current:$HOME/.bend/bin:$PATH"
antt --version | cut -d'(' -f1
rattle/check.sh
echo "--- $SECONDS s"
