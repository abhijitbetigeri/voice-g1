"""Write lean/CarryProofs/Constants.lean from the numbers in the Python sources.

    python3 tools/gen_lean_constants.py            # rewrite the Lean file
    python3 tools/gen_lean_constants.py --check    # exit 1 (and print the diff) if the file is stale

The Lean proofs must be about the numbers the simulator runs with. So no number is typed
into the Lean files by hand: this script reads each one from the Python source and writes

  * `Carry.X : ℝ`       the constant the theorems are about,
  * `CarryExec.X : ℚ`  the same number for the runnable twins (lean/CarryProofs/Exec.lean),
  * `CarryExec.X_cast` a proof that the two are the same number.

`cloud/lean_check.sh` and `cloud/model_match.sh` run it with `--check` first and stop if
the Lean file differs by a single character from what the Python sources give.

Where each number comes from:

  sim/carry_math.py   imported (it has no simulator imports): every upper-case number in it
  sim/carry.py        read as text, not imported: SPACING, SEAT_SIDE, OFF_LINE, the set-down's
                      limits on where the bar is let go (LOWER_BAR, LOWER_ROLL_DEG), and the
                      envelope numbers the Lean corollaries are stated with: the monitor's
                      tilt and roll limits in the carry (ENV_TILT_CARRY, ENV_ROLL_CARRY,
                      enforced by the monitor) and two measured bounds that nothing
                      enforces (MEASURED_ACC_WALK, MEASURED_MID_CARRY)
  sim/g1sim.py        read as text: BEAM_HX/HY/HZ, BEAM_MASS, RACK_TOP, GRIP_K[2], gravity
  sim/world.py        read as text: the control tick, `dt = 1.0 / 50`

How a Python float becomes a Lean number: a float written as a short decimal in the
source (0.05) becomes that decimal exactly (1/20), which is the number that was meant; the
float differs from it by rounding, and tests/test_model_match.py bounds what that does.
`math.radians(x)` has no short decimal, so LEVEL and ROLL become the exact value of the
float the code compares against (a fraction with a power of two below), and the degrees
are kept beside them as LEVEL_DEG and ROLL_DEG.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import importlib.util
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "lean" / "CarryProofs" / "Constants.lean"

# (Lean name, where it comes from, what it is). Order is the order in the Lean file.
G1SIM = [
    ("BEAM_HX", "half the bar's fore-aft thickness, m (a 6 cm square section)"),
    ("BEAM_HY", "half the bar's length, m (the bar is 2.6 m long)"),
    ("BEAM_HZ", "half the bar's height, m"),
    ("BEAM_MASS", "the bar's mass, kg"),
    ("RACK_TOP", "height of the top of the rack posts, m. The bar rests on them"),
]
CARRY = [
    ("SPACING", "each robot stands this far to one side of the bar's centre, m"),
    ("SEAT_SIDE", "the `seat` step wants each robot's hands this close to centred on its slot, m"),
    ("OFF_LINE", "a robot further than this off its line after `reach` calls the carry off, m"),
    ("LOWER_BAR", "the set-down lets go only with the bar's centre less than this from the far rack, fore-aft, m. Enforced: carry/steps.bend `LOWER_BAR`"),
    ("LOWER_ROLL_DEG", "... and with its section turned less than this about its long axis, degrees. Enforced: carry/steps.bend `LOWER_ROLL`"),
    ("ENV_TILT_CARRY", "the monitor's limit on the bar's tilt in the carry, millidegrees. Enforced: carry/steps.bend `MON_TILT_CARRY`"),
    ("ENV_ROLL_CARRY", "the monitor's limit on the bar's roll in the carry, millidegrees. Enforced: carry/steps.bend `MON_ROLL_CARRY`"),
    ("MEASURED_ACC_WALK", "MEASURED, NOT ENFORCED: the largest vertical acceleration of the bar while walking in 308 delivered carries, mm/s^2"),
    ("MEASURED_MID_CARRY", "MEASURED, NOT ENFORCED: the largest distance, along the bar, of a robot's hand midpoint from the planned 0.5 m in the carry step of 308 delivered carries, tenths of a mm"),
]
CARRY_MATH = [
    ("LIFT_CLEAR", "the bar is asked to ride this far above where it rested, m"),
    ("CLEAR_SLACK", "the lift check counts the bar as clear from this much short of LIFT_CLEAR, m"),
    ("BALANCED", "each robot's share of the load must be within this of one half"),
    ("HOLD_S", "the lift check must hold this long, s"),
    ("MIN_LOAD", "with the hands carrying this little or less in total, nobody has a share, N"),
    ("BALANCE_GAIN", "load-shift speed per unit of share error, m/s"),
    ("TRIM_MAX", "the load-shifting height is clamped to this either way, m"),
    ("SHARE_DEAD", "a smoothed share within this of one half is left alone"),
    ("LEAK_OUT", "integrals of the position hold: factor per tick outside the band"),
    ("LEAK_DEAD", "... factor per tick inside the dead band"),
    ("INTEGRATE_STEP", "... seconds of error added per tick in between"),
    ("X_BAND", "forward hold: band, m"),
    ("X_DEAD", "forward hold: dead band, m"),
    ("IX_LIMIT", "forward hold: limit of the integral"),
    ("Y_BAND", "sideways hold: band, m"),
    ("Y_DEAD", "sideways hold: dead band, m"),
    ("IY_LIMIT", "sideways hold: limit of the integral"),
    ("W_BAND", "heading hold: band, rad"),
    ("W_DEAD", "heading hold: dead band, rad"),
    ("IW_LIMIT", "heading hold: limit of the integral"),
    ("KP_X", "forward command: gain on the error"),
    ("KI_X", "forward command: gain on the integral"),
    ("KP_Y", "sideways command: gain on the error"),
    ("KI_Y", "sideways command: gain on the integral"),
    ("KP_W", "turning command: gain on the error"),
    ("KI_W", "turning command: gain on the integral"),
    ("V_BACK", "the forward command is never below minus this, m/s"),
    ("VMAX", "default upper limit of the forward command, m/s"),
    ("SIDE_MAX", "default limit of the sideways command, m/s"),
    ("TURN_MAX", "default limit of the turning command, rad/s"),
    ("VMAX_CARRY", "the largest forward limit any step asks for, m/s"),
]
ANGLES = [  # math.radians(...) in carry_math.py
    ("LEVEL", "the lift check's limit on the bar's tilt, rad"),
    ("ROLL", "the lift check's limit on the bar's roll about its long axis, rad"),
]


class Stale(Exception):
    pass


def top_level(path: Path) -> dict[str, ast.expr]:
    """Name -> the expression assigned to it at the top level of a Python file (not run)."""
    out: dict[str, ast.expr] = {}
    for node in ast.parse(path.read_text()).body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target, value = node.targets[0], node.value
        if isinstance(target, ast.Name):
            out[target.id] = value
        elif isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts):
            for t, v in zip(target.elts, value.elts):
                if isinstance(t, ast.Name):
                    out[t.id] = v
    return out


def literal(path: Path, name: str) -> float:
    exprs = top_level(path)
    if name not in exprs:
        raise Stale(f"{path.name} no longer assigns {name} at its top level")
    value = ast.literal_eval(exprs[name])
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Stale(f"{path.name}: {name} is not a plain number")
    return float(value)


def one_match(path: Path, pattern: str, what: str) -> str:
    found = set(re.findall(pattern, path.read_text(), flags=re.M))
    if len(found) != 1:
        raise Stale(f"{path.name}: expected exactly one value for {what}, found {sorted(found)}")
    return found.pop()


def decimal(x: float, name: str) -> str:
    """The short decimal a float was written as. Refuses floats that are not short decimals."""
    text = repr(float(x))
    if not re.fullmatch(r"\d+\.\d+", text) or len(text.replace(".", "").strip("0")) > 8:
        raise Stale(f"{name} = {text} is not a short decimal; decide how Lean should hold it (see ANGLES)")
    return text


def collect(carry_math: Path) -> list[tuple[str, str, str, str]]:
    """(Lean name, Lean value, Python source, description) for every constant."""
    rows: list[tuple[str, str, str, str]] = []
    g1 = ROOT / "sim" / "g1sim.py"
    for name, what in G1SIM:
        rows.append((name, decimal(literal(g1, name), name), f"`{name}` in sim/g1sim.py", what))
    grip = top_level(g1).get("GRIP_K")
    if not (isinstance(grip, ast.Call) and grip.args):
        raise Stale("g1sim.py: GRIP_K is no longer np.array([...])")
    grip_k = ast.literal_eval(grip.args[0])
    rows.append(("GRIP_K_Z", decimal(grip_k[2], "GRIP_K[2]"), "`GRIP_K[2]` in sim/g1sim.py", "the grip spring's vertical stiffness per hand, N/m"))
    gravity = one_match(g1, r"set_gravity\(\(0\.0, 0\.0, -([0-9.]+)\)\)", "gravity")
    rows.append(("GRAVITY", decimal(float(gravity), "gravity"), "`set_gravity((0.0, 0.0, -9.81))` in sim/g1sim.py", "gravity, m/s^2"))
    hz = one_match(ROOT / "sim" / "world.py", r"^\s*dt = 1\.0 / (\d+)\s*$", "the control tick")
    rows.append(("TICK", decimal(1.0 / int(hz), "tick"), f"`dt = 1.0 / {hz}` in sim/world.py", "the control tick, s"))
    for name, what in CARRY:
        rows.append((name, decimal(literal(ROOT / "sim" / "carry.py", name), name), f"`{name}` in sim/carry.py", what))

    spec = importlib.util.spec_from_file_location("carry_math_for_lean", carry_math)
    cm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cm)
    listed = {n for n, _ in CARRY_MATH} | {n for n, _ in ANGLES}
    numbers = {n for n, v in vars(cm).items() if n.isupper() and isinstance(v, (int, float)) and not isinstance(v, bool)}
    if numbers != listed:
        raise Stale(f"carry_math.py and this script disagree on which constants exist: only in Python {sorted(numbers - listed)}, only here {sorted(listed - numbers)}")
    for name, what in CARRY_MATH:
        rows.append((name, decimal(getattr(cm, name), name), f"`{name}` in sim/carry_math.py", what))
    exprs = top_level(carry_math)
    for name, what in ANGLES:
        e = exprs.get(name)
        ok = isinstance(e, ast.Call) and ast.unparse(e.func) == "math.radians" and len(e.args) == 1 and isinstance(e.args[0], ast.Constant)
        if not ok:
            raise Stale(f"carry_math.py: {name} is no longer math.radians(<number>)")
        deg = float(e.args[0].value)
        value = getattr(cm, name)
        if math.radians(deg) != value:
            raise Stale(f"carry_math.py: {name} is not math.radians({deg})")
        num, den = value.as_integer_ratio()
        rows.append((name, f"{num} / {den}", f"`{name} = math.radians({deg})` in sim/carry_math.py, the float exactly ({value!r})", what))
        rows.append((f"{name}_DEG", decimal(deg, name + " degrees"), f"the `{deg}` in `{name} = math.radians({deg})`, sim/carry_math.py", what.replace(", rad", ", in degrees")))
    return rows


def render(rows: list[tuple[str, str, str, str]]) -> str:
    out = [
        "/-",
        "GENERATED by tools/gen_lean_constants.py from the Python sources. Do not edit.",
        "",
        "To change a number: change it in the Python file named beside it, run",
        "`python3 tools/gen_lean_constants.py`, and rerun the checks. cloud/lean_check.sh and",
        "cloud/model_match.sh regenerate this file and fail if it differs.",
        "",
        "`Carry.X : ℝ` is the number the theorems are about. `CarryExec.X : ℚ` is the same number",
        "for the runnable twins in Exec.lean, and `CarryExec.X_cast` proves they are the same.",
        "A float written as a short decimal in the Python is that decimal here, exactly. LEVEL and",
        "ROLL (`math.radians` of a number) are the float's exact value; LEVEL_DEG and ROLL_DEG keep",
        "the degrees, and Derived.lean proves how close the two are.",
        "-/",
        "import Mathlib",
        "",
        "set_option autoImplicit false",
        "",
        "namespace Carry",
        "",
        "noncomputable section",
        "",
    ]
    for name, value, src, what in rows:
        out += [f"/-- {src}: {what}. -/", f"def {name} : ℝ := {value}", ""]
    out += ["end", "", "end Carry", "", "namespace CarryExec", ""]
    for name, value, _src, _what in rows:
        out += [f"/-- `Carry.{name}` as a rational number. -/", f"def {name} : ℚ := {value}", ""]
    for name, _value, _src, _what in rows:
        out += [
            f"theorem {name}_cast : (({name} : ℚ) : ℝ) = Carry.{name} := by",
            f"  norm_num [{name}, Carry.{name}]",
            "",
        ]
    out += ["end CarryExec", ""]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="do not write; exit 1 if the Lean file is stale")
    ap.add_argument("--carry-math", default=str(ROOT / "sim" / "carry_math.py"), help="read the pure module from here (for a deliberately wrong copy)")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    try:
        rows = collect(Path(args.carry_math))
    except Stale as e:
        print(f"FAIL: {e}")
        return 1
    text = render(rows)
    out = Path(args.out)
    if not args.check:
        out.write_text(text)
        print(f"wrote {out} ({len(rows)} constants)")
        return 0
    have = out.read_text() if out.exists() else ""
    if have == text:
        print(f"constants: {out.name} matches the Python sources ({len(rows)} constants)")
        return 0
    print(f"FAIL: {out} does not match the Python sources. Differences (- Lean file, + what the Python gives):")
    diff = list(difflib.unified_diff(have.splitlines(), text.splitlines(), "Constants.lean", "from Python", lineterm="", n=0))
    print("\n".join(diff[:60]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
