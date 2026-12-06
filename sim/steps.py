"""Python face of carry/steps.bend: which step of the two-robot carry comes next.

At startup this runs `bend carry/steps.bend` once, which prints the whole decision table
computed by the proven Bend functions (8 rows for the watch, 94 for the ten steps), checks
it completely and keeps it. Every decision the carry takes afterwards is a dictionary
lookup: `watch(...)` before the robots are moved for the tick, `decide(step, ...)` after.

The facts passed in are plain Python comparisons made in sim/carry.py. They are outside
the proof: the laws in LAWS.bend say what follows from the facts, not that the facts are
measured correctly.

Fails closed. If bend is missing, exits non-zero, or prints a table that is not exactly
the expected set of questions with well-formed answers, the table is empty: a carry is
refused before it starts (`problem` says why), and any question asked of an empty table,
with a wrong fact name or with a value that is not a real bool, is answered "abort",
which ends a running carry with the grips released.
"""

from __future__ import annotations

import dataclasses
import itertools
import os
import re
import shutil
import subprocess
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


@dataclasses.dataclass(frozen=True)
class Verdict:
    kind: str  # "go" | "finish" | "abort", or "clear" from the watch
    to: str = ""  # go: the step to be in next tick (the same step: stay)
    grips: str = "same"  # go: "same" | "engage" | "release"
    why: str = ""  # abort: one of WHYS, or NO_ANSWER

    def __str__(self) -> str:
        if self.kind == "go":
            return f"go {self.to} {self.grips}"
        return f"abort {self.why}" if self.kind == "abort" else self.kind


FAIL_CLOSED = Verdict("abort", why=NO_ANSWER)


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


def parse(text: str | None) -> dict[tuple[str, tuple[bool, ...]], Verdict]:
    """The table in `text`, or {} unless it is whole: every question exactly once, each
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


def load_table(source: Path = SOURCE) -> dict[tuple[str, tuple[bool, ...]], Verdict]:
    return parse(bend_output(source))


class Steps:
    def __init__(self, source: Path = SOURCE):
        self.table = load_table(source)
        self.problem = "" if self.table else "The carry's step table (carry/steps.bend) did not load, so the robots cannot start a carry."
        if not self.table:
            print("WARNING: Bend step table did not load; every carry will be refused.", flush=True)

    def decide(self, name: str, **facts) -> Verdict:
        """The table's answer for step `name` (or "watch") with exactly its facts, as real
        bools. Anything else is answered FAIL_CLOSED."""
        wanted = FACTS.get(name)
        if wanted is None or set(facts) != set(wanted) or any(type(facts[k]) is not bool for k in wanted):
            return FAIL_CLOSED
        return self.table.get((name, tuple(facts[k] for k in wanted)), FAIL_CLOSED)

    def watch(self, *, fallen: bool, held: bool, tipping: bool) -> Verdict:
        return self.decide("watch", fallen=fallen, held=held, tipping=tipping)


def rows(steps: Steps) -> list[str]:
    """The table as `bend carry/steps.bend` prints it, read back through `steps`."""
    out = []
    for name, facts in FACTS.items():
        for bits in itertools.product((False, True), repeat=len(facts)):
            shown = "".join(f" {k}={int(b)}" for k, b in zip(facts, bits))
            out.append(f"{name}{shown} -> {steps.decide(name, **dict(zip(facts, bits)))}")
    return out


if __name__ == "__main__":
    print("\n".join(rows(Steps())))
