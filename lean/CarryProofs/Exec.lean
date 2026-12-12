/-
Runnable twins of the model's definitions: the same formulas over the rational numbers ℚ,
where Lean can compute them exactly.

The theorems are about real numbers, and a real number cannot be run. So each definition
the code's arithmetic is modelled by has a twin here, written the same way with ℚ for ℝ:

    sim/carry_math.py       twin (CarryExec.)     the real-number definition (Carry.)
    clip                    clip                  clip
    integrate               integrate             codeIntegrate
    integrate_forward       integrateForward      codeIntegrate with X_DEAD, IX_LIMIT
    integrate_lateral       integrateLateral      codeIntegrate with Y_BAND, Y_DEAD, IY_LIMIT
    integrate_yaw           integrateYaw          codeIntegrate with W_BAND, W_DEAD, IW_LIMIT
    forward_cmd             cmdForward            cmdForward
    lateral_cmd             cmdLateral            cmdLateral
    yaw_cmd                 cmdYaw                cmdYaw
    share                   share                 share
    shift_step              shiftStep             codeShiftStep
    is_clear                clearOk               clearOk
    is_level                levelOk               levelOk
    share_ok                shareOk               shareOk
    is_even                 evenOk                evenOk
    good_step               goodStep              goodStep
    is_steady               steadyOk              steadyOk

ExecCorrect.lean proves each twin equal to its real-number definition on every rational
input. ModelMatch.lean (run by cloud/model_match.sh) evaluates the twins on a few thousand
inputs and tests/test_model_match.py compares the results with what the Python computes.

Nothing in this file is `noncomputable`: it has to run.
-/
import CarryProofs.Constants

set_option autoImplicit false

namespace CarryExec

/-- `carry_math.clip(x, lo, hi)`: `min(max(x, lo), hi)`. -/
def clip (x lo hi : ℚ) : ℚ := min (max x lo) hi

/-- `carry_math.integrate(i, e, band, dead, limit)`. -/
def integrate (i e band dead limit : ℚ) : ℚ :=
  if band < |e| then i * LEAK_OUT
  else if dead < |e| then clip (i + e * INTEGRATE_STEP) (-limit) limit
  else i * LEAK_DEAD

/-- `carry_math.integrate_forward(ix, bx, band)`. -/
def integrateForward (ix bx band : ℚ) : ℚ := integrate ix bx band X_DEAD IX_LIMIT

/-- `carry_math.integrate_lateral(iy, by)`. -/
def integrateLateral (iy ey : ℚ) : ℚ := integrate iy ey Y_BAND Y_DEAD IY_LIMIT

/-- `carry_math.integrate_yaw(iw, yerr)`. -/
def integrateYaw (iw yerr : ℚ) : ℚ := integrate iw yerr W_BAND W_DEAD IW_LIMIT

/-- `carry_math.forward_cmd(v_ff, bx, ix, vmax)`. -/
def cmdForward (vff bx ix vmax : ℚ) : ℚ := clip (vff + KP_X * bx + KI_X * ix) (-V_BACK) vmax

/-- `carry_math.lateral_cmd(by, iy, side, y_ff)`. -/
def cmdLateral (ey iy side yff : ℚ) : ℚ := clip (yff + KP_Y * ey + KI_Y * iy) (-side) side

/-- `carry_math.yaw_cmd(yerr, iw, turn)`. -/
def cmdYaw (yerr iw turn : ℚ) : ℚ := clip (KP_W * yerr + KI_W * iw) (-turn) turn

/-- `carry_math.share(load, total)`. -/
def share (L T : ℚ) : ℚ := if MIN_LOAD < T then L / T else 0

/-- `carry_math.shift_step(shift, err, dt)`. -/
def shiftStep (shift err dt : ℚ) : ℚ :=
  if SHARE_DEAD < |err| then clip (shift + BALANCE_GAIN * err * dt) (-TRIM_MAX) TRIM_MAX
  else shift

/-- `carry_math.is_clear(clear)`. -/
def clearOk (clear : ℚ) : Bool := decide (LIFT_CLEAR - CLEAR_SLACK < clear)

/-- `carry_math.is_level(tilt, roll)`. -/
def levelOk (tilt roll : ℚ) : Bool := decide (|tilt| < LEVEL) && decide (|roll| < ROLL)

/-- `carry_math.share_ok(s)`. -/
def shareOk (s : ℚ) : Bool := decide (|s - 1 / 2| < BALANCED)

/-- `carry_math.is_even` for the two robots. -/
def evenOk (sA sB : ℚ) : Bool := shareOk sA && shareOk sB

/-- `carry_math.good_step(good, ok, dt)`. -/
def goodStep (good : ℚ) (ok : Bool) (dt : ℚ) : ℚ := if ok then good + dt else 0

/-- `carry_math.is_steady(good)`. -/
def steadyOk (good : ℚ) : Bool := decide (HOLD_S ≤ good)

end CarryExec
