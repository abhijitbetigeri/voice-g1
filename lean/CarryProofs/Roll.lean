/-
Roll: what the lift check could not promise before 2026-12-06, and what it promises now.

Before, the check tested the bar's clearance and the tilt of its long axis, and nothing
about how far its square section had turned about that axis. Part 1 keeps the proof that
this was a real gap: a pose passed the old check with a corner of the bar below the rack
top. It is history; no theorem below it uses it.

Now `carry_math.is_level(tilt, roll)` also wants `abs(roll) < ROLL`, where `roll` is
`sim.beam_roll()`: `atan2(a, b)` of the vertical components `a`, `b` of the bar's fore-aft
and up axes. Part 2 proves the strong statement: when the check passes, every point of the
bar is more than 2.9 mm above the rack top, and so no pose like the old one passes.

The model of the bar is the one in LiftGate.lean: a box with half-extents `BEAM_HX`,
`BEAM_HY`, `BEAM_HZ`; `(a, s, b)` is the unit vector of the vertical components of its
fore-aft, long and up axes; a point `(u, d, v)` of the bar is at height
`z + u a + d s + v b`.
-/
import CarryProofs.LiftGate

set_option autoImplicit false

noncomputable section

namespace Carry

/-! ### Part 1 (history): the check before the roll test -/

/-- HISTORICAL, about the lift check as it was before the roll test. A pose of the bar
passed its clearance and level tests with one corner more than 5 mm BELOW the rack top.
The lowest corner of the bar is at height `z - BEAM_HX |a| - BEAM_HY |s| - BEAM_HZ |b|`.
The pose: centre 38.5 mm above rest, tilted 1.41 degrees and rolled about 37 degrees.
The check now in the code refuses it (`old_pose_fails_the_check`,
`check_excludes_corner_below_rack`). -/
theorem old_gate_passed_with_corner_below_rack :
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

/-! ### Part 2: the check with the roll test -/

/-- `math.atan2(y, x)`: the angle of the point `(x, y)` from the positive x axis, between
-π and π. It is the argument of the complex number `x + y i`. `sim.beam_roll()` returns
`atan2(a, b)`. -/
def atan2 (y x : ℝ) : ℝ := Complex.arg ((x : ℂ) + (y : ℂ) * Complex.I)

/-- A point within the unit circle is no further from the x axis than its angle:
`|y| ≤ |atan2 y x|` when `x² + y² ≤ 1`. (Because `y = r sin φ` with `r ≤ 1`, and
`|sin φ| ≤ |φ|`.) -/
theorem abs_le_abs_atan2 (y x : ℝ) (h : x ^ 2 + y ^ 2 ≤ 1) : |y| ≤ |atan2 y x| := by
  unfold atan2
  have hsin := Complex.sin_arg ((x : ℂ) + (y : ℂ) * Complex.I)
  have habs := Complex.abs_im_le_norm ((x : ℂ) + (y : ℂ) * Complex.I)
  have him : ((x : ℂ) + (y : ℂ) * Complex.I).im = y := by simp
  have hnorm : ‖(x : ℂ) + (y : ℂ) * Complex.I‖ = Real.sqrt (x ^ 2 + y ^ 2) :=
    Complex.norm_add_mul_I x y
  rw [him, hnorm] at hsin habs
  obtain ⟨φ, hφ⟩ : ∃ φ : ℝ, φ = Complex.arg ((x : ℂ) + (y : ℂ) * Complex.I) := ⟨_, rfl⟩
  obtain ⟨r, hr⟩ : ∃ r : ℝ, r = Real.sqrt (x ^ 2 + y ^ 2) := ⟨_, rfl⟩
  rw [← hφ, ← hr] at hsin
  rw [← hr] at habs
  rw [← hφ]
  have hr0 : 0 ≤ r := by
    rw [hr]
    exact Real.sqrt_nonneg _
  have hsq : r ^ 2 = x ^ 2 + y ^ 2 := by
    rw [hr]
    exact Real.sq_sqrt (by positivity)
  have hr1 : r ≤ 1 := by nlinarith [hr0, hsq, h]
  rcases eq_or_lt_of_le hr0 with h0 | hpos
  · rw [← h0] at habs
    exact le_trans habs (abs_nonneg φ)
  · have hy : Real.sin φ * r = y := (eq_div_iff hpos.ne').mp hsin
    have hs : |Real.sin φ| ≤ |φ| := Real.abs_sin_le_abs
    rw [← hy, abs_mul, abs_of_nonneg hr0]
    calc |Real.sin φ| * r ≤ |Real.sin φ| * 1 :=
          mul_le_mul_of_nonneg_left hr1 (abs_nonneg _)
      _ = |Real.sin φ| := mul_one _
      _ ≤ |φ| := hs

/-- A number whose square is at most 1 is at most 1 in size. -/
theorem abs_le_one_of_sq_le_one (x : ℝ) (h : x ^ 2 ≤ 1) : |x| ≤ 1 := by
  rw [abs_le]
  constructor <;> nlinarith [h]

/-- The roll test bounds the roll term. If `(a, s, b)` is a unit vector and
`|atan2 a b| < R`, then `|a| < R`: the fore-aft axis of the bar's section points up or
down by less than `R`. -/
theorem roll_term_lt (a s b R : ℝ) (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hroll : |atan2 a b| < R) : |a| < R := by
  have h : b ^ 2 + a ^ 2 ≤ 1 := by nlinarith [sq_nonneg s]
  exact lt_of_le_of_lt (abs_le_abs_atan2 a b h) hroll

/-- The margin with the project's numbers: 38 mm of required clearance, minus what a tilt
of `LEVEL` takes off at the end of a 1.30 m half-length (34.04 mm), minus what a roll of
`ROLL` takes off at the edge of a 30 mm half-section (1.05 mm), leaves more than 2.9 mm. -/
theorem check_margin :
    (0.0029 : ℝ) < (LIFT_CLEAR - CLEAR_SLACK) - BEAM_HY * LEVEL - BEAM_HX * ROLL := by
  norm_num [LIFT_CLEAR, CLEAR_SLACK, BEAM_HY, LEVEL, BEAM_HX, ROLL]

/-- The lowest corner. When the lift check's clearance and level tests pass (tilt and
roll), the lowest of the bar's eight corners is more than 2.9 mm above the rack top. -/
theorem lift_check_lowest_corner (z a s b : ℝ) (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hclear : clearOk (z - REST_Z)) (hlevel : levelOk (Real.arcsin s) (atan2 a b)) :
    z - BEAM_HX * |a| - BEAM_HY * |s| - BEAM_HZ * |b| > RACK_TOP + 0.0029 := by
  obtain ⟨htilt, hroll⟩ := hlevel
  have hs := abs_le_one_of_sq_le_one s (by nlinarith [sq_nonneg a, sq_nonneg b])
  have hb := abs_le_one_of_sq_le_one b (by nlinarith [sq_nonneg a, sq_nonneg s])
  have ha : |a| < ROLL := roll_term_lt a s b ROLL hunit hroll
  have hsL : |s| < LEVEL :=
    slope_lt_of_tilt s LEVEL (abs_le.mp hs).1 (abs_le.mp hs).2 htilt
  have hm := check_margin
  have hc : z - (RACK_TOP + BEAM_HZ) > LIFT_CLEAR - CLEAR_SLACK := hclear
  have h1 : BEAM_HX * |a| ≤ BEAM_HX * ROLL :=
    mul_le_mul_of_nonneg_left ha.le (by norm_num [BEAM_HX])
  have h2 : BEAM_HY * |s| ≤ BEAM_HY * LEVEL :=
    mul_le_mul_of_nonneg_left hsL.le (by norm_num [BEAM_HY])
  have h3 : BEAM_HZ * |b| ≤ BEAM_HZ * 1 :=
    mul_le_mul_of_nonneg_left hb (by norm_num [BEAM_HZ])
  linarith

/-- THE WHOLE BAR IS CLEAR. When the lift check's clearance and level tests pass, every
point `(u, d, v)` of the bar (its eight corners, its edges, its underside, everything
inside the box) is more than 2.9 mm above the rack top. Unlike `lift_gate_bar_clear`
there is no roll term left over: the check itself bounds it. -/
theorem lift_check_bar_clear (z a s b u d v : ℝ) (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hu : |u| ≤ BEAM_HX) (hd : |d| ≤ BEAM_HY) (hv : |v| ≤ BEAM_HZ)
    (hclear : clearOk (z - REST_Z)) (hlevel : levelOk (Real.arcsin s) (atan2 a b)) :
    z + u * a + d * s + v * b > RACK_TOP + 0.0029 := by
  have hlow := lift_check_lowest_corner z a s b hunit hclear hlevel
  have h1 := neg_le_mul_of_abs_le u a BEAM_HX hu
  have h2 := neg_le_mul_of_abs_le d s BEAM_HY hd
  have h3 := neg_le_mul_of_abs_le v b BEAM_HZ hv
  linarith

/-- A half-extent with a sign in front is no larger than the half-extent. -/
theorem abs_sign_mul_le (e h : ℝ) (he : e = 1 ∨ e = -1) (hh : 0 ≤ h) : |e * h| ≤ h := by
  rcases he with rfl | rfl
  · exact le_of_eq (by rw [one_mul, abs_of_nonneg hh])
  · exact le_of_eq (by rw [neg_one_mul, abs_neg, abs_of_nonneg hh])

/-- The eight corners, one by one. `eu`, `ed`, `ev` are the signs (+1 or -1) that pick a
corner `(± BEAM_HX, ± BEAM_HY, ± BEAM_HZ)`. When the check passes, each corner is more
than 2.9 mm above the rack top. -/
theorem lift_check_corners_clear (z a s b eu ed ev : ℝ) (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hu : eu = 1 ∨ eu = -1) (hd : ed = 1 ∨ ed = -1) (hv : ev = 1 ∨ ev = -1)
    (hclear : clearOk (z - REST_Z)) (hlevel : levelOk (Real.arcsin s) (atan2 a b)) :
    z + (eu * BEAM_HX) * a + (ed * BEAM_HY) * s + (ev * BEAM_HZ) * b > RACK_TOP + 0.0029 :=
  lift_check_bar_clear z a s b (eu * BEAM_HX) (ed * BEAM_HY) (ev * BEAM_HZ) hunit
    (abs_sign_mul_le eu BEAM_HX hu (by norm_num [BEAM_HX]))
    (abs_sign_mul_le ed BEAM_HY hd (by norm_num [BEAM_HY]))
    (abs_sign_mul_le ev BEAM_HZ hv (by norm_num [BEAM_HZ])) hclear hlevel

/-- No pose passes the check with a corner at or below 2.9 mm above the rack top. In
particular none passes with a corner below the rack top, which is what
`old_gate_passed_with_corner_below_rack` exhibited for the old check. -/
theorem check_excludes_corner_below_rack :
    ¬ ∃ z a s b : ℝ, a ^ 2 + s ^ 2 + b ^ 2 = 1 ∧
      clearOk (z - REST_Z) ∧ levelOk (Real.arcsin s) (atan2 a b) ∧
      z - BEAM_HX * |a| - BEAM_HY * |s| - BEAM_HZ * |b| ≤ RACK_TOP + 0.0029 := by
  rintro ⟨z, a, s, b, hunit, hclear, hlevel, hlow⟩
  have h := lift_check_lowest_corner z a s b hunit hclear hlevel
  linarith

/-- The very pose of `old_gate_passed_with_corner_below_rack` (tilt `asin(81/3281)`, roll
`atan2(1968/3281, 2624/3281)`, about 37 degrees) fails the level test of the check. -/
theorem old_pose_fails_the_check :
    ¬ levelOk (Real.arcsin (81 / 3281)) (atan2 (1968 / 3281) (2624 / 3281)) := by
  intro hlevel
  have hclear : clearOk ((0.8985 : ℝ) - REST_Z) := by
    unfold clearOk
    norm_num [REST_Z, RACK_TOP, BEAM_HZ, LIFT_CLEAR, CLEAR_SLACK]
  have hlow := lift_check_lowest_corner 0.8985 (1968 / 3281) (81 / 3281) (2624 / 3281)
    (by norm_num) hclear hlevel
  rw [abs_of_pos (by norm_num : (0 : ℝ) < 1968 / 3281),
    abs_of_pos (by norm_num : (0 : ℝ) < 81 / 3281),
    abs_of_pos (by norm_num : (0 : ℝ) < 2624 / 3281)] at hlow
  norm_num [BEAM_HX, BEAM_HY, BEAM_HZ, RACK_TOP] at hlow

/-- The lift check, put together, with roll. `z i` is the bar's centre height at tick `i`,
`(a i, s i, b i)` the vertical components of its three axes, `La i`, `Lb i` the two
robots' measured loads; `ok i` is the check at tick `i`, true only if the code's three
tests hold. If the robots move off after tick `n`, then on each of the last 30 ticks or
more: EVERY point of the bar was more than 2.9 mm above the rack top, and each robot's
load was within 8 % of the measured total of half that total. -/
theorem lift_check_sound (z a s b La Lb : ℕ → ℝ) (ok : ℕ → Bool) (n : ℕ)
    (hunit : ∀ i, a i ^ 2 + s i ^ 2 + b i ^ 2 = 1)
    (hok : ∀ i, ok i = true →
      clearOk (z i - REST_Z) ∧ levelOk (Real.arcsin (s i)) (atan2 (a i) (b i)) ∧
        evenOk (share (La i) (La i + Lb i)) (share (Lb i) (La i + Lb i)))
    (hfire : steadyOk (goodTime TICK ok n)) :
    ∃ k : ℕ, 30 ≤ k ∧ k ≤ n ∧ ∀ i, n - k ≤ i → i < n →
      (∀ u d v : ℝ, |u| ≤ BEAM_HX → |d| ≤ BEAM_HY → |v| ≤ BEAM_HZ →
          z i + u * a i + d * s i + v * b i > RACK_TOP + 0.0029) ∧
        |La i - (La i + Lb i) / 2| < BALANCED * (La i + Lb i) := by
  obtain ⟨k, h30, hk, hrun⟩ := gate_held_30_ticks ok n hfire
  refine ⟨k, h30, hk, fun i h1 h2 => ?_⟩
  obtain ⟨hc, hl, he⟩ := hok i (hrun i h1 h2)
  obtain ⟨heA, _⟩ := he
  have hA : |share (La i) (La i + Lb i) - 1 / 2| < BALANCED := heA
  exact ⟨fun u d v hu hd hv =>
      lift_check_bar_clear (z i) (a i) (s i) (b i) u d v (hunit i) hu hd hv hc hl,
    (gate_share (La i) (Lb i) BALANCED (by norm_num [BALANCED]) hA).2⟩

end Carry
