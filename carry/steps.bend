# Step-to-step decisions of the two-robot carry (sim/carry.py).
#
# The carry is ten steps: approach, ready, reach, seat, grip, lift, carry, lower, let_go,
# retreat. Every tick (20 ms) two questions are asked and the host does what the answers say:
#
#   watch(fallen, held, tipping)   before it moves anything: is a robot down, or is one
#                                  tipping while the grips hold the bar? Then call it off.
#   decide(<step and its facts>)   after it has moved the arms and legs for this tick:
#                                  stay in the step, go on to the next one, or call it off.
#
# The facts are Booleans. They are named and explained at `Now` below. The first part of
# this file is the table on those facts. The second part ("the raw layer") makes the facts:
# the host passes what it measured as whole numbers (`Reading`), and `facts_of` compares
# them with the thresholds, which are written once, there. The host asks `guard_raw`
# (the watch, and the monitor's envelope) and `decide_raw`. Everything continuous (servoing
# the arms, balancing the load, walking) is host code and is not decided here.
import Base

type Step is Data:
  Approach{}  # walk to the line behind the pickup rack
  Prepare{}   # "ready" to the host (Base owns the name Ready): palms up, hands just below the bar
  Reach{}     # step in until the hands are under the bar
  Seat{}      # bring the palms up onto the bar
  Grip{}      # close the fingers; the grips engage as this step ends
  Lift{}      # straight up, standing still, until the lift check has held
  Carry{}     # walk the bar to the far rack
  Lower{}     # set it down on the rack
  LetGo{}     # open the hands; the grips release during this step
  Retreat{}   # step back

# Why a carry is called off. The host has a sentence for each.
type Why is Data:
  Fell{}       # a robot went down
  Tipped{}     # a robot leaned past the limit while the grips held the bar
  NoLineUp{}   # approach: the robots did not line up in time
  NotSquare{}  # reach: the hands ended up off-centre on their slots
  NoSeat{}     # seat: the hands did not get onto the bar
  NotClear{}   # lift: time ran out with the bar not clear of the rack
  NotLevel{}   # lift: time ran out with the bar clear but not level
  NotEven{}    # lift: time ran out with the bar clear and level, the load not even (or not for long enough)
  TooSlow{}    # carry: the walk to the far rack took too long
  NoSetDown{}  # lower: time ran out before the bar rested on the rack
  OffRack{}    # retreat: the robots stepped back but the bar is not on the far rack

# What a verdict does to the grips (the springs between the palms and the bar).
type Grips is Data:
  Same{}     # leave them as they are
  Engage{}   # close them on the bar
  Release{}  # let the bar go

type Verdict is Data:
  Go{to: Step, grips: Grips}  # be in step `to` next tick (the same step: stay)
  Finish{}                    # delivered and stepped back: the carry is over, grips released
  Abort{why: Why}             # call it off: release the grips, the carry is over

# The answer to `watch`.
type Watch is Data:
  AllWell{}          # go on with the step
  CallOff{why: Why}  # release the grips; the carry is over

# The step the pair is in, with what the host measured for it this tick.
type Now is Data:
  # lined_up: both robots stand on the staging line, on their slots, facing the bar.  late: 45 s gone.
  AtApproach{lined_up: Bool, late: Bool}
  # turned: 1.4 s gone (the palms have turned up).  hands_low: both hands within 2 cm of
  # their place just under the bar.  late: 4 s gone.
  AtReady{turned: Bool, hands_low: Bool, late: Bool}
  # in_place: both robots stand at reach distance, on their lanes, square.  late: 14 s gone.
  # off_line: a robot is more than 5 cm to the side of its lane.
  AtReach{in_place: Bool, late: Bool, off_line: Bool}
  # seated: for half a second or more in this step, every hand within 12 mm of the bar's
  # centre line, the robots within 12 mm of their lanes and square to the bar.  late: 7 s gone.
  # hands_off: a hand is more than 35 mm from the bar's centre line.
  AtSeat{seated: Bool, late: Bool, hands_off: Bool}
  # closed: 0.7 s gone (the fingers have closed).
  AtGrip{closed: Bool}
  # clear: the bar is (nearly) 5 cm above where it rested.  level: within 1.5 degrees.
  # even: each robot carries 50 % +/- 8 % of the load.  steady: all three have held
  # without a break for the hold time (0.6 s).  late: 10 s gone.
  AtLift{clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool}
  # at_rack: the pair has walked the planned distance, the bar is within 3 cm of the far
  # rack, and at least 2 s have gone.  late: 60 s gone.
  AtCarry{at_rack: Bool, late: Bool}
  # down: the bar is back at its resting height, and it is there ON the far rack: its
  # centre less than 30 mm from the rack fore-aft and its section rolled less than 2 degrees.
  # unloaded: the hands carry less than 8 N.
  # settled: both have held without a break for 0.3 s.  late: 12 s gone.
  AtLower{down: Bool, unloaded: Bool, settled: Bool, late: Bool}
  # opened: 0.45 s gone (the fingers have opened).  away: 1.5 s gone (the hands are clear).
  AtLetGo{opened: Bool, away: Bool}
  # back: both robots have stepped back and the arms are down (2.3 s or more).  late: 7 s gone.
  # on_rack: the bar is lying on the far rack.
  AtRetreat{back: Bool, late: Bool, on_rack: Bool}

# ---- the watch: asked first, in every step

def watch(fallen: Bool, held: Bool, tipping: Bool) -> Watch:
  match fallen held tipping:
    case True{} _ _:
      CallOff{Fell{}}
    case False{} True{} True{}:
      CallOff{Tipped{}}
    case False{} _ _:
      AllWell{}

# ---- each step's own rule: what it answers before it is turned into a verdict

type Outcome is Data:
  Stay{}            # not yet
  Open{}            # let go only: open the grips, stay in the step
  Next{}            # on to the next step
  GiveUp{why: Why}  # call the carry off

# Go on when the step's condition holds.
def go_if(go: Bool) -> Outcome:
  match go:
    case True{}:
      Next{}
    case False{}:
      Stay{}

# Go on when the step's condition holds; give up when time runs out first.
def go_or_give_up(go: Bool, late: Bool, why: Why) -> Outcome:
  match go late:
    case True{} _:
      Next{}
    case False{} True{}:
      GiveUp{why}
    case False{} False{}:
      Stay{}

# Leave the step when it is time to, unless the check on the way out fails.
def go_unless(leave: Bool, bad: Bool, why: Why) -> Outcome:
  match leave bad:
    case False{} _:
      Stay{}
    case True{} False{}:
      Next{}
    case True{} True{}:
      GiveUp{why}

def let_go(away: Bool, opened: Bool) -> Outcome:
  match away opened:
    case True{} _:
      Next{}
    case False{} True{}:
      Open{}
    case False{} False{}:
      Stay{}

# What to say when the lift runs out of time: the first of the three checks that fails.
def lift_fault(clear: Bool, level: Bool) -> Why:
  match clear level:
    case False{} _:
      NotClear{}
    case True{} False{}:
      NotLevel{}
    case True{} True{}:
      NotEven{}

def outcome(now: Now) -> Outcome:
  match now:
    case AtApproach{lined_up, late}:
      go_or_give_up(lined_up, late, NoLineUp{})
    case AtReady{turned, hands_low, late}:
      go_if(Bool.and(turned, Bool.or(hands_low, late)))
    case AtReach{in_place, late, off_line}:
      go_unless(Bool.or(in_place, late), off_line, NotSquare{})
    case AtSeat{seated, late, hands_off}:
      go_unless(Bool.or(seated, late), hands_off, NoSeat{})
    case AtGrip{closed}:
      go_if(closed)
    case AtLift{+clear, +level, even, steady, late}:
      go_or_give_up(Bool.and(clear, Bool.and(level, Bool.and(even, steady))), late, lift_fault(clear, level))
    case AtCarry{at_rack, late}:
      go_or_give_up(at_rack, late, TooSlow{})
    case AtLower{down, unloaded, settled, late}:
      go_or_give_up(Bool.and(down, Bool.and(unloaded, settled)), late, NoSetDown{})
    case AtLetGo{opened, away}:
      let_go(away, opened)
    case AtRetreat{back, late, on_rack}:
      go_unless(Bool.or(back, late), Bool.not(on_rack), OffRack{})

# ---- from a step's answer to a verdict

def step_of(now: Now) -> Step:
  match now:
    case AtApproach{lined_up, late}:
      Approach{}
    case AtReady{turned, hands_low, late}:
      Prepare{}
    case AtReach{in_place, late, off_line}:
      Reach{}
    case AtSeat{seated, late, hands_off}:
      Seat{}
    case AtGrip{closed}:
      Grip{}
    case AtLift{clear, level, even, steady, late}:
      Lift{}
    case AtCarry{at_rack, late}:
      Carry{}
    case AtLower{down, unloaded, settled, late}:
      Lower{}
    case AtLetGo{opened, away}:
      LetGo{}
    case AtRetreat{back, late, on_rack}:
      Retreat{}

# Where each step leads, and what happens to the grips on the way. This is the only place
# a verdict that engages the grips is written, and the only one that ends the carry well.
def onward(s: Step) -> Verdict:
  match s:
    case Approach{}:
      Go{Prepare{}, Same{}}
    case Prepare{}:
      Go{Reach{}, Same{}}
    case Reach{}:
      Go{Seat{}, Same{}}
    case Seat{}:
      Go{Grip{}, Same{}}
    case Grip{}:
      Go{Lift{}, Engage{}}
    case Lift{}:
      Go{Carry{}, Same{}}
    case Carry{}:
      Go{Lower{}, Same{}}
    case Lower{}:
      Go{LetGo{}, Same{}}
    case LetGo{}:
      Go{Retreat{}, Release{}}
    case Retreat{}:
      Finish{}

# Opening the hands means something only in let go; anywhere else it is "stay".
def open_hands(+s: Step) -> Verdict:
  match s:
    case LetGo{}:
      Go{LetGo{}, Release{}}
    case _:
      Go{s, Same{}}

def settle(o: Outcome, s: Step) -> Verdict:
  match o:
    case Stay{}:
      Go{s, Same{}}
    case Open{}:
      open_hands(s)
    case Next{}:
      onward(s)
    case GiveUp{why}:
      Abort{why}

# The decision the host asks for after it has moved for this tick.
def decide(+now: Now) -> Verdict:
  settle(outcome(now), step_of(now))

# ---- the carry as a machine, for laws about a whole run
#
# What the host keeps between ticks is the step and whether the grips are engaged. `tick`
# is one tick of sim/carry.py with the motion left out: ask `watch`, and if all is well ask
# `decide` about the step the machine is in, then do what the verdict says.

type State is Data:
  On{step: Step, held: Bool}  # the carry is running: its step, and whether the grips are engaged
  Over{held: Bool}            # the carry has ended, finished or called off

# Everything the host measures in one tick. p, q, r, u, v are the facts of whichever step
# the machine is in, in the order `Now` lists them (a step with fewer facts ignores the rest).
type Seen is Data:
  Seen{fallen: Bool, tipping: Bool, p: Bool, q: Bool, r: Bool, u: Bool, v: Bool}

def view(s: Step, p: Bool, q: Bool, r: Bool, u: Bool, v: Bool) -> Now:
  match s:
    case Approach{}:
      AtApproach{p, q}
    case Prepare{}:
      AtReady{p, q, r}
    case Reach{}:
      AtReach{p, q, r}
    case Seat{}:
      AtSeat{p, q, r}
    case Grip{}:
      AtGrip{p}
    case Lift{}:
      AtLift{p, q, r, u, v}
    case Carry{}:
      AtCarry{p, q}
    case Lower{}:
      AtLower{p, q, r, u}
    case LetGo{}:
      AtLetGo{p, q}
    case Retreat{}:
      AtRetreat{p, q, r}

def grips_after(g: Grips, held: Bool) -> Bool:
  match g:
    case Same{}:
      held
    case Engage{}:
      True{}
    case Release{}:
      False{}

# Doing what a verdict says. Finish and Abort both release: the host's one way of ending
# a carry lets go of the bar first.
def act_on(v: Verdict, held: Bool) -> State:
  match v:
    case Go{to, grips}:
      On{to, grips_after(grips, held)}
    case Finish{}:
      Over{False{}}
    case Abort{why}:
      Over{False{}}

def after_watch(w: Watch, s: Step, held: Bool, p: Bool, q: Bool, r: Bool, u: Bool, v: Bool) -> State:
  match w:
    case AllWell{}:
      act_on(decide(view(s, p, q, r, u, v)), held)
    case CallOff{why}:
      Over{False{}}

def tick_on(s: Step, +held: Bool, k: Seen) -> State:
  match k:
    case Seen{fallen, tipping, p, q, r, u, v}:
      after_watch(watch(fallen, held, tipping), s, held, p, q, r, u, v)

def tick(st: State, k: Seen) -> State:
  match st:
    case On{s, held}:
      tick_on(s, held, k)
    case Over{held}:
      Over{held}

# The list comes first because it is the argument that shrinks.
def run(ts: List<&2, Seen>, st: State) -> State:
  match ts:
    case Nil{}:
      st
    case Con{k, rest}:
      run(rest, tick(st, k))

# ---- helpers the laws are stated with

def rank(s: Step) -> Nat:
  match s:
    case Approach{}:
      0n
    case Prepare{}:
      1n
    case Reach{}:
      2n
    case Seat{}:
      3n
    case Grip{}:
      4n
    case Lift{}:
      5n
    case Carry{}:
      6n
    case Lower{}:
      7n
    case LetGo{}:
      8n
    case Retreat{}:
      9n

def same_or_next(+a: Nat, +b: Nat) -> Bool:
  Bool.or(Nat.is_eq(b, a), Nat.is_eq(b, 1n+a))

# The verdict keeps the pair in step s or moves it to the very next one; a carry is
# declared finished only from the last step. (Calling it off is always in order.)
def in_order(s: Step, v: Verdict) -> Bool:
  match v:
    case Go{to, grips}:
      same_or_next(rank(s), rank(to))
    case Finish{}:
      Nat.is_eq(rank(s), 9n)
    case Abort{why}:
      True{}

# The verdict puts the pair in step s.
def goes_to(v: Verdict, s: Step) -> Bool:
  match v:
    case Go{to, grips}:
      Nat.is_eq(rank(to), rank(s))
    case Finish{}:
      False{}
    case Abort{why}:
      False{}

def calls_off(v: Verdict) -> Bool:
  match v:
    case Go{to, grips}:
      False{}
    case Finish{}:
      False{}
    case Abort{why}:
      True{}

def is_engage(g: Grips) -> Bool:
  match g:
    case Engage{}:
      True{}
    case _:
      False{}

def is_release(g: Grips) -> Bool:
  match g:
    case Release{}:
      True{}
    case _:
      False{}

# The verdict closes the grips on the bar.
def engages(v: Verdict) -> Bool:
  match v:
    case Go{to, grips}:
      is_engage(grips)
    case Finish{}:
      False{}
    case Abort{why}:
      False{}

# The verdict lets the bar go as planned, the carry going on (not by ending it).
def releases(v: Verdict) -> Bool:
  match v:
    case Go{to, grips}:
      is_release(grips)
    case Finish{}:
      False{}
    case Abort{why}:
      False{}

# The grips are where they should be: engaged only in lift, carry, lower and let go.
# Before lift, in retreat, and once the carry is over, they are off.
def ok_at(s: Step, held: Bool) -> Bool:
  match s:
    case Approach{}:
      Bool.not(held)
    case Prepare{}:
      Bool.not(held)
    case Reach{}:
      Bool.not(held)
    case Seat{}:
      Bool.not(held)
    case Grip{}:
      Bool.not(held)
    case Lift{}:
      True{}
    case Carry{}:
      True{}
    case Lower{}:
      True{}
    case LetGo{}:
      True{}
    case Retreat{}:
      Bool.not(held)

def grips_ok(st: State) -> Bool:
  match st:
    case On{s, held}:
      ok_at(s, held)
    case Over{held}:
      Bool.not(held)

# ==== the raw layer: readings in, verdicts out =================================
#
# Everything above decides on yes/no facts. Below, the comparisons that make those facts
# are on this side too: the host passes what it measured, as whole numbers, and the
# functions here compare them with the thresholds and ask `decide` and `watch`.
#
#   decide_raw(reading)  = decide(facts_of(reading))
#   watch_raw(...)       = watch(<three comparisons>)
#   guard_raw(step, ...) = the watch, and while the grips hold the bar in lift, carry or
#                          lower, the envelope the Lean model assumes (the monitor)
#
# Units. dmm: tenths of a millimetre. mdeg: thousandths of a degree. dmrad: tenths of a
# milliradian (the two heading tolerances sim/carry.py states in radians). mN: millinewtons.
# mm/s. mdeg/s. ticks: 20 ms each, counted from 1 on a step's first tick. A share is given
# as how far it is from one half, in parts per ten thousand.
#
# Rounding is the host's job and it is part of the unit: a reading that is tested with
# `<` is rounded DOWN and one tested with `>` is rounded UP. With whole-number limits that
# makes the test here answer exactly as the same test on the measured number would, and a
# measured number exactly on a limit never counts as inside it. Magnitudes are passed for
# signed quantities (tilt, roll, a share's distance from one half, a heading), and a
# height or a load below zero is passed as 0.

# ---- the thresholds, each written once. sim/carry.py and lean/ state the same numbers in
# metres, degrees and seconds; tools/check_thresholds.py fails if any of them differs.

# dmm: a robot is this close to its staging spot, fore-aft (under)
def APPROACH_FORE() -> U32:
  1200

# dmm: ... and sideways (under)
def APPROACH_SIDE() -> U32:
  800

# dmrad: ... and faces the bar this squarely (under)
def APPROACH_YAW() -> U32:
  1200

# ticks: approach is late from this tick on (45 s)
def APPROACH_LATE() -> U32:
  2250

# ticks: the palms have turned up from this tick on (1.4 s)
def READY_TURNED() -> U32:
  70

# dmm: both hands this close to their place under the bar (under)
def READY_HANDS() -> U32:
  200

# ticks (4 s)
def READY_LATE() -> U32:
  200

# dmm (under)
def REACH_FORE() -> U32:
  400

# dmm (under)
def REACH_SIDE() -> U32:
  200

# dmrad (under)
def REACH_YAW() -> U32:
  500

# dmm: a robot further than this to the side of its lane is off line (over)
def REACH_OFF() -> U32:
  500

# ticks (14 s; the clock in sim/carry.py passes it one tick later)
def REACH_LATE() -> U32:
  701

# dmm: every hand this close to the bar's centre line (under)
def SEAT_HANDS() -> U32:
  120

# dmm: each robot's hands this close to centred on its slot (under)
def SEAT_SIDE() -> U32:
  120

# mdeg: each robot faces the bar this squarely (under)
def SEAT_SQUARE() -> U32:
  2500

# ticks: not before half a second in the step
def SEAT_MIN() -> U32:
  25

# dmm: a hand further than this from the bar's centre line is off the bar (over)
def SEAT_FAR() -> U32:
  350

# ticks (7 s; one tick later, as in reach)
def SEAT_LATE() -> U32:
  351

# ticks: the fingers have closed from this tick on (0.7 s)
def GRIP_CLOSED() -> U32:
  35

# dmm: the bar's centre must be MORE than this above where it rested (38.0 mm)
def LIFT_CLEAR() -> U32:
  380

# mdeg: its long axis must be less than this from level (1.5 degrees)
def LIFT_TILT() -> U32:
  1500

# mdeg: its section must be turned less than this about that axis (2 degrees)
def LIFT_ROLL() -> U32:
  2000

# parts per 10000: each robot's share must be less than this from one half (8 %)
def LIFT_SHARE() -> U32:
  800

# ticks: the three must have held this many ticks without a break (0.6 s)
def LIFT_HOLD() -> U32:
  30

# ticks (10 s; one tick later)
def LIFT_LATE() -> U32:
  501

# dmm: the planned walk has at most this much left (0.1 mm)
def CARRY_LEFT() -> U32:
  1

# dmm: the bar is this close to the far rack, fore-aft (under)
def CARRY_BAR() -> U32:
  300

# ticks: not before 2 s of walking
def CARRY_MIN() -> U32:
  100

# ticks (60 s)
def CARRY_LATE() -> U32:
  3000

# dmm: the bar's centre is less than this above its resting height (12 mm)
def LOWER_UP() -> U32:
  120

# mN: the hands carry less than this (8 N)
def LOWER_LOAD() -> U32:
  8000

# dmm: ... and the bar's centre is less than this from the far rack, fore-aft (30 mm). The
# posts reach 60 mm either side of the rack's line; a bar let go further out than that is
# on a post's edge and rolls off (measured: let go 71 to 88 mm past, rolled 6.9 to 9.9 degrees).
def LOWER_BAR() -> U32:
  300

# mdeg: ... and its section is turned less than this about its long axis (2 degrees)
def LOWER_ROLL() -> U32:
  2000

# ticks: both have held this many ticks without a break (0.3 s, passed on the 16th)
def LOWER_REST() -> U32:
  16

# ticks (12 s; one tick later)
def LOWER_LATE() -> U32:
  601

# ticks: the fingers have opened from this tick on (0.45 s)
def LETGO_OPENED() -> U32:
  23

# ticks: the hands are clear from this tick on (1.5 s)
def LETGO_AWAY() -> U32:
  75

# dmm: a robot is less than this ahead of its step-back mark (8 cm)
def RETREAT_AHEAD() -> U32:
  800

# ticks: not before 2.3 s
def RETREAT_MIN() -> U32:
  115

# dmm: the bar's centre is less than this from the far rack, fore-aft (9 cm)
def RETREAT_BAR() -> U32:
  900

# ticks (7 s; one tick later)
def RETREAT_LATE() -> U32:
  351

# mdeg: a carrier leaning MORE than this from upright is tipping (22 degrees)
def TIP_LEAN() -> U32:
  22000

# The monitor's envelope: measured on 308 delivered carries of 312, 2026-12-12, on the carry
# as it is since the pickup-rack, standing-square and set-down fixes (largest value seen in the step,
# times 1.25). A reading OVER its limit is outside the envelope.

# mdeg: lean of either robot
def MON_LEAN_LIFT() -> U32:
  9900

def MON_LEAN_CARRY() -> U32:
  15000

def MON_LEAN_LOWER() -> U32:
  5200

# dmm: the worst hand's distance from the bar's centre line
def MON_HAND_LIFT() -> U32:
  420

def MON_HAND_CARRY() -> U32:
  860

def MON_HAND_LOWER() -> U32:
  340

# mdeg: the bar's long axis from level
def MON_TILT_LIFT() -> U32:
  2700

def MON_TILT_CARRY() -> U32:
  3300

def MON_TILT_LOWER() -> U32:
  1900

# mdeg/s: how fast either robot's forward lean is changing
def MON_RATE_LIFT() -> U32:
  31000

def MON_RATE_CARRY() -> U32:
  41000

def MON_RATE_LOWER() -> U32:
  18000

# mm/s: how fast either robot's standing foot is sliding
def MON_SLIP_LIFT() -> U32:
  590

def MON_SLIP_CARRY() -> U32:
  1100

def MON_SLIP_LOWER() -> U32:
  110

# mdeg: the bar's roll about its long axis, watched in the carry only
def MON_ROLL_CARRY() -> U32:
  3200

# the largest reading there is; stands where a step has no envelope
def NO_LIMIT() -> U32:
  4294967295

# ---- what the host measured for the step the pair is in

type Reading is Data:
  # fore_x, side_x: robot x's distance from its staging spot, fore-aft and sideways (dmm, down).
  # yaw_x: how far it is turned from facing the bar (dmrad, down).  ticks: ticks in the step.
  InApproach{fore_a: U32, side_a: U32, yaw_a: U32, fore_b: U32, side_b: U32, yaw_b: U32, ticks: U32}
  # hands: the worst hand's distance from its place just under the bar (dmm, down).
  InReady{hands: U32, ticks: U32}
  # fore_x, side_x, yaw_x: as in approach, from where robot x should stand to reach the bar
  # (dmm down, dmm down, dmrad down).  off_x: the same sideways distance, rounded up.
  InReach{fore_a: U32, side_a: U32, yaw_a: U32, off_a: U32, fore_b: U32, side_b: U32, yaw_b: U32, off_b: U32, ticks: U32}
  # hands: the worst hand's distance from the bar's centre line (dmm, down).  far: the same,
  # rounded up.  side_x: robot x's hands from centred on its slot (dmm, down).  yaw_x: its
  # heading from square to the bar (mdeg, down).
  InSeat{hands: U32, far: U32, side_a: U32, yaw_a: U32, side_b: U32, yaw_b: U32, ticks: U32}
  InGrip{ticks: U32}
  # clear: the bar's centre above where it rested (dmm, up).  tilt, roll: magnitudes (mdeg,
  # down).  share_x: robot x's share of the hand load, distance from one half (parts per
  # 10000, down).  hold: ticks in a row, this one included, on which `lift_check` said yes.
  InLift{clear: U32, tilt: U32, roll: U32, share_a: U32, share_b: U32, hold: U32, ticks: U32}
  # left: how much of the planned walk is left (dmm, up).  bar: the bar's distance from the
  # far rack, fore-aft (dmm, down).
  InCarry{left: U32, bar: U32, ticks: U32}
  # up: the bar's centre above its resting height (dmm, down).  load: what the four hands
  # carry (mN, down).  bar: the bar's centre from the far rack, fore-aft, either way (dmm,
  # down).  roll: its section turned about its long axis, magnitude (mdeg, down).
  # rest: ticks in a row, this one included, on which `lower_check` said yes.
  InLower{up: U32, load: U32, bar: U32, roll: U32, rest: U32, ticks: U32}
  InLetGo{ticks: U32}
  # ahead_x: robot x ahead of its step-back mark (dmm, down).  over: the bar's centre above
  # the rack top (dmm, up).  bar: its distance from the far rack, fore-aft (dmm, down).
  InRetreat{ahead_a: U32, ahead_b: U32, over: U32, bar: U32, ticks: U32}

# Every comparison between a reading and a threshold that the steps make is in this def
# and the two checks under it.
def facts_of(r: Reading) -> Now:
  match r:
    case InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}:
      AtApproach{Bool.and(Bool.and(U32.is_lt(fore_a, APPROACH_FORE()), Bool.and(U32.is_lt(side_a, APPROACH_SIDE()), U32.is_lt(yaw_a, APPROACH_YAW()))), Bool.and(U32.is_lt(fore_b, APPROACH_FORE()), Bool.and(U32.is_lt(side_b, APPROACH_SIDE()), U32.is_lt(yaw_b, APPROACH_YAW())))), U32.is_ge(ticks, APPROACH_LATE())}
    case InReady{hands, +ticks}:
      AtReady{U32.is_ge(ticks, READY_TURNED()), U32.is_lt(hands, READY_HANDS()), U32.is_ge(ticks, READY_LATE())}
    case InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}:
      AtReach{Bool.and(Bool.and(U32.is_lt(fore_a, REACH_FORE()), Bool.and(U32.is_lt(side_a, REACH_SIDE()), U32.is_lt(yaw_a, REACH_YAW()))), Bool.and(U32.is_lt(fore_b, REACH_FORE()), Bool.and(U32.is_lt(side_b, REACH_SIDE()), U32.is_lt(yaw_b, REACH_YAW())))), U32.is_ge(ticks, REACH_LATE()), Bool.or(U32.is_gt(off_a, REACH_OFF()), U32.is_gt(off_b, REACH_OFF()))}
    case InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, +ticks}:
      AtSeat{Bool.and(U32.is_lt(hands, SEAT_HANDS()), Bool.and(Bool.and(U32.is_lt(side_a, SEAT_SIDE()), U32.is_lt(yaw_a, SEAT_SQUARE())), Bool.and(Bool.and(U32.is_lt(side_b, SEAT_SIDE()), U32.is_lt(yaw_b, SEAT_SQUARE())), U32.is_ge(ticks, SEAT_MIN())))), U32.is_ge(ticks, SEAT_LATE()), U32.is_gt(far, SEAT_FAR())}
    case InGrip{ticks}:
      AtGrip{U32.is_ge(ticks, GRIP_CLOSED())}
    case InLift{clear, tilt, roll, share_a, share_b, hold, ticks}:
      AtLift{U32.is_gt(clear, LIFT_CLEAR()), Bool.and(U32.is_lt(tilt, LIFT_TILT()), U32.is_lt(roll, LIFT_ROLL())), Bool.and(U32.is_lt(share_a, LIFT_SHARE()), U32.is_lt(share_b, LIFT_SHARE())), U32.is_ge(hold, LIFT_HOLD()), U32.is_ge(ticks, LIFT_LATE())}
    case InCarry{left, bar, +ticks}:
      AtCarry{Bool.and(U32.is_le(left, CARRY_LEFT()), Bool.and(U32.is_lt(bar, CARRY_BAR()), U32.is_ge(ticks, CARRY_MIN()))), U32.is_ge(ticks, CARRY_LATE())}
    case InLower{up, load, bar, roll, rest, ticks}:
      AtLower{Bool.and(U32.is_lt(up, LOWER_UP()), Bool.and(U32.is_lt(bar, LOWER_BAR()), U32.is_lt(roll, LOWER_ROLL()))), U32.is_lt(load, LOWER_LOAD()), U32.is_ge(rest, LOWER_REST()), U32.is_ge(ticks, LOWER_LATE())}
    case InLetGo{+ticks}:
      AtLetGo{U32.is_ge(ticks, LETGO_OPENED()), U32.is_ge(ticks, LETGO_AWAY())}
    case InRetreat{ahead_a, ahead_b, over, bar, +ticks}:
      AtRetreat{Bool.and(Bool.and(U32.is_lt(ahead_a, RETREAT_AHEAD()), U32.is_lt(ahead_b, RETREAT_AHEAD())), U32.is_ge(ticks, RETREAT_MIN())), U32.is_ge(ticks, RETREAT_LATE()), Bool.and(U32.is_gt(over, 0), U32.is_lt(bar, RETREAT_BAR()))}

# The decision on readings: the same `decide`, on the facts the readings give.
def decide_raw(r: Reading) -> Verdict:
  decide(facts_of(r))

# The three tests of the lift check on this tick's readings. The host counts the ticks in a
# row on which this says yes; that count is the `hold` it passes to InLift.
def lift_check(clear: U32, tilt: U32, roll: U32, share_a: U32, share_b: U32) -> Bool:
  Bool.and(U32.is_gt(clear, LIFT_CLEAR()), Bool.and(Bool.and(U32.is_lt(tilt, LIFT_TILT()), U32.is_lt(roll, LIFT_ROLL())), Bool.and(U32.is_lt(share_a, LIFT_SHARE()), U32.is_lt(share_b, LIFT_SHARE()))))

# The tests of the set-down on this tick's readings; counted the same way into `rest`. The
# bar is down (at its resting height, over the far rack, not rolled) and the hands carry
# almost none of it. So a bar that is down beside the rack, or lying rolled on a post's
# edge, never counts as resting, however long it stays there.
def lower_check(up: U32, load: U32, bar: U32, roll: U32) -> Bool:
  Bool.and(Bool.and(U32.is_lt(up, LOWER_UP()), Bool.and(U32.is_lt(bar, LOWER_BAR()), U32.is_lt(roll, LOWER_ROLL()))), U32.is_lt(load, LOWER_LOAD()))

# The step a reading is about.
def step_in(r: Reading) -> Step:
  match r:
    case InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}:
      Approach{}
    case InReady{hands, ticks}:
      Prepare{}
    case InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}:
      Reach{}
    case InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}:
      Seat{}
    case InGrip{ticks}:
      Grip{}
    case InLift{clear, tilt, roll, share_a, share_b, hold, ticks}:
      Lift{}
    case InCarry{left, bar, ticks}:
      Carry{}
    case InLower{up, load, bar, roll, rest, ticks}:
      Lower{}
    case InLetGo{ticks}:
      LetGo{}
    case InRetreat{ahead_a, ahead_b, over, bar, ticks}:
      Retreat{}

# The watch on readings. down: how many robots are on the ground. grips: how many grips are
# engaged. lean_x: robot x's lean from upright (mdeg, up).
def watch_raw(down: U32, grips: U32, lean_a: U32, lean_b: U32) -> Watch:
  watch(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, TIP_LEAN()), U32.is_gt(lean_b, TIP_LEAN())))

# ---- the monitor: the envelope the Lean model assumes, watched every tick

# Which assumption broke.
type Broke is Data:
  LeanOut{}  # a carrier leans more than a delivered carry ever did in this step
  HandOut{}  # a hand is further from the bar's centre line
  TiltOut{}  # the bar's long axis is further from level
  RateOut{}  # a carrier's forward lean is changing faster
  SlipOut{}  # a carrier's standing foot is sliding faster
  RollOut{}  # the bar is rolled further about its long axis (carry only)

# The answer to `guard_raw`.
type Guard is Data:
  Proceed{}              # go on with the step
  Alarm{why: Why}        # as the watch: a robot is down or tipping. Release the grips; the carry is over
  Outside{broke: Broke}  # the carry has left its envelope. Release the grips; the carry is over

# The limits of one step's envelope.
type Limits is Data:
  Limits{lean: U32, hand: U32, tilt: U32, rate: U32, slip: U32}

# The envelope is watched in the three steps where the bar is in the air or on its way down.
def monitored(s: Step) -> Bool:
  match s:
    case Lift{}:
      True{}
    case Carry{}:
      True{}
    case Lower{}:
      True{}
    case _:
      False{}

def watches_roll(s: Step) -> Bool:
  match s:
    case Carry{}:
      True{}
    case _:
      False{}

def lean_max(s: Step) -> U32:
  match s:
    case Lift{}:
      MON_LEAN_LIFT()
    case Carry{}:
      MON_LEAN_CARRY()
    case Lower{}:
      MON_LEAN_LOWER()
    case _:
      NO_LIMIT()

def hand_max(s: Step) -> U32:
  match s:
    case Lift{}:
      MON_HAND_LIFT()
    case Carry{}:
      MON_HAND_CARRY()
    case Lower{}:
      MON_HAND_LOWER()
    case _:
      NO_LIMIT()

def tilt_max(s: Step) -> U32:
  match s:
    case Lift{}:
      MON_TILT_LIFT()
    case Carry{}:
      MON_TILT_CARRY()
    case Lower{}:
      MON_TILT_LOWER()
    case _:
      NO_LIMIT()

def rate_max(s: Step) -> U32:
  match s:
    case Lift{}:
      MON_RATE_LIFT()
    case Carry{}:
      MON_RATE_CARRY()
    case Lower{}:
      MON_RATE_LOWER()
    case _:
      NO_LIMIT()

def slip_max(s: Step) -> U32:
  match s:
    case Lift{}:
      MON_SLIP_LIFT()
    case Carry{}:
      MON_SLIP_CARRY()
    case Lower{}:
      MON_SLIP_LOWER()
    case _:
      NO_LIMIT()

def envelope_of(+s: Step) -> Limits:
  Limits{lean_max(s), hand_max(s), tilt_max(s), rate_max(s), slip_max(s)}

def or_else(out: Bool, b: Broke, rest: Guard) -> Guard:
  match out:
    case True{}:
      Outside{b}
    case False{}:
      rest

# The first quantity outside its limit names the answer; none outside: go on.
def envelope(lean_out: Bool, hand_out: Bool, tilt_out: Bool, rate_out: Bool, slip_out: Bool, roll_out: Bool) -> Guard:
  or_else(lean_out, LeanOut{}, or_else(hand_out, HandOut{}, or_else(tilt_out, TiltOut{}, or_else(rate_out, RateOut{}, or_else(slip_out, SlipOut{}, or_else(roll_out, RollOut{}, Proceed{}))))))

def when_on(on: Bool, e: Guard) -> Guard:
  match on:
    case True{}:
      e
    case False{}:
      Proceed{}

# The watch comes first; the envelope counts only when it is on.
def guard(w: Watch, on: Bool, e: Guard) -> Guard:
  match w:
    case CallOff{why}:
      Alarm{why}
    case AllWell{}:
      when_on(on, e)

# The guard on its yes/no facts. `watched`: the step has an envelope. The envelope is on
# only while the grips are engaged in such a step.
def guard_now(fallen: Bool, +held: Bool, tipping: Bool, watched: Bool, lean_out: Bool, hand_out: Bool, tilt_out: Bool, rate_out: Bool, slip_out: Bool, roll_out: Bool) -> Guard:
  guard(watch(fallen, held, tipping), Bool.and(watched, held), envelope(lean_out, hand_out, tilt_out, rate_out, slip_out, roll_out))

# Asked first on every tick, in place of the watch. down, grips, lean_x: as `watch_raw`.
# hand: the worst hand's distance from the bar's centre line (dmm, up). tilt, roll: the
# bar's, magnitudes (mdeg, up). rate: the faster of the two robots' change of forward lean
# (mdeg/s, up). slip: the faster of the two robots' standing-foot slide (mm/s, up).
def guard_raw(+s: Step, down: U32, +grips: U32, +lean_a: U32, +lean_b: U32, hand: U32, tilt: U32, rate: U32, slip: U32, roll: U32) -> Guard:
  guard_now(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, TIP_LEAN()), U32.is_gt(lean_b, TIP_LEAN())), monitored(s), Bool.or(U32.is_gt(lean_a, lean_max(s)), U32.is_gt(lean_b, lean_max(s))), U32.is_gt(hand, hand_max(s)), U32.is_gt(tilt, tilt_max(s)), U32.is_gt(rate, rate_max(s)), U32.is_gt(slip, slip_max(s)), Bool.and(watches_roll(s), U32.is_gt(roll, MON_ROLL_CARRY())))

# ---- helpers the raw laws are stated with

def stops(w: Watch) -> Bool:
  match w:
    case AllWell{}:
      False{}
    case CallOff{why}:
      True{}

def ends(g: Guard) -> Bool:
  match g:
    case Proceed{}:
      False{}
    case Alarm{why}:
      True{}
    case Outside{broke}:
      True{}

def of_watch(w: Watch) -> Guard:
  match w:
    case AllWell{}:
      Proceed{}
    case CallOff{why}:
      Alarm{why}

def finishes(v: Verdict) -> Bool:
  match v:
    case Go{to, grips}:
      False{}
    case Finish{}:
      True{}
    case Abort{why}:
      False{}

# ---- printing, for the host

def bit(b: Bool) -> String:
  match b:
    case True{}:
      "1"
    case False{}:
      "0"

def fact(name: String, b: Bool) -> String:
  " " ++ name ++ "=" ++ bit(b)

def show_step(s: Step) -> String:
  match s:
    case Approach{}:
      "approach"
    case Prepare{}:
      "ready"
    case Reach{}:
      "reach"
    case Seat{}:
      "seat"
    case Grip{}:
      "grip"
    case Lift{}:
      "lift"
    case Carry{}:
      "carry"
    case Lower{}:
      "lower"
    case LetGo{}:
      "let_go"
    case Retreat{}:
      "retreat"

def show_why(w: Why) -> String:
  match w:
    case Fell{}:
      "fell"
    case Tipped{}:
      "tipped"
    case NoLineUp{}:
      "no_line_up"
    case NotSquare{}:
      "not_square"
    case NoSeat{}:
      "no_seat"
    case NotClear{}:
      "not_clear"
    case NotLevel{}:
      "not_level"
    case NotEven{}:
      "not_even"
    case TooSlow{}:
      "too_slow"
    case NoSetDown{}:
      "no_set_down"
    case OffRack{}:
      "off_rack"

def show_grips(g: Grips) -> String:
  match g:
    case Same{}:
      "same"
    case Engage{}:
      "engage"
    case Release{}:
      "release"

def show(v: Verdict) -> String:
  match v:
    case Go{to, grips}:
      "go " ++ show_step(to) ++ " " ++ show_grips(grips)
    case Finish{}:
      "finish"
    case Abort{why}:
      "abort " ++ show_why(why)

def show_watch(w: Watch) -> String:
  match w:
    case AllWell{}:
      "clear"
    case CallOff{why}:
      "abort " ++ show_why(why)

def watch_row(+fallen: Bool, +held: Bool, +tipping: Bool) -> String:
  "watch" ++ fact("fallen", fallen) ++ fact("held", held) ++ fact("tipping", tipping) ++ " -> " ++ show_watch(watch(fallen, held, tipping))

def approach_row(+lined_up: Bool, +late: Bool) -> String:
  "approach" ++ fact("lined_up", lined_up) ++ fact("late", late) ++ " -> " ++ show(decide(AtApproach{lined_up, late}))

def ready_row(+turned: Bool, +hands_low: Bool, +late: Bool) -> String:
  "ready" ++ fact("turned", turned) ++ fact("hands_low", hands_low) ++ fact("late", late) ++ " -> " ++ show(decide(AtReady{turned, hands_low, late}))

def reach_row(+in_place: Bool, +late: Bool, +off_line: Bool) -> String:
  "reach" ++ fact("in_place", in_place) ++ fact("late", late) ++ fact("off_line", off_line) ++ " -> " ++ show(decide(AtReach{in_place, late, off_line}))

def seat_row(+seated: Bool, +late: Bool, +hands_off: Bool) -> String:
  "seat" ++ fact("seated", seated) ++ fact("late", late) ++ fact("hands_off", hands_off) ++ " -> " ++ show(decide(AtSeat{seated, late, hands_off}))

def grip_row(+closed: Bool) -> String:
  "grip" ++ fact("closed", closed) ++ " -> " ++ show(decide(AtGrip{closed}))

def lift_row(+clear: Bool, +level: Bool, +even: Bool, +steady: Bool, +late: Bool) -> String:
  "lift" ++ fact("clear", clear) ++ fact("level", level) ++ fact("even", even) ++ fact("steady", steady) ++ fact("late", late) ++ " -> " ++ show(decide(AtLift{clear, level, even, steady, late}))

def carry_row(+at_rack: Bool, +late: Bool) -> String:
  "carry" ++ fact("at_rack", at_rack) ++ fact("late", late) ++ " -> " ++ show(decide(AtCarry{at_rack, late}))

def lower_row(+down: Bool, +unloaded: Bool, +settled: Bool, +late: Bool) -> String:
  "lower" ++ fact("down", down) ++ fact("unloaded", unloaded) ++ fact("settled", settled) ++ fact("late", late) ++ " -> " ++ show(decide(AtLower{down, unloaded, settled, late}))

def let_go_row(+opened: Bool, +away: Bool) -> String:
  "let_go" ++ fact("opened", opened) ++ fact("away", away) ++ " -> " ++ show(decide(AtLetGo{opened, away}))

def retreat_row(+back: Bool, +late: Bool, +on_rack: Bool) -> String:
  "retreat" ++ fact("back", back) ++ fact("late", late) ++ fact("on_rack", on_rack) ++ " -> " ++ show(decide(AtRetreat{back, late, on_rack}))

def watch_rows(+fallen: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(watch_row(fallen, False{}, False{}))
    IO.print(watch_row(fallen, False{}, True{}))
    IO.print(watch_row(fallen, True{}, False{}))
    IO.print(watch_row(fallen, True{}, True{}))

def approach_rows() -> IO(Unit):
  do IO<Unit>:
    IO.print(approach_row(False{}, False{}))
    IO.print(approach_row(False{}, True{}))
    IO.print(approach_row(True{}, False{}))
    IO.print(approach_row(True{}, True{}))

def ready_rows(+turned: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(ready_row(turned, False{}, False{}))
    IO.print(ready_row(turned, False{}, True{}))
    IO.print(ready_row(turned, True{}, False{}))
    IO.print(ready_row(turned, True{}, True{}))

def reach_rows(+in_place: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(reach_row(in_place, False{}, False{}))
    IO.print(reach_row(in_place, False{}, True{}))
    IO.print(reach_row(in_place, True{}, False{}))
    IO.print(reach_row(in_place, True{}, True{}))

def seat_rows(+seated: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(seat_row(seated, False{}, False{}))
    IO.print(seat_row(seated, False{}, True{}))
    IO.print(seat_row(seated, True{}, False{}))
    IO.print(seat_row(seated, True{}, True{}))

def lift_rows(+clear: Bool, +level: Bool, +even: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(lift_row(clear, level, even, False{}, False{}))
    IO.print(lift_row(clear, level, even, False{}, True{}))
    IO.print(lift_row(clear, level, even, True{}, False{}))
    IO.print(lift_row(clear, level, even, True{}, True{}))

def carry_rows() -> IO(Unit):
  do IO<Unit>:
    IO.print(carry_row(False{}, False{}))
    IO.print(carry_row(False{}, True{}))
    IO.print(carry_row(True{}, False{}))
    IO.print(carry_row(True{}, True{}))

def lower_rows(+down: Bool, +unloaded: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(lower_row(down, unloaded, False{}, False{}))
    IO.print(lower_row(down, unloaded, False{}, True{}))
    IO.print(lower_row(down, unloaded, True{}, False{}))
    IO.print(lower_row(down, unloaded, True{}, True{}))

def let_go_rows() -> IO(Unit):
  do IO<Unit>:
    IO.print(let_go_row(False{}, False{}))
    IO.print(let_go_row(False{}, True{}))
    IO.print(let_go_row(True{}, False{}))
    IO.print(let_go_row(True{}, True{}))

def retreat_rows(+back: Bool) -> IO(Unit):
  do IO<Unit>:
    IO.print(retreat_row(back, False{}, False{}))
    IO.print(retreat_row(back, False{}, True{}))
    IO.print(retreat_row(back, True{}, False{}))
    IO.print(retreat_row(back, True{}, True{}))

# The whole table, one line per question and combination of facts: 8 for the watch and 94
# for the steps. sim/steps.py loads this at startup.
def table() -> IO(Unit):
  do IO<Unit>:
    watch_rows(False{})
    watch_rows(True{})
    approach_rows()
    ready_rows(False{})
    ready_rows(True{})
    reach_rows(False{})
    reach_rows(True{})
    seat_rows(False{})
    seat_rows(True{})
    IO.print(grip_row(False{}))
    IO.print(grip_row(True{}))
    lift_rows(False{}, False{}, False{})
    lift_rows(False{}, False{}, True{})
    lift_rows(False{}, True{}, False{})
    lift_rows(False{}, True{}, True{})
    lift_rows(True{}, False{}, False{})
    lift_rows(True{}, False{}, True{})
    lift_rows(True{}, True{}, False{})
    lift_rows(True{}, True{}, True{})
    carry_rows()
    lower_rows(False{}, False{})
    lower_rows(False{}, True{})
    lower_rows(True{}, False{})
    lower_rows(True{}, True{})
    let_go_rows()
    retreat_rows(False{})
    retreat_rows(True{})

# ---- the raw table, for the host
#
# One line per question and cell. A cell is one side of every threshold; each line shows
# the lowest reading of its cell and the answer the functions above give for it. The host
# finds the cell of what it measured (for each field, the largest printed value that is
# not above the reading) and reads the answer off. tests/test_raw.py checks that against
# these functions on every threshold, one below, one above, zero and the largest reading.

def num(name: String, v: U32) -> String:
  " " ++ name ++ "=" ++ U32.show(v)

def yes_no(b: Bool) -> String:
  match b:
    case True{}:
      "yes"
    case False{}:
      "no"

def show_broke(b: Broke) -> String:
  match b:
    case LeanOut{}:
      "lean"
    case HandOut{}:
      "hand"
    case TiltOut{}:
      "tilt"
    case RateOut{}:
      "pitch_rate"
    case SlipOut{}:
      "slip"
    case RollOut{}:
      "roll"

def show_guard(g: Guard) -> String:
  match g:
    case Proceed{}:
      "clear"
    case Alarm{why}:
      "abort " ++ show_why(why)
    case Outside{broke}:
      "outside " ++ show_broke(broke)

# The first reading over a limit.
def above(c: U32) -> U32:
  (c + 1 : U32)

# Cell number i, read as a number with one digit per field: the digit of the field whose
# lower fields have `below` cells between them, out of n.
def digit(i: U32, below: U32, n: U32) -> U32:
  U32.mod(U32.div(i, below), n)

def lo2(zero: Bool, e: U32) -> U32:
  match zero:
    case True{}:
      0
    case False{}:
      e

# A field with one threshold: 0, or the first reading on the other side of it.
def cut(i: U32, below: U32, e: U32) -> U32:
  lo2(U32.is_eq(digit(i, below, 2), 0), e)

def lo3(zero: Bool, one: Bool, e1: U32, e2: U32) -> U32:
  match zero one:
    case True{} _:
      0
    case False{} True{}:
      e1
    case False{} False{}:
      e2

# A field with two thresholds.
def cut2(+i: U32, +below: U32, e1: U32, e2: U32) -> U32:
  lo3(U32.is_eq(digit(i, below, 3), 0), U32.is_eq(digit(i, below, 3), 1), e1, e2)

def cut_if(on: Bool, i: U32, below: U32, e: U32) -> U32:
  match on:
    case True{}:
      cut(i, below, e)
    case False{}:
      0

def raw_watch(+down: U32, +grips: U32, +lean_a: U32, +lean_b: U32) -> String:
  "raw watch" ++ num("down", down) ++ num("grips", grips) ++ num("lean_a", lean_a) ++ num("lean_b", lean_b) ++ " -> " ++ show_watch(watch_raw(down, grips, lean_a, lean_b))

def raw_watch_at(+i: U32) -> String:
  raw_watch(cut(i, 1, 1), cut(i, 2, 1), cut(i, 4, above(TIP_LEAN())), cut(i, 8, above(TIP_LEAN())))

def raw_approach(+fore_a: U32, +side_a: U32, +yaw_a: U32, +fore_b: U32, +side_b: U32, +yaw_b: U32, +ticks: U32) -> String:
  "raw approach" ++ num("fore_a", fore_a) ++ num("side_a", side_a) ++ num("yaw_a", yaw_a) ++ num("fore_b", fore_b) ++ num("side_b", side_b) ++ num("yaw_b", yaw_b) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}))

def raw_approach_at(+i: U32) -> String:
  raw_approach(cut(i, 1, APPROACH_FORE()), cut(i, 2, APPROACH_SIDE()), cut(i, 4, APPROACH_YAW()), cut(i, 8, APPROACH_FORE()), cut(i, 16, APPROACH_SIDE()), cut(i, 32, APPROACH_YAW()), cut(i, 64, APPROACH_LATE()))

def raw_ready(+hands: U32, +ticks: U32) -> String:
  "raw ready" ++ num("hands", hands) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InReady{hands, ticks}))

def raw_ready_at(+i: U32) -> String:
  raw_ready(cut(i, 1, READY_HANDS()), cut2(i, 2, READY_TURNED(), READY_LATE()))

def raw_reach(+fore_a: U32, +side_a: U32, +yaw_a: U32, +off_a: U32, +fore_b: U32, +side_b: U32, +yaw_b: U32, +off_b: U32, +ticks: U32) -> String:
  "raw reach" ++ num("fore_a", fore_a) ++ num("side_a", side_a) ++ num("yaw_a", yaw_a) ++ num("off_a", off_a) ++ num("fore_b", fore_b) ++ num("side_b", side_b) ++ num("yaw_b", yaw_b) ++ num("off_b", off_b) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}))

def raw_reach_at(+i: U32) -> String:
  raw_reach(cut(i, 1, REACH_FORE()), cut(i, 2, REACH_SIDE()), cut(i, 4, REACH_YAW()), cut(i, 8, above(REACH_OFF())), cut(i, 16, REACH_FORE()), cut(i, 32, REACH_SIDE()), cut(i, 64, REACH_YAW()), cut(i, 128, above(REACH_OFF())), cut(i, 256, REACH_LATE()))

def raw_seat(+hands: U32, +far: U32, +side_a: U32, +yaw_a: U32, +side_b: U32, +yaw_b: U32, +ticks: U32) -> String:
  "raw seat" ++ num("hands", hands) ++ num("far", far) ++ num("side_a", side_a) ++ num("yaw_a", yaw_a) ++ num("side_b", side_b) ++ num("yaw_b", yaw_b) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}))

def raw_seat_at(+i: U32) -> String:
  raw_seat(cut(i, 1, SEAT_HANDS()), cut(i, 2, above(SEAT_FAR())), cut(i, 4, SEAT_SIDE()), cut(i, 8, SEAT_SQUARE()), cut(i, 16, SEAT_SIDE()), cut(i, 32, SEAT_SQUARE()), cut2(i, 64, SEAT_MIN(), SEAT_LATE()))

def raw_grip(+ticks: U32) -> String:
  "raw grip" ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InGrip{ticks}))

def raw_grip_at(i: U32) -> String:
  raw_grip(cut(i, 1, GRIP_CLOSED()))

def raw_lift_check(+clear: U32, +tilt: U32, +roll: U32, +share_a: U32, +share_b: U32) -> String:
  "raw lift_check" ++ num("clear", clear) ++ num("tilt", tilt) ++ num("roll", roll) ++ num("share_a", share_a) ++ num("share_b", share_b) ++ " -> " ++ yes_no(lift_check(clear, tilt, roll, share_a, share_b))

def raw_lift_check_at(+i: U32) -> String:
  raw_lift_check(cut(i, 1, above(LIFT_CLEAR())), cut(i, 2, LIFT_TILT()), cut(i, 4, LIFT_ROLL()), cut(i, 8, LIFT_SHARE()), cut(i, 16, LIFT_SHARE()))

def raw_lift(+clear: U32, +tilt: U32, +roll: U32, +share_a: U32, +share_b: U32, +hold: U32, +ticks: U32) -> String:
  "raw lift" ++ num("clear", clear) ++ num("tilt", tilt) ++ num("roll", roll) ++ num("share_a", share_a) ++ num("share_b", share_b) ++ num("hold", hold) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InLift{clear, tilt, roll, share_a, share_b, hold, ticks}))

def raw_lift_at(+i: U32) -> String:
  raw_lift(cut(i, 1, above(LIFT_CLEAR())), cut(i, 2, LIFT_TILT()), cut(i, 4, LIFT_ROLL()), cut(i, 8, LIFT_SHARE()), cut(i, 16, LIFT_SHARE()), cut(i, 32, LIFT_HOLD()), cut(i, 64, LIFT_LATE()))

def raw_carry(+left: U32, +bar: U32, +ticks: U32) -> String:
  "raw carry" ++ num("left", left) ++ num("bar", bar) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InCarry{left, bar, ticks}))

def raw_carry_at(+i: U32) -> String:
  raw_carry(cut(i, 1, above(CARRY_LEFT())), cut(i, 2, CARRY_BAR()), cut2(i, 4, CARRY_MIN(), CARRY_LATE()))

def raw_lower_check(+up: U32, +load: U32, +bar: U32, +roll: U32) -> String:
  "raw lower_check" ++ num("up", up) ++ num("load", load) ++ num("bar", bar) ++ num("roll", roll) ++ " -> " ++ yes_no(lower_check(up, load, bar, roll))

def raw_lower_check_at(+i: U32) -> String:
  raw_lower_check(cut(i, 1, LOWER_UP()), cut(i, 2, LOWER_LOAD()), cut(i, 4, LOWER_BAR()), cut(i, 8, LOWER_ROLL()))

def raw_lower(+up: U32, +load: U32, +bar: U32, +roll: U32, +rest: U32, +ticks: U32) -> String:
  "raw lower" ++ num("up", up) ++ num("load", load) ++ num("bar", bar) ++ num("roll", roll) ++ num("rest", rest) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InLower{up, load, bar, roll, rest, ticks}))

def raw_lower_at(+i: U32) -> String:
  raw_lower(cut(i, 1, LOWER_UP()), cut(i, 2, LOWER_LOAD()), cut(i, 4, LOWER_BAR()), cut(i, 8, LOWER_ROLL()), cut(i, 16, LOWER_REST()), cut(i, 32, LOWER_LATE()))

def raw_let_go(+ticks: U32) -> String:
  "raw let_go" ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InLetGo{ticks}))

def raw_let_go_at(i: U32) -> String:
  raw_let_go(cut2(i, 1, LETGO_OPENED(), LETGO_AWAY()))

def raw_retreat(+ahead_a: U32, +ahead_b: U32, +over: U32, +bar: U32, +ticks: U32) -> String:
  "raw retreat" ++ num("ahead_a", ahead_a) ++ num("ahead_b", ahead_b) ++ num("over", over) ++ num("bar", bar) ++ num("ticks", ticks) ++ " -> " ++ show(decide_raw(InRetreat{ahead_a, ahead_b, over, bar, ticks}))

def raw_retreat_at(+i: U32) -> String:
  raw_retreat(cut(i, 1, RETREAT_AHEAD()), cut(i, 2, RETREAT_AHEAD()), cut(i, 4, 1), cut(i, 8, RETREAT_BAR()), cut2(i, 16, RETREAT_MIN(), RETREAT_LATE()))

def raw_guard(+s: Step, +down: U32, +grips: U32, +lean_a: U32, +lean_b: U32, +hand: U32, +tilt: U32, +rate: U32, +slip: U32, +roll: U32) -> String:
  "raw guard_" ++ show_step(s) ++ num("down", down) ++ num("grips", grips) ++ num("lean_a", lean_a) ++ num("lean_b", lean_b) ++ num("hand", hand) ++ num("tilt", tilt) ++ num("rate", rate) ++ num("slip", slip) ++ num("roll", roll) ++ " -> " ++ show_guard(guard_raw(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll))

def raw_guard_at(+s: Step, +i: U32) -> String:
  raw_guard(s, cut(i, 1, 1), cut(i, 2, 1), cut2(i, 4, above(lean_max(s)), above(TIP_LEAN())), cut2(i, 12, above(lean_max(s)), above(TIP_LEAN())), cut(i, 36, above(hand_max(s))), cut(i, 72, above(tilt_max(s))), cut(i, 144, above(rate_max(s))), cut(i, 288, above(slip_max(s))), cut_if(watches_roll(s), i, 576, above(MON_ROLL_CARRY())))

# The questions of the raw table.
type Ask is Data:
  AskWatch{}
  AskApproach{}
  AskReady{}
  AskReach{}
  AskSeat{}
  AskGrip{}
  AskLiftCheck{}
  AskLift{}
  AskCarry{}
  AskLowerCheck{}
  AskLower{}
  AskLetGo{}
  AskRetreat{}
  AskGuard{step: Step}

def raw_row(q: Ask, i: U32) -> String:
  match q:
    case AskWatch{}:
      raw_watch_at(i)
    case AskApproach{}:
      raw_approach_at(i)
    case AskReady{}:
      raw_ready_at(i)
    case AskReach{}:
      raw_reach_at(i)
    case AskSeat{}:
      raw_seat_at(i)
    case AskGrip{}:
      raw_grip_at(i)
    case AskLiftCheck{}:
      raw_lift_check_at(i)
    case AskLift{}:
      raw_lift_at(i)
    case AskCarry{}:
      raw_carry_at(i)
    case AskLowerCheck{}:
      raw_lower_check_at(i)
    case AskLower{}:
      raw_lower_at(i)
    case AskLetGo{}:
      raw_let_go_at(i)
    case AskRetreat{}:
      raw_retreat_at(i)
    case AskGuard{step}:
      raw_guard_at(step, i)

# Cells i, i + 1, ... of one question, `left` of them.
def raw_rows(left: Nat, +i: U32, +q: Ask) -> IO(Unit):
  match left:
    case 0n:
      IO.pure(Unit, Unit{})
    case 1n+p:
      do IO<Unit>:
        IO.print(raw_row(q, i))
        raw_rows(p, (i + 1 : U32), q)

# The raw table: 3463 lines. sim/steps.py loads this at startup, with the table above.
def raw_table() -> IO(Unit):
  do IO<Unit>:
    raw_rows(16n, 0, AskWatch{})
    raw_rows(128n, 0, AskApproach{})
    raw_rows(6n, 0, AskReady{})
    raw_rows(512n, 0, AskReach{})
    raw_rows(192n, 0, AskSeat{})
    raw_rows(2n, 0, AskGrip{})
    raw_rows(32n, 0, AskLiftCheck{})
    raw_rows(128n, 0, AskLift{})
    raw_rows(12n, 0, AskCarry{})
    raw_rows(16n, 0, AskLowerCheck{})
    raw_rows(64n, 0, AskLower{})
    raw_rows(3n, 0, AskLetGo{})
    raw_rows(48n, 0, AskRetreat{})
    raw_rows(576n, 0, AskGuard{Lift{}})
    raw_rows(1152n, 0, AskGuard{Carry{}})
    raw_rows(576n, 0, AskGuard{Lower{}})

def both_tables() -> IO(Unit):
  do IO<Unit>:
    table()
    raw_table()

def by_mode(raw: Bool, all: Bool) -> IO(Unit):
  match raw all:
    case True{} _:
      raw_table()
    case False{} True{}:
      both_tables()
    case False{} False{}:
      IO.die(Unit, 2, "usage: bend carry/steps.bend [raw|all]")

# No argument: the table of 102 lines, as before. `raw`: the raw table. `all`: both.
def by_args(args: List<String>) -> IO(Unit):
  match args:
    case Nil{}:
      table()
    case Con{prog, Nil{}}:
      table()
    case Con{prog, Con{+mode, rest}}:
      by_mode(String.eq(mode, "raw"), String.eq(mode, "all"))

def main() -> IO(Unit):
  do IO<Unit>:
    args : List<String> <- IO.args()
    by_args(args)
