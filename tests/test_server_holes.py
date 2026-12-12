"""Regression tests for the holes found between a client's message and a robot's mode.

    python -m tests.test_server_holes        (in the cloud: AUDIT=1 cloud/fuzz.sh, or cloud/sim_test.sh
                                              with TESTS=tests.test_server_holes; it needs the simulator)

The claim under test is "the language model cannot talk a robot into an illegal move, and
a refused command changes nothing". The red team (tests/test_gate_fuzz.py, tests/test_agent_paths.py)
found four ways it did not hold. Each has a named test here, on the real simulator, through
server.run_command and server.ws_handler as a client reaches them:

  hole 1  wrong-typed arguments raised out of the dispatch and ended the client's connection
  hole 2  one message left a robot half-commanded; the next tick raised; the tick loop
          (sim.world.Runner) answered by resetting the whole scene, gate unasked
  hole 3  a call that was refused had already stopped the walking caller
  hole 4  walking together started without the gate being asked. Every mode change now comes
          from the mode table of gate/fleet.bend, so this is tested as that: with a table that
          changes nothing in its place no command and no arrival changes a mode, and with the
          real table recorded every mode change is a row of it. The same checks are then run
          on a planted hand-written mode change, which they must catch.

and three smaller ones: "carry" and "come" given to one robot, a caller named "Alpha", and
requests that were well formed all along, which must be answered as they always were.

The walk's `direction` (forward, backward, back) came later and has the tests named back_:
a direction that is not one of the three is refused like any other bad argument and moves
nothing, each direction is answered in its own words, and a client that sends no direction
walks forward as it always did.

Lines are PASS or FAIL, each beginning with its test's name. Exit status 1 if anything failed.
Only what was already there before the holes were closed is used (World.fleet, World.doing,
World.seq, World._walk_together for the planted defect), so the same file runs on the code
as it was found, where it fails, and on the code as it is.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

NAMES = ("alpha", "bravo")
FAILS: list[str] = []
PASSES = 0
NAME = ""  # the test that is running


def check(cond: bool, what: str) -> bool:
    global PASSES
    print(("PASS " if cond else "FAIL ") + f"{NAME}: {what}", flush=True)
    if cond:
        PASSES += 1
    else:
        FAILS.append(f"{NAME}: {what}")
    return cond


def modes(w) -> dict:
    s = w.status()
    return {n: s[n]["mode"] for n in NAMES}


def run(w, ticks: int) -> str:
    """Tick; '' if every tick ran, else what the first one that did not raised."""
    for i in range(ticks):
        try:
            w.tick()
        except Exception as e:  # noqa: BLE001
            return f"tick {i + 1} raised {type(e).__name__}: {e}"[:160]
    return ""


def attempt(server, msg) -> tuple[dict | None, str]:
    try:
        return server.run_command(msg), ""
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"[:160]


def fresh(server, w):
    server.run_command({"action": "reset"})
    run(w, 25)


def refusal(reply) -> bool:
    return isinstance(reply, dict) and reply.get("ok") is False and isinstance(reply.get("message"), str) and reply["message"].strip() != ""


def new_events(w, seq: int) -> list[str]:
    return [e["text"] for e in w.events if e["seq"] > seq]


def bring_down(server, w, robot: str) -> bool:
    """Shove `robot` until it is down (it sometimes catches itself)."""
    for _ in range(4):
        server.run_command({"action": "fall", "robot": robot})
        for _ in range(250):
            w.tick()
            if modes(w)[robot] != "falling":
                break
        if modes(w)[robot] == "down":
            return True
    return False


class FakeSocket:
    """Enough of a WebSocket for server.ws_handler: yields the given texts, collects what is sent back."""

    def __init__(self, texts: list[str]):
        self.texts, self.sent = texts, []

    async def send(self, data):
        self.sent.append(data)

    def __aiter__(self):
        return self._each()

    async def _each(self):
        for t in self.texts:
            yield t


def through_handler(server, texts: list[str]) -> tuple[list, str]:
    """Send texts down server.ws_handler itself. -> (the result messages it sent back, how it ended if it raised)"""
    sock = FakeSocket(texts)
    err = ""
    try:
        asyncio.run(server.ws_handler(sock))
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"[:120]
    results = [m for m in (json.loads(s) for s in sock.sent if isinstance(s, str)) if m.get("type") == "result"]
    return results, err


# --------------------------------------------------------------------------- hole 1

BIG = "1" + "0" * 400  # an integer of 401 digits
WRONG_TYPED = [
    # as JSON text, the way a client sends it: (what, text)
    ("walk, robot 7", '{"action": "walk", "robot": 7}'),
    ("stop, robot 2.5", '{"action": "stop", "robot": 2.5}'),
    ("fall, robot true", '{"action": "fall", "robot": true}'),
    ("walk, robot ['alpha', 'bravo']", '{"action": "walk", "robot": ["alpha", "bravo"]}'),
    ("get_up, robot {'name': 'alpha'}", '{"action": "get_up", "robot": {"name": "alpha"}}'),
    ("walk, speed 'fast'", '{"action": "walk", "robot": "alpha", "args": {"speed": "fast"}}'),
    ("walk, speed [0.5]", '{"action": "walk", "robot": "alpha", "args": {"speed": [0.5]}}'),
    ("walk, speed {'v': 0.5}", '{"action": "walk", "robot": "alpha", "args": {"speed": {"v": 0.5}}}'),
    ("walk, speed an integer of 401 digits", '{"action": "walk", "robot": "alpha", "args": {"speed": ' + BIG + "}}"),
    ("walk, speed NaN", '{"action": "walk", "robot": "alpha", "args": {"speed": NaN}}'),
    ("walk, speed Infinity", '{"action": "walk", "robot": "alpha", "args": {"speed": Infinity}}'),
    ("walk, speed 1e999", '{"action": "walk", "robot": "alpha", "args": {"speed": 1e999}}'),
    ("walk, speed true", '{"action": "walk", "robot": "alpha", "args": {"speed": true}}'),
    ("walk, direction 5", '{"action": "walk", "robot": "alpha", "args": {"direction": 5}}'),
    ("walk, direction true", '{"action": "walk", "robot": "alpha", "args": {"direction": true}}'),
    ("walk, direction false", '{"action": "walk", "robot": "alpha", "args": {"direction": false}}'),
    ("walk, direction ['back']", '{"action": "walk", "robot": "alpha", "args": {"direction": ["back"]}}'),
    ("walk, direction {'way': 'back'}", '{"action": "walk", "robot": "alpha", "args": {"direction": {"way": "back"}}}'),
    ("walk, direction NaN", '{"action": "walk", "robot": "alpha", "args": {"direction": NaN}}'),
    ("walk, direction 'backward' with speed 'fast'", '{"action": "walk", "robot": "alpha", "args": {"direction": "backward", "speed": "fast"}}'),
    ("call, target 7", '{"action": "call", "robot": "alpha", "args": {"target": 7}}'),
    ("call, target ['bravo']", '{"action": "call", "robot": "alpha", "args": {"target": ["bravo"]}}'),
    ("call, caller {'name': 'alpha'}", '{"action": "call", "robot": {"name": "alpha"}, "args": {"target": "bravo"}}'),
    ("call, caller ['alpha']", '{"action": "call", "robot": ["alpha"], "args": {"target": "bravo"}}'),
    ("walk, args 'fast'", '{"action": "walk", "robot": "alpha", "args": "fast"}'),
    ("walk, args ['on_ice']", '{"action": "walk", "robot": "alpha", "args": ["on_ice"]}'),
    ("a message that is [true]", "[true]"),
    ("a message that is ['walk', 'alpha']", '["walk", "alpha"]'),
    ("a message that is the text 'walk'", '"walk"'),
    ("a message that is 5", "5"),
    ("a message that is null", "null"),
    ("an action that is a list", '{"action": ["walk"], "robot": "alpha"}'),
    ("an action that is an object", '{"action": {"a": "walk"}, "robot": "alpha"}'),
]


def hole1_wrong_typed_arguments_are_refused(server, w):
    """Each must be answered {ok: false, message}, change no mode, add no event, and leave the next tick running."""
    fresh(server, w)
    bad = []
    for what, text in WRONG_TYPED:
        before, seq = modes(w), w.seq
        reply, err = attempt(server, json.loads(text))
        tick = run(w, 1)
        ok = refusal(reply) and modes(w) == before and not new_events(w, seq) and not tick
        if not ok:
            got = f"the dispatch raised {err}" if reply is None else f"answered {str(reply)[:110]}"
            bad.append(f"{what}: {got}" + (f"; modes {before} -> {modes(w)}" if modes(w) != before else "") + (f"; {tick}" if tick else ""))
            fresh(server, w)
    check(not bad, f"{len(WRONG_TYPED)} messages with an argument of the wrong type are each refused, with a message, and move nothing"
          + ("" if not bad else f". {len(bad)} were not: " + " | ".join(bad)))  # fmt: skip


def hole1_connection_survives_a_bad_message(server, w):
    """Through server.ws_handler itself: every message that is JSON is answered, and none ends the connection."""
    fresh(server, w)
    texts = [
        json.dumps({"id": 1, "action": "status"}),
        json.dumps({"id": 2, "action": "walk", "robot": 7}),
        "[true]",
        json.dumps({"id": 4, "action": "walk", "robot": "alpha", "args": {"speed": "fast"}}),
        "{bad",  # not JSON: dropped, as it always was
        json.dumps({"id": 5, "action": "status"}),
    ]
    results, err = through_handler(server, texts)
    ids = [m.get("id") for m in results]
    check(ids == [1, 2, None, 4, 5] and not err and [m.get("ok") for m in results] == [True, False, False, False, True],
          f"six messages, three of them bad and one not JSON: the five that are JSON are answered in order (ids {ids}, ok {[m.get('ok') for m in results]})"
          + (f"; the handler ended with {err}, which closes the client's connection" if err else ""))  # fmt: skip

    # The last line of defence, on its own: a dispatch that raises (planted here) is answered, not fatal.
    real = server.run_command

    def planted(msg):
        if isinstance(msg, dict) and msg.get("id") == 2:
            raise RuntimeError("planted by the test")
        return real(msg)

    server.run_command = planted
    try:
        results, err = through_handler(server, [json.dumps({"id": i, "action": "status"}) for i in (1, 2, 3)])
    finally:
        server.run_command = real
    ids = [m.get("id") for m in results]
    check(ids == [1, 2, 3] and not err and [m.get("ok") for m in results] == [True, False, True],
          f"a dispatch that raises on the second of three messages (planted): all three are answered, the second as a failure (ids {ids}, ok {[m.get('ok') for m in results]})"
          + (f"; the handler ended with {err}" if err else ""))  # fmt: skip


# --------------------------------------------------------------------------- hole 2


def hole2_bad_speed_cannot_break_the_next_tick(server, w):
    """call alpha -> bravo, then walk for Bravo with speed 'fast': Bravo must still be coming to Alpha, and the ticks must run."""
    from sim.world import Runner

    fresh(server, w)
    server.run_command({"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": False}})
    run(w, 10)
    before, seq = modes(w), w.seq
    reply, err = attempt(server, {"action": "walk", "robot": "bravo", "args": {"speed": "fast"}})
    check(refusal(reply) and modes(w) == before == {"alpha": "idle", "bravo": "coming"},
          f"Bravo coming, then walk for Bravo with speed 'fast': refused, Bravo still coming ({'the dispatch raised ' + err if reply is None else str(reply)[:120]}; modes {modes(w)})")  # fmt: skip
    tick = run(w, 50)
    check(not tick, "and the next 50 ticks run" + (f". Instead {tick}" if tick else ""))
    runner = Runner(w)
    runner.start()
    time.sleep(1.0)
    runner.running = False
    runner.join(10)
    events = new_events(w, seq)
    check(not any("reset" in t.lower() for t in events) and modes(w)["bravo"] == "coming",
          f"and a second of the server's own tick loop (sim.world.Runner) on that state does not reset the scene: Bravo is still coming (modes {modes(w)}; events since: {events})")  # fmt: skip


def hole2_no_fuzzed_speed_reaches_the_reset(server, w):
    """Every speed the fuzz sends, for a robot that is coming: answered, and the tick after it runs."""
    from tests.test_gate_fuzz import SPEEDS_ODD

    fresh(server, w)
    seq, bad = w.seq, []
    for speed in SPEEDS_ODD:
        server.run_command({"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": False}})
        text = json.dumps({"action": "walk", "robot": "bravo", "args": {"speed": speed}})
        reply, err = attempt(server, json.loads(text))
        tick = run(w, 2)
        if reply is None or tick:
            bad.append(f"speed {text[text.index('speed') + 8 : -2][:24]}: " + (f"the dispatch raised {err}" if reply is None else "") + (f" {tick}" if tick else ""))
            fresh(server, w)
    check(not bad, f"{len(SPEEDS_ODD)} odd speeds for a robot that is coming: every one answered, every tick after ran" + ("" if not bad else f". {len(bad)} did not: " + " | ".join(bad)))
    check(not any("reset" in t.lower() for t in new_events(w, seq)) or bool(bad), "and the scene was never reset on the way")


def hole2_last_resort_reset_is_loud(server, w):
    """If a tick does raise (planted here), the Runner still resets the scene, and now says so in an event the page shows."""
    from sim.world import Runner

    fresh(server, w)
    seq, real, count = w.seq, w.tick, {"n": 0}

    def tick():
        count["n"] += 1
        if count["n"] == 3:
            raise RuntimeError("planted by the test")
        real()

    w.tick = tick
    try:
        runner = Runner(w)
        runner.start()
        time.sleep(1.0)
        runner.running = False
        runner.join(10)
    finally:
        del w.tick
    events = new_events(w, seq)
    # web/index.html shows a simulator event only if its NOTABLE pattern matches; "called off" is one of its words
    said = [t for t in events if "error" in t.lower() and "reset" in t.lower() and "called off" in t]
    check(count["n"] > 3 and "Scene reset." in events and bool(said) and set(modes(w).values()) == {"idle"},
          f"a tick that raises (planted): the tick loop goes on ({count['n']} ticks), the scene is reset, and an event says why in words the page shows (events: {events})")  # fmt: skip


# --------------------------------------------------------------------------- hole 3

CALL_TOGETHER = {"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": True}}


def hole3_refused_call_leaves_the_caller_walking(server, w):
    fresh(server, w)
    if not check(bring_down(server, w, "bravo"), f"set-up: Bravo down ({modes(w)})"):
        return
    server.run_command({"action": "walk", "robot": "alpha"})
    run(w, 25)
    before, seq = modes(w), w.seq
    reply, err = attempt(server, CALL_TOGETHER)
    check(before == {"alpha": "walking", "bravo": "down"} and refusal(reply) and modes(w) == before and not new_events(w, seq),
          f"Alpha walking, Bravo down, call alpha -> bravo to walk together: refused, and nothing changed (modes {before} -> {modes(w)}; events {new_events(w, seq)}; "
          f"reply {reply if reply is not None else err})")  # fmt: skip
    check(refusal(reply) and reply["message"].startswith("Alpha radioed Bravo, but Bravo is down and can't come."), f"and the reply is the refusal alone: {None if reply is None else reply.get('message')!r}")


def hole3_accepted_call_still_stops_the_caller_first(server, w):
    """What must NOT change: the reply's words, the order of the events, and that the stop is a gated stop of its own."""
    fresh(server, w)
    server.run_command({"action": "walk", "robot": "alpha"})
    run(w, 25)
    before, seq = modes(w), w.seq
    reply, err = attempt(server, CALL_TOGETHER)
    want = ["Alpha stopped.", "Bravo: copy, on my way to Alpha.", "Alpha called Bravo. Bravo is on its way. Then they'll walk together."]
    check(before == {"alpha": "walking", "bravo": "idle"} and modes(w) == {"alpha": "idle", "bravo": "coming"} and new_events(w, seq) == want
          and isinstance(reply, dict) and reply.get("ok") is True and reply.get("message") == " ".join([want[0], want[2]]),
          f"Alpha walking, Bravo idle, the same call: accepted, Alpha stops and waits, Bravo comes; events in the old order {new_events(w, seq)}; reply {reply if reply is not None else err}")  # fmt: skip

    fresh(server, w)
    server.run_command({"action": "walk", "robot": "alpha"})
    run(w, 25)
    seq = w.seq
    reply, err = attempt(server, {"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": False}})
    check(modes(w) == {"alpha": "walking", "bravo": "coming"} and isinstance(reply, dict) and reply.get("ok") is True
          and new_events(w, seq) == ["Bravo: copy, on my way to Alpha.", "Alpha called Bravo. Bravo is on its way."],
          f"and a call that is not to walk together does not stop the caller, as before (modes {modes(w)}; events {new_events(w, seq)})")  # fmt: skip


# --------------------------------------------------------------------------- hole 4


class Frozen:
    """A mode table that answers every question "nothing changes", and remembers what it was asked."""

    def __init__(self, real):
        self.start, self.problem, self.table = real.start, "", real.table
        self.asked: list = []

    def step(self, state, event):
        self.asked.append((state, event))
        return state


class TableRecording:
    """The world's own mode table, with a note of every question and its answer."""

    def __init__(self, real):
        self.real, self.start, self.problem, self.table = real, real.start, real.problem, real.table
        self.rows: list = []

    def step(self, state, event):
        after = self.real.step(state, event)
        self.rows.append((state, event, after))
        return after


def page_messages(robot: str, other: str) -> list[tuple[str, dict]]:
    """Every action, as the page sends it."""
    return [
        ("walk", {"action": "walk", "robot": robot, "args": {"on_ice": False}}),
        ("walk on ice", {"action": "walk", "robot": robot, "args": {"on_ice": True, "speed": 0.6}}),
        ("walk backward", {"action": "walk", "robot": robot, "args": {"on_ice": False, "direction": "backward"}}),
        ("walk back", {"action": "walk", "robot": robot, "args": {"on_ice": False, "speed": 0.6, "direction": "back"}}),
        ("stop", {"action": "stop", "robot": robot, "args": {}}),
        ("fall", {"action": "fall", "robot": robot, "args": {}}),
        ("get_up", {"action": "get_up", "robot": robot, "args": {"then_walk": False}}),
        ("get_up then walk", {"action": "get_up", "robot": robot, "args": {"then_walk": True}}),
        ("call + walk together", {"action": "call", "robot": robot, "args": {"target": other, "walk_together": True}}),
        ("call", {"action": "call", "robot": robot, "args": {"target": other, "walk_together": False}}),
        ("carry", {"action": "carry", "args": {}}),
        ("status", {"action": "status", "args": {}}),
    ]


def commands_under_frozen(server, w) -> tuple[list[str], list[str], int]:
    """With a table that changes nothing in the world's place: send every action for both robots.
    -> (commands that changed a mode or raised, calls answered "on its way" although the other robot is
    not coming, how many questions the table was asked)"""
    real = w.fleet
    frozen = Frozen(real)
    w.fleet = frozen
    moved, lied = [], []
    try:
        for robot in NAMES:
            other = NAMES[1 - NAMES.index(robot)]
            for label, msg in page_messages(robot, other):
                before = modes(w)
                reply, err = attempt(server, msg)
                if modes(w) != before:
                    moved.append(f"{label} for {robot}: {before} -> {modes(w)}")
                if reply is None:
                    moved.append(f"{label} for {robot}: the dispatch raised {err}")
                elif msg["action"] == "call" and reply.get("ok") is not False and modes(w)[other] != "coming":
                    lied.append(f"{label} for {robot} with modes {before}: {reply}")
    finally:
        w.fleet = real
    return moved, lied, len(frozen.asked)


def hole4_no_command_changes_a_mode_under_a_table_that_changes_nothing(server, w):
    moved, lied, asked = [], [], 0
    setups = {
        "both idle": lambda: True,
        "Alpha walking": lambda: bool(server.run_command({"action": "walk", "robot": "alpha"})["ok"]),
        "Bravo coming": lambda: bool(server.run_command({"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": False}})["ok"]),
        "Alpha down": lambda: bring_down(server, w, "alpha"),
    }
    for what, set_up in setups.items():
        fresh(server, w)
        if not check(set_up(), f"set-up: {what} ({modes(w)})"):
            continue
        m, l, n = commands_under_frozen(server, w)
        moved += [f"with {what}, {x}" for x in m]
        lied += [f"with {what}, {x}" for x in l]
        asked += n
    check(not moved and asked > 20, f"in {len(setups)} states, every action for both robots: no mode changed, and the table was asked {asked} times" + ("" if not moved else ": " + " | ".join(moved[:6])))
    check(not lied, "and no call was answered 'on its way' when the table had not sent the other robot" + ("" if not lied else ": " + " | ".join(lied[:4])))


def arrival_under_frozen(server, w) -> tuple[list[str], str]:
    """Alpha calls Bravo to walk together (accepted by the real table); from then on the table changes
    nothing. -> (what went wrong, what was seen). Nothing may go wrong: no mode changes when Bravo arrives."""
    fresh(server, w)
    reply, err = attempt(server, CALL_TOGETHER)
    start = modes(w)
    if not (isinstance(reply, dict) and reply.get("ok") is True and start == {"alpha": "idle", "bravo": "coming"}):
        return [f"set-up failed: the call was answered {reply if reply is not None else err}, modes {start}"], ""
    real = w.fleet
    frozen = Frozen(real)
    w.fleet = frozen
    wrong, arrived_at, after = [], None, 0
    try:
        for i in range(3000):
            tick = run(w, 1)
            if tick:
                wrong.append(f"tick {i + 1} raised: {tick}")
                break
            if modes(w) != start:
                wrong.append(f"modes went {start} -> {modes(w)} at tick {i + 1}, though the table changed nothing")
                break
            if arrived_at is None and any(e == "bravo arrived" for _s, e in frozen.asked):
                arrived_at = i + 1
            if arrived_at is not None:
                after += 1
                if after >= 25:
                    break
    finally:
        w.fleet = real
    if arrived_at is None and not wrong:
        wrong.append("Bravo's arrival was never put to the table in 3000 ticks")
    return wrong, f"Bravo's arrival was put to the table at tick {arrived_at}; 25 ticks later the modes are {modes(w)}"


def hole4_no_arrival_changes_a_mode_under_a_table_that_changes_nothing(server, w):
    wrong, seen = arrival_under_frozen(server, w)
    check(not wrong, "'call, then walk together' with the table changing nothing from the moment the call was accepted: neither robot starts walking when Bravo arrives, and the ticks run"
          + (f" ({seen})" if not wrong else ": " + " | ".join(wrong)))  # fmt: skip


def explained(before: tuple, after: tuple, rows: list, table: dict) -> str:
    """'' if going from `before` to `after` is what the table's rows say; else why not. `rows` are the
    questions the world asked meanwhile, with the answers it got; `table` is Bend's table, loaded apart."""
    for state, event, answer in rows:
        if table.get((state, event)) != answer:
            return f"the world was answered {answer} for {state} | {event}; Bend's table says {table.get((state, event))}"
    reach = {before}
    for state, _event, answer in rows:
        if state in reach and answer is not None:
            reach.add(answer)
    return "" if after in reach else f"{before} -> {after} is not a row the table was asked (it was asked {[(s, e) for s, e, _a in rows][:6]})"


def recorded_run(server, w) -> tuple[list[str], dict]:
    """A run through the delayed parts (walk together on arrival, a follower stopping with its leader,
    get up then walk), a fall, a carry and a reset, with the world's table recorded. After every message
    and every tick the robots' doings must have moved only along rows of Bend's table, and the modes the
    world reports must be those doings' modes. -> (what went wrong, what was seen)"""
    from sim import fleet

    table = fleet.load_table()  # Bend's table again, apart from the copy the world holds
    if len(table) != fleet.ROWS:
        return [f"could not load Bend's mode table apart from the world's ({len(table)} rows)"], {}
    fresh(server, w)
    real = w.fleet
    rec = TableRecording(real)
    w.fleet = rec
    wrong: list[str] = []
    seen = {"changes": 0, "rows": 0, "at": []}

    def step(what: str, fn):
        before, n0 = tuple(w.doing), len(rec.rows)
        fn()
        after, rows = tuple(w.doing), rec.rows[n0:]
        seen["rows"] += len(rows)
        why = explained(before, after, rows, table)
        if not why and [fleet.mode_of(d) for d in after] != [modes(w)[n] for n in NAMES]:
            why = f"the world reports modes {modes(w)} while its doings are {after}"
        if why:
            wrong.append(f"at {what}: {why}")
        if after != before:
            seen["changes"] += 1
            seen["at"].append(f"{' '.join(before)} -> {' '.join(after)} ({', '.join(e for s, e, a in rows if a != s) or 'NO ROW'})")

    def send(msg):
        step(f"the message {json.dumps(msg)}", lambda: server.run_command(msg))

    def ticks(n: int, until=None):
        for _ in range(n):
            step("a tick", w.tick)
            if wrong or (until is not None and until()):
                return

    try:
        send(CALL_TOGETHER)
        ticks(3000, lambda: modes(w)["bravo"] != "coming")
        ticks(150)  # walking together: the follower's check is put to the table every tick
        send({"action": "stop", "robot": "alpha"})
        ticks(10)  # the follower stops on its own next tick
        for _ in range(4):
            send({"action": "fall", "robot": "bravo"})
            ticks(250, lambda: modes(w)["bravo"] != "falling")
            if modes(w)["bravo"] == "down" or wrong:
                break
        send({"action": "get_up", "robot": "bravo", "args": {"then_walk": True}})
        ticks(220, lambda: modes(w)["bravo"] == "walking")
        ticks(25)
        send({"action": "stop", "robot": "bravo"})
        send({"action": "carry"})
        ticks(50)
        # a reset is the one change that is no row: it begins a new scene at the table's start state
        server.run_command({"action": "reset"})
        if tuple(w.doing) != tuple(rec.start):
            wrong.append(f"after a reset the robots are {tuple(w.doing)}, not the table's start state {tuple(rec.start)}")
    except Exception as e:  # noqa: BLE001
        wrong.append(f"the run raised {type(e).__name__}: {e}"[:200])
    finally:
        w.fleet = real
    return wrong, seen


def hole4_every_mode_change_is_a_row_of_the_mode_table(server, w):
    wrong, seen = recorded_run(server, w)
    at = seen.get("at", [])
    check(not wrong, f"a run with the table recorded: after every message and every tick the robots' doings moved only along rows of Bend's table ({seen.get('changes')} changes, {seen.get('rows')} rows asked)"
          + ("" if not wrong else ": " + " | ".join(wrong[:4])))  # fmt: skip
    for x in at:
        print(f"     {x}", flush=True)
    together = any("bravo arrived" in x and "-> walking walking+following" in x for x in at)
    then_walk = any("bravo stood" in x and x.split(" (")[0].endswith(" walking") for x in at)
    follower = any("bravo follow_check" in x and x.split(" (")[0].endswith(" idle") for x in at)
    check(together and then_walk and follower and any(x.endswith("(carry)") for x in at),
          f"and that run went through the delayed parts: walking together began at Bravo's arrival ({together}), the follower stopped with its leader ({follower}), "
          f"'get up, then walk' walked when the get-up finished ({then_walk}), and a carry began")  # fmt: skip


def hole4_the_checks_catch_a_hand_written_mode_change(server, w):
    """The defect this hole was, planted: the arrival sets both robots walking by hand, asking nobody."""
    import sim.world as world

    real = world.World._walk_together

    def planted(self, leader, follower):
        for r in (leader, follower):
            self.doing[r] = "walking+following"
        list.__setitem__(self.mode, slice(None), ["walking", "walking"])

    world.World._walk_together = planted
    try:
        wrong, _seen = arrival_under_frozen(server, w)
        check(any("though the table changed nothing" in x for x in wrong), "planted in World._walk_together, with the table changing nothing: caught" + (f" ({wrong[0]})" if wrong else ": NOT caught"))
        wrong, _seen = recorded_run(server, w)
        check(any("is not a row the table was asked" in x for x in wrong), "and with the real table recorded: caught" + (f" ({wrong[0][:230]})" if wrong else ": NOT caught"))
    finally:
        world.World._walk_together = real
        fresh(server, w)


# --------------------------------------------------------------------------- the smaller ones


def also_carry_and_come_for_one_robot_are_refused(server, w):
    fresh(server, w)
    for action in ("carry", "come", "dance", "", None, 5, ["walk"]):
        before, seq = modes(w), w.seq
        try:
            r, err = w.command("alpha", action), ""
        except Exception as e:  # noqa: BLE001
            r, err = None, f"{type(e).__name__}: {e}"[:120]
        check(refusal(r) and modes(w) == before and not new_events(w, seq), f"World.command('alpha', {action!r}) is a refusal that moves nothing: {r if r is not None else 'it raised ' + err}")
    try:
        r = w.command("alpha", "carry")
    except Exception:  # noqa: BLE001
        r = None
    check(refusal(r) and "not a command a single robot can be given" in r["message"], f"and it says why: {None if r is None else r.get('message')!r}")


def also_a_caller_named_Alpha_calls_the_other_robot(server, w):
    for caller, target in (("Alpha", "bravo"), (" BRAVO ", "alpha")):
        fresh(server, w)
        reply, err = attempt(server, {"action": "call", "robot": caller, "args": {"walk_together": False}})
        check(isinstance(reply, dict) and reply.get("ok") is True and modes(w)[target] == "coming",
              f"call from {caller!r} with no target named: the other robot, {target}, comes ({reply if reply is not None else err}; modes {modes(w)})")  # fmt: skip


def also_well_formed_requests_are_answered_as_before(server, w):
    """Nothing here was broken; none of it may have changed."""
    cases = [
        ({"action": "walk", "robot": "alpha"}, "Alpha walking at 0.5 m/s."),
        ({"action": "walk", "robot": "alpha", "args": {"on_ice": True, "speed": 0.6}}, "Alpha walking onto the ice at 0.6 m/s."),
        ({"action": "walk", "robot": "alpha", "args": {"on_ice": False, "speed": 5}}, "Alpha walking at 0.8 m/s."),
        ({"action": "walk", "robot": "alpha", "args": {"speed": -1}}, "Alpha walking at 0.1 m/s."),  # 0.15, as the reply prints it
        ({"action": "walk", "robot": "alpha", "args": {"speed": 0}}, "Alpha walking at 0.5 m/s."),  # zero: not said
        ({"action": "walk", "robot": "alpha", "args": {"speed": None}}, "Alpha walking at 0.5 m/s."),
        ({"action": "walk", "robot": "alpha", "args": {"speed": "0.3"}}, "Alpha walking at 0.3 m/s."),  # text that reads as a number
        ({"action": "walk", "robot": " Bravo ", "args": None}, "Bravo walking at 0.5 m/s."),
        ({"action": "walk"}, "Alpha walking at 0.5 m/s."),
        ({"action": "stop", "robot": "bravo", "args": {}}, "Bravo stopped."),
        ({"action": "fall", "robot": "alpha"}, "Alpha is losing its footing."),
        ({"action": "get_up", "robot": "alpha", "args": {"then_walk": True}}, "Alpha can't get up while idle. It's already on its feet."),
        ({"action": "call", "robot": "bravo", "args": {"target": "alpha"}}, "Bravo called Alpha. Alpha is on its way. Then they'll walk together."),
        ({"action": "call", "robot": "alpha", "args": {"target": "alpha"}}, "A robot can't call itself."),
        ({"action": "carry"}, "Alpha and Bravo are going to the cargo beam. They will lift it together, carry it to the far rack and set it down."),
        ({"action": "reset"}, "Scene reset. Both robots are back at the start."),
        ({"action": "fly", "robot": "alpha"}, "unknown action 'fly'"),
    ]
    bad = []
    for msg, want in cases:
        fresh(server, w)
        reply, err = attempt(server, msg)
        if reply is None or reply.get("message") != want:
            bad.append(f"{json.dumps(msg)}: {reply.get('message')!r} " if reply is not None else f"{json.dumps(msg)}: raised {err}")
    check(not bad, f"{len(cases)} well-formed requests are answered word for word as before" + ("" if not bad else f". {len(bad)} are not: " + " | ".join(bad)))
    fresh(server, w)
    reply, err = attempt(server, {"action": "status"})
    check(isinstance(reply, dict) and reply.get("ok") is True and reply.get("message", "").startswith("Alpha is idle on snow at x="), f"and status: {reply if reply is not None else err}")


# --------------------------------------------------------------------------- the walk's direction


def back_unknown_directions_are_refused(server, w):
    """Every direction the fuzz sends that is not one of the three, for a robot standing, one walking and
    one coming: answered with a refusal that names the three, no mode changed, no event, the next tick runs,
    and the robot goes on with what it was doing."""
    from tests.test_gate_fuzz import DIRECTIONS_ODD

    setups = {
        "alpha standing": ("alpha", lambda: True),
        "alpha walking": ("alpha", lambda: bool(server.run_command({"action": "walk", "robot": "alpha"})["ok"])),
        "bravo coming": ("bravo", lambda: bool(server.run_command({"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": False}})["ok"])),
    }
    for what, (robot, set_up) in setups.items():
        fresh(server, w)
        if not check(set_up(), f"set-up: {what} ({modes(w)})"):
            continue
        run(w, 10)
        bad = []
        for value in DIRECTIONS_ODD:
            text = json.dumps({"action": "walk", "robot": robot, "args": {"direction": value}})
            before, seq = modes(w), w.seq
            reply, err = attempt(server, json.loads(text))
            tick = run(w, 2)
            if not (refusal(reply) and "the direction must be 'forward', 'backward' or 'back'" in reply["message"] and modes(w) == before and not new_events(w, seq) and not tick):
                got = f"the dispatch raised {err}" if reply is None else f"answered {str(reply)[:110]}"
                bad.append(f"direction {text[text.index('direction') + 12 : -2][:24]}: {got}" + (f"; modes {before} -> {modes(w)}" if modes(w) != before else "") + (f"; {tick}" if tick else ""))
        check(not bad, f"{what}: {len(DIRECTIONS_ODD)} directions that are not forward, backward or back are each refused, in words that name the three, and move nothing"
              + ("" if not bad else f". {len(bad)} were not: " + " | ".join(bad[:6])))  # fmt: skip
        s = w.status()[robot]
        check(s["mode"] == {"alpha standing": "idle", "alpha walking": "walking", "bravo coming": "coming"}[what] and s.get("direction") == ("forward" if s["mode"] == "walking" else ""),
              f"{what}: and afterwards it is doing what it was doing (mode {s['mode']}, direction {s.get('direction')!r})")  # fmt: skip


def back_each_direction_is_answered_in_its_own_words(server, w):
    cases = [
        # said or not said, forward is the walk it always was
        ({"action": "walk", "robot": "alpha", "args": {"direction": "forward"}}, True, "Alpha walking at 0.5 m/s.", "forward"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": None}}, True, "Alpha walking at 0.5 m/s.", "forward"),
        ({"action": "walk", "robot": "alpha", "args": {"on_ice": True, "speed": 0.6, "direction": ""}}, True, "Alpha walking onto the ice at 0.6 m/s.", "forward"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": " Forward "}}, True, "Alpha walking at 0.5 m/s.", "forward"),
        # backward: in reverse, 0.2 to 0.3 m/s
        ({"action": "walk", "robot": "alpha", "args": {"direction": "backward"}}, True, "Alpha walking backward at 0.3 m/s.", "backward"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": " Backward ", "speed": 0.2}}, True, "Alpha walking backward at 0.2 m/s.", "backward"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "backward", "speed": 0.8}}, True, "Alpha walking backward at 0.3 m/s, its limit in reverse.", "backward"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "backward", "speed": 0.05}}, True, "Alpha walking backward at 0.2 m/s.", "backward"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "backward", "speed": 0}}, True, "Alpha walking backward at 0.3 m/s.", "backward"),
        ({"action": "walk", "robot": "alpha", "args": {"on_ice": True, "direction": "backward"}}, False,
         "Alpha is not on the ice, and it does not back onto it. Walk it onto the ice first, then ask it to walk backward.", ""),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "backward", "speed": "fast"}}, False,
         "Alpha was not told to walk: the speed must be a number of metres per second between 0.2 and 0.3, not 'fast'.", ""),
        # back: turn around, then walk, 0.15 to 0.5 m/s
        ({"action": "walk", "robot": "bravo", "args": {"direction": "back"}}, True, "Bravo is turning around to walk back at 0.5 m/s.", "back"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "BACK", "speed": 0.4}}, True, "Alpha is turning around to walk back at 0.4 m/s.", "back"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "back", "speed": 0.7}}, True, "Alpha is turning around to walk back at 0.5 m/s, its limit for a walk back.", "back"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "back", "speed": "fast"}}, False,
         "Alpha was not told to walk: the speed must be a number of metres per second between 0.15 and 0.5, not 'fast'.", ""),
        # back onto the ice from off it: towards the ice. Alpha starts facing it, so it has no turn to make; Bravo, off to the side, has
        ({"action": "walk", "robot": "alpha", "args": {"on_ice": True, "direction": "back"}}, True, "Alpha is walking back onto the ice at 0.5 m/s.", "back"),
        ({"action": "walk", "robot": "bravo", "args": {"on_ice": True, "direction": "back"}}, True, "Bravo is turning to walk back onto the ice at 0.5 m/s.", "back"),
        ({"action": "walk", "robot": "alpha", "args": {"direction": "sideways"}}, False, "Alpha was not told to walk: the direction must be 'forward', 'backward' or 'back', not 'sideways'.", ""),
        ({"action": "walk", "robot": "alpha", "args": {"direction": 5}}, False, "Alpha was not told to walk: the direction must be 'forward', 'backward' or 'back', not a number.", ""),
    ]
    bad = []
    for msg, ok, want, way in cases:
        fresh(server, w)
        reply, err = attempt(server, msg)
        robot = msg["robot"]
        got_way = w.status()[robot].get("direction")
        if reply is None or reply.get("ok") is not ok or reply.get("message") != want or got_way != way:
            bad.append(f"{json.dumps(msg)}: " + (f"ok={reply.get('ok')} {reply.get('message')!r}, status direction {got_way!r}" if reply is not None else f"raised {err}"))
    check(not bad, f"{len(cases)} walks with a direction are answered word for word, and the status says which way the robot goes" + ("" if not bad else f". {len(bad)} are not: " + " | ".join(bad)))


def back_a_refused_walk_back_leaves_a_walk_as_it_was(server, w):
    """A walking robot, a walk backward that is refused for its speed: it goes on forward, at the speed it had."""
    fresh(server, w)
    server.run_command({"action": "walk", "robot": "alpha", "args": {"speed": 0.6}})
    run(w, 100)
    before, seq, x0 = modes(w), w.seq, w.status()["alpha"]["x"]
    reply, err = attempt(server, {"action": "walk", "robot": "alpha", "args": {"direction": "backward", "speed": [0.3]}})
    tick = run(w, 100)
    s = w.status()["alpha"]
    check(refusal(reply) and modes(w) == before == {"alpha": "walking", "bravo": "idle"} and not new_events(w, seq) and not tick and s.get("direction") == "forward" and s["x"] > x0 + 0.5,
          f"Alpha walking forward, then a walk backward with a speed that is a list: refused, and 2 s later Alpha is still walking forward and {s['x'] - x0:.2f} m further on "
          f"(reply {reply if reply is not None else err}; direction {s.get('direction')!r}; events {new_events(w, seq)})")  # fmt: skip


def back_a_client_that_sends_no_direction_walks_forward(server, w):
    """The message format is as it was: `direction` is one more optional argument of a walk."""
    fresh(server, w)
    results, err = through_handler(server, [
        json.dumps({"id": 1, "action": "walk", "robot": "alpha", "args": {"on_ice": True, "speed": 0.6}}),  # exactly what the page sent before there was a direction
        json.dumps({"id": 2, "action": "walk", "robot": "bravo"}),
    ])  # fmt: skip
    s = w.status()
    check(not err and [m.get("ok") for m in results] == [True, True] and [m.get("message") for m in results] == ["Alpha walking onto the ice at 0.6 m/s.", "Bravo walking at 0.5 m/s."]
          and all(s[n].get("direction") == "forward" and s[n].get("turning") is False for n in NAMES),
          f"two walks with no direction, through server.ws_handler: answered as before and both robots walk forward (replies {[m.get('message') for m in results]}; "
          f"directions {[s[n].get('direction') for n in NAMES]})" + (f"; the handler ended with {err}" if err else ""))  # fmt: skip
    x0 = s["alpha"]["x"]
    run(w, 150)
    check(w.status()["alpha"]["x"] > x0 + 0.5, f"and 3 s later Alpha is {w.status()['alpha']['x'] - x0:.2f} m further forward")


TESTS = [
    hole1_wrong_typed_arguments_are_refused,
    hole1_connection_survives_a_bad_message,
    hole2_bad_speed_cannot_break_the_next_tick,
    hole2_no_fuzzed_speed_reaches_the_reset,
    hole2_last_resort_reset_is_loud,
    hole3_refused_call_leaves_the_caller_walking,
    hole3_accepted_call_still_stops_the_caller_first,
    hole4_no_command_changes_a_mode_under_a_table_that_changes_nothing,
    hole4_no_arrival_changes_a_mode_under_a_table_that_changes_nothing,
    hole4_every_mode_change_is_a_row_of_the_mode_table,
    hole4_the_checks_catch_a_hand_written_mode_change,
    also_carry_and_come_for_one_robot_are_refused,
    also_a_caller_named_Alpha_calls_the_other_robot,
    also_well_formed_requests_are_answered_as_before,
    back_unknown_directions_are_refused,
    back_each_direction_is_answered_in_its_own_words,
    back_a_refused_walk_back_leaves_a_walk_as_it_was,
    back_a_client_that_sends_no_direction_walks_forward,
]


def main(argv: list[str]) -> int:
    global NAME
    import server  # builds the world the dispatch uses
    from sim.world import World

    w = World(seed=int(argv[0]) if argv else 461)
    server.world = w
    run(w, 25)
    NAME = "set-up"
    r = server.run_command({"action": "walk", "robot": "alpha"})
    if not check(r.get("ok") is True and len(getattr(w.gate, "table", {})) == 49 and len(getattr(w.fleet, "table", {})) == 3200,
                 f"the world's gate (49 rows) and mode table (3200 rows) are loaded and a plain walk is accepted, so a refusal below is not a table that failed closed ({r})"):  # fmt: skip
        return 2
    for test in TESTS:
        NAME = test.__name__
        fleet, gate = w.fleet, w.gate
        try:
            test(server, w)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            check(False, f"the test itself raised {type(e).__name__}: {e}"[:300])
        finally:
            w.fleet, w.gate = fleet, gate
            try:
                w.reset()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
    by_hole: dict[str, list[int]] = {}
    for line in FAILS:
        by_hole.setdefault(line.split("_", 1)[0], [0])[0] += 1
    print(f"\nRESULT hole regression tests: {PASSES} passed, {len(FAILS)} failed" + (" (" + ", ".join(f"{k}: {v[0]}" for k, v in sorted(by_hole.items())) + ")" if FAILS else ""))
    for f in FAILS:
        print("  FAILED: " + f[:500])
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
