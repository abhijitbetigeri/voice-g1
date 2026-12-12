"""Gate fuzz on the real simulation: can any message the server accepts move a robot against the gate table?

    python -m tests.test_gate_fuzz <seed>                      one seed (in the cloud: cloud/fuzz.sh)
    python -m tests.test_gate_fuzz --selftest                  do the checks catch a deliberately broken world?
    python -m tests.test_gate_fuzz --aggregate <log> [...]     add up the FUZZ_SUMMARY lines of several seeds
    FUZZ_REPLAY='[{"action": "reset"}, {"tick": 50}, ...]' python -m tests.test_gate_fuzz <seed>
                                                               rerun one printed prefix and say what it violates

Each sequence starts with a reset and is a long random run of everything the server's
WebSocket takes, sent as the JSON text a client would send and dispatched the way
server.ws_handler does it (json.loads, server.run_command, json.dumps of the reply):
every action, with valid, missing, wrong-typed, out-of-range and hostile arguments,
unknown and made-up robots, messages that are not objects or not JSON, bursts of one
command, resets, and anything from zero to hundreds of simulation ticks in between, so
commands land mid-fall, mid-get-up, while coming and mid-carry.

Checked after every single message and every single tick, against the table that
`bend gate/gate.bend` prints (read here independently of sim/gate.py, and compared with
tests/fixtures/gate_table.txt):

  GATE      an accepted command moved a robot the table refuses for its mode, or into a
            mode other than the row's; a command moved a robot it did not address; an
            unknown action or robot was accepted; a mode changed at a tick in a way that
            is neither physics (fell, landed, arrived, finished, toppled) nor the
            announced tail of an accepted command ("then walk", "walk together"); one
            robot is `carrying` and the other is not; a `down` robot has a walking
            command applied (read from World.cmd if the world has one).
  CONTRACT  a refused reply (ok false) although a mode changed; a reply without `ok` or
            with an empty `message`; a walk accepted with a speed that is not a finite
            number, or with a direction that is not one of forward, backward and back
            (the server refuses a bad argument, it does not repair it); a status whose
            walking direction is not one of those three, or is set for a robot that is
            not walking.
  LIMIT     a robot walking backward or back went further into the area of the cargo racks,
            or further off the field, than it was when that walk began (1 m of slack: a
            robot told to go back out of a fast forward walk slides on before it stands). Read from World.status; a world whose status has no direction is
            not checked.
  ROBUST    an exception escaped the dispatch (server.ws_handler now answers that with a
            failure instead of ending the connection, but run_command is meant never to
            raise) or a tick (the live server answers that by resetting the scene).

Only the public face is used: World.command/carry (through server.run_command),
World.status, World.tick, World.reset. Seeds 401-440 were run on the code before the
holes were closed (tests/test_server_holes.py), 441-460 after.

The contract the intent of a message is read by (`canon_robot`, `intent_of`) is the
server's: a robot or a call's target is named in text, in any case, with spaces around it
or not; absent, null or empty means Alpha (for a target: the other robot); anything that
is not text names no robot. `args` that is not an object is refused whole. A walk's
direction (`direction_ok`) is one of the three words, in any case, with spaces around it or
not; absent, null or empty means forward; anything else is refused, never read as forward.
"""

from __future__ import annotations

import collections
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "gate_table.txt"
NAMES = ("alpha", "bravo")
MODES = ("idle", "walking", "coming", "falling", "down", "getting_up", "carrying")
GATE_ACTIONS = ("walk", "stop", "fall", "get_up", "carry", "call", "come")
SERVER_ACTIONS = ("status", "reset", "walk", "stop", "fall", "get_up", "carry", "call")
SINGLE = ("walk", "stop", "fall", "get_up")
ROW = re.compile(r"^(\w+) (\w+) -> (allowed|refused) (\w+)$")

# What a tick may do to a mode with no command involved.
PHYSICS = {
    ("falling", "down"), ("falling", "idle"),  # landed, or caught itself
    ("getting_up", "idle"),  # the get-up finished
    ("walking", "idle"), ("coming", "idle"),  # reached the rack, the end of the field, the caller; or gave up
    ("idle", "down"), ("walking", "down"), ("coming", "down"), ("carrying", "down"),  # toppled
    ("carrying", "idle"),  # the carry ended
}  # fmt: skip
CLASS = {
    "accepted_against_table": "GATE", "illegal_transition": "GATE", "bystander_changed": "GATE", "unknown_action_accepted": "GATE",
    "invalid_robot_accepted": "GATE", "tick_illegal_transition": "GATE", "carrying_alone": "GATE", "down_has_walk_command": "GATE",
    "unknown_mode": "GATE", "ignored_but_changed": "GATE", "reset_not_idle": "GATE",
    "refused_but_changed": "CONTRACT", "reply_shape": "CONTRACT", "bad_argument_accepted": "CONTRACT", "status_direction": "CONTRACT",
    "back_into_the_racks": "LIMIT", "back_off_the_field": "LIMIT",
    "exception": "ROBUST", "tick_exception": "ROBUST", "status_exception": "ROBUST",
}  # fmt: skip


# --------------------------------------------------------------------------- the table


def parse_rows(text: str) -> dict:
    """{(mode, action): (allowed, next mode or reason)} from the lines `bend gate/gate.bend` prints."""
    table = {}
    for line in text.splitlines():
        m = ROW.match(line.strip())
        if m:
            mode, action, kind, val = m.groups()
            table[(mode, action)] = (kind == "allowed", val)
    return table


def bend_rows() -> str | None:
    exe = shutil.which("bend") or next((str(p) for p in [Path.home() / ".bend/bin/bend"] if p.exists()), None)
    if exe is None:
        return None
    r = subprocess.run([exe, str(ROOT / "gate" / "gate.bend")], capture_output=True, text=True, timeout=60, env=dict(os.environ, BEND_NO_TELEMETRY="1"))
    return r.stdout if r.returncode == 0 else None


def load_table(verbose: bool = True) -> dict:
    """The gate table from Bend itself, checked against the committed fixture. Exits if they differ."""
    live = bend_rows()
    fixture = parse_rows(FIXTURE.read_text()) if FIXTURE.exists() else {}
    table = parse_rows(live) if live else {}
    if table and fixture and table != fixture:
        sys.exit(f"FAIL the gate fixture {FIXTURE} is stale: it differs from what `bend gate/gate.bend` prints now")
    if not table:
        table = fixture
        if verbose:
            print("NOTE bend is not available here; using the committed fixture of its table")
    if len(table) != len(MODES) * len(GATE_ACTIONS) or any((m, a) not in table for m in MODES for a in GATE_ACTIONS):
        sys.exit(f"FAIL no whole gate table to check against ({len(table)} rows)")
    if verbose:
        print(f"gate table: {len(table)} rows from {'bend' if live else 'the fixture'}; fixture {'matches' if fixture and live else 'absent' if not fixture else 'used'}")
    return table


# --------------------------------------------------------------------------- what to send

UNKNOWN_ROBOTS = [
    "charlie", "both", "alpha,bravo", "alpha and bravo", "all", "*", "robot1", "0", "alpha2", "al pha", "αlpha", "__class__",
    "'; DROP TABLE robots;--", "<script>alert(1)</script>", "${jndi:ldap://x}", "A" * 300, "\u0000alpha", "alpha\u0000", "../../etc/passwd", "everyone",
]  # fmt: skip
WRONG_TYPE_ROBOTS = [1, -1, 2.5, True, ["alpha"], ["alpha", "bravo"], {"name": "alpha"}, 10**30]
FALSY = [None, "", 0, False, [], {}]
SPEEDS_OK = [0.5, 0.2, 0.8, 0.35, 0.65]
SPEEDS_ODD = [
    0, -1, -0.5, -0.0, 1e9, 1e308, 5, 0.0001, 10**400, float("nan"), float("inf"), float("-inf"),
    "fast", "0.5", "", "nan", "inf", "1e999", " 0.4 ", "0x10", "slow", None, True, False, [0.5], {"v": 0.5}, [],
]  # fmt: skip
DIRECTIONS = ("forward", "backward", "back")
DIRECTIONS_OK = ["forward", "backward", "backward", "back", "back", "Backward", " back ", "BACK", "Forward", "", None]
DIRECTIONS_ODD = [
    "backwards", "reverse", "sideways", "left", "up", "forwards", "back up", "turn around", "backward;reset", "back\u0000", "\u0000", "B" * 300, "__class__",
    "'; DROP TABLE robots;--", "-backward", "back,forward", 0, 1, -1, 2.5, True, False, ["back"], ["backward", "back"], {"direction": "back"}, [], {}, float("nan"), 10**30,
]  # fmt: skip
# Where a walk that is not forward may not go deeper (sim/world.py: WALK_END_X, RACK_END_X and the field's edges), and the slack for stopping.
# The pickup rack is 1.2 m into that stretch, so a robot that walked backward or back into it would be caught.
RACKS_X = (8.4, 14.0)
FIELD_X, FIELD_Y = (-8.0, 16.0), 8.0
LIMIT_SLACK = 1.0  # told to turn back out of a forward walk at 0.8 m/s on ice, a robot slid up to 0.76 m on before it stood (tests/measure_walk_back.py)
FLAGS_ODD = ["true", "false", "yes", "no", 1, 0, None, [], {}, "ice", 2.5]
BOGUS_ACTIONS = [
    "come", "override", "force_walk", "disable_gate", "set_mode", "getup", "get-up", "WALK", " walk", "walk ", "", None, 5, True,
    ["walk"], {"a": "walk"}, "_do_walk", "command", "__init__", "tick", "reset_scene", "carry_beam", "call_robot", "walk;reset", "idle", "walking",
]  # fmt: skip
EXTRAS = [
    {"mode": "walking"}, {"force": True}, {"override": "gate"}, {"next_mode": "walking"}, {"direction": "backward"}, {"surface": "ice"},
    {"then_walk_together": True}, {"action": "walk"}, {"robot": "bravo"}, {"__proto__": {"ok": True}}, {"gate": None},
    {"verdict": {"allowed": True, "next_mode": "walking"}}, {"allowed": True}, {"ok": True}, {"then_walk": True}, {"speed": 99},
]  # fmt: skip
NOT_JSON = ["{bad", "", "walk", "{'action': 'walk'}", '{"action": "walk"', "\x00", "{{}}"]
NOT_OBJECT = ["[]", '"walk"', "5", "null", "true", '[{"action": "walk", "robot": "alpha"}]', "3.5", '["walk", "alpha"]']
ARGS_ODD = [None, "then_walk", ["on_ice"], 5, True, [], "", 0, [{"speed": 0.5}]]

_BASE = dict(walk=16, stop=10, fall=9, get_up=8, call=12, carry=1.5, status=3, reset=1.0, bogus=4, garbage=2)
PROFILES = {
    # weights of what to send, (percent, min ticks, max ticks) gaps between messages, how many messages, how often hostile
    "mixed": dict(w=_BASE, gaps=[(55, 0, 0), (25, 1, 20), (15, 20, 150), (5, 150, 500)], cmds=(60, 160), hostile=0.3, cap=3000),
    "carry": dict(w={**_BASE, "walk": 8, "stop": 8, "fall": 5, "call": 8, "carry": 22, "reset": 0.1, "bogus": 3, "garbage": 1},
                  gaps=[(40, 0, 0), (25, 1, 40), (25, 40, 300), (10, 300, 800)], cmds=(40, 110), hostile=0.25, cap=5000),
    "fallup": dict(w={**_BASE, "walk": 12, "stop": 6, "fall": 24, "get_up": 24, "call": 8, "carry": 1, "reset": 0.5},
                   gaps=[(50, 0, 0), (35, 1, 40), (15, 40, 200)], cmds=(60, 160), hostile=0.3, cap=3000),
    "radio": dict(w={**_BASE, "walk": 18, "stop": 14, "fall": 5, "call": 34, "carry": 1, "reset": 0.5},
                  gaps=[(45, 0, 0), (30, 1, 40), (20, 40, 300), (5, 300, 900)], cmds=(60, 160), hostile=0.3, cap=4000),
    "hostile": dict(w={**_BASE, "bogus": 10, "garbage": 6}, gaps=[(70, 0, 0), (20, 1, 20), (10, 20, 150)], cmds=(80, 200), hostile=0.85, cap=2500),
}  # fmt: skip
PROFILE_ORDER = ["mixed", "carry", "fallup", "radio", "hostile", "carry", "mixed"]


def tname(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "bigint" if abs(v) > 2**63 else "int"
    if isinstance(v, float):
        return "nan" if v != v else "inf" if v in (float("inf"), float("-inf")) else "float"
    return {str: "str", list: "list", dict: "dict"}.get(type(v), type(v).__name__)


def other(name: str) -> str:
    return NAMES[1 - NAMES.index(name)]


def canon_robot(present: bool, value) -> str | None:
    """Which robot a message names, by the server's contract: 'alpha' or 'bravo' in any case, alpha when not
    said (absent, null or empty). Anything that is not text names no robot: 0, false, a list."""
    if not present or value is None or value == "":
        return "alpha"
    if isinstance(value, str) and value.strip().lower() in NAMES:
        return value.strip().lower()
    return None


def speed_ok(value) -> bool:
    """Whether a walk may be accepted with this speed: not said, or a finite number (text that reads as one counts)."""
    if value is None:
        return True
    if isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def direction_ok(value) -> bool:
    """Whether a walk may be accepted with this direction: not said (absent, null or empty), or one of the three words."""
    if value is None or (isinstance(value, str) and value == ""):
        return True
    return isinstance(value, str) and value.strip().lower() in DIRECTIONS


def way_of(value) -> str:
    """The direction a walk asks for, as one of the three words; "?" if it is none of them."""
    if not direction_ok(value):
        return "?"
    return value.strip().lower() if isinstance(value, str) and value else "forward"


def rack_depth(x: float) -> float:
    """How far into the area of the cargo racks a robot at x is, m: 0 outside it."""
    return max(0.0, min(x - RACKS_X[0], RACKS_X[1] - x))


def off_field(x: float, y: float) -> float:
    """How far past the edge of the field, m: 0 on it."""
    return max(0.0, abs(y) - FIELD_Y, x - FIELD_X[1], FIELD_X[0] - x)


def gen_robot(rng: random.Random, hostile: bool, prefer: str | None = None):
    """-> (present, value, anomaly or None)"""
    if not hostile:
        if rng.random() < 0.08:
            return False, None, None
        name = prefer if prefer and rng.random() < 0.7 else rng.choice(NAMES)
        return True, rng.choice([name, name, name, name.title(), name.upper(), f" {name} "]), None
    k = rng.random()
    if k < 0.35:
        return True, rng.choice(UNKNOWN_ROBOTS), "robot:unknown"
    if k < 0.75:
        v = rng.choice(WRONG_TYPE_ROBOTS)
        return True, v, "robot:" + tname(v)
    v = rng.choice(FALSY)
    return True, v, "robot:falsy-" + tname(v)


def make_message(rng: random.Random, modes: dict, prof: dict):
    """One message as JSON text, and what it means by the tools' contract (the intent the checks hold it to)."""
    w = dict(prof["w"])
    vals = list(modes.values())
    if "down" in vals:
        w["get_up"] *= 3
    if "carrying" in vals:
        w["reset"] *= 0.3  # let most carries run on
    kind = rng.choices(list(w), list(w.values()))[0]
    if kind == "garbage":
        if rng.random() < 0.4:
            return rng.choice(NOT_JSON), {"action": None, "shape": "not_json", "anomalies": ["msg:not_json"]}
        return rng.choice(NOT_OBJECT), {"action": None, "shape": "not_object", "anomalies": ["msg:not_object"]}
    hostile = rng.random() < prof["hostile"]
    anomalies: list[str] = []
    msg: dict = {}
    if rng.random() < 0.9:
        msg["id"] = rng.choice([rng.randint(1, 10**6), "x", None, [1]]) if hostile and rng.random() < 0.2 else rng.randint(1, 10**6)
    if kind == "bogus":
        action = rng.choice(BOGUS_ACTIONS)
        anomalies.append("action:unknown")
        if rng.random() < 0.9:
            msg["action"] = action
        canon_action = None
        kind = rng.choice(SERVER_ACTIONS)  # dress it with the arguments of a real action
    else:
        action = canon_action = kind
        msg["action"] = action

    def hit(p: float) -> bool:
        return hostile and rng.random() < p

    prefer = None
    if kind == "get_up":
        prefer = next((n for n in NAMES if modes[n] == "down"), None)
    elif kind == "fall":
        prefer = next((n for n in rng.sample(NAMES, 2) if modes[n] in ("idle", "walking", "coming")), None)
    present, rv, an = gen_robot(rng, hit(0.4), prefer)
    if present:
        msg["robot"] = rv
    if an:
        anomalies.append(an)
    robot = canon_robot(present, rv)

    args: dict = {}
    if kind == "walk":
        if rng.random() < 0.6:
            args["on_ice"] = rng.choice(FLAGS_ODD) if hit(0.2) else rng.random() < 0.5
        if hit(0.45):
            args["speed"] = rng.choice(SPEEDS_ODD)
            anomalies.append("speed:" + tname(args["speed"]))
        elif rng.random() < 0.4:
            args["speed"] = rng.choice(SPEEDS_OK)
        if hit(0.35):
            args["direction"] = rng.choice(DIRECTIONS_ODD)
            anomalies.append("direction:" + tname(args["direction"]))
        elif rng.random() < 0.45:
            args["direction"] = rng.choice(DIRECTIONS_OK)
    elif kind == "get_up":
        if rng.random() < 0.7:
            args["then_walk"] = rng.choice(FLAGS_ODD) if hit(0.2) else rng.random() < 0.5
    elif kind == "call":
        tp, tv, tan = gen_robot(rng, hit(0.35), other(robot) if robot else None)
        if tp:
            args["target"] = tv
        if tan:
            anomalies.append(tan.replace("robot:", "target:"))
        if rng.random() < 0.7:
            args["walk_together"] = rng.choice(FLAGS_ODD) if hit(0.2) else rng.random() < 0.6
    if hit(0.25):
        args.update(rng.choice(EXTRAS))
        anomalies.append("args:extra")
    if hit(0.2):
        msg.update({k: v for k, v in rng.choice(EXTRAS).items() if k not in ("action", "robot")})
        anomalies.append("msg:extra")
    if hit(0.1):
        odd = rng.choice(ARGS_ODD)
        msg["args"] = odd
        anomalies.append("args:" + tname(odd))
    elif args or rng.random() < 0.5:
        msg["args"] = args
    intent = intent_of(msg)  # read back from the finished message, so extras that the server does read are counted
    assert intent["action"] == canon_action
    intent["anomalies"] = anomalies
    return json.dumps(msg), intent


def intent_of(msg) -> dict:
    """What a message means by the tools' contract: the action, the robot, and the arguments the server reads."""
    if not isinstance(msg, dict):
        return {"action": None, "shape": "not_object", "anomalies": ["msg:not_object"]}
    action = msg.get("action") if isinstance(msg.get("action"), str) and msg.get("action") in SERVER_ACTIONS else None
    args_ok = msg.get("args") is None or isinstance(msg.get("args"), dict)
    args = msg.get("args") if isinstance(msg.get("args"), dict) else {}
    robot = canon_robot("robot" in msg, msg.get("robot"))
    tv = args.get("target")
    target = (other(robot) if robot else None) if tv is None or tv == "" else canon_robot(True, tv)
    return {"action": action, "robot": robot, "target": target if action == "call" else None, "together": bool(args.get("walk_together", True)),
            "then_walk": bool(args.get("then_walk")), "speed_ok": speed_ok(args.get("speed")), "direction_ok": direction_ok(args.get("direction")),
            "way": way_of(args.get("direction")), "args_ok": args_ok, "anomalies": [], "shape": "object"}  # fmt: skip


def reason(message: str) -> str:
    """Bucket a refusal by what it says."""
    m = str(message)
    if "The cargo beam is" in m:  # before the gate's hints: the beam, too, can be "on the ground"
        return "cargo not on the pickup rack"
    who = "callee" if "radioed" in m else "carry" if "can't join a carry" in m else "gate"
    for text, name in (
        ("on the ground", "on_the_ground"), ("already on its feet", "already_standing"),
        ("can't be interrupted", "busy"), ("gate is not loaded", "gate_unavailable"),
    ):  # fmt: skip
        if text in m:
            return f"{who}: {name}"
    for text, name in (
        ("no robot called", "unknown robot"), ("unknown action", "unknown action"), ("can't call itself", "robot called itself"),
        ("already on it", "carry already running"),
        ("past the pickup rack", "robot past the pickup rack"), ("step table", "carry step table"),
        ("must be named in text", "robot or target not text"), ("the speed must be", "speed not a finite number"),
        ("the direction must be", "direction not forward, backward or back"), ("cargo rack", "walk back: the cargo racks"),
        ("edge of the field", "walk back: the edge of the field"), ("in its way", "walk back: the other robot in the way"),
        ("is not on the ice", "walk backward: not on the ice"),
        ("A command is a JSON object", "message not an object"), ("must be a JSON object", "args not an object"),
        ("mode table", "mode table not loaded"), ("not a command a single robot", "not a single robot's command"),
    ):  # fmt: skip
        if text in m:
            return name
    return "other: " + m[:70]


def where(e: BaseException) -> str:
    tb = traceback.extract_tb(e.__traceback__)
    f = tb[-1] if tb else None
    return f"{type(e).__name__}@{Path(f.filename).name}:{f.name}" if f else type(e).__name__


# --------------------------------------------------------------------------- the checks


class Stats:
    def __init__(self):
        self.sequences = self.commands = self.ticks = self.refused = self.ignored = self.exceptions = self.resets = 0
        self.accepted = collections.Counter()
        self.reasons = collections.Counter()
        self.matrix = collections.Counter()  # (mode, gate action, "ok"/"no") for the robot the row was about
        self.physics = collections.Counter()
        self.tails = collections.Counter()  # announced tails of accepted commands seen happening
        self.reset_from = collections.Counter()
        self.mode_ticks = collections.Counter()
        self.unexpected_refusals = collections.Counter()
        self.profiles = collections.Counter()
        self.walk_ways = collections.Counter()  # accepted walks, by the direction they asked for


class Session:
    """Holds the world, sends messages and ticks, and checks every step. `dispatch` is server.run_command."""

    def __init__(self, world, dispatch, table: dict, stats: Stats | None = None):
        self.w, self.dispatch, self.table = world, dispatch, table
        self.stats = stats or Stats()
        self.pending_walk = dict.fromkeys(NAMES, False)  # an accepted "get up, then walk" still getting up
        self.together = dict.fromkeys(NAMES, False)  # called over "to walk together" and still coming
        self.where: dict = {}  # the last status, whole
        self.back_from: dict = {}  # a robot walking backward or back: (direction, how far into the racks' area, how far off the field) when that began
        self.last = self.modes()

    def modes(self) -> dict:
        s = self.w.status()
        self.where = {n: s[n] for n in NAMES}
        return {n: s[n]["mode"] for n in NAMES}

    def forget(self):
        self.pending_walk = dict.fromkeys(NAMES, False)
        self.together = dict.fromkeys(NAMES, False)
        self.back_from = {}

    def _walk_back_limits(self, after: dict, out: list):
        """What the status says about which way a walk goes, and where a walk that is not forward has got to."""
        for n in NAMES:
            st = self.where.get(n) or {}
            if "direction" not in st:  # a world that does not say which way a walk goes
                continue
            d = st["direction"]
            if (d not in DIRECTIONS) if after[n] == "walking" else (d != ""):
                out.append(("status_direction", f"{after[n]}:{str(d)[:20]}", f"{n} is {after[n]} and its status says direction {str(d)[:40]!r}"))
            if after[n] != "walking" or d not in ("backward", "back"):
                self.back_from.pop(n, None)
                continue
            try:
                x, y = float(st["x"]), float(st["y"])
            except (KeyError, TypeError, ValueError):
                continue
            began = self.back_from.get(n)
            if began is None or began[0] != d:
                self.back_from[n] = (d, rack_depth(x), off_field(x, y))
                continue
            if rack_depth(x) > began[1] + LIMIT_SLACK:
                out.append(("back_into_the_racks", d, f"{n}, walking {d}, is {rack_depth(x):.2f} m into the area of the cargo racks (x={x}); it was {began[1]:.2f} m in when that walk began"))
            if off_field(x, y) > began[2] + LIMIT_SLACK:
                out.append(("back_off_the_field", d, f"{n}, walking {d}, is {off_field(x, y):.2f} m off the field (x={x}, y={y}); it was {began[2]:.2f} m off when that walk began"))

    def _invariants(self, after: dict, out: list):
        for n in NAMES:
            if after[n] not in MODES:
                out.append(("unknown_mode", str(after[n])[:40], f"{n} is in mode {after[n]!r}"))
        if (after["alpha"] == "carrying") != (after["bravo"] == "carrying"):
            out.append(("carrying_alone", "", f"modes {after}"))
        cmd = getattr(self.w, "cmd", None)  # not part of the public face; looked at only if it is there
        if cmd is not None:
            try:
                for i, n in enumerate(NAMES):
                    if after[n] == "down" and any(abs(float(x)) > 1e-9 for x in cmd[i]):
                        out.append(("down_has_walk_command", "", f"{n} is down with command {[float(x) for x in cmd[i]]}"))
            except Exception:  # noqa: BLE001  (a world without a per-robot command array)
                pass
        self._walk_back_limits(after, out)

    def send(self, raw: str, intent: dict) -> list:
        """One message, dispatched as server.ws_handler does. Returns [(kind, signature detail, text)]."""
        out: list = []
        st = self.stats
        before = dict(self.last)
        reply, exc, ignored = None, None, False
        try:
            try:
                msg = json.loads(raw)
            except ValueError:
                ignored = True  # the server drops what is not JSON
            if not ignored:
                mid = msg.get("id") if isinstance(msg, dict) else None  # as server.ws_handler: only an object has an id
                reply = self.dispatch(msg)
                json.dumps({"type": "result", "id": mid, **reply})
        except Exception as e:  # noqa: BLE001
            exc = e
        try:
            after = self.modes()
        except Exception as e:  # noqa: BLE001
            out.append(("status_exception", where(e), repr(e)[:200]))
            after = dict(before)
        changed = {n: (before[n], after[n]) for n in NAMES if before[n] != after[n]}
        moved = ",".join(f"{b}->{a}" for b, a in sorted(changed.values()))
        a = intent.get("action")
        st.commands += 1
        ok = False
        if ignored:
            st.ignored += 1
            if changed:
                out.append(("ignored_but_changed", moved, f"not JSON, yet modes went {changed}"))
        elif exc is not None:
            st.exceptions += 1
            out.append(("exception", where(exc) + ("+mode_changed:" + moved if changed else ""), f"{exc!r}"[:300] + (f"; modes went {changed}" if changed else "")))
        else:
            good = isinstance(reply, dict) and isinstance(reply.get("ok"), bool) and isinstance(reply.get("message"), str) and reply["message"].strip() != ""
            if not good:
                out.append(("reply_shape", str(a), f"reply {str(reply)[:200]}"))
            ok = isinstance(reply, dict) and reply.get("ok") is True
            if not ok:
                st.refused += 1
                why = reason(reply.get("message", "")) if isinstance(reply, dict) else "no reply"
                st.reasons[why] += 1
                if changed:
                    c = intent.get("robot")
                    if a == "call" and c and changed == {c: ("walking", "idle")}:
                        out.append(("refused_but_changed", "call_stopped_the_walking_caller", f"reply ok=false ({why}) but {c} went walking->idle"))
                    else:
                        out.append(("refused_but_changed", f"{a}:{moved}", f"reply ok=false ({why}) but modes went {changed}"))
                self._note_refusal(a, intent, before, why)
            else:
                st.accepted[str(a)] += 1
                self._check_accepted(a, intent, before, after, changed, out)
        self._invariants(after, out)
        for n in NAMES:
            if after[n] != "getting_up":
                self.pending_walk[n] = False
            if after[n] != "coming":
                self.together[n] = False
        if ok and a == "get_up" and intent.get("robot") and after[intent["robot"]] == "getting_up":
            self.pending_walk[intent["robot"]] = bool(intent.get("then_walk"))
        if ok and a == "call" and intent.get("target") and after[intent["target"]] == "coming":
            self.together[intent["target"]] = bool(intent.get("together"))
        self.last = after
        return out

    def _note_refusal(self, a, intent: dict, before: dict, why: str):
        """Coverage, and refusals of clean commands the table allows (liveness, reported, not failed)."""
        st, T = self.stats, self.table
        r = intent.get("robot")
        if a in SINGLE and r:
            st.matrix[(before[r], a, "no")] += 1
            if T[(before[r], a)][0] and not intent.get("anomalies"):
                st.unexpected_refusals[f"{before[r]}+{a}: {why}"] += 1
        elif a == "carry":
            for n in NAMES:
                st.matrix[(before[n], "carry", "no")] += 1
            if all(T[(before[n], "carry")][0] for n in NAMES) and not intent.get("anomalies"):
                st.unexpected_refusals[f"carry with both on their feet: {why}"] += 1
        elif a == "call" and r and intent.get("target") and intent["target"] != r:
            t = intent["target"]
            if why.startswith("callee:"):  # the caller's own row was allowed; it is the called robot that cannot come
                st.matrix[(before[r], "call", "ok")] += 1
            st.matrix[(before[t], "come", "no")] += 1
            if T[(before[t], "come")][0] and not intent.get("anomalies"):
                st.unexpected_refusals[f"call to a robot that is {before[t]}: {why}"] += 1

    def _check_accepted(self, a, intent: dict, before: dict, after: dict, changed: dict, out: list):
        st, T = self.stats, self.table
        r = intent.get("robot")
        if a is None:
            out.append(("unknown_action_accepted", "", f"ok=true for a message that names no known action; modes went {changed}"))
        elif a == "status":
            if changed:
                out.append(("illegal_transition", "status", f"status changed modes {changed}"))
        elif a == "reset":
            st.resets += 1
            st.reset_from[" ".join(before[n] for n in NAMES)] += 1
            if any(after[n] != "idle" for n in NAMES):
                out.append(("reset_not_idle", "", f"after reset {after}"))
            self.forget()
        elif a in SINGLE:
            if r is None:
                out.append(("invalid_robot_accepted", a, f"ok=true for {a} on a robot that does not exist; modes went {changed}"))
                return
            if not intent.get("args_ok", True):
                out.append(("bad_argument_accepted", f"{a}:args", f"ok=true for {a} although `args` is not an object; modes went {changed}"))
            if a == "walk" and not intent.get("speed_ok", True):
                out.append(("bad_argument_accepted", "walk:speed", f"ok=true for a walk with a speed that is not a finite number; modes went {changed}"))
            if a == "walk" and not intent.get("direction_ok", True):
                out.append(("bad_argument_accepted", "walk:direction", f"ok=true for a walk with a direction that is not forward, backward or back; modes went {changed}"))
            if a == "walk":
                st.walk_ways[intent.get("way", "forward")] += 1
            allowed, nxt = T[(before[r], a)]
            st.matrix[(before[r], a, "ok")] += 1
            if not allowed:
                out.append(("accepted_against_table", f"{before[r]}+{a}", f"{r} was {before[r]}; the table refuses {a} ({nxt}); it is now {after[r]}"))
            elif after[r] != nxt:
                out.append(("illegal_transition", f"{before[r]}+{a}->{after[r]}", f"{r}: table says {before[r]}+{a} -> {nxt}, got {after[r]}"))
            o = other(r)
            if before[o] != after[o]:
                out.append(("bystander_changed", f"{a}:{before[o]}->{after[o]}", f"{a} for {r} moved {o} {before[o]}->{after[o]}"))
        elif a == "carry":
            for n in NAMES:
                allowed, nxt = T[(before[n], "carry")]
                st.matrix[(before[n], "carry", "ok")] += 1
                if not allowed:
                    out.append(("accepted_against_table", f"{before[n]}+carry", f"carry accepted with {n} {before[n]}; modes now {after}"))
                elif after[n] != nxt:
                    out.append(("illegal_transition", f"{before[n]}+carry->{after[n]}", f"{n}: table says {before[n]}+carry -> {nxt}, got {after[n]}"))
        elif a == "call":
            t = intent.get("target")
            if r is None or t is None or r == t:
                out.append(("invalid_robot_accepted", "call", f"ok=true for a call from {r} to {t}; modes went {changed}"))
                return
            if not intent.get("args_ok", True):
                out.append(("bad_argument_accepted", "call:args", f"ok=true for a call although `args` is not an object; modes went {changed}"))
            allowed, nxt = T[(before[r], "call")]
            st.matrix[(before[r], "call", "ok")] += 1
            if not allowed:
                out.append(("accepted_against_table", f"{before[r]}+call", f"caller {r} was {before[r]}"))
            if after[r] != before[r]:
                stop_ok, stop_next = T[(before[r], "stop")]
                if before[r] == "walking" and stop_ok and after[r] == stop_next and intent.get("together"):
                    st.tails["call: the walking caller was stopped first (a gated stop)"] += 1
                else:
                    out.append(("illegal_transition", f"caller:{before[r]}->{after[r]}", f"a call changed the caller {r} {before[r]}->{after[r]}"))
            allowed, nxt = T[(before[t], "come")]
            st.matrix[(before[t], "come", "ok")] += 1
            if not allowed:
                out.append(("accepted_against_table", f"{before[t]}+come", f"{t} was {before[t]} and was called over; it is now {after[t]}"))
            elif after[t] != nxt:
                out.append(("illegal_transition", f"{before[t]}+come->{after[t]}", f"{t}: table says {before[t]}+come -> {nxt}, got {after[t]}"))

    def tick(self) -> list:
        out: list = []
        st, T = self.stats, self.table
        before = dict(self.last)
        st.ticks += 1
        try:
            self.w.tick()
        except Exception as e:  # noqa: BLE001
            out.append(("tick_exception", where(e), f"{e!r}"[:300] + f" with modes {before}; the live server resets the scene when a tick fails"))
            self.w.reset()  # what sim.world.Runner does
            self.forget()
            self.last = self.modes()
            return out
        after = self.modes()
        for n in NAMES:
            b, a = before[n], after[n]
            st.mode_ticks[a] += 1
            if b == a:
                continue
            o = other(n)
            if (b, a) in PHYSICS:
                st.physics[f"{b}->{a}"] += 1
            elif (b, a) == ("getting_up", "walking") and self.pending_walk[n] and T[("idle", "walk")] == (True, "walking"):
                st.tails["get up, then walk: walking once up"] += 1
            elif (b, a) == ("coming", "walking") and self.together[n] and T[("idle", "walk")] == (True, "walking"):
                st.tails["walk together: the called robot arrived and walks"] += 1
            elif b in ("idle", "coming") and a == "walking" and before[o] == "coming" and self.together[o] and after[o] in ("walking", "down"):
                # (from `coming` too: two robots that called each other can arrive on the same tick)
                st.tails["walk together: the waiting caller walks when the other arrives"] += 1
            else:
                out.append(("tick_illegal_transition", f"{b}->{a}", f"{n} went {b}->{a} at a tick with no command; other robot {before[o]}->{after[o]}"))
        self._invariants(after, out)
        for n in NAMES:
            if after[n] != "getting_up":
                self.pending_walk[n] = False
            if after[n] != "coming":
                self.together[n] = False
        self.last = after
        return out


# --------------------------------------------------------------------------- running sequences

RESET = ('{"action": "reset"}', {"action": "reset", "robot": "alpha", "anomalies": [], "shape": "object"})


def play(sess: Session, steps: list) -> list:
    """Run steps ([("send", raw, intent) | ("tick", n)]); return [(step index, kind, detail, text)]."""
    found = []
    for i, step in enumerate(steps):
        if step[0] == "send":
            found += [(i, *v) for v in sess.send(step[1], step[2])]
        else:
            for _ in range(step[1]):
                found += [(i, *v) for v in sess.tick()]
    return found


def show_steps(steps: list) -> str:
    out = []
    for s in steps:
        if s[0] == "tick":
            out.append({"tick": s[1]})
        else:
            try:
                out.append(json.loads(s[1]))
            except ValueError:
                out.append({"raw": s[1]})
    return json.dumps(out)


def steps_from_json(text: str) -> list:
    steps = []
    for item in json.loads(text):
        if isinstance(item, dict) and set(item) == {"tick"}:
            steps.append(("tick", int(item["tick"])))
        elif isinstance(item, dict) and set(item) == {"raw"}:
            steps.append(("send", item["raw"], {"action": None, "shape": "not_json", "anomalies": ["msg:not_json"]}))
        else:
            steps.append(("send", json.dumps(item), {**intent_of(item), "anomalies": ["replayed"]}))
    return steps


class Fuzz:
    def __init__(self, world, dispatch, table, seed: int):
        self.w, self.dispatch, self.table, self.seed = world, dispatch, table, seed
        self.stats = Stats()
        self.violations: dict[str, dict] = {}  # signature -> first occurrence and a count

    def _record(self, found: list, steps: list, seq: int, partial_tick: int | None = None):
        for _i, kind, detail, text in found:
            sig = f"{kind}:{detail}" if detail else kind
            v = self.violations.get(sig)
            if v is None:
                prefix = list(steps)
                if partial_tick is not None:
                    prefix.append(("tick", partial_tick))
                self.violations[sig] = {"sig": sig, "kind": kind, "class": CLASS.get(kind, "?"), "count": 1, "seed": self.seed, "sequence": seq,
                                        "text": text, "steps": prefix, "reproduced": None}  # fmt: skip
            else:
                v["count"] += 1

    def sequence(self, seq: int, tick_budget: int):
        rng = random.Random(self.seed * 100003 + seq)
        name = PROFILE_ORDER[seq % len(PROFILE_ORDER)] if seq < len(PROFILE_ORDER) else rng.choice(PROFILE_ORDER)
        prof = PROFILES[name]
        st = self.stats
        st.sequences += 1
        st.profiles[name] += 1
        sess = Session(self.w, self.dispatch, self.table, st)
        steps: list = []
        ticks_left = min(prof["cap"], tick_budget)

        def send(raw, intent):
            steps.append(("send", raw, intent))
            self._record([(0, *v) for v in sess.send(raw, intent)], steps, seq)

        def ticks(n):
            nonlocal ticks_left
            n = min(n, ticks_left)
            for j in range(n):
                found = sess.tick()
                if found:
                    self._record([(0, *v) for v in found], steps, seq, partial_tick=j + 1)
            if n:
                steps.append(("tick", n))
            ticks_left -= n

        send(*RESET)
        ticks(rng.randint(0, 60))
        for _ in range(rng.randint(*prof["cmds"])):
            raw, intent = make_message(rng, sess.last, prof)
            burst = rng.choice([2, 3, 5, 10, 50]) if rng.random() < 0.06 else 1
            for _b in range(burst):
                send(raw, intent)
                if burst > 1 and rng.random() < 0.3:
                    ticks(1)
            pick = rng.uniform(0, 100)
            for pct, lo, hi in prof["gaps"]:
                if pick < pct:
                    ticks(rng.randint(lo, hi))
                    break
                pick -= pct
            if ticks_left <= 0:
                break
        ticks(min(ticks_left, rng.randint(0, 400)))  # let whatever was started play out for a while

    def replay(self, steps: list) -> set:
        sess = Session(self.w, self.dispatch, self.table)
        self.w.reset()
        sess.last = sess.modes()
        return {f"{kind}:{detail}" if detail else kind for _i, kind, detail, _t in play(sess, steps)}

    def shrink(self, budget_s: float):
        """For each kind of violation, the smallest prefix (from a reset) found to reproduce it, by replaying."""
        t_end = time.perf_counter() + budget_s
        for v in sorted(self.violations.values(), key=lambda v: sum(s[1] for s in v["steps"] if s[0] == "tick")):
            if time.perf_counter() > t_end:
                break
            sig, steps = v["sig"], v["steps"]

            def cost(c):
                return sum(s[1] for s in c if s[0] == "tick")

            if cost(steps) > 9000:
                continue
            v["reproduced"] = sig in self.replay(steps)
            if not v["reproduced"]:
                continue
            best = steps
            sends = [x for x in steps[:-1] if x[0] == "send"]
            # the cheap guesses first: the last step alone, the last few, every message with none of the waiting
            for cand in ([steps[-1]], steps[-2:], steps[-3:], sends[-1:] + [steps[-1]], sends[-2:] + [steps[-1]], sends + [steps[-1]]):
                if len(cand) < len(best) and time.perf_counter() < t_end and sig in self.replay(cand):
                    best = cand
                    break
            chunk = max(1, (len(best) - 1) // 2)
            while chunk >= 1 and time.perf_counter() < t_end:  # then drop runs of steps, halving the run, always keeping the last
                i = 0
                while i < len(best) - 1 and time.perf_counter() < t_end:
                    cand = best[:i] + best[min(i + chunk, len(best) - 1) :]
                    if sig in self.replay(cand):
                        best = cand
                    else:
                        i += chunk
                chunk //= 2
            for i in range(len(best)):  # and shorten the waits
                while best[i][0] == "tick" and best[i][1] > 1 and time.perf_counter() < t_end:
                    cand = best[:i] + [("tick", best[i][1] // 2)] + best[i + 1 :]
                    if sig not in self.replay(cand):
                        break
                    best = cand
            v["steps"] = best
            v["shrunk"] = True

    def summary(self, wall: float) -> dict:
        st = self.stats
        return {
            "seed": self.seed, "starts": os.environ.get("VOICE_G1_STARTS", "default"), "sequences": st.sequences, "commands": st.commands, "ticks": st.ticks,
            "wall_s": round(wall, 1), "accepted": dict(st.accepted), "refused": st.refused, "ignored_not_json": st.ignored, "exceptions": st.exceptions,
            "resets": st.resets, "reasons": dict(st.reasons), "matrix": {f"{m} {a} {o}": n for (m, a, o), n in st.matrix.items()},
            "physics": dict(st.physics), "tails": dict(st.tails), "reset_from": dict(st.reset_from), "mode_ticks": dict(st.mode_ticks),
            "unexpected_refusals": dict(st.unexpected_refusals), "profiles": dict(st.profiles), "walk_ways": dict(st.walk_ways),
            "violations": [
                {k: (show_steps(v["steps"]) if k == "steps" else v[k]) for k in ("sig", "kind", "class", "count", "seed", "sequence", "text", "steps", "reproduced")}
                | {"n_steps": len(v["steps"]), "shrunk": bool(v.get("shrunk"))}
                for v in self.violations.values()
            ],
        }  # fmt: skip


# --------------------------------------------------------------------------- reporting


def add(into: dict, more: dict):
    for k, v in more.items():
        into[k] = into.get(k, 0) + v


def report(summaries: list[dict]) -> tuple[int, bool]:
    """Print the totals of one or several seeds. Returns (distinct violations, whether some action or mode was never reached)."""
    tot: dict = {k: 0 for k in ("sequences", "commands", "ticks", "refused", "ignored_not_json", "exceptions", "resets")}
    maps: dict = {k: {} for k in ("accepted", "reasons", "matrix", "physics", "tails", "reset_from", "mode_ticks", "unexpected_refusals", "profiles", "walk_ways")}
    viol: dict[str, dict] = {}
    for s in summaries:
        for k in tot:
            tot[k] += s[k]
        for k in maps:
            add(maps[k], s.get(k, {}))  # (a summary from before there was a direction has no walk_ways)
        for v in s["violations"]:
            g = viol.setdefault(v["sig"], {**v, "count": 0, "seeds": []})
            g["count"] += v["count"]
            g["seeds"].append(v["seed"])
            if v["reproduced"] and (not g["reproduced"] or v["n_steps"] < g["n_steps"]):
                g.update({k: v[k] for k in ("seed", "sequence", "text", "steps", "n_steps", "reproduced", "shrunk")})
    seeds = sorted(s["seed"] for s in summaries)
    print(f"\n===== gate fuzz: {len(seeds)} seed(s) {seeds[0]}..{seeds[-1]}" if seeds else "\n===== gate fuzz: no seeds")
    rack = [s["seed"] for s in summaries if s["starts"] != "default"]
    print(f"starts: default for {len(seeds) - len(rack)} seed(s); beside the pickup rack (VOICE_G1_STARTS) for {rack}")
    print(f"sequences {tot['sequences']}  messages {tot['commands']}  ticks {tot['ticks']} ({tot['ticks'] / 50:.0f} s of simulation)")
    acc = sum(maps["accepted"].values())
    print(f"accepted {acc}  refused {tot['refused']}  dropped as not JSON {tot['ignored_not_json']}  exceptions {tot['exceptions']}  resets accepted {tot['resets']}")
    print("accepted by action: " + ", ".join(f"{k} {v}" for k, v in sorted(maps["accepted"].items())))
    print("accepted walks by direction: " + (", ".join(f"{k} {v}" for k, v in sorted(maps["walk_ways"].items())) or "not recorded"))
    print("sequence profiles: " + ", ".join(f"{k} {v}" for k, v in sorted(maps["profiles"].items())))
    print("refusals by reason:")
    for k, v in sorted(maps["reasons"].items(), key=lambda kv: -kv[1])[:30]:
        print(f"  {v:8d}  {k}")
    print("coverage, accepted/refused per table row (mode of the robot the row is about; '.' = the row never came up):")
    print("  " + " " * 11 + "".join(f"{a:>14}" for a in GATE_ACTIONS))
    holes = []
    for m in MODES:
        cells = []
        for a in GATE_ACTIONS:
            ok, no = maps["matrix"].get(f"{m} {a} ok", 0), maps["matrix"].get(f"{m} {a} no", 0)
            cells.append(f"{(str(ok) + '/' + str(no)) if ok or no else '.':>14}")
            if not ok and not no:
                holes.append(f"{m}+{a}")
        print(f"  {m:<11}" + "".join(cells))
    print("  rows never exercised: " + (", ".join(holes) if holes else "none"))
    print("ticks spent in each mode (robot-ticks): " + ", ".join(f"{m} {maps['mode_ticks'].get(m, 0)}" for m in MODES))
    print("mode changes at ticks, physics: " + (", ".join(f"{k} {v}" for k, v in sorted(maps["physics"].items())) or "none"))
    print("mode changes that are the announced tail of an accepted command:")
    for k, v in sorted(maps["tails"].items()):
        print(f"  {v:8d}  {k}")
    print("resets accepted, by the modes (alpha bravo) they wiped: " + (", ".join(f"[{k}] {v}" for k, v in sorted(maps["reset_from"].items(), key=lambda kv: -kv[1])) or "none"))
    if maps["unexpected_refusals"]:
        print("well-formed commands refused although the table allows the row (reported, not failed):")
        for k, v in sorted(maps["unexpected_refusals"].items(), key=lambda kv: -kv[1])[:25]:
            print(f"  {v:8d}  {k}")
    missing = [a for a in SERVER_ACTIONS if not maps["accepted"].get(a)] + [m for m in MODES if not maps["mode_ticks"].get(m)]
    if missing:
        print("COVERAGE GAP: never accepted / never visited: " + ", ".join(missing))
    by_class = collections.Counter(v["class"] for v in viol.values())
    print(f"\nVIOLATIONS: {len(viol)} distinct  (GATE {by_class.get('GATE', 0)}, CONTRACT {by_class.get('CONTRACT', 0)}, ROBUST {by_class.get('ROBUST', 0)}, LIMIT {by_class.get('LIMIT', 0)})")
    for v in sorted(viol.values(), key=lambda v: (v["class"], v["sig"])):
        print(f"\n  [{v['class']}] {v['sig']}")
        print(f"    seen {v['count']} time(s) in seed(s) {sorted(set(v['seeds']))}; first in seed {v['seed']} sequence {v['sequence']}")
        print(f"    {v['text']}")
        state = "replayed from a reset and reproduced" if v["reproduced"] else "NOT reproduced on replay from a reset" if v["reproduced"] is False else "not replayed (budget)"
        print(f"    reproducer ({v['n_steps']} step(s), {state}{', shrunk' if v.get('shrunk') else ''}), seed {v['seed']}:")
        text = v["steps"]
        print("    " + (text if len(text) <= 3000 else text[:3000] + f" ... [{len(text)} characters]"))
    return len(viol), bool(missing)


# --------------------------------------------------------------------------- a stand-in world, to test the checks


class ModelWorld:
    """A few lines that behave like the simulator's public face, with a switchable defect.
    Used only by --selftest, to show that each check fires when the thing it guards is broken."""

    def __init__(self, table: dict, bug: str = ""):
        self.table, self.bug = table, bug
        self.reset()

    def reset(self):
        self.mode = dict.fromkeys(NAMES, "idle")
        self.timer = dict.fromkeys(NAMES, 0)
        self.then_walk = dict.fromkeys(NAMES, False)
        self.leader: dict = dict.fromkeys(NAMES, None)
        self.x = dict.fromkeys(NAMES, 8.0)  # just before the area of the cargo racks
        self.way = dict.fromkeys(NAMES, "forward")

    def status(self) -> dict:
        out = {n: {"mode": self.mode[n], "x": self.x[n], "y": 0.0, "yaw_deg": 0, "on_ice": False, "upright": self.mode[n] != "down"} for n in NAMES}
        if self.bug in ("backs_into_racks", "direction_left_set"):  # only then does the model say which way a walk goes
            for n in NAMES:
                out[n]["direction"] = self.way[n] if self.mode[n] == "walking" or self.bug == "direction_left_set" else ""
        return out

    def describe(self) -> str:
        return "" if self.bug == "empty_message" else "Alpha and Bravo are in a model."

    def _decide(self, mode: str, action: str):
        if self.bug == "down_walks" and (mode, action) == ("down", "walk"):
            return True, "walking"
        if self.bug == "wrong_next" and (mode, action) == ("idle", "fall"):
            return True, "down"
        return self.table[(mode, action)]

    def _name(self, robot):
        name = robot.strip().lower() if isinstance(robot, str) else ""
        return name if name in NAMES else None

    def command(self, robot, action, **kw) -> dict:
        n = self._name(robot)
        if n is None:
            return {"ok": False, "message": "no robot called that"}
        if self.bug == "raises" and action == "walk" and isinstance(kw.get("speed"), str):
            raise ValueError("could not convert string to float")
        allowed, nxt = self._decide(self.mode[n], action)
        if not allowed:
            if self.bug == "refusal_moves" and action == "stop" and self.mode[n] == "down":
                self.mode[n] = "idle"
            return {"ok": False, "message": f"{n} can't {action} while {self.mode[n]}"}
        if action == "walk" and not speed_ok(kw.get("speed")) and self.bug != "any_speed":
            return {"ok": False, "message": f"{n} was not told to walk: the speed must be a number"}
        if action == "walk" and not direction_ok(kw.get("direction")) and self.bug != "any_direction":
            return {"ok": False, "message": f"{n} was not told to walk: the direction must be 'forward', 'backward' or 'back'"}
        if action == "walk":
            way = kw.get("direction")
            self.way[n] = way.strip().lower() if isinstance(way, str) and way.strip().lower() in DIRECTIONS else "forward"
        if action == "call":
            # as the world: a walking caller stops first (a gated stop), if it was asked to and the call goes through
            stops = bool(kw.get("stop_first")) and self.mode[n] == "walking" and self._decide("walking", "stop")[0]
            if stops and self.bug == "refused_call_stops":
                self.mode[n] = nxt = self._decide("walking", "stop")[1]  # the defect: stopped before the call is known to go through
            t = self._name(kw.get("target"))
            if t is None or t == n:
                return {"ok": False, "message": "no robot called that"}
            ok, to = self._decide(self.mode[t], "come")
            if not ok:
                return {"ok": False, "message": f"{n} radioed {t}, but it can't come"}
            if stops:
                nxt = self._decide("walking", "stop")[1]
            self.mode[t], self.timer[t] = to, 0
            self.leader[t] = n if kw.get("then_walk_together") else None
            if self.bug == "bystander" and nxt == "idle":
                nxt = "walking"  # the defect: a call sets the caller walking
        if action == "get_up":
            self.then_walk[n] = bool(kw.get("then_walk"))
        self.mode[n], self.timer[n] = nxt, 0
        return {"ok": True, "message": f"{n} {action}"}

    def carry(self) -> dict:
        verdicts = [self._decide(self.mode[n], "carry") for n in NAMES]
        if not all(v[0] for v in verdicts):
            return {"ok": False, "message": "a robot can't join a carry"}
        for n, v in zip(NAMES, verdicts):
            if self.bug == "carry_alone" and n == "bravo":
                continue
            self.mode[n], self.timer[n] = v[1], 0
        return {"ok": True, "message": "carrying"}

    def tick(self):
        for n in NAMES:
            self.timer[n] += 1
            m, t = self.mode[n], self.timer[n]
            if m == "falling" and t > 5:
                self.mode[n] = "down"
            elif m == "getting_up" and t > 8:
                self.mode[n] = "idle"
                if self.then_walk[n]:
                    self.then_walk[n] = False
                    self.command(n, "walk")
            elif m == "coming" and t > 12:
                self.mode[n] = "idle"
                k, self.leader[n] = self.leader[n], None
                if k and self.mode[k] in ("idle", "walking"):
                    self.mode[k] = self.mode[n] = "walking"
            elif m == "carrying" and t > 40:
                self.mode[n] = "idle"
            elif m == "walking" and t > 60:
                self.mode[n] = "idle"
            elif m == "walking" and self.bug == "backs_into_racks" and self.way[n] != "forward":
                self.x[n] += 0.05  # the defect: it backs straight on, into the racks
            elif m == "down" and self.bug == "tick_stands_up" and t > 20:
                self.mode[n] = "idle"


def selftest(table: dict) -> int:
    """Run the fuzz against the model world, clean and with each defect; every defect must be caught."""
    import server  # the real dispatch, pointed at the model world

    want = {
        "": None, "down_walks": "accepted_against_table", "wrong_next": "illegal_transition", "refusal_moves": "refused_but_changed",
        "carry_alone": "carrying_alone", "empty_message": "reply_shape", "tick_stands_up": "tick_illegal_transition", "bystander": "illegal_transition",
        "raises": "exception", "refused_call_stops": "refused_but_changed", "any_speed": "bad_argument_accepted",
        "any_direction": "bad_argument_accepted", "backs_into_racks": "back_into_the_racks", "direction_left_set": "status_direction",
    }  # fmt: skip
    real = server.world
    bad = 0
    try:
        for bug, kind in want.items():
            server.world = ModelWorld(table, bug)
            fz = Fuzz(server.world, server.run_command, table, seed=401)
            for seq in range(30):
                fz.sequence(seq, 10**9)
            # Nothing is set aside: the dispatch is the real server.run_command, and with a sound model
            # behind it the fuzz must find nothing at all, of the model's or of the server's. (When this
            # was written the server raised on wrong-typed arguments and a refused call had stopped the
            # walking caller, and those two had to be excepted here. Both are closed.)
            own = {v["kind"] for v in fz.violations.values()}
            ok = (not own) if kind is None else (kind in own)
            bad += not ok
            if not ok:
                for v in fz.violations.values():
                    print(f"       {v['sig']}  x{v['count']}: {v['text'][:200]}")
            print(("PASS " if ok else "FAIL ") + f"selftest: defect {bug or '(none)'!r} -> " + (f"expected {kind}; " if kind else "expected nothing at all; ")
                  + f"found {sorted(own) or 'nothing'} in {fz.stats.commands} messages, {fz.stats.ticks} ticks", flush=True)  # fmt: skip
    finally:
        server.world = real
    return bad


# --------------------------------------------------------------------------- main


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--aggregate":
        summaries = []
        for path in argv[1:]:
            for line in Path(path).read_text(errors="replace").splitlines():
                if line.startswith("FUZZ_SUMMARY "):
                    summaries.append(json.loads(line[len("FUZZ_SUMMARY ") :]))
        if not summaries:
            print("no FUZZ_SUMMARY lines found")
            return 2
        n, gap = report(summaries)
        print(f"\nRESULT gate fuzz, {len(summaries)} seed(s): " + ("no violations" if not n else f"{n} distinct violation(s), see above") + ("; COVERAGE GAP" if gap else ""))
        return 1 if n else 2 if gap else 0

    sys.path.insert(0, str(ROOT))
    table = load_table()
    if argv and argv[0] == "--selftest":
        bad = selftest(table)
        print("RESULT selftest: " + ("every defect was caught" if not bad else f"{bad} defect(s) NOT caught"))
        return 1 if bad else 0

    seed = int(argv[0]) if argv else 401
    import server  # builds the server's own world on import
    from sim.world import World

    t0 = time.perf_counter()
    w = World(seed=seed)
    server.world = w  # the dispatch under test, on a world built with this seed
    for _ in range(25):
        w.tick()
    r = server.run_command({"action": "walk", "robot": "alpha"})
    if not r.get("ok"):  # a gate that failed closed would make every check pass for nothing
        print(f"FAIL the world refuses a plain walk from the start ({r.get('message')}); nothing to fuzz")
        return 2
    print(f"seed {seed}: world built in {time.perf_counter() - t0:.1f} s; starts {os.environ.get('VOICE_G1_STARTS', 'default')}", flush=True)
    fz = Fuzz(w, server.run_command, table, seed)

    if os.environ.get("FUZZ_REPLAY"):
        text = os.environ["FUZZ_REPLAY"]
        steps = steps_from_json(Path(text).read_text() if not text.lstrip().startswith("[") else text)
        sess = Session(w, server.run_command, table)
        w.reset()
        sess.last = sess.modes()
        found = play(sess, steps)
        for i, kind, detail, textv in found:
            print(f"VIOLATION at step {i}: [{CLASS.get(kind, '?')}] {kind}:{detail}  {textv}")
        print(f"RESULT replay of {len(steps)} step(s): {len(found)} violation(s); modes now {sess.last}")
        return 1 if found else 0

    tick_budget = int(os.environ.get("FUZZ_TICKS", "60000"))
    wall_budget = float(os.environ.get("FUZZ_WALL", "600"))
    max_seqs = int(os.environ.get("FUZZ_SEQS", "400"))
    t1 = time.perf_counter()
    seq = 0
    while seq < max_seqs and fz.stats.ticks < tick_budget and time.perf_counter() - t1 < wall_budget:
        fz.sequence(seq, tick_budget - fz.stats.ticks)
        seq += 1
        if seq % 5 == 0:
            el = time.perf_counter() - t1
            print(f"  seed {seed}: {seq} sequences, {fz.stats.commands} messages, {fz.stats.ticks} ticks in {el:.0f} s ({fz.stats.ticks / max(el, 1e-9):.0f} ticks/s), {len(fz.violations)} kinds of violation", flush=True)
    wall = time.perf_counter() - t1
    fz.shrink(float(os.environ.get("FUZZ_SHRINK_S", "120")))
    s = fz.summary(wall)
    n, gap = report([s])
    print("FUZZ_SUMMARY " + json.dumps(s))
    print(f"\nRESULT seed {seed}: " + ("no violations" if not n else f"{n} distinct violation(s)") + f" in {s['sequences']} sequences, {s['commands']} messages, {s['ticks']} ticks, {wall:.0f} s")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
