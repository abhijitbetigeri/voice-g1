"""The carry's step tables: Python's copy against Bend itself, and failing closed.
Run: <newton venv python> -m tests.test_steps [seed]

The proofs in PROOF.bend are about the Bend functions in carry/steps.bend. What the robots
obey is the raw table sim/steps.py loads from what those functions print (the fact table
is loaded beside it and no longer asked by the simulator), so this checks the boundary
between the two:

1. Every row `bend carry/steps.bend` prints (the fact table) is asked of the loader and
   must get the answer Bend printed.
2. A table that is missing, does not check, or is malformed in any way is refused whole,
   and a refused table answers every question "abort".
3. A question asked with a wrong fact name or a value that is not a real bool is answered
   "abort".
4. The raw table, which is what sim/carry.py asks: every row `bend carry/steps.bend raw`
   prints is read back through the loader and must be the same line; a raw table that is
   missing a row, has one twice, or has any malformed row is refused whole, and with it
   the fact table. (tests/test_raw.py checks the lookup between the rows, the rounding
   and what may cross the boundary.)
5. In the simulator: with no table a carry is refused with a clear message, and a carry
   whose table disappears is called off on the next tick with the grips released.
   (Skipped, and said so, if this Python has no simulator.)
"""

from __future__ import annotations

import itertools
import re
import sys
import tempfile
from pathlib import Path

from sim import steps
from sim.steps import FACTS, FAIL_CLOSED, Steps

ROW = re.compile(r"^([a-z_]+)((?: [a-z_]+=[01])+) -> (.+)$")


def check(cond: bool, what: str):
    print(("PASS " if cond else "FAIL ") + what, flush=True)
    if not cond:
        sys.exit(1)


def main(seed: int = 0):  # noqa: PLR0915
    # 1. the loader against Bend, row by row
    out = steps.bend_output()
    check(out is not None, "bend carry/steps.bend ran")
    lines = out.splitlines()
    check(len(lines) == steps.ROWS == 102 and all(ROW.match(x) for x in lines), f"it printed {len(lines)} lines and every one is a table row")
    table = Steps()
    check(bool(table.table) and table.problem == "", "the loader accepted the table")
    asked, wrong = set(), []
    for line in lines:
        name, facts, answer = ROW.match(line).groups()
        kv = {k: v == "1" for k, v in (p.split("=") for p in facts.split())}
        asked.add((name, tuple(kv.items())))
        got = str(table.decide(name, **kv))
        if got != answer:
            wrong.append(f"{line}  but the loader says: {got}")
    check(not wrong, f"the loader gives Bend's answer for all {len(lines)} rows" + "".join("\n     " + x for x in wrong[:10]))
    check(len(asked) == 102, "the rows are 102 different questions: 8 for the watch, 94 for the ten steps")
    check(steps.rows(table) == lines, "`python -m sim.steps` prints exactly what `bend carry/steps.bend` prints")
    check(str(table.watch(fallen=False, held=True, tipping=True)) == "abort tipped" and str(table.decide("lift", clear=True, level=True, even=True, steady=True, late=False)) == "go carry same",
          "spot check: a tipping carrier is called off; a passed lift check moves off")  # fmt: skip

    # 2. anything less than the whole table is refused
    missing = Steps(Path(tempfile.gettempdir()) / "no-such-dir" / "steps.bend")
    check(missing.table == {} and "step table" in missing.problem, "a missing table loads as empty and says so: " + missing.problem)
    every = [(name, dict(zip(facts, bits))) for name, facts in FACTS.items() for bits in itertools.product((False, True), repeat=len(facts))]
    check(all(missing.decide(name, **kv) == FAIL_CLOSED for name, kv in every), f"an empty table answers all {len(every)} questions 'abort {FAIL_CLOSED.why}'")
    with tempfile.TemporaryDirectory() as d:
        broken = Path(d) / "steps.bend"
        broken.write_text("import Base\n\ndef main() -> IO(Unit):\n  this_is_not_bend\n")
        check(Steps(broken).table == {}, "a table whose Bend source does not check is refused")
    check(steps.parse(out) == table.table, "parsing the text Bend printed gives the loaded table")
    malformed = {
        "no text at all": "",
        "text with no rows": "hello\n",
        "one row missing": "\n".join(lines[:-1]) + "\n",
        "one row twice": out + lines[0] + "\n",
        "an answer that names no step": out.replace("go carry same", "go fly same"),
        "an answer with an unknown reason": out.replace("abort tipped", "abort bored"),
        "an answer with an unknown word for the grips": out.replace("go lift engage", "go lift clamp"),
        "a fact under another name": out.replace("grip closed=1", "grip shut=1"),
        "facts in another order": out.replace("approach lined_up=1 late=0", "approach late=0 lined_up=1"),
        "a watch row that sends the pair to a step": out.replace("watch fallen=0 held=0 tipping=0 -> clear", "watch fallen=0 held=0 tipping=0 -> go lift engage"),
        "a step row answered like the watch": out.replace("grip closed=0 -> go grip same", "grip closed=0 -> clear"),
        "a row for a step that does not exist": out + "hover up=1 -> finish\n",
    }
    for what, text in malformed.items():
        check(text != out and steps.parse(text) == {}, "refused whole: " + what)

    # 3. the values that cross the boundary
    check(str(table.decide("grip", closed=True)) == "go lift engage", "a real bool gets the table's answer")
    refused = {
        "1 instead of True": lambda: table.decide("grip", closed=1),
        "a string": lambda: table.decide("grip", closed="1"),
        "None": lambda: table.decide("grip", closed=None),
        "a fact left out": lambda: table.decide("grip"),
        "a fact too many": lambda: table.decide("grip", closed=True, late=False),
        "a misspelt fact": lambda: table.decide("grip", close=True),
        "a step that does not exist": lambda: table.decide("hover", closed=True),
    }
    for what, ask in refused.items():
        check(ask() == FAIL_CLOSED, "answered 'abort': " + what)

    # 4. the raw table
    raw_out = steps.bend_output(mode="raw")
    check(raw_out is not None, "bend carry/steps.bend raw ran")
    raw_lines = raw_out.splitlines()
    check(len(raw_lines) == 3463 and all(x.startswith("raw ") for x in raw_lines), f"it printed {len(raw_lines)} lines and every one is a raw row")
    check(set(table.raw) == set(steps.READINGS), f"the loader accepted the raw table: {len(table.raw)} questions")
    check(steps.raw_rows(table) == raw_lines, "`python -m sim.steps raw` prints exactly what `bend carry/steps.bend raw` prints")
    check(steps.bend_output(mode="all") == out + raw_out, "`bend carry/steps.bend all` is the two tables one after the other")
    check(str(table.ask("watch", down=0, grips=4, lean_a=22001, lean_b=0)) == "abort tipped" and str(table.ask("watch", down=0, grips=4, lean_a=22000, lean_b=0)) == "clear"
          and str(table.ask("guard_carry", down=0, grips=4, lean_a=15001, lean_b=0, hand=0, tilt=0, rate=0, slip=0, roll=0)) == "outside lean",
          "spot check: a lean of more than 22 degrees with the grips engaged is tipping, 22.000 is not; more than 15 degrees in the carry is outside the envelope")  # fmt: skip
    whole = out + raw_out
    bad_raw = {
        "one raw row missing": whole.replace(raw_lines[5] + "\n", ""),
        "one raw row twice": whole + raw_lines[5] + "\n",
        "a raw row with an unknown answer": whole.replace(raw_lines[20], raw_lines[20].split(" -> ")[0] + " -> go fly same", 1),
        "a raw row with a reading under another name": whole.replace("raw grip ticks=0", "raw grip tocks=0"),
        "a raw row whose value is not a whole number": whole.replace("raw grip ticks=35", "raw grip ticks=35.5"),
        "a raw row for a question that does not exist": whole + "raw hover up=0 -> finish\n",
        "a check answered like a step": whole.replace("raw lower_check up=0 load=0 bar=0 roll=0 -> yes", "raw lower_check up=0 load=0 bar=0 roll=0 -> go let_go same"),
        "a step answered like the monitor": whole.replace("raw grip ticks=0 -> go grip same", "raw grip ticks=0 -> outside lean"),
        "a cell that does not start at zero": whole.replace("raw grip ticks=0 ", "raw grip ticks=1 "),
        "only the fact table": out,
    }
    for what, text in bad_raw.items():
        check(text != whole and steps.parse_raw(text) == {}, "raw table refused whole: " + what)
    check(steps.parse_raw(whole) == table.raw and steps.parse(whole) == table.table, "parsing the text Bend printed gives both loaded tables")
    check(all(missing.ask(name, **dict.fromkeys(fields, 0)) == FAIL_CLOSED for name, fields in steps.READINGS.items()) and missing.raw == {},
          f"an empty raw table answers all {len(steps.READINGS)} questions 'abort {FAIL_CLOSED.why}'")  # fmt: skip

    # 5. in the simulator
    try:
        import numpy as np

        import sim.carry as carry
        from sim.world import World
    except ImportError as e:
        print(f"SKIP the simulator checks: this Python cannot import the simulator ({e})", flush=True)
        return
    w = World(seed=seed)
    for _ in range(25):
        w.tick()
    real = carry.STEPS
    carry.STEPS = missing
    try:
        r = w.carry()
    finally:
        carry.STEPS = real
    check(r["ok"] is False and "step table" in r["message"], "with no table a carry is refused: " + r["message"])
    check(w.carry_task is None and all(v["mode"] == "idle" for v in w.status().values()), "...and neither robot was put into a carry")
    check(w.carry()["ok"], "with the table loaded the same carry is accepted")
    t = w.carry_task
    check(str(t._ask("grip", ticks=np.int64(35))) == "go lift engage" and t._ask("grip", ticks=35.0) == FAIL_CLOSED and t._ask("grip", ticks=True) == FAIL_CLOSED,
          "the carry turns numpy's integer into a real one, and a float or a bool is still answered 'abort'")  # fmt: skip
    for _ in range(50 * 80):
        w.tick()
        if w.sim.grips or w.carry_task is None:
            break
    check(w.carry_task is not None and len(w.sim.grips) == 4 and w.carry_task.phase == "lift", "the carry runs on the table as far as gripping the bar (four grips, lifting)")
    carry.STEPS = missing
    try:
        w.tick()
    finally:
        carry.STEPS = real
    check(w.carry_task is None and not w.sim.grips and all(v["mode"] == "idle" for v in w.status().values()),
          "a carry whose table disappears is called off on the next tick and the grips are released: " + w.events[-1]["text"])  # fmt: skip


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
