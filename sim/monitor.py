"""The carry's runtime monitor: it measures, every tick, what the guard is asked with.

The Lean theorems in `lean/` are about a model. They hold if the carry stays inside an
envelope: the robots lean little, the hands stay on the bar, the bar stays near level.
Nothing checked that while a carry ran. This module reads those quantities from the
simulator on every tick of a carry and hands them, as whole numbers, to `guard_raw` in
carry/steps.bend (through the raw table sim/steps.py loads). The limits and the decision
are there, stated by the `mon_` laws in LAWS.bend; a carry that leaves the envelope while
the grips hold the bar in lift, carry or lower is called off with the grips released.

It only reads. Nothing here commands a robot, moves the bar or changes the simulator's
state; it keeps one number of its own between ticks (each robot's last forward lean, for
the rate) and a record of the run.

The quantities, each computed as the measurement campaign of 2026-12-06 computed it (264
carries, every tick; its limits are what carry/steps.bend holds), at the top of the tick,
from the state the physics of the tick before left:

  lean_a, lean_b  each robot's lean from upright: acos of the cosine `sim.tilt_cos` gives,
                  the cosine the old 22 degree test used. Millidegrees, rounded up.
  hand            the worst of the four hands' distance from the bar's centre line, in
                  world x and z, as tests/test_carry.py measures it. Tenths of a mm, up.
  tilt            the bar's long axis from level (`asin` of its vertical component).
                  Millidegrees, magnitude, up.
  roll            the bar's section turned about that axis (`atan2` of the vertical
                  components of its fore-aft and up axes). Millidegrees, magnitude, up.
                  The guard uses it in the carry only.
  rate            the faster of the two robots' change of forward lean (`sim.pitch`): the
                  difference over one tick, divided by the tick. Millidegrees a second, up.
  slip            the faster of the two robots' standing-foot sliding speed, low-passed
                  (`sim.slip`). Millimetres a second, up.

Not monitored, on purpose: the bar's acceleration and the sum of the hand forces. The
campaign found no usable margin (typically 1.67 m/s^2 and at worst 5.45 m/s^2 while
walking, 10 to 33 N of error in "the hands carry the weight" on a 58.86 N bar) and no
failed run that those would have caught. lean/README.md says what that means for the
force-sum theorem.

What it records for each run and does not act on (see `Monitor.record`): how many ticks
the lift took, the lowest the bar's underside came over the pickup posts after the lift
check passed, for as long as the bar is still above them (at most the first 125 ticks of
the carry; the lift check holds only on the ticks it passed, tests/test_carry.py checks
this number, and no reading calls a carry off for it), the bar's roll and how far
it was past the far rack when the grips let go, the readings on which the set-down handed
over to letting go, whether reach and seat went on by their test or by their timeout, the
largest value of each guarded quantity in each step, and
what called the carry off if something did. With VOICE_G1_MONITOR_LOG set in the
environment the record is printed as one `MONITOR {json}` line when the carry ends.
"""

from __future__ import annotations

import json
import math
import os

import numpy as np

from .g1sim import BEAM_HX, BEAM_HZ, DROP_X, LANE_Y, PICK_X, POST_DY, POST_H, RACK_TOP, quat_rotate
from .steps import DMM, GUARDED, MDEG, MM_S, up

EX, EY, EZ = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])
POSTS_TICKS = 125  # the bar is over the pickup posts for this long, at most, after the carry begins
ENVELOPE = ("hand", "tilt", "rate", "slip", "roll")  # the guard's readings besides the watch's four


def bar_axes(sim) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The bar's centre and its three axes (fore-aft, long, up) in the world, from the body
    state the grip force itself uses. 64-bit."""
    bq = sim.state_0.body_q.numpy()
    xb, qb = bq[sim.beam_body][:3].astype(np.float64), bq[sim.beam_body][3:7].astype(np.float64)
    return xb, quat_rotate(qb, EX), quat_rotate(qb, EY), quat_rotate(qb, EZ)


def hand_off(sim, robots, xb: np.ndarray) -> float:
    """The worst hand's distance from the bar's centre line, m, in world x and z."""
    bq = sim.state_0.body_q.numpy()
    worst = 0.0
    for r in robots:
        gp = sim.grasp_points(r, bq).astype(np.float64)
        for s in (0, 1):
            worst = max(worst, float(np.hypot(gp[s][0] - xb[0], gp[s][2] - xb[2])))
    return worst


def post_clearance(xb: np.ndarray, ax: np.ndarray, ay: np.ndarray, az: np.ndarray) -> float | None:
    """How far the bar's underside is above the rack top where its centre line crosses the
    two rack posts, the lower of the two, m. Tilt and roll included. None if the bar lies
    nowhere near across the posts."""
    if abs(ay[1]) <= 0.5:
        return None
    reach = [(LANE_Y + sgn * POST_DY - xb[1]) / ay[1] for sgn in (-1.0, 1.0)]  # along the bar to each post
    return min(xb[2] + t * ay[2] for t in reach) - BEAM_HX * abs(ax[2]) - BEAM_HZ * abs(az[2]) - RACK_TOP


def over_pickup_posts(xb: np.ndarray, ay: np.ndarray) -> bool:
    """Is any of the bar still above a post of the pickup rack? Where its centre line crosses
    each post's y, is it within the post's half width plus the bar's of the rack's x."""
    if abs(ay[1]) <= 0.5:
        return False
    reach = [(LANE_Y + sgn * POST_DY - xb[1]) / ay[1] for sgn in (-1.0, 1.0)]
    return any(abs(xb[0] + t * ay[0] - PICK_X) < POST_H + BEAM_HX for t in reach)


class Monitor:
    def __init__(self, sim, robots):
        self.sim = sim
        self.robots = list(robots)
        self._pitch: dict[int, float] = {}  # each robot's forward lean on the tick before, degrees
        self._released = False
        self.record: dict = {
            "lift_ticks": None,  # ticks from the grips engaging to the lift check passing
            "post_clear_min_dmm": None,  # lowest underside clearance over the pickup posts in the carry, while the bar is above them
            "post_clear_min_tick": None,  # ... and the tick of the carry it was on
            "release": None,  # {"step", "tick", "roll_mdeg", "past_rack_dmm"} when the grips let go
            "set_down": None,  # the readings the table was asked with on the tick lower went on to let_go
            "advanced": {},  # "reach" / "seat": "test" or "timeout"
            "max": {s: dict.fromkeys(("lean", *ENVELOPE), 0) for s in GUARDED},  # largest reading per guarded step, grips engaged
            "called_off": None,  # what the guard said, in which step and tick, with the readings
            "ended": None,
        }

    # -- every tick ----------------------------------------------------------

    def read(self, task, dt: float) -> tuple[dict, dict]:
        """This tick's readings: the watch's four and the envelope's five, as whole numbers
        (None for one that could not be measured; the table then refuses to answer)."""
        sim = self.sim
        a, b = self.robots
        lean = {r: up(math.degrees(math.acos(min(1.0, max(-1.0, sim.tilt_cos(r))))), MDEG) for r in self.robots}
        vitals = {"down": sum(1 for r in self.robots if sim.down[r]), "grips": len(sim.grips), "lean_a": lean[a], "lean_b": lean[b]}

        rate = 0.0
        for r in self.robots:
            pitch = math.degrees(sim.pitch(r))
            if r in self._pitch:
                rate = max(rate, abs(pitch - self._pitch[r]) / dt)
            self._pitch[r] = pitch
        envelope = {"hand": 0, "tilt": 0, "rate": up(rate, MDEG), "slip": up(max(float(sim.slip[r]) for r in self.robots), MM_S), "roll": 0}
        if sim.grips:
            xb, ax, ay, az = bar_axes(sim)
            envelope["hand"] = up(hand_off(sim, self.robots, xb), DMM)
            envelope["tilt"] = up(abs(math.degrees(math.asin(float(np.clip(ay[2], -1.0, 1.0))))), MDEG)
            envelope["roll"] = up(abs(math.degrees(math.atan2(ax[2], az[2]))), MDEG)
            if task.phase in GUARDED:
                top = self.record["max"][task.phase]
                for k, v in (("lean", max(lean.values(), default=0, key=lambda v: v or 0)), *envelope.items()):
                    top[k] = max(top[k], v or 0)
            if task.phase == "carry" and task.n <= POSTS_TICKS and over_pickup_posts(xb, ay):
                clear = post_clearance(xb, ax, ay, az)
                if clear is not None:
                    dmm = int(round(clear * DMM))
                    if self.record["post_clear_min_dmm"] is None or dmm < self.record["post_clear_min_dmm"]:
                        self.record["post_clear_min_dmm"], self.record["post_clear_min_tick"] = dmm, task.n
        return vitals, envelope

    # -- when something happens ----------------------------------------------

    def advanced(self, task, verdict):
        """The step's own question sent the pair on. Called before the step changes."""
        if task.phase == "lift":
            self.record["lift_ticks"] = task.n
        asked = getattr(task, "asked", None)
        if task.phase == "lower" and asked is not None and asked[0] == "lower":
            self.record["set_down"] = dict(asked[1])
        if task.phase in ("reach", "seat") and asked is not None and asked[0] == task.phase:
            # by its test, if the same readings would have sent it on before the time limit
            early = task._ask(task.phase, **{**asked[1], "ticks": task.steps_not_late(task.phase)})
            self.record["advanced"][task.phase] = "test" if early == verdict else "timeout"

    def released(self, task):
        """The grips are about to let go: where the bar is."""
        if self._released or not self.sim.grips:
            return
        self._released = True
        xb, ax, _ay, az = bar_axes(self.sim)
        self.record["release"] = {
            "step": task.phase,
            "tick": task.n,
            "roll_mdeg": int(round(math.degrees(math.atan2(ax[2], az[2])) * MDEG)),
            "past_rack_dmm": int(round((xb[0] - DROP_X) * DMM)),
            "from_pickup_dmm": int(round((xb[0] - PICK_X) * DMM)),
        }

    def called_off(self, task, alarm, vitals: dict, envelope: dict):
        self.record["called_off"] = {"answer": str(alarm), "step": task.phase, "tick": task.n, "grips": len(self.sim.grips), **vitals, **envelope}

    def ended(self, task, text: str, ok: bool):
        """The carry is over (finished or called off). Called before the grips are released."""
        self.released(task)
        self.record["ended"] = {"ok": ok, "step": task.phase, "tick": task.n, "text": text}
        if os.environ.get("VOICE_G1_MONITOR_LOG"):
            print("MONITOR " + json.dumps(self.record, sort_keys=True), flush=True)
