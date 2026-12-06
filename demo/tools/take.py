"""Live take for the Voice G1 demo, without screen capture.

Drives the real page with a fake microphone (the spoken commands), and records what is needed
to render the video afterwards: every message the sim server streamed (poses + status) with
its wall-clock time, and every change to the transcript and the talk button in the page.
"""
import asyncio, json, os, pickle, shutil, subprocess, sys, time, urllib.request
from websockets.asyncio.client import connect

S = sys.argv[1]
OUT = f"{S}/rec"; shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
MARKS = json.load(open(f"{S}/demo_marks.json"))
PORT, SIM = 9361, "localhost:8771"
CH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
proc = subprocess.Popen([CH, "--headless=new", "--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", f"--remote-debugging-port={PORT}",
    "--window-size=1280,720", f"--user-data-dir={S}/prof-rec", "--no-first-run", "--autoplay-policy=no-user-gesture-required",
    "--disable-features=AudioServiceSandbox,AudioServiceOutOfProcess", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
    f"--use-file-for-fake-audio-capture={S}/demo_mic48.wav%noloop", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
STREAM = []  # (wall clock, message) for everything the sim server sent


async def reset_scene():
    async with connect(f"ws://{SIM}/ws", max_size=2**22) as ws:
        await ws.send(json.dumps({"id": 1, "action": "reset"}))
        while True:
            m = await ws.recv()
            if not isinstance(m, bytes) and json.loads(m).get("type") == "result": return


async def tap():
    async with connect(f"ws://{SIM}/ws", max_size=2**22) as ws:
        async for m in ws:
            STREAM.append((time.time(), m))


async def main():
    await reset_scene()
    tapper = asyncio.create_task(tap())
    tabs = None
    for _ in range(400):
        try: tabs = json.load(urllib.request.urlopen(f"http://localhost:{PORT}/json", timeout=2)); break
        except Exception: await asyncio.sleep(0.25)
    page = next(t for t in tabs if t["type"] == "page")
    async with connect(page["webSocketDebuggerUrl"], max_size=2**27) as ws:
        pending, n = {}, 0
        async def send(method, **params):
            nonlocal n; n += 1; fut = asyncio.get_running_loop().create_future(); pending[n] = fut
            await ws.send(json.dumps({"id": n, "method": method, "params": params}))
            return await asyncio.wait_for(fut, 40)
        async def reader():
            async for raw in ws:
                m = json.loads(raw)
                if "id" in m and m["id"] in pending: pending.pop(m["id"]).set_result(m.get("result", m))
        rt = asyncio.create_task(reader())
        async def js(expr):
            r = await send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
            return r.get("result", {}).get("value")
        await send("Page.enable")
        await send("Emulation.setDeviceMetricsOverride", width=1280, height=720, deviceScaleFactor=1, mobile=False)
        await send("Page.navigate", url=f"http://{SIM}/")
        for _ in range(150):
            if await js("!document.getElementById('loading')"): break
            await asyncio.sleep(0.2)
        await asyncio.sleep(2.0)
        await js("""(() => { window.__log = [];
          const push = (k, v) => window.__log.push({t: Date.now(), k, v});
          const mic = document.getElementById('mic'), end = document.getElementById('end');
          let lastMic = '';
          new MutationObserver(() => { const v = mic.className + '|' + document.getElementById('mic-label').textContent; if (v !== lastMic) { lastMic = v; push('mic', v); } })
            .observe(mic, {subtree: true, childList: true, characterData: true, attributes: true});
          new MutationObserver(() => push('end', end.hidden ? 'hidden' : 'shown')).observe(end, {attributes: true});
          new MutationObserver((ms) => ms.forEach(m => m.addedNodes.forEach(nd => push('line', nd.outerHTML)))).observe(document.getElementById('lines'), {childList: true});
          const gum = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
          navigator.mediaDevices.getUserMedia = async (c) => { const st = await gum(c); if (!window.__micStart) { window.__micStart = Date.now(); push('micopen', '');
            for (const m of window.__marks) {
              setTimeout(() => { window.ptt(true); push('key', 'down'); }, (m.t - 0.45) * 1000);
              setTimeout(() => { window.ptt(false); push('key', 'up'); }, (m.t + m.dur + 0.45) * 1000);
            }
            const last = window.__marks[window.__marks.length - 1];
            setTimeout(() => push('cam', 'front'), (last.t + last.dur + 1.2) * 1000);
            window.__lastKey = Date.now() + (last.t + last.dur + 0.5) * 1000;
          } return st; };
        })()""")
        await js("window.__marks = " + json.dumps(MARKS))
        await asyncio.sleep(1.0)
        await js("document.getElementById('mic').click()")
        t_click = time.time()
        mic_start = None
        for _ in range(400):
            mic_start = await js("window.__micStart || 0")
            if mic_start: break
            await asyncio.sleep(0.05)
        print(f"mic opened {mic_start / 1000 - t_click:.2f}s after the click", flush=True)
        done_at = None
        while True:
            now = time.time() - t_click
            spoken = await js("Date.now() > window.__lastKey")
            if done_at is None and spoken and await js("[...document.querySelectorAll('#lines .line')].some(l => l.textContent.includes('on the far rack') || l.textContent.includes('carry is off') || l.textContent.includes('did not stay'))"):
                done_at = now + 5.0; print(f"[{now:5.1f}s] carry finished", flush=True)
            if (done_at and now >= done_at) or now > 235: break
            await asyncio.sleep(1.0)
        t_end = time.time()
        await js("document.getElementById('end') && document.getElementById('end').click()")
        await asyncio.sleep(1.5)
        log = json.loads(await js("JSON.stringify(window.__log)"))
        tapper.cancel()
        json.dump({"t_click": t_click, "t_end": t_end, "mic_start": mic_start / 1000, "log": log}, open(f"{OUT}/session.json", "w"))
        pickle.dump(STREAM, open(f"{OUT}/stream.pkl", "wb"))
        import re
        for e in log:
            if e["k"] in ("line", "cam"): print(f"  {e['t'] / 1000 - t_click:6.2f}s {e['k']:5} {re.sub('<[^>]+>', ' ', e['v'])[:110]}")
        st = [(w, json.loads(m)["t"]) for w, m in STREAM if isinstance(m, str) and '"status"' in m]
        print(f"stream: {sum(isinstance(m, bytes) for _, m in STREAM)} pose frames, {len(st)} status; sim speed overall {(st[-1][1] - st[0][1]) / (st[-1][0] - st[0][0]):.2f}")
        rt.cancel()

try: asyncio.run(asyncio.wait_for(main(), 340))
finally: proc.terminate()
