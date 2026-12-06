# Step-to-step decisions of the two-robot carry (sim/carry.py).
#
# The carry is ten steps: approach, ready, reach, seat, grip, lift, carry, lower, let_go,
# retreat. Every tick (20 ms) the host asks two questions and does what the answers say:
#
#   watch(fallen, held, tipping)   before it moves anything: is a robot down, or is one
#                                  tipping while the grips hold the bar? Then call it off.
#   decide(<step and its facts>)   after it has moved the arms and legs for this tick:
#                                  stay in the step, go on to the next one, or call it off.
#
# The facts are Booleans the host computes from the simulation, with the thresholds that
# are in sim/carry.py. They are named and explained at `Now` below. Everything continuous
# (servoing the arms, balancing the load, walking) is host code and is not decided here.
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
  # down: the bar is back at its resting height.  unloaded: the hands carry less than 8 N.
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
def main() -> IO(Unit):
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
