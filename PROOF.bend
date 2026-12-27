# The proofs of LAWS.bend. An agent writes these, with the code.
import Base
import ./gate/gate.bend as Gate
import ./carry/steps.bend as Steps
import ./gate/fleet.bend as Fleet  # fleet
import ./LAWS.bend as Laws

def disc(b: Bool) -> Type:
  match b:
    case True{}:
      Unit
    case False{}:
      Empty

def true_is_not_false(e: {True{} == False{} : Bool}) -> Empty:
  %e : disc(_)
  Unit{}

def disc_f(b: Bool) -> Type:
  match b:
    case True{}:
      Empty
    case False{}:
      Unit

def false_is_not_true(e: {False{} == True{} : Bool}) -> Empty:
  %e : disc_f(_)
  Unit{}

def Laws.down_never_walks():
  {==}

def Laws.get_up_needs_down(m, e):
  match m:
    case Gate.Idle{}:
      Empty.absurd({Gate.Idle{} == Gate.Down{} : Gate.Mode}, true_is_not_false(e))
    case Gate.Walking{}:
      Empty.absurd({Gate.Walking{} == Gate.Down{} : Gate.Mode}, true_is_not_false(e))
    case Gate.Coming{}:
      Empty.absurd({Gate.Coming{} == Gate.Down{} : Gate.Mode}, true_is_not_false(e))
    case Gate.Falling{}:
      Empty.absurd({Gate.Falling{} == Gate.Down{} : Gate.Mode}, true_is_not_false(e))
    case Gate.Down{}:
      {==}
    case Gate.GettingUp{}:
      Empty.absurd({Gate.GettingUp{} == Gate.Down{} : Gate.Mode}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.Carrying{} == Gate.Down{} : Gate.Mode}, true_is_not_false(e))

def Laws.down_stays_down_until_get_up(a, e):
  match a:
    case Gate.Walk{}:
      {==}
    case Gate.Stop{}:
      {==}
    case Gate.Fall{}:
      {==}
    case Gate.GetUp{}:
      Empty.absurd({Gate.GettingUp{} == Gate.Down{} : Gate.Mode}, false_is_not_true(e))
    case Gate.Carry{}:
      {==}
    case Gate.Call{}:
      {==}
    case Gate.Come{}:
      {==}

def Laws.fallen_robot_cannot_be_summoned():
  {==}

def Laws.falling_is_uninterruptible(a, e):
  match a:
    case Gate.Walk{}:
      {==}
    case Gate.Stop{}:
      {==}
    case Gate.Fall{}:
      {==}
    case Gate.GetUp{}:
      {==}
    case Gate.Carry{}:
      {==}
    case Gate.Call{}:
      Empty.absurd({True{} == False{} : Bool}, false_is_not_true(e))
    case Gate.Come{}:
      {==}

def Laws.getting_up_is_uninterruptible(a, e):
  match a:
    case Gate.Walk{}:
      {==}
    case Gate.Stop{}:
      {==}
    case Gate.Fall{}:
      {==}
    case Gate.GetUp{}:
      {==}
    case Gate.Carry{}:
      {==}
    case Gate.Call{}:
      Empty.absurd({True{} == False{} : Bool}, false_is_not_true(e))
    case Gate.Come{}:
      {==}

def Laws.call_always_works(m):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      {==}
    case Gate.Down{}:
      {==}
    case Gate.GettingUp{}:
      {==}
    case Gate.Carrying{}:
      {==}

def Laws.down_can_get_up():
  {==}

def Laws.on_feet_walks(m, e):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.Refused{Gate.OnTheGround{}} == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))

def Laws.on_feet_stops(m, e):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      Empty.absurd({Gate.decide(Gate.Falling{}, Gate.Stop{}) == Gate.Allowed{Gate.Idle{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.decide(Gate.Down{}, Gate.Stop{}) == Gate.Allowed{Gate.Idle{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.decide(Gate.GettingUp{}, Gate.Stop{}) == Gate.Allowed{Gate.Idle{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.decide(Gate.Carrying{}, Gate.Stop{}) == Gate.Allowed{Gate.Idle{}} : Gate.Verdict}, true_is_not_false(e))

def Laws.on_feet_falls(m, e):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.Refused{Gate.OnTheGround{}} == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))

def Laws.on_feet_comes(m, e):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.Refused{Gate.OnTheGround{}} == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))

def Laws.down_cannot_carry():
  {==}

def Laws.carrying_is_uninterruptible(a, e):
  match a:
    case Gate.Walk{}:
      {==}
    case Gate.Stop{}:
      {==}
    case Gate.Fall{}:
      {==}
    case Gate.GetUp{}:
      {==}
    case Gate.Carry{}:
      {==}
    case Gate.Call{}:
      Empty.absurd({True{} == False{} : Bool}, false_is_not_true(e))
    case Gate.Come{}:
      {==}

def Laws.on_feet_carries(m, e):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.Refused{Gate.OnTheGround{}} == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.Refused{Gate.Busy{}} == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))

# ==== the steps of the two-robot carry (carry/steps.bend) ======================
def truth() -> {True{} == True{} : Bool}:
  {==}

# Rule 1. Every way the check can fail leaves Lift where it is or calls the carry off.
def Laws.lift_moves_off_only_after_the_check(clear, level, even, steady, late, e):
  match clear level even steady late:
    case False{} _ _ _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} _ _ _ True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} _ _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} _ _ True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{} _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{} _ True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} True{} False{}:
      {==}
    case True{} True{} True{} True{} True{}:
      {==}

# Rule 2. The watch answers before the step is looked at, so the step and its facts stay
# variables; only "is a robot also down" changes which reason is given.
def Laws.tipping_carrier_always_lets_go(s, fallen, p, q, r, u, v):
  match fallen:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.tipping_is_called_off_as_tipping():
  {==}

# Rule 3, by induction over the ticks. The invariant is Steps.grips_ok.
#
# One step's answer turned into a verdict and carried out keeps the invariant.
def settle_keeps(o: Steps.Outcome, s: Steps.Step, held: Bool, e: {True{} == Steps.grips_ok(Steps.On{s, held}) : Bool}) -> {True{} == Steps.grips_ok(Steps.act_on(Steps.settle(o, s), held)) : Bool}:
  match o:
    case Steps.Stay{}:
      e
    case Steps.Open{}:
      match s:
        case Steps.Approach{}:
          e
        case Steps.Prepare{}:
          e
        case Steps.Reach{}:
          e
        case Steps.Seat{}:
          e
        case Steps.Grip{}:
          e
        case Steps.Lift{}:
          {==}
        case Steps.Carry{}:
          {==}
        case Steps.Lower{}:
          {==}
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          e
    case Steps.Next{}:
      match s:
        case Steps.Approach{}:
          match held:
            case False{}:
              {==}
            case True{}:
              Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
        case Steps.Prepare{}:
          match held:
            case False{}:
              {==}
            case True{}:
              Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
        case Steps.Reach{}:
          match held:
            case False{}:
              {==}
            case True{}:
              Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
        case Steps.Seat{}:
          match held:
            case False{}:
              {==}
            case True{}:
              Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
        case Steps.Grip{}:
          {==}
        case Steps.Lift{}:
          {==}
        case Steps.Carry{}:
          {==}
        case Steps.Lower{}:
          {==}
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          {==}
    case Steps.GiveUp{why}:
      {==}

# Whatever the watch answers, the tick keeps the invariant.
def after_keeps(w: Steps.Watch, s: Steps.Step, held: Bool, p: Bool, q: Bool, r: Bool, u: Bool, v: Bool, e: {True{} == Steps.grips_ok(Steps.On{s, held}) : Bool}) -> {True{} == Steps.grips_ok(Steps.after_watch(w, s, held, p, q, r, u, v)) : Bool}:
  match w:
    case Steps.AllWell{}:
      match s:
        case Steps.Approach{}:
          settle_keeps(Steps.outcome(Steps.AtApproach{p, q}), Steps.Approach{}, held, e)
        case Steps.Prepare{}:
          settle_keeps(Steps.outcome(Steps.AtReady{p, q, r}), Steps.Prepare{}, held, e)
        case Steps.Reach{}:
          settle_keeps(Steps.outcome(Steps.AtReach{p, q, r}), Steps.Reach{}, held, e)
        case Steps.Seat{}:
          settle_keeps(Steps.outcome(Steps.AtSeat{p, q, r}), Steps.Seat{}, held, e)
        case Steps.Grip{}:
          settle_keeps(Steps.outcome(Steps.AtGrip{p}), Steps.Grip{}, held, e)
        case Steps.Lift{}:
          settle_keeps(Steps.outcome(Steps.AtLift{p, q, r, u, v}), Steps.Lift{}, held, e)
        case Steps.Carry{}:
          settle_keeps(Steps.outcome(Steps.AtCarry{p, q}), Steps.Carry{}, held, e)
        case Steps.Lower{}:
          settle_keeps(Steps.outcome(Steps.AtLower{p, q, r, u}), Steps.Lower{}, held, e)
        case Steps.LetGo{}:
          settle_keeps(Steps.outcome(Steps.AtLetGo{p, q}), Steps.LetGo{}, held, e)
        case Steps.Retreat{}:
          settle_keeps(Steps.outcome(Steps.AtRetreat{p, q, r}), Steps.Retreat{}, held, e)
    case Steps.CallOff{why}:
      {==}

def tick_keeps(st: Steps.State, k: Steps.Seen, e: {True{} == Steps.grips_ok(st) : Bool}) -> {True{} == Steps.grips_ok(Steps.tick(st, k)) : Bool}:
  match st:
    case Steps.On{s, +held}:
      match k:
        case Steps.Seen{fallen, tipping, p, q, r, u, v}:
          after_keeps(Steps.watch(fallen, held, tipping), s, held, p, q, r, u, v, e)
    case Steps.Over{held}:
      e

def run_keeps(ts: List<&2, Steps.Seen>, +st: Steps.State, e: {True{} == Steps.grips_ok(st) : Bool}) -> {True{} == Steps.grips_ok(Steps.run(ts, st)) : Bool}:
  match ts:
    case Nil{}:
      e
    case Con{+k, rest}:
      run_keeps(rest, Steps.tick(st, k), tick_keeps(st, k, e))

def Laws.carry_always_ends_released(ts):
  run_keeps(ts, Steps.On{Steps.Approach{}, False{}}, truth())

# Rule 4. Of a step's four answers, only "next" can engage, and only in Grip.
def engage_needs_grip(o: Steps.Outcome, s: Steps.Step, e: {True{} == Steps.engages(Steps.settle(o, s)) : Bool}) -> {s == Steps.Grip{} : Steps.Step}:
  match o:
    case Steps.Stay{}:
      Empty.absurd({s == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
    case Steps.Open{}:
      match s:
        case Steps.Approach{}:
          Empty.absurd({Steps.Approach{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Prepare{}:
          Empty.absurd({Steps.Prepare{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Reach{}:
          Empty.absurd({Steps.Reach{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Seat{}:
          Empty.absurd({Steps.Seat{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Grip{}:
          {==}
        case Steps.Lift{}:
          Empty.absurd({Steps.Lift{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Carry{}:
          Empty.absurd({Steps.Carry{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Lower{}:
          Empty.absurd({Steps.Lower{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.LetGo{}:
          Empty.absurd({Steps.LetGo{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Retreat{}:
          Empty.absurd({Steps.Retreat{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
    case Steps.Next{}:
      match s:
        case Steps.Approach{}:
          Empty.absurd({Steps.Approach{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Prepare{}:
          Empty.absurd({Steps.Prepare{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Reach{}:
          Empty.absurd({Steps.Reach{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Seat{}:
          Empty.absurd({Steps.Seat{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Grip{}:
          {==}
        case Steps.Lift{}:
          Empty.absurd({Steps.Lift{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Carry{}:
          Empty.absurd({Steps.Carry{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Lower{}:
          Empty.absurd({Steps.Lower{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.LetGo{}:
          Empty.absurd({Steps.LetGo{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
        case Steps.Retreat{}:
          Empty.absurd({Steps.Retreat{} == Steps.Grip{} : Steps.Step}, true_is_not_false(e))
    case Steps.GiveUp{why}:
      Empty.absurd({s == Steps.Grip{} : Steps.Step}, true_is_not_false(e))

def Laws.only_the_grip_step_engages(now, e):
  engage_needs_grip(Steps.outcome(now), Steps.step_of(now), e)

def Laws.grip_waits_for_the_hands_to_close():
  {==}

def Laws.seat_goes_on_only_with_hands_on_the_bar(seated, late, hands_off, e):
  match seated late hands_off:
    case False{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{} False{}:
      {==}
    case False{} True{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} False{}:
      {==}
    case True{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))

# Rule 5. Every answer of every step, turned into a verdict, is in order.
def settle_in_order(o: Steps.Outcome, s: Steps.Step) -> {True{} == Steps.in_order(s, Steps.settle(o, s)) : Bool}:
  match o:
    case Steps.Stay{}:
      match s:
        case Steps.Approach{}:
          {==}
        case Steps.Prepare{}:
          {==}
        case Steps.Reach{}:
          {==}
        case Steps.Seat{}:
          {==}
        case Steps.Grip{}:
          {==}
        case Steps.Lift{}:
          {==}
        case Steps.Carry{}:
          {==}
        case Steps.Lower{}:
          {==}
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          {==}
    case Steps.Open{}:
      match s:
        case Steps.Approach{}:
          {==}
        case Steps.Prepare{}:
          {==}
        case Steps.Reach{}:
          {==}
        case Steps.Seat{}:
          {==}
        case Steps.Grip{}:
          {==}
        case Steps.Lift{}:
          {==}
        case Steps.Carry{}:
          {==}
        case Steps.Lower{}:
          {==}
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          {==}
    case Steps.Next{}:
      match s:
        case Steps.Approach{}:
          {==}
        case Steps.Prepare{}:
          {==}
        case Steps.Reach{}:
          {==}
        case Steps.Seat{}:
          {==}
        case Steps.Grip{}:
          {==}
        case Steps.Lift{}:
          {==}
        case Steps.Carry{}:
          {==}
        case Steps.Lower{}:
          {==}
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          {==}
    case Steps.GiveUp{why}:
      {==}

def Laws.steps_go_forward_one_at_a_time(now):
  settle_in_order(Steps.outcome(now), Steps.step_of(now))

# Rule 7.
def Laws.set_down_goes_on_only_when_resting(down, unloaded, settled, late, e):
  match down unloaded settled late:
    case False{} _ _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} _ _ True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} _ True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} False{}:
      {==}
    case True{} True{} True{} True{}:
      {==}

def Laws.set_down_is_called_off_only_by_its_timeout(down, unloaded, settled, late, e):
  match down unloaded settled late:
    case False{} _ _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} _ _ True{}:
      {==}
    case True{} False{} _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} _ True{}:
      {==}
    case True{} True{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{} True{}:
      {==}
    case True{} True{} True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} True{}:
      {==}

# Of a step's four answers, "open" releases only in let go, and "next" only out of it.
def release_needs_let_go(o: Steps.Outcome, s: Steps.Step, e: {True{} == Steps.releases(Steps.settle(o, s)) : Bool}) -> {s == Steps.LetGo{} : Steps.Step}:
  match o:
    case Steps.Stay{}:
      Empty.absurd({s == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
    case Steps.Open{}:
      match s:
        case Steps.Approach{}:
          Empty.absurd({Steps.Approach{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Prepare{}:
          Empty.absurd({Steps.Prepare{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Reach{}:
          Empty.absurd({Steps.Reach{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Seat{}:
          Empty.absurd({Steps.Seat{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Grip{}:
          Empty.absurd({Steps.Grip{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Lift{}:
          Empty.absurd({Steps.Lift{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Carry{}:
          Empty.absurd({Steps.Carry{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Lower{}:
          Empty.absurd({Steps.Lower{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          Empty.absurd({Steps.Retreat{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
    case Steps.Next{}:
      match s:
        case Steps.Approach{}:
          Empty.absurd({Steps.Approach{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Prepare{}:
          Empty.absurd({Steps.Prepare{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Reach{}:
          Empty.absurd({Steps.Reach{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Seat{}:
          Empty.absurd({Steps.Seat{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Grip{}:
          Empty.absurd({Steps.Grip{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Lift{}:
          Empty.absurd({Steps.Lift{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Carry{}:
          Empty.absurd({Steps.Carry{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.Lower{}:
          Empty.absurd({Steps.Lower{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
        case Steps.LetGo{}:
          {==}
        case Steps.Retreat{}:
          Empty.absurd({Steps.Retreat{} == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))
    case Steps.GiveUp{why}:
      Empty.absurd({s == Steps.LetGo{} : Steps.Step}, true_is_not_false(e))

def Laws.planned_release_only_in_let_go(now, e):
  release_needs_let_go(Steps.outcome(now), Steps.step_of(now), e)

def Laws.let_go_holds_until_the_hands_open():
  {==}

# Rule 6: liveness. Each is one or two cases of the table.
def Laws.steady_pair_is_left_alone(held):
  match held:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.approach_advances(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.ready_advances(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.reach_advances(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.seat_advances(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.grip_closes_on_the_bar():
  {==}

def Laws.lift_advances_when_the_check_passes(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.carry_advances(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.lower_advances(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.let_go_opens_the_hands():
  {==}

def Laws.let_go_advances(opened):
  match opened:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.retreat_finishes(late):
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

# What the code does beyond the seven rules.
def Laws.fallen_robot_always_ends_the_carry(s, held, tipping, p, q, r, u, v):
  match held tipping:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def Laws.lean_without_a_grip_is_not_an_alarm(tipping):
  match tipping:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.lower_times_out_and_lets_go(down, unloaded, settled, e):
  match down unloaded settled:
    case False{} _ _:
      {==}
    case True{} False{} _:
      {==}
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      Empty.absurd({Steps.Go{Steps.LetGo{}, Steps.Same{}} == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}, false_is_not_true(e))

def Laws.approach_times_out():
  {==}

def Laws.lift_times_out(clear, level, even, steady, e):
  match clear level even steady:
    case False{} _ _ _:
      {==}
    case True{} False{} _ _:
      {==}
    case True{} True{} False{} _:
      {==}
    case True{} True{} True{} False{}:
      {==}
    case True{} True{} True{} True{}:
      Empty.absurd({True{} == False{} : Bool}, false_is_not_true(e))

def Laws.carry_times_out_and_drops_the_bar():
  {==}

def Laws.ready_times_out_and_goes_on(hands_low):
  match hands_low:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.reach_times_out_and_goes_on(in_place):
  match in_place:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.seat_times_out_and_goes_on(seated):
  match seated:
    case False{}:
      {==}
    case True{}:
      {==}

def Laws.retreat_times_out_and_finishes(back):
  match back:
    case False{}:
      {==}
    case True{}:
      {==}

# ==== BEGIN raw proofs ====
#
# How these go. A law about readings has opaque U32 comparisons where the table has facts.
# Each is proven on the facts first, for any Booleans (the lemmas named raw_ and mon_), and
# the law then hands the lemma its comparisons. A lemma ending in 0 is the case analysis
# with the fixed facts already in place; the one without the 0 rewrites the hypotheses in
# (a rewrite cannot come before a match, hence two defs) and calls it.

# ---- the lift check

def raw_lift_unclear0(level: Bool, even: Bool, steady: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{False{}, level, even, steady, late}), Steps.Carry{}) : Bool}:
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_lift_unclear(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e: {False{} == clear : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, late}), Steps.Carry{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{_, level, even, steady, late}), Steps.Carry{}) : Bool}
  raw_lift_unclear0(level, even, steady, late)

def raw_lift_unlevel0(clear: Bool, even: Bool, steady: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, False{}, even, steady, late}), Steps.Carry{}) : Bool}:
  match clear late:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_lift_unlevel(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e: {False{} == level : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, late}), Steps.Carry{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, _, even, steady, late}), Steps.Carry{}) : Bool}
  raw_lift_unlevel0(clear, even, steady, late)

def raw_lift_uneven0(clear: Bool, level: Bool, steady: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, False{}, steady, late}), Steps.Carry{}) : Bool}:
  match clear level late:
    case False{} _ False{}:
      {==}
    case False{} _ True{}:
      {==}
    case True{} False{} False{}:
      {==}
    case True{} False{} True{}:
      {==}
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      {==}

def raw_lift_uneven(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e: {False{} == even : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, late}), Steps.Carry{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, _, steady, late}), Steps.Carry{}) : Bool}
  raw_lift_uneven0(clear, level, steady, late)

def raw_lift_unsteady0(clear: Bool, level: Bool, even: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, False{}, late}), Steps.Carry{}) : Bool}:
  match clear level even late:
    case False{} _ _ False{}:
      {==}
    case False{} _ _ True{}:
      {==}
    case True{} False{} _ False{}:
      {==}
    case True{} False{} _ True{}:
      {==}
    case True{} True{} False{} False{}:
      {==}
    case True{} True{} False{} True{}:
      {==}
    case True{} True{} True{} False{}:
      {==}
    case True{} True{} True{} True{}:
      {==}

def raw_lift_unsteady(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e: {False{} == steady : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, late}), Steps.Carry{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, _, late}), Steps.Carry{}) : Bool}
  raw_lift_unsteady0(clear, level, even, late)

def raw_lift_go(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e1: {True{} == clear : Bool}, e2: {True{} == level : Bool}, e3: {True{} == even : Bool}, e4: {True{} == steady : Bool}) -> {Steps.decide(Steps.AtLift{clear, level, even, steady, late}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtLift{_, level, even, steady, late}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtLift{True{}, _, even, steady, late}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}
  %e3 : {Steps.decide(Steps.AtLift{True{}, True{}, _, steady, late}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}
  %e4 : {Steps.decide(Steps.AtLift{True{}, True{}, True{}, _, late}) == Steps.Go{Steps.Carry{}, Steps.Same{}} : Steps.Verdict}
  Laws.lift_advances_when_the_check_passes(late)

def raw_lift_abort_is_late(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e: {True{} == Steps.calls_off(Steps.decide(Steps.AtLift{clear, level, even, steady, late})) : Bool}) -> {True{} == late : Bool}:
  match clear level even steady late:
    case False{} _ _ _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} _ _ _ True{}:
      {==}
    case True{} False{} _ _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} _ _ True{}:
      {==}
    case True{} True{} False{} _ False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{} _ True{}:
      {==}
    case True{} True{} True{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} False{} True{}:
      {==}
    case True{} True{} True{} True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{} True{} True{}:
      {==}

def Laws.raw_lift_needs_clearance(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  raw_lift_unclear(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

def Laws.raw_lift_needs_a_level_bar(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  raw_lift_unlevel(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

def Laws.raw_lift_needs_an_even_load(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  raw_lift_uneven(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

def Laws.raw_lift_needs_the_hold(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  raw_lift_unsteady(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

# The law proven on the facts, applied to the comparisons.
def Laws.raw_lift_moves_off_only_within_limits(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  Laws.lift_moves_off_only_after_the_check(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

def Laws.raw_lift_advances(clear, tilt, roll, share_a, share_b, hold, ticks, e1, e2, e3, e4):
  raw_lift_go(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e1, e2, e3, e4)

def Laws.raw_lift_gives_up_only_late(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  raw_lift_abort_is_late(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

def Laws.raw_lift_check_is_the_three_tests(clear, tilt, roll, share_a, share_b):
  {==}

# ---- the watch

def raw_tip0(fallen: Bool) -> {True{} == Steps.stops(Steps.watch(fallen, True{}, True{})) : Bool}:
  match fallen:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_tip(fallen: Bool, held: Bool, tipping: Bool, e1: {True{} == held : Bool}, e2: {True{} == tipping : Bool}) -> {True{} == Steps.stops(Steps.watch(fallen, held, tipping)) : Bool}:
  %e1 : {True{} == Steps.stops(Steps.watch(fallen, _, tipping)) : Bool}
  %e2 : {True{} == Steps.stops(Steps.watch(fallen, True{}, _)) : Bool}
  raw_tip0(fallen)

def raw_tip_named(fallen: Bool, held: Bool, tipping: Bool, e0: {False{} == fallen : Bool}, e1: {True{} == held : Bool}, e2: {True{} == tipping : Bool}) -> {Steps.watch(fallen, held, tipping) == Steps.CallOff{Steps.Tipped{}} : Steps.Watch}:
  %e0 : {Steps.watch(_, held, tipping) == Steps.CallOff{Steps.Tipped{}} : Steps.Watch}
  %e1 : {Steps.watch(False{}, _, tipping) == Steps.CallOff{Steps.Tipped{}} : Steps.Watch}
  %e2 : {Steps.watch(False{}, True{}, _) == Steps.CallOff{Steps.Tipped{}} : Steps.Watch}
  Laws.tipping_is_called_off_as_tipping()

def raw_fell0(held: Bool, tipping: Bool) -> {Steps.watch(True{}, held, tipping) == Steps.CallOff{Steps.Fell{}} : Steps.Watch}:
  match held tipping:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_fell(fallen: Bool, held: Bool, tipping: Bool, e: {True{} == fallen : Bool}) -> {Steps.watch(fallen, held, tipping) == Steps.CallOff{Steps.Fell{}} : Steps.Watch}:
  %e : {Steps.watch(_, held, tipping) == Steps.CallOff{Steps.Fell{}} : Steps.Watch}
  raw_fell0(held, tipping)

def raw_steady(fallen: Bool, held: Bool, tipping: Bool, e1: {False{} == fallen : Bool}, e2: {False{} == tipping : Bool}) -> {Steps.watch(fallen, held, tipping) == Steps.AllWell{} : Steps.Watch}:
  %e1 : {Steps.watch(_, held, tipping) == Steps.AllWell{} : Steps.Watch}
  %e2 : {Steps.watch(False{}, held, _) == Steps.AllWell{} : Steps.Watch}
  Laws.steady_pair_is_left_alone(held)

def raw_no_grip(fallen: Bool, held: Bool, tipping: Bool, e1: {False{} == fallen : Bool}, e2: {False{} == held : Bool}) -> {Steps.watch(fallen, held, tipping) == Steps.AllWell{} : Steps.Watch}:
  %e1 : {Steps.watch(_, held, tipping) == Steps.AllWell{} : Steps.Watch}
  %e2 : {Steps.watch(False{}, _, tipping) == Steps.AllWell{} : Steps.Watch}
  Laws.lean_without_a_grip_is_not_an_alarm(tipping)

def Laws.raw_tipping_carrier_lets_go(down, grips, lean_a, lean_b, e1, e2):
  raw_tip(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), e1, e2)

def Laws.raw_tipping_is_called_off_as_tipping(down, grips, lean_a, lean_b, e0, e1, e2):
  raw_tip_named(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), e0, e1, e2)

def Laws.raw_fallen_robot_ends_the_carry(down, grips, lean_a, lean_b, e):
  raw_fell(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), e)

def Laws.raw_steady_pair_is_left_alone(down, grips, lean_a, lean_b, e1, e2):
  raw_steady(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), e1, e2)

def Laws.raw_lean_without_a_grip_is_not_an_alarm(down, grips, lean_a, lean_b, e1, e2):
  raw_no_grip(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), e1, e2)

# ---- the set-down

def raw_lower_loaded0(down: Bool, settled: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, False{}, settled, late}), Steps.LetGo{}) : Bool}:
  match down late:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_lower_loaded(down: Bool, unloaded: Bool, settled: Bool, late: Bool, e: {False{} == unloaded : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, _, settled, late}), Steps.LetGo{}) : Bool}
  raw_lower_loaded0(down, settled, late)

def raw_lower_unsettled0(down: Bool, unloaded: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, unloaded, False{}, late}), Steps.LetGo{}) : Bool}:
  match down unloaded late:
    case False{} _ False{}:
      {==}
    case False{} _ True{}:
      {==}
    case True{} False{} False{}:
      {==}
    case True{} False{} True{}:
      {==}
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      {==}

def raw_lower_unsettled(down: Bool, unloaded: Bool, settled: Bool, late: Bool, e: {False{} == settled : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{down, unloaded, _, late}), Steps.LetGo{}) : Bool}
  raw_lower_unsettled0(down, unloaded, late)

# The reading's "down" is three comparisons: a, the bar is at its resting height; b, its
# centre is near the far rack's line; c, it is not rolled. Down is Bool.and(a, Bool.and(b, c)).

def raw_lower_high0(b: Bool, c: Bool, unloaded: Bool, settled: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(False{}, Bool.and(b, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  match late:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_lower_high(a: Bool, b: Bool, c: Bool, unloaded: Bool, settled: Bool, late: Bool, e: {False{} == a : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(b, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(_, Bool.and(b, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}
  raw_lower_high0(b, c, unloaded, settled, late)

def raw_lower_rests(a: Bool, b: Bool, c: Bool, unloaded: Bool, settled: Bool, late: Bool, e1: {True{} == a : Bool}, e2: {True{} == unloaded : Bool}, e3: {True{} == settled : Bool}, e4: {True{} == b : Bool}, e5: {True{} == c : Bool}) -> {Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(b, c)), unloaded, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtLower{Bool.and(_, Bool.and(b, c)), unloaded, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  %e4 : {Steps.decide(Steps.AtLower{Bool.and(True{}, Bool.and(_, c)), unloaded, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  %e5 : {Steps.decide(Steps.AtLower{Bool.and(True{}, Bool.and(True{}, _)), unloaded, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtLower{Bool.and(True{}, Bool.and(True{}, True{})), _, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  %e3 : {Steps.decide(Steps.AtLower{Bool.and(True{}, Bool.and(True{}, True{})), True{}, _, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  Laws.lower_advances(late)

def Laws.raw_lower_holds_a_bar_that_is_up(up, load, bar, roll, rest, ticks, e):
  raw_lower_high(U32.is_lt(up, 120), U32.is_lt(bar, 300), U32.is_lt(roll, 2000), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

def Laws.raw_lower_holds_a_loaded_bar(up, load, bar, roll, rest, ticks, e):
  raw_lower_loaded(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

def Laws.raw_lower_holds_until_settled(up, load, bar, roll, rest, ticks, e):
  raw_lower_unsettled(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

# The law proven on the facts, applied to the comparisons: "down" is the three of them.
def Laws.raw_lower_lets_go_only_within_limits(up, load, bar, roll, rest, ticks, e):
  Laws.set_down_goes_on_only_when_resting(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

def Laws.raw_lower_advances(up, load, bar, roll, rest, ticks, e1, e2, e3, e4, e5):
  raw_lower_rests(U32.is_lt(up, 120), U32.is_lt(bar, 300), U32.is_lt(roll, 2000), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e1, e2, e3, e4, e5)

def Laws.raw_lower_gives_up_only_late(up, load, bar, roll, rest, ticks, e):
  Laws.set_down_is_called_off_only_by_its_timeout(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

def Laws.raw_lower_check_is_the_two_tests(up, load, bar, roll):
  {==}

# ---- seat and reach

def raw_seat_far0(seated: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, late, True{}}), Steps.Grip{}) : Bool}:
  match seated late:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_seat_far(seated: Bool, late: Bool, hands_off: Bool, e: {True{} == hands_off : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, late, hands_off}), Steps.Grip{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, late, _}), Steps.Grip{}) : Bool}
  raw_seat_far0(seated, late)

def raw_seat_go(seated: Bool, late: Bool, hands_off: Bool, e1: {True{} == seated : Bool}, e2: {False{} == hands_off : Bool}) -> {Steps.decide(Steps.AtSeat{seated, late, hands_off}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtSeat{_, late, hands_off}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtSeat{True{}, late, _}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}
  Laws.seat_advances(late)

def Laws.raw_seat_never_grips_with_a_hand_off_the_bar(hands, far, side_a, yaw_a, side_b, yaw_b, ticks, e):
  raw_seat_far(Bool.and(U32.is_lt(hands, 120), Bool.and(Bool.and(U32.is_lt(side_a, 120), U32.is_lt(yaw_a, 2500)), Bool.and(Bool.and(U32.is_lt(side_b, 120), U32.is_lt(yaw_b, 2500)), U32.is_ge(ticks, 25)))), U32.is_ge(ticks, 351), U32.is_gt(far, 350), e)

def Laws.raw_seat_goes_on_only_within_limits(hands, far, side_a, yaw_a, side_b, yaw_b, ticks, e):
  Laws.seat_goes_on_only_with_hands_on_the_bar(Bool.and(U32.is_lt(hands, 120), Bool.and(Bool.and(U32.is_lt(side_a, 120), U32.is_lt(yaw_a, 2500)), Bool.and(Bool.and(U32.is_lt(side_b, 120), U32.is_lt(yaw_b, 2500)), U32.is_ge(ticks, 25)))), U32.is_ge(ticks, 351), U32.is_gt(far, 350), e)

def Laws.raw_seat_advances(hands, far, side_a, yaw_a, side_b, yaw_b, ticks, e1, e2):
  raw_seat_go(Bool.and(U32.is_lt(hands, 120), Bool.and(Bool.and(U32.is_lt(side_a, 120), U32.is_lt(yaw_a, 2500)), Bool.and(Bool.and(U32.is_lt(side_b, 120), U32.is_lt(yaw_b, 2500)), U32.is_ge(ticks, 25)))), U32.is_ge(ticks, 351), U32.is_gt(far, 350), e1, e2)

def raw_reach_off0(in_place: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, late, True{}}), Steps.Seat{}) : Bool}:
  match in_place late:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_reach_off(in_place: Bool, late: Bool, off_line: Bool, e: {True{} == off_line : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, late, off_line}), Steps.Seat{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, late, _}), Steps.Seat{}) : Bool}
  raw_reach_off0(in_place, late)

def raw_reach_on(in_place: Bool, late: Bool, off_line: Bool, e: {True{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, late, off_line}), Steps.Seat{}) : Bool}) -> {True{} == Bool.and(Bool.or(in_place, late), Bool.not(off_line)) : Bool}:
  match in_place late off_line:
    case False{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{} False{}:
      {==}
    case False{} True{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} False{}:
      {==}
    case True{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))

def raw_reach_go(in_place: Bool, late: Bool, off_line: Bool, e1: {True{} == in_place : Bool}, e2: {False{} == off_line : Bool}) -> {Steps.decide(Steps.AtReach{in_place, late, off_line}) == Steps.Go{Steps.Seat{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtReach{_, late, off_line}) == Steps.Go{Steps.Seat{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtReach{True{}, late, _}) == Steps.Go{Steps.Seat{}, Steps.Same{}} : Steps.Verdict}
  Laws.reach_advances(late)

def Laws.raw_reach_never_goes_on_off_line(fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks, e):
  raw_reach_off(Bool.and(Bool.and(U32.is_lt(fore_a, 400), Bool.and(U32.is_lt(side_a, 200), U32.is_lt(yaw_a, 500))), Bool.and(U32.is_lt(fore_b, 400), Bool.and(U32.is_lt(side_b, 200), U32.is_lt(yaw_b, 500)))), U32.is_ge(ticks, 701), Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)), e)

def Laws.raw_reach_goes_on_only_within_limits(fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks, e):
  raw_reach_on(Bool.and(Bool.and(U32.is_lt(fore_a, 400), Bool.and(U32.is_lt(side_a, 200), U32.is_lt(yaw_a, 500))), Bool.and(U32.is_lt(fore_b, 400), Bool.and(U32.is_lt(side_b, 200), U32.is_lt(yaw_b, 500)))), U32.is_ge(ticks, 701), Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)), e)

def Laws.raw_reach_advances(fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks, e1, e2):
  raw_reach_go(Bool.and(Bool.and(U32.is_lt(fore_a, 400), Bool.and(U32.is_lt(side_a, 200), U32.is_lt(yaw_a, 500))), Bool.and(U32.is_lt(fore_b, 400), Bool.and(U32.is_lt(side_b, 200), U32.is_lt(yaw_b, 500)))), U32.is_ge(ticks, 701), Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)), e1, e2)

# ---- the other steps

def raw_approach_on(lined_up: Bool, late: Bool, e: {True{} == Steps.goes_to(Steps.decide(Steps.AtApproach{lined_up, late}), Steps.Prepare{}) : Bool}) -> {True{} == lined_up : Bool}:
  match lined_up late:
    case False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_approach_go(lined_up: Bool, late: Bool, e: {True{} == lined_up : Bool}) -> {Steps.decide(Steps.AtApproach{lined_up, late}) == Steps.Go{Steps.Prepare{}, Steps.Same{}} : Steps.Verdict}:
  %e : {Steps.decide(Steps.AtApproach{_, late}) == Steps.Go{Steps.Prepare{}, Steps.Same{}} : Steps.Verdict}
  Laws.approach_advances(late)

def raw_approach_abort_is_late(lined_up: Bool, late: Bool, e: {True{} == Steps.calls_off(Steps.decide(Steps.AtApproach{lined_up, late})) : Bool}) -> {True{} == late : Bool}:
  match lined_up late:
    case False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{}:
      {==}
    case True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{}:
      {==}

def Laws.raw_approach_goes_on_only_lined_up(fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks, e):
  raw_approach_on(Bool.and(Bool.and(U32.is_lt(fore_a, 1200), Bool.and(U32.is_lt(side_a, 800), U32.is_lt(yaw_a, 1200))), Bool.and(U32.is_lt(fore_b, 1200), Bool.and(U32.is_lt(side_b, 800), U32.is_lt(yaw_b, 1200)))), U32.is_ge(ticks, 2250), e)

def Laws.raw_approach_advances(fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks, e):
  raw_approach_go(Bool.and(Bool.and(U32.is_lt(fore_a, 1200), Bool.and(U32.is_lt(side_a, 800), U32.is_lt(yaw_a, 1200))), Bool.and(U32.is_lt(fore_b, 1200), Bool.and(U32.is_lt(side_b, 800), U32.is_lt(yaw_b, 1200)))), U32.is_ge(ticks, 2250), e)

def Laws.raw_approach_gives_up_only_late(fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks, e):
  raw_approach_abort_is_late(Bool.and(Bool.and(U32.is_lt(fore_a, 1200), Bool.and(U32.is_lt(side_a, 800), U32.is_lt(yaw_a, 1200))), Bool.and(U32.is_lt(fore_b, 1200), Bool.and(U32.is_lt(side_b, 800), U32.is_lt(yaw_b, 1200)))), U32.is_ge(ticks, 2250), e)

def raw_ready_on(turned: Bool, hands_low: Bool, late: Bool, e: {True{} == Steps.goes_to(Steps.decide(Steps.AtReady{turned, hands_low, late}), Steps.Reach{}) : Bool}) -> {True{} == Bool.and(turned, Bool.or(hands_low, late)) : Bool}:
  match turned hands_low late:
    case False{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} True{}:
      {==}
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      {==}

def raw_ready_go(turned: Bool, hands_low: Bool, late: Bool, e1: {True{} == turned : Bool}, e2: {True{} == hands_low : Bool}) -> {Steps.decide(Steps.AtReady{turned, hands_low, late}) == Steps.Go{Steps.Reach{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtReady{_, hands_low, late}) == Steps.Go{Steps.Reach{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtReady{True{}, _, late}) == Steps.Go{Steps.Reach{}, Steps.Same{}} : Steps.Verdict}
  Laws.ready_advances(late)

def Laws.raw_ready_goes_on_only_within_limits(hands, ticks, e):
  raw_ready_on(U32.is_ge(ticks, 70), U32.is_lt(hands, 200), U32.is_ge(ticks, 200), e)

def Laws.raw_ready_advances(hands, ticks, e1, e2):
  raw_ready_go(U32.is_ge(ticks, 70), U32.is_lt(hands, 200), U32.is_ge(ticks, 200), e1, e2)

def raw_grip_wait(closed: Bool, e: {False{} == closed : Bool}) -> {Steps.decide(Steps.AtGrip{closed}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}:
  %e : {Steps.decide(Steps.AtGrip{_}) == Steps.Go{Steps.Grip{}, Steps.Same{}} : Steps.Verdict}
  Laws.grip_waits_for_the_hands_to_close()

def raw_grip_go(closed: Bool, e: {True{} == closed : Bool}) -> {Steps.decide(Steps.AtGrip{closed}) == Steps.Go{Steps.Lift{}, Steps.Engage{}} : Steps.Verdict}:
  %e : {Steps.decide(Steps.AtGrip{_}) == Steps.Go{Steps.Lift{}, Steps.Engage{}} : Steps.Verdict}
  Laws.grip_closes_on_the_bar()

def Laws.raw_grip_waits_for_the_hands_to_close(ticks, e):
  raw_grip_wait(U32.is_ge(ticks, 35), e)

def Laws.raw_grip_closes_on_the_bar(ticks, e):
  raw_grip_go(U32.is_ge(ticks, 35), e)

def raw_carry_on(at_rack: Bool, late: Bool, e: {True{} == Steps.goes_to(Steps.decide(Steps.AtCarry{at_rack, late}), Steps.Lower{}) : Bool}) -> {True{} == at_rack : Bool}:
  match at_rack late:
    case False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_carry_go(at_rack: Bool, late: Bool, e: {True{} == at_rack : Bool}) -> {Steps.decide(Steps.AtCarry{at_rack, late}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}:
  %e : {Steps.decide(Steps.AtCarry{_, late}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}
  Laws.carry_advances(late)

def raw_carry_abort_is_late(at_rack: Bool, late: Bool, e: {True{} == Steps.calls_off(Steps.decide(Steps.AtCarry{at_rack, late})) : Bool}) -> {True{} == late : Bool}:
  match at_rack late:
    case False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{}:
      {==}
    case True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{}:
      {==}

def Laws.raw_carry_goes_on_only_at_the_rack(left, bar, ticks, e):
  raw_carry_on(Bool.and(U32.is_le(left, 1), Bool.and(U32.is_lt(bar, 300), U32.is_ge(ticks, 100))), U32.is_ge(ticks, 3000), e)

def Laws.raw_carry_advances(left, bar, ticks, e):
  raw_carry_go(Bool.and(U32.is_le(left, 1), Bool.and(U32.is_lt(bar, 300), U32.is_ge(ticks, 100))), U32.is_ge(ticks, 3000), e)

def Laws.raw_carry_gives_up_only_late(left, bar, ticks, e):
  raw_carry_abort_is_late(Bool.and(U32.is_le(left, 1), Bool.and(U32.is_lt(bar, 300), U32.is_ge(ticks, 100))), U32.is_ge(ticks, 3000), e)

def raw_let_go_hold(opened: Bool, away: Bool, e1: {False{} == opened : Bool}, e2: {False{} == away : Bool}) -> {Steps.decide(Steps.AtLetGo{opened, away}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtLetGo{_, away}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtLetGo{False{}, _}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
  Laws.let_go_holds_until_the_hands_open()

def raw_let_go_open(opened: Bool, away: Bool, e1: {True{} == opened : Bool}, e2: {False{} == away : Bool}) -> {Steps.decide(Steps.AtLetGo{opened, away}) == Steps.Go{Steps.LetGo{}, Steps.Release{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtLetGo{_, away}) == Steps.Go{Steps.LetGo{}, Steps.Release{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtLetGo{True{}, _}) == Steps.Go{Steps.LetGo{}, Steps.Release{}} : Steps.Verdict}
  Laws.let_go_opens_the_hands()

def raw_let_go_back(opened: Bool, away: Bool, e: {True{} == away : Bool}) -> {Steps.decide(Steps.AtLetGo{opened, away}) == Steps.Go{Steps.Retreat{}, Steps.Release{}} : Steps.Verdict}:
  %e : {Steps.decide(Steps.AtLetGo{opened, _}) == Steps.Go{Steps.Retreat{}, Steps.Release{}} : Steps.Verdict}
  Laws.let_go_advances(opened)

def Laws.raw_let_go_holds_until_the_hands_open(ticks, e1, e2):
  raw_let_go_hold(U32.is_ge(ticks, 23), U32.is_ge(ticks, 75), e1, e2)

def Laws.raw_let_go_opens_the_hands(ticks, e1, e2):
  raw_let_go_open(U32.is_ge(ticks, 23), U32.is_ge(ticks, 75), e1, e2)

def Laws.raw_let_go_steps_back(ticks, e):
  raw_let_go_back(U32.is_ge(ticks, 23), U32.is_ge(ticks, 75), e)

def raw_retreat_on(back: Bool, late: Bool, on_rack: Bool, e: {True{} == Steps.finishes(Steps.decide(Steps.AtRetreat{back, late, on_rack})) : Bool}) -> {True{} == Bool.and(Bool.or(back, late), on_rack) : Bool}:
  match back late on_rack:
    case False{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} False{} True{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{} True{}:
      {==}
    case True{} False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} False{} True{}:
      {==}
    case True{} True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{} True{}:
      {==}

def raw_retreat_go(back: Bool, late: Bool, on_rack: Bool, e1: {True{} == back : Bool}, e2: {True{} == on_rack : Bool}) -> {Steps.decide(Steps.AtRetreat{back, late, on_rack}) == Steps.Finish{} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtRetreat{_, late, on_rack}) == Steps.Finish{} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtRetreat{True{}, late, _}) == Steps.Finish{} : Steps.Verdict}
  Laws.retreat_finishes(late)

def Laws.raw_retreat_finishes_only_on_the_rack(ahead_a, ahead_b, over, bar, ticks, e):
  raw_retreat_on(Bool.and(Bool.and(U32.is_lt(ahead_a, 800), U32.is_lt(ahead_b, 800)), U32.is_ge(ticks, 115)), U32.is_ge(ticks, 351), Bool.and(U32.is_gt(over, 0), U32.is_lt(bar, 900)), e)

def Laws.raw_retreat_finishes(ahead_a, ahead_b, over, bar, ticks, e1, e2):
  raw_retreat_go(Bool.and(Bool.and(U32.is_lt(ahead_a, 800), U32.is_lt(ahead_b, 800)), U32.is_ge(ticks, 115)), U32.is_ge(ticks, 351), Bool.and(U32.is_gt(over, 0), U32.is_lt(bar, 900)), e1, e2)

# ---- the raw layer adds no decision of its own

def Laws.raw_decides_on_the_facts(r):
  {==}

def Laws.raw_reading_keeps_its_step(r):
  match r:
    case Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}:
      {==}
    case Steps.InReady{hands, ticks}:
      {==}
    case Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}:
      {==}
    case Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}:
      {==}
    case Steps.InGrip{ticks}:
      {==}
    case Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}:
      {==}
    case Steps.InCarry{left, bar, ticks}:
      {==}
    case Steps.InLower{up, load, bar, roll, rest, ticks}:
      {==}
    case Steps.InLetGo{ticks}:
      {==}
    case Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}:
      {==}

def Laws.raw_steps_go_forward_one_at_a_time(r):
  match r:
    case Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}))
    case Steps.InReady{hands, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InReady{hands, ticks}))
    case Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}))
    case Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}))
    case Steps.InGrip{ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InGrip{ticks}))
    case Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}))
    case Steps.InCarry{left, bar, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InCarry{left, bar, ticks}))
    case Steps.InLower{up, load, bar, roll, rest, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InLower{up, load, bar, roll, rest, ticks}))
    case Steps.InLetGo{ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InLetGo{ticks}))
    case Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}:
      Laws.steps_go_forward_one_at_a_time(Steps.facts_of(Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}))

def Laws.raw_only_the_grip_step_engages(r, e):
  match r:
    case Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}), e)
    case Steps.InReady{hands, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InReady{hands, ticks}), e)
    case Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}), e)
    case Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}), e)
    case Steps.InGrip{ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InGrip{ticks}), e)
    case Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), e)
    case Steps.InCarry{left, bar, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InCarry{left, bar, ticks}), e)
    case Steps.InLower{up, load, bar, roll, rest, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InLower{up, load, bar, roll, rest, ticks}), e)
    case Steps.InLetGo{ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InLetGo{ticks}), e)
    case Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}:
      Laws.only_the_grip_step_engages(Steps.facts_of(Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}), e)

def Laws.raw_planned_release_only_in_let_go(r, e):
  match r:
    case Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InApproach{fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks}), e)
    case Steps.InReady{hands, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InReady{hands, ticks}), e)
    case Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InReach{fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks}), e)
    case Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InSeat{hands, far, side_a, yaw_a, side_b, yaw_b, ticks}), e)
    case Steps.InGrip{ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InGrip{ticks}), e)
    case Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InLift{clear, tilt, roll, share_a, share_b, hold, ticks}), e)
    case Steps.InCarry{left, bar, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InCarry{left, bar, ticks}), e)
    case Steps.InLower{up, load, bar, roll, rest, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InLower{up, load, bar, roll, rest, ticks}), e)
    case Steps.InLetGo{ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InLetGo{ticks}), e)
    case Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}:
      Laws.planned_release_only_in_let_go(Steps.facts_of(Steps.InRetreat{ahead_a, ahead_b, over, bar, ticks}), e)

# ---- the monitor. f, h, t: fallen, held, tipping. m: the step has an envelope. l, hd, tl,
# rt, sl, rl: lean, hand, tilt, pitch rate, slip, roll outside its limit.

def mon_trip_lean0(f: Bool, t: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool) -> {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, True{}, hd, tl, rt, sl, rl)) : Bool}:
  match f t:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def mon_trip_lean(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {True{} == m : Bool}, eh: {True{} == h : Bool}, e: {True{} == l : Bool}) -> {True{} == Steps.ends(Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl)) : Bool}:
  %em : {True{} == Steps.ends(Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl)) : Bool}
  %eh : {True{} == Steps.ends(Steps.guard_now(f, _, t, True{}, l, hd, tl, rt, sl, rl)) : Bool}
  %e : {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, _, hd, tl, rt, sl, rl)) : Bool}
  mon_trip_lean0(f, t, hd, tl, rt, sl, rl)

def mon_trip_hand0(f: Bool, t: Bool, l: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool) -> {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, True{}, tl, rt, sl, rl)) : Bool}:
  match f t l:
    case True{} False{} _:
      {==}
    case True{} True{} _:
      {==}
    case False{} True{} _:
      {==}
    case False{} False{} True{}:
      {==}
    case False{} False{} False{}:
      {==}

def mon_trip_hand(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {True{} == m : Bool}, eh: {True{} == h : Bool}, e: {True{} == hd : Bool}) -> {True{} == Steps.ends(Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl)) : Bool}:
  %em : {True{} == Steps.ends(Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl)) : Bool}
  %eh : {True{} == Steps.ends(Steps.guard_now(f, _, t, True{}, l, hd, tl, rt, sl, rl)) : Bool}
  %e : {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, _, tl, rt, sl, rl)) : Bool}
  mon_trip_hand0(f, t, l, tl, rt, sl, rl)

def mon_trip_tilt0(f: Bool, t: Bool, l: Bool, hd: Bool, rt: Bool, sl: Bool, rl: Bool) -> {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, True{}, rt, sl, rl)) : Bool}:
  match f t l hd:
    case True{} False{} _ _:
      {==}
    case True{} True{} _ _:
      {==}
    case False{} True{} _ _:
      {==}
    case False{} False{} True{} _:
      {==}
    case False{} False{} False{} True{}:
      {==}
    case False{} False{} False{} False{}:
      {==}

def mon_trip_tilt(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {True{} == m : Bool}, eh: {True{} == h : Bool}, e: {True{} == tl : Bool}) -> {True{} == Steps.ends(Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl)) : Bool}:
  %em : {True{} == Steps.ends(Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl)) : Bool}
  %eh : {True{} == Steps.ends(Steps.guard_now(f, _, t, True{}, l, hd, tl, rt, sl, rl)) : Bool}
  %e : {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, _, rt, sl, rl)) : Bool}
  mon_trip_tilt0(f, t, l, hd, rt, sl, rl)

def mon_trip_rate0(f: Bool, t: Bool, l: Bool, hd: Bool, tl: Bool, sl: Bool, rl: Bool) -> {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, tl, True{}, sl, rl)) : Bool}:
  match f t l hd tl:
    case True{} False{} _ _ _:
      {==}
    case True{} True{} _ _ _:
      {==}
    case False{} True{} _ _ _:
      {==}
    case False{} False{} True{} _ _:
      {==}
    case False{} False{} False{} True{} _:
      {==}
    case False{} False{} False{} False{} True{}:
      {==}
    case False{} False{} False{} False{} False{}:
      {==}

def mon_trip_rate(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {True{} == m : Bool}, eh: {True{} == h : Bool}, e: {True{} == rt : Bool}) -> {True{} == Steps.ends(Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl)) : Bool}:
  %em : {True{} == Steps.ends(Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl)) : Bool}
  %eh : {True{} == Steps.ends(Steps.guard_now(f, _, t, True{}, l, hd, tl, rt, sl, rl)) : Bool}
  %e : {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, tl, _, sl, rl)) : Bool}
  mon_trip_rate0(f, t, l, hd, tl, sl, rl)

def mon_trip_slip0(f: Bool, t: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, rl: Bool) -> {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, tl, rt, True{}, rl)) : Bool}:
  match f t l hd tl rt:
    case True{} False{} _ _ _ _:
      {==}
    case True{} True{} _ _ _ _:
      {==}
    case False{} True{} _ _ _ _:
      {==}
    case False{} False{} True{} _ _ _:
      {==}
    case False{} False{} False{} True{} _ _:
      {==}
    case False{} False{} False{} False{} True{} _:
      {==}
    case False{} False{} False{} False{} False{} True{}:
      {==}
    case False{} False{} False{} False{} False{} False{}:
      {==}

def mon_trip_slip(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {True{} == m : Bool}, eh: {True{} == h : Bool}, e: {True{} == sl : Bool}) -> {True{} == Steps.ends(Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl)) : Bool}:
  %em : {True{} == Steps.ends(Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl)) : Bool}
  %eh : {True{} == Steps.ends(Steps.guard_now(f, _, t, True{}, l, hd, tl, rt, sl, rl)) : Bool}
  %e : {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, tl, rt, _, rl)) : Bool}
  mon_trip_slip0(f, t, l, hd, tl, rt, rl)

def mon_trip_roll0(f: Bool, t: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool) -> {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, tl, rt, sl, True{})) : Bool}:
  match f t l hd tl rt sl:
    case True{} False{} _ _ _ _ _:
      {==}
    case True{} True{} _ _ _ _ _:
      {==}
    case False{} True{} _ _ _ _ _:
      {==}
    case False{} False{} True{} _ _ _ _:
      {==}
    case False{} False{} False{} True{} _ _ _:
      {==}
    case False{} False{} False{} False{} True{} _ _:
      {==}
    case False{} False{} False{} False{} False{} True{} _:
      {==}
    case False{} False{} False{} False{} False{} False{} True{}:
      {==}
    case False{} False{} False{} False{} False{} False{} False{}:
      {==}

def mon_trip_roll(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {True{} == m : Bool}, eh: {True{} == h : Bool}, e: {True{} == rl : Bool}) -> {True{} == Steps.ends(Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl)) : Bool}:
  %em : {True{} == Steps.ends(Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl)) : Bool}
  %eh : {True{} == Steps.ends(Steps.guard_now(f, _, t, True{}, l, hd, tl, rt, sl, rl)) : Bool}
  %e : {True{} == Steps.ends(Steps.guard_now(f, True{}, t, True{}, l, hd, tl, rt, sl, _)) : Bool}
  mon_trip_roll0(f, t, l, hd, tl, rt, sl)

def mon_name_lean(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {False{} == t : Bool}, em: {True{} == m : Bool}, e: {True{} == l : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}
  %em : {Steps.guard_now(False{}, True{}, False{}, _, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}
  %e : {Steps.guard_now(False{}, True{}, False{}, True{}, _, hd, tl, rt, sl, rl) == Steps.Outside{Steps.LeanOut{}} : Steps.Guard}
  {==}

def mon_name_hand(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {False{} == t : Bool}, em: {True{} == m : Bool}, e1: {False{} == l : Bool}, e: {True{} == hd : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}
  %em : {Steps.guard_now(False{}, True{}, False{}, _, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}
  %e1 : {Steps.guard_now(False{}, True{}, False{}, True{}, _, hd, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}
  %e : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, _, tl, rt, sl, rl) == Steps.Outside{Steps.HandOut{}} : Steps.Guard}
  {==}

def mon_name_tilt(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {False{} == t : Bool}, em: {True{} == m : Bool}, e1: {False{} == l : Bool}, e2: {False{} == hd : Bool}, e: {True{} == tl : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  %em : {Steps.guard_now(False{}, True{}, False{}, _, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  %e1 : {Steps.guard_now(False{}, True{}, False{}, True{}, _, hd, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  %e2 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, _, tl, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  %e : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, _, rt, sl, rl) == Steps.Outside{Steps.TiltOut{}} : Steps.Guard}
  {==}

def mon_name_rate(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {False{} == t : Bool}, em: {True{} == m : Bool}, e1: {False{} == l : Bool}, e2: {False{} == hd : Bool}, e3: {False{} == tl : Bool}, e: {True{} == rt : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %em : {Steps.guard_now(False{}, True{}, False{}, _, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %e1 : {Steps.guard_now(False{}, True{}, False{}, True{}, _, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %e2 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, _, tl, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %e3 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, _, rt, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  %e : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, False{}, _, sl, rl) == Steps.Outside{Steps.RateOut{}} : Steps.Guard}
  {==}

def mon_name_slip(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {False{} == t : Bool}, em: {True{} == m : Bool}, e1: {False{} == l : Bool}, e2: {False{} == hd : Bool}, e3: {False{} == tl : Bool}, e4: {False{} == rt : Bool}, e: {True{} == sl : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %em : {Steps.guard_now(False{}, True{}, False{}, _, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %e1 : {Steps.guard_now(False{}, True{}, False{}, True{}, _, hd, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %e2 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, _, tl, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %e3 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, _, rt, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %e4 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, False{}, _, sl, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  %e : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, False{}, False{}, _, rl) == Steps.Outside{Steps.SlipOut{}} : Steps.Guard}
  {==}

def mon_name_roll(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {False{} == t : Bool}, em: {True{} == m : Bool}, e1: {False{} == l : Bool}, e2: {False{} == hd : Bool}, e3: {False{} == tl : Bool}, e4: {False{} == rt : Bool}, e5: {False{} == sl : Bool}, e: {True{} == rl : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %em : {Steps.guard_now(False{}, True{}, False{}, _, l, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %e1 : {Steps.guard_now(False{}, True{}, False{}, True{}, _, hd, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %e2 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, _, tl, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %e3 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, _, rt, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %e4 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, False{}, _, sl, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %e5 : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, False{}, False{}, _, rl) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  %e : {Steps.guard_now(False{}, True{}, False{}, True{}, False{}, False{}, False{}, False{}, False{}, _) == Steps.Outside{Steps.RollOut{}} : Steps.Guard}
  {==}

def mon_in0(h: Bool, m: Bool) -> {Steps.guard_now(False{}, h, False{}, m, False{}, False{}, False{}, False{}, False{}, False{}) == Steps.Proceed{} : Steps.Guard}:
  match h m:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def mon_in(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, et: {False{} == t : Bool}, e1: {False{} == l : Bool}, e2: {False{} == hd : Bool}, e3: {False{} == tl : Bool}, e4: {False{} == rt : Bool}, e5: {False{} == sl : Bool}, e6: {False{} == rl : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %et : {Steps.guard_now(False{}, h, _, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %e1 : {Steps.guard_now(False{}, h, False{}, m, _, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %e2 : {Steps.guard_now(False{}, h, False{}, m, False{}, _, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %e3 : {Steps.guard_now(False{}, h, False{}, m, False{}, False{}, _, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %e4 : {Steps.guard_now(False{}, h, False{}, m, False{}, False{}, False{}, _, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %e5 : {Steps.guard_now(False{}, h, False{}, m, False{}, False{}, False{}, False{}, _, rl) == Steps.Proceed{} : Steps.Guard}
  %e6 : {Steps.guard_now(False{}, h, False{}, m, False{}, False{}, False{}, False{}, False{}, _) == Steps.Proceed{} : Steps.Guard}
  mon_in0(h, m)

def mon_quiet0(t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool) -> {Steps.guard_now(False{}, False{}, t, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}:
  match t m:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def mon_quiet(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {False{} == h : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Proceed{} : Steps.Guard}
  mon_quiet0(t, m, l, hd, tl, rt, sl, rl)

def mon_off0(f: Bool, h: Bool, t: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool) -> {Steps.guard_now(f, h, t, False{}, l, hd, tl, rt, sl, rl) == Steps.of_watch(Steps.watch(f, h, t)) : Steps.Guard}:
  match f h t:
    case False{} False{} False{}:
      {==}
    case False{} False{} True{}:
      {==}
    case False{} True{} False{}:
      {==}
    case False{} True{} True{}:
      {==}
    case True{} False{} False{}:
      {==}
    case True{} False{} True{}:
      {==}
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      {==}

def mon_off(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, em: {False{} == m : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.of_watch(Steps.watch(f, h, t)) : Steps.Guard}:
  %em : {Steps.guard_now(f, h, t, _, l, hd, tl, rt, sl, rl) == Steps.of_watch(Steps.watch(f, h, t)) : Steps.Guard}
  mon_off0(f, h, t, l, hd, tl, rt, sl, rl)

def mon_fell0(h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool) -> {Steps.guard_now(True{}, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Fell{}} : Steps.Guard}:
  match h t:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def mon_fell(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, e: {True{} == f : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Fell{}} : Steps.Guard}:
  %e : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Fell{}} : Steps.Guard}
  mon_fell0(h, t, m, l, hd, tl, rt, sl, rl)

def mon_tip(f: Bool, h: Bool, t: Bool, m: Bool, l: Bool, hd: Bool, tl: Bool, rt: Bool, sl: Bool, rl: Bool, ef: {False{} == f : Bool}, eh: {True{} == h : Bool}, et: {True{} == t : Bool}) -> {Steps.guard_now(f, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Tipped{}} : Steps.Guard}:
  %ef : {Steps.guard_now(_, h, t, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Tipped{}} : Steps.Guard}
  %eh : {Steps.guard_now(False{}, _, t, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Tipped{}} : Steps.Guard}
  %et : {Steps.guard_now(False{}, True{}, _, m, l, hd, tl, rt, sl, rl) == Steps.Alarm{Steps.Tipped{}} : Steps.Guard}
  {==}

def Laws.mon_envelope_of_the_lift():
  {==}

def Laws.mon_envelope_of_the_carry():
  {==}

def Laws.mon_envelope_of_the_set_down():
  {==}

def Laws.mon_envelope_is_watched_in_lift_carry_and_lower(s):
  match s:
    case Steps.Approach{}:
      {==}
    case Steps.Prepare{}:
      {==}
    case Steps.Reach{}:
      {==}
    case Steps.Seat{}:
      {==}
    case Steps.Grip{}:
      {==}
    case Steps.Lift{}:
      {==}
    case Steps.Carry{}:
      {==}
    case Steps.Lower{}:
      {==}
    case Steps.LetGo{}:
      {==}
    case Steps.Retreat{}:
      {==}

def Laws.mon_roll_is_watched_in_the_carry_only(s):
  match s:
    case Steps.Approach{}:
      {==}
    case Steps.Prepare{}:
      {==}
    case Steps.Reach{}:
      {==}
    case Steps.Seat{}:
      {==}
    case Steps.Grip{}:
      {==}
    case Steps.Lift{}:
      {==}
    case Steps.Carry{}:
      {==}
    case Steps.Lower{}:
      {==}
    case Steps.LetGo{}:
      {==}
    case Steps.Retreat{}:
      {==}

def Laws.mon_lean_outside_calls_off(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, em, eh, e):
  mon_trip_lean(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), em, eh, e)

def Laws.mon_hand_outside_calls_off(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, em, eh, e):
  mon_trip_hand(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), em, eh, e)

def Laws.mon_tilt_outside_calls_off(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, em, eh, e):
  mon_trip_tilt(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), em, eh, e)

def Laws.mon_pitch_rate_outside_calls_off(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, em, eh, e):
  mon_trip_rate(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), em, eh, e)

def Laws.mon_slip_outside_calls_off(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, em, eh, e):
  mon_trip_slip(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), em, eh, e)

def Laws.mon_roll_outside_calls_off(down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, eh, e):
  mon_trip_roll(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(Steps.Carry{}), Bool.or(U32.is_gt(lean_a, 15000), U32.is_gt(lean_b, 15000)), U32.is_gt(hand, 860), U32.is_gt(tilt, 3300), U32.is_gt(rate, 41000), U32.is_gt(slip, 1100), U32.is_gt(roll, 3200), truth(), eh, e)

def Laws.mon_names_the_lean(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et, em, e):
  mon_name_lean(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh, et, em, e)

def Laws.mon_names_the_hand(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et, em, e1, e):
  mon_name_hand(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh, et, em, e1, e)

def Laws.mon_names_the_tilt(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et, em, e1, e2, e):
  mon_name_tilt(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh, et, em, e1, e2, e)

def Laws.mon_names_the_pitch_rate(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et, em, e1, e2, e3, e):
  mon_name_rate(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh, et, em, e1, e2, e3, e)

def Laws.mon_names_the_slip(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et, em, e1, e2, e3, e4, e):
  mon_name_slip(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh, et, em, e1, e2, e3, e4, e)

def Laws.mon_names_the_roll(down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et, e1, e2, e3, e4, e5, e):
  mon_name_roll(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(Steps.Carry{}), Bool.or(U32.is_gt(lean_a, 15000), U32.is_gt(lean_b, 15000)), U32.is_gt(hand, 860), U32.is_gt(tilt, 3300), U32.is_gt(rate, 41000), U32.is_gt(slip, 1100), U32.is_gt(roll, 3200), ef, eh, et, truth(), e1, e2, e3, e4, e5, e)

def Laws.mon_inside_the_envelope_goes_on(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, et, e1, e2, e3, e4, e5, e6):
  mon_in(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, et, e1, e2, e3, e4, e5, e6)

def Laws.mon_is_silent_without_the_grips(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh):
  mon_quiet(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh)

def Laws.mon_watches_only_lift_carry_and_lower(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, em):
  mon_off(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), em)

def Laws.mon_fallen_robot_comes_first(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, e):
  mon_fell(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), e)

def Laws.mon_tipping_comes_before_the_envelope(s, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll, ef, eh, et):
  mon_tip(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, 22000), U32.is_gt(lean_b, 22000)), Steps.monitored(s), Bool.or(U32.is_gt(lean_a, Steps.lean_max(s)), U32.is_gt(lean_b, Steps.lean_max(s))), U32.is_gt(hand, Steps.hand_max(s)), U32.is_gt(tilt, Steps.tilt_max(s)), U32.is_gt(rate, Steps.rate_max(s)), U32.is_gt(slip, Steps.slip_max(s)), Bool.and(Steps.watches_roll(s), U32.is_gt(roll, 3200)), ef, eh, et)

# ---- the release guard: the bar is let go as delivered only when it is on the far rack

def raw_lower_far0(a: Bool, c: Bool, unloaded: Bool, settled: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(False{}, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  match a late:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_lower_far(a: Bool, b: Bool, c: Bool, unloaded: Bool, settled: Bool, late: Bool, e: {False{} == b : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(b, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(_, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}
  raw_lower_far0(a, c, unloaded, settled, late)

def raw_lower_rolled0(a: Bool, b: Bool, unloaded: Bool, settled: Bool, late: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(b, False{})), unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  match a b late:
    case False{} False{} False{}:
      {==}
    case False{} False{} True{}:
      {==}
    case False{} True{} False{}:
      {==}
    case False{} True{} True{}:
      {==}
    case True{} False{} False{}:
      {==}
    case True{} False{} True{}:
      {==}
    case True{} True{} False{}:
      {==}
    case True{} True{} True{}:
      {==}

def raw_lower_rolled(a: Bool, b: Bool, c: Bool, unloaded: Bool, settled: Bool, late: Bool, e: {False{} == c : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(b, c)), unloaded, settled, late}), Steps.LetGo{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLower{Bool.and(a, Bool.and(b, _)), unloaded, settled, late}), Steps.LetGo{}) : Bool}
  raw_lower_rolled0(a, b, unloaded, settled, late)

# From "down on the rack, unloaded and settled" to "on the rack": bc is the pair (near the
# rack's line, not rolled) as one fact.
def raw_lower_on_rack_of(a: Bool, bc: Bool, x: Bool, e: {True{} == Bool.and(Bool.and(a, bc), x) : Bool}) -> {True{} == bc : Bool}:
  match a bc:
    case False{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case False{} True{}:
      {==}
    case True{} False{}:
      Empty.absurd({True{} == False{} : Bool}, true_is_not_false(e))
    case True{} True{}:
      {==}

def raw_lower_waits0(a: Bool, unloaded: Bool, settled: Bool) -> {Steps.decide(Steps.AtLower{Bool.and(a, False{}), unloaded, settled, False{}}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}:
  match a:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_lower_waits(a: Bool, bc: Bool, unloaded: Bool, settled: Bool, late: Bool, e1: {False{} == bc : Bool}, e2: {False{} == late : Bool}) -> {Steps.decide(Steps.AtLower{Bool.and(a, bc), unloaded, settled, late}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtLower{Bool.and(a, _), unloaded, settled, late}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtLower{Bool.and(a, False{}), unloaded, settled, _}) == Steps.Go{Steps.Lower{}, Steps.Same{}} : Steps.Verdict}
  raw_lower_waits0(a, unloaded, settled)

def raw_lower_gives_up0(a: Bool, unloaded: Bool, settled: Bool) -> {Steps.decide(Steps.AtLower{Bool.and(a, False{}), unloaded, settled, True{}}) == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}:
  match a:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_lower_gives_up(a: Bool, bc: Bool, unloaded: Bool, settled: Bool, late: Bool, e1: {False{} == bc : Bool}, e2: {True{} == late : Bool}) -> {Steps.decide(Steps.AtLower{Bool.and(a, bc), unloaded, settled, late}) == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}:
  %e1 : {Steps.decide(Steps.AtLower{Bool.and(a, _), unloaded, settled, late}) == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}
  %e2 : {Steps.decide(Steps.AtLower{Bool.and(a, False{}), unloaded, settled, _}) == Steps.Abort{Steps.NoSetDown{}} : Steps.Verdict}
  raw_lower_gives_up0(a, unloaded, settled)

# The check said yes (down on the rack and unloaded) and the count is full.
def raw_lower_resting(d: Bool, unloaded: Bool, settled: Bool, late: Bool, e1: {True{} == Bool.and(d, unloaded) : Bool}, e2: {True{} == settled : Bool}) -> {Steps.decide(Steps.AtLower{d, unloaded, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}:
  match d unloaded:
    case False{} False{}:
      Empty.absurd({Steps.decide(Steps.AtLower{False{}, False{}, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}, true_is_not_false(e1))
    case False{} True{}:
      Empty.absurd({Steps.decide(Steps.AtLower{False{}, True{}, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}, true_is_not_false(e1))
    case True{} False{}:
      Empty.absurd({Steps.decide(Steps.AtLower{True{}, False{}, settled, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}, true_is_not_false(e1))
    case True{} True{}:
      %e2 : {Steps.decide(Steps.AtLower{True{}, True{}, _, late}) == Steps.Go{Steps.LetGo{}, Steps.Same{}} : Steps.Verdict}
      Laws.lower_advances(late)

def Laws.raw_lower_holds_a_bar_off_the_rack(up, load, bar, roll, rest, ticks, e):
  raw_lower_far(U32.is_lt(up, 120), U32.is_lt(bar, 300), U32.is_lt(roll, 2000), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

def Laws.raw_lower_holds_a_rolled_bar(up, load, bar, roll, rest, ticks, e):
  raw_lower_rolled(U32.is_lt(up, 120), U32.is_lt(bar, 300), U32.is_lt(roll, 2000), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e)

def Laws.raw_lower_lets_go_only_on_the_rack(up, load, bar, roll, rest, ticks, e):
  raw_lower_on_rack_of(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(load, 8000), U32.is_ge(rest, 16)), Laws.set_down_goes_on_only_when_resting(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e))

def Laws.raw_lower_keeps_hold_of_a_bar_off_the_rack(up, load, bar, roll, rest, ticks, e1, e2):
  raw_lower_waits(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000)), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e1, e2)

def Laws.raw_lower_off_the_rack_ends_as_not_set_down(up, load, bar, roll, rest, ticks, e1, e2):
  raw_lower_gives_up(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000)), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e1, e2)

def Laws.raw_lower_lets_go_of_a_bar_resting_on_the_rack(up, load, bar, roll, rest, ticks, e1, e2):
  raw_lower_resting(Bool.and(U32.is_lt(up, 120), Bool.and(U32.is_lt(bar, 300), U32.is_lt(roll, 2000))), U32.is_lt(load, 8000), U32.is_ge(rest, 16), U32.is_ge(ticks, 601), e1, e2)

# ---- every time limit binds: the facts first, then the comparisons

def raw_approach_ends0(lined_up: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtApproach{lined_up, True{}}), Steps.Approach{}) : Bool}:
  match lined_up:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_approach_ends(lined_up: Bool, late: Bool, e: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtApproach{lined_up, late}), Steps.Approach{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtApproach{lined_up, _}), Steps.Approach{}) : Bool}
  raw_approach_ends0(lined_up)

def Laws.raw_approach_ends_at_its_limit(fore_a, side_a, yaw_a, fore_b, side_b, yaw_b, ticks, e):
  raw_approach_ends(Bool.and(Bool.and(U32.is_lt(fore_a, 1200), Bool.and(U32.is_lt(side_a, 800), U32.is_lt(yaw_a, 1200))), Bool.and(U32.is_lt(fore_b, 1200), Bool.and(U32.is_lt(side_b, 800), U32.is_lt(yaw_b, 1200)))), U32.is_ge(ticks, 2250), e)

def raw_ready_ends0(hands_low: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtReady{True{}, hands_low, True{}}), Steps.Prepare{}) : Bool}:
  match hands_low:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_ready_ends(turned: Bool, hands_low: Bool, late: Bool, e1: {True{} == turned : Bool}, e2: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtReady{turned, hands_low, late}), Steps.Prepare{}) : Bool}:
  %e1 : {False{} == Steps.goes_to(Steps.decide(Steps.AtReady{_, hands_low, late}), Steps.Prepare{}) : Bool}
  %e2 : {False{} == Steps.goes_to(Steps.decide(Steps.AtReady{True{}, hands_low, _}), Steps.Prepare{}) : Bool}
  raw_ready_ends0(hands_low)

def Laws.raw_ready_ends_at_its_limit(hands, ticks, e1, e2):
  raw_ready_ends(U32.is_ge(ticks, 70), U32.is_lt(hands, 200), U32.is_ge(ticks, 200), e1, e2)

def raw_reach_ends0(in_place: Bool, off_line: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, True{}, off_line}), Steps.Reach{}) : Bool}:
  match in_place off_line:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_reach_ends(in_place: Bool, late: Bool, off_line: Bool, e: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, late, off_line}), Steps.Reach{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtReach{in_place, _, off_line}), Steps.Reach{}) : Bool}
  raw_reach_ends0(in_place, off_line)

def Laws.raw_reach_ends_at_its_limit(fore_a, side_a, yaw_a, off_a, fore_b, side_b, yaw_b, off_b, ticks, e):
  raw_reach_ends(Bool.and(Bool.and(U32.is_lt(fore_a, 400), Bool.and(U32.is_lt(side_a, 200), U32.is_lt(yaw_a, 500))), Bool.and(U32.is_lt(fore_b, 400), Bool.and(U32.is_lt(side_b, 200), U32.is_lt(yaw_b, 500)))), U32.is_ge(ticks, 701), Bool.or(U32.is_gt(off_a, 500), U32.is_gt(off_b, 500)), e)

def raw_seat_ends0(seated: Bool, hands_off: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, True{}, hands_off}), Steps.Seat{}) : Bool}:
  match seated hands_off:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_seat_ends(seated: Bool, late: Bool, hands_off: Bool, e: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, late, hands_off}), Steps.Seat{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtSeat{seated, _, hands_off}), Steps.Seat{}) : Bool}
  raw_seat_ends0(seated, hands_off)

def Laws.raw_seat_ends_at_its_limit(hands, far, side_a, yaw_a, side_b, yaw_b, ticks, e):
  raw_seat_ends(Bool.and(U32.is_lt(hands, 120), Bool.and(Bool.and(U32.is_lt(side_a, 120), U32.is_lt(yaw_a, 2500)), Bool.and(Bool.and(U32.is_lt(side_b, 120), U32.is_lt(yaw_b, 2500)), U32.is_ge(ticks, 25)))), U32.is_ge(ticks, 351), U32.is_gt(far, 350), e)

def raw_lift_ends0(clear: Bool, level: Bool, even: Bool, steady: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, True{}}), Steps.Lift{}) : Bool}:
  match clear level even steady:
    case False{} _ _ _:
      {==}
    case True{} False{} _ _:
      {==}
    case True{} True{} False{} _:
      {==}
    case True{} True{} True{} False{}:
      {==}
    case True{} True{} True{} True{}:
      {==}

def raw_lift_ends(clear: Bool, level: Bool, even: Bool, steady: Bool, late: Bool, e: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, late}), Steps.Lift{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtLift{clear, level, even, steady, _}), Steps.Lift{}) : Bool}
  raw_lift_ends0(clear, level, even, steady)

def Laws.raw_lift_ends_at_its_limit(clear, tilt, roll, share_a, share_b, hold, ticks, e):
  raw_lift_ends(U32.is_gt(clear, 380), Bool.and(U32.is_lt(tilt, 1500), U32.is_lt(roll, 2000)), Bool.and(U32.is_lt(share_a, 800), U32.is_lt(share_b, 800)), U32.is_ge(hold, 30), U32.is_ge(ticks, 501), e)

def raw_carry_ends0(at_rack: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtCarry{at_rack, True{}}), Steps.Carry{}) : Bool}:
  match at_rack:
    case False{}:
      {==}
    case True{}:
      {==}

def raw_carry_ends(at_rack: Bool, late: Bool, e: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtCarry{at_rack, late}), Steps.Carry{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtCarry{at_rack, _}), Steps.Carry{}) : Bool}
  raw_carry_ends0(at_rack)

def Laws.raw_carry_ends_at_its_limit(left, bar, ticks, e):
  raw_carry_ends(Bool.and(U32.is_le(left, 1), Bool.and(U32.is_lt(bar, 300), U32.is_ge(ticks, 100))), U32.is_ge(ticks, 3000), e)

def raw_retreat_ends0(back: Bool, on_rack: Bool) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtRetreat{back, True{}, on_rack}), Steps.Retreat{}) : Bool}:
  match back on_rack:
    case False{} False{}:
      {==}
    case False{} True{}:
      {==}
    case True{} False{}:
      {==}
    case True{} True{}:
      {==}

def raw_retreat_ends(back: Bool, late: Bool, on_rack: Bool, e: {True{} == late : Bool}) -> {False{} == Steps.goes_to(Steps.decide(Steps.AtRetreat{back, late, on_rack}), Steps.Retreat{}) : Bool}:
  %e : {False{} == Steps.goes_to(Steps.decide(Steps.AtRetreat{back, _, on_rack}), Steps.Retreat{}) : Bool}
  raw_retreat_ends0(back, on_rack)

def Laws.raw_retreat_ends_at_its_limit(ahead_a, ahead_b, over, bar, ticks, e):
  raw_retreat_ends(Bool.and(Bool.and(U32.is_lt(ahead_a, 800), U32.is_lt(ahead_b, 800)), U32.is_ge(ticks, 115)), U32.is_ge(ticks, 351), Bool.and(U32.is_gt(over, 0), U32.is_lt(bar, 900)), e)

# ==== END raw proofs ====

# ==== BEGIN fleet proofs ====
# ==== the two robots' modes as one machine (gate/fleet.bend) ====================
#
# How these go. `Fleet.step` on a happening about robot r is `Fleet.said` or `Fleet.felt`
# on (me, other), put back in Alpha-Bravo order. So a law stated with `Fleet.pair(r, me,
# other)` splits r and is left with a claim about `said(me, other, ..)` or `felt(me,
# other, ..)`, the same claim for both robots; a lemma proves that. Where the gate's
# verdict is not known (it depends on a robot left as a variable) the lemma is proven for
# any verdict.
#
# Order: the laws about one happening first (rules 3 to 7 and walking together), then the
# two that every one of them feeds, rule 2 and rule 1. Bend reports the first proof that
# fails, so a wrong change to the machine is named by the most specific law it breaks.

def fleet_truth() -> {True{} == True{} : Bool}:
  {==}

# Is this robot carrying?
def fleet_c(d: Fleet.Doing) -> Bool:
  Fleet.is_carrying(Fleet.mode(d))

def fleet_same(a: Bool, b: Bool) -> Bool:
  match a b:
    case True{} True{}:
      True{}
    case True{} False{}:
      False{}
    case False{} True{}:
      False{}
    case False{} False{}:
      True{}

# Rule 1's invariant: both robots are carrying or neither is.
def fleet_joint(+s: Fleet.Both) -> Bool:
  fleet_same(fleet_c(Fleet.at(s, Fleet.Alpha{})), fleet_c(Fleet.at(s, Fleet.Bravo{})))

def fleet_same_sym(x: Bool, y: Bool, e: {True{} == fleet_same(x, y) : Bool}) -> {True{} == fleet_same(y, x) : Bool}:
  match x y:
    case True{} True{}:
      e
    case True{} False{}:
      e
    case False{} True{}:
      e
    case False{} False{}:
      e

def fleet_same_is_equal(x: Bool, y: Bool, e: {True{} == fleet_same(x, y) : Bool}) -> {x == y : Bool}:
  match x y:
    case True{} True{}:
      {==}
    case True{} False{}:
      e
    case False{} True{}:
      Equal.sym(Bool, True{}, False{}, e)
    case False{} False{}:
      {==}

def fleet_joint_is_equal(s: Fleet.Both, e: {True{} == fleet_joint(s) : Bool}) -> {Fleet.is_carrying(Fleet.mode_of(s, Fleet.Alpha{})) == Fleet.is_carrying(Fleet.mode_of(s, Fleet.Bravo{})) : Bool}:
  match s:
    case Fleet.Both{a, b}:
      fleet_same_is_equal(fleet_c(a), fleet_c(b), e)

# ---- leaving a formation changes the other robot's flag, never its mode

def fleet_unlink_if_mode(f: Bool, other: Fleet.Doing) -> {Fleet.mode(other) == Fleet.mode(Fleet.unlink_if(f, other)) : Gate.Mode}:
  match f:
    case True{}:
      match other:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case False{}:
      {==}

def fleet_unlink_mode(me: Fleet.Doing, other: Fleet.Doing) -> {Fleet.mode(other) == Fleet.mode(Fleet.unlink(me, other)) : Gate.Mode}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      fleet_unlink_if_mode(following, other)
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def fleet_unlink_if_c(f: Bool, other: Fleet.Doing) -> {fleet_c(other) == fleet_c(Fleet.unlink_if(f, other)) : Bool}:
  match f:
    case True{}:
      match other:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case False{}:
      {==}

# After the end of a carry, a robot is not carrying.
def fleet_set_down_c(x: Fleet.Doing) -> {False{} == fleet_c(Fleet.set_down(x)) : Bool}:
  match x:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

# ---- rule 3. A refused verdict leaves (me, other) as it was, whatever the rest is.

def fleet_moved_refused(v: Gate.Verdict, note: Bool, me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Gate.allowed(v) : Bool}) -> {Fleet.Two{me, other} == Fleet.moved(v, note, me, other) : Fleet.Two}:
  match v:
    case Gate.Allowed{n}:
      Empty.absurd({Fleet.Two{me, other} == Fleet.moved(Gate.Allowed{n}, note, me, other) : Fleet.Two}, false_is_not_true(e))
    case Gate.Refused{reason}:
      {==}

def fleet_called_refused(mine: Gate.Verdict, theirs: Gate.Verdict, together: Bool, me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Gate.allowed(mine) : Bool}) -> {Fleet.Two{me, other} == Fleet.called(mine, theirs, together, me, other) : Fleet.Two}:
  match mine:
    case Gate.Allowed{here}:
      Empty.absurd({Fleet.Two{me, other} == Fleet.called(Gate.Allowed{here}, theirs, together, me, other) : Fleet.Two}, false_is_not_true(e))
    case Gate.Refused{reason}:
      {==}

def fleet_said_refused(o: Fleet.Order, +me: Fleet.Doing, +other: Fleet.Doing, e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(me), Fleet.action(o))) : Bool}) -> {Fleet.Two{me, other} == Fleet.said(me, other, o) : Fleet.Two}:
  match o:
    case Fleet.SayWalk{}:
      fleet_moved_refused(Gate.decide(Fleet.mode(me), Gate.Walk{}), False{}, me, other, e)
    case Fleet.SayStop{}:
      fleet_moved_refused(Gate.decide(Fleet.mode(me), Gate.Stop{}), False{}, me, other, e)
    case Fleet.SayFall{}:
      fleet_moved_refused(Gate.decide(Fleet.mode(me), Gate.Fall{}), False{}, me, other, e)
    case Fleet.SayGetUp{then_walk}:
      fleet_moved_refused(Gate.decide(Fleet.mode(me), Gate.GetUp{}), then_walk, me, other, e)
    case Fleet.SayCall{together}:
      fleet_called_refused(Gate.decide(Fleet.mode(me), Gate.Call{}), Gate.decide(Fleet.mode(other), Gate.Come{}), together, me, other, e)

def Laws.fleet_refused_order_changes_nothing(r, me, other, o, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_said_refused(o, me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_said_refused(o, me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_called_unanswered(mine: Gate.Verdict, theirs: Gate.Verdict, together: Bool, me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Gate.allowed(theirs) : Bool}) -> {Fleet.Two{me, other} == Fleet.called(mine, theirs, together, me, other) : Fleet.Two}:
  match mine:
    case Gate.Allowed{here}:
      match theirs:
        case Gate.Allowed{n}:
          Empty.absurd({Fleet.Two{me, other} == Fleet.called(Gate.Allowed{here}, Gate.Allowed{n}, together, me, other) : Fleet.Two}, false_is_not_true(e))
        case Gate.Refused{reason}:
          {==}
    case Gate.Refused{reason}:
      {==}

def fleet_call_unanswered(+me: Fleet.Doing, +other: Fleet.Doing, together: Bool, e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(other), Gate.Come{})) : Bool}) -> {Fleet.Two{me, other} == Fleet.said(me, other, Fleet.SayCall{together}) : Fleet.Two}:
  fleet_called_unanswered(Gate.decide(Fleet.mode(me), Gate.Call{}), Gate.decide(Fleet.mode(other), Gate.Come{}), together, me, other, e)

def Laws.fleet_unanswered_call_changes_nothing(r, me, other, together, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_call_unanswered(me, other, together, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_call_unanswered(me, other, together, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_join_refused_a(va: Gate.Verdict, vb: Gate.Verdict, a: Fleet.Doing, b: Fleet.Doing, e: {False{} == Gate.allowed(va) : Bool}) -> {Fleet.join(va, vb, a, b) == Fleet.Both{a, b} : Fleet.Both}:
  match va:
    case Gate.Allowed{na}:
      Empty.absurd({Fleet.join(Gate.Allowed{na}, vb, a, b) == Fleet.Both{a, b} : Fleet.Both}, false_is_not_true(e))
    case Gate.Refused{reason}:
      {==}

def fleet_join_refused_b(va: Gate.Verdict, vb: Gate.Verdict, a: Fleet.Doing, b: Fleet.Doing, e: {False{} == Gate.allowed(vb) : Bool}) -> {Fleet.join(va, vb, a, b) == Fleet.Both{a, b} : Fleet.Both}:
  match va:
    case Gate.Allowed{na}:
      match vb:
        case Gate.Allowed{nb}:
          Empty.absurd({Fleet.join(Gate.Allowed{na}, Gate.Allowed{nb}, a, b) == Fleet.Both{a, b} : Fleet.Both}, false_is_not_true(e))
        case Gate.Refused{reason}:
          {==}
    case Gate.Refused{reason}:
      {==}

def fleet_carry_refused_a(+a: Fleet.Doing, +b: Fleet.Doing, e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(a), Gate.Carry{})) : Bool}) -> {Fleet.carry_asked(a, b) == Fleet.Both{a, b} : Fleet.Both}:
  fleet_join_refused_a(Gate.decide(Fleet.mode(a), Gate.Carry{}), Gate.decide(Fleet.mode(b), Gate.Carry{}), a, b, e)

def fleet_carry_refused_b(+a: Fleet.Doing, +b: Fleet.Doing, e: {False{} == Gate.allowed(Gate.decide(Fleet.mode(b), Gate.Carry{})) : Bool}) -> {Fleet.carry_asked(a, b) == Fleet.Both{a, b} : Fleet.Both}:
  fleet_join_refused_b(Gate.decide(Fleet.mode(a), Gate.Carry{}), Gate.decide(Fleet.mode(b), Gate.Carry{}), a, b, e)

def Laws.fleet_refused_carry_changes_nothing(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      fleet_carry_refused_a(me, other, e)
    case Fleet.Bravo{}:
      fleet_carry_refused_b(other, me, e)

# ---- rule 4

# What a spoken command does to the other robot's mode, for any verdict: nothing.
def fleet_moved_other(v: Gate.Verdict, note: Bool, me: Fleet.Doing, other: Fleet.Doing) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.moved(v, note, me, other))) : Gate.Mode}:
  match v:
    case Gate.Allowed{n}:
      fleet_unlink_mode(me, other)
    case Gate.Refused{reason}:
      {==}

def fleet_said_other(o: Fleet.Order, +me: Fleet.Doing, +other: Fleet.Doing, e: {False{} == Fleet.is_call(o) : Bool}) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.said(me, other, o))) : Gate.Mode}:
  match o:
    case Fleet.SayWalk{}:
      fleet_moved_other(Gate.decide(Fleet.mode(me), Gate.Walk{}), False{}, me, other)
    case Fleet.SayStop{}:
      fleet_moved_other(Gate.decide(Fleet.mode(me), Gate.Stop{}), False{}, me, other)
    case Fleet.SayFall{}:
      fleet_moved_other(Gate.decide(Fleet.mode(me), Gate.Fall{}), False{}, me, other)
    case Fleet.SayGetUp{then_walk}:
      fleet_moved_other(Gate.decide(Fleet.mode(me), Gate.GetUp{}), then_walk, me, other)
    case Fleet.SayCall{together}:
      Empty.absurd({Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.said(me, other, Fleet.SayCall{together}))) : Gate.Mode}, false_is_not_true(e))

def Laws.fleet_orders_leave_the_other_alone(r, me, other, o, e):
  match r:
    case Fleet.Alpha{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.said(me, other, o))), fleet_said_other(o, me, other, e))
    case Fleet.Bravo{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.said(me, other, o))), fleet_said_other(o, me, other, e))

# The caller may always use the radio (the gate's call_always_works), so a call comes
# down to the verdict on the other robot.
def fleet_call_reaches(me: Fleet.Doing, theirs: Gate.Verdict, together: Bool, other: Fleet.Doing) -> {Fleet.answered(theirs, together, me, other) == Fleet.called(Gate.decide(Fleet.mode(me), Gate.Call{}), theirs, together, me, other) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{with_them}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def fleet_answered_other(other: Fleet.Doing, together: Bool, me: Fleet.Doing) -> {Fleet.mode(Fleet.other_of(Fleet.answered(Gate.decide(Fleet.mode(other), Gate.Come{}), together, me, other))) == Gate.next(Fleet.mode(other), Gate.Come{}) : Gate.Mode}:
  match other:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{with_them}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def fleet_call_other(+me: Fleet.Doing, +other: Fleet.Doing, +together: Bool) -> {Fleet.mode(Fleet.other_of(Fleet.said(me, other, Fleet.SayCall{together}))) == Gate.next(Fleet.mode(other), Gate.Come{}) : Gate.Mode}:
  %fleet_call_reaches(me, Gate.decide(Fleet.mode(other), Gate.Come{}), together, other) : {Fleet.mode(Fleet.other_of(_)) == Gate.next(Fleet.mode(other), Gate.Come{}) : Gate.Mode}
  fleet_answered_other(other, together, me)

def Laws.fleet_call_brings_the_other(r, me, other, together):
  match r:
    case Fleet.Alpha{}:
      fleet_call_other(me, other, together)
    case Fleet.Bravo{}:
      fleet_call_other(me, other, together)

def fleet_walk_ended_other(me: Fleet.Doing, other: Fleet.Doing) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.walk_ended(me, other))) : Gate.Mode}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      fleet_unlink_if_mode(following, other)
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def fleet_felt_other(p: Fleet.Physics, me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.reaches_other(p) : Bool}) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.felt(me, other, p))) : Gate.Mode}:
  match p:
    case Fleet.Landed{}:
      {==}
    case Fleet.Steadied{}:
      {==}
    case Fleet.Stood{}:
      {==}
    case Fleet.WalkEnded{}:
      fleet_walk_ended_other(me, other)
    case Fleet.Arrived{}:
      Empty.absurd({Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.felt(me, other, Fleet.Arrived{}))) : Gate.Mode}, false_is_not_true(e))
    case Fleet.GaveUp{}:
      {==}
    case Fleet.Toppled{}:
      Empty.absurd({Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.felt(me, other, Fleet.Toppled{}))) : Gate.Mode}, false_is_not_true(e))
    case Fleet.FollowCheck{}:
      {==}

def Laws.fleet_physics_leaves_the_other_alone(r, me, other, p, e):
  match r:
    case Fleet.Alpha{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.felt(me, other, p))), fleet_felt_other(p, me, other, e))
    case Fleet.Bravo{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.felt(me, other, p))), fleet_felt_other(p, me, other, e))

def fleet_toppled_other(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_carrying(Fleet.mode(me)) : Bool}) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.toppled(me, other))) : Gate.Mode}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      fleet_unlink_if_mode(following, other)
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.toppled(Fleet.Hauling{}, other))) : Gate.Mode}, false_is_not_true(e))

def Laws.fleet_topple_off_the_carry_leaves_the_other_alone(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.toppled(me, other))), fleet_toppled_other(me, other, e))
    case Fleet.Bravo{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.toppled(me, other))), fleet_toppled_other(me, other, e))

def fleet_joined_other(together: Bool, other: Fleet.Doing, e: {False{} == Fleet.is_idle(Fleet.mode(other)) : Bool}) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.joined(together, other))) : Gate.Mode}:
  match together:
    case True{}:
      match other:
        case Fleet.Still{}:
          Empty.absurd({Fleet.mode(Fleet.Still{}) == Fleet.mode(Fleet.other_of(Fleet.joined(True{}, Fleet.Still{}))) : Gate.Mode}, false_is_not_true(e))
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{with_them}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case False{}:
      {==}

def fleet_arrived_other(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_idle(Fleet.mode(other)) : Bool}) -> {Fleet.mode(other) == Fleet.mode(Fleet.other_of(Fleet.arrived(me, other))) : Gate.Mode}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      fleet_joined_other(together, other, e)
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_arrival_moves_the_other_only_from_idle(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.arrived(me, other))), fleet_arrived_other(me, other, e))
    case Fleet.Bravo{}:
      Equal.sym(Gate.Mode, Fleet.mode(other), Fleet.mode(Fleet.other_of(Fleet.arrived(me, other))), fleet_arrived_other(me, other, e))

# ---- rule 5. Each lemma: away from its own mode, the event leaves (me, other) as it was.
# The one case where the hypothesis is false (the robot IS in that mode) is closed by it.

def fleet_landed_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_falling(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.Landed{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.Two{Fleet.Tumbling{}, other} == Fleet.felt(Fleet.Tumbling{}, other, Fleet.Landed{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_landing_only_from_falling(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_landed_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_landed_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_steadied_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_falling(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.Steadied{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.Two{Fleet.Tumbling{}, other} == Fleet.felt(Fleet.Tumbling{}, other, Fleet.Steadied{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_steadying_only_from_falling(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_steadied_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_steadied_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_stood_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_getting_up(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.Stood{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      Empty.absurd({Fleet.Two{Fleet.Rising{then_walk}, other} == Fleet.felt(Fleet.Rising{then_walk}, other, Fleet.Stood{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_standing_up_only_from_getting_up(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_stood_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_stood_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_walk_ended_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_walking(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.WalkEnded{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      Empty.absurd({Fleet.Two{Fleet.Afoot{following}, other} == Fleet.felt(Fleet.Afoot{following}, other, Fleet.WalkEnded{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_walk_ends_only_from_walking(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_walk_ended_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_walk_ended_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_arrived_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_coming(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.Arrived{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      Empty.absurd({Fleet.Two{Fleet.Called{together}, other} == Fleet.felt(Fleet.Called{together}, other, Fleet.Arrived{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_arrival_only_from_coming(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_arrived_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_arrived_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_gave_up_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_coming(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.GaveUp{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      Empty.absurd({Fleet.Two{Fleet.Called{together}, other} == Fleet.felt(Fleet.Called{together}, other, Fleet.GaveUp{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_giving_up_only_from_coming(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_gave_up_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_gave_up_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_toppled_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Bool.or(Gate.on_its_feet(Fleet.mode(me)), Fleet.is_carrying(Fleet.mode(me))) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.Toppled{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      Empty.absurd({Fleet.Two{Fleet.Still{}, other} == Fleet.felt(Fleet.Still{}, other, Fleet.Toppled{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Afoot{following}:
      Empty.absurd({Fleet.Two{Fleet.Afoot{following}, other} == Fleet.felt(Fleet.Afoot{following}, other, Fleet.Toppled{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Called{together}:
      Empty.absurd({Fleet.Two{Fleet.Called{together}, other} == Fleet.felt(Fleet.Called{together}, other, Fleet.Toppled{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.Two{Fleet.Hauling{}, other} == Fleet.felt(Fleet.Hauling{}, other, Fleet.Toppled{}) : Fleet.Two}, false_is_not_true(e))

def Laws.fleet_toppling_only_from_feet_or_carry(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_toppled_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_toppled_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def fleet_follow_check_home(me: Fleet.Doing, other: Fleet.Doing, e: {False{} == Fleet.is_walking(Fleet.mode(me)) : Bool}) -> {Fleet.Two{me, other} == Fleet.felt(me, other, Fleet.FollowCheck{}) : Fleet.Two}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      Empty.absurd({Fleet.Two{Fleet.Afoot{following}, other} == Fleet.felt(Fleet.Afoot{following}, other, Fleet.FollowCheck{}) : Fleet.Two}, false_is_not_true(e))
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_follow_check_only_from_walking(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      %fleet_follow_check_home(me, other, e) : {Fleet.as_alpha(_) == Fleet.Both{me, other} : Fleet.Both}
      {==}
    case Fleet.Bravo{}:
      %fleet_follow_check_home(me, other, e) : {Fleet.as_bravo(_) == Fleet.Both{other, me} : Fleet.Both}
      {==}

def Laws.fleet_follow_check_leaves_a_lone_walker(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_carry_ends_for_a_carrier(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def fleet_set_down_home(d: Fleet.Doing, e: {False{} == Fleet.is_carrying(Fleet.mode(d)) : Bool}) -> {Fleet.set_down(d) == d : Fleet.Doing}:
  match d:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.set_down(Fleet.Hauling{}) == Fleet.Hauling{} : Fleet.Doing}, false_is_not_true(e))

def Laws.fleet_carry_ends_only_for_carriers(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      fleet_set_down_home(me, e)
    case Fleet.Bravo{}:
      fleet_set_down_home(me, e)

# ---- rule 6

def fleet_toppled_me(me: Fleet.Doing, other: Fleet.Doing, e: {True{} == Gate.on_its_feet(Fleet.mode(me)) : Bool}) -> {Fleet.me_of(Fleet.toppled(me, other)) == Fleet.Floored{} : Fleet.Doing}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.me_of(Fleet.toppled(Fleet.Tumbling{}, other)) == Fleet.Floored{} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Floored{}:
      Empty.absurd({Fleet.me_of(Fleet.toppled(Fleet.Floored{}, other)) == Fleet.Floored{} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Rising{then_walk}:
      Empty.absurd({Fleet.me_of(Fleet.toppled(Fleet.Rising{then_walk}, other)) == Fleet.Floored{} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.me_of(Fleet.toppled(Fleet.Hauling{}, other)) == Fleet.Floored{} : Fleet.Doing}, true_is_not_false(e))

def Laws.fleet_topple_on_its_feet_goes_down(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      fleet_toppled_me(me, other, e)
    case Fleet.Bravo{}:
      fleet_toppled_me(me, other, e)

def Laws.fleet_topple_in_a_carry_ends_it_for_both(r):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

# ---- rule 7

# First, because the others here lean on it: a robot told to walk follows nobody.
def fleet_walk_me(me: Fleet.Doing, other: Fleet.Doing, e: {True{} == Gate.on_its_feet(Fleet.mode(me)) : Bool}) -> {Fleet.me_of(Fleet.said(me, other, Fleet.SayWalk{})) == Fleet.Afoot{False{}} : Fleet.Doing}:
  match me:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.me_of(Fleet.said(Fleet.Tumbling{}, other, Fleet.SayWalk{})) == Fleet.Afoot{False{}} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Floored{}:
      Empty.absurd({Fleet.me_of(Fleet.said(Fleet.Floored{}, other, Fleet.SayWalk{})) == Fleet.Afoot{False{}} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Rising{then_walk}:
      Empty.absurd({Fleet.me_of(Fleet.said(Fleet.Rising{then_walk}, other, Fleet.SayWalk{})) == Fleet.Afoot{False{}} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.me_of(Fleet.said(Fleet.Hauling{}, other, Fleet.SayWalk{})) == Fleet.Afoot{False{}} : Fleet.Doing}, true_is_not_false(e))

def Laws.fleet_walk_follows_nobody(r, me, other, e):
  match r:
    case Fleet.Alpha{}:
      fleet_walk_me(me, other, e)
    case Fleet.Bravo{}:
      fleet_walk_me(me, other, e)

# The last four of the nine happenings bring Bravo back to idle once Alpha is idle and the
# carry has ended, whatever Bravo was doing...
def fleet_bravo_recovers(x: Fleet.Doing) -> {Fleet.run([Fleet.Felt{Fleet.Bravo{}, Fleet.Landed{}}, Fleet.Said{Fleet.Bravo{}, Fleet.SayGetUp{False{}}}, Fleet.Felt{Fleet.Bravo{}, Fleet.Stood{}}, Fleet.Said{Fleet.Bravo{}, Fleet.SayStop{}}], Fleet.Both{Fleet.Still{}, Fleet.set_down(x)}) == Fleet.start() : Fleet.Both}:
  match x:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      match following:
        case True{}:
          {==}
        case False{}:
          {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      match then_walk:
        case True{}:
          {==}
        case False{}:
          {==}
    case Fleet.Hauling{}:
      {==}

# ... and also when stopping Alpha has just ended Bravo's following of it.
def fleet_bravo_recovers_unlinked(x: Fleet.Doing) -> {Fleet.run([Fleet.Felt{Fleet.Bravo{}, Fleet.Landed{}}, Fleet.Said{Fleet.Bravo{}, Fleet.SayGetUp{False{}}}, Fleet.Felt{Fleet.Bravo{}, Fleet.Stood{}}, Fleet.Said{Fleet.Bravo{}, Fleet.SayStop{}}], Fleet.Both{Fleet.Still{}, Fleet.stop_following(Fleet.set_down(x))}) == Fleet.start() : Fleet.Both}:
  match x:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      match following:
        case True{}:
          {==}
        case False{}:
          {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      match then_walk:
        case True{}:
          {==}
        case False{}:
          {==}
    case Fleet.Hauling{}:
      {==}

# The first five happenings bring Alpha to idle by computation, for each thing Alpha may
# be doing; what is left is Bravo's four, from one of the two states above.
def Laws.fleet_both_can_always_return_to_idle(s):
  match s:
    case Fleet.Both{a, b}:
      match a:
        case Fleet.Still{}:
          fleet_bravo_recovers(b)
        case Fleet.Afoot{following}:
          match following:
            case True{}:
              fleet_bravo_recovers_unlinked(b)
            case False{}:
              fleet_bravo_recovers(b)
        case Fleet.Called{together}:
          fleet_bravo_recovers(b)
        case Fleet.Tumbling{}:
          fleet_bravo_recovers(b)
        case Fleet.Floored{}:
          fleet_bravo_recovers(b)
        case Fleet.Rising{then_walk}:
          match then_walk:
            case True{}:
              fleet_bravo_recovers(b)
            case False{}:
              fleet_bravo_recovers(b)
        case Fleet.Hauling{}:
          fleet_bravo_recovers(b)

# What a call does to the caller's mode, for any verdict on the other robot: nothing.
def fleet_answered_me(theirs: Gate.Verdict, together: Bool, me: Fleet.Doing, other: Fleet.Doing) -> {Fleet.mode(me) == Fleet.mode(Fleet.me_of(Fleet.answered(theirs, together, me, other))) : Gate.Mode}:
  match theirs:
    case Gate.Allowed{n}:
      fleet_unlink_mode(other, me)
    case Gate.Refused{reason}:
      {==}

def fleet_answered_me_after(theirs: Gate.Verdict, together: Bool, me: Fleet.Doing, other: Fleet.Doing) -> {Fleet.mode(Fleet.me_of(Fleet.answered(theirs, together, me, other))) == Fleet.mode(me) : Gate.Mode}:
  Equal.sym(Gate.Mode, Fleet.mode(me), Fleet.mode(Fleet.me_of(Fleet.answered(theirs, together, me, other))), fleet_answered_me(theirs, together, me, other))

# Each (command, mode) pair of the gate's table, computed; for a call, the caller keeps
# its mode whatever the other robot answers.
def fleet_said_me(o: Fleet.Order, me: Fleet.Doing, +other: Fleet.Doing) -> {Fleet.mode(Fleet.me_of(Fleet.said(me, other, o))) == Gate.next(Fleet.mode(me), Fleet.action(o)) : Gate.Mode}:
  match o:
    case Fleet.SayWalk{}:
      match me:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.SayStop{}:
      match me:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.SayFall{}:
      match me:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.SayGetUp{and_walk}:
      match me:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.SayCall{together}:
      match me:
        case Fleet.Still{}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Still{}, other)
        case Fleet.Afoot{following}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Afoot{following}, other)
        case Fleet.Called{with_them}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Called{with_them}, other)
        case Fleet.Tumbling{}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Tumbling{}, other)
        case Fleet.Floored{}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Floored{}, other)
        case Fleet.Rising{then_walk}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Rising{then_walk}, other)
        case Fleet.Hauling{}:
          fleet_answered_me_after(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Hauling{}, other)

def Laws.fleet_order_changes_the_mode_as_the_gate_says(r, me, other, o):
  match r:
    case Fleet.Alpha{}:
      fleet_said_me(o, me, other)
    case Fleet.Bravo{}:
      fleet_said_me(o, me, other)

def Laws.fleet_get_up_remembers_then_walk(r, other, then_walk):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

# A robot on its feet answers a call: it is coming, with what the caller said.
def fleet_answered_them(other: Fleet.Doing, together: Bool, me: Fleet.Doing, e: {True{} == Gate.on_its_feet(Fleet.mode(other)) : Bool}) -> {Fleet.other_of(Fleet.answered(Gate.decide(Fleet.mode(other), Gate.Come{}), together, me, other)) == Fleet.Called{together} : Fleet.Doing}:
  match other:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{with_them}:
      {==}
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.other_of(Fleet.answered(Gate.decide(Fleet.mode(Fleet.Tumbling{}), Gate.Come{}), together, me, Fleet.Tumbling{})) == Fleet.Called{together} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Floored{}:
      Empty.absurd({Fleet.other_of(Fleet.answered(Gate.decide(Fleet.mode(Fleet.Floored{}), Gate.Come{}), together, me, Fleet.Floored{})) == Fleet.Called{together} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Rising{then_walk}:
      Empty.absurd({Fleet.other_of(Fleet.answered(Gate.decide(Fleet.mode(Fleet.Rising{then_walk}), Gate.Come{}), together, me, Fleet.Rising{then_walk})) == Fleet.Called{together} : Fleet.Doing}, true_is_not_false(e))
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.other_of(Fleet.answered(Gate.decide(Fleet.mode(Fleet.Hauling{}), Gate.Come{}), together, me, Fleet.Hauling{})) == Fleet.Called{together} : Fleet.Doing}, true_is_not_false(e))

def fleet_call_them(+me: Fleet.Doing, +other: Fleet.Doing, +together: Bool, e: {True{} == Gate.on_its_feet(Fleet.mode(other)) : Bool}) -> {Fleet.other_of(Fleet.said(me, other, Fleet.SayCall{together})) == Fleet.Called{together} : Fleet.Doing}:
  %fleet_call_reaches(me, Gate.decide(Fleet.mode(other), Gate.Come{}), together, other) : {Fleet.other_of(_) == Fleet.Called{together} : Fleet.Doing}
  fleet_answered_them(other, together, me, e)

def Laws.fleet_call_remembers_together(r, me, other, together, e):
  match r:
    case Fleet.Alpha{}:
      fleet_call_them(me, other, together, e)
    case Fleet.Bravo{}:
      fleet_call_them(me, other, together, e)

def fleet_second_joins(b: Fleet.Doing, a: Fleet.Doing, e: {True{} == Gate.on_its_feet(Fleet.mode(b)) : Bool}) -> {Fleet.both_join(Gate.decide(Fleet.mode(b), Gate.Carry{}), Gate.Carrying{}, a, b) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}:
  match b:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.both_join(Gate.decide(Fleet.mode(Fleet.Tumbling{}), Gate.Carry{}), Gate.Carrying{}, a, Fleet.Tumbling{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))
    case Fleet.Floored{}:
      Empty.absurd({Fleet.both_join(Gate.decide(Fleet.mode(Fleet.Floored{}), Gate.Carry{}), Gate.Carrying{}, a, Fleet.Floored{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))
    case Fleet.Rising{then_walk}:
      Empty.absurd({Fleet.both_join(Gate.decide(Fleet.mode(Fleet.Rising{then_walk}), Gate.Carry{}), Gate.Carrying{}, a, Fleet.Rising{then_walk}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.both_join(Gate.decide(Fleet.mode(Fleet.Hauling{}), Gate.Carry{}), Gate.Carrying{}, a, Fleet.Hauling{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))

def Laws.fleet_carry_starts_for_both(a, b, e):
  match a:
    case Fleet.Still{}:
      fleet_second_joins(b, Fleet.Still{}, e)
    case Fleet.Afoot{following}:
      fleet_second_joins(b, Fleet.Afoot{following}, e)
    case Fleet.Called{together}:
      fleet_second_joins(b, Fleet.Called{together}, e)
    case Fleet.Tumbling{}:
      Empty.absurd({Fleet.step(Fleet.Both{Fleet.Tumbling{}, b}, Fleet.CarryAsked{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))
    case Fleet.Floored{}:
      Empty.absurd({Fleet.step(Fleet.Both{Fleet.Floored{}, b}, Fleet.CarryAsked{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))
    case Fleet.Rising{then_walk}:
      Empty.absurd({Fleet.step(Fleet.Both{Fleet.Rising{then_walk}, b}, Fleet.CarryAsked{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))
    case Fleet.Hauling{}:
      Empty.absurd({Fleet.step(Fleet.Both{Fleet.Hauling{}, b}, Fleet.CarryAsked{}) == Fleet.Both{Fleet.Hauling{}, Fleet.Hauling{}} : Fleet.Both}, true_is_not_false(e))

# Each physics event from its own mode, for either robot: one case of the machine each.
def Laws.fleet_fall_settles(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_fall_caught(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_get_up_finishes(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_get_up_then_walk_walks(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_walk_ends(r, following, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_lone_arrival_stands(r, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_coming_gives_up(r, together, other):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

# ---- walking together

def Laws.fleet_arrival_starts_the_walk_together(r):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def Laws.fleet_arrival_joins_a_walking_caller(r, following):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

def fleet_fall_in_me(other: Fleet.Doing, e: {False{} == Bool.or(Fleet.is_idle(Fleet.mode(other)), Fleet.is_walking(Fleet.mode(other))) : Bool}) -> {Fleet.me_of(Fleet.fall_in(other)) == Fleet.Still{} : Fleet.Doing}:
  match other:
    case Fleet.Still{}:
      Empty.absurd({Fleet.me_of(Fleet.fall_in(Fleet.Still{})) == Fleet.Still{} : Fleet.Doing}, false_is_not_true(e))
    case Fleet.Afoot{following}:
      Empty.absurd({Fleet.me_of(Fleet.fall_in(Fleet.Afoot{following})) == Fleet.Still{} : Fleet.Doing}, false_is_not_true(e))
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_arrival_waits_for_a_busy_caller(r, other, e):
  match r:
    case Fleet.Alpha{}:
      fleet_fall_in_me(other, e)
    case Fleet.Bravo{}:
      fleet_fall_in_me(other, e)

# The follower's check is stuck on whether the leader walks; the hypothesis says it.
def Laws.fleet_follower_stops_with_its_leader(r, other, e):
  match r:
    case Fleet.Alpha{}:
      %e : {Fleet.beside(_) == Fleet.Still{} : Fleet.Doing}
      {==}
    case Fleet.Bravo{}:
      %e : {Fleet.beside(_) == Fleet.Still{} : Fleet.Doing}
      {==}

def Laws.fleet_follower_keeps_up_with_its_leader(r, other, e):
  match r:
    case Fleet.Alpha{}:
      %e : {Fleet.beside(_) == Fleet.Afoot{True{}} : Fleet.Doing}
      {==}
    case Fleet.Bravo{}:
      %e : {Fleet.beside(_) == Fleet.Afoot{True{}} : Fleet.Doing}
      {==}

def Laws.fleet_leaving_ends_a_mutual_following(r):
  match r:
    case Fleet.Alpha{}:
      {==}
    case Fleet.Bravo{}:
      {==}

# ---- rule 2. The robot that is down is `me` in its own events and `other` in the other
# robot's; the two pair events are computed directly.

# A call to a robot that may not come leaves that robot as it was, for any verdict on the caller.
def fleet_called_deaf(mine: Gate.Verdict, reason: Gate.Reason, together: Bool, me: Fleet.Doing, other: Fleet.Doing) -> {other == Fleet.other_of(Fleet.called(mine, Gate.Refused{reason}, together, me, other)) : Fleet.Doing}:
  match mine:
    case Gate.Allowed{here}:
      {==}
    case Gate.Refused{why}:
      {==}

def fleet_down_told(o: Fleet.Order, +other: Fleet.Doing) -> {True{} == Fleet.down_or_getting_up(Fleet.mode(Fleet.me_of(Fleet.said(Fleet.Floored{}, other, o)))) : Bool}:
  match o:
    case Fleet.SayWalk{}:
      {==}
    case Fleet.SayStop{}:
      {==}
    case Fleet.SayFall{}:
      {==}
    case Fleet.SayGetUp{then_walk}:
      {==}
    case Fleet.SayCall{together}:
      %fleet_answered_me(Gate.decide(Fleet.mode(other), Gate.Come{}), together, Fleet.Floored{}, other) : {True{} == Fleet.down_or_getting_up(_) : Bool}
      {==}

def fleet_down_hears(o: Fleet.Order, +x: Fleet.Doing) -> {True{} == Fleet.down_or_getting_up(Fleet.mode(Fleet.other_of(Fleet.said(x, Fleet.Floored{}, o)))) : Bool}:
  match o:
    case Fleet.SayWalk{}:
      %fleet_moved_other(Gate.decide(Fleet.mode(x), Gate.Walk{}), False{}, x, Fleet.Floored{}) : {True{} == Fleet.down_or_getting_up(_) : Bool}
      {==}
    case Fleet.SayStop{}:
      %fleet_moved_other(Gate.decide(Fleet.mode(x), Gate.Stop{}), False{}, x, Fleet.Floored{}) : {True{} == Fleet.down_or_getting_up(_) : Bool}
      {==}
    case Fleet.SayFall{}:
      %fleet_moved_other(Gate.decide(Fleet.mode(x), Gate.Fall{}), False{}, x, Fleet.Floored{}) : {True{} == Fleet.down_or_getting_up(_) : Bool}
      {==}
    case Fleet.SayGetUp{then_walk}:
      %fleet_moved_other(Gate.decide(Fleet.mode(x), Gate.GetUp{}), then_walk, x, Fleet.Floored{}) : {True{} == Fleet.down_or_getting_up(_) : Bool}
      {==}
    case Fleet.SayCall{together}:
      %fleet_called_deaf(Gate.decide(Fleet.mode(x), Gate.Call{}), Gate.OnTheGround{}, together, x, Fleet.Floored{}) : {True{} == Fleet.down_or_getting_up(Fleet.mode(_)) : Bool}
      {==}

def fleet_down_feels(p: Fleet.Physics, other: Fleet.Doing) -> {True{} == Fleet.down_or_getting_up(Fleet.mode(Fleet.me_of(Fleet.felt(Fleet.Floored{}, other, p)))) : Bool}:
  match p:
    case Fleet.Landed{}:
      {==}
    case Fleet.Steadied{}:
      {==}
    case Fleet.Stood{}:
      {==}
    case Fleet.WalkEnded{}:
      {==}
    case Fleet.Arrived{}:
      {==}
    case Fleet.GaveUp{}:
      {==}
    case Fleet.Toppled{}:
      {==}
    case Fleet.FollowCheck{}:
      {==}

def fleet_down_beside(p: Fleet.Physics, x: Fleet.Doing) -> {True{} == Fleet.down_or_getting_up(Fleet.mode(Fleet.other_of(Fleet.felt(x, Fleet.Floored{}, p)))) : Bool}:
  match p:
    case Fleet.Landed{}:
      {==}
    case Fleet.Steadied{}:
      {==}
    case Fleet.Stood{}:
      {==}
    case Fleet.WalkEnded{}:
      match x:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          match following:
            case True{}:
              {==}
            case False{}:
              {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.Arrived{}:
      match x:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          {==}
        case Fleet.Called{together}:
          match together:
            case True{}:
              {==}
            case False{}:
              {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.GaveUp{}:
      {==}
    case Fleet.Toppled{}:
      match x:
        case Fleet.Still{}:
          {==}
        case Fleet.Afoot{following}:
          match following:
            case True{}:
              {==}
            case False{}:
              {==}
        case Fleet.Called{together}:
          {==}
        case Fleet.Tumbling{}:
          {==}
        case Fleet.Floored{}:
          {==}
        case Fleet.Rising{then_walk}:
          {==}
        case Fleet.Hauling{}:
          {==}
    case Fleet.FollowCheck{}:
      {==}

def fleet_down_not_asked(x: Fleet.Doing) -> {True{} == Fleet.down_or_getting_up(Fleet.mode_of(Fleet.carry_asked(x, Fleet.Floored{}), Fleet.Bravo{})) : Bool}:
  match x:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      {==}
    case Fleet.Floored{}:
      {==}
    case Fleet.Rising{then_walk}:
      {==}
    case Fleet.Hauling{}:
      {==}

def Laws.fleet_down_leaves_only_by_getting_up(r, other, h):
  match r:
    case Fleet.Alpha{}:
      match h:
        case Fleet.Said{who, order}:
          match who:
            case Fleet.Alpha{}:
              fleet_down_told(order, other)
            case Fleet.Bravo{}:
              fleet_down_hears(order, other)
        case Fleet.CarryAsked{}:
          {==}
        case Fleet.Felt{who, what}:
          match who:
            case Fleet.Alpha{}:
              fleet_down_feels(what, other)
            case Fleet.Bravo{}:
              fleet_down_beside(what, other)
        case Fleet.CarryOver{}:
          {==}
    case Fleet.Bravo{}:
      match h:
        case Fleet.Said{who, order}:
          match who:
            case Fleet.Alpha{}:
              fleet_down_hears(order, other)
            case Fleet.Bravo{}:
              fleet_down_told(order, other)
        case Fleet.CarryAsked{}:
          fleet_down_not_asked(other)
        case Fleet.Felt{who, what}:
          match who:
            case Fleet.Alpha{}:
              fleet_down_beside(what, other)
            case Fleet.Bravo{}:
              fleet_down_feels(what, other)
        case Fleet.CarryOver{}:
          {==}

# ---- rule 1, by induction over the happenings. The invariant is fleet_joint.
#
# In almost every case the robot the event is about is not carrying before or after, and
# the other robot is left as it was, so what was known before (e) is what is wanted after.
# Where the other robot's follower flag may have changed, one rewrite says its carrying
# has not.

# A call, for any verdict on the caller: the other robot comes or nothing changes.
def fleet_called_keeps(mine: Gate.Verdict, other: Fleet.Doing, together: Bool, me: Fleet.Doing, e: {True{} == fleet_same(fleet_c(me), fleet_c(other)) : Bool}) -> {True{} == fleet_same(fleet_c(Fleet.me_of(Fleet.called(mine, Gate.decide(Fleet.mode(other), Gate.Come{}), together, me, other))), fleet_c(Fleet.other_of(Fleet.called(mine, Gate.decide(Fleet.mode(other), Gate.Come{}), together, me, other)))) : Bool}:
  match mine:
    case Gate.Allowed{here}:
      match other:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          %fleet_unlink_if_c(following, me) : {True{} == fleet_same(_, False{}) : Bool}
          e
        case Fleet.Called{with_them}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Gate.Refused{reason}:
      e

def fleet_said_keeps(o: Fleet.Order, +me: Fleet.Doing, +other: Fleet.Doing, e: {True{} == fleet_same(fleet_c(me), fleet_c(other)) : Bool}) -> {True{} == fleet_same(fleet_c(Fleet.me_of(Fleet.said(me, other, o))), fleet_c(Fleet.other_of(Fleet.said(me, other, o)))) : Bool}:
  match o:
    case Fleet.SayWalk{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          %fleet_unlink_if_c(following, other) : {True{} == fleet_same(False{}, _) : Bool}
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.SayStop{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          %fleet_unlink_if_c(following, other) : {True{} == fleet_same(False{}, _) : Bool}
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.SayFall{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          %fleet_unlink_if_c(following, other) : {True{} == fleet_same(False{}, _) : Bool}
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.SayGetUp{and_walk}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.SayCall{together}:
      fleet_called_keeps(Gate.decide(Fleet.mode(me), Gate.Call{}), other, together, me, e)

# An arrival: the arrived robot is idle or walking, and the caller idle, walking or as it was.
def fleet_joined_keeps(together: Bool, other: Fleet.Doing, e: {True{} == fleet_same(False{}, fleet_c(other)) : Bool}) -> {True{} == fleet_same(fleet_c(Fleet.me_of(Fleet.joined(together, other))), fleet_c(Fleet.other_of(Fleet.joined(together, other)))) : Bool}:
  match together:
    case True{}:
      match other:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{with_them}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case False{}:
      e

# The follower's check: it goes on walking or stands idle.
def fleet_keep_up_keeps(following: Bool, other: Fleet.Doing, e: {True{} == fleet_same(False{}, fleet_c(other)) : Bool}) -> {True{} == fleet_same(fleet_c(Fleet.keep_up(following, Fleet.is_walking(Fleet.mode(other)))), fleet_c(other)) : Bool}:
  match following:
    case True{}:
      match other:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{leading}:
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case False{}:
      e

def fleet_felt_keeps(p: Fleet.Physics, me: Fleet.Doing, other: Fleet.Doing, e: {True{} == fleet_same(fleet_c(me), fleet_c(other)) : Bool}) -> {True{} == fleet_same(fleet_c(Fleet.me_of(Fleet.felt(me, other, p))), fleet_c(Fleet.other_of(Fleet.felt(me, other, p)))) : Bool}:
  match p:
    case Fleet.Landed{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.Steadied{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.Stood{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          match then_walk:
            case True{}:
              e
            case False{}:
              e
        case Fleet.Hauling{}:
          e
    case Fleet.WalkEnded{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          %fleet_unlink_if_c(following, other) : {True{} == fleet_same(False{}, _) : Bool}
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.Arrived{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{together}:
          fleet_joined_keeps(together, other, e)
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.GaveUp{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e
    case Fleet.Toppled{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          %fleet_unlink_if_c(following, other) : {True{} == fleet_same(False{}, _) : Bool}
          e
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          %fleet_set_down_c(other) : {True{} == fleet_same(False{}, _) : Bool}
          {==}
    case Fleet.FollowCheck{}:
      match me:
        case Fleet.Still{}:
          e
        case Fleet.Afoot{following}:
          fleet_keep_up_keeps(following, other, e)
        case Fleet.Called{together}:
          e
        case Fleet.Tumbling{}:
          e
        case Fleet.Floored{}:
          e
        case Fleet.Rising{then_walk}:
          e
        case Fleet.Hauling{}:
          e

# The carry request, once the first robot is allowed: both join or nothing changes.
def fleet_second_keeps(b: Fleet.Doing, a: Fleet.Doing, e: {True{} == fleet_same(fleet_c(a), fleet_c(b)) : Bool}) -> {True{} == fleet_joint(Fleet.both_join(Gate.decide(Fleet.mode(b), Gate.Carry{}), Gate.Carrying{}, a, b)) : Bool}:
  match b:
    case Fleet.Still{}:
      {==}
    case Fleet.Afoot{following}:
      {==}
    case Fleet.Called{together}:
      {==}
    case Fleet.Tumbling{}:
      e
    case Fleet.Floored{}:
      e
    case Fleet.Rising{then_walk}:
      e
    case Fleet.Hauling{}:
      e

def fleet_asked_keeps(a: Fleet.Doing, b: Fleet.Doing, e: {True{} == fleet_same(fleet_c(a), fleet_c(b)) : Bool}) -> {True{} == fleet_joint(Fleet.carry_asked(a, b)) : Bool}:
  match a:
    case Fleet.Still{}:
      fleet_second_keeps(b, Fleet.Still{}, e)
    case Fleet.Afoot{following}:
      fleet_second_keeps(b, Fleet.Afoot{following}, e)
    case Fleet.Called{together}:
      fleet_second_keeps(b, Fleet.Called{together}, e)
    case Fleet.Tumbling{}:
      e
    case Fleet.Floored{}:
      e
    case Fleet.Rising{then_walk}:
      e
    case Fleet.Hauling{}:
      e

def fleet_over_keeps(a: Fleet.Doing, b: Fleet.Doing) -> {True{} == fleet_joint(Fleet.step(Fleet.Both{a, b}, Fleet.CarryOver{})) : Bool}:
  %fleet_set_down_c(a) : {True{} == fleet_same(_, fleet_c(Fleet.set_down(b))) : Bool}
  %fleet_set_down_c(b) : {True{} == fleet_same(False{}, _) : Bool}
  {==}

# One step keeps the invariant. For Bravo's events the lemma is used with the robots
# swapped, and the invariant turned round before and after.
def fleet_step_keeps(s: Fleet.Both, h: Fleet.Happening, e: {True{} == fleet_joint(s) : Bool}) -> {True{} == fleet_joint(Fleet.step(s, h)) : Bool}:
  match s:
    case Fleet.Both{+a, +b}:
      match h:
        case Fleet.Said{who, +order}:
          match who:
            case Fleet.Alpha{}:
              fleet_said_keeps(order, a, b, e)
            case Fleet.Bravo{}:
              fleet_same_sym(fleet_c(Fleet.me_of(Fleet.said(b, a, order))), fleet_c(Fleet.other_of(Fleet.said(b, a, order))), fleet_said_keeps(order, b, a, fleet_same_sym(fleet_c(a), fleet_c(b), e)))
        case Fleet.CarryAsked{}:
          fleet_asked_keeps(a, b, e)
        case Fleet.Felt{who, +what}:
          match who:
            case Fleet.Alpha{}:
              fleet_felt_keeps(what, a, b, e)
            case Fleet.Bravo{}:
              fleet_same_sym(fleet_c(Fleet.me_of(Fleet.felt(b, a, what))), fleet_c(Fleet.other_of(Fleet.felt(b, a, what))), fleet_felt_keeps(what, b, a, fleet_same_sym(fleet_c(a), fleet_c(b), e)))
        case Fleet.CarryOver{}:
          fleet_over_keeps(a, b)

# The induction: from any state where the invariant holds, it holds after the whole run.
def fleet_run_joint(hs: List<&2, Fleet.Happening>, +s: Fleet.Both, e: {True{} == fleet_joint(s) : Bool}) -> {Fleet.is_carrying(Fleet.mode_of(Fleet.run(hs, s), Fleet.Alpha{})) == Fleet.is_carrying(Fleet.mode_of(Fleet.run(hs, s), Fleet.Bravo{})) : Bool}:
  match hs:
    case Nil{}:
      fleet_joint_is_equal(s, e)
    case Con{+h, rest}:
      fleet_run_joint(rest, Fleet.step(s, h), fleet_step_keeps(s, h, e))

def Laws.fleet_carrying_is_joint(hs):
  fleet_run_joint(hs, Fleet.start(), fleet_truth())
# ==== END fleet proofs ====
