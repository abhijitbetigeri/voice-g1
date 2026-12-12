"""One check that the thresholds are the same number in Bend, in Python and in Lean.

    python3 tools/check_thresholds.py        # exit 1, and say which, if any differ

The numbers that decide are the whole numbers written once in carry/steps.bend
(`def LIFT_CLEAR() -> U32:` and so on). The Python sources state the same thresholds in
metres, radians, degrees, newtons and seconds, and the Lean proofs are about the numbers
in lean/CarryProofs/Constants.lean (generated from the Python by gen_lean_constants.py).
This script reads all three as text (nothing is imported but sim/carry_math.py, which has
no simulator imports, and nothing is run but a replay of the step's clock) and fails if

  * a threshold in Bend is not the Python number in Bend's unit, exactly;
  * a threshold that Lean also has (the lift check's, SEAT_SIDE, OFF_LINE, the set-down's
    limits on the bar's place and roll, the monitor's tilt and roll limits in the carry) is
    not Lean's number in Bend's unit, exactly;
  * Bend has a threshold this script does not know, or the other way round.

Units of the Bend numbers: dmm (1e-4 m), dmrad (1e-4 rad), mdeg (1e-3 degree), mN,
parts per 10000, ticks.

Times. The Python states a limit in seconds; the step's clock adds 0.02 s a tick in
64-bit floats and the old code went on when `clock > limit`. Bend holds the tick on which
that first becomes true, and compares with "at or after". This script replays the clock:
for 7 s the first tick past the limit is the 351st (the float sum after 350 ticks is just
under 7), for 0.7 s it is the 35th (the sum after 35 ticks is just over 0.7).

cloud/bend_check.sh runs this when `tools` is sent with the Bend files.
"""

from __future__ import annotations

import ast
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_lean_constants as gen  # noqa: E402

ROOT = gen.ROOT
BEND = ROOT / "carry" / "steps.bend"
CARRY = ROOT / "sim" / "carry.py"
CARRY_MATH = ROOT / "sim" / "carry_math.py"
G1SIM = ROOT / "sim" / "g1sim.py"
WORLD = ROOT / "sim" / "world.py"
LEAN = ROOT / "lean" / "CarryProofs" / "Constants.lean"
BEND_CONST = re.compile(r"(?m)^def ([A-Z][A-Z0-9_]*)\(\) -> U32:\n  (\d+)$")
LEAN_CONST = re.compile(r"(?m)^def ([A-Z][A-Z0-9_]*) : ℝ := ([0-9.]+)$")


class Mismatch(Exception):
    pass


def frac(path: Path, name: str) -> Fraction:
    """A constant of a Python source as the exact decimal it is written as."""
    return Fraction(gen.decimal(gen.literal(path, name), name))


def whole(x: Fraction, what: str) -> int:
    if x.denominator != 1:
        raise Mismatch(f"{what} = {float(x)} is not a whole number in Bend's unit")
    return int(x)


def degrees_of(path: Path, name: str) -> Fraction:
    """The 1.5 of `NAME = math.radians(1.5)`."""
    e = gen.top_level(path).get(name)
    if not (isinstance(e, ast.Call) and ast.unparse(e.func) == "math.radians" and len(e.args) == 1 and isinstance(e.args[0], ast.Constant)):
        raise Mismatch(f"{path.name}: {name} is no longer math.radians(<number>)")
    return Fraction(repr(float(e.args[0].value)))


def first_tick(limit: Fraction, hz: int, strict: bool = True) -> int:
    """The first tick on which the step's float clock is past `limit` seconds (or at it)."""
    target, dt, t = float(limit), 1.0 / hz, 0.0
    for n in range(1, 10**6):
        t += dt
        if t > target or (not strict and t >= target):
            return n
    raise Mismatch(f"the clock never passes {target} s")


def expected() -> tuple[dict[str, tuple[int, str]], dict[str, Fraction]]:
    """Bend name -> (the whole number the Python sources give, where from), and Lean's constants."""
    c = lambda name: frac(CARRY, name)  # noqa: E731
    m = lambda name: frac(CARRY_MATH, name)  # noqa: E731
    g = lambda name: frac(G1SIM, name)  # noqa: E731
    hz = int(gen.one_match(WORLD, r"^\s*dt = 1\.0 / (\d+)\s*$", "the control tick"))
    out: dict[str, tuple[int, str]] = {}

    def put(bend: str, value: Fraction, src: str):
        out[bend] = (whole(value, bend), src)

    def length(bend: str, name: str):
        put(bend, c(name) * 10000, f"{name} = {float(c(name))} m in sim/carry.py")

    def angle(bend: str, name: str):
        put(bend, c(name) * 10000, f"{name} = {float(c(name))} rad in sim/carry.py")

    def clock(bend: str, name: str):
        n = first_tick(c(name), hz)
        out[bend] = (n, f"{name} = {float(c(name))} s in sim/carry.py: the clock is first past it on tick {n}")

    def count(bend: str, name: str):
        out[bend] = (whole(c(name), bend), f"{name} = {int(c(name))} in sim/carry.py")

    length("APPROACH_FORE", "APPROACH_FORE"); length("APPROACH_SIDE", "APPROACH_SIDE"); angle("APPROACH_YAW", "APPROACH_YAW"); clock("APPROACH_LATE", "APPROACH_LATE_S")  # noqa: E702
    clock("READY_TURNED", "READY_TURNED_S"); length("READY_HANDS", "READY_HANDS"); clock("READY_LATE", "READY_LATE_S")  # noqa: E702
    length("REACH_FORE", "REACH_FORE"); length("REACH_SIDE", "REACH_SIDE"); angle("REACH_YAW", "REACH_YAW"); length("REACH_OFF", "OFF_LINE"); clock("REACH_LATE", "REACH_LATE_S")  # noqa: E702
    length("SEAT_HANDS", "SEAT_HANDS"); length("SEAT_SIDE", "SEAT_SIDE"); length("SEAT_FAR", "SEAT_FAR")  # noqa: E702
    put("SEAT_SQUARE", c("SEAT_SQUARE_DEG") * 1000, f"SEAT_SQUARE_DEG = {float(c('SEAT_SQUARE_DEG'))} degrees in sim/carry.py")
    clock("SEAT_MIN", "SEAT_MIN_S"); clock("SEAT_LATE", "SEAT_LATE_S"); clock("GRIP_CLOSED", "GRIP_CLOSED_S")  # noqa: E702
    put("LIFT_CLEAR", (m("LIFT_CLEAR") - m("CLEAR_SLACK")) * 10000, "LIFT_CLEAR - CLEAR_SLACK in sim/carry_math.py, m")
    for bend_name, name in (("LIFT_TILT", "LEVEL"), ("LIFT_ROLL", "ROLL")):
        deg = degrees_of(CARRY_MATH, name)
        put(bend_name, deg * 1000, f"{name} = math.radians({float(deg)}) in sim/carry_math.py, degrees")
    put("LIFT_SHARE", m("BALANCED") * 10000, "BALANCED in sim/carry_math.py")
    n = first_tick(m("HOLD_S"), hz, strict=False)
    out["LIFT_HOLD"] = (n, f"HOLD_S = {float(m('HOLD_S'))} s in sim/carry_math.py: the clock first reaches it on tick {n}")
    clock("LIFT_LATE", "LIFT_LATE_S")
    length("CARRY_LEFT", "CARRY_LEFT"); length("CARRY_BAR", "CARRY_BAR"); clock("CARRY_MIN", "CARRY_MIN_S"); clock("CARRY_LATE", "CARRY_LATE_S")  # noqa: E702
    length("LOWER_UP", "LOWER_UP"); length("LOWER_BAR", "LOWER_BAR")  # noqa: E702
    put("LOWER_ROLL", c("LOWER_ROLL_DEG") * 1000, f"LOWER_ROLL_DEG = {float(c('LOWER_ROLL_DEG'))} degrees in sim/carry.py")
    put("LOWER_LOAD", c("LOWER_LOAD") * 1000, f"LOWER_LOAD = {float(c('LOWER_LOAD'))} N in sim/carry.py")
    clock("LOWER_REST", "LOWER_REST_S"); clock("LOWER_LATE", "LOWER_LATE_S"); clock("LETGO_OPENED", "LETGO_OPENED_S"); clock("LETGO_AWAY", "LETGO_AWAY_S")  # noqa: E702
    length("RETREAT_AHEAD", "RETREAT_AHEAD"); clock("RETREAT_MIN", "RETREAT_MIN_S"); clock("RETREAT_LATE", "RETREAT_LATE_S")  # noqa: E702
    put("RETREAT_BAR", (g("POST_H") + g("BEAM_HX")) * 10000, "POST_H + BEAM_HX in sim/g1sim.py, m")
    put("TIP_LEAN", c("TIP_DEG") * 1000, f"TIP_DEG = {float(c('TIP_DEG'))} degrees in sim/carry.py")
    for q in ("LEAN", "HAND", "TILT", "RATE", "SLIP"):
        for s in ("LIFT", "CARRY", "LOWER"):
            count(f"MON_{q}_{s}", f"ENV_{q}_{s}")
    count("MON_ROLL_CARRY", "ENV_ROLL_CARRY")
    out["NO_LIMIT"] = (2**32 - 1, "the largest U32")

    lean = {name: Fraction(value) for name, value in LEAN_CONST.findall(LEAN.read_text().split("namespace CarryExec")[0])} if LEAN.exists() else {}
    return out, lean


def lean_values(lean: dict[str, Fraction]) -> dict[str, tuple[Fraction, str]]:
    """Bend name -> (what Lean's constants give in Bend's unit, the Lean expression)."""
    need = ("LIFT_CLEAR", "CLEAR_SLACK", "LEVEL_DEG", "ROLL_DEG", "BALANCED", "HOLD_S", "TICK", "SEAT_SIDE", "OFF_LINE", "LOWER_BAR", "LOWER_ROLL_DEG", "ENV_TILT_CARRY", "ENV_ROLL_CARRY")
    missing = [n for n in need if n not in lean]
    if missing:
        raise Mismatch(f"lean/CarryProofs/Constants.lean has no {', '.join(missing)} (regenerate it: tools/gen_lean_constants.py)")
    return {
        "LIFT_CLEAR": ((lean["LIFT_CLEAR"] - lean["CLEAR_SLACK"]) * 10000, "(LIFT_CLEAR - CLEAR_SLACK) * 10000"),
        "LIFT_TILT": (lean["LEVEL_DEG"] * 1000, "LEVEL_DEG * 1000"),
        "LIFT_ROLL": (lean["ROLL_DEG"] * 1000, "ROLL_DEG * 1000"),
        "LIFT_SHARE": (lean["BALANCED"] * 10000, "BALANCED * 10000"),
        "LIFT_HOLD": (lean["HOLD_S"] / lean["TICK"], "HOLD_S / TICK"),
        "SEAT_SIDE": (lean["SEAT_SIDE"] * 10000, "SEAT_SIDE * 10000"),
        "REACH_OFF": (lean["OFF_LINE"] * 10000, "OFF_LINE * 10000"),
        "LOWER_BAR": (lean["LOWER_BAR"] * 10000, "LOWER_BAR * 10000"),
        "LOWER_ROLL": (lean["LOWER_ROLL_DEG"] * 1000, "LOWER_ROLL_DEG * 1000"),
        "MON_TILT_CARRY": (lean["ENV_TILT_CARRY"], "ENV_TILT_CARRY"),
        "MON_ROLL_CARRY": (lean["ENV_ROLL_CARRY"], "ENV_ROLL_CARRY"),
    }


def main() -> int:
    for path in (BEND, CARRY, CARRY_MATH, G1SIM, WORLD, LEAN):
        if not path.exists():
            print(f"FAIL: {path.relative_to(ROOT)} was not sent, so the thresholds cannot be compared.")
            print("Run: cloud/job.sh cloud/bend_check.sh gate carry LAWS.bend PROOF.bend tools tests/__init__.py tests/test_raw.py sim/__init__.py sim/steps.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py lean/CarryProofs/Constants.lean")
            return 1
    bend = {name: int(value) for name, value in BEND_CONST.findall(BEND.read_text())}
    try:
        want, lean = expected()
        in_lean = lean_values(lean)
    except (Mismatch, gen.Stale) as e:
        print(f"FAIL: {e}")
        return 1
    bad = []
    for name in sorted(set(bend) | set(want)):
        if name not in want:
            bad.append(f"carry/steps.bend has {name} = {bend[name]}, which this script does not know: say in tools/check_thresholds.py which Python number it is")
        elif name not in bend:
            bad.append(f"carry/steps.bend has no {name} (the Python sources give {want[name][0]}: {want[name][1]})")
        elif bend[name] != want[name][0]:
            bad.append(f"{name}: Bend has {bend[name]}, the Python sources give {want[name][0]} ({want[name][1]})")
        if name in in_lean and name in bend and in_lean[name][0] != bend[name]:
            bad.append(f"{name}: Bend has {bend[name]}, lean/CarryProofs/Constants.lean gives {float(in_lean[name][0])} ({in_lean[name][1]})")
    for name in sorted(want):
        mark = f"   = Lean {in_lean[name][1]}" if name in in_lean else ""
        print(f"  {name:<16} {bend.get(name, '-'):>10}   {want[name][1]}{mark}")
    if bad:
        print("FAIL: Bend, Python and Lean do not state the same thresholds:")
        for b in bad:
            print("  " + b)
        return 1
    print(f"thresholds: all {len(bend)} in carry/steps.bend are the Python sources' numbers in Bend's units; {len(in_lean)} of them are also in lean/CarryProofs/Constants.lean and equal there")
    return 0


if __name__ == "__main__":
    sys.exit(main())
