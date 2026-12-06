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


def run_command(msg: dict) -> dict:
    action = msg.get("action", "")
    args = msg.get("args") or {}
    robot = msg.get("robot") or "alpha"
    if action == "status":
        return {"ok": True, "message": world.describe()}
    if action == "reset":
        world.reset()
        return {"ok": True, "message": "Scene reset. Both robots are back at the start."}
    if action == "walk":
        return world.command(robot, "walk", surface="ice" if args.get("on_ice") else "", speed=args.get("speed"))
    if action in ("stop", "fall"):
        return world.command(robot, action)
    if action == "get_up":
        return world.command(robot, "get_up", then_walk=bool(args.get("then_walk")))
    if action == "carry":
        return world.carry()
    if action == "call":
        caller, target = robot, args.get("target") or ("bravo" if robot == "alpha" else "alpha")
        together = bool(args.get("walk_together", True))
        notes = []
        # A walking caller stops to wait, so the other robot can catch up. That is a
        # separate gated "stop", not a side effect of the call.
        if together and world.status().get(caller, {}).get("mode") == "walking":
            notes.append(world.command(caller, "stop")["message"])
        res = world.command(caller, "call", target=target, then_walk_together=together)
        res["message"] = " ".join(notes + [res["message"]])
        return res
    return {"ok": False, "message": f"unknown action '{action}'"}


async def ws_handler(ws):
    clients.add(ws)
    try:
        await ws.send(json.dumps({"type": "hello", "names": ["alpha", "bravo"], "props": PROPS}))
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            res = await asyncio.get_running_loop().run_in_executor(None, run_command, msg)
            await ws.send(json.dumps({"type": "result", "id": msg.get("id"), **res}))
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
