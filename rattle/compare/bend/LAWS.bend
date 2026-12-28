# The laws of the robots' command gate (gate/gate.bend). A person owns this
# file; an agent does not edit a law to make a proof pass. PROOF.bend must
# prove every one: `bend PROOF.bend` is the gate.
#
# These cover spoken commands only. What the physics does to a robot on its
# own (it topples, the get-up finishes) is host code in sim/world.py.
import Base
import ./gate/gate.bend as Gate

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

