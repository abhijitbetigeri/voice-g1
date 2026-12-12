"""Does the bar stay clear of the pickup rack after the lift check has passed?

One carry per process, observed from the tick the grips engage. It only reads: it wraps
`CarryTask.tick`, `CarryTask._servo`, `CarryTask._take` and `G1Sim._grip_wrench`, notes
what they were given and returned, and passes both through untouched (the same way
tests/measure_envelope.py does; the definitions of `post_clear` and `f_rack` are the same).

    python -m tests.trace_rack fast   <seed>     # robots start beside the pickup rack
    python -m tests.trace_rack normal <seed>     # the start positions of sim/world.py
    python -m tests.trace_rack scen   <seed>     # tests.test_scenarios <seed>, observed
    python3 tests/trace_rack.py analyse <log> [<log> ...]   # tables from job logs (stdlib only)

Run it in the cloud (cloud/rack.sh), never on the 8 GB Mac. `analyse` needs no simulator.

Printed lines (JSON after the tag; integers are dmm = tenths of a mm, mdeg, mN, mm/s, mrad):
  SUM   one per carry: the outcome, the lift, and what the bar did over the pickup posts
        after the lift check passed.
          over    the bar's centre line, where it crosses either post's y, is still within
                  POST_H + BEAM_HX + 5 mm of the pickup rack's x: it has not left the posts
          pc      lowest `post_clear` (underside above the rack top at the posts, tilt and
                  roll included) on a carry tick while `over`, and that tick
          pc125   the monitor's own record: lowest in the first 125 ticks of the carry
          bz      lowest bar centre above its rest height while `over`, and that tick
          left    the carry tick on which the bar was first not `over`
          fr      largest upward force on the bar that is neither gravity nor a grip, on any
                  tick of the carry step; `fr_n` ticks at 0.5 N or more, first and last
          chk/low what each robot was doing on the tick the check passed and on the tick of
                  `bz`: pelvis height, forward pitch, mean hand height above the pelvis, mean
                  hand reach ahead of the pelvis, shoulder and elbow joint angles (mean of
                  the two arms), largest shoulder offset, smallest elbow offset, the mean
                  servo error fore-aft and up (target minus hand)
          wy_max, wq_max  the largest wrist-yaw offset the carry asked for and the largest the joints
                  turned from their rest pose (mrad); lever: the smallest and the median height a
                  radian of wrist yaw gives the grasp point while over the posts (dmm)
          peak, sh_z  what tests/test_carry.py's "carried at hand height" compares: the bar's
                  highest point and the shoulders' mean height while walking, above the rest height
          muted   only with RACK_NOMON=1, a diagnostic: the monitor's first "outside" was noted and
                  NOT acted on, to see how a run it calls off would have ended. Not the carry as shipped.
  TK    with RACK_TRACE=1: one line per tick from the grips engaging until RACK_TRACE_N
        (default 140) ticks into the carry. TKH names the columns.
  POST  fast/normal only: where the bar and the robots were 250 ticks after the task ended
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

FAST_STARTS = "7.6,0,0;7.6,1,0"
DT = 1.0 / 50
GRAVITY = 9.81
MAX_TICKS = 50 * 175
POST_TICKS = 250
RACK_N = 0.5  # N: a tick with this much non-grip, non-gravity force on the bar counts as a touch
TK_COLS = ("ph", "n", "bz", "zd", "pc", "bx", "tilt", "roll", "fr", "vz", "over") + tuple(
    f"{k}{r}" for r in (0, 1) for k in ("pz", "pit", "rx", "vf", "cmd", "hz", "hx", "ex", "ez", "spL", "spR", "elL", "elR", "qs", "qe", "sagS", "sagE", "wyL", "wyR")
)


def emit(tag: str, obj):
    print(tag + " " + json.dumps(obj, separators=(",", ":"), sort_keys=True), flush=True)


def install(mode: str, seed: int):  # noqa: PLR0915
    """Wrap the four methods. Returns nothing; SUM / TK lines are printed as carries run."""
    import numpy as np  # noqa: PLC0415

    import sim.carry as carry  # noqa: PLC0415
    import sim.g1sim as g1  # noqa: PLC0415
    from sim import monitor as mon  # noqa: PLC0415

    trace = os.environ.get("RACK_TRACE") == "1"
    trace_n = int(os.environ.get("RACK_TRACE_N", "140"))
    weight, mass = g1.BEAM_MASS * GRAVITY, g1.BEAM_MASS
    over_dx = g1.POST_H + g1.BEAM_HX + 0.005
    tick0, servo0, take0, wrench0 = carry.CarryTask.tick, carry.CarryTask._servo, carry.CarryTask._take, g1.G1Sim._grip_wrench
    guard0 = carry.CarryTask._guard
    sub: list[float] = []

    def ir(v, k=1.0):
        return None if v is None or not math.isfinite(float(v)) else int(round(float(v) * k))

    def wrench(self, bf):
        lift = wrench0(self, bf)
        sub.append(float(lift))
        return lift

    def servo(self, r, x_t, z_t, dt, bq, *a, **k):
        o = getattr(self, "_rack", None)
        if o is not None and self.w.sim.grips:
            hands = self.w.sim.grasp_points(r, bq)
            yaw = self.w.sim.pose(r)[2]
            zt = [float(z_t[s]) if np.ndim(z_t) else float(z_t) for s in (0, 1)]
            o["servo"][r] = (float(np.mean([(x_t - hands[s][0]) * math.cos(yaw) for s in (0, 1)])), float(np.mean([zt[s] - hands[s][2] for s in (0, 1)])))
        return servo0(self, r, x_t, z_t, dt, bq, *a, **k)

    def take(self, v):
        o = getattr(self, "_rack", None)
        if o is not None:
            o["verdict"] = str(v)
        return take0(self, v)

    def guard(self, vitals, envelope):
        """RACK_NOMON=1, a diagnostic and nothing the carry itself does: the monitor's "outside"
        is noted and not acted on (the watch still is), to see how a run it calls off would
        have ended. Such a run is not the carry as shipped; SUM marks it with `muted`."""
        v = guard0(self, vitals, envelope)
        o = getattr(self, "_rack", None)
        if v.kind == "outside" and o is not None:
            o["muted_n"] = o.get("muted_n", 0) + 1
            if o.get("muted") is None:
                o["muted"] = {"answer": str(v), "step": self.phase, "tick": self.n, **vitals, **envelope}
            return self._ask("watch", **vitals)
        return v

    def robot_row(task, sim, r, bq):
        o = r * sim.nq
        x, _y, yaw = sim.pose(r)
        gp = sim.grasp_points(r, bq)
        pz = float(sim._q[o + 2])
        q = sim._q[o + 7 : o + sim.nq]
        qs = float(np.mean([q[j] for j in g1.SHOULDER_PITCH]))
        qe = float(np.mean([q[j] for j in g1.ELBOWS]))
        lever = []  # m the grasp point rises per radian of wrist yaw, as CarryTask._wrists reads it
        for side in (0, 1):
            wrist = bq[sim.wrists[r][side]]
            axis = g1.quat_rotate(wrist[3:7].astype(np.float64), np.array([0.0, 0.0, 1.0]))
            lever.append(float(np.cross(axis, gp[side] - wrist[:3])[2]))
        yaw_joint = [float(q[j + 2] - sim.default_q[j + 2]) for j in g1.WRIST_ROLL]  # the wrist-yaw joints themselves, from their rest pose
        ts = float(np.mean([sim.default_q[j] for j in g1.SHOULDER_PITCH])) + float(np.mean(task.sp[r]))
        te = float(np.mean([sim.default_q[j] for j in g1.ELBOWS])) + float(np.mean(task.el[r]))
        return {
            "pz": pz, "pit": math.degrees(sim.pitch(r)), "x": x, "cmd": float(task.w.cmd[r][0]),
            "hz": float(np.mean(gp[:, 2])) - pz, "hx": float(np.mean((gp[:, 0] - x) * math.cos(yaw))), "hzw": float(np.mean(gp[:, 2])),
            "sp": [float(v) for v in task.sp[r]], "el": [float(v) for v in task.el[r]], "qs": qs, "qe": qe, "sagS": qs - ts, "sagE": qe - te,
            "wy": [float(v) for v in getattr(task, "wy", {}).get(r, (0.0, 0.0))], "lever": lever, "wq": yaw_joint,
        }  # fmt: skip

    def snap(row):
        """The per-robot part of a row, as integers, for the SUM line."""
        out = {}
        for r in (0, 1):
            d = row["rob"][r]
            ex, ez = row["servo"].get(r, (float("nan"), float("nan")))
            out[str(r)] = {
                "pz": ir(d["pz"], 1e4), "pit": ir(d["pit"], 1e3), "hz": ir(d["hz"], 1e4), "hx": ir(d["hx"], 1e4), "qs": ir(d["qs"], 1e3), "qe": ir(d["qe"], 1e3),
                "sp": ir(max(d["sp"]), 1e3), "el": ir(min(d["el"]), 1e3), "ex": ir(ex, 1e4), "ez": ir(ez, 1e4), "rx": ir(d["x"] - (g1.PICK_X - carry.X_REACH), 1e4),
            }  # fmt: skip
        out["bz"], out["zd"] = ir(row["bz"], 1e4), ir(row["zd"], 1e4)
        return out

    def before(task):
        """The state this tick decides on (after the physics of the tick before)."""
        sim = task.w.sim
        o = task._rack
        if not sim.grips:
            o["vb"] = None
            sub.clear()
            return None
        bq = sim.state_0.body_q.numpy()
        xb, ax, ay, az = mon.bar_axes(sim)
        vb = sim.state_0.body_qd.numpy()[sim.beam_body][:3].astype(np.float64)
        fr, acc = None, None
        if o["vb"] is not None and sub:
            acc = (vb - o["vb"]) / DT
            fr = mass * acc[2] + weight - float(np.mean(sub))
        o["vb"] = vb
        sub.clear()
        pc = mon.post_clearance(xb, ax, ay, az)
        near = None
        if abs(ay[1]) > 0.5:
            reach = [(g1.LANE_Y + sgn * g1.POST_DY - xb[1]) / ay[1] for sgn in (-1.0, 1.0)]
            near = min(abs(xb[0] + t * ay[0] - g1.PICK_X) for t in reach)
        row = {
            "ph": task.phase, "n": task.n + 1, "bz": float(xb[2]) - task.rest_z, "zd": task.zd - task.rest_z, "pc": pc, "bx": float(xb[0]) - g1.PICK_X,
            "tilt": math.degrees(math.asin(float(np.clip(ay[2], -1.0, 1.0)))), "roll": math.degrees(math.atan2(ax[2], az[2])), "fr": fr, "vz": float(vb[2]),
            "over": near is not None and near < over_dx, "rob": [robot_row(task, sim, r, bq) for r in (0, 1)], "servo": {},
            "lean": max(math.degrees(math.acos(min(1.0, max(-1.0, sim.tilt_cos(r))))) for r in (0, 1)),
            "off": mon.hand_off(sim, task.robots, xb),
        }  # fmt: skip
        if o["prev_x"] is not None:
            for r in (0, 1):
                row["rob"][r]["vf"] = (row["rob"][r]["x"] - o["prev_x"][r]) / DT
        o["prev_x"] = [row["rob"][r]["x"] for r in (0, 1)]
        return row

    def tk(row):
        vals = [row["ph"][:2], row["n"], ir(row["bz"], 1e4), ir(row["zd"], 1e4), ir(row["pc"], 1e4), ir(row["bx"], 1e4), ir(row["tilt"], 1e3), ir(row["roll"], 1e3),
                ir(row["fr"], 1e3), ir(row["vz"], 1e3), int(row["over"])]  # fmt: skip
        for r in (0, 1):
            d = row["rob"][r]
            ex, ez = row["servo"].get(r, (float("nan"), float("nan")))
            vals += [ir(d["pz"], 1e4), ir(d["pit"], 1e3), ir(d["x"] - (g1.PICK_X - carry.X_REACH), 1e4), ir(d.get("vf"), 1e3), ir(d["cmd"], 1e3), ir(d["hzw"] - task_rest[0], 1e4),
                     ir(d["hx"], 1e4), ir(ex, 1e4), ir(ez, 1e4), ir(d["sp"][0], 1e3), ir(d["sp"][1], 1e3), ir(d["el"][0], 1e3), ir(d["el"][1], 1e3),
                     ir(d["qs"], 1e3), ir(d["qe"], 1e3), ir(d["sagS"], 1e3), ir(d["sagE"], 1e3), ir(d["wy"][0], 1e3), ir(d["wy"][1], 1e3)]  # fmt: skip
        print("TK " + json.dumps(vals, separators=(",", ":")), flush=True)

    task_rest = [0.0]

    def summary(task):
        o = task._rack
        rec = task.monitor.record
        ended = rec["ended"] or {}
        if ended.get("ok"):
            outcome = "delivered"
        elif rec["called_off"] is not None:
            outcome = rec["called_off"]["answer"]
        else:
            outcome = o["verdict"] or "?"
        car = o["carry"]
        over = [r for r in car if r["over"] and r["bx"] < 0.6]
        out = {
            "seed": seed, "start": mode, "outcome": outcome, "end_step": ended.get("step"), "end_tick": ended.get("tick"),
            "lift_ticks": rec["lift_ticks"], "carry_ticks": len(car), "pc125": [rec["post_clear_min_dmm"], rec["post_clear_min_tick"]],
            "max": rec["max"], "called_off": rec["called_off"], "release": rec["release"], "advanced": rec["advanced"],
            "lean_max": ir(o["lean_max"], 1e3), "off_bar": ir(o["off_bar"], 1e4), "world_tick": int(task.w.sim.t),
            "peak": ir(o["peak"], 1e4), "sh_z": ir(sum(o["sh"]) / len(o["sh"]), 1e4) if o["sh"] else None,
        }  # fmt: skip
        if o.get("muted") is not None:
            out["muted"], out["muted_n"] = o["muted"], o["muted_n"]
        if o["check"] is not None:
            out["chk"] = snap(o["check"])
            hold = o["lift"][-30:]
            out["hold"] = {
                "clamp": [sum(1 for r_ in hold if max(r_["rob"][r]["sp"]) >= 0.35 - 1e-9) for r in (0, 1)],
                "el_clamp": [sum(1 for r_ in hold if min(r_["rob"][r]["el"]) <= -0.9 + 1e-9) for r in (0, 1)],
                "bz_min": ir(min(r_["bz"] for r_ in hold), 1e4), "pc_min": ir(min(r_["pc"] for r_ in hold if r_["pc"] is not None), 1e4),
                "fr_max": ir(max((abs(r_["fr"]) for r_ in hold if r_["fr"] is not None), default=None), 1e3),
            }  # fmt: skip
        if over:
            lo = min(over, key=lambda r: r["pc"] if r["pc"] is not None else 9.0)
            lz = min(over, key=lambda r: r["bz"])
            out["pc"] = [ir(lo["pc"], 1e4), lo["n"]]
            out["bz"] = [ir(lz["bz"], 1e4), lz["n"]]
            out["low"] = snap(lz)
            out["over_tilt"] = ir(max(abs(r["tilt"]) for r in over), 1e3)
            out["over_roll"] = ir(max(abs(r["roll"]) for r in over), 1e3)
            gone = [r["n"] for r in car if not r["over"]]
            out["left"] = gone[0] if gone else None
        if car:
            frs = [(r["fr"], r["n"]) for r in car if r["fr"] is not None]
            touch = [n for f, n in frs if f >= RACK_N]
            top = max(frs) if frs else (None, None)
            out["fr"] = [ir(top[0], 1e3), top[1]]
            out["fr_n"] = [len(touch), touch[0] if touch else None, touch[-1] if touch else None]
            out["fr_dn"] = ir(min(frs)[0], 1e3) if frs else None  # the most negative: something pulling the bar down
            first = car[: 125]
            out["z125"] = ir(min(r["bz"] for r in first), 1e4)
            out["zerr125"] = ir(min(r["bz"] - r["zd"] for r in first), 1e4)
            out["walk_tick"] = next((r["n"] for r in car if max(r["rob"][0]["cmd"], r["rob"][1]["cmd"]) > 0.05), None)
            # the wrists: the largest offset asked and the largest the joints actually turned (mrad), what was
            # still asked on the last tick of the carry, and the smallest and median lever over the posts (dmm)
            out["wy_max"] = ir(max(abs(v) for r in car for d in r["rob"] for v in d["wy"]), 1e3)
            out["wq_max"] = ir(max(abs(v) for r in car for d in r["rob"] for v in d["wq"]), 1e3)
            out["wy_end"] = ir(max(abs(v) for d in car[-1]["rob"] for v in d["wy"]), 1e6)  # microradians
            lev = sorted(abs(v) for r in (over or car[:1]) for d in r["rob"] for v in d["lever"])
            out["lever"] = [ir(lev[0], 1e4), ir(lev[len(lev) // 2], 1e4)]
        emit("SUM", out)

    def tick(self, dt):
        if getattr(self, "_rack", None) is None:
            self._rack = {"vb": None, "prev_x": None, "servo": {}, "verdict": "", "lift": [], "carry": [], "check": None, "lean_max": 0.0, "off_bar": 0.0, "said": False, "peak": 0.0, "sh": []}
            task_rest[0] = self.rest_z
            if trace:
                emit("TKH", {"seed": seed, "start": mode, "cols": TK_COLS})
        o = self._rack
        o["servo"] = {}
        row = before(self)
        phase = self.phase
        tick0(self, dt)
        if row is not None:
            row["servo"] = dict(o["servo"])
            o["lean_max"] = max(o["lean_max"], row["lean"])
            o["peak"] = max(o["peak"], row["bz"])  # tests/test_carry.py: the bar's highest point ...
            if phase == "carry" and row["n"] > 76:  # ... against the mean height of the shoulders while walking
                o["sh"].append(float(np.mean([s_[2] for r in (0, 1) for s_ in self.w.sim.arm_centres(r)[0]])) - self.rest_z)
            if phase == "lift":
                o["lift"].append(row)
                if self.phase == "carry":
                    o["check"] = row
            elif phase == "carry":
                o["carry"].append(row)
                if row["n"] > 76:  # tests/test_carry.py's `t.t > 1.5`
                    o["off_bar"] = max(o["off_bar"], row["off"])
            if trace and (phase == "lift" or (phase == "carry" and row["n"] <= trace_n)):
                tk(row)
        if self.done and not o["said"]:
            o["said"] = True
            summary(self)

    carry.CarryTask.tick, carry.CarryTask._servo, carry.CarryTask._take, g1.G1Sim._grip_wrench = tick, servo, take, wrench
    if os.environ.get("RACK_NOMON") == "1":
        carry.CarryTask._guard = guard


def run(mode: str, seed: int) -> int:
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    if mode == "fast":
        os.environ["VOICE_G1_STARTS"] = FAST_STARTS
    elif mode in ("normal", "scen"):
        os.environ.pop("VOICE_G1_STARTS", None)
    else:
        raise SystemExit(f"start must be fast, normal or scen, not {mode!r}")
    install(mode, seed)
    if mode == "scen":
        import runpy  # noqa: PLC0415

        code = 0
        sys.argv = ["tests.test_scenarios", str(seed)]
        try:
            runpy.run_module("tests.test_scenarios", run_name="__main__", alter_sys=True)
        except SystemExit as e:
            code = int(e.code or 0)
        emit("SCEN", {"seed": seed, "exit": code})
        return 0
    from sim.world import World  # noqa: PLC0415

    w = World(seed=seed)
    for _ in range(50):
        w.tick()
    answer = w.carry()
    if not answer["ok"]:
        emit("SUM", {"seed": seed, "start": mode, "outcome": "refused", "message": answer["message"]})
        return 0
    for _ in range(MAX_TICKS):
        if w.carry_task is None:
            break
        w.tick()
    unfinished = w.carry_task is not None
    for _ in range(POST_TICKS):
        w.tick()
    c, s = w.cargo(), w.status()
    emit("POST", {"seed": seed, "start": mode, "cargo": c["state"], "x": c["x"], "upright": [bool(v["upright"]) for v in s.values()], "unfinished": unfinished,
                  "last": w.events[-1]["text"][:90]})  # fmt: skip
    return 0


# ---- tables from job logs (stdlib only) ----------------------------------------------------


def _med(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def _pct(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return xs[min(len(xs) - 1, max(0, int(round(p / 100 * (len(xs) - 1)))))]


def _row(name, xs, unit=""):
    xs = [x for x in xs if x is not None]
    if not xs:
        print(f"  {name}: no data")
        return
    print(f"  {name}: n {len(xs)}  min {min(xs)}  p10 {_pct(xs, 10)}  median {_med(xs)}  p90 {_pct(xs, 90)}  max {max(xs)} {unit}")


def load(paths):
    """label ("tree var", as cloud/rack.sh prefixes its lines) -> (runs, post, scen)."""
    groups: dict[str, tuple[dict, dict, dict]] = {}
    for p in paths:
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"^(?:(\S+) (\S+) )?(SUM|POST|SCEN) (\{.*\})\s*$", line)
                if not m:
                    continue
                try:
                    d = json.loads(m.group(4))
                except ValueError:
                    continue
                runs, post, scen = groups.setdefault(f"{m.group(1) or '.'} {m.group(2) or 'plain'}", ({}, {}, {}))
                key = (d.get("start", "scen"), d["seed"])
                if m.group(3) == "SUM":
                    runs[key] = d
                elif m.group(3) == "POST":
                    post[key] = d
                else:
                    scen[d["seed"]] = d["exit"]
    return groups


def analyse(paths) -> int:
    for label, (runs, post, scen) in sorted(load(paths).items()):
        print(f"\n################ {label}")
        _tables(runs, post, scen)
    return 0


def _tables(runs, post, scen):  # noqa: PLR0912, PLR0915
    for start in ("fast", "normal", "scen"):
        ks = sorted(k for k in runs if k[0] == start)
        if not ks:
            continue
        rs = [runs[k] for k in ks]
        print(f"\n== {start}: {len(rs)} carries, seeds {ks[0][1]}-{ks[-1][1]}")
        kinds: dict[str, list[int]] = {}
        for r in rs:
            kinds.setdefault(r["outcome"], []).append(r["seed"])
        for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
            print(f"  outcome {k}: {len(v)}" + ("" if k == "delivered" else f"  seeds {v}"))
        if start == "scen":
            print(f"  scenario test exit codes: {sorted(scen.items())}")
        else:
            bad = [k[1] for k in ks if k in post and not all(post[k]["upright"])]
            print(f"  a robot not upright 250 ticks after the end: {len(bad)}  seeds {bad}")
            print(f"  bar on the far rack afterwards: {sum(1 for k in ks if k in post and post[k]['cargo'] == 'on the far rack')}")
        for label, sel in (("all runs that reached the carry step", [r for r in rs if "pc" in r]), ("delivered runs", [r for r in rs if r["outcome"] == "delivered" and "pc" in r])):
            if not sel:
                continue
            print(f" -- {label}: {len(sel)}")
            _row("clear at the check (bar centre above rest)", [r["chk"]["bz"] for r in sel], "dmm")
            _row("post_clear min while over the posts", [r["pc"][0] for r in sel], "dmm")
            print(f"    below 0: {sum(1 for r in sel if r['pc'][0] <= 0)}   below 10 (1 mm): {sum(1 for r in sel if r['pc'][0] < 10)}   below 100 (10 mm): {sum(1 for r in sel if r['pc'][0] < 100)}"
                  f"   below 200 (20 mm): {sum(1 for r in sel if r['pc'][0] < 200)}")
            _row("  ... on carry tick", [r["pc"][1] for r in sel])
            _row("post_clear min, first 125 ticks (monitor)", [r["pc125"][0] for r in sel], "dmm")
            _row("bar centre above rest, lowest while over the posts", [r["bz"][0] for r in sel], "dmm")
            _row("bar minus asked height, lowest in first 125", [r.get("zerr125") for r in sel], "dmm")
            _row("carry tick the bar left the posts", [r.get("left") for r in sel])
            _row("peak upward non-grip force in carry", [r["fr"][0] for r in sel], "mN")
            touched = [r for r in sel if r["fr_n"][0] > 0]
            print(f"    runs with a touch (>= 0.5 N): {len(touched)} of {len(sel)}")
            if touched:
                _row("  peak force, runs that touched", [r["fr"][0] for r in touched], "mN")
                _row("  ticks touching", [r["fr_n"][0] for r in touched])
                _row("  first touch tick", [r["fr_n"][1] for r in touched])
                _row("  last touch tick", [r["fr_n"][2] for r in touched])
            _row("lift ticks", [r["lift_ticks"] for r in sel])
            _row("carry ticks", [r["carry_ticks"] for r in sel])
            _row("first carry tick with a forward command over 0.05", [r.get("walk_tick") for r in sel])
            _row("bar in hands (test_carry's measure)", [r["off_bar"] for r in sel], "dmm")
            print(f"    at or over 300 dmm: {sum(1 for r in sel if r['off_bar'] >= 300)} of {len(sel)}")
            _row("largest lean, grips engaged", [r["lean_max"] for r in sel], "mdeg")
            _row("tilt, largest while over the posts", [r.get("over_tilt") for r in sel], "mdeg")
            _row("roll, largest while over the posts", [r.get("over_roll") for r in sel], "mdeg")
            _row("hold: ticks of 30 with a shoulder on its upper clamp, robot 0", [r["hold"]["clamp"][0] for r in sel])
            _row("hold: ticks of 30 with a shoulder on its upper clamp, robot 1", [r["hold"]["clamp"][1] for r in sel])
            print(f"    runs with either shoulder clamped for 15+ of the 30: {sum(1 for r in sel if max(r['hold']['clamp']) >= 15)}")
            for r_ in ("0", "1"):
                for q, what, unit in (("pz", "pelvis height", "dmm"), ("pit", "forward pitch", "mdeg"), ("hz", "hand height above pelvis", "dmm"),
                                      ("hx", "hand reach ahead of pelvis", "dmm"), ("qs", "shoulder joint", "mrad"), ("qe", "elbow joint", "mrad")):  # fmt: skip
                    _row(f"robot {r_} {what}: at lowest minus at check", [r["low"][r_][q] - r["chk"][r_][q] for r in sel if "low" in r], unit)
                _row(f"robot {r_} at check: shoulder offset (clamp 350)", [r["chk"][r_]["sp"] for r in sel], "mrad")
                _row(f"robot {r_} at check: servo error fore-aft (target - hand)", [r["chk"][r_]["ex"] for r in sel], "dmm")
                _row(f"robot {r_} at check: servo error up", [r["chk"][r_]["ez"] for r in sel], "dmm")
                _row(f"robot {r_} at check: pelvis ahead of its reach spot", [r["chk"][r_]["rx"] for r in sel], "dmm")
                _row(f"robot {r_} at lowest: servo error up", [r["low"][r_]["ez"] for r in sel if "low" in r], "dmm")
            print("  monitor maxima per step (largest over these runs / median run):")
            for step in ("lift", "carry", "lower"):
                qs = sorted({k for r in sel for k in r["max"][step]})
                print(f"    {step}: " + ", ".join(f"{q} {max(r['max'][step][q] for r in sel)} / {_med([r['max'][step][q] for r in sel])}" for q in qs))
        offs = [r for r in rs if r.get("called_off")]
        for r in offs:
            c = r["called_off"]
            print(f"  called off: seed {r['seed']} {c['answer']} in {c['step']} tick {c['tick']}: " + ", ".join(f"{k} {v}" for k, v in c.items() if k not in ("answer", "step", "tick")))
    print("\nPER-SEED (start seed outcome lift_ticks clear pc pc_tick fr fr_ticks off_bar lean)")
    for k in sorted(runs):
        r = runs[k]
        print(f"  {k[0]} {k[1]} {r['outcome']!r} {r.get('lift_ticks')} {r.get('chk', {}).get('bz')} {r.get('pc', [None, None])[0]} {r.get('pc', [None, None])[1]} "
              f"{r.get('fr', [None])[0]} {r.get('fr_n', [None])[0]} {r.get('off_bar')} {r.get('lean_max')}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "analyse":
        sys.exit(analyse(sys.argv[2:]))
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sys.exit(run(sys.argv[1], int(sys.argv[2])))
