"""The raw table: Python's lookup against the Bend functions themselves, and the rounding.
Run: python3 -m tests.test_raw        (needs bend; no simulator, no numpy)

The carry passes readings (whole numbers) and sim/steps.py answers from the raw table that
`bend carry/steps.bend raw` prints. The proofs are about the Bend functions. Between the
two stand three pieces of Python that no proof covers, and this is their test:

1. The lookup. Every question is put to sim/steps.py and to the Bend function it stands
   for (`decide_raw`, `watch_raw`, `guard_raw`, `lift_check`, `lower_check`, called from a
   Bend program this test writes), on these readings:
     * both sides of every threshold of every field (the threshold's first reading and
       the one below it), in EVERY combination;
     * for every field, zero, one above each threshold and the largest reading
       (4294967295), each with every combination of both sides of the other fields.
   So every cell of the table is probed at both of its ends in every context, which is
   what would show a threshold that Bend compares against and the table does not know.
   The answers must be identical.
2. The rounding (`down`, `up`). On floats at, next to and around every threshold: the
   whole-number test never passes a measurement that the exact comparison would not
   (checked with exact fractions), and it differs from it at most for a float within one
   rounding of the limit, on the safe side.
3. The old float predicates of sim/carry_math.py (`is_clear`, `is_level`, `share_ok`,
   `is_steady`), which no longer decide but which the Lean differential test still runs:
   they must give the raw table's answer on values around their thresholds, except on a
   float within one rounding of a threshold, where the difference is printed. The raw
   table is the authority; a disagreement anywhere else fails.
   And the two hold counters: the float clock the old code kept reaches its limit on
   exactly the tick the count does.
4. The release guard, as the carry asks it: a bar resting just inside the limits on its
   distance from the far rack and on its roll is let go; on either limit it is held, and
   from the set-down's last tick it ends the carry as not set down.
"""

from __future__ import annotations

import itertools
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

from sim import carry_math as cm
from sim import steps
from sim.steps import DMM, MDEG, READINGS, SHARE, U32_MAX, Steps, down, up

CHUNK = 100  # print statements per Bend def
PER_FILE = int(os.environ.get("RAW_ORACLE_PER_FILE", "4000"))  # probes per Bend program
CAP = int(os.environ.get("RAW_ORACLE_CAP", "0"))  # 0: every probe. Otherwise at most this many of the second kind per question

# The Bend expression that answers each question, given its readings in order.
CONSTRUCTOR = {"approach": "InApproach", "ready": "InReady", "reach": "InReach", "seat": "InSeat", "grip": "InGrip", "lift": "InLift",
               "carry": "InCarry", "lower": "InLower", "let_go": "InLetGo", "retreat": "InRetreat"}  # fmt: skip
STEP = {"lift": "Lift", "carry": "Carry", "lower": "Lower"}


def bend_call(name: str, values: tuple[int, ...]) -> str:
    args = ", ".join(str(v) for v in values)
    if name == "watch":
        return f"Steps.show_watch(Steps.watch_raw({args}))"
    if name in ("lift_check", "lower_check"):
        return f"Steps.yes_no(Steps.{name}({args}))"
    if name.startswith("guard_"):
        return f"Steps.show_guard(Steps.guard_raw(Steps.{STEP[name[6:]]}{{}}, {args}))"
    return f"Steps.show(Steps.decide_raw(Steps.{CONSTRUCTOR[name]}{{{args}}}))"


def check(cond: bool, what: str):
    print(("PASS " if cond else "FAIL ") + what, flush=True)
    if not cond:
        sys.exit(1)


def probes(table: steps.RawTable) -> tuple[list[tuple[int, ...]], list[tuple[int, ...]]]:
    """(both sides of every threshold in every combination,
        zero / one above / the largest for each field with every combination of the others)."""
    sides = [sorted({v for e in edges[1:] for v in (e - 1, e)} or {0}) for edges in table.edges]
    first = list(itertools.product(*sides))
    second = []
    for i, edges in enumerate(table.edges):
        extra = sorted(({0, U32_MAX} | {e + 1 for e in edges[1:]}) - set(sides[i]))
        others = list(itertools.product(*[sides[j] if j != i else [None] for j in range(len(sides))]))
        rows = [tuple(v if j == i else o[j] for j in range(len(sides))) for v in extra for o in others]
        second += rows
    if CAP and len(second) > CAP:
        second = second[:: len(second) // CAP + 1]
    return first, second


def ask_bend(workdir: Path, bend: str, questions: list[tuple[str, tuple[int, ...]]]) -> list[str]:
    """What the Bend functions answer, in order. One Bend program per PER_FILE probes."""
    out: list[str] = []
    for k in range(0, len(questions), PER_FILE):
        part = questions[k : k + PER_FILE]
        src = ["import Base", "import ./steps.bend as Steps", ""]
        names = []
        for d in range(0, len(part), CHUNK):
            names.append(f"p{d // CHUNK}")
            src += [f"def {names[-1]}() -> IO(Unit):", "  do IO<Unit>:"]
            src += [f"    IO.print({bend_call(name, values)})" for name, values in part[d : d + CHUNK]]
            src.append("")
        src += ["def main() -> IO(Unit):", "  do IO<Unit>:"] + [f"    {n}()" for n in names] + [""]
        path = workdir / f"probe{k // PER_FILE}.bend"
        path.write_text("\n".join(src))
        r = subprocess.run([bend, str(path)], capture_output=True, text=True, timeout=900, env=dict(os.environ, BEND_NO_TELEMETRY="1"))
        if r.returncode != 0:
            print((r.stdout + r.stderr)[-2000:])
            check(False, f"bend ran probe program {path.name}")
        lines = r.stdout.splitlines()
        check(len(lines) == len(part), f"bend answered {len(lines)} of the {len(part)} probes of {path.name}") if len(lines) != len(part) else None
        out += lines
    return out


def main():  # noqa: PLR0915
    bend = steps._bend()
    check(bend is not None, "bend is installed")
    table = Steps()
    check(bool(table.raw) and table.problem == "", "the raw table loaded")
    check(set(table.raw) == set(READINGS) and sum(len(t.rows) for t in table.raw.values()) == 3463,
          f"it has the {len(READINGS)} questions and {sum(len(t.rows) for t in table.raw.values())} rows (want 3463)")  # fmt: skip

    # 1. the lookup against the Bend functions
    t0 = time.time()
    asked: list[tuple[str, tuple[int, ...]]] = []
    counts = {}
    for name, t in table.raw.items():
        first, second = probes(t)
        counts[name] = (len(first), len(second))
        asked += [(name, v) for v in first + second]
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(steps.SOURCE, Path(d) / "steps.bend")
        answers = ask_bend(Path(d), bend, asked)
    check(len(answers) == len(asked), f"bend answered all {len(asked)} probes ({time.time() - t0:.0f} s)")
    wrong = []
    for (name, values), want in zip(asked, answers):
        got = str(table.ask(name, **dict(zip(READINGS[name], values))))
        if got != want:
            wrong.append(f"{name} {dict(zip(READINGS[name], values))}: Bend says '{want}', the table lookup says '{got}'")
    for name, (a, b) in counts.items():
        print(f"     {name}: {a} probes on both sides of every threshold in every combination, {b} at zero / one above / the largest")
    check(not wrong, f"the table lookup gives the Bend function's answer on all {len(asked)} probes" + "".join("\n     " + x for x in wrong[:12]))
    kinds = {a.split()[0] for a in answers}
    check({"go", "abort", "finish", "clear", "outside", "yes", "no"} <= kinds, f"the probes reached every kind of answer: {sorted(kinds)}")

    # ... and what crosses the boundary: only whole numbers from 0 to 4294967295
    good = {"clear": 381, "tilt": 0, "roll": 0, "share_a": 0, "share_b": 0, "hold": 30, "ticks": 1}
    check(str(table.ask("lift", **good)) == "go carry same", "a lift inside every limit moves off")
    refused = {
        "a float": {**good, "clear": 381.0},
        "a bool": {**good, "tilt": False},
        "None (a measurement that was not a number)": {**good, "roll": None},
        "a negative number": {**good, "tilt": -1},
        "a number past the largest reading": {**good, "ticks": U32_MAX + 1},
        "a string": {**good, "hold": "30"},
        "a reading left out": {k: v for k, v in good.items() if k != "hold"},
        "a reading too many": {**good, "extra": 1},
    }
    for what, r in refused.items():
        check(table.ask("lift", **r) == steps.FAIL_CLOSED, "answered 'abort': " + what)
    check(table.ask("hover", ticks=1) == steps.FAIL_CLOSED and not table.passes("lift_check", clear=None, tilt=0, roll=0, share_a=0, share_b=0),
          "a question that does not exist is answered 'abort', and a check with a bad reading is a no")  # fmt: skip
    check(down(float("nan"), DMM) is None and up(float("inf"), DMM) is None and down(-0.5, DMM) == 0 and up(1e9, DMM) == U32_MAX,
          "rounding: not-a-number and infinity give no reading, below zero gives 0, too large gives the largest reading")  # fmt: skip

    # 2. the rounding, against exact fractions
    near = lambda x: [x] + [f(x) for f in (lambda v: math.nextafter(v, math.inf), lambda v: math.nextafter(v, -math.inf))] + [x * (1 + s * 10.0**-e) for e in (15, 12, 9, 6) for s in (-1, 1)]  # noqa: E731
    unsafe, loose, tried = [], 0, 0
    for per_unit in (DMM, MDEG):
        for n in sorted({e for t in table.raw.values() for edges in t.edges for e in edges if 0 < e < 10**6} | {1, 2}):
            for x in near(n / per_unit) + near((n - 1) / per_unit):
                exact = Fraction(x) * int(per_unit)
                tried += 1
                under, over = down(x, per_unit) < n, up(x, per_unit) > n
                if (under and not exact < n) or (over and not exact > n):
                    unsafe.append((x, per_unit, n))
                loose += (under != (exact < n)) + (over != (exact > n))
    check(not unsafe, f"rounding is safe: on {tried} floats at and around the thresholds, down(x) < n never holds unless x is under n exactly, nor up(x) > n unless x is over it" + "".join(f"\n     {u}" for u in unsafe[:5]))
    print(f"     ...and it differs from the exact comparison on {loose} of {2 * tried} tests, each a float within one rounding of a limit, read as not inside it")

    # 3. the float predicates of carry_math against the raw table
    def lift_check(clear=1.0, tilt=0.0, roll=0.0, share_a=0.5, share_b=0.5) -> bool:
        return table.passes("lift_check", clear=up(clear, DMM), tilt=down(math.degrees(abs(tilt)), MDEG), roll=down(math.degrees(abs(roll)), MDEG),
                            share_a=down(abs(share_a - 0.5), SHARE), share_b=down(abs(share_b - 0.5), SHARE))  # fmt: skip

    def around(x: float) -> list[float]:
        return [x * (1 + s * 10.0**-e) for e in (2, 4, 6, 9, 11) for s in (-1, 1)]

    def edge(x: float) -> list[float]:
        return [x, math.nextafter(x, math.inf), math.nextafter(x, -math.inf)]

    differ, away, on_edge = [], 0, 0
    cases = []
    c0 = cm.LIFT_CLEAR - cm.CLEAR_SLACK
    cases += [("is_clear", x, cm.is_clear(x), lift_check(clear=x), abs(x - 0.038) < 1e-12) for x in around(c0) + edge(c0) + edge(0.038) + [0.0, -0.01, 0.05, 1.0]]
    for sign in (1.0, -1.0):
        cases += [("is_level (tilt)", sign * x, cm.is_level(sign * x, 0.0), lift_check(tilt=sign * x), abs(x - cm.LEVEL) < 1e-12) for x in around(cm.LEVEL) + edge(cm.LEVEL) + [0.0, 0.5]]
        cases += [("is_level (roll)", sign * x, cm.is_level(0.0, sign * x), lift_check(roll=sign * x), abs(x - cm.ROLL) < 1e-12) for x in around(cm.ROLL) + edge(cm.ROLL) + [0.0, 0.5]]
    for s0 in (0.5 - cm.BALANCED, 0.5 + cm.BALANCED):
        cases += [("share_ok", s, cm.share_ok(s), lift_check(share_a=s), abs(s - s0) < 1e-12) for s in around(s0) + edge(s0) + [0.0, 0.5, 1.0]]
    for what, x, old, new, close in cases:
        if close:
            on_edge += 1
            if old != new:
                differ.append(f"{what} at {x!r}: carry_math says {'yes' if old else 'no'}, the raw table says {'yes' if new else 'no'}")
        else:
            away += 1
            check(old == new, f"{what} at {x!r}: carry_math and the raw table agree") if old != new else None
    check(True, f"carry_math's float tests give the raw table's answer on all {away} values not within 1e-12 of a threshold")
    print(f"     on the {on_edge} floats within one rounding of a threshold they differ {len(differ)} times (the raw table decides):" + "".join("\n       " + d for d in differ))
    check(cm.is_even([0.45, 0.55]) == lift_check(share_a=0.45, share_b=0.55) is True and cm.is_even([0.45, 0.59]) == lift_check(share_a=0.45, share_b=0.59) is False,
          "is_even: both shares inside the band pass, one outside does not, in both")  # fmt: skip

    # the hold counters: the float clocks of the old code against the counts
    dt = 1.0 / 50
    good, ok_lift, ok_lower = 0.0, [], []
    for n in range(1, 61):
        good = cm.good_step(good, True, dt)
        ok_lift.append(cm.is_steady(good) == (str(table.ask("lift", **{**good_reading(), "hold": n})) == "go carry same"))
        ok_lower.append((good > 0.3) == (str(table.ask("lower", up=0, load=0, bar=0, roll=0, rest=n, ticks=1)) == "go let_go same"))
    check(all(ok_lift), f"the lift's hold: the float clock (0.02 s a tick, at least {cm.HOLD_S} s) is steady on exactly the ticks the count passes (30 and after)")
    check(all(ok_lower), "the set-down's hold: the float clock (more than 0.3 s) passes on exactly the ticks the count does (16 and after)")

    # 4. the release guard: lower goes on to letting go only with the bar on the rack
    t = table.raw["lower"]
    lim = {f: t.edges[t.fields.index(f)][1] for f in ("up", "load", "bar", "roll", "rest", "ticks")}  # each field's one threshold
    resting = {"up": 0, "load": 0, "bar": lim["bar"] - 1, "roll": lim["roll"] - 1, "rest": lim["rest"], "ticks": 1}
    ask = lambda **over: str(table.ask("lower", **{**resting, **over}))  # noqa: E731
    check(ask() == "go let_go same", f"a bar resting just inside both limits ({lim['bar'] - 1} dmm from the rack, rolled {lim['roll'] - 1} mdeg) is let go")
    check(ask(bar=lim["bar"]) == "go lower same" and ask(roll=lim["roll"]) == "go lower same" and ask(bar=U32_MAX, roll=U32_MAX) == "go lower same",
          f"a bar on either limit ({lim['bar']} dmm, {lim['roll']} mdeg) or far past both is held: lower stays in lower, the grips as they are")  # fmt: skip
    check(ask(bar=lim["bar"], ticks=lim["ticks"]) == "abort no_set_down" and ask(roll=lim["roll"], ticks=lim["ticks"]) == "abort no_set_down" and ask(ticks=lim["ticks"]) == "go let_go same",
          f"from tick {lim['ticks']} a bar off the rack ends the carry as not set down, and one resting on the rack is still let go")  # fmt: skip
    on = {"up": 0, "load": 0, "bar": lim["bar"] - 1, "roll": lim["roll"] - 1}
    check(table.passes("lower_check", **on) and not table.passes("lower_check", **{**on, "bar": lim["bar"]}) and not table.passes("lower_check", **{**on, "roll": lim["roll"]})
          and not table.passes("lower_check", **{**on, "up": lim["up"]}) and not table.passes("lower_check", **{**on, "load": lim["load"]}),
          "the check the rest counter counts says yes only with all four inside: height, load, distance from the rack, roll")  # fmt: skip


def good_reading() -> dict:
    return {"clear": 381, "tilt": 0, "roll": 0, "share_a": 0, "share_b": 0, "ticks": 1}


if __name__ == "__main__":
    main()
