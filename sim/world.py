"""Two G1 humanoids on a snowfield with an ice sheet, driven by spoken intents.

Physics is the Newton-shipped G1 walking policy under MuJoCo's C engine (scene in
sim/g1sim.py, built on the modules vendored in sim/vendor). This file adds the
behaviours a voice agent asks for:

  walk      policy walks forward, holding a heading (onto the ice if asked); or "backward",
            in reverse and facing the same way; or "back", turned around on the spot first
  stop      policy stands still
  fall      a hard shove at the pelvis while the policy is running; it falls for real
  get_up    KEYFRAMED recovery: the pose is interpolated from where it lies to standing,
            then handed back to the policy. The policy has no get-up skill; this is
            animation, not learned control. Say so if anyone asks.
  come_to   policy walks to a spot beside another robot (closed-loop go-to)
  together  two robots walk side by side, the follower holding formation
  carry     both robots pick the cargo beam off its rack, carry it and set it on the far
            rack (sim/carry.py). Legs are the policy; the arm motion and the grip are scripted.

Modes are not decided in this file. Whether a spoken command is allowed, and with what
words it is refused, comes from the gate's table (gate/gate.bend, loaded by sim/gate.py).
Every mode CHANGE, for either robot or both, comes from the mode machine's table
(gate/fleet.bend, loaded by sim/fleet.py): this file says what happened ("alpha walk",
"bravo landed", "carry_over") and takes the state it is given. The rules both tables
obey are in LAWS.bend and proven in PROOF.bend. What is NOT proven is everything here
that decides something has happened: the thresholds and timers (on the ground, 3 s,
within 30 cm, 40 s), the order things are reported in, and all the motion. That includes
where a walk backward or back may go and where it ends (`_in_the_way`, `_back_step`):
going back is the gate's "walk" and the table's "walking" like any other walk, and its
limits are measurements of the policy (tests/measure_walk_back.py), not proofs.
"""

from __future__ import annotations

import inspect
import math
import os
import threading
import time
import traceback

import numpy as np

from .carry import CarryTask, cargo_state, steps_problem
from .fleet import Fleet, mode_of, parked
from .g1sim import DROP_X, PICK_X, G1Sim, quat_rotate  # noqa: F401  (also puts sim/vendor on the path)
from .gate import Gate

from fleet_sim import IcePatch  # noqa: E402  (vendored)

NAMES = ["alpha", "bravo"]
ICE = IcePatch(x=6.0, y=0.0, hx=6.0, hy=3.0)  # x 0..12, y -3..3
ICE_MU = 0.2  # cold dry ice. The policy walks here; at 0.1 it falls on every seed (NEWTON_TRACK.md)
SNOW_MU = 0.4
STARTS = [(-1.0, 0.0, 0.0), (-2.5, 4.5, 0.0)]  # alpha at the ice edge, bravo off to the side on snow
if os.environ.get("VOICE_G1_STARTS"):  # development aid: "x,y,yaw;x,y,yaw", e.g. to start beside the rack
    STARTS = [tuple(float(v) for v in part.split(",")) for part in os.environ["VOICE_G1_STARTS"].split(";")]

WALK_SPEED = 0.5
WALK_SPEEDS = (0.15, 0.8)  # what a walk may be asked to go at, m/s; anything outside is brought to the nearer end
# What one robot can be told. The gate also has "carry" and "come", and neither is one of
# these: a carry is asked of both robots at once (World.carry), and a robot comes only
# because the other one called it.
ORDERS = ("walk", "stop", "fall", "get_up", "call")
GETUP_S = 2.4
PUSH_N = 420.0
PUSH_S = 0.25
WALK_END_X = PICK_X - 1.2  # free walking stops short of the cargo rack

# ---- walking that is not forward
# "backward": in reverse, facing the same way. "back": turn around on the spot, then walk
# the other way, facing where it goes. The policy was trained by others to follow a
# velocity command. What it does with a negative one, and with a turn on the spot, was
# measured here: tests/measure_walk_back.py, run by cloud/walk_back.sh on Linux x86 cloud
# machines, in three parts of 24 seeds each (2600 to 2671) and then all three again on 8
# more (2672 to 2679), every case on snow (friction 0.4) and on the ice (0.2). Every
# number below is from that. None of it is proven, and none of it was run on macOS.
# "N of M" counts runs that ended with the robot on the ground. On snow no run fell, in
# any case, so what follows is about the ice.
DIRECTIONS = ("forward", "backward", "back")
# Either kind of walk begins by standing for this long. Told to reverse at 0.3 m/s straight
# out of a forward walk at 0.8 m/s, 1 run of 18 fell (of those still on their feet when the
# command came: a forward walk at 0.8 on ice falls by itself, see BACK_SPEEDS), and told to
# turn on the spot straight out of one, 2 of 38, sliding up to 0.87 m. After standing
# first: 0 of 37 in reverse (0.5 s or 1 s), 0 of 19 turning (1 s). Out of a forward walk at
# 0.5 nothing fell: 0 of 32 in reverse without standing first (with it was not measured),
# 0 of 32 turning with it and 0 of 32 without.
BACK_SETTLE_S = 1.0
# In reverse.
#  - Slower than 0.2 m/s the policy hardly moves on ice: told 0.1 it covered a median of
#    0.24 m in 12 s.
#  - At 0.2 and 0.3 no run fell from standing (12 s, and 22 s), straight out of a forward
#    walk at 0.5, or across the edge of the ice either way; nor at 0.3 while turning
#    0.6 rad. 0 of 32 each.
#  - Faster is not reliable. Out of a forward walk at 0.5: reverse at 0.5 fell in 6 of 32,
#    and at 0.4 in none of 32, but one leaned 25 degrees. Out of one at 0.8, reverse at 0.4
#    fell in 5 of 14 (the first set of seeds). From standing, reverse at 0.8 fell in 15 of 32.
# So a speed outside the range is brought to the nearer end, as a forward one is. What the
# robot really does is slower than asked: 0.24 (ice) to 0.26 m/s at 0.3, and at 0.2, 0.14
# on ice and 0.19 on snow.
BACKWARD_SPEEDS = (0.2, 0.3)
BACKWARD_SPEED = 0.3
# A walk in reverse ends by itself after this far. Nothing looks where it is going, and
# with its heading held (to within 8 degrees) it still slides to its right: 0.3 to 0.5 m
# in about 3 m at 0.3 m/s; at 0.2, 0.5 to 0.6 m in 3.1 m on ice and 1.1 to 1.2 m in 4.1 m
# on snow. (With the heading not held it turns to its right, 39 to 119 degrees in 12 s.)
# 3 m takes 12 to 13 s at 0.3, and at 0.2 about 16 s on snow and 21 s on ice.
BACKWARD_MAX_M = 3.0
# Back. After standing it turns on the spot (TURN_RATE in one direction, then the heading
# controller) and walks once it is within TURN_DONE of the new heading. On the spot,
# because from standing that never fell (0 of 32; in the first 24, 3.0 to 4.3 s to turn,
# wandering at most 0.33 m), while turning in an arc at 0.5 m/s, which is what a forward
# walk does when its heading is reversed, fell in 2 of 32.
TURN_RATE = 0.8  # rad/s
TURN_DONE = 0.3  # rad
# Turned around, it walks at 0.5 m/s at most, a forward walk's usual speed: after the turn a
# walk at 0.5 fell in 0 of 32, and one at 0.8 in 17 of 32. A plain forward walk told 0.8
# from standing on ice fell in 13 of 32, within 2.2 s (at 0.5 and 0.65, 0 of 32): that is
# the forward walk as it always was, and it is not changed here.
BACK_SPEEDS = (WALK_SPEEDS[0], 0.5)
BACK_SPEED = 0.5
# Where a walk that is not forward may not go. The racks: from where a forward walk stops
# (WALK_END_X) to as far past the far rack. In that stretch a robot only ever moves away
# from the racks, and between the two racks not at all.
RACK_END_X = DROP_X + 1.2
AWAY = 1.2  # rad: "away from the rack" is within this of straight away, as "towards it" is for a forward walk
# The other robot is in the way when it is this near and within 60 degrees of the direction
# of travel. (A robot walking beside this one, a metre to the side, is not.)
WAY_M, WAY_COS = 1.5, 0.5
# The field, as a forward walk has it (see `tick`), and how far ahead "leads back in" looks.
FIELD_X, FIELD_Y = (-8.0, 16.0), 8.0
LOOK_M = 1.0
STEP_WORDS = {
    "approach": "walking to the beam", "ready": "getting their hands ready", "reach": "stepping in under the beam",
    "seat": "bringing their hands up to the beam", "grip": "taking hold of the beam", "lift": "lifting the beam",
    "carry": "carrying the beam to the far rack", "lower": "setting the beam down", "let_go": "letting go of the beam",
    "retreat": "stepping back",
}  # fmt: skip


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def slerp(q0: np.ndarray, q1: np.ndarray, t: float) -> np.ndarray:
    d = float(np.dot(q0, q1))
    if d < 0:
        q1, d = -q1, -d
    if d > 0.9995:
        q = q0 + t * (q1 - q0)
        return q / np.linalg.norm(q)
    th = math.acos(d)
    return (math.sin((1 - t) * th) * q0 + math.sin(t * th) * q1) / math.sin(th)


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Refusal(Exception):
    """A command that is not carried out, and why: the gate or the mode table said no, or an
    argument is not one it can be carried out with (a speed that is not a number, an unknown
    target, a callee that cannot come). Only ever raised before anything has been changed."""


def kind(value) -> str:
    """What a wrong argument is, for a refusal's words: text cut short, a number as "a
    number", anything else by what it is. Never the whole of it, which can be anything a
    client sent: very long, or not printable at all."""
    if isinstance(value, str):
        return repr(value[:40])
    if isinstance(value, float):
        return repr(value)
    return {bool: "true or false", int: "a number", list: "a list", dict: "an object", type(None): "nothing"}.get(type(value), f"a {type(value).__name__}")


def walk_speed(speed, limits: tuple = WALK_SPEEDS, usual: float = WALK_SPEED) -> float | None:
    """The speed a walk was asked to go at, in m/s, kept within `limits` (WALK_SPEEDS; in
    reverse BACKWARD_SPEEDS; turned around BACK_SPEEDS). Not said (None, or zero, as it
    always was): the usual speed. Anything else must be a finite number, or text that reads
    as one ("0.5"). If it is not, the answer is None and the walk is refused rather than
    started at a speed nobody asked for. Never raises, whatever it is given."""
    if speed is None:
        return usual
    if isinstance(speed, bool):
        return None
    try:
        sp = float(speed)
    except (TypeError, ValueError, OverflowError):  # a word, a list, an integer of 400 digits
        return None
    if not math.isfinite(sp):
        return None
    return max(limits[0], min(sp, limits[1])) if sp else usual


def walk_direction(direction) -> str | None:
    """Which way a walk was asked to go: one of DIRECTIONS. Not said (None or empty):
    forward. Said in text, it is read as a robot's name is: in any case, with spaces around
    it or not. Anything else (another word, a number, a list) is None, and the walk is
    refused rather than turned into a forward one. Never raises, whatever it is given."""
    if direction is None:
        return "forward"
    if not isinstance(direction, str):
        return None
    if direction == "":
        return "forward"
    way = direction.strip().lower()
    return way if way in DIRECTIONS else None


def off_field(x: float, y: float) -> bool:
    return abs(y) > FIELD_Y or x > FIELD_X[1] or x < FIELD_X[0]


class Modes(list):
    """The robots' modes, for reading: `world.mode[r]`.

    They are a copy of what the mode table last answered (`World._apply` refreshes it) and
    nobody else may write them. One writer cannot be changed: sim/carry.py sets a carrier's
    mode to "idle" when a carry ends. That write is dropped; `World.tick` reports
    "carry_over" to the table instead, and the table's answer is what the modes become.
    Any other write is a mistake and raises.
    """

    def __setitem__(self, i, value):
        if isinstance(i, int) and self[i] == "carrying" and value == "idle":
            return
        raise TypeError("a robot's mode is decided by the table of gate/fleet.bend; report what happened (World._felt) instead of writing it")


class World:
    """Owns the sim and one behaviour per robot. Thread-safe: `command` from any thread,
    `tick` from the sim thread."""

    def __init__(self, seed: int = 0):
        self.lock = threading.RLock()
        self.gate = Gate()  # may a robot take this command, and why not
        self.fleet = Fleet()  # what both robots' modes become, whatever happens
        self.seed = seed
        self.events: list[dict] = []  # spoken-worthy happenings for the UI and the agent
        self.seq = 0
        self.names = NAMES
        self._build()

    def _build(self):
        if getattr(self, "sim", None) is None:
            self.sim = G1Sim(STARTS, [ICE], snow_mu=SNOW_MU, ice_mu=ICE_MU, seed=self.seed)
        else:
            self.sim.restore()
        n = self.sim.n
        if n != len(self.fleet.start):
            raise ValueError(f"the mode table of gate/fleet.bend is for {len(self.fleet.start)} robots, the scene has {n}")
        # What the mode table says each robot is doing: its mode, and after a "+" what it
        # remembers in that mode ("walking+following", "coming+together",
        # "getting_up+then_walk"). A scene always begins in the table's start state.
        self.doing = list(self.fleet.start)
        self.mode = Modes(mode_of(d) for d in self.doing)
        self.cmd = np.zeros((n, 3), dtype=np.float32)
        self.heading = [s[2] for s in STARTS]
        self.timer = [0.0] * n
        self.speed = [WALK_SPEED] * n
        self.getup_from: list[np.ndarray | None] = [None] * n
        self.goto: list[dict | None] = [None] * n  # for a robot that is coming: who called it
        self.anchor: list[tuple | None] = [None] * n  # where an idle robot stopped
        self.correcting = [False] * n
        # A walking robot: which way (one of DIRECTIONS); while it turns around for "back",
        # the way it turns (+1 left, -1 right, 0 when not turning); and where the walk began.
        self.going = ["forward"] * n
        self.turning = [0.0] * n
        self.turned = [""] * n  # what to say when the turn is done
        self.origin: list[tuple] = [(s[0], s[1]) for s in STARTS]
        self.carry_task: CarryTask | None = None
        self._frame = None
        self.t = 0.0

    # ------------------------------------------------------------- queries

    def idx(self, name: str) -> int:
        if not isinstance(name, str):  # a number, a list, nothing: not a name, and never a reason to raise anything but KeyError
            raise KeyError(f"no robot called that: a robot's name is text, not {kind(name)}. Robots: {', '.join(NAMES)}")
        name = name.strip().lower()
        if name not in NAMES:
            raise KeyError(f"no robot called '{name[:40]}'. Robots: {', '.join(NAMES)}")
        return NAMES.index(name)

    def status(self) -> dict:
        with self.lock:
            out = {}
            for r, name in enumerate(NAMES):
                x, y, yaw = self.sim.pose(r)
                out[name] = {
                    "mode": self.mode[r],
                    "x": round(x, 2),
                    "y": round(y, 2),
                    "yaw_deg": round(math.degrees(yaw)),
                    "on_ice": self.sim.on_ice(r),
                    "upright": not bool(self.sim.down[r]),
                    # which way a walking robot goes (one of DIRECTIONS), "" for one that is not walking;
                    # and whether it is still turning around on the spot before it walks back
                    "direction": self.going[r] if self.mode[r] == "walking" else "",
                    "turning": self.mode[r] == "walking" and self.going[r] == "back" and bool(self.turning[r]),
                }
            return out

    def cargo(self) -> dict:
        with self.lock:
            p, _ = self.sim.beam_pose()
            loads = self.sim.loads()
            return {
                "state": cargo_state(self.sim), "x": round(float(p[0]), 2), "y": round(float(p[1]), 2), "z": round(float(p[2]), 2),
                # upward force each robot's hands put on the beam right now, N
                "load": {NAMES[r]: round(sum(loads[r]), 1) for r in range(self.sim.n)},
                "tilt_deg": round(math.degrees(self.sim.beam_tilt()), 1),
                # which step of the carry the robots are on, in words, or "" if none is running
                "step": STEP_WORDS.get(self.carry_task.phase, "") if self.carry_task is not None else "",
            }  # fmt: skip

    def describe(self) -> str:
        s = self.status()
        parts = []
        for name, v in s.items():
            where = "on the ice" if v["on_ice"] else "on snow"
            doing = v["mode"].replace("_", " ") + (f" {v['direction']}" if v["direction"] in ("backward", "back") else "")
            parts.append(f"{name.title()} is {doing} {where} at x={v['x']}, y={v['y']}")
        parts.append(f"The cargo beam is {self.cargo()['state']}")
        return ". ".join(parts) + "."

    def _event(self, robot: str, text: str):
        self.seq += 1
        self.events.append({"seq": self.seq, "t": round(self.t, 2), "robot": robot, "text": text})
        self.events = self.events[-50:]

    # ------------------------------------------------------------- modes
    #
    # The only two places a mode changes: `_apply` takes a state the table answered, and
    # `_felt` is how physics is reported. Nothing else in this file writes `doing` or `mode`.

    def _apply(self, event: str, state: tuple):
        """`event` has happened and the mode table answered `state`: that is now what the
        robots are doing. (`event` is not used here. It is what a watcher sees applied:
        tests/test_fleet.py records it to replay the run through Bend.)"""
        self.doing[:] = state
        list.__setitem__(self.mode, slice(None), [mode_of(d) for d in state])

    def _felt(self, event: str, *robots: int):
        """Report physics to the mode table ("alpha landed", "carry_over") and take its
        answer. `robots` are the robots the report is about. Fails closed: with no answer
        (no table), each of them is put into the safe mode, down, where it is sent no
        walking command and every later command is refused."""
        state = self.fleet.step(tuple(self.doing), event)
        if state is None:
            print(f"WARNING: the mode table has no answer for '{event}'; parking {', '.join(NAMES[r] for r in robots)}.", flush=True)
            state = parked(tuple(self.doing), robots)
        self._apply(event, state)

    @staticmethod
    def _order(action: str, kw: dict) -> str:
        """A spoken command as the mode table names it: the action, and after a "+" what
        was said with it ("get_up+then_walk", "call+together")."""
        if action == "get_up" and kw.get("then_walk", False):
            return "get_up+then_walk"
        if action == "call" and kw.get("then_walk_together", True):
            return "call+together"
        return action

    # ------------------------------------------------------------- commands
    #
    # A command is carried out in two parts. `_ask` puts it to the gate and to the mode
    # table and checks every argument (`_args_<action>`); it changes nothing and it is the
    # only part that can refuse. `_do_<action>` then moves things, with arguments that are
    # already checked and converted, and has nothing left that can fail. So a refused
    # command has changed nothing, and no command is left half done (a robot "coming" with
    # nobody to come to, which the next tick could not survive).

    def command(self, robot: str, action: str, **kw) -> dict:
        """One spoken intent. Returns {ok, message} for the voice agent to read out.

        `call` takes one word more than the others, stop_first=True: a caller that is
        walking stops first, to wait for the robot it calls. That is a separate gated
        command (a "stop", then the "call"), but both are asked about before either is
        carried out, so a call that is refused has not stopped the caller."""
        with self.lock:
            try:
                r = self.idx(robot)
            except KeyError as e:
                return {"ok": False, "message": str(e)}
            if not isinstance(action, str) or action not in ORDERS:
                return {"ok": False, "message": f"{kind(action) if isinstance(action, str) else 'That'} is not a command a single robot can be given. Those are: {', '.join(ORDERS)}."}
            steps = [(action, dict(kw))]
            if action == "call" and steps[0][1].pop("stop_first", False) and self.mode[r] == "walking":
                steps.insert(0, ("stop", {}))
            # Ask about every step before any is carried out, each one as the robots will be
            # once the steps before it are done.
            doing, ready = tuple(self.doing), []
            try:
                for act, args in steps:
                    event, doing, checked = self._ask(r, act, args, doing)
                    ready.append((act, event, doing, checked))
            except Refusal as e:
                return {"ok": False, "message": str(e)}
            said = []
            for act, event, state, checked in ready:
                msg = getattr(self, f"_do_{act}")(r, **checked)
                self._apply(event, state)
                self._event(NAMES[r], msg)
                said.append(msg)
            return {"ok": True, "message": " ".join(said)}

    def _ask(self, r: int, action: str, kw: dict, doing: tuple) -> tuple[str, tuple, dict]:
        """May robot r be told `action`, the robots doing `doing`? Changes nothing. Returns
        the happening as the mode table names it, the state the table answers, and the
        checked arguments for `_do_<action>`; raises Refusal if it may not."""
        name, mode = NAMES[r].title(), mode_of(doing[r])
        cant = f"{name} can't {action.replace('_', ' ')} while {mode.replace('_', ' ')}."
        verdict = self.gate.decide(mode, action)
        if not verdict.allowed:
            raise Refusal(f"{cant} {verdict.hint}".strip())
        # What the modes become if the command is carried out. Fails closed: no answer
        # from the mode table, or one that does not put this robot in the mode the gate
        # named, and the command is refused.
        event = f"{NAMES[r]} {self._order(action, kw)}"
        state = self.fleet.step(doing, event)
        if state is None or mode_of(state[r]) != verdict.next_mode:
            raise Refusal(f"{cant} The robots' mode table is not loaded.")
        check = getattr(self, f"_args_{action}")
        extra = sorted(set(kw) - set(list(inspect.signature(check).parameters)[3:]))  # after r, doing, state
        if extra:
            raise Refusal(f"{name} was not told to {action.replace('_', ' ')}: that command takes no {' or '.join(kind(k) for k in extra)}.")
        return event, state, check(r, doing, state, **kw)

    def _clear(self, r: int):
        self.cmd[r] = 0
        self.goto[r] = None

    def _args_walk(self, r, doing, state, surface: str = "", speed: float | None = None, direction: str | None = None) -> dict:
        name = NAMES[r].title()
        way = walk_direction(direction)
        if way is None:
            raise Refusal(f"{name} was not told to walk: the direction must be 'forward', 'backward' or 'back', not {kind(direction)}.")
        limits, usual = {"forward": (WALK_SPEEDS, WALK_SPEED), "backward": (BACKWARD_SPEEDS, BACKWARD_SPEED), "back": (BACK_SPEEDS, BACK_SPEED)}[way]
        sp = walk_speed(speed, limits, usual)
        if sp is None:
            what = "one that large" if isinstance(speed, int) and not isinstance(speed, bool) else kind(speed)
            raise Refusal(f"{name} was not told to walk: the speed must be a number of metres per second between {limits[0]} and {limits[1]}, not {what}.")
        if way == "forward":
            return {"surface": surface, "speed": sp}
        # Backward or back. Where the robot stands and what is around it is looked at here,
        # before anything is changed, so that a walk that could only stop at once, or walk
        # into something, is refused with the reason instead.
        x, y, yaw = self.sim.pose(r)
        to_ice = surface == "ice" and not self.sim.on_ice(r)
        if to_ice and way == "backward":
            raise Refusal(f"{name} is not on the ice, and it does not back onto it. Walk it onto the ice first, then ask it to walk backward.")
        facing = self.heading[r] if abs(wrap(self.heading[r] - yaw)) <= 0.6 else yaw  # as `_do_walk` will have it
        # Which way it will move: opposite to where it faces; or, told to go back onto the
        # ice while it is off it, towards the ice, as a forward walk onto the ice goes.
        travel = math.atan2(ICE.y - y, ICE.x - x) if to_ice else wrap(facing + math.pi)
        how = "walk backward" if way == "backward" else "go back"
        why = self._in_the_way(r, x, y, travel)
        if why == "between":
            raise Refusal(f"{name} is between the cargo racks and can't {how} from there. Reset the scene first.")
        if why == "rack":
            raise Refusal(f"{name} can't {how} here: that way is the cargo rack. Beside the racks a robot only moves away from them.")
        if why == "robot":
            raise Refusal(f"{name} can't {how}: {NAMES[1 - r].title()} is in its way.")
        if why == "field":
            raise Refusal(f"{name} is at the edge of the field and can't {how} any further that way.")
        capped = speed is not None and float(speed) > limits[1]  # `walk_speed` has read it as a number
        return {"surface": surface, "speed": sp, "direction": way, "capped": capped}

    def _do_walk(self, r, surface: str = "", speed: float = WALK_SPEED, direction: str = "forward", capped: bool = False) -> str:
        self._clear(r)
        x, y, yaw = self.sim.pose(r)
        to_ice = surface == "ice" and not self.sim.on_ice(r)
        if to_ice:
            self.heading[r] = math.atan2(ICE.y - y, ICE.x - x)
        elif abs(wrap(self.heading[r] - yaw)) > 0.6:
            self.heading[r] = yaw
        self.speed[r] = speed
        self.timer[r] = 0.0
        self.going[r], self.turning[r], self.origin[r] = direction, 0.0, (x, y)
        name = NAMES[r].title()
        if direction == "backward":  # the heading it holds is still the way it faces; `_back_step` walks it the other way
            where = " on the ice" if self.sim.on_ice(r) else ""
            return f"{name} walking backward{where} at {speed:.1f} m/s{', its limit in reverse' if capped else ''}."
        if direction == "back":
            # The heading it holds becomes the opposite one (or, sent back onto the ice from
            # off it, the way to the ice), and `_back_step` turns it there on the spot, the
            # shorter way round. Already facing the ice, it has no turn to make.
            if not to_ice:
                self.heading[r] = wrap(self.heading[r] + math.pi)
            err = wrap(self.heading[r] - yaw)
            self.turning[r] = 0.0 if abs(err) < TURN_DONE else 1.0 if err >= 0 else -1.0
            limit = ", its limit for a walk back" if capped else ""
            if to_ice:
                self.turned[r] = f"{name} turned to the ice and is walking back onto it at {speed:.1f} m/s."
                return f"{name} is {'turning to walk' if self.turning[r] else 'walking'} back onto the ice at {speed:.1f} m/s{limit}."
            self.turned[r] = f"{name} turned around and is walking back at {speed:.1f} m/s."
            return f"{name} is turning around to walk back at {speed:.1f} m/s{limit}."
        where = " onto the ice" if surface == "ice" else ""
        return f"{NAMES[r].title()} walking{where} at {self.speed[r]:.1f} m/s."

    def _in_the_way(self, r: int, x: float, y: float, travel: float) -> str:
        """Why robot r, standing at (x, y), may not move in the direction `travel` on a walk
        that is not forward, or "" if it may. Asked before such a walk is accepted (a
        refusal) and on every tick of it (the walk ends). Reads positions; changes nothing.

          "between"  it stands between the two cargo racks
          "rack"     it is within 1.2 m of a rack, on the outside, and `travel` is not away from it
          "robot"    the other robot, on its feet or not, is within WAY_M and ahead of it
          "field"    it is off the field and `travel` does not lead back onto it

        A forward walk is not asked any of this and behaves as it always did: it stops
        short of the pickup rack when it comes from the start, and avoids nothing else."""
        if WALK_END_X < x < RACK_END_X:
            if PICK_X <= x <= DROP_X:
                return "between"
            if abs(wrap(travel - (math.pi if x < PICK_X else 0.0))) >= AWAY:
                return "rack"
        ux, uy = math.cos(travel), math.sin(travel)
        ox, oy, _ = self.sim.pose(1 - r)
        dx, dy = ox - x, oy - y
        gap = math.hypot(dx, dy)
        if gap < WAY_M and dx * ux + dy * uy > WAY_COS * gap:
            return "robot"
        if off_field(x, y) and off_field(x + LOOK_M * ux, y + LOOK_M * uy):
            return "field"
        return ""

    def _back_step(self, r: int, x: float, y: float, yaw: float):
        """One tick of a walk backward or back: its command, and whether it ends here.

        Either stands for BACK_SETTLE_S first. Backward: then the forward speed is negative,
        and all along the heading controller holds the way the robot faces. It ends after
        BACKWARD_MAX_M. Back: then yaw rate only until it has turned round, then a walk
        along the new heading. Either ends where `_in_the_way` says, or after 40 s like any
        walk, and the end is reported to the mode table as a walk's end, which is what it is."""
        name = NAMES[r].title()
        err = wrap(self.heading[r] - yaw)
        rate = float(np.clip(1.5 * err, -0.8, 0.8))
        ended = ""
        if self.going[r] == "backward":
            travel = wrap(self.heading[r] + math.pi)
            self.cmd[r] = (0.0 if self.timer[r] < BACK_SETTLE_S else -self.speed[r], 0.0, rate)
            if math.hypot(x - self.origin[r][0], y - self.origin[r][1]) >= BACKWARD_MAX_M:
                ended = f"{name} backed up {BACKWARD_MAX_M:.0f} m and stopped."
        else:
            travel = self.heading[r]
            if self.turning[r] and self.timer[r] < BACK_SETTLE_S:
                self.cmd[r] = (0.0, 0.0, 0.0)  # stand first
            elif self.turning[r] and abs(err) < TURN_DONE:
                self.turning[r] = 0.0  # turned: from here on it is the walking command `tick` has set
                self._event(NAMES[r], self.turned[r])
            elif self.turning[r]:  # the way it set out to turn until it is most of the way round, so that it cannot dither at the half turn
                self.cmd[r] = (0.0, 0.0, self.turning[r] * TURN_RATE if abs(err) > 1.0 else rate)
        why = self._in_the_way(r, x, y, travel)
        if why in ("rack", "between"):
            ended = f"{name} reached the cargo rack and stopped."
        elif why == "robot":
            ended = f"{name} stopped: {NAMES[1 - r].title()} is in its way."
        elif why == "field" or self.timer[r] > 40.0:
            ended = f"{name} reached the end of the field and stopped."
        if ended:
            self._clear(r)
            self._felt(f"{NAMES[r]} walk_ended", r)
            self._event(NAMES[r], ended)

    def _args_stop(self, r, doing, state) -> dict:
        return {}

    def _do_stop(self, r) -> str:
        self._clear(r)
        self.heading[r] = self.sim.pose(r)[2]
        return f"{NAMES[r].title()} stopped."

    def _args_fall(self, r, doing, state) -> dict:
        return {}

    def _do_fall(self, r) -> str:
        self._clear(r)
        x, y, yaw = self.sim.pose(r)
        self.heading[r] = yaw if self.mode[r] != "walking" else self.heading[r]
        # Shove backward-left so it goes down onto its back, away from its own feet.
        f = np.array([-math.cos(yaw) * 0.9 + math.sin(yaw) * 0.3, -math.sin(yaw) * 0.9 - math.cos(yaw) * 0.3, 0.0])
        self.sim.forces[r] = (PUSH_N * f / np.linalg.norm(f)).astype(np.float32)
        self.cmd[r] = (0.6, 0.0, 0.0)  # keep it stepping into the slip
        self.timer[r] = 0.0
        return f"{NAMES[r].title()} is losing its footing."

    def _args_get_up(self, r, doing, state, then_walk: bool = False) -> dict:
        return {"then_walk": bool(then_walk)}

    def _do_get_up(self, r, then_walk: bool = False) -> str:
        self._clear(r)
        o = r * self.sim.nq
        self.getup_from[r] = self.sim._q[o : o + self.sim.nq].copy()
        self.timer[r] = 0.0
        # "then walk" is remembered by the mode table (getting_up+then_walk), not here
        return f"{NAMES[r].title()} getting up" + (", then walking." if then_walk else ".")

    def _args_call(self, r, doing, state, target: str = "", then_walk_together: bool = True) -> dict:
        try:
            k = self.idx(target)
        except KeyError as e:
            raise Refusal(str(e)) from None
        if k == r:
            raise Refusal("A robot can't call itself.")
        theirs = mode_of(doing[k])
        verdict = self.gate.decide(theirs, "come")
        if not verdict.allowed:
            raise Refusal(f"{NAMES[r].title()} radioed {NAMES[k].title()}, but {NAMES[k].title()} is {theirs.replace('_', ' ')} and can't come. {verdict.hint}".strip())
        # Fails closed like `_ask`, for the other robot: the mode table must send it where
        # the gate says a called robot goes, or nobody is told it is on its way.
        if mode_of(state[k]) != verdict.next_mode:
            raise Refusal(f"{NAMES[r].title()} can't call {NAMES[k].title()}. The robots' mode table is not loaded.")
        return {"k": k, "then_walk_together": bool(then_walk_together)}

    def _do_call(self, r, k: int, then_walk_together: bool = True) -> str:
        # The other robot's new mode (coming, and whether to walk together when it gets
        # here) is in the state the mode table answered for this call; `command` applies it.
        self._clear(k)
        self.goto[k] = {"leader": r}
        self.timer[k] = 0.0
        self._event(NAMES[k], f"{NAMES[k].title()}: copy, on my way to {NAMES[r].title()}.")
        tail = " Then they'll walk together." if then_walk_together else ""
        return f"{NAMES[r].title()} called {NAMES[k].title()}. {NAMES[k].title()} is on its way.{tail}"

    def carry(self) -> dict:
        """Both robots pick up the cargo beam, carry it to the far rack and set it down."""
        with self.lock:
            if steps_problem():  # the carry's step table (carry/steps.bend) did not load: refuse, as the gate does
                return {"ok": False, "message": steps_problem()}
            if self.fleet.problem:  # nor without the mode table
                return {"ok": False, "message": self.fleet.problem}
            if self.carry_task is not None:
                return {"ok": False, "message": f"Alpha and Bravo are already on it: they are {STEP_WORDS.get(self.carry_task.phase, 'carrying the beam')}. It can't be restarted until they have set it down."}
            verdicts = [self.gate.decide(self.mode[r], "carry") for r in range(self.sim.n)]
            for r, v in enumerate(verdicts):
                if not v.allowed:
                    return {"ok": False, "message": f"{NAMES[r].title()} can't join a carry while {self.mode[r].replace('_', ' ')}. {v.hint}".strip()}
            where = cargo_state(self.sim)
            if where != "on the pickup rack":
                tail = "It has already been delivered." if where == "on the far rack" else ""
                return {"ok": False, "message": f"The cargo beam is {where}. {tail} Reset the scene to carry it again.".replace("  ", " ")}
            ahead = [NAMES[r].title() for r in range(self.sim.n) if self.sim.pose(r)[0] > PICK_X - 0.6]
            if ahead:
                return {"ok": False, "message": f"{' and '.join(ahead)} is past the pickup rack and can't line up from there. Reset the scene first."}
            # The carry starts for both robots or for neither: the mode table's answer to
            # the joint request. Fails closed: no answer, or one in which a robot is not
            # carrying, and the carry does not start.
            state = self.fleet.step(tuple(self.doing), "carry")
            if state is None or any(mode_of(d) != "carrying" for d in state):
                return {"ok": False, "message": "The robots' mode table did not start the carry for both robots, so it was not started."}
            for r in range(self.sim.n):
                self._clear(r)
                self.timer[r] = 0.0
            self._apply("carry", state)
            self.carry_task = CarryTask(self)
            return {"ok": True, "message": "Alpha and Bravo are going to the cargo beam. They will lift it together, carry it to the far rack and set it down."}

    def reset(self):
        with self.lock:
            self._build()
            self._event("world", "Scene reset.")

    # ------------------------------------------------------------- control loop

    def tick(self):
        """Advance one 20 ms control step."""
        with self.lock:
            dt = 1.0 / 50
            sim = self.sim
            if self.carry_task is not None:
                self.carry_task.tick(dt)
                if self.carry_task.done:
                    # sim/carry.py has released the grips and said why. What the carriers'
                    # modes become is the table's answer (both stand idle).
                    self._felt("carry_over", *range(sim.n))
                    self.carry_task = None
            for r in range(sim.n):
                self.timer[r] += dt
                m = self.mode[r]
                x, y, yaw = sim.pose(r)
                if m == "falling":
                    if self.timer[r] > PUSH_S:
                        sim.forces.pop(r, None)
                    if sim.down[r]:
                        sim.forces.pop(r, None)
                        self._felt(f"{NAMES[r]} landed", r)
                        self.cmd[r] = 0
                        self._event(NAMES[r], f"{NAMES[r].title()} is down.")
                    elif self.timer[r] > 3.0:
                        sim.forces.pop(r, None)
                        self._felt(f"{NAMES[r]} steadied", r)
                        self.cmd[r] = 0
                        self._event(NAMES[r], f"{NAMES[r].title()} caught itself and is still standing.")
                elif m == "getting_up":
                    self._getup_step(r)
                elif m == "walking":
                    err = wrap(self.heading[r] - yaw)
                    self.cmd[r] = (self.speed[r], 0.0, float(np.clip(1.5 * err, -0.8, 0.8)))
                    if self.doing[r] == "walking+following":  # the other robot is its leader
                        self._formation(r, 1 - r)
                    if self.going[r] != "forward":
                        self._back_step(r, x, y, yaw)
                    elif self.doing[r] == "walking+following" and self.mode[1 - r] == "walking" and self.going[1 - r] != "forward":
                        # Its leader has been told to walk backward or back. Who follows whom
                        # is the mode table's, and it still has this robot following; what
                        # is decided here is the motion, and a follower does not turn or
                        # reverse beside its leader: its own walk ends, on its own tick
                        # (as when its leader stops), and it stands where it is.
                        self._clear(r)
                        self._felt(f"{NAMES[r]} walk_ended", r)
                        way = "walking backward" if self.going[1 - r] == "backward" else "going back"
                        self._event(NAMES[r], f"{NAMES[r].title()} stopped following: {NAMES[1 - r].title()} is {way}.")
                    elif x > WALK_END_X and abs(wrap(self.heading[r])) < 1.2:
                        self._clear(r)
                        self._felt(f"{NAMES[r]} walk_ended", r)
                        self._event(NAMES[r], f"{NAMES[r].title()} reached the cargo rack and stopped.")
                    elif self.timer[r] > 40.0 or abs(y) > 8 or x > 16 or x < -8:
                        self._clear(r)
                        self._felt(f"{NAMES[r]} walk_ended", r)
                        self._event(NAMES[r], f"{NAMES[r].title()} reached the end of the field and stopped.")
                elif m == "coming":
                    self._goto_step(r)
                elif m == "idle":
                    # The policy creeps at zero command (measured -3.7 deg/s in yaw and about
                    # 0.6 cm/s in position, snow or ice). Hold the heading it stopped on, and
                    # step back to the spot it stopped on once it has drifted 25 cm.
                    if self.anchor[r] is None:
                        self.anchor[r] = (x, y)
                        self.correcting[r] = False
                    ex, ey = self.anchor[r][0] - x, self.anchor[r][1] - y
                    off = math.hypot(ex, ey)
                    self.correcting[r] = off > 0.25 or (self.correcting[r] and off > 0.06)
                    vx = vy = 0.0
                    if self.correcting[r]:
                        c, s_ = math.cos(yaw), math.sin(yaw)
                        vx = float(np.clip(1.2 * (c * ex + s_ * ey), -0.25, 0.25))
                        vy = float(np.clip(1.2 * (-s_ * ex + c * ey), -0.2, 0.2))
                    self.cmd[r] = (vx, vy, float(np.clip(1.5 * wrap(self.heading[r] - yaw), -0.5, 0.5)))
                elif m == "down":
                    self.cmd[r] = 0
                if self.mode[r] != "idle":
                    self.anchor[r] = None
                # a robot that topples on its own (slipped, bumped) is down whatever it was doing
                if sim.down[r] and self.mode[r] not in ("down", "getting_up", "falling"):
                    if self.mode[r] != "walking":
                        self.heading[r] = yaw
                    self._clear(r)
                    partner_carried = self.mode[1 - r] == "carrying"
                    self._felt(f"{NAMES[r]} toppled", r)
                    if partner_carried and self.mode[1 - r] != "carrying":
                        # The table ends a carry for BOTH robots when a carrier topples
                        # (LAWS.bend, fleet_topple_in_a_carry_ends_it_for_both): stand the
                        # other one still, as sim/carry.py does when it calls a carry off.
                        # The carry task itself lets go of the bar on the next tick, when
                        # its watch finds this robot down. Not reached in a run: the watch
                        # comes first in every tick, so a fallen carrier has always ended
                        # the carry before this check sees it.
                        self.cmd[1 - r] = 0
                        self.heading[1 - r] = sim.pose(1 - r)[2]
                    self._event(NAMES[r], f"{NAMES[r].title()} slipped and fell.")
            sim.step(self.cmd)
            self.t += dt
            # A copy for the viewer, swapped in whole. The stream reads this without taking the
            # lock, so a simulation that has fallen behind does not also freeze the picture.
            self._frame = sim.state_0.body_q.numpy().astype(np.float32)

    def _getup_step(self, r: int):
        sim = self.sim
        q0 = self.getup_from[r]
        t = self.timer[r] / GETUP_S
        # Stand up facing the way it was going before it fell. The torso's own forward axis
        # is useless here: lying on its back it points at the sky.
        yaw = self.heading[r]
        q_up = np.array([0, 0, math.sin(yaw / 2), math.cos(yaw / 2)], dtype=np.float32)
        q = q0.copy()
        # Two beats: tuck the legs first (knees up, hips flexed), then rise to stand.
        crouch = sim.default_q.copy()
        a = ease(t / 0.45)
        b = ease((t - 0.45) / 0.55)
        joints = (1 - a) * q0[7:] + a * crouch
        joints = (1 - b) * joints + b * sim.default_q
        q[7:] = joints
        q[3:7] = slerp(q0[3:7].astype(np.float64), q_up.astype(np.float64), ease(t / 0.7)).astype(np.float32)
        q[2] = (1 - ease(t)) * q0[2] + ease(t) * 0.79
        sim.set_pose(r, q)
        if t >= 1.0:
            sim.down[r] = False
            sim.prev_act[r] = 0
            # Idle, or walking if it was told "get up, then walk": the table remembered
            # that, and the gate decided the walk as a command to an idle robot.
            self._felt(f"{NAMES[r]} stood", r)
            self._event(NAMES[r], f"{NAMES[r].title()} is back on its feet.")
            if self.mode[r] == "walking":
                self._event(NAMES[r], self._do_walk(r))

    def _beside(self, leader: int, me: int) -> tuple[float, float]:
        lx, ly, lyaw = self.sim.pose(leader)
        mx, my, _ = self.sim.pose(me)
        left = np.array([-math.sin(lyaw), math.cos(lyaw)])
        side = 1.0 if np.dot(np.array([mx - lx, my - ly]), left) >= 0 else -1.0
        p = np.array([lx, ly]) + side * 1.0 * left
        return float(p[0]), float(p[1])

    def _goto_step(self, r: int):
        g = self.goto[r]
        if g is None:
            # Coming, with nobody to come to. No command leaves a robot like this (see
            # `command`); if one ever does, it gives up and stands instead of the tick
            # raising, which the Runner can only answer by resetting the whole scene.
            self._clear(r)
            self._felt(f"{NAMES[r]} gave_up", r)
            self._event(NAMES[r], f"{NAMES[r].title()} couldn't reach anybody (it has nobody to come to) and stopped.")
            return
        k = g["leader"]
        tx, ty = self._beside(k, r)
        x, y, yaw = self.sim.pose(r)
        dx, dy = tx - x, ty - y
        dist = math.hypot(dx, dy)
        if dist > 0.3:
            err = wrap(math.atan2(dy, dx) - yaw)
            v = 0.5 * max(0.0, math.cos(err)) * min(1.0, dist / 1.0) + 0.05
            self.cmd[r] = (v, 0.0, float(np.clip(1.5 * err, -0.8, 0.8)))
            if self.timer[r] > 40:
                self._clear(r)
                self._felt(f"{NAMES[r]} gave_up", r)
                self._event(NAMES[r], f"{NAMES[r].title()} couldn't reach {NAMES[k].title()} and stopped.")
            return
        lyaw = self.sim.pose(k)[2]
        err = wrap(lyaw - yaw)
        if abs(err) > 0.15:
            self.cmd[r] = (0.0, 0.0, float(np.clip(1.5 * err, -0.6, 0.6)))
            return
        together = self.doing[r] == "coming+together"  # what it was told when it was called
        self.cmd[r] = 0
        self.goto[r] = None
        self.heading[r] = yaw
        # Idle; or, called to walk together and beside a leader that is idle or walking,
        # both walking with this one following. The table decides which.
        if self.mode[k] != "walking":
            self.going[k] = "forward"  # not walking: whichever way its last walk went, a walk the table starts for it now is forward
        self._felt(f"{NAMES[r]} arrived", r)
        self._event(NAMES[r], f"{NAMES[r].title()} reached {NAMES[k].title()}.")
        if together:
            self._walk_together(k, r)

    def _walk_together(self, leader: int, follower: int):
        """What goes with the table's answer to an arrival for walking together."""
        if self.mode[follower] != "walking":  # not started: the leader is neither idle nor walking
            self._event(NAMES[follower], f"{NAMES[follower].title()} is waiting: {NAMES[leader].title()} is {self.mode[leader].replace('_', ' ')}.")
            return
        self.going[follower], self.turning[follower] = "forward", 0.0
        if self.going[leader] != "forward":
            # The leader is in the middle of a walk backward or back (`_goto_step` has seen
            # to it that this is not left over from an earlier walk). It goes on with what
            # it was told; the robot that arrived is not set off beside it, and `tick` ends
            # its walk on its next tick, as it does for any follower of such a leader.
            self.speed[follower] = 0.4
            self.timer[follower] = 0.0
            return
        lyaw = self.heading[leader]
        for r in (leader, follower):
            self.goto[r] = None
            self.heading[r] = lyaw
            self.speed[r] = 0.4
            self.timer[r] = 0.0
        self._event("world", f"{NAMES[leader].title()} and {NAMES[follower].title()} are walking together.")

    def _formation(self, me: int, leader: int):
        """Follower holds its slot beside the leader: lateral and along-track corrections."""
        lx, ly, lyaw = self.sim.pose(leader)
        x, y, yaw = self.sim.pose(me)
        # Asked of the table every tick: a follower whose leader is no longer walking stops.
        self._felt(f"{NAMES[me]} follow_check", me)
        if self.mode[me] != "walking":
            self.cmd[me] = 0
            return
        fwd = np.array([math.cos(lyaw), math.sin(lyaw)])
        left = np.array([-fwd[1], fwd[0]])
        d = np.array([x - lx, y - ly])
        side = 1.0 if d @ left >= 0 else -1.0
        along = float(d @ fwd)
        lat_err = side * 1.0 - float(d @ left)
        self.heading[me] = lyaw
        err = wrap(lyaw - yaw)
        self.cmd[me] = (
            float(np.clip(self.speed[leader] - 0.6 * along, 0.1, 0.7)),
            float(np.clip(0.8 * lat_err, -0.25, 0.25)),
            float(np.clip(1.5 * err, -0.8, 0.8)),
        )

    # ------------------------------------------------------------- streaming

    def frame(self) -> np.ndarray:
        """Body poses for the viewer: (n_bodies, 7) float32 of x y z qx qy qz qw."""
        frame = getattr(self, "_frame", None)
        if frame is not None:
            return frame
        with self.lock:
            return self.sim.state_0.body_q.numpy().astype(np.float32).copy()


class Runner(threading.Thread):
    """Runs the world in real time."""

    def __init__(self, world: World):
        super().__init__(daemon=True)
        self.world = world
        self.running = True

    def run(self):
        dt = 1.0 / 50
        nxt = time.perf_counter()
        while self.running:
            try:
                self.world.tick()
            except Exception as e:  # noqa: BLE001
                # The last resort: keep the demo alive by resetting the scene. A reset asks
                # no gate, so nothing a client sends may ever get here (tests/test_gate_fuzz.py
                # fails on any tick that raises), and when it does happen it is said out
                # loud: on the console with the traceback, and as an event the page shows
                # (web/index.html shows the events its NOTABLE pattern matches: "called off").
                print(f"TICK FAILED, RESETTING THE SCENE: {type(e).__name__}: {e}", flush=True)
                traceback.print_exc()
                try:
                    with self.world.lock:
                        self.world.reset()
                        self.world._event("world", f"Simulation error ({type(e).__name__}): whatever the robots were doing was called off and the scene was reset.")
                except Exception:  # noqa: BLE001  (a reset that fails too must not end this thread: the next tick tries again)
                    traceback.print_exc()
            nxt += dt
            delay = nxt - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                # Behind real time (a starved machine). Still let go of the lock for a moment:
                # without this the loop takes it straight back, and a command such as "reset"
                # waits many seconds for a turn (the page then reports no answer).
                time.sleep(0.002)
                nxt = time.perf_counter()
