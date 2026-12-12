/-
Runs the model's runnable twins (CarryProofs/Exec.lean) on a file of inputs and prints
the exact results, for tests/test_model_match.py to compare with what the Python computes.

    lake build CarryProofs.Exec
    lake env lean --run ModelMatch.lean cases.txt > results.txt

A line of the input is `<id> <function> <arg> <arg> ...`, each argument a rational number
written `numerator/denominator` (integers; a yes/no argument is `1/1` or `0/1`). A line of
the output is `<id> <result>`: `numerator/denominator` in lowest terms, or `true` / `false`.
Everything is exact rational arithmetic; there is no floating point on this side.

It is run by Lean's interpreter (`--run`), not built into a binary: a binary would have
to compile Mathlib's C sources, which the prebuilt cache does not include.
-/
import CarryProofs.Exec

open CarryExec

namespace ModelMatch

/-- Split a list of characters at a separator. Lines are short, so plain recursion is fine. -/
def splitAt (sep : Char) : List Char → List (List Char)
  | [] => [[]]
  | c :: cs =>
    match splitAt sep cs with
    | [] => [[c]]
    | w :: ws => if c == sep then [] :: w :: ws else (c :: w) :: ws

def parseNat (cs : List Char) : Option Nat :=
  if cs.isEmpty then none
  else cs.foldl (fun acc c =>
    match acc with
    | none => none
    | some n => if c.isDigit then some (n * 10 + (c.toNat - '0'.toNat)) else none) (some 0)

def parseInt : List Char → Option Int
  | '-' :: rest => (parseNat rest).map fun n => -(n : Int)
  | cs => (parseNat cs).map fun n => (n : Int)

/-- `numerator/denominator` as a rational number. -/
def parseRat (cs : List Char) : Option ℚ :=
  match splitAt '/' cs with
  | [n, d] =>
    match parseInt n, parseNat d with
    | some n, some d => if d == 0 then none else some (mkRat n d)
    | _, _ => none
  | _ => none

def parseArgs : List (List Char) → Option (List ℚ)
  | [] => some []
  | w :: ws =>
    match parseRat w, parseArgs ws with
    | some q, some qs => some (q :: qs)
    | _, _ => none

def showRat (q : ℚ) : String := toString q.num ++ "/" ++ toString q.den

def showBool (b : Bool) : String := if b then "true" else "false"

def yes (q : ℚ) : Bool := decide (q ≠ 0)

/-- The result of one function of sim/carry_math.py, by its Python name. -/
def eval (name : List Char) (args : List ℚ) : Option String :=
  if name == "clip".toList then
    match args with
    | [x, lo, hi] => some (showRat (clip x lo hi))
    | _ => none
  else if name == "integrate".toList then
    match args with
    | [i, e, band, dead, limit] => some (showRat (integrate i e band dead limit))
    | _ => none
  else if name == "integrate_forward".toList then
    match args with
    | [ix, bx, band] => some (showRat (integrateForward ix bx band))
    | _ => none
  else if name == "integrate_lateral".toList then
    match args with
    | [iy, ey] => some (showRat (integrateLateral iy ey))
    | _ => none
  else if name == "integrate_yaw".toList then
    match args with
    | [iw, yerr] => some (showRat (integrateYaw iw yerr))
    | _ => none
  else if name == "forward_cmd".toList then
    match args with
    | [vff, bx, ix, vmax] => some (showRat (cmdForward vff bx ix vmax))
    | _ => none
  else if name == "lateral_cmd".toList then
    match args with
    | [ey, iy, side] => some (showRat (cmdLateral ey iy side 0))
    | [ey, iy, side, yff] => some (showRat (cmdLateral ey iy side yff))
    | _ => none
  else if name == "yaw_cmd".toList then
    match args with
    | [yerr, iw, turn] => some (showRat (cmdYaw yerr iw turn))
    | _ => none
  else if name == "share".toList then
    match args with
    | [l, t] => some (showRat (share l t))
    | _ => none
  else if name == "shift_step".toList then
    match args with
    | [shift, err, dt] => some (showRat (shiftStep shift err dt))
    | _ => none
  else if name == "good_step".toList then
    match args with
    | [good, ok, dt] => some (showRat (goodStep good (yes ok) dt))
    | _ => none
  else if name == "is_clear".toList then
    match args with
    | [c] => some (showBool (clearOk c))
    | _ => none
  else if name == "is_level".toList then
    match args with
    | [tilt, roll] => some (showBool (levelOk tilt roll))
    | _ => none
  else if name == "share_ok".toList then
    match args with
    | [s] => some (showBool (shareOk s))
    | _ => none
  else if name == "is_even".toList then
    match args with
    | [sa, sb] => some (showBool (evenOk sa sb))
    | _ => none
  else if name == "is_steady".toList then
    match args with
    | [good] => some (showBool (steadyOk good))
    | _ => none
  else none

/-- One input line to one output line, or `none` if the line cannot be read. -/
def runLine (line : String) : Option String :=
  match (splitAt ' ' line.toList).filter (fun w => !w.isEmpty) with
  | tag :: name :: rest =>
    match parseArgs rest with
    | some args =>
      match eval name args with
      | some out => some (tag.foldl (fun s c => s.push c) "" ++ " " ++ out)
      | none => none
    | none => none
  | _ => none

end ModelMatch

def main (args : List String) : IO UInt32 := do
  match args with
  | [path] =>
    let lines ← IO.FS.lines path
    let mut bad : Nat := 0
    let mut n : Nat := 0
    for line in lines do
      if line.toList.all (fun c => c == ' ') then
        continue
      n := n + 1
      match ModelMatch.runLine line with
      | some out => IO.println out
      | none =>
        bad := bad + 1
        IO.eprintln ("cannot evaluate line: " ++ line)
    IO.eprintln ("ModelMatch: " ++ toString n ++ " lines, " ++ toString bad ++ " not evaluated")
    return (if bad == 0 then 0 else 1)
  | _ =>
    IO.eprintln "usage: lean --run ModelMatch.lean <cases file>"
    return 2
