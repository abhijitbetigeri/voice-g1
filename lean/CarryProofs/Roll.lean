/-
A limit of the lift gate, proven: it does not bound the bar's roll about its long axis.

`lift_gate_bar_clear` (LiftGate.lean) guarantees the bar's underside is above the rack top
only when the roll term `a` is small. Here is a pose that passes the gate's clearance and
level tests and yet has a corner of the bar below the rack top.
-/
import CarryProofs.Constants

set_option autoImplicit false

noncomputable section

namespace Carry

/-- There is a pose of the bar that passes the gate's clearance and level tests with one
corner more than 5 mm BELOW the rack top. `(a, s, b)` are the vertical components of the
bar's three axes (a unit vector); the lowest corner of the bar is at height
`z - BEAM_HX |a| - BEAM_HY |s| - BEAM_HZ |b|`. The pose: centre 38.5 mm above rest, tilted
1.41 degrees and rolled about 37 degrees. The grips resist roll with a torsional spring,
so this pose is not expected in a run; the point is that the gate itself does not exclude
it. -/
theorem gate_passes_with_corner_below_rack :
    ∃ z a s b : ℝ, a ^ 2 + s ^ 2 + b ^ 2 = 1 ∧
      z - REST_Z > LIFT_CLEAR - CLEAR_SLACK ∧ |Real.arcsin s| < LEVEL ∧
      z - BEAM_HX * |a| - BEAM_HY * |s| - BEAM_HZ * |b| < RACK_TOP - 0.005 := by
  refine ⟨0.8985, 1968 / 3281, 81 / 3281, 2624 / 3281, by norm_num,
    by norm_num [REST_Z, RACK_TOP, BEAM_HZ, LIFT_CLEAR, CLEAR_SLACK], ?_, ?_⟩
  · have hsin : (81 : ℝ) / 3281 < Real.sin (1 / 40) := by
      have h := Real.sin_gt_sub_cube (x := (1 : ℝ) / 40) (by norm_num)
      have h' : (81 : ℝ) / 3281 < 1 / 40 - (1 / 40) ^ 3 / 6 := by norm_num
      linarith
    have hpi := Real.pi_gt_three
    have hlt : Real.arcsin (81 / 3281) < 1 / 40 := by
      rw [Real.arcsin_lt_iff_lt_sin (Set.mem_Icc.mpr ⟨by norm_num, by norm_num⟩)
        (Set.mem_Icc.mpr ⟨by linarith, by linarith⟩)]
      exact hsin
    have hnn : 0 ≤ Real.arcsin (81 / 3281) := Real.arcsin_nonneg.mpr (by norm_num)
    rw [abs_of_nonneg hnn]
    exact lt_trans hlt LEVEL_gt
  · rw [abs_of_pos (by norm_num : (0 : ℝ) < 1968 / 3281),
      abs_of_pos (by norm_num : (0 : ℝ) < 81 / 3281),
      abs_of_pos (by norm_num : (0 : ℝ) < 2624 / 3281)]
    norm_num [BEAM_HX, BEAM_HY, BEAM_HZ, RACK_TOP]

end Carry
