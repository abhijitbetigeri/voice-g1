"""The two-robot carry: pick the cargo beam off its rack, carry it, set it on the far rack.

What is learned and what is scripted, so nobody is misled:

  * Legs and balance are the walking policy throughout, including while it bears the load.
  * The ARMS are scripted. Each hand is servoed (shoulder pitch and elbow, through the arm's
    own Jacobian) to a target point: under the bar, onto the bar, up to carry height, down
    again. The policy has no manipulation skill.
  * The GRIP is a spring between each hand's grasp point and the beam (see g1sim.py). The
    fingers close around the bar, but they are for show: they do not hold it.
  * Where to stand, when to lift and how fast to walk is this state machine, written by hand.

The beam is held IN THE HANDS: palms up, the bar seated in each palm in front of the wrist,
carried at belly height. The load is balanced: each hand's share of the weight is measured
and load is shifted between each robot's own two hands until each robot carries half.

Lift before moving: the robots do not take a step with the bar until it has been clear of
the rack, level and evenly loaded for a moment. If that does not happen, the carry is off.

Phases: approach -> ready -> reach -> seat -> grip -> lift -> carry -> lower -> let_go ->
retreat -> done. If a carrier starts to tip, both let go and the task ends.

Which phase comes next is not decided in this file. Every tick the task measures a few
yes/no facts (is the bar clear of the rack, has time run out, ...) with the thresholds
below and asks the table that `bend carry/steps.bend` prints (loaded by sim/steps.py):
`watch` before anything moves, then the phase's own question after the arms and legs have
been commanded for the tick. It does what the answer says: stay, go on, engage or release
the grips, or call the carry off. The rules that table obeys are in LAWS.bend and proven
in PROOF.bend. What is measured, and how, is this file's and is not proven.
"""

from __future__ import annotations

import math

import numpy as np

from .g1sim import (
    ARM_JOINTS,
    BEAM_HX,
    BEAM_HZ,
    DROP_X,
    ELBOWS,
    FINGERS_DISTAL,
    FINGERS_PROXIMAL,
    PICK_X,
    POST_H,
    RACK_TOP,
    SHOULDER_PITCH,
    THUMB_1,
    THUMB_2,
    WRIST_ROLL,
)
from .steps import Steps, Verdict

STEPS = Steps()  # the decision table, computed once by Bend when this module is first imported

# What to say when the table calls a carry off, by its reason. (A robot that went down or
# tipped is named in the sentence, so those two are written where they happen.)
CALLED_OFF = {
    "no_line_up": "The robots could not line up at the beam. The carry is off.",
    "not_square": "The robots could not stand squarely at the beam. The carry is off.",
    "no_seat": "The robots could not get their hands onto the bar. The carry is off.",
    "not_clear": "The bar was not lifted properly: it did not come clear of the rack. The carry is off.",
    "not_level": "The bar was not lifted properly: it would not sit level. The carry is off.",
    "not_even": "The bar was not lifted properly: the load would not balance between the two robots. The carry is off.",
    "too_slow": "The carry took too long and was called off; the beam was dropped.",
    "no_set_down": "The robots could not set the bar down on the far rack. They let it go where they stood.",
    "off_rack": "The beam did not stay on the far rack.",
}
NO_ANSWER = "The carry's step table had no answer, so the carry was called off and the bar let go."


def steps_problem() -> str:
    """Why a carry cannot be started ("" if it can): without its table every step would be refused."""
    return STEPS.problem


STAGE_BACK = 1.0  # line up this far behind the beam first
X_REACH = 0.27  # the hands hold the bar this far ahead of the pelvis. (0.23 is out of reach: the hands could not seat.)
EASE_FROM, EASE_TO = math.radians(4.0), math.radians(9.0)  # forward lean at which the pair slows, and stops, to let a robot recover
SPACING = 0.5  # each robot stands this far to one side of the beam's centre
UNDER = 0.075  # grasp points this far below the bar's centre while stepping in under it
LIFT_CLEAR = 0.05  # carry the bar this far above where it rested
PALM_ROLL = 1.4  # rad of wrist roll that turns the palms up (left -, right +)
CARRY_SPEED = 0.3
SQUARE = math.radians(2.5)  # both robots must face the bar this squarely before they take hold of it
STEP_BACK = 0.45
TIP_COS = math.cos(math.radians(22))  # a carrier leaning further than this lets go

BALANCED = 0.08  # each robot must carry 50% +/- this much of the weight before they move
LEVEL = math.radians(1.5)
HOLD_S = 0.6  # ... and the bar must stay lifted, level and balanced this long

SERVO_GAIN, SERVO_RATE = 2.0, 0.5  # 1/s, rad/s. Gentle: the arm joints are soft and lag their targets
# The same gains are used while walking. Tried and rejected: holding the arms nearly rigid to
# the body while walking (gain 0.3). All eight test seeds fell. Two robots step out of phase,
# and it is the arms actively holding the bar's height that keeps each one's bobbing from
# reaching the other through the stiff vertical grip.
WALK_SERVO_GAIN, WALK_SERVO_RATE = SERVO_GAIN, SERVO_RATE
BALANCE_GAIN, TRIM_MAX = 0.15, 0.015  # m/s per unit of share error; m


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def smooth(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def cargo_state(sim) -> str:
    """Where the beam is, in words the voice agent can repeat."""
    p, _ = sim.beam_pose()
    if sim.grips:
        return "being carried"
    if p[2] < RACK_TOP:
        return "on the ground"
    if abs(p[0] - PICK_X) < 0.2:
        return "on the pickup rack"
    if abs(p[0] - DROP_X) < 0.2:
        return "on the far rack"
    return "off its rack"


class CarryTask:
    def __init__(self, world, robots=(0, 1)):
        self.w = world
        self.robots = list(robots)
        sim = world.sim
        a, b = self.robots
        lo, hi = (a, b) if sim.pose(a)[1] <= sim.pose(b)[1] else (b, a)
        # Stand symmetrically about the beam's centre of mass: that is what makes the two
        # robots' shares of its weight equal.
        beam_y = float(sim.beam_pose()[0][1])
        self.slot = {lo: beam_y - SPACING, hi: beam_y + SPACING}
        # each robot's hand nearer the bar's centre: the left (+y) hand of the robot on the
        # low-y side, the right hand of the other. Index 0 is left, 1 is right.
        self.inner = {lo: 0, hi: 1}
        self.shift = {r: 0.0 for r in self.robots}  # m of load-shifting height difference per robot
        self.share_lp = {r: 0.5 for r in self.robots}
        self.rest_z = RACK_TOP + BEAM_HZ
        self.phase = "approach"
        self.t = 0.0
        self.hold_x = 0.0
        self.x_ref = 0.0
        self.x_end = 0.0
        self.zd = self.rest_z  # where the hands are asked to hold the bar's centre
        self.good = 0.0  # how long the lift has been clear, level and balanced
        self.lift_report: dict | None = None  # what was measured when the robots moved off
        self.done = False
        self.result = ""
        self.ix = {r: 0.0 for r in self.robots}  # integrals of each robot's position error
        self.iy = {r: 0.0 for r in self.robots}
        self.iw = {r: 0.0 for r in self.robots}  # ... and of its heading error
        self.arrived = {r: False for r in self.robots}
        # arm state per robot, [left, right]
        self.sp = {r: np.zeros(2) for r in self.robots}  # shoulder-pitch offsets, rad
        self.el = {r: np.zeros(2) for r in self.robots}  # elbow offsets, rad
        self.trim = {r: np.zeros(2) for r in self.robots}  # height trims that balance the load, m
        self.palm = 0.0  # 0 hands as the policy holds them, 1 palms up and thumbs back
        self.curl = 0.0  # 0 fingers open, 1 closed around the bar
        self._say("Alpha and Bravo are lining up at the cargo beam.")

    # -- helpers -------------------------------------------------------------

    def _say(self, text: str):
        self.w._event("world", text)

    def _next(self, phase: str, text: str = ""):
        self.phase, self.t = phase, 0.0
        if text:
            self._say(text)

    def _drive(self, r: int, tx: float, ty: float, v_ff: float = 0.0, vmax: float = 0.3, side: float = 0.2, turn: float = 0.6, band: float = 0.08):
        """Holonomic position hold facing +x: the policy takes forward, lateral and yaw commands.

        Both axes have an integral term. With its arms held out or loaded the policy creeps
        forward at about 0.12 m/s on a zero command (measured), so a proportional hold alone
        settles 10 cm past where it should stand.
        """
        x, y, yaw = self.w.sim.pose(r)
        ex, ey = tx - x, ty - y
        c, s = math.cos(yaw), math.sin(yaw)
        bx, by = c * ex + s * ey, -s * ex + c * ey
        # The integrals act only close to the target. Left running while the robot is still
        # walking there, they wind up and throw it 20 cm past (that tipped a robot over).
        # Nor inside a small tolerance: a robot standing with its hands locked to the bar
        # cannot shuffle the last centimetre, and an integral that keeps growing over that
        # centimetre is released as a hard sideways command the moment it starts to walk.
        def integrate(i, e, band, dead, limit):
            if abs(e) > band:
                return i * 0.97
            return float(np.clip(i + e * 0.02, -limit, limit)) if abs(e) > dead else i * 0.995

        self.ix[r] = integrate(self.ix[r], bx, band, 0.015, 0.3)
        self.iy[r] = integrate(self.iy[r], by, 0.06, 0.012, 0.08)
        # Heading too: with its arms scripted the policy turns at about +0.14 rad/s on a zero
        # command (measured), which a proportional hold leaves as a 5 degree twist.
        yerr = wrap(-yaw)
        self.iw[r] = integrate(self.iw[r], yerr, 0.35, 0.02, 0.2)
        self.w.cmd[r] = (
            float(np.clip(v_ff + 1.5 * bx + 1.2 * self.ix[r], -0.3, vmax)),
            float(np.clip(1.5 * by + 1.0 * self.iy[r], -side, side)),
            float(np.clip(1.5 * yerr + 1.5 * self.iw[r], -turn, turn)),
        )
        return abs(ex), abs(ey), abs(yerr)

    def _lane(self, r: int) -> float:
        """Where robot r's pelvis must be so that its HANDS are centred on its slot.

        The split of the bar's weight depends on where the hands hold it. The hands are not
        exactly under the pelvis (the waist rolls, the robot yaws a little), so standing the
        pelvis on the slot leaves the grip a few centimetres off-centre and the load uneven.
        """
        sim = self.w.sim
        hands_y = float(np.mean(sim.grasp_points(r)[:, 1]))
        return self.slot[r] + (sim.pose(r)[1] - hands_y)

    def _pose(self, r: int) -> np.ndarray:
        """Arm and hand joint targets for robot r from its arm state."""
        p = self.w.sim.default_q[ARM_JOINTS].copy()

        def add(joint: int, value: float):
            p[ARM_JOINTS.index(joint)] += value

        for side, sign in ((0, -1.0), (1, 1.0)):  # the right hand's joints are mirrored
            add(SHOULDER_PITCH[side], float(self.sp[r][side]))
            add(ELBOWS[side], float(self.el[r][side]))
            add(WRIST_ROLL[side], sign * PALM_ROLL * self.palm)
            for j in FINGERS_PROXIMAL[side]:
                add(j, sign * 1.1 * self.curl)
            for j in FINGERS_DISTAL[side]:
                add(j, sign * 0.9 * self.curl)
            add(THUMB_1[side], sign * (0.7 * self.palm - 0.35 * self.curl))  # back out of the bar's way, then closed
            add(THUMB_2[side], -sign * 0.5 * self.curl)
        return p

    def _servo(self, r: int, x_t: float, z_t, dt: float, bq: np.ndarray, gain: float = SERVO_GAIN, rate: float = SERVO_RATE) -> float:
        """Move each of robot r's hands toward (x_t, z_t) with shoulder pitch and elbow.

        Both joints turn about the robot's lateral axis, so a hand at offset (x, z) from a
        joint moves by (z, -x) per radian. The 2x2 Jacobian is built from where the joints
        and the hand actually are this tick, which is why arm sag under load does not matter.
        `z_t` is one height or one per hand. Returns the larger hand error, m.
        """
        sim = self.w.sim
        yaw = sim.pose(r)[2]
        fwd = np.array([math.cos(yaw), math.sin(yaw)])
        hands = sim.grasp_points(r, bq)
        shoulders, elbows = sim.arm_centres(r, bq)
        worst = 0.0
        for side in (0, 1):
            g = hands[side]
            zt = float(z_t[side]) if np.ndim(z_t) else float(z_t)
            e = np.array([(x_t - g[0]) * fwd[0], zt - g[2]])  # fore-aft (robots face +x in the carry) and up
            worst = max(worst, float(np.hypot(*e)))
            rs, re = g - shoulders[side], g - elbows[side]
            J = np.array([[rs[2], re[2]], [-(rs[:2] @ fwd), -(re[:2] @ fwd)]])
            if abs(np.linalg.det(J)) < 1e-4:
                continue
            step = np.clip(gain * np.linalg.solve(J, e) * dt, -rate * dt, rate * dt)
            self.sp[r][side] = float(np.clip(self.sp[r][side] + step[0], -0.9, 0.35))
            self.el[r][side] = float(np.clip(self.el[r][side] + step[1], -0.9, 0.8))
        sim.arm_pose[r] = self._pose(r)
        return worst

    def _hands(self, dt: float, x_of, z_of, walking: bool = False) -> float:
        bq = self.w.sim.state_0.body_q.numpy()
        gain, rate = (WALK_SERVO_GAIN, WALK_SERVO_RATE) if walking else (SERVO_GAIN, SERVO_RATE)
        return max(self._servo(r, x_of(r), z_of(r), dt, bq, gain, rate) for r in self.robots)

    def _balance(self, dt: float):
        """Shift load between each robot's own two hands until the robots carry equal shares.

        For a rigid bar the split between the two robots is set by WHERE along the bar each
        one supports it, not by how high it holds it: raising one robot's hands only tilts
        the bar. What a robot can change is which of its two hands takes more. Loading its
        outer hand moves its support point away from the bar's centre of mass, which lowers
        its share; loading its inner hand raises it. So a robot carrying too much lowers its
        inner hand and raises its outer one by the same amount (the bar stays level), and
        the other robot does the opposite.
        """
        share = self.shares()
        if not any(share.values()):
            return
        for r in self.robots:
            # smoothed over about half a second: each footstep swings the split by 10 %
            self.share_lp[r] += (share[r] - self.share_lp[r]) * min(1.0, dt / 0.5)
            err = self.share_lp[r] - 0.5
            if abs(err) > 0.01:
                self.shift[r] = float(np.clip(self.shift[r] + BALANCE_GAIN * err * dt, -TRIM_MAX, TRIM_MAX))
            inner = self.inner[r]
            self.trim[r][inner] = -self.shift[r]
            self.trim[r][1 - inner] = self.shift[r]

    def shares(self) -> dict[int, float]:
        """Fraction of the lifted weight each robot is carrying."""
        loads = self.w.sim.loads()
        total = sum(sum(loads[r]) for r in self.robots)
        return {r: (sum(loads[r]) / total if total > 1.0 else 0.0) for r in self.robots}

    def _finish(self, text: str, ok: bool):
        sim = self.w.sim
        sim.release()
        for r in self.robots:
            sim.arm_blend[r] = 0.0
            sim.arm_pose[r] = None
            if self.w.mode[r] == "carrying":
                self.w.mode[r] = "idle"
                self.w.cmd[r] = 0
                self.w.heading[r] = sim.pose(r)[2] if not ok else 0.0
        self.done, self.result = True, text
        self._say(text)

    def _ask(self, question: str, **facts) -> Verdict:
        """The step table's answer to "watch" or to a phase's own question.

        A comparison on a numpy number gives numpy's own bool, so those are made plain
        bools here. Anything that is not a yes or a no is passed on as it is, and the
        table then refuses to answer (which calls the carry off).
        """
        return STEPS.decide(question, **{k: bool(v) if isinstance(v, (bool, np.bool_)) else v for k, v in facts.items()})

    def _take(self, v: Verdict) -> bool:
        """Do what a verdict of the step table says about the grips and about ending the carry.

        True when it moves the pair on to another phase; the caller then does what that
        change needs and calls `_next(v.to)`. When it ends the carry (finished, called off,
        or no answer from the table, which is treated as called off) `self.done` is set.
        """
        sim = self.w.sim
        if v.kind == "finish":
            self._finish("The beam is on the far rack. Alpha and Bravo have stepped back.", ok=True)
            return False
        if v.kind != "go":
            self._finish(CALLED_OFF.get(v.why, NO_ANSWER), ok=False)
            return False
        if v.grips == "engage":
            for r in self.robots:
                sim.grip(r)
        elif v.grips == "release" and sim.grips:
            sim.release()
        return v.to != self.phase

    # -- the state machine ---------------------------------------------------

    def tick(self, dt: float):  # noqa: PLR0911, PLR0912, PLR0915
        if self.done:
            return
        w, sim = self.w, self.w.sim
        self.t += dt
        names = [w.names[r].title() for r in self.robots]
        # Asked first, before anything is commanded: is a robot down, or is one tipping while
        # the grips hold the bar? The table lets go the moment a carrier starts to tip, as a
        # person would. Holding on until it is on the ground drags the other robot down
        # through the beam (seen in testing).
        fallen = [w.names[r].title() for r in self.robots if sim.down[r]]
        tipping = [w.names[r].title() for r in self.robots if sim.tilt_cos(r) < TIP_COS]
        held = bool(sim.grips)
        alarm = self._ask("watch", fallen=bool(fallen), held=held, tipping=bool(tipping))
        if alarm.kind != "clear":
            if alarm.why == "fell":
                return self._finish(f"{' and '.join(fallen)} went down. The carry is off" + (" and the beam was dropped." if held else "."), ok=False)
            if alarm.why == "tipped":
                return self._finish(f"{' and '.join(tipping)} lost balance, so both let go. The beam was dropped and the carry is off.", ok=False)
            return self._finish(NO_ANSWER, ok=False)

        beam = sim.beam_pose()[0]
        bar_x, bar_z = float(beam[0]), float(beam[2])

        def own_reach(r):  # each robot's own comfortable reach
            return sim.pose(r)[0] + X_REACH

        def held_z(r):  # the height the bar is asked to ride at, per hand, with its balance trim
            return self.zd + self.trim[r]

        if self.phase == "approach":
            ready = True
            for r in self.robots:
                x, y, yaw = sim.pose(r)
                tx, ty = PICK_X - STAGE_BACK, self.slot[r]
                dist = math.hypot(tx - x, ty - y)
                # Walk there nose-first; once there, hold the spot facing the beam. A robot
                # that has arrived does not turn round again for a few centimetres of drift.
                self.arrived[r] = dist < 0.35 or (self.arrived[r] and dist < 0.8)
                if not self.arrived[r]:
                    err = wrap(math.atan2(ty - y, tx - x) - yaw)
                    v = 0.45 * max(0.0, math.cos(err)) * min(1.0, dist / 0.8) + 0.05
                    w.cmd[r] = (v, 0.0, float(np.clip(1.5 * err, -0.8, 0.8)))
                    ready = False
                else:
                    ex, ey, yerr = self._drive(r, tx, ty)
                    ready = ready and ex < 0.12 and ey < 0.08 and yerr < 0.12
            if self._take(self._ask("approach", lined_up=ready, late=self.t > 45)):
                self._next("ready")

        elif self.phase == "ready":
            # Standing back from the beam: turn the palms up and bring the hands down to just
            # below bar height, so they can pass under it.
            u = smooth(self.t / 1.2)
            self.palm = u
            for r in self.robots:
                sim.arm_blend[r] = u
                self._drive(r, PICK_X - STAGE_BACK, self.slot[r])
            err = self._hands(dt, own_reach, lambda r: bar_z - UNDER)
            if self._take(self._ask("ready", turned=self.t > 1.4, hands_low=err < 0.02, late=self.t > 4)):
                self._next("reach")

        elif self.phase == "reach":
            ready = True
            for r in self.robots:
                ex, ey, yerr = self._drive(r, PICK_X - X_REACH, self._lane(r), vmax=0.2)
                ready = ready and ex < 0.04 and ey < 0.02 and yerr < 0.05
            # The arms hold the pose they reached in "ready" while the robot steps in. Servoing
            # them against the gait's bobbing only shakes the robot.
            off = max(abs(self._lane(r) - sim.pose(r)[1]) for r in self.robots)
            if self._take(self._ask("reach", in_place=ready, late=self.t > 14, off_line=off > 0.05)):
                self.hold_x = float(np.mean([sim.pose(r)[0] for r in self.robots]))
                self._next("seat")

        elif self.phase == "seat":
            # Bring each palm up and onto the bar: grasp point to the bar's centre line. Keep
            # shuffling sideways until the hands are centred on their slots.
            side = 0.0
            for r in self.robots:
                side = max(side, self._drive(r, self.hold_x, self._lane(r))[1])
            err = self._hands(dt, lambda r: bar_x, lambda r: bar_z)
            square = all(abs(wrap(sim.pose(r)[2])) < SQUARE for r in self.robots)
            seated = err < 0.012 and side < 0.012 and square and self.t > 0.5
            if self._take(self._ask("seat", seated=seated, late=self.t > 7, hands_off=err > 0.035)):
                self._next("grip", "The bar is in their hands.")

        elif self.phase == "grip":
            for r in self.robots:
                self._drive(r, self.hold_x, self._lane(r))
            self.curl = smooth(self.t / 0.5)
            self._hands(dt, lambda r: bar_x, lambda r: bar_z)
            if self._take(self._ask("grip", closed=self.t > 0.7)):  # the verdict that goes on to lift engages the grips
                self.zd = bar_z
                self._next("lift")

        elif self.phase == "lift":
            # Straight up, standing still. Nobody takes a step until the bar has been clear
            # of the rack, level and evenly loaded for HOLD_S.
            for r in self.robots:
                self._drive(r, self.hold_x, self.slot[r])
            self.zd = min(self.rest_z + LIFT_CLEAR, self.zd + 0.04 * dt)
            self._balance(dt)
            self._hands(dt, lambda r: self.hold_x + X_REACH, held_z)
            share = self.shares()
            clear = bar_z - self.rest_z
            is_clear = clear > LIFT_CLEAR - 0.012
            is_level = abs(sim.beam_tilt()) < LEVEL
            is_even = all(abs(s - 0.5) < BALANCED for s in share.values())
            ok = is_clear and is_level and is_even
            self.good = self.good + dt if ok else 0.0
            # `steady` is this file's clock: how long the three have held without a break. The
            # table still wants all three true on the tick it lets the pair move off.
            if self._take(self._ask("lift", clear=is_clear, level=is_level, even=is_even, steady=self.good >= HOLD_S, late=self.t > 10)):
                loads = sim.loads()
                self.lift_report = {
                    "clear": clear,
                    "tilt_deg": math.degrees(sim.beam_tilt()),
                    "bar_x": bar_x,
                    "loads": {w.names[r]: float(sum(loads[r])) for r in self.robots},
                    "robot_x": {w.names[r]: sim.pose(r)[0] for r in self.robots},
                }
                self.x_ref = self.hold_x
                self.x_end = self.hold_x + (DROP_X - bar_x)
                for r in self.robots:  # start the walk with clean position and heading holds
                    self.ix[r] = self.iy[r] = self.iw[r] = 0.0
                parts = ", ".join(f"{n} {sum(loads[r]):.0f} N" for n, r in zip(names, self.robots))
                self.good = 0.0
                self._next("carry", f"Lifted {clear * 100:.0f} cm clear of the rack and level. Load: {parts}. Moving off.")

        elif self.phase == "carry":
            # The pair's pace follows its balance. A robot that starts to tip forward under the
            # load needs the walking command to ease off, not to rise as it falls behind.
            lean = max(sim.pitch(r) for r in self.robots)
            ease = float(np.clip((EASE_TO - lean) / (EASE_TO - EASE_FROM), 0.0, 1.0))
            v = ease * min(CARRY_SPEED * smooth(self.t / 2.5), 0.8 * (self.x_end - self.x_ref) + 0.04)
            self.x_ref = min(self.x_end, self.x_ref + max(v, 0.0) * dt)
            arrived = self.x_ref >= self.x_end - 1e-4
            for r in self.robots:
                self._drive(r, self.x_ref, self.slot[r], v_ff=0.0 if arrived else v, vmax=0.45)
            self._balance(dt)
            # Each robot holds the bar at a fixed reach from its OWN body, as a person does.
            # Holding it at the planned position of the pair instead pushed the bar out ahead
            # whenever the robots were slower off the mark than the plan, and that pulled them
            # over (seen in testing). A robot a few centimetres ahead of the other just loads
            # the soft fore-aft spring of the grip.
            self._hands(dt, own_reach, held_z, walking=True)
            beam_err = DROP_X - bar_x
            if arrived:
                # trim the last centimetres on the beam itself, not on where the robots think they are
                self.x_end += float(np.clip(0.5 * beam_err, -0.02, 0.02)) * dt * 5
                self.x_ref = self.x_end
            at_rack = arrived and abs(beam_err) < 0.03 and self.t > 2
            if self._take(self._ask("carry", at_rack=at_rack, late=self.t > 60)):
                self.hold_x = self.x_ref
                self._next("lower", "At the far rack. Setting the beam down.")

        elif self.phase == "lower":
            for r in self.robots:
                # A wide integral band here: they are standing, and a robot that creeps forward
                # under the load needs more than a proportional nudge to come back. (Tried and
                # rejected: steering the robots to keep the bar over the rack. It chased the
                # bar's own swing and the pair oscillated 14 cm fore and aft.)
                self._drive(r, self.hold_x, self.slot[r], band=0.2)
            if self.t > 0.5:
                self.zd = max(self.rest_z - 0.015, self.zd - 0.03 * dt)
            self._hands(dt, lambda r: self.hold_x + X_REACH, held_z)
            # Let go only once the rack has the bar: it is down at its resting height and the
            # hands carry (almost) none of its weight.
            down = bar_z < self.rest_z + 0.012
            unloaded = sum(map(sum, sim.loads())) < 8.0
            resting = down and unloaded
            self.good = self.good + dt if resting else 0.0
            if self._take(self._ask("lower", down=down, unloaded=unloaded, settled=self.good > 0.3, late=self.t > 12)):
                self._next("let_go")

        elif self.phase == "let_go":
            for r in self.robots:
                self._drive(r, self.hold_x, self.slot[r])
            self.curl = 1.0 - smooth(self.t / 0.4)
            # The verdict releases the grips once the fingers have opened (0.45 s), here, before
            # the hands are lowered away; it moves on to retreat once they are clear (1.5 s).
            away = self._take(self._ask("let_go", opened=self.t > 0.45, away=self.t > 1.5))
            if self.done:
                return
            z = bar_z - UNDER * smooth((self.t - 0.45) / 0.9)
            self._hands(dt, lambda r: self.hold_x + X_REACH, lambda r: z)
            if away:
                self._next("retreat")

        elif self.phase == "retreat":
            back = True
            for r in self.robots:
                self._drive(r, self.hold_x - STEP_BACK, self.slot[r])
                back = back and sim.pose(r)[0] < self.hold_x - STEP_BACK + 0.08
            u = 1.0 - smooth((self.t - 1.5) / 0.8)
            self.palm = u
            for r in self.robots:
                sim.arm_blend[r] = u
                sim.arm_pose[r] = self._pose(r)
            p, _ = sim.beam_pose()
            on_rack = bool(p[2] > RACK_TOP and abs(float(p[0]) - DROP_X) < POST_H + BEAM_HX)
            # finished if the bar is on the far rack, called off ("off_rack") if it is not
            self._take(self._ask("retreat", back=back and self.t > 2.3, late=self.t > 7, on_rack=on_rack))
