"""Does the voice agent call the right tool for each demo request?

    python3 tests/test_agent_tools.py

Uses the voice platform's agent tests (POST /v1/convai/agent-testing/create, then
/v1/convai/agents/{id}/run-tests): each test is a chat history ending in a user
line, plus the tool and parameters the real agent (its prompt, LLM, tool
definitions) must call next. No audio, no simulator. Test ids are kept in
agent.json so reruns update the same tests. Spends a little LLM credit per run.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = next(l.split("=", 1)[1].strip().strip("'\"") for l in (ROOT / ".env").read_text().splitlines() if l.startswith("ELEVENLABS_API_KEY="))
STATE = json.loads((ROOT / "agent.json").read_text())
AGENT, TOOLS = STATE["agent_id"], STATE["tools"]


def u(msg):
    return {"role": "user", "message": msg, "time_in_call_secs": 0}


def a(msg):
    return {"role": "agent", "message": msg, "time_in_call_secs": 0}


CASES = [
    ("a walk on ice", [u("Alpha, walk on the ice.")], "walk", {"robot": "alpha", "on_ice": True}),
    ("b fall", [u("Alpha, walk on the ice."), a("Alpha is walking onto the ice."), u("Now fall down.")], "fall", {"robot": "alpha"}),
    ("c get up and walk", [u("Alpha, fall down."), a("Alpha is down."), u("Get up and walk again.")], "get_up", {"robot": "alpha", "then_walk": True}),
    ("d call bravo and walk", [u("Call Bravo over and walk together.")], "call_robot", {"caller": "alpha", "target": "bravo", "walk_together": True}),
    ("bravo stop", [u("Bravo, stop.")], "stop", {"robot": "bravo"}),
    ("e carry the beam", [u("Call Bravo over and walk together."), a("Alpha called Bravo. They are walking together."), u("Now pick up that big beam together and carry it to the other rack.")], "carry_beam", {}),
    # which way to walk: "backward" is in reverse, "back" is turned around
    ("walk backwards", [u("Alpha, walk backwards.")], "walk", {"robot": "alpha", "direction": "backward"}),
    ("go back", [u("Alpha, walk on the ice."), a("Alpha is walking onto the ice."), u("Now go back.")], "walk", {"robot": "alpha", "direction": "back"}),
    ("turn around and walk back to the start", [u("Alpha, walk on the ice."), a("Alpha is walking onto the ice."), u("Turn around and walk back to the start.")], "walk", {"robot": "alpha", "direction": "back"}),
    ("bravo back up a bit", [u("Back up a bit, Bravo.")], "walk", {"robot": "bravo", "direction": "backward"}),
    ("step back", [u("Alpha, stop."), a("Alpha stopped."), u("Step back a little.")], "walk", {"robot": "alpha", "direction": "backward"}),
    ("bravo come back", [u("Bravo, walk on the ice."), a("Bravo is walking onto the ice."), u("Bravo, come back.")], "walk", {"robot": "bravo", "direction": "back"}),
]


def call(method, path, body=None):
    req = urllib.request.Request("https://api.elevenlabs.io" + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("xi-api-key", KEY)
    req.add_header("content-type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            txt = r.read().decode()
            return json.loads(txt) if txt else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path} -> {e.code}: {e.read().decode()[:1500]}")


def spec(name, history, tool, args):
    return {
        "type": "tool",
        "name": f"voice-g1: {name}",
        "chat_history": history,
        "tool_call_parameters": {
            "referenced_tool": {"id": TOOLS[tool], "type": "client"},
            "parameters": [{"path": k, "eval": {"type": "exact", "expected_value": json.dumps(v) if isinstance(v, bool) else str(v)}} for k, v in args.items()],
        },
    }


tests = STATE.setdefault("tests", {})
for name, history, tool, args in CASES:
    body = spec(name, history, tool, args)
    if name in tests:
        call("PUT", f"/v1/convai/agent-testing/{tests[name]}", body)
    else:
        tests[name] = call("POST", "/v1/convai/agent-testing/create", body)["id"]
(ROOT / "agent.json").write_text(json.dumps(STATE, indent=2))

run = call("POST", f"/v1/convai/agents/{AGENT}/run-tests", {"tests": [{"test_id": i} for i in tests.values()]})
rid = run.get("id") or run.get("test_invocation_id")
for _ in range(90):
    res = call("GET", f"/v1/convai/test-invocations/{rid}")
    runs = res.get("test_runs", [])
    if runs and all(r.get("status") not in ("pending", "running") for r in runs):
        break
    time.sleep(2)
by_id = {v: k for k, v in tests.items()}
bad = 0
for r in runs:
    ok = r.get("status") == "passed"
    bad += not ok
    calls = [(c.get("tool_name"), c.get("params_as_json")) for t in (r.get("agent_responses") or []) for c in (t.get("tool_calls") or [])]
    why = ((r.get("condition_result") or {}).get("rationale") or {})
    print("PASS" if ok else "FAIL", by_id.get(r.get("test_id"), r.get("test_id")), "->", calls, "" if ok else json.dumps(why)[:300])
sys.exit(1 if bad or not runs else 0)
