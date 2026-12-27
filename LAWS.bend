# The laws of the robots' command gate (gate/gate.bend). A person owns this
# file; an agent does not edit a law to make a proof pass. PROOF.bend must
# prove every one: `bend PROOF.bend` is the gate.
#
# These cover spoken commands only. What the physics does to a robot on its
# own (it topples, the get-up finishes) is host code in sim/world.py.
import Base
import ./gate/gate.bend as Gate
import ./carry/steps.bend as Steps
import ./gate/fleet.bend as Fleet  # fleet

# ---- safety

# LAW: a robot lying on the ground is never told to walk.
law down_never_walks:
  {Gate.decide(Gate.Down{}, Gate.Walk{}) == Gate.Refused{Gate.OnTheGround{}} : Gate.Verdict}

# LAW: "get up" is only ever accepted from a robot that is down.
law get_up_needs_down:
  for m: Gate.Mode
  for e: {True{} == Gate.allowed(Gate.decide(m, Gate.GetUp{})) : Bool}
  {m == Gate.Down{} : Gate.Mode}

# LAW: a downed robot stays down whatever it is told, until it is told to get up.
law down_stays_down_until_get_up:
  for a: Gate.Action
  for e: {False{} == Gate.is_get_up(a) : Bool}
  {Gate.next(Gate.Down{}, a) == Gate.Down{} : Gate.Mode}

# LAW: a robot that is down cannot be summoned by another robot.
law fallen_robot_cannot_be_summoned:
  {Gate.allowed(Gate.decide(Gate.Down{}, Gate.Come{})) == False{} : Bool}

# LAW: a fall in progress cannot be interrupted by any command but the radio.
law falling_is_uninterruptible:
  for a: Gate.Action
  for e: {False{} == Gate.is_call(a) : Bool}
  {Gate.allowed(Gate.decide(Gate.Falling{}, a)) == False{} : Bool}

# LAW: a get-up in progress cannot be interrupted by any command but the radio.
law getting_up_is_uninterruptible:
  for a: Gate.Action
  for e: {False{} == Gate.is_call(a) : Bool}
  {Gate.allowed(Gate.decide(Gate.GettingUp{}, a)) == False{} : Bool}

# ---- liveness

# LAW: calling another robot always goes through and never changes the caller's mode,
# so a robot lying on the ice can still call for help.
law call_always_works:
  for m: Gate.Mode
  {Gate.decide(m, Gate.Call{}) == Gate.Allowed{m} : Gate.Verdict}

# LAW: a downed robot can always be told to get up.
law down_can_get_up:
  {Gate.decide(Gate.Down{}, Gate.GetUp{}) == Gate.Allowed{Gate.GettingUp{}} : Gate.Verdict}

# LAW: a robot on its feet walks when told to.
law on_feet_walks:
  for m: Gate.Mode
  for e: {True{} == Gate.on_its_feet(m) : Bool}
  {Gate.decide(m, Gate.Walk{}) == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}

# LAW: a robot on its feet stops when told to: it stands idle.
law on_feet_stops:
  for m: Gate.Mode
  for e: {True{} == Gate.on_its_feet(m) : Bool}
  {Gate.decide(m, Gate.Stop{}) == Gate.Allowed{Gate.Idle{}} : Gate.Verdict}

# LAW: a robot on its feet falls when told to.
law on_feet_falls:
  for m: Gate.Mode
  for e: {True{} == Gate.on_its_feet(m) : Bool}
  {Gate.decide(m, Gate.Fall{}) == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}

# LAW: a robot on its feet comes when another robot calls it.
law on_feet_comes:
  for m: Gate.Mode
  for e: {True{} == Gate.on_its_feet(m) : Bool}
  {Gate.decide(m, Gate.Come{}) == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}

# ---- the two-robot carry

# LAW: a robot lying on the ground is never put into a carry.
law down_cannot_carry:
  {Gate.decide(Gate.Down{}, Gate.Carry{}) == Gate.Refused{Gate.OnTheGround{}} : Gate.Verdict}

# LAW: a robot that is holding the load cannot be interrupted by any command but the
# radio, so no spoken command can make it walk off, fall or let go mid-carry.
# ASSUMPTION TO CONFIRM: the request does not say whether "stop" should halt a carry
# in progress. This law takes the stricter reading: nothing interrupts it; the carry
# ends only when the load is set down (or physics ends it).
law carrying_is_uninterruptible:
  for a: Gate.Action
  for e: {False{} == Gate.is_call(a) : Bool}
  {Gate.allowed(Gate.decide(Gate.Carrying{}, a)) == False{} : Bool}

# LAW: a robot on its feet joins the carry when told to.
law on_feet_carries:
  for m: Gate.Mode
  for e: {True{} == Gate.on_its_feet(m) : Bool}
  {Gate.decide(m, Gate.Carry{}) == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}

# ==== the steps of the two-robot carry (carry/steps.bend) ======================
#
# Once a carry has started, sim/carry.py asks two questions every tick and does what the
# answers say:
#   Steps.watch(fallen, held, tipping)  before it moves anything: is a robot down, or is
#                                       one tipping while the grips hold the bar?
#   Steps.decide(<step and its facts>)  after it has moved: stay, go on, or call it off?
# `Steps.tick` is those two questions in that order, and `Steps.run` is tick after tick
# with the step and the grips remembered in between.
#
# The facts (clear, level, late, ...) are comparisons Python makes on the simulation,
# with the thresholds that are in sim/carry.py. They are explained at `Now` in
# carry/steps.bend. Whether Python computes them correctly is outside these laws.
# (Bend wants every import before the first law, so `Steps` is imported at the top.)

# ---- safety

# LAW (rule 1): the robots never move off with the bar before the lift check passes.
# If the Lift step's verdict is to go on to Carry, then on that tick the bar was clear of
# the rack, level and evenly loaded, and had been all three for the hold time. (No other
# step leads to Carry: see steps_go_forward_one_at_a_time.)
law lift_moves_off_only_after_the_check:
  for clear: Bool
  for level: Bool
  for even: Bool
  for steady: Bool
  for late: Bool
  for e: {True{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, late}), Steps.Carry{}) : Bool}
  {True{} == Bool.and(clear, Bool.and(level, Bool.and(even, steady))) : Bool}

# LAW (rule 2): a tipping carrier always makes both robots let go. In every step, when the
# grips are engaged and a carrier leans past the limit, the tick ends the carry with the
# grips released, whatever the other facts say (and whether or not a robot is also down).
law tipping_carrier_always_lets_go:
  for s: Steps.Step
  for fallen: Bool
  for p: Bool
  for q: Bool
  for r: Bool
  for u: Bool
  for v: Bool
  {Steps.tick(Steps.On{s, True{}}, Steps.Seen{fallen, True{}, p, q, r, u, v}) == Steps.Over{False{}} : Steps.State}

# LAW (rule 2, as the host asks it): grips engaged, a carrier tipping, nobody down: the
# watch calls the carry off, and says it was for tipping.
law tipping_is_called_off_as_tipping:
  {Steps.watch(False{}, True{}, True{}) == Steps.CallOff{Steps.Tipped{}} : Steps.Watch}

# LAW (rule 3): a carry always ends with the grips released. From the start (approach,
# grips off), after any sequence of ticks whatever was measured in each, the grips are
# engaged only while the machine is in lift, carry, lower or let go. So they are off in
# retreat, off once the carry is over (finished or called off), and off in every step
# before lift.
law carry_always_ends_released:
  for ts: List<&2, Steps.Seen>
  {True{} == Steps.grips_ok(Steps.run(ts, Steps.On{Steps.Approach{}, False{}})) : Bool}

# LAW (rule 4): the grips never engage before the hands are seated on the bar. First
# part: only the Grip step ever gives a verdict that closes the grips. (That Grip is
# reached only from Seat is steps_go_forward_one_at_a_time; that the grips are off in
# every step up to and including Grip is carry_always_ends_released.)
law only_the_grip_step_engages:
  for +now: Steps.Now
  for e: {True{} == Steps.engages(Steps.decide(now)) : Bool}
  {Steps.step_of(now) == Steps.Grip{} : Steps.Step}

# LAW (rule 4): and not before the fingers have had their time to close.
law grip_waits_for_the_hands_to_close:
  {Steps.decide(Steps.AtGrip{False{}}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}

# LAW (rule 4): Seat goes on to Grip only with the hands on the bar.
# ASSUMPTION TO CONFIRM: "on the bar" has two readings in the code, and this law states
# both. Normally Seat goes on when the hands are seated (every hand within 12 mm of the
# bar's centre line, robots on their lanes and square, for half a second). But when 7 s
# have passed it goes on anyway, as long as no hand is more than 35 mm off the bar: not
# centred and not square is then accepted. Also, the grips close 0.7 s later on the clock
# alone; where the hands are is not measured again at that moment.
law seat_goes_on_only_with_hands_on_the_bar:
  for seated: Bool
  for late: Bool
  for hands_off: Bool
  for e: {True{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, late, hands_off}), Steps.Grip{}) : Bool}
  {True{} == Bool.and(Bool.or(seated, late), Bool.not(hands_off)) : Bool}

# LAW (rule 5): steps only go forward. Every verdict keeps the pair in its step or moves
# it to the very next one: none returns to an earlier step and none skips one. A carry is
# declared finished only from the last step, retreat.
law steps_go_forward_one_at_a_time:
  for +now: Steps.Now
  {True{} == Steps.in_order(Steps.step_of(now), Steps.decide(now)) : Bool}

# LAW (rule 7): the set-down goes on to letting go only when the bar is down at its
# resting height, the hands carry (almost) none of its weight, and both have held for
# the settle time.
law set_down_goes_on_only_when_resting:
  for down: Bool
  for unloaded: Bool
  for settled: Bool
  for late: Bool
  for e: {True{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, unloaded, settled, late}), Steps.LetGo{}) : Bool}
  {True{} == Bool.and(down, Bool.and(unloaded, settled)) : Bool}

# LAW (rule 7): the only other way the set-down gives the bar up is its timeout.
# ASSUMPTION TO CONFIRM: after 12 s in lower without the bar coming to rest, the carry is
# called off and the grips are released where the robots stand (lower_times_out_and_lets_go
# below). The request names this timeout; confirm it should release rather than hold.
law set_down_is_called_off_only_by_its_timeout:
  for down: Bool
  for unloaded: Bool
  for settled: Bool
  for late: Bool
  for e: {True{} == Steps.calls_off(Steps.decide(Steps.AtLower{down, unloaded, settled, late})) : Bool}
  {True{} == late : Bool}

# LAW (rule 7): the only verdict that lets the bar go while the carry goes on is given in
# the let-go step. (Let go is reached only from lower: steps_go_forward_one_at_a_time.)
law planned_release_only_in_let_go:
  for +now: Steps.Now
  for e: {True{} == Steps.releases(Steps.decide(now)) : Bool}
  {Steps.step_of(now) == Steps.LetGo{} : Steps.Step}

# LAW (rule 7): and not in the first instant of it: the bar is held until the fingers
# have had their time to open.
law let_go_holds_until_the_hands_open:
  {Steps.decide(Steps.AtLetGo{False{}, False{}}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}

# ---- liveness (rule 6): each step goes on when its own condition holds, so a table
# that refuses everything cannot pass

# LAW: with nobody down and nobody tipping, the watch lets the step go ahead.
law steady_pair_is_left_alone:
  for held: Bool
  {Steps.watch(False{}, held, False{}) == Steps.AllWell{} : Steps.Watch}

# LAW: lined up at the bar, the pair goes on to getting its hands ready.
law approach_advances:
  for late: Bool
  {Steps.decide(Steps.AtApproach{True{}, late}) == Steps.Go{Steps.Prepare{}, Steps.Same{}} : Steps.Verdict}

# LAW: palms turned and hands just under bar height, the pair steps in.
law ready_advances:
  for late: Bool
  {Steps.decide(Steps.AtReady{True{}, True{}, late}) == Steps.Go{Steps.Reach{}, Steps.Same{}} : Steps.Verdict}

# LAW: standing in place and on line, the pair brings its hands up to the bar.
law reach_advances:
  for late: Bool
  {Steps.decide(Steps.AtReach{True{}, late, False{}}) == Steps.Go{Steps.Seat{}, Steps.Same{}} : Steps.Verdict}

# LAW: hands seated on the bar, the pair goes on to closing them.
law seat_advances:
  for late: Bool
  {Steps.decide(Steps.AtSeat{True{}, late, False{}}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}

# LAW: fingers closed, the grips engage and the lift begins.
law grip_closes_on_the_bar:
  {Steps.decide(Steps.AtGrip{True{}}) == Steps.Go{Steps.Lift{}, Steps.Engage{}} : Steps.Verdict}

# LAW: when the lift check passes (clear, level, evenly loaded, for the hold time) the
# pair moves off with the bar.
law lift_advances_when_the_check_passes:
  for late: Bool
  {Steps.decide(Steps.AtLift{True{}, True{}, True{}, True{}, late}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}

# LAW: at the far rack, the pair starts setting the bar down.
law carry_advances:
  for late: Bool
  {Steps.decide(Steps.AtCarry{True{}, late}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}

# LAW: the bar resting on the rack, unloaded and settled, the pair goes on to letting go.
law lower_advances:
  for late: Bool
  {Steps.decide(Steps.AtLower{True{}, True{}, True{}, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}

# LAW: in let go, once the fingers have opened, the grips are released.
law let_go_opens_the_hands:
  {Steps.decide(Steps.AtLetGo{True{}, False{}}) == Steps.Go{Steps.LetGo{}, Steps.Release{}} : Steps.Verdict}

# LAW: hands clear of the bar, the pair steps back, and the grips are released by then.
law let_go_advances:
  for opened: Bool
  {Steps.decide(Steps.AtLetGo{opened, True{}}) == Steps.Go{Steps.Retreat{}, Steps.Release{}} : Steps.Verdict}

# LAW: stepped back with the bar lying on the far rack, the carry is finished.
law retreat_finishes:
  for late: Bool
  {Steps.decide(Steps.AtRetreat{True{}, late, True{}}) == Steps.Finish{} : Steps.Verdict}

# ---- what sim/carry.py does that the seven rules did not say
#
# Each of these is the code's behaviour as it stood when the decisions were moved here,
# stated so that it cannot change unnoticed. Each is an ASSUMPTION TO CONFIRM: strike or
# change the law if the behaviour is not wanted, and the code must then follow.

# LAW: a robot on the ground ends the carry in every step, with the grips released.
# ASSUMPTION TO CONFIRM: the rules name tipping only. The code also calls the carry off
# as soon as either robot is down, in any step, grips engaged or not.
law fallen_robot_always_ends_the_carry:
  for s: Steps.Step
  for held: Bool
  for tipping: Bool
  for p: Bool
  for q: Bool
  for r: Bool
  for u: Bool
  for v: Bool
  {Steps.tick(Steps.On{s, held}, Steps.Seen{True{}, tipping, p, q, r, u, v}) == Steps.Over{False{}} : Steps.State}

# LAW: a lean past the limit while the grips are not engaged does not end the carry.
# ASSUMPTION TO CONFIRM: rule 2 covers the steps where the bar is gripped. Before the
# grips engage and after they release, the code does not look at the lean at all; such a
# robot ends the carry only once it is down.
law lean_without_a_grip_is_not_an_alarm:
  for tipping: Bool
  {Steps.watch(False{}, False{}, tipping) == Steps.AllWell{} : Steps.Watch}

# LAW: lower gives up after its time limit, and giving up releases the grips.
# ASSUMPTION TO CONFIRM (rule 7's timeout): after 12 s without the bar resting, unloaded
# and settled, the robots let it go where they stand.
law lower_times_out_and_lets_go:
  for down: Bool
  for unloaded: Bool
  for settled: Bool
  for e: {False{} == Bool.and(down, Bool.and(unloaded, settled)) : Bool}
  {Steps.decide(Steps.AtLower{down, unloaded, settled, True{}}) == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}

# LAW: approach gives up after its time limit.
# ASSUMPTION TO CONFIRM: 45 s without both robots lined up calls the carry off.
law approach_times_out:
  {Steps.decide(Steps.AtApproach{False{}, True{}}) == Steps.Abort{Steps.NoLineUp{}} : Steps.Verdict}

# LAW: lift gives up after its time limit, and giving up releases the grips.
# ASSUMPTION TO CONFIRM: 10 s in lift without the check passing calls the carry off; the
# bar, wherever it has been raised to, is let go at the pickup rack.
law lift_times_out:
  for clear: Bool
  for level: Bool
  for even: Bool
  for steady: Bool
  for e: {False{} == Bool.and(clear, Bool.and(level, Bool.and(even, steady))) : Bool}
  {True{} == Steps.calls_off(Steps.decide(Steps.AtLift{clear, level, even, steady, True{}})) : Bool}

# LAW: the walk gives up after its time limit, and giving up releases the grips.
# ASSUMPTION TO CONFIRM: 60 s of carrying without reaching the far rack calls the carry
# off and the bar is dropped where the robots are, which is not at a rack. Rule 7 speaks
# only of releasing at the far rack; this release is on the way there.
law carry_times_out_and_drops_the_bar:
  {Steps.decide(Steps.AtCarry{False{}, True{}}) == Steps.Abort{Steps.TooSlow{}} : Steps.Verdict}

# LAW: getting the hands ready goes on after its time limit, hands in place or not.
# ASSUMPTION TO CONFIRM: after 4 s the pair steps in even if the hands never got to just
# under bar height. Nothing is called off here.
law ready_times_out_and_goes_on:
  for hands_low: Bool
  {Steps.decide(Steps.AtReady{True{}, hands_low, True{}}) == Steps.Go{Steps.Reach{}, Steps.Same{}} : Steps.Verdict}

# LAW: stepping in goes on after its time limit if the robots are on line.
# ASSUMPTION TO CONFIRM: after 14 s the pair goes on to seat without standing exactly in
# place, as long as neither robot is more than 5 cm to the side of its lane.
law reach_times_out_and_goes_on:
  for in_place: Bool
  {Steps.decide(Steps.AtReach{in_place, True{}, False{}}) == Steps.Go{Steps.Seat{}, Steps.Same{}} : Steps.Verdict}

# LAW: seating the hands goes on after its time limit if no hand is off the bar.
# ASSUMPTION TO CONFIRM: see seat_goes_on_only_with_hands_on_the_bar. After 7 s, hands
# within 35 mm of the bar's centre line are accepted as seated.
law seat_times_out_and_goes_on:
  for seated: Bool
  {Steps.decide(Steps.AtSeat{seated, True{}, False{}}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}

# LAW: stepping back ends after its time limit, stepped back or not.
# ASSUMPTION TO CONFIRM: after 7 s in retreat the carry is declared finished if the bar
# is on the far rack, even if a robot has not got back to its mark.
law retreat_times_out_and_finishes:
  for back: Bool
  {Steps.decide(Steps.AtRetreat{back, True{}, True{}}) == Steps.Finish{} : Steps.Verdict}

# ==== BEGIN raw laws ====
#
# The raw layer of carry/steps.bend: the host passes what it measured, as whole numbers,
# and the comparisons with the thresholds are made by the proven code. These laws state the
# rules in the units of the readings. Every reading is any U32 whatever.
#
#   dmm  tenths of a millimetre      mdeg  thousandths of a degree     mN  millinewtons
#   dmrad  tenths of a milliradian   ticks  20 ms each, 1 on a step's first tick
#   a share is given as its distance from one half, in parts per ten thousand
#
# A reading tested with "less than" was rounded down by the host and one tested with "more
# than" was rounded up, so "U32.is_lt(tilt, 1500)" is "the tilt is less than 1.5 degrees"
# and "U32.is_gt(clear, 380)" is "the bar is more than 38.0 mm up". That the host measures
# and rounds correctly is outside these laws.
#
# ASSUMPTION TO CONFIRM (every limit in ticks, and every reading exactly on a limit): these
# laws keep what sim/carry.py did, to the tick. Its clock added 0.02 s a tick in floats and
# a step went on when the clock was PAST its limit. So "7 s" was passed on the 351st tick
# (7.02 s), and 10, 12 and 14 s on the 501st, 601st and 701st, while "45 s" was passed on
# the 2250th tick and "0.7 s" on the 35th, where the float sum lands just above the limit.
# And its comparisons were strict: a lean of exactly 22.000 degrees is not tipping, a robot
# exactly 50.0 mm off its lane is not off line, a hand exactly 35.0 mm from the bar is not
# off it. Say if a limit should be a whole number of seconds, or "at or past".

# ---- the lift check, in millimetres, degrees, per cent and ticks

# LAW: a bar that is not MORE than 38.0 mm above where it rested does not leave the rack:
# Lift's verdict is never to go on to Carry.
law raw_lift_needs_clearance:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {False{} == U32.is_gt(clear, 380) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), Steps.Carry{}) : Bool}

# LAW: a bar tilted 1.5 degrees or more, or rolled 2 degrees or more, does not leave the rack.
law raw_lift_needs_a_level_bar:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {False{} == Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), Steps.Carry{}) : Bool}

# LAW: with either robot's share 8 % or more from one half (outside 42 to 58 %), the bar
# does not leave the rack.
law raw_lift_needs_an_even_load:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {False{} == Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), Steps.Carry{}) : Bool}

# LAW: with the check having held for fewer than 30 ticks (0.6 s), the bar does not leave
# the rack.
law raw_lift_needs_the_hold:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {False{} == U32.is_ge(hold, 30) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), Steps.Carry{}) : Bool}

# LAW (the headline rule, in physical units): if Lift's verdict is to go on to Carry, then
# on that tick the bar was more than 38.0 mm up, tilted less than 1.5 degrees, rolled less
# than 2 degrees, each robot's share was less than 8 % from one half, and the check had
# held for 30 ticks or more.
law raw_lift_moves_off_only_within_limits:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), Steps.Carry{}) : Bool}
  {True{} == Bool.and(U32.is_gt(clear, 380), Bool.and(Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30)))) : Bool}

# LAW (liveness): with all of those inside their limits, the pair moves off.
law raw_lift_advances:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e1: {True{} == U32.is_gt(clear, 380) : Bool}
  for e2: {True{} == Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)) : Bool}
  for e3: {True{} == Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)) : Bool}
  for e4: {True{} == U32.is_ge(hold, 30) : Bool}
  {Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}

# LAW: the lift is called off only from its 501st tick on (the first tick on which the
# host's clock is past 10 s).
law raw_lift_gives_up_only_late:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {True{} == Steps.calls_off(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks})) : Bool}
  {True{} == U32.is_ge(ticks, 501) : Bool}

# LAW: the check whose yes answers the host counts into `hold` is exactly the three tests,
# with the same limits.
law raw_lift_check_is_the_three_tests:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  {Steps.lift_check(clear, tilt, roll, share_a, share_b) == Bool.and(U32.is_gt(clear, 380), Bool.and(Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)))) : Bool}

# ---- the watch, in degrees

# LAW (rule 2, in physical units): with a grip engaged and either carrier leaning more
# than 22 degrees from upright, the watch calls the carry off.
# ASSUMPTION TO CONFIRM: "more than", not "22 degrees or more". The code this replaces
# tested the cosine of the lean with "<", so a lean of exactly 22.000 degrees was not
# tipping; this keeps that. The reading is rounded up, so any lean above 22.000 trips it.
law raw_tipping_carrier_lets_go:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for e1: {True{} == U32.is_gt(grips, 0) : Bool}
  for e2: {True{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  {True{} == Steps.stops(Steps.watch_raw(down, grips, lean_a, lean_b)) : Bool}

# LAW: ... and with nobody on the ground it says it was for tipping.
law raw_tipping_is_called_off_as_tipping:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for e0: {False{} == U32.is_gt(down, 0) : Bool}
  for e1: {True{} == U32.is_gt(grips, 0) : Bool}
  for e2: {True{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  {Steps.watch_raw(down, grips, lean_a, lean_b) == Steps.CallOff{Steps.Tipped{}} : Steps.Watch}

# LAW: a robot on the ground ends the carry, whatever else was read.
law raw_fallen_robot_ends_the_carry:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for e: {True{} == U32.is_gt(down, 0) : Bool}
  {Steps.watch_raw(down, grips, lean_a, lean_b) == Steps.CallOff{Steps.Fell{}} : Steps.Watch}

# LAW (liveness): nobody down and neither robot leaning more than 22 degrees: the watch
# lets the step go ahead.
law raw_steady_pair_is_left_alone:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for e1: {False{} == U32.is_gt(down, 0) : Bool}
  for e2: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  {Steps.watch_raw(down, grips, lean_a, lean_b) == Steps.AllWell{} : Steps.Watch}

# LAW: with no grip engaged the lean is not looked at.
# ASSUMPTION TO CONFIRM: as lean_without_a_grip_is_not_an_alarm above; restated on readings.
law raw_lean_without_a_grip_is_not_an_alarm:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for e1: {False{} == U32.is_gt(down, 0) : Bool}
  for e2: {False{} == U32.is_gt(grips, 0) : Bool}
  {Steps.watch_raw(down, grips, lean_a, lean_b) == Steps.AllWell{} : Steps.Watch}

# ---- the set-down, in millimetres, newtons, degrees and ticks
#
# AMENDED 2026-12-06 (the seven laws of this section): the person approved "refuse to let go
# when the bar is not on the rack". The set-down check passed on height and load alone, and
# in the measured carries the hands opened on a bar lying 71 to 88 mm past the far rack,
# rolled 6.9 to 9.9 degrees on a post's edge. The lower reading now also carries how far the
# bar's centre is from the far rack fore-aft (`bar`, dmm, either way, rounded down) and how
# far its section is turned about its long axis (`roll`, mdeg, magnitude, rounded down), and
# "the bar is down" means down ON the rack: less than 30.0 mm from it and rolled less than
# 2 degrees. Each amended law says below what changed in it. The new laws about this are at
# the end of the raw block (`raw_lower_holds_a_bar_off_the_rack` and the five after it).
#
# ACCEPTED 2026-12-13: the person read the seven amendments of this section and accepted
# them as they stand.

# LAW: a bar 12.0 mm or more above its resting height is not let go: Lower's verdict is
# never to go on to LetGo.
# AMENDED 2026-12-06: the lower reading has two more fields (bar: the bar's distance from the
# far rack fore-aft, dmm; roll: mdeg), so this is now stated for every value of those two as
# well. What it says about the height, the load, the count and the clock is unchanged.
law raw_lower_holds_a_bar_that_is_up:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {False{} == U32.is_lt(up, 120) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}

# LAW: a bar the hands still carry 8 N or more of is not let go.
# AMENDED 2026-12-06: the lower reading has two more fields (bar: the bar's distance from the
# far rack fore-aft, dmm; roll: mdeg), so this is now stated for every value of those two as
# well. What it says about the height, the load, the count and the clock is unchanged.
law raw_lower_holds_a_loaded_bar:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {False{} == U32.is_lt(load, 8000) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}

# LAW: a bar that has rested for fewer than 16 ticks is not let go.
# AMENDED 2026-12-06: the lower reading has two more fields (bar: the bar's distance from the
# far rack fore-aft, dmm; roll: mdeg), so this is now stated for every value of those two as
# well. What it says about the height, the load, the count and the clock is unchanged.
law raw_lower_holds_until_settled:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {False{} == U32.is_ge(rest, 16) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}

# LAW (rule 7, in physical units): if Lower's verdict is to go on to LetGo, the bar was
# less than 12.0 mm above its resting height, less than 30.0 mm from the far rack fore-aft
# and rolled less than 2 degrees, the hands carried less than 8 N, and all of it had held
# for 16 ticks or more.
# AMENDED 2026-12-06: the conclusion now also gives the bar's distance from the far rack
# (less than 300 dmm) and its roll (less than 2000 mdeg), joined to the height as "down on
# the rack". Before, it gave height, load and count only, which is how a bar off the rack
# could be let go.
law raw_lower_lets_go_only_within_limits:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}
  {True{} == Bool.and(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), Bool.and(U32.is_lt(load, 8000), U32.is_ge(rest, 16))) : Bool}

# LAW (liveness): down on the rack, unloaded and settled, the pair goes on to letting go.
# AMENDED 2026-12-06: two more conditions, e4 (the bar less than 30.0 mm from the far rack)
# and e5 (rolled less than 2 degrees). Without them the law would demand that a bar off the
# rack be let go, which is what the person asked to stop.
law raw_lower_advances:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e1: {True{} == U32.is_lt(up, 120) : Bool}
  for e2: {True{} == U32.is_lt(load, 8000) : Bool}
  for e3: {True{} == U32.is_ge(rest, 16) : Bool}
  for e4: {True{} == U32.is_lt(bar, 300) : Bool}
  for e5: {True{} == U32.is_lt(roll, 2000) : Bool}
  {Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}

# LAW: the set-down is called off only from its 601st tick on (12 s).
# AMENDED 2026-12-06: the lower reading has two more fields (bar: the bar's distance from the
# far rack fore-aft, dmm; roll: mdeg), so this is now stated for every value of those two as
# well. What it says about the height, the load, the count and the clock is unchanged.
# In particular a bar that is off the rack does not call the set-down off any earlier.
law raw_lower_gives_up_only_late:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {True{} == Steps.calls_off(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks})) : Bool}
  {True{} == U32.is_ge(ticks, 601) : Bool}

# LAW: the check whose yes answers the host counts into `rest` is exactly the two tests:
# the bar is down on the rack (less than 12.0 mm above its resting height, less than 30.0 mm
# from the far rack fore-aft, rolled less than 2 degrees), and the hands carry less than 8 N.
# AMENDED 2026-12-06: the first test, "down", now has the bar's distance from the far rack
# and its roll in it, so the check takes those two readings as well. The law keeps its name;
# its two tests are "down on the rack" and "unloaded".
law raw_lower_check_is_the_two_tests:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  {Steps.lower_check(up, load, bar, roll) == Bool.and(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000)) : Bool}

# ---- seat and reach: the hands and the feet, in millimetres and degrees

# LAW: with a hand more than 35.0 mm from the bar's centre line, Seat never goes on to Grip.
law raw_seat_never_grips_with_a_hand_off_the_bar:
  for +hands: U32
  for +far: U32
  for +side_a: U32
  for +yaw_a: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == U32.is_gt(far, 350) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}), Steps.Grip{}) : Bool}

# LAW (rule 4, in physical units): if Seat's verdict is to go on to Grip, no hand was more
# than 35.0 mm from the bar's centre line, and either the hands were seated (every hand
# less than 12.0 mm from the centre line, each robot's hands less than 12.0 mm from centred
# on its slot, each robot less than 2.5 degrees from square, 25 ticks or more in the step)
# or the step was in its 351st tick or later.
# ASSUMPTION TO CONFIRM: as seat_goes_on_only_with_hands_on_the_bar above. After 7 s the
# 12 mm and 2.5 degree tests are skipped.
law raw_seat_goes_on_only_within_limits:
  for +hands: U32
  for +far: U32
  for +side_a: U32
  for +yaw_a: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}), Steps.Grip{}) : Bool}
  {True{} == Bool.and(Bool.or(Bool.and(U32.is_lt(hands, 120), Bool.and(Bool.and(U32.is_lt(side_a, 120), U32.is_lt(yaw_a, 2500)), Bool.and(Bool.and(U32.is_lt(side_b, 120), U32.is_lt(yaw_b, 2500)), U32.is_ge(ticks, 25)))), U32.is_ge(ticks, 351)), Bool.not(U32.is_gt(far, 350))) : Bool}

# LAW (liveness): hands seated and none off the bar, the pair goes on to closing them.
law raw_seat_advances:
  for +hands: U32
  for +far: U32
  for +side_a: U32
  for +yaw_a: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e1: {True{} == Bool.and(U32.is_lt(hands, 120), Bool.and(Bool.and(U32.is_lt(side_a, 120), U32.is_lt(yaw_a, 2500)), Bool.and(Bool.and(U32.is_lt(side_b, 120), U32.is_lt(yaw_b, 2500)), U32.is_ge(ticks, 25)))) : Bool}
  for e2: {False{} == U32.is_gt(far, 350) : Bool}
  {Steps.decide_raw(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}

# LAW: with either robot more than 50.0 mm to the side of its lane, Reach never goes on
# to Seat.
law raw_reach_never_goes_on_off_line:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +off_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +off_b: U32
  for +ticks: U32
  for e: {True{} == Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}), Steps.Seat{}) : Bool}

# LAW: if Reach's verdict is to go on to Seat, neither robot was more than 50.0 mm off
# its lane, and either both stood in place (less than 40.0 mm fore-aft, 20.0 mm sideways
# and 0.05 rad of heading from where they should) or the step was in its 701st tick or later.
# ASSUMPTION TO CONFIRM: as reach_times_out_and_goes_on above.
law raw_reach_goes_on_only_within_limits:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +off_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +off_b: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}), Steps.Seat{}) : Bool}
  {True{} == Bool.and(Bool.or(Bool.and(Bool.and(U32.is_lt(fore_a, 400), Bool.and(U32.is_lt(side_a, 200), U32.is_lt(yaw_a, 500))), Bool.and(U32.is_lt(fore_b, 400), Bool.and(U32.is_lt(side_b, 200), U32.is_lt(yaw_b, 500)))), U32.is_ge(ticks, 701)), Bool.not(Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)))) : Bool}

# LAW (liveness): both in place and on line, the pair brings its hands up to the bar.
law raw_reach_advances:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +off_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +off_b: U32
  for +ticks: U32
  for e1: {True{} == Bool.and(Bool.and(U32.is_lt(fore_a, 400), Bool.and(U32.is_lt(side_a, 200), U32.is_lt(yaw_a, 500))), Bool.and(U32.is_lt(fore_b, 400), Bool.and(U32.is_lt(side_b, 200), U32.is_lt(yaw_b, 500)))) : Bool}
  for e2: {False{} == Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)) : Bool}
  {Steps.decide_raw(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}) == Steps.Go{Steps.Seat{}, Steps.Same{}} : Steps.Verdict}

# ---- the other steps

# LAW: if Approach's verdict is to go on, both robots stood less than 120.0 mm fore-aft,
# 80.0 mm sideways and 0.12 rad of heading from their staging spots.
law raw_approach_goes_on_only_lined_up:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}), Steps.Prepare{}) : Bool}
  {True{} == Bool.and(Bool.and(U32.is_lt(fore_a, 1200), Bool.and(U32.is_lt(side_a, 800), U32.is_lt(yaw_a, 1200))), Bool.and(U32.is_lt(fore_b, 1200), Bool.and(U32.is_lt(side_b, 800), U32.is_lt(yaw_b, 1200)))) : Bool}

# LAW (liveness): lined up within those limits, the pair goes on.
law raw_approach_advances:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == Bool.and(Bool.and(U32.is_lt(fore_a, 1200), Bool.and(U32.is_lt(side_a, 800), U32.is_lt(yaw_a, 1200))), Bool.and(U32.is_lt(fore_b, 1200), Bool.and(U32.is_lt(side_b, 800), U32.is_lt(yaw_b, 1200)))) : Bool}
  {Steps.decide_raw(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}) == Steps.Go{Steps.Prepare{}, Steps.Same{}} : Steps.Verdict}

# LAW: the approach is called off only from its 2250th tick on (45 s).
law raw_approach_gives_up_only_late:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == Steps.calls_off(Steps.decide_raw(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks})) : Bool}
  {True{} == U32.is_ge(ticks, 2250) : Bool}

# LAW: if Ready's verdict is to go on, the step was in its 70th tick or later (1.4 s) and
# either the worst hand was less than 20.0 mm from its place or it was the 200th tick or later.
# ASSUMPTION TO CONFIRM: as ready_times_out_and_goes_on above.
law raw_ready_goes_on_only_within_limits:
  for +hands: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InReady{hands, ticks}), Steps.Reach{}) : Bool}
  {True{} == Bool.and(U32.is_ge(ticks, 70), Bool.or(U32.is_lt(hands, 200), U32.is_ge(ticks, 200))) : Bool}

# LAW (liveness): palms turned and hands in place, the pair steps in.
law raw_ready_advances:
  for +hands: U32
  for +ticks: U32
  for e1: {True{} == U32.is_ge(ticks, 70) : Bool}
  for e2: {True{} == U32.is_lt(hands, 200) : Bool}
  {Steps.decide_raw(Steps.InReady{hands, ticks}) == Steps.Go{Steps.Reach{}, Steps.Same{}} : Steps.Verdict}

# LAW (rule 4): before its 35th tick (0.7 s) the Grip step does not engage the grips.
law raw_grip_waits_for_the_hands_to_close:
  for +ticks: U32
  for e: {False{} == U32.is_ge(ticks, 35) : Bool}
  {Steps.decide_raw(Steps.InGrip{ticks}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}

# LAW (liveness): from its 35th tick on, the grips engage and the lift begins.
law raw_grip_closes_on_the_bar:
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 35) : Bool}
  {Steps.decide_raw(Steps.InGrip{ticks}) == Steps.Go{Steps.Lift{}, Steps.Engage{}} : Steps.Verdict}

# LAW: if Carry's verdict is to go on to Lower, the planned walk had at most 0.1 mm left,
# the bar was less than 30.0 mm from the far rack fore-aft, and the walk was in its 100th
# tick or later (2 s).
law raw_carry_goes_on_only_at_the_rack:
  for +left: U32
  for +bar: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InCarry{left, bar, ticks}), Steps.Lower{}) : Bool}
  {True{} == Bool.and(U32.is_le(left, 1), Bool.and(U32.is_lt(bar, 300), U32.is_ge(ticks, 100))) : Bool}

# LAW (liveness): at the far rack within those limits, the pair starts the set-down.
law raw_carry_advances:
  for +left: U32
  for +bar: U32
  for +ticks: U32
  for e: {True{} == Bool.and(U32.is_le(left, 1), Bool.and(U32.is_lt(bar, 300), U32.is_ge(ticks, 100))) : Bool}
  {Steps.decide_raw(Steps.InCarry{left, bar, ticks}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}

# LAW: the walk is called off only from its 3000th tick on (60 s).
law raw_carry_gives_up_only_late:
  for +left: U32
  for +bar: U32
  for +ticks: U32
  for e: {True{} == Steps.calls_off(Steps.decide_raw(Steps.InCarry{left, bar, ticks})) : Bool}
  {True{} == U32.is_ge(ticks, 3000) : Bool}

# LAW (rule 7): before its 23rd tick (0.45 s) LetGo holds on to the bar.
law raw_let_go_holds_until_the_hands_open:
  for +ticks: U32
  for e1: {False{} == U32.is_ge(ticks, 23) : Bool}
  for e2: {False{} == U32.is_ge(ticks, 75) : Bool}
  {Steps.decide_raw(Steps.InLetGo{ticks}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}

# LAW (liveness): from its 23rd tick and before its 75th, the grips are released.
law raw_let_go_opens_the_hands:
  for +ticks: U32
  for e1: {True{} == U32.is_ge(ticks, 23) : Bool}
  for e2: {False{} == U32.is_ge(ticks, 75) : Bool}
  {Steps.decide_raw(Steps.InLetGo{ticks}) == Steps.Go{Steps.LetGo{}, Steps.Release{}} : Steps.Verdict}

# LAW (liveness): from its 75th tick on (1.5 s), the pair steps back.
law raw_let_go_steps_back:
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 75) : Bool}
  {Steps.decide_raw(Steps.InLetGo{ticks}) == Steps.Go{Steps.Retreat{}, Steps.Release{}} : Steps.Verdict}

# LAW: if Retreat declares the carry finished, the bar's centre was above the rack top and
# less than 90.0 mm from the far rack fore-aft, and either both robots were less than
# 80.0 mm ahead of their step-back marks on the 115th tick or later, or it was the 351st
# tick or later.
# ASSUMPTION TO CONFIRM: as retreat_times_out_and_finishes above.
law raw_retreat_finishes_only_on_the_rack:
  for +ahead_a: U32
  for +ahead_b: U32
  for +over: U32
  for +bar: U32
  for +ticks: U32
  for e: {True{} == Steps.finishes(Steps.decide_raw(Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks})) : Bool}
  {True{} == Bool.and(Bool.or(Bool.and(Bool.and(U32.is_lt(ahead_a, 800), U32.is_lt(ahead_b, 800)), U32.is_ge(ticks, 115)), U32.is_ge(ticks, 351)), Bool.and(U32.is_gt(over, 0), U32.is_lt(bar, 900))) : Bool}

# LAW (liveness): stepped back with the bar on the far rack, the carry is finished.
law raw_retreat_finishes:
  for +ahead_a: U32
  for +ahead_b: U32
  for +over: U32
  for +bar: U32
  for +ticks: U32
  for e1: {True{} == Bool.and(Bool.and(U32.is_lt(ahead_a, 800), U32.is_lt(ahead_b, 800)), U32.is_ge(ticks, 115)) : Bool}
  for e2: {True{} == Bool.and(U32.is_gt(over, 0), U32.is_lt(bar, 900)) : Bool}
  {Steps.decide_raw(Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}) == Steps.Finish{} : Steps.Verdict}

# ---- the raw layer adds no decision of its own

# LAW: the decision on readings is the proven decision on the facts those readings give.
law raw_decides_on_the_facts:
  for r: Steps.Reading
  {Steps.decide_raw(r) == Steps.decide(Steps.facts_of(r)) : Steps.Verdict}

# LAW: the facts of a reading are facts about that reading's own step.
law raw_reading_keeps_its_step:
  for r: Steps.Reading
  {Steps.step_of(Steps.facts_of(r)) == Steps.step_in(r) : Steps.Step}

# LAW (rule 5, on readings): whatever was read, the verdict keeps the pair in its step or
# moves it to the very next one.
law raw_steps_go_forward_one_at_a_time:
  for r: Steps.Reading
  {True{} == Steps.in_order(Steps.step_in(r), Steps.decide_raw(r)) : Bool}

# LAW (rule 4, on readings): whatever was read, only the Grip step engages the grips.
law raw_only_the_grip_step_engages:
  for r: Steps.Reading
  for e: {True{} == Steps.engages(Steps.decide_raw(r)) : Bool}
  {Steps.step_in(r) == Steps.Grip{} : Steps.Step}

# LAW (rule 7, on readings): whatever was read, only the LetGo step releases the grips
# while the carry goes on.
law raw_planned_release_only_in_let_go:
  for r: Steps.Reading
  for e: {True{} == Steps.releases(Steps.decide_raw(r)) : Bool}
  {Steps.step_in(r) == Steps.LetGo{} : Steps.Step}

# ---- the monitor: the envelope the Lean model assumes, checked on every tick
#
# `Steps.guard_raw` is asked first on every tick, in place of the watch. It is the watch,
# and while a grip is engaged in lift, carry or lower it also compares six measured
# quantities with the largest values that delivered carries reached, times 1.25. A reading
# OVER its limit is outside the envelope.
#
# AMENDED 2026-12-12: the numbers in the three envelope laws and in the three laws about the
# bar's roll below were refitted, by the same rule, on 308 delivered carries of 312 measured
# on 2026-12-12, after the carry itself changed (the bar now rides clear of the pickup rack,
# the robots stand square at it, the set-down no longer overshoots). Nothing but the numbers
# changed in these laws. Before, from 237 delivered carries on 2026-12-06: lift 12000, 750,
# 3700, 34000, 660; carry 14000, 740, 3900, 41000, 1100; set-down 11000, 960, 4300, 47000,
# 940; roll in the carry 3700.
#
# ACCEPTED 2026-12-13: the person accepted these refitted numbers, in the three envelope
# laws and the three laws about the bar's roll, as they stand.
# `s` is the step the pair is in.

# LAW: the envelope of the lift: lean 9.9 degrees, a hand 42.0 mm from the bar's centre
# line, bar tilt 2.7 degrees, pitch rate 31 degrees a second, foot slip 0.59 m/s.
law mon_envelope_of_the_lift:
  {Steps.envelope_of(Steps.Lift{}) == Steps.Limits{9900, 420, 2700, 31000, 590} : Steps.Limits}

# LAW: the envelope of the carry: 15 degrees, 86.0 mm, 3.3 degrees, 41 degrees a second, 1.1 m/s.
law mon_envelope_of_the_carry:
  {Steps.envelope_of(Steps.Carry{}) == Steps.Limits{15000, 860, 3300, 41000, 1100} : Steps.Limits}

# LAW: the envelope of the set-down: 5.2 degrees, 34.0 mm, 1.9 degrees, 18 degrees a second, 0.11 m/s.
law mon_envelope_of_the_set_down:
  {Steps.envelope_of(Steps.Lower{}) == Steps.Limits{5200, 340, 1900, 18000, 110} : Steps.Limits}

# LAW: the steps that have an envelope are lift, carry and lower (the sixth, seventh and
# eighth steps), and no other.
law mon_envelope_is_watched_in_lift_carry_and_lower:
  for s: Steps.Step
  {Steps.monitored(s) == Bool.or(Nat.is_eq(Steps.rank(s), 5n), Bool.or(Nat.is_eq(Steps.rank(s), 6n), Nat.is_eq(Steps.rank(s), 7n))) : Bool}

# LAW: the bar's roll is part of the envelope in the carry and in no other step.
law mon_roll_is_watched_in_the_carry_only:
  for s: Steps.Step
  {Steps.watches_roll(s) == Nat.is_eq(Steps.rank(s), 6n) : Bool}

# LAW: in a step with an envelope, with a grip engaged, a carrier leaning more than the
# step's limit ends the carry (the host releases the grips on every such answer).
law mon_lean_outside_calls_off:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for em: {True{} == Steps.monitored(s) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for e: {True{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  {True{} == Steps.ends(Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll)) : Bool}

# LAW: ... so does a hand further from the bar's centre line than the step's limit.
law mon_hand_outside_calls_off:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for em: {True{} == Steps.monitored(s) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for e: {True{} == U32.is_gt(hand, Steps.hand_max(s)) : Bool}
  {True{} == Steps.ends(Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll)) : Bool}

# LAW: ... a bar tilted more than the step's limit.
law mon_tilt_outside_calls_off:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for em: {True{} == Steps.monitored(s) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for e: {True{} == U32.is_gt(tilt, Steps.tilt_max(s)) : Bool}
  {True{} == Steps.ends(Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll)) : Bool}

# LAW: ... a carrier pitching faster than the step's limit.
law mon_pitch_rate_outside_calls_off:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for em: {True{} == Steps.monitored(s) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for e: {True{} == U32.is_gt(rate, Steps.rate_max(s)) : Bool}
  {True{} == Steps.ends(Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll)) : Bool}

# LAW: ... a standing foot sliding faster than the step's limit.
law mon_slip_outside_calls_off:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for em: {True{} == Steps.monitored(s) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for e: {True{} == U32.is_gt(slip, Steps.slip_max(s)) : Bool}
  {True{} == Steps.ends(Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll)) : Bool}

# LAW: ... and, in the carry, a bar rolled more than 3.2 degrees about its long axis.
law mon_roll_outside_calls_off:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for e: {True{} == U32.is_gt(roll, 3200) : Bool}
  {True{} == Steps.ends(Steps.guard_raw(Steps.Carry{}, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll)) : Bool}

# LAW: the answer names what broke. Nobody down, nobody past 22 degrees, a grip engaged,
# a step with an envelope, a carrier leaning more than its limit: "outside: lean".
law mon_names_the_lean:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for em: {True{} == Steps.monitored(s) : Bool}
  for e: {True{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}

# LAW: ... the lean inside and a hand outside: "outside: hand".
law mon_names_the_hand:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for em: {True{} == Steps.monitored(s) : Bool}
  for e1: {False{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  for e: {True{} == U32.is_gt(hand, Steps.hand_max(s)) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}

# LAW: ... lean and hands inside, the bar's tilt outside: "outside: tilt".
law mon_names_the_tilt:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for em: {True{} == Steps.monitored(s) : Bool}
  for e1: {False{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  for e2: {False{} == U32.is_gt(hand, Steps.hand_max(s)) : Bool}
  for e: {True{} == U32.is_gt(tilt, Steps.tilt_max(s)) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}

# LAW: ... those inside, the pitch rate outside: "outside: pitch rate".
law mon_names_the_pitch_rate:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for em: {True{} == Steps.monitored(s) : Bool}
  for e1: {False{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  for e2: {False{} == U32.is_gt(hand, Steps.hand_max(s)) : Bool}
  for e3: {False{} == U32.is_gt(tilt, Steps.tilt_max(s)) : Bool}
  for e: {True{} == U32.is_gt(rate, Steps.rate_max(s)) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}

# LAW: ... those inside, the foot slip outside: "outside: slip".
law mon_names_the_slip:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for em: {True{} == Steps.monitored(s) : Bool}
  for e1: {False{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  for e2: {False{} == U32.is_gt(hand, Steps.hand_max(s)) : Bool}
  for e3: {False{} == U32.is_gt(tilt, Steps.tilt_max(s)) : Bool}
  for e4: {False{} == U32.is_gt(rate, Steps.rate_max(s)) : Bool}
  for e: {True{} == U32.is_gt(slip, Steps.slip_max(s)) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}

# LAW: ... and in the carry, with lean at most 15 degrees, hands at most 86.0 mm off, tilt
# at most 3.3 degrees, pitch rate at most 41 degrees a second, slip at most 1.1 m/s, and
# the bar rolled more than 3.2 degrees: "outside: roll".
law mon_names_the_roll:
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for e1: {False{} == Bool.or(U32.is_gt(lean_a, 15000), U32.is_gt(lean_b, 15000)) : Bool}
  for e2: {False{} == U32.is_gt(hand, 860) : Bool}
  for e3: {False{} == U32.is_gt(tilt, 3300) : Bool}
  for e4: {False{} == U32.is_gt(rate, 41000) : Bool}
  for e5: {False{} == U32.is_gt(slip, 1100) : Bool}
  for e: {True{} == U32.is_gt(roll, 3200) : Bool}
  {Steps.guard_raw(Steps.Carry{}, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}

# LAW (liveness): nobody down, nobody past 22 degrees and everything inside the step's
# envelope: the step goes on.
law mon_inside_the_envelope_goes_on:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for et: {False{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  for e1: {False{} == Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))) : Bool}
  for e2: {False{} == U32.is_gt(hand, Steps.hand_max(s)) : Bool}
  for e3: {False{} == U32.is_gt(tilt, Steps.tilt_max(s)) : Bool}
  for e4: {False{} == U32.is_gt(rate, Steps.rate_max(s)) : Bool}
  for e5: {False{} == U32.is_gt(slip, Steps.slip_max(s)) : Bool}
  for e6: {False{} == Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Proceed{} : Steps.Guard}

# LAW: with no grip engaged and nobody down, the monitor is silent whatever it reads.
law mon_is_silent_without_the_grips:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {False{} == U32.is_gt(grips, 0) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Proceed{} : Steps.Guard}

# LAW: in a step without an envelope the guard is the watch and nothing more.
law mon_watches_only_lift_carry_and_lower:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for em: {False{} == Steps.monitored(s) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.of_watch(Steps.watch_raw(down, grips, lean_a, lean_b)) : Steps.Guard}

# LAW: a robot on the ground comes first: the answer is the watch's "fell".
law mon_fallen_robot_comes_first:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for e: {True{} == U32.is_gt(down, 0) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Alarm{Steps.Fell{}} : Steps.Guard}

# LAW: tipping past 22 degrees with a grip engaged is still called off as tipping, before
# the envelope is looked at.
law mon_tipping_comes_before_the_envelope:
  for +s: Steps.Step
  for +down: U32
  for +grips: U32
  for +lean_a: U32
  for +lean_b: U32
  for +hand: U32
  for +tilt: U32
  for +rate: U32
  for +slip: U32
  for +roll: U32
  for ef: {False{} == U32.is_gt(down, 0) : Bool}
  for eh: {True{} == U32.is_gt(grips, 0) : Bool}
  for et: {True{} == Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)) : Bool}
  {Steps.guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll) == Steps.Alarm{Steps.Tipped{}} : Steps.Guard}

# ---- the release guard: the bar is let go as delivered only when it is on the far rack
#
# Added 2026-12-06 with the person's word ("refuse to let go when the bar is not on the
# rack"). `bar` is how far the bar's centre is from the far rack fore-aft, either way, in
# dmm, and `roll` how far its section is turned about its long axis, in mdeg; both rounded
# down by the host, so a reading on a limit does not pass. The limits (30.0 mm, 2 degrees)
# are measurements: see LOWER_BAR and LOWER_ROLL in carry/steps.bend and sim/carry.py.
# What these laws do not say: that the host measures the bar's place and roll correctly,
# and that the bar is still there 22 ticks later when LetGo opens the grips (LetGo goes by
# its clock alone: raw_let_go_opens_the_hands).

# LAW: a bar whose centre is 30.0 mm or more from the far rack, fore-aft, is not let go:
# Lower's verdict is never to go on to LetGo, whatever its height, the load and the clock.
law raw_lower_holds_a_bar_off_the_rack:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {False{} == U32.is_lt(bar, 300) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}

# LAW: a bar rolled 2 degrees or more about its long axis is not let go.
law raw_lower_holds_a_rolled_bar:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {False{} == U32.is_lt(roll, 2000) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}

# LAW (the release guard, in physical units): if Lower's verdict is to go on to LetGo, the
# bar's centre was less than 30.0 mm from the far rack and it was rolled less than 2 degrees.
law raw_lower_lets_go_only_on_the_rack:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e: {True{} == Steps.goes_to(Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}), Steps.LetGo{}) : Bool}
  {True{} == Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000)) : Bool}

# LAW (what happens instead): with the bar off the rack or rolled, and before the 601st
# tick, Lower stays in Lower with the grips as they are. The pair keeps hold of the bar; it
# is neither let go nor called off.
# ASSUMPTION TO CONFIRM: holding on is the answer chosen for "down but not on the rack". The
# host goes on servoing the bar toward the rack meanwhile; that it gets there is not a law.
law raw_lower_keeps_hold_of_a_bar_off_the_rack:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e1: {False{} == Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000)) : Bool}
  for e2: {False{} == U32.is_ge(ticks, 601) : Bool}
  {Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}

# LAW: ... and from the 601st tick on (12 s) the carry is called off as not set down. A bar
# off the rack is never passed on to LetGo as delivered, and the set-down's only other way
# out is the timeout it already had.
# ASSUMPTION TO CONFIRM: as lower_times_out_and_lets_go above. The timeout releases the
# grips where the robots stand, so a bar off the rack is then dropped, and said to be.
law raw_lower_off_the_rack_ends_as_not_set_down:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e1: {False{} == Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000)) : Bool}
  for e2: {True{} == U32.is_ge(ticks, 601) : Bool}
  {Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}) == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}

# LAW (liveness): a bar that the check says is resting on the rack on this tick, and has
# been for 16 ticks or more, is let go: the pair goes on to LetGo. So a guard that never
# lets go cannot pass.
law raw_lower_lets_go_of_a_bar_resting_on_the_rack:
  for +up: U32
  for +load: U32
  for +bar: U32
  for +roll: U32
  for +rest: U32
  for +ticks: U32
  for e1: {True{} == Steps.lower_check(up, load, bar, roll) : Bool}
  for e2: {True{} == U32.is_ge(rest, 16) : Bool}
  {Steps.decide_raw(Steps.InLower{up, load, bar, roll, rest, ticks}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}

# ---- every time limit binds
#
# Added 2026-12-26 with the person's word. The "only late" laws above say that a limit does
# not strike early. These say that it strikes: from the limit's own tick on, whatever else
# was read, the verdict does not keep the pair in the step. With the laws that say where a
# step may go, that leaves going on, calling the carry off or, in Retreat, finishing. Before
# them a limit could be moved later and no law objected. Lower has its own law for this,
# raw_lower_off_the_rack_ends_as_not_set_down; Grip and LetGo go by their clocks alone.
# What they do not say: that the host counts the ticks correctly.

# LAW: the approach is over by its 2250th tick (45 s): lined up, the pair goes on; not
# lined up, the carry is called off.
law raw_approach_ends_at_its_limit:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 2250) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}), Steps.Approach{}) : Bool}

# LAW: Ready is over by its 200th tick (4 s), hands in place or not. The first premise is
# the 1.4 s the palms need to turn; it holds on every tick from the 70th on.
law raw_ready_ends_at_its_limit:
  for +hands: U32
  for +ticks: U32
  for e1: {True{} == U32.is_ge(ticks, 70) : Bool}
  for e2: {True{} == U32.is_ge(ticks, 200) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InReady{hands, ticks}), Steps.Prepare{}) : Bool}

# LAW: stepping in is over by its 701st tick (14 s): on line, the pair goes on; off line,
# the carry is called off.
law raw_reach_ends_at_its_limit:
  for +fore_a: U32
  for +side_a: U32
  for +yaw_a: U32
  for +off_a: U32
  for +fore_b: U32
  for +side_b: U32
  for +yaw_b: U32
  for +off_b: U32
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 701) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}), Steps.Reach{}) : Bool}

# LAW: seating the hands is over by its 351st tick (7 s): with no hand off the bar the pair
# goes on; with one off it, the carry is called off.
law raw_seat_ends_at_its_limit:
  for +hands: U32
  for +far: U32
  for +side_a: U32
  for +yaw_a: U32
  for +side_b: U32
  for +yaw_b: U32
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 351) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}), Steps.Seat{}) : Bool}

# LAW: the lift is over by its 501st tick (10 s): the check passes and the pair moves off,
# or the carry is called off.
law raw_lift_ends_at_its_limit:
  for +clear: U32
  for +tilt: U32
  for +roll: U32
  for +share_a: U32
  for +share_b: U32
  for +hold: U32
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 501) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), Steps.Lift{}) : Bool}

# LAW: the walk with the bar is over by its 3000th tick (60 s): at the far rack the set-down
# starts; anywhere else the carry is called off.
law raw_carry_ends_at_its_limit:
  for +left: U32
  for +bar: U32
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 3000) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InCarry{left, bar, ticks}), Steps.Carry{}) : Bool}

# LAW: stepping back is over by its 351st tick (7 s): with the bar on the far rack the carry
# is finished; with it anywhere else, the carry is called off.
law raw_retreat_ends_at_its_limit:
  for +ahead_a: U32
  for +ahead_b: U32
  for +over: U32
  for +bar: U32
  for +ticks: U32
  for e: {True{} == U32.is_ge(ticks, 351) : Bool}
  {False{} == Steps.goes_to(Steps.decide_raw(Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}), Steps.Retreat{}) : Bool}

# ==== END raw laws ====

# ==== BEGIN fleet laws ====
# ==== the two robots' modes as one machine (gate/fleet.bend) ====================
#
# The gate's laws above are about one spoken command and one robot. These are about
# everything that changes a mode, for both robots at once: `Fleet.step(state, happening)`
# is the whole mode machine and `Fleet.run` is step after step. sim/world.py keeps one
# state, reports what happened and takes the new state; it writes no mode itself.
#
# How to read them:
#   Fleet.pair(r, me, other)   the state in which robot r is doing `me` and the other
#                              robot is doing `other`
#   Fleet.Said{r, order}       robot r is told to walk, stop, fall, get up or call
#   Fleet.CarryAsked{}         both are asked to carry the beam
#   Fleet.Felt{r, physics}     the host reports physics for robot r (it landed, it arrived...)
#   Fleet.CarryOver{}          the host reports that the carry has ended
# A `Doing` is a mode plus what the host remembers in that mode: Still (idle),
# Afoot{following} (walking), Called{together} (coming), Tumbling (falling), Floored
# (down), Rising{then_walk} (getting up), Hauling (carrying). `Fleet.mode` gives the mode.
#
# WHEN a physics event has happened is measured in Python (thresholds, timers) and is
# outside these laws. They say what the modes do once it is reported.
#
# The joint events, the only ones that can change the mode of a robot they are not about:
#   Fleet.CarryAsked{}                 starts the carry for both
#   Fleet.CarryOver{}                  ends it for both
#   Fleet.Said{r, Fleet.SayCall{..}}   makes the other robot come
#   Fleet.Felt{r, Fleet.Toppled{}}     of a carrier: ends the carry for the other robot too
#   Fleet.Felt{r, Fleet.Arrived{}}     may start the other robot walking (ASSUMPTION TO
#                                      CONFIRM, see fleet_arrival_starts_the_walk_together)
# (Bend wants every import before the first law, so `Fleet` is imported at the top.)

# ---- rule 1: carrying is joint

# LAW (rule 1): from the start (both idle), after any sequence of happenings whatever,
# Alpha is carrying if and only if Bravo is carrying.
law fleet_carrying_is_joint:
  for hs: List<&2, Fleet.Happening>
  {Fleet.is_carrying(Fleet.mode_of(Fleet.run(hs, Fleet.start()), Fleet.Alpha{})) == Fleet.is_carrying(Fleet.mode_of(Fleet.run(hs, Fleet.start()), Fleet.Bravo{})) : Bool}

# ---- rule 2: down is left only by getting up

# LAW (rule 2): a robot that is down is, after the next happening, down or getting up:
# whatever the other robot is doing, and whatever happens, to it, to the other or to both.
# (This holds in every state, so also in every state a run can reach.)
law fleet_down_leaves_only_by_getting_up:
  for r: Fleet.Robot
  for other: Fleet.Doing
  for h: Fleet.Happening
  {True{} == Fleet.down_or_getting_up(Fleet.mode_of(Fleet.step(Fleet.pair(r, Fleet.Floored{}, other), h), r)) : Bool}

# ---- rule 3: a refused command changes nothing, for either robot

# LAW (rule 3): a spoken command that the gate refuses for the robot it is given to
# leaves the whole state as it was.
law fleet_refused_order_changes_nothing:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for o: Fleet.Order
  for e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(me), Fleet.action(o))) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, o}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 3): a call that the other robot cannot answer (the gate refuses its "come")
# is refused whole: the whole state stays as it was.
law fleet_unanswered_call_changes_nothing:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for together: Bool
  for e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(other), Gate.Come{})) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, Fleet.SayCall{together}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 3): a carry request that the gate refuses for either robot starts the carry
# for neither: the whole state stays as it was.
law fleet_refused_carry_changes_nothing:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(me), Gate.Carry{})) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.CarryAsked{}) == Fleet.pair(r, me, other) : Fleet.Both}

# ---- rule 4: one robot's command or physics never changes the other robot's mode,
# except in the joint events listed above

# LAW (rule 4): walk, stop, fall and get up, said to one robot, never change the other
# robot's mode.
law fleet_orders_leave_the_other_alone:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for o: Fleet.Order
  for e: {False{} == Fleet.is_call(o) : Bool}
  {Fleet.mode_of(Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, o}), Fleet.partner(r)) == Fleet.mode(other) : Gate.Mode}

# LAW (rule 4, the call): a call changes the other robot's mode exactly as the gate
# decides "come" for it: it comes if it is on its feet, and is left as it was if not.
law fleet_call_brings_the_other:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for together: Bool
  {Fleet.mode_of(Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, Fleet.SayCall{together}}), Fleet.partner(r)) == Gate.next(Fleet.mode(other), Gate.Come{}) : Gate.Mode}

# LAW (rule 4): physics reported for one robot never changes the other robot's mode,
# for every physics event but an arrival and a topple (the next three laws).
law fleet_physics_leaves_the_other_alone:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for p: Fleet.Physics
  for e: {False{} == Fleet.reaches_other(p) : Bool}
  {Fleet.mode_of(Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, p}), Fleet.partner(r)) == Fleet.mode(other) : Gate.Mode}

# LAW (rule 4): a robot that topples while it is not carrying does not change the other
# robot's mode.
law fleet_topple_off_the_carry_leaves_the_other_alone:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_carrying(Fleet.mode(me)) : Bool}
  {Fleet.mode_of(Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Toppled{}}), Fleet.partner(r)) == Fleet.mode(other) : Gate.Mode}

# LAW (rule 4): an arrival changes the other robot's mode only if that robot is idle.
# ASSUMPTION TO CONFIRM: the rules name two joint events, the carry and the call. The code
# has this third one: a robot called with "walk together" that arrives beside an idle
# caller starts the caller walking (fleet_arrival_starts_the_walk_together).
law fleet_arrival_moves_the_other_only_from_idle:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_idle(Fleet.mode(other)) : Bool}
  {Fleet.mode_of(Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Arrived{}}), Fleet.partner(r)) == Fleet.mode(other) : Gate.Mode}

# ---- rule 5: a physics event applies only from the mode it belongs to; anywhere else it
# changes nothing, for either robot

# LAW (rule 5): a fall settles only from falling.
law fleet_landing_only_from_falling:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_falling(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Landed{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): a robot catches itself only from falling.
law fleet_steadying_only_from_falling:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_falling(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Steadied{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): a get-up finishes only from getting up.
law fleet_standing_up_only_from_getting_up:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_getting_up(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Stood{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): a walk ends only from walking.
law fleet_walk_ends_only_from_walking:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_walking(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.WalkEnded{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): a robot arrives only from coming.
law fleet_arrival_only_from_coming:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_coming(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Arrived{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): a robot gives up coming only from coming.
law fleet_giving_up_only_from_coming:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_coming(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.GaveUp{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): a topple applies only to a robot on its feet (idle, walking, coming) or
# carrying. A robot that is falling, down or getting up is on the ground already or on
# its way there or back: the report changes nothing.
law fleet_toppling_only_from_feet_or_carry:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Bool.or(Gate.on_its_feet(Fleet.mode(me)), Fleet.is_carrying(Fleet.mode(me))) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Toppled{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): the follower's check applies only from walking.
law fleet_follow_check_only_from_walking:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_walking(Fleet.mode(me)) : Bool}
  {Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.FollowCheck{}}) == Fleet.pair(r, me, other) : Fleet.Both}

# LAW (rule 5): the follower's check changes nothing for a robot that walks on its own.
law fleet_follow_check_leaves_a_lone_walker:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.step(Fleet.pair(r, Fleet.Afoot{False{}}, other), Fleet.Felt{r, Fleet.FollowCheck{}}) == Fleet.pair(r, Fleet.Afoot{False{}}, other) : Fleet.Both}

# LAW (rule 5): the end of a carry changes only a robot that is carrying.
law fleet_carry_ends_only_for_carriers:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_carrying(Fleet.mode(me)) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, me, other), Fleet.CarryOver{}), r) == me : Fleet.Doing}

# ---- rule 6: toppling

# LAW (rule 6): a robot on its feet that topples is down. (It goes straight to down, not
# through falling: falling is the mode of a robot that was told to fall.)
law fleet_topple_on_its_feet_goes_down:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {True{} == Gate.on_its_feet(Fleet.mode(me)) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, me, other), Fleet.Felt{r, Fleet.Toppled{}}), r) == Fleet.Floored{} : Fleet.Doing}

# LAW (rule 6, tied to rule 1): a carrier that topples is down, and the carry ends for
# BOTH: the other carrier stands idle. Nobody is left carrying alone.
# ASSUMPTION TO CONFIRM: this is the safe reading, not what sim/world.py's own topple check
# did. That check put the fallen carrier down and left the other robot's mode at carrying
# until the carry's own watch ended it one tick later. The watch runs first in every tick,
# so the old path could not be reached in a run; the machine closes it anyway.
law fleet_topple_in_a_carry_ends_it_for_both:
  for r: Fleet.Robot
  {Fleet.step(Fleet.pair(r, Fleet.Hauling{}, Fleet.Hauling{}), Fleet.Felt{r, Fleet.Toppled{}}) == Fleet.pair(r, Fleet.Floored{}, Fleet.Still{}) : Fleet.Both}

# ---- rule 7: liveness, so that a machine which does nothing cannot pass

# LAW (rule 7): both robots can always be brought back to idle. From EVERY state (so from
# every state a run can reach), these nine happenings end with both robots idle: the
# carry ends; then for each robot in turn: it lands, it is told to get up, the get-up
# finishes, it is told to stop. (Each mode has its recovering happening among them:
# carrying the first, falling the landing, down the get-up, getting up its finish, and
# walking, coming and getting-up-then-walking the stop.)
law fleet_both_can_always_return_to_idle:
  for s: Fleet.Both
  {Fleet.run([Fleet.CarryOver{}, Fleet.Felt{Fleet.Alpha{}, Fleet.Landed{}}, Fleet.Said{Fleet.Alpha{}, Fleet.SayGetUp{False{}}}, Fleet.Felt{Fleet.Alpha{}, Fleet.Stood{}}, Fleet.Said{Fleet.Alpha{}, Fleet.SayStop{}}, Fleet.Felt{Fleet.Bravo{}, Fleet.Landed{}}, Fleet.Said{Fleet.Bravo{}, Fleet.SayGetUp{False{}}}, Fleet.Felt{Fleet.Bravo{}, Fleet.Stood{}}, Fleet.Said{Fleet.Bravo{}, Fleet.SayStop{}}], s) == Fleet.start() : Fleet.Both}

# LAW (rule 7, and rule 3 for the robot spoken to): after a spoken command the robot it
# was given to is in exactly the mode the gate names: the new mode if the gate allows the
# command, its old mode if the gate refuses it.
# ASSUMPTION TO CONFIRM: this covers the five commands the voice agent can give one robot
# (walk, stop, fall, get up, call). The gate also has "carry" and "come" for one robot;
# the machine uses those two verdicts only inside the joint events (the carry request
# needs "carry" allowed for both, a call needs "come" allowed for the other robot), so no
# single robot can be put into carrying or coming by a command of its own.
law fleet_order_changes_the_mode_as_the_gate_says:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for o: Fleet.Order
  {Fleet.mode_of(Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, o}), r) == Gate.next(Fleet.mode(me), Fleet.action(o)) : Gate.Mode}

# LAW (rule 7): what is said with a command is remembered. A robot told "get up, then
# walk" is getting up to walk; told only "get up", it is getting up to stand.
law fleet_get_up_remembers_then_walk:
  for r: Fleet.Robot
  for other: Fleet.Doing
  for then_walk: Bool
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Floored{}, other), Fleet.Said{r, Fleet.SayGetUp{then_walk}}), r) == Fleet.Rising{then_walk} : Fleet.Doing}

# LAW (rule 7): a robot on its feet that is called is coming, to walk together or not as
# the caller said.
law fleet_call_remembers_together:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for together: Bool
  for e: {True{} == Gate.on_its_feet(Fleet.mode(other)) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, Fleet.SayCall{together}}), Fleet.partner(r)) == Fleet.Called{together} : Fleet.Doing}

# LAW (rule 7): a robot on its feet that is told to walk is walking on its own: it follows
# nobody, whatever it was doing.
law fleet_walk_follows_nobody:
  for r: Fleet.Robot
  for me: Fleet.Doing
  for other: Fleet.Doing
  for e: {True{} == Gate.on_its_feet(Fleet.mode(me)) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, me, other), Fleet.Said{r, Fleet.SayWalk{}}), r) == Fleet.Afoot{False{}} : Fleet.Doing}

# LAW (rule 7): asked to carry with both robots on their feet, both are carrying.
law fleet_carry_starts_for_both:
  for a: Fleet.Doing
  for b: Fleet.Doing
  for e: {True{} == Bool.and(Gate.on_its_feet(Fleet.mode(a)), Gate.on_its_feet(Fleet.mode(b))) : Bool}
  {Fleet.step(Fleet.Both{a, b}, Fleet.CarryAsked{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}

# LAW (rule 7): when the carry ends, a carrier stands idle, whatever the other robot is
# doing. (For the two carriers of a carry: both stand idle.)
law fleet_carry_ends_for_a_carrier:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Hauling{}, other), Fleet.CarryOver{}), r) == Fleet.Still{} : Fleet.Doing}

# LAW (rule 7): a falling robot that lands is down.
law fleet_fall_settles:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Tumbling{}, other), Fleet.Felt{r, Fleet.Landed{}}), r) == Fleet.Floored{} : Fleet.Doing}

# LAW (rule 7): a falling robot that catches itself stands idle.
law fleet_fall_caught:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Tumbling{}, other), Fleet.Felt{r, Fleet.Steadied{}}), r) == Fleet.Still{} : Fleet.Doing}

# LAW (rule 7): a get-up that finishes leaves the robot standing idle.
law fleet_get_up_finishes:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Rising{False{}}, other), Fleet.Felt{r, Fleet.Stood{}}), r) == Fleet.Still{} : Fleet.Doing}

# LAW (rule 7): a robot told "get up, then walk" is walking when the get-up finishes, and
# following nobody.
law fleet_get_up_then_walk_walks:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Rising{True{}}, other), Fleet.Felt{r, Fleet.Stood{}}), r) == Fleet.Afoot{False{}} : Fleet.Doing}

# LAW (rule 7): a walk that ends leaves the robot standing idle.
law fleet_walk_ends:
  for r: Fleet.Robot
  for following: Bool
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Afoot{following}, other), Fleet.Felt{r, Fleet.WalkEnded{}}), r) == Fleet.Still{} : Fleet.Doing}

# LAW (rule 7): a robot called without "walk together" stands idle when it arrives.
law fleet_lone_arrival_stands:
  for r: Fleet.Robot
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Called{False{}}, other), Fleet.Felt{r, Fleet.Arrived{}}), r) == Fleet.Still{} : Fleet.Doing}

# LAW (rule 7): a robot that gives up coming stands idle.
law fleet_coming_gives_up:
  for r: Fleet.Robot
  for together: Bool
  for other: Fleet.Doing
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Called{together}, other), Fleet.Felt{r, Fleet.GaveUp{}}), r) == Fleet.Still{} : Fleet.Doing}

# ---- what sim/world.py does that the seven rules did not say
#
# Walking together. Each of these is the code's behaviour as it stood when the modes were
# moved here, stated so that it cannot change unnoticed. Each is an ASSUMPTION TO CONFIRM:
# strike or change the law if the behaviour is not wanted, and the code must then follow.

# LAW: a robot called with "walk together" that arrives beside an idle caller starts both
# walking: the caller walks, the arrival walks and follows it.
# ASSUMPTION TO CONFIRM: this is a joint event the rules do not list (see rule 4).
law fleet_arrival_starts_the_walk_together:
  for r: Fleet.Robot
  {Fleet.step(Fleet.pair(r, Fleet.Called{True{}}, Fleet.Still{}), Fleet.Felt{r, Fleet.Arrived{}}) == Fleet.pair(r, Fleet.Afoot{True{}}, Fleet.Afoot{False{}}) : Fleet.Both}

# LAW: beside a caller that is already walking, the arrival walks and follows it, and the
# caller goes on as it was.
# ASSUMPTION TO CONFIRM: as the code does; part of walking together.
law fleet_arrival_joins_a_walking_caller:
  for r: Fleet.Robot
  for following: Bool
  {Fleet.step(Fleet.pair(r, Fleet.Called{True{}}, Fleet.Afoot{following}), Fleet.Felt{r, Fleet.Arrived{}}) == Fleet.pair(r, Fleet.Afoot{True{}}, Fleet.Afoot{following}) : Fleet.Both}

# LAW: beside a caller that is neither idle nor walking (it is coming, falling, down,
# getting up or carrying) the arrival waits: it stands idle.
# ASSUMPTION TO CONFIRM: it is not started later, when the caller is free again.
law fleet_arrival_waits_for_a_busy_caller:
  for r: Fleet.Robot
  for other: Fleet.Doing
  for e: {False{} == Bool.or(Fleet.is_idle(Fleet.mode(other)), Fleet.is_walking(Fleet.mode(other))) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Called{True{}}, other), Fleet.Felt{r, Fleet.Arrived{}}), r) == Fleet.Still{} : Fleet.Doing}

# LAW: a follower stops, idle, when the robot it follows is no longer walking.
# ASSUMPTION TO CONFIRM: the rules do not mention it. The host asks this every tick of a
# walking follower; it is not a measurement, the machine alone decides it. The follower
# stops on its own next tick, not in the step that stopped its leader, so rule 4 holds.
law fleet_follower_stops_with_its_leader:
  for r: Fleet.Robot
  for other: Fleet.Doing
  for e: {False{} == Fleet.is_walking(Fleet.mode(other)) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Afoot{True{}}, other), Fleet.Felt{r, Fleet.FollowCheck{}}), r) == Fleet.Still{} : Fleet.Doing}

# LAW: a follower whose leader is walking goes on walking and following.
law fleet_follower_keeps_up_with_its_leader:
  for r: Fleet.Robot
  for other: Fleet.Doing
  for e: {True{} == Fleet.is_walking(Fleet.mode(other)) : Bool}
  {Fleet.at(Fleet.step(Fleet.pair(r, Fleet.Afoot{True{}}, other), Fleet.Felt{r, Fleet.FollowCheck{}}), r) == Fleet.Afoot{True{}} : Fleet.Doing}

# LAW: two robots can each be following the other (each called the other in turn). When
# one of them is taken out of its walk by a command, the other stops following it, and
# goes on walking alone.
# ASSUMPTION TO CONFIRM: found in the code, not asked for. Whether two robots should ever
# follow each other is a question for the person.
law fleet_leaving_ends_a_mutual_following:
  for r: Fleet.Robot
  {Fleet.step(Fleet.pair(r, Fleet.Afoot{True{}}, Fleet.Afoot{True{}}), Fleet.Said{r, Fleet.SayStop{}}) == Fleet.pair(r, Fleet.Still{}, Fleet.Afoot{False{}}) : Fleet.Both}
# ==== END fleet laws ====
