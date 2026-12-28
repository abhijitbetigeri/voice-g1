/-! The command gate and its 15 laws in Lean 4 (no Mathlib): the same table and the same law names as gate/gate.bend. -/
set_option autoImplicit false

inductive Mode | idle | walking | coming | falling | down | getting_up | carrying deriving DecidableEq
inductive Action | walk | stop | fall | get_up | carry | call | come deriving DecidableEq
inductive Reason | on_the_ground | already_standing | busy deriving DecidableEq
inductive Verdict | allowed (next : Mode) | refused (reason : Reason) deriving DecidableEq

def on_feet (here : Mode) : Action → Verdict
  | .walk => .allowed .walking
  | .stop => .allowed .idle
  | .fall => .allowed .falling
  | .get_up => .refused .already_standing
  | .carry => .allowed .carrying
  | .call => .allowed here
  | .come => .allowed .coming

def on_ground : Action → Verdict
  | .walk => .refused .on_the_ground
  | .stop => .refused .on_the_ground
  | .fall => .refused .on_the_ground
  | .get_up => .allowed .getting_up
  | .carry => .refused .on_the_ground
  | .call => .allowed .down
  | .come => .refused .on_the_ground

def in_motion (here : Mode) : Action → Verdict
  | .call => .allowed here
  | _ => .refused .busy

def decision : Mode → Action → Verdict
  | .idle => on_feet .idle
  | .walking => on_feet .walking
  | .coming => on_feet .coming
  | .falling => in_motion .falling
  | .down => on_ground
  | .getting_up => in_motion .getting_up
  | .carrying => in_motion .carrying

def allowed : Verdict → Bool | .allowed _ => true | .refused _ => false
def next_of (here : Mode) : Verdict → Mode | .allowed n => n | .refused _ => here
def on_its_feet : Mode → Bool | .idle | .walking | .coming => true | _ => false
def is_get_up : Action → Bool | .get_up => true | _ => false
def is_call : Action → Bool | .call => true | _ => false

/-- Every case, by computation. -/
macro "by_cases_all" : tactic => `(tactic| (intros; first | rfl | (rename_i m h; cases m <;> first | rfl | exact absurd h (by decide)) | (rename_i m; cases m <;> rfl)))

theorem down_never_walks : decision .down .walk = .refused .on_the_ground := by by_cases_all
theorem get_up_needs_down : ∀ m, allowed (decision m .get_up) = true → m = .down := by by_cases_all
theorem down_stays_down_until_get_up : ∀ a, is_get_up a = false → next_of .down (decision .down a) = .down := by by_cases_all
theorem fallen_robot_cannot_be_summoned : allowed (decision .down .come) = false := by by_cases_all
theorem falling_is_uninterruptible : ∀ a, is_call a = false → allowed (decision .falling a) = false := by by_cases_all
theorem getting_up_is_uninterruptible : ∀ a, is_call a = false → allowed (decision .getting_up a) = false := by by_cases_all
theorem call_always_works : ∀ m, decision m .call = .allowed m := by by_cases_all
theorem down_can_get_up : decision .down .get_up = .allowed .getting_up := by by_cases_all
theorem on_feet_walks : ∀ m, on_its_feet m = true → decision m .walk = .allowed .walking := by by_cases_all
theorem on_feet_stops : ∀ m, on_its_feet m = true → decision m .stop = .allowed .idle := by by_cases_all
theorem on_feet_falls : ∀ m, on_its_feet m = true → decision m .fall = .allowed .falling := by by_cases_all
theorem on_feet_comes : ∀ m, on_its_feet m = true → decision m .come = .allowed .coming := by by_cases_all
theorem down_cannot_carry : decision .down .carry = .refused .on_the_ground := by by_cases_all
theorem carrying_is_uninterruptible : ∀ a, is_call a = false → allowed (decision .carrying a) = false := by by_cases_all
theorem on_feet_carries : ∀ m, on_its_feet m = true → decision m .carry = .allowed .carrying := by by_cases_all

def show_mode : Mode → String | .idle => "idle" | .walking => "walking" | .coming => "coming" | .falling => "falling" | .down => "down" | .getting_up => "getting_up" | .carrying => "carrying"
def show_verdict : Verdict → String
  | .allowed n => "allowed " ++ show_mode n
  | .refused .on_the_ground => "refused on_the_ground" | .refused .already_standing => "refused already_standing" | .refused .busy => "refused busy"
def main : IO Unit := do
  for m in [Mode.idle, .walking, .coming, .falling, .down, .getting_up, .carrying] do
    for (a, s) in [(Action.walk, "walk"), (.stop, "stop"), (.fall, "fall"), (.get_up, "get_up"), (.carry, "carry"), (.call, "call"), (.come, "come")] do
      IO.println s!"{show_mode m} {s} -> {show_verdict (decision m a)}"
