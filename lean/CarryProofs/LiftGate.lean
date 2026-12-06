/-
Target 3: the lift gate (the `lift` phase of `CarryTask.tick`, sim/carry.py).

Every tick the code computes

    clear = bar_z - self.rest_z
    is_clear = clear > LIFT_CLEAR - 0.012
    is_level = abs(sim.beam_tilt()) < LEVEL
    is_even = all(abs(s - 0.5) < BALANCED for s in share.values())
    ok = is_clear and is_level and is_even
    self.good = self.good + dt if ok else 0.0

and hands four yes-or-no facts to the step table (carry/steps.bend): `clear`, `level`,
`even` and `steady = self.good >= HOLD_S`. The Bend law `lift_moves_off_only_after_the_check`
(LAWS.bend) proves the table lets the robots move off only when all four are true. What the
four facts mean in millimetres, newtons and ticks is arithmetic, which Bend cannot state.
That part is proven here.

The model of the bar: a rigid box with half-extents `BEAM_HX`, `BEAM_HY`, `BEAM_HZ` along its
own three axes, its centre at height `z`. `a`, `s`, `b` are the vertical components of those
three axes (fore-aft, long, up), so a point of the bar at `(u, d, v)` in the bar's own frame
is at height `z + u a + d s + v b`. `sim.beam_tilt()` returns `asin(s)`.
-/
import CarryProofs.Constants
import CarryProofs.Basic

set_option autoImplicit false

noncomputable section

namespace Carry

/-! ### Clear of the rack -/

/-- The tilt test bounds the slope: if `|asin s| < L` then `|s| < L`. (`s`, between -1
and 1, is the sine of the bar's tilt: its rise per metre of length.) -/
theorem slope_lt_of_tilt (s L : ℝ) (hs1 : -1 ≤ s) (hs2 : s ≤ 1)
    (htilt : |Real.arcsin s| < L) : |s| < L := by
  have h : |Real.sin (Real.arcsin s)| ≤ |Real.arcsin s| := Real.abs_sin_le_abs
  rw [Real.sin_arcsin hs1 hs2] at h
  exact lt_of_le_of_lt h htilt

/-- A product is at least minus the product of the sizes. -/
theorem neg_le_mul_of_abs_le (p q m : ℝ) (hp : |p| ≤ m) : -(m * |q|) ≤ p * q := by
  have h1 : |p * q| ≤ m * |q| := by
    rw [abs_mul]
    exact mul_le_mul_of_nonneg_right hp (abs_nonneg q)
  have h2 := neg_abs_le (p * q)
  linarith

/-- No point of a box with half-extents `ex ey ez` is lower than its centre height minus
`ex |a| + ey |s| + ez`, where `a` and `s` are the vertical components of its first two axes. -/
theorem bar_point_height (z a s b u d v ex ey ez : ℝ)
    (hu : |u| ≤ ex) (hd : |d| ≤ ey) (hv : |v| ≤ ez) (hb : |b| ≤ 1) :
    z - ex * |a| - ey * |s| - ez ≤ z + u * a + d * s + v * b := by
  have h1 := neg_le_mul_of_abs_le u a ex hu
  have h2 := neg_le_mul_of_abs_le d s ey hd
  have h3 := neg_le_mul_of_abs_le v b ez hv
  have hz0 : 0 ≤ ez := le_trans (abs_nonneg v) hv
  have h4 : ez * |b| ≤ ez * 1 := mul_le_mul_of_nonneg_left hb hz0
  linarith

/-- The centre line. If the bar's centre is more than `c` above its resting height `rest`
and its tilt is under `L`, every point of its centre line (at most `ey` from the centre) is
more than `c - ey L` above `rest`. -/
theorem centre_line_clearance (z s d rest ey c L : ℝ) (hs1 : -1 ≤ s) (hs2 : s ≤ 1)
    (hd : |d| ≤ ey) (hclear : z - rest > c) (htilt : |Real.arcsin s| < L) :
    z + d * s > rest + (c - ey * L) := by
  have hsL := slope_lt_of_tilt s L hs1 hs2 htilt
  have hy0 : 0 ≤ ey := le_trans (abs_nonneg d) hd
  have h1 : ey * |s| ≤ ey * L := mul_le_mul_of_nonneg_left hsL.le hy0
  have h2 := neg_le_mul_of_abs_le d s ey hd
  linarith

/-- The whole bar. Under the same two gate conditions, every point of the bar is more than
`(c - ey L) - ex |a|` above the rack top, where `a` measures how far the bar has rolled
about its long axis (0 when its section is upright). -/
theorem lift_gate_clearance (z a s b u d v rackTop ex ey ez c L : ℝ)
    (hs1 : -1 ≤ s) (hs2 : s ≤ 1) (hb : |b| ≤ 1)
    (hu : |u| ≤ ex) (hd : |d| ≤ ey) (hv : |v| ≤ ez)
    (hclear : z - (rackTop + ez) > c) (htilt : |Real.arcsin s| < L) :
    z + u * a + d * s + v * b > rackTop + (c - ey * L) - ex * |a| := by
  have hsL := slope_lt_of_tilt s L hs1 hs2 htilt
  have hy0 : 0 ≤ ey := le_trans (abs_nonneg d) hd
  have h1 : ey * |s| ≤ ey * L := mul_le_mul_of_nonneg_left hsL.le hy0
  have h2 := bar_point_height z a s b u d v ex ey ez hu hd hv hb
  linarith

/-- The margin with the project's numbers: 38 mm of required clearance minus what a
1.5 degree tilt can take off at the end of a 1.30 m half-length (34.04 mm) leaves more
than 3.9 mm. -/
theorem gate_margin : (0.0039 : ℝ) < (LIFT_CLEAR - CLEAR_SLACK) - BEAM_HY * LEVEL := by
  have hπ : Real.pi < 3927 / 1250 := lt_of_lt_of_eq Real.pi_lt_d4 (by norm_num)
  unfold LIFT_CLEAR CLEAR_SLACK BEAM_HY LEVEL
  linarith

/-- Both ends are clear. When the gate's clearance and level tests pass, both ends of the
bar's centre line are more than 3.9 mm above the height the centre line rested at (0.86 m),
that is, above 0.8639 m. The rack top is at 0.83 m. -/
theorem lift_gate_ends_clear (z s : ℝ) (hs1 : -1 ≤ s) (hs2 : s ≤ 1)
    (hclear : z - REST_Z > LIFT_CLEAR - CLEAR_SLACK) (htilt : |Real.arcsin s| < LEVEL) :
    z - BEAM_HY * s > REST_Z + 0.0039 ∧ z + BEAM_HY * s > REST_Z + 0.0039 := by
  have hHY : (0 : ℝ) ≤ BEAM_HY := by norm_num [BEAM_HY]
  have hm := gate_margin
  have h1 := centre_line_clearance z s BEAM_HY REST_Z BEAM_HY (LIFT_CLEAR - CLEAR_SLACK) LEVEL
    hs1 hs2 (le_of_eq (abs_of_nonneg hHY)) hclear htilt
  have h2 := centre_line_clearance z s (-BEAM_HY) REST_Z BEAM_HY (LIFT_CLEAR - CLEAR_SLACK)
    LEVEL hs1 hs2 (le_of_eq (by rw [abs_neg, abs_of_nonneg hHY])) hclear htilt
  constructor <;> linarith

/-- The same, measured from the rack. When the gate's clearance and level tests pass, both
ends of the bar's centre line are more than 33.9 mm above the rack top (0.83 m). The bar's
section is 30 mm from centre line to underside, which is where the other 30 mm goes. -/
theorem lift_gate_ends_above_rack_top (z s : ℝ) (hs1 : -1 ≤ s) (hs2 : s ≤ 1)
    (hclear : z - REST_Z > LIFT_CLEAR - CLEAR_SLACK) (htilt : |Real.arcsin s| < LEVEL) :
    z - BEAM_HY * s > RACK_TOP + 0.0339 ∧ z + BEAM_HY * s > RACK_TOP + 0.0339 := by
  obtain ⟨h1, h2⟩ := lift_gate_ends_clear z s hs1 hs2 hclear htilt
  unfold REST_Z BEAM_HZ at h1 h2
  constructor <;> linarith

/-- The whole bar, with roll. When the gate's clearance and level tests pass, every point
of the bar is more than `3.9 mm - 30 mm * |a|` above the rack top (0.83 m), where `a` is
the vertical component of the bar's fore-aft axis: the sine of its roll about its long
axis, times the cosine of its tilt. The gate does not measure `a`. -/
theorem lift_gate_bar_clear (z a s b u d v : ℝ)
    (hs1 : -1 ≤ s) (hs2 : s ≤ 1) (hb : |b| ≤ 1)
    (hu : |u| ≤ BEAM_HX) (hd : |d| ≤ BEAM_HY) (hv : |v| ≤ BEAM_HZ)
    (hclear : z - REST_Z > LIFT_CLEAR - CLEAR_SLACK) (htilt : |Real.arcsin s| < LEVEL) :
    z + u * a + d * s + v * b > RACK_TOP + 0.0039 - BEAM_HX * |a| := by
  have hm := gate_margin
  have h := lift_gate_clearance z a s b u d v RACK_TOP BEAM_HX BEAM_HY BEAM_HZ
    (LIFT_CLEAR - CLEAR_SLACK) LEVEL hs1 hs2 hb hu hd hv hclear htilt
  linarith

/-- The whole bar, not rolled (`a = 0`). When the gate's clearance and level tests pass,
every point of the bar, its underside and its ends included, is more than 3.9 mm above the
rack top. -/
theorem lift_gate_bar_clear_no_roll (z s b u d v : ℝ)
    (hs1 : -1 ≤ s) (hs2 : s ≤ 1) (hb : |b| ≤ 1)
    (hu : |u| ≤ BEAM_HX) (hd : |d| ≤ BEAM_HY) (hv : |v| ≤ BEAM_HZ)
    (hclear : z - REST_Z > LIFT_CLEAR - CLEAR_SLACK) (htilt : |Real.arcsin s| < LEVEL) :
    z + d * s + v * b > RACK_TOP + 0.0039 := by
  have h := lift_gate_bar_clear z 0 s b u d v hs1 hs2 hb hu hd hv hclear htilt
  rw [mul_zero, abs_zero, mul_zero, add_zero, sub_zero] at h
  exact h

/-! ### Evenly loaded -/

/-- `CarryTask.shares`: a robot's fraction of the measured total hand load, or 0 when the
total is 1 N or less. -/
def share (L T : ℝ) : ℝ := if 1 < T then L / T else 0

/-- The balance test. If robot A's share is within `B` of one half (`B` at most 1/2), the
hands carry more than 1 N in total and robot A's load is within `B` times the total of half
the total. -/
theorem gate_share (La Lb B : ℝ) (hB : B ≤ 1 / 2)
    (h : |share La (La + Lb) - 1 / 2| < B) :
    1 < La + Lb ∧ |La - (La + Lb) / 2| < B * (La + Lb) := by
  unfold share at h
  split_ifs at h with hT
  · refine ⟨hT, ?_⟩
    have hT0 : 0 < La + Lb := by linarith
    obtain ⟨q, hq⟩ : ∃ q : ℝ, q = La / (La + Lb) := ⟨_, rfl⟩
    rw [← hq] at h
    have hLa : q * (La + Lb) = La := (eq_div_iff hT0.ne').mp hq
    obtain ⟨h1, h2⟩ := abs_lt.mp h
    have p1 : 0 < (q - 1 / 2 + B) * (La + Lb) := mul_pos (by linarith) hT0
    have p2 : 0 < (B - (q - 1 / 2)) * (La + Lb) := mul_pos (by linarith) hT0
    rw [abs_lt]
    constructor <;> nlinarith [p1, p2, hLa]
  · exfalso
    obtain ⟨h1, _⟩ := abs_lt.mp h
    linarith

/-- With the project's numbers. If the balance test passes and the hands carry the whole
bar (`La + Lb` is its weight, 58.86 N), each robot's load is within 4.7088 N of 29.43 N:
between 24.72 N and 34.14 N. -/
theorem lift_gate_loads (La Lb : ℝ) (statics : La + Lb = WEIGHT)
    (h : |share La (La + Lb) - 1 / 2| < BALANCED) :
    |La - 29.43| < 4.7088 ∧ |Lb - 29.43| < 4.7088 := by
  have hB : BALANCED ≤ 1 / 2 := by norm_num [BALANCED]
  obtain ⟨_, hA⟩ := gate_share La Lb BALANCED hB h
  rw [statics] at hA
  have e1 : WEIGHT / 2 = 29.43 := HALF_WEIGHT_eq
  have e2 : BALANCED * WEIGHT = 4.7088 := by norm_num [BALANCED, WEIGHT, BEAM_MASS, GRAVITY]
  rw [e1, e2] at hA
  refine ⟨hA, ?_⟩
  have hLb : Lb - 29.43 = -(La - 29.43) := by
    rw [← e1]
    linarith
  rw [hLb, abs_neg]
  exact hA

/-! ### Held for the hold time -/

/-- The `good` counter after `n` ticks: `good = good + dt if ok else 0.0`, from 0. -/
def goodTime (dt : ℝ) (ok : ℕ → Bool) : ℕ → ℝ
  | 0 => 0
  | n + 1 => if ok n then goodTime dt ok n + dt else 0

/-- The counter is the tick length times the number `k` of ticks, counting back from now,
on which the gate's test passed without a break. -/
theorem goodTime_run (dt : ℝ) (ok : ℕ → Bool) (n : ℕ) :
    ∃ k : ℕ, k ≤ n ∧ goodTime dt ok n = k * dt ∧ ∀ i, n - k ≤ i → i < n → ok i = true := by
  induction n with
  | zero =>
    exact ⟨0, le_refl 0, by simp [goodTime], fun i _ hi => absurd hi (Nat.not_lt_zero i)⟩
  | succ n ih =>
    obtain ⟨k, hk, hg, hrun⟩ := ih
    cases hok : ok n with
    | true =>
      have e : goodTime dt ok (n + 1) = goodTime dt ok n + dt := by simp [goodTime, hok]
      refine ⟨k + 1, by omega, ?_, ?_⟩
      · rw [e, hg]
        push_cast
        ring
      · intro i h1 h2
        by_cases hi : i < n
        · exact hrun i (by omega) hi
        · have hin : i = n := by omega
          rw [hin]
          exact hok
    | false =>
      have e : goodTime dt ok (n + 1) = 0 := by simp [goodTime, hok]
      refine ⟨0, by omega, ?_, ?_⟩
      · rw [e]
        simp
      · intro i h1 h2
        omega

/-- If the counter has reached `H`, the test passed on each of the last `k` ticks, and
those ticks span at least `H` seconds. -/
theorem gate_held (dt H : ℝ) (ok : ℕ → Bool) (n : ℕ) (hfire : H ≤ goodTime dt ok n) :
    ∃ k : ℕ, k ≤ n ∧ H ≤ k * dt ∧ ∀ i, n - k ≤ i → i < n → ok i = true := by
  obtain ⟨k, hk, hg, hrun⟩ := goodTime_run dt ok n
  refine ⟨k, hk, ?_, hrun⟩
  rw [← hg]
  exact hfire

/-- With the project's numbers (50 ticks a second, 0.6 s): when the robots move off, the
gate's test has passed on each of the last 30 ticks or more. -/
theorem gate_held_30_ticks (ok : ℕ → Bool) (n : ℕ) (hfire : HOLD_S ≤ goodTime TICK ok n) :
    ∃ k : ℕ, 30 ≤ k ∧ k ≤ n ∧ ∀ i, n - k ≤ i → i < n → ok i = true := by
  obtain ⟨k, hk, hH, hrun⟩ := gate_held TICK HOLD_S ok n hfire
  refine ⟨k, ?_, hk, hrun⟩
  have e1 : HOLD_S = 30 * TICK := by norm_num [HOLD_S, TICK]
  have ht : (0 : ℝ) < TICK := by norm_num [TICK]
  rw [e1] at hH
  have h30 : (30 : ℝ) ≤ (k : ℝ) := le_of_mul_le_mul_right hH ht
  exact_mod_cast h30

/-- The lift gate, put together. `z i`, `s i`, `La i`, `Lb i` are the bar's centre height,
the sine of its tilt and the two robots' measured loads at tick `i`; `ok i` is the gate's
test at tick `i`, which is true only if the code's three conditions hold. If the robots
move off after tick `n`, then on each of the last 30 ticks or more: both ends of the bar's
centre line were more than 3.9 mm above its resting height (above 0.8639 m), and each
robot's load was within 8 % of the measured total of half that total. -/
theorem lift_gate_sound (z s La Lb : ℕ → ℝ) (ok : ℕ → Bool) (n : ℕ)
    (hs : ∀ i, -1 ≤ s i ∧ s i ≤ 1)
    (hok : ∀ i, ok i = true →
      z i - REST_Z > LIFT_CLEAR - CLEAR_SLACK ∧ |Real.arcsin (s i)| < LEVEL ∧
        |share (La i) (La i + Lb i) - 1 / 2| < BALANCED)
    (hfire : HOLD_S ≤ goodTime TICK ok n) :
    ∃ k : ℕ, 30 ≤ k ∧ k ≤ n ∧ ∀ i, n - k ≤ i → i < n →
      (z i - BEAM_HY * s i > REST_Z + 0.0039 ∧ z i + BEAM_HY * s i > REST_Z + 0.0039) ∧
        |La i - (La i + Lb i) / 2| < BALANCED * (La i + Lb i) := by
  obtain ⟨k, h30, hk, hrun⟩ := gate_held_30_ticks ok n hfire
  refine ⟨k, h30, hk, fun i h1 h2 => ?_⟩
  obtain ⟨hc, ht, hsh⟩ := hok i (hrun i h1 h2)
  exact ⟨lift_gate_ends_clear (z i) (s i) (hs i).1 (hs i).2 hc ht,
    (gate_share (La i) (Lb i) BALANCED (by norm_num [BALANCED]) hsh).2⟩

end Carry
