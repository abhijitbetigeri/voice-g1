"""The two robots' mode table: Python's copy against Bend itself, failing closed, and
sim/world.py against the machine. Run: <newton venv python> -m tests.test_fleet [seed]

The proofs in PROOF.bend are about the Bend function `step` in gate/fleet.bend. What the
robots obey is the table sim/fleet.py loads from what that function prints, and what
sim/world.py reports to it. This checks both boundaries:

1. Every row `bend gate/fleet.bend` prints is asked of the loader and must get the answer
   Bend printed; `python -m sim.fleet` prints exactly what Bend prints.
2. A table that is missing, does not check, or is malformed in any way is refused whole,
   and a refused table has no answer to anything.
3. The world on the table, without physics: `World` is driven through a long random run
   of commands, carry requests and hand-made physics (a stand-in simulator whose robots
   are on the ground, or beside their caller, when the test says so). After every command
   and every tick its modes must be the table's fold over the happenings it reported, and
   at checkpoints they must be what Bend's own `Fleet.run` computes for that sequence.
   All 32 happenings must have been reported. (Skipped, and said so, if this Python
   cannot import the simulator's modules.)
4. With no table the world fails closed: every command and the carry are refused, and
   reported physics only ever parks a robot in "down".
5. With a seed: the same comparison on real physics. A short scenario (walk, fall, get up
   and walk, call and walk together, start a carry, reset) runs in the simulator, and
   after every tick the modes must be the fold, and at the end Bend's `Fleet.run`.
"""

from __future__ import annotations

import random
import re
import shutil
import sys
import tempfile
import types
from pathlib import Path

from sim import fleet
from sim.fleet import DOINGS, EVENTS, ROWS, SAFE, START, Fleet, mode_of

ROW = re.compile(r"^(\S+) (\S+) \| (.+) -> (\S+) (\S+)$")

# A happening as Bend source, to ask Bend's own `run` about a sequence.
WHO = {"alpha": "Fleet.Alpha{}", "bravo": "Fleet.Bravo{}"}
ORDER = {"walk": "Fleet.SayWalk{}", "stop": "Fleet.SayStop{}", "fall": "Fleet.SayFall{}", "get_up": "Fleet.SayGetUp{False{}}", "get_up+then_walk": "Fleet.SayGetUp{True{}}",
         "call": "Fleet.SayCall{False{}}", "call+together": "Fleet.SayCall{True{}}"}  # fmt: skip
PHYSICS = {"landed": "Fleet.Landed{}", "steadied": "Fleet.Steadied{}", "stood": "Fleet.Stood{}", "walk_ended": "Fleet.WalkEnded{}", "arrived": "Fleet.Arrived{}",
           "gave_up": "Fleet.GaveUp{}", "toppled": "Fleet.Toppled{}", "follow_check": "Fleet.FollowCheck{}"}  # fmt: skip


def check(cond: bool, what: str):
    print(("PASS " if cond else "FAIL ") + what, flush=True)
    if not cond:
        sys.exit(1)


def bend_happening(event: str) -> str:
    if event == "carry":
        return "Fleet.CarryAsked{}"
    if event == "carry_over":
        return "Fleet.CarryOver{}"
    robot, what = event.split(" ")
    if what in ORDER:
        return f"Fleet.Said{{{WHO[robot]}, {ORDER[what]}}}"
    return f"Fleet.Felt{{{WHO[robot]}, {PHYSICS[what]}}}"


def bend_run(chunks: list[list[str]]) -> list[tuple[str, str]] | None:
    """Bend's own `Fleet.run`, chunk after chunk from the start state: the state after each
    chunk. None if bend could not be run. (Chunks keep each list literal short.)"""
    lines = ["import Base", "import ./gate/fleet.bend as Fleet", ""]
    for i, chunk in enumerate(chunks):
        before = "Fleet.start()" if i == 0 else f"after_{i - 1}()"
        lines += [f"def after_{i}() -> Fleet.Both:", f"  Fleet.run([{', '.join(bend_happening(e) for e in chunk)}], {before})", ""]
    lines += ["def main() -> IO(Unit):", "  do IO<Unit>:"] + [f"    IO.print(Fleet.show_both(after_{i}()))" for i in range(len(chunks))]
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(fleet.ROOT / "gate", Path(d) / "gate")
        (Path(d) / "run_check.bend").write_text("\n".join(lines) + "\n")
        out = fleet.bend_output(Path(d) / "run_check.bend")
    if out is None:
        return None
    return [tuple(x.split(" ")) for x in out.splitlines()]


def chunked(events: list[str], size: int = 100) -> list[list[str]]:
    return [events[i : i + size] for i in range(0, len(events), size)]


class Recorder:
    """Records every happening the world reports and applies, and the state after each,
    one list per scene (a reset starts a new scene from the start state). It only reads."""

    def __init__(self, world_cls):
        self.world_cls = world_cls
        self.scenes: list[tuple[list[str], list[tuple]]] = []
        self._apply, self._build = world_cls._apply, world_cls._build
        rec = self

        def apply(w, event, state):
            rec._apply(w, event, state)
            rec.scenes[-1][0].append(event)
            rec.scenes[-1][1].append(tuple(w.doing))

        def build(w):
            rec._build(w)
            rec.scenes.append(([], []))

        world_cls._apply, world_cls._build = apply, build

    def stop(self):
        self.world_cls._apply, self.world_cls._build = self._apply, self._build

    def events(self) -> list[str]:
        return self.scenes[-1][0]

    def total(self) -> int:
        return sum(len(e) for e, _ in self.scenes)


def against_bend(rec: Recorder, what: str):
    """Every scene's recorded states, at a checkpoint every 100 happenings and at its end,
    against Bend's own `Fleet.run` on the recorded happenings."""
    asked = same = 0
    for events, states in rec.scenes:
        if not events:
            continue
        got = bend_run(chunked(events))
        ends = [min(i + 100, len(events)) - 1 for i in range(0, len(events), 100)]
        check(got is not None and len(got) == len(ends), f"bend ran `Fleet.run` on a recorded scene of {len(events)} happenings")
        asked += len(ends)
        same += sum(got[k] == states[i] for k, i in enumerate(ends))
    check(asked > 0 and same == asked, f"{what}: Bend's `Fleet.run` gives the world's state at all {asked} checkpoints of {sum(1 for e, _ in rec.scenes if e)} scenes ({rec.total()} happenings)")


def table_checks():
    # 1. the loader against Bend, row by row
    out = fleet.bend_output()
    check(out is not None, "bend gate/fleet.bend ran")
    lines = out.splitlines()
    check(lines[0] == "start idle idle" and len(lines) == ROWS + 1 == 3201 and all(ROW.match(x) for x in lines[1:]), f"it printed the start state and {len(lines) - 1} table rows")
    table = Fleet()
    check(bool(table.table) and table.problem == "" and table.start == START, "the loader accepted the table")
    asked, wrong = set(), []
    for line in lines[1:]:
        a, b, event, a2, b2 = ROW.match(line).groups()
        asked.add(((a, b), event))
        if table.step((a, b), event) != (a2, b2):
            wrong.append(f"{line}  but the loader says: {table.step((a, b), event)}")
    check(not wrong, f"the loader gives Bend's answer for all {len(lines) - 1} rows" + "".join("\n     " + x for x in wrong[:10]))
    check(asked == {((a, b), e) for a in DOINGS for b in DOINGS for e in EVENTS} and len(asked) == 3200, "the rows are every (state, happening): 100 states by 32 happenings")
    check(fleet.rows(table) == lines, "`python -m sim.fleet` prints exactly what `bend gate/fleet.bend` prints")
    check(table.step(("carrying", "carrying"), "alpha toppled") == ("down", "idle") and table.step(("down", "idle"), "alpha walk") == ("down", "idle")
          and table.step(("idle", "idle"), "carry") == ("carrying", "carrying"),
          "spot check: a carrier that topples ends the carry for both; a robot that is down does not walk; a carry starts for both")  # fmt: skip
    check(table.run(["alpha fall", "alpha landed", "alpha get_up+then_walk", "alpha stood"]) == ("walking", "idle"), "spot check: fall, land, get up then walk, stood: walking")

    # 2. anything less than the whole table is refused
    missing = Fleet(Path(tempfile.gettempdir()) / "no-such-dir" / "fleet.bend")
    check(missing.table == {} and "mode table" in missing.problem, "a missing table loads as empty and says so: " + missing.problem)
    check(all(missing.step((a, b), e) is None for a in DOINGS for b in DOINGS for e in EVENTS), "an empty table has no answer to any of the 3200 questions")
    with tempfile.TemporaryDirectory() as d:
        broken = Path(d) / "fleet.bend"
        broken.write_text("import Base\n\ndef main() -> IO(Unit):\n  this_is_not_bend\n")
        check(Fleet(broken).table == {}, "a table whose Bend source does not check is refused")
    check(fleet.parse(out) == table.table, "parsing the text Bend printed gives the loaded table")
    malformed = {
        "no text at all": "",
        "text with no rows": "hello\n",
        "one row missing": "\n".join(lines[:-1]) + "\n",
        "one row twice": out + lines[1] + "\n",
        "no start line": "\n".join(lines[1:]) + "\n",
        "the start line twice": lines[0] + "\n" + out,
        "a start state that is not both idle": out.replace("start idle idle", "start idle down"),
        "an answer that is not a mode": out.replace("idle idle | alpha walk -> walking idle", "idle idle | alpha walk -> flying idle"),
        "an answer with an unknown note": out.replace("idle idle | alpha walk -> walking idle", "idle idle | alpha walk -> walking+fast idle"),
        "a state that is not a mode": out.replace("idle idle | alpha walk -> walking idle", "idle asleep | alpha walk -> walking idle"),
        "a happening under another name": out.replace("idle idle | alpha walk ->", "idle idle | alpha stroll ->"),
        "a happening for a robot that does not exist": out.replace("idle idle | alpha walk ->", "idle idle | charlie walk ->"),
        "a row with one robot's answer missing": out.replace("idle idle | alpha walk -> walking idle", "idle idle | alpha walk -> walking"),
        "a line that is not a row": out + "the table ends here\n",
        "a row for a happening that does not exist": out + "idle idle | alpha dance -> idle idle\n",
    }
    for what, text in malformed.items():
        check(text != out and fleet.parse(text) == {}, "refused whole: " + what)
    refused = {
        "a list instead of a tuple": lambda: table.step(["idle", "idle"], "alpha walk"),
        "a state with one robot": lambda: table.step(("idle",), "alpha walk"),
        "a mode that does not exist": lambda: table.step(("idle", "asleep"), "alpha walk"),
        "a happening that does not exist": lambda: table.step(("idle", "idle"), "alpha dance"),
        "a happening that is not a string": lambda: table.step(("idle", "idle"), None),
        "the gate's one-robot carry, which is not a happening": lambda: table.step(("idle", "idle"), "alpha carry"),
    }
    for what, ask in refused.items():
        check(ask() is None, "no answer: " + what)
    check(table.run(["alpha walk", "alpha dance"]) is None, "a run with one unknown happening has no answer")
    return table


def fake_world(seed: int):
    """A World on a stand-in simulator, or None if this Python cannot import the modules."""
    try:
        import numpy as np

        import sim.carry as carry
        import sim.world as world
        from sim.g1sim import PICK_X, RACK_TOP
    except ImportError as e:
        print(f"SKIP the world checks: this Python cannot import the simulator ({e})", flush=True)
        return None

    class FakeSim:
        """Just enough of G1Sim for World's mode logic. Nothing moves: a robot is where the
        test puts it, and is on the ground when the test says so."""

        def __init__(self, starts, *a, **k):
            self.n, self.nq = len(starts), 7 + 4
            self.starts = [list(s) for s in starts]
            self.where = [list(s) for s in starts]
            self.down = np.zeros(self.n, dtype=bool)
            self.forces = {}
            self.grips = []
            self._q = np.zeros(self.n * self.nq, dtype=np.float32)
            for r in range(self.n):
                self._q[r * self.nq + 6] = 1.0  # a unit quaternion, so the get-up's interpolation is defined
            self.default_q = np.zeros(self.nq - 7, dtype=np.float32)
            self.prev_act = np.zeros((self.n, self.nq - 7), dtype=np.float32)
            self.arm_blend, self.arm_pose = [0.0] * self.n, [None] * self.n
            self.state_0 = types.SimpleNamespace(body_q=types.SimpleNamespace(numpy=lambda: np.zeros((1, 7), dtype=np.float32)))

        def pose(self, r):
            return tuple(self.where[r])

        def on_ice(self, r):
            return False

        def set_pose(self, r, q):
            pass

        def step(self, cmd):
            pass

        def restore(self):
            self.where = [list(s) for s in self.starts]
            self.down[:] = False
            self.forces.clear()
            self.grips.clear()

        def beam_pose(self):
            return np.array([PICK_X, 0.0, RACK_TOP + 0.05]), np.array([0.0, 0.0, 0.0, 1.0])

        def loads(self):
            return [(0.0, 0.0)] * self.n

        def beam_tilt(self):
            return 0.0

        def release(self):
            self.grips.clear()

    class FakeCarry(carry.CarryTask):
        """The real task's start and its real ending (`_finish`, which lets go and writes
        the carriers' modes itself), with the ten steps in between left out. Like the real
        one it ends as soon as it finds a robot on the ground, before the world looks."""

        end_now = False
        trip = None  # a robot to put on the ground AFTER this tick's watch, as nothing real can

        def tick(self, dt):
            if self.done:
                return
            sim = self.w.sim
            if self.end_now or any(sim.down[r] for r in self.robots):
                return self._finish("The test ended the carry.", ok=False)
            if self.trip is not None:
                sim.down[self.trip] = True
                self.trip = None

    real = world.G1Sim, world.CarryTask
    world.G1Sim, world.CarryTask = FakeSim, FakeCarry
    try:
        w = world.World(seed=seed)
    finally:
        world.G1Sim = real[0]  # the stand-in simulator stays inside this World; the carry stays faked while it is used
    return w, world, real[1]


def world_checks(table: Fleet, seed: int, steps: int = 4000):  # noqa: PLR0912, PLR0915
    made = fake_world(seed)
    if made is None:
        return
    w, world, real_carry = made
    rec = Recorder(world.World)
    rec.scenes.append(([], []))  # the world was built before the recorder was there
    rng = random.Random(seed)
    names = world.NAMES
    sim = w.sim
    wrong: list[str] = []
    seen_modes = set()

    fold = {"scene": 0, "n": 0, "state": table.start}  # the table's fold, kept up as happenings are reported

    def folded():
        events = rec.events()
        if fold["scene"] != len(rec.scenes):
            fold.update(scene=len(rec.scenes), n=0, state=table.start)
        fold["state"] = table.run(events[fold["n"] :], fold["state"]) if fold["state"] is not None else None
        fold["n"] = len(events)
        return fold["state"]

    def agree(when: str):
        want = folded()
        modes = [mode_of(d) for d in w.doing]
        if tuple(w.doing) != want or list(w.mode) != modes or [v["mode"] for v in w.status().values()] != modes:
            wrong.append(f"after {when}: the world is {tuple(w.doing)} with modes {list(w.mode)}, the table's fold over {len(rec.events())} happenings is {want}")
        if (w.mode[0] == "carrying") != (w.mode[1] == "carrying"):
            wrong.append(f"after {when}: one robot is carrying alone: {list(w.mode)}")
        seen_modes.update(w.doing)

    def say(r: int):
        action = rng.choice(["walk", "walk", "stop", "fall", "get_up", "call", "call"])
        kw = {}
        if action == "get_up" and rng.random() < 0.6:
            kw["then_walk"] = rng.random() < 0.6
        if action == "call":
            kw["target"] = rng.choice([names[1 - r]] * 8 + [names[r], "charlie"])
            if rng.random() < 0.7:
                kw["then_walk_together"] = rng.random() < 0.7
        before, n = tuple(w.doing), len(rec.events())
        res = w.command(names[r], action, **kw)
        if not res["ok"] and (tuple(w.doing) != before or len(rec.events()) != n):
            wrong.append(f"a refused {action} changed the state: {before} -> {tuple(w.doing)}")
        if res["ok"] and len(rec.events()) != n + 1:
            wrong.append(f"an accepted {action} reported {len(rec.events()) - n} happenings, not one")
        return f"{names[r]} {action} {kw} ({'ok' if res['ok'] else 'refused'})"

    def poke(r: int):
        """Make the physics that belongs to robot r's mode happen on the next tick."""
        m = w.mode[r]
        if m == "falling":
            if rng.random() < 0.6:
                sim.down[r] = True
                return "it lands"
            w.timer[r] = 3.1
            return "3 s pass and it is still up"
        if m == "getting_up":
            w.timer[r] = world.GETUP_S
            return "the get-up finishes"
        if m == "walking":
            if rng.random() < 0.3:
                sim.down[r] = True
                return "it topples while walking"
            w.timer[r] = 41.0
            return "its walk ends"
        if m == "coming":
            k = w.goto[r]["leader"]
            pick = rng.random()
            if pick < 0.6:
                tx, ty = w._beside(k, r)
                sim.where[r] = [tx, ty, sim.pose(k)[2]]
                return "it arrives"
            if pick < 0.85:
                sim.where[r] = [sim.pose(k)[0] + 5.0, sim.pose(k)[1] + 5.0, 0.0]
                w.timer[r] = 41.0
                return "it gives up coming"
            sim.down[r] = True
            return "it topples while coming"
        if m == "carrying":
            pick = rng.random()
            if pick < 0.5:
                w.carry_task.end_now = True
                return "the carry ends"
            if pick < 0.75:
                sim.down[r] = True
                return "a carrier goes down (the carry's own watch sees it first)"
            w.carry_task.trip = r
            return "a carrier goes down after the carry's watch has looked"
        if m == "idle" and rng.random() < 0.3:
            sim.down[r] = True
            return "it topples while idle"
        return "nothing"

    try:
        agree("the start")
        for i in range(steps):
            r = rng.randrange(2)
            pick = rng.random()
            if pick < 0.40:
                what = say(r)
            elif pick < 0.50:
                before, n = tuple(w.doing), len(rec.events())
                res = w.carry()
                if not res["ok"] and (tuple(w.doing) != before or len(rec.events()) != n):
                    wrong.append(f"a refused carry changed the state: {before} -> {tuple(w.doing)}")
                what = f"carry ({'ok' if res['ok'] else 'refused'})"
            elif pick < 0.92:
                what = f"{names[r]}: {poke(r)}"
            elif pick < 0.925:
                w.reset()
                what = "reset"
            else:
                what = "a quiet tick"
            agree(what)
            for _ in range(rng.choice([1, 1, 2, 3])):
                w.tick()
                agree(what + ", then a tick")
            if len(wrong) > 5:
                break
        check(not wrong, f"the world on the table, {steps} random steps (seed {seed}): after every command and tick its modes are the table's fold over the {rec.total()} happenings it reported"
              + "".join("\n     " + x for x in wrong[:6]))  # fmt: skip
        reported = {e for events, _ in rec.scenes for e in events}
        check(reported == set(EVENTS), f"all 32 happenings were reported in that run (missing: {sorted(set(EVENTS) - reported)})")
        check(seen_modes == set(DOINGS), f"and the robots were seen doing all 10 things (missing: {sorted(set(DOINGS) - seen_modes)})")
        check(len(rec.scenes) > 2, f"over {len(rec.scenes)} scenes: each reset began again from the start state")
        against_bend(rec, "the same run")

        # Nothing but the table's answer may change a mode. (The one write that cannot be
        # removed, sim/carry.py's when a carry ends, was dropped many times in the run above.)
        w.reset()
        said = ""
        try:
            w.mode[0] = "down"
        except TypeError as e:
            said = str(e)
        check("gate/fleet.bend" in said and list(w.mode) == ["idle", "idle"], "writing a mode by hand is refused: " + said[:58] + "...")
    finally:
        rec.stop()

    # 4. no table: every command refused, physics only ever parks a robot in down
    try:
        w.reset()
        w.fleet = Fleet(Path(tempfile.gettempdir()) / "no-such-dir" / "fleet.bend")
        answers = [w.command(n, a) for n in names for a in ("walk", "stop", "fall", "get_up", "call")] + [w.command("alpha", "call", target="bravo")]
        check(all(a["ok"] is False for a in answers) and list(w.mode) == ["idle", "idle"], "with no mode table every command is refused: " + answers[0]["message"])
        r = w.carry()
        check(r["ok"] is False and "mode table" in r["message"] and w.carry_task is None and list(w.mode) == ["idle", "idle"], "...and so is the carry: " + r["message"])
        sim.down[0] = True
        for _ in range(3):
            w.tick()
        check(list(w.mode) == [SAFE, "idle"] and tuple(w.doing) == (SAFE, "idle"), f"...and a robot reported on the ground is parked in '{SAFE}', the other left alone")
        r = w.command("alpha", "get_up")
        for _ in range(200):
            w.tick()
        check(r["ok"] is False and list(w.mode) == [SAFE, "idle"], "...where it stays: 'get up' is refused too, and 200 more ticks change nothing")
    finally:
        world.CarryTask = real_carry
        w.fleet = table


def physics_checks(table: Fleet, seed: int):
    """5. Real physics: a short scenario, the modes against the fold after every tick."""
    try:
        from sim.world import World
    except ImportError as e:
        print(f"SKIP the physics check: this Python cannot import the simulator ({e})", flush=True)
        return
    rec = Recorder(World)
    wrong: list[str] = []
    try:
        w = World(seed=seed)

        def run(seconds: float, until=None):
            for _ in range(int(seconds * 50)):
                w.tick()
                want = table.run(rec.events())
                if tuple(w.doing) != want or list(w.mode) != [mode_of(d) for d in w.doing]:
                    wrong.append(f"t={w.t:.2f}: the world is {tuple(w.doing)}, modes {list(w.mode)}; the fold over {len(rec.events())} happenings is {want}")
                if (w.mode[0] == "carrying") != (w.mode[1] == "carrying"):
                    wrong.append(f"t={w.t:.2f}: one robot is carrying alone: {list(w.mode)}")
                if wrong or (until is not None and until()):
                    return

        run(1.0)
        w.command("alpha", "walk", surface="ice")
        run(3.0)
        w.command("alpha", "fall")
        run(5.0, lambda: w.mode[0] in ("down", "idle"))
        w.command("alpha", "get_up", then_walk=True)
        run(4.0, lambda: w.mode[0] == "walking")
        run(1.0)
        w.command("alpha", "stop")
        w.command("alpha", "call", target="bravo", then_walk_together=True)
        run(40.0, lambda: w.mode[1] != "coming")
        run(2.0)
        w.command("alpha", "stop")
        run(0.5)
        w.command("bravo", "fall")
        w.carry()  # refused or not, as the table says
        run(4.0)
        w.reset()
        run(1.0)
        w.carry()
        run(3.0)
        check(not wrong, f"real physics, seed {seed}: after every tick the modes are the table's fold over the {rec.total()} happenings the world reported" + "".join("\n     " + x for x in wrong[:6]))
        print("     reported: " + ", ".join(dict.fromkeys(e for events, _ in rec.scenes for e in events)), flush=True)
        against_bend(rec, "the physics run")
    finally:
        rec.stop()


def main(seed: int | None = None):
    table = table_checks()
    world_checks(table, 0 if seed is None else seed)
    if seed is not None:
        physics_checks(table, seed)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
