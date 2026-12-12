/-
The runnable twins (Exec.lean) are the real-number definitions, restricted to rationals.

For every twin `CarryExec.f` over ℚ and its real-number definition `Carry.f`:

    ((CarryExec.f x y ... : ℚ) : ℝ) = Carry.f (x : ℝ) (y : ℝ) ...        for numbers
    CarryExec.p x y ... = true  ↔  Carry.p (x : ℝ) (y : ℝ) ...           for yes/no tests

for all rational inputs. So what ModelMatch.lean prints for an input is exactly the value
the theorems are about at that input. It says nothing about inputs that are not rational
(there the real-number definition has no runnable form) and nothing about floats.
-/
import CarryProofs.Exec
import CarryProofs.Integrator
import CarryProofs.LoadSharing
import CarryProofs.LiftGate

set_option autoImplicit false

namespace CarryExec

/-- A rational threshold is below `|e|` as real numbers exactly when it is as rationals. -/
theorem lt_abs_cast (c e : ℚ) : ((c : ℝ) < |(e : ℝ)|) ↔ c < |e| := by
  rw [← Rat.cast_abs]
  exact Rat.cast_lt

/-- ... and likewise for `|e|` below a threshold. -/
theorem abs_lt_cast (e c : ℚ) : (|(e : ℝ)| < (c : ℝ)) ↔ |e| < c := by
  rw [← Rat.cast_abs]
  exact Rat.cast_lt

/-! ### Numbers -/

theorem clip_cast (x lo hi : ℚ) :
    ((clip x lo hi : ℚ) : ℝ) = Carry.clip (x : ℝ) (lo : ℝ) (hi : ℝ) := by
  unfold clip Carry.clip
  rw [Rat.cast_min, Rat.cast_max]

theorem integrate_cast (i e band dead limit : ℚ) :
    ((integrate i e band dead limit : ℚ) : ℝ)
      = Carry.codeIntegrate (i : ℝ) (e : ℝ) (band : ℝ) (dead : ℝ) (limit : ℝ) := by
  unfold integrate Carry.codeIntegrate Carry.integrate
  by_cases hb : band < |e|
  · rw [ite_eq_left hb, ite_eq_left ((lt_abs_cast band e).mpr hb)]
    simp only [Rat.cast_mul, LEAK_OUT_cast]
  · rw [ite_eq_right hb, ite_eq_right (fun h : (band : ℝ) < |(e : ℝ)| => hb ((lt_abs_cast band e).mp h))]
    by_cases hd : dead < |e|
    · rw [ite_eq_left hd, ite_eq_left ((lt_abs_cast dead e).mpr hd)]
      simp only [clip_cast, Rat.cast_add, Rat.cast_mul, Rat.cast_neg, INTEGRATE_STEP_cast]
    · rw [ite_eq_right hd, ite_eq_right (fun h : (dead : ℝ) < |(e : ℝ)| => hd ((lt_abs_cast dead e).mp h))]
      simp only [Rat.cast_mul, LEAK_DEAD_cast]

theorem integrateForward_cast (ix bx band : ℚ) :
    ((integrateForward ix bx band : ℚ) : ℝ)
      = Carry.codeIntegrate (ix : ℝ) (bx : ℝ) (band : ℝ) Carry.X_DEAD Carry.IX_LIMIT := by
  unfold integrateForward
  rw [integrate_cast, X_DEAD_cast, IX_LIMIT_cast]

theorem integrateLateral_cast (iy ey : ℚ) :
    ((integrateLateral iy ey : ℚ) : ℝ)
      = Carry.codeIntegrate (iy : ℝ) (ey : ℝ) Carry.Y_BAND Carry.Y_DEAD Carry.IY_LIMIT := by
  unfold integrateLateral
  rw [integrate_cast, Y_BAND_cast, Y_DEAD_cast, IY_LIMIT_cast]

theorem integrateYaw_cast (iw yerr : ℚ) :
    ((integrateYaw iw yerr : ℚ) : ℝ)
      = Carry.codeIntegrate (iw : ℝ) (yerr : ℝ) Carry.W_BAND Carry.W_DEAD Carry.IW_LIMIT := by
  unfold integrateYaw
  rw [integrate_cast, W_BAND_cast, W_DEAD_cast, IW_LIMIT_cast]

theorem cmdForward_cast (vff bx ix vmax : ℚ) :
    ((cmdForward vff bx ix vmax : ℚ) : ℝ)
      = Carry.cmdForward (vff : ℝ) (bx : ℝ) (ix : ℝ) (vmax : ℝ) := by
  unfold cmdForward Carry.cmdForward
  simp only [clip_cast, Rat.cast_add, Rat.cast_mul, Rat.cast_neg, KP_X_cast, KI_X_cast,
    V_BACK_cast]

theorem cmdLateral_cast (ey iy side yff : ℚ) :
    ((cmdLateral ey iy side yff : ℚ) : ℝ)
      = Carry.cmdLateral (ey : ℝ) (iy : ℝ) (side : ℝ) (yff : ℝ) := by
  unfold cmdLateral Carry.cmdLateral
  simp only [clip_cast, Rat.cast_add, Rat.cast_mul, Rat.cast_neg, KP_Y_cast, KI_Y_cast]

theorem cmdYaw_cast (yerr iw turn : ℚ) :
    ((cmdYaw yerr iw turn : ℚ) : ℝ) = Carry.cmdYaw (yerr : ℝ) (iw : ℝ) (turn : ℝ) := by
  unfold cmdYaw Carry.cmdYaw
  simp only [clip_cast, Rat.cast_add, Rat.cast_mul, Rat.cast_neg, KP_W_cast, KI_W_cast]

theorem share_cast (L T : ℚ) : ((share L T : ℚ) : ℝ) = Carry.share (L : ℝ) (T : ℝ) := by
  have key : (Carry.MIN_LOAD < (T : ℝ)) ↔ MIN_LOAD < T := by
    rw [← MIN_LOAD_cast]
    exact Rat.cast_lt
  unfold share Carry.share
  by_cases h : MIN_LOAD < T
  · rw [ite_eq_left h, ite_eq_left (key.mpr h), Rat.cast_div]
  · rw [ite_eq_right h, ite_eq_right (fun h' : Carry.MIN_LOAD < (T : ℝ) => h (key.mp h')), Rat.cast_zero]

theorem shiftStep_cast (shift err dt : ℚ) :
    ((shiftStep shift err dt : ℚ) : ℝ)
      = Carry.codeShiftStep (shift : ℝ) (err : ℝ) (dt : ℝ) := by
  have key : (Carry.SHARE_DEAD < |(err : ℝ)|) ↔ SHARE_DEAD < |err| := by
    rw [← SHARE_DEAD_cast]
    exact lt_abs_cast SHARE_DEAD err
  unfold shiftStep Carry.codeShiftStep Carry.shiftStep
  by_cases h : SHARE_DEAD < |err|
  · rw [ite_eq_left h, ite_eq_left (key.mpr h)]
    simp only [clip_cast, Rat.cast_add, Rat.cast_mul, Rat.cast_neg, BALANCE_GAIN_cast,
      TRIM_MAX_cast]
  · rw [ite_eq_right h, ite_eq_right (fun h' : Carry.SHARE_DEAD < |(err : ℝ)| => h (key.mp h'))]

theorem goodStep_cast (good : ℚ) (ok : Bool) (dt : ℚ) :
    ((goodStep good ok dt : ℚ) : ℝ) = Carry.goodStep (good : ℝ) ok (dt : ℝ) := by
  unfold goodStep Carry.goodStep
  cases ok <;> simp

/-! ### Yes/no tests -/

theorem clearOk_iff (clear : ℚ) : clearOk clear = true ↔ Carry.clearOk (clear : ℝ) := by
  have key : (Carry.LIFT_CLEAR - Carry.CLEAR_SLACK < (clear : ℝ))
      ↔ LIFT_CLEAR - CLEAR_SLACK < clear := by
    rw [← LIFT_CLEAR_cast, ← CLEAR_SLACK_cast, ← Rat.cast_sub]
    exact Rat.cast_lt
  unfold clearOk Carry.clearOk
  rw [decide_eq_true_iff]
  exact key.symm

theorem levelOk_iff (tilt roll : ℚ) :
    levelOk tilt roll = true ↔ Carry.levelOk (tilt : ℝ) (roll : ℝ) := by
  have k1 : (|(tilt : ℝ)| < Carry.LEVEL) ↔ |tilt| < LEVEL := by
    rw [← LEVEL_cast]
    exact abs_lt_cast tilt LEVEL
  have k2 : (|(roll : ℝ)| < Carry.ROLL) ↔ |roll| < ROLL := by
    rw [← ROLL_cast]
    exact abs_lt_cast roll ROLL
  unfold levelOk Carry.levelOk
  rw [Bool.and_eq_true, decide_eq_true_iff, decide_eq_true_iff, k1, k2]

theorem shareOk_iff (s : ℚ) : shareOk s = true ↔ Carry.shareOk (s : ℝ) := by
  have key : (|(s : ℝ) - 1 / 2| < Carry.BALANCED) ↔ |s - 1 / 2| < BALANCED := by
    rw [← BALANCED_cast]
    have e : (s : ℝ) - 1 / 2 = ((s - 1 / 2 : ℚ) : ℝ) := by
      push_cast
      ring1
    rw [e]
    exact abs_lt_cast (s - 1 / 2) BALANCED
  unfold shareOk Carry.shareOk
  rw [decide_eq_true_iff, key]

theorem evenOk_iff (sA sB : ℚ) :
    evenOk sA sB = true ↔ Carry.evenOk (sA : ℝ) (sB : ℝ) := by
  unfold evenOk Carry.evenOk
  rw [Bool.and_eq_true, shareOk_iff, shareOk_iff]

theorem steadyOk_iff (good : ℚ) : steadyOk good = true ↔ Carry.steadyOk (good : ℝ) := by
  have key : (Carry.HOLD_S ≤ (good : ℝ)) ↔ HOLD_S ≤ good := by
    rw [← HOLD_S_cast]
    exact Rat.cast_le
  unfold steadyOk Carry.steadyOk
  rw [decide_eq_true_iff, key]

end CarryExec
