# Voice G1

Two simulated Unitree G1 humanoids driven by a voice agent. Read `README.md` first.

- Run everything with the Newton venv: `~/projects/newton-sandbox/.venv/bin/python` (newton 1.8.0, warp 1.19.0). It is not this repo's venv and nothing should be installed into it.
- `sim/vendor/` is copied from `himalaya-hack/newton_track` (commit b58b212). Do not edit it here; the scene is `sim/g1sim.py`, behaviour is `sim/world.py`, the two-robot carry is `sim/carry.py`.
- `.env` holds the voice platform's API key (`ELEVENLABS_API_KEY`) and is gitignored. `agent.json` holds the ids of your own agent, tools and tests; it is gitignored too, and `run.sh` recreates it.
- After changing behaviour, run `python -m tests.test_scenarios <seed>` on a seed you have not used, and `python3 tests/test_agent_tools.py` after changing the agent prompt or tools.
- The get-up is a keyframed animation, not a learned skill. Do not describe it as anything else.
- In the carry, the legs are the learned policy bearing a real load; the arm motion and the grip (a spring at each palm; the fingers are for show) are scripted. Do not describe it as learned manipulation.
- The walking policy observes every joint, including arms and fingers, and reacts to poses it was not trained on. `sim/g1sim.py` hides the scripted wrists and fingers from it and shows it only the left-right average of shoulders and elbows. Keep that when changing the arm scripting; see the comments there for what broke without it.
- Carry tuning lessons are written as comments in `sim/carry.py` next to the code they explain, including the things that were tried and made it worse. Change one thing at a time and run at least eight seeds; single runs mislead.
- `VOICE_G1_STARTS="7.6,0,0;7.6,1,0"` starts the robots beside the pickup rack, which makes a carry test run in a third of the time.
- The faces are a viewer-side overlay in `web/index.html` driven by measured motion. They are not in the physics; do not describe them as simulated.
- The user runs the live demo on port 8770. Never drive that server from a test (no reset, no commands). Start a private one with `PORT=8771` and stop it afterwards.
- This Mac has 8 GB. Check `uptime` before running sims or headless-browser tests, run them one at a time, and use `--use-angle=metal` for headless Chrome, never SwiftShader.

## Heavy work goes to the cloud

Proof checks, the Lean build and simulation tests run on Hugging Face CPU jobs through `cloud/job.sh`, not on this 8 GB Mac. Do not install Lean or Mathlib here, and do not run seed sweeps here.

- `cloud/job.sh <script> [paths]` sends the script and the paths (relative to the repo root) to a job and runs the script there. It needs the `hf` CLI, logged in. `.env` and `agent.json` are never sent; do not add a way to send them.
- `FLAVOR=cpu-basic` (default, 2 vCPU, $0.01/h) or `cpu-upgrade` (8 vCPU, $0.03/h). `TIMEOUT` caps the job and its cost. `DETACH=1` returns the job id; read the output with `hf jobs logs <id>`.
- Every law and both tables, about 16 s: `cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend`. It must end with `ALL PROOFS CHECK`, 48 laws, 48 proofs, and a step table of 102 rows.
- The proofs again through Bend's Lean-proven kernel: `FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/bend_verdict.sh gate carry LAWS.bend PROOF.bend`.
- The Lean proofs: `FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/lean_check.sh lean`. A passing run ends with `--- PASS`.
- Simulation tests, one process per seed: `FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="TESTS=tests.test_carry:201,202;tests.test_scenarios:211;tests.test_steps" cloud/job.sh cloud/sim_test.sh sim gate carry tests LAWS.bend PROOF.bend`. To compare two versions of the code, send both with `SRC` and `TREES` (see the top of `cloud/sim_test.sh`); their traces must be identical if behaviour was not meant to change.
- To see a law fail, check a deliberately wrong copy from a scratch directory with `SRC` and `DIRS` (see the top of `cloud/bend_check.sh`). Never break the repo's own files to do it.
- Known result, do not rediscover it: on Linux x86 cloud machines 5 of 8 carry seeds (201 to 208) pass `tests.test_carry`; 204, 206 and 207 exceed its 30 mm "bar stayed in the hands while walking" limit. Report a change against that baseline, and say which platform a result came from.

## Bend

Agent logic that must not break is written in Bend and kept honest by proof. Here that is two tables: the command gate, which spoken command a robot may take in which mode (`gate/gate.bend`, 14 laws), and the carry's steps, which step of the two-robot carry comes next (`carry/steps.bend`, 34 laws).

When using Bend:
- run `bend guide` to learn it
- use `LAWS.bend` to keep important rules
- run `bend PROOF.bend` before committing (through the cloud: `cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend`)
- parallelize heavy pure computation; decision logic rarely needs it

- `LAWS.bend` is the person's file. Never edit a law to make a proof pass; change the code or the proof, or stop and ask.
- Append new laws to `LAWS.bend`; never edit or delete an existing one. A law marked `ASSUMPTION TO CONFIRM` is waiting for the person's answer: do not settle it yourself.
- State a new rule as a law first, then write the code that satisfies it.
- If `bend` is not on PATH, use `~/.bend/bin/bend`.
- `sim/gate.py` loads the table `bend gate/gate.bend` prints. After changing the gate, check `diff <(bend gate/gate.bend) <(python3 -m sim.gate)` prints nothing.
- `sim/steps.py` loads the table `bend carry/steps.bend` prints (102 rows) and fails closed: no table, no carry; a table lost mid-carry calls it off with the grips released. After changing the steps, `diff <(bend carry/steps.bend) <(python -m sim.steps)` must print nothing; `tests/test_steps.py` checks that and the failing closed. Keep both.
- Every step-to-step decision of the carry belongs in `carry/steps.bend`. `sim/carry.py` measures the yes/no facts, asks `watch` before it commands anything for the tick and the step's question after, and does what the answer says. Do not add a transition, a grip or a release in Python that the table did not answer.
- The laws say what follows from the facts, not that the facts are measured correctly. Thresholds, timers and the 22 degree lean test are Python in `sim/carry.py` and are not proven. Do not write "proven" about them.

## Lean

`lean/` holds Lean 4 and Mathlib proofs of the carry's arithmetic: how the load splits between the robots, the bound on the position-hold integrator, and what a passing lift check implies about the bar. Read `lean/README.md` before touching it.

- The proofs are about a mathematical model written by hand from `sim/carry.py` and `sim/g1sim.py`. Nothing reads the Python. After changing a constant or a formula there, change it in `lean/CarryProofs/Constants.lean` (or the model file) by hand and rerun the check.
- Never describe a Lean theorem as a fact about the code or the simulated physics. `lean/README.md`, "What this does not show", lists where the model and the code could differ.
- No `sorry`, `admit`, `native_decide` or new axioms; the check fails on them.
- `lean/.lake/` is build output and is gitignored.
