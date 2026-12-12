# The two robots' modes as one machine.
#
# gate/gate.bend answers one question: may ONE robot, in the mode it is in, take a spoken
# command? This file is everything else that changes a mode: what a command does to the
# pair (a call makes the OTHER robot come, a carry starts for BOTH), and what physics does
# (a robot topples, a fall settles, a get-up finishes, a called robot arrives, a walk ends,
# a carry ends). The host (sim/world.py, through sim/fleet.py) keeps one value of `Both`,
# tells this machine what happened, and takes the new value. It never writes a mode itself.
#
#   step(state, happening) -> state      one thing happens
#   run(happenings, state) -> state      a whole sequence of them
#
# Whether a spoken command is allowed is always `Gate.decide`; nothing here repeats or
# overrides that table. WHEN a physics event has happened (the robot is on the ground, 3 s
# have passed, it is within 30 cm of its place) is measured by the host and is not decided
# or proven here.
import Base
import ./gate.bend as Gate

type Robot is Data:
  Alpha{}
  Bravo{}

# What one robot is doing: its mode, and the one thing the host remembers in that mode.
type Doing is Data:
  Still{}                     # idle
  Afoot{following: Bool}      # walking.     following: holding formation beside the other robot
  Called{together: Bool}      # coming.      together: walk on together once it arrives
  Tumbling{}                  # falling
  Floored{}                   # down
  Rising{then_walk: Bool}     # getting up.  then_walk: walk once it is up
  Hauling{}                   # carrying

# The state: what Alpha is doing and what Bravo is doing.
type Both is Data:
  Both{alpha: Doing, bravo: Doing}

# A spoken command for one robot, as the voice agent can give it. (The gate's own names
# for the actions are Walk, Stop, ...: hence Say.) The gate has two more actions, Carry
# and Come. Neither is a command for one robot here: a carry is asked of both at once
# (CarryAsked), and a robot comes only because the other one called it (SayCall).
type Order is Data:
  SayWalk{}
  SayStop{}
  SayFall{}
  SayGetUp{then_walk: Bool}   # then_walk: "get up and keep walking"
  SayCall{together: Bool}     # call the other robot over; together: "... and walk together"

# What the host can report about one robot. Each belongs to one mode (Toppled to several).
type Physics is Data:
  Landed{}       # falling:     it is on the ground
  Steadied{}     # falling:     3 s have passed and it is still on its feet
  Stood{}        # getting up:  the get-up has finished
  WalkEnded{}    # walking:     it reached the cargo rack or the edge of the field, or walked 40 s
  Arrived{}      # coming:      it stands beside the robot that called it, facing the same way
  GaveUp{}       # coming:      40 s have passed and it is not there
  Toppled{}      # on its feet or carrying: it is on the ground without having been told to fall
  FollowCheck{}  # walking:     asked every tick of a follower: is the robot I follow still walking?

# `Event` is taken by Base, hence Happening.
type Happening is Data:
  Said{who: Robot, order: Order}    # a spoken command for one robot
  CarryAsked{}                      # the request, to both at once, to carry the beam
  Felt{who: Robot, what: Physics}   # physics, for one robot
  CarryOver{}                       # physics, for the pair: the carry has ended, finished or called off

# ---- one robot

def mode(d: Doing) -> Gate.Mode:
  match d:
    case Still{}:
      Gate.Idle{}
    case Afoot{following}:
      Gate.Walking{}
    case Called{together}:
      Gate.Coming{}
    case Tumbling{}:
      Gate.Falling{}
    case Floored{}:
      Gate.Down{}
    case Rising{then_walk}:
      Gate.GettingUp{}
    case Hauling{}:
      Gate.Carrying{}

# A robot newly put into mode m. `note` is what came with the command: "then walk" for a
# get-up, "walk together" for a call. A robot told to walk is not following anybody.
def enter(m: Gate.Mode, note: Bool) -> Doing:
  match m:
    case Gate.Idle{}:
      Still{}
    case Gate.Walking{}:
      Afoot{False{}}
    case Gate.Coming{}:
      Called{note}
    case Gate.Falling{}:
      Tumbling{}
    case Gate.Down{}:
      Floored{}
    case Gate.GettingUp{}:
      Rising{note}
    case Gate.Carrying{}:
      Hauling{}

# The robot an event is about, and the other one, after the event.
type Two is Data:
  Two{me: Doing, other: Doing}

def me_of(t: Two) -> Doing:
  match t:
    case Two{me, other}:
      me

def other_of(t: Two) -> Doing:
  match t:
    case Two{me, other}:
      other

# ---- leaving a formation
#
# Two robots walking together: the one that arrived follows the one that called. If each
# was called by the other in turn, each follows the other. A robot that is taken out of
# its walk (by a command, by being called, by a fall, by the end of the field) while it
# follows the other also ends the other's following of it. Only that flag changes; the
# other robot's mode never does (law fleet_orders_leave_the_other_alone and its fellows).

def stop_following(+d: Doing) -> Doing:
  match d:
    case Afoot{following}:
      Afoot{False{}}
    case _:
      d

def unlink_if(following: Bool, +other: Doing) -> Doing:
  match following:
    case True{}:
      stop_following(other)
    case False{}:
      other

def unlink(me: Doing, +other: Doing) -> Doing:
  match me:
    case Afoot{following}:
      unlink_if(following, other)
    case _:
      other

# ---- spoken commands. `me` is the robot spoken to.

def action(o: Order) -> Gate.Action:
  match o:
    case SayWalk{}:
      Gate.Walk{}
    case SayStop{}:
      Gate.Stop{}
    case SayFall{}:
      Gate.Fall{}
    case SayGetUp{then_walk}:
      Gate.GetUp{}
    case SayCall{together}:
      Gate.Call{}

# The gate's verdict on walk, stop, fall or get up, carried out: allowed, the robot enters
# the mode the gate names; refused, nothing changes for either robot.
def moved(v: Gate.Verdict, note: Bool, +me: Doing, +other: Doing) -> Two:
  match v:
    case Gate.Allowed{n}:
      Two{enter(n, note), unlink(me, other)}
    case Gate.Refused{reason}:
      Two{me, other}

# A call that the caller may make: the other robot comes if the gate lets it come, and the
# caller goes on with what it was doing. If the other cannot come, nothing changes.
def answered(theirs: Gate.Verdict, together: Bool, +me: Doing, +other: Doing) -> Two:
  match theirs:
    case Gate.Allowed{n}:
      Two{unlink(other, me), enter(n, together)}
    case Gate.Refused{reason}:
      Two{me, other}

# `mine` is the gate's verdict on the caller using the radio, `theirs` its verdict on the
# other robot coming.
def called(mine: Gate.Verdict, theirs: Gate.Verdict, together: Bool, +me: Doing, +other: Doing) -> Two:
  match mine:
    case Gate.Allowed{here}:
      answered(theirs, together, me, other)
    case Gate.Refused{reason}:
      Two{me, other}

def said(+me: Doing, +other: Doing, o: Order) -> Two:
  match o:
    case SayWalk{}:
      moved(Gate.decide(mode(me), Gate.Walk{}), False{}, me, other)
    case SayStop{}:
      moved(Gate.decide(mode(me), Gate.Stop{}), False{}, me, other)
    case SayFall{}:
      moved(Gate.decide(mode(me), Gate.Fall{}), False{}, me, other)
    case SayGetUp{then_walk}:
      moved(Gate.decide(mode(me), Gate.GetUp{}), then_walk, me, other)
    case SayCall{together}:
      called(Gate.decide(mode(me), Gate.Call{}), Gate.decide(mode(other), Gate.Come{}), together, me, other)

# ---- physics. `me` is the robot it happened to.

def landed(+me: Doing) -> Doing:
  match me:
    case Tumbling{}:
      Floored{}
    case _:
      me

def steadied(+me: Doing) -> Doing:
  match me:
    case Tumbling{}:
      Still{}
    case _:
      me

# Up again. If it was told "then walk", that walk is now a command to a robot standing
# idle, and the gate decides it like any other.
def after_get_up(then_walk: Bool) -> Doing:
  match then_walk:
    case True{}:
      enter(Gate.next(Gate.Idle{}, Gate.Walk{}), False{})
    case False{}:
      Still{}

def stood(+me: Doing) -> Doing:
  match me:
    case Rising{then_walk}:
      after_get_up(then_walk)
    case _:
      me

def walk_ended(+me: Doing, +other: Doing) -> Two:
  match me:
    case Afoot{following}:
      Two{Still{}, unlink_if(following, other)}
    case _:
      Two{me, other}

# The robot that arrived falls in beside the one that called it: both walk, the arrival
# following. Only beside a leader that is standing idle or already walking; otherwise the
# arrival waits, idle.
def fall_in(+leader: Doing) -> Two:
  match leader:
    case Still{}:
      Two{Afoot{True{}}, Afoot{False{}}}
    case Afoot{following}:
      Two{Afoot{True{}}, Afoot{following}}
    case _:
      Two{Still{}, leader}

def joined(together: Bool, +leader: Doing) -> Two:
  match together:
    case True{}:
      fall_in(leader)
    case False{}:
      Two{Still{}, leader}

def arrived(+me: Doing, +other: Doing) -> Two:
  match me:
    case Called{together}:
      joined(together, other)
    case _:
      Two{me, other}

def gave_up(+me: Doing) -> Doing:
  match me:
    case Called{together}:
      Still{}
    case _:
      me

# The end of a carry for one robot: a carrier stands idle, anything else is left alone.
def set_down(+d: Doing) -> Doing:
  match d:
    case Hauling{}:
      Still{}
    case _:
      d

# A robot found on the ground that was on its feet or carrying is down. If it was carrying,
# the carry is over for the other robot too: nobody carries alone.
def toppled(+me: Doing, +other: Doing) -> Two:
  match me:
    case Still{}:
      Two{Floored{}, other}
    case Afoot{following}:
      Two{Floored{}, unlink_if(following, other)}
    case Called{together}:
      Two{Floored{}, other}
    case Hauling{}:
      Two{Floored{}, set_down(other)}
    case _:
      Two{me, other}

def is_walking(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Walking{}:
      True{}
    case _:
      False{}

def beside(leader_walks: Bool) -> Doing:
  match leader_walks:
    case True{}:
      Afoot{True{}}
    case False{}:
      Still{}

def keep_up(following: Bool, leader_walks: Bool) -> Doing:
  match following:
    case True{}:
      beside(leader_walks)
    case False{}:
      Afoot{False{}}

# A follower stops, idle, when the robot it follows is no longer walking.
def follow_check(+me: Doing, other: Doing) -> Doing:
  match me:
    case Afoot{following}:
      keep_up(following, is_walking(mode(other)))
    case _:
      me

def felt(+me: Doing, +other: Doing, p: Physics) -> Two:
  match p:
    case Landed{}:
      Two{landed(me), other}
    case Steadied{}:
      Two{steadied(me), other}
    case Stood{}:
      Two{stood(me), other}
    case WalkEnded{}:
      walk_ended(me, other)
    case Arrived{}:
      arrived(me, other)
    case GaveUp{}:
      Two{gave_up(me), other}
    case Toppled{}:
      toppled(me, other)
    case FollowCheck{}:
      Two{follow_check(me, other), other}

# ---- the pair

# The carry starts for both robots or for neither: each must be allowed to join by the gate.
def both_join(vb: Gate.Verdict, na: Gate.Mode, +a: Doing, +b: Doing) -> Both:
  match vb:
    case Gate.Allowed{nb}:
      Both{enter(na, False{}), enter(nb, False{})}
    case Gate.Refused{reason}:
      Both{a, b}

def join(va: Gate.Verdict, vb: Gate.Verdict, +a: Doing, +b: Doing) -> Both:
  match va:
    case Gate.Allowed{na}:
      both_join(vb, na, a, b)
    case Gate.Refused{reason}:
      Both{a, b}

def carry_asked(+a: Doing, +b: Doing) -> Both:
  join(Gate.decide(mode(a), Gate.Carry{}), Gate.decide(mode(b), Gate.Carry{}), a, b)

def as_alpha(+t: Two) -> Both:
  Both{me_of(t), other_of(t)}

def as_bravo(+t: Two) -> Both:
  Both{other_of(t), me_of(t)}

def told(who: Robot, +a: Doing, +b: Doing, o: Order) -> Both:
  match who:
    case Alpha{}:
      as_alpha(said(a, b, o))
    case Bravo{}:
      as_bravo(said(b, a, o))

def sensed(who: Robot, +a: Doing, +b: Doing, p: Physics) -> Both:
  match who:
    case Alpha{}:
      as_alpha(felt(a, b, p))
    case Bravo{}:
      as_bravo(felt(b, a, p))

def happen(h: Happening, +a: Doing, +b: Doing) -> Both:
  match h:
    case Said{who, order}:
      told(who, a, b, order)
    case CarryAsked{}:
      carry_asked(a, b)
    case Felt{who, what}:
      sensed(who, a, b, what)
    case CarryOver{}:
      Both{set_down(a), set_down(b)}

# The whole mode machine.
def step(s: Both, h: Happening) -> Both:
  match s:
    case Both{a, b}:
      happen(h, a, b)

# The list comes first because it is the argument that shrinks.
def run(hs: List<&2, Happening>, s: Both) -> Both:
  match hs:
    case Nil{}:
      s
    case Con{h, rest}:
      run(rest, step(s, h))

# Where every run starts, and where a scene reset returns to: both idle.
def start() -> Both:
  Both{Still{}, Still{}}

# ---- helpers the laws are stated with

def pick(r: Robot, a: Doing, b: Doing) -> Doing:
  match r:
    case Alpha{}:
      a
    case Bravo{}:
      b

# What robot r is doing in state s, and its mode.
def at(s: Both, r: Robot) -> Doing:
  match s:
    case Both{a, b}:
      pick(r, a, b)

def mode_of(s: Both, r: Robot) -> Gate.Mode:
  mode(at(s, r))

def partner(r: Robot) -> Robot:
  match r:
    case Alpha{}:
      Bravo{}
    case Bravo{}:
      Alpha{}

# The state in which robot r is doing `me` and the other robot is doing `other`.
def pair(r: Robot, me: Doing, other: Doing) -> Both:
  match r:
    case Alpha{}:
      Both{me, other}
    case Bravo{}:
      Both{other, me}

def is_idle(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Idle{}:
      True{}
    case _:
      False{}

def is_coming(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Coming{}:
      True{}
    case _:
      False{}

def is_falling(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Falling{}:
      True{}
    case _:
      False{}

def is_down(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Down{}:
      True{}
    case _:
      False{}

def is_getting_up(m: Gate.Mode) -> Bool:
  match m:
    case Gate.GettingUp{}:
      True{}
    case _:
      False{}

def is_carrying(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Carrying{}:
      True{}
    case _:
      False{}

def down_or_getting_up(m: Gate.Mode) -> Bool:
  match m:
    case Gate.Down{}:
      True{}
    case Gate.GettingUp{}:
      True{}
    case _:
      False{}

def is_call(o: Order) -> Bool:
  match o:
    case SayCall{together}:
      True{}
    case _:
      False{}

# The two physics events that can change the OTHER robot's mode: an arrival (it may start
# the walk together) and a topple (of a carrier: it ends the carry).
def reaches_other(p: Physics) -> Bool:
  match p:
    case Arrived{}:
      True{}
    case Toppled{}:
      True{}
    case _:
      False{}

# ---- printing, for the host

def flag(name: String, b: Bool) -> String:
  match b:
    case True{}:
      "+" ++ name
    case False{}:
      ""

def show_doing(d: Doing) -> String:
  match d:
    case Still{}:
      "idle"
    case Afoot{following}:
      "walking" ++ flag("following", following)
    case Called{together}:
      "coming" ++ flag("together", together)
    case Tumbling{}:
      "falling"
    case Floored{}:
      "down"
    case Rising{then_walk}:
      "getting_up" ++ flag("then_walk", then_walk)
    case Hauling{}:
      "carrying"

def show_robot(r: Robot) -> String:
  match r:
    case Alpha{}:
      "alpha"
    case Bravo{}:
      "bravo"

def show_order(o: Order) -> String:
  match o:
    case SayWalk{}:
      "walk"
    case SayStop{}:
      "stop"
    case SayFall{}:
      "fall"
    case SayGetUp{then_walk}:
      "get_up" ++ flag("then_walk", then_walk)
    case SayCall{together}:
      "call" ++ flag("together", together)

def show_physics(p: Physics) -> String:
  match p:
    case Landed{}:
      "landed"
    case Steadied{}:
      "steadied"
    case Stood{}:
      "stood"
    case WalkEnded{}:
      "walk_ended"
    case Arrived{}:
      "arrived"
    case GaveUp{}:
      "gave_up"
    case Toppled{}:
      "toppled"
    case FollowCheck{}:
      "follow_check"

def show_happening(h: Happening) -> String:
  match h:
    case Said{who, order}:
      show_robot(who) ++ " " ++ show_order(order)
    case CarryAsked{}:
      "carry"
    case Felt{who, what}:
      show_robot(who) ++ " " ++ show_physics(what)
    case CarryOver{}:
      "carry_over"

def show_both(s: Both) -> String:
  match s:
    case Both{a, b}:
      show_doing(a) ++ " " ++ show_doing(b)

def row(+s: Both, +h: Happening) -> String:
  show_both(s) ++ " | " ++ show_happening(h) ++ " -> " ++ show_both(step(s, h))

def robot_rows(+s: Both, +who: Robot) -> IO(Unit):
  do IO<Unit>:
    IO.print(row(s, Said{who, SayWalk{}}))
    IO.print(row(s, Said{who, SayStop{}}))
    IO.print(row(s, Said{who, SayFall{}}))
    IO.print(row(s, Said{who, SayGetUp{False{}}}))
    IO.print(row(s, Said{who, SayGetUp{True{}}}))
    IO.print(row(s, Said{who, SayCall{False{}}}))
    IO.print(row(s, Said{who, SayCall{True{}}}))
    IO.print(row(s, Felt{who, Landed{}}))
    IO.print(row(s, Felt{who, Steadied{}}))
    IO.print(row(s, Felt{who, Stood{}}))
    IO.print(row(s, Felt{who, WalkEnded{}}))
    IO.print(row(s, Felt{who, Arrived{}}))
    IO.print(row(s, Felt{who, GaveUp{}}))
    IO.print(row(s, Felt{who, Toppled{}}))
    IO.print(row(s, Felt{who, FollowCheck{}}))

def rows(+s: Both) -> IO(Unit):
  do IO<Unit>:
    robot_rows(s, Alpha{})
    robot_rows(s, Bravo{})
    IO.print(row(s, CarryAsked{}))
    IO.print(row(s, CarryOver{}))

def rows_with(+a: Doing) -> IO(Unit):
  do IO<Unit>:
    rows(Both{a, Still{}})
    rows(Both{a, Afoot{False{}}})
    rows(Both{a, Afoot{True{}}})
    rows(Both{a, Called{False{}}})
    rows(Both{a, Called{True{}}})
    rows(Both{a, Tumbling{}})
    rows(Both{a, Floored{}})
    rows(Both{a, Rising{False{}}})
    rows(Both{a, Rising{True{}}})
    rows(Both{a, Hauling{}})

# The start state, then the whole table: one line per (state, happening), 100 states by 32
# happenings. sim/fleet.py loads this at startup.
def main() -> IO(Unit):
  do IO<Unit>:
    IO.print("start " ++ show_both(start()))
    rows_with(Still{})
    rows_with(Afoot{False{}})
    rows_with(Afoot{True{}})
    rows_with(Called{False{}})
    rows_with(Called{True{}})
    rows_with(Tumbling{})
    rows_with(Floored{})
    rows_with(Rising{False{}})
    rows_with(Rising{True{}})
    rows_with(Hauling{})
