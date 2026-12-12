"""Measure how true the carry proofs' assumptions are in the running simulation.

The Lean theorems (lean/README.md) are about a model: the bar is not accelerating much,
the grasp points are where they should be, the bar's roll and tilt are small, each robot
leans less than the release limit. This script runs one full two-robot carry for a seed
and records, on EVERY 50 Hz tick, the quantities those assumptions are about. It prints
compact per-step summaries; the raw per-tick data stays in memory and is thrown away.

    python -m tests.measure_envelope run   <seed> [fast|normal]   # one carry, observed
    python -m tests.measure_envelope plain <seed> [fast|normal]   # the same carry, unobserved
    python3 tests/measure_envelope.py analyse <log> [<log> ...]   # tables from job logs (stdlib only)

`fast` starts the robots beside the pickup rack (VOICE_G1_STARTS="7.6,0,0;7.6,1,0", see
AGENTS.md); `normal` uses the start positions of sim/world.py. Run it in the cloud
(cloud/measure.sh), never on the 8 GB Mac. `analyse` needs no numpy and no simulator.

It only reads. The observer wraps four methods (`CarryTask._drive`, `_hands`, `_ask` and
`G1Sim._grip_wrench`) to note what they were given and what they returned, and passes both
through untouched. `plain` runs the same carry with nothing wrapped and nothing read but
the step and the bar's position; its TRC lines must equal those of `run` (cloud/measure.sh
checks that with CHECK=...).

When a row is taken. Row n is read just before `World.tick()` number n: the state the
carry's own decision for that tick is taken on. Everything in the row is known at that
moment (a monitor running at the top of the tick could use it):
  * poses, velocities, forces: the state after the physics of tick n-1
  * accelerations: backward difference of the bar's velocity over the tick just simulated
  * commands and integrators: the ones in force during the tick just simulated
  * the step label: the step the task was in during the tick just simulated
The facts the step table was asked on tick n, and whether the step then changed, are
attached to row n afterwards.

Units of the printed integers (README of the results: docs-internal/envelope-results.md):
  dmm    tenths of a millimetre          mN      millinewtons
  mdeg   millidegrees                    mm/s    millimetres per second
  mm/s2  millimetres per second squared  mdeg/s  millidegrees per second
  e-4    1/10000 of the native unit (a share: 0.01 %; an integrator: 1e-4 m s or rad s)
  mNm    millinewton metres

Printed lines (one JSON object after the tag):
  RUN     outcome of the carry and run-level checks
  TR      one per step change: tick, how it advanced (check / timeout / clock), the facts
  GRIP    where each hand's spring was anchored on the bar when the grips engaged
  ST      per step and group: for each quantity [n, max|x|, tick of max|x|, p99.9|x|, p99|x|,
          median|x|, min x, max x, mean x, tick of min x, tick of max x]
  CONTACT carry only: the ticks on which something other than gravity and the grips pushed
          on the bar (0.5 N or more), and where the bar was then
  STRICT  reach and seat: how far the strict test was from passing
  REC     runs that did not deliver: per held step, the record-setting ticks of each |x|
          (thinned to 2 % steps), from which the first tick over any threshold can be read;
          eight quantities to a line
  TAIL    runs that did not deliver: the last 150 ticks of a few quantities, six to a line
          (the job log cuts lines at 16384 characters)
  TRC     step changes with the bar's position at full precision (for the unobserved check)
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

FAST_STARTS = "7.6,0,0;7.6,1,0"
DT = 1.0 / 50
GRAVITY = 9.81
STEPS = ("approach", "ready", "reach", "seat", "grip", "lift", "carry", "lower", "let_go", "retreat")
HELD_STEPS = ("lift", "carry", "lower", "let_go")
MAX_TICKS = 50 * 175  # every timeout of the ten steps adds up to 161 s
POST_TICKS = 250  # watched after the task ends: does a robot go down, where does the bar end up
RACK_N = 0.5  # rack force on the bar, N, above which a tick counts as "on the rack"
LP_ALPHA = 1.0 - 0.9**4  # per tick; the same low-pass sim.loads() has (0.9 per 5 ms substep)
TAIL_TICKS = 150

SCALE = {"dmm": 1e4, "mN": 1e3, "mdeg": 1e3, "mm/s": 1e3, "mm/s2": 1e3, "mdeg/s": 1e3, "e-4": 1e4, "mNm": 1e3}

# ---- the quantities -------------------------------------------------------------------
# (name, group, unit, what it is). Lengths are in metres, angles in degrees, forces in
# newtons before scaling; SCALE turns them into the integers that are printed.
Q: list[tuple[str, str, str, str]] = []


def _q(name: str, group: str, unit: str, what: str):
    Q.append((name, group, unit, what))


_q("bar_x", "bar", "dmm", "bar centre x minus the pickup rack's x")
_q("bar_y", "bar", "dmm", "bar centre y minus its y when the carry started")
_q("bar_z", "bar", "dmm", "bar centre height above where it rests on the rack (the lift check's `clear`)")
_q("bar_zerr", "bar", "dmm", "bar centre height minus the height the hands are asked to hold it at (CarryTask.zd); grips engaged only")
_q("end_dx", "bar", "dmm", "worse of the two rack posts: fore-aft distance of the bar's centre line, where it crosses the post's y, from the nearer rack's x")
_q("post_clear", "bar", "dmm", "lower of the two rack posts: height of the bar's underside above the rack top where the centre line crosses the post's y (tilt and roll included)")
_q("drop_dx", "bar", "dmm", "bar centre x minus the far rack's x (only once the bar is past half way)")
_q("bar_lead", "bar", "dmm", "bar centre x minus (mean robot x + X_REACH): how far ahead of the pair's reach the bar is")
_q("bar_vx", "bar", "mm/s", "bar centre velocity, x")
_q("bar_vy", "bar", "mm/s", "bar centre velocity, y")
_q("bar_vz", "bar", "mm/s", "bar centre velocity, z")
_q("az_raw", "bar", "mm/s2", "vertical acceleration of the bar centre: velocity difference over one tick, unfiltered")
_q("az_lp", "bar", "mm/s2", "az_raw low-passed like sim.loads()")
_q("ax_raw", "bar", "mm/s2", "fore-aft acceleration, unfiltered")
_q("ay_raw", "bar", "mm/s2", "along-the-bar (world y) acceleration, unfiltered")
_q("a_raw", "bar", "mm/s2", "magnitude of the bar centre's acceleration, unfiltered")
_q("a_lp", "bar", "mm/s2", "magnitude of the low-passed acceleration vector")
_q("tilt", "bar", "mdeg", "long axis from horizontal (sim.beam_tilt)")
_q("roll", "bar", "mdeg", "rotation of the section about the long axis, from the quaternion: atan2(x_axis.z, z_axis.z)")
_q("roll_a", "bar", "e-4", "vertical component of the bar's fore-aft axis (the `a` of lean/CarryProofs/LiftGate.lean)")
_q("bar_yaw", "bar", "mdeg", "heading of the long axis from world +y")
_q("roll_rate", "bar", "mdeg/s", "angular velocity about the long axis")
_q("corner", "bar", "dmm", "lowest corner of the bar above the rack top (Lean: z - HX|a| - HY|s| - HZ|b| - RACK_TOP)")
_q("pair_xgap", "bar", "dmm", "robot 0 x minus robot 1 x")
_q("pair_lean", "bar", "mdeg", "larger of the two robots' lean from vertical (what the 22 degree watch tests)")
_q("pair_pitch", "bar", "mdeg", "larger of the two robots' forward pitch (what eases the walking pace)")

for _h in ("00", "01", "10", "11"):
    _q(f"fz_{_h}", "force", "mN", f"upward force of hand {_h} (robot, side; 0 left 1 right) on the bar, low-passed as sim.loads()")
_q("load_0", "force", "mN", "robot 0's load: its two hands, low-passed")
_q("load_1", "force", "mN", "robot 1's load")
_q("fsum_lp", "force", "mN", "sum of the four low-passed hand forces minus the bar's weight")
_q("fsum_sub", "force", "mN", "mean over the tick's four substeps of the instantaneous total grip lift, minus the weight")
_q("ma_z", "force", "mN", "bar mass times az_raw")
_q("ma_z_lp", "force", "mN", "bar mass times az_lp")
_q("ma_tot", "force", "mN", "bar mass times a_raw")
_q("f_rack", "force", "mN", "vertical force on the bar from anything but gravity and the grips: m az_raw + weight - mean substep lift")
_q("share_err", "force", "e-4", "robot 0's share of the measured hand load minus one half (only when the load is over 1 N)")
_q("share_gap", "force", "e-4", "measured share minus the share the anchor midpoints imply with each robot's hands loaded equally")
_q("lever_gap", "force", "e-4", "measured share minus the lever-rule share from the force-weighted support points")
_q("mom", "force", "mNm", "moment of the four low-passed hand forces about the bar's centre, along the bar")
_q("own_0", "force", "mN", "robot 0: left hand force minus right hand force")
_q("own_1", "force", "mN", "robot 1: left hand force minus right hand force")
_q("fx_0", "force", "mN", "robot 0: fore-aft force of its hands on the bar, low-passed")
_q("fx_1", "force", "mN", "robot 1: fore-aft force of its hands on the bar, low-passed")

for _h in ("00", "01", "10", "11"):
    _q(f"offx_{_h}", "hand", "dmm", f"grasp point {_h} from the bar's centre line, fore-aft, in the bar's frame")
    _q(f"offz_{_h}", "hand", "dmm", f"grasp point {_h} from the bar's centre line, vertical, in the bar's frame")
_q("offw_max", "hand", "dmm", "worst hand from the bar's centre line as tests/test_carry.py measures it (world x and z)")
for _h in ("00", "01", "10", "11"):
    _q(f"strx_{_h}", "hand", "dmm", f"grip spring {_h} stretch (grasp point minus its anchor on the bar), fore-aft")
    _q(f"stry_{_h}", "hand", "dmm", f"grip spring {_h} stretch, along the bar")
    _q(f"strz_{_h}", "hand", "dmm", f"grip spring {_h} stretch, vertical")
_q("mid_0", "hand", "dmm", "robot 0: distance of its hand midpoint from the bar's centre along the bar, minus the planned 0.5 m")
_q("mid_1", "hand", "dmm", "robot 1: the same")
_q("half_0", "hand", "dmm", "robot 0: half the distance between its two hands along the bar")
_q("half_1", "hand", "dmm", "robot 1: the same")
_q("servo_err", "hand", "dmm", "what CarryTask._hands returned: worst hand's distance from its servo target")

for _r in (0, 1):
    _g = f"rob{_r}"
    _q(f"lean_{_r}", _g, "mdeg", "lean from vertical: acos(tilt_cos)")
    _q(f"pitch_{_r}", _g, "mdeg", "lean about the robot's lateral axis, forward positive (sim.pitch)")
    _q(f"side_{_r}", _g, "mdeg", "lean about the robot's forward axis, to its left positive")
    _q(f"vfwd_{_r}", _g, "mm/s", "pelvis speed along its heading (position difference over one tick)")
    _q(f"vlat_{_r}", _g, "mm/s", "pelvis speed to its left")
    _q(f"yaw_{_r}", _g, "mdeg", "heading; the carry faces 0")
    _q(f"lat_{_r}", _g, "dmm", "pelvis y minus its slot")
    _q(f"handlat_{_r}", _g, "dmm", "hand midpoint y minus its slot (the lateral error the reach and seat tests use)")
    _q(f"xerr_{_r}", _g, "dmm", "the position hold's x target minus pelvis x")
    _q(f"pz_{_r}", _g, "dmm", "pelvis height")
    _q(f"ix_{_r}", _g, "e-4", "forward integrator state (limit 0.3)")
    _q(f"iy_{_r}", _g, "e-4", "lateral integrator state (limit 0.08)")
    _q(f"iw_{_r}", _g, "e-4", "heading integrator state (limit 0.2)")
    _q(f"cmdf_{_r}", _g, "mm/s", "forward command given to the walking policy")
    _q(f"cmdl_{_r}", _g, "mm/s", "lateral command")
    _q(f"cmdw_{_r}", _g, "mdeg/s", "yaw-rate command")
    _q(f"shift_{_r}", _g, "dmm", "load-shifting height difference (clamp 15 mm)")
    _q(f"slip_{_r}", _g, "mm/s", "stance-foot sliding speed, low-passed (sim.slip)")
    _q(f"prate_{_r}", _g, "mdeg/s", "rate of change of pitch (difference over one tick)")
    _q(f"splo_{_r}", _g, "mdeg", "scripted shoulder-pitch offset's distance above its lower clamp (-0.9 rad), worse arm; 0 = on the clamp")
    _q(f"sphi_{_r}", _g, "mdeg", "scripted shoulder-pitch offset's distance below its upper clamp (0.35 rad), worse arm")
    _q(f"ello_{_r}", _g, "mdeg", "scripted elbow offset's distance above its lower clamp (-0.9 rad), worse arm")
    _q(f"elhi_{_r}", _g, "mdeg", "scripted elbow offset's distance below its upper clamp (0.8 rad), worse arm")

IDX = {name: i for i, (name, _, _, _) in enumerate(Q)}
UNIT = {name: unit for name, _, unit, _ in Q}
GROUPS = ("bar", "force", "hand", "rob0", "rob1")
# what a step change line carries (read from the row of that tick)
SNAP = ("bar_x", "bar_y", "bar_z", "tilt", "roll", "roll_a", "corner", "bar_yaw", "az_raw", "a_raw", "fz_00", "fz_01", "fz_10", "fz_11",
        "fsum_lp", "share_err", "lean_0", "lean_1", "pitch_0", "pitch_1", "yaw_0", "yaw_1", "lat_0", "lat_1", "handlat_0", "handlat_1",
        "pair_xgap", "offw_max", "mid_0", "mid_1", "ix_0", "ix_1", "shift_0", "shift_1")  # fmt: skip
TAIL = ("lean_0", "lean_1", "pitch_0", "pitch_1", "prate_0", "prate_1", "drop_dx", "end_dx", "post_clear", "side_0", "side_1", "vfwd_0", "vfwd_1", "slip_0", "slip_1", "az_raw", "a_raw",
        "roll", "tilt", "fsum_lp", "share_err", "bar_lead", "pair_xgap", "offw_max", "bar_z")  # fmt: skip
PRIMARY = {"approach": ("lined_up",), "ready": ("hands_low",), "reach": ("in_place",), "seat": ("seated",), "grip": (),
           "lift": ("clear", "level", "even", "steady"), "carry": ("at_rack",), "lower": ("down", "unloaded", "settled"),
           "let_go": (), "retreat": ("back",)}  # fmt: skip


def how_advanced(step: str, facts: dict) -> str:
    """check: the step's own test was true on that tick; timeout: it was not and `late` was; clock: the step only has a timer."""
    wanted = PRIMARY.get(step, ())
    if not wanted:
        return "clock"
    if all(facts.get(k) for k in wanted):
        return "check"
    return "timeout" if facts.get("late") else "other"


def emit(tag: str, obj: dict):
    print(tag + " " + json.dumps(obj, separators=(",", ":"), sort_keys=True), flush=True)


def _setup(mode: str):
    if mode == "fast":
        os.environ["VOICE_G1_STARTS"] = FAST_STARTS
    elif mode == "normal":
        os.environ.pop("VOICE_G1_STARTS", None)
    else:
        raise SystemExit(f"start must be fast or normal, not {mode!r}")
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)


def _trc(mode: str, seed: int, text: str):
    print(f"TRC {mode} {seed} {text}", flush=True)


def _trc_step(w, task, before: str, mode: str, seed: int):
    """After a tick: say so if the step changed or the task ended. Reads the step and the bar only."""
    n = round(w.t * 50)
    bar = [float(v) for v in w.sim.beam_pose()[0]]
    if task.done:
        _trc(mode, seed, f"tick {n} ended in step {before} bar {bar!r} grips {len(w.sim.grips)}: {task.result}")
    elif task.phase != before:
        _trc(mode, seed, f"tick {n} step {before} -> {task.phase} bar {bar!r} grips {len(w.sim.grips)}")


def _trc_final(w, mode: str, seed: int):
    bar = [float(v) for v in w.sim.beam_pose()[0]]
    _trc(mode, seed, f"tick {round(w.t * 50)} final bar {bar!r} down {[bool(d) for d in w.sim.down]} cargo {w.cargo()['state']}")


# ---- the unobserved run ------------------------------------------------------------------


def plain(seed: int, mode: str) -> int:
    _setup(mode)
    from sim.world import World  # noqa: PLC0415

    w = World(seed=seed)
    for _ in range(50):
        w.tick()
    if not w.carry()["ok"]:
        _trc(mode, seed, "carry refused")
        return 1
    for _ in range(MAX_TICKS):
        task = w.carry_task
        if task is None:
            break
        before = task.phase
        w.tick()
        _trc_step(w, task, before, mode, seed)
    for _ in range(POST_TICKS):
        w.tick()
    _trc_final(w, mode, seed)
    return 0


# ---- the observed run --------------------------------------------------------------------


def run(seed: int, mode: str) -> int:  # noqa: PLR0912, PLR0915
    _setup(mode)
    t_wall = time.time()
    import numpy as np  # noqa: PLC0415

    import sim.carry as carry  # noqa: PLC0415
    import sim.g1sim as g1  # noqa: PLC0415
    from sim.world import World  # noqa: PLC0415

    rot, rot_inv = g1.quat_rotate, g1.quat_rotate_inv

    def iround(v: float, k: float) -> int:
        return int(round(float(v) * k))

    EX, EY, EZ = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])
    weight = g1.BEAM_MASS * GRAVITY
    mass = g1.BEAM_MASS

    # -- pass-through observers: they note arguments and results and change neither
    seen: dict = {"drive": {}, "hands": None, "asks": [], "sub": []}
    drive0, hands0, ask0, wrench0 = carry.CarryTask._drive, carry.CarryTask._hands, carry.CarryTask._ask, g1.G1Sim._grip_wrench

    def drive(self, r, tx, ty, *a, **k):
        out = drive0(self, r, tx, ty, *a, **k)
        seen["drive"][r] = (float(tx), float(ty), tuple(float(v) for v in out))
        return out

    def hands(self, *a, **k):
        out = hands0(self, *a, **k)
        seen["hands"] = float(out)
        return out

    def ask(self, question, **facts):
        v = ask0(self, question, **facts)
        seen["asks"].append((question, {k: (bool(x) if isinstance(x, (bool, np.bool_)) else repr(x)) for k, x in facts.items()}, str(v)))
        return v

    def wrench(self, bf):
        lift = wrench0(self, bf)
        seen["sub"].append(float(lift))
        return lift

    carry.CarryTask._drive, carry.CarryTask._hands, carry.CarryTask._ask, g1.G1Sim._grip_wrench = drive, hands, ask, wrench

    w = World(seed=seed)
    sim = w.sim
    for _ in range(50):
        w.tick()
    answer = w.carry()
    if not answer["ok"]:
        emit("RUN", {"seed": seed, "start": mode, "outcome": "refused", "message": answer["message"]})
        return 1
    task0 = w.carry_task
    beam_y0 = float(sim.beam_pose()[0][1])
    rest_z = task0.rest_z
    seen["sub"].clear()

    st: dict = {"vb": None, "xb": None, "rxy": {}, "pitch": {}, "alp": np.zeros(3), "val_pos": 0.0, "val_vel": 0.0, "anchors": None}

    def sample(task) -> np.ndarray:  # noqa: PLR0915
        row = np.full(len(Q), np.nan)

        def put(name, val):
            row[IDX[name]] = val

        bq = sim.state_0.body_q.numpy()
        bqd = sim.state_0.body_qd.numpy()
        b = sim.beam_body
        xb, qb = bq[b][:3].astype(np.float64), bq[b][3:7].astype(np.float64)
        vb, wb = bqd[b][:3].astype(np.float64), bqd[b][3:6].astype(np.float64)
        st["val_pos"] = max(st["val_pos"], float(np.max(np.abs(xb - sim.beam_pose()[0]))))
        ax, ay, az = rot(qb, EX), rot(qb, EY), rot(qb, EZ)
        poses = [sim.pose(r) for r in (0, 1)]
        put("bar_x", xb[0] - g1.PICK_X)
        put("bar_y", xb[1] - beam_y0)
        put("bar_z", xb[2] - rest_z)
        put("bar_lead", xb[0] - 0.5 * (poses[0][0] + poses[1][0]) - carry.X_REACH)
        if sim.grips:
            put("bar_zerr", xb[2] - task.zd)
        rack_x = g1.DROP_X if xb[0] > 0.5 * (g1.PICK_X + g1.DROP_X) else g1.PICK_X
        if abs(ay[1]) > 0.5:
            reach_post = [(g1.LANE_Y + sgn * g1.POST_DY - xb[1]) / ay[1] for sgn in (-1.0, 1.0)]  # distance along the bar to each post
            put("end_dx", max(abs(xb[0] + t * ay[0] - rack_x) for t in reach_post))
            put("post_clear", min(xb[2] + t * ay[2] for t in reach_post) - g1.BEAM_HX * abs(ax[2]) - g1.BEAM_HZ * abs(az[2]) - g1.RACK_TOP)
        if rack_x == g1.DROP_X:
            put("drop_dx", xb[0] - g1.DROP_X)
        put("bar_vx", vb[0])
        put("bar_vy", vb[1])
        put("bar_vz", vb[2])
        acc = None
        if st["vb"] is not None:
            acc = (vb - st["vb"]) / DT
            st["alp"] = st["alp"] + LP_ALPHA * (acc - st["alp"])
            st["val_vel"] = max(st["val_vel"], float(np.max(np.abs(vb - (xb - st["xb"]) / DT))))
            put("az_raw", acc[2])
            put("az_lp", st["alp"][2])
            put("ax_raw", acc[0])
            put("ay_raw", acc[1])
            put("a_raw", float(np.linalg.norm(acc)))
            put("a_lp", float(np.linalg.norm(st["alp"])))
        st["vb"], st["xb"] = vb, xb
        s_tilt = float(np.clip(ay[2], -1.0, 1.0))
        put("tilt", math.degrees(math.asin(s_tilt)))
        put("roll", math.degrees(math.atan2(ax[2], az[2])))
        put("roll_a", ax[2])
        put("bar_yaw", math.degrees(math.atan2(-ay[0], ay[1])))
        put("roll_rate", math.degrees(float(wb @ ay)))
        put("corner", xb[2] - g1.BEAM_HX * abs(ax[2]) - g1.BEAM_HY * abs(ay[2]) - g1.BEAM_HZ * abs(az[2]) - g1.RACK_TOP)
        put("pair_xgap", poses[0][0] - poses[1][0])

        # -- forces
        grips = {(g["robot"], g["side"]): g for g in sim.grips}
        held = bool(grips)
        sub = seen["sub"]
        lift_mean = float(np.mean(sub)) if sub else 0.0
        seen["sub"] = []
        if acc is not None:
            put("ma_z", mass * acc[2])
            put("ma_z_lp", mass * st["alp"][2])
            put("ma_tot", mass * float(np.linalg.norm(acc)))
            put("f_rack", mass * acc[2] + weight - lift_mean)
        if held:
            fz = {k: float(g["fz"]) for k, g in grips.items()}
            anchor_y = {k: float(g["local"][1]) for k, g in grips.items()}
            load = [sum(fz.get((r, s), 0.0) for s in (0, 1)) for r in (0, 1)]
            total = load[0] + load[1]
            for (r, s), f in fz.items():
                put(f"fz_{r}{s}", f)
            put("load_0", load[0])
            put("load_1", load[1])
            put("fsum_lp", total - weight)
            if sub:
                put("fsum_sub", lift_mean - weight)
            put("mom", sum(fz[k] * anchor_y[k] for k in fz))
            for r in (0, 1):
                if (r, 0) in fz and (r, 1) in fz:
                    put(f"own_{r}", fz[(r, 0)] - fz[(r, 1)])
                put(f"fx_{r}", sum(float(g.get("fx", 0.0)) for k, g in grips.items() if k[0] == r))
            if total > 1.0 and len(fz) == 4:
                share0 = load[0] / total
                put("share_err", share0 - 0.5)
                mid = [0.5 * (anchor_y[(r, 0)] + anchor_y[(r, 1)]) for r in (0, 1)]
                put("share_gap", share0 - abs(mid[1]) / (abs(mid[0]) + abs(mid[1])))
                if load[0] > 0.5 and load[1] > 0.5:
                    eff = [sum(fz[(r, s)] * anchor_y[(r, s)] for s in (0, 1)) / load[r] for r in (0, 1)]
                    if eff[0] * eff[1] < 0:
                        put("lever_gap", share0 - abs(eff[1]) / (abs(eff[0]) + abs(eff[1])))
            if st["anchors"] is None and len(grips) == 4:
                st["anchors"] = {f"{r}{s}": [float(v) for v in g["local"]] for (r, s), g in grips.items()}

        # -- hands
        offw = 0.0
        for r in (0, 1):
            gp = sim.grasp_points(r, bq).astype(np.float64)
            along = []
            for s in (0, 1):
                d = rot_inv(qb, gp[s] - xb)
                put(f"offx_{r}{s}", d[0])
                put(f"offz_{r}{s}", d[2])
                along.append(float(d[1]))
                offw = max(offw, float(np.hypot(gp[s][0] - xb[0], gp[s][2] - xb[2])))
                if (r, s) in grips:
                    e = d - np.asarray(grips[(r, s)]["local"], dtype=np.float64)
                    put(f"strx_{r}{s}", e[0])
                    put(f"stry_{r}{s}", e[1])
                    put(f"strz_{r}{s}", e[2])
            put(f"mid_{r}", abs(0.5 * (along[0] + along[1])) - carry.SPACING)
            put(f"half_{r}", 0.5 * abs(along[0] - along[1]))
            put(f"handlat_{r}", float(np.mean(gp[:, 1])) - task.slot[r])
        put("offw_max", offw)

        # -- robots
        leans, pitches = [], []
        for r in (0, 1):
            x, y, yaw = poses[r]
            o = r * sim.nq
            up = rot(sim._q[o + 3 : o + 7].astype(np.float64), EZ)
            c, s_ = math.cos(yaw), math.sin(yaw)
            lean = math.degrees(math.acos(float(np.clip(up[2], -1.0, 1.0))))
            pitch = math.degrees(sim.pitch(r))
            leans.append(lean)
            pitches.append(pitch)
            put(f"lean_{r}", lean)
            put(f"pitch_{r}", pitch)
            put(f"side_{r}", math.degrees(math.atan2(-up[0] * s_ + up[1] * c, up[2])))
            if r in st["rxy"]:
                dx, dy = (x - st["rxy"][r][0]) / DT, (y - st["rxy"][r][1]) / DT
                put(f"vfwd_{r}", c * dx + s_ * dy)
                put(f"vlat_{r}", -s_ * dx + c * dy)
            st["rxy"][r] = (x, y)
            put(f"yaw_{r}", math.degrees(yaw))
            put(f"lat_{r}", y - task.slot[r])
            put(f"pz_{r}", float(sim._q[o + 2]))
            put(f"ix_{r}", task.ix[r])
            put(f"iy_{r}", task.iy[r])
            put(f"iw_{r}", task.iw[r])
            put(f"cmdf_{r}", float(w.cmd[r][0]))
            put(f"cmdl_{r}", float(w.cmd[r][1]))
            put(f"cmdw_{r}", math.degrees(float(w.cmd[r][2])))
            put(f"shift_{r}", task.shift[r])
            put(f"slip_{r}", float(sim.slip[r]))
            if r in st["pitch"]:
                put(f"prate_{r}", (pitch - st["pitch"][r]) / DT)
            st["pitch"][r] = pitch
            sp, el = task.sp[r], task.el[r]
            put(f"splo_{r}", math.degrees(float(min(sp)) + 0.9))
            put(f"sphi_{r}", math.degrees(0.35 - float(max(sp))))
            put(f"ello_{r}", math.degrees(float(min(el)) + 0.9))
            put(f"elhi_{r}", math.degrees(0.8 - float(max(el))))
        put("pair_lean", max(leans))
        put("pair_pitch", max(pitches))
        # for the strict tests of reach and seat: each hand's fore-aft and vertical distance to the bar, world frame
        beam = sim.beam_pose()[0]
        st["hand_xz"] = [
            (abs((float(beam[0]) - float(g[0])) * math.cos(poses[r][2])), abs(float(beam[2]) - float(g[2])))
            for r in (0, 1)
            for g in sim.grasp_points(r, bq)
        ]
        st["yaws"] = [abs(carry.wrap(poses[r][2])) for r in (0, 1)]
        return row

    rows, ticks, labels, held_flags = [], [], [], []
    transitions = []
    strict = {"reach": [], "seat": []}
    strict_ticks = {"reach": [], "seat": []}
    down_tick = [None, None]
    end = None
    for _ in range(MAX_TICKS):
        task = w.carry_task
        if task is None:
            break
        n = round(w.t * 50)
        row = sample(task)
        before, t_before, held = task.phase, task.t, bool(sim.grips)
        seen["drive"], seen["hands"], seen["asks"] = {}, None, []
        w.tick()
        # what the tick's own code measured and asked, on the state the row was read from
        for r, (tx, _ty, _out) in seen["drive"].items():
            row[IDX[f"xerr_{r}"]] = tx - st["rxy"][r][0]
        if seen["hands"] is not None:
            row[IDX["servo_err"]] = seen["hands"]
        rows.append(row)
        ticks.append(n)
        labels.append(before)
        held_flags.append(held)  # the grips were engaged during the tick just simulated
        if before == "reach" and len(seen["drive"]) == 2:
            d = seen["drive"]
            strict["reach"].append([d[0][2][0], d[1][2][0], d[0][2][1], d[1][2][1], d[0][2][2], d[1][2][2]])
            strict_ticks["reach"].append(n)
        if before == "seat" and len(seen["drive"]) == 2 and seen["hands"] is not None:
            d = seen["drive"]
            hx = [v[0] for v in st["hand_xz"]]
            hz = [v[1] for v in st["hand_xz"]]
            strict["seat"].append([seen["hands"], d[0][2][1], d[1][2][1], st["yaws"][0], st["yaws"][1], *hx, *hz])
            strict_ticks["seat"].append(n)
        _trc_step(w, task, before, mode, seed)
        for r in (0, 1):
            if sim.down[r] and down_tick[r] is None:
                down_tick[r] = round(w.t * 50)
        step_asks = [a for a in seen["asks"] if a[0] != "watch"]
        watch = [a for a in seen["asks"] if a[0] == "watch"]
        if task.done or task.phase != before:
            facts = step_asks[-1][1] if step_asks else {}
            verdict = step_asks[-1][2] if step_asks else (watch[-1][2] if watch else "")
            tr = {
                "seed": seed, "start": mode, "tick": n, "from": before, "to": "END" if task.done else task.phase,
                "t_ticks": round((t_before + DT) / DT),  # the step's own clock on the tick it decided
                "facts": facts, "verdict": verdict, "watch": watch[-1][1] if watch else {},
                "by": how_advanced(before, facts) if step_asks else "watch",
                "snap": {k: (None if np.isnan(row[IDX[k]]) else int(round(row[IDX[k]] * SCALE[UNIT[k]]))) for k in SNAP},
            }  # fmt: skip
            if before == "lift" and task.lift_report is not None and not task.done:
                tr["lift_report"] = {k: (v if isinstance(v, dict) else float(v)) for k, v in task.lift_report.items()}
                last = np.array(rows[-30:])  # the 30 ticks of the hold; the last of them is the tick it passed on
                before_hold = np.array(rows[-31:-30])  # the tick before: by construction one on which the test failed

                def worst(name, fn=np.max, absolute=True):
                    col = last[:, IDX[name]]
                    col = col[np.isfinite(col)]
                    if not len(col):
                        return None
                    return int(round(float(fn(np.abs(col) if absolute else col)) * SCALE[UNIT[name]]))

                tr["hold30"] = {
                    "roll_max": worst("roll"), "roll_a_max": worst("roll_a"), "tilt_max": worst("tilt"),
                    "share_err_max": worst("share_err"), "corner_min": worst("corner", np.min, False),
                    "bar_z_min": worst("bar_z", np.min, False), "fsum_lp_max": worst("fsum_lp"), "f_rack_max": worst("f_rack"),
                    "az_raw_max": worst("az_raw"), "a_raw_max": worst("a_raw"), "pair_lean_max": worst("pair_lean"),
                    "post_clear_min": worst("post_clear", np.min, False), "servo_err_max": worst("servo_err"),
                }  # fmt: skip
                # the three tests of the lift check, recomputed from the rows (30 of 30 expected)
                c_ok = last[:, IDX["bar_z"]] > carry.LIFT_CLEAR - 0.012
                l_ok = np.abs(last[:, IDX["tilt"]]) < math.degrees(carry.LEVEL)
                e_ok = np.abs(last[:, IDX["share_err"]]) < carry.BALANCED
                tr["hold30"]["ticks_clear_level_even_all"] = [int(c_ok.sum()), int(l_ok.sum()), int(e_ok.sum()), int((c_ok & l_ok & e_ok).sum())]
                if len(before_hold):
                    b = before_hold[0]
                    tr["tick_before_hold"] = {
                        "clear": bool(b[IDX["bar_z"]] > carry.LIFT_CLEAR - 0.012), "level": bool(abs(b[IDX["tilt"]]) < math.degrees(carry.LEVEL)),
                        "even": bool(abs(b[IDX["share_err"]]) < carry.BALANCED) if np.isfinite(b[IDX["share_err"]]) else None,
                        "bar_z": iround(b[IDX["bar_z"]], 1e4), "tilt": iround(b[IDX["tilt"]], 1e3),
                        "share_err": iround(b[IDX["share_err"]], 1e4) if np.isfinite(b[IDX["share_err"]]) else None,
                    }  # fmt: skip
            transitions.append(tr)
            if task.done:
                end = {"tick": n, "step": before, "result": task.result, "verdict": verdict,
                       "watch_verdict": watch[-1][2] if watch else ""}  # fmt: skip
    timed_out = w.carry_task is not None
    for _ in range(POST_TICKS):
        w.tick()
        for r in (0, 1):
            if sim.down[r] and down_tick[r] is None:
                down_tick[r] = round(w.t * 50)
    _trc_final(w, mode, seed)

    M = np.array(rows) if rows else np.zeros((0, len(Q)))
    T = np.array(ticks, dtype=np.int64)
    L = np.array(labels)
    H = np.array(held_flags, dtype=bool)
    scale = np.array([SCALE[u] for _, _, u, _ in Q])

    def stats(col: np.ndarray, tk: np.ndarray, k: float):
        ok = np.isfinite(col)
        if not ok.any():
            return None
        x, t = col[ok], tk[ok]
        a = np.abs(x)
        i = int(a.argmax())
        p = np.percentile(a, [99.9, 99.0, 50.0])
        return [int(ok.sum()), iround(a[i], k), int(t[i]), iround(p[0], k), iround(p[1], k), iround(p[2], k), iround(x.min(), k), iround(x.max(), k), iround(x.mean(), k),
                int(t[int(x.argmin())]), int(t[int(x.argmax())])]  # fmt: skip

    # -- outcome
    if end is None:
        outcome, why = "unfinished", "the measurement's tick cap"
    elif end["verdict"] == "finish":
        outcome, why = "delivered", ""
    elif end["watch_verdict"].startswith("abort"):
        why = end["watch_verdict"].split()[-1]
        outcome = "fell" if why == "fell" else ("tipped" if why == "tipped" else "called_off")
    elif end["verdict"].startswith("abort"):
        outcome, why = "called_off", end["verdict"].split()[-1]
    else:
        outcome, why = "ended", end["verdict"]
    cargo = w.cargo()
    status = w.status()

    # -- what tests/test_carry.py would have measured (for the known 5-of-8 baseline)
    tc = {}
    carry_rows = np.flatnonzero(L == "carry")
    if len(carry_rows) > 76:
        sel = carry_rows[76:]  # its `t.t > 1.5`
        l0, l1 = M[sel, IDX["load_0"]], M[sel, IDX["load_1"]]
        tc = {
            "off_bar_dmm": iround(np.nanmax(M[sel, IDX["offw_max"]]), 1e4),
            "share_mean_e-4": iround(np.nanmean(l0 / (l0 + l1)), 1e4),
            "sum_mean_mN": iround(np.nanmean(l0 + l1), 1e3),
        }
    if st["anchors"]:
        tc["grip_off_dmm"] = iround(max(math.hypot(a[0], a[2]) for a in st["anchors"].values()), 1e4)

    import platform  # noqa: PLC0415

    cpu = ""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            cpu = next((ln.split(":", 1)[1].strip() for ln in f if ln.startswith("model name")), "")
    except OSError:
        pass
    versions = {}
    for mod in ("newton", "warp", "mujoco", "numpy"):
        try:
            versions[mod] = __import__(mod).__version__
        except Exception:  # noqa: BLE001
            versions[mod] = "?"
    held_rows = np.flatnonzero(H)
    off_rack = held_rows[np.abs(M[held_rows, IDX["f_rack"]]) < RACK_N] if len(held_rows) else held_rows
    emit("RUN", {
        "seed": seed, "start": mode, "outcome": outcome, "why": why, "end": end, "unfinished": timed_out,
        "ticks": int(len(rows)), "first_tick": int(T[0]) if len(T) else None, "last_tick": int(T[-1]) if len(T) else None,
        "step_ticks": {s: int((L == s).sum()) for s in STEPS if (L == s).any()},
        "down_tick": down_tick, "post": {"cargo": cargo["state"], "cargo_xyz": [cargo["x"], cargo["y"], cargo["z"]],
                                         "upright": {k: v["upright"] for k, v in status.items()}, "mode": {k: v["mode"] for k, v in status.items()}},
        "test_carry": tc,
        "check": {"beam_pos_bodyq_vs_jointq_m": st["val_pos"], "beam_vel_vs_pos_diff_mps": st["val_vel"],
                  "held_ticks": int(len(held_rows)), "held_off_rack_ticks": int(len(off_rack))},
        "wall_s": round(time.time() - t_wall, 1), "cpu": cpu, "machine": platform.machine(), "python": platform.python_version(), "versions": versions,
        "events": [e["text"] for e in w.events[-6:]],
    })  # fmt: skip
    for tr in transitions:
        emit("TR", tr)

    if st["anchors"]:
        a = st["anchors"]
        mid = [0.5 * (a[f"{r}0"][1] + a[f"{r}1"][1]) for r in (0, 1)]
        emit("GRIP", {
            "seed": seed, "start": mode,
            "anchor_dmm": {h: [iround(v, 1e4) for v in a[h]] for h in sorted(a)},
            "mid_dmm": [iround(abs(m) - carry.SPACING, 1e4) for m in mid],
            "half_dmm": [iround(0.5 * abs(a[f"{r}0"][1] - a[f"{r}1"][1]), 1e4) for r in (0, 1)],
            "share0_geom_e-4": iround(abs(mid[1]) / (abs(mid[0]) + abs(mid[1])) - 0.5, 1e4),
        })  # fmt: skip

    # -- per-step summaries. lift_on / lift_off / lower_on / lower_off split the held ticks of
    # lift and lower by whether the rack still carries part of the bar; lift_hold is the last
    # 30 ticks of a lift that passed (the hold); carry_start is the first 125 ticks of carry (the pace
    # ramps up over 2.5 s) and carry_walk the rest; `held` is every tick with the grips engaged.
    frack = np.abs(M[:, IDX["f_rack"]]) if len(M) else np.zeros(0)
    masks = {s: L == s for s in STEPS}
    since = np.zeros(len(L), dtype=np.int64)  # ticks since the row's step began
    for i in range(1, len(L)):
        since[i] = since[i - 1] + 1 if L[i] == L[i - 1] else 0
    hold = np.zeros(len(L), dtype=bool)  # the 30 ticks of the lift check's hold, ending on the tick it passed
    passed = [t for t in transitions if t["from"] == "lift" and t["to"] == "carry"]
    if passed:
        hold = masks["lift"] & (T > passed[0]["tick"] - 30) & (T <= passed[0]["tick"])
    pseudo = {
        "lift_on": masks["lift"] & H & (frack >= RACK_N), "lift_off": masks["lift"] & H & (frack < RACK_N), "lift_hold": hold,
        "carry_start": masks["carry"] & (since < 125), "carry_walk": masks["carry"] & (since >= 125),  # the pace ramps up over 2.5 s
        "lower_on": masks["lower"] & H & (frack >= RACK_N), "lower_off": masks["lower"] & H & (frack < RACK_N),
        "held": H,
    }  # fmt: skip
    for step, mask in list(masks.items()) + list(pseudo.items()):
        if not mask.any():
            continue
        for group in GROUPS:
            out = {}
            for i, (name, grp, _unit, _what) in enumerate(Q):
                if grp != group:
                    continue
                s_ = stats(M[mask, i], T[mask], scale[i])
                if s_ is not None:
                    out[name] = s_
            if out:
                emit("ST", {"seed": seed, "start": mode, "step": step, "group": group, "n": int(mask.sum()), "q": out})

    # -- something other than gravity and the grips pushed on the bar while it was being carried
    touch = masks["carry"] & H & (frack >= RACK_N)
    if masks["carry"].any():
        idx = np.flatnonzero(touch)
        out = {"seed": seed, "start": mode, "carry_ticks": int(masks["carry"].sum()), "ticks": int(len(idx))}
        if len(idx):
            out.update({
                "episodes": int(1 + (np.diff(idx) > 1).sum()), "first_since": int(since[idx[0]]), "last_since": int(since[idx[-1]]),
                "first_tick": int(T[idx[0]]), "force_max_mN": iround(frack[idx].max(), 1e3), "impulse_mNs": iround(float(frack[idx].sum()) * DT, 1e3),
                "at": {name: [iround(np.nanmin(M[idx, IDX[name]]), SCALE[UNIT[name]]), iround(np.nanmax(M[idx, IDX[name]]), SCALE[UNIT[name]])]
                       for name in ("post_clear", "corner", "end_dx", "bar_x", "bar_z", "tilt", "roll", "bar_vx", "az_raw")},
            })  # fmt: skip
        emit("CONTACT", out)

    # -- reach and seat: how far the strict test was from passing
    spec = {
        "reach": (["ex_0", "ex_1", "ey_0", "ey_1", "yaw_0", "yaw_1"], [0.04, 0.04, 0.02, 0.02, 0.05, 0.05], ["dmm", "dmm", "dmm", "dmm", "rad", "rad"],
                  {"ex": [0, 1], "ey": [2, 3], "yaw": [4, 5]}, 6),
        "seat": (["err", "side_0", "side_1", "yaw_0", "yaw_1"], [0.012, carry.SEAT_SIDE, carry.SEAT_SIDE, math.radians(carry.SEAT_SQUARE_DEG), math.radians(carry.SEAT_SQUARE_DEG)], ["dmm", "dmm", "dmm", "rad", "rad"],
                 {"err": [0], "side": [1, 2], "square": [3, 4]}, 5),
    }  # fmt: skip
    for step, (cols, thr, units, pairs, ncol) in spec.items():
        if not strict[step]:
            continue
        A = np.array(strict[step], dtype=np.float64)
        tk = np.array(strict_ticks[step])
        B = A[:, :ncol]
        k = np.array([1e4 if u == "dmm" else math.degrees(1.0) * 1e3 for u in units])
        thr_a = np.array(thr)
        ratio = B / thr_a
        names = list(pairs)
        pr = np.stack([ratio[:, pairs[p]].max(axis=1) for p in names], axis=1)  # worst robot per sub-condition
        pv = np.stack([B[:, pairs[p]].max(axis=1) * k[pairs[p][0]] for p in names], axis=1)
        worst = pr.max(axis=1)
        best = int(worst.argmin())
        tail = slice(max(0, len(B) - 100), len(B))
        tr = next((t for t in transitions if t["from"] == step), None)
        out = {
            "seed": seed, "start": mode, "step": step, "n": int(len(B)), "by": tr["by"] if tr else "none", "to": tr["to"] if tr else "",
            "units": ["dmm" if u == "dmm" else "mdeg" for u in units], "cols": cols, "thr": [iround(t, kk) for t, kk in zip(thr, k)],
            "last": [iround(v, kk) for v, kk in zip(B[-1], k)],
            "min": [iround(v, kk) for v, kk in zip(B.min(axis=0), k)],
            "med_last100": [iround(v, kk) for v, kk in zip(np.median(B[tail], axis=0), k)],
            "sub": names,
            "sub_last": [int(round(v)) for v in pv[-1]], "sub_last_permille": [int(round(v * 1000)) for v in pr[-1]],
            "sub_min": [int(round(v)) for v in pv.min(axis=0)], "sub_med_last100": [int(round(v)) for v in np.median(pv[tail], axis=0)],
            "sub_pass_permille": [int(round(float((pr[:, j] < 1).mean()) * 1000)) for j in range(len(names))],
            "sub_pass_last100_permille": [int(round(float((pr[tail, j] < 1).mean()) * 1000)) for j in range(len(names))],
            "all_pass_ticks": int((worst < 1).sum()),
            "last_permille": int(round(float(worst[-1]) * 1000)), "last_limit": names[int(pr[-1].argmax())],
            "best_permille": int(round(float(worst[best]) * 1000)), "best_tick": int(tk[best]), "best_limit": names[int(pr[best].argmax())],
            "best_ticks_before_end": int(len(B) - 1 - best),
        }  # fmt: skip
        if step == "seat":
            out["hands_last_fore_aft_dmm"] = [iround(v, 1e4) for v in A[-1, 5:9]]
            out["hands_last_vertical_dmm"] = [iround(v, 1e4) for v in A[-1, 9:13]]
            out["hands_med_last100_fore_aft_dmm"] = [iround(v, 1e4) for v in np.median(A[tail, 5:9], axis=0)]
            out["hands_med_last100_vertical_dmm"] = [iround(v, 1e4) for v in np.median(A[tail, 9:13], axis=0)]
            # with the step's clock past 0.5 s (its fourth condition), the first 25 ticks cannot pass
            late_rows = np.arange(len(B)) >= 25
            out["all_pass_ticks_after_half_second"] = int(((worst < 1) & late_rows).sum())
        emit("STRICT", out)

    # -- runs that did not deliver: enough to find, afterwards, the first tick over any threshold
    if outcome != "delivered":
        for step in HELD_STEPS + ("held", "lift_off", "carry_start", "carry_walk", "lower_off"):
            mask = masks[step] & H if step in masks else pseudo[step]
            if not mask.any():
                continue
            for group in GROUPS:
                out = {}
                for i, (name, grp, _unit, _what) in enumerate(Q):
                    if grp != group or name == "bar_x":
                        continue
                    col, tk = M[mask, i], T[mask]
                    ok = np.isfinite(col)
                    if not ok.any():
                        continue
                    a, tk = np.abs(col[ok]), tk[ok]
                    cm = np.maximum.accumulate(a)
                    rec = np.flatnonzero(np.concatenate(([True], cm[1:] > cm[:-1])))
                    ladder, last = [], -1.0
                    for j in rec:
                        v = float(a[j])
                        if v > last * 1.02 and iround(v, scale[i]) > iround(max(last, 0.0), scale[i]):
                            ladder.append([int(tk[j]), iround(v, scale[i])])
                            last = v
                    if ladder:
                        out[name] = ladder
                names = sorted(out)
                for i in range(0, len(names), 8):  # eight quantities a line: the job log cuts lines at 16384 characters
                    emit("REC", {"seed": seed, "start": mode, "step": step, "group": group, "q": {k: out[k] for k in names[i : i + 8]}})
        sel = slice(max(0, len(M) - TAIL_TICKS), len(M))
        for i in range(0, len(TAIL), 6):  # six quantities a line: the job log cuts lines at 16384 characters
            emit("TAIL", {
                "seed": seed, "start": mode, "first_tick": int(T[sel][0]), "steps": [str(s) for s in L[sel][:: 10]],
                "q": {k: [None if not np.isfinite(v) else iround(v, SCALE[UNIT[k]]) for v in M[sel, IDX[k]]] for k in TAIL[i : i + 6]},
            })  # fmt: skip
    return 0


# ---- tables from job logs (plain python3, no numpy) ---------------------------------------

TAGS = ("RUN", "TR", "GRIP", "ST", "CONTACT", "STRICT", "REC", "TAIL")
SI = {"dmm": (0.1, "mm"), "mN": (0.001, "N"), "mdeg": (0.001, "deg"), "mm/s": (0.001, "m/s"), "mm/s2": (0.001, "m/s2"),
      "mdeg/s": (0.001, "deg/s"), "e-4": (0.01, "%"), "mNm": (0.001, "N m")}  # fmt: skip


def load(paths: list[str]) -> dict:
    """Every tagged line of the given job logs. A run that appears twice keeps its last copy;
    `repeat` notes whether the copies took the same decisions (same TRC lines)."""
    d: dict = {t: {} for t in TAGS}
    d["TRC"], d["repeat"], d["bad"], d["code"] = {}, [], 0, {}
    for path in paths:
        seen_here = set()
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                tag, _, rest = line.partition(" ")
                if tag == "CODE" and len(rest.split()) == 2:
                    digest, name = rest.split()
                    d["code"].setdefault(name, set()).add(digest)
                    continue
                if tag == "TRC":
                    start, seed, text = rest.split(" ", 2)
                    key = (start, int(seed))
                    if key not in seen_here:
                        seen_here.add(key)
                        if key in d["TRC"]:
                            d["_old_trc"] = d.get("_old_trc", {})
                            d["_old_trc"][key] = d["TRC"][key]
                        d["TRC"][key] = []
                    d["TRC"][key].append(text)
                    continue
                if tag not in TAGS or not rest.startswith("{"):
                    continue
                try:
                    o = json.loads(rest)
                except ValueError:
                    d["bad"] += 1
                    continue
                key = (o["start"], o["seed"])
                if tag == "RUN":
                    for t in TAGS:
                        d[t].pop(key, None)
                    d["RUN"][key] = o
                elif tag in ("TR",):
                    d[tag].setdefault(key, []).append(o)
                elif tag == "TAIL":
                    d[tag].setdefault(key, {"first_tick": o["first_tick"], "steps": o["steps"], "q": {}})["q"].update(o["q"])
                elif tag in ("GRIP", "CONTACT"):
                    d[tag][key] = o
                elif tag == "STRICT":
                    d[tag].setdefault(key, {})[o["step"]] = o
                else:  # ST, REC: merge the groups of a step
                    d[tag].setdefault(key, {}).setdefault(o["step"], {}).update(o["q"])
    for key, old in d.get("_old_trc", {}).items():
        d["repeat"].append((key, old == d["TRC"].get(key)))
    return d


def pct(values: list, p: float):
    """Percentile with linear interpolation (as numpy's default)."""
    v = sorted(values)
    if not v:
        return None
    k = (len(v) - 1) * p / 100.0
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def si(value, unit: str, digits: int = 3) -> str:
    if value is None:
        return "-"
    k, name = SI[unit]
    return f"{value * k:.{digits}g} {name}"


def table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join("-" if c is None else (f"{c:.0f}" if isinstance(c, float) else str(c)) for c in r) + " |")
    return "\n".join(out)


def stat(d: dict, key, step: str, name: str):
    return d["ST"].get(key, {}).get(step, {}).get(name)


def across(d: dict, keys: list, step: str, name: str):
    """Over the runs in `keys`: the per-run statistics of |x| in one step, summarised."""
    got = [(stat(d, k, step, name), k) for k in keys]
    got = [(s, k) for s, k in got if s]
    if not got:
        return None
    top, top_key = max(got, key=lambda t: t[0][1])
    maxes = [s[1] for s, _ in got]
    return {
        "runs": len(got), "max": top[1], "max_at": f"{top_key[1]}@{top[2]}", "max_p99": pct(maxes, 99), "max_p90": pct(maxes, 90), "max_med": pct(maxes, 50),
        "p999_med": pct([s[3] for s, _ in got], 50), "p99_med": pct([s[4] for s, _ in got], 50), "p99_max": max(s[4] for s, _ in got),
        "med_med": pct([s[5] for s, _ in got], 50), "smin": min(s[6] for s, _ in got), "smax": max(s[7] for s, _ in got),
        "mean_med": pct([s[8] for s, _ in got], 50), "ticks": sum(s[0] for s, _ in got),
    }  # fmt: skip


def first_over(d: dict, key, step: str, name: str, threshold: float):
    """First tick in `step` of a run that did not deliver at which |x| reached the threshold (None: never).
    Read from the REC ladder, which is thinned to 2 % steps of the value, so the true tick is this one or earlier."""
    for tick, value in d["REC"].get(key, {}).get(step, {}).get(name, []):
        if value >= threshold:
            return tick
    return None


def _keys(d: dict, start: str | None = None, outcome: str | None = None) -> list:
    return sorted(k for k, r in d["RUN"].items() if (start is None or k[0] == start) and (outcome is None or r["outcome"] == outcome))


def report_outcomes(d: dict):
    print("## Outcomes\n")
    rows = []
    for start in ("fast", "normal"):
        keys = _keys(d, start)
        if not keys:
            continue
        count: dict = {}
        for k in keys:
            r = d["RUN"][k]
            label = r["outcome"] + (f" ({r['why']})" if r["why"] else "")
            count[label] = count.get(label, 0) + 1
        seeds = f"{keys[0][1]}-{keys[-1][1]}"
        rows.append([start, seeds, len(keys), ", ".join(f"{v} {k}" for k, v in sorted(count.items(), key=lambda t: -t[1]))])
    print(table(["start", "seeds", "runs", "outcomes"], rows))
    bad = [k for k in _keys(d) if d["RUN"][k]["outcome"] != "delivered"]
    if bad:
        print("\nRuns that did not deliver:\n")
        rows = []
        for k in bad:
            r = d["RUN"][k]
            e = r["end"] or {}
            rows.append([k[0], k[1], r["outcome"], r["why"], e.get("step"), e.get("tick"), r["down_tick"], r["post"]["cargo"], r["post"]["upright"], e.get("result")])
        print(table(["start", "seed", "outcome", "why", "step", "tick", "down tick [alpha, bravo]", "bar afterwards", "upright afterwards", "what the task said"], rows))
    odd = [k for k in _keys(d, outcome="delivered") if d["RUN"][k]["post"]["cargo"] != "on the far rack" or not all(d["RUN"][k]["post"]["upright"].values()) or any(d["RUN"][k]["down_tick"])]
    print(f"\nDelivered runs where, 5 s later, the bar was not on the far rack or a robot was down: {len(odd)} {odd if odd else ''}")
    cpus: dict = {}
    for k in _keys(d):
        cpus[d["RUN"][k]["cpu"]] = cpus.get(d["RUN"][k]["cpu"], 0) + 1
    print(f"\nMachines: {cpus}. Versions: {d['RUN'][_keys(d)[0]]['versions']}, python {d['RUN'][_keys(d)[0]]['python']}, {d['RUN'][_keys(d)[0]]['machine']}.")
    print(f"Unparseable tagged lines: {d['bad']}. Runs seen twice (same decisions?): {d['repeat']}")
    print("Code measured (sha256):")
    for name, digests in sorted(d["code"].items()):
        print(f"  {name}: {', '.join(sorted(x[:16] for x in digests))}")
    chk = [d["RUN"][k]["check"] for k in _keys(d, outcome="delivered")]
    print(f"\nChecks on the measurement (delivered runs): bar position body_q vs joint_q, worst {max(c['beam_pos_bodyq_vs_jointq_m'] for c in chk):.3g} m; "
          f"bar velocity vs position difference, worst {max(c['beam_vel_vs_pos_diff_mps'] for c in chk):.3g} m/s.")
    # what tests/test_carry.py would say
    for start in ("fast", "normal"):
        keys = [k for k in _keys(d, start, "delivered") if d["RUN"][k]["test_carry"].get("off_bar_dmm") is not None]
        if not keys:
            continue
        off = [d["RUN"][k]["test_carry"]["off_bar_dmm"] for k in keys]
        grip = [d["RUN"][k]["test_carry"].get("grip_off_dmm", 0) for k in keys]
        share = [abs(d["RUN"][k]["test_carry"]["share_mean_e-4"] - 5000) for k in keys]
        tot = [abs(d["RUN"][k]["test_carry"]["sum_mean_mN"] - 58860) for k in keys]
        over = [k[1] for k in keys if d["RUN"][k]["test_carry"]["off_bar_dmm"] >= 300]
        print(f"\ntests/test_carry.py's own measures, {start} start, {len(keys)} delivered runs: worst hand off the bar while walking: median {pct(off, 50) / 10:.1f} mm, "
              f"max {max(off) / 10:.1f} mm, {len(over)} runs at or over its 30 mm limit; hands off the centre line when the grips closed: max {max(grip) / 10:.1f} mm (limit 15); "
              f"mean share off one half: max {max(share) / 100:.2f} % (limit 4); mean hand force off the weight: max {max(tot) / 1000:.3f} N (limit 2.943).")


def report_steps(d: dict):
    print("\n## How each step ended\n")
    for start in ("fast", "normal"):
        keys = _keys(d, start)
        if not keys:
            continue
        rows = []
        for step in STEPS:
            trs = [t for k in keys for t in d["TR"].get(k, []) if t["from"] == step]
            if not trs:
                continue
            by: dict = {}
            for t in trs:
                label = t["by"] + ("" if t["to"] != "END" or t["verdict"] == "finish" else f" -> {t['verdict']}")
                by[label] = by.get(label, 0) + 1
            n = [t["t_ticks"] for t in trs]
            rows.append([step, len(trs), ", ".join(f"{v} {k}" for k, v in sorted(by.items(), key=lambda t: -t[1])), min(n), f"{pct(n, 50):.0f}", max(n)])
        print(f"{start} start, {len(keys)} runs:\n")
        print(table(["step", "runs", "advanced by", "ticks min", "ticks median", "ticks max"], rows))
        print()


def report_strict(d: dict):
    print("\n## Reach and seat: the strict tests\n")
    for start in ("fast", "normal"):
        for step in ("reach", "seat"):
            got = [d["STRICT"][k][step] for k in _keys(d, start) if step in d["STRICT"].get(k, {})]
            if not got:
                continue
            by: dict = {}
            for s in got:
                by[s["by"]] = by.get(s["by"], 0) + 1
            print(f"### {step}, {start} start: {len(got)} runs, advanced by {by}\n")
            subs, units = got[0]["sub"], got[0]["units"]
            thr = {"ex": got[0]["thr"][0], "ey": got[0]["thr"][2], "yaw": got[0]["thr"][4]} if step == "reach" else {"err": got[0]["thr"][0], "side": got[0]["thr"][1], "square": got[0]["thr"][3]}
            unit = {"ex": "dmm", "ey": "dmm", "yaw": "mdeg", "err": "dmm", "side": "dmm", "square": "mdeg"}
            rows = []
            for j, name in enumerate(subs):
                last = [s["sub_last"][j] for s in got]
                med = [s["sub_med_last100"][j] for s in got]
                mn = [s["sub_min"][j] for s in got]
                rows.append([
                    name, f"{thr[name]} ({si(thr[name], unit[name])})",
                    f"{min(last)} / {pct(last, 50):.0f} / {max(last)}", f"{pct(last, 50) / thr[name]:.2f}x", f"{min(mn)} / {pct(mn, 50):.0f} / {max(mn)}",
                    f"{pct(med, 50):.0f}",
                    sum(1 for v in last if v < thr[name]), f"{pct([s['sub_pass_permille'][j] for s in got], 50) / 10:.1f} %",
                    f"{pct([s['sub_pass_last100_permille'][j] for s in got], 50) / 10:.1f} %",
                    sum(1 for s in got if s["last_limit"] == name), sum(1 for s in got if s["best_limit"] == name),
                ])  # fmt: skip
            print(table(["sub-condition (worse robot)", f"must be below ({unit[subs[0]]} / mdeg)", "at the last tick: min / median / max", "median / limit",
                         "smallest in the step: min / median / max", "median over last 100 ticks (median run)", "runs passing it at the last tick",
                         "ticks passing it (median run)", "last 100 ticks passing (median run)", "runs where it is the worst at the last tick",
                         "runs where it is the worst at the closest tick"], rows))  # fmt: skip
            lastp = [s["last_permille"] for s in got]
            bestp = [s["best_permille"] for s in got]
            print(f"\nWorst sub-condition as a multiple of its limit (1.00 would pass). At the last tick: min {min(lastp) / 1000:.2f}, median {pct(lastp, 50) / 1000:.2f}, max {max(lastp) / 1000:.2f}. "
                  f"At the closest tick of the step: min {min(bestp) / 1000:.2f}, median {pct(bestp, 50) / 1000:.2f}, max {max(bestp) / 1000:.2f}. "
                  f"Ticks on which all sub-conditions held at once: {sum(s['all_pass_ticks'] for s in got)} of {sum(s['n'] for s in got)}"
                  + (f" ({sum(s.get('all_pass_ticks_after_half_second', 0) for s in got)} of them after the step's first half second)." if step == "seat" else "."))
            if step == "seat":
                fa = [max(s["hands_last_fore_aft_dmm"]) for s in got]
                ve = [max(s["hands_last_vertical_dmm"]) for s in got]
                print(f"Worst hand at the last tick of seat: fore-aft median {pct(fa, 50) / 10:.1f} mm, max {max(fa) / 10:.1f} mm; vertical median {pct(ve, 50) / 10:.1f} mm, max {max(ve) / 10:.1f} mm (the hands-off limit is 35 mm).")
            print()


def report_dist(d: dict, keys: list, steps: list[str], names: list[str], title: str):
    print(f"\n### {title}\n")
    rows = []
    for name in names:
        for step in steps:
            a = across(d, keys, step, name)
            if not a:
                continue
            u = UNIT[name]
            rows.append([name, step, u, a["runs"], a["max"], si(a["max"], u), a["max_at"], f"{a['max_p99']:.0f}", f"{a['max_med']:.0f}", f"{a['p99_med']:.0f}", f"{a['med_med']:.0f}", a["smin"], a["smax"], f"{a['mean_med']:.0f}"])
    print(table(["quantity", "step", "unit", "runs", "max of max abs", "(SI)", "seed@tick", "p99 of run max", "median run max", "median run p99", "median run median", "min", "max", "median run mean"], rows))


def _mx(d: dict, keys: list, step: str, name: str, field: str = "max"):
    a = across(d, keys, step, name)
    return None if a is None else a[field]


def report_accel(d: dict, keys: list):
    print("\n## (a) Bar acceleration with the grips engaged, and the force-sum error it implies\n")
    print("Integers: mm/s2 and mN. `6 kg x a` is the bound of the Lean theorem `hands_sum_near_weight` for that acceleration.\n")
    rows = []
    for step in ("lift_on", "lift_off", "lift_hold", "carry_start", "carry_walk", "carry", "lower_off", "lower_on", "let_go"):
        az = across(d, keys, step, "az_raw")
        if not az:
            continue
        at, azl = across(d, keys, step, "a_raw"), across(d, keys, step, "az_lp")
        fs, fl, fr = across(d, keys, step, "fsum_sub"), across(d, keys, step, "fsum_lp"), across(d, keys, step, "f_rack")
        rows.append([
            step, az["runs"], az["max"], az["max_at"], f"{az['max_p99']:.0f}", f"{az['max_med']:.0f}", f"{az['p99_med']:.0f}", f"{az['med_med']:.0f}",
            at["max"], 6 * az["max"], 6 * at["max"], fs and fs["max"], fs and f"{fs['p99_med']:.0f}", fs and f"{fs['med_med']:.0f}",
            azl["max"], 6 * azl["max"], fl and fl["max"], fl and f"{fl['med_med']:.0f}", fl and f"{pct([stat(d, k, step, 'fsum_lp')[8] for k in keys if stat(d, k, step, 'fsum_lp')], 50):.0f}", fr and fr["max"],
        ])  # fmt: skip
    print(table(["step", "runs", "max abs az", "seed@tick", "p99 of run max", "median run max", "median run p99", "median run median", "max abs a (3D)",
                 "6 kg x max az", "6 kg x max a", "measured max abs force-sum error (tick mean)", "its median run p99", "its median run median",
                 "max abs az low-passed", "6 kg x that", "measured max abs force-sum error (low-passed, as loads())", "its median run median",
                 "median run mean of it (signed)", "max abs rack force"], rows))  # fmt: skip


def report_roll(d: dict, keys: list):
    print("\n## (b) Roll and tilt\n")
    passes = [t for k in keys for t in d["TR"].get(k, []) if t["from"] == "lift" and t["to"] == "carry"]
    rows = []
    for name, unit, limit in (("roll", "mdeg", None), ("roll_a", "e-4", 1300), ("tilt", "mdeg", 1500), ("corner", "dmm", None), ("bar_z", "dmm", 380), ("share_err", "e-4", 800)):
        v = [abs(t["snap"][name]) for t in passes if t["snap"].get(name) is not None]
        if v:
            rows.append([name, unit, len(v), min(v), f"{pct(v, 50):.0f}", f"{pct(v, 99):.0f}", max(v), limit])
    print("On the tick the lift check passed (absolute values):\n")
    print(table(["quantity", "unit", "runs", "min", "median", "p99", "max", "limit (check or Lean)"], rows))
    rows = []
    for key in ("roll_max", "roll_a_max", "tilt_max", "share_err_max", "corner_min", "post_clear_min", "bar_z_min", "az_raw_max", "a_raw_max", "fsum_lp_max", "f_rack_max",
                "pair_lean_max", "servo_err_max"):  # fmt: skip
        v = [t["hold30"][key] for t in passes if t.get("hold30", {}).get(key) is not None]
        if v:
            rows.append([key, len(v), min(v), f"{pct(v, 50):.0f}", f"{pct(v, 99):.0f}", max(v)])
    print("\nOver the 30 ticks of the hold, the last of which is the tick it passed on (worst per run, then over runs):\n")
    print(table(["quantity", "runs", "min", "median", "p99", "max"], rows))
    every = [t for k in _keys(d) for t in d["TR"].get(k, []) if t["from"] == "lift" and t["to"] == "carry"]
    held = [t["hold30"].get("ticks_clear_level_even_all") for t in every if t.get("hold30", {}).get("ticks_clear_level_even_all")]
    print(f"\nThe lift check recomputed from the rows, over every lift that passed (delivered or not): in {sum(1 for h in held if h == [30, 30, 30, 30])} of {len(held)} "
          f"all three tests held on all 30 ticks of the hold.")
    why: dict = {}
    for t in passes:
        b = t.get("tick_before_hold")
        if b:
            label = " and ".join(x for x in ("clear", "level", "even") if b.get(x) is False) or "none"
            why[label] = why.get(label, 0) + 1
    print("Which test was still failing on the tick before the hold began (delivered runs): " + ", ".join(f"{k} in {v}" for k, v in sorted(why.items(), key=lambda t: -t[1])) + ".")
    report_dist(d, keys, ["lift_off", "lift_hold", "carry_start", "carry_walk", "carry", "lower_off", "lower_on", "let_go"], ["roll", "roll_a", "tilt", "roll_rate", "corner", "bar_yaw"], "Roll, tilt and clearance by step")


def report_grasp(d: dict, keys: list):
    print("\n## (c) Grasp points and the load split\n")
    grips = [d["GRIP"][k] for k in keys if k in d["GRIP"]]
    off = [max(math.hypot(a[0], a[2]) for a in g["anchor_dmm"].values()) for g in grips]
    delta = [max(abs(m) for m in g["mid_dmm"]) for g in grips]
    half = [h for g in grips for h in g["half_dmm"]]
    geom = [abs(g["share0_geom_e-4"]) for g in grips]
    bound = [58.86 * (dl / 1e4) / (2 * (0.5 - dl / 1e4)) for dl in delta]  # Lean geometry_split_bound, N
    print(f"When the grips engaged ({len(grips)} runs). Worst hand from the bar's centre line (fore-aft and vertical): median {pct(off, 50) / 10:.1f} mm, max {max(off) / 10:.1f} mm.")
    print(f"Hand midpoint along the bar against the planned 0.5 m, worse robot: min {min(delta) / 10:.1f}, median {pct(delta, 50) / 10:.1f}, p99 {pct(delta, 99) / 10:.1f}, max {max(delta) / 10:.1f} mm "
          f"(integers: {min(delta)}, {pct(delta, 50):.0f}, {pct(delta, 99):.0f}, {max(delta)} dmm).")
    print(f"Both robots' midpoints, signed (robot 0, robot 1): medians {pct([g['mid_dmm'][0] for g in grips], 50) / 10:.1f} and {pct([g['mid_dmm'][1] for g in grips], 50) / 10:.1f} mm.")
    print(f"Half the distance between a robot's own hands: min {min(half) / 10:.1f}, median {pct(half, 50) / 10:.1f}, max {max(half) / 10:.1f} mm.")
    print(f"Lean's bound on each robot's load for that midpoint error, W d / (2 (s - d)): median {pct(bound, 50):.2f} N, max {max(bound):.2f} N ({max(bound) / 58.86 * 100:.2f} % of the weight).")
    print(f"Share the anchor midpoints imply for robot 0 with each robot's hands loaded equally, off one half: median {pct(geom, 50) / 100:.2f} %, max {max(geom) / 100:.2f} %.\n")
    rows = []
    for step in ("lift_off", "lift_hold", "carry_start", "carry_walk", "carry", "lower_off"):
        se = across(d, keys, step, "share_err")
        if not se:
            continue
        means = [stat(d, k, step, "share_err")[8] for k in keys if stat(d, k, step, "share_err")]
        gap_means = [stat(d, k, step, "share_gap")[8] for k in keys if stat(d, k, step, "share_gap")]
        own = max(_mx(d, keys, step, "own_0"), _mx(d, keys, step, "own_1"))
        rows.append([step, se["runs"], se["max"], se["max_at"], f"{se['max_p99']:.0f}", f"{se['max_med']:.0f}", f"{se['p99_med']:.0f}", f"{se['med_med']:.0f}",
                     f"{min(means)} / {pct(means, 50):.0f} / {max(means)}", f"{min(gap_means)} / {pct(gap_means, 50):.0f} / {max(gap_means)}", own,
                     _mx(d, keys, step, "lever_gap"), _mx(d, keys, step, "mom")])  # fmt: skip
    print("Measured share of robot 0 minus one half (e-4 = 0.01 %), and what goes with it:\n")
    print(table(["step", "runs", "max abs share error", "seed@tick", "p99 of run max", "median run max", "median run p99", "median run median",
                 "run mean (signed): min / median / max", "run mean of (measured - anchors imply): min / median / max",
                 "max abs own-hands difference (mN)", "max abs (measured - lever rule)", "max abs moment (mNm)"], rows))  # fmt: skip
    hands = ("00", "01", "10", "11")
    rows = []
    for step in ("grip", "lift_on", "lift_off", "carry_start", "carry_walk", "lower_off", "lower_on"):
        row = [step]
        for comp in ("offx", "offz", "strx", "stry", "strz"):
            v = [_mx(d, keys, step, f"{comp}_{h}") for h in hands]
            v = [x for x in v if x is not None]
            p = [_mx(d, keys, step, f"{comp}_{h}", "max_med") for h in hands]
            p = [x for x in p if x is not None]
            row += [max(v) if v else None, f"{max(p):.0f}" if p else None]
        row += [_mx(d, keys, step, "offw_max"), _mx(d, keys, step, "mid_0"), _mx(d, keys, step, "mid_1"), _mx(d, keys, step, "servo_err")]
        rows.append(row)
    print("\nWorst hand per step, dmm. `off`: grasp point from the bar's centre line (bar frame). `str`: grip spring stretch from its anchor (x fore-aft, y along the bar, z vertical).\n")
    print(table(["step", "max offx", "median run max", "max offz", "median run max", "max strx", "median run max", "max stry", "median run max", "max strz", "median run max",
                 "max off (test_carry's measure)", "max mid_0", "max mid_1", "max servo error"], rows))  # fmt: skip


def report_lean(d: dict, keys: list):
    print("\n## (d) Lean against the 22 degree release limit (22000 mdeg)\n")
    rows = []
    for step in STEPS + ("lift_hold", "carry_start", "carry_walk", "held"):
        a = across(d, keys, step, "pair_lean")
        if not a:
            continue
        p = across(d, keys, step, "pair_pitch")
        rows.append([step, a["runs"], a["max"], a["max_at"], f"{a['max_p99']:.0f}", f"{a['max_med']:.0f}", f"{a['p99_med']:.0f}", f"{a['med_med']:.0f}", 22000 - a["max"],
                     f"{a['max'] / 220:.0f} %", p["smax"], p["smin"]])  # fmt: skip
    print(table(["step", "runs", "max lean (worse robot)", "seed@tick", "p99 of run max", "median run max", "median run p99", "median run median", "margin to 22000",
                 "max as share of limit", "max forward pitch", "max backward pitch"], rows))  # fmt: skip


def report_compare(d: dict, names: list[str], steps: list[str]):
    fast, normal = _keys(d, "fast", "delivered"), _keys(d, "normal", "delivered")
    if not fast or not normal:
        return
    print(f"\n## Fast start against normal start ({len(fast)} and {len(normal)} delivered runs)\n")
    rows = []
    for name in names:
        for step in steps:
            a, b = across(d, fast, step, name), across(d, normal, step, name)
            if not a or not b:
                continue
            fmax = sorted(stat(d, k, step, name)[1] for k in fast if stat(d, k, step, name))
            nmax = [stat(d, k, step, name)[1] for k in normal if stat(d, k, step, name)]
            above = sum(1 for v in nmax if v > fmax[-1])
            p90 = pct(fmax, 90)
            rows.append([name, step, UNIT[name], f"{a['max_med']:.0f}", f"{b['max_med']:.0f}", f"{p90:.0f}", a["max"], b["max"], above, sum(1 for v in nmax if v > p90), f"{a['med_med']:.0f}", f"{b['med_med']:.0f}"])
    print(table(["quantity", "step", "unit", "fast: median run max", "normal: median run max", "fast: p90 of run max", "fast: max", "normal: max",
                 "normal runs above the fast max", "normal runs above the fast p90", "fast: median run median", "normal: median run median"], rows))  # fmt: skip


def report_contact(d: dict, keys: list):
    print("\n## The bar touching something while it is carried\n")
    got = [d["CONTACT"][k] for k in keys if k in d["CONTACT"]]
    hit = [c for c in got if c["ticks"]]
    print(f"`f_rack` is the vertical force on the bar from anything but gravity and the grips (m az + weight - grip lift). In the carry step it should be zero.")
    print(f"Runs with a carry step: {len(got)}. Runs in which it reached 0.5 N on at least one tick of carry: {len(hit)} ({100 * len(hit) / max(1, len(got)):.0f} %).\n")
    if not hit:
        return
    rows = []
    for label, vals, unit in (
        ("peak force", [c["force_max_mN"] for c in hit], "mN"), ("impulse", [c["impulse_mNs"] for c in hit], "mN s"), ("ticks touching", [c["ticks"] for c in hit], "ticks"),
        ("separate touches", [c["episodes"] for c in hit], "count"), ("first touch, ticks after carry began", [c["first_since"] for c in hit], "ticks"),
        ("last touch, ticks after carry began", [c["last_since"] for c in hit], "ticks"),
        ("bar x minus pickup rack x, smallest while touching", [c["at"]["bar_x"][0] for c in hit], "dmm"), ("bar x minus pickup rack x, largest while touching", [c["at"]["bar_x"][1] for c in hit], "dmm"),
        ("centre line from the rack's x at the posts, largest while touching", [c["at"]["end_dx"][1] for c in hit], "dmm"),
        ("underside above the rack top at the posts, lowest while touching", [c["at"]["post_clear"][0] for c in hit], "dmm"),
        ("underside above the rack top at the posts, highest while touching", [c["at"]["post_clear"][1] for c in hit], "dmm"),
        ("lowest corner above the rack top, lowest while touching", [c["at"]["corner"][0] for c in hit], "dmm"),
        ("bar centre above its rest height, lowest while touching", [c["at"]["bar_z"][0] for c in hit], "dmm"),
        ("tilt while touching, largest magnitude", [max(abs(v) for v in c["at"]["tilt"]) for c in hit], "mdeg"),
    ):  # fmt: skip
        rows.append([label, unit, min(vals), f"{pct(vals, 50):.0f}", f"{pct(vals, 90):.0f}", f"{pct(vals, 99):.0f}", max(vals)])
    print(table(["over the runs that touched", "unit", "min", "median", "p90", "p99", "max"], rows))
    late = [c for c in hit if c["last_since"] >= 125]
    print(f"\nRuns still touching 125 ticks or more into carry: {len(late)}.")
    for name in ("post_clear", "corner", "bar_z", "bar_zerr"):
        a = across(d, keys, "carry_start", name)
        if a:
            mins = [stat(d, k, "carry_start", name)[6] for k in keys if stat(d, k, "carry_start", name)]
            print(f"`{name}` in the first 125 ticks of carry, lowest value per run (dmm): min {min(mins)}, p10 {pct(mins, 10):.0f}, median {pct(mins, 50):.0f}, p90 {pct(mins, 90):.0f}, max {max(mins)}; runs below zero: {sum(1 for v in mins if v < 0)} of {len(mins)}.")


def report_setdown(d: dict):
    print("\n## Where the bar is when the hands let go\n")
    print("Read on the tick `lower` ended (the set-down check passed, or its 12 s ran out). `drop` is the bar centre's x minus the far rack's x; the posts are 60 mm either side of it and the bar is 30 mm thick either side of its centre line. Along the bar, an end leaves its post when the bar's centre is more than 180 mm off the lane.\n")
    groups: dict = {}
    for k in _keys(d):
        r = d["RUN"][k]
        t = next((t for t in d["TR"].get(k, []) if t["from"] == "lower"), None)
        if t is None:
            continue
        label = "delivered" if r["outcome"] == "delivered" else r["why"]
        groups.setdefault(label, []).append((k, t))
    rows = []
    for label, items in sorted(groups.items()):
        for name, f in (("drop", lambda s: s["bar_x"] - 32000), ("bar_y", lambda s: s["bar_y"]), ("roll", lambda s: s["roll"]), ("tilt", lambda s: s["tilt"]),
                        ("bar_z", lambda s: s["bar_z"]), ("bar_yaw", lambda s: s["bar_yaw"]), ("hands' load (fsum_lp + weight)", lambda s: s["fsum_lp"] + 58860)):  # fmt: skip
            v = [f(t["snap"]) for _, t in items if t["snap"].get("fsum_lp") is not None or "fsum" not in name]
            if v:
                rows.append([label, len(v), name, min(v), f"{pct(v, 1):.0f}", f"{pct(v, 50):.0f}", f"{pct(v, 99):.0f}", max(v)])
    print(table(["outcome", "runs", "quantity (dmm, mdeg, mN)", "min", "p1", "median", "p99", "max"], rows))


# What a monitor could watch while the grips are engaged. Each entry: label, the quantities whose
# largest magnitude counts (several: any of them), and the steps it applies in.
MONITOR = [
    ("lean of either robot", ["pair_lean"], ("lift", "carry", "lower")),
    ("pitch of either robot, either way", ["pitch_0", "pitch_1"], ("lift", "carry", "lower")),
    ("sideways lean of either robot", ["side_0", "side_1"], ("lift", "carry", "lower")),
    ("pitch rate of either robot", ["prate_0", "prate_1"], ("lift", "carry", "lower")),
    ("stance-foot slip of either robot", ["slip_0", "slip_1"], ("lift", "carry", "lower")),
    ("forward speed of either robot", ["vfwd_0", "vfwd_1"], ("lift", "carry", "lower")),
    ("heading of either robot", ["yaw_0", "yaw_1"], ("lift", "carry", "lower")),
    ("lateral error of either robot", ["lat_0", "lat_1"], ("lift", "carry", "lower")),
    ("one robot ahead of the other", ["pair_xgap"], ("lift", "carry", "lower")),
    ("bar ahead of the pair's reach", ["bar_lead"], ("lift", "carry", "lower")),
    ("bar vertical acceleration, raw", ["az_raw"], ("lift", "carry", "lower")),
    ("bar acceleration magnitude, raw", ["a_raw"], ("lift", "carry", "lower")),
    ("bar vertical acceleration, low-passed", ["az_lp"], ("lift", "carry", "lower")),
    ("bar acceleration magnitude, low-passed", ["a_lp"], ("lift", "carry", "lower")),
    ("hand force sum minus weight, low-passed", ["fsum_lp"], ("carry",)),
    ("share of the load off one half", ["share_err"], ("carry",)),
    ("bar tilt", ["tilt"], ("lift", "carry", "lower")),
    ("bar roll", ["roll"], ("lift", "carry", "lower")),
    ("bar roll rate", ["roll_rate"], ("lift", "carry", "lower")),
    ("bar heading", ["bar_yaw"], ("lift", "carry", "lower")),
    ("bar height off the asked height", ["bar_zerr"], ("lift", "carry", "lower")),
    ("bar sideways drift from the lane", ["bar_y"], ("lift", "carry", "lower")),
    ("bar past the far rack (centre)", ["drop_dx"], ("lower",)),
    ("bar centre line off the rack at the posts", ["end_dx"], ("lift", "lower")),
    ("hand off the bar's centre line", ["offw_max"], ("lift", "carry", "lower")),
    ("grip stretch, fore-aft", ["strx_00", "strx_01", "strx_10", "strx_11"], ("lift", "carry", "lower")),
    ("grip stretch, along the bar", ["stry_00", "stry_01", "stry_10", "stry_11"], ("lift", "carry", "lower")),
    ("grip stretch, vertical", ["strz_00", "strz_01", "strz_10", "strz_11"], ("lift", "carry", "lower")),
    ("hand midpoint off the planned 0.5 m", ["mid_0", "mid_1"], ("lift", "carry", "lower")),
    ("arm servo error", ["servo_err"], ("lift", "carry", "lower")),
]
MARGIN = 1.25  # proposed threshold = the largest value any delivered run reached, times this, rounded up to two digits


def round_up(v: float) -> int:
    """Up to two significant digits."""
    if v <= 0:
        return 0
    k = 10 ** max(0, int(math.floor(math.log10(v))) - 1)
    return int(math.ceil(v / k) * k)


def run_max(d: dict, key, step: str, names: list[str]):
    v = [stat(d, key, step, n)[1] for n in names if stat(d, key, step, n)]
    return max(v) if v else None


def envelope(d: dict, keys: list) -> dict:
    """(label, step) -> the largest value over the runs in `keys` and the threshold proposed from it."""
    out = {}
    for label, names, steps in MONITOR:
        for step in steps:
            v = [(run_max(d, k, step, names), k) for k in keys]
            v = [(x, k) for x, k in v if x is not None]
            if not v:
                continue
            top, top_key = max(v)
            vals = [x for x, _ in v]
            out[(label, step)] = {"names": names, "max": top, "seed": top_key[1], "p99": pct(vals, 99), "med": pct(vals, 50), "thr": round_up(top * MARGIN), "runs": len(v)}
    return out


def alarms(d: dict, keys: list, env: dict, label: str, step: str) -> list:
    e = env[(label, step)]
    return [k for k in keys if (run_max(d, k, step, e["names"]) or 0) > e["thr"]]


def first_trip(d: dict, key, env: dict, label: str):
    """Earliest tick, over the steps the entry applies in, at which a run that did not deliver went over the threshold."""
    best = None
    for (lab, step), e in env.items():
        if lab != label:
            continue
        for n in e["names"]:
            t = first_over(d, key, step, n, e["thr"] + 1)
            if t is not None and (best is None or t < best[0]):
                best = (t, step, n)
    return best


def report_envelope(d: dict):  # noqa: PLR0912, PLR0915
    good = _keys(d, outcome="delivered")
    env = envelope(d, good)
    fast = _keys(d, "fast", "delivered")
    mid = sorted(k[1] for k in fast)[len(fast) // 2] if fast else 0  # the fast-start seeds, split in two halves by seed
    half_a = [k for k in fast if k[1] < mid]
    half_b = [k for k in fast if k[1] >= mid]
    normal = _keys(d, "normal", "delivered")
    env_a, env_fast = envelope(d, half_a), envelope(d, fast)
    print(f"\n## Proposed monitor envelope\n")
    print(f"Threshold = the largest magnitude any of the {len(good)} delivered runs reached in that step, times {MARGIN}, rounded up to two digits. "
          f"By construction no delivered run trips it. Two checks of how far that generalises: thresholds set the same way from the {len(half_a)} delivered runs "
          f"of the lower half of the fast-start seeds (below {mid}) and tried on the {len(half_b)} of the upper half; and thresholds set from the {len(fast)} fast-start runs tried on the {len(normal)} normal-start runs.\n")
    unit_of = lambda names: UNIT[names[0]]  # noqa: E731
    rows = []
    for (label, step), e in env.items():
        u = unit_of(e["names"])
        a = len([k for k in half_b if (run_max(d, k, step, e["names"]) or 0) > env_a[(label, step)]["thr"]]) if (label, step) in env_a else None
        b = len([k for k in normal if (run_max(d, k, step, e["names"]) or 0) > env_fast[(label, step)]["thr"]]) if (label, step) in env_fast else None
        rows.append([label, step, u, f"{e['med']:.0f}", f"{e['p99']:.0f}", e["max"], si(e["max"], u), e["seed"], e["thr"], si(e["thr"], u), f"{100 * (e['thr'] / e['max'] - 1):.0f} %" if e["max"] else "-",
                     len(alarms(d, good, env, label, step)), a, b])  # fmt: skip
    print(table(["quantity", "step", "unit", "median run max", "p99 of run max", "max over delivered runs", "(SI)", "seed of max", "threshold", "(SI)", "margin over max",
                 "delivered runs over it", "second-half runs over first-half threshold", "normal-start runs over fast-start threshold"], rows))  # fmt: skip

    bad = [k for k in _keys(d) if d["RUN"][k]["outcome"] != "delivered"]
    classes: dict = {}
    for k in bad:
        classes.setdefault(d["RUN"][k]["why"] or d["RUN"][k]["outcome"], []).append(k)

    def deadline(k):
        """The tick a monitor would have to beat: the release at 22 degrees for a tipped run, the end of `lower` for a set-down that went wrong."""
        r = d["RUN"][k]
        if r["why"] in ("off_rack", "no_set_down"):
            t = next((t for t in d["TR"].get(k, []) if t["from"] == "lower"), None)
            return t["tick"] if t else r["end"]["tick"]
        return r["end"]["tick"]

    print("\n### Would it have caught the runs that did not deliver?\n")
    print("For each class of failure and each quantity: how many runs went over the threshold before the deadline, and how many ticks before (min / median / max). "
          "Deadline: for `tipped`, the tick the code's own 22 degree test released the bar; for `off_rack`, the tick the set-down check passed and the hands began to open; "
          "for `no_set_down`, the tick lower's 12 s ran out. Ticks come from record ladders thinned to 2 % steps of the value, so a lead can be understated, never overstated.\n")
    labels = [m[0] for m in MONITOR]
    head = ["quantity"] + [f"{c} ({len(ks)} runs): caught, lead ticks min / median / max" for c, ks in sorted(classes.items()) if c != "fell"]
    rows = []
    trips: dict = {}
    for label in labels:
        row = [label]
        for c, ks in sorted(classes.items()):
            if c == "fell":
                continue
            leads = []
            for k in ks:
                t = first_trip(d, k, env, label)
                if t is not None and t[0] <= deadline(k):
                    leads.append(deadline(k) - t[0])
                    trips.setdefault(k, []).append((deadline(k) - t[0], label, t[1]))
            row.append(f"{len(leads)} of {len(ks)}" + (f": {min(leads)} / {pct(leads, 50):.0f} / {max(leads)}" if leads else ""))
        rows.append(row)
    print(table(head, rows))
    print("\nPer run, the three quantities that would have tripped first (ticks before the deadline, quantity, step):\n")
    rows = []
    for k in bad:
        r = d["RUN"][k]
        if r["why"] == "fell":
            rows.append([k[0], k[1], r["why"], r["end"]["step"], r["end"]["tick"], "-", "not held: the grips were never engaged"])
            continue
        best = sorted(trips.get(k, []), reverse=True)[:3]
        rows.append([k[0], k[1], r["why"], r["end"]["step"], r["end"]["tick"], deadline(k), "; ".join(f"{a} {b} ({c})" for a, b, c in best) if best else "nothing tripped"])
    print(table(["start", "seed", "why", "ended in", "end tick", "deadline tick", "first three trips"], rows))

    # does an earlier step already tell the runs apart?
    print("\n### Do earlier steps tell the bad runs from the good ones?\n")
    print("For each class: quantities for which at least half of its runs were, in a step BEFORE the one they failed in, above the largest value of every delivered run in that step.\n")
    order = ["ready", "reach", "seat", "grip", "lift", "lift_hold", "carry_start", "carry_walk", "carry", "lower_off"]
    before = {"tipped": ["ready", "reach", "seat", "grip", "lift", "lift_hold"], "off_rack": order[:-1], "no_set_down": order[:-1]}
    rows = []
    for c, ks in sorted(classes.items()):
        for step in before.get(c, []):
            for name, _, _, _ in Q:
                a = across(d, good, step, name)
                if not a:
                    continue
                over = [k for k in ks if stat(d, k, step, name) and stat(d, k, step, name)[1] > a["max"]]
                over99 = [k for k in ks if stat(d, k, step, name) and stat(d, k, step, name)[1] > a["max_p99"]]
                if 2 * len(over) >= len(ks):
                    rows.append([c, step, name, UNIT[name], a["max"], f"{a['max_p99']:.0f}", len(over), len(over99), len(ks)])
    print(table(["class", "step", "quantity", "unit", "max over delivered", "p99 over delivered", "runs above the max", "runs above the p99", "runs in class"], rows) if rows else "None.")


def _class(d: dict, k) -> str:
    r = d["RUN"][k]
    return r["outcome"] if r["outcome"] in ("delivered", "tipped", "fell") else r["why"]


def _tr(d: dict, k, step: str):
    return next((t for t in d["TR"].get(k, []) if t["from"] == step), None)


def report_gates(d: dict):  # noqa: PLR0912, PLR0915
    """Checks at a decision, not over a step: how long the lift took, and where the bar is when the hands let go."""
    print("\n## Two checks at a decision\n")
    keys = [k for k in _keys(d) if _tr(d, k, "lift") and _tr(d, k, "lift")["to"] == "carry"]
    print("### How long the lift took (ticks from the grips engaging to the lift check passing)\n")
    bands = (("124-133", 0, 133), ("134-138", 134, 138), ("139-200", 139, 200), ("201-235", 201, 235), ("236 and over", 236, 10**6))
    classes = ("delivered", "tipped", "off_rack", "no_set_down")
    rows = []
    for label, lo, hi in bands:
        ks = [k for k in keys if lo <= _tr(d, k, "lift")["t_ticks"] <= hi]
        rows.append([label, len(ks)] + [sum(1 for k in ks if _class(d, k) == c) for c in classes])
    print(table(["lift ticks", "runs"] + list(classes), rows))
    n = [_tr(d, k, "lift")["t_ticks"] for k in keys]
    print(f"\nAll {len(keys)} lifts that passed: min {min(n)}, median {pct(n, 50):.0f}, max {max(n)} ticks.")
    for name, ks in (("fast seeds 1000-1119", [k for k in keys if k[0] == "fast" and k[1] < 1120]), ("fast seeds 1120-1239", [k for k in keys if k[0] == "fast" and k[1] >= 1120]),
                     ("normal start", [k for k in keys if k[0] == "normal"]), ("all", keys)):  # fmt: skip
        inside = [k for k in ks if 139 <= _tr(d, k, "lift")["t_ticks"] <= 235]
        outside = [k for k in ks if k not in inside]
        print(f"Band 139 to 235 ticks, {name}: inside {len(inside)} runs, {sum(1 for k in inside if _class(d, k) == 'delivered')} delivered; "
              f"outside {len(outside)} runs, {sum(1 for k in outside if _class(d, k) == 'delivered')} delivered, {sum(1 for k in outside if _class(d, k) != 'delivered')} not.")
    rows = []
    for label, lo, hi in (("138 and under", 0, 138), ("139-235", 139, 235), ("236 and over", 236, 10**6)):
        ks = [k for k in keys if lo <= _tr(d, k, "lift")["t_ticks"] <= hi]
        why: dict = {}
        for k in ks:
            b = _tr(d, k, "lift").get("tick_before_hold") or {}
            w = " and ".join(x for x in ("clear", "level", "even") if b.get(x) is False) or "none"
            why[w] = why.get(w, 0) + 1
        ks2 = [k for k in ks if _tr(d, k, "carry") and _tr(d, k, "carry")["to"] == "lower"]
        f = lambda v: f"{min(v)} / {pct(v, 50):.0f} / {max(v)}" if v else "-"  # noqa: E731
        rows.append([label, len(ks), str(why), f([stat(d, k, "lift", "bar_y")[1] for k in ks]), f([_tr(d, k, "carry")["t_ticks"] for k in ks2]),
                     f([_tr(d, k, "carry")["snap"]["bar_x"] - 32000 for k in ks2]), f([stat(d, k, "lower", "drop_dx")[7] for k in ks2 if stat(d, k, "lower", "drop_dx")]),
                     f([max(stat(d, k, "lower", "vfwd_0")[7], stat(d, k, "lower", "vfwd_1")[7]) for k in ks2 if stat(d, k, "lower", "vfwd_0")]),
                     f([max(stat(d, k, "lower", "xerr_0")[7], stat(d, k, "lower", "xerr_1")[7]) for k in ks2 if stat(d, k, "lower", "xerr_0")])])  # fmt: skip
    print("\nWhat goes with it (min / median / max over the group; dmm and mm/s):\n")
    print(table(["lift ticks", "runs", "test still failing on the tick before the hold", "largest sideways drift of the bar in lift", "carry ticks (runs that reached lower)",
                 "bar x minus far rack x when carry ended", "furthest the bar went past the far rack in lower", "fastest forward speed of a robot in lower",
                 "largest distance of a robot behind its hold point in lower"], rows))  # fmt: skip
    over = [k for k in keys if stat(d, k, "lower", "drop_dx") and stat(d, k, "lower", "drop_dx")[7] >= 1000]
    c: dict = {}
    for k in over:
        c[_class(d, k)] = c.get(_class(d, k), 0) + 1
    under = [k for k in keys if stat(d, k, "lower", "drop_dx") and stat(d, k, "lower", "drop_dx")[7] < 1000]
    print(f"\nRuns in which the bar went 100 mm or more past the far rack during lower: {len(over)} ({c}). Runs in which it did not: {len(under)}, of which "
          f"{sum(1 for k in under if _class(d, k) == 'delivered')} delivered; the largest overshoot among those: {max(stat(d, k, 'lower', 'drop_dx')[7] for k in under)} dmm.")
    leads = []
    for k in over:
        if _class(d, k) == "delivered":
            continue
        t = first_over(d, k, "lower", "drop_dx", 1000)
        if t is not None:
            leads.append(_tr(d, k, "lower")["tick"] - t)
    if leads:
        print(f"For the {len(leads)} of them that did not deliver: ticks from the bar first being 100 mm past the rack to the end of lower: min {min(leads)}, median {pct(leads, 50):.0f}, max {max(leads)}.")

    print("\n### Lean of the tipping robot: how early a lower limit would have let go\n")
    tipped = [k for k in _keys(d) if _class(d, k) == "tipped"]
    good = _keys(d, outcome="delivered")
    top = max(run_max(d, k, "carry", ["pair_lean"]) for k in good)
    rows = []
    for thr in (11000, 12000, 13000, 14000, 15000, 16000, 18000, 20000):
        leads = [d["RUN"][k]["end"]["tick"] - t for k in tipped for t in [first_over(d, k, "carry", "pair_lean", thr)] if t is not None]
        rows.append([thr, si(thr, "mdeg"), f"{100 * (thr / top - 1):.0f} %", sum(1 for k in good if any((run_max(d, k, s, ["pair_lean"]) or 0) >= thr for s in ("lift", "carry", "lower"))),
                     f"{len(leads)} of {len(tipped)}", min(leads) if leads else None, f"{pct(leads, 50):.0f}" if leads else None, max(leads) if leads else None])  # fmt: skip
    print(table(["lean limit (mdeg)", "(SI)", "above the largest lean of a delivered run in carry", "delivered runs reaching it while held", "tipped runs reaching it before 22 deg",
                 "ticks earlier than the 22 deg release: min", "median", "max"], rows))  # fmt: skip
    after = [(k[1], min(x for x in d["RUN"][k]["down_tick"] if x) - d["RUN"][k]["end"]["tick"]) for k in tipped if any(d["RUN"][k]["down_tick"])]
    when = f", {min(a for _, a in after)} to {max(a for _, a in after)} ticks later" if after else ""
    print(f"\nAfter the release at 22 degrees a robot went down in {len(after)} of {len(tipped)} tipped runs{when}. "
          f"Ticks into carry at the release: {sorted(d['RUN'][k]['step_ticks'].get('carry', 0) for k in tipped)}.")

    print("\n### The bar on the tick the set-down check passed\n")
    rows = []
    for c in ("delivered", "off_rack"):
        ks = [k for k in _keys(d) if _class(d, k) == c and _tr(d, k, "lower") and _tr(d, k, "lower")["to"] == "let_go"]
        roll = sorted(abs(_tr(d, k, "lower")["snap"]["roll"]) for k in ks)
        drop = sorted(_tr(d, k, "lower")["snap"]["bar_x"] - 32000 for k in ks)
        rows.append([c, len(ks), roll[0], f"{pct(roll, 50):.0f}", f"{pct(roll, 99):.0f}", str(roll[-4:]), drop[0], f"{pct(drop, 50):.0f}", f"{pct(drop, 99):.0f}", str(drop[-4:])])
    print(table(["outcome", "runs", "abs roll (mdeg): min", "median", "p99", "four largest", "bar x minus far rack x (dmm): min", "median", "p99", "four largest"], rows))


def report_envelope_compact(d: dict):
    """The envelope again, one row per quantity: largest value over delivered runs -> threshold, per step."""
    good = _keys(d, outcome="delivered")
    env = envelope(d, good)
    fast = _keys(d, "fast", "delivered")
    half_a, half_b, normal = [k for k in fast if k[1] < 1120], [k for k in fast if k[1] >= 1120], _keys(d, "normal", "delivered")
    env_a, env_fast = envelope(d, half_a), envelope(d, fast)
    bad = [k for k in _keys(d) if d["RUN"][k]["outcome"] != "delivered" and d["RUN"][k]["why"] != "fell"]

    def deadline(k):
        r = d["RUN"][k]
        if r["why"] in ("off_rack", "no_set_down"):
            t = _tr(d, k, "lower")
            return t["tick"] if t else r["end"]["tick"]
        return r["end"]["tick"]

    print("\n### The envelope, one row per quantity\n")
    print("Each step cell: largest magnitude over the delivered runs -> proposed threshold, in the integer unit. `-`: not applicable in that step. "
          "Out-of-sample: runs over a threshold set the same way from other runs (seeds 1120-1239 against thresholds from 1000-1119, then normal start against thresholds from fast start). "
          "Caught: runs of that class over the threshold before the deadline, with the ticks of warning (min / median / max).\n")
    rows = []
    for label, names, steps in MONITOR:
        u = UNIT[names[0]]
        cells, sis, oos_a, oos_b = [], [], 0, 0
        for step in ("lift", "carry", "lower"):
            e = env.get((label, step))
            if not e:
                cells.append("-")
                continue
            cells.append(f"{e['max']} -> {e['thr']}")
            sis.append(si(e["thr"], u).split(" ")[0])
            if (label, step) in env_a:
                oos_a += len([k for k in half_b if (run_max(d, k, step, names) or 0) > env_a[(label, step)]["thr"]])
            if (label, step) in env_fast:
                oos_b += len([k for k in normal if (run_max(d, k, step, names) or 0) > env_fast[(label, step)]["thr"]])
        caught = []
        for c in ("tipped", "off_rack", "no_set_down"):
            ks = [k for k in bad if d["RUN"][k]["why"] == c]
            leads = [deadline(k) - t[0] for k in ks for t in [first_trip(d, k, env, label)] if t is not None and t[0] <= deadline(k)]
            caught.append(f"{len(leads)} of {len(ks)}" + (f" ({min(leads)} / {pct(leads, 50):.0f} / {max(leads)})" if leads else ""))
        rows.append([label, u] + cells + [" / ".join(sis) + " " + SI[u][1], f"{oos_a} of {len(half_b)}, {oos_b} of {len(normal)}"] + caught)
    print(table(["quantity", "unit", "lift: max -> threshold", "carry: max -> threshold", "lower: max -> threshold", "thresholds in SI (lift / carry / lower)",
                 "out-of-sample runs over", "tipped caught (ticks)", "off_rack caught (ticks)", "no_set_down caught (ticks)"], rows))  # fmt: skip


def report_roll_limits(d: dict):
    """What a roll requirement in the lift check would have met in these runs (the check has none in the code measured)."""
    passes = [(k, t) for k in _keys(d) for t in d["TR"].get(k, []) if t["from"] == "lift" and t["to"] == "carry"]
    print(f"\n### A roll limit in the lift check, against these {len(passes)} lifts\n")
    print("The code measured has no roll test. Had the check also required the roll below a limit on each of the 30 hold ticks, these lifts would not have passed when they did "
          "(they might have passed later, which this cannot tell). All lifts that passed are counted, whatever happened afterwards.\n")
    rows = []
    for lim in (300, 500, 750, 1000, 1250, 1500, 2000, 7500):
        at = sum(1 for _, t in passes if abs(t["snap"]["roll"]) >= lim)
        hold = sum(1 for _, t in passes if t["hold30"]["roll_max"] >= lim)
        rows.append([lim, si(lim, "mdeg"), at, hold, f"{100 * hold / len(passes):.1f} %"])
    print(table(["roll limit (mdeg)", "(SI)", "lifts over it on the tick they passed", "lifts over it on some tick of the hold", "share"], rows))
    v = sorted(t["hold30"]["roll_max"] for _, t in passes)
    print(f"\nLargest roll in the hold, over all lifts that passed: median {pct(v, 50):.0f}, p90 {pct(v, 90):.0f}, p99 {pct(v, 99):.0f}, max {v[-1]} mdeg. "
          f"As the `a` of the Lean roll theorem (limit 0.13 = 1300 e-4): max {max(t['hold30']['roll_a_max'] for _, t in passes)} e-4.")


KEY_NAMES = ["bar_z", "bar_zerr", "bar_y", "bar_lead", "post_clear", "corner", "az_raw", "az_lp", "a_raw", "a_lp", "ax_raw", "ay_raw", "tilt", "roll", "roll_a", "roll_rate", "bar_yaw",
             "pair_lean", "pair_pitch", "pair_xgap", "fsum_lp", "fsum_sub", "share_err", "own_0", "own_1", "fx_0", "fx_1", "fz_00", "fz_01", "fz_10", "fz_11", "offw_max",
             "strx_00", "stry_00", "strz_00", "strx_01", "stry_01", "strz_01", "strx_10", "stry_10", "strz_10", "strx_11", "stry_11", "strz_11", "mid_0", "mid_1", "servo_err",
             "lean_0", "lean_1", "pitch_0", "pitch_1", "side_0", "side_1", "prate_0", "prate_1", "vfwd_0", "vfwd_1", "vlat_0", "vlat_1", "yaw_0", "yaw_1", "lat_0", "lat_1",
             "handlat_0", "handlat_1", "xerr_0", "xerr_1", "ix_0", "ix_1", "iy_0", "iy_1", "iw_0", "iw_1", "cmdf_0", "cmdf_1", "cmdl_0", "cmdl_1", "cmdw_0", "cmdw_1",
             "shift_0", "shift_1", "slip_0", "slip_1", "splo_0", "sphi_0", "ello_0", "elhi_0", "splo_1", "sphi_1", "ello_1", "elhi_1"]  # fmt: skip


def analyse(paths: list[str]) -> int:
    """Tables from job logs. `--all` adds every quantity by step."""
    full = "--all" in paths
    paths = [p for p in paths if not p.startswith("--")]
    d = load(paths)
    if not d["RUN"]:
        print("no RUN lines in", paths)
        return 1
    good = _keys(d, outcome="delivered")

    def section(report, *args):
        # a section written for runs that failed in some way (a tipped carrier, a bar set down off
        # the rack) has nothing to tabulate when no run failed that way: say so and go on
        try:
            report(*args)
        except (ValueError, IndexError, KeyError, ZeroDivisionError) as e:
            print(f"\n(the rest of this section is left out: {report.__name__} had no runs of the kind it tabulates: {type(e).__name__}: {e})")

    section(report_outcomes, d)
    section(report_steps, d)
    section(report_strict, d)
    section(report_accel, d, good)
    section(report_roll, d, good)
    section(report_roll_limits, d)
    section(report_grasp, d, good)
    section(report_lean, d, good)
    section(report_contact, d, good)
    section(report_setdown, d)
    section(report_gates, d)
    section(report_envelope, d)
    section(report_envelope_compact, d)
    section(report_compare, d, ["pair_lean", "az_raw", "a_raw", "fsum_lp", "tilt", "roll", "bar_zerr", "share_err", "offw_max", "bar_y", "yaw_0", "lat_0", "servo_err"],
                   ["seat", "lift", "lift_hold", "carry_start", "carry_walk", "lower"])
    if full:
        print("\n## Every quantity, by step (delivered runs)\n")
        for step in ("ready", "reach", "seat", "grip", "lift_on", "lift_off", "lift_hold", "carry_start", "carry_walk", "lower_off", "lower_on", "let_go", "retreat"):
            report_dist(d, good, [step], KEY_NAMES, step)
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] in ("run", "plain"):
        fn = run if sys.argv[1] == "run" else plain
        sys.exit(fn(int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "fast"))
    if len(sys.argv) >= 3 and sys.argv[1] == "analyse":
        sys.exit(analyse(sys.argv[2:]))
    print(__doc__)
    sys.exit(2)
