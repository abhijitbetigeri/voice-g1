/-
Numbers that follow from the generated constants (Constants.lean), and what LEVEL and ROLL
are in degrees. Written by hand; every number here is proven from the generated ones.
-/
import CarryProofs.Constants

set_option autoImplicit false

noncomputable section

namespace Carry

/-- The bar's weight, `BEAM_MASS * GRAVITY`, N. -/
def WEIGHT : ℝ := BEAM_MASS * GRAVITY

/-- `CarryTask.rest_z = RACK_TOP + BEAM_HZ`: height of the bar's centre while it rests. -/
def REST_Z : ℝ := RACK_TOP + BEAM_HZ

/-- The bar weighs 58.86 N. -/
theorem WEIGHT_eq : WEIGHT = 58.86 := by
  norm_num [WEIGHT, BEAM_MASS, GRAVITY]

/-- Half the bar's weight is 29.43 N. -/
theorem HALF_WEIGHT_eq : WEIGHT / 2 = 29.43 := by
  norm_num [WEIGHT, BEAM_MASS, GRAVITY]

/-- Resting on the rack, the bar's centre is at 0.86 m. -/
theorem REST_Z_eq : REST_Z = 0.86 := by
  norm_num [REST_Z, RACK_TOP, BEAM_HZ]

/-- The lift check's clearance threshold `LIFT_CLEAR - CLEAR_SLACK` is 38 mm. -/
theorem CLEAR_THRESHOLD_eq : LIFT_CLEAR - CLEAR_SLACK = 0.038 := by
  norm_num [LIFT_CLEAR, CLEAR_SLACK]

/-! ### LEVEL and ROLL

`LEVEL` and `ROLL` are the exact values of the floats `math.radians(1.5)` and
`math.radians(2.0)`, the numbers the code compares against. They are not exactly 1.5 and 2
degrees (no float is), but they are within 10⁻¹⁶ rad of them. -/

/-- `LEVEL` is less than 0.02618 rad. -/
theorem LEVEL_lt : LEVEL < 0.02618 := by
  norm_num [LEVEL]

/-- `LEVEL` is more than 0.025 rad. -/
theorem LEVEL_gt : (1 : ℝ) / 40 < LEVEL := by
  norm_num [LEVEL]

/-- `ROLL` is positive and less than 0.03491 rad. -/
theorem ROLL_bounds : 0 < ROLL ∧ ROLL < 0.03491 := by
  constructor <;> norm_num [ROLL]

/-- The float `math.radians(1.5)` is within 10⁻¹⁶ rad of 1.5 degrees. -/
theorem LEVEL_near_degrees : |LEVEL - LEVEL_DEG * (Real.pi / 180)| < 1 / 10000000000000000 := by
  have h1 : (314159265358979323846 : ℝ) / 100000000000000000000 < Real.pi :=
    lt_of_eq_of_lt (by norm_num) Real.pi_gt_d20
  have h2 : Real.pi < 314159265358979323847 / 100000000000000000000 :=
    lt_of_lt_of_eq Real.pi_lt_d20 (by norm_num)
  rw [abs_lt]
  unfold LEVEL LEVEL_DEG
  constructor <;> linarith

/-- The float `math.radians(2.0)` is within 10⁻¹⁶ rad of 2 degrees. -/
theorem ROLL_near_degrees : |ROLL - ROLL_DEG * (Real.pi / 180)| < 1 / 10000000000000000 := by
  have h1 : (314159265358979323846 : ℝ) / 100000000000000000000 < Real.pi :=
    lt_of_eq_of_lt (by norm_num) Real.pi_gt_d20
  have h2 : Real.pi < 314159265358979323847 / 100000000000000000000 :=
    lt_of_lt_of_eq Real.pi_lt_d20 (by norm_num)
  rw [abs_lt]
  unfold ROLL ROLL_DEG
  constructor <;> linarith

end Carry
