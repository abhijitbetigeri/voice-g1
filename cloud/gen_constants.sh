#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): write lean/CarryProofs/Constants.lean from the
# Python sources and print it, so that no Python has to run on the laptop and Lean need not
# be installed for it (cloud/lean_check.sh with REGEN_CONSTANTS=1 does the same and then
# builds the proofs).
#   cloud/job.sh cloud/gen_constants.sh tools sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py lean/CarryProofs/Constants.lean
# Copy what is printed between the BEGIN and END lines into lean/CarryProofs/Constants.lean
# (the lines are prefixed "L|" so that the job log keeps leading spaces and empty lines).
set -euo pipefail
python3 tools/gen_lean_constants.py --check || true
python3 tools/gen_lean_constants.py
echo "--- BEGIN lean/CarryProofs/Constants.lean"
sed 's/^/L|/' lean/CarryProofs/Constants.lean
echo "--- END lean/CarryProofs/Constants.lean"
python3 tools/gen_lean_constants.py --check
sha256sum lean/CarryProofs/Constants.lean
wc -l lean/CarryProofs/Constants.lean
