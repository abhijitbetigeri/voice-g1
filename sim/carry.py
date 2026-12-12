"""The two-robot carry: pick the cargo beam off its rack, carry it, set it on the far rack.

What is learned and what is scripted, so nobody is misled:

  * Legs and balance are the walking policy throughout, including while it bears the load.
  * The ARMS are scripted. Each hand is servoed (shoulder pitch and elbow, through the arm's
    own Jacobian) to a target point: under the bar, onto the bar, up to carry height, down
    again. Over the pickup rack the wrists also tip the hands, to keep the bar's height as
    the trunk rocks. The policy has no manipulation skill.
  * The GRIP is a spring between each hand's grasp point and the beam (see g1sim.py). The
    fingers close around the bar, but they are for show: they do not hold it.
  * Where to stand, when to lift and how fast to walk is this state machine, written by hand.

The beam is held IN THE HANDS: palms up, the bar seated in each palm in front of the wrist,
carried at belly height. The load is balanced: each hand's share of the weight is measured
and load is shifted between each robot's own two hands until each robot carries half.

Lift before moving: the robots do not take a step with the bar until it has been clear of
the rack, level (along its length, and not rolled about it) and evenly loaded for a moment.
If that does not happen, the carry is off.

Let go only on the rack: the hands open on the bar only after it has been down at its
resting height, out of the hands' load, near the far rack's line and not rolled, for a
moment. A bar that is down beside the rack is held, and if that lasts the carry is off.

Phases: approach -> ready -> reach -> seat -> grip -> lift -> carry -> lower -> let_go ->
retreat -> done. If a carrier starts to tip, both let go and the task ends.

Which phase comes next is not decided in this file, and neither is any comparison with a
threshold. Every tick the task MEASURES (how far the bar is above where it rested, how far
each robot leans, how many ticks it has been in the step, ...), rounds each measurement to
a whole number of tenths of a millimetre, millidegrees, millinewtons or ticks, and asks the
raw table that `bend carry/steps.bend raw` prints (loaded by sim/steps.py): the guard
before anything moves, then the phase's own question after the arms and legs have been
commanded for the tick. It does what the answer says: stay, go on, engage or release the
grips, or call the carry off. The comparisons, the thresholds and the rules are in
carry/steps.bend, stated in LAWS.bend and proven in PROOF.bend.

What this file still does, unproven: it measures, it rounds (down for a reading the table
tests with "less than", up for one it tests with "more than"; `down` and `up` in
sim/steps.py), and it counts ticks: the step's clock `n` and the two hold counters, which
count the ticks in a row on which the table's `lift_check` / `lower_check` said yes. In
`seat` it also keeps the hand readings of the last 3 s and asks "are the hands on the bar"
with the worst of them (SEAT_SETTLE below says why).

The guard is the watch (a robot down, or a carrier tipping past 22 degrees while the grips
hold the bar) and, while the grips hold the bar in lift, carry and lower, the monitor: six
measured quantities against the envelope the Lean model assumes (sim/monitor.py measures
them, carry/steps.bend holds the limits). A carry that leaves the envelope is called off
with the grips released, and the answer names what broke.
"""

from __future__ import annotations

import math

import numpy as np

from .g1sim import (
    ARM_JOINTS,
    BEAM_HZ,
    DROP_X,
    ELBOWS,
    FINGERS_DISTAL,
    FINGERS_PROXIMAL,
    PICK_X,
    RACK_TOP,
    SHOULDER_PITCH,
    THUMB_1,
    THUMB_2,
    UP,
    WRIST_ROLL,
    quat_rotate,
)
from . import carry_math as cm

# The numbers the lift check, the load balance and the position hold are computed with live
# in carry_math.py, next to the functions that use them, so that one script can write them
# into the Lean proofs. They are still this module's constants by these names.
from .carry_math import BALANCE_GAIN, BALANCED, HOLD_S, LEVEL, LIFT_CLEAR, ROLL, TRIM_MAX  # noqa: F401
from .monitor import Monitor
from .steps import DMM, DMRAD, GUARDED, MDEG, MN, SHARE, Steps, Verdict, down, up

STEPS = Steps()  # the decision table, computed once by Bend when this module is first imported

# What to say when the table calls a carry off, by its reason. (A robot that went down or
# tipped is named in the sentence, so those two are written where they happen.)
CALLED_OFF = {
    "no_line_up": "The robots could not line up at the beam. The carry is off.",
    "not_square": "The robots could not stand squarely at the beam. The carry is off.",
    "no_seat": "The robots could not get their hands onto the bar. The carry is off.",
    "not_clear": "The bar was not lifted properly: it did not come clear of the rack. The carry is off.",
    "not_level": "The bar was not lifted properly: it would not sit level. The carry is off.",
    "not_even": "The bar was not lifted properly: the load would not balance between the two robots. The carry is off.",
    "too_slow": "The carry took too long and was called off; the beam was dropped.",
    "no_set_down": "The robots could not set the bar down on the far rack. They let it go where they stood.",
    "off_rack": "The beam did not stay on the far rack.",
}
# What to say when lower runs out of time with the bar down and out of the hands' load, but
# not on the far rack (too far from it fore-aft, or rolled): the table's answer is the same
# "no_set_down", and which of the two sentences is said is read off the table's own check.
NOT_ON_RACK = "The bar came down but not squarely on the far rack, so the robots kept hold of it. Time ran out and they let it go where they stood. The carry is off."
NO_ANSWER = "The carry's step table had no answer, so the carry was called off and the bar let go."
# What to say when the monitor calls a carry off, by the assumption that broke.
OUTSIDE = {
    "lean": "A carrier was leaning further than a safe carry allows, so both let go. The carry is off.",
    "hand": "A hand came too far off the bar, so both let go. The carry is off.",
    "tilt": "The bar tilted further than a safe carry allows, so both let go. The carry is off.",
    "pitch_rate": "A carrier was pitching over too fast, so both let go. The carry is off.",
    "slip": "A carrier's foot was sliding, so both let go. The carry is off.",
    "roll": "The bar rolled in the hands further than a safe carry allows, so both let go. The carry is off.",
}


def steps_problem() -> str:
    """Why a carry cannot be started ("" if it can): without its table every step would be refused."""
    return STEPS.problem


STAGE_BACK = 1.0  # line up this far behind the beam first
X_REACH = 0.27  # the hands hold the bar this far ahead of the pelvis. (0.23 is out of reach: the hands could not seat.)
EASE_FROM, EASE_TO = math.radians(4.0), math.radians(9.0)  # forward lean at which the pair slows, and stops, to let a robot recover
SPACING = 0.5  # each robot stands this far to one side of the beam's centre
UNDER = 0.075  # grasp points this far below the bar's centre while stepping in under it
# LIFT_CLEAR = 0.05: carry the bar this far above where it rested (carry_math.py)
PALM_ROLL = 1.4  # rad of wrist roll that turns the palms up (left -, right +)
CARRY_SPEED = 0.3
STEP_BACK = 0.45
# The end of the walk is planned on where the bar actually rides: `ride` is how far ahead of
# the pair (the mean of the two pelvises) the bar's centre is, low-passed over RIDE_S, and the
# walk ends where that puts the bar over the far rack. It replaces the plan made once at the
# lift from RIDE_FROM_S into the walk, when the pace has been steady for a while. See the
# carry step for what was measured and what this replaced.
RIDE_S = 1.0
RIDE_FROM_S = 4.0

# ---- the thresholds, as this file states them: metres, radians, degrees, newtons, seconds.
#
# Nothing below is compared with anything here. The numbers that decide are the whole
# numbers in carry/steps.bend (`APPROACH_FORE` there is 1200 tenths of a millimetre), and
# tools/check_thresholds.py fails the proof check if one of them is not the number written
# here in its unit. A time is the limit the step's clock must pass; the clock adds 0.02 s a
# tick in floats, and the tick on which it first passes each limit is what Bend holds (for
# 7 s that is the 351st tick, for 0.7 s the 35th; the check replays the clock).
APPROACH_FORE, APPROACH_SIDE, APPROACH_YAW = 0.12, 0.08, 0.12  # m, m, rad: lined up on the staging line within these
APPROACH_LATE_S = 45.0
READY_TURNED_S, READY_HANDS, READY_LATE_S = 1.4, 0.02, 4.0  # s; m: the hands this close to their place under the bar; s
REACH_FORE, REACH_SIDE, REACH_YAW = 0.04, 0.02, 0.05  # m, m, rad: standing in place to reach the bar within these
REACH_LATE_S = 14.0
OFF_LINE = 0.05  # m: a robot further than this off its line after stepping in calls the carry off
SEAT_HANDS = 0.012  # m: every hand this close to the bar's centre line
SEAT_SIDE = 0.012  # m: ... and each robot's hands this close to centred on its slot
SEAT_SQUARE_DEG = 2.5  # degrees: ... and both robots facing the bar this squarely before they take hold of it
SEAT_MIN_S, SEAT_LATE_S = 0.5, 7.0
SEAT_FAR = 0.035  # m: a hand further than this from the bar's centre line is off the bar
GRIP_CLOSED_S = 0.7
LIFT_LATE_S = 10.0  # the lift check's own numbers are in carry_math.py (see below)
CARRY_LEFT, CARRY_BAR = 0.0001, 0.03  # m: this much of the planned walk left at most; the bar this close to the far rack
CARRY_MIN_S, CARRY_LATE_S = 2.0, 60.0
LOWER_UP, LOWER_LOAD = 0.012, 8.0  # m above its resting height; N in the hands: under both, the rack has the bar
# ... if it is ON the rack: its centre less than LOWER_BAR from the far rack fore-aft, either
# way, and its section turned less than LOWER_ROLL_DEG about its long axis. Without these the
# set-down check passed on a bar lying 71 to 88 mm past the rack on a post's edge, rolled 6.9
# to 9.9 degrees, and the hands opened on it (4 of 152 carries; the posts reach 60 mm either
# side of the rack's line). Where the limits come from is written at the lower step.
LOWER_BAR, LOWER_ROLL_DEG = 0.03, 2.0  # m; degrees
LOWER_REST_S, LOWER_LATE_S = 0.3, 12.0
LETGO_OPENED_S, LETGO_AWAY_S = 0.45, 1.5
RETREAT_AHEAD = 0.08  # m: stepped back to within this of the mark
RETREAT_MIN_S, RETREAT_LATE_S = 2.3, 7.0
# (the bar counts as on the far rack within POST_H + BEAM_HX of it fore-aft, with its centre above the rack top)
TIP_DEG = 22.0  # degrees: a carrier leaning further than this lets go

# The monitor's envelope (carry/steps.bend `MON_...`), per step lift, carry, lower: the largest
# value any of 308 delivered carries reached in that step, times 1.25, rounded up to two digits
# (312 carries on this code, 2026-12-12; the four that did not deliver were called off by the
# monitor and, rerun with it muted, each ended with a carrier past 22 degrees). Whole numbers
# in the monitor's units. A reading over its limit calls the carry off. The limits before the
# pickup-rack, standing-square and set-down fixes (237 carries, 2026-12-06) were: lean 12000,
# 14000, 11000; hand 750, 740, 960; tilt 3700, 3900, 4300; rate 34000, 41000, 47000; slip 660,
# 1100, 940; roll 3700.
ENV_LEAN_LIFT, ENV_LEAN_CARRY, ENV_LEAN_LOWER = 9900, 15000, 5200  # millidegrees: lean of either robot
ENV_HAND_LIFT, ENV_HAND_CARRY, ENV_HAND_LOWER = 420, 860, 340  # tenths of a mm: worst hand off the bar's centre line
ENV_TILT_LIFT, ENV_TILT_CARRY, ENV_TILT_LOWER = 2700, 3300, 1900  # millidegrees: the bar's long axis from level
ENV_RATE_LIFT, ENV_RATE_CARRY, ENV_RATE_LOWER = 31000, 41000, 18000  # millidegrees a second: either robot's pitch rate
ENV_SLIP_LIFT, ENV_SLIP_CARRY, ENV_SLIP_LOWER = 590, 1100, 110  # mm a second: either robot's standing-foot slide
ENV_ROLL_CARRY = 3200  # millidegrees: the bar's roll about its long axis, in the carry only
# Measured in the same campaign and NOT enforced by anything (lean/README.md says why): the
# largest vertical acceleration of the bar while walking, and the largest distance of a
# robot's hand midpoint, along the bar, from the planned 0.5 m. lean/ states what follows.
MEASURED_ACC_WALK = 6071  # mm/s^2
MEASURED_MID_CARRY = 441  # tenths of a mm

# The lift check's numbers are in carry_math.py:
#   BALANCED = 0.08: each robot must carry 50% +/- this much of the weight before they move
#   LEVEL = math.radians(1.5): the bar's long axis this close to level
#   ROLL = math.radians(2.0): ... and its section turned less than this about that axis.
#     Measured on ten runs before the limit existed: at most 0.72 degrees during the lift.
#   HOLD_S = 0.6: ... and the bar must stay lifted, level and balanced this long

SERVO_GAIN, SERVO_RATE = 2.0, 0.5  # 1/s, rad/s. Gentle: the arm joints are soft and lag their targets
# The same gains are used while walking. Tried and rejected: holding the arms nearly rigid to
# the body while walking (gain 0.3). All eight test seeds fell. Two robots step out of phase,
# and it is the arms actively holding the bar's height that keeps each one's bobbing from
# reaching the other through the stiff vertical grip.
WALK_SERVO_GAIN, WALK_SERVO_RATE = SERVO_GAIN, SERVO_RATE
# BALANCE_GAIN, TRIM_MAX = 0.15, 0.015: m/s per unit of share error; m (carry_math.py)

# ---- leaving the pickup rack: the first stretch of the carry.
#
# Motion only. None of these is a threshold of the step table, and nothing below is compared
# with a reading to decide a step, a grip or a release.
#
# What was wrong (cloud, Linux x86, tests/trace_rack.py; seeds 2000-2119 from the fast start
# unless another set is named). The lift check passed with the bar a median 83 mm above where
# it rested, and within the next 1.6 s, the bar still over the posts, its centre came down to
# a median 8 mm. The rack pushed back on it in 94 of 120 carries, with up to 43 N, and its
# underside was at or below the post tops in 30. The check was not at fault; the hands'
# height was, three ways at once:
#   1. Setting off, each robot's trunk swings forward. It stands leaning back against the
#      load, more so while it steps back to its mark, which it usually is doing when the
#      check passes (pelvis -1.4 to -5.3 degrees in the traced runs), and it walks off
#      leaning forward (+3.7 to +6.5): 6.7 and 6.1 degrees of pelvis pitch on the median run
#      for the two robots, and the waist adds its own. The hands are a quarter of a metre
#      out in front, so they come down with it: 41 to 80 mm in 0.4 to 0.7 s in three traced
#      runs, about 100 mm/s.
#   2. The arm servo cannot follow that. At 2 /s it trails by speed / gain, about 50 mm, and
#      the soft arm joints lag their own targets (the elbow runs 0.1 rad behind a target
#      moving at the rate limit and settles 0.2 rad below it under the load). The low point
#      was the asked height minus about 50 mm whatever height the bar came from: asked
#      80 mm, a bar that started at 87 mm came down to 24 mm and one lifted to 105 mm first
#      came down to 28 mm.
#   3. The asked height was 50 mm, and at the check the bar stood a median 33 mm ABOVE it:
#      in the lift the robots end up 2 to 3 cm ahead of where they stood to reach, the
#      hands are pulled in to stay over the rack and the shoulder sits on its clamp (on the
#      median run for 28 to 30 of the hold's 30 ticks), so the servo cannot bring the bar
#      down. The first tick of the carry frees it, because the hands' fore-aft target moves
#      out to the robot's own reach, and the servo then lowered the bar toward 50 mm, at
#      its rate limit, as the swing began (by the low point the hands were a median 65 mm
#      further ahead of the pelvis than at the check).
#   In the lifts that take long (over 165 ticks: 50 of the 120, 45 of them struck) the bar
#   has had time to come down to the asked 50 mm and the two robots are each somewhere in
#   their own slow rocking, so one end dips alone, in the first second or so, and the
#   post, 0.68 m outboard of that robot's hands, sees 1.7 times the dip.
#
# What is done about it, in the carry step only:
#   a. The wrists hold the hands' height against the trunk's rocking (`_wrists`). That is
#      the fix. The walking policy is not shown its wrists (g1sim.py), which is why it works
#      where the shoulder did not: see "tried" below.
#   b. Over the rack the bar is asked to ride at RIDE (80 mm), starting from where it is,
#      instead of being brought down to LIFT_CLEAR; the asked height eases back to
#      LIFT_CLEAR between LEFT_FROM and LEFT_TO past the rack. That is margin: 30 mm more.
#
# What it gives (the same seeds; before -> after):
#   fast start, 120 carries: struck the rack 94 -> 1 (seed 2071: 14 N on one tick, the
#     underside 1.4 mm up, 14 ticks after a check that had passed with 12 mm over a post);
#     lowest underside over the posts, median 0.5 -> 47 mm, tenth percentile -0.8 -> 22 mm;
#     under 10 mm: 115 -> 3; delivered 106 -> 108.
#   normal start, 24: struck 14 -> 0, lowest 11.9 mm, delivered 22 -> 22.
#   tests.test_scenarios, 8: struck 5 -> 0, lowest 30.4 mm, passed 6 -> 6.
#   It costs something: the worst hand's distance from the bar's centre line while walking
#   (tests/test_carry.py's 30 mm limit, the monitor's 74 mm) has a longer tail, 90th
#   percentile 42 -> 52 mm, largest in a delivered carry 63 -> 69 mm. A tipped wrist moves
#   the grasp point fore and aft as well as up and down.
#
# Tried, on seeds 2000-2023 (24 carries; the unchanged code delivers 23 and strikes the rack
# in 18; lowest underside over the posts: median 0.5 mm, worst -4.2 mm), on its own unless
# it says otherwise:
#   * (b) alone: 23 delivered, 7 struck, median 12.9 mm, worst 0.6 mm. The ones left are
#     the long lifts. Never asking higher than the bar is (no rise to RIDE): 8 struck. RIDE
#     0.09: median 19 mm, the same 7 struck, and the bar's peak is over the "carried at
#     hand height" limit of tests/test_carry.py in 6 carries or more.
#   * (a) alone: none struck, worst 7.7 mm, median 30 mm, 23 delivered. (a) and (b): none
#     struck, worst 21.3 mm, median 51 mm, 23 delivered. With (a) the bar's peak comes down
#     too (median 99 -> 91 mm above rest), since the wrists undo the rocking both ways.
#   * (a) undoing 0.7 of the turn: worst 6.1 mm. (a) straightening in half a second: worst
#     5.1 mm. (Both with the bar never asked higher than it is; that pair gives 19.0 mm.)
#   * Undoing the trunk's turn at the SHOULDER instead: with the pelvis' pitch, 23
#     delivered and 9 struck (median 11 mm); the same with (b), 18 delivered; with the
#     trunk's lean as `_wrists` measures it and (b), 10 delivered, 13 called off for pitch
#     rate, slip or lean 170 to 470 ticks into the walk. The policy sees its shoulders and
#     elbows, and arms that move against its own rocking upset its gait. Do not put a fast
#     correction on a joint the policy is shown.
#   * With (b), the wrists closing a loop on the height error itself (5 /s) instead of
#     following the trunk: 33 of 37 delivered and 4 struck (seeds 2000-2023 and 13 long
#     lifts). That loop AND (a): 0 of 37 delivered; the bar tilts and rolls until the
#     monitor lets go. Do not add it.
#   * With (b), a stiffer servo over the rack (three times the gain on the height error): 23
#     delivered, 8 struck. The 0.5 rad/s rate limit and the joints' own lag bind first.
#   * With (b), scaling the two joint steps together when the rate limit binds, so that the
#     hand keeps its direction: it changes the lift as well; 19 delivered.
#   * With (b), not setting off until the bar is up at the asked height (2 s at most): 23
#     delivered, 9 struck. The robots rock while they wait.
#   * With (b), keeping the hands' reach where it was at the check and easing it out to
#     X_REACH: 22 delivered, 7 struck. Starting each robot's walk from where it stands
#     instead of walking it back to its mark first: 21 delivered, 7 struck. Both: 19.
#   * With (b), keeping the position hold's integrals through the check instead of clearing
#     them: 20 delivered. The clean start of the walk is needed.
#   * With (b), each robot giving way toward the other's hand height to keep the bar level:
#     23 delivered, 8 struck. Too slow, like every correction through shoulder and elbow.
#   * With (b), setting off more slowly (the pace ramp over 5 s, or a third of the pace over
#     the rack): 23 and 24 delivered, 7 struck. The swing is as large, only later.
#   * Lifting higher before the check (asked 65 or 80 mm in the lift, the check unchanged):
#     20 and 21 delivered, 7 struck, the bar peaks at up to 150 mm. A higher start is a
#     longer fall; see 2 above.
#
# What is left: a lift check that passes with the bar low and swinging through level. It
# asks for the centre 38 mm up and the long axis within 1.5 degrees, which is 31 mm at a
# post, so it can pass with a few millimetres over one post (during its 0.6 s hold the
# underside was down to 12 mm in seed 2071 and 9 mm in seed 2082), and nothing done after
# the check can make that up in a quarter of a second. Three of the 152
# carries came within 10 mm, each within 17 ticks of a check that had passed with 12 to
# 32 mm over a post. It is a matter for the check (carry/steps.bend), not for the hands.
RIDE = 0.08  # m above where the bar rested: the height asked for while the bar is over the pickup rack
RIDE_SPEED = 0.04  # m/s: the asked height moves no faster than this (the lift's own speed)
LEFT_FROM, LEFT_TO = 0.15, 0.75  # m past the pickup rack (the bar is off the posts at 0.09): (a) and (b) ease out between these
WRIST_YAW = (WRIST_ROLL[0] + 2, WRIST_ROLL[1] + 2)  # (left, right) in the policy's joint order: roll, pitch, yaw
WRIST_MAX = 0.7  # rad either way. The most asked for in 152 carries: 0.65; the median carry's largest: 0.36
WRIST_STRAIGHT_S = 1.0  # s: the wrists drift back to straight with this time constant
WRIST_LEVER_MIN = 0.03  # m of height per radian: with less than this the wrist is left alone


# ---- standing square at the pickup rack ------------------------------------------------------
#
# The robots have to stand square to the bar (2.5 degrees) with their hands centred on their
# slots (12 mm) before the grips close: that is the seat step's own test (carry/steps.bend).
# Until this was written it never passed. Measured on the code before (cloud, Linux x86,
# tests/square_probe.py, 152 carries: seeds 2000-2119 from the fast start, 2300-2323 from the
# normal one, 2400-2407 in tests.test_scenarios): every robot stood turned 4.6 to 7.5 degrees
# to its LEFT when the grips engaged, both robots the same way; the heading integral was on
# its limit in every run; seat ran out its 7 s in 152 of 152 and reach its 14 s in 140.
#
# Why (open-loop runs of the same probe on seeds 2000, 2001 and 2300, and traces):
#
#   * With its arms scripted the walking policy is a one-sided actuator.
#     STANDING, it does not take a step for what a position hold asks of it. Turning: between
#     -0.45 and +0.15 rad/s it turns at under 0.03 rad/s (settled readings; one of 0.044), at
#     -0.6 at 0.09 or less; it turns left at 0.17 to 0.47 rad/s for +0.2 to +0.3, and right
#     (0.17 to 0.24 rad/s) only from -0.7. Sideways, to its right: 1 mm/s for -0.1 m/s, 10
#     to 15 for -0.2, 134 to 146 for -0.3; to its left it follows from +0.1. Forward: nothing
#     for +0.05, 18 to 43 mm/s for +0.1. What a sideways command does do to a standing robot
#     is lean its pelvis that way (13 mm for -0.10 to -0.145 m/s, feet where they were).
#     STEPPING in at 0.2 m/s it turns left unless it is asked for about -0.4 rad/s, and
#     drifts left unless asked for about -0.09 m/s. With its own arms the turn bias is small
#     and the other way (about -0.07 rad/s on a zero command).
#   * The heading integral was worth at most 1.5 x 0.2 = 0.3 rad/s, less than that bias, so
#     the proportional term made up the rest with 3 to 5 degrees of error while the robot
#     walked in. Once it stood, what it was asked for (-0.44 rad/s, -0.09 m/s, 0.04 m/s) was
#     all inside the range it stands still for: it stayed turned, and its feet crept another
#     degree to the left on the ice while the arms came up.
#   * In `ready`, as the scripted arms blend in, a standing robot swings 6 to 14 degrees to
#     its left in a second or two (three traced runs): the same bias, arriving with the pose.
#
# So a hold can only correct a robot while it is stepping: it has to ARRIVE square, and be
# gripped before it has crept far. What is done, a piece for each cause:
#
#   * KI_W is 3.0 (carry_math.py; it was 1.5): the heading integral is worth 0.6 rad/s, more
#     than the bias. The robots arrive within 1.9 degrees and creep to a median 1.5 by the
#     time the grips close. The same gain holds the heading while walking with the bar: a
#     median 1.0 degree there, where it was 3.5.
#   * SIDE_FF, from `ready` to `grip`: the sideways command starts from what the policy needs
#     to hold its line with these arms, times how far the arms are scripted. The sideways
#     integral only trims (it was on its limit when the grips closed in 89 and 100 of 152
#     runs for the two robots, and is in none now).
#   * Y_DEAD is 0.006 (carry_math.py; it was 0.012, the very limit of the seat test, so the
#     sideways error parked on the limit it had to pass).
#   * REACH_SETTLED and SEAT_SETTLE, below: a seat that passes by its test grips sooner than
#     one that runs out its clock, and the lift paid for it until these were added.
#
# What that gives, on the same 152 seeds (code before -> now): reach passes by its test in
# 12 -> 152, seat in 0 -> 148 (the other 4 run out the clock), both robots within 2.5
# degrees and 12 mm when the grips engage in 0 -> 149; heading then 4.6 to 7.5 -> -0.6 to
# 2.7 degrees (median 6.0 -> 1.5), hands off their slot up to 28 -> 10 mm; delivered 134 ->
# 144, and 148 with CARRY_SIDE_FF below. Reach and seat together take a median 11 s less.
#
# What it does not give. The heading integral is still on its limit when the grips engage
# in 65 and 62 of 152 runs: a robot standing 1.5 degrees to the left is outside the hold's
# 1.15 degree dead band and cannot turn right, so the integral winds until the command is on
# its -0.6 clip, where the policy stands still.
#
# Tried and rejected, on seeds 2000-2023 from the fast start unless said (the code before:
# 23 of 24 delivered, no seat passed by its test, heading at the grips a median 6.1 degrees):
#
#   * More integral limit alone (IW_LIMIT 0.3, 0.4): reach passed by its test in 24 of 24,
#     seat in none. The robots arrived at 1 degree and crept to 3 standing; hands 22 mm off.
#   * KI_W 3.0 alone: the same, 2.3 degrees and 23 mm at the grips.
#   * A turn feed-forward (as SIDE_FF is for sideways) in every step, the carry included
#     (-0.35 rad/s): 17 of 24 delivered, five carries called off for lean 2 s after setting
#     off. From `ready` to `grip` only, INSTEAD of KI_W 3.0 (-0.45): square at the grips, but
#     the pair then sets off square with a heading hold too weak to keep it so; of 96 carries
#     (seeds 2024-2119) 15 failed, 12 of them called off in the carry (6 for pitch rate).
#     From `ready` to `grip` AS WELL AS KI_W 3.0 (-0.45): the squarest (both robots within 2
#     degrees in 152 of 152, the integral off its limit), and 133 of 152 delivered against
#     144 without it, 17 of 24 from the normal start: the turn command jumps by 0.45 rad/s
#     as the grips engage. Stronger (-0.5, -0.55, with the old gain and a 1 s settle): 15
#     and 7 of 24.
#   * A larger sideways integral (IY_LIMIT 0.16) instead of SIDE_FF: seat passed by its test,
#     but by the standing robot leaning its pelvis sideways, not stepping; the lean and the
#     wound integral went into the lift: 16 and 18 of 24 delivered, the rest lifts that never
#     came clear, level or even. Clipping the sideways command to 0.1 in grip and lift let
#     the lean go as the grips closed: 12 of 24.
#   * SIDE_FF kept on through the lift: 21 of 24.
#   * Letting seat step the robots in to the reach position: seat passed 1.3 s in, with the
#     robots still moving; 0 to 10 of 24 delivered.
#   * Letting the place the pair holds give way backwards with the robots in seat: they
#     walked backwards and seven pairs fell; 2 of 24 delivered.
SIDE_FF = -0.09  # m/s: what the policy is asked for, standing or stepping at the rack with scripted arms, to hold its line
# Where the pair holds from seat on: this far short of the reach position. It used to be
# wherever the robots stood when reach ended. When reach ran out its clock that was 15 to
# 17 mm short (the forward hold's dead band and a little); now that reach passes its test
# as they arrive it is 23 to 39 mm short, and holding THERE left them 44 to 67 mm short
# when the grips engaged (they are pushed back 25 mm as the arms come up), the hands at the
# end of their reach. With this they stand 28 to 35 mm short then, as they did before when
# reach ran out its clock (30 to 35).
REACH_SETTLED = 0.016
# Seat is asked with the worst hand error of this many last ticks (3 s), not this tick's.
# The seat test wants every hand within 12 mm of the bar's centre line. The hand servo
# crosses 12 mm about 1.5 s into the step and is not at rest for some seconds more: it
# overshoots, and the robot, pushed back by its own arms, steps forward again. The code
# before never noticed, because seat always ran out its 7 s. Gripping when the test first
# passed left the worst hand a median 7 mm off the centre line (2.2 before), and a hand
# 7 mm or more off went with a lift that failed or ran to 228 ticks or more in 11 of 12
# carries. With 1 s here the median was 4.2 mm and 20 of 24 delivered (without
# REACH_SETTLED); with 2 s 4.4 mm, 4 of 24 at 7 mm or more; with 3 s 3.3 mm and 3 of 152
# at 7 mm or more. The reading can pass later than this tick's would, never sooner.
SEAT_SETTLE = 150
# The sideways feed-forward while walking with the bar (brought in with the pace over the
# first 2.5 s of the carry) and while setting it down, m/s. The bar used to be set down a
# median 143 mm to the left of the lane at the far rack (at most 160; an end leaves its post
# at 180). That was put down to the heading error, but holding the heading to a median 1.0
# degree while walking (KI_W) left it at 146 mm (at most 166). The pair walks 100 mm and
# more to the left of its lanes: there the proportional term alone asks for -0.17 m/s, the
# sideways integral is worth 0.08 and switches off beyond 60 mm, and the policy still drifts
# left with the bar. With this the bar is set down a median 50 mm to the left (32 to 71),
# the robots a median 24 and 30 mm off their slots (109 and 114 before), and 148 of the 152
# carries are delivered (144 without it). -0.12 gave 45 mm on 48 seeds, with the sideways
# command on its clip for a fifth of the walk. Not used in let_go and retreat.
CARRY_SIDE_FF = -0.08


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def smooth(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def cargo_state(sim) -> str:
    """Where the beam is, in words the voice agent can repeat."""
    p, _ = sim.beam_pose()
    if sim.grips:
        return "being carried"
    if p[2] < RACK_TOP:
        return "on the ground"
    if abs(p[0] - PICK_X) < 0.2:
        return "on the pickup rack"
    if abs(p[0] - DROP_X) < 0.2:
        return "on the far rack"
    return "off its rack"


class CarryTask:
    def __init__(self, world, robots=(0, 1)):
        self.w = world
        self.robots = list(robots)
        sim = world.sim
        a, b = self.robots
        lo, hi = (a, b) if sim.pose(a)[1] <= sim.pose(b)[1] else (b, a)
        # Stand symmetrically about the beam's centre of mass: that is what makes the two
        # robots' shares of its weight equal.
        beam_y = float(sim.beam_pose()[0][1])
        self.slot = {lo: beam_y - SPACING, hi: beam_y + SPACING}
        # each robot's hand nearer the bar's centre: the left (+y) hand of the robot on the
        # low-y side, the right hand of the other. Index 0 is left, 1 is right.
        self.inner = {lo: 0, hi: 1}
        self.shift = {r: 0.0 for r in self.robots}  # m of load-shifting height difference per robot
        self.share_lp = {r: 0.5 for r in self.robots}
        self.rest_z = RACK_TOP + BEAM_HZ
        self.phase = "approach"
        self.t = 0.0
        self.hold_x = 0.0
        self.x_ref = 0.0
        self.x_end = 0.0
        self.ride = X_REACH  # how far ahead of the pair the bar rides while walking, m (low-passed)
        self.zd = self.rest_z  # where the hands are asked to hold the bar's centre
        self.n = 0  # ticks in the current step, this one included: the clock the table is asked with
        self.hold = 0  # ticks in a row on which the table's lift_check said yes
        self.rest = 0  # ticks in a row on which the table's lower_check said yes
        self.monitor = Monitor(world.sim, self.robots)  # reads the guard's quantities; touches nothing
        self.asked: tuple[str, dict] | None = None  # the last question put to the table, with its readings
        self.lift_report: dict | None = None  # what was measured when the robots moved off
        self.done = False
        self.result = ""
        self.ix = {r: 0.0 for r in self.robots}  # integrals of each robot's position error
        self.iy = {r: 0.0 for r in self.robots}
        self.iw = {r: 0.0 for r in self.robots}  # ... and of its heading error
        self.arrived = {r: False for r in self.robots}
        self.seating: list[float] = []  # seat: the worst hand's distance from the bar on each of the last SEAT_SETTLE ticks
        # arm state per robot, [left, right]
        self.sp = {r: np.zeros(2) for r in self.robots}  # shoulder-pitch offsets, rad
        self.el = {r: np.zeros(2) for r in self.robots}  # elbow offsets, rad
        self.trim = {r: np.zeros(2) for r in self.robots}  # height trims that balance the load, m
        self.wy = {r: np.zeros(2) for r in self.robots}  # wrist-yaw offsets, rad: they tip the hands (see _wrists)
        self.lean: dict[int, float] = {}  # each robot's trunk lean on the tick before, rad
        self.palm = 0.0  # 0 hands as the policy holds them, 1 palms up and thumbs back
        self.curl = 0.0  # 0 fingers open, 1 closed around the bar
        self._say("Alpha and Bravo are lining up at the cargo beam.")

    # -- helpers -------------------------------------------------------------

    def _say(self, text: str):
        self.w._event("world", text)

    def _next(self, phase: str, text: str = ""):
        self.phase, self.t, self.n = phase, 0.0, 0
        if text:
            self._say(text)

    def _drive(self, r: int, tx: float, ty: float, v_ff: float = 0.0, vmax: float = cm.VMAX, side: float = cm.SIDE_MAX, turn: float = cm.TURN_MAX, band: float = cm.X_BAND, y_ff: float = 0.0):  # noqa: PLR0913
        """Holonomic position hold facing +x: the policy takes forward, lateral and yaw commands.

        Both axes have an integral term. With its arms held out or loaded the policy creeps
        forward at about 0.12 m/s on a zero command (measured), so a proportional hold alone
        settles 10 cm past where it should stand.

        `y_ff` is added to the sideways command before it is clipped, as `v_ff` is to the
        forward one: what the policy has to be asked for to hold its line, at the pickup rack
        (`_side_ff`) and walking with the bar (CARRY_SIDE_FF).
        """
        x, y, yaw = self.w.sim.pose(r)
        ex, ey = tx - x, ty - y
        c, s = math.cos(yaw), math.sin(yaw)
        bx, by = c * ex + s * ey, -s * ex + c * ey
        # The integrals act only close to the target. Left running while the robot is still
        # walking there, they wind up and throw it 20 cm past (that tipped a robot over).
        # Nor inside a small tolerance: a robot standing with its hands locked to the bar
        # cannot shuffle the last centimetre, and an integral that keeps growing over that
        # centimetre is released as a hard sideways command the moment it starts to walk.
        # (carry_math.integrate: outside the band the integral drains by 0.97 a tick, inside
        # the dead band by 0.995, in between it adds 0.02 s of error and is clamped. Forward:
        # dead band 0.015 m, limit 0.3. Sideways: band 0.06 m, dead band 0.006 m, limit 0.08.)
        self.ix[r] = cm.integrate_forward(self.ix[r], bx, band)
        self.iy[r] = cm.integrate_lateral(self.iy[r], by)
        # Heading too: with its arms scripted the policy turns left on a zero command, which a
        # proportional hold leaves as a 5 degree twist. (An earlier note here said +0.14 rad/s.
        # Measured again: stepping, it takes about -0.4 rad/s to go straight; standing, it
        # hardly turns for anything between -0.6 and +0.15. See "standing square" above.)
        # (Band 0.35 rad, dead band 0.02 rad, limit 0.2; the integral's gain is 3.0.)
        yerr = wrap(-yaw)
        self.iw[r] = cm.integrate_yaw(self.iw[r], yerr)
        # v_ff + 1.5 bx + 1.2 ix from -0.3 to vmax; y_ff + 1.5 by + 1.0 iy; 1.5 yerr + 3.0 iw
        self.w.cmd[r] = (
            cm.forward_cmd(v_ff, bx, self.ix[r], vmax),
            cm.lateral_cmd(by, self.iy[r], side, y_ff),
            cm.yaw_cmd(yerr, self.iw[r], turn),
        )
        return abs(ex), abs(ey), abs(yerr)

    def _side_ff(self, r: int) -> float:
        """The sideways feed-forward for robot r from `ready` to `grip`, m/s: SIDE_FF scaled by
        how far its arms are scripted (0 the policy's own arms, 1 the scripted pose), because
        the drift it cancels comes with the arm pose. Not used while lifting; walking with
        the bar has its own (CARRY_SIDE_FF)."""
        return SIDE_FF * float(self.w.sim.arm_blend[r])

    def _lane(self, r: int) -> float:
        """Where robot r's pelvis must be so that its HANDS are centred on its slot.

        The split of the bar's weight depends on where the hands hold it. The hands are not
        exactly under the pelvis (the waist rolls, the robot yaws a little), so standing the
        pelvis on the slot leaves the grip a few centimetres off-centre and the load uneven.
        """
        sim = self.w.sim
        hands_y = float(np.mean(sim.grasp_points(r)[:, 1]))
        return self.slot[r] + (sim.pose(r)[1] - hands_y)

    def _pose(self, r: int) -> np.ndarray:
        """Arm and hand joint targets for robot r from its arm state."""
        p = self.w.sim.default_q[ARM_JOINTS].copy()

        def add(joint: int, value: float):
            p[ARM_JOINTS.index(joint)] += value

        for side, sign in ((0, -1.0), (1, 1.0)):  # the right hand's joints are mirrored
            add(SHOULDER_PITCH[side], float(self.sp[r][side]))
            add(ELBOWS[side], float(self.el[r][side]))
            add(WRIST_ROLL[side], sign * PALM_ROLL * self.palm)
            add(WRIST_YAW[side], float(self.wy[r][side]))
            for j in FINGERS_PROXIMAL[side]:
                add(j, sign * 1.1 * self.curl)
            for j in FINGERS_DISTAL[side]:
                add(j, sign * 0.9 * self.curl)
            add(THUMB_1[side], sign * (0.7 * self.palm - 0.35 * self.curl))  # back out of the bar's way, then closed
            add(THUMB_2[side], -sign * 0.5 * self.curl)
        return p

    def _servo(self, r: int, x_t: float, z_t, dt: float, bq: np.ndarray, gain: float = SERVO_GAIN, rate: float = SERVO_RATE) -> float:
        """Move each of robot r's hands toward (x_t, z_t) with shoulder pitch and elbow.

        Both joints turn about the robot's lateral axis, so a hand at offset (x, z) from a
        joint moves by (z, -x) per radian. The 2x2 Jacobian is built from where the joints
        and the hand actually are this tick, which is why arm sag under load does not matter.
        `z_t` is one height or one per hand. Returns the larger hand error, m.
        """
        sim = self.w.sim
        yaw = sim.pose(r)[2]
        fwd = np.array([math.cos(yaw), math.sin(yaw)])
        hands = sim.grasp_points(r, bq)
        shoulders, elbows = sim.arm_centres(r, bq)
        worst = 0.0
        for side in (0, 1):
            g = hands[side]
            zt = float(z_t[side]) if np.ndim(z_t) else float(z_t)
            e = np.array([(x_t - g[0]) * fwd[0], zt - g[2]])  # fore-aft (robots face +x in the carry) and up
            worst = max(worst, float(np.hypot(*e)))
            rs, re = g - shoulders[side], g - elbows[side]
            J = np.array([[rs[2], re[2]], [-(rs[:2] @ fwd), -(re[:2] @ fwd)]])
            if abs(np.linalg.det(J)) < 1e-4:
                continue
            step = np.clip(gain * np.linalg.solve(J, e) * dt, -rate * dt, rate * dt)
            self.sp[r][side] = float(np.clip(self.sp[r][side] + step[0], -0.9, 0.35))
            self.el[r][side] = float(np.clip(self.el[r][side] + step[1], -0.9, 0.8))
        sim.arm_pose[r] = self._pose(r)
        return worst

    def _hands(self, dt: float, x_of, z_of, walking: bool = False) -> float:
        bq = self.w.sim.state_0.body_q.numpy()
        gain, rate = (WALK_SERVO_GAIN, WALK_SERVO_RATE) if walking else (SERVO_GAIN, SERVO_RATE)
        return max(self._servo(r, x_of(r), z_of(r), dt, bq, gain, rate) for r in self.robots)

    def _wrists(self, dt: float, weight: float):
        """Tip the hands at the wrists so that the trunk's rocking does not move the bar up and down.

        A hand held out in front comes down when the trunk turns forward, by its distance
        ahead of the shoulder times the turn. Here the turn of each robot's trunk since the
        tick before is measured (the angle at which the shoulders stand over the pelvis, so
        the waist counts too) and the height it costs each hand is given back by that
        hand's wrist-yaw joint, which with the palm up turns about a nearly level axis
        behind the grasp point. Where that axis is and how much height a radian gives are
        read from the hand's own pose each tick (measured over the posts in 152 carries:
        never under 80 mm a radian, 104 mm on the median tick). `weight` scales it (1
        over the pickup rack, 0 once the bar is well past it); the offsets decay toward
        zero all the time, so the wrists only take the fast part, leave the slow part to
        the shoulder and elbow servo as before, and end up straight (under 3 microradians
        left at the end of every delivered carry).

        Why the wrist and not the shoulder: the walking policy is shown its shoulders and
        elbows and not its wrists (g1sim.py). The same correction through the shoulder
        made it stumble (the notes above RIDE).
        """
        sim = self.w.sim
        bq = sim.state_0.body_q.numpy()
        for r in self.robots:
            yaw = sim.pose(r)[2]
            fwd = np.array([math.cos(yaw), math.sin(yaw)])
            hands = sim.grasp_points(r, bq)
            shoulders = sim.arm_centres(r, bq)[0]
            over = np.mean(shoulders, axis=0) - bq[sim.pelvis[r]][:3]  # the shoulders' midpoint from the pelvis
            lean = math.atan2(float(over[:2] @ fwd), float(over[2]))
            turned = lean - self.lean.get(r, lean)
            self.lean[r] = lean
            for side in (0, 1):
                wrist = bq[sim.wrists[r][side]]
                axis = quat_rotate(wrist[3:7].astype(np.float64), UP)  # the wrist-yaw joint turns about its link's own z
                lever = float(np.cross(axis, hands[side] - wrist[:3])[2])  # m the grasp point rises per radian of it
                drop = float((hands[side] - shoulders[side])[:2] @ fwd) * turned  # m this turn of the trunk lowers the hand
                w = self.wy[r][side] * (1.0 - dt / WRIST_STRAIGHT_S)
                if abs(lever) > WRIST_LEVER_MIN:
                    w += weight * drop / lever
                self.wy[r][side] = float(np.clip(w, -WRIST_MAX, WRIST_MAX))

    def _balance(self, dt: float):
        """Shift load between each robot's own two hands until the robots carry equal shares.

        For a rigid bar the split between the two robots is set by WHERE along the bar each
        one supports it, not by how high it holds it: raising one robot's hands only tilts
        the bar. What a robot can change is which of its two hands takes more. Loading its
        outer hand moves its support point away from the bar's centre of mass, which lowers
        its share; loading its inner hand raises it. So a robot carrying too much lowers its
        inner hand and raises its outer one by the same amount (the bar stays level), and
        the other robot does the opposite.
        """
        share = self.shares()
        if not any(share.values()):
            return
        for r in self.robots:
            # smoothed over about half a second: each footstep swings the split by 10 %
            self.share_lp[r] += (share[r] - self.share_lp[r]) * min(1.0, dt / 0.5)
            err = self.share_lp[r] - 0.5
            # moved only when the error is over 1 %, and never beyond TRIM_MAX either way
            self.shift[r] = cm.shift_step(self.shift[r], err, dt)
            inner = self.inner[r]
            self.trim[r][inner] = -self.shift[r]
            self.trim[r][1 - inner] = self.shift[r]

    def shares(self) -> dict[int, float]:
        """Fraction of the lifted weight each robot is carrying."""
        loads = self.w.sim.loads()
        total = sum(sum(loads[r]) for r in self.robots)
        return {r: cm.share(sum(loads[r]), total) for r in self.robots}

    def _finish(self, text: str, ok: bool):
        sim = self.w.sim
        self.monitor.ended(self, text, ok)  # read before the grips go: where the bar was let go
        sim.release()
        for r in self.robots:
            sim.arm_blend[r] = 0.0
            sim.arm_pose[r] = None
            if self.w.mode[r] == "carrying":
                self.w.mode[r] = "idle"
                self.w.cmd[r] = 0
                self.w.heading[r] = sim.pose(r)[2] if not ok else 0.0
        self.done, self.result = True, text
        self._say(text)

    def _ask(self, question: str, **readings) -> Verdict:
        """The raw table's answer to the guard or to a phase's own question, on readings.

        A count taken from numpy is numpy's own integer, so those are made plain ints
        here. Anything that is not a whole number (a float, a bool, None from a
        measurement that was not a number) is passed on as it is, and the table then
        refuses to answer (which calls the carry off).
        """
        self.asked = (question, {k: int(v) if isinstance(v, np.integer) else v for k, v in readings.items()})
        return STEPS.ask(question, **self.asked[1])

    def steps_not_late(self, question: str) -> int:
        """For the monitor's record: a tick count at which `question`'s step is not yet late."""
        return STEPS.not_late(question)

    def _guard(self, vitals: dict, envelope: dict) -> Verdict:
        """Asked first on every tick. In lift, carry and lower: the guard, which is the
        watch and the monitor. In the other steps: the watch (the law
        mon_watches_only_lift_carry_and_lower says the guard is no more than that there)."""
        if self.phase in GUARDED:
            return self._ask(f"guard_{self.phase}", **vitals, **envelope)
        return self._ask("watch", **vitals)

    def _take(self, v: Verdict, said: str = "") -> bool:
        """Do what a verdict of the step table says about the grips and about ending the carry.

        True when it moves the pair on to another phase; the caller then does what that
        change needs and calls `_next(v.to)`. When it ends the carry (finished, called off,
        or no answer from the table, which is treated as called off) `self.done` is set.
        `said`: the sentence for a call-off, when the caller has a more exact one than the
        reason's own. It changes what is said, never what is done.
        """
        sim = self.w.sim
        if v.kind == "finish":
            self._finish("The beam is on the far rack. Alpha and Bravo have stepped back.", ok=True)
            return False
        if v.kind != "go":
            self._finish(said or CALLED_OFF.get(v.why, NO_ANSWER), ok=False)
            return False
        if v.grips == "engage":
            for r in self.robots:
                sim.grip(r)
        elif v.grips == "release" and sim.grips:
            self.monitor.released(self)  # read before the grips go: where the bar was let go
            sim.release()
        if v.to != self.phase:
            self.monitor.advanced(self, v)
        return v.to != self.phase

    # -- the state machine ---------------------------------------------------

    def tick(self, dt: float):  # noqa: PLR0911, PLR0912, PLR0915
        if self.done:
            return
        w, sim = self.w, self.w.sim
        self.t += dt
        self.n += 1
        a, b = self.robots
        names = [w.names[r].title() for r in self.robots]
        # Asked first, before anything is commanded: is a robot down, is one tipping while
        # the grips hold the bar, or has the carry left the envelope the monitor watches?
        # The table lets go the moment a carrier starts to tip, as a person would. Holding
        # on until it is on the ground drags the other robot down through the beam (seen in
        # testing).
        vitals, envelope = self.monitor.read(self, dt)
        alarm = self._guard(vitals, envelope)
        if alarm.kind != "clear":
            held = bool(sim.grips)
            self.monitor.called_off(self, alarm, vitals, envelope)
            if alarm.kind == "abort" and alarm.why == "fell":
                fallen = [w.names[r].title() for r in self.robots if sim.down[r]]
                return self._finish(f"{' and '.join(fallen)} went down. The carry is off" + (" and the beam was dropped." if held else "."), ok=False)
            if alarm.kind == "abort" and alarm.why == "tipped":
                # who: the robots whose own lean, by itself, the table calls tipping
                alone = {**vitals, "down": 0, "lean_a": 0, "lean_b": 0}
                tipping = [n for n, k in zip(names, ("lean_a", "lean_b")) if self._ask("watch", **{**alone, k: vitals[k]}).why == "tipped"]
                return self._finish(f"{' and '.join(tipping)} lost balance, so both let go. The beam was dropped and the carry is off.", ok=False)
            if alarm.kind == "outside":
                return self._finish(OUTSIDE.get(alarm.broke, NO_ANSWER), ok=False)
            return self._finish(NO_ANSWER, ok=False)

        beam = sim.beam_pose()[0]
        bar_x, bar_z = float(beam[0]), float(beam[2])

        def own_reach(r):  # each robot's own comfortable reach
            return sim.pose(r)[0] + X_REACH

        def held_z(r):  # the height the bar is asked to ride at, per hand, with its balance trim
            return self.zd + self.trim[r]

        if self.phase == "approach":
            at = {}  # per robot: how far it is from its staging spot, fore-aft and sideways, and how far it is turned
            for r in self.robots:
                x, y, yaw = sim.pose(r)
                tx, ty = PICK_X - STAGE_BACK, self.slot[r]
                dist = math.hypot(tx - x, ty - y)
                at[r] = (abs(tx - x), abs(ty - y), abs(wrap(-yaw)))
                # Walk there nose-first; once there, hold the spot facing the beam. A robot
                # that has arrived does not turn round again for a few centimetres of drift.
                self.arrived[r] = dist < 0.35 or (self.arrived[r] and dist < 0.8)
                if not self.arrived[r]:
                    err = wrap(math.atan2(ty - y, tx - x) - yaw)
                    v = 0.45 * max(0.0, math.cos(err)) * min(1.0, dist / 0.8) + 0.05
                    w.cmd[r] = (v, 0.0, float(np.clip(1.5 * err, -0.8, 0.8)))
                else:
                    self._drive(r, tx, ty)
            # (A robot that is within the table's limits of its spot has arrived: they are
            # tighter than the 35 cm at which it stops walking nose-first.)
            if self._take(self._ask(
                "approach",
                fore_a=down(at[a][0], DMM), side_a=down(at[a][1], DMM), yaw_a=down(at[a][2], DMRAD),
                fore_b=down(at[b][0], DMM), side_b=down(at[b][1], DMM), yaw_b=down(at[b][2], DMRAD),
                ticks=self.n,
            )):  # fmt: skip
                self._next("ready")

        elif self.phase == "ready":
            # Standing back from the beam: turn the palms up and bring the hands down to just
            # below bar height, so they can pass under it.
            u = smooth(self.t / 1.2)
            self.palm = u
            for r in self.robots:
                sim.arm_blend[r] = u
                self._drive(r, PICK_X - STAGE_BACK, self.slot[r], y_ff=self._side_ff(r))
            err = self._hands(dt, own_reach, lambda r: bar_z - UNDER)
            if self._take(self._ask("ready", hands=down(err, DMM), ticks=self.n)):
                self._next("reach")

        elif self.phase == "reach":
            at = {r: self._drive(r, PICK_X - X_REACH, self._lane(r), vmax=0.2, y_ff=self._side_ff(r)) for r in self.robots}
            # The arms hold the pose they reached in "ready" while the robot steps in. Servoing
            # them against the gait's bobbing only shakes the robot.
            off = {r: abs(self._lane(r) - sim.pose(r)[1]) for r in self.robots}  # how far each is to the side of its lane
            if self._take(self._ask(
                "reach",
                fore_a=down(at[a][0], DMM), side_a=down(at[a][1], DMM), yaw_a=down(at[a][2], DMRAD), off_a=up(off[a], DMM),
                fore_b=down(at[b][0], DMM), side_b=down(at[b][1], DMM), yaw_b=down(at[b][2], DMRAD), off_b=up(off[b], DMM),
                ticks=self.n,
            )):  # fmt: skip
                self.hold_x = PICK_X - X_REACH - REACH_SETTLED  # not where they are: they are still arriving
                self._next("seat")

        elif self.phase == "seat":
            # Bring each palm up and onto the bar: grasp point to the bar's centre line. Keep
            # shuffling sideways until the hands are centred on their slots.
            side = {r: self._drive(r, self.hold_x, self._lane(r), y_ff=self._side_ff(r))[1] for r in self.robots}
            err = self._hands(dt, lambda r: bar_x, lambda r: bar_z)
            # "The hands are on the bar" is asked with the worst this reading has been over the
            # last SEAT_SETTLE ticks of the step, so that it is true of hands that have come to
            # rest there. "A hand is off the bar" (`far`) is this tick's reading, as before.
            self.seating = (self.seating + [err])[-SEAT_SETTLE:]
            turned = {r: math.degrees(abs(wrap(sim.pose(r)[2]))) for r in self.robots}
            if self._take(self._ask(
                "seat",
                hands=down(max(self.seating), DMM), far=up(err, DMM),
                side_a=down(side[a], DMM), yaw_a=down(turned[a], MDEG), side_b=down(side[b], DMM), yaw_b=down(turned[b], MDEG),
                ticks=self.n,
            )):  # fmt: skip
                self._next("grip", "The bar is in their hands.")

        elif self.phase == "grip":
            for r in self.robots:
                self._drive(r, self.hold_x, self._lane(r), y_ff=self._side_ff(r))
            self.curl = smooth(self.t / 0.5)
            self._hands(dt, lambda r: bar_x, lambda r: bar_z)
            if self._take(self._ask("grip", ticks=self.n)):  # the verdict that goes on to lift engages the grips
                self.zd = bar_z
                self._next("lift")

        elif self.phase == "lift":
            # Straight up, standing still. Nobody takes a step until the bar has been clear
            # of the rack, level and evenly loaded for HOLD_S.
            for r in self.robots:
                self._drive(r, self.hold_x, self.slot[r])  # no feed-forward while lifting (see "standing square": SIDE_FF kept on here was tried)
            self.zd = min(self.rest_z + LIFT_CLEAR, self.zd + 0.04 * dt)
            self._balance(dt)
            self._hands(dt, lambda r: self.hold_x + X_REACH, held_z)
            share = self.shares()
            clear = bar_z - self.rest_z
            # What the lift check is asked with: how far the bar's centre is above where it
            # rested; the bar's tilt (its long axis from level) and its roll (its section
            # turned about that axis: a rolled bar can have an edge below the rack top while
            # its centre is clear and its long axis level, lean/CarryProofs/Roll.lean); and how
            # far each robot's share is from one half. carry_math.is_clear, is_level and
            # is_even are the same three tests in floats; they no longer decide (the Lean
            # differential test still runs them, and tests/test_raw.py holds them to this).
            check = {
                "clear": up(clear, DMM),
                "tilt": down(math.degrees(abs(sim.beam_tilt())), MDEG),
                "roll": down(math.degrees(abs(sim.beam_roll())), MDEG),
                "share_a": down(abs(share[a] - 0.5), SHARE),
                "share_b": down(abs(share[b] - 0.5), SHARE),
            }
            # `hold` is this file's count: the ticks in a row on which the three tests held.
            # The table still wants all three on the tick it lets the pair move off.
            self.hold = self.hold + 1 if STEPS.passes("lift_check", **check) else 0
            if self._take(self._ask("lift", **check, hold=self.hold, ticks=self.n)):
                loads = sim.loads()
                self.lift_report = {
                    "clear": clear,
                    "tilt_deg": math.degrees(sim.beam_tilt()),
                    "roll_deg": math.degrees(sim.beam_roll()),
                    "bar_x": bar_x,
                    "loads": {w.names[r]: float(sum(loads[r])) for r in self.robots},
                    "robot_x": {w.names[r]: sim.pose(r)[0] for r in self.robots},
                }
                self.x_ref = self.hold_x
                self.x_end = self.hold_x + (DROP_X - bar_x)  # a first plan; the walk re-plans on where the bar rides (see carry)
                self.ride = bar_x - float(np.mean([sim.pose(r)[0] for r in self.robots]))
                for r in self.robots:  # start the walk with clean position and heading holds
                    self.ix[r] = self.iy[r] = self.iw[r] = 0.0
                parts = ", ".join(f"{n} {sum(loads[r]):.0f} N" for n, r in zip(names, self.robots))
                self.hold = 0
                self._next("carry", f"Lifted {clear * 100:.0f} cm clear of the rack and level. Load: {parts}. Moving off.")

        elif self.phase == "carry":
            # 1 while the bar is over the pickup rack, easing to 0 as it leaves it behind
            over_rack = 1.0 - smooth((bar_x - PICK_X - LEFT_FROM) / (LEFT_TO - LEFT_FROM))
            # Over the rack the bar is asked to ride at RIDE, starting from where it is. It
            # usually stands above the LIFT_CLEAR it was lifted to when the check passes (the
            # notes above RIDE say why), and bringing it down to LIFT_CLEAR just as the robots
            # set off was part of what put it back on the posts. Past the rack the asked
            # height eases back to LIFT_CLEAR, which is what the rest of the carry was tuned at.
            if self.n == 1:
                self.zd = self.rest_z + float(np.clip(bar_z - self.rest_z, LIFT_CLEAR, RIDE))
            ride = self.rest_z + LIFT_CLEAR + (RIDE - LIFT_CLEAR) * over_rack
            self.zd += float(np.clip(ride - self.zd, -RIDE_SPEED * dt, RIDE_SPEED * dt))
            # The pair's pace follows its balance. A robot that starts to tip forward under the
            # load needs the walking command to ease off, not to rise as it falls behind.
            lean = max(sim.pitch(r) for r in self.robots)
            ease = float(np.clip((EASE_TO - lean) / (EASE_TO - EASE_FROM), 0.0, 1.0))
            # Where the walk ends is planned on the bar, all the way: the pair must stop where
            # the bar, held as it rides now, is over the far rack.
            #
            # What this replaced, and what was measured on it (152 carries on Linux cloud
            # machines: seeds 2000-2119 from the fast start, 2300-2323 from the normal start,
            # 2400-2407 in tests.test_scenarios; tests/trace_setdown.py; 143 reached lower):
            #   * The end was planned ONCE, at the lift: x_end = hold_x + (far rack - bar x on
            #     the tick the lift check passed). But where the bar is over the pair on that
            #     tick is not where it rides in the walk. In a lift that passes early (138
            #     ticks or fewer) the bar is caught 6 to 16 mm ahead of the pickup rack; in a
            #     slower one (156 ticks or more) the arms have drawn it 9 to 62 mm back; while
            #     walking it rides 265 to 276 mm ahead of the reference whatever the lift did.
            #     So the plan came out 32 mm short to 33 mm long of the place that puts the
            #     bar over the rack, and short in every early lift. That is why a short lift
            #     predicted a failed set-down.
            #   * When the reference stopped, the robots stood 9 to 26 mm behind it (the mean
            #     of the two), not moving. Plan and lag together left the bar 50 mm short to
            #     16 mm past the rack.
            #   * Bar more than 30 mm short (15 carries: all 10 lifts of 138 ticks or fewer,
            #     5 of 141 to 151): the old trim then moved the reference on by 2 mm a tick
            #     for as long as the bar was short. That is an integral of the bar's error,
            #     and the standing robots did not follow it: in 45 to 57 ticks the reference
            #     went 74 to 113 mm and the bar 1 to 21 mm. Then the bar came inside 30 mm and
            #     the carry handed over to lower, with the reference 66 to 85 mm PAST the
            #     place that puts the bar over the rack and the robots 87 to 106 mm behind
            #     it, walking at 0.05 to 0.08 m/s. Lower drove them on to that point and 48 to
            #     97 mm through it at up to 0.21 m/s (its wide integral band wound up), and
            #     the bar went 126 to 153 mm past the rack. 9 of the 15 then failed: 4 let go
            #     on a post's edge (off_rack), 4 never set down, 1 called off by the monitor
            #     for the bar's tilt. The other 128 carries never took the bar more than
            #     41 mm past, and all delivered.
            # So: no plan from the lift's last tick, and no integral of the bar's error. The
            # ride is a property of how the bar is held, measured while walking; it does not
            # wind up when the robots lag, and x_end = far rack - ride puts the bar over the
            # rack when the robots reach the reference.
            #
            # Measured after (the same 152 carries): the reference stops within 2.6 mm of
            # far rack - X_REACH; the carry hands over on the tick the reference stops (never
            # later), with the bar 10 to 24 mm short, which is the robots' lag; in lower the
            # robots come up 13 to 48 mm at no more than 0.07 m/s, the bar is never more than
            # 16 mm past the rack, and all 143 carries that reached lower delivered (134
            # before). Nothing earlier changed: the 9 carries the monitor called off in the
            # carry step were called off on the same tick with the same readings.
            #
            # Not done, on purpose: waiting in the carry for the robots to close their 10 to
            # 24 mm on the reference before handing over. The table hands over on the
            # reference and the bar (left, bar, ticks), and lower's own hold brings them up.
            ride = bar_x - float(np.mean([sim.pose(r)[0] for r in self.robots]))
            self.ride += (ride - self.ride) * min(1.0, dt / RIDE_S)
            if self.t > RIDE_FROM_S:
                self.x_end = DROP_X - self.ride
            v = ease * min(CARRY_SPEED * smooth(self.t / 2.5), 0.8 * (self.x_end - self.x_ref) + 0.04)
            self.x_ref = min(self.x_end, self.x_ref + max(v, 0.0) * dt)
            left = self.x_end - self.x_ref  # how much of the planned walk the reference still has to go
            arrived = self.x_ref >= self.x_end - 1e-4  # for the pace; the table is asked with `left`
            for r in self.robots:
                self._drive(r, self.x_ref, self.slot[r], v_ff=0.0 if arrived else v, vmax=0.45, y_ff=CARRY_SIDE_FF * smooth(self.t / 2.5))
            self._balance(dt)
            self._wrists(dt, over_rack)
            # Each robot holds the bar at a fixed reach from its OWN body, as a person does.
            # Holding it at the planned position of the pair instead pushed the bar out ahead
            # whenever the robots were slower off the mark than the plan, and that pulled them
            # over (seen in testing). A robot a few centimetres ahead of the other just loads
            # the soft fore-aft spring of the grip.
            self._hands(dt, own_reach, held_z, walking=True)
            beam_err = DROP_X - bar_x
            # (No trim here any more. The reference stands at x_end, x_end follows the ride,
            # and the bar's error is then the robots' own distance from the reference.)
            if self._take(self._ask("carry", left=up(left, DMM), bar=down(abs(beam_err), DMM), ticks=self.n)):
                self.hold_x = self.x_ref
                self._next("lower", "At the far rack. Setting the beam down.")

        elif self.phase == "lower":
            for r in self.robots:
                # A wide integral band here: they are standing, and a robot that creeps forward
                # under the load needs more than a proportional nudge to come back. (Tried and
                # rejected: steering the robots to keep the bar over the rack. It chased the
                # bar's own swing and the pair oscillated 14 cm fore and aft.)
                self._drive(r, self.hold_x, self.slot[r], band=0.2, y_ff=CARRY_SIDE_FF)
            if self.t > 0.5:
                self.zd = max(self.rest_z - 0.015, self.zd - 0.03 * dt)
            # The hands bring the bar over the rack itself, fore-aft, while it comes down. They
            # were asked to hold it at hold_x + X_REACH, which is over the rack only if the
            # pair stopped exactly where planned and the bar rides at exactly X_REACH.
            #
            # Measured. With the walk planned on the ride this makes no difference to speak
            # of: on 24 carries the bar was let go 2.1 to 9.2 mm past the rack with it and
            # 2.3 to 8.7 mm without, all delivered either way. It matters when the pair has
            # stopped in the wrong place. With the hold point put 60 mm short, 60 mm past or
            # 90 mm past the right one on purpose (24 carries, seeds 2500-2523, 23 reached
            # lower), and the set-down's check asking for the bar on the rack:
            #   * hands on the rack's line: 11 delivered, each let go within 26 mm of the rack
            #     and rolled 0.02 degrees or less (7 of 8 from 60 mm short, 4 of 7 from 60 mm
            #     past, none of 8 from 90 mm past: the robots then stand too close under the
            #     bar, and in 6 of the 8 it was still 80 to 138 mm up when lower ran out of
            #     time);
            #   * hands at hold_x + X_REACH: none delivered. The bar came down off the rack
            #     and was held, 52 to 122 mm from it, until lower ran out of time (17) or the
            #     monitor called the carry off for the bar's tilt (6).
            # (And with the old check, which did not ask where the bar was: the hands opened
            # on it in 13 of those 23, 56 to 91 mm from the rack and rolled up to 12 degrees;
            # 10 fell off, 3 happened to stay.)
            # The legs are still not steered by the bar here: see above.
            self._hands(dt, lambda r: DROP_X, held_z)
            # Let go only once the rack has the bar: it is down at its resting height, the
            # hands carry (almost) none of its weight, and it is ON the rack: its centre near
            # the rack's line fore-aft and its section not rolled. All four are rounded down
            # (each is tested with "less than"), so a reading on a limit does not pass.
            #
            # The two limits (LOWER_BAR 30 mm, LOWER_ROLL_DEG 2 degrees; carry/steps.bend
            # decides). Measured on this controller, 143 carries that reached lower, on every
            # tick the check counted: the bar at most 15.7 mm from the rack and rolled at most
            # 0.12 degrees. So 30 mm is 1.9 times the largest seen, and it is the furthest the
            # 60 mm wide bar can be from the rack's line with its whole width still on the
            # posts' tops (they reach 60 mm either side); 2 degrees is 17 times the largest
            # seen and the lift check's own roll limit. The bars the old check let go and
            # that fell were 71 to 88 mm out and rolled 6.9 to 9.9 degrees. The earlier
            # campaign's 63 mm and 5.3 degrees were fitted to the old controller, whose
            # delivered runs reached 54 mm and 4.2 degrees in these carries.
            # A bar that is down and unloaded but outside either limit is held: the check
            # says no, the count stays at zero, lower stays in lower with the hands still
            # asked to bring the bar to the rack's line, and only lower's own 12 s ends it.
            # In the 152 carries that never happened (no tick on which the bar was down,
            # unloaded and refused).
            check = {
                "up": down(bar_z - self.rest_z, DMM),
                "load": down(sum(map(sum, sim.loads())), MN),
                "bar": down(abs(bar_x - DROP_X), DMM),
                "roll": down(math.degrees(abs(sim.beam_roll())), MDEG),
            }
            self.rest = self.rest + 1 if STEPS.passes("lower_check", **check) else 0
            verdict = self._ask("lower", **check, rest=self.rest, ticks=self.n)
            said = ""
            if verdict.kind == "abort" and verdict.why == "no_set_down":
                # Which sentence: the check says no on what was read, and would say yes on the
                # same height and load with the bar on the rack's line and not rolled. Then the
                # bar is down and off the rack. Both answers are the table's.
                if not STEPS.passes("lower_check", **check) and STEPS.passes("lower_check", **{**check, "bar": 0, "roll": 0}):
                    said = NOT_ON_RACK
            if self._take(verdict, said):
                self._next("let_go")

        elif self.phase == "let_go":
            for r in self.robots:
                self._drive(r, self.hold_x, self.slot[r])
            self.curl = 1.0 - smooth(self.t / 0.4)
            # The verdict releases the grips once the fingers have opened (0.45 s), here, before
            # the hands are lowered away; it moves on to retreat once they are clear (1.5 s).
            away = self._take(self._ask("let_go", ticks=self.n))
            if self.done:
                return
            z = bar_z - UNDER * smooth((self.t - 0.45) / 0.9)
            # Under the bar where it lies: while the grips still hold it (the first 0.45 s) the
            # hands must not push it along the rack, and afterwards they go down from under it.
            self._hands(dt, lambda r: bar_x, lambda r: z)
            if away:
                self._next("retreat")

        elif self.phase == "retreat":
            ahead = {}  # how far each robot still is ahead of its step-back mark
            for r in self.robots:
                self._drive(r, self.hold_x - STEP_BACK, self.slot[r])
                ahead[r] = sim.pose(r)[0] - (self.hold_x - STEP_BACK)
            u = 1.0 - smooth((self.t - 1.5) / 0.8)
            self.palm = u
            for r in self.robots:
                sim.arm_blend[r] = u
                sim.arm_pose[r] = self._pose(r)
            p, _ = sim.beam_pose()
            # finished if the bar is on the far rack (its centre above the rack top and within
            # POST_H + BEAM_HX of the rack fore-aft), called off ("off_rack") if it is not
            self._take(self._ask(
                "retreat",
                ahead_a=down(ahead[a], DMM), ahead_b=down(ahead[b], DMM),
                over=up(float(p[2]) - RACK_TOP, DMM), bar=down(abs(float(p[0]) - DROP_X), DMM),
                ticks=self.n,
            ))  # fmt: skip
