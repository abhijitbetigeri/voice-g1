#!/usr/bin/env bash
# Run a script on Hugging Face Jobs (cloud CPU) against a copy of files from this repo,
# so proof checks and simulation tests do not load the laptop.
#
#   cloud/job.sh <script> [path ...]        # paths are relative to the repo root
#
#   FLAVOR=cpu-basic|cpu-upgrade   2 vCPU $0.01/h (default) | 8 vCPU $0.03/h
#   TIMEOUT=20m                    hard cap on the job (and so on its cost)
#   IMAGE=python:3.12              container image
#   JOB_ENV="K=V K2=V2"            extra environment for the script
#   DETACH=1                       print the job id and return; then `hf jobs logs <id>`
#   SRC=<dir>                      take the paths from this directory instead of the repo root
#   HF=<path>                      the Hugging Face CLI, if `hf` is not on PATH
#
# Send only the paths the script needs: the whole payload travels in the job's environment,
# and a large one (all of sim/ plus all of tests/ plus the laws) is refused with HTTP 413.
# The job keeps that payload, so `hf jobs inspect <id>` shows exactly which files a job ran.
#
# The script and the paths are sent as a tarball in the job's environment and unpacked in
# /work, where the script runs. `.env` and `agent.json` are never sent.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
SCRIPT="$1"; shift
HF="${HF:-$(command -v hf || true)}"
[ -n "$HF" ] || { echo "the Hugging Face CLI (hf) is not on PATH: install it (pip install -U huggingface_hub) or set HF=<path to hf>" >&2; exit 2; }
# SRC=<dir>: take the paths from that directory instead of the repo (a frozen or deliberately broken copy).
payload=$(COPYFILE_DISABLE=1 tar czf - --no-xattrs --exclude='__pycache__' --exclude='.env' --exclude='agent.json' --exclude='.lake' "$SCRIPT" -C "${SRC:-.}" "$@" | base64 | tr -d '\n')
envs=(); i=0
while [ -n "$payload" ]; do envs+=(-e "P$i=${payload:0:60000}"); payload="${payload:60000}"; i=$((i + 1)); done
envs+=(-e "PN=$i" -e "JOB_SCRIPT=$SCRIPT")
for kv in ${JOB_ENV:-}; do envs+=(-e "$kv"); done
[ "${DETACH:-0}" = 1 ] && envs+=(--detach)
"$HF" jobs run --flavor "${FLAVOR:-cpu-basic}" --timeout "${TIMEOUT:-20m}" "${envs[@]}" "${IMAGE:-python:3.12}" \
  bash -c 'mkdir -p /work && cd /work && for i in $(seq 0 $((PN - 1))); do eval "printf %s \"\$P$i\""; done | base64 -d | tar xzf - && bash "$JOB_SCRIPT"'
