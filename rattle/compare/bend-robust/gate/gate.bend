# Command gate for the voice-driven robots.
#
# The voice agent turns speech into an action for one robot. The host (Python,
# sim/gate.py) asks this file whether the robot, in the mode it is in now, may
# take that action, and which mode it goes into. The host does what the answer
# says and nothing else. Modes the physics moves a robot into on its own
# (falling -> down, getting up -> idle, arriving -> idle) are not commands and
# are not decided here.
import Base

type Mode is Data:
  Idle{}       # standing still
  Walking{}    # walking, alone or beside a partner
  Coming{}     # walking to another robot that called it
  Falling{}    # pushed over, on the way down
  Down{}       # lying on the ground
  GettingUp{}  # the get-up sequence is running
  Carrying{}   # in a two-robot carry: lining up, lifting, carrying or setting the load down

type Action is Data:
  Walk{}
  Stop{}
  Fall{}
  GetUp{}
  Carry{}  # join the two-robot carry of the cargo beam
  Call{}   # radio another robot; the caller itself does not move
  Come{}   # answer a call: walk over to the caller

type Reason is Data:
  OnTheGround{}
  AlreadyStanding{}
  Busy{}

type Verdict is Data:
  Allowed{next: Mode}
  Refused{reason: Reason}

# A robot on its feet. `here` is the mode it stays in when it only uses the radio.
def on_feet(+here: Mode, action: Action) -> Verdict:
  match action:
    case Walk{}:
      Allowed{Walking{}}
    case Stop{}:
      Allowed{Idle{}}
    case Fall{}:
      Allowed{Falling{}}
    case GetUp{}:
      Refused{AlreadyStanding{}}
    case Carry{}:
      Allowed{Carrying{}}
    case Call{}:
      Allowed{here}
    case Come{}:
      Allowed{Coming{}}

def on_ground(action: Action) -> Verdict:
  match action:
    case Walk{}:
      Refused{OnTheGround{}}
    case Stop{}:
      Refused{OnTheGround{}}
    case Fall{}:
      Refused{OnTheGround{}}
    case GetUp{}:
      Allowed{GettingUp{}}
    case Carry{}:
      Refused{OnTheGround{}}
    case Call{}:
      Allowed{Down{}}
    case Come{}:
      Refused{OnTheGround{}}

# Mid-fall, mid-get-up or holding the load: only the radio works.
def in_motion(+here: Mode, action: Action) -> Verdict:
  match action:
    case Call{}:
      Allowed{here}
    case _:
      Refused{Busy{}}

def decide(mode: Mode, action: Action) -> Verdict:
  match mode:
    case Idle{}:
      on_feet(Idle{}, action)
    case Walking{}:
      on_feet(Walking{}, action)
    case Coming{}:
      on_feet(Coming{}, action)
    case Falling{}:
      in_motion(Falling{}, action)
    case Down{}:
      on_ground(action)
    case GettingUp{}:
      in_motion(GettingUp{}, action)
    case Carrying{}:
      in_motion(Carrying{}, action)

# ---- helpers the laws are stated with

def allowed(v: Verdict) -> Bool:
  match v:
    case Allowed{n}:
      True{}
    case Refused{r}:
      False{}

def next_of(here: Mode, v: Verdict) -> Mode:
  match v:
    case Allowed{n}:
      n
    case Refused{r}:
      here

# The mode a robot is in after the action: the new one if allowed, the old one if refused.
def next(+mode: Mode, action: Action) -> Mode:
  next_of(mode, decide(mode, action))

def on_its_feet(mode: Mode) -> Bool:
  match mode:
    case Idle{}:
      True{}
    case Walking{}:
      True{}
    case Coming{}:
      True{}
    case _:
      False{}

def is_get_up(a: Action) -> Bool:
  match a:
    case GetUp{}:
      True{}
    case _:
      False{}

def is_carry(a: Action) -> Bool:
  match a:
    case Carry{}:
      True{}
    case _:
      False{}

def is_call(a: Action) -> Bool:
  match a:
    case Call{}:
      True{}
    case _:
      False{}

# ---- printing, for the host

def show_mode(m: Mode) -> String:
  match m:
    case Idle{}:
      "idle"
    case Walking{}:
      "walking"
    case Coming{}:
      "coming"
    case Falling{}:
      "falling"
    case Down{}:
      "down"
    case GettingUp{}:
      "getting_up"
    case Carrying{}:
      "carrying"

def show_reason(r: Reason) -> String:
  match r:
    case OnTheGround{}:
      "on_the_ground"
    case AlreadyStanding{}:
      "already_standing"
    case Busy{}:
      "busy"

def show(v: Verdict) -> String:
  match v:
    case Allowed{n}:
      "allowed " ++ show_mode(n)
    case Refused{r}:
      "refused " ++ show_reason(r)

def row(+m: Mode, +a: String, v: Verdict) -> String:
  show_mode(m) ++ " " ++ a ++ " -> " ++ show(v)

def rows(+m: Mode) -> IO(Unit):
  do IO<Unit>:
    IO.print(row(m, "walk", decide(m, Walk{})))
    IO.print(row(m, "stop", decide(m, Stop{})))
    IO.print(row(m, "fall", decide(m, Fall{})))
    IO.print(row(m, "get_up", decide(m, GetUp{})))
    IO.print(row(m, "carry", decide(m, Carry{})))
    IO.print(row(m, "call", decide(m, Call{})))
    IO.print(row(m, "come", decide(m, Come{})))

# The whole table, one line per (mode, action). sim/gate.py loads this at startup.
def main() -> IO(Unit):
  do IO<Unit>:
    rows(Idle{})
    rows(Walking{})
    rows(Coming{})
    rows(Falling{})
    rows(Down{})
    rows(GettingUp{})
    rows(Carrying{})
