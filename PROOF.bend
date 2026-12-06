# The proofs of LAWS.bend. An agent writes these, with the code.
import Base
import ./gate/gate.bend as Gate
import ./carry/steps.bend as Steps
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
