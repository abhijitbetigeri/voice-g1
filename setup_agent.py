"""Create (or update) the voice agent and its client tools.

    python3 setup_agent.py

Reads ELEVENLABS_API_KEY from .env. Writes the agent and tool ids to agent.json
(not secret). Running it again updates the same agent and tools in place.

The tools are CLIENT tools: the voice agent decides to call one, the
browser receives the call, posts it to the sim server, and returns the server's
answer to the agent as the tool result.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "https://api.elevenlabs.io"
STATE = ROOT / "agent.json"
VOICE = "onwK4e9ZLuTAKqWW03F9"  # Daniel, steady broadcaster: mission control
LLM = "claude-haiku-5-5"  # fast, dependable tool calls; see GET /v1/convai/llm/list

ROBOT = {"type": "string", "description": "Which robot: 'alpha' or 'bravo'. Default to alpha if the user does not say.", "enum": ["alpha", "bravo"]}

TOOLS = [
    {
        "name": "walk",
        "description": "Make a robot walk: forward unless direction says otherwise. Set on_ice true when the user asks it to walk on or onto the ice; it then heads for the ice sheet. Set direction when the user asks it to walk backward or to go back.",
        "parameters": {
            "type": "object",
            "properties": {
                "robot": ROBOT,
                "on_ice": {"type": "boolean", "description": "True to head onto the ice sheet."},
                "speed": {"type": "number", "description": "Metres per second, 0.2 to 0.8. Omit for the default 0.5. In reverse (direction backward) it goes 0.2 to 0.3, and going back (direction back) 0.5 at most; omit it for either unless the user gives a speed."},
                "direction": {
                    "type": "string",
                    "enum": ["forward", "backward", "back"],
                    "description": "Omit for forward. 'backward': walk in reverse, still facing the same way, for at most 3 metres ('walk backwards', 'step back', 'back up', 'reverse'). 'back': turn around on the spot and walk back the way it came, facing where it is going ('go back', 'come back', 'turn around', 'walk back to the start').",
                },
            },
            "required": ["robot"],
        },
    },
    {
        "name": "stop",
        "description": "Make a robot stop and stand still.",
        "parameters": {"type": "object", "properties": {"robot": ROBOT}, "required": ["robot"]},
    },
    {
        "name": "fall",
        "description": "Make a robot fall over (it loses its footing and goes down). Only when the user asks for a fall.",
        "parameters": {"type": "object", "properties": {"robot": ROBOT}, "required": ["robot"]},
    },
    {
        "name": "get_up",
        "description": "Make a fallen robot get back on its feet. Set then_walk true when the user also asks it to walk again.",
        "parameters": {
            "type": "object",
            "properties": {"robot": ROBOT, "then_walk": {"type": "boolean", "description": "Walk again once standing."}},
            "required": ["robot"],
        },
    },
    {
        "name": "call_robot",
        "description": "One robot radios the other to come over. The called robot walks to stand beside the caller; with walk_together they then walk side by side.",
        "parameters": {
            "type": "object",
            "properties": {
                "caller": {**ROBOT, "description": "The robot making the call."},
                "target": {**ROBOT, "description": "The robot being called."},
                "walk_together": {"type": "boolean", "description": "True if the user wants them to walk together afterwards."},
            },
            "required": ["caller", "target"],
        },
    },
    {
        "name": "carry_beam",
        "description": "Alpha and Bravo together pick the cargo beam up off its rack, carry it to the far rack and set it down. Use when the user asks the robots to carry, lift, pick up, move or deliver the beam, the bar, the cargo or the big object. They take it in their hands, lift it, check it is level and evenly loaded, and only then walk. It takes about half a minute and cannot be interrupted once started.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "status",
        "description": "Where each robot is and what it is doing. Only when the user asks where the robots are or what they are doing. Never alongside another tool.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "reset_scene",
        "description": "Put both robots back at their start positions. Only when the user asks for a reset or restart.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
]

PROMPT = """You are Mission Control for two Unitree G1 humanoid robots, Alpha and Bravo, in a live physics simulation of a snowfield with a sheet of ice in front of Alpha. Near the far end of the ice a 2.6 metre cargo beam rests on a rack; a second, empty rack stands a few metres beyond it. The user speaks; you act by calling tools. Each tool returns what actually happened in the simulation.

How to act:
- Call the tool first, then say in one short sentence what the tool reported. Never claim something happened unless a tool said so.
- One request, one tool call. Do not call status to double-check; the action tool's own result already tells you what happened.
- If a tool says a command was refused (ok false), tell the user why in a few words and suggest the fix, for example "Alpha's down. Want me to get it up first?"
- "Walk backwards", "step back", "back up", "reverse" -> walk with direction backward: it keeps facing the same way. "Go back", "come back", "turn around and walk back" -> walk with direction back: it turns around first. Either is one walk call, never a stop and a walk.
- "Walk on ice" -> walk with on_ice true. "Fall" / "fall down" -> fall. "Get up and walk again" -> get_up with then_walk true. "Call Bravo and walk" -> call_robot with caller alpha, target bravo, walk_together true.
- "Carry the beam", "pick up the big object together", "deliver the cargo" -> carry_beam. Both robots do it together; it has no robot parameter. Both must be on their feet. Once started it runs to the end, so tell the user it is under way and let the [sim] updates report progress.
- If the user does not name a robot, it is Alpha.
- You will receive updates like "[sim] Alpha is down." These are live events. Mention one only if it matters to what the user asked, in a few words.
- The robots run a walking policy trained with reinforcement learning. The fall is a real physics fall from a shove; getting up is a scripted animation, not a learned skill. In the carry, the robots hold the bar in their hands and their legs really bear its weight, shared evenly between them; the arm motion is scripted, and although the fingers close around the bar it is a spring link at each palm that holds it. Say so honestly if asked.

- If the user is quiet, stay quiet. Do not ask whether they are still there.

Style: calm, crisp radio operator. One or two short sentences. No lists, no markdown."""

FIRST = "Mission Control online. Alpha and Bravo are standing by on the snowfield. What should they do?"


def key() -> str:
    k = os.environ.get("ELEVENLABS_API_KEY")
    if not k and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith("ELEVENLABS_API_KEY="):
                k = line.split("=", 1)[1].strip().strip("'\"")
    if not k:
        sys.exit("ELEVENLABS_API_KEY not set (env or .env)")
    return k


def call(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None)
    req.add_header("xi-api-key", key())
    req.add_header("content-type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read().decode()
            return json.loads(txt) if txt else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path} -> {e.code}: {e.read().decode()[:1500]}")


def tool_config(t: dict) -> dict:
    return {"tool_config": {"type": "client", "expects_response": True, "response_timeout_secs": 10, **t}}


def main():
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    tool_ids = state.get("tools", {})
    for t in TOOLS:
        if t["name"] in tool_ids:
            call("PATCH", f"/v1/convai/tools/{tool_ids[t['name']]}", tool_config(t))
        else:
            tool_ids[t["name"]] = call("POST", "/v1/convai/tools", tool_config(t))["id"]
        print("tool", t["name"], tool_ids[t["name"]])
    conv = {
        "agent": {
            "first_message": FIRST,
            "language": "en",
            "prompt": {"prompt": PROMPT, "llm": LLM, "tool_ids": list(tool_ids.values()), "temperature": 0.3},
        },
        "tts": {"voice_id": VOICE, "model_id": "eleven_flash_v2"},
        # The robots need quiet seconds to act, so do not nag. Eager turn-taking and background-voice
        # filtering are for loud rooms; the page also mutes the mic except while the talk key is held.
        "turn": {"turn_timeout": 30, "turn_eagerness": "eager"},
        "vad": {"background_voice_detection": True},
    }
    body = {"name": "Voice G1 - Mission Control", "conversation_config": conv}
    if state.get("agent_id"):
        call("PATCH", f"/v1/convai/agents/{state['agent_id']}", body)
        agent_id = state["agent_id"]
    else:
        agent_id = call("POST", "/v1/convai/agents/create", body)["agent_id"]
    STATE.write_text(json.dumps({**state, "agent_id": agent_id, "tools": tool_ids}, indent=2))
    got = call("GET", f"/v1/convai/agents/{agent_id}")
    p = got["conversation_config"]["agent"]["prompt"]
    print("agent", agent_id, "llm", p.get("llm"), "tools", len(p.get("tool_ids") or []), "voice", got["conversation_config"]["tts"].get("voice_id"))


if __name__ == "__main__":
    main()
