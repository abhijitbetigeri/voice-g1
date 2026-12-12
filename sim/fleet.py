"""Python face of gate/fleet.bend: the two robots' modes as one machine.

At startup this runs `bend gate/fleet.bend` once, which prints the start state and the
whole transition table computed by the proven Bend function `step` (100 states by 32
happenings), checks it completely and keeps it. Every mode change sim/world.py makes
afterwards is a dictionary lookup: it says what happened and takes the state it is given.

A state is what each robot is doing, `(alpha, bravo)`: its mode, and after a "+" the one
thing remembered in that mode, e.g. `("walking+following", "idle")`. A happening is a
spoken command for one robot (`"alpha walk"`, `"bravo call+together"`), the joint carry
request (`"carry"`), physics for one robot (`"alpha landed"`), or the end of the carry
(`"carry_over"`).

What is said to have happened is plain Python in sim/world.py (thresholds, timers, the
order things are reported in). That is outside the proof: the laws in LAWS.bend say what
the modes do once something is reported, not that it was measured correctly.

Fails closed. If bend is missing, exits non-zero, or prints anything that is not exactly
the start line and the expected 3200 rows, the table is empty and `step` answers None to
everything. sim/world.py then refuses every command, and a physics report puts the robot
it is about into SAFE ("down": it is sent no walking command, and the only way out of
down is a get-up command, which is refused like every other).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "gate" / "fleet.bend"
ROBOTS = ("alpha", "bravo")
# What one robot can be doing, in the order gate/fleet.bend prints the states.
DOINGS = ("idle", "walking", "walking+following", "coming", "coming+together", "falling", "down", "getting_up", "getting_up+then_walk", "carrying")
ORDERS = ("walk", "stop", "fall", "get_up", "get_up+then_walk", "call", "call+together")
PHYSICS = ("landed", "steadied", "stood", "walk_ended", "arrived", "gave_up", "toppled", "follow_check")
EVENTS = tuple(f"{r} {e}" for r in ROBOTS for e in ORDERS + PHYSICS) + ("carry", "carry_over")
ROWS = len(DOINGS) ** 2 * len(EVENTS)  # 3200
START = ("idle", "idle")  # the scene sim/world.py builds: both robots standing idle
SAFE = "down"  # where a robot is put when physics is reported and the table has no answer
START_LINE = re.compile(r"^start (\S+) (\S+)$")
LINE = re.compile(r"^(\S+) (\S+) \| ([^|>]+) -> (\S+) (\S+)$")

State = tuple[str, str]


def mode_of(doing: str) -> str:
    """The mode of a robot that is doing `doing`: "walking+following" is walking."""
    return doing.split("+", 1)[0]


def _bend() -> str | None:
    return shutil.which("bend") or next((str(p) for p in [Path.home() / ".bend/bin/bend"] if p.exists()), None)


def bend_output(source: Path = SOURCE) -> str | None:
    """What `bend <source>` prints, or None if it could not be run or failed."""
    exe = _bend()
    if exe is None or not Path(source).is_file():
        return None
    env = dict(os.environ, BEND_NO_TELEMETRY="1")
    try:
        r = subprocess.run([exe, str(source)], capture_output=True, text=True, timeout=60, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def parse(text: str | None) -> dict[tuple[State, str], State]:
    """The table in `text`, or {} unless it is whole: the start line once and saying both
    idle, every (state, happening) exactly once, every word one this file knows, and not
    one line of anything else."""
    if not text:
        return {}
    table: dict[tuple[State, str], State] = {}
    starts = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = START_LINE.match(line)
        if m:
            if m.groups() != START:
                return {}
            starts += 1
            continue
        m = LINE.match(line)
        if not m:
            return {}
        a, b, event, a2, b2 = m.groups()
        if any(d not in DOINGS for d in (a, b, a2, b2)) or event not in EVENTS:
            return {}
        key = ((a, b), event)
        if key in table:
            return {}
        table[key] = (a2, b2)
    return table if starts == 1 and len(table) == ROWS else {}


def load_table(source: Path = SOURCE) -> dict[tuple[State, str], State]:
    return parse(bend_output(source))


class Fleet:
    def __init__(self, source: Path = SOURCE):
        self.table = load_table(source)
        self.start: State = START
        self.problem = "" if self.table else "The robots' mode table (gate/fleet.bend) did not load, so no command can be carried out."
        if not self.table:
            print("WARNING: Bend fleet table did not load; every command will be refused.", flush=True)

    def step(self, state: State, event: str) -> State | None:
        """The state after `event` happens in `state`, as Bend computed it. None when the
        table has no answer: it did not load, or the state or the event is not one it has
        (a list instead of a tuple, a misspelt word). The caller must then fail closed."""
        if type(state) is not tuple or type(event) is not str:
            return None
        return self.table.get((state, event))

    def run(self, events, state: State | None = None) -> State | None:
        """Step after step from `state` (the start if not given). None as soon as one has no answer."""
        state = self.start if state is None else state
        for event in events:
            state = self.step(state, event)
            if state is None:
                return None
        return state


def parked(state: State, robots) -> State:
    """Failing closed on a physics report: each robot it is about (by index) is put into SAFE."""
    return tuple(SAFE if r in robots else d for r, d in enumerate(state))


def rows(fleet: Fleet) -> list[str]:
    """What `bend gate/fleet.bend` prints, read back through `fleet`."""
    out = [f"start {fleet.start[0]} {fleet.start[1]}"]
    for a in DOINGS:
        for b in DOINGS:
            for event in EVENTS:
                after = fleet.step((a, b), event)
                out.append(f"{a} {b} | {event} -> {' '.join(after) if after is not None else 'no_answer'}")
    return out


if __name__ == "__main__":
    print("\n".join(rows(Fleet())))
