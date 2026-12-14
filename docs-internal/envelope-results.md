# The carry's envelope: what the proofs assume and what the simulator does

## Update 2026-12-12: after the three carry fixes

Everything below this section is the report of the first campaign, 2026-12-06, on the carry as it then was (264 carries, 237 delivered). It is kept as written and is not corrected in place. Three of the things it found have since been fixed in `sim/carry.py`, and a second campaign was run on the fixed code on 2026-12-12. This section summarises the second campaign and says which sections below describe behaviour that has since been fixed. Like the first, it was measured on Linux x86 cloud jobs; nothing was run on macOS.

### The second campaign

- **Fit set: 312 carries on fresh seeds.** 240 from the fast start beside the pickup rack (seeds 2748-2795 and 3000-3191) and 72 from the normal start (seeds 2824-2847 and 3300-3347).
- **Delivered: 308 of 312 (98.7 %).** Before the fixes: 237 of 264 (90 %).
- **Then 72 more carries** (seeds 3600-3647 fast, 3700-3723 normal), run under the monitor limits refitted on the 308: 70 of 72 delivered, no false alarm.
- **All 6 carries that did not deliver (4 + 2) were called off by the monitor in the carry (walking) step:** 3 for lean, 2 for pitch rate, 1 for a hand off the bar.
- **Each of the 6 was rerun with the monitor muted** (a diagnostic, not the carry as shipped). Every one ended with a carrier leaning past 22 degrees, 16 to 259 ticks after the monitor's first alarm. So they were real failures caught early, not false alarms.
- **One failure mode is left:** a carrier tipping while walking with the bar, about 1.5 % of carries (6 of 384).
- **The bar touching the pickup rack after the lift: 0 of 384.** Before: in about 70 % of runs.
- **Set-down failures (bar released off the rack, or not set down): 0 of 384.** Before: 9 of 152 on the fix's comparison seeds.

### What was fixed, and which sections below it overtakes

Where a line gives "before → after", it is from that fix's own comparison seeds (152 carries).

- **The bar struck the pickup rack after lift-off. Section 7 and "In short" item 1 describe behaviour that is fixed.**
  - Cause: each robot stands leaning back against the load and leans forward as it walks off, so the hands (about 0.27 m in front) drop 41 to 80 mm in 0.4 to 0.7 s; the arm servo trails by about 50 mm; and the old code lowered the asked height from where the bar stood to 50 mm at that same moment.
  - Fix (`sim/carry.py`, carry step only; no threshold or decision changed): the trunk's turn is undone at each hand's wrist-yaw joint (`CarryTask._wrists`; offsets decay with a 1 s time constant, clamped at ±0.7 rad), and the asked height starts from where the bar is, rides at 80 mm over the rack and eases to 50 mm between 0.15 and 0.75 m past it.
  - A correction at the shoulder upset the gait. The walking policy does not observe its wrists.
  - Struck the rack: 113 → 1 of 152. Lowest underside over the posts, median 0.5 → 47.5 mm on the 120 fast-start runs.
  - `tests/test_carry.py` now checks that the underside stays at least 10 mm above the pickup posts after the lift check.
  - Not verified: the wrist joint's real angle and torque limits (largest offset asked 0.645 rad). Nobody has looked at it in the viewer.
- **The robots stood off square at the rack. Section 4 and "In short" item 5 describe behaviour that is fixed** (reach and seat advancing by timeout, about 6 degrees of heading error). The sideways drift of "In short" item 6 is smaller, not gone.
  - Cause (measured, not explained): with scripted arms the walking policy barely responds to small right-turn or right-step commands and drifts left while stepping. The heading integral was worth at most 0.3 rad/s against a bias of about 0.4, so both robots stopped about 6 degrees left.
  - Fix: heading integral gain `KI_W` 1.5 → 3.0; sideways dead band `Y_DEAD` 12 → 6 mm; a sideways feed-forward (−0.09 m/s at the rack from ready to grip, −0.08 m/s in the carry and the set-down); the hold point 16 mm short of the reach position; the seat step now asks with the worst hand error of the last 150 ticks (3 s).
  - Reach by its own test: 12 → 152 of 152. Seat by its own test: 0 → 148.
  - Heading at the grips, median: 5.9 → 1.5 degrees. Bar set down left of its lane, median: 143 → 50 mm.
  - Still: the heading integrator is on its limit at the grips in about 40 % of runs, and seat still times out in about 4 of 152. A variant that took the integrator off its limit delivered fewer carries (133 of 152) and was rejected.
  - The seating law now effectively reads "the hands within 12 mm for the last 3 s". It can only pass later than before, never sooner. For the person to confirm.
- **The set-down overshot the far rack and could release a rolled bar. Section 8 (the set-down part), section 10.3 and "In short" item 4 describe behaviour that is fixed.** Section 9's reading of the overshoot, marked there as not verified tick by tick, is in substance the cause the fix found.
  - Cause: the walk's end was planned once, from the bar's position on the tick the lift check passed, which depends on how long the lift took. When the bar came up short a trim moved the reference with the wrong hold point, and the set-down step drove the robots through it: the bar up to 153 mm past the rack, released 71 to 88 mm out and rolled 6.9 to 9.9 degrees in the runs that failed.
  - Fix: the end of the walk is planned from where the bar rides ahead of the pair (low-passed over 1 s, used from 4 s into the walk); in the set-down the hands aim at the rack itself.
  - Release guard, on the proven side (the second form of section 10.3, with other limits; it holds the bar, it does not release it): the set-down reading has two more fields, the bar's distance from the far rack fore-aft (`bar`) and its roll (`roll`). "The bar is down" now means down ON the rack: less than 30.0 mm from it (`LOWER_BAR`) and rolled less than 2 degrees (`LOWER_ROLL`). A bar that is down but not on the rack is held; if that lasts to the existing 12 s timeout the carry is called off as not set down.
  - Laws: seven existing set-down laws amended (each marked `# AMENDED 2026-12-06` in `LAWS.bend`), six new ones, two of them marked `ASSUMPTION TO CONFIRM` (`raw_lower_keeps_hold_of_a_bar_off_the_rack`, `raw_lower_off_the_rack_ends_as_not_set_down`).
  - Release point in delivered runs: −1.2 / 3.7 / 15.6 mm past the rack (min / median / max). Before: −5.3 / 18.0 / 54.0.
  - Roll at release: at most 0.10 degrees. Before: 4.16.
  - Limits of the guard: it looks 22 ticks before the grips open (the bar moved at most 0.1 mm in between: measured, not a law); the hold itself was exercised only in a scratch experiment with a deliberately wrong hold point; at the timeout a held bar is dropped where it is.
- **The envelope numbers in section 10.1 and in the appendix are superseded by the table below.** The rule that makes them is unchanged.
- Sections not named here were not gone through again for this update. Their numbers are the first campaign's, on the old carry.

### The monitor's envelope, refitted

Same rule as section 10.1: the largest value any delivered carry reached in that step, times 1.25, rounded up to two digits. Now from the 308 delivered carries of 2026-12-12. Old → new:

| quantity | lift | carry | set-down |
|---|---|---|---|
| lean of either robot (degrees) | 12 → 9.9 | 14 → 15 | 11 → 5.2 |
| worst hand off the bar's centre line (mm) | 75.0 → 42.0 | 74.0 → 86.0 | 96.0 → 34.0 |
| bar tilt (degrees) | 3.7 → 2.7 | 3.9 → 3.3 | 4.3 → 1.9 |
| pitch rate of either robot (degrees/s) | 34 → 31 | 41 → 41 | 47 → 18 |
| standing-foot slip (m/s) | 0.66 → 0.59 | 1.1 → 1.1 | 0.94 → 0.11 |
| bar roll, carry only (degrees) | | 3.7 → 3.2 | |

- In machine units, lift / carry / set-down (`ENV_*` in `sim/carry.py`, `MON_*` in `carry/steps.bend`): lean 9900 / 15000 / 5200 mdeg; hand 420 / 860 / 340 tenths of a mm; tilt 2700 / 3300 / 1900 mdeg; rate 31000 / 41000 / 18000 mdeg/s; slip 590 / 1100 / 110 mm/s; roll 3200 mdeg.
- The laws that pin these numbers (`mon_envelope_of_the_lift`, `mon_envelope_of_the_carry`, `mon_envelope_of_the_set_down` and three laws about the bar's roll) had their numbers changed and carry an `# AMENDED 2026-12-12` note with the old values. That is an edit to existing laws, made because the measured behaviour changed. The person accepted it on 2026-12-13, together with the seven amended set-down laws.
- Section 10.1 expected the set-down limits to tighten once the overshoot was fixed ("remeasure and tighten"). They did: lean 11 → 5.2 degrees, tilt 4.3 → 1.9, pitch rate 47 → 18, slip 0.94 → 0.11.

### The model's assumptions, with the new numbers

New values for numbers quoted in "In short" item 2 and in sections 5, 8 and 12. In section 12 the verdict on the quasi-static assumption stands, and the rows about the pickup rack ("The bar clears the rack", and the rack contact in "The hands carry the whole weight") describe the contact that is now fixed. The other rows were not gone through again.

- **"The bar is not accelerating" is still false tick by tick while walking.** Vertical acceleration while walking in the 308 delivered carries: at most 6.071 m/s² (typically 1.58). The four hand forces sum to within 36.426 N of the 58.86 N weight: about 9.5 N of error on a typical tick and up to 36 N. Before: 5.452 m/s², typically 1.67, 32.712 N.
- It holds only for the mean over a run: 0.02 N off on the median run.
- **Hand midpoints.** Each robot's hand midpoint was within 44.1 mm, along the bar, of the planned 0.5 m (before: 61.7). For the bar's weight and no difference between a robot's own hands that bounds a robot's load to within 2.85 N of half, 5 % of the weight (before: 4.15 N, 7 %).
- **A robot's own two hands** differ by up to 41 N (before: 33), so that term dominates.
- **The carry envelope still does not give clearance.** With tilt at most 3.3 degrees and roll at most 3.2, every point of the bar is at least `c − 76.6 mm` above the rack top (before: `c − 90.5 mm`, with 3.9 and 3.7). A tilt at the limit lowers an end of the bar by more than 74 mm (before: 88), and the bar is asked to ride 50 mm up.

### Still open

- A carrier tipping while walking with the bar: 6 of 384.
- **`tests/test_carry.py`'s "the bar stayed in the hands while walking" check** ("In short" item 9). Its limit is 30 mm, half the bar's 60 mm section: past it the grasp point is outside the bar. Over the 308 delivered carries the worst hand was 31.8 mm off on the median run and 68.8 mm at most. On seeds 3400-3407 every carry was delivered and 6 of 8 runs failed this check (worst hand 30 to 46 mm); one more failed "seated by the seat step's own test". The limit has sat at about the median since before the fixes. It is not to be loosened to make the test pass.
- The force-sum assumption, false tick by tick (above).
- **The lift check can pass with little clearance over a post.** Its 1.5 degree tilt allowance is 31 mm at a post: underside down to 9.4 mm during the hold in one run, and 7 of 152 lifts had under 20 mm. Closing it needs a new reading in the lift check, which is a new law: the person's decision.
- Heading integrator on its limit at the grips in about 40 % of runs; seat timing out in about 4 of 152.
- The wrist joint's limits, unverified.
- The two new `ASSUMPTION TO CONFIRM` laws and the seating law's 3 s wording.

### Rerunning it now

The command in section 14 sends all of `tests`, which is now refused as too large. Send the one file:

```bash
FLAVOR=cpu-upgrade TIMEOUT=40m JOB_ENV="SEEDS=fast:<a>-<b>" \
  cloud/job.sh cloud/measure.sh sim gate carry tests/__init__.py tests/measure_envelope.py

python3 tests/measure_envelope.py analyse <logs>
```

- Seeds this round used for carries, so that the next run picks fresh ones: 2000-2119, 2300-2347, 2400-2424, 2500-2523, 2700-2847, 3000-3191, 3300-3347, 3400-3407, 3600-3647, 3700-3723.
- New tracers: `cloud/rack.sh` with `tests/trace_rack.py` (rack clearance; `RACK_NOMON=1` mutes the monitor as a diagnostic), `cloud/square.sh` with `tests/square_probe.py` (standing square), `cloud/setdown.sh` with `tests/trace_setdown.py` (set-down).

---

The report of the first campaign follows, unchanged.

Internal results, for the engineers who will set the runtime monitor's thresholds. Measured on 2026-12-06 on cloud CPU jobs (Linux x86). Every number here was read from a job log or computed from the summaries in those logs by `tests/measure_envelope.py analyse`.

The Lean theorems (`lean/README.md`) are about a model. They hold if the bar is not accelerating much, the grasp points are near where they should be, the bar's roll and tilt are small, and each robot leans less than the 22 degree release limit. This is the first measurement of how true that is in the running simulation: 264 carries, every 50 Hz tick.

## In short

Outcomes: 237 of 264 carries delivered the bar. 9 ended with a robot tipping past 22 degrees while walking, 17 went wrong at the far rack (7 `off_rack`, 10 `no_set_down`), 1 robot fell before the grips engaged.

Surprises first.

1. **The bar hits the pickup rack again after the lift check has passed.** In 167 of the 237 delivered runs (70 %) something other than gravity and the grips pushes up on the bar during the first 1.7 s of the carry, with a peak of 6.7 to 92.2 N (median 19.7 N). On those ticks the bar's underside at the posts is between 24.0 mm below and 4.2 mm above the rack top, and the bar's centre is within 111 mm fore-aft of the rack. The check passes with the bar a median 82.7 mm up (it was asked to ride at 50 mm); as the robots set off it sinks to a median 8.6 mm above its rest height, tilted. "Clear of the rack" holds on the 30 ticks of the check and not on the ticks that follow. This looks like a bug in the hand-height control, not in the check. Section 7.
2. **"The bar is not accelerating" is false tick by tick, and true on average.** While walking, the bar's vertical acceleration is 1.67 m/s2 on a typical tick, 3.96 m/s2 on the worst 1 % of ticks of a typical run and 5.45 m/s2 at worst. Six kilograms times that is 10.0 N, 23.8 N and 32.7 N of error in "the hand forces sum to the weight" (58.86 N). Averaged over a run the sum is within 0.14 N of the weight. A monitor cannot use acceleration or the force sum: a threshold every delivered run stays inside is above 31 N, and no run that failed crossed it. Section 5.
3. **How long the lift took predicts the outcome before anybody takes a step.** All 224 runs whose lift took 139 to 235 ticks delivered. Of the 39 outside that band, 26 failed: every one of the 17 set-down failures had a lift of 134 to 138 ticks, every one of the 9 tipped runs a lift of 236 ticks or more. Section 9.
4. **The set-down check lets go of a bar that is half off the rack.** In the 7 `off_rack` runs the check passed (down, unloaded, settled) with the bar 72.0 to 80.1 mm past the far rack and rolled 6.5 to 8.7 degrees on the post's edge; it then fell. In all 17 set-down failures, and in 7 runs that delivered anyway, the carry handed over to `lower` with a robot 89 to 120 mm behind its hold point; the robots walked on at 0.21 to 0.36 m/s and carried the bar 137 to 228 mm past the rack. Section 8.
5. **The robots never stand square, which is why `seat` always times out.** Each robot stands turned 4.3 to 7.2 degrees to the left on the tick the grips engage (median 6.0; the test wants under 2.5). The heading integrator sits on its limit on the typical tick of reach, seat, grip and the walk, in every delivered run. `seat` advanced by its timeout in 263 of 263 runs; `reach` by its strict test in 25 of 263, and then only by catching the robots mid-arrival. Section 4.
6. **The pair drifts sideways by most of what the rack allows.** The bar is set down a median 143 mm to the left of the lane (maximum 158 mm); at 180 mm one end leaves its post. Robot 0's lateral command is on its 0.2 m/s clip at some tick of the walk in 232 of 237 delivered runs. Section 8.
7. **The scripted shoulder sits on its clamp during the lift.** In 212 of 237 runs a robot's shoulder-pitch offset is on its upper clamp for half the hold or more, the hands are a typical 49 mm from where the servo wants them, and the bar rides a typical 28 mm (up to 50.5 mm) above the asked height. The model's "the arm servo has reached its targets" is false in the lift and at the start of the carry. Section 7.
8. **What holds, with margin:** lean while the grips are engaged never passed 10.5 degrees in a delivered run (limit 22); roll at the lift never passed 1.22 degrees (the Lean roll theorem needs about 7.5); the lift check's three tests held on all 30 ticks of the hold in 263 of 263 lifts; grasp points were within 3.7 mm of the bar's centre line when the grips closed.
9. `tests/test_carry.py`'s 30 mm "bar stayed in the hands" limit sits at the median of what delivered runs do (median 29.9 mm, 118 of 237 at or over it). The known 5-of-8 result on this platform is what a limit at the median gives; whether macOS differs was not measured.
10. The normal start failed more often than the fast start (6 of 24 against 21 of 240). The per-step numbers of delivered runs agree; the failure rate may not. Section 11.

The proposed monitor is in section 10: a lean limit of 14 degrees in the carry would have released 16 to 161 ticks before the code's own 22 degree test in all 9 tipped runs, with no false alarm in 237 delivered runs.

## 1. What was measured, on which code, and how

**Code.** The working copy as it stood, unchanged. sha256, first 16 hex digits: `sim/carry.py` 0e8abd3a3d37c770, `sim/g1sim.py` 394db9f7098c692a, `sim/world.py` 5e770c620ef43f44, `sim/steps.py` 2ddd94dfdd985db0, `sim/gate.py` b00359c961aea634, `carry/steps.bend` a0414b945cc84787, `gate/gate.bend` 2ce1cebff27285f4. The lift check in this code has **no roll requirement**; another change is adding one, and section 6 has the roll numbers its limit will be judged against.

**Machine.** Hugging Face `cpu-upgrade` jobs, AMD EPYC 7R13, Linux x86_64, Python 3.12.16, newton 1.8.0, warp 1.19.0, mujoco 3.17.0, numpy 2.5.5 (the pins of `cloud/sim_test.sh`). Nothing was run on the Mac.

**Runs.** One process per seed, as `tests/test_carry.py` starts a carry: `World(seed)`, 50 ticks, `carry()`. Seeds 1000 to 1239 from the fast start (`VOICE_G1_STARTS="7.6,0,0;7.6,1,0"`), seeds 1300 to 1323 from the normal start. A seed only changes the robots' initial joint angles (plus or minus 0.03 rad). 264 runs, 717,701 ticks, 301,986 of them with the grips engaged.

**It only reads.** `tests/measure_envelope.py` wraps four methods (`CarryTask._drive`, `_hands`, `_ask`, `G1Sim._grip_wrench`), notes their arguments and results and passes both through. 28 times a run was repeated in the same job with nothing wrapped and nothing read but the step and the bar's position, among them tipped, `off_rack`, `no_set_down` and fell runs: all 28 gave identical step changes (tick and bar position to full precision). The whole sweep was run twice, in separate jobs: all 264 runs took the same decisions both times, so a seed can be rerun to look closer.

**When a row is taken.** Row n is read just before `World.tick()` number n: the state the carry decides on. Everything in it is known at that moment, so a monitor at the top of the tick could use it. Accelerations are backward differences over the tick just simulated; commands and integrators are the ones in force during it; the step label is the step the task was in during it.

**Acceleration and how it was filtered.** `az_raw` is the difference of the bar's vertical velocity (the bar body's `body_qd`, the array the grip force itself uses) over one tick, divided by 0.02 s. It is not filtered, because a simulator's velocity is state, not a noisy reading, and the one-tick difference is exactly the mean acceleration over the tick's four 5 ms substeps. That was checked: 6 kg times `az_raw` equals the mean of the four substeps' grip lift minus the weight to under 0.5 mN on every tick of `carry_walk` and of the lift hold in all 237 delivered runs (the `max abs rack force` column in section 5 is 0 there). `az_lp` is the same signal through the low-pass that `sim.loads()` applies to the hand forces (0.9 per substep, so 1 - 0.9^4 = 0.344 per tick). It is there so that low-passed acceleration is compared with low-passed force: in `carry_walk`, 6 kg times the largest `az_lp` is 19.686 N and the largest low-passed force-sum error is 19.607 N.

**Steps and sub-steps.** The ten steps of the carry, plus: `lift_on` / `lift_off` and `lower_on` / `lower_off` (the rack does or does not carry part of the bar, by `f_rack` at 0.5 N), `lift_hold` (the 30 ticks of the hold, ending on the tick the check passed), `carry_start` (first 125 ticks of carry, while the pace ramps up) and `carry_walk` (the rest).

**Statistics.** Per run and step, for each quantity: the largest magnitude and its tick, the 99.9th and 99th percentile and median of the magnitude, the signed minimum, maximum and mean. Across runs the tables give the largest of the per-run maxima, their 99th percentile and median, and the median of the per-run percentiles. These are distributions over runs of per-run statistics, not percentiles over all ticks pooled.

**Units of the integers.** dmm = tenths of a millimetre; mN; mdeg = millidegrees; mm/s; mm/s2; mdeg/s; ticks (20 ms); e-4 = 1/10000 (of a share: 0.01 %; of an integrator: 1e-4 of its own unit).

**Quantities used below.** `bar_z`: bar centre above its rest height on the rack (the check's `clear`). `bar_zerr`: bar centre minus the height the hands are asked to hold it at. `bar_y`: sideways drift of the bar from where it started. `tilt`: long axis from horizontal (`sim.beam_tilt`). `roll`: rotation of the section about the long axis, from the quaternion, `atan2(x_axis.z, z_axis.z)`; `roll_a`: the vertical component of the bar's fore-aft axis, the `a` of `LiftGate.lean`. `post_clear`: height of the bar's underside above the rack top where it crosses the posts, tilt and roll included. `corner`: the lowest corner above the rack top (the Lean expression). `f_rack`: vertical force on the bar from anything but gravity and the grips. `fsum_lp` / `fsum_sub`: the four hand forces' sum minus 58.86 N, low-passed as `sim.loads()` / as the mean of the tick's substeps. `share_err`: robot 0's share of the measured hand load minus one half. `off`, `str`: a grasp point's offset from the bar's centre line, and the stretch of its grip spring from its anchor, in the bar's frame (x fore-aft, y along the bar, z vertical). `mid`: a robot's hand midpoint along the bar against the planned 0.5 m. `lean`: `acos(tilt_cos)`; `pitch`: `sim.pitch`. `lat`: pelvis y minus its slot. `drop_dx`: bar centre x minus the far rack's x. The full list with definitions is at the top of `tests/measure_envelope.py`.

## 2. Outcomes

| start | seeds | runs | outcomes |
|---|---|---|---|
| fast | 1000-1239 | 240 | 219 delivered, 7 tipped (tipped), 7 called_off (off_rack), 6 called_off (no_set_down), 1 fell (fell) |
| normal | 1300-1323 | 24 | 18 delivered, 4 called_off (no_set_down), 2 tipped (tipped) |

| start | seed | outcome | why | step | tick | down tick [alpha, bravo] | bar afterwards | upright afterwards | what the task said |
|---|---|---|---|---|---|---|---|---|---|
| fast | 1012 | tipped | tipped | carry | 2028 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| fast | 1025 | called_off | off_rack | retreat | 2685 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1051 | called_off | no_set_down | lower | 2864 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| fast | 1063 | called_off | no_set_down | lower | 2863 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| fast | 1065 | called_off | no_set_down | lower | 2877 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| fast | 1066 | called_off | off_rack | retreat | 2695 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1095 | tipped | tipped | carry | 1309 | [None, 1336] | on the ground | {'alpha': True, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| fast | 1098 | tipped | tipped | carry | 1911 | [None, 1934] | on the ground | {'alpha': True, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| fast | 1104 | called_off | off_rack | retreat | 2694 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1123 | called_off | no_set_down | lower | 2859 | [None, None] | on the far rack | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| fast | 1127 | called_off | off_rack | retreat | 2711 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1150 | tipped | tipped | carry | 1906 | [1954, 1932] | on the ground | {'alpha': False, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| fast | 1151 | called_off | no_set_down | lower | 2846 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| fast | 1168 | fell | fell | approach | 123 | [123, None] | on the pickup rack | {'alpha': False, 'bravo': True} | Alpha went down. The carry is off. |
| fast | 1180 | tipped | tipped | carry | 1878 | [None, 1949] | on the ground | {'alpha': True, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| fast | 1219 | called_off | no_set_down | lower | 2845 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| fast | 1223 | called_off | off_rack | retreat | 2670 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1225 | tipped | tipped | carry | 1823 | [None, 1874] | on the ground | {'alpha': True, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| fast | 1226 | called_off | off_rack | retreat | 2700 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1230 | called_off | off_rack | retreat | 2691 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The beam did not stay on the far rack. |
| fast | 1231 | tipped | tipped | carry | 2220 | [None, 2260] | on the ground | {'alpha': True, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| normal | 1301 | tipped | tipped | carry | 3113 | [3142, None] | on the ground | {'alpha': False, 'bravo': True} | Alpha lost balance, so both let go. The beam was dropped and the carry is off. |
| normal | 1302 | called_off | no_set_down | lower | 4088 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| normal | 1309 | called_off | no_set_down | lower | 4095 | [None, None] | on the far rack | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| normal | 1314 | tipped | tipped | carry | 2785 | [None, 2802] | on the ground | {'alpha': True, 'bravo': False} | Bravo lost balance, so both let go. The beam was dropped and the carry is off. |
| normal | 1315 | called_off | no_set_down | lower | 4090 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |
| normal | 1316 | called_off | no_set_down | lower | 4093 | [None, None] | on the ground | {'alpha': True, 'bravo': True} | The robots could not set the bar down on the far rack. They let it go where they stood. |

In the tipped runs the tipping robot was Bravo in 8 of 9. After the release at 22 degrees a robot went down in 8 of the 9, 17 to 71 ticks later. The one fall before the grips (seed 1168) happened 74 ticks after the carry was asked for, during `approach` from the fast start.

## 3. How each step ended

Fast start, 240 runs:

| step | runs | advanced by | ticks min | ticks median | ticks max |
|---|---|---|---|---|---|
| approach | 240 | 239 check, 1 watch -> abort fell | 74 | 155 | 187 |
| ready | 239 | 239 check | 96 | 100 | 114 |
| reach | 239 | 215 timeout, 24 check | 250 | 701 | 701 |
| seat | 239 | 239 timeout | 351 | 351 | 351 |
| grip | 239 | 239 clock | 35 | 35 | 35 |
| lift | 239 | 239 check | 124 | 162 | 402 |
| carry | 239 | 232 check, 7 watch -> abort tipped | 115 | 675 | 748 |
| lower | 232 | 226 check, 6 timeout -> abort no_set_down | 217 | 287 | 601 |
| let_go | 226 | 226 clock | 75 | 75 | 75 |
| retreat | 226 | 219 check, 7 check -> abort off_rack | 115 | 128 | 141 |

Normal start, 24 runs:

| step | runs | advanced by | ticks min | ticks median | ticks max |
|---|---|---|---|---|---|
| approach | 24 | 24 check | 1393 | 1396 | 1401 |
| ready | 24 | 24 check | 92 | 97 | 99 |
| reach | 24 | 23 timeout, 1 check | 267 | 701 | 701 |
| seat | 24 | 24 timeout | 351 | 351 | 351 |
| grip | 24 | 24 clock | 35 | 35 | 35 |
| lift | 24 | 24 check | 134 | 163 | 355 |
| carry | 24 | 22 check, 2 watch -> abort tipped | 130 | 677 | 732 |
| lower | 22 | 18 check, 4 timeout -> abort no_set_down | 276 | 294 | 601 |
| let_go | 18 | 18 clock | 75 | 75 | 75 |
| retreat | 18 | 18 check | 124 | 127 | 138 |

`check`: the step's own test was true on the tick it left. `timeout`: it was not, and the step's clock had run out. `clock`: the step only has a timer. `watch`: the watch (fallen, tipping) ended the carry.

## 4. Reach and seat: how far the strict tests are from passing

`seat` advanced by its 7 s timeout in 263 of 263 runs. `reach` advanced by its strict test in 25 of 263 runs (24 fast, 1 normal) and by its 14 s timeout in 238.

The 25 passes of `reach` all came 250 to 267 ticks into the step, while the robots were still arriving and their heading happened to cross the limit; all three sub-conditions held together on exactly one tick per run, the tick it left. Once the robots have settled the test cannot pass: over the last 100 ticks of a timed-out reach the heading sub-condition passes on 0 % of ticks.

Fast start, `reach` (limits: 40 mm fore-aft, 20 mm sideways, 0.05 rad = 2.87 deg heading; each sub-condition is the worse robot):

| sub-condition (worse robot) | must be below (dmm / mdeg) | at the last tick: min / median / max | median / limit | smallest in the step: min / median / max | median over last 100 ticks (median run) | runs passing it at the last tick | ticks passing it (median run) | last 100 ticks passing (median run) | runs where it is the worst at the last tick | runs where it is the worst at the closest tick |
|---|---|---|---|---|---|---|---|---|---|---|
| ex | 400 (40 mm) | 146 / 164 / 400 | 0.41x | 4 / 129 / 400 | 161 | 238 | 63.6 % | 100.0 % | 12 | 66 |
| ey | 200 (20 mm) | 38 / 108 / 164 | 0.54x | 0 / 7 / 40 | 109 | 239 | 96.6 % | 100.0 % | 0 | 0 |
| yaw | 2865 (2.87 deg) | 2251 / 5318 / 6490 | 1.86x | 165 / 734 / 1842 | 5281 | 24 | 7.8 % | 0.0 % | 227 | 173 |

Worst sub-condition as a multiple of its limit (1.00 would pass). At the last tick: min 0.95, median 1.86, max 2.27. At the closest tick of the step: min 0.95, median 1.15, max 1.53. Ticks on which all sub-conditions held at once: 24 of 156795.

Fast start, `seat` (limits: worst hand within 12 mm of the bar, hand midpoint within 12 mm of its slot, heading within 2.5 deg, and 0.5 s in the step):

| sub-condition (worse robot) | must be below (dmm / mdeg) | at the last tick: min / median / max | median / limit | smallest in the step: min / median / max | median over last 100 ticks (median run) | runs passing it at the last tick | ticks passing it (median run) | last 100 ticks passing (median run) | runs where it is the worst at the last tick | runs where it is the worst at the closest tick |
|---|---|---|---|---|---|---|---|---|---|---|
| err | 120 (12 mm) | 7 / 24 / 32 | 0.20x | 5 / 9 / 23 | 26 | 239 | 78.3 % | 100.0 % | 0 | 6 |
| side | 120 (12 mm) | 100 / 135 / 297 | 1.12x | 42 / 107 / 149 | 137 | 91 | 6.3 % | 0.0 % | 0 | 0 |
| square | 2500 (2.5 deg) | 5196 / 6336 / 7199 | 2.53x | 2500 / 5295 / 6440 | 6244 | 0 | 0.0 % | 0.0 % | 239 | 233 |

Worst sub-condition as a multiple of its limit (1.00 would pass). At the last tick: min 2.08, median 2.53, max 2.88. At the closest tick of the step: min 1.61, median 2.12, max 2.58. Ticks on which all sub-conditions held at once: 0 of 83889 (0 of them after the step's first half second).
Worst hand at the last tick of seat: fore-aft median 2.0 mm, max 2.6 mm; vertical median 1.3 mm, max 2.4 mm (the hands-off limit is 35 mm).

- **Heading is what fails.** At the last tick of `seat` the worse robot is turned 5.01 to 7.20 degrees (median 6.26) over all 263 runs; from the fast start that is 2.08 to 2.88 times the limit, and its smallest value anywhere in the step is 2.50 degrees at best, a median 5.30. It is the limiting sub-condition in 239 of 239 fast runs and 24 of 24 normal ones.
- **Why.** The heading integrator `iw` is at its limit of 0.2 on the median tick of reach, seat and grip in 237 of 237 delivered runs, and the yaw-rate command stands at about -25 deg/s (-0.44 rad/s) all through `seat` while the robot stays turned about 5.5 degrees. Standing with scripted arms, the policy does not turn at the rate it is asked to. The Lean theorem `integral_bounded` holds (the integrator never leaves its limit); it sits on it.
- **Sideways is marginal by construction.** The hand midpoint is a median 13.5 mm from its slot at the last tick of `seat` (limit 12; 91 of 239 fast runs pass it). The lateral integrator's dead band is also 12 mm, so the error parks at the limit. The lateral integrator `iy` is at its limit of 0.08 on the median tick of `seat` in 134 of 237 delivered runs for robot 0 and 126 for robot 1.
- **The hands themselves are fine.** The worst hand is a median 2.3 mm from the bar at the last tick (maximum 3.2 mm; limit 12; hands-off limit 35).
- Normal start: the same picture. Worst sub-condition at the last tick of `seat` 2.00 to 2.77 times its limit; `reach` passed once in 24.
- On Lean finding 4 ("the forward integral can pin the command"): the forward integrator `ix` never passed 0.0961 (its limit is 0.3) in any step of a delivered run. It is the heading and lateral integrators that saturate.

## 5. (a) Bar acceleration with the grips engaged

| step | runs | max abs az | seed@tick | p99 of run max | median run max | median run p99 | median run median | max abs a (3D) | 6 kg x max az | 6 kg x max a | measured max abs force-sum error (tick mean) | its median run p99 | its median run median | max abs az low-passed | 6 kg x that | measured max abs force-sum error (low-passed, as loads()) | its median run median | median run mean of it (signed) | max abs rack force |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lift_on | 237 | 4704 | 1318@2856 | 4183 | 1487 | 1061 | 0 | 6158 | 28224 | 36948 | 61547 | 60942 | 46412 | 2126 | 12756 | 61110 | 47590 | -41030 | 61547 |
| lift_off | 237 | 7036 | 1236@1512 | 6699 | 3970 | 3811 | 823 | 7055 | 42216 | 42330 | 42218 | 22868 | 4939 | 3842 | 23052 | 23115 | 3205 | -316 | 486 |
| lift_hold | 237 | 7036 | 1236@1512 | 5663 | 1894 | 1827 | 451 | 7055 | 42216 | 42330 | 42218 | 10964 | 2706 | 3578 | 21468 | 21373 | 1921 | -451 | 0 |
| carry_start | 237 | 9214 | 1052@1616 | 6865 | 3435 | 2840 | 712 | 12480 | 55284 | 74880 | 36962 | 16665 | 4252 | 4032 | 24192 | 24167 | 2656 | -223 | 92245 |
| carry_walk | 237 | 5452 | 1111@1730 | 5267 | 4308 | 3964 | 1670 | 5759 | 32712 | 34554 | 32711 | 23786 | 10020 | 3281 | 19686 | 19607 | 6073 | 2 | 0 |
| carry | 237 | 9214 | 1052@1616 | 6865 | 4541 | 3850 | 1454 | 12480 | 55284 | 74880 | 36962 | 23101 | 8696 | 4032 | 24192 | 24167 | 5234 | -39 | 92245 |
| lower_off | 237 | 4629 | 1173@2321 | 3310 | 529 | 461 | 84 | 4739 | 27774 | 28434 | 27775 | 2763 | 510 | 2562 | 15372 | 21423 | 497 | -94 | 500 |
| lower_on | 237 | 8683 | 1236@2402 | 6430 | 939 | 344 | 3 | 10457 | 52098 | 62742 | 79523 | 58776 | 27523 | 3099 | 18594 | 68365 | 26748 | -26748 | 83706 |
| let_go | 237 | 2000 | 1236@2635 | 1609 | 53 | 48 | 0 | 5390 | 12000 | 32340 | 75343 | 62190 | 58332 | 515 | 3090 | 70277 | 58184 | -58141 | 75358 |

Integers are mm/s2 and mN.

- **Lift, bar off the rack:** up to 7.04 m/s2; in the hold itself, on the 30 ticks the check counts as "lifted, level, even", up to 7.04 m/s2 (median run 1.89). The implied bound on the force-sum error is 42.2 N and the measured tick-mean error reaches 42.2 N: the theorem's bound is tight, and it is 72 % of the weight.
- **Carry, first 2.5 s:** up to 9.21 m/s2 vertically and 12.5 m/s2 in all. Here the measured force-sum error (37.0 N) is less than 6 kg times the acceleration (55.3 N), because the largest accelerations are the rack pushing on the bar, not the hands (section 7).
- **Carry, walking:** up to 5.45 m/s2 (32.7 N); the median tick of the median run has 1.67 m/s2 (10.0 N); the run mean of the low-passed error is between -0.139 and +0.045 N. The README's "the hands' total force is the bar's weight to within 0.2 N" is a statement about that mean.
- **Lower, bar still off the rack:** a median run peaks at 0.53 m/s2; the worst, a run that overshot the rack, at 4.63 m/s2.
- **While the rack carries part of the bar** (`lift_on`, `lower_on`, `let_go`) the hands' sum is not the weight by design: the error is up to the whole weight and more. "The four hand forces sum to the weight" is simply false in those phases, as `lean/README.md` already says.

## 6. (b) Roll and tilt

On the tick the lift check passed:

| quantity | unit | runs | min | median | p99 | max | limit (check or Lean) |
|---|---|---|---|---|---|---|---|
| roll | mdeg | 237 | 2 | 258 | 816 | 922 | - |
| roll_a | e-4 | 237 | 0 | 45 | 143 | 161 | 1300 |
| tilt | mdeg | 237 | 0 | 465 | 1385 | 1455 | 1500 |
| corner | dmm | 237 | 211 | 667 | 961 | 997 | - |
| bar_z | dmm | 237 | 380 | 827 | 983 | 1004 | 380 |
| share_err | e-4 | 237 | 1 | 154 | 545 | 661 | 800 |

Over the 30 ticks of the hold, the last of which is the tick it passed on (worst per run, then over runs):

| quantity | runs | min | median | p99 | max |
|---|---|---|---|---|---|
| roll_max | 237 | 47 | 315 | 954 | 1219 |
| roll_a_max | 237 | 8 | 55 | 166 | 213 |
| tilt_max | 237 | 154 | 904 | 1498 | 1499 |
| share_err_max | 237 | 167 | 692 | 795 | 797 |
| corner_min | 237 | 152 | 482 | 742 | 769 |
| post_clear_min | 237 | 169 | 501 | 744 | 776 |
| bar_z_min | 237 | 380 | 647 | 832 | 861 |
| az_raw_max | 237 | 220 | 1894 | 5663 | 7036 |
| a_raw_max | 237 | 252 | 1944 | 5670 | 7055 |
| fsum_lp_max | 237 | 872 | 6395 | 17197 | 21373 |
| f_rack_max | 237 | 0 | 0 | 0 | 0 |
| pair_lean_max | 237 | 2242 | 3475 | 6867 | 7786 |
| servo_err_max | 237 | 192 | 525 | 782 | 842 |

The lift check recomputed from the rows, over every lift that passed (delivered or not): in 263 of 263 all three tests held on all 30 ticks of the hold.
Which test was still failing on the tick before the hold began (delivered runs): even in 205, level in 18, clear in 14.

**A roll limit in the lift check.** The code measured has no roll test. Had the check also required the roll below a limit on each of the 30 hold ticks, these lifts would not have passed when they did (they might have passed later, which this cannot tell). All lifts that passed are counted, whatever happened afterwards.

| roll limit (mdeg) | (SI) | lifts over it on the tick they passed | lifts over it on some tick of the hold | share |
|---|---|---|---|---|
| 300 | 0.3 deg | 107 | 136 | 51.7 % |
| 500 | 0.5 deg | 41 | 64 | 24.3 % |
| 750 | 0.75 deg | 6 | 13 | 4.9 % |
| 1000 | 1 deg | 0 | 2 | 0.8 % |
| 1250 | 1.25 deg | 0 | 0 | 0.0 % |
| 1500 | 1.5 deg | 0 | 0 | 0.0 % |
| 2000 | 2 deg | 0 | 0 | 0.0 % |
| 7500 | 7.5 deg | 0 | 0 | 0.0 % |

Largest roll in the hold, over all lifts that passed: median 308, p90 641, p99 942, max 1219 mdeg. As the `a` of the Lean roll theorem (limit 0.13 = 1300 e-4): max 213 e-4.

By step, delivered runs:

| quantity | step | unit | runs | max of max abs | (SI) | seed@tick | p99 of run max | median run max | median run p99 | median run median | min | max | median run mean |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| roll | lift_off | mdeg | 237 | 1294 | 1.29 deg | 1052@1508 | 1061 | 387 | 382 | 264 | -850 | 1294 | 122 |
| roll | lift_hold | mdeg | 237 | 1219 | 1.22 deg | 1052@1519 | 954 | 315 | 312 | 260 | -770 | 1219 | 133 |
| roll | carry_start | mdeg | 237 | 2947 | 2.95 deg | 1130@1631 | 2470 | 859 | 698 | 265 | -2947 | 1155 | 72 |
| roll | carry_walk | mdeg | 237 | 1209 | 1.21 deg | 1052@2083 | 1075 | 412 | 397 | 263 | -837 | 1209 | 131 |
| roll | carry | mdeg | 237 | 2947 | 2.95 deg | 1130@1631 | 2470 | 859 | 416 | 262 | -2947 | 1209 | 117 |
| roll | lower_off | mdeg | 237 | 1840 | 1.84 deg | 1229@2293 | 1431 | 302 | 301 | 276 | -1840 | 1331 | 130 |
| roll | lower_on | mdeg | 237 | 6184 | 6.18 deg | 1236@2406 | 4542 | 238 | 186 | 2 | -6184 | 3037 | -1 |
| roll | let_go | mdeg | 237 | 5241 | 5.24 deg | 1205@2605 | 1739 | 7 | 6 | 0 | -5241 | 424 | -1 |
| roll_a | lift_off | e-4 | 237 | 226 | 2.26 % | 1052@1508 | 185 | 68 | 67 | 46 | -148 | 226 | 21 |
| roll_a | lift_hold | e-4 | 237 | 213 | 2.13 % | 1052@1519 | 166 | 55 | 55 | 45 | -134 | 213 | 23 |
| roll_a | carry_start | e-4 | 237 | 514 | 5.14 % | 1130@1631 | 431 | 150 | 122 | 46 | -514 | 202 | 13 |
| roll_a | carry_walk | e-4 | 237 | 211 | 2.11 % | 1052@2083 | 188 | 72 | 69 | 46 | -146 | 211 | 23 |
| roll_a | carry | e-4 | 237 | 514 | 5.14 % | 1130@1631 | 431 | 150 | 73 | 46 | -514 | 211 | 21 |
| roll_a | lower_off | e-4 | 237 | 321 | 3.21 % | 1229@2293 | 250 | 53 | 52 | 48 | -321 | 232 | 23 |
| roll_a | lower_on | e-4 | 237 | 1077 | 10.8 % | 1236@2406 | 792 | 42 | 32 | 0 | -1077 | 530 | 0 |
| roll_a | let_go | e-4 | 237 | 914 | 9.14 % | 1205@2605 | 303 | 1 | 1 | 0 | -914 | 74 | 0 |
| tilt | lift_off | mdeg | 237 | 2900 | 2.9 deg | 1046@1131 | 2460 | 1098 | 1092 | 494 | -2900 | 2345 | -150 |
| tilt | lift_hold | mdeg | 237 | 1499 | 1.5 deg | 1232@1577 | 1498 | 904 | 897 | 545 | -1499 | 1482 | -395 |
| tilt | carry_start | mdeg | 237 | 3045 | 3.04 deg | 1130@1609 | 2701 | 1362 | 1350 | 457 | -3045 | 2520 | -169 |
| tilt | carry_walk | mdeg | 237 | 2263 | 2.26 deg | 1106@1709 | 1622 | 1003 | 947 | 237 | -1281 | 2263 | 48 |
| tilt | carry | mdeg | 237 | 3045 | 3.04 deg | 1130@1609 | 2701 | 1401 | 1290 | 263 | -3045 | 2520 | 9 |
| tilt | lower_off | mdeg | 237 | 3407 | 3.41 deg | 1070@2483 | 2859 | 694 | 687 | 230 | -2572 | 3407 | 55 |
| tilt | lower_on | mdeg | 237 | 2016 | 2.02 deg | 1070@2511 | 1781 | 577 | 372 | 0 | -2016 | 1205 | 9 |
| tilt | let_go | mdeg | 237 | 61 | 0.061 deg | 1205@2605 | 11 | 0 | 0 | 0 | -5 | 61 | 0 |

- **At the lift the roll is small.** At most 0.92 degrees on the tick the check passed and 1.22 degrees anywhere in the hold; `a` at most 0.0213 against the 0.13 of `lift_gate_bar_clear`. The grips' twist spring does keep the bar upright here, with a factor of six to spare.
- **Tilt and balance are at their limits by construction.** The hold's worst tilt is 1.499 degrees (limit 1.5) and worst share error 7.97 % (limit 8): the hold starts the tick after the last failing tick. The test still failing on the tick before the hold was `even` in 205 of 237 delivered runs, `level` in 18 and `clear` in 14.
- **In the carry** the roll reaches 2.95 degrees and the tilt 3.05 degrees, both in the first 2.5 s and both in a run where the bar struck the rack (seed 1130: 13 ticks of contact, 40.1 N peak); while walking, 1.21 and 2.26 degrees.
- **At the set-down** the roll is where the trouble is (section 8): up to 6.18 degrees with the bar on the far rack in a delivered run.

## 7. The bar's height, the arm servo, and the pickup rack

`f_rack` is the vertical force on the bar from anything but gravity and the grips (m az + weight - grip lift). In the carry step it should be zero.
Runs with a carry step: 237. Runs in which it reached 0.5 N on at least one tick of carry: 167 (70 %).

| over the runs that touched | unit | min | median | p90 | p99 | max |
|---|---|---|---|---|---|---|
| peak force | mN | 6743 | 19710 | 32211 | 42671 | 92245 |
| impulse | mN s | 139 | 847 | 1559 | 3082 | 4181 |
| ticks touching | ticks | 1 | 4 | 6 | 9 | 13 |
| separate touches | count | 1 | 2 | 4 | 5 | 6 |
| first touch, ticks after carry began | ticks | 10 | 54 | 69 | 75 | 78 |
| last touch, ticks after carry began | ticks | 28 | 66 | 75 | 80 | 84 |
| bar x minus pickup rack x, smallest while touching | dmm | -594 | 127 | 681 | 890 | 1055 |
| bar x minus pickup rack x, largest while touching | dmm | -169 | 556 | 876 | 1067 | 1108 |
| centre line from the rack's x at the posts, largest while touching | dmm | 151 | 703 | 1046 | 1339 | 1451 |
| underside above the rack top at the posts, lowest while touching | dmm | -240 | 5 | 13 | 21 | 22 |
| underside above the rack top at the posts, highest while touching | dmm | -9 | 15 | 24 | 31 | 42 |
| lowest corner above the rack top, lowest while touching | dmm | -254 | -14 | -1 | 7 | 13 |
| bar centre above its rest height, lowest while touching | dmm | -112 | 104 | 269 | 431 | 463 |
| tilt while touching, largest magnitude | mdeg | 73 | 1066 | 1930 | 2521 | 2770 |

Runs still touching 125 ticks or more into carry: 0.
`post_clear` in the first 125 ticks of carry, lowest value per run (dmm): min -264, p10 -32, median 4, p90 58, max 234; runs below zero: 79 of 237.
`corner` in the first 125 ticks of carry, lowest value per run (dmm): min -323, p10 -58, median -15, p90 48, max 232; runs below zero: 181 of 237.
`bar_z` in the first 125 ticks of carry, lowest value per run (dmm): min -113, p10 18, median 86, p90 260, max 359; runs below zero: 11 of 237.
`bar_zerr` in the first 125 ticks of carry, lowest value per run (dmm): min -613, p10 -482, median -414, p90 -240, max -141; runs below zero: 237 of 237.

- The lift check passes with the bar's centre 38.0 to 100.4 mm above its rest height, median 82.7 mm. It was asked to ride at 50 mm. In the hold the bar is a median 28.0 mm above the asked height on the typical tick and up to 50.5 mm.
- In the hold, a scripted shoulder-pitch offset is on its upper clamp (0.35 rad) at some tick in 212 of 237 runs for robot 0 and 216 for robot 1; for half the hold or more in 200 and 192 (either robot: 212). An elbow offset touches its lower clamp (-0.9 rad) in 150 and 132 runs. What `_hands` returns, the worst hand's distance from its servo target, is a median 49.1 mm on the typical tick of the hold and up to 84.2 mm.
- In the first 125 ticks of the carry the bar centre's lowest point is a median 8.6 mm above its rest height (minimum 11.3 mm below it); the underside at the posts goes below the rack top in 79 of 237 runs and the lowest corner in 181.
- 167 of 237 delivered runs (157 of 219 from the fast start, 10 of 18 from the normal start) then have a force on the bar that is neither gravity nor a grip: 1 to 13 ticks, in 1 to 6 separate touches, between tick 10 and tick 84 of the carry, never later. That it is the pickup rack is an inference from where the bar is on those ticks (the table above), not read from the simulator's contact list.
- While walking after that, the bar is a median 7.9 mm below the asked height, between 72.0 mm below and 63.2 mm above it at the extremes.

## 8. (c) Grasp points and the load split; where the bar ends up

- When the grips engaged (237 runs). Worst hand from the bar's centre line (fore-aft and vertical): median 2.2 mm, max 3.7 mm.
- Hand midpoint along the bar against the planned 0.5 m, worse robot: min 10.1, median 14.1, p99 27.7, max 29.4 mm (integers: 101, 141, 277, 294 dmm).
- Both robots' midpoints, signed (robot 0, robot 1): medians -12.1 and 12.0 mm.
- Half the distance between a robot's own hands: min 130.5, median 143.0, max 145.6 mm.
- Lean's bound on each robot's load for that midpoint error, W d / (2 (s - d)): median 0.85 N, max 1.84 N (3.12 % of the weight).
- Share the anchor midpoints imply for robot 0 with each robot's hands loaded equally, off one half: median 1.25 %, max 2.75 %.

Measured share of robot 0 minus one half (e-4 = 0.01 %), and what goes with it:

| step | runs | max abs share error | seed@tick | p99 of run max | median run max | median run p99 | median run median | run mean (signed): min / median / max | run mean of (measured - anchors imply): min / median / max | max abs own-hands difference (mN) | max abs (measured - lever rule) | max abs moment (mNm) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lift_off | 237 | 2637 | 1181@1049 | 2362 | 1414 | 1312 | 291 | -379 / -80 / 726 | -564 / -205 / 581 | 30662 | 3016 | 13324 |
| lift_hold | 237 | 797 | 1191@1521 | 795 | 692 | 648 | 200 | -481 / -85 / 543 | -710 / -209 / 393 | 30662 | 1430 | 7137 |
| carry_start | 237 | 2478 | 1113@1742 | 2216 | 955 | 924 | 238 | -651 / -48 / 501 | -879 / -180 / 352 | 32799 | 2135 | 11245 |
| carry_walk | 237 | 2379 | 1113@1773 | 2303 | 1379 | 1221 | 412 | -101 / 7 / 126 | -272 / -120 / -32 | 33128 | 2069 | 10118 |
| carry | 237 | 2478 | 1113@1742 | 2318 | 1401 | 1212 | 388 | -166 / -6 / 143 | -327 / -141 / 4 | 33128 | 2135 | 11245 |
| lower_off | 237 | 2562 | 1236@2533 | 1668 | 613 | 601 | 378 | -851 / 368 / 946 | -1000 / 254 / 831 | 30097 | 1896 | 10380 |

Worst hand per step, dmm. `off`: grasp point from the bar's centre line (bar frame). `str`: grip spring stretch from its anchor (x fore-aft, y along the bar, z vertical).

| step | max offx | median run max | max offz | median run max | max strx | median run max | max stry | median run max | max strz | median run max | max off (test_carry's measure) | max mid_0 | max mid_1 | max servo error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grip | 31 | 23 | 30 | 19 | - | - | - | - | - | - | 38 | 297 | 282 | 38 |
| lift_on | 174 | 61 | 143 | 89 | 156 | 69 | 545 | 258 | 128 | 77 | 582 | 368 | 487 | 994 |
| lift_off | 168 | 100 | 160 | 123 | 173 | 95 | 608 | 355 | 142 | 111 | 600 | 466 | 481 | 1005 |
| carry_start | 241 | 142 | 170 | 116 | 223 | 146 | 593 | 322 | 142 | 105 | 585 | 570 | 617 | 1145 |
| carry_walk | 150 | 102 | 178 | 139 | 156 | 93 | 479 | 282 | 157 | 126 | 522 | 545 | 522 | 869 |
| lower_off | 230 | 42 | 177 | 99 | 235 | 46 | 579 | 186 | 153 | 90 | 766 | 474 | 430 | 1743 |
| lower_on | 306 | 76 | 160 | 88 | 289 | 70 | 458 | 268 | 147 | 80 | 514 | 367 | 405 | 1302 |

- **Where the hands close.** Within 3.7 mm of the bar's centre line. Along the bar, both robots stand about 12 mm to the left of plan: robot 0's hand midpoint is a median 12.1 mm nearer the bar's centre than 0.5 m, robot 1's 12.0 mm further. The worse of the two is off by 10.1 to 29.4 mm (median 14.1). Lean's `geometry_split_bound` for that gives at most 1.84 N (3.1 % of the weight), 0.85 N for the median run.
- **Measured split.** The run mean of robot 0's share while walking is within -1.01 to +1.26 % of one half. Tick by tick it is up to 23.8 % off (median run: worst tick 13.8 %, typical tick 4.1 %). The 8 % band of the lift check holds on the 30 hold ticks and does not hold afterwards.
- **"Each robot loads its own two hands equally" is false.** A robot's two hands differ by up to 33.1 N; a hand's whole share would be 14.7 N. That is the balance controller and the gait, as designed, but `equal_split` and `geometry_split_bound` assume it away. The trim's clamp of 15 mm is reached in every held step.
- **Stretch of the grip springs** while walking: up to 15.6 mm fore-aft, 47.9 mm along the bar, 15.7 mm vertically. `tests/test_carry.py`'s measure, the worst hand's distance from the centre line in world x and z, reaches 52.2 mm; over that test's own window it is a median 29.9 mm, and 118 of 237 delivered runs are at or over its 30 mm limit.

Where the bar is when `lower` ends (the set-down check passed, or its 12 s ran out):

| outcome | runs | quantity (dmm, mdeg, mN) | min | p1 | median | p99 | max |
|---|---|---|---|---|---|---|---|
| delivered | 237 | drop | -111 | -72 | 159 | 422 | 553 |
| delivered | 237 | bar_y | 542 | 653 | 1433 | 1564 | 1576 |
| delivered | 237 | roll | -4087 | -707 | -3 | 35 | 111 |
| delivered | 237 | tilt | -2 | -2 | 0 | 6 | 48 |
| delivered | 237 | bar_z | -1 | -1 | 0 | 2 | 4 |
| delivered | 237 | bar_yaw | -841 | -581 | -113 | 893 | 975 |
| delivered | 237 | hands' load (fsum_lp + weight) | -9505 | -3948 | 1248 | 3726 | 4242 |
| no_set_down | 10 | drop | 213 | 226 | 760 | 896 | 900 |
| no_set_down | 10 | bar_y | -25 | 7 | 762 | 1152 | 1163 |
| no_set_down | 10 | roll | -4407 | -4302 | -244 | 11 | 13 |
| no_set_down | 10 | tilt | -966 | -965 | -56 | 1148 | 1165 |
| no_set_down | 10 | bar_z | -238 | -236 | -182 | 73 | 79 |
| no_set_down | 10 | bar_yaw | -710 | -692 | 385 | 4575 | 4798 |
| no_set_down | 10 | hands' load (fsum_lp + weight) | 13890 | 15063 | 39537 | 59892 | 61054 |
| off_rack | 7 | drop | 720 | 720 | 764 | 799 | 801 |
| off_rack | 7 | bar_y | 686 | 691 | 838 | 945 | 952 |
| off_rack | 7 | roll | -8682 | -8659 | -7655 | -6553 | -6544 |
| off_rack | 7 | tilt | -95 | -95 | -46 | 30 | 33 |
| off_rack | 7 | bar_z | -27 | -27 | -20 | -12 | -12 |
| off_rack | 7 | bar_yaw | -722 | -718 | -396 | 195 | 216 |
| off_rack | 7 | hands' load (fsum_lp + weight) | -264 | -185 | 1767 | 2211 | 2212 |

- **Sideways.** The pair drifts left all the way: the robots are 115 to 139 mm (median 127) left of their slots when the carry ends, and the bar is set down 54 to 158 mm left of the lane (median 143; 157 of 237 delivered runs over 140 mm, 26 over 150 mm). An end of the bar leaves its post at 180 mm. During `lower` the bar was 180 mm or more off the lane at some tick in 7 delivered runs (maximum 203 mm) and came back. The lateral integrator switches itself off beyond 60 mm of error, and the lateral command is on its 0.2 m/s clip at some tick of the walk in 232 of 237 delivered runs for robot 0 and 228 for robot 1.
- **Fore-aft.** Delivered runs set the bar down 11.1 mm short to 55.3 mm past the far rack's x (median 15.9 mm past). The posts are 60 mm either side.
- **`off_rack` (7 runs).** The set-down check passed with the bar 72.0 to 80.1 mm past the rack, rolled 6.54 to 8.68 degrees, 1.2 to 2.7 mm below its rest height, the hands carrying 2.2 N or less. The check tests height and load only. The bar then rolled off the posts.
- **`no_set_down` (10 runs).** After 12 s the bar was 21 to 90 mm past the rack (median 76) with the hands still carrying 14 to 61 N; in 7 of the 10 it was 16 to 24 mm below its rest height: it had come down beside the posts, not on them.

## 9. (f) What tells the bad runs from the good ones, and how early

**The lift's duration.** Ticks from the grips engaging to the lift check passing:

| lift ticks | runs | delivered | tipped | off_rack | no_set_down |
|---|---|---|---|---|---|
| 124-133 | 3 | 3 | 0 | 0 | 0 |
| 134-138 | 21 | 4 | 0 | 7 | 10 |
| 139-200 | 209 | 209 | 0 | 0 | 0 |
| 201-235 | 15 | 15 | 0 | 0 | 0 |
| 236 and over | 15 | 6 | 9 | 0 | 0 |

- All 263 lifts that passed: min 124, median 163, max 402 ticks.
- Band 139 to 235 ticks, fast seeds 1000-1119: inside 105 runs, 105 delivered; outside 15 runs, 6 delivered, 9 not.
- Band 139 to 235 ticks, fast seeds 1120-1239: inside 102 runs, 102 delivered; outside 17 runs, 6 delivered, 11 not.
- Band 139 to 235 ticks, normal start: inside 17 runs, 17 delivered; outside 7 runs, 1 delivered, 6 not.
- Band 139 to 235 ticks, all: inside 224 runs, 224 delivered; outside 39 runs, 13 delivered, 26 not.

What goes with it (min / median / max over the group; dmm and mm/s):

| lift ticks | runs | test still failing on the tick before the hold | largest sideways drift of the bar in lift | carry ticks (runs that reached lower) | bar x minus far rack x when carry ended | furthest the bar went past the far rack in lower | fastest forward speed of a robot in lower | largest distance of a robot behind its hold point in lower |
|---|---|---|---|---|---|---|---|---|
| 138 and under | 24 | {'clear': 20, 'even': 4} | 195 / 359 / 443 | 676 / 730 / 748 | -300 / -290 / 27 | 164 / 1447 / 2281 | 14 / 233 / 356 | 400 / 1018 / 1198 |
| 139-235 | 224 | {'even': 200, 'level': 17, 'clear': 7} | 96 / 386 / 729 | 670 / 675 / 728 | -300 / -58 / 296 | -86 / 180 / 1561 | 14 / 30 / 247 | 351 / 458 / 1082 |
| 236 and over | 15 | {'clear': 12, 'even': 2, 'level': 1} | 442 / 830 / 1247 | 673 / 686 / 707 | -145 / 48 / 95 | 68 / 205 / 301 | 15 / 34 / 41 | 421 / 442 / 494 |

- **Short lifts (134 to 138 ticks) and the far rack.** In 24 runs the pair kept walking after `lower` began (a robot at 0.21 to 0.36 m/s; in every other run at most 0.11 m/s) and carried the bar 137 to 228 mm past the far rack; in the other 230 runs that reached `lower` the bar never went more than 54.5 mm past, and all 230 delivered. Of the 24, 17 failed. 20 of the 24 had a lift of 138 ticks or less (the other four: 142 to 151). In all 24 the carry lasted longer (719 ticks or more, median 730, against a median 675) and ended with the bar 28.0 to 30.0 mm short of the rack, which is the edge of the 30 mm `at_rack` window, and with a robot 89 to 120 mm behind its hold point (in the other 230 runs: the bar a median 5.3 mm short, no robot more than 60 mm behind). My reading, not verified tick by tick: the planned end of the walk is computed at the lift from the bar's position then; when it comes out short, the walk ends in its slow trim phase with the reference running ahead of the robots, the carry hands over the moment the bar enters the window, and `lower` then walks the robots, and the bar, the rest of the way to the reference.
- **Long lifts (236 ticks and more) and tipping.** All 9 tipped runs. While they wait for the check the pair drifts sideways: the bar's largest drift in the lift is 45 to 125 mm in the tipped runs against a median 39 mm (maximum 83 mm) in delivered runs; 7 of the 9 went over 83 mm, and reached 85 mm 154 to 551 ticks before the release. The tip then comes 115 to 525 ticks into the carry (7 of 9 within 240 ticks).
- **Caveat.** The band was read off these runs. It held separately in each part of the data (the lines above), which is a check on consistency, not an independent test.

**Lean.** The largest lean of either robot in a delivered run with the grips engaged is 10.52 degrees. Every tipped run crossed lower limits well before 22 degrees:

| lean limit (mdeg) | (SI) | above the largest lean of a delivered run in carry | delivered runs reaching it while held | tipped runs reaching it before 22 deg | ticks earlier than the 22 deg release: min | median | max |
|---|---|---|---|---|---|---|---|
| 11000 | 11 deg | 5 % | 0 | 9 of 9 | 21 | 76 | 252 |
| 12000 | 12 deg | 14 % | 0 | 9 of 9 | 19 | 75 | 248 |
| 13000 | 13 deg | 24 % | 0 | 9 of 9 | 17 | 71 | 164 |
| 14000 | 14 deg | 33 % | 0 | 9 of 9 | 16 | 30 | 161 |
| 15000 | 15 deg | 43 % | 0 | 9 of 9 | 14 | 23 | 152 |
| 16000 | 16 deg | 52 % | 0 | 9 of 9 | 7 | 21 | 28 |
| 18000 | 18 deg | 71 % | 0 | 9 of 9 | 5 | 9 | 25 |
| 20000 | 20 deg | 90 % | 0 | 9 of 9 | 1 | 3 | 16 |

After the release at 22 degrees a robot went down in 8 of 9 tipped runs, 17 to 71 ticks later. Ticks into carry at the release: [115, 119, 128, 130, 176, 212, 239, 267, 525].

**The set-down.** On the tick the set-down check passed:

| outcome | runs | abs roll (mdeg): min | median | p99 | four largest | bar x minus far rack x (dmm): min | median | p99 | four largest |
|---|---|---|---|---|---|---|---|---|---|
| delivered | 237 | 0 | 3 | 728 | [111, 1075, 1591, 4087] | -111 | 159 | 422 | [417, 425, 471, 553] |
| off_rack | 7 | 6544 | 7655 | 8659 | [7655, 7674, 8302, 8682] | 720 | 764 | 799 | [764, 764, 767, 801] |

The three largest rolls among delivered runs (4.09, 1.59, 1.08 degrees) are all runs that overshot the far rack and got away with it; the fourth largest is 0.11 degrees.

**Do earlier steps tell them apart?** For each class, the quantities for which at least half of its runs were, in a step before the one they failed in, above every delivered run:

| class | step | quantity | unit | max over delivered | p99 over delivered | runs above the max | runs above the p99 | runs in class |
|---|---|---|---|---|---|---|---|---|
| off_rack | lift_hold | offx_11 | dmm | 106 | 98 | 4 | 5 | 7 |
| off_rack | lift_hold | strx_11 | dmm | 93 | 85 | 4 | 6 | 7 |
| off_rack | lift_hold | vlat_0 | mm/s | 144 | 143 | 5 | 5 | 7 |
| off_rack | lift_hold | slip_0 | mm/s | 414 | 346 | 6 | 6 | 7 |
| tipped | lift | bar_y | dmm | 830 | 675 | 7 | 7 | 9 |
| tipped | lift | handlat_1 | dmm | 1014 | 831 | 8 | 8 | 9 |
| tipped | lift_hold | bar_y | dmm | 830 | 643 | 7 | 8 | 9 |
| tipped | lift_hold | handlat_1 | dmm | 1014 | 831 | 8 | 8 | 9 |

The `off_rack` rows (robot 0's stance foot sliding in the lift hold) are a real separation in this sample (6 of 7 above the largest of 237 delivered runs) that I cannot explain; I scanned about a hundred quantities in nine steps, so treat it as a lead, not a finding.

## 10. Proposed monitor

Three parts: an envelope watched on every tick while the grips are engaged, and two checks made once, at a decision.

### 10.1 Envelope

Rule for every row: threshold = the largest magnitude any of the 237 delivered runs reached in that step, times 1.25, rounded up to two digits (so the stated margin is 25 to 36 % over the largest delivered value). By construction the false-alarm count on the delivered runs is zero for every row. Two out-of-sample checks show how far that carries: thresholds set the same way from the 111 delivered runs of seeds 1000 to 1119 tried on the 108 of seeds 1120 to 1239, and thresholds set from the 219 fast-start runs tried on the 18 normal-start runs.

| quantity | unit | lift: max -> threshold | carry: max -> threshold | lower: max -> threshold | thresholds in SI (lift / carry / lower) | out-of-sample runs over | tipped caught (ticks) | off_rack caught (ticks) | no_set_down caught (ticks) |
|---|---|---|---|---|---|---|---|---|---|
| lean of either robot | mdeg | 9373 -> 12000 | 10518 -> 14000 | 8658 -> 11000 | 12 / 14 / 11 deg | 0 of 108, 0 of 18 | 9 of 9 (16 / 30 / 161) | 0 of 7 | 0 of 10 |
| pitch of either robot, either way | mdeg | 8836 -> 12000 | 10162 -> 13000 | 8649 -> 11000 | 12 / 13 / 11 deg | 0 of 108, 0 of 18 | 9 of 9 (17 / 32 / 162) | 0 of 7 | 0 of 10 |
| sideways lean of either robot | mdeg | 4214 -> 5300 | 4617 -> 5800 | 5233 -> 6600 | 5.3 / 5.8 / 6.6 deg | 0 of 108, 0 of 18 | 5 of 9 (16 / 37 / 103) | 0 of 7 | 0 of 10 |
| pitch rate of either robot | mdeg/s | 26769 -> 34000 | 32177 -> 41000 | 37564 -> 47000 | 34 / 41 / 47 deg/s | 0 of 108, 0 of 18 | 6 of 9 (1 / 36 / 120) | 0 of 7 | 0 of 10 |
| stance-foot slip of either robot | mm/s | 523 -> 660 | 848 -> 1100 | 747 -> 940 | 0.66 / 1.1 / 0.94 m/s | 0 of 108, 0 of 18 | 6 of 9 (5 / 79 / 145) | 0 of 7 | 0 of 10 |
| forward speed of either robot | mm/s | 194 -> 250 | 443 -> 560 | 247 -> 310 | 0.25 / 0.56 / 0.31 m/s | 0 of 108, 0 of 18 | 3 of 9 (3 / 3 / 11) | 0 of 7 | 2 of 10 (197 / 198 / 198) |
| heading of either robot | mdeg | 8098 -> 11000 | 10307 -> 13000 | 8362 -> 11000 | 11 / 13 / 11 deg | 0 of 108, 0 of 18 | 2 of 9 (3 / 26 / 50) | 0 of 7 | 0 of 10 |
| lateral error of either robot | dmm | 960 -> 1200 | 1651 -> 2100 | 1864 -> 2400 | 120 / 210 / 240 mm | 0 of 108, 0 of 18 | 3 of 9 (7 / 10 / 86) | 0 of 7 | 0 of 10 |
| one robot ahead of the other | dmm | 813 -> 1100 | 823 -> 1100 | 717 -> 900 | 110 / 110 / 90 mm | 0 of 108, 0 of 18 | 6 of 9 (0 / 14 / 75) | 0 of 7 | 5 of 10 (135 / 179 / 270) |
| bar ahead of the pair's reach | dmm | 662 -> 830 | 697 -> 880 | 808 -> 1100 | 83 / 88 / 110 mm | 0 of 108, 0 of 18 | 1 of 9 (183 / 183 / 183) | 0 of 7 | 0 of 10 |
| bar vertical acceleration, raw | mm/s2 | 7036 -> 8800 | 9214 -> 12000 | 8683 -> 11000 | 8.8 / 12 / 11 m/s2 | 1 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 0 of 10 |
| bar acceleration magnitude, raw | mm/s2 | 7055 -> 8900 | 12480 -> 16000 | 10457 -> 14000 | 8.9 / 16 / 14 m/s2 | 1 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 0 of 10 |
| bar vertical acceleration, low-passed | mm/s2 | 3842 -> 4900 | 4032 -> 5100 | 3099 -> 3900 | 4.9 / 5.1 / 3.9 m/s2 | 1 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 0 of 10 |
| bar acceleration magnitude, low-passed | mm/s2 | 3846 -> 4900 | 4533 -> 5700 | 3646 -> 4600 | 4.9 / 5.7 / 4.6 m/s2 | 2 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 0 of 10 |
| hand force sum minus weight, low-passed | mN | - | 24167 -> 31000 | - | 31 N | 0 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 0 of 10 |
| share of the load off one half | e-4 | - | 2478 -> 3100 | - | 31 % | 0 of 108, 0 of 18 | 3 of 9 (3 / 11 / 111) | 0 of 7 | 0 of 10 |
| bar tilt | mdeg | 2916 -> 3700 | 3045 -> 3900 | 3407 -> 4300 | 3.7 / 3.9 / 4.3 deg | 0 of 108, 0 of 18 | 6 of 9 (2 / 42 / 120) | 0 of 7 | 4 of 10 (143 / 180 / 202) |
| bar roll | mdeg | 1485 -> 1900 | 2947 -> 3700 | 6184 -> 7800 | 1.9 / 3.7 / 7.8 deg | 0 of 108, 0 of 18 | 1 of 9 (185 / 185 / 185) | 4 of 7 (27 / 70 / 82) | 6 of 10 (215 / 446 / 455) |
| bar roll rate | mdeg/s | 109074 -> 140000 | 293793 -> 370000 | 257234 -> 330000 | 140 / 370 / 330 deg/s | 3 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 0 of 10 |
| bar heading | mdeg | 3462 -> 4400 | 4458 -> 5600 | 5169 -> 6500 | 4.4 / 5.6 / 6.5 deg | 0 of 108, 0 of 18 | 6 of 9 (2 / 65 / 126) | 0 of 7 | 4 of 10 (125 / 159 / 177) |
| bar height off the asked height | dmm | 505 -> 640 | 720 -> 900 | 1077 -> 1400 | 64 / 90 / 140 mm | 0 of 108, 0 of 18 | 5 of 9 (7 / 88 / 247) | 0 of 7 | 0 of 10 |
| bar sideways drift from the lane | dmm | 830 -> 1100 | 1512 -> 1900 | 2031 -> 2600 | 110 / 190 / 260 mm | 0 of 108, 0 of 18 | 4 of 9 (5 / 79 / 164) | 0 of 7 | 0 of 10 |
| bar past the far rack (centre) | dmm | - | - | 1561 -> 2000 | 200 mm | 0 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 2 of 10 (175 / 176 / 176) |
| bar centre line off the rack at the posts | dmm | 1430 -> 1800 | - | 2433 -> 3100 | 180 / 310 mm | 0 of 108, 0 of 18 | 0 of 9 | 0 of 7 | 2 of 10 (178 / 180 / 182) |
| hand off the bar's centre line | dmm | 600 -> 750 | 585 -> 740 | 766 -> 960 | 75 / 74 / 96 mm | 0 of 108, 0 of 18 | 7 of 9 (1 / 47 / 128) | 0 of 7 | 1 of 10 (151 / 151 / 151) |
| grip stretch, fore-aft | dmm | 173 -> 220 | 223 -> 280 | 289 -> 370 | 22 / 28 / 37 mm | 0 of 108, 0 of 18 | 1 of 9 (51 / 51 / 51) | 0 of 7 | 0 of 10 |
| grip stretch, along the bar | dmm | 608 -> 760 | 593 -> 750 | 579 -> 730 | 76 / 75 / 73 mm | 0 of 108, 0 of 18 | 4 of 9 (1 / 18 / 53) | 0 of 7 | 2 of 10 (210 / 212 / 213) |
| grip stretch, vertical | dmm | 142 -> 180 | 157 -> 200 | 153 -> 200 | 18 / 20 / 20 mm | 0 of 108, 0 of 18 | 3 of 9 (12 / 33 / 218) | 0 of 7 | 0 of 10 |
| hand midpoint off the planned 0.5 m | dmm | 487 -> 610 | 617 -> 780 | 474 -> 600 | 61 / 78 / 60 mm | 0 of 108, 0 of 18 | 3 of 9 (0 / 5 / 22) | 0 of 7 | 0 of 10 |
| arm servo error | dmm | 1005 -> 1300 | 1145 -> 1500 | 1743 -> 2200 | 130 / 150 / 220 mm | 0 of 108, 0 of 18 | 4 of 9 (12 / 77 / 188) | 0 of 7 | 2 of 10 (177 / 178 / 178) |

How to read it, and what I would use:

- **Use: lean of either robot**, 12000 / 14000 / 11000 mdeg in lift / carry / lower. No delivered run over it, none out of sample, and all 9 tipped runs caught 16 to 161 ticks (median 30) before the code's 22 degree release. Pitch is the same signal. A single limit of 14000 mdeg for all three steps loses nothing in these runs (the tips are all in the carry).
- **Use as second lines for tipping**, each with no alarm in or out of sample: hand off the bar's centre line (7 of 9, median 47 ticks), stance-foot slip (6 of 9, median 79), pitch rate (6 of 9, median 36), bar tilt (6 of 9, median 42), bar heading (6 of 9, median 65), one robot ahead of the other (6 of 9, median 14), bar height off the asked height (5 of 9, median 88).
- **Do not use: acceleration, the force sum, the load share, the roll rate.** The acceleration and force-sum thresholds that delivered runs stay inside are 8.8 to 16 m/s2 raw, 3.9 to 5.7 m/s2 low-passed and 31 N; no failed run crossed any of them before its deadline, and in `lower` the acceleration and roll-rate rows had 1 to 3 alarms out of sample. These quantities have no usable margin. The quasi-static assumption cannot be monitored tick by tick; if it is wanted, monitor a mean over a second or more, which this campaign did not measure.
- **`lower` thresholds are loose** because the 7 delivered runs that overshot the rack set them (lean 8.66 deg, roll 6.18 deg, bar height error 108 mm). The median run's largest lean in `lower` is 3.0 degrees and its largest roll 0.31. If the overshoot is fixed or gated (10.3), remeasure and tighten.
- **Roll** is the only envelope row that sees the `off_rack` runs (4 of 7, 27 to 82 ticks before the hands open); the check in 10.3 sees all 7.
- Grip stretch and hand midpoint: thresholds given for completeness; they caught few runs and late.

The full table, one row per quantity and step with medians and 99th percentiles, is in the appendix.

### 10.2 At the lift: how long it took

When the lift check passes, call the carry off (the bar is still over the pickup rack, and can be lowered back) unless the lift took **139 to 235 ticks**.

- Would have stopped all 26 failures that happened with the grips engaged, before either robot took a step: 115 to 525 ticks before the tipped runs' release, and the whole carry before the set-down failures.
- **False alarms: 13 of 237 delivered runs (5.5 %).** Not zero, and it cannot be made zero: delivered runs have lifts of 124 to 138 and 245 to 337 ticks, in among the failures (134 to 138 and 236 to 402). The price is a carry called off once in 18 that would have worked.
- It is a proxy. The causes are the two mechanisms in section 9; fix those and this check should become unnecessary. It was fitted to these runs; see the caveat there.

### 10.3 At the set-down

Two forms, either or both.

- **During `lower`: the bar 100 mm or more past the far rack** (`drop_dx` at or over 1000 dmm) at any tick. Tripped in 24 runs: all 17 set-down failures, 178 to 563 ticks (median 560) before `lower` ended, and 7 delivered runs. **False alarms: 7 of 237 (3.0 %)**; not zero because those 7 overshot in the same way and happened to come back. Between the two groups there is a gap: no other run went more than 54.5 mm past, and these went at least 137.0 mm, so 1000 dmm is 83 % above the one and 27 % below the other.
- **On the tick the set-down check passes, before the hands open: do not let go if the roll is over 5300 mdeg (5.3 deg) or the bar is more than 630 dmm (63 mm) past the far rack.** No delivered run over either (largest 4087 mdeg and 553 dmm); all 7 `off_rack` runs over both (smallest 6544 mdeg and 720 dmm). Zero false alarms, but thin margins: 30 % and 14 % above the largest delivered values, 19 % and 12.5 % below the smallest failing ones. It acts on the last tick before the release, so it has no lead; and what the monitor should do then is not "release" (that is what drops the bar) but hold and ask.

### 10.4 What tripping it would have done

Per run that did not deliver, the three envelope rows that would have tripped first (ticks before the deadline; the deadline is the 22 degree release for a tipped run, the end of `lower` for a set-down failure):

| start | seed | why | ended in | end tick | deadline tick | first three trips |
|---|---|---|---|---|---|---|
| fast | 1012 | tipped | carry | 2028 | 2028 | 88 bar height off the asked height (carry); 32 pitch of either robot, either way (carry); 30 lean of either robot (carry) |
| fast | 1025 | off_rack | retreat | 2685 | 2484 | 27 bar roll (lower) |
| fast | 1051 | no_set_down | lower | 2864 | 2864 | 215 bar roll (lower); 210 grip stretch, along the bar (lower); 197 forward speed of either robot (lower) |
| fast | 1063 | no_set_down | lower | 2863 | 2863 | nothing tripped |
| fast | 1065 | no_set_down | lower | 2877 | 2877 | 455 bar roll (lower) |
| fast | 1066 | off_rack | retreat | 2695 | 2491 | 69 bar roll (lower) |
| fast | 1095 | tipped | carry | 1309 | 1309 | 18 pitch of either robot, either way (carry); 17 lean of either robot (carry); 2 bar tilt (carry) |
| fast | 1098 | tipped | carry | 1911 | 1911 | 109 pitch of either robot, either way (carry); 105 lean of either robot (carry); 92 stance-foot slip of either robot (carry) |
| fast | 1104 | off_rack | retreat | 2694 | 2489 | 71 bar roll (lower) |
| fast | 1123 | no_set_down | lower | 2859 | 2859 | 229 bar roll (lower); 213 grip stretch, along the bar (lower); 202 bar tilt (lower) |
| fast | 1127 | off_rack | retreat | 2711 | 2506 | 82 bar roll (lower) |
| fast | 1150 | tipped | carry | 1906 | 1906 | 164 bar sideways drift from the lane (lift); 17 pitch of either robot, either way (carry); 16 lean of either robot (carry) |
| fast | 1151 | no_set_down | lower | 2846 | 2846 | 451 bar roll (lower); 148 one robot ahead of the other (lower) |
| fast | 1168 | fell | approach | 123 | - | not held: the grips were never engaged |
| fast | 1180 | tipped | carry | 1878 | 1878 | 70 pitch of either robot, either way (carry); 69 lean of either robot (carry); 66 stance-foot slip of either robot (carry) |
| fast | 1219 | no_set_down | lower | 2845 | 2845 | nothing tripped |
| fast | 1223 | off_rack | retreat | 2670 | 2476 | nothing tripped |
| fast | 1225 | tipped | carry | 1823 | 1823 | 26 pitch of either robot, either way (carry); 26 lean of either robot (carry); 19 stance-foot slip of either robot (carry) |
| fast | 1226 | off_rack | retreat | 2700 | 2491 | nothing tripped |
| fast | 1230 | off_rack | retreat | 2691 | 2483 | nothing tripped |
| fast | 1231 | tipped | carry | 2220 | 2220 | 247 bar height off the asked height (carry); 218 grip stretch, vertical (carry); 188 arm servo error (carry) |
| normal | 1301 | tipped | carry | 3113 | 3113 | 26 pitch of either robot, either way (carry); 26 lean of either robot (carry); 3 forward speed of either robot (carry) |
| normal | 1302 | no_set_down | lower | 4088 | 4088 | 270 one robot ahead of the other (lower); 143 bar tilt (lower); 125 bar heading (lower) |
| normal | 1309 | no_set_down | lower | 4095 | 4095 | 164 bar tilt (lower); 151 hand off the bar's centre line (lower); 144 bar heading (lower) |
| normal | 1314 | tipped | carry | 2785 | 2785 | 185 bar roll (carry); 162 pitch of either robot, either way (carry); 161 lean of either robot (carry) |
| normal | 1315 | no_set_down | lower | 4090 | 4090 | 443 bar roll (lower) |
| normal | 1316 | no_set_down | lower | 4093 | 4093 | 448 bar roll (lower) |

With 10.2 added, every run in that table except seed 1168 (which fell before the grips engaged, where the monitor has nothing to release) would have been stopped at the lift.

Whether releasing earlier would have kept the tipping robot on its feet is not known: at the 22 degree release it went down in 8 of 9 runs. This campaign only observed; it never released early.

## 11. Is the fast start representative?

For delivered runs, yes on the per-step numbers:

| quantity | step | unit | fast: median run max | normal: median run max | fast: p90 of run max | fast: max | normal: max | normal runs above the fast max | normal runs above the fast p90 | fast: median run median | normal: median run median |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pair_lean | seat | mdeg | 2436 | 2165 | 2808 | 3064 | 2789 | 0 | 0 | 1996 | 1789 |
| pair_lean | lift | mdeg | 8542 | 8499 | 9088 | 9373 | 9190 | 0 | 2 | 3780 | 3772 |
| pair_lean | lift_hold | mdeg | 3494 | 3265 | 5085 | 7786 | 6969 | 0 | 2 | 2620 | 2650 |
| pair_lean | carry_start | mdeg | 6014 | 6221 | 7041 | 10518 | 7462 | 0 | 6 | 3654 | 3405 |
| pair_lean | carry_walk | mdeg | 4870 | 4850 | 5404 | 8545 | 6070 | 0 | 2 | 3127 | 3133 |
| pair_lean | lower | mdeg | 2985 | 3155 | 3535 | 8658 | 3507 | 0 | 0 | 1790 | 1912 |
| az_raw | seat | mm/s2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| az_raw | lift | mm/s2 | 4046 | 4074 | 6045 | 7036 | 6273 | 0 | 3 | 46 | 46 |
| az_raw | lift_hold | mm/s2 | 1889 | 2086 | 3538 | 7036 | 5296 | 0 | 3 | 451 | 450 |
| az_raw | carry_start | mm/s2 | 3436 | 3140 | 4972 | 9214 | 5069 | 0 | 1 | 717 | 598 |
| az_raw | carry_walk | mm/s2 | 4308 | 4346 | 5018 | 5452 | 5114 | 0 | 1 | 1669 | 1704 |
| az_raw | lower | mm/s2 | 956 | 814 | 1567 | 8683 | 1435 | 0 | 0 | 18 | 20 |
| a_raw | seat | mm/s2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| a_raw | lift | mm/s2 | 4190 | 4078 | 6070 | 7055 | 6291 | 0 | 4 | 146 | 117 |
| a_raw | lift_hold | mm/s2 | 1940 | 2094 | 3546 | 7055 | 5298 | 0 | 3 | 627 | 616 |
| a_raw | carry_start | mm/s2 | 3899 | 3278 | 5785 | 12480 | 5341 | 0 | 0 | 897 | 744 |
| a_raw | carry_walk | mm/s2 | 4405 | 4456 | 5113 | 5759 | 5207 | 0 | 1 | 1827 | 1868 |
| a_raw | lower | mm/s2 | 1064 | 956 | 1797 | 10457 | 1493 | 0 | 0 | 30 | 30 |
| fsum_lp | lift | mN | 60698 | 60666 | 60905 | 61110 | 60912 | 0 | 1 | 13421 | 11088 |
| fsum_lp | lift_hold | mN | 6361 | 6859 | 12762 | 21373 | 16715 | 0 | 4 | 1921 | 1875 |
| fsum_lp | carry_start | mN | 10674 | 11128 | 13106 | 24167 | 12842 | 0 | 0 | 2681 | 2356 |
| fsum_lp | carry_walk | mN | 13440 | 13047 | 15268 | 19607 | 17396 | 0 | 2 | 6056 | 6362 |
| fsum_lp | lower | mN | 57742 | 59636 | 61144 | 68365 | 62459 | 0 | 5 | 5710 | 6542 |
| tilt | seat | mdeg | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| tilt | lift | mdeg | 1092 | 1183 | 1925 | 2916 | 2463 | 0 | 1 | 1 | 1 |
| tilt | lift_hold | mdeg | 892 | 1009 | 1385 | 1499 | 1295 | 0 | 0 | 538 | 714 |
| tilt | carry_start | mdeg | 1362 | 1408 | 2222 | 3045 | 2702 | 0 | 2 | 453 | 532 |
| tilt | carry_walk | mdeg | 1000 | 1046 | 1325 | 2263 | 1634 | 0 | 3 | 238 | 216 |
| tilt | lower | mdeg | 694 | 706 | 1080 | 3407 | 1040 | 0 | 0 | 0 | 0 |
| roll | seat | mdeg | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| roll | lift | mdeg | 419 | 364 | 732 | 1485 | 722 | 0 | 0 | 6 | 5 |
| roll | lift_hold | mdeg | 315 | 310 | 644 | 1219 | 673 | 0 | 1 | 267 | 242 |
| roll | carry_start | mdeg | 901 | 454 | 1693 | 2947 | 2409 | 0 | 3 | 265 | 242 |
| roll | carry_walk | mdeg | 413 | 403 | 747 | 1209 | 736 | 0 | 0 | 263 | 244 |
| roll | lower | mdeg | 315 | 254 | 656 | 6184 | 543 | 0 | 0 | 4 | 4 |
| bar_zerr | lift | dmm | 500 | 500 | 501 | 505 | 501 | 0 | 0 | 288 | 262 |
| bar_zerr | lift_hold | dmm | 353 | 279 | 454 | 505 | 476 | 0 | 1 | 282 | 234 |
| bar_zerr | carry_start | dmm | 448 | 314 | 613 | 703 | 657 | 0 | 2 | 262 | 146 |
| bar_zerr | carry_walk | dmm | 272 | 271 | 314 | 720 | 359 | 0 | 2 | 75 | 76 |
| bar_zerr | lower | dmm | 175 | 166 | 202 | 1077 | 197 | 0 | 0 | 150 | 150 |
| share_err | lift | e-4 | 1519 | 1618 | 2238 | 4315 | 2363 | 0 | 1 | 215 | 189 |
| share_err | lift_hold | e-4 | 697 | 630 | 769 | 797 | 773 | 0 | 1 | 190 | 234 |
| share_err | carry_start | e-4 | 955 | 930 | 1547 | 2478 | 1976 | 0 | 2 | 238 | 238 |
| share_err | carry_walk | e-4 | 1393 | 1158 | 1981 | 2379 | 2207 | 0 | 1 | 413 | 364 |
| share_err | lower | e-4 | 12880 | 14091 | 37208 | 69394 | 44639 | 0 | 1 | 484 | 314 |
| offw_max | seat | dmm | 845 | 853 | 882 | 944 | 891 | 0 | 1 | 38 | 36 |
| offw_max | lift | dmm | 229 | 234 | 314 | 600 | 511 | 0 | 1 | 97 | 96 |
| offw_max | lift_hold | dmm | 196 | 200 | 270 | 427 | 319 | 0 | 1 | 168 | 177 |
| offw_max | carry_start | dmm | 300 | 272 | 427 | 585 | 476 | 0 | 2 | 186 | 192 |
| offw_max | carry_walk | dmm | 273 | 272 | 330 | 522 | 418 | 0 | 1 | 132 | 132 |
| offw_max | lower | dmm | 165 | 156 | 222 | 766 | 221 | 0 | 0 | 95 | 91 |
| bar_y | seat | dmm | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| bar_y | lift | dmm | 389 | 364 | 499 | 729 | 830 | 1 | 1 | 0 | 0 |
| bar_y | lift_hold | dmm | 386 | 364 | 497 | 729 | 830 | 1 | 1 | 315 | 290 |
| bar_y | carry_start | dmm | 899 | 863 | 1060 | 1282 | 1124 | 0 | 1 | 369 | 474 |
| bar_y | carry_walk | dmm | 1408 | 1376 | 1470 | 1512 | 1469 | 0 | 0 | 929 | 908 |
| bar_y | lower | dmm | 1439 | 1409 | 1517 | 2031 | 1568 | 0 | 3 | 1434 | 1408 |
| yaw_0 | seat | mdeg | 5937 | 5588 | 6825 | 7177 | 6934 | 0 | 1 | 5537 | 5210 |
| yaw_0 | lift | mdeg | 6801 | 6522 | 7525 | 8012 | 8026 | 1 | 2 | 5953 | 5610 |
| yaw_0 | lift_hold | mdeg | 1595 | 1545 | 3495 | 6318 | 5183 | 0 | 3 | 515 | 732 |
| yaw_0 | carry_start | mdeg | 7682 | 7462 | 8745 | 9507 | 9185 | 0 | 1 | 2615 | 3036 |
| yaw_0 | carry_walk | mdeg | 7548 | 7182 | 8341 | 9237 | 8664 | 0 | 1 | 3525 | 3528 |
| yaw_0 | lower | mdeg | 3536 | 3570 | 4259 | 8362 | 4685 | 0 | 2 | 3077 | 3123 |
| lat_0 | seat | dmm | 110 | 68 | 154 | 182 | 155 | 0 | 1 | 93 | 56 |
| lat_0 | lift | dmm | 531 | 548 | 585 | 895 | 800 | 0 | 4 | 51 | 42 |
| lat_0 | lift_hold | dmm | 530 | 548 | 585 | 895 | 800 | 0 | 4 | 500 | 514 |
| lat_0 | carry_start | dmm | 871 | 887 | 1021 | 1199 | 1101 | 0 | 3 | 548 | 660 |
| lat_0 | carry_walk | dmm | 1412 | 1435 | 1449 | 1488 | 1463 | 0 | 2 | 994 | 996 |
| lat_0 | lower | dmm | 1336 | 1354 | 1416 | 1864 | 1466 | 0 | 1 | 1271 | 1280 |
| servo_err | seat | dmm | 845 | 853 | 882 | 944 | 891 | 0 | 1 | 37 | 36 |
| servo_err | lift | dmm | 555 | 520 | 638 | 1005 | 824 | 0 | 3 | 447 | 413 |
| servo_err | lift_hold | dmm | 527 | 477 | 623 | 842 | 646 | 0 | 2 | 495 | 456 |
| servo_err | carry_start | dmm | 813 | 656 | 1023 | 1145 | 1078 | 0 | 2 | 349 | 319 |
| servo_err | carry_walk | dmm | 318 | 330 | 415 | 869 | 456 | 0 | 2 | 111 | 104 |
| servo_err | lower | dmm | 301 | 298 | 355 | 1743 | 407 | 0 | 1 | 238 | 237 |

Of 75 rows, the normal start exceeded the largest fast-start value in 3 (bar_y in lift, bar_y in lift_hold, yaw_0 in lift), with 18 runs against 219.

On outcomes, perhaps not: 6 of 24 normal-start runs failed against 21 of 240 fast-start runs. If the start made no difference, drawing 6 or more of the 27 failures into 24 of 264 runs has a probability of 0.024. With 24 runs that is a warning, not a result. The fast start also has its own failure: its `approach` is rougher (largest lean in `approach` 20.2 degrees, median run 5.9, against 5.8 and 4.1 from the normal start), and the one fall before the grips was there.

## 12. The model's assumptions, one by one

| Assumption (`lean/README.md`) | Measured | Verdict |
|---|---|---|
| Quasi-static: the bar is not accelerating | 1.67 m/s2 on the typical walking tick, up to 5.45 walking, 7.04 in the lift hold, 9.21 at the start of the carry | False tick by tick. True of the run mean (within 0.14 N). |
| The hands carry the whole weight | Not while the rack carries part (lift and lower, by design); not on the 1 to 13 ticks the bar touches the pickup rack in 70 % of carries | False in those phases |
| Hand midpoints within some distance of 0.5 m | 10.1 to 29.4 mm off when the grips close (median 14.1); bound 1.84 N | Holds. Lean's 12 mm example is optimistic, its 50 mm example pessimistic. |
| Each robot loads its two hands equally | Differ by up to 33.1 N | False (the balance trim and the gait) |
| The split is even | Run mean within 1.3 % while walking; single ticks up to 23.8 % | True of the mean only |
| The arm servo has reached its targets | 49 mm off on the typical tick of the lift hold; shoulder on its clamp | False in the lift and the start of the carry |
| Lift check: clear, level, even for 30 ticks | 263 of 263 lifts, all 30 ticks, recomputed from the rows | Holds, and only for those 30 ticks |
| Roll small at the lift | At most 1.22 deg in the hold (`a` 0.0213 against 0.13) | Holds, factor 6 |
| The bar clears the rack | Underside at the posts below the rack top in 79 of 237 carries within 2.5 s of the check | False after the check |
| Lean below 22 deg | At most 10.52 deg with the grips engaged in delivered runs | Holds, factor 2 |
| Integrators within their limits | Never outside. Heading and lateral integrators on their limits for most of the carry | Holds as proven; says nothing about control quality |

## 13. What this cannot tell, and what I am unsure of

- **One platform.** Linux x86 on one CPU model. The README records an earlier version passing 8 of 8 on macOS; nothing here was run there.
- **Simulation only, this code only.** One physics engine and time step, one walking policy, one bar, one friction pair, one set of gains. The seed varies the initial joint angles and nothing else: no change in friction, mass, bar position, rack height or timing. The envelope is the envelope of that.
- **Sample size.** 237 delivered runs bound a per-run false-alarm rate only to about 1.3 % (with 95 % confidence, by the rule of three), not to zero. Thresholds at "largest seen plus 25 %" are not tail estimates. Failure classes have 7, 9 and 10 runs; lead-time ranges from so few are indicative.
- **The lift-duration band and the set-down limits were chosen after seeing the data.**
- **The rack contact is inferred**, from a force balance that closes to 0.5 mN elsewhere and from where the bar is on those ticks. I did not read the engine's contact list, and did not rule out the bar touching something else at that place.
- **The overshoot mechanism in section 9 is a reading of summaries**, not a trace. Seeds 1025 (`off_rack`), 1051 (`no_set_down`) and 1205 (delivered, with the overshoot) are good ones to trace; runs are reproducible.
- **Lead times are measured against what the code did**, not against a point of no return. They can be understated, never overstated: the record ladders they are read from are thinned to 2 % steps of the value, so the true crossing is at the reported tick or earlier.
- **Percentiles are per run**, then summarised across runs.
- **A monitor's own release was never tried.** Releasing changes what happens next; none of the "would have caught" numbers say the robot or the bar would have been saved.
- The job log cuts lines at 16384 characters. In the main sweep the `TAIL` lines of 24 failed runs were cut and are not used in any number here; the script now prints them in shorter lines.

## 14. Rerunning it

```bash
# one job: 24 carries from the fast start, one of them repeated unobserved
FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 JOB_ENV="SEEDS=fast:1000-1023 CHECK=fast:1005" \
  cloud/job.sh cloud/measure.sh sim gate carry tests

# tables from the saved logs (plain python3, no numpy, fine on the Mac)
python3 tests/measure_envelope.py analyse <log> [<log> ...] [--all]
```

A job of 24 carries takes four to six minutes on `cpu-upgrade`; a carry takes about 46 s of one core.

With `--all` the analysis also prints most of the 118 quantities by step (about 1060 table rows), which is where to look for anything not tabulated here.

Jobs (Hugging Face job ids). All numbers in this document come from the second sweep.

| What | Seeds | Job ids |
|---|---|---|
| First trial | 3 fast, 1 normal | 6b15fcb1dccc34da945bf00b |
| First sweep (same runs, earlier version of the script; used to confirm the runs repeat) | fast 1000-1239, normal 1300-1323 | 6b15fddbdccc34da945bf3ff, 6b15fddc5f905d9800637847, 6b15fddd5f905d980063784e, 6b15fdde5f905d9800637854, 6b15fddfdccc34da945bf410, 6b15fde05f905d9800637858, 6b15fde15f905d980063785a, 6b15fde25f905d9800637864, 6b15fde2dccc34da945bf42f, 6b15fde4dccc34da945bf435, 6b15fde55f905d9800637872 |
| Trial of the revised script | 6 fast, 2 normal | 6b16007ddccc34da945c0246 |
| **Second sweep (the numbers here)** | fast 1000-1239 in ten jobs, normal 1300-1323 in one | 6b16012adccc34da945c0483, 6b16012b5f905d98006387c1, 6b16012b5f905d98006387c5, 6b16012cdccc34da945c048e, 6b16012d5f905d98006387ca, 6b16012e5f905d98006387cc, 6b16012fdccc34da945c0492, 6b16012fdccc34da945c0494, 6b1601305f905d98006387d2, 6b1601315f905d98006387d6, 6b1601325f905d98006387d8 |
| Checks of the last changes to the script (shorter log lines). The third ran `tests/measure_envelope.py` as it is now, sha256 e8899e84a469d501; its 8 runs took the same decisions as in the second sweep | 6 fast, 2 normal, each | 6b1603ef5f905d9800638f55, 6b1604c75f905d98006391f0, 6b1606c9dccc34da945c15c0 |

Files added: `tests/measure_envelope.py`, `cloud/measure.sh`, this document.

## Appendix: the envelope, every quantity and step

| quantity | step | unit | median run max | p99 of run max | max over delivered runs | (SI) | seed of max | threshold | (SI) | margin over max | delivered runs over it | second-half runs over first-half threshold | normal-start runs over fast-start threshold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lean of either robot | lift | mdeg | 8540 | 9296 | 9373 | 9.37 deg | 1179 | 12000 | 12 deg | 28 % | 0 | 0 | 0 |
| lean of either robot | carry | mdeg | 6015 | 9270 | 10518 | 10.5 deg | 1058 | 14000 | 14 deg | 33 % | 0 | 0 | 0 |
| lean of either robot | lower | mdeg | 3000 | 8324 | 8658 | 8.66 deg | 1173 | 11000 | 11 deg | 27 % | 0 | 0 | 0 |
| pitch of either robot, either way | lift | mdeg | 7937 | 8709 | 8836 | 8.84 deg | 1130 | 12000 | 12 deg | 36 % | 0 | 0 | 0 |
| pitch of either robot, either way | carry | mdeg | 5749 | 8885 | 10162 | 10.2 deg | 1058 | 13000 | 13 deg | 28 % | 0 | 0 | 0 |
| pitch of either robot, either way | lower | mdeg | 2830 | 8289 | 8649 | 8.65 deg | 1173 | 11000 | 11 deg | 27 % | 0 | 0 | 0 |
| sideways lean of either robot | lift | mdeg | 3820 | 4106 | 4214 | 4.21 deg | 1188 | 5300 | 5.3 deg | 26 % | 0 | 0 | 0 |
| sideways lean of either robot | carry | mdeg | 3614 | 4424 | 4617 | 4.62 deg | 1057 | 5800 | 5.8 deg | 26 % | 0 | 0 | 0 |
| sideways lean of either robot | lower | mdeg | 1322 | 4724 | 5233 | 5.23 deg | 1070 | 6600 | 6.6 deg | 26 % | 0 | 0 | 0 |
| pitch rate of either robot | lift | mdeg/s | 22311 | 25579 | 26769 | 26.8 deg/s | 1160 | 34000 | 34 deg/s | 27 % | 0 | 0 | 0 |
| pitch rate of either robot | carry | mdeg/s | 19972 | 29676 | 32177 | 32.2 deg/s | 1130 | 41000 | 41 deg/s | 27 % | 0 | 0 | 0 |
| pitch rate of either robot | lower | mdeg/s | 5943 | 36045 | 37564 | 37.6 deg/s | 1070 | 47000 | 47 deg/s | 25 % | 0 | 0 | 0 |
| stance-foot slip of either robot | lift | mm/s | 420 | 507 | 523 | 0.523 m/s | 1163 | 660 | 0.66 m/s | 26 % | 0 | 0 | 0 |
| stance-foot slip of either robot | carry | mm/s | 544 | 815 | 848 | 0.848 m/s | 1130 | 1100 | 1.1 m/s | 30 % | 0 | 0 | 0 |
| stance-foot slip of either robot | lower | mm/s | 27 | 695 | 747 | 0.747 m/s | 1229 | 940 | 0.94 m/s | 26 % | 0 | 0 | 0 |
| forward speed of either robot | lift | mm/s | 163 | 188 | 194 | 0.194 m/s | 1147 | 250 | 0.25 m/s | 29 % | 0 | 0 | 0 |
| forward speed of either robot | carry | mm/s | 403 | 437 | 443 | 0.443 m/s | 1060 | 560 | 0.56 m/s | 26 % | 0 | 0 | 0 |
| forward speed of either robot | lower | mm/s | 41 | 231 | 247 | 0.247 m/s | 1236 | 310 | 0.31 m/s | 26 % | 0 | 0 | 0 |
| heading of either robot | lift | mdeg | 7169 | 8006 | 8098 | 8.1 deg | 1304 | 11000 | 11 deg | 36 % | 0 | 0 | 0 |
| heading of either robot | carry | mdeg | 8018 | 9860 | 10307 | 10.3 deg | 1113 | 13000 | 13 deg | 26 % | 0 | 0 | 0 |
| heading of either robot | lower | mdeg | 3545 | 8062 | 8362 | 8.36 deg | 1092 | 11000 | 11 deg | 32 % | 0 | 0 | 0 |
| lateral error of either robot | lift | dmm | 558 | 876 | 960 | 96 mm | 1318 | 1200 | 120 mm | 25 % | 0 | 0 | 0 |
| lateral error of either robot | carry | dmm | 1446 | 1598 | 1651 | 165 mm | 1216 | 2100 | 210 mm | 27 % | 0 | 0 | 0 |
| lateral error of either robot | lower | dmm | 1362 | 1832 | 1864 | 186 mm | 1045 | 2400 | 240 mm | 29 % | 0 | 0 | 0 |
| one robot ahead of the other | lift | dmm | 194 | 725 | 813 | 81.3 mm | 1131 | 1100 | 110 mm | 35 % | 0 | 0 | 0 |
| one robot ahead of the other | carry | dmm | 313 | 717 | 823 | 82.3 mm | 1163 | 1100 | 110 mm | 34 % | 0 | 0 | 0 |
| one robot ahead of the other | lower | dmm | 123 | 614 | 717 | 71.7 mm | 1070 | 900 | 90 mm | 26 % | 0 | 0 | 0 |
| bar ahead of the pair's reach | lift | dmm | 552 | 632 | 662 | 66.2 mm | 1057 | 830 | 83 mm | 25 % | 0 | 0 | 0 |
| bar ahead of the pair's reach | carry | dmm | 564 | 666 | 697 | 69.7 mm | 1029 | 880 | 88 mm | 26 % | 0 | 0 | 0 |
| bar ahead of the pair's reach | lower | dmm | 443 | 703 | 808 | 80.8 mm | 1173 | 1100 | 110 mm | 36 % | 0 | 0 | 0 |
| bar vertical acceleration, raw | lift | mm/s2 | 4046 | 6699 | 7036 | 7.04 m/s2 | 1236 | 8800 | 8.8 m/s2 | 25 % | 0 | 0 | 0 |
| bar vertical acceleration, raw | carry | mm/s2 | 4541 | 6865 | 9214 | 9.21 m/s2 | 1052 | 12000 | 12 m/s2 | 30 % | 0 | 0 | 0 |
| bar vertical acceleration, raw | lower | mm/s2 | 945 | 6430 | 8683 | 8.68 m/s2 | 1236 | 11000 | 11 m/s2 | 27 % | 0 | 1 | 0 |
| bar acceleration magnitude, raw | lift | mm/s2 | 4190 | 6715 | 7055 | 7.05 m/s2 | 1236 | 8900 | 8.9 m/s2 | 26 % | 0 | 0 | 0 |
| bar acceleration magnitude, raw | carry | mm/s2 | 4873 | 8231 | 12480 | 12.5 m/s2 | 1052 | 16000 | 16 m/s2 | 28 % | 0 | 0 | 0 |
| bar acceleration magnitude, raw | lower | mm/s2 | 1062 | 7325 | 10457 | 10.5 m/s2 | 1236 | 14000 | 14 m/s2 | 34 % | 0 | 1 | 0 |
| bar vertical acceleration, low-passed | lift | mm/s2 | 2267 | 3593 | 3842 | 3.84 m/s2 | 1214 | 4900 | 4.9 m/s2 | 28 % | 0 | 0 | 0 |
| bar vertical acceleration, low-passed | carry | mm/s2 | 2296 | 3275 | 4032 | 4.03 m/s2 | 1014 | 5100 | 5.1 m/s2 | 26 % | 0 | 0 | 0 |
| bar vertical acceleration, low-passed | lower | mm/s2 | 367 | 2268 | 3099 | 3.1 m/s2 | 1236 | 3900 | 3.9 m/s2 | 26 % | 0 | 1 | 0 |
| bar acceleration magnitude, low-passed | lift | mm/s2 | 2269 | 3595 | 3846 | 3.85 m/s2 | 1214 | 4900 | 4.9 m/s2 | 27 % | 0 | 0 | 0 |
| bar acceleration magnitude, low-passed | carry | mm/s2 | 2376 | 3385 | 4533 | 4.53 m/s2 | 1052 | 5700 | 5.7 m/s2 | 26 % | 0 | 0 | 0 |
| bar acceleration magnitude, low-passed | lower | mm/s2 | 408 | 2518 | 3646 | 3.65 m/s2 | 1236 | 4600 | 4.6 m/s2 | 26 % | 0 | 2 | 0 |
| hand force sum minus weight, low-passed | carry | mN | 13622 | 19601 | 24167 | 24.2 N | 1014 | 31000 | 31 N | 28 % | 0 | 0 | 0 |
| share of the load off one half | carry | e-4 | 1401 | 2318 | 2478 | 24.8 % | 1113 | 3100 | 31 % | 25 % | 0 | 0 | 0 |
| bar tilt | lift | mdeg | 1098 | 2460 | 2916 | 2.92 deg | 1046 | 3700 | 3.7 deg | 27 % | 0 | 0 | 0 |
| bar tilt | carry | mdeg | 1401 | 2701 | 3045 | 3.04 deg | 1130 | 3900 | 3.9 deg | 28 % | 0 | 0 | 0 |
| bar tilt | lower | mdeg | 694 | 2859 | 3407 | 3.41 deg | 1070 | 4300 | 4.3 deg | 26 % | 0 | 0 | 0 |
| bar roll | lift | mdeg | 410 | 1110 | 1485 | 1.49 deg | 1163 | 1900 | 1.9 deg | 28 % | 0 | 0 | 0 |
| bar roll | carry | mdeg | 859 | 2470 | 2947 | 2.95 deg | 1130 | 3700 | 3.7 deg | 26 % | 0 | 0 | 0 |
| bar roll | lower | mdeg | 309 | 4542 | 6184 | 6.18 deg | 1236 | 7800 | 7.8 deg | 26 % | 0 | 0 | 0 |
| bar roll rate | lift | mdeg/s | 15434 | 94541 | 109074 | 109 deg/s | 1163 | 140000 | 140 deg/s | 28 % | 0 | 0 | 0 |
| bar roll rate | carry | mdeg/s | 36607 | 249189 | 293793 | 294 deg/s | 1201 | 370000 | 370 deg/s | 26 % | 0 | 0 | 0 |
| bar roll rate | lower | mdeg/s | 14373 | 164705 | 257234 | 257 deg/s | 1205 | 330000 | 330 deg/s | 28 % | 0 | 3 | 0 |
| bar heading | lift | mdeg | 1174 | 3067 | 3462 | 3.46 deg | 1318 | 4400 | 4.4 deg | 27 % | 0 | 0 | 0 |
| bar heading | carry | mdeg | 1960 | 3961 | 4458 | 4.46 deg | 1163 | 5600 | 5.6 deg | 26 % | 0 | 0 | 0 |
| bar heading | lower | mdeg | 664 | 3735 | 5169 | 5.17 deg | 1070 | 6500 | 6.5 deg | 26 % | 0 | 0 | 0 |
| bar height off the asked height | lift | dmm | 500 | 502 | 505 | 50.5 mm | 1029 | 640 | 64 mm | 27 % | 0 | 0 | 0 |
| bar height off the asked height | carry | dmm | 444 | 695 | 720 | 72 mm | 1058 | 900 | 90 mm | 25 % | 0 | 0 | 0 |
| bar height off the asked height | lower | dmm | 174 | 938 | 1077 | 108 mm | 1070 | 1400 | 140 mm | 30 % | 0 | 0 | 0 |
| bar sideways drift from the lane | lift | dmm | 387 | 675 | 830 | 83 mm | 1318 | 1100 | 110 mm | 33 % | 0 | 0 | 0 |
| bar sideways drift from the lane | carry | dmm | 1406 | 1506 | 1512 | 151 mm | 1236 | 1900 | 190 mm | 26 % | 0 | 0 | 0 |
| bar sideways drift from the lane | lower | dmm | 1437 | 2016 | 2031 | 203 mm | 1173 | 2600 | 260 mm | 28 % | 0 | 0 | 0 |
| bar past the far rack (centre) | lower | dmm | 203 | 1478 | 1561 | 156 mm | 1070 | 2000 | 200 mm | 28 % | 0 | 0 | 0 |
| bar centre line off the rack at the posts | lift | dmm | 458 | 1161 | 1430 | 143 mm | 1046 | 1800 | 180 mm | 26 % | 0 | 0 | 0 |
| bar centre line off the rack at the posts | lower | dmm | 285 | 1856 | 2433 | 243 mm | 1070 | 3100 | 310 mm | 27 % | 0 | 0 | 0 |
| hand off the bar's centre line | lift | dmm | 231 | 421 | 600 | 60 mm | 1046 | 750 | 75 mm | 25 % | 0 | 0 | 0 |
| hand off the bar's centre line | carry | dmm | 311 | 513 | 585 | 58.5 mm | 1111 | 740 | 74 mm | 26 % | 0 | 0 | 0 |
| hand off the bar's centre line | lower | dmm | 164 | 529 | 766 | 76.6 mm | 1070 | 960 | 96 mm | 25 % | 0 | 0 | 0 |
| grip stretch, fore-aft | lift | dmm | 112 | 156 | 173 | 17.3 mm | 1069 | 220 | 22 mm | 27 % | 0 | 0 | 0 |
| grip stretch, fore-aft | carry | dmm | 152 | 205 | 223 | 22.3 mm | 1111 | 280 | 28 mm | 26 % | 0 | 0 | 0 |
| grip stretch, fore-aft | lower | dmm | 91 | 255 | 289 | 28.9 mm | 1229 | 370 | 37 mm | 28 % | 0 | 0 | 0 |
| grip stretch, along the bar | lift | dmm | 409 | 574 | 608 | 60.8 mm | 1047 | 760 | 76 mm | 25 % | 0 | 0 | 0 |
| grip stretch, along the bar | carry | dmm | 360 | 506 | 593 | 59.3 mm | 1313 | 750 | 75 mm | 26 % | 0 | 0 | 0 |
| grip stretch, along the bar | lower | dmm | 280 | 498 | 579 | 57.9 mm | 1092 | 730 | 73 mm | 26 % | 0 | 0 | 0 |
| grip stretch, vertical | lift | dmm | 115 | 131 | 142 | 14.2 mm | 1113 | 180 | 18 mm | 27 % | 0 | 0 | 0 |
| grip stretch, vertical | carry | dmm | 128 | 156 | 157 | 15.7 mm | 1058 | 200 | 20 mm | 27 % | 0 | 0 | 0 |
| grip stretch, vertical | lower | dmm | 92 | 150 | 153 | 15.3 mm | 1070 | 200 | 20 mm | 31 % | 0 | 0 | 0 |
| hand midpoint off the planned 0.5 m | lift | dmm | 313 | 465 | 487 | 48.7 mm | 1318 | 610 | 61 mm | 25 % | 0 | 0 | 0 |
| hand midpoint off the planned 0.5 m | carry | dmm | 337 | 544 | 617 | 61.7 mm | 1058 | 780 | 78 mm | 26 % | 0 | 0 | 0 |
| hand midpoint off the planned 0.5 m | lower | dmm | 234 | 393 | 474 | 47.4 mm | 1092 | 600 | 60 mm | 27 % | 0 | 0 | 0 |
| arm servo error | lift | dmm | 552 | 836 | 1005 | 100 mm | 1046 | 1300 | 130 mm | 29 % | 0 | 0 | 0 |
| arm servo error | carry | dmm | 813 | 1105 | 1145 | 114 mm | 1130 | 1500 | 150 mm | 31 % | 0 | 0 | 0 |
| arm servo error | lower | dmm | 301 | 1421 | 1743 | 174 mm | 1070 | 2200 | 220 mm | 26 % | 0 | 0 | 0 |
