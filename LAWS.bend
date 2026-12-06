# The laws of the robots' command gate (gate/gate.bend). A person owns this
# file; an agent does not edit a law to make a proof pass. PROOF.bend must
# prove every one: `bend PROOF.bend` is the gate.
#
# These cover spoken commands only. What the physics does to a robot on its
# own (it topples, the get-up finishes) is host code in sim/world.py.
import Base
import ./gate/gate.bend as Gate
import ./carry/steps.bend as Steps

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
