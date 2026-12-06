/-
The numbers of the two-robot carry, copied by hand from the Python sources.

Nothing here is read from the Python files: if a constant changes there, change it here
too and rerun the check. Each definition names the Python constant it mirrors.
-/
import Mathlib

set_option autoImplicit false

noncomputable section

namespace Carry

/-! ### sim/g1sim.py -/

/-- `BEAM_HX`: half the bar's fore-aft thickness, 0.03 m (a 6 cm square section). -/
def BEAM_HX : ℝ := 0.03

/-- `BEAM_HY`: half the bar's length, 1.30 m (the bar is 2.6 m long). -/
def BEAM_HY : ℝ := 1.30

/-- `BEAM_HZ`: half the bar's height, 0.03 m. -/
def BEAM_HZ : ℝ := 0.03

/-- `BEAM_MASS`: 6 kg. -/
def BEAM_MASS : ℝ := 6.0

/-- Gravity as set in `G1Sim.__init__` (`set_gravity((0, 0, -9.81))`), m/s^2. -/
def GRAVITY : ℝ := 9.81

/-- `RACK_TOP`: height of the top of the rack posts, 0.83 m. The bar rests on them. -/
def RACK_TOP : ℝ := 0.83

/-- `GRIP_K[2]`: the grip spring's vertical stiffness, 2500 N/m per hand. -/
def GRIP_K_Z : ℝ := 2500

/-! ### sim/carry.py -/

/-- `SPACING`: each robot stands 0.5 m to one side of the bar's centre. -/
def SPACING : ℝ := 0.5

/-- `LIFT_CLEAR`: the bar is asked to ride 0.05 m above where it rested. -/
def LIFT_CLEAR : ℝ := 0.05

/-- The literal `0.012` in the lift gate: `clear > LIFT_CLEAR - 0.012`. -/
def CLEAR_SLACK : ℝ := 0.012

/-- `BALANCED`: each robot must carry between 42 % and 58 % of the measured load. -/
def BALANCED : ℝ := 0.08

/-- `LEVEL = math.radians(1.5)`: 1.5 degrees, in radians. -/
def LEVEL : ℝ := 1.5 * (Real.pi / 180)

/-- `HOLD_S`: the gate must hold for 0.6 s. -/
def HOLD_S : ℝ := 0.6

/-- `TRIM_MAX`: the load-shifting height trim is clamped to 0.015 m either way. -/
def TRIM_MAX : ℝ := 0.015

/-- The control tick, `dt = 1.0 / 50` s in `sim/world.py`. -/
def TICK : ℝ := 1 / 50

/-! ### derived -/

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

/-- The gate's clearance threshold `LIFT_CLEAR - 0.012` is 38 mm. -/
theorem CLEAR_THRESHOLD_eq : LIFT_CLEAR - CLEAR_SLACK = 0.038 := by
  norm_num [LIFT_CLEAR, CLEAR_SLACK]

/-- 1.5 degrees is less than 0.02618 rad. -/
theorem LEVEL_lt : LEVEL < 0.02618 := by
  have hπ : Real.pi < 3927 / 1250 := lt_of_lt_of_eq Real.pi_lt_d4 (by norm_num)
  unfold LEVEL
  linarith

/-- 1.5 degrees is more than 0.025 rad. -/
theorem LEVEL_gt : (1 : ℝ) / 40 < LEVEL := by
  have hπ := Real.pi_gt_three
  unfold LEVEL
  linarith

end Carry
