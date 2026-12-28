"""Writes steps/src/lib.rt. The thresholds are copied from carry/steps.bend; the monitor's shared law headers are spelled out."""
import re, pathlib
H = pathlib.Path(__file__).resolve().parent.parent
B = (H.parent / 'carry/steps.bend').read_text()
consts, last = [], ''
for m in re.finditer(r'((?:^# .*\n)*)^def ([A-Z][A-Z_]+)\(\) -> U32:\n  (\d+)$', B, re.M):
    c = ''.join('// ' + l[2:] + '\n' for l in m[1].splitlines()); consts.append(f'{c}pub const {m[2]}: u32 = {m[3]};')
assert len(consts) == 59, len(consts)
B_ = '(p q r u v : Bool)'
LIFT = '(clear tilt roll share_a share_b hold ticks : ℕ) → r ≡ types.InLift clear tilt roll share_a share_b hold ticks → '
LOWER = '(up load bar roll rest ticks : ℕ) → r ≡ types.InLower up load bar roll rest ticks → '
SEAT = '(hands far side_a yaw_a side_b yaw_b ticks : ℕ) → r ≡ types.InSeat hands far side_a yaw_a side_b yaw_b ticks → '
REACH = '(fore_a side_a yaw_a off_a fore_b side_b yaw_b off_b ticks : ℕ) → r ≡ types.InReach fore_a side_a yaw_a off_a fore_b side_b yaw_b off_b ticks → '
APPR = '(fore_a side_a yaw_a fore_b side_b yaw_b ticks : ℕ) → r ≡ types.InApproach fore_a side_a yaw_a fore_b side_b yaw_b ticks → '
READY = '(hands ticks : ℕ) → r ≡ types.InReady hands ticks → '
GRIP = '(ticks : ℕ) → r ≡ types.InGrip ticks → '
CARRY = '(left bar ticks : ℕ) → r ≡ types.InCarry left bar ticks → '
LETGO = '(ticks : ℕ) → r ≡ types.InLetGo ticks → '
RETR = '(ahead_a ahead_b over bar ticks : ℕ) → r ≡ types.InRetreat ahead_a ahead_b over bar ticks → '
go = lambda s, g='Same': f'result ≡ types.Go types.{s} types.{g}'
to = lambda s, b: f'specs.goes_to result types.{s} ≡ {b}'
off = 'specs.calls_off result ≡ true → '
lined = '((fore_a < 1200) × (side_a < 800) × (yaw_a < 1200)) × ((fore_b < 1200) × (side_b < 800) × (yaw_b < 1200))'
inplace = '((fore_a < 400) × (side_a < 200) × (yaw_a < 500)) × ((fore_b < 400) × (side_b < 200) × (yaw_b < 500))'
seated = '(hands < 120) × ((side_a < 120) × (yaw_a < 2500)) × ((side_b < 120) × (yaw_b < 2500)) × (25 ≤ ticks)'
back = '((ahead_a < 800) × (ahead_b < 800)) × (115 ≤ ticks)'
RAW = [
 '// the lift check: 38.0 mm, 1.5 degrees, 2 degrees, 8 %, 30 ticks',
 ('raw_lift_needs_clearance', LIFT + 'clear ≤ 380 → ' + to('Carry', 'false')),
 ('raw_lift_needs_a_level_bar', LIFT + '(1500 ≤ tilt) ⊎ (2000 ≤ roll) → ' + to('Carry', 'false')),
 ('raw_lift_needs_an_even_load', LIFT + '(800 ≤ share_a) ⊎ (800 ≤ share_b) → ' + to('Carry', 'false')),
 ('raw_lift_needs_the_hold', LIFT + 'hold < 30 → ' + to('Carry', 'false')),
 ('raw_lift_moves_off_only_within_limits', LIFT + to('Carry', 'true') + ' → (380 < clear) × (tilt < 1500) × (roll < 2000) × (share_a < 800) × (share_b < 800) × (30 ≤ hold)'),
 ('raw_lift_advances', LIFT + '380 < clear → tilt < 1500 → roll < 2000 → share_a < 800 → share_b < 800 → 30 ≤ hold → ' + go('Carry')),
 ('raw_lift_gives_up_only_late', LIFT + off + '501 ≤ ticks'),
 '// the set-down: 12.0 mm, 8 N, 30.0 mm from the rack, 2 degrees, 16 ticks',
 ('raw_lower_holds_a_bar_that_is_up', LOWER + '120 ≤ up → ' + to('LetGo', 'false')),
 ('raw_lower_holds_a_loaded_bar', LOWER + '8000 ≤ load → ' + to('LetGo', 'false')),
 ('raw_lower_holds_until_settled', LOWER + 'rest < 16 → ' + to('LetGo', 'false')),
 ('raw_lower_lets_go_only_within_limits', LOWER + to('LetGo', 'true') + ' → (up < 120) × (bar < 300) × (roll < 2000) × (load < 8000) × (16 ≤ rest)'),
 ('raw_lower_advances', LOWER + 'up < 120 → load < 8000 → 16 ≤ rest → bar < 300 → roll < 2000 → ' + go('LetGo')),
 ('raw_lower_gives_up_only_late', LOWER + off + '601 ≤ ticks'),
 ('raw_lower_holds_a_bar_off_the_rack', LOWER + '300 ≤ bar → ' + to('LetGo', 'false')),
 ('raw_lower_holds_a_rolled_bar', LOWER + '2000 ≤ roll → ' + to('LetGo', 'false')),
 ('raw_lower_lets_go_only_on_the_rack', LOWER + to('LetGo', 'true') + ' → (bar < 300) × (roll < 2000)'),
 ('raw_lower_keeps_hold_of_a_bar_off_the_rack', LOWER + '(300 ≤ bar) ⊎ (2000 ≤ roll) → ticks < 601 → ' + go('Lower')),
 ('raw_lower_off_the_rack_ends_as_not_set_down', LOWER + '(300 ≤ bar) ⊎ (2000 ≤ roll) → 601 ≤ ticks → result ≡ types.Abort types.NoSetDown'),
 ('raw_lower_lets_go_of_a_bar_resting_on_the_rack', LOWER + 'specs.lower_check up load bar roll ≡ true → 16 ≤ rest → ' + go('LetGo')),
 '// seat and reach: the hands and the feet',
 ('raw_seat_never_grips_with_a_hand_off_the_bar', SEAT + '350 < far → ' + to('Grip', 'false')),
 ('raw_seat_goes_on_only_within_limits', SEAT + to('Grip', 'true') + f' → (({seated}) ⊎ (351 ≤ ticks)) × (far ≤ 350)'),
 ('raw_seat_advances', SEAT + seated + ' → far ≤ 350 → ' + go('Grip')),
 ('raw_reach_never_goes_on_off_line', REACH + '(500 < off_a) ⊎ (500 < off_b) → ' + to('Seat', 'false')),
 ('raw_reach_goes_on_only_within_limits', REACH + to('Seat', 'true') + f' → (({inplace}) ⊎ (701 ≤ ticks)) × (off_a ≤ 500) × (off_b ≤ 500)'),
 ('raw_reach_advances', REACH + inplace + ' → off_a ≤ 500 → off_b ≤ 500 → ' + go('Seat')),
 '// the other steps',
 ('raw_approach_goes_on_only_lined_up', APPR + to('Prepare', 'true') + ' → ' + lined),
 ('raw_approach_advances', APPR + lined + ' → ' + go('Prepare')),
 ('raw_approach_gives_up_only_late', APPR + off + '2250 ≤ ticks'),
 ('raw_ready_goes_on_only_within_limits', READY + to('Reach', 'true') + ' → (70 ≤ ticks) × ((hands < 200) ⊎ (200 ≤ ticks))'),
 ('raw_ready_advances', READY + '70 ≤ ticks → hands < 200 → ' + go('Reach')),
 ('raw_grip_waits_for_the_hands_to_close', GRIP + 'ticks < 35 → ' + go('Grip')),
 ('raw_grip_closes_on_the_bar', GRIP + '35 ≤ ticks → ' + go('Lift', 'Engage')),
 ('raw_carry_goes_on_only_at_the_rack', CARRY + to('Lower', 'true') + ' → (left ≤ 1) × (bar < 300) × (100 ≤ ticks)'),
 ('raw_carry_advances', CARRY + 'left ≤ 1 → bar < 300 → 100 ≤ ticks → ' + go('Lower')),
 ('raw_carry_gives_up_only_late', CARRY + off + '3000 ≤ ticks'),
 ('raw_let_go_holds_until_the_hands_open', LETGO + 'ticks < 23 → ticks < 75 → ' + go('LetGo')),
 ('raw_let_go_opens_the_hands', LETGO + '23 ≤ ticks → ticks < 75 → ' + go('LetGo', 'Release')),
 ('raw_let_go_steps_back', LETGO + '75 ≤ ticks → ' + go('Retreat', 'Release')),
 ('raw_retreat_finishes_only_on_the_rack', RETR + f'specs.finishes result ≡ true → (({back}) ⊎ (351 ≤ ticks)) × (0 < over) × (bar < 900)'),
 ('raw_retreat_finishes', RETR + back + ' → 0 < over → bar < 900 → result ≡ types.Finish'),
 '// every time limit binds: from its tick on the pair does not stay in the step',
 ('raw_approach_ends_at_its_limit', APPR + '2250 ≤ ticks → ' + to('Approach', 'false')),
 ('raw_ready_ends_at_its_limit', READY + '70 ≤ ticks → 200 ≤ ticks → ' + to('Prepare', 'false')),
 ('raw_reach_ends_at_its_limit', REACH + '701 ≤ ticks → ' + to('Reach', 'false')),
 ('raw_seat_ends_at_its_limit', SEAT + '351 ≤ ticks → ' + to('Seat', 'false')),
 ('raw_lift_ends_at_its_limit', LIFT + '501 ≤ ticks → ' + to('Lift', 'false')),
 ('raw_carry_ends_at_its_limit', CARRY + '3000 ≤ ticks → ' + to('Carry', 'false')),
 ('raw_retreat_ends_at_its_limit', RETR + '351 ≤ ticks → ' + to('Retreat', 'false')),
 '// the raw layer adds no decision of its own',
 ('raw_decides_on_the_facts', 'result ≡ specs.decide (specs.facts_of r)'),
 ('raw_steps_go_forward_one_at_a_time', 'specs.in_order (specs.step_in r) result ≡ true'),
 ('raw_only_the_grip_step_engages', 'specs.engages result ≡ true → specs.step_in r ≡ types.Grip'),
 ('raw_planned_release_only_in_let_go', 'specs.releases result ≡ true → specs.step_in r ≡ types.LetGo'),
]
held, nobody, upright, on = '0 < grips → ', 'down ≡ 0 → ', 'lean_a ≤ 22000 → lean_b ≤ 22000 → ', 'specs.monitored s ≡ true → '
leans = '(specs.lean_max s < lean_a) ⊎ (specs.lean_max s < lean_b) → '
inside = ['lean_a ≤ specs.lean_max s → lean_b ≤ specs.lean_max s → '] + [f'{q} ≤ specs.{q}_max s → ' for q in ('hand', 'tilt', 'rate', 'slip')]
over = lambda q: f'specs.{q}_max s < {q} → '
ends = 'specs.ends result ≡ true'; out = lambda b: f'result ≡ types.Outside types.{b}Out'
calm = nobody + held + upright + on
MON = [
 '// anything outside the envelope ends the carry',
 ('mon_lean_outside_calls_off', on + held + leans + ends), ('mon_hand_outside_calls_off', on + held + over('hand') + ends), ('mon_tilt_outside_calls_off', on + held + over('tilt') + ends),
 ('mon_pitch_rate_outside_calls_off', on + held + over('rate') + ends), ('mon_slip_outside_calls_off', on + held + over('slip') + ends), ('mon_roll_outside_calls_off', 's ≡ types.Carry → ' + held + '3200 < roll → ' + ends),
 '// and the answer names what broke, the first one in this order',
 ('mon_names_the_lean', calm + leans + out('Lean')), ('mon_names_the_hand', calm + inside[0] + over('hand') + out('Hand')), ('mon_names_the_tilt', calm + ''.join(inside[:2]) + over('tilt') + out('Tilt')),
 ('mon_names_the_pitch_rate', calm + ''.join(inside[:3]) + over('rate') + out('Rate')), ('mon_names_the_slip', calm + ''.join(inside[:4]) + over('slip') + out('Slip')),
 ('mon_names_the_roll', 's ≡ types.Carry → ' + nobody + held + upright + 'lean_a ≤ 15000 → lean_b ≤ 15000 → hand ≤ 860 → tilt ≤ 3300 → rate ≤ 41000 → slip ≤ 1100 → 3200 < roll → ' + out('Roll')),
 '// otherwise the step goes on, or the watch answers',
 ('mon_inside_the_envelope_goes_on', nobody + upright + ''.join(inside) + '(s ≡ types.Carry → roll ≤ 3200) → result ≡ types.Proceed'),
 ('mon_is_silent_without_the_grips', nobody + 'grips ≡ 0 → result ≡ types.Proceed'),
 ('mon_watches_only_lift_carry_and_lower', 'specs.monitored s ≡ false → result ≡ specs.of_watch (specs.watch_raw down grips lean_a lean_b)'),
 ('mon_fallen_robot_comes_first', '0 < down → result ≡ types.Alarm types.Fell'),
 ('mon_tipping_comes_before_the_envelope', nobody + held + '(22000 < lean_a) ⊎ (22000 < lean_b) → result ≡ types.Alarm types.Tipped'),
]
def clauses(items, ind='    '): return '\n'.join(ind + (i if isinstance(i, str) else f'ensures {i[0]} {{ {i[1]} }}') for i in items)
src = (H / 'gen/steps.template.rt').read_text()
src = src.replace('//@CONSTS', '\n'.join(consts)).replace('    //@RAW', clauses(RAW)).replace('    //@MON', clauses(MON)); assert '//@' not in src
(H / 'steps/src/lib.rt').write_text(src)
laws = set(re.findall(r'ensures (\w+) \{', src)); want = set(re.findall(r'^law (\w+):', (H.parent / 'LAWS.bend').read_text(), re.M))
got = laws & want; print('laws stated:', len(got), 'of', len([w for w in want if not w.startswith('fleet_')]), 'non-fleet; helper clauses:', sorted(laws - want)); print('missing:', sorted(w for w in want - laws if not w.startswith('fleet_')))
