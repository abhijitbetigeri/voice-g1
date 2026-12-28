# The proofs of LAWS.bend. An agent writes these, with the code.
import Base
import ./gate/gate.bend as Gate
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
      Empty.absurd({Gate.decide(Gate.Falling{}, Gate.Walk{}) == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.decide(Gate.Down{}, Gate.Walk{}) == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.decide(Gate.GettingUp{}, Gate.Walk{}) == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.decide(Gate.Carrying{}, Gate.Walk{}) == Gate.Allowed{Gate.Walking{}} : Gate.Verdict}, true_is_not_false(e))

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
      Empty.absurd({Gate.decide(Gate.Falling{}, Gate.Fall{}) == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.decide(Gate.Down{}, Gate.Fall{}) == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.decide(Gate.GettingUp{}, Gate.Fall{}) == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.decide(Gate.Carrying{}, Gate.Fall{}) == Gate.Allowed{Gate.Falling{}} : Gate.Verdict}, true_is_not_false(e))

def Laws.on_feet_comes(m, e):
  match m:
    case Gate.Idle{}:
      {==}
    case Gate.Walking{}:
      {==}
    case Gate.Coming{}:
      {==}
    case Gate.Falling{}:
      Empty.absurd({Gate.decide(Gate.Falling{}, Gate.Come{}) == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.decide(Gate.Down{}, Gate.Come{}) == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.decide(Gate.GettingUp{}, Gate.Come{}) == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.decide(Gate.Carrying{}, Gate.Come{}) == Gate.Allowed{Gate.Coming{}} : Gate.Verdict}, true_is_not_false(e))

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
      Empty.absurd({Gate.decide(Gate.Falling{}, Gate.Carry{}) == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Down{}:
      Empty.absurd({Gate.decide(Gate.Down{}, Gate.Carry{}) == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.GettingUp{}:
      Empty.absurd({Gate.decide(Gate.GettingUp{}, Gate.Carry{}) == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))
    case Gate.Carrying{}:
      Empty.absurd({Gate.decide(Gate.Carrying{}, Gate.Carry{}) == Gate.Allowed{Gate.Carrying{}} : Gate.Verdict}, true_is_not_false(e))

# ==== the steps of the two-robot carry (carry/steps.bend) ======================
