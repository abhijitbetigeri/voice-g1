"""Python face of carry/steps.bend: which step of the two-robot carry comes next.

At startup this runs `bend carry/steps.bend all` once, which prints two tables computed by
the proven Bend functions, checks both completely and keeps them:

  * the fact table (8 rows for the watch, 94 for the ten steps): the answer for every
    combination of yes/no facts. Nothing in the simulator asks it any more; it is kept
    because the laws are easiest to read against it, and tests/test_steps.py checks it.
  * the raw table (3463 rows): the answer for every CELL of readings. This is what the
    carry asks. A reading is a whole number (tenths of a millimetre, millidegrees, ticks,
    ...; `Reading` in carry/steps.bend says which). Bend compares readings with its
    thresholds; between two neighbouring thresholds the answer cannot change, so Bend
    prints one row per cell, showing the lowest reading of the cell. For each field this
    module finds the largest printed value that is not above the reading (`_cell`, the one
    comparison Python still makes) and looks the row up.

So the comparisons with the thresholds are made by the proven code, once, when the table
is printed, and the thresholds are written nowhere in Python. What is NOT proven:

  * measuring, and turning a measurement into a whole number (`down`, `up` below: a
    reading tested with "less than" is rounded down, one tested with "more than" up);
  * `_cell` and the lookup. tests/test_raw.py runs them against the Bend functions
    themselves on every threshold, one below, one above, zero and the largest reading;
  * counting ticks (the step's clock and the two hold counters in sim/carry.py).

Fails closed. If bend is missing, exits non-zero, or prints a table that is not exactly
the expected set of questions with well-formed answers, both tables are empty: a carry is
refused before it starts (`problem` says why), and any question asked of an empty table,
with a wrong name, a missing or extra reading, or a value that is not a whole number from
0 to 4294967295, is answered "abort", which ends a running carry with the grips released.
"""

from __future__ import annotations

import bisect
import dataclasses
import itertools
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "carry" / "steps.bend"
STEPS = ("approach", "ready", "reach", "seat", "grip", "lift", "carry", "lower", "let_go", "retreat")
# The facts of each question, in the order carry/steps.bend prints them. `Now` in that file
# says what each one means.
FACTS = {
    "watch": ("fallen", "held", "tipping"),
    "approach": ("lined_up", "late"),
    "ready": ("turned", "hands_low", "late"),
    "reach": ("in_place", "late", "off_line"),
    "seat": ("seated", "late", "hands_off"),
    "grip": ("closed",),
    "lift": ("clear", "level", "even", "steady", "late"),
    "carry": ("at_rack", "late"),
    "lower": ("down", "unloaded", "settled", "late"),
    "let_go": ("opened", "away"),
    "retreat": ("back", "late", "on_rack"),
}
WHYS = ("fell", "tipped", "no_line_up", "not_square", "no_seat", "not_clear", "not_level", "not_even", "too_slow", "no_set_down", "off_rack")
GRIPS = ("same", "engage", "release")
NO_ANSWER = "no_answer"  # the reason given when the table cannot answer; never printed by Bend
ROWS = sum(2 ** len(f) for f in FACTS.values())  # 102
LINE = re.compile(r"^(\w+)((?: \w+=[01])+) -> (clear|finish|abort (\w+)|go (\w+) (same|engage|release))$")

# ---- the raw table
#
# The readings of each raw question, in the order carry/steps.bend prints them. `Reading`,
# `watch_raw`, `guard_raw`, `lift_check` and `lower_check` in that file say what each one
# is, its unit and which way the host must round it.
VITALS = ("down", "grips", "lean_a", "lean_b")
GUARDED = ("lift", "carry", "lower")  # the steps that have an envelope: asked `guard_<step>` instead of `watch`
READINGS = {
    "watch": VITALS,
    "approach": ("fore_a", "side_a", "yaw_a", "fore_b", "side_b", "yaw_b", "ticks"),
    "ready": ("hands", "ticks"),
    "reach": ("fore_a", "side_a", "yaw_a", "off_a", "fore_b", "side_b", "yaw_b", "off_b", "ticks"),
    "seat": ("hands", "far", "side_a", "yaw_a", "side_b", "yaw_b", "ticks"),
    "grip": ("ticks",),
    "lift_check": ("clear", "tilt", "roll", "share_a", "share_b"),
    "lift": ("clear", "tilt", "roll", "share_a", "share_b", "hold", "ticks"),
    "carry": ("left", "bar", "ticks"),
    "lower_check": ("up", "load", "bar", "roll"),
    "lower": ("up", "load", "bar", "roll", "rest", "ticks"),
    "let_go": ("ticks",),
    "retreat": ("ahead_a", "ahead_b", "over", "bar", "ticks"),
    **{f"guard_{s}": (*VITALS, "hand", "tilt", "rate", "slip", "roll") for s in GUARDED},
}
BROKE = ("lean", "hand", "tilt", "pitch_rate", "slip", "roll")  # what the monitor can say broke
U32_MAX = 2**32 - 1
RAW_LINE = re.compile(r"^raw (\w+)((?: \w+=\d+)+) -> (clear|finish|yes|no|abort (\w+)|outside (\w+)|go (\w+) (same|engage|release))$")


@dataclasses.dataclass(frozen=True)
class Verdict:
    kind: str  # "go" | "finish" | "abort"; "clear" from the watch; "outside" from the monitor; "yes" | "no" from a check
    to: str = ""  # go: the step to be in next tick (the same step: stay)
    grips: str = "same"  # go: "same" | "engage" | "release"
    why: str = ""  # abort: one of WHYS, or NO_ANSWER
    broke: str = ""  # outside: one of BROKE

    def __str__(self) -> str:
        if self.kind == "go":
            return f"go {self.to} {self.grips}"
        if self.kind == "outside":
            return f"outside {self.broke}"
        return f"abort {self.why}" if self.kind == "abort" else self.kind


FAIL_CLOSED = Verdict("abort", why=NO_ANSWER)


@dataclasses.dataclass(frozen=True)
class RawTable:
    """One raw question: for each reading, the lowest value of each of its cells (sorted,
    starting at 0), and the answer for every combination of cells."""

    fields: tuple[str, ...]
    edges: tuple[tuple[int, ...], ...]
    rows: dict[tuple[int, ...], Verdict]


# ---- rounding: the one thing the host does to a measurement before the proven code sees it


def _whole(x: float, per_unit: float, rounding) -> int | None:
    """`x` in whole units of 1 / per_unit, or None if it is not a finite number (the table
    then refuses to answer). Clamped to 0 and to the largest reading: a measurement below
    zero is passed as 0."""
    try:
        v = float(x) * per_unit
        if math.isnan(v):
            return None
        return int(min(max(rounding(v), 0), U32_MAX)) if math.isfinite(v) else None
    except (TypeError, ValueError, OverflowError):
        return None


def down(x: float, per_unit: float) -> int | None:
    """Rounded DOWN: for a reading the table tests with "less than". `down(x, k) < n` exactly
    when `x * k < n`, so a measurement on the limit is not under it."""
    return _whole(x, per_unit, math.floor)


def up(x: float, per_unit: float) -> int | None:
    """Rounded UP: for a reading the table tests with "more than". `up(x, k) > n` exactly
    when `x * k > n`, so a measurement on the limit is not over it and anything past it is."""
    return _whole(x, per_unit, math.ceil)


DMM = 1e4  # tenths of a millimetre per metre
DMRAD = 1e4  # tenths of a milliradian per radian
MDEG = 1e3  # millidegrees per degree (convert radians with math.degrees first)
MN = 1e3  # millinewtons per newton
SHARE = 1e4  # parts per ten thousand
MM_S = 1e3  # millimetres a second per metre a second


def _cell(edges: tuple[int, ...], value: int) -> int:
    """The lowest reading of the cell `value` is in: the largest edge not above it."""
    return edges[bisect.bisect_right(edges, value) - 1]


def _bend() -> str | None:
    return shutil.which("bend") or next((str(p) for p in [Path.home() / ".bend/bin/bend"] if p.exists()), None)


def bend_output(source: Path = SOURCE, mode: str = "") -> str | None:
    """What `bend <source> [mode]` prints, or None if it could not be run or failed.
    No mode: the fact table. "raw": the raw table. "all": both."""
    exe = _bend()
    if exe is None or not Path(source).is_file():
        return None
    env = dict(os.environ, BEND_NO_TELEMETRY="1")
    try:
        r = subprocess.run([exe, str(source), *([mode] if mode else [])], capture_output=True, text=True, timeout=60, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def parse(text: str | None) -> dict[tuple[str, tuple[bool, ...]], Verdict]:
    """The fact table in `text`, or {} unless it is whole: every question exactly once, each
    with its facts in the expected order and an answer that makes sense for it."""
    if not text:
        return {}
    table: dict[tuple[str, tuple[bool, ...]], Verdict] = {}
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if not m:
            continue  # not a row; a row that is missing as a result is caught below
        name, facts, answer, why, to, grips = m.groups()
        pairs = [p.split("=") for p in facts.split()]
        if name not in FACTS or tuple(k for k, _ in pairs) != FACTS[name]:
            return {}
        key = (name, tuple(v == "1" for _, v in pairs))
        if key in table:
            return {}
        if answer == "clear":
            if name != "watch":
                return {}
            table[key] = Verdict("clear")
        elif answer == "finish":
            if name == "watch":
                return {}
            table[key] = Verdict("finish")
        elif why is not None:
            if why not in WHYS:
                return {}
            table[key] = Verdict("abort", why=why)
        else:
            if name == "watch" or to not in STEPS or grips not in GRIPS:
                return {}
            table[key] = Verdict("go", to=to, grips=grips)
    wanted = {(name, bits) for name, facts in FACTS.items() for bits in itertools.product((False, True), repeat=len(facts))}
    return table if set(table) == wanted else {}


def _raw_answer(name: str, answer: str, why, broke, to, grips) -> Verdict | None:
    """The verdict a raw row's answer stands for, or None if that answer makes no sense for
    the question `name`."""
    check, watch, guard = name.endswith("_check"), name == "watch", name.startswith("guard_")
    if answer in ("yes", "no"):
        return Verdict(answer) if check else None
    if check:
        return None
    if answer == "clear":
        return Verdict("clear") if watch or guard else None
    if broke is not None:
        return Verdict("outside", broke=broke) if guard and broke in BROKE else None
    if why is not None:
        return Verdict("abort", why=why) if why in WHYS else None
    if watch or guard:
        return None
    if answer == "finish":
        return Verdict("finish")
    return Verdict("go", to=to, grips=grips) if to in STEPS and grips in GRIPS else None


def parse_raw(text: str | None) -> dict[str, RawTable]:
    """The raw table in `text`, or {} unless it is whole: every question of READINGS, each
    row with its readings in the expected order, every combination of cells exactly once,
    and every answer one that makes sense for its question."""
    if not text:
        return {}
    found: dict[str, dict[tuple[int, ...], Verdict]] = {}
    for line in text.splitlines():
        if not line.startswith("raw "):
            continue  # a row of the fact table, or not a row
        m = RAW_LINE.match(line.strip())
        if not m:
            return {}  # a line that claims to be a raw row and is not one
        name, readings, answer, why, broke, to, grips = m.groups()
        pairs = [p.split("=") for p in readings.split()]
        if name not in READINGS or tuple(k for k, _ in pairs) != READINGS[name]:
            return {}
        key = tuple(int(v) for _, v in pairs)
        verdict = _raw_answer(name, answer, why, broke, to, grips)
        rows = found.setdefault(name, {})
        if verdict is None or key in rows or any(v > U32_MAX for v in key):
            return {}
        rows[key] = verdict
    if set(found) != set(READINGS):
        return {}
    tables = {}
    for name, rows in found.items():
        edges = tuple(tuple(sorted({key[i] for key in rows})) for i in range(len(READINGS[name])))
        # every field's cells start at 0, and the rows are every combination of cells
        if any(e[0] != 0 for e in edges) or set(rows) != set(itertools.product(*edges)):
            return {}
        tables[name] = RawTable(READINGS[name], edges, rows)
    return tables


def load_table(source: Path = SOURCE) -> dict[tuple[str, tuple[bool, ...]], Verdict]:
    return parse(bend_output(source))


class Steps:
    def __init__(self, source: Path = SOURCE):
        text = bend_output(source, "all")
        self.table = parse(text)
        self.raw = parse_raw(text) if self.table else {}
        if not self.raw:
            self.table = {}
        self.problem = "" if self.table else "The carry's step table (carry/steps.bend) did not load, so the robots cannot start a carry."
        if not self.table:
            print("WARNING: Bend step table did not load; every carry will be refused.", flush=True)

    # -- the fact table (not asked by the simulator; see the module's docstring)

    def decide(self, name: str, **facts) -> Verdict:
        """The fact table's answer for step `name` (or "watch") with exactly its facts, as
        real bools. Anything else is answered FAIL_CLOSED."""
        wanted = FACTS.get(name)
        if wanted is None or set(facts) != set(wanted) or any(type(facts[k]) is not bool for k in wanted):
            return FAIL_CLOSED
        return self.table.get((name, tuple(facts[k] for k in wanted)), FAIL_CLOSED)

    def watch(self, *, fallen: bool, held: bool, tipping: bool) -> Verdict:
        return self.decide("watch", fallen=fallen, held=held, tipping=tipping)

    # -- the raw table: what the carry asks

    def ask(self, name: str, **readings) -> Verdict:
        """The raw table's answer to question `name` with exactly its readings, each a whole
        number from 0 to 4294967295 (a real int: not a bool, not a float). Anything else is
        answered FAIL_CLOSED."""
        t = self.raw.get(name)
        if t is None or set(readings) != set(t.fields):
            return FAIL_CLOSED
        key = []
        for field, edges in zip(t.fields, t.edges):
            v = readings[field]
            if type(v) is not int or not 0 <= v <= U32_MAX:
                return FAIL_CLOSED
            key.append(_cell(edges, v))
        return t.rows.get(tuple(key), FAIL_CLOSED)

    def passes(self, name: str, **readings) -> bool:
        """A check (`lift_check`, `lower_check`): True only on a "yes". No answer is a no."""
        return self.ask(name, **readings).kind == "yes"

    def not_late(self, name: str) -> int:
        """A tick count at which step `name` has every minimum time behind it and is not yet
        late: the lowest reading of the last-but-one cell of its `ticks`. For records only."""
        t = self.raw.get(name)
        if t is None or "ticks" not in t.fields:
            return 0
        edges = t.edges[t.fields.index("ticks")]
        return edges[-2] if len(edges) > 1 else 0


def rows(steps: Steps) -> list[str]:
    """The fact table as `bend carry/steps.bend` prints it, read back through `steps`."""
    out = []
    for name, facts in FACTS.items():
        for bits in itertools.product((False, True), repeat=len(facts)):
            shown = "".join(f" {k}={int(b)}" for k, b in zip(facts, bits))
            out.append(f"{name}{shown} -> {steps.decide(name, **dict(zip(facts, bits)))}")
    return out


def raw_rows(steps: Steps) -> list[str]:
    """The raw table as `bend carry/steps.bend raw` prints it, read back through `steps`:
    the first field's cells change fastest."""
    out = []
    for name, fields in READINGS.items():
        t = steps.raw.get(name)
        if t is None:
            continue
        for key in itertools.product(*reversed(t.edges)):
            values = dict(zip(reversed(fields), key))
            shown = "".join(f" {k}={values[k]}" for k in fields)
            out.append(f"raw {name}{shown} -> {steps.ask(name, **values)}")
    return out


if __name__ == "__main__":
    print("\n".join(raw_rows(Steps()) if sys.argv[1:] == ["raw"] else rows(Steps())))
