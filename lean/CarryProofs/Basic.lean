/-
Small facts shared by the other files: `numpy.clip`, and a leak that shrinks a bounded value.
-/
import Mathlib

set_option autoImplicit false

noncomputable section

namespace Carry

/-- `numpy.clip(x, lo, hi)`, which numpy defines as `minimum(maximum(x, lo), hi)`. -/
def clip (x lo hi : ℝ) : ℝ := min (max x lo) hi

/-- A clipped value never exceeds the upper limit. -/
theorem clip_le (x lo hi : ℝ) : clip x lo hi ≤ hi := by
  unfold clip
  exact min_le_right _ _

/-- A clipped value is never below the lower limit (when the limits are in order). -/
theorem le_clip (x lo hi : ℝ) (h : lo ≤ hi) : lo ≤ clip x lo hi := by
  unfold clip
  exact le_min (le_max_right _ _) h

/-- `clip(x, -L, L)` has magnitude at most `L`. -/
theorem abs_clip_le (x L : ℝ) (hL : 0 ≤ L) : |clip x (-L) L| ≤ L :=
  abs_le.mpr ⟨le_clip x (-L) L (by linarith), clip_le x (-L) L⟩

/-- A value at or above the upper limit is clipped to exactly the upper limit. -/
theorem clip_eq_hi (x lo hi : ℝ) (h : lo ≤ hi) (hx : hi ≤ x) : clip x lo hi = hi := by
  unfold clip
  rw [max_eq_left (le_trans h hx), min_eq_right hx]

/-- Multiplying by a factor between 0 and 1 keeps a value inside a bound it was inside. -/
theorem abs_mul_leak (i k L : ℝ) (hk0 : 0 ≤ k) (hk1 : k ≤ 1) (hi : |i| ≤ L) :
    |i * k| ≤ L := by
  rw [abs_mul, abs_of_nonneg hk0]
  calc |i| * k ≤ |i| * 1 := mul_le_mul_of_nonneg_left hk1 (abs_nonneg i)
    _ = |i| := mul_one _
    _ ≤ L := hi

/-- If `|x| ≤ L` then `|k * x| ≤ k * L` for a gain `k ≥ 0`; `B` is that product, written out. -/
theorem scaled_bound (k x L B : ℝ) (hk : 0 ≤ k) (hx : |x| ≤ L) (hB : k * L = B) :
    |k * x| ≤ B := by
  rw [abs_mul, abs_of_nonneg hk, ← hB]
  exact mul_le_mul_of_nonneg_left hx hk

end Carry
