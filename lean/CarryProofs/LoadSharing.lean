/-
Target 1: how the bar's weight is shared between the two robots.

The model (statics of a rigid bar):

* The bar is rigid and uniform, so its weight `W` acts at its centre. Positions are measured
  along the bar from that centre.
* Four hands push up on it. Robot A stands on the negative side: its outer hand is at
  `mA - hA`, its inner hand at `mA + hA`. Robot B is on the positive side: inner hand at
  `mB - hB`, outer hand at `mB + hB`. `fAo fAi fBi fBo` are the upward forces, in that order.
* Forces are vertical. The bar is not accelerating (quasi-static), so the forces balance
  (`force`) and so do their moments about the centre (`moment`).

The second half adds the grip springs: each hand holds the bar through a vertical spring of
stiffness `K` (`GRIP_K[2]` in sim/g1sim.py), and the hands are at given heights.
-/
import CarryProofs.Derived
import CarryProofs.Basic

set_option autoImplicit false

noncomputable section

namespace Carry

/-! ### The hands carry the whole weight -/

/-- Newton's second law for the bar, vertical axis: if the hands push up with total force
`F` on a bar of mass `m` whose centre accelerates upward at `acc`, then `F = m g + m acc`. -/
theorem hand_force_total (m g acc F : ℝ) (newton : m * acc = F - m * g) :
    F = m * g + m * acc := by
  linarith

/-- With the bar not accelerating (quasi-static), the four hand forces sum to its weight
`m g`. This is the force balance itself, restated; it is what "static" means. -/
theorem hands_sum_to_weight (m g acc fAo fAi fBi fBo : ℝ)
    (newton : m * acc = (fAo + fAi + fBi + fBo) - m * g) (quasiStatic : acc = 0) :
    fAo + fAi + fBi + fBo = m * g := by
  rw [quasiStatic, mul_zero] at newton
  linarith

/-- If the bar's vertical acceleration is at most `accMax` in size, the hands' total force
is within `m * accMax` of the weight. (For the 6 kg bar, 0.2 N per 0.033 m/s^2.) -/
theorem hands_sum_near_weight (m g acc accMax F : ℝ) (hm : 0 ≤ m)
    (newton : m * acc = F - m * g) (hacc : |acc| ≤ accMax) :
    |F - m * g| ≤ m * accMax := by
  rw [← newton, abs_mul, abs_of_nonneg hm]
  exact mul_le_mul_of_nonneg_left hacc hm

/-- The project's bar, 6 kg under 9.81 m/s^2, held still: the four hand forces sum to
58.86 N. -/
theorem hands_sum_to_58_86_N (acc fAo fAi fBi fBo : ℝ)
    (newton : BEAM_MASS * acc = (fAo + fAi + fBi + fBo) - BEAM_MASS * GRAVITY)
    (quasiStatic : acc = 0) :
    fAo + fAi + fBi + fBo = 58.86 := by
  have h := hands_sum_to_weight BEAM_MASS GRAVITY acc fAo fAi fBi fBo newton quasiStatic
  rw [h]
  norm_num [BEAM_MASS, GRAVITY]

/-! ### The lever rule: the split is set by where the bar is held -/

/-- The lever rule for four hands. Robot A's load `fAo + fAi` is fixed by the weight, by
where the two robots' hand midpoints `mA`, `mB` are, and by how unevenly each robot loads
its own two hands. No spring or height appears: this is pure statics. -/
theorem lever_rule (W mA mB hA hB fAo fAi fBi fBo : ℝ)
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (mA - hA) + fAi * (mA + hA) + fBi * (mB - hB) + fBo * (mB + hB) = 0) :
    (mB - mA) * (fAo + fAi) = mB * W + hA * (fAi - fAo) + hB * (fBo - fBi) := by
  linear_combination (-1 : ℝ) * moment + mB * force

/-- Equal split. If the two robots' hand midpoints are the same distance `s` either side of
the bar's centre, and each robot's own two hands push equally, each robot carries exactly
half the weight: 29.43 N each for the 58.86 N bar. The spacing of a robot's own hands
(`hA`, `hB`) does not matter and may differ between the robots. -/
theorem equal_split (W s hA hB fAo fAi fBi fBo : ℝ) (hs : s ≠ 0)
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - hA) + fAi * (-s + hA) + fBi * (s - hB) + fBo * (s + hB) = 0)
    (ownA : fAo = fAi) (ownB : fBo = fBi) :
    fAo + fAi = W / 2 ∧ fBi + fBo = W / 2 := by
  have key : s * (2 * (fAo + fAi) - W) = 0 := by
    linear_combination (-1 : ℝ) * moment + s * force - hA * ownA + hB * ownB
  have hFA : fAo + fAi = W / 2 := by
    rcases mul_eq_zero.mp key with h | h
    · exact absurd h hs
    · linarith
  exact ⟨hFA, by linarith⟩

/-- Equal split with the project's numbers: robots 0.5 m either side of the centre of the
58.86 N bar, own hands sharing equally, carry 29.43 N each. -/
theorem equal_split_29_43_N (hA hB fAo fAi fBi fBo : ℝ)
    (force : fAo + fAi + fBi + fBo = WEIGHT)
    (moment : fAo * (-SPACING - hA) + fAi * (-SPACING + hA)
            + fBi * (SPACING - hB) + fBo * (SPACING + hB) = 0)
    (ownA : fAo = fAi) (ownB : fBo = fBi) :
    fAo + fAi = 29.43 ∧ fBi + fBo = 29.43 := by
  have hs : SPACING ≠ 0 := by norm_num [SPACING]
  have h := equal_split WEIGHT SPACING hA hB fAo fAi fBi fBo hs force moment ownA ownB
  rw [HALF_WEIGHT_eq] at h
  exact h

/-- Geometry off by a bounded amount. If each robot's hand midpoint is within `δ` of where
it should be (`s` from the centre; `a`, `b` are the two errors) and each robot's own hands
push equally, robot A's load is within `W δ / (2 (s - δ))` of half the weight. -/
theorem geometry_split_bound (W s δ a b hA hB fAo fAi fBi fBo : ℝ)
    (hW : 0 ≤ W) (hδ : δ < s) (ha : |a| ≤ δ) (hb : |b| ≤ δ)
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-(s + a) - hA) + fAi * (-(s + a) + hA)
            + fBi * ((s + b) - hB) + fBo * ((s + b) + hB) = 0)
    (ownA : fAo = fAi) (ownB : fBo = fBi) :
    |fAo + fAi - W / 2| ≤ W * δ / (2 * (s - δ)) := by
  obtain ⟨ha1, ha2⟩ := abs_le.mp ha
  obtain ⟨hb1, hb2⟩ := abs_le.mp hb
  have key : (2 * s + a + b) * (fAo + fAi - W / 2) = W * (b - a) / 2 := by
    linear_combination (-1 : ℝ) * moment + (s + b) * force - hA * ownA + hB * ownB
  have hd : 0 < 2 * (s - δ) := by linarith
  have core : |fAo + fAi - W / 2| * (2 * (s - δ)) ≤ W * δ := by
    rcases le_total 0 (fAo + fAi - W / 2) with hx | hx
    · rw [abs_of_nonneg hx]
      have p1 : 0 ≤ (fAo + fAi - W / 2) * ((2 * s + a + b) - 2 * (s - δ)) :=
        mul_nonneg hx (by linarith)
      have p2 : 0 ≤ W * (2 * δ - (b - a)) := mul_nonneg hW (by linarith)
      nlinarith [p1, p2, key]
    · rw [abs_of_nonpos hx]
      have p1 : 0 ≤ (-(fAo + fAi - W / 2)) * ((2 * s + a + b) - 2 * (s - δ)) :=
        mul_nonneg (by linarith) (by linarith)
      have p2 : 0 ≤ W * (2 * δ - (a - b)) := mul_nonneg hW (by linarith)
      nlinarith [p1, p2, key]
  exact (le_div_iff₀ hd).mpr core

/-- With the project's numbers and hand midpoints within `SEAT_SIDE` (12 mm) of their slots,
the `seat` step's sideways tolerance: each robot's load is within 0.73 N of 29.43 N, about
1.2 % of the bar's weight. -/
theorem geometry_split_12_mm (a b hA hB fAo fAi fBi fBo : ℝ)
    (ha : |a| ≤ SEAT_SIDE) (hb : |b| ≤ SEAT_SIDE)
    (force : fAo + fAi + fBi + fBo = WEIGHT)
    (moment : fAo * (-(SPACING + a) - hA) + fAi * (-(SPACING + a) + hA)
            + fBi * ((SPACING + b) - hB) + fBo * ((SPACING + b) + hB) = 0)
    (ownA : fAo = fAi) (ownB : fBo = fBi) :
    |fAo + fAi - WEIGHT / 2| ≤ 0.73 := by
  have h := geometry_split_bound WEIGHT SPACING SEAT_SIDE a b hA hB fAo fAi fBi fBo
    (by norm_num [WEIGHT, BEAM_MASS, GRAVITY]) (by norm_num [SPACING, SEAT_SIDE]) ha hb
    force moment ownA ownB
  exact le_trans h (by norm_num [WEIGHT, BEAM_MASS, GRAVITY, SPACING, SEAT_SIDE])

/-- With hand midpoints within `OFF_LINE` (50 mm) of their slots (beyond that the `reach` step calls the
carry off): each robot's load is within 3.27 N of 29.43 N, about 5.6 % of the weight, still
inside the gate's 8 % band. -/
theorem geometry_split_50_mm (a b hA hB fAo fAi fBi fBo : ℝ)
    (ha : |a| ≤ OFF_LINE) (hb : |b| ≤ OFF_LINE)
    (force : fAo + fAi + fBi + fBo = WEIGHT)
    (moment : fAo * (-(SPACING + a) - hA) + fAi * (-(SPACING + a) + hA)
            + fBi * ((SPACING + b) - hB) + fBo * ((SPACING + b) + hB) = 0)
    (ownA : fAo = fAi) (ownB : fBo = fBi) :
    |fAo + fAi - WEIGHT / 2| ≤ 3.27 := by
  have h := geometry_split_bound WEIGHT SPACING OFF_LINE a b hA hB fAo fAi fBi fBo
    (by norm_num [WEIGHT, BEAM_MASS, GRAVITY]) (by norm_num [SPACING, OFF_LINE]) ha hb
    force moment ownA ownB
  exact le_trans h (by norm_num [WEIGHT, BEAM_MASS, GRAVITY, SPACING, OFF_LINE])

/-- A robot shifting load between its own two hands. Robots placed symmetrically (`s` either
side), hands `h` either side of each robot's midpoint. If within each robot the two hand
forces differ by at most `Δ`, robot A's load is within `h Δ / s` of half the weight. -/
theorem own_hand_shift_bound (W s h Δ fAo fAi fBi fBo : ℝ) (hs : 0 < s) (hh : 0 ≤ h)
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0)
    (dA : |fAi - fAo| ≤ Δ) (dB : |fBo - fBi| ≤ Δ) :
    |fAo + fAi - W / 2| ≤ h * Δ / s := by
  obtain ⟨dA1, dA2⟩ := abs_le.mp dA
  obtain ⟨dB1, dB2⟩ := abs_le.mp dB
  have key : 2 * s * (fAo + fAi - W / 2) = h * ((fAi - fAo) + (fBo - fBi)) := by
    linear_combination (-1 : ℝ) * moment + s * force
  have core : |fAo + fAi - W / 2| * s ≤ h * Δ := by
    rcases le_total 0 (fAo + fAi - W / 2) with hx | hx
    · rw [abs_of_nonneg hx]
      have p1 : 0 ≤ h * (Δ - (fAi - fAo)) := mul_nonneg hh (by linarith)
      have p2 : 0 ≤ h * (Δ - (fBo - fBi)) := mul_nonneg hh (by linarith)
      nlinarith [p1, p2, key]
    · rw [abs_of_nonpos hx]
      have p1 : 0 ≤ h * (Δ + (fAi - fAo)) := mul_nonneg hh (by linarith)
      have p2 : 0 ≤ h * (Δ + (fBo - fBi)) := mul_nonneg hh (by linarith)
      nlinarith [p1, p2, key]
  exact (le_div_iff₀ hs).mpr core

/-! ### The balance controller's trim, through the grip springs

Now each hand holds the bar through a vertical spring of stiffness `K`. The hands are at
heights `eAo eAi eBi eBo`. The bar is rigid: its centre is at height `z` and it rises `σ`
metres per metre along its length (`σ` is the sine of its tilt), so the point a hand holds
at position `y` is at height `z + σ y`, and that hand pushes up with `K (e - z - σ y)`.
-/

/-- Four-spring statics, solved. With the robots placed symmetrically, robot A's load
differs from half the weight by an amount fixed by the hand heights alone:
`2 (s² + h²) (F_A - W/2) = K h (h C + s D)`, where `C` is how much higher robot A's hands
are than robot B's (summed) and `D` is how much higher the inner-side hands are held within
each robot (summed, with robot B mirrored). -/
theorem spring_share (K W s h z σ eAo eAi eBi eBo fAo fAi fBi fBo : ℝ)
    (hAo : fAo = K * (eAo - z + σ * (s + h)))
    (hAi : fAi = K * (eAi - z + σ * (s - h)))
    (hBi : fBi = K * (eBi - z - σ * (s - h)))
    (hBo : fBo = K * (eBo - z - σ * (s + h)))
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0) :
    2 * (s ^ 2 + h ^ 2) * (fAo + fAi - W / 2)
      = K * h * (h * (eAo + eAi - eBi - eBo) + s * ((eAi - eAo) + (eBo - eBi))) := by
  subst hAo hAi hBi hBo
  linear_combination (s ^ 2 + h ^ 2) * force - s * moment

/-- What `_balance` does. Robot A holds its outer hand `uA` higher and its inner hand `uA`
lower than the common height `e0` (`uA` is `shift` in the code); robot B likewise with `uB`.
Then `(s² + h²) (F_A - W/2) = K s h (uB - uA)`: only the difference of the two robots'
shifts moves the split. -/
theorem trim_shift (K W s h z σ e0 uA uB fAo fAi fBi fBo : ℝ)
    (hAo : fAo = K * (e0 + uA - z + σ * (s + h)))
    (hAi : fAi = K * (e0 - uA - z + σ * (s - h)))
    (hBi : fBi = K * (e0 - uB - z - σ * (s - h)))
    (hBo : fBo = K * (e0 + uB - z - σ * (s + h)))
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0) :
    (s ^ 2 + h ^ 2) * (fAo + fAi - W / 2) = K * s * h * (uB - uA) := by
  have key := spring_share K W s h z σ (e0 + uA) (e0 - uA) (e0 - uB) (e0 + uB)
    fAo fAi fBi fBo hAo hAi hBi hBo force moment
  linear_combination (1 / 2 : ℝ) * key

/-- The controller pushes the right way. A robot that raises its shift above the other's
(outer hand up, inner hand down) carries LESS than half; `_balance` raises the shift of the
robot whose share is above 50 %, so in this model the feedback is negative. -/
theorem trim_sign (K W s h z σ e0 uA uB fAo fAi fBi fBo : ℝ)
    (hK : 0 < K) (hs : 0 < s) (hh : 0 < h) (hlt : uB < uA)
    (hAo : fAo = K * (e0 + uA - z + σ * (s + h)))
    (hAi : fAi = K * (e0 - uA - z + σ * (s - h)))
    (hBi : fBi = K * (e0 - uB - z - σ * (s - h)))
    (hBo : fBo = K * (e0 + uB - z - σ * (s + h)))
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0) :
    fAo + fAi < W / 2 := by
  have eq := trim_shift K W s h z σ e0 uA uB fAo fAi fBi fBo hAo hAi hBi hBo force moment
  have hP : 0 < s ^ 2 + h ^ 2 := add_pos_of_pos_of_nonneg (pow_pos hs 2) (sq_nonneg h)
  have hneg : 0 < K * s * h * (uA - uB) :=
    mul_pos (mul_pos (mul_pos hK hs) hh) (by linarith)
  by_contra hc
  have hx : 0 ≤ fAo + fAi - W / 2 := by linarith [not_lt.mp hc]
  have hpx : 0 ≤ (s ^ 2 + h ^ 2) * (fAo + fAi - W / 2) := mul_nonneg hP.le hx
  nlinarith [eq, hneg, hpx]

/-- How far the trim can move the split. With both shifts clamped to `T` in size
(`TRIM_MAX`), robot A's load stays within `K T` of half the weight, whatever the hand
spacing `h`. -/
theorem trim_shift_bound (K T W s h z σ e0 uA uB fAo fAi fBi fBo : ℝ)
    (hK : 0 ≤ K) (hs : 0 < s) (hh : 0 ≤ h) (huA : |uA| ≤ T) (huB : |uB| ≤ T)
    (hAo : fAo = K * (e0 + uA - z + σ * (s + h)))
    (hAi : fAi = K * (e0 - uA - z + σ * (s - h)))
    (hBi : fBi = K * (e0 - uB - z - σ * (s - h)))
    (hBo : fBo = K * (e0 + uB - z - σ * (s + h)))
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0) :
    |fAo + fAi - W / 2| ≤ K * T := by
  have eq := trim_shift K W s h z σ e0 uA uB fAo fAi fBi fBo hAo hAi hBi hBo force moment
  obtain ⟨a1, a2⟩ := abs_le.mp huA
  obtain ⟨b1, b2⟩ := abs_le.mp huB
  have hT : 0 ≤ T := le_trans (abs_nonneg uA) huA
  have hP : 0 < s ^ 2 + h ^ 2 := add_pos_of_pos_of_nonneg (pow_pos hs 2) (sq_nonneg h)
  have f1 : 0 ≤ K * T * (s - h) ^ 2 := mul_nonneg (mul_nonneg hK hT) (sq_nonneg _)
  have f2 : 0 ≤ K * (s * h) * (2 * T - (uB - uA)) :=
    mul_nonneg (mul_nonneg hK (mul_nonneg hs.le hh)) (by linarith)
  have f3 : 0 ≤ K * (s * h) * (2 * T + (uB - uA)) :=
    mul_nonneg (mul_nonneg hK (mul_nonneg hs.le hh)) (by linarith)
  have up : (s ^ 2 + h ^ 2) * (fAo + fAi - W / 2) ≤ (s ^ 2 + h ^ 2) * (K * T) := by
    nlinarith [f1, f2, eq]
  have lo : (s ^ 2 + h ^ 2) * (-(K * T)) ≤ (s ^ 2 + h ^ 2) * (fAo + fAi - W / 2) := by
    nlinarith [f1, f3, eq]
  exact abs_le.mpr ⟨le_of_mul_le_mul_left lo hP, le_of_mul_le_mul_left up hP⟩

/-- With the project's numbers (2500 N/m, shifts clamped to 15 mm): the trim can move each
robot's load by at most 37.5 N. -/
theorem trim_shift_37_5_N (h z σ e0 uA uB fAo fAi fBi fBo : ℝ)
    (hh : 0 ≤ h) (huA : |uA| ≤ TRIM_MAX) (huB : |uB| ≤ TRIM_MAX)
    (hAo : fAo = GRIP_K_Z * (e0 + uA - z + σ * (SPACING + h)))
    (hAi : fAi = GRIP_K_Z * (e0 - uA - z + σ * (SPACING - h)))
    (hBi : fBi = GRIP_K_Z * (e0 - uB - z - σ * (SPACING - h)))
    (hBo : fBo = GRIP_K_Z * (e0 + uB - z - σ * (SPACING + h)))
    (force : fAo + fAi + fBi + fBo = WEIGHT)
    (moment : fAo * (-SPACING - h) + fAi * (-SPACING + h)
            + fBi * (SPACING - h) + fBo * (SPACING + h) = 0) :
    |fAo + fAi - WEIGHT / 2| ≤ 37.5 := by
  have hb := trim_shift_bound GRIP_K_Z TRIM_MAX WEIGHT SPACING h z σ e0 uA uB fAo fAi fBi fBo
    (by norm_num [GRIP_K_Z]) (by norm_num [SPACING]) hh huA huB hAo hAi hBi hBo force moment
  exact le_trans hb (by norm_num [GRIP_K_Z, TRIM_MAX])

/-- That 37.5 N is more than a robot's whole half-share of 29.43 N: the clamp on the trim
does not by itself keep the split near 50/50. -/
theorem trim_bound_exceeds_half_weight : WEIGHT / 2 < GRIP_K_Z * TRIM_MAX := by
  norm_num [WEIGHT, BEAM_MASS, GRAVITY, GRIP_K_Z, TRIM_MAX]

/-- The clamp does not enforce the gate's band. With the project's numbers, the two shifts
at opposite ends of the clamp (robot A at -15 mm, robot B at +15 mm) and each robot's hands
at least 8 cm apart (`h` at least 0.04 m), robot A carries more than 58 % of the weight:
outside the 8 % band the lift gate accepts. In this model it is the gate's measurement, not
the clamp, that keeps the split even. -/
theorem opposite_trims_exceed_gate_band (h z σ e0 fAo fAi fBi fBo : ℝ)
    (hh0 : 0.04 ≤ h) (hh1 : h ≤ SPACING)
    (hAo : fAo = GRIP_K_Z * (e0 + -TRIM_MAX - z + σ * (SPACING + h)))
    (hAi : fAi = GRIP_K_Z * (e0 - -TRIM_MAX - z + σ * (SPACING - h)))
    (hBi : fBi = GRIP_K_Z * (e0 - TRIM_MAX - z - σ * (SPACING - h)))
    (hBo : fBo = GRIP_K_Z * (e0 + TRIM_MAX - z - σ * (SPACING + h)))
    (force : fAo + fAi + fBi + fBo = WEIGHT)
    (moment : fAo * (-SPACING - h) + fAi * (-SPACING + h)
            + fBi * (SPACING - h) + fBo * (SPACING + h) = 0) :
    BALANCED * WEIGHT < fAo + fAi - WEIGHT / 2 := by
  have eq := trim_shift GRIP_K_Z WEIGHT SPACING h z σ e0 (-TRIM_MAX) TRIM_MAX
    fAo fAi fBi fBo hAo hAi hBi hBo force moment
  by_contra hc
  have hx : fAo + fAi - WEIGHT / 2 ≤ BALANCED * WEIGHT := not_lt.mp hc
  have hP : 0 ≤ SPACING ^ 2 + h ^ 2 := by positivity
  have h1 := mul_le_mul_of_nonneg_left hx hP
  have h2 : 0 ≤ h * (SPACING - h) := mul_nonneg (by linarith) (by linarith)
  simp only [GRIP_K_Z, WEIGHT, BEAM_MASS, GRAVITY, SPACING, TRIM_MAX, BALANCED] at eq h1 h2
  nlinarith [eq, h1, h2]

/-- One hand, with the bar held still at height `p` under it: moving the hand's height by
`d` changes its force by `K d`, so a trim of at most `T` changes it by at most `K T`. -/
theorem hand_force_change_le (K T e d p : ℝ) (hK : 0 ≤ K) (hd : |d| ≤ T) :
    |K * (e + d - p) - K * (e - p)| ≤ K * T := by
  have h : K * (e + d - p) - K * (e - p) = K * d := by ring
  rw [h, abs_mul, abs_of_nonneg hK]
  exact mul_le_mul_of_nonneg_left hd hK

/-- With the project's numbers: a 15 mm trim through the 2500 N/m grip spring changes one
hand's force by at most 37.5 N. -/
theorem hand_force_change_37_5_N (e d p : ℝ) (hd : |d| ≤ TRIM_MAX) :
    |GRIP_K_Z * (e + d - p) - GRIP_K_Z * (e - p)| ≤ 37.5 :=
  le_trans (hand_force_change_le GRIP_K_Z TRIM_MAX e d p (by norm_num [GRIP_K_Z]) hd)
    (by norm_num [GRIP_K_Z, TRIM_MAX])

/-- Height does matter a little with two hands per robot. If robot A holds BOTH its hands
`c` higher than robot B's, its load rises by `K c h² / (s² + h²)`. (With one support point
per robot, `h = 0`, this vanishes: that is the case the comment in `_balance` describes.) -/
theorem lifting_both_hands_shifts_load (K W s h z σ e0 c fAo fAi fBi fBo : ℝ)
    (hAo : fAo = K * (e0 + c - z + σ * (s + h)))
    (hAi : fAi = K * (e0 + c - z + σ * (s - h)))
    (hBi : fBi = K * (e0 - z - σ * (s - h)))
    (hBo : fBo = K * (e0 - z - σ * (s + h)))
    (force : fAo + fAi + fBi + fBo = W)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0) :
    (s ^ 2 + h ^ 2) * (fAo + fAi - W / 2) = K * h ^ 2 * c := by
  have key := spring_share K W s h z σ (e0 + c) (e0 + c) e0 e0
    fAo fAi fBi fBo hAo hAi hBi hBo force moment
  linear_combination (1 / 2 : ℝ) * key

/-! ### The trim itself stays inside its clamp -/

/-- One tick of the load-shifting height in `_balance`:
`if abs(err) > SHARE_DEAD: shift = clip(shift + BALANCE_GAIN * err * dt, -TRIM_MAX, TRIM_MAX)`
(`SHARE_DEAD` is 0.01). The gain, the tick and the clamp are parameters here. -/
def shiftStep (gain dt trimMax shift err : ℝ) : ℝ :=
  if SHARE_DEAD < |err| then clip (shift + gain * err * dt) (-trimMax) trimMax else shift

/-- `carry_math.shift_step(shift, err, dt)`: `shiftStep` with the code's gain and clamp. This is
the definition the runnable twin `CarryExec.shiftStep` is proven equal to. -/
def codeShiftStep (shift err dt : ℝ) : ℝ := shiftStep BALANCE_GAIN dt TRIM_MAX shift err

/-- The shift after `n` ticks, from 0, for a sequence `err` of smoothed share errors. -/
def shiftSeq (gain dt trimMax : ℝ) (err : ℕ → ℝ) : ℕ → ℝ
  | 0 => 0
  | n + 1 => shiftStep gain dt trimMax (shiftSeq gain dt trimMax err n) (err n)

/-- For every sequence of share errors and at every tick, the shift is within the clamp
(15 mm in the project), so each hand's height target is within 15 mm of the common one. -/
theorem shift_bounded (gain dt trimMax : ℝ) (hT : 0 ≤ trimMax) (err : ℕ → ℝ) (n : ℕ) :
    |shiftSeq gain dt trimMax err n| ≤ trimMax := by
  induction n with
  | zero =>
    simp only [shiftSeq, abs_zero]
    exact hT
  | succ n ih =>
    simp only [shiftSeq]
    unfold shiftStep
    split_ifs
    · exact abs_clip_le _ trimMax hT
    · exact ih

end Carry
