/-
Target 2: the integral term of the position hold `CarryTask._drive` (sim/carry.py), whose
arithmetic is in sim/carry_math.py:

    def integrate(i, e, band, dead, limit):
        if abs(e) > band:
            return i * LEAK_OUT                                        # 0.97
        return clip(i + e * INTEGRATE_STEP, -limit, limit) if abs(e) > dead else i * LEAK_DEAD
                                                                        # 0.02, 0.995
    ix = integrate(ix, bx,   band,   X_DEAD, IX_LIMIT)   # forward; band is X_BAND, or 0.2 in "lower"
    iy = integrate(iy, by,   Y_BAND, Y_DEAD, IY_LIMIT)   # sideways
    iw = integrate(iw, yerr, W_BAND, W_DEAD, IW_LIMIT)   # heading

    cmd = (clip(v_ff + KP_X * bx + KI_X * ix, -V_BACK, vmax),
           clip(y_ff + KP_Y * by + KI_Y * iy, -side, side),
           clip(KP_W * yerr + KI_W * iw, -turn, turn))

The integrals start at 0 and are set back to 0 when the robots move off with the bar.
Here they are sequences of real numbers; the errors, the bands and the resets are arbitrary.
The upper-case names are the generated constants (Constants.lean).
-/
import CarryProofs.Derived
import CarryProofs.Basic

set_option autoImplicit false

noncomputable section

namespace Carry

/-- `integrate(i, e, band, dead, limit)`. The code's three literals are parameters here:
`kOut` = 0.97 (leak outside the band), `kDead` = 0.995 (leak inside the dead band) and
`step` = 0.02 (the tick, in seconds). -/
def integrate (kOut kDead step i e band dead limit : ℝ) : ℝ :=
  if band < |e| then i * kOut
  else if dead < |e| then clip (i + e * step) (-limit) limit
  else i * kDead

/-- One tick keeps the integral inside its limit: if it was within `limit` before, it is
within `limit` after, for any error and any band. Needs only that the two leak factors
are between 0 and 1. -/
theorem integrate_bounded (kOut kDead step i e band dead limit : ℝ)
    (hOut0 : 0 ≤ kOut) (hOut1 : kOut ≤ 1) (hDead0 : 0 ≤ kDead) (hDead1 : kDead ≤ 1)
    (hL : 0 ≤ limit) (hi : |i| ≤ limit) :
    |integrate kOut kDead step i e band dead limit| ≤ limit := by
  unfold integrate
  split_ifs
  · exact abs_mul_leak i kOut limit hOut0 hOut1 hi
  · exact abs_clip_le _ limit hL
  · exact abs_mul_leak i kDead limit hDead0 hDead1 hi

/-- What one tick feeds an integral: the error, the band and dead band in force, and
whether the task sets the integral back to 0 on this tick. -/
structure Input where
  e : ℝ
  band : ℝ
  dead : ℝ
  reset : Bool

/-- The integral after `n` ticks, exactly as the code updates it, starting from 0. -/
def integral (kOut kDead step limit : ℝ) (inp : ℕ → Input) : ℕ → ℝ
  | 0 => 0
  | n + 1 =>
    if (inp n).reset then 0
    else integrate kOut kDead step (integral kOut kDead step limit inp n)
      (inp n).e (inp n).band (inp n).dead limit

/-- The integral never leaves `[-limit, limit]`: at every tick, for every sequence of
errors, bands, dead bands and resets. -/
theorem integral_bounded (kOut kDead step limit : ℝ)
    (hOut0 : 0 ≤ kOut) (hOut1 : kOut ≤ 1) (hDead0 : 0 ≤ kDead) (hDead1 : kDead ≤ 1)
    (hL : 0 ≤ limit) (inp : ℕ → Input) (n : ℕ) :
    |integral kOut kDead step limit inp n| ≤ limit := by
  induction n with
  | zero =>
    simp only [integral, abs_zero]
    exact hL
  | succ n ih =>
    simp only [integral]
    split_ifs
    · rw [abs_zero]
      exact hL
    · exact integrate_bounded kOut kDead step _ _ _ _ limit hOut0 hOut1 hDead0 hDead1 hL ih

/-- While the error stays outside the band the integral drains: after `j` such ticks in a
row (from any tick `m`, no reset) it is at most `kOut ^ j * limit` in size. -/
theorem integral_leak (kOut kDead step limit : ℝ)
    (hOut0 : 0 ≤ kOut) (hOut1 : kOut ≤ 1) (hDead0 : 0 ≤ kDead) (hDead1 : kDead ≤ 1)
    (hL : 0 ≤ limit) (inp : ℕ → Input) (m j : ℕ)
    (hout : ∀ i, m ≤ i → i < m + j → (inp i).reset = false ∧ (inp i).band < |(inp i).e|) :
    |integral kOut kDead step limit inp (m + j)| ≤ kOut ^ j * limit := by
  induction j with
  | zero =>
    simpa using integral_bounded kOut kDead step limit hOut0 hOut1 hDead0 hDead1 hL inp m
  | succ j ih =>
    have ih' := ih (fun i h1 h2 => hout i h1 (by omega))
    obtain ⟨hr, hb⟩ := hout (m + j) (by omega) (by omega)
    have e : integral kOut kDead step limit inp (m + j + 1)
        = integral kOut kDead step limit inp (m + j) * kOut := by
      simp [integral, integrate, hr, hb]
    rw [← Nat.add_assoc, e, abs_mul, abs_of_nonneg hOut0, pow_succ]
    calc |integral kOut kDead step limit inp (m + j)| * kOut
        ≤ (kOut ^ j * limit) * kOut := mul_le_mul_of_nonneg_right ih' hOut0
      _ = kOut ^ j * kOut * limit := by ring

/-! ### The code's numbers -/

/-- `carry_math.integrate(i, e, band, dead, limit)`: `integrate` with the code's two leak
factors and its step. This is the definition the runnable twin `CarryExec.integrate` is proven
equal to. -/
def codeIntegrate (i e band dead limit : ℝ) : ℝ :=
  integrate LEAK_OUT LEAK_DEAD INTEGRATE_STEP i e band dead limit

/-- The integral with the code's numbers: leaks 0.97 and 0.995, step 0.02 s. -/
def codeIntegral (limit : ℝ) (inp : ℕ → Input) (n : ℕ) : ℝ :=
  integral LEAK_OUT LEAK_DEAD INTEGRATE_STEP limit inp n

/-- One tick of the code's update keeps an integral inside its limit. -/
theorem codeIntegrate_bounded (i e band dead limit : ℝ) (hL : 0 ≤ limit) (hi : |i| ≤ limit) :
    |codeIntegrate i e band dead limit| ≤ limit := by
  unfold codeIntegrate
  exact integrate_bounded LEAK_OUT LEAK_DEAD INTEGRATE_STEP i e band dead limit
    (by norm_num [LEAK_OUT]) (by norm_num [LEAK_OUT]) (by norm_num [LEAK_DEAD])
    (by norm_num [LEAK_DEAD]) hL hi

/-- With the code's leak factors, every integral stays within its limit for all time and
for any error sequence. -/
theorem codeIntegral_bounded (limit : ℝ) (hL : 0 ≤ limit) (inp : ℕ → Input) (n : ℕ) :
    |codeIntegral limit inp n| ≤ limit := by
  unfold codeIntegral
  exact integral_bounded LEAK_OUT LEAK_DEAD INTEGRATE_STEP limit (by norm_num [LEAK_OUT])
    (by norm_num [LEAK_OUT]) (by norm_num [LEAK_DEAD]) (by norm_num [LEAK_DEAD]) hL inp n

/-- Forward axis: `|ix| ≤ 0.3` always, so its term `KI_X * ix` (gain 1.2) in the forward
command is at most 0.36 m/s. -/
theorem forward_integral_term (inp : ℕ → Input) (n : ℕ) :
    |codeIntegral IX_LIMIT inp n| ≤ 0.3 ∧ |KI_X * codeIntegral IX_LIMIT inp n| ≤ 0.36 := by
  have h := codeIntegral_bounded IX_LIMIT (by norm_num [IX_LIMIT]) inp n
  exact ⟨le_trans h (by norm_num [IX_LIMIT]),
    scaled_bound KI_X _ IX_LIMIT 0.36 (by norm_num [KI_X]) h (by norm_num [KI_X, IX_LIMIT])⟩

/-- Sideways axis: `|iy| ≤ 0.08` always, so its term `KI_Y * iy` (gain 1.0) is at most
0.08 m/s. -/
theorem lateral_integral_term (inp : ℕ → Input) (n : ℕ) :
    |codeIntegral IY_LIMIT inp n| ≤ 0.08 ∧ |KI_Y * codeIntegral IY_LIMIT inp n| ≤ 0.08 := by
  have h := codeIntegral_bounded IY_LIMIT (by norm_num [IY_LIMIT]) inp n
  exact ⟨le_trans h (by norm_num [IY_LIMIT]),
    scaled_bound KI_Y _ IY_LIMIT 0.08 (by norm_num [KI_Y]) h (by norm_num [KI_Y, IY_LIMIT])⟩

/-- Heading: `|iw| ≤ 0.2` always, so its term `KI_W * iw` (gain 3.0) is at most 0.6 rad/s:
as much as the turning command's own clip (`TURN_MAX`, 0.6), so the integral alone can hold
the command on its clip. -/
theorem yaw_integral_term (inp : ℕ → Input) (n : ℕ) :
    |codeIntegral IW_LIMIT inp n| ≤ 0.2 ∧ |KI_W * codeIntegral IW_LIMIT inp n| ≤ 0.6 := by
  have h := codeIntegral_bounded IW_LIMIT (by norm_num [IW_LIMIT]) inp n
  exact ⟨le_trans h (by norm_num [IW_LIMIT]),
    scaled_bound KI_W _ IW_LIMIT 0.6 (by norm_num [KI_W]) h (by norm_num [KI_W, IW_LIMIT])⟩

/-- A robot still walking to its spot: after 50 ticks in a row (1 s) with the error outside
the band, the forward integral is at most 0.066, a term of at most 0.08 m/s. -/
theorem forward_integral_after_1_s_outside (inp : ℕ → Input) (m : ℕ)
    (hout : ∀ i, m ≤ i → i < m + 50 → (inp i).reset = false ∧ (inp i).band < |(inp i).e|) :
    |codeIntegral IX_LIMIT inp (m + 50)| ≤ 0.066 := by
  unfold codeIntegral
  have h := integral_leak LEAK_OUT LEAK_DEAD INTEGRATE_STEP IX_LIMIT (by norm_num [LEAK_OUT])
    (by norm_num [LEAK_OUT]) (by norm_num [LEAK_DEAD]) (by norm_num [LEAK_DEAD])
    (by norm_num [IX_LIMIT]) inp m 50 hout
  exact le_trans h (by norm_num [LEAK_OUT, IX_LIMIT])

/-! ### The commands -/

/-- `carry_math.forward_cmd`: `clip(v_ff + KP_X * bx + KI_X * ix, -V_BACK, vmax)`, that is
`clip(v_ff + 1.5 bx + 1.2 ix, -0.3, vmax)`. -/
def cmdForward (vff bx ix vmax : ℝ) : ℝ := clip (vff + KP_X * bx + KI_X * ix) (-V_BACK) vmax

/-- `carry_math.lateral_cmd`: `clip(y_ff + KP_Y * by + KI_Y * iy, -side, side)`. `yff` is the
feed-forward (0 everywhere but beside the pickup rack and in the carry). -/
def cmdLateral (ey iy side yff : ℝ) : ℝ := clip (yff + KP_Y * ey + KI_Y * iy) (-side) side

/-- `carry_math.yaw_cmd`: `clip(KP_W * yerr + KI_W * iw, -turn, turn)`. -/
def cmdYaw (yerr iw turn : ℝ) : ℝ := clip (KP_W * yerr + KI_W * iw) (-turn) turn

/-- The forward command is between -0.3 m/s and `vmax`, whatever the errors and the
integral. `vmax` is 0.3 by default, 0.2 in "reach" and 0.45 in "carry". -/
theorem cmdForward_bounds (vff bx ix vmax : ℝ) (h : (-0.3 : ℝ) ≤ vmax) :
    -0.3 ≤ cmdForward vff bx ix vmax ∧ cmdForward vff bx ix vmax ≤ vmax := by
  have e : -V_BACK = (-0.3 : ℝ) := by norm_num [V_BACK]
  unfold cmdForward
  rw [e]
  exact ⟨le_clip _ _ _ h, clip_le _ _ _⟩

/-- For every `vmax` up to `VMAX_CARRY` (0.45, the largest any step asks for), the forward
command is at most 0.45 m/s in size. -/
theorem cmdForward_abs_le (vff bx ix vmax : ℝ) (h : (-0.3 : ℝ) ≤ vmax) (hv : vmax ≤ VMAX_CARRY) :
    |cmdForward vff bx ix vmax| ≤ 0.45 := by
  obtain ⟨h1, h2⟩ := cmdForward_bounds vff bx ix vmax h
  have hc : VMAX_CARRY ≤ (0.45 : ℝ) := by norm_num [VMAX_CARRY]
  exact abs_le.mpr ⟨le_trans (by norm_num) h1, le_trans h2 (le_trans hv hc)⟩

/-- The sideways command is at most `side` in size (0.2 m/s in the code), whatever the
feed-forward. -/
theorem cmdLateral_abs_le (ey iy side yff : ℝ) (hs : 0 ≤ side) :
    |cmdLateral ey iy side yff| ≤ side := by
  unfold cmdLateral
  exact abs_clip_le _ side hs

/-- The turning command is at most `turn` in size (0.6 rad/s in the code). -/
theorem cmdYaw_abs_le (yerr iw turn : ℝ) (ht : 0 ≤ turn) : |cmdYaw yerr iw turn| ≤ turn := by
  unfold cmdYaw
  exact abs_clip_le _ turn ht

/-- An observation about the forward axis. Its integral term can reach 0.36 m/s, more than
the 0.3 m/s the command is clipped to. So with the integral at its limit, no feed-forward
and the default `vmax`, the command stays pinned at +0.3 m/s until the robot is more than
4 cm PAST its target (`bx < -0.04`). The sideways term (0.08 of 0.2) cannot do this. The
heading term (0.6 of 0.6) reaches its clip but cannot pass it: any error of the other sign
takes the command off the clip at once. -/
theorem forward_integral_alone_saturates (bx : ℝ) (hbx : -0.04 ≤ bx) :
    cmdForward 0 bx IX_LIMIT VMAX = 0.3 := by
  have key : cmdForward 0 bx IX_LIMIT VMAX = VMAX := by
    unfold cmdForward
    apply clip_eq_hi _ _ _ (by norm_num [V_BACK, VMAX])
    unfold VMAX KP_X KI_X IX_LIMIT
    linarith
  rw [key]
  norm_num [VMAX]

end Carry
