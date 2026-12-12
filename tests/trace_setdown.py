"""Trace the end of the walk and the set-down of the two-robot carry. It only reads.

Why: 17 of 264 measured carries failed at the far rack and 24 carried the bar 137 to 228 mm
past it (docs-internal/envelope-results.md, sections 8 and 9). This script records, for one
carry, what is needed to say why and to compare a change against the code before it:

    python -m tests.trace_setdown run  <seed> fast|normal   # one carry, as tests/test_carry.py starts it
    python -m tests.trace_setdown scen <seed>               # tests.test_scenarios <seed>, its carry observed
    python3 tests/trace_setdown.py table <log> [<log> ...]  # tables from job logs (stdlib only)

Run it in the cloud (cloud/setdown.sh), never on the 8 GB Mac. `table` needs no simulator.

The observer wraps `CarryTask.tick` and `World.tick`, reads the simulator's state before the
task's tick (the state the tick decides on) and the task's own numbers after it, and passes
everything through untouched. Nothing is commanded and nothing is written to the simulator.

Printed lines:
  SD   one JSON object per carry: outcome, the lift, the plan, the end of the walk, the
       set-down, the release, what the monitor recorded
  FIN  where the bar and the robots are 100 ticks after the carry ended
  T    per tick, for a carry that failed or took the bar more than 100 mm past the rack (or
       every carry with TRACE_ALL=1): from 100 ticks before the walk ended to the end of
       the carry; every tick up to 150 ticks into lower, then every fifth. Fields (whole
       numbers; dmm = tenths of a millimetre):
         seed world-tick step n
         dx    bar centre x minus the far rack's x, dmm (+ is past the rack)
         up    bar centre above its resting height, dmm
         roll  bar's roll about its long axis, mdeg (signed, sim.beam_roll)
         tilt  bar's long axis from level, mdeg (signed)
         load  what the four hands carry, tenths of a newton
         r0 r1 each robot's x minus (far rack x - X_REACH), dmm: 0 puts its reach over the rack
         v0 v1 each robot's forward speed, mm/s (position difference over the last 5 ticks)
         c0 c1 forward speed commanded this tick, mm/s
         i0 i1 forward integrator of the position hold, 1e-4
         hx xr xe  hold_x, x_ref, x_end minus (far rack x - X_REACH), dmm
         h0 h1 each robot's hands (mean of its two grasp points) x minus the far rack's x, dmm
         zd    the height the hands are asked to hold the bar at, above its resting height, dmm
         p0 p1 each robot's forward pitch, mdeg
         then the readings the step's question was asked with this tick, as name=value
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections import deque
from pathlib import Path

FAST_STARTS = "7.6,0,0;7.6,1,0"
MAX_TICKS = 50 * 175
POST_TICKS = 100
BEFORE = 100  # ticks of the walk kept before it ends
DENSE = 150  # ticks of lower traced one by one


def emit(tag: str, obj: dict):
    print(tag + " " + json.dumps(obj, separators=(",", ":"), sort_keys=True), flush=True)


def ir(v: float, k: float = 1e4) -> int:
    return int(round(float(v) * k))


def observe(seed: int, start: str):  # noqa: PLR0915
    """Wrap CarryTask.tick and World.tick. Returns nothing; prints SD, T and FIN lines."""
    import numpy as np  # noqa: PLC0415

    import sim.carry as carry  # noqa: PLC0415
    import sim.g1sim as g1  # noqa: PLC0415
    import sim.world as world  # noqa: PLC0415

    drop, pick, reach = g1.DROP_X, g1.PICK_X, carry.X_REACH
    stand = drop - reach  # a robot standing here has its reach over the far rack
    tick0, wtick0 = carry.CarryTask.tick, world.World.tick
    st: dict = {"ring": deque(maxlen=BEFORE), "rows": [], "keep": False, "hist": {}, "sd": None, "post": None, "lift_rows": deque(maxlen=3), "walk": []}

    def state(task) -> dict:
        w, sim = task.w, task.w.sim
        bar = sim.beam_pose()[0]
        a, b = task.robots
        row = {
            "wt": round(w.t * 50), "ph": task.phase, "n": task.n + 1,  # n: this tick's count in its step, as the table is asked with it
            "dx": float(bar[0]) - drop, "bx": float(bar[0]), "by": float(bar[1]), "up": float(bar[2]) - task.rest_z,
            "roll": math.degrees(sim.beam_roll()), "tilt": math.degrees(sim.beam_tilt()),
            "load": float(sum(map(sum, sim.loads()))),
            "x": [float(sim.pose(r)[0]) for r in (a, b)],
            "y": [float(sim.pose(r)[1]) for r in (a, b)],
            "pitch": [math.degrees(sim.pitch(r)) for r in (a, b)],
            "hand": [float(np.mean(sim.grasp_points(r)[:, 0])) for r in (a, b)],
        }  # fmt: skip
        hist = st["hist"].setdefault("x", deque(maxlen=6))
        hist.append(row["x"])
        row["v"] = [(hist[-1][i] - hist[0][i]) / (0.02 * (len(hist) - 1)) if len(hist) > 1 else 0.0 for i in (0, 1)]
        return row

    def after(task, row: dict):
        w = task.w
        a, b = task.robots
        row["cmd"] = [float(w.cmd[r][0]) if np.ndim(w.cmd[r]) else 0.0 for r in (a, b)]
        row["ix"] = [float(task.ix[r]) for r in (a, b)]
        row["hold_x"], row["x_ref"], row["x_end"], row["zd"] = float(task.hold_x), float(task.x_ref), float(task.x_end), float(task.zd) - task.rest_z
        asked = task.asked or ("", {})
        row["q"], row["asked"] = asked[0], dict(asked[1])
        row["to"] = task.phase
        row["done"] = task.done

    def tline(row: dict) -> str:
        f = [seed, row["wt"], row["ph"], row["n"], ir(row["dx"]), ir(row["up"]), ir(row["roll"], 1e3), ir(row["tilt"], 1e3), ir(row["load"], 10),
             ir(row["x"][0] - stand), ir(row["x"][1] - stand), ir(row["v"][0], 1e3), ir(row["v"][1], 1e3), ir(row["cmd"][0], 1e3), ir(row["cmd"][1], 1e3),
             ir(row["ix"][0]), ir(row["ix"][1]), ir(row["hold_x"] - stand), ir(row["x_ref"] - stand), ir(row["x_end"] - stand),
             ir(row["hand"][0] - drop), ir(row["hand"][1] - drop), ir(row["zd"]), ir(row["pitch"][0], 1e3), ir(row["pitch"][1], 1e3)]  # fmt: skip
        own = " ".join(f"{k}={v}" for k, v in row["asked"].items() if k != "ticks") if row["q"] == row["ph"] else f"q={row['q']}"
        return "T " + " ".join(str(v) for v in f) + " " + own

    def at(row: dict | None, ref: float | None = None) -> dict | None:
        """A row as the summary shows it: positions in dmm, the robots against `ref` (default: where the reach is over the rack)."""
        if row is None:
            return None
        base = stand if ref is None else ref
        return {
            "wt": row["wt"], "n": row["n"], "dx": ir(row["dx"]), "up": ir(row["up"]), "roll": ir(row["roll"], 1e3), "tilt": ir(row["tilt"], 1e3),
            "load": ir(row["load"], 1e3), "r": [ir(x - base) for x in row["x"]], "v": [ir(v, 1e3) for v in row["v"]], "cmd": [ir(c, 1e3) for c in row["cmd"]],
            "ix": [ir(i) for i in row["ix"]], "lead": ir(row["bx"] - (0.5 * sum(row["x"]) + reach)), "hand": [ir(h - row["bx"]) for h in row["hand"]],
            "pitch": [ir(p, 1e3) for p in row["pitch"]],
        }  # fmt: skip

    def tick(self, dt):  # noqa: PLR0912, PLR0915
        if self.done:
            return tick0(self, dt)
        row = state(self)
        out = tick0(self, dt)
        after(self, row)
        sd = st["sd"]
        if sd is None:
            sd = st["sd"] = {"seed": seed, "start": start, "lift": None, "plan": None, "arrive": None, "walk": None, "carry_end": None, "lower": None, "release": None, "steps": {}}
        ph, to = row["ph"], row["to"]
        sd["steps"][ph] = row["n"]
        if ph == "lift":
            st["lift_rows"].append(row)
            if row["asked"].get("hold") == 1 and len(st["lift_rows"]) > 1:  # the hold began: what was still failing the tick before
                prev = st["lift_rows"][-2]["asked"]
                sd["last_failing"] = [k for k, bad in (("clear", not prev.get("clear", 0) > 380), ("level", not (prev.get("tilt", 9e9) < 1500 and prev.get("roll", 9e9) < 2000)),
                                                         ("even", not (prev.get("share_a", 9e9) < 800 and prev.get("share_b", 9e9) < 800))) if bad]  # fmt: skip
            if to == "carry":
                # the plan: where the reference will stop, and where that puts the bar if it rides at X_REACH ahead of the reference
                sd["lift"] = {**at(row, row["hold_x"]), "ticks": row["n"], "bar_from_pick": ir(row["bx"] - pick), "hold_from_plan": ir(row["hold_x"] - (pick - reach)),
                              "bar_from_hold": ir(row["bx"] - row["hold_x"]), "zd": ir(row["zd"])}  # fmt: skip
                sd["plan"] = {"x_end_from_stand": ir(row["x_end"] - stand), "walk": ir(row["x_end"] - row["hold_x"])}
        if ph == "carry":
            st["ring"].append(row)
            left = row["x_end"] - row["x_ref"]
            if 200 <= row["n"] <= 450:
                st["walk"].append((row["bx"] - (0.5 * sum(row["x"]) + reach), 0.5 * sum(row["x"]) - row["x_ref"], 0.5 * sum(row["v"]), row["bx"] - row["x_ref"]))
            if sd["arrive"] is None and left <= 1e-4:  # the reference has reached the planned end of the walk
                sd["arrive"] = {**at(row, row["x_ref"]), "bar_from_ref": ir(row["bx"] - row["x_ref"]), "x_end_from_stand": ir(row["x_end"] - stand)}
            if to != "carry" or row["done"]:
                if st["walk"]:
                    k = len(st["walk"])
                    sd["walk"] = {"lead": ir(sum(v[0] for v in st["walk"]) / k), "lag": ir(sum(v[1] for v in st["walk"]) / k), "v": ir(sum(v[2] for v in st["walk"]) / k, 1e3),
                                  "bar_from_ref": ir(sum(v[3] for v in st["walk"]) / k)}  # fmt: skip
                sd["carry_end"] = {**at(row, row["x_ref"]), "ticks": row["n"], "x_end_from_stand": ir(row["x_end"] - stand), "bar_from_ref": ir(row["bx"] - row["x_ref"]),
                                   "trim_ticks": row["n"] - sd["arrive"]["n"] if sd["arrive"] else None, "to": "ended" if row["done"] else to}  # fmt: skip
                st["rows"] = list(st["ring"])
                st["keep"] = True
        elif st["keep"]:
            st["rows"].append(row)
        if ph == "lower":
            lo = sd["lower"]
            if lo is None:
                lo = sd["lower"] = {"begin": at(row, row["hold_x"]), "hold_from_stand": ir(row["hold_x"] - stand), "x0": list(row["x"]), "dx_max": -10**9, "dx_min": 10**9,
                                    "v_max": 0, "roll_max": 0, "travel_max": [0, 0], "behind_max": 0, "first_down": None, "first_rest": None, "tilt_max": 0}  # fmt: skip
            lo["dx_max"], lo["dx_min"] = max(lo["dx_max"], ir(row["dx"])), min(lo["dx_min"], ir(row["dx"]))
            lo["v_max"] = max(lo["v_max"], *(ir(v, 1e3) for v in row["v"]))
            lo["roll_max"], lo["tilt_max"] = max(lo["roll_max"], abs(ir(row["roll"], 1e3))), max(lo["tilt_max"], abs(ir(row["tilt"], 1e3)))
            lo["travel_max"] = [max(lo["travel_max"][i], ir(row["x"][i] - lo["x0"][i])) for i in (0, 1)]
            lo["behind_max"] = max(lo["behind_max"], *(ir(row["hold_x"] - x) for x in row["x"]))
            if lo["first_down"] is None and row["asked"].get("up", 10**9) < 120:
                lo["first_down"] = row["n"]
            if lo["first_rest"] is None and row["asked"].get("rest", 0) >= 1:
                lo["first_rest"] = row["n"]
            if row["asked"].get("rest", 0) >= 1:  # a tick the set-down check counted: where the bar was, as measured here
                lo["rest_bar_max"] = max(lo.get("rest_bar_max", 0), abs(ir(row["dx"])))
                lo["rest_roll_max"] = max(lo.get("rest_roll_max", 0), abs(ir(row["roll"], 1e3)))
            if row["q"] == "lower" and row["asked"].get("up", 10**9) < 120 and row["asked"].get("load", 10**9) < 8000 and row["asked"].get("rest", 0) == 0 and "bar" in row["asked"]:
                lo["held_ticks"] = lo.get("held_ticks", 0) + 1  # down and unloaded, and the check still said no: the guard held the bar
            lo["ticks"] = row["n"]
            lo["end"] = at(row, row["hold_x"])
            lo["travel_end"] = [ir(row["x"][i] - lo["x0"][i]) for i in (0, 1)]
            lo["asked_end"] = {k: v for k, v in row["asked"].items()} if row["q"] == "lower" else {"q": row["q"]}
            lo["to"] = "ended" if row["done"] else to
        if row["done"]:
            rec = self.monitor.record
            sd["release"] = rec.get("release")
            sd["monitor_max"] = rec.get("max")
            sd["guard"] = (rec.get("called_off") or {}).get("answer")
            sd["guard_at"] = {k: v for k, v in (rec.get("called_off") or {}).items() if k != "answer"} or None
            sd["lift_ticks"] = rec.get("lift_ticks")
            sd["ended_in"], sd["text"], sd["end_wt"] = ph, self.result, row["wt"]
            sd["delivered"] = self.result.startswith("The beam is on the far rack")
            sd["end"] = at(row)
            if sd["lower"]:
                sd["lower"].pop("x0", None)
            emit("SD", sd)
            lo = sd["lower"] or {}
            if os.environ.get("TRACE_ALL") == "1" or not sd["delivered"] or lo.get("dx_max", 0) > 1000:
                dense_until = None
                for r in st["rows"]:
                    if r["ph"] == "lower" and dense_until is None:
                        dense_until = r["wt"] + DENSE
                    if dense_until is None or r["wt"] <= dense_until or r["wt"] % 5 == 0 or r["to"] != r["ph"] or r["done"]:
                        print(tline(r), flush=True)
            st["post"] = POST_TICKS
        return out

    def wtick(self):
        out = wtick0(self)
        if st["post"] is not None:
            st["post"] -= 1
            if st["post"] == 0:
                st["post"] = None
                final(self)
        return out

    def final(w):
        if st.get("fin"):
            return
        st["fin"] = True
        sim = w.sim
        bar = sim.beam_pose()[0]
        emit("FIN", {"seed": seed, "start": start, "wt": round(w.t * 50), "dx": ir(float(bar[0]) - drop), "y": ir(float(bar[1]) - g1.LANE_Y), "z": ir(float(bar[2]) - (g1.RACK_TOP + g1.BEAM_HZ)),
                     "roll": ir(math.degrees(sim.beam_roll()), 1e3), "cargo": w.cargo()["state"], "down": [bool(d) for d in sim.down], "x": [ir(sim.pose(r)[0] - stand) for r in range(sim.n)]})  # fmt: skip

    st["final"] = final
    carry.CarryTask.tick, world.World.tick = tick, wtick
    return st


def _root():
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)


def run(seed: int, start: str) -> int:
    if start == "fast":
        os.environ["VOICE_G1_STARTS"] = FAST_STARTS
    elif start == "normal":
        os.environ.pop("VOICE_G1_STARTS", None)
    else:
        raise SystemExit(f"start must be fast or normal, not {start!r}")
    _root()
    st = observe(seed, start)
    from sim.world import World  # noqa: PLC0415

    w = World(seed=seed)
    for _ in range(50):
        w.tick()
    answer = w.carry()
    if not answer["ok"]:
        emit("SD", {"seed": seed, "start": start, "refused": answer["message"]})
        return 1
    for _ in range(MAX_TICKS):
        if w.carry_task is None:
            break
        w.tick()
    for _ in range(POST_TICKS + 5):
        w.tick()
    st["final"](w)
    return 0


def scen(seed: int) -> int:
    """tests.test_scenarios <seed> with its carry observed. The test's own PASS/FAIL lines are printed as they are."""
    os.environ.pop("VOICE_G1_STARTS", None)
    _root()
    observe(seed, "scen")
    import runpy  # noqa: PLC0415

    sys.argv = ["tests.test_scenarios", str(seed)]
    try:
        runpy.run_module("tests.test_scenarios", run_name="__main__", alter_sys=True)
    except SystemExit as e:
        print(f"SCEN {seed} exit {e.code}", flush=True)
        return int(e.code or 0)
    print(f"SCEN {seed} exit 0", flush=True)
    return 0


# ---- tables from job logs (stdlib only) ---------------------------------------------------


def outcome(sd: dict) -> str:
    if sd.get("delivered"):
        return "delivered"
    if sd.get("guard"):
        return sd["guard"].replace("abort ", "").replace("outside ", "monitor:")
    text = sd.get("text", "")
    for key, word in (("did not stay on the far rack", "off_rack"), ("could not set the bar down", "no_set_down"), ("not squarely on the far rack", "not_on_rack"), ("took too long", "too_slow"),
                      ("not lifted properly", "lift"), ("lost balance", "tipped"), ("went down", "fell")):  # fmt: skip
        if key in text:
            return word
    return "other"


def load(paths: list[str]) -> tuple[dict, dict]:
    sds, fins = {}, {}
    for p in paths:
        for line in open(p, errors="replace"):
            line = line.strip()
            for tag, into in (("SD ", sds), ("FIN ", fins)):
                if line.startswith(tag):
                    try:
                        o = json.loads(line[len(tag):])
                    except ValueError:
                        continue
                    into[(o["start"], o["seed"])] = o
    return sds, fins


def rng(vals: list) -> str:
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return "-"
    return f"{vals[0]} / {vals[len(vals) // 2]} / {vals[-1]}"


def table(paths: list[str]) -> int:  # noqa: PLR0912, PLR0915
    sds, fins = load(paths)
    for start in ("fast", "normal", "scen"):
        keys = sorted(k for k in sds if k[0] == start)
        if not keys:
            continue
        runs = [sds[k] for k in keys]
        print(f"\n## start={start}: {len(runs)} carries, seeds {keys[0][1]}-{keys[-1][1]}")
        counts: dict = {}
        for sd in runs:
            counts[outcome(sd)] = counts.get(outcome(sd), 0) + 1
        print("outcomes: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])))
        not_ok = [(sd["seed"], outcome(sd), sd.get("ended_in")) for sd in runs if not sd.get("delivered")]
        print("not delivered: " + (", ".join(f"{s} {o} ({st})" for s, o, st in not_ok) or "none"))
        low = [sd for sd in runs if sd.get("lower")]
        over = [sd for sd in low if sd["lower"]["dx_max"] > 1000]
        print(f"reached lower: {len(low)}; bar more than 100 mm past the rack at some tick of lower: {len(over)} (seeds {[sd['seed'] for sd in over]})")
        dlv = [sd for sd in runs if sd.get("delivered")]

        def col(group, f):
            out = []
            for sd in group:
                try:
                    out.append(f(sd))
                except (KeyError, TypeError, IndexError):
                    pass
            return out

        print("min / median / max (dmm, mdeg, ticks, mm/s):")
        for name, group in (("all that reached lower", low), ("delivered", dlv), ("overshot (>100 mm past in lower)", over)):
            if not group:
                continue
            print(f"  {name} ({len(group)}):")
            print(f"    lift ticks                              {rng(col(group, lambda s: s['lift_ticks']))}")
            print(f"    walk ticks                              {rng(col(group, lambda s: s['carry_end']['wt'] - s['lift']['wt']))}")
            print(f"    trim ticks (reference arrived -> lower) {rng(col(group, lambda s: s['carry_end']['wt'] - s['arrive']['wt']))}")
            print(f"    bar dx when the reference arrived       {rng(col(group, lambda s: s['arrive']['dx']))}")
            print(f"    bar dx when lower began                 {rng(col(group, lambda s: s['lower']['begin']['dx']))}")
            print(f"    abs roll when lower began               {rng(col(group, lambda s: abs(s['lower']['begin']['roll'])))}")
            print(f"    worse robot behind hold_x at lower begin {rng(col(group, lambda s: -min(s['lower']['begin']['r'])))}")
            print(f"    hold_x + reach minus rack x             {rng(col(group, lambda s: s['lower']['hold_from_stand']))}")
            print(f"    robot travel in lower, further robot    {rng(col(group, lambda s: max(s['lower']['travel_max'])))}")
            print(f"    fastest robot in lower                  {rng(col(group, lambda s: s['lower']['v_max']))}")
            print(f"    bar dx max in lower                     {rng(col(group, lambda s: s['lower']['dx_max']))}")
            print(f"    bar dx min in lower                     {rng(col(group, lambda s: s['lower']['dx_min']))}")
            print(f"    abs roll max in lower                   {rng(col(group, lambda s: s['lower']['roll_max']))}")
            print(f"    ticks in lower                          {rng(col(group, lambda s: s['lower']['end']['wt'] - s['lower']['begin']['wt'] + 1))}")
            print(f"    abs bar dx on the ticks the check counted {rng(col(group, lambda s: s['lower']['rest_bar_max']))}")
            print(f"    abs roll on the ticks the check counted  {rng(col(group, lambda s: s['lower']['rest_roll_max']))}")
            print(f"    ticks the guard held a bar that was down and unloaded {rng(col(group, lambda s: s['lower'].get('held_ticks', 0)))}")
            print(f"    bar dx at the last tick of lower        {rng(col(group, lambda s: s['lower']['end']['dx']))}")
            print(f"    bar dx at release                       {rng(col(group, lambda s: s['release']['past_rack_dmm']))}")
            print(f"    abs roll at release                     {rng(col(group, lambda s: abs(s['release']['roll_mdeg'])))}")
            print(f"    final bar dx (100 ticks after the end)  {rng(col(group, lambda s: fins[(s['start'], s['seed'])]['dx']))}")
        print("largest reading per guarded step, grips engaged (the monitor's own record; delivered runs / all runs):")
        for step in ("lift", "carry", "lower"):
            for k in ("lean", "hand", "tilt", "rate", "slip", "roll"):
                d = col(dlv, lambda s, step=step, k=k: s["monitor_max"][step][k])
                a = col(runs, lambda s, step=step, k=k: s["monitor_max"][step][k])
                print(f"    {step:5s} {k:5s} delivered max {max(d) if d else '-':>6}  median {sorted(d)[len(d) // 2] if d else '-':>6}   all max {max(a) if a else '-':>6}")
        print("per seed: seed outcome ended_in | lift walk trim lower(ticks) | dx@arrive dx@lower roll@lower behind@lower | travel vmax dxmax | dx@release roll@release | final dx cargo")
        for sd in runs:
            f = fins.get((sd["start"], sd["seed"]), {})
            lo, rel = sd.get("lower") or {}, sd.get("release") or {}
            ce, ar = sd.get("carry_end") or {}, sd.get("arrive") or {}
            walk = ce["wt"] - sd["lift"]["wt"] if ce and sd.get("lift") else None
            trim = ce["wt"] - ar["wt"] if ce and ar else None
            lticks = lo["end"]["wt"] - lo["begin"]["wt"] + 1 if lo else None
            print(f"  {sd['seed']} {outcome(sd)} {sd.get('ended_in')} | {sd.get('lift_ticks')} {walk} {trim} {lticks} | "
                  f"{ar.get('dx')} {(lo.get('begin') or {}).get('dx')} {(lo.get('begin') or {}).get('roll')} {-min((lo.get('begin') or {}).get('r', [0]))} | "
                  f"{max(lo.get('travel_max', [0]))} {lo.get('v_max')} {lo.get('dx_max')} | {rel.get('past_rack_dmm')} {rel.get('roll_mdeg')} ({rel.get('step')}) | {f.get('dx')} {f.get('cargo')}")  # fmt: skip
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "table":
        sys.exit(table(sys.argv[2:]))
    if len(sys.argv) == 4 and sys.argv[1] == "run":
        sys.exit(run(int(sys.argv[2]), sys.argv[3]))
    if len(sys.argv) == 3 and sys.argv[1] == "scen":
        sys.exit(scen(int(sys.argv[2])))
    raise SystemExit(__doc__)
