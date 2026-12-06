# Carry proofs (Lean 4)

Machine-checked arithmetic behind the two-robot carry in `sim/carry.py`.

The command gate and the carry's step table are proven in Bend (`LAWS.bend`, `PROOF.bend`).
Those laws are about yes-or-no facts: for instance, the robots move off with the bar only
on a tick where it is clear, level, evenly loaded and has been for the hold time. Bend
treats number arithmetic as opaque, so what such a fact means in numbers ("level to 1.5
degrees means the ends are clear", "the integral never leaves its limit") cannot be stated
there. Those statements are made and proven here, over the real numbers, with Lean 4 and
Mathlib.

Every statement below is about a **mathematical model** written by hand from the Python.
Read "What this does not show" before relying on any of it.

## What is proven

Names are Lean theorems in namespace `Carry`. Each has a plain-words comment above it in
the source. Symbols first, then the project's numbers.

### 1. Load sharing: `CarryProofs/LoadSharing.lean`

| In plain words | Theorem |
|---|---|
| A bar that is not accelerating: the four hand forces sum to its weight, 58.86 N. (This is the force balance restated, not a deduction.) If it accelerates by at most `a`, the sum is within `m a` of the weight. | `hands_sum_to_weight`, `hands_sum_to_58_86_N`, `hands_sum_near_weight` |
| The lever rule for four hands: a robot's load is fixed by where the hand midpoints are and how unevenly each robot loads its own two hands. | `lever_rule` |
| Hand midpoints the same distance either side of the bar's centre, each robot's own hands pushing equally: each robot carries exactly half, 29.43 N. | `equal_split`, `equal_split_29_43_N` |
| Hand midpoints off by at most `δ`: each load is within `W δ / (2 (s - δ))` of half. Off by 12 mm: within 0.73 N (1.2 %). Off by 50 mm: within 3.27 N (5.6 %). | `geometry_split_bound`, `geometry_split_12_mm`, `geometry_split_50_mm` |
| A robot's own two hands differing by at most `Δ` newtons: each load is within `h Δ / s` of half (`h` is half the distance between a robot's hands). | `own_hand_shift_bound` |
| A 15 mm height trim through the 2500 N/m grip spring changes one hand's force by at most 37.5 N (bar held still). | `hand_force_change_le`, `hand_force_change_37_5_N` |
| Four grip springs, solved exactly. With robot A's shift `uA` and robot B's `uB`: `(s² + h²) (F_A - W/2) = K s h (uB - uA)`. | `spring_share`, `trim_shift` |
| The balance controller pushes the right way: the robot with the larger shift carries less than half. | `trim_sign` |
| With both shifts inside the 15 mm clamp, each robot's load is within 37.5 N of half, whatever the hand spacing. | `trim_shift_bound`, `trim_shift_37_5_N` |
| The shift itself never leaves the clamp, for any sequence of share errors. | `shift_bounded` |

### 2. Integrator of the position hold: `CarryProofs/Integrator.lean`

| In plain words | Theorem |
|---|---|
| One tick of `integrate` keeps the integral inside its limit, for any error and band. | `integrate_bounded` |
| For all time, for any sequence of errors, bands, dead bands and resets: `abs(ix) <= 0.3`, `abs(iy) <= 0.08`, `abs(iw) <= 0.2`. Their terms in the commands are at most 0.36 m/s, 0.08 m/s and 0.3 rad/s. | `integral_bounded`, `codeIntegral_bounded`, `forward_integral_term`, `lateral_integral_term`, `yaw_integral_term` |
| While the error stays outside the band the integral drains by 0.97 a tick: after 1 s outside, the forward integral is at most 0.066. | `integral_leak`, `forward_integral_after_1_s_outside` |
| The commands are bounded whatever the errors: forward between -0.3 m/s and `vmax` (at most 0.45), sideways at most 0.2 m/s, turning at most 0.6 rad/s. | `cmdForward_bounds`, `cmdForward_abs_le`, `cmdLateral_abs_le`, `cmdYaw_abs_le` |

The code's update does guarantee the bound for arbitrary error sequences: each of its three
branches maps `[-limit, limit]` into itself.

### 3. Lift gate: `CarryProofs/LiftGate.lean`, `CarryProofs/Roll.lean`

| In plain words | Theorem |
|---|---|
| The tilt test `abs(asin(s)) < LEVEL` bounds the bar's slope: `abs(s) < LEVEL`. | `slope_lt_of_tilt` |
| 38 mm of required clearance, minus what 1.5 degrees takes off at the end of a 1.30 m half-length (34.04 mm), leaves more than 3.9 mm. | `gate_margin` |
| Gate passes: both ends of the bar's centre line are above 0.8639 m, which is 3.9 mm above where the centre line rested and 33.9 mm above the rack top. | `lift_gate_ends_clear`, `lift_gate_ends_above_rack_top` |
| Gate passes: every point of the bar is more than `3.9 mm - 30 mm * abs(a)` above the rack top, where `a` is the sine of the bar's roll about its long axis (times the cosine of its tilt). Not rolled: the whole underside is more than 3.9 mm above the rack top. | `lift_gate_bar_clear`, `lift_gate_bar_clear_no_roll` |
| Balance test passes: the hands carry more than 1 N and each robot's load is within 8 % of the measured total of half the total. If that total is the bar's weight: each robot carries 29.43 N, give or take 4.7088 N (24.72 N to 34.14 N). | `gate_share`, `lift_gate_loads` |
| The `good` counter reaching 0.6 s means the test passed on each of the last 30 ticks or more. | `goodTime_run`, `gate_held`, `gate_held_30_ticks` |
| All of it together, per tick, for the 30 ticks before the robots move off. | `lift_gate_sound` |

## Findings

Things the proofs turned up. Each is a theorem too.

1. **The lift gate does not bound roll.** `gate_passes_with_corner_below_rack` exhibits a
   pose that passes the clearance and level tests (centre 38.5 mm up, tilt 1.41 degrees)
   with a corner of the bar more than 5 mm below the rack top, because the bar is rolled
   37 degrees about its long axis. The gate never measures roll; clearance of the underside
   rests on the grips' torsional spring keeping the bar upright (`GRIP_TWIST_K`). Roll
   below about 7.5 degrees (`abs(a) < 0.13`) keeps the 3.9 mm margin positive.
2. **The trim clamp is not what keeps the load even.** `TRIM_MAX` allows a shift of up to
   37.5 N per robot, more than a robot's whole half-share of 29.43 N
   (`trim_bound_exceeds_half_weight`). With the two shifts at opposite ends of the clamp
   and hands at least 8 cm apart, one robot carries more than 58 %
   (`opposite_trims_exceed_gate_band`). It is the gate's measurement that enforces the 8 %
   band. For scale: a 12 mm placement error needs 0.73 N of correction.
3. **Height matters a little.** The comment in `_balance` says the split is set by where
   the bar is held, not how high. That is exact for one support point per robot. With two
   hands per robot on springs, a robot holding both hands `c` higher gains
   `K c h² / (s² + h²)` (`lifting_both_hands_shifts_load`).
4. **The forward integral can pin the command.** Its term reaches 0.36 m/s, above the
   0.3 m/s clip. With the integral at its limit the forward command stays at +0.3 m/s
   until the robot is more than 4 cm past its target (`forward_integral_alone_saturates`).
   The sideways and heading terms (0.08 of 0.2, 0.3 of 0.6) cannot do this. Whether the
   forward integral ever gets that large in a run is a question for the simulator.

## The model and its assumptions

- **Bar.** Rigid, uniform, so its weight acts at its centre. A box with half-extents
  0.03, 1.30, 0.03 m. In the gate file, `a`, `s`, `b` are the vertical components of its
  three axes and a point `(u, d, v)` of the bar is at height `z + u a + d s + v b`.
- **Quasi-static.** The bar is not accelerating: forces balance and so do moments about
  its centre. Used by every load-sharing statement.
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
- **Gate.** The three tests exactly as the code writes them, on real numbers; the hold
  counter as coded, with a 0.02 s tick.

## Rerun the check

```bash
FLAVOR=cpu-upgrade TIMEOUT=30m cloud/job.sh cloud/lean_check.sh lean
```

It runs on a Hugging Face CPU job: two to four minutes, well under a cent. Do not build this on
the 8 GB Mac: Mathlib's prebuilt cache is several gigabytes. The script installs Lean,
downloads the cache (it refuses to compile Mathlib from source), builds, and prints the
axioms behind each theorem listed in `CarryProofs/Axioms.lean`. It fails if a proof does
not check, if the sources contain `sorry`, `admit`, `native_decide` or declare an axiom, or
if a theorem rests on anything but Lean's three standard axioms. A passing run ends with
`--- PASS`.

Lake warns that `Constants.lean` and `Basic.lean` could use the module system. It does
not affect the proofs.

After changing a constant or a formula in `sim/carry.py` or `sim/g1sim.py`, change it in
`CarryProofs/Constants.lean` (or the model file) by hand and rerun. Nothing reads the
Python.

To move to a newer Mathlib: set the tag in `lakefile.toml` and the matching Lean version in
`lean-toolchain`, delete `lake-manifest.json`, run once with `JOB_ENV="PRINT_MANIFEST=1"`
and save the manifest it prints.

## What this does not show

The proofs are about the model. They say nothing about whether the Python code or the
simulated physics match it. Nothing here was run against the simulator. The places where
model and code could differ:

- **Constants.** Copied by hand into `Constants.lean` (and the literals 0.97, 0.995, 0.02,
  the gains and clip limits into `Integrator.lean`). Nothing checks they still match.
- **Real numbers, not floats.** Python computes in 64-bit floats. A comparison within
  rounding of its threshold can go the other way, and thirty additions of 0.02 need not
  equal 0.6 exactly (the gate may take 31 ticks).
- **Transcription.** `integrate`, the command formulas, `shares`, the gate's test and the
  `good` counter were retyped in Lean from the code as it stood on 2026-12-06. A later edit
  to the Python is not reflected.
- **The join with Bend.** The step table (`carry/steps.bend`) decides when the robots move
  off, from four facts that `sim/carry.py` computes with Python comparisons. Bend proves
  what follows from the facts; Lean proves what the facts mean as numbers; nothing proves
  that Python computes them as either side assumes. `lift_gate_sound` takes "the test at
  tick `i` is true only if the three conditions hold" as a hypothesis.
- **Quasi-static.** While walking, the bar accelerates: the code's own comment says each
  footstep swings the split by 10 %. The load-sharing theorems describe a bar held still.
- **The rack.** "The hands carry the whole weight" assumes the bar is off the rack. During
  the lift the rack still carries part of it, and the gate's share is a fraction of what
  the hands carry, not of 58.86 N. `lift_gate_loads` needs the total to be the weight as a
  hypothesis; the gate only checks that it is more than 1 N.
- **Measured loads.** `sim.loads()` is a low-passed spring force that includes the damper
  term. The model's forces are instantaneous and static.
- **Where the hands are.** The theorems take the hand midpoints' distance from the bar's
  centre as given. In the code the 12 mm tolerance of the `seat` phase is skipped on its
  7 s timeout, the 50 mm check happens once at the end of `reach`, and the slots are set
  from the bar's position when the task starts.
- **Equal sharing between a robot's own hands** is an assumption of `equal_split` and
  `geometry_split_bound`. Nothing in the code enforces it; it is what the trim changes.
- **Spring model.** The arms are compliant and lag their targets, so real hand heights
  differ from the trimmed targets. The grip spring acts in the bar's own frame, not the
  world's, and has other components. The exact formula `trim_shift` holds for ideal
  vertical springs under hands at exactly the commanded heights.
- **Roll.** The gate does not measure it (finding 1). `lift_gate_bar_clear_no_roll`
  assumes the bar's section is upright.
- **Clear of the rack means height only.** The theorems compare heights with `RACK_TOP`.
  They do not model contact, the posts' positions under the bar or the simulator's contact
  margins.
- **Tilt input.** `s` is assumed to lie between -1 and 1 (the long axis is a unit vector).
- **Commands are not speeds.** The bounds are on what `_drive` asks of the walking policy.
  How fast the robot then moves is physics and a learned policy; nothing here covers it.
- **The policy, the arm servo, the state machine's other phases and the physics engine**
  are not modelled at all.

## Versions

Lean 4.36.0 and Mathlib v4.36.0 (commit `fc4f59e`), pinned in `lean-toolchain`,
`lakefile.toml` and `lake-manifest.json`.
