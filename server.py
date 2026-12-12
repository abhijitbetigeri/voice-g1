"""Voice G1 server: real-time sim + viewer + voice-agent glue, on one port.

    ~/projects/newton-sandbox/.venv/bin/python server.py      # then open http://localhost:8770

HTTP (GET only):
  /                      the viewer (web/index.html) and static files
  /api/signed-url        a short-lived signed conversation URL for agent.json's voice agent
  /api/radio?line=NAME   Bravo's radio voice for one fixed line, mp3 (text-to-speech, cached)
WebSocket /ws:
  server -> client  binary: body poses, float32 (n_bodies x 7), 25 Hz
                    text:   {"type": "status", "robots": {...}, "cargo": {...}, "events": [...]} at 5 Hz
  client -> server  {"id": 1, "action": "walk", "robot": "alpha", "args": {...}}
                    (a walk's args: on_ice, speed, direction "forward" | "backward" | "back"; all optional)
                    -> {"type": "result", "id": 1, "ok": true, "message": "..."}
"""

from __future__ import annotations

import asyncio
import http
import json
import mimetypes
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.http11 import Response

from sim import g1sim
from sim.world import Runner, World

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
PORT = int(os.environ.get("PORT", "8770"))
RADIO_VOICE = "IKne3meq5aSn9XLyUdCD"  # Charlie: Bravo's voice, distinct from Mission Control
RADIO_LINES = {
    "copy": "Copy, Alpha. Bravo on my way.",
    "arrived": "Bravo in position. Walking with you.",
    "down": "Bravo here. I can't come right now.",
}


def env_key() -> str:
    k = os.environ.get("ELEVENLABS_API_KEY", "")
    if not k and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith("ELEVENLABS_API_KEY="):
                k = line.split("=", 1)[1].strip().strip("'\"")
    return k


KEY = env_key()
AGENT = json.loads((ROOT / "agent.json").read_text())["agent_id"] if (ROOT / "agent.json").exists() else None
_radio_cache: dict[str, bytes] = {}


def voice_api(path: str, body: dict | None = None) -> bytes:
    req = urllib.request.Request("https://api.elevenlabs.io" + path, data=json.dumps(body).encode() if body else None)
    req.add_header("xi-api-key", KEY)
    if body:
        req.add_header("content-type", "application/json")
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def radio(line: str) -> bytes:
    if line not in _radio_cache:
        _radio_cache[line] = voice_api(
            f"/v1/text-to-speech/{RADIO_VOICE}?output_format=mp3_44100_64",
            {"text": RADIO_LINES[line], "model_id": "eleven_flash_v2_5"},
        )
    return _radio_cache[line]


def respond(status: int, body: bytes, ctype: str) -> Response:
    h = Headers()
    h["Content-Type"] = ctype
    h["Content-Length"] = str(len(body))
    h["Cache-Control"] = "no-store"
    return Response(status, http.HTTPStatus(status).phrase, h, body)


def json_resp(obj, status=200) -> Response:
    return respond(status, json.dumps(obj).encode(), "application/json")


world = World()
clients: set = set()
# What the viewer needs to draw the cargo: the beam is one more body in the pose stream.
PROPS = {
    "beam": {"body": int(world.sim.beam_body), "hx": g1sim.BEAM_HX, "hy": g1sim.BEAM_HY, "hz": g1sim.BEAM_HZ},
    "posts": [{"x": x, "y": y, "h": g1sim.POST_H, "top": g1sim.RACK_TOP} for x, y in g1sim.post_positions()],
}


async def http_handler(connection, request):
    url = urllib.parse.urlparse(request.path)
    if url.path == "/ws":
        return None  # websocket handshake
    loop = asyncio.get_running_loop()
    if url.path == "/api/signed-url":
        if not KEY or not AGENT:
            return json_resp({"error": "no ELEVENLABS_API_KEY or agent.json; run setup_agent.py"}, 500)
        try:
            raw = await loop.run_in_executor(None, voice_api, f"/v1/convai/conversation/get-signed-url?agent_id={AGENT}")
            return respond(200, raw, "application/json")
        except Exception as e:
            return json_resp({"error": str(e)}, 502)
    if url.path == "/api/radio":
        line = urllib.parse.parse_qs(url.query).get("line", [""])[0]
        if line not in RADIO_LINES or not KEY:
            return json_resp({"error": "unknown line"}, 404)
        try:
            return respond(200, await loop.run_in_executor(None, radio, line), "audio/mpeg")
        except Exception as e:
            return json_resp({"error": str(e)}, 502)
    rel = "index.html" if url.path in ("", "/") else url.path.lstrip("/")
    f = (WEB / rel).resolve()
    if WEB not in f.parents or not f.is_file():
        return respond(404, b"not found", "text/plain")
    ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
    return respond(200, f.read_bytes(), ctype)


def robot_name(value, default: str) -> str | None:
    """A robot's name as the world spells it: lower case, nothing around it. Names are put
    into that form here, once, so that a default worked out from one ("the other robot")
    is worked out from the name the world will see. `default` if no name was given (absent,
    null or empty). None if what was given is not text at all (a number, a list): that is
    refused, not guessed at."""
    if value is None or value == "":
        return default
    return value.strip().lower() if isinstance(value, str) else None


def run_command(msg) -> dict:
    """One message from a client: {ok, message}. It must not raise, whatever a client
    sends: what is not understood is refused, and a refusal has changed nothing. A bad
    argument is refused, never repaired into something the client did not ask for; the
    arguments checked by the world itself are the walking speed and the walking direction,
    which are handed on exactly as the client wrote them (World.command)."""
    if not isinstance(msg, dict):
        return {"ok": False, "message": 'A command is a JSON object such as {"action": "walk", "robot": "alpha"}.'}
    action = msg.get("action", "")
    args = msg.get("args")
    if args is None:
        args = {}
    elif not isinstance(args, dict):
        return {"ok": False, "message": '"args" must be a JSON object such as {"speed": 0.5}, or be left out.'}
    if action == "status":
        return {"ok": True, "message": world.describe()}
    if action == "reset":
        world.reset()
        return {"ok": True, "message": "Scene reset. Both robots are back at the start."}
    if action == "carry":
        return world.carry()
    if action in ("walk", "stop", "fall", "get_up", "call"):
        robot = robot_name(msg.get("robot"), "alpha")
        if robot is None:
            return {"ok": False, "message": "The robot must be named in text: alpha or bravo."}
        if action == "walk":
            return world.command(robot, "walk", surface="ice" if args.get("on_ice") else "", speed=args.get("speed"), direction=args.get("direction"))
        if action in ("stop", "fall"):
            return world.command(robot, action)
        if action == "get_up":
            return world.command(robot, "get_up", then_walk=bool(args.get("then_walk")))
        target = robot_name(args.get("target"), "bravo" if robot == "alpha" else "alpha")
        if target is None:
            return {"ok": False, "message": "The robot to call must be named in text: alpha or bravo."}
        together = bool(args.get("walk_together", True))
        # A walking caller stops to wait, so the other robot can catch up. That is a
        # separate gated "stop", not a side effect of the call, and the world carries it
        # out only if the call itself is accepted (stop_first): a refused call leaves the
        # caller walking.
        return world.command(robot, "call", target=target, then_walk_together=together, stop_first=together)
    return {"ok": False, "message": f"unknown action '{action[:40]}'" if isinstance(action, str) else "unknown action: an action is named in text"}


async def ws_handler(ws):
    clients.add(ws)
    loop = asyncio.get_running_loop()
    try:
        await ws.send(json.dumps({"type": "hello", "names": ["alpha", "bravo"], "props": PROPS}))
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except (ValueError, RecursionError):  # not JSON, or nested too deep to read
                continue
            mid = msg.get("id") if isinstance(msg, dict) else None
            # Every message that parsed is answered, and no message ends the connection.
            # run_command is written not to raise; if it does all the same (a bug), the
            # client is told the command failed instead of being cut off mid-conversation.
            try:
                res = await loop.run_in_executor(None, run_command, msg)
                out = json.dumps({"type": "result", "id": mid, **res})
            except Exception as e:  # noqa: BLE001
                print(f"COMMAND FAILED: {type(e).__name__}: {e}", flush=True)
                mid = mid if isinstance(mid, (str, int, float)) else None
                out = json.dumps({"type": "result", "id": mid, "ok": False, "message": f"The server could not carry that out ({type(e).__name__}). Check the robots before going on."})
            await ws.send(out)
    finally:
        clients.discard(ws)


async def broadcast():
    n = 0
    last_seq = 0
    while True:
        await asyncio.sleep(0.028)
        if not clients:
            continue
        frame = world.frame().tobytes()
        payloads = [frame]
        n += 1
        if n % 5 == 0:
            new = [e for e in world.events if e["seq"] > last_seq]
            if new:
                last_seq = new[-1]["seq"]
            payloads.append(json.dumps({"type": "status", "robots": world.status(), "cargo": world.cargo(), "events": new, "t": round(world.t, 3)}))
        for ws in list(clients):
            for p in payloads:
                try:
                    await ws.send(p)
                except Exception:
                    clients.discard(ws)
                    break


async def main():
    Runner(world).start()
    async with serve(ws_handler, "127.0.0.1", PORT, process_request=http_handler, max_size=2**20):
        print(f"Voice G1 at http://localhost:{PORT}  (agent {AGENT or 'NOT SET UP'})", flush=True)
        await broadcast()


if __name__ == "__main__":
    if not KEY:
        print("warning: no ELEVENLABS_API_KEY; voice will not connect, buttons still work", file=sys.stderr)
    asyncio.run(main())
