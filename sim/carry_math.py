"""The carry's arithmetic, on its own: plain numbers in, plain numbers and yes/no out.

`sim/carry.py` measures things in the simulator and calls these functions; nothing here
imports the simulator, numpy or the step table. That is what lets the Lean proofs in
`lean/` be tied to the code that runs:

  * every constant below is written into `lean/CarryProofs/Constants.lean` by
    `tools/gen_lean_constants.py`, and the cloud check fails if the two differ;
  * every function below has a twin in `lean/CarryProofs/Exec.lean` (exact rational
    arithmetic), proven equal to the real-number definition the theorems are about, and
    `tests/test_model_match.py` runs both on the same few thousand inputs.

So when changing a formula here, change its twin too; the test fails until they agree.
Keep the order of the operations as written: the simulator's traces depend on the last bit.

What this does not make true: the proofs are about real numbers, these functions compute
in 64-bit floats. The test bounds the difference on its inputs (see lean/README.md).
"""

from __future__ import annotations

import math

# ---- the lift check (the `lift` step of CarryTask.tick) ---------------------------------

LIFT_CLEAR = 0.05  # carry the bar this far above where it rested
CLEAR_SLACK = 0.012  # ... and count it as clear of the rack from this much short of that
BALANCED = 0.08  # each robot must carry 50% +/- this much of the weight before they move
LEVEL = math.radians(1.5)  # the bar's long axis must be this close to level
# ... and the bar must not be rolled about its long axis by this much or more. Without it
# a bar could pass "clear" and "level" with an edge of its section below the rack top
# (lean/CarryProofs/Roll.lean). Chosen from measurement: see the note in lean/README.md.
ROLL = math.radians(2.0)
HOLD_S = 0.6  # ... and the bar must stay lifted, level and balanced this long
MIN_LOAD = 1.0  # N. With the hands carrying this little or less in total, nobody has a share

# ---- load balance (CarryTask._balance) ---------------------------------------------------

BALANCE_GAIN, TRIM_MAX = 0.15, 0.015  # m/s per unit of share error; m
SHARE_DEAD = 0.01  # a smoothed share within this of one half is left alone

# ---- position hold (CarryTask._drive) ----------------------------------------------------

LEAK_OUT = 0.97  # per tick, while the error is outside the band: the integral drains
LEAK_DEAD = 0.995  # per tick, inside the dead band: it drains slowly
INTEGRATE_STEP = 0.02  # s of error added per tick inside the band
X_BAND, X_DEAD, IX_LIMIT = 0.08, 0.015, 0.3  # forward: band (m), dead band (m), limit of the integral
# Y_DEAD was 0.012, which is the seat step's own limit on how far the hands may be from
# centred on their slot: the sideways error parked on the limit of the test it had to pass.
Y_BAND, Y_DEAD, IY_LIMIT = 0.06, 0.006, 0.08  # sideways
W_BAND, W_DEAD, IW_LIMIT = 0.35, 0.02, 0.2  # heading (rad)
KP_X, KI_X = 1.5, 1.2  # forward command: gain on the error, gain on its integral
KP_Y, KI_Y = 1.5, 1.0  # sideways
# KI_W was 1.5. With scripted arms the policy has to be asked for about -0.4 rad/s to walk
# straight; an integral worth at most 1.5 x 0.2 = 0.3 rad/s sat on its limit and left the
# rest to the proportional term, as 3 to 5 degrees of heading error (sim/carry.py, "standing
# square at the pickup rack"). At 3.0 it is worth 0.6 rad/s, which is TURN_MAX: the integral
# alone can now hold the turn command on its clip, and no further.
KP_W, KI_W = 1.5, 3.0  # turning
V_BACK = 0.3  # m/s: the forward command is never below minus this
VMAX, SIDE_MAX, TURN_MAX = 0.3, 0.2, 0.6  # the default limits of the three commands
VMAX_CARRY = 0.45  # m/s: the largest forward limit any step asks for (walking with the bar)


def clip(x: float, lo: float, hi: float) -> float:
    """`numpy.clip(x, lo, hi)` for plain numbers: `minimum(maximum(x, lo), hi)`."""
    return min(max(x, lo), hi)


# ---- position hold -----------------------------------------------------------------------


def integrate(i: float, e: float, band: float, dead: float, limit: float) -> float:
    """One tick of an integral of the position hold: `i` is the integral, `e` the error.

    Outside the band it drains; inside the dead band it drains slowly; in between it adds
    the error and is clamped to `limit`.
    """
    if abs(e) > band:
        return i * LEAK_OUT
    return clip(i + e * INTEGRATE_STEP, -limit, limit) if abs(e) > dead else i * LEAK_DEAD


def integrate_forward(ix: float, bx: float, band: float = X_BAND) -> float:
    return integrate(ix, bx, band, X_DEAD, IX_LIMIT)


def integrate_lateral(iy: float, by: float) -> float:
    return integrate(iy, by, Y_BAND, Y_DEAD, IY_LIMIT)


def integrate_yaw(iw: float, yerr: float) -> float:
    return integrate(iw, yerr, W_BAND, W_DEAD, IW_LIMIT)


def forward_cmd(v_ff: float, bx: float, ix: float, vmax: float = VMAX) -> float:
    """Forward speed asked of the walking policy, m/s: feed-forward, error and integral."""
    return clip(v_ff + KP_X * bx + KI_X * ix, -V_BACK, vmax)


def lateral_cmd(by: float, iy: float, side: float = SIDE_MAX, y_ff: float = 0.0) -> float:
    """Sideways speed asked of the walking policy, m/s: feed-forward, error and integral.

    `y_ff` is new (it is 0 everywhere but at the pickup rack). With 0 the result is the old
    `clip(KP_Y * by + KI_Y * iy, -side, side)`: adding 0.0 first changes nothing but the sign
    of a zero.
    """
    return clip(y_ff + KP_Y * by + KI_Y * iy, -side, side)


def yaw_cmd(yerr: float, iw: float, turn: float = TURN_MAX) -> float:
    """Turning rate asked of the walking policy, rad/s."""
    return clip(KP_W * yerr + KI_W * iw, -turn, turn)


# ---- load balance ------------------------------------------------------------------------


def share(load: float, total: float) -> float:
    """A robot's fraction of the total hand load, or 0 when the hands carry (almost) nothing."""
    return load / total if total > MIN_LOAD else 0.0


def shift_step(shift: float, err: float, dt: float) -> float:
    """One tick of a robot's load-shifting height, m. `err` is its smoothed share minus one half."""
    if abs(err) > SHARE_DEAD:
        return clip(shift + BALANCE_GAIN * err * dt, -TRIM_MAX, TRIM_MAX)
    return shift


# ---- the lift check ----------------------------------------------------------------------


def is_clear(clear: float) -> bool:
    """`clear` is how far the bar's centre is above where it rested on the rack, m."""
    return clear > LIFT_CLEAR - CLEAR_SLACK


def is_level(tilt: float, roll: float) -> bool:
    """`tilt`: the long axis from level, rad. `roll`: the section turned about that axis, rad."""
    return abs(tilt) < LEVEL and abs(roll) < ROLL


def share_ok(s: float) -> bool:
    """One robot's share of the load is within the band around one half."""
    return abs(s - 0.5) < BALANCED


def is_even(shares) -> bool:
    return all(share_ok(s) for s in shares)


def good_step(good: float, ok: bool, dt: float) -> float:
    """The lift check's clock: time it has passed without a break, s."""
    return good + dt if ok else 0.0


def is_steady(good: float) -> bool:
    return good >= HOLD_S
