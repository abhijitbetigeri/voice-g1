"""The Lean model and the Python that runs compute the same thing: a differential test.

The proofs in lean/ are about real-number definitions. `lean/CarryProofs/Exec.lean` holds a
runnable twin of each over the rational numbers, proven equal to the real-number one
(`ExecCorrect.lean`). This test runs those twins and the functions of `sim/carry_math.py`
on the same inputs and compares. It needs Lean, so it runs in the cloud:

    cloud/job.sh cloud/model_match.sh lean tools tests/test_model_match.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py

which does

    python3 tests/test_model_match.py gen CASES                 # write the inputs
    (cd lean && lake env lean --run ModelMatch.lean CASES > RESULTS)
    python3 tests/test_model_match.py check CASES RESULTS [path/to/carry_math.py]

What is compared, and how exactly:

  * An input is a rational number, written `numerator/denominator`. Lean computes with it
    exactly. Python computes with the nearest 64-bit float.
  * A number out: the float must be within TOL (1e-13, relative to 1 or to the value if that
    is larger) of Lean's exact result. Floats carry about 1e-16, so this allows rounding and
    nothing else: a leak of 0.96 for 0.97 is out by 1e-2.
  * A yes/no out: must be identical, on every case of kind `e`. Those include each
    threshold exactly (where the code compares a value straight against a constant or a
    parameter), the floats next to it on either side, and 1e-9 either side.
  * Kind `u`: `is_clear` and `share_ok` do arithmetic before they compare
    (`LIFT_CLEAR - CLEAR_SLACK`, `s - 0.5`), so within one rounding of 0.038, 0.42 and 0.58
    a float answer need not be the real-number answer. On the floats right at those
    thresholds the test demands the safe direction only: where the code says yes, the model
    says yes. Each case where the code says no and the model yes is printed as a NOTE.

It does not show that floats and reals agree on inputs it did not try.
"""

from __future__ import annotations

import importlib.util
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOL = Fraction(1, 10**13)
EPS = Fraction(1, 10**9)  # "just either side" of a threshold
MIN_CASES = 2000


def load(path: Path):
    spec = importlib.util.spec_from_file_location("carry_math_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dec(x) -> Fraction:
    """The decimal a number was written as: 0.08 is 2/25, not the float next to it."""
    return Fraction(repr(float(x))) if isinstance(x, float) else Fraction(x)


def around(t: Fraction) -> list[Fraction]:
    return [t, t - EPS, t + EPS]


def beside(x: float) -> list[Fraction]:
    """The floats next to a float, as exact rationals."""
    return [Fraction(math.nextafter(x, -math.inf)), Fraction(math.nextafter(x, math.inf))]


def signed(xs) -> list[Fraction]:
    out: list[Fraction] = []
    for x in xs:
        for v in (Fraction(x), -Fraction(x)):
            if v not in out:
                out.append(v)
    return out


def cases(cm) -> list[tuple[str, str, tuple[Fraction, ...]]]:
    """Every case as (kind, function, arguments). Deterministic."""
    rng = random.Random(20261206)
    out: list[tuple[str, str, tuple[Fraction, ...]]] = []

    def add(fn: str, *args, kind: str = "e"):
        out.append((kind, fn, tuple(Fraction(a) for a in args)))

    def rnd(lo: float, hi: float, digits: int = 6) -> Fraction:
        return Fraction(rng.randint(round(lo * 10**digits), round(hi * 10**digits)), 10**digits)

    step, gain = dec(cm.INTEGRATE_STEP), dec(cm.BALANCE_GAIN)

    # clip: each limit, either side of it, zero, far outside
    for lo, hi in [("-0.3", "0.3"), ("-0.3", "0.45"), ("-0.3", "0.2"), ("-0.2", "0.2"), ("-0.6", "0.6"), ("-0.015", "0.015"), ("-0.08", "0.08")]:
        lo, hi = Fraction(lo), Fraction(hi)
        for x in around(lo) + around(hi) + [Fraction(0), (lo + hi) / 2, lo - 1, hi + 1, -EPS, EPS] + [rnd(-1, 1) for _ in range(8)]:
            add("clip", x, lo, hi)

    # integrate: the band and the dead band exactly, the floats beside them, 1e-9 either
    # side, zero, both signs; the integral at its limit and landing exactly on it
    def errors(band: Fraction, dead: Fraction, band_f: float, dead_f: float) -> list[Fraction]:
        return signed([0, EPS, *around(dead), *beside(dead_f), (dead + band) / 2, *around(band), *beside(band_f), 2 * band, 1])

    axes = [
        (cm.X_BAND, cm.X_DEAD, cm.IX_LIMIT),
        (0.2, cm.X_DEAD, cm.IX_LIMIT),  # the wide band of the `lower` step
        (cm.Y_BAND, cm.Y_DEAD, cm.IY_LIMIT),
        (cm.W_BAND, cm.W_DEAD, cm.IW_LIMIT),
    ]
    for band_f, dead_f, limit_f in axes:
        band, dead, limit = dec(band_f), dec(dead_f), dec(limit_f)
        for e in errors(band, dead, band_f, dead_f):
            for i in [Fraction(0), limit, -limit, limit - EPS, EPS - limit, limit / 2, -limit / 3,
                      limit - e * step, -limit - e * step, limit - e * step + EPS, 2 * limit,
                      rnd(-float(limit), float(limit)), rnd(-float(limit), float(limit))]:  # fmt: skip
                add("integrate", i, e, band, dead, limit)
    for band_f in (cm.X_BAND, 0.2):
        for e in errors(dec(band_f), dec(cm.X_DEAD), band_f, cm.X_DEAD):
            for i in [Fraction(0), dec(cm.IX_LIMIT), -dec(cm.IX_LIMIT), rnd(-0.3, 0.3), rnd(-0.3, 0.3)]:
                add("integrate_forward", i, e, dec(band_f))
    for e in errors(dec(cm.Y_BAND), dec(cm.Y_DEAD), cm.Y_BAND, cm.Y_DEAD):
        for i in [Fraction(0), dec(cm.IY_LIMIT), -dec(cm.IY_LIMIT), rnd(-0.08, 0.08), rnd(-0.08, 0.08)]:
            add("integrate_lateral", i, e)
    for e in errors(dec(cm.W_BAND), dec(cm.W_DEAD), cm.W_BAND, cm.W_DEAD):
        for i in [Fraction(0), dec(cm.IW_LIMIT), -dec(cm.IW_LIMIT), rnd(-0.2, 0.2), rnd(-0.2, 0.2)]:
            add("integrate_yaw", i, e)
    for _ in range(300):  # and anywhere
        band_f, dead_f, limit_f = rng.choice(axes)
        add("integrate", rnd(-0.4, 0.4), rnd(-0.5, 0.5), dec(band_f), dec(dead_f), dec(limit_f))

    # the three commands: exactly at each clip limit, either side, zeros, sign changes
    kpx, kix, back = dec(cm.KP_X), dec(cm.KI_X), dec(cm.V_BACK)
    for vmax in (dec(cm.VMAX), Fraction("0.2"), dec(cm.VMAX_CARRY)):
        for d in (Fraction(0), -EPS, EPS):
            add("forward_cmd", 0, (vmax + d) / kpx, 0, vmax)
            add("forward_cmd", 0, 0, (vmax + d) / kix, vmax)
            add("forward_cmd", vmax + d, 0, 0, vmax)
            add("forward_cmd", 0, (-back + d) / kpx, 0, vmax)
            add("forward_cmd", 0, 0, (-back + d) / kix, vmax)
            add("forward_cmd", d, d, -d, vmax)
        add("forward_cmd", 0, Fraction("-0.04"), dec(cm.IX_LIMIT), vmax)  # the pinned command of finding 4
        add("forward_cmd", vmax, 1, dec(cm.IX_LIMIT), vmax)
        add("forward_cmd", 0, -1, -dec(cm.IX_LIMIT), vmax)
        for _ in range(70):
            add("forward_cmd", rnd(0, 0.3), rnd(-0.5, 0.5), rnd(-0.3, 0.3), vmax)
    for fn, kp, ki, lim, ilim in (("lateral_cmd", cm.KP_Y, cm.KI_Y, cm.SIDE_MAX, cm.IY_LIMIT), ("yaw_cmd", cm.KP_W, cm.KI_W, cm.TURN_MAX, cm.IW_LIMIT)):
        kp, ki, lim, ilim = dec(kp), dec(ki), dec(lim), dec(ilim)
        for sign in (1, -1):
            for d in (Fraction(0), -EPS, EPS):
                add(fn, sign * (lim + d) / kp, 0, lim)
                add(fn, 0, sign * (lim + d) / ki, lim)
                add(fn, sign * d, -sign * d, lim)
            add(fn, sign * 1, sign * ilim, lim)
            add(fn, sign * lim / kp, -sign * ilim, lim)
        add(fn, 0, 0, lim)
        for _ in range(90):
            add(fn, rnd(-0.5, 0.5), rnd(-float(ilim), float(ilim)), lim)
    # lateral_cmd's feed-forward (its fourth argument): the two values the carry uses, one of
    # the other sign, each clip limit exactly and either side, and anywhere
    kp, ki, lim, ilim = dec(cm.KP_Y), dec(cm.KI_Y), dec(cm.SIDE_MAX), dec(cm.IY_LIMIT)
    for ff in (Fraction("-0.09"), Fraction("-0.08"), Fraction("0.09")):
        for sign in (1, -1):
            for d in (Fraction(0), -EPS, EPS):
                add("lateral_cmd", (sign * (lim + d) - ff) / kp, 0, lim, ff)
                add("lateral_cmd", 0, (sign * (lim + d) - ff) / ki, lim, ff)
            add("lateral_cmd", sign * 1, sign * ilim, lim, ff)
        add("lateral_cmd", 0, 0, lim, ff)
        for _ in range(30):
            add("lateral_cmd", rnd(-0.5, 0.5), rnd(-float(ilim), float(ilim)), lim, ff)
    for _ in range(60):
        add("lateral_cmd", rnd(-0.5, 0.5), rnd(-float(ilim), float(ilim)), lim, rnd(-0.2, 0.2))

    # share: the 1 N floor exactly and either side
    for total in around(dec(cm.MIN_LOAD)) + beside(cm.MIN_LOAD) + [Fraction(0), Fraction(-5), Fraction("0.5"), Fraction("58.86"), Fraction(60), Fraction(2)] + [rnd(0, 80) for _ in range(12)]:
        for load_ in [Fraction(0), Fraction("29.43"), total / 2, total, rnd(0, 60)]:
            add("share", load_, total)

    # shift_step: the 1 % dead band exactly and either side; the clamp, and landing exactly on it
    dead, trim = dec(cm.SHARE_DEAD), dec(cm.TRIM_MAX)
    tick = Fraction("0.02")
    for err in signed([0, *around(dead), *beside(cm.SHARE_DEAD), "0.05", "0.08", "0.5"]):
        for shift in [Fraction(0), trim, -trim, trim - EPS, EPS - trim, trim - gain * err * tick, -trim - gain * err * tick, rnd(-0.015, 0.015), rnd(-0.015, 0.015)]:
            add("shift_step", shift, err, tick)
    for _ in range(80):
        add("shift_step", rnd(-0.015, 0.015), rnd(-0.5, 0.5), tick)

    # the lift check's clock
    hold = dec(cm.HOLD_S)
    for good in [Fraction(0), tick, Fraction("0.58"), hold, Fraction("0.3")] + [rnd(0, 1) for _ in range(6)]:
        for ok in (0, 1):
            add("good_step", good, ok, tick)
    for good in around(hold) + beside(cm.HOLD_S) + [Fraction(0), tick, Fraction("0.58"), Fraction("0.62"), Fraction(1)] + [rnd(0, 1.2) for _ in range(25)]:
        add("is_steady", good)

    # is_level: LEVEL and ROLL exactly (they are floats, so exactly representable), the floats
    # beside them, 1e-9 either side, both signs, and the 37 degree roll of the old counterexample
    level, roll = Fraction(cm.LEVEL), Fraction(cm.ROLL)
    tilts = signed([0, *around(level), *beside(cm.LEVEL), "0.01", "0.03"])
    rolls = signed([0, *around(roll), *beside(cm.ROLL), "0.02", "0.05", "0.6435"])
    for t in tilts:
        for r in rolls:
            add("is_level", t, r)
    for _ in range(80):
        add("is_level", rnd(-0.04, 0.04), rnd(-0.06, 0.06))

    # is_clear: 38 mm exactly and 1e-9 either side (kind e); the floats right at it (kind u)
    thr = dec(cm.LIFT_CLEAR) - dec(cm.CLEAR_SLACK)
    for c in around(thr) + [Fraction(0), dec(cm.LIFT_CLEAR), Fraction("0.0961"), Fraction("-0.01"), Fraction("0.0379"), Fraction("0.0381")] + [rnd(-0.02, 0.12) for _ in range(50)]:
        add("is_clear", c)
    at = {float(thr), cm.LIFT_CLEAR - cm.CLEAR_SLACK}
    for f in sorted(at):
        for g in (f, *map(float, beside(f)), *map(float, beside(float(beside(f)[0]))), *map(float, beside(float(beside(f)[1])))):
            at = at | {g}
    for f in sorted(at):
        add("is_clear", Fraction(f), kind="u")

    # share_ok / is_even: 1e-9 either side of 42 % and 58 % (kind e); the floats right at them (kind u)
    half, band = Fraction(1, 2), dec(cm.BALANCED)
    edge = [half - band - EPS, half - band + EPS, half + band - EPS, half + band + EPS]
    for s in [half, *edge, Fraction("0.4"), Fraction("0.6"), Fraction(0), Fraction(1), Fraction("0.45"), Fraction("0.55")] + [rnd(0.3, 0.7) for _ in range(50)]:
        add("share_ok", s)
    for t in (half - band, half + band):
        f = float(t)
        near = {f, *map(float, beside(f))}
        for g in sorted(near):
            near = near | set(map(float, beside(g)))
        for g in sorted(near):
            add("share_ok", Fraction(g), kind="u")
    for sa in [half, *edge, Fraction("0.3"), Fraction("0.7")]:
        for sb in [half, *edge, Fraction("0.3"), Fraction("0.7")]:
            add("is_even", sa, sb)
    for _ in range(40):
        s = rnd(0.35, 0.65)
        add("is_even", s, 1 - s)
    return out


def call(cm, fn: str, a: list[float]):
    if fn == "good_step":
        return cm.good_step(a[0], a[1] != 0, a[2])
    if fn == "is_even":
        return cm.is_even(a)
    return getattr(cm, fn)(*a)


def write_cases(path: Path, cm) -> int:
    rows = cases(cm)
    with open(path, "w") as f:
        for n, (kind, fn, args) in enumerate(rows):
            f.write(f"{kind}{n} {fn} " + " ".join(f"{a.numerator}/{a.denominator}" for a in args) + "\n")
    return len(rows)


def float_notes(cm):
    """Things about floats the comparison above cannot see, measured and printed (never a failure)."""
    dt, good, ticks = 1.0 / 50, 0.0, 0
    while not cm.is_steady(good) and ticks < 1000:
        good, ticks = cm.good_step(good, True, dt), ticks + 1
    exact = math.ceil(dec(cm.HOLD_S) / Fraction(1, 50))
    print(f"NOTE the lift check's clock: adding the float 1/50 reaches HOLD_S after {ticks} ticks ({good!r} s); in exact arithmetic it takes {exact}.")
    thr = cm.LIFT_CLEAR - cm.CLEAR_SLACK
    exact_thr = dec(cm.LIFT_CLEAR) - dec(cm.CLEAR_SLACK)
    side = "above" if Fraction(thr) > exact_thr else "below" if Fraction(thr) < exact_thr else "exactly"
    print(f"NOTE the clearance threshold: the float LIFT_CLEAR - CLEAR_SLACK is {thr!r}, {side} the model's {float(exact_thr)!r} by {float(abs(Fraction(thr) - exact_thr)):.2e} m.")


def check(cases_path: Path, results_path: Path, cm_path: Path) -> int:
    cm = load(cm_path)
    results = {}
    for line in open(results_path):
        tag, _, value = line.strip().partition(" ")
        if tag:
            results[tag] = value
    numbers = bools = ulps = 0
    worst = Fraction(0)
    per_fn: dict[str, int] = {}
    fails: list[str] = []
    notes: list[str] = []
    total = 0
    for line in open(cases_path):
        parts = line.split()
        if not parts:
            continue
        total += 1
        tag, fn, args = parts[0], parts[1], [Fraction(p) for p in parts[2:]]
        per_fn[fn] = per_fn.get(fn, 0) + 1
        shown = f"{fn}({', '.join(repr(float(a)) for a in args)})"
        if tag not in results:
            fails.append(f"{shown}: Lean printed no result")
            continue
        py = call(cm, fn, [float(a) for a in args])
        want = results[tag]
        if isinstance(py, bool):
            if want not in ("true", "false"):
                fails.append(f"{shown}: Python gives a yes/no, Lean gives {want}")
                continue
            model = want == "true"
            if tag.startswith("u"):
                ulps += 1
                if py and not model:
                    fails.append(f"{shown}: the code says yes where the model says no (unsafe direction)")
                elif model and not py:
                    notes.append(f"{shown}: the code says no, the real-number model says yes (rounding; safe direction)")
            else:
                bools += 1
                if py != model:
                    fails.append(f"{shown}: Python {py}, Lean {model}")
            continue
        if want in ("true", "false") or not math.isfinite(py):
            fails.append(f"{shown}: Python gives {py!r}, Lean gives {want}")
            continue
        exact = Fraction(want)
        err = abs(Fraction(py) - exact)
        numbers += 1
        worst = max(worst, err)
        if err > TOL * max(1, abs(exact)):
            fails.append(f"{shown}: Python {py!r}, Lean {float(exact)!r} (off by {float(err):.3e})")
    print(f"{total} cases against {cm_path}: " + ", ".join(f"{k} {v}" for k, v in sorted(per_fn.items())))
    for n in notes:
        print("NOTE " + n)
    float_notes(cm)
    if total < MIN_CASES:
        fails.append(f"only {total} cases; the test is meant to run at least {MIN_CASES}")
    if fails:
        print(f"FAIL model match: {len(fails)} of {total} cases differ. The first of them:")
        for f in fails[:15]:
            print("  " + f)
        return 1
    print(f"PASS model match: {total} cases. {numbers} numbers within {float(TOL):.0e} of Lean's exact value (largest difference {float(worst):.2e}); "
          f"{bools} yes/no answers identical; {ulps} floats at the 38 mm, 42 % and 58 % thresholds answered in the safe direction ({len(notes)} of them stricter than the model).")  # fmt: skip
    return 0


def main(argv: list[str]) -> int:
    default = ROOT / "sim" / "carry_math.py"
    if len(argv) >= 2 and argv[0] == "gen":
        n = write_cases(Path(argv[1]), load(Path(argv[2]) if len(argv) > 2 else default))
        print(f"wrote {n} cases to {argv[1]}")
        return 0
    if len(argv) >= 3 and argv[0] == "check":
        return check(Path(argv[1]), Path(argv[2]), Path(argv[3]) if len(argv) > 3 else default)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
