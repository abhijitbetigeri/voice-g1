"""Render the Voice G1 demo video frames from a recorded live take (see take.py).

The real page is loaded in headless Chrome with its sim socket replaced by a feeder, and with
its clock and animation frames driven by this script. Each output frame gets the recorded pose
for that instant of SIMULATION time, the status messages up to it, and the transcript and talk
button exactly as the live page showed them; then one screenshot. Machine stalls cannot drop
frames, and the robots move at the simulation's true speed.

Writes rec/frames/%05d.jpg (30 fps) and rec/timeline.json (for the audio).
usage: render.py <scratch dir> [first_frame last_frame]
"""
import asyncio, base64, bisect, json, os, pickle, subprocess, sys, time, urllib.request
import numpy as np
from websockets.asyncio.client import connect

S = sys.argv[1]; REC = f"{S}/rec"; FPS = 30
ONLY = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else None
os.makedirs(f"{REC}/frames", exist_ok=True)
ses = json.load(open(f"{REC}/session.json")); stream = pickle.load(open(f"{REC}/stream.pkl", "rb")); log = ses["log"]
texts = [(w, json.loads(m)) for w, m in stream if isinstance(m, str)]
hello = next(m for _, m in texts if m.get("type") == "hello")
status = [(w, m) for w, m in texts if m.get("type") == "status"]
poses = [(w, m) for w, m in stream if isinstance(m, bytes)]
aw = np.array([w for w, _ in status]); at = np.maximum.accumulate(np.array([m["t"] for _, m in status]))
sim_of = lambda w: float(np.interp(w, aw, at))                      # wall clock -> simulation clock
speak = next(e["t"] / 1000 for e in log if e["k"] == "mic" and e["v"].startswith("speaking"))
v0 = speak - 1.5                                                      # the video starts 1.5 s before the greeting
sim0 = sim_of(v0); tau = lambda w: sim_of(w) - sim0                   # wall clock -> video time
N = int((sim_of(ses["t_end"]) - sim0) * FPS)
pose_t = [sim_of(w) for w, _ in poses]; stat_t = [m["t"] for _, m in status]
ev = lambda k: [(tau(e["t"] / 1000), e["v"]) for e in log if e["k"] == k]
lines, mics, ends, cams = ev("line"), ev("mic"), ev("end"), ev("cam")
cam_t = cams[0][0] if cams else None
json.dump({"v0": v0, "sim0": sim0, "speak": speak, "frames": N, "fps": FPS, "aw": aw.tolist(), "at": at.tolist(),
           "radio": [t for t, v in lines if 'class="line radio"' in v]}, open(f"{REC}/timeline.json", "w"))
print(f"{N} frames = {N / FPS:.1f} s of video; {len(poses)} poses, {len(status)} status, {len(lines)} transcript lines", flush=True)

PORT = 9362
CH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
proc = subprocess.Popen([CH, "--headless=new", "--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", f"--remote-debugging-port={PORT}",
    "--window-size=1280,720", f"--user-data-dir={S}/prof-render", "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

FAKE_WS = """(() => { const Real = window.WebSocket;
  class Fake { constructor(url) { if (!/\\/ws$/.test(url)) return new Real(url); this.readyState = 1; window.__ws = this; } send() {} close() {} }
  window.WebSocket = Fake; })()"""
HARNESS = """(() => {
  const realRAF = window.requestAnimationFrame.bind(window); let now = performance.now(), q = [];
  performance.now = () => now;
  window.requestAnimationFrame = (cb) => { q.push(cb); return q.length; };
  const step = (dt) => { now += dt; const cbs = q; q = []; for (const cb of cbs) cb(now); };
  const bin = (b64) => { const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; };
  const L = document.getElementById('lines'), mic = document.getElementById('mic'), label = document.getElementById('mic-label'), end = document.getElementById('end');
  const st = document.createElement('style'); st.textContent = '#lines::-webkit-scrollbar { display: none }'; document.head.appendChild(st);
  let html = '', count = 0, camFrom = null;
  window.__frame = async (a) => {
    for (const s of a.texts) window.__ws.onmessage({ data: s });
    if (a.pose) window.__ws.onmessage({ data: bin(a.pose) });
    if (a.lines !== null) { html = a.lines; count = a.count; L.innerHTML = html; L.scrollTop = L.scrollHeight; }
    else if (L.childElementCount !== count) { L.innerHTML = html; L.scrollTop = L.scrollHeight; }   // drop lines the page added itself
    if (a.mic) { mic.className = a.mic[0]; label.textContent = a.mic[1]; }
    if (a.end !== null) end.hidden = a.end;
    if (a.cam !== null) { const { camera, controls } = window.voiceG1; if (!camFrom) camFrom = camera.position.clone().sub(controls.target);
      const k = Math.min(1, a.cam), e = k * k * (3 - 2 * k), th0 = Math.atan2(camFrom.x, camFrom.z), th = th0 + (Math.atan2(3.3, 3.3) - th0) * e;
      const y = camFrom.y + (1.15 - camFrom.y) * e, r0 = camFrom.length(), r = r0 + (Math.hypot(3.3, 1.15, 3.3) - r0) * e, h = Math.sqrt(Math.max(0.01, r * r - y * y));
      camera.position.set(controls.target.x + Math.sin(th) * h, controls.target.y + y, controls.target.z + Math.cos(th) * h); }
    document.getAnimations().forEach((an) => { an.pause(); an.currentTime = a.ms; });
    step(a.dt);
    if (a.wait) await new Promise((r) => realRAF(() => realRAF(r)));
    return 1;
  };
})()"""


async def main():
    tabs = None
    for _ in range(400):
        try: tabs = json.load(urllib.request.urlopen(f"http://localhost:{PORT}/json", timeout=2)); break
        except Exception: await asyncio.sleep(0.25)
    page = next(t for t in tabs if t["type"] == "page")
    async with connect(page["webSocketDebuggerUrl"], max_size=2**27) as ws:
        n = 0; errs = []
        async def call(method, **params):
            nonlocal n; n += 1; mid = n
            await ws.send(json.dumps({"id": mid, "method": method, "params": params}))
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), 120))
                if m.get("id") == mid: return m.get("result", m)
                if m.get("method") == "Runtime.exceptionThrown": errs.append(json.dumps(m["params"]["exceptionDetails"])[:300])
        async def js(expr):
            r = await call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
            if "exceptionDetails" in r: raise RuntimeError(json.dumps(r["exceptionDetails"])[:500])
            return r.get("result", {}).get("value")
        await call("Runtime.enable"); await call("Page.enable")
        await call("Page.addScriptToEvaluateOnNewDocument", source=FAKE_WS)
        await call("Emulation.setDeviceMetricsOverride", width=1280, height=720, deviceScaleFactor=1, mobile=False)
        await call("Page.navigate", url="http://localhost:8771/")
        for _ in range(300):
            if await js("!document.getElementById('loading') && !!(window.__ws && window.__ws.onmessage)"): break
            await asyncio.sleep(0.2)
        else: raise RuntimeError("page did not load")
        await js("window.__ws.onmessage({data: %s}); 1" % json.dumps(json.dumps(hello)))
        await js(HARNESS)
        si = pi = -1; n_lines = -1; cur_mic = cur_end = None

        async def frame(k, shoot=True):
            nonlocal si, pi, n_lines, cur_mic, cur_end
            t = k / FPS; T = sim0 + t
            j = bisect.bisect_right(stat_t, T) - 1
            feed = [json.dumps(status[i][1]) for i in range(si + 1, j + 1)]; si = max(si, j)
            p = max(0, bisect.bisect_right(pose_t, T) - 1)
            a = {"texts": feed, "pose": None, "lines": None, "count": 0, "mic": None, "end": None, "cam": None, "ms": t * 1000, "dt": 1000 / FPS, "wait": shoot}
            if p != pi: a["pose"] = base64.b64encode(poses[p][1]).decode(); pi = p
            shown = [v for tt, v in lines if tt <= t]
            if len(shown) != n_lines: n_lines = len(shown); a["lines"] = "".join(shown); a["count"] = len(shown)
            m = [v for tt, v in mics if tt <= t]; m = m[-1].split("|", 1) if m else ["", "Start talking"]
            if m != cur_mic: cur_mic = m; a["mic"] = m
            e = [v for tt, v in ends if tt <= t]; e = (e[-1] == "hidden") if e else True
            if e != cur_end: cur_end = e; a["end"] = e
            if cam_t is not None and t >= cam_t: a["cam"] = (t - cam_t) / 5.0
            await js("window.__frame(%s)" % json.dumps(a))
            if shoot:
                r = await call("Page.captureScreenshot", format="jpeg", quality=90, optimizeForSpeed=True)
                open(f"{REC}/frames/{k:05d}.jpg", "wb").write(base64.b64decode(r["data"]))

        first, last = ONLY if ONLY else (0, N - 1)
        t0 = time.time()
        for k in range(0, first): await frame(k, shoot=False)      # run up to the first wanted frame so the state is right
        for k in range(first, last + 1):
            await frame(k)
            if (k - first) % 300 == 299: print(f"  frame {k + 1}/{last + 1}  {(k - first + 1) / (time.time() - t0):.1f} frames/s", flush=True)
        print(f"rendered {last - first + 1} frames in {time.time() - t0:.0f} s | page errors: {errs[:3]}", flush=True)

try: asyncio.run(main())
finally: proc.terminate()
