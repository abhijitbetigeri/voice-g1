#!/bin/sh
# Start the Voice G1 server, then open http://localhost:8770 in Chrome.
# Needs the Newton venv (see README) and, for the command gate, Bend at ~/.bend.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.bend/bin:$PATH" BEND_NO_TELEMETRY=1
PY="${NEWTON_PY:-$HOME/projects/newton-sandbox/.venv/bin/python}"
[ -f agent.json ] || python3 setup_agent.py || exit 1
[ -f web/assets/robot.bin ] || "$PY" -m sim.export_meshes || exit 1
exec "$PY" server.py
