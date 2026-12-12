# Carry proofs (Lean 4)

Machine-checked arithmetic behind the two-robot carry in `sim/carry.py`.

The command gate and the carry's step table are proven in Bend (`LAWS.bend`, `PROOF.bend`).
Those laws are about yes-or-no facts: for instance, the robots move off with the bar only
on a tick where it is clear, level, evenly loaded and has been for the hold time. Bend
treats number arithmetic as opaque, so what such a fact means in numbers ("level means
every point of the bar is above the rack", "the integral never leaves its limit") cannot
be stated there. Those statements are made and proven here, over the real numbers, with
Lean 4 and Mathlib.

Every statement below is about a **mathematical model** of the code. Three things tie
the model to the Python that runs (see "How the model is tied to the code"); none of them
makes a theorem a fact about floats or about the simulated physics. Read "What this does
not show" before relying on any of it.

## What is proven

Names are Lean theorems in namespace `Carry` (the last table: `CarryExec`). Each has a
plain-words comment above it in the source. `CarryProofs/Axioms.lean` lists the 85 the
check prints the foundations of.

### 1. Load sharing: `CarryProofs/LoadSharing.lean`

| In plain words | Theorem |
|---|---|
| A bar that is not accelerating: the four hand forces sum to its weight, 58.86 N. (This is the force balance restated, not a deduction.) If it accelerates by at most `a`, the sum is within `m a` of the weight. | `hands_sum_to_weight`, `hands_sum_to_58_86_N`, `hands_sum_near_weight` |
| The lever rule for four hands: a robot's load is fixed by where the hand midpoints are and how unevenly each robot loads its own two hands. | `lever_rule` |
| Hand midpoints the same distance either side of the bar's centre, each robot's own hands pushing equally: each robot carries exactly half, 29.43 N. | `equal_split`, `equal_split_29_43_N` |
| Hand midpoints off by at most `δ`: each load is within `W δ / (2 (s - δ))` of half. Off by 12 mm (`SEAT_SIDE`): within 0.73 N (1.2 %). Off by 50 mm (`OFF_LINE`): within 3.27 N (5.6 %). | `geometry_split_bound`, `geometry_split_12_mm`, `geometry_split_50_mm` |
| A robot's own two hands differing by at most `Δ` newtons: each load is within `h Δ / s` of half (`h` is half the distance between a robot's hands). | `own_hand_shift_bound` |
| A 15 mm height trim through the 2500 N/m grip spring changes one hand's force by at most 37.5 N (bar held still). | `hand_force_change_le`, `hand_force_change_37_5_N` |
| Four grip springs, solved exactly. With robot A's shift `uA` and robot B's `uB`: `(s² + h²) (F_A - W/2) = K s h (uB - uA)`. | `spring_share`, `trim_shift` |
| The balance controller pushes the right way: the robot with the larger shift carries less than half. | `trim_sign` |
| With both shifts inside the 15 mm clamp, each robot's load is within 37.5 N of half, whatever the hand spacing. | `trim_shift_bound`, `trim_shift_37_5_N` |
| The shift itself never leaves the clamp, for any sequence of share errors. | `shift_bounded` |

### 2. Integrator of the position hold: `CarryProofs/Integrator.lean`

| In plain words | Theorem |
|---|---|
| One tick of `integrate` keeps the integral inside its limit, for any error and band. | `integrate_bounded`, `codeIntegrate_bounded` |
| For all time, for any sequence of errors, bands, dead bands and resets: `abs(ix) <= 0.3`, `abs(iy) <= 0.08`, `abs(iw) <= 0.2`. Their terms in the commands are at most 0.36 m/s, 0.08 m/s and 0.6 rad/s. | `integral_bounded`, `codeIntegral_bounded`, `forward_integral_term`, `lateral_integral_term`, `yaw_integral_term` |
| While the error stays outside the band the integral drains by 0.97 a tick: after 1 s outside, the forward integral is at most 0.066. | `integral_leak`, `forward_integral_after_1_s_outside` |
| The commands are bounded whatever the errors: forward between -0.3 m/s and `vmax` (at most 0.45), sideways at most 0.2 m/s (whatever its feed-forward), turning at most 0.6 rad/s. | `cmdForward_bounds`, `cmdForward_abs_le`, `cmdLateral_abs_le`, `cmdYaw_abs_le` |

The code's update does guarantee the bound for arbitrary error sequences: each of its three
branches maps `[-limit, limit]` into itself.

Two things changed here on 2026-12-12, with the fix that made the robots stand square at
the rack. The heading integral's gain `KI_W` went from 1.5 to 3.0, so `yaw_integral_term`
now bounds its term by 0.6 rad/s (it was 0.3), which equals the turning command's clip.
And `cmdLateral`, the twin of `carry_math.lateral_cmd`, has a feed-forward term;
`cmdLateral_abs_le` holds whatever that term is, because the clip comes after it.

### 3. The lift check: `CarryProofs/LiftGate.lean`, `CarryProofs/Roll.lean`

The check has three tests: clear, level, even. Since 2026-12-06 "level" is two things:
the bar's long axis within `LEVEL` (1.5 degrees) of level, and its square section turned
less than `ROLL` (2 degrees) about that axis.

| In plain words | Theorem |
|---|---|
| **When the check's clearance and level tests pass, every point of the bar is more than 2.9 mm above the rack top**: all eight corners, so the whole box. | `lift_check_bar_clear`, `lift_check_lowest_corner`, `lift_check_corners_clear` |
| Where the 2.9 mm comes from: 38 mm of required clearance, minus what the tilt limit takes off at the end of a 1.30 m half-length (34.04 mm), minus what the roll limit takes off at the edge of a 30 mm half-section (1.05 mm). | `check_margin` |
| So no pose passes the check with a corner at or below 2.9 mm above the rack top; and the 37 degree pose that passed the old check fails this one. | `check_excludes_corner_below_rack`, `old_pose_fails_the_check` |
| The roll test bounds what matters: if `abs(atan2(a, b)) < R` for a unit vector `(a, s, b)`, then `abs(a) < R`. | `abs_le_abs_atan2`, `roll_term_lt` |
| All of it together, per tick, for the 30 ticks before the robots move off: the whole bar more than 2.9 mm above the rack top, each robot's load within 8 % of the measured total of half of it. | `lift_check_sound` |
| `LEVEL` and `ROLL` are the floats the code compares against; they are within 10⁻¹⁶ rad of 1.5 and 2 degrees. | `LEVEL_near_degrees`, `ROLL_near_degrees` |
| The tilt test `abs(asin(s)) < LEVEL` bounds the bar's slope: `abs(s) < LEVEL`. | `slope_lt_of_tilt` |
| Without the roll test (clearance and tilt only): both ends of the bar's centre line are above 0.8639 m, 33.9 mm above the rack top; every point of the bar is more than `3.9 mm - 30 mm * abs(a)` above it, where `a` is the roll term. | `gate_margin`, `lift_gate_ends_clear`, `lift_gate_ends_above_rack_top`, `lift_gate_bar_clear`, `lift_gate_bar_clear_no_roll`, `lift_gate_sound` |
| HISTORICAL. The check before the roll test let a pose pass with a corner more than 5 mm below the rack top. | `old_gate_passed_with_corner_below_rack` |
| Balance test passes: the hands carry more than 1 N and each robot's load is within 8 % of the measured total of half the total. If that total is the bar's weight: each robot carries 29.43 N, give or take 4.7088 N (24.72 N to 34.14 N). | `gate_share`, `lift_gate_loads` |
| The `good` counter reaching 0.6 s means the test passed on each of the last 30 ticks or more. | `goodTime_run`, `gate_held`, `gate_held_30_ticks` |

### 4. Assume-guarantee form: `CarryProofs/Envelope.lean`

The headline results restated as: IF the carry stays inside an envelope of named bounds,
THEN a guarantee holds. The bounds are symbols; nothing here says a run stays inside them.

| Envelope (assumed) | Guarantee | Theorem |
|---|---|---|
| Bar's vertical acceleration at most `a` | The hand forces sum to within `m a` of the weight | `force_sum_guarantee` |
| Hand midpoints within `δ` of their slots; a robot's own hands differ by at most `Δ` newtons; net moment about the bar's centre at most `μ` | Robot A's load is within `(F δ + (hA + hB) Δ + μ) / (2 (s - δ))` of half the total hand force `F` | `split_guarantee`, `split_guarantee_static` (`μ = 0`) |
| The same, and acceleration at most `a` | ... and within that plus `m a / 2` of half the weight | `split_guarantee_weight` |
| Own-hand shifts within the clamp `T`, through springs of stiffness `K`; no net moment; acceleration at most `a` | Robot A's load is within `K T + m a / 2` of half the weight | `trim_split_guarantee` |
| Centre at least `c` above rest; slope at most `lam` (or tilt at most `L`); roll at most `ρ` | Every point of the bar is at least `c - ey lam - ex ρ` above the rack top | `clearance_guarantee`, `clearance_guarantee_angles` |

The end of that file is marked **PLACE FOR MEASURED NUMBERS**. Two corollaries there use
only the project's own constants, no measurement: `trim_split_guarantee_project` (within
`37.5 + 3 a` N of 29.43 N) and `clearance_guarantee_project` (2.9 mm).

#### Measured numbers, and the runtime monitor (2026-12-12)

A campaign of 312 carries (308 delivered, Linux x86, 2026-12-12) measured the envelope on
the carry as it is since the pickup-rack, standing-square and set-down fixes. A runtime
monitor enforces part of it: `sim/monitor.py` measures six quantities every tick,
`guard_raw` in `carry/steps.bend` compares them with limits (the `mon_` laws in
`LAWS.bend`), and a carry that leaves them while the grips hold the bar in lift, carry or
lower is called off with the grips released. Four corollaries put those numbers into the
theorems above. Each is one of two kinds:

| Kind | In plain words | Theorem |
|---|---|---|
| ENFORCED by the monitor | In the carry the bar's tilt stays within 3.3 degrees and its roll within 3.2. Then every point of the bar is at least `c - 76.6 mm` above the rack top, where `c` is how far the bar's centre is above where it rested: tilt costs up to 74.9 mm at the end of the 1.30 m half-length, roll up to 1.68 mm at the bar's edge. | `clearance_carry_envelope` |
| what that does NOT give | A tilt at the limit lowers an end of the bar by more than 74 mm, and the bar is asked to ride 50 mm up. So the envelope alone does not keep the bar clear of the posts: it catches a carry going wrong, and the monitor does not watch the height `c`. | `carry_envelope_tilt_exceeds_lift_clear` |
| MEASURED, NOT ENFORCED | The bar's vertical acceleration while walking was at most 6.071 m/s² (typically 1.58) in the 308 delivered carries. With that bound the four hand forces sum to within 36.426 N of the 58.86 N weight. | `force_sum_walk_measured` |
| MEASURED, NOT ENFORCED | Each robot's hand midpoint was within 44.1 mm, along the bar, of the planned 0.5 m. With that bound robot A's load is within `(F * 0.0441 + (hA + hB) Δ) / 0.9118` of half the total hand force `F`. For the bar's weight and `Δ = 0` that is 2.85 N, 5 % of the weight; the measured difference between a robot's own two hands is up to 41 N, so that term dominates. | `split_carry_measured` |

The first campaign (2026-12-06, 237 delivered of 264, on the carry before those fixes) gave
other numbers, and these corollaries were restated when the constants changed: tilt 3.9 and
roll 3.7 degrees (`c - 90.5 mm`, a tilt at the limit worth more than 88 mm), 5.452 m/s²
(typically 1.67; within 32.712 N), and 61.7 mm (4.15 N, 7 % of the weight, with own-hand
differences up to 33 N).

Read this plainly:

- **"The hands carry the weight" is false tick by tick while walking.** The force-sum
  results (`hands_sum_to_weight`, `equal_split`, `lift_gate_loads`) assume a bar that is not
  accelerating. While the robots walk it accelerates by 1.58 m/s² on a typical tick and
  6.071 m/s² at worst: about 9.5 N of error on a typical tick and up to 36 N, on a 58.86 N
  bar. The assumption holds only for the mean over a run (0.02 N off on the median run).
  **No runtime check backs it**: the monitor does not
  watch the acceleration or the force sum, because the campaign found no limit that
  delivered runs stay inside and failed runs cross. `force_sum_walk_measured` states the
  consequence of the measured bound; nothing enforces that bound.
- **The monitor's lean, pitch-rate and foot-slip limits have no theorem.** The model has
  no robot in it. They are in the monitor because they separate the runs that tipped from
  the runs that delivered.
- **Neither has its hand limit.** The monitor watches each hand's distance from the bar's
  centre line, across the bar. The model has each hand push straight up at a point along
  the bar, so that distance does not enter it. The distance the model does use (`δ`, along
  the bar) was measured and is not monitored: `split_carry_measured`.
- The four numbers are in `Constants.lean` as `ENV_TILT_CARRY`, `ENV_ROLL_CARRY`
  (millidegrees), `MEASURED_ACC_WALK` (mm/s²) and `MEASURED_MID_CARRY` (tenths of a mm),
  generated from `sim/carry.py` like the rest. `tools/check_thresholds.py`, run by
  `cloud/bend_check.sh`, fails if the two enforced ones, or the lift check's thresholds,
  `SEAT_SIDE`, `OFF_LINE` or the set-down's `LOWER_BAR` and `LOWER_ROLL_DEG`, are not the
  numbers `carry/steps.bend` compares with: 11 thresholds in all (9 before the set-down's
  two), of the 59 it checks between Bend and the Python.
- These four are not in `CarryProofs/Axioms.lean`; `Envelope.lean` prints their
  foundations itself at its end, and the build log shows them.

### 5. The runnable twins are the model: `CarryProofs/ExecCorrect.lean`

| In plain words | Theorem |
|---|---|
| Each twin over the rationals equals the real-number definition on every rational input (numbers), or answers yes exactly when it holds (tests). | `clip_cast`, `integrate_cast`, `integrateForward_cast`, `integrateLateral_cast`, `integrateYaw_cast`, `cmdForward_cast`, `cmdLateral_cast`, `cmdYaw_cast`, `share_cast`, `shiftStep_cast`, `goodStep_cast`, `clearOk_iff`, `levelOk_iff`, `shareOk_iff`, `evenOk_iff`, `steadyOk_iff` |

## How the model is tied to the code

Before 2026-12-06 the Lean definitions were a hand copy of formulas written inline in
`sim/carry.py`, and nothing checked the copy. Now:

**1. The arithmetic is in one place.** `sim/carry_math.py` holds the proven arithmetic as
pure functions (plain numbers in, numbers or yes/no out, no simulator import), and
`sim/carry.py` calls them. Moving the code there changed no number: on ten runs the carry's
traces were identical before and after.

| `sim/carry_math.py` | Real-number definition (`Carry.`) | Runnable twin (`CarryExec.`) |
|---|---|---|
| `clip` | `clip` | `clip` |
| `integrate` | `codeIntegrate` (`integrate` with the code's 0.97, 0.995, 0.02) | `integrate` |
| `integrate_forward`, `integrate_lateral`, `integrate_yaw` | `codeIntegrate` with each axis' band, dead band and limit | `integrateForward`, `integrateLateral`, `integrateYaw` |
| `forward_cmd`, `lateral_cmd` (with its feed-forward), `yaw_cmd` | `cmdForward`, `cmdLateral`, `cmdYaw` | the same names |
| `share` | `share` | `share` |
| `shift_step` | `codeShiftStep` (`shiftStep` with the code's gain and clamp) | `shiftStep` |
| `is_clear` | `clearOk` | `clearOk` |
| `is_level` (tilt and roll) | `levelOk` | `levelOk` |
| `share_ok`, `is_even` | `shareOk`, `evenOk` | the same names |
| `good_step`, `is_steady` | `goodStep`, `steadyOk` (`goodTime` is `goodStep` tick after tick: `goodTime_succ`) | the same names |

**2. One source for the numbers.** No number is typed into Lean by hand.
`tools/gen_lean_constants.py` reads the 52 constants from the Python (`sim/carry_math.py` by
importing it; `sim/carry.py`, `sim/g1sim.py` and `sim/world.py` as text) and writes
`CarryProofs/Constants.lean`. Both cloud checks rerun it and fail if the Lean file differs
by a character. Every other number in a theorem (58.86 N, 0.36 m/s, 2.9 mm, 30 ticks) is
proven from those. A float written as a short decimal in the Python (0.05) is that decimal
in Lean, exactly (1/20). `LEVEL` and `ROLL` are `math.radians` of a number and have no
short decimal: in Lean they are the exact value of the float the code compares against,
with the degrees kept beside them (`LEVEL_DEG`, `ROLL_DEG`).

**3. A differential test.** A real number cannot be run, so each definition has a twin
over the rationals (`CarryProofs/Exec.lean`), proven equal to it (table 5 above).
`ModelMatch.lean` evaluates the twins exactly on 4187 generated inputs (3992 before 2026-12-12) and
`tests/test_model_match.py` runs the same inputs through `sim/carry_math.py`:

- An input is a rational number. Lean computes with it exactly; Python with the nearest
  64-bit float.
- 3592 numbers out: the float must be within 10⁻¹³ of Lean's exact value (relative to 1, or
  to the value if larger). On the 3992 inputs of 2026-12-06 the largest difference seen was
  2.8 × 10⁻¹⁵.
- 579 yes/no answers: must be identical. The inputs include each threshold exactly
  wherever the code compares a value straight against a constant or a parameter (the band
  and dead band of each integral, the 1 % dead band of the load shift, the 1 N floor of
  `share`, `LEVEL`, `ROLL`, the 0.6 s hold), the floats next to it on either side,
  10⁻⁹ either side, zeros, sign changes and the clip limits.
- 16 more: `is_clear` and `share_ok` do arithmetic before they compare
  (`LIFT_CLEAR - CLEAR_SLACK`, `s - 0.5`), so no float input sits exactly on 38 mm, 42 % or
  58 %. On the floats right at those thresholds the test demands the safe direction only:
  where the code says yes, the model says yes. One of the 16 differs: at
  0.038000000000000006 m the code says "not clear" and the model says "clear", because the
  float `0.05 - 0.012` is 6 × 10⁻¹⁸ m above 0.038.
- It also measures the lift check's clock in floats: thirty additions of the float 1/50
  give 0.6000000000000002, so the check holds for 30 ticks, as in exact arithmetic.

A test that cannot fail shows nothing, so `cloud/model_match.sh` can be handed deliberately
wrong copies of `carry_math.py` (`EXPECT_FAIL`), and fails unless each one fails. Tried on
2026-12-06: leak 0.96 for 0.97 (703 cases differ), `<=` for `<` in the tilt test (14),
`>=` for `>` at the band (143), the sideways gain in the forward command (112). The first
is also caught by the constants check.

The Lean runner is run by Lean's interpreter (`lean --run`), not built into a binary: a
binary would have to compile Mathlib's C sources, which the prebuilt cache leaves out.

## Findings

Things the proofs turned up. Each is a theorem too.

1. **The lift check did not bound roll. It does now.** `old_gate_passed_with_corner_below_rack`
   exhibits a pose that passed the old clearance and level tests (centre 38.5 mm up, tilt
   1.41 degrees) with a corner of the bar more than 5 mm below the rack top, because the
   bar was rolled 37 degrees about its long axis. The check never measured roll. On
   2026-12-06 `sim.beam_roll()` and the limit `ROLL` were added, and `lift_check_bar_clear`
   proves the whole bar clear by 2.9 mm when the check passes.

   `ROLL` is 2 degrees, chosen from measurement on the code as it was before the limit
   (ten runs on Linux x86: carry seeds 301 to 308, scenario seeds 311 and 312). During the
   lift the roll never exceeded 0.72 degrees; during the 0.6 s hold before moving off, 0.67;
   at the moment of moving off it was between 0.02 and 0.54. So the runs pass the limit
   with a factor of about three, and they took the same decisions on the same ticks with
   the limit as without. The clearance margin stays positive up to about 7.5 degrees; 2
   degrees leaves 2.9 of the 3.9 mm. While walking the roll is larger (up to 2.1 degrees
   for a moment in the first two seconds, about 0.8 or less after that); the lift check
   says nothing about the bar once the robots have moved off (finding 5).
2. **The trim clamp is not what keeps the load even.** `TRIM_MAX` allows a shift of up to
   37.5 N per robot, more than a robot's whole half-share of 29.43 N
   (`trim_bound_exceeds_half_weight`). With the two shifts at opposite ends of the clamp
   and hands at least 8 cm apart, one robot carries more than 58 %
   (`opposite_trims_exceed_gate_band`). It is the check's measurement that enforces the 8 %
   band. For scale: a 12 mm placement error needs 0.73 N of correction.
3. **Height matters a little.** The comment in `_balance` says the split is set by where
   the bar is held, not how high. That is exact for one support point per robot. With two
   hands per robot on springs, a robot holding both hands `c` higher gains
   `K c h² / (s² + h²)` (`lifting_both_hands_shifts_load`).
4. **The forward integral can pin the command.** Its term reaches 0.36 m/s, above the
   0.3 m/s clip. With the integral at its limit the forward command stays at +0.3 m/s
   until the robot is more than 4 cm past its target (`forward_integral_alone_saturates`).
   The sideways term (0.08 of 0.2) cannot do this. The heading term could not either while
   it was 0.3 of 0.6; since 2026-12-12 it is 0.6 of 0.6, so it reaches its clip but cannot
   pass it: any error of the other sign takes the command off the clip at once. Whether the
   forward integral ever gets that large in a run is a question for the simulator. For the
   heading one the simulator has answered: it is on its limit at the grips in about 40 % of
   runs.
5. **The clearance is promised at the lift, not on the way out.** This one is a measurement,
   not a theorem (the same ten runs, read-only, on the carry as it was then). When the check
   passed, the bar's underside was 34 to 90 mm above the pickup posts. In the 1.4 to 1.8 s
   that the bar was still over those posts after the robots moved off, that gap fell below
   5 mm on nine runs, below 1 mm on six, and to zero or less on three (seeds 301, 307, 308:
   the underside met a post's top, by up to 0.8 mm). The bar tilted as the robots started to
   walk (up to 1.8 degrees, 3.5 on one seed) and its low end came back down. Nothing in
   `lean/` covers this: the theorems hold on the ticks on which the check passed.

   The carry was fixed for it on 2026-12-12, in `sim/carry.py` and not in any proof: the
   trunk's turn is undone at the wrists and the asked height rides at 80 mm over the rack
   before easing to 50 mm. In the 384 carries measured since, the bar did not touch the
   pickup rack after the lift, and `tests/test_carry.py` checks that its underside stays at
   least 10 mm above the pickup posts. The theorems still say nothing about those ticks. One
   thing near them is open: the lift check itself can pass with little clearance over a
   post, because its 1.5 degree tilt allowance is 31 mm at a post (underside down to 9.4 mm
   during the hold in one run; 7 of 152 lifts had under 20 mm). `lift_check_bar_clear`
   promises 2.9 mm, and that is all it promises.

## The model and its assumptions

- **Bar.** Rigid, uniform, so its weight acts at its centre. A box with half-extents
  0.03, 1.30, 0.03 m. `a`, `s`, `b` are the vertical components of its three axes
  (fore-aft, long, up), a unit vector, and a point `(u, d, v)` of the bar is at height
  `z + u a + d s + v b`. `sim.beam_tilt()` is `asin(s)`; `sim.beam_roll()` is `atan2(a, b)`.
  In Lean `atan2 y x` is the argument of the complex number `x + y i`.
- **Quasi-static.** The bar is not accelerating: forces balance and so do moments about
  its centre. Used by every load-sharing statement in `LoadSharing.lean`; `Envelope.lean`
  replaces it by bounds `a` and `μ`.
- **Vertical forces only.** Each hand pushes straight up at one point along the bar. The
  grips' fore-aft and along-the-bar springs, their dampers and the torsional term are left
  out.
- **Which stiffness.** `GRIP_K[2]` = 2500 N/m, per hand, vertical. A hand at height `e`
  holding a bar point at height `p` pushes up with `K (e - p)`. The hands are treated as
  points at given heights (the arm servo is assumed to have reached its targets).
- **Symmetric placement** where stated: robot hand midpoints at `-s` and `+s`
  (`SPACING` = 0.5 m), a robot's own hands `h` either side of its midpoint. `h` is not a
  constant in the code (it comes from the robot model), so it stays a symbol.
- **Integrator.** A sequence of real numbers updated by the code's rule, starting at 0.
  Errors, bands, dead bands and resets are arbitrary. One step of the sequence is one call
  of `_drive`.
- **Lift check.** The three tests exactly as `sim/carry_math.py` writes them, on real
  numbers; the hold counter as coded, with a 0.02 s tick.

## Rerun the checks

```bash
# every proof, and that the Lean constants are the Python's (about 3 minutes)
FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/lean_check.sh lean tools sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py

# the differential test (about 2 minutes)
FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/model_match.sh lean tools tests/test_model_match.py sim/carry_math.py sim/carry.py sim/g1sim.py sim/world.py
```

Both run on a Hugging Face CPU job, well under a cent. Do not build this on the 8 GB Mac:
Mathlib's prebuilt cache is several gigabytes.

`lean_check.sh` checks the constants, installs Lean, downloads the cache (it refuses to
compile Mathlib from source), builds, and prints the axioms behind each theorem listed in
`CarryProofs/Axioms.lean`. It fails if `Constants.lean` is not what the Python gives, if a
proof does not check, if the sources contain `sorry`, `admit`, `native_decide` or declare
an axiom, or if a theorem rests on anything but Lean's three standard axioms. A passing run
ends with `--- PASS`. It now needs the four Python files and `tools`: sent `lean` alone, it
stops and says so.

Lake warns that the files could use the module system. It does not affect the proofs.

After changing a constant in the Python: run the first command with
`JOB_ENV="REGEN_CONSTANTS=1"`, copy the `Constants.lean` it prints between the BEGIN and
END lines into `CarryProofs/Constants.lean`, and run it again without. (`cloud/gen_constants.sh`
prints the same file from a cloud job without building the proofs; its header has the
command. Where Python may run, `python3 tools/gen_lean_constants.py` does the same.) Proofs that used the old number
then fail until they are fixed, which is the point. After changing a formula in
`sim/carry_math.py`: change its twin in `Exec.lean` and the real-number definition; the
differential test fails until the twin matches, and `ExecCorrect.lean` fails until the
real-number definition matches the twin. `JOB_ENV="KEEP_GOING=1"` lists the errors of
every file on a failed build, not only the first.

To see the differential test fail, send wrong copies from a scratch directory (never break
the repo's own file): a directory holding `lean`, `tools`, `tests`, `sim` and, say,
`wrong/sim/carry_math.py`, with `SRC=<that directory>`, `wrong` added to the paths and
`JOB_ENV="EXPECT_FAIL=wrong"`.

To move to a newer Mathlib: set the tag in `lakefile.toml` and the matching Lean version in
`lean-toolchain`, delete `lake-manifest.json`, run once with `JOB_ENV="PRINT_MANIFEST=1"`
and save the manifest it prints.

## What this does not show

The proofs are about the model. The three ties above narrow where model and code can
differ; they do not close it.

- **Real numbers, not floats.** Python computes in 64-bit floats. The differential test
  shows the two agree to 10⁻¹³ and answer yes/no alike on its 4187 inputs. It is a test,
  not a proof: it says nothing about inputs it did not try, and a comparison within one
  rounding of a threshold that the code reaches by arithmetic can go the other way (one
  such case is known and printed; it is on the safe side). A theorem with a margin of
  millimetres survives errors of 10⁻¹³; `forward_integral_alone_saturates`, an equality at
  exactly -0.04 m, need not hold to the last bit in floats.
- **The twins equal the model only on rational inputs.** That is all a program can be run
  on, and every float is rational. It is a statement about `Exec.lean`, not about Python.
- **Only `sim/carry_math.py` is tied.** What `sim/carry.py` feeds those functions is
  measured in the simulator and not modelled: `sim.beam_tilt()` and `sim.beam_roll()` (a
  quaternion from the physics engine, rotated in numpy, then `asin` and `atan2`),
  `sim.loads()`, the poses, the body-frame errors. The theorems take `(a, s, b)` to be a
  unit vector; a 32-bit quaternion is one to about 10⁻⁷.
- **Sequences.** The differential test compares one call at a time. The theorems about
  sequences (`integral_bounded`, `shift_bounded`, `goodTime_run`) are about exact
  arithmetic repeated; floats repeated accumulate rounding. One such case is measured (the
  hold clock: 30 ticks either way), none is proven.
- **The join with Bend.** The step table (`carry/steps.bend`) decides when the robots move
  off, from four facts. Bend proves what follows from the facts; Lean proves what the
  facts mean as numbers. `lift_check_sound` takes "the test at tick `i` is true only if the
  three conditions hold" as a hypothesis. Since 2026-12-06 the facts are no longer computed
  by `sim/carry.py`: it passes whole-number readings and the comparisons are made in
  `carry/steps.bend` (`facts_of`, laws `raw_lift_...`), with the same thresholds
  (`tools/check_thresholds.py`). Bend's test is on a rounded reading and Lean's on a real
  number; `tests/test_raw.py` checks that the rounding never passes a measurement the
  exact comparison would not.
- **Quasi-static.** While walking, the bar accelerates: the code's own comment says each
  footstep swings the split by 10 %. The load-sharing theorems describe a bar held still;
  `Envelope.lean` says what follows from bounds on the acceleration; since 2026-12-06 it
  has a measured one, which nothing enforces (`force_sum_walk_measured`: within 36.426 N on
  the 2026-12-12 campaign; within 32.712 N on the first).
- **The rack.** "The hands carry the whole weight" assumes the bar is off the rack. During
  the lift the rack still carries part of it, and the check's share is a fraction of what
  the hands carry, not of 58.86 N. `lift_gate_loads` needs the total to be the weight as a
  hypothesis; the check only tests that it is more than 1 N.
- **Measured loads.** `sim.loads()` is a low-passed spring force that includes the damper
  term. The model's forces are instantaneous and static.
- **Where the hands are.** The theorems take the hand midpoints' distance from the bar's
  centre as given. In the code the 12 mm tolerance of the `seat` step is skipped on its
  7 s timeout, the 50 mm check happens once at the end of `reach`, and the slots are set
  from the bar's position when the task starts. On the carry before 2026-12-12 seat went on
  by that timeout in essentially every run; since the standing-square fix it goes on by its
  own test in most (148 of 152 comparison carries) and still by the timeout in about 4 of
  152. In the carry step each hand midpoint was measured within 44.1 mm of plan
  (`split_carry_measured`); nothing enforces that.
- **Equal sharing between a robot's own hands** is an assumption of `equal_split` and
  `geometry_split_bound`. Nothing in the code enforces it; it is what the trim changes.
- **Spring model.** The arms are compliant and lag their targets, so real hand heights
  differ from the trimmed targets. The grip spring acts in the bar's own frame, not the
  world's, and has other components. The exact formula `trim_shift` holds for ideal
  vertical springs under hands at exactly the commanded heights.
- **Clear of the rack means height only, and only at the lift.** The theorems compare
  heights with `RACK_TOP`. They do not model contact, the posts' positions under the bar
  or the simulator's contact margins. They hold on the ticks the check passed; after the
  robots move off nothing is promised. On the carry before 2026-12-12 the bar did come back
  down to the posts; since the fix it has not, in 384 measured carries, which is a
  measurement and a test, not a theorem (finding 5).
- **How far `ROLL` was tested.** Ten runs never came within a factor of two of it, so no
  simulated run has shown the check refusing a rolled bar. `tests/test_carry.py` hands the
  measurement a bar turned by known angles, without physics: it reads the angle, 1.9
  degrees passes the level test, 2.1, 3 and 37 do not. A refused bar is called off as
  "it would not sit level".
- **Commands are not speeds.** The bounds are on what `_drive` asks of the walking policy.
  How fast the robot then moves is physics and a learned policy; nothing here covers it.
- **The policy, the arm servo, the state machine's other steps and the physics engine**
  are not modelled at all.

## Versions

Lean 4.36.0 and Mathlib v4.36.0 (commit `fc4f59e`), pinned in `lean-toolchain`,
`lakefile.toml` and `lake-manifest.json`.
