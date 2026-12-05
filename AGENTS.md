# Voice G1

Two simulated Unitree G1 humanoids driven by a voice agent. Read `README.md` first.

- Run everything with the Newton venv: `~/projects/newton-sandbox/.venv/bin/python` (newton 1.8.0, warp 1.19.0). It is not this repo's venv and nothing should be installed into it.
- `sim/vendor/` is copied from `himalaya-hack/newton_track` (commit b58b212). Do not edit it here; change `sim/world.py`.
- `.env` holds the voice platform's API key (`ELEVENLABS_API_KEY`) and is gitignored. `agent.json` holds the ids of your own agent, tools and tests; it is gitignored too, and `run.sh` recreates it.
- After changing behaviour, run `python -m tests.test_scenarios <seed>` on a seed you have not used, and `python3 tests/test_agent_tools.py` after changing the agent prompt or tools.
- The get-up is a keyframed animation, not a learned skill. Do not describe it as anything else.

## Bend

Agent logic that must not break is written in Bend and kept honest by proof. Here that is the command gate: which spoken command a robot may take in which mode (`gate/gate.bend`).

When using Bend:
- run `bend guide` to learn it
- use `LAWS.bend` to keep important rules
- run `bend PROOF.bend` before committing
- parallelize heavy pure computation; decision logic rarely needs it

- `LAWS.bend` is the person's file. Never edit a law to make a proof pass; change the code or the proof, or stop and ask.
- State a new rule as a law first, then write the code that satisfies it.
- If `bend` is not on PATH, use `~/.bend/bin/bend`.
- `sim/gate.py` loads the table `bend gate/gate.bend` prints. After changing the gate, check `diff <(bend gate/gate.bend) <(python3 -m sim.gate)` prints nothing.
