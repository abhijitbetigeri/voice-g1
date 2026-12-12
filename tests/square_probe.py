"""Probe for "the robots do not stand square at the pickup rack". Not a test: it measures.

    python -m tests.square_probe run <seed> <fast|normal>       # one carry, as tests.test_carry starts it
    python -m tests.square_probe wrap <module> <seed>           # `python -m <module> <seed>` with the observer on
    python -m tests.square_probe yawmap <seed> <fast|normal>    # an EXPERIMENT: the policy's turn rate against the
                                                                # yaw command, open loop, in three arm poses
    python -m tests.square_probe stepmap <seed> <fast|normal>   # an EXPERIMENT: which commands make the standing
                                                                # policy move at all, in the seat pose
    python3 tests/square_probe.py analyse <log> [<log> ...]     # tables from job logs (stdlib only)

Run it in the cloud (cloud/square.sh), never on the 8 GB Mac. `analyse` needs no simulator.

`run` and `wrap` only read. The observer wraps `CarryTask.tick` and `CarryTask._drive`, notes
what they were given and what the world looked like before and after, and passes everything
through untouched.

Environment (experiments; none of them is used by the product code):
  SQ_TRACE=1     also print a `T` line per tick (every 5th tick outside ready/reach/seat/grip)
  SQ_SET="KI_W=1.5,C.SEAT_SETTLE=50"   overwrite constants before the run, to try a number
                 without editing a file. A plain name is a constant of sim/carry_math.py that its
                 functions read when called (the integrators' bands, dead bands and limits, the
                 gains, the two leaks; not a default argument). `C.<name>` is a module constant of
                 sim/carry.py (SIDE_FF, REACH_SETTLED, SEAT_SETTLE). Any other name is
                 refused. YAW_FF, LAT_FF, FF_PHASES and STILL_SIDE without `C.` are older
                 emulations of ideas that were tried before they were written into sim/carry.py
                 (see PSEUDO below); they are kept so that those runs can be repeated.

Printed lines (one JSON object after the tag, except T):
  SQ      one per carry: outcome, how each step ended, heading / side error / integrators when
          the seat test let the pair on and when the grips engaged (there also: how far short
          of the reach position each robot stood, and where on the bar each hand closed),
          where the bar was let go
  SQP     one per carry and step: per robot, heading, integrators and commands over the step
  SQM     one per carry: what the runtime monitor recorded (largest reading per guarded step)
  SQPOST  `run` only: where the bar and the robots were 5 s after the carry ended
  T       per tick (SQ_TRACE): comma-separated whole numbers, columns in the `TCOLS` line
  YM      `yawmap`: one per yaw command tried

Units of the whole numbers: mdeg (millidegrees), dmm (tenths of a mm), mrad/s, mm/s, e-4
(1/10000 of an integrator's own unit), mrad for joint angles.
"""

from __future__ import annotations

import json
import math
import os
import runpy
import sys
from pathlib import Path

FAST_STARTS = "7.6,0,0;7.6,1,0"
DT = 1.0 / 50
STEPS = ("approach", "ready", "reach", "seat", "grip", "lift", "carry", "lower", "let_go", "retreat")
DENSE = ("ready", "reach", "seat", "grip")  # traced on every tick
MAX_TICKS = 50 * 175
POST_TICKS = 250
SETTABLE = ("LEAK_OUT", "LEAK_DEAD", "INTEGRATE_STEP", "X_DEAD", "IX_LIMIT", "Y_BAND", "Y_DEAD", "IY_LIMIT", "W_BAND", "W_DEAD", "IW_LIMIT",
            "KP_X", "KI_X", "KP_Y", "KI_Y", "KP_W", "KI_W", "V_BACK")  # fmt: skip
# Experiments that are not a constant of carry_math.py; SQ_SET takes them by these names.
# They are emulated here, by wrapping carry_math.yaw_cmd / lateral_cmd, to try an idea before
# it is written into the product code.
#   YAW_FF=-0.35   add this much (rad/s, times the robot's arm blend) to the yaw command before
#                  it is clipped: a feed-forward against the policy's turn with scripted arms.
#   LAT_FF=-0.09   the same for the sideways command (m/s).
#   FF_PHASES=1    where the two feed-forwards act: 1 ready..grip, 2 ready..lift, 3 everywhere
#                  the arms are scripted (the default).
#   STILL_SIDE=0.1 clip the sideways command to this in grip and lift (standing, bar gripped).
#   CARRY_LAT_FF=-0.09  a sideways feed-forward (m/s) while walking with the bar, brought in
#                  with the pace over the first 2.5 s of the carry step and kept in lower.
EXPERIMENT: dict = {}
PSEUDO = ("YAW_FF", "LAT_FF", "FF_PHASES", "STILL_SIDE", "CARRY_LAT_FF")

# per robot, in a row (see Probe.after)
RCOLS = ("yaw", "x", "lat", "side", "cmdf", "cmdl", "cmdw", "ix", "iy", "iw", "ex", "ey",
         "spL", "spR", "elL", "elR", "hipL", "hipR", "waist", "fyawL", "fyawR", "fzL", "fzR", "jspL", "jspR", "jelL", "jelR", "blend")  # fmt: skip
RK = {"yaw": 1e3, "x": 1e4, "lat": 1e4, "side": 1e4, "cmdf": 1e3, "cmdl": 1e3, "cmdw": 1e3, "ix": 1e4, "iy": 1e4, "iw": 1e4, "ex": 1e4, "ey": 1e4,
      "spL": 1e3, "spR": 1e3, "elL": 1e3, "elR": 1e3, "hipL": 1e3, "hipR": 1e3, "waist": 1e3, "fyawL": 1e3, "fyawR": 1e3, "fzL": 1e3, "fzR": 1e3,
      "jspL": 1e3, "jspR": 1e3, "jelL": 1e3, "jelR": 1e3, "blend": 1e3}  # fmt: skip
NR = len(RCOLS)
HEAD = ("n", "step", "grips")
TAILC = ("barx", "bary", "barz", "baryaw", "herr")


def emit(tag: str, obj: dict):
    print(tag + " " + json.dumps(obj, separators=(",", ":"), sort_keys=True), flush=True)


def _setup(mode: str):
    if mode == "fast":
        os.environ["VOICE_G1_STARTS"] = FAST_STARTS
    elif mode == "normal":
        os.environ.pop("VOICE_G1_STARTS", None)
    elif mode != "asis":
        raise SystemExit(f"start must be fast or normal, not {mode!r}")
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    spec = os.environ.get("SQ_SET", "").strip()
    if spec:
        from sim import carry_math as cm  # noqa: PLC0415

        for kv in spec.split(","):
            name, _, val = kv.partition("=")
            if name in PSEUDO:
                EXPERIMENT[name] = float(val)
                continue
            if name.startswith("C."):  # a switch of sim/carry.py while an idea is being tried
                import sim.carry as carry_mod  # noqa: PLC0415

                if not hasattr(carry_mod, name[2:]):
                    raise SystemExit(f"SQ_SET: sim/carry.py has no {name[2:]!r}")
                setattr(carry_mod, name[2:], float(val))
                continue
            if name not in SETTABLE or not hasattr(cm, name):
                raise SystemExit(f"SQ_SET: {name!r} is not a constant this probe may set (or this tree does not have it)")
            setattr(cm, name, float(val))
        print(f"SQSET {spec}", flush=True)


def install(tag: dict):
    """Put the observer on CarryTask. Returns the list the probes of this process are kept in."""
    import numpy as np  # noqa: PLC0415

    import sim.carry as carry  # noqa: PLC0415
    import sim.g1sim as g1  # noqa: PLC0415

    trace = os.environ.get("SQ_TRACE", "") == "1"
    probes: list = []
    tick0, drive0, hands0 = carry.CarryTask.tick, carry.CarryTask._drive, carry.CarryTask._hands
    EX = np.array([1.0, 0.0, 0.0])

    def med(a):
        return float(np.median(a)) if len(a) else None

    def whole(v, k):
        return None if v is None or not math.isfinite(float(v)) else int(round(float(v) * k))

    class Probe:
        def __init__(self, task):
            self.index = len(probes)
            probes.append(self)
            self.rows: list = []
            self.trans: list = []
            self.count: dict = {}
            self.engage = None
            self.release = None
            self.seat_exit = None
            self.reach_exit = None
            self.beam_y0 = float(task.w.sim.beam_pose()[0][1])
            self.offbar = 0.0
            self.lean_cos = 1.0
            self.emitted = False
            self.drive: dict = {}
            if trace and self.index == 0:
                cols = list(HEAD) + [f"{c}{r}" for r in (0, 1) for c in RCOLS] + list(TAILC)
                print("TCOLS " + ",".join(cols), flush=True)

        def before(self, task):
            sim = task.w.sim
            self.n = round(task.w.t * 50)
            self.phase0 = task.phase
            self.grips0 = len(sim.grips)
            bq = sim.state_0.body_q.numpy()
            self.bq = bq
            self.pose0 = [sim.pose(r) for r in (0, 1)]
            self.mid0 = [float(np.mean(sim.grasp_points(r, bq)[:, 1])) - task.slot[r] for r in (0, 1)]
            self.bar0 = [float(v) for v in sim.beam_pose()[0]]
            ay = g1.quat_rotate(sim.beam_pose()[1].astype(np.float64), np.array([0.0, 1.0, 0.0]))
            self.baryaw0 = math.degrees(math.atan2(-ay[0], ay[1]))
            self.drive = {}
            self.herr = float("nan")

        def after(self, task):  # noqa: PLR0912, PLR0915
            w, sim = task.w, task.w.sim
            row = [float(self.n), float(STEPS.index(self.phase0)), float(self.grips0)]
            for r in (0, 1):
                x, y, yaw = self.pose0[r]
                o = r * sim.nq
                jq = sim._q[o + 7 : o + sim.nq] - sim.default_q  # after the tick; joints move little in 20 ms
                d = self.drive.get(r)
                feet = [r * sim.bodies_per_robot + i for i in sim.foot_local]
                fyaw = []
                for b in feet:
                    f = g1.quat_rotate(self.bq[b][3:7].astype(np.float64), EX)
                    fyaw.append(math.degrees(math.atan2(f[1], f[0])))
                row += [
                    math.degrees(yaw), x, y - task.slot[r], self.mid0[r],
                    float(w.cmd[r][0]), float(w.cmd[r][1]), float(w.cmd[r][2]),
                    task.ix[r], task.iy[r], task.iw[r],
                    (d[0] - x) if d else float("nan"), (d[1] - y) if d else float("nan"),
                    float(task.sp[r][0]), float(task.sp[r][1]), float(task.el[r][0]), float(task.el[r][1]),
                    float(jq[2]), float(jq[8]), float(jq[12]), fyaw[0], fyaw[1], float(self.bq[feet[0]][2]), float(self.bq[feet[1]][2]),
                    float(jq[15]), float(jq[29]), float(jq[18]), float(jq[32]), float(sim.arm_blend[r]),
                ]  # fmt: skip
            row += [self.bar0[0], self.bar0[1], self.bar0[2], self.baryaw0, self.herr]
            self.rows.append(row)
            self.count[self.phase0] = self.count.get(self.phase0, 0) + 1
            if trace and (self.phase0 in DENSE or self.n % 5 == 0):
                out = [int(row[0]), int(row[1]), int(row[2])]
                for r in (0, 1):
                    base = 3 + r * NR
                    out += [whole(row[base + i], RK[c]) if math.isfinite(row[base + i]) else "" for i, c in enumerate(RCOLS)]
                out += [whole(row[-5], 1e4), whole(row[-4], 1e4), whole(row[-3], 1e4), whole(row[-2], 1e3), whole(row[-1], 1e4) if math.isfinite(row[-1]) else ""]
                print("T " + ",".join(str(v) for v in out), flush=True)

            asked = task.asked
            snap = {
                "yaw_mdeg": [whole(math.degrees(self.pose0[r][2]), 1e3) for r in (0, 1)],
                "side_dmm": [whole(self.mid0[r], 1e4) for r in (0, 1)],
                "lat_dmm": [whole(self.pose0[r][1] - task.slot[r], 1e4) for r in (0, 1)],
                "iw_e4": [whole(task.iw[r], 1e4) for r in (0, 1)],
                "iy_e4": [whole(task.iy[r], 1e4) for r in (0, 1)],
                "ix_e4": [whole(task.ix[r], 1e4) for r in (0, 1)],
                "cmdw_mrad": [whole(float(w.cmd[r][2]), 1e3) for r in (0, 1)],
                "tick": self.n, "k": self.count[self.phase0],
                "short_dmm": [whole(g1.PICK_X - carry.X_REACH - self.pose0[r][0], 1e4) for r in (0, 1)],  # how far short of the reach position
                "hold_short_dmm": whole(g1.PICK_X - carry.X_REACH - task.hold_x, 1e4),
                "herr_dmm": whole(self.herr, 1e4) if math.isfinite(self.herr) else None,
            }  # fmt: skip
            if task.done or task.phase != self.phase0:
                how = str(task.monitor.record["advanced"].get(self.phase0, "")) if self.phase0 in ("reach", "seat") else ""
                self.trans.append({"from": self.phase0, "to": "END" if task.done else task.phase, "ticks": self.count[self.phase0], "tick": self.n, "how": how})
                if self.phase0 in ("reach", "seat") and asked is not None and asked[0] == self.phase0:
                    snap["asked"] = {k: v for k, v in asked[1].items()}
                    snap["how"] = how
                    if self.phase0 == "seat":
                        self.seat_exit = snap
                    else:
                        self.reach_exit = snap
            if self.grips0 == 0 and len(sim.grips) > 0 and self.engage is None:
                local = {(g["robot"], g["side"]): [float(v) for v in g["local"]] for g in sim.grips}
                snap = dict(snap)
                snap["grip_off_dmm"] = whole(max(math.hypot(a[0], a[2]) for a in local.values()), 1e4)
                snap["anchor_xz_dmm"] = {f"{r}{sd}": [whole(a[0], 1e4), whole(a[2], 1e4)] for (r, sd), a in sorted(local.items())}
                snap["mid_dmm"] = [whole(abs(0.5 * (local[(r, 0)][1] + local[(r, 1)][1])) - carry.SPACING, 1e4) if (r, 0) in local and (r, 1) in local else None for r in (0, 1)]
                self.engage = snap
            if self.grips0 > 0 and len(sim.grips) == 0 and self.release is None:
                self.release = {
                    "step": self.phase0, "tick": self.n, "bar_y_dmm": whole(self.bar0[1] - self.beam_y0, 1e4), "bar_dx_dmm": whole(self.bar0[0] - g1.DROP_X, 1e4),
                    "bar_yaw_mdeg": whole(self.baryaw0, 1e3), "lat_dmm": snap["lat_dmm"], "yaw_mdeg": snap["yaw_mdeg"],
                }  # fmt: skip
            if sim.grips:
                self.lean_cos = min(self.lean_cos, sim.tilt_cos(0), sim.tilt_cos(1))
            if not task.done and task.phase == "carry" and task.t > 1.5 and sim.grips:  # tests/test_carry.py's window and measure
                bar = sim.beam_pose()[0]
                hands = np.vstack([sim.grasp_points(r) for r in (0, 1)])
                self.offbar = max(self.offbar, float(np.max(np.hypot(hands[:, 0] - bar[0], hands[:, 2] - bar[2]))))
            if task.done and not self.emitted:
                self.finish(task)

        def finish(self, task):  # noqa: PLR0912
            self.emitted = True
            rec = task.monitor.record
            ended, off = rec.get("ended") or {}, rec.get("called_off")
            why = ""
            if ended.get("ok"):
                outcome = "delivered"
            elif off is not None:
                ans = str(off.get("answer", ""))
                why = ans.split()[-1] if ans else ""
                outcome = "fell" if ans == "abort fell" else ("tipped" if ans == "abort tipped" else ("monitor" if ans.startswith("outside") else "called_off"))
            else:
                outcome = "called_off"
                why = next((k for k, v in carry.CALLED_OFF.items() if v == task.result), "no_answer")
            M = np.array(self.rows, dtype=np.float64)
            base = {**tag, "carry": self.index}
            emit("SQ", {
                **base, "outcome": outcome, "why": why, "end_step": ended.get("step"), "ticks": int(len(M)),
                "trans": [[t["from"], t["ticks"], t["how"] or ("end" if t["to"] == "END" else "go")] for t in self.trans],
                "reach_exit": self.reach_exit, "seat_exit": self.seat_exit, "engage": self.engage, "release": self.release,
                "offbar_dmm": whole(self.offbar, 1e4), "lean_held_mdeg": whole(math.degrees(math.acos(min(1.0, max(-1.0, self.lean_cos)))), 1e3),
                "result": task.result[:90],
            })  # fmt: skip
            emit("SQM", {**base, "outcome": outcome, "lift_ticks": rec.get("lift_ticks"), "post_clear_min_dmm": rec.get("post_clear_min_dmm"),
                         "max": rec.get("max"), "called_off": off, "release": rec.get("release"), "advanced": rec.get("advanced")})  # fmt: skip
            if not len(M):
                return
            ph = M[:, 1].astype(int)
            limit = {"iw": abs(float(carry.cm.IW_LIMIT)), "iy": abs(float(carry.cm.IY_LIMIT))}
            for i, step in enumerate(STEPS):
                sel = M[ph == i]
                if not len(sel):
                    continue
                out = {**base, "step": step, "n": int(len(sel))}
                for r in (0, 1):
                    b = 3 + r * NR

                    def col(name, sel=sel, b=b):
                        return sel[:, b + RCOLS.index(name)]

                    yaw, iw, iy, cw, cl = col("yaw"), col("iw"), col("iy"), col("cmdw"), col("cmdl")
                    tail = slice(max(0, len(sel) - 100), len(sel))
                    out[f"r{r}"] = {
                        "yaw": [whole(med(yaw), 1e3), whole(yaw.min(), 1e3), whole(yaw.max(), 1e3), whole(yaw[-1], 1e3), whole(med(yaw[tail]), 1e3)],
                        "iw": [whole(med(iw), 1e4), whole(iw.min(), 1e4), whole(iw.max(), 1e4), int(round(1000 * float((np.abs(iw) >= 0.999 * limit["iw"]).mean())))],
                        "iy": [whole(med(iy), 1e4), whole(iy.min(), 1e4), whole(iy.max(), 1e4), int(round(1000 * float((np.abs(iy) >= 0.999 * limit["iy"]).mean())))],
                        "cmdw": [whole(med(cw), 1e3), whole(cw.min(), 1e3), whole(cw.max(), 1e3), whole(med(cw[tail]), 1e3)],
                        "cmdl": [whole(med(cl), 1e3), whole(cl.min(), 1e3), whole(cl.max(), 1e3), int(round(1000 * float((np.abs(cl) >= 0.2 - 1e-6).mean())))],
                        "lat": [whole(med(col("lat")), 1e4), whole(col("lat")[-1], 1e4), whole(np.abs(col("lat")).max(), 1e4)],
                        "side": [whole(med(col("side")), 1e4), whole(col("side")[-1], 1e4), whole(med(col("side")[tail]), 1e4)],
                        "arms": [whole(med(col(c)[tail]), 1e3) for c in ("spL", "spR", "elL", "elR")],
                    }  # fmt: skip
                emit("SQP", out)

    def tick(self, dt):
        p = getattr(self, "_sq", None)
        if p is None:
            p = self._sq = Probe(self)
        if self.done:
            return tick0(self, dt)
        p.before(self)
        out = tick0(self, dt)
        p.after(self)
        return out

    ff = {"yaw": 0.0, "lat": 0.0, "side": None}
    if any(k in EXPERIMENT for k in PSEUDO):
        cm = carry.cm

        def yaw_cmd(yerr, iw, turn=cm.TURN_MAX, w_ff=0.0):  # the experiment: the same sum plus a feed-forward, then the same clip
            return cm.clip(cm.KP_W * yerr + cm.KI_W * iw + ff["yaw"] + w_ff, -turn, turn)

        def lateral_cmd(by, iy, side=cm.SIDE_MAX, y_ff=0.0):
            side = side if ff["side"] is None else min(side, ff["side"])
            return cm.clip(cm.KP_Y * by + cm.KI_Y * iy + ff["lat"] + y_ff, -side, side)

        cm.yaw_cmd, cm.lateral_cmd = yaw_cmd, lateral_cmd
    FF_IN = {1: ("ready", "reach", "seat", "grip"), 2: ("ready", "reach", "seat", "grip", "lift")}.get(int(EXPERIMENT.get("FF_PHASES", 3)), STEPS)

    def drive(self, r, tx, ty, *a, **k):
        on = float(self.w.sim.arm_blend[r]) if self.phase in FF_IN else 0.0
        ff["yaw"] = EXPERIMENT.get("YAW_FF", 0.0) * on
        ff["lat"] = EXPERIMENT.get("LAT_FF", 0.0) * on
        ff["side"] = EXPERIMENT.get("STILL_SIDE") if self.phase in ("grip", "lift") else None
        if "CARRY_LAT_FF" in EXPERIMENT and self.phase in ("carry", "lower"):
            ff["lat"] = EXPERIMENT["CARRY_LAT_FF"] * (carry.smooth(self.t / 2.5) if self.phase == "carry" else 1.0)
        out = drive0(self, r, tx, ty, *a, **k)
        p = getattr(self, "_sq", None)
        if p is not None:
            p.drive[r] = (float(tx), float(ty))
        return out

    def hands(self, *a, **k):
        out = hands0(self, *a, **k)
        p = getattr(self, "_sq", None)
        if p is not None:
            p.herr = float(out)
        return out

    carry.CarryTask.tick, carry.CarryTask._drive, carry.CarryTask._hands = tick, drive, hands
    return probes


# ---- one carry, as tests/test_carry.py and tests/measure_envelope.py start it ---------------


def run(seed: int, mode: str) -> int:
    _setup(mode)
    probes = install({"seed": seed, "start": mode})
    from sim.world import World  # noqa: PLC0415

    w = World(seed=seed)
    for _ in range(50):
        w.tick()
    answer = w.carry()
    if not answer["ok"]:
        emit("SQ", {"seed": seed, "start": mode, "outcome": "refused", "message": answer["message"]})
        return 1
    for _ in range(MAX_TICKS):
        if w.carry_task is None:
            break
        w.tick()
    unfinished = w.carry_task is not None
    for _ in range(POST_TICKS):
        w.tick()
    c, s = w.cargo(), w.status()
    p = probes[0] if probes else None
    emit("SQPOST", {"seed": seed, "start": mode, "unfinished": unfinished, "cargo": c["state"], "cargo_xyz": [c["x"], c["y"], c["z"]],
                    "bar_y_dmm": int(round((float(w.sim.beam_pose()[0][1]) - p.beam_y0) * 1e4)) if p else None,
                    "upright": {k: bool(v["upright"]) for k, v in s.items()}, "down": [bool(d) for d in w.sim.down]})  # fmt: skip
    return 0


def wrap(module: str, seed: str) -> int:
    _setup("asis")
    install({"seed": int(seed), "start": module.rsplit(".", 1)[-1]})
    sys.argv = [module, seed]
    runpy.run_module(module, run_name="__main__", alter_sys=True)
    return 0


# ---- the experiment: turn rate against yaw command, open loop -----------------------------


def yawmap(seed: int, mode: str) -> int:  # noqa: PLR0915
    """Three arm poses: the policy's own arms (before the carry), the `ready` pose (hands
    low, palms up, 1 m back from the bar) and the `seat` pose (hands at bar height at the
    bar). In each, the carry task is frozen and the commands the policy gets are replaced at
    `G1Sim.step`: a proportional hold of the spot it stood on (no integrals), and a fixed yaw
    command for 2 s. The turn rate is the heading change over the last 1.2 s."""
    _setup(mode)
    import numpy as np  # noqa: PLC0415

    import sim.carry as carry  # noqa: PLC0415
    import sim.g1sim as g1  # noqa: PLC0415
    from sim.world import World  # noqa: PLC0415

    step0, tick0 = g1.G1Sim.step, carry.CarryTask.tick
    ctl = {"cmd": None, "frozen": False}

    def step(self, commands):
        return step0(self, ctl["cmd"] if ctl["cmd"] is not None else commands)

    def tick(self, dt):
        if not ctl["frozen"]:
            tick0(self, dt)

    g1.G1Sim.step, carry.CarryTask.tick = step, tick
    w = World(seed=seed)
    sim = w.sim
    for _ in range(50):
        w.tick()

    def stage(label: str, cmds, ticks: int = 100, settle: int = 40, hold: bool = True):
        anchor = [sim.pose(r)[:2] for r in (0, 1)]
        for c in cmds:
            acc = [0.0, 0.0]
            last = [sim.pose(r)[2] for r in (0, 1)]
            mark = [0.0, 0.0]
            p0 = [sim.pose(r)[:2] for r in (0, 1)]
            pm = p0
            for k in range(ticks):
                cmd = np.zeros((sim.n, 3), dtype=np.float32)
                for r in (0, 1):
                    x, y, yaw = sim.pose(r)
                    ex, ey = anchor[r][0] - x, anchor[r][1] - y
                    cs, sn = math.cos(yaw), math.sin(yaw)
                    bx, by = cs * ex + sn * ey, -sn * ex + cs * ey
                    lin = (float(np.clip(1.5 * bx, -0.3, 0.3)), float(np.clip(1.5 * by, -0.2, 0.2))) if hold else (0.0, 0.0)
                    cmd[r] = (lin[0], lin[1], c)
                ctl["cmd"] = cmd
                w.tick()
                for r in (0, 1):
                    yaw = sim.pose(r)[2]
                    acc[r] += carry.wrap(yaw - last[r])
                    last[r] = yaw
                if k == settle - 1:
                    mark = list(acc)
                    pm = [sim.pose(r)[:2] for r in (0, 1)]
            span = (ticks - settle) * DT
            pe = [sim.pose(r)[:2] for r in (0, 1)]
            emit("YM", {
                "seed": seed, "start": mode, "pose": label, "hold": hold, "cmd_mrad": int(round(c * 1000)),
                "rate_mrad": [int(round((acc[r] - mark[r]) / span * 1000)) for r in (0, 1)],
                "turned_mdeg": [int(round(math.degrees(acc[r]) * 1000)) for r in (0, 1)],
                "yaw_end_mdeg": [int(round(math.degrees(last[r]) * 1000)) for r in (0, 1)],
                "vx_mm": [int(round((pe[r][0] - pm[r][0]) / span * 1000)) for r in (0, 1)],
                "vy_mm": [int(round((pe[r][1] - pm[r][1]) / span * 1000)) for r in (0, 1)],
                "down": [bool(d) for d in sim.down],
            })  # fmt: skip
            if any(sim.down):
                return False
        ctl["cmd"] = None
        return True

    sweep = (0.0, -0.15, 0.15, -0.3, 0.3, -0.45, 0.45, -0.6, 0.6, 0.0)
    if not stage("own_arms", sweep) or not stage("own_arms", (0.0, 0.0), hold=False):
        return 0
    if not w.carry()["ok"]:
        print("YM carry refused", flush=True)
        return 1
    task = w.carry_task

    def until(pred, cap=50 * 60):
        for _ in range(cap):
            if w.carry_task is None or pred():
                break
            w.tick()
        return w.carry_task is not None and pred()

    if not until(lambda: task.phase == "reach"):
        print(f"YM never reached `reach`: {task.phase} {task.result}", flush=True)
        return 0
    ctl["frozen"] = True
    ok = stage("ready_pose", sweep) and stage("ready_pose", (0.0, 0.0), hold=False)
    ctl["frozen"] = False
    if not ok:
        return 0
    if not until(lambda: task.phase == "seat" and task.n >= 150):
        print(f"YM never reached `seat`: {task.phase} {task.result}", flush=True)
        return 0
    ctl["frozen"] = True
    if stage("seat_pose", sweep):
        stage("seat_pose", (0.0, 0.0), hold=False)
    return 0


def stepmap(seed: int, mode: str) -> int:  # noqa: PLR0915
    """An EXPERIMENT, in the `seat` pose (hands at the bar, grips not engaged, the task frozen
    1.5 s into `seat`): which commands make the standing policy move at all. Each segment
    gives it a fixed command (forward, sideways, yaw) for 2 s; an axis given as None holds
    the spot it stood on with a proportional term. Reported over the last 1.2 s: turn rate,
    body-frame velocity, the largest lean, and how high a foot was lifted."""
    _setup(mode)
    import numpy as np  # noqa: PLC0415

    import sim.carry as carry  # noqa: PLC0415
    import sim.g1sim as g1  # noqa: PLC0415
    from sim.world import World  # noqa: PLC0415

    step0, tick0 = g1.G1Sim.step, carry.CarryTask.tick
    ctl = {"cmd": None, "frozen": False}

    def step(self, commands):
        return step0(self, ctl["cmd"] if ctl["cmd"] is not None else commands)

    def tick(self, dt):
        if not ctl["frozen"]:
            tick0(self, dt)

    g1.G1Sim.step, carry.CarryTask.tick = step, tick
    w = World(seed=seed)
    sim = w.sim
    for _ in range(50):
        w.tick()
    if not w.carry()["ok"]:
        print("YM carry refused", flush=True)
        return 1
    task = w.carry_task
    for _ in range(50 * 80):
        if w.carry_task is None or (task.phase == "seat" and task.n >= 75):
            break
        w.tick()
    if w.carry_task is None or task.phase != "seat":
        print(f"YM never reached `seat`: {task.phase} {task.result}", flush=True)
        return 0
    ctl["frozen"] = True

    def feet_z(r):
        bq = sim.state_0.body_q.numpy()
        return [float(bq[r * sim.bodies_per_robot + i][2]) for i in sim.foot_local]

    def segment(label, fwd, lat, yawc, ticks=100, settle=40):
        anchor = [sim.pose(r)[:2] for r in (0, 1)]
        acc, mark = [0.0, 0.0], [0.0, 0.0]
        last = [sim.pose(r)[2] for r in (0, 1)]
        pm = [sim.pose(r)[:2] for r in (0, 1)]
        lean, lift = [0.0, 0.0], [0.0, 0.0]
        z0 = [min(feet_z(r)) for r in (0, 1)]
        for k in range(ticks):
            cmd = np.zeros((sim.n, 3), dtype=np.float32)
            for r in (0, 1):
                x, y, yaw = sim.pose(r)
                ex, ey = anchor[r][0] - x, anchor[r][1] - y
                cs, sn = math.cos(yaw), math.sin(yaw)
                bx, by = cs * ex + sn * ey, -sn * ex + cs * ey
                cmd[r] = (
                    float(np.clip(1.5 * bx, -0.3, 0.3)) if fwd is None else fwd,
                    float(np.clip(1.5 * by, -0.2, 0.2)) if lat is None else lat,
                    yawc,
                )
            ctl["cmd"] = cmd
            w.tick()
            for r in (0, 1):
                yaw = sim.pose(r)[2]
                acc[r] += carry.wrap(yaw - last[r])
                last[r] = yaw
                lean[r] = max(lean[r], math.degrees(math.acos(min(1.0, max(-1.0, sim.tilt_cos(r))))))
                lift[r] = max(lift[r], max(feet_z(r)) - z0[r])
            if k == settle - 1:
                mark = list(acc)
                pm = [sim.pose(r)[:2] for r in (0, 1)]
        span = (ticks - settle) * DT
        vb = []
        for r in (0, 1):
            x, y, yaw = sim.pose(r)
            dx, dy = (x - pm[r][0]) / span, (y - pm[r][1]) / span
            cs, sn = math.cos(yaw), math.sin(yaw)
            vb.append((cs * dx + sn * dy, -sn * dx + cs * dy))
        emit("YM", {
            "seed": seed, "start": mode, "pose": label, "cmd": [None if fwd is None else int(round(fwd * 1000)), None if lat is None else int(round(lat * 1000)), int(round(yawc * 1000))],
            "rate_mrad": [int(round((acc[r] - mark[r]) / span * 1000)) for r in (0, 1)],
            "yaw_end_mdeg": [int(round(math.degrees(last[r]) * 1000)) for r in (0, 1)],
            "vfwd_mm": [int(round(vb[r][0] * 1000)) for r in (0, 1)], "vlat_mm": [int(round(vb[r][1] * 1000)) for r in (0, 1)],
            "lean_mdeg": [int(round(lean[r] * 1000)) for r in (0, 1)], "foot_lift_mm": [int(round(lift[r] * 1000)) for r in (0, 1)],
            "down": [bool(d) for d in sim.down],
        })  # fmt: skip
        return not any(sim.down)

    plan = [("seat_yaw", None, None, c) for c in (-0.4, -0.6, -0.7, -0.8, -1.0, -0.4, 0.2, 0.25, 0.3, -0.4)]
    plan += [("seat_lat", None, c, -0.4) for c in (-0.1, 0.1, -0.15, 0.15, -0.2, 0.2, -0.3, 0.3)]
    plan += [("seat_fwd", c, None, -0.4) for c in (0.05, -0.05, 0.1, -0.1, 0.15, -0.15)]
    plan += [("seat_lat_yaw0", None, c, 0.0) for c in (-0.1, 0.1, -0.2, 0.2)]
    for label, fwd, lat, yawc in plan:
        if not segment(label, fwd, lat, yawc):
            break
    return 0


# ---- tables from job logs (stdlib only) ---------------------------------------------------


def _pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    i = (len(xs) - 1) * q
    lo, hi = int(math.floor(i)), int(math.ceil(i))
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def _mmm(xs, k=1.0, nd=1):
    xs = [x for x in xs if x is not None]
    if not xs:
        return "-"
    return f"{min(xs) / k:.{nd}f} / {_pct(xs, 0.5) / k:.{nd}f} / {max(xs) / k:.{nd}f}"


def analyse(paths: list[str]) -> int:  # noqa: PLR0912, PLR0915
    """Per variant and seed set (the `#####` header lines cloud/square.sh prints say which)."""
    groups: dict = {}
    for path in paths:
        key = None
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.startswith("##### "):
                    kv = dict(p.split("=", 1) for p in line[6:].split() if "=" in p)
                    key = (kv.get("variant", "?"), kv.get("mode", "?"))
                    continue
                tag, _, body = line.partition(" ")
                if tag not in ("SQ", "SQP", "SQM", "SQPOST") or key is None:
                    continue
                try:
                    obj = json.loads(body)
                except ValueError:
                    continue
                if obj.get("carry", 0) != 0:
                    continue
                g = groups.setdefault(key, {})
                run_ = g.setdefault(obj["seed"], {"SQP": {}})
                if tag == "SQP":
                    run_["SQP"][obj["step"]] = obj
                else:
                    run_[tag] = obj
    for (variant, mode), g in sorted(groups.items()):
        runs = [r for r in g.values() if "SQ" in r]
        print(f"\n=== variant {variant}, {mode}: {len(runs)} carries (seeds {min(g)}-{max(g)})")
        outs: dict = {}
        for r in runs:
            sq = r["SQ"]
            o = sq["outcome"] + (f" ({sq['why']})" if sq.get("why") else "")
            outs.setdefault(o, []).append(sq["seed"])
        for o, seeds in sorted(outs.items(), key=lambda kv: -len(kv[1])):
            print(f"  {len(seeds):4d} {o}" + ("" if o == "delivered" else f": seeds {sorted(seeds)}"))
        by: dict = {}
        for r in runs:
            for frm, ticks, how in r["SQ"].get("trans", []):
                d = by.setdefault(frm, {})
                d.setdefault(how, []).append(ticks)
        for step in STEPS:
            if step in by:
                print(f"  {step:9s} " + "; ".join(f"{how} {len(t)} (ticks {min(t)}/{_pct(t, 0.5):.0f}/{max(t)})" for how, t in sorted(by[step].items())))
        for where in ("reach_exit", "seat_exit", "engage"):
            snaps = [r["SQ"][where] for r in runs if r["SQ"].get(where)]
            if not snaps:
                continue
            print(f"  at {where} ({len(snaps)} runs), min / median / max:")
            for rr, name in ((0, "alpha"), (1, "bravo")):
                yaw = [s["yaw_mdeg"][rr] for s in snaps]
                print(f"    {name}: heading deg {_mmm(yaw, 1e3, 2)}; |heading| under 2.5 in {sum(1 for v in yaw if abs(v) < 2500)}; side mm {_mmm([s['side_dmm'][rr] for s in snaps], 10)};"
                      f" |side| under 12 in {sum(1 for s in snaps if abs(s['side_dmm'][rr]) < 120)}; iw {_mmm([s['iw_e4'][rr] for s in snaps], 1e4, 3)}; iy {_mmm([s['iy_e4'][rr] for s in snaps], 1e4, 3)};"
                      f" yaw cmd rad/s {_mmm([s['cmdw_mrad'][rr] for s in snaps], 1e3, 2)}")  # fmt: skip
            both = sum(1 for s in snaps if all(abs(v) < 2500 for v in s["yaw_mdeg"]) and all(abs(v) < 120 for v in s["side_dmm"]))
            print(f"    both robots within 2.5 deg and 12 mm: {both} of {len(snaps)}")
            if where == "engage":
                print(f"    worst hand from the bar's centre line mm {_mmm([s.get('grip_off_dmm') for s in snaps], 10)}; hand midpoint vs 0.5 m, mm: alpha {_mmm([s['mid_dmm'][0] for s in snaps], 10)}, bravo {_mmm([s['mid_dmm'][1] for s in snaps], 10)}")
        deliv = [r for r in runs if r["SQ"]["outcome"] == "delivered"]
        rel = [r["SQ"]["release"] for r in deliv if r["SQ"].get("release")]
        if rel:
            y = [s["bar_y_dmm"] for s in rel]
            print(f"  delivered ({len(deliv)}): bar let go, mm left of the lane {_mmm(y, 10)} (over 140: {sum(1 for v in y if abs(v) > 1400)}, over 150: {sum(1 for v in y if abs(v) > 1500)});"
                  f" past the far rack mm {_mmm([s['bar_dx_dmm'] for s in rel], 10)}; bar yaw deg {_mmm([s['bar_yaw_mdeg'] for s in rel], 1e3, 2)}")  # fmt: skip
            print(f"    robots off their slots then, mm: alpha {_mmm([s['lat_dmm'][0] for s in rel], 10)}, bravo {_mmm([s['lat_dmm'][1] for s in rel], 10)}")
        ob = [r["SQ"]["offbar_dmm"] for r in deliv]
        if ob:
            print(f"  delivered: worst hand off the bar while walking (test_carry's measure) mm {_mmm(ob, 10)}; at or over 30 mm: {sum(1 for v in ob if v >= 300)} of {len(ob)};"
                  f" worst lean with the grips engaged deg {_mmm([r['SQ']['lean_held_mdeg'] for r in deliv], 1e3, 2)}")  # fmt: skip
        for step in ("reach", "seat", "grip", "lift", "carry", "lower"):
            ps = [r["SQP"][step] for r in deliv if step in r["SQP"]]
            if not ps:
                continue
            for rr, name in ((0, "alpha"), (1, "bravo")):
                q = [p[f"r{rr}"] for p in ps]
                print(f"  {step:6s} {name}: median heading deg {_mmm([v['yaw'][0] for v in q], 1e3, 2)}; median iw {_mmm([v['iw'][0] for v in q], 1e4, 3)}; runs with iw on its limit half the step or more:"
                      f" {sum(1 for v in q if v['iw'][3] >= 500)}; median yaw cmd {_mmm([v['cmdw'][0] for v in q], 1e3, 2)}; median iy {_mmm([v['iy'][0] for v in q], 1e4, 3)};"
                      f" iy on its limit half or more: {sum(1 for v in q if v['iy'][3] >= 500)}; lateral cmd on its clip, permille of ticks {_mmm([v['cmdl'][3] for v in q], 1, 0)}")  # fmt: skip
        mons = [r["SQM"] for r in deliv if "SQM" in r]
        if mons:
            print("  monitor, delivered runs: largest reading per guarded step (max over runs / median of run maxima)")
            for step in ("lift", "carry", "lower"):
                keys = ("lean", "hand", "tilt", "rate", "slip", "roll")
                vals = {k: [m["max"][step][k] for m in mons if m.get("max") and step in m["max"]] for k in keys}
                print(f"    {step:6s} " + ", ".join(f"{k} {max(v)} / {_pct(v, 0.5):.0f}" for k, v in vals.items() if v))
            lt = [m["lift_ticks"] for m in mons if m.get("lift_ticks")]
            print(f"    lift ticks {_mmm(lt, 1, 0)}")
        offs = [r["SQM"] for r in runs if "SQM" in r and r["SQM"].get("called_off")]
        for m in offs:
            c = m["called_off"]
            print(f"  called off: seed {m['seed']} {c.get('answer')} in {c.get('step')} tick {c.get('tick')}: " + ", ".join(f"{k} {c[k]}" for k in ("lean_a", "lean_b", "hand", "tilt", "rate", "slip", "roll") if k in c))
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "analyse":
        return analyse(argv[2:])
    if len(argv) >= 4 and argv[1] == "run":
        return run(int(argv[2]), argv[3])
    if len(argv) >= 4 and argv[1] == "wrap":
        return wrap(argv[2], argv[3])
    if len(argv) >= 4 and argv[1] == "yawmap":
        return yawmap(int(argv[2]), argv[3])
    if len(argv) >= 4 and argv[1] == "stepmap":
        return stepmap(int(argv[2]), argv[3])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
