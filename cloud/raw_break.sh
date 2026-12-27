#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): break every law of the raw layer on purpose.
#   cloud/job.sh cloud/raw_break.sh gate carry LAWS.bend PROOF.bend
#
# A law that cannot fail protects nothing. For each of the 81 laws between the "raw laws"
# markers of LAWS.bend this makes a scratch copy of the Bend files, changes carry/steps.bend
# in one place so that the law should no longer hold (a threshold moved, a comparison or a
# test dropped, a monitored quantity dropped, two names swapped), and checks the copy.
# Bend prints only the first failure, so each copy holds the laws outside the raw block and ONE raw
# law, with the lemmas its proof uses: the first failure is then that law's (or one of its
# lemmas'), and that is what is printed. Each copy is first checked WITHOUT the change and
# must pass. The repo's own files are never touched.
#
# JOB_ENV="ONLY=raw_lift_advances,mon_names_the_roll"   only those laws
# The job's exit status is 0 only if every law passes unbroken and fails broken.
set -uo pipefail
export BEND_NO_TELEMETRY=1 PATH="$HOME/.bend/bin:$PATH"
curl -fsSL https://bend-lang.com/install.sh | sh > /dev/null 2>&1 || { echo "Bend install failed"; exit 2; }
bend version
python3 - << 'PY'
import os, re, shutil, subprocess, sys, tempfile

STEPS = open("carry/steps.bend").read()
LAWS = open("LAWS.bend").read()
PROOF = open("PROOF.bend").read()


def const(name, old, new):
    return [(f"def {name}() -> U32:\n  {old}\n", f"def {name}() -> U32:\n  {new}\n", 1)]


WATCH = "  watch(U32.is_gt(down, 0), U32.is_gt(grips, 0), Bool.or(U32.is_gt(lean_a, TIP_LEAN()), U32.is_gt(lean_b, TIP_LEAN())))\n"
LETGO_AS_GRIP = [("    case InLetGo{+ticks}:\n      AtLetGo{U32.is_ge(ticks, LETGO_OPENED()), U32.is_ge(ticks, LETGO_AWAY())}\n",
                  "    case InLetGo{ticks}:\n      AtGrip{U32.is_ge(ticks, LETGO_OPENED())}\n", 1)]
SWAP_LEAN_HAND = [("or_else(lean_out, LeanOut{}, or_else(hand_out, HandOut{},", "or_else(lean_out, HandOut{}, or_else(hand_out, LeanOut{},", 1)]
SWAP_TILT_RATE = [("or_else(tilt_out, TiltOut{}, or_else(rate_out, RateOut{},", "or_else(tilt_out, RateOut{}, or_else(rate_out, TiltOut{},", 1)]
SWAP_SLIP_ROLL = [("or_else(slip_out, SlipOut{}, or_else(roll_out, RollOut{}, Proceed{})", "or_else(slip_out, RollOut{}, or_else(roll_out, SlipOut{}, Proceed{})", 1)]
LEVEL = "Bool.and(U32.is_lt(tilt, LIFT_TILT()), U32.is_lt(roll, LIFT_ROLL()))"
EVEN = "Bool.and(U32.is_lt(share_a, LIFT_SHARE()), U32.is_lt(share_b, LIFT_SHARE()))"
TIP = "Bool.or(U32.is_gt(lean_a, TIP_LEAN()), U32.is_gt(lean_b, TIP_LEAN()))"

# (law, what was changed, [(old, new, how many places)]). L marks a liveness law.
DOWN = "Bool.and(U32.is_lt(up, LOWER_UP()), Bool.and(U32.is_lt(bar, LOWER_BAR()), U32.is_lt(roll, LOWER_ROLL())))"
AT = f"AtLower{{{DOWN}, U32.is_lt(load, LOWER_LOAD()), U32.is_ge(rest, LOWER_REST()), U32.is_ge(ticks, LOWER_LATE())}}"
CHECK = f"  Bool.and({DOWN}, U32.is_lt(load, LOWER_LOAD()))\n"
CASE = "    case InLower{up, load, bar, roll, rest, ticks}:\n      "

BREAKS = [
    ("raw_lift_needs_clearance", "threshold moved: LIFT_CLEAR 380 -> 370 (a bar 37.5 mm up counts as clear)", const("LIFT_CLEAR", 380, 370)),
    ("raw_lift_needs_a_level_bar", "threshold moved: LIFT_ROLL 2000 -> 2500", const("LIFT_ROLL", 2000, 2500)),
    ("raw_lift_needs_an_even_load", "threshold moved: LIFT_SHARE 800 -> 1200 (38 to 62 % counts as even)", const("LIFT_SHARE", 800, 1200)),
    ("raw_lift_needs_the_hold", "threshold moved: LIFT_HOLD 30 -> 20", const("LIFT_HOLD", 30, 20)),
    ("raw_lift_moves_off_only_within_limits", "test dropped: the lift's decision no longer looks at the roll", [(f"AtLift{{U32.is_gt(clear, LIFT_CLEAR()), {LEVEL},", "AtLift{U32.is_gt(clear, LIFT_CLEAR()), U32.is_lt(tilt, LIFT_TILT()),", 1)]),
    ("raw_lift_advances", "L: the hold never counts as held", [("U32.is_ge(hold, LIFT_HOLD()), U32.is_ge(ticks, LIFT_LATE())}", "False{}, U32.is_ge(ticks, LIFT_LATE())}", 1)]),
    ("raw_lift_gives_up_only_late", "threshold moved: LIFT_LATE 501 -> 401 (gives up after 8 s)", const("LIFT_LATE", 501, 401)),
    ("raw_lift_check_is_the_three_tests", "test dropped: the check the hold counter counts no longer looks at the shares", [(f"Bool.and({LEVEL}, {EVEN})", LEVEL, 1)]),
    ("raw_tipping_carrier_lets_go", "threshold moved: TIP_LEAN 22000 -> 30000", const("TIP_LEAN", 22000, 30000)),
    ("raw_tipping_is_called_off_as_tipping", "test dropped: only robot A's lean is looked at", [(WATCH, WATCH.replace(TIP, "U32.is_gt(lean_a, TIP_LEAN())"), 1)]),
    ("raw_fallen_robot_ends_the_carry", "comparison changed: one robot on the ground is tolerated (down > 1)", [(WATCH, WATCH.replace("U32.is_gt(down, 0)", "U32.is_gt(down, 1)"), 1)]),
    ("raw_steady_pair_is_left_alone", "L: the watch always counts a carrier as tipping", [(WATCH, WATCH.replace(TIP, "True{}"), 1)]),
    ("raw_lean_without_a_grip_is_not_an_alarm", "the watch always counts the grips as engaged", [(WATCH, WATCH.replace("U32.is_gt(grips, 0)", "True{}"), 1)]),
    # the seven amended laws
    ("raw_lower_holds_a_bar_that_is_up", "threshold moved: LOWER_UP 120 -> 200", const("LOWER_UP", 120, 200)),
    ("raw_lower_holds_a_loaded_bar", "threshold moved: LOWER_LOAD 8000 -> 20000", const("LOWER_LOAD", 8000, 20000)),
    ("raw_lower_holds_until_settled", "threshold moved: LOWER_REST 16 -> 5", const("LOWER_REST", 16, 5)),
    ("raw_lower_lets_go_only_within_limits", "test dropped: the set-down no longer looks at the load", [(AT, AT.replace("U32.is_lt(load, LOWER_LOAD())", "True{}"), 1)]),
    ("raw_lower_advances", "L: the set-down never counts as settled", [(AT, AT.replace("U32.is_ge(rest, LOWER_REST())", "False{}"), 1)]),
    ("raw_lower_gives_up_only_late", "threshold moved: LOWER_LATE 601 -> 301", const("LOWER_LATE", 601, 301)),
    ("raw_lower_check_is_the_two_tests", "test dropped: the check the rest counter counts no longer looks at the roll",
     [(CHECK, CHECK.replace("Bool.and(U32.is_lt(bar, LOWER_BAR()), U32.is_lt(roll, LOWER_ROLL()))", "U32.is_lt(bar, LOWER_BAR())"), 1)]),
    # the six new laws
    ("raw_lower_holds_a_bar_off_the_rack", "threshold moved: LOWER_BAR 300 -> 630 (the earlier campaign's 63 mm)", const("LOWER_BAR", 300, 630)),
    ("raw_lower_holds_a_rolled_bar", "threshold moved: LOWER_ROLL 2000 -> 5300 (the earlier campaign's 5.3 degrees)", const("LOWER_ROLL", 2000, 5300)),
    ("raw_lower_lets_go_only_on_the_rack", "tests dropped: 'down' is the height alone again, as before the guard", [(AT, AT.replace(DOWN, "U32.is_lt(up, LOWER_UP())"), 1)]),
    ("raw_lower_keeps_hold_of_a_bar_off_the_rack", "a bar off the rack counts as out of time: the carry is called off at once instead of holding on",
     [(CASE + AT, CASE.replace(" bar,", " +bar,") + AT.replace("U32.is_ge(ticks, LOWER_LATE())}", "Bool.or(U32.is_ge(ticks, LOWER_LATE()), U32.is_ge(bar, LOWER_BAR()))}"), 1)]),
    ("raw_lower_off_the_rack_ends_as_not_set_down", "threshold moved: LOWER_LATE 601 -> 701 (a bar off the rack is held 2 s longer before the carry is called off)", const("LOWER_LATE", 601, 701)),
    ("raw_lower_lets_go_of_a_bar_resting_on_the_rack", "L: the decision never counts the bar as near the rack, though the check does",
     [(AT, AT.replace("Bool.and(U32.is_lt(bar, LOWER_BAR()), U32.is_lt(roll, LOWER_ROLL()))", "Bool.and(False{}, U32.is_lt(roll, LOWER_ROLL()))"), 1)]),
    ("raw_seat_never_grips_with_a_hand_off_the_bar", "threshold moved: SEAT_FAR 350 -> 600", const("SEAT_FAR", 350, 600)),
    ("raw_seat_goes_on_only_within_limits", "threshold moved: SEAT_SQUARE 2500 -> 9000", const("SEAT_SQUARE", 2500, 9000)),
    ("raw_seat_advances", "L: threshold moved: SEAT_HANDS 120 -> 60 (hands 11 mm off no longer seat)", const("SEAT_HANDS", 120, 60)),
    ("raw_reach_never_goes_on_off_line", "threshold moved: REACH_OFF 500 -> 900", const("REACH_OFF", 500, 900)),
    ("raw_reach_goes_on_only_within_limits", "threshold moved: REACH_LATE 701 -> 101", const("REACH_LATE", 701, 101)),
    ("raw_reach_advances", "L: threshold moved: REACH_FORE 400 -> 100", const("REACH_FORE", 400, 100)),
    ("raw_approach_goes_on_only_lined_up", "threshold moved: APPROACH_SIDE 800 -> 2000", const("APPROACH_SIDE", 800, 2000)),
    ("raw_approach_advances", "L: threshold moved: APPROACH_YAW 1200 -> 300", const("APPROACH_YAW", 1200, 300)),
    ("raw_approach_gives_up_only_late", "threshold moved: APPROACH_LATE 2250 -> 1000", const("APPROACH_LATE", 2250, 1000)),
    ("raw_ready_goes_on_only_within_limits", "threshold moved: READY_TURNED 70 -> 10", const("READY_TURNED", 70, 10)),
    ("raw_ready_advances", "L: threshold moved: READY_HANDS 200 -> 50", const("READY_HANDS", 200, 50)),
    ("raw_grip_waits_for_the_hands_to_close", "threshold moved: GRIP_CLOSED 35 -> 10 (the grips engage after 0.2 s)", const("GRIP_CLOSED", 35, 10)),
    ("raw_grip_closes_on_the_bar", "L: threshold moved: GRIP_CLOSED 35 -> 60", const("GRIP_CLOSED", 35, 60)),
    ("raw_carry_goes_on_only_at_the_rack", "threshold moved: CARRY_BAR 300 -> 1500", const("CARRY_BAR", 300, 1500)),
    ("raw_carry_advances", "L: threshold moved: CARRY_MIN 100 -> 400", const("CARRY_MIN", 100, 400)),
    ("raw_carry_gives_up_only_late", "threshold moved: CARRY_LATE 3000 -> 1500", const("CARRY_LATE", 3000, 1500)),
    ("raw_let_go_holds_until_the_hands_open", "threshold moved: LETGO_OPENED 23 -> 5", const("LETGO_OPENED", 23, 5)),
    ("raw_let_go_opens_the_hands", "L: threshold moved: LETGO_OPENED 23 -> 60", const("LETGO_OPENED", 23, 60)),
    ("raw_let_go_steps_back", "L: threshold moved: LETGO_AWAY 75 -> 200", const("LETGO_AWAY", 75, 200)),
    ("raw_retreat_finishes_only_on_the_rack", "threshold moved: RETREAT_BAR 900 -> 3000", const("RETREAT_BAR", 900, 3000)),
    ("raw_retreat_finishes", "L: threshold moved: RETREAT_AHEAD 800 -> 100", const("RETREAT_AHEAD", 800, 100)),
    # every time limit binds: each limit moved one tick later
    ("raw_approach_ends_at_its_limit", "threshold moved: APPROACH_LATE 2250 -> 2251 (one tick late)", const("APPROACH_LATE", 2250, 2251)),
    ("raw_ready_ends_at_its_limit", "threshold moved: READY_LATE 200 -> 201 (one tick late)", const("READY_LATE", 200, 201)),
    ("raw_reach_ends_at_its_limit", "threshold moved: REACH_LATE 701 -> 702 (one tick late)", const("REACH_LATE", 701, 702)),
    ("raw_seat_ends_at_its_limit", "threshold moved: SEAT_LATE 351 -> 352 (one tick late)", const("SEAT_LATE", 351, 352)),
    ("raw_lift_ends_at_its_limit", "threshold moved: LIFT_LATE 501 -> 502 (one tick late)", const("LIFT_LATE", 501, 502)),
    ("raw_carry_ends_at_its_limit", "threshold moved: CARRY_LATE 3000 -> 3001 (one tick late)", const("CARRY_LATE", 3000, 3001)),
    ("raw_retreat_ends_at_its_limit", "threshold moved: RETREAT_LATE 351 -> 352 (one tick late)", const("RETREAT_LATE", 351, 352)),
    ("raw_decides_on_the_facts", "the decision on readings skips the facts' test: always 'next'", [("def decide_raw(r: Reading) -> Verdict:\n  decide(facts_of(r))\n", "def decide_raw(r: Reading) -> Verdict:\n  settle(Next{}, step_of(facts_of(r)))\n", 1)]),
    ("raw_reading_keeps_its_step", "a let-go reading is answered with the grip step's facts", LETGO_AS_GRIP),
    ("raw_steps_go_forward_one_at_a_time", "a let-go reading is answered with the grip step's facts (it would go back to lift)", LETGO_AS_GRIP),
    ("raw_only_the_grip_step_engages", "a let-go reading is answered with the grip step's facts (it would engage)", LETGO_AS_GRIP),
    ("raw_planned_release_only_in_let_go", "a grip reading is answered with the let-go step's facts (it would release)", [("    case InGrip{ticks}:\n      AtGrip{U32.is_ge(ticks, GRIP_CLOSED())}\n", "    case InGrip{+ticks}:\n      AtLetGo{U32.is_ge(ticks, GRIP_CLOSED()), U32.is_ge(ticks, GRIP_CLOSED())}\n", 1)]),
    ("mon_envelope_of_the_lift", "threshold moved: MON_LEAN_LIFT 9900 -> 13000", const("MON_LEAN_LIFT", 9900, 13000)),
    ("mon_envelope_of_the_carry", "threshold moved: MON_TILT_CARRY 3300 -> 5000", const("MON_TILT_CARRY", 3300, 5000)),
    ("mon_envelope_of_the_set_down", "threshold moved: MON_SLIP_LOWER 110 -> 9400", const("MON_SLIP_LOWER", 110, 9400)),
    ("mon_roll_is_watched_in_the_carry_only", "monitored quantity dropped: the roll is watched in no step", [("def watches_roll(s: Step) -> Bool:\n  match s:\n    case Carry{}:\n      True{}\n", "def watches_roll(s: Step) -> Bool:\n  match s:\n    case Carry{}:\n      False{}\n", 1)]),
    ("mon_lean_outside_calls_off", "monitored quantity dropped: the lean", [("Bool.or(U32.is_gt(lean_a, lean_max(s)), U32.is_gt(lean_b, lean_max(s)))", "False{}", 1)]),
    ("mon_hand_outside_calls_off", "monitored quantity dropped: the hands", [("U32.is_gt(hand, hand_max(s))", "False{}", 1)]),
    ("mon_tilt_outside_calls_off", "monitored quantity dropped: the tilt", [("U32.is_gt(tilt, tilt_max(s))", "False{}", 1)]),
    ("mon_pitch_rate_outside_calls_off", "monitored quantity dropped: the pitch rate", [("U32.is_gt(rate, rate_max(s))", "False{}", 1)]),
    ("mon_slip_outside_calls_off", "monitored quantity dropped: the slip", [("U32.is_gt(slip, slip_max(s))", "False{}", 1)]),
    ("mon_roll_outside_calls_off", "monitored quantity dropped: the roll", [("Bool.and(watches_roll(s), U32.is_gt(roll, MON_ROLL_CARRY()))", "False{}", 1)]),
    ("mon_names_the_lean", "the names of lean and hand swapped", SWAP_LEAN_HAND),
    ("mon_names_the_hand", "the names of lean and hand swapped", SWAP_LEAN_HAND),
    ("mon_names_the_tilt", "the names of tilt and pitch rate swapped", SWAP_TILT_RATE),
    ("mon_names_the_pitch_rate", "the names of tilt and pitch rate swapped", SWAP_TILT_RATE),
    ("mon_names_the_slip", "the names of slip and roll swapped", SWAP_SLIP_ROLL),
    ("mon_names_the_roll", "the names of slip and roll swapped", SWAP_SLIP_ROLL),
    ("mon_inside_the_envelope_goes_on", "L: with everything inside the envelope the answer is still 'outside'", [("or_else(roll_out, RollOut{}, Proceed{})", "or_else(roll_out, RollOut{}, Outside{RollOut{}})", 1)]),
    ("mon_is_silent_without_the_grips", "the envelope counts with no grip engaged", [("Bool.and(watched, held), envelope(", "watched, envelope(", 1)]),
    ("mon_envelope_is_watched_in_lift_carry_and_lower", "every step counts as having an envelope", [("    case Lower{}:\n      True{}\n    case _:\n      False{}\n\ndef watches_roll", "    case Lower{}:\n      True{}\n    case _:\n      True{}\n\ndef watches_roll", 1)]),
    ("mon_watches_only_lift_carry_and_lower", "the envelope counts in every step while a grip is engaged", [("Bool.and(watched, held), envelope(", "held, envelope(", 1)]),
    ("mon_fallen_robot_comes_first", "the guard ignores the watch's call-off", [("    case CallOff{why}:\n      Alarm{why}\n    case AllWell{}:\n      when_on(on, e)", "    case CallOff{why}:\n      Proceed{}\n    case AllWell{}:\n      when_on(on, e)", 1)]),
    ("mon_tipping_comes_before_the_envelope", "the guard no longer looks for tipping", [(f"guard_now(U32.is_gt(down, 0), U32.is_gt(grips, 0), {TIP},", "guard_now(U32.is_gt(down, 0), U32.is_gt(grips, 0), False{},", 1)]),
]

lb, le = LAWS.index("# ==== BEGIN raw laws ===="), LAWS.index("# ==== END raw laws ====")
pb, pe = PROOF.index("# ==== BEGIN raw proofs ===="), PROOF.index("# ==== END raw proofs ====")
laws = {m.group(1): m.group(0) for m in re.finditer(r"(?m)^law (\w+):\n(?:  .*\n)+", LAWS[lb:le])}
defs = {}
for m in re.finditer(r"(?m)^def ([\w.]+)\(.*\n(?:(?:  .*)?\n)*?(?=^def |^# |\Z)", PROOF[pb:pe] + "\n"):
    defs[m.group(1)] = m.group(0).rstrip() + "\n"
order = list(defs)


def needed(law):
    want, todo = set(), ["Laws." + law]
    while todo:
        name = todo.pop()
        if name in want:
            continue
        want.add(name)
        todo += [n for n in re.findall(r"\b((?:raw|mon)_\w+)\(", defs[name]) if n in defs]
    return [n for n in order if n in want]


def check(law, steps_text):
    d = tempfile.mkdtemp()
    shutil.copytree("gate", d + "/gate")
    os.mkdir(d + "/carry")
    open(d + "/carry/steps.bend", "w").write(steps_text)
    open(d + "/LAWS.bend", "w").write(LAWS[:lb] + laws[law])
    open(d + "/PROOF.bend", "w").write(PROOF[:pb] + "\n".join(defs[n] for n in needed(law)))
    r = subprocess.run(["bend", "PROOF.bend"], cwd=d, capture_output=True, text=True)
    out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
    shutil.rmtree(d)
    where = re.search(r"(?m)^Location:(.*)$", out)
    return "ALL PROOFS CHECK" in out and r.returncode == 0, (where.group(1).strip() or "(a line of carry/steps.bend)") if where else "", out


only = [x for x in os.environ.get("ONLY", "").split(",") if x]
missing = sorted(set(laws) - {b[0] for b in BREAKS})
print(f"{len(laws)} raw laws, {len(defs)} defs in the raw proofs, {len(BREAKS)} breaks; laws without a break: {missing or 'none'}")
bad = len(missing)
for law, what, edits in BREAKS:
    if only and law not in only:
        continue
    text = STEPS
    for old, new, n in edits:
        if text.count(old) != n:
            print(f"BREAK {law}: the text to change is in carry/steps.bend {text.count(old)} times, not {n}: {old[:70]!r}")
            bad += 1
        text = text.replace(old, new)
    ok0, _, out0 = check(law, STEPS)
    ok1, where, out1 = check(law, text)
    good = ok0 and not ok1 and (where.startswith("Laws." + law) or where in needed(law))
    bad += not good
    print(f"BREAK {law}\n      change: {what}\n      unbroken: {'ALL PROOFS CHECK' if ok0 else 'FAILS (the isolated copy is wrong)'}; broken: {'STILL PASSES' if ok1 else 'SOME PROOFS FAIL, first failure: ' + where}{'' if good else '   <-- NOT AS EXPECTED'}")
    if not good:
        print("\n".join((out1 if ok0 else out0).splitlines()[:14]))
print(f"RESULT: {'every law passes unbroken and fails broken' if not bad else str(bad) + ' not as expected'}")
sys.exit(1 if bad else 0)
PY
