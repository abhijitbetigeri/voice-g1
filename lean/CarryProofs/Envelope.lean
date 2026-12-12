/-
The headline results in assume-guarantee form.

Each theorem here says: IF the carry stays inside an envelope (named bounds on quantities
the simulator can measure), THEN a guarantee holds. The bounds are symbols. Nothing here
says a run stays inside the envelope: that is for measurement, and the place to put the
measured numbers is marked at the end of this file.

The envelope's bounds:

    a    m/s²   the bar's vertical acceleration is at most `a` in size
    μ    N m    the hand forces' net moment about the bar's centre is at most `μ` in size
                (0 for a bar that is not being spun up or slowed; see `split_guarantee_static`)
    ρ    rad    the bar's roll about its long axis is at most `ρ` in size
    δ    m      each robot's hand midpoint is within `δ` of its slot, `s` from the bar's centre
    Δ    N      a robot's own two hands differ in force by at most `Δ`
    T    m      a robot's own-hand height shift is at most `T` in size (the clamp, `TRIM_MAX`)
    c    m      the bar's centre is at least `c` above where it rested
    lam  -      the bar's long axis rises or falls at most `lam` per metre (the sine of its tilt)

The guarantees:

    force_sum_guarantee     the four hand forces sum to within `m a` of the weight
    split_guarantee         robot A's load is within `(F δ + (hA + hB) Δ + μ) / (2 (s - δ))`
                            of half the total hand force `F`
    split_guarantee_weight  ... and so within that plus `m a / 2` of half the WEIGHT
    trim_split_guarantee    with own-hand shifts inside the clamp, through the grip springs:
                            within `K T + m a / 2` of half the weight
    clearance_guarantee     every point of the bar is at least `c - ey lam - ex ρ` above the
                            rack top

The forces are vertical and act at points along the bar, as in LoadSharing.lean.
-/
import CarryProofs.LoadSharing
import CarryProofs.Roll

set_option autoImplicit false

noncomputable section

namespace Carry

/-! ### Guarantee 1: the hands carry the weight, give or take `m a` -/

/-- ASSUME the bar's vertical acceleration is at most `a` in size. GUARANTEE: the total
hand force `F` is within `m a` of the weight `m g`. -/
theorem force_sum_guarantee (m g a acc F : ℝ) (hm : 0 ≤ m)
    (newton : m * acc = F - m * g) (h_acc : |acc| ≤ a) :
    |F - m * g| ≤ m * a :=
  hands_sum_near_weight m g acc a F hm newton h_acc

/-! ### Guarantee 2: how far the split can be from half -/

/-- ASSUME each robot's hand midpoint is within `δ` of its slot (`s` from the bar's centre;
`ea`, `eb` are the two offsets), each robot's own two hands differ in force by at most `Δ`,
and the net moment `M` of the hand forces about the bar's centre is at most `μ` in size.
GUARANTEE: robot A's load is within `(F δ + (hA + hB) Δ + μ) / (2 (s - δ))` of half the
total hand force `F`. (`hA`, `hB`: half the distance between a robot's own hands.) -/
theorem split_guarantee (F s δ Δ μ ea eb hA hB M fAo fAi fBi fBo : ℝ)
    (hF : 0 ≤ F) (hδ : δ < s) (hhA : 0 ≤ hA) (hhB : 0 ≤ hB)
    (h_offA : |ea| ≤ δ) (h_offB : |eb| ≤ δ)
    (h_ownA : |fAi - fAo| ≤ Δ) (h_ownB : |fBo - fBi| ≤ Δ) (h_moment : |M| ≤ μ)
    (force : fAo + fAi + fBi + fBo = F)
    (moment : fAo * (-(s + ea) - hA) + fAi * (-(s + ea) + hA)
            + fBi * ((s + eb) - hB) + fBo * ((s + eb) + hB) = M) :
    |fAo + fAi - F / 2| ≤ (F * δ + (hA + hB) * Δ + μ) / (2 * (s - δ)) := by
  obtain ⟨a1, a2⟩ := abs_le.mp h_offA
  obtain ⟨b1, b2⟩ := abs_le.mp h_offB
  obtain ⟨dA1, dA2⟩ := abs_le.mp h_ownA
  obtain ⟨dB1, dB2⟩ := abs_le.mp h_ownB
  obtain ⟨m1, m2⟩ := abs_le.mp h_moment
  have key : (2 * s + ea + eb) * (fAo + fAi - F / 2)
      = F * (eb - ea) / 2 + hA * (fAi - fAo) + hB * (fBo - fBi) - M := by
    linear_combination (-1 : ℝ) * moment + (s + eb) * force
  have hd : 0 < 2 * (s - δ) := by linarith
  -- the right-hand side of `key` is at most the bound in size
  have q1 : F * (eb - ea) ≤ F * (2 * δ) := mul_le_mul_of_nonneg_left (by linarith) hF
  have q2 : F * (-(2 * δ)) ≤ F * (eb - ea) := mul_le_mul_of_nonneg_left (by linarith) hF
  have q3 : hA * (fAi - fAo) ≤ hA * Δ := mul_le_mul_of_nonneg_left dA2 hhA
  have q4 : hA * (-Δ) ≤ hA * (fAi - fAo) := mul_le_mul_of_nonneg_left dA1 hhA
  have q5 : hB * (fBo - fBi) ≤ hB * Δ := mul_le_mul_of_nonneg_left dB2 hhB
  have q6 : hB * (-Δ) ≤ hB * (fBo - fBi) := mul_le_mul_of_nonneg_left dB1 hhB
  have up : (2 * s + ea + eb) * (fAo + fAi - F / 2) ≤ F * δ + (hA + hB) * Δ + μ := by
    rw [key]
    linarith
  have lo : -(F * δ + (hA + hB) * Δ + μ) ≤ (2 * s + ea + eb) * (fAo + fAi - F / 2) := by
    rw [key]
    linarith
  have core : |fAo + fAi - F / 2| * (2 * (s - δ)) ≤ F * δ + (hA + hB) * Δ + μ := by
    rcases le_total 0 (fAo + fAi - F / 2) with hx | hx
    · rw [abs_of_nonneg hx]
      have p1 : 0 ≤ (fAo + fAi - F / 2) * ((2 * s + ea + eb) - 2 * (s - δ)) :=
        mul_nonneg hx (by linarith)
      nlinarith [p1, up]
    · rw [abs_of_nonpos hx]
      have p1 : 0 ≤ (-(fAo + fAi - F / 2)) * ((2 * s + ea + eb) - 2 * (s - δ)) :=
        mul_nonneg (by linarith) (by linarith)
      nlinarith [p1, lo]
  exact (le_div_iff₀ hd).mpr core

/-- The static case of `split_guarantee`: no net moment (`μ = 0`), which is what "the bar
is not being spun up or slowed" means. Robot A's load is within
`(F δ + (hA + hB) Δ) / (2 (s - δ))` of half the total hand force. -/
theorem split_guarantee_static (F s δ Δ ea eb hA hB fAo fAi fBi fBo : ℝ)
    (hF : 0 ≤ F) (hδ : δ < s) (hhA : 0 ≤ hA) (hhB : 0 ≤ hB)
    (h_offA : |ea| ≤ δ) (h_offB : |eb| ≤ δ)
    (h_ownA : |fAi - fAo| ≤ Δ) (h_ownB : |fBo - fBi| ≤ Δ)
    (force : fAo + fAi + fBi + fBo = F)
    (moment : fAo * (-(s + ea) - hA) + fAi * (-(s + ea) + hA)
            + fBi * ((s + eb) - hB) + fBo * ((s + eb) + hB) = 0) :
    |fAo + fAi - F / 2| ≤ (F * δ + (hA + hB) * Δ) / (2 * (s - δ)) := by
  have h := split_guarantee F s δ Δ 0 ea eb hA hB 0 fAo fAi fBi fBo hF hδ hhA hhB
    h_offA h_offB h_ownA h_ownB (le_of_eq abs_zero) force moment
  rw [add_zero] at h
  exact h

/-- Guarantees 1 and 2 together, measured from the WEIGHT rather than from the total hand
force. ASSUME the envelope of `split_guarantee` and vertical acceleration at most `a`.
GUARANTEE: robot A's load is within
`(F δ + (hA + hB) Δ + μ) / (2 (s - δ)) + m a / 2` of half the weight `m g`. -/
theorem split_guarantee_weight (m g a acc F s δ Δ μ ea eb hA hB M fAo fAi fBi fBo : ℝ)
    (hm : 0 ≤ m) (hF : 0 ≤ F) (hδ : δ < s) (hhA : 0 ≤ hA) (hhB : 0 ≤ hB)
    (newton : m * acc = F - m * g) (h_acc : |acc| ≤ a)
    (h_offA : |ea| ≤ δ) (h_offB : |eb| ≤ δ)
    (h_ownA : |fAi - fAo| ≤ Δ) (h_ownB : |fBo - fBi| ≤ Δ) (h_moment : |M| ≤ μ)
    (force : fAo + fAi + fBi + fBo = F)
    (moment : fAo * (-(s + ea) - hA) + fAi * (-(s + ea) + hA)
            + fBi * ((s + eb) - hB) + fBo * ((s + eb) + hB) = M) :
    |fAo + fAi - m * g / 2|
      ≤ (F * δ + (hA + hB) * Δ + μ) / (2 * (s - δ)) + m * a / 2 := by
  have h1 := split_guarantee F s δ Δ μ ea eb hA hB M fAo fAi fBi fBo hF hδ hhA hhB
    h_offA h_offB h_ownA h_ownB h_moment force moment
  have h2 := force_sum_guarantee m g a acc F hm newton h_acc
  obtain ⟨x1, x2⟩ := abs_le.mp h1
  obtain ⟨y1, y2⟩ := abs_le.mp h2
  rw [abs_le]
  constructor <;> linarith

/-! ### Guarantee 3: own-hand shifts inside the clamp, through the grip springs -/

/-- ASSUME the robots stand symmetrically (`s` either side), each holds the bar through
vertical springs of stiffness `K` with its outer hand `uA` (or `uB`) higher and its inner
hand as much lower than a common height, both shifts are within the clamp `T`, the bar
has no net moment, and its vertical acceleration is at most `a`. GUARANTEE: robot A's
load is within `K T + m a / 2` of half the weight. -/
theorem trim_split_guarantee (m g a acc K T F s h z σ e0 uA uB fAo fAi fBi fBo : ℝ)
    (hm : 0 ≤ m) (hK : 0 ≤ K) (hs : 0 < s) (hh : 0 ≤ h)
    (newton : m * acc = F - m * g) (h_acc : |acc| ≤ a)
    (h_shiftA : |uA| ≤ T) (h_shiftB : |uB| ≤ T)
    (hAo : fAo = K * (e0 + uA - z + σ * (s + h)))
    (hAi : fAi = K * (e0 - uA - z + σ * (s - h)))
    (hBi : fBi = K * (e0 - uB - z - σ * (s - h)))
    (hBo : fBo = K * (e0 + uB - z - σ * (s + h)))
    (force : fAo + fAi + fBi + fBo = F)
    (moment : fAo * (-s - h) + fAi * (-s + h) + fBi * (s - h) + fBo * (s + h) = 0) :
    |fAo + fAi - m * g / 2| ≤ K * T + m * a / 2 := by
  have h1 := trim_shift_bound K T F s h z σ e0 uA uB fAo fAi fBi fBo hK hs hh
    h_shiftA h_shiftB hAo hAi hBi hBo force moment
  have h2 := force_sum_guarantee m g a acc F hm newton h_acc
  obtain ⟨x1, x2⟩ := abs_le.mp h1
  obtain ⟨y1, y2⟩ := abs_le.mp h2
  rw [abs_le]
  constructor <;> linarith

/-! ### Guarantee 4: the whole bar is clear of the rack -/

/-- ASSUME the bar's centre is at least `c` above where it rested (`rackTop + ez`), its
long axis rises at most `lam` per metre (`|s| ≤ lam`) and its roll about that axis is at
most `ρ` (`|atan2 a b| ≤ ρ`). GUARANTEE: every point `(u, d, v)` of the bar, a box with
half-extents `ex`, `ey`, `ez`, is at least `c - ey lam - ex ρ` above the rack top.
`(a, s, b)` is the unit vector of the vertical components of the bar's three axes. -/
theorem clearance_guarantee (z a s b u d v rackTop ex ey ez c lam ρ : ℝ)
    (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hu : |u| ≤ ex) (hd : |d| ≤ ey) (hv : |v| ≤ ez)
    (h_clear : c ≤ z - (rackTop + ez)) (h_tilt : |s| ≤ lam) (h_roll : |atan2 a b| ≤ ρ) :
    rackTop + (c - ey * lam - ex * ρ) ≤ z + u * a + d * s + v * b := by
  have hb : |b| ≤ 1 := abs_le_one_of_sq_le_one b (by nlinarith [sq_nonneg a, sq_nonneg s])
  have ha : |a| ≤ ρ :=
    le_trans (abs_le_abs_atan2 a b (by nlinarith [sq_nonneg s])) h_roll
  have hx0 : 0 ≤ ex := le_trans (abs_nonneg u) hu
  have hy0 : 0 ≤ ey := le_trans (abs_nonneg d) hd
  have h1 : ex * |a| ≤ ex * ρ := mul_le_mul_of_nonneg_left ha hx0
  have h2 : ey * |s| ≤ ey * lam := mul_le_mul_of_nonneg_left h_tilt hy0
  have h3 := bar_point_height z a s b u d v ex ey ez hu hd hv hb
  linarith

/-- The same with the tilt given as an angle, as the simulator reports it: `|asin s| ≤ L`
in place of `|s| ≤ lam`. Every point of the bar is at least `c - ey L - ex ρ` above the
rack top. -/
theorem clearance_guarantee_angles (z a s b u d v rackTop ex ey ez c L ρ : ℝ)
    (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hu : |u| ≤ ex) (hd : |d| ≤ ey) (hv : |v| ≤ ez)
    (h_clear : c ≤ z - (rackTop + ez)) (h_tilt : |Real.arcsin s| ≤ L)
    (h_roll : |atan2 a b| ≤ ρ) :
    rackTop + (c - ey * L - ex * ρ) ≤ z + u * a + d * s + v * b := by
  have hs := abs_le_one_of_sq_le_one s (by nlinarith [sq_nonneg a, sq_nonneg b])
  have hsin : |Real.sin (Real.arcsin s)| ≤ |Real.arcsin s| := Real.abs_sin_le_abs
  rw [Real.sin_arcsin (abs_le.mp hs).1 (abs_le.mp hs).2] at hsin
  exact clearance_guarantee z a s b u d v rackTop ex ey ez c L ρ hunit hu hd hv h_clear
    (le_trans hsin h_tilt) h_roll

/-! ### Numeric corollaries

================================================================================
  PLACE FOR MEASURED NUMBERS.

  Everything above is symbolic. To state what a set of runs guarantees, add a
  corollary below that fixes `a`, `μ`, `ρ`, `δ`, `Δ`, `c`, `lam` to the bounds
  measured on those runs, and prove it by applying the theorem above and
  `norm_num`. Say in its comment which runs the numbers came from; a corollary
  with measured numbers is a statement about those runs' envelope, not a proof
  that every run stays inside it.

  The two corollaries below use no measurement: only the project's own
  constants (the bar, the clamp, the spring, the lift check's thresholds).
  The four after them (2026-12-06) use the runtime monitor's limits and two
  measured bounds; each says which kind it is.
================================================================================
-/

/-- With the project's bar (6 kg), spring (2500 N/m), clamp (15 mm) and spacing (0.5 m),
and the acceleration bound `a` still a symbol: robot A's load is within
`37.5 + 3 a` newtons of 29.43 N. -/
theorem trim_split_guarantee_project (a acc F h z σ e0 uA uB fAo fAi fBi fBo : ℝ)
    (hh : 0 ≤ h) (newton : BEAM_MASS * acc = F - BEAM_MASS * GRAVITY) (h_acc : |acc| ≤ a)
    (h_shiftA : |uA| ≤ TRIM_MAX) (h_shiftB : |uB| ≤ TRIM_MAX)
    (hAo : fAo = GRIP_K_Z * (e0 + uA - z + σ * (SPACING + h)))
    (hAi : fAi = GRIP_K_Z * (e0 - uA - z + σ * (SPACING - h)))
    (hBi : fBi = GRIP_K_Z * (e0 - uB - z - σ * (SPACING - h)))
    (hBo : fBo = GRIP_K_Z * (e0 + uB - z - σ * (SPACING + h)))
    (force : fAo + fAi + fBi + fBo = F)
    (moment : fAo * (-SPACING - h) + fAi * (-SPACING + h)
            + fBi * (SPACING - h) + fBo * (SPACING + h) = 0) :
    |fAo + fAi - 29.43| ≤ 37.5 + 3 * a := by
  have h1 := trim_split_guarantee BEAM_MASS GRAVITY a acc GRIP_K_Z TRIM_MAX F SPACING h z σ e0
    uA uB fAo fAi fBi fBo (by norm_num [BEAM_MASS]) (by norm_num [GRIP_K_Z])
    (by norm_num [SPACING]) hh newton h_acc h_shiftA h_shiftB hAo hAi hBi hBo force moment
  have e1 : BEAM_MASS * GRAVITY / 2 = 29.43 := by norm_num [BEAM_MASS, GRAVITY]
  have e2 : GRIP_K_Z * TRIM_MAX + BEAM_MASS * a / 2 = 37.5 + 3 * a := by
    unfold GRIP_K_Z TRIM_MAX BEAM_MASS
    linarith
  rw [e1, e2] at h1
  exact h1

/-- With the project's bar and the lift check's own thresholds as the envelope (centre
38 mm up, tilt at most `LEVEL`, roll at most `ROLL`): every point of the bar is at least
2.9 mm above the rack top. (`lift_check_bar_clear` is the strict form of this, stated on
the check itself.) -/
theorem clearance_guarantee_project (z a s b u d v : ℝ)
    (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hu : |u| ≤ BEAM_HX) (hd : |d| ≤ BEAM_HY) (hv : |v| ≤ BEAM_HZ)
    (h_clear : LIFT_CLEAR - CLEAR_SLACK ≤ z - REST_Z)
    (h_tilt : |Real.arcsin s| ≤ LEVEL) (h_roll : |atan2 a b| ≤ ROLL) :
    RACK_TOP + 0.0029 ≤ z + u * a + d * s + v * b := by
  have h := clearance_guarantee_angles z a s b u d v RACK_TOP BEAM_HX BEAM_HY BEAM_HZ
    (LIFT_CLEAR - CLEAR_SLACK) LEVEL ROLL hunit hu hd hv h_clear h_tilt h_roll
  have hm := check_margin
  linarith

/-! ### Corollaries with measured numbers (2026-12-12)

The numbers below come from one measurement campaign: 312 carries on Linux x86, 308 of
them delivered, on the carry as it is since the pickup-rack, standing-square and set-down
fixes. (The first campaign, 2026-12-06, 237 delivered of 264 on the carry before those
fixes, gave tilt 3.9 and roll 3.7 degrees, 5.452 m/s² and 61.7 mm.) They reach this file through `Constants.lean`, generated from
`sim/carry.py`. There are two kinds, and the difference matters.

* ENFORCED. `ENV_TILT_CARRY` and `ENV_ROLL_CARRY` are limits of the runtime monitor
  (`sim/monitor.py` measures, `carry/steps.bend` compares, the `mon_` laws in `LAWS.bend`
  say what follows): a carry whose bar tilts or rolls further than this while the grips
  hold it in the carry step is called off. A corollary with them says what staying inside
  the monitor's envelope implies in the model.
* MEASURED, NOT ENFORCED. `MEASURED_ACC_WALK` and `MEASURED_MID_CARRY` are the largest
  values seen in those 308 runs. Nothing checks them while a carry runs. A corollary with
  them is a statement about the envelope of those runs, not about the next one.

The monitor's other limits have no theorem here. Lean of a robot, its pitch rate and the
slip of its standing foot are not in the model at all. "A hand off the bar's centre line"
is the hand's distance from the bar ACROSS it (fore-aft and vertical); the model has each
hand push straight up at a point ALONG the bar, so that distance does not enter it. The
distance the model does use, how far a robot's hand midpoint is along the bar from where
it should be, was measured and is not monitored: `split_carry_measured`.
-/

/-- MEASURED, NOT ENFORCED. In the 308 delivered carries the bar's vertical acceleration
while the robots walked was at most 6.071 m/s² in size (typically 1.58). With that bound the
four hand forces sum to within 36.426 N of the bar's weight, 58.86 N. That is more than
half the weight: tick by tick, "the hands carry the weight" is false while walking. It
holds for the mean over a run (0.02 N off on the median run), which no theorem here is
about. The monitor does not watch the acceleration or the force sum: the campaign found no
limit that delivered runs stay inside and failed runs cross. -/
theorem force_sum_walk_measured (acc F : ℝ)
    (newton : BEAM_MASS * acc = F - BEAM_MASS * GRAVITY)
    (h_acc : |acc| ≤ MEASURED_ACC_WALK / 1000) :
    |F - 58.86| ≤ 36.426 := by
  have h := force_sum_guarantee BEAM_MASS GRAVITY (MEASURED_ACC_WALK / 1000) acc F
    (by norm_num [BEAM_MASS]) newton h_acc
  have e1 : BEAM_MASS * GRAVITY = 58.86 := by norm_num [BEAM_MASS, GRAVITY]
  have e2 : BEAM_MASS * (MEASURED_ACC_WALK / 1000) = 36.426 := by
    norm_num [BEAM_MASS, MEASURED_ACC_WALK]
  rw [e1, e2] at h
  exact h

/-- ENFORCED by the monitor in the carry step: tilt at most 3.3 degrees, roll at most 3.2
degrees. With the bar's centre `c` above where it rested, every point of the bar is then
at least `c - 76.6 mm` above the rack top: the tilt limit takes up to 74.9 mm off at the
end of the 1.30 m half-length and the roll limit up to 1.68 mm at the edge of the 30 mm
half-section. The monitor does not watch the height `c`, so this bounds what tilt and roll
can cost and promises no clearance by itself (see the next theorem). -/
theorem clearance_carry_envelope (z a s b u d v c : ℝ)
    (hunit : a ^ 2 + s ^ 2 + b ^ 2 = 1)
    (hu : |u| ≤ BEAM_HX) (hd : |d| ≤ BEAM_HY) (hv : |v| ≤ BEAM_HZ)
    (h_clear : c ≤ z - REST_Z)
    (h_tilt : |Real.arcsin s| ≤ ENV_TILT_CARRY / 1000 * (Real.pi / 180))
    (h_roll : |atan2 a b| ≤ ENV_ROLL_CARRY / 1000 * (Real.pi / 180)) :
    RACK_TOP + (c - 0.0766) ≤ z + u * a + d * s + v * b := by
  have h := clearance_guarantee_angles z a s b u d v RACK_TOP BEAM_HX BEAM_HY BEAM_HZ c
    (ENV_TILT_CARRY / 1000 * (Real.pi / 180)) (ENV_ROLL_CARRY / 1000 * (Real.pi / 180))
    hunit hu hd hv h_clear h_tilt h_roll
  have hpi : Real.pi < 314159265358979323847 / 100000000000000000000 :=
    lt_of_lt_of_eq Real.pi_lt_d20 (by norm_num)
  have key : BEAM_HY * (ENV_TILT_CARRY / 1000 * (Real.pi / 180))
      + BEAM_HX * (ENV_ROLL_CARRY / 1000 * (Real.pi / 180)) ≤ 0.0766 := by
    unfold BEAM_HY ENV_TILT_CARRY BEAM_HX ENV_ROLL_CARRY
    linarith
  linarith

/-- What the monitor's envelope does not give. A tilt at the carry's limit lowers the end
of the bar by more than 74 mm, and the bar is asked to ride 50 mm above where it rested
(`LIFT_CLEAR`). So a carry can stay inside the monitored tilt with an end of the bar below
the rack top; the monitor's tilt limit catches a carry going wrong, it does not keep the
bar clear of the pickup posts. (In the 312 measured carries the bar stayed clear of them
after the lift check; that is a measurement, checked per run by tests/test_carry.py. The
monitor records how close the bar came and does not act on it.) -/
theorem carry_envelope_tilt_exceeds_lift_clear :
    LIFT_CLEAR + 0.024 < BEAM_HY * (ENV_TILT_CARRY / 1000 * (Real.pi / 180)) := by
  have hpi : (314159265358979323846 : ℝ) / 100000000000000000000 < Real.pi :=
    lt_of_eq_of_lt (by norm_num) Real.pi_gt_d20
  unfold LIFT_CLEAR BEAM_HY ENV_TILT_CARRY
  linarith

/-- MEASURED, NOT ENFORCED. In the carry step of the 308 delivered carries each robot's
hand midpoint was within 44.1 mm, along the bar, of the planned 0.5 m from its centre
(`ea`, `eb` are the two offsets). With that bound, each robot's own two hands differing by
at most `Δ` newtons, and no net moment about the bar's centre, robot A's load is within
`(F * 0.0441 + (hA + hB) Δ) / 0.9118` of half the total hand force `F`. For `F` the bar's
weight and `Δ = 0` that is 2.85 N, 5 % of the weight; the measured `Δ` is up to 41 N, so
the own-hands term dominates. -/
theorem split_carry_measured (F Δ ea eb hA hB fAo fAi fBi fBo : ℝ)
    (hF : 0 ≤ F) (hhA : 0 ≤ hA) (hhB : 0 ≤ hB)
    (h_offA : |ea| ≤ MEASURED_MID_CARRY / 10000) (h_offB : |eb| ≤ MEASURED_MID_CARRY / 10000)
    (h_ownA : |fAi - fAo| ≤ Δ) (h_ownB : |fBo - fBi| ≤ Δ)
    (force : fAo + fAi + fBi + fBo = F)
    (moment : fAo * (-(SPACING + ea) - hA) + fAi * (-(SPACING + ea) + hA)
            + fBi * ((SPACING + eb) - hB) + fBo * ((SPACING + eb) + hB) = 0) :
    |fAo + fAi - F / 2| ≤ (F * 0.0441 + (hA + hB) * Δ) / 0.9118 := by
  have h := split_guarantee_static F SPACING (MEASURED_MID_CARRY / 10000) Δ ea eb hA hB
    fAo fAi fBi fBo hF (by norm_num [SPACING, MEASURED_MID_CARRY]) hhA hhB
    h_offA h_offB h_ownA h_ownB force moment
  have e1 : 2 * (SPACING - MEASURED_MID_CARRY / 10000) = 0.9118 := by
    norm_num [SPACING, MEASURED_MID_CARRY]
  have e2 : MEASURED_MID_CARRY / 10000 = 0.0441 := by norm_num [MEASURED_MID_CARRY]
  rw [e1, e2] at h
  exact h

end Carry

-- What the four corollaries above rest on (printed by the build).
#print axioms Carry.force_sum_walk_measured
#print axioms Carry.clearance_carry_envelope
#print axioms Carry.carry_envelope_tilt_exceeds_lift_clear
#print axioms Carry.split_carry_measured
