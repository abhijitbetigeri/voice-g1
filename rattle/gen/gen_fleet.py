"""Writes fleet/src/lib.rt: the clauses of `step`, each a law of LAWS.bend under the same name."""
import re, pathlib
H = pathlib.Path(__file__).resolve().parent.parent
RMO, RO = '(r : types.Robot) (me other : types.Doing) ', '(r : types.Robot) (other : types.Doing) '
pr = '→ s ≡ specs.pair r me other → '
say = lambda o: f'h ≡ types.Said r {o} → '
felt = lambda p: f'h ≡ types.Felt r types.{p} → '
me, ot, same = 'specs.mode me', 'specs.mode other', 'result ≡ s'
left = f'specs.mode_of result (specs.partner r) ≡ {ot}'
at = lambda d: f'specs.at result r ≡ {d}'
no = lambda p: f'{p} ≡ false → '
def frm(d, p, then, extra='', args=RO): return f'{args}→ s ≡ specs.pair r {d} other → {p}{extra}{then}'
def only(name, p, cond): return (name, RMO + pr + felt(p) + no(cond) + same)
F = 'types.'
LAWS = [
 '// rule 2: down is left only by getting up',
 ('fleet_down_leaves_only_by_getting_up', RO + '→ s ≡ specs.pair r types.Floored other → specs.down_or_getting_up (specs.mode_of result r) ≡ true'),
 '// rule 3: a refused command changes nothing, for either robot',
 ('fleet_refused_order_changes_nothing', RMO + '(o : types.Order) ' + pr + say('o') + no(f'specs.allows ({me}) (specs.action o)') + same),
 ('fleet_unanswered_call_changes_nothing', RMO + '(together : Bool) ' + pr + say('(types.SayCall together)') + no(f'specs.allows ({ot}) g.Come') + same),
 ('fleet_refused_carry_changes_nothing', RMO + pr + 'h ≡ types.CarryAsked → ' + no(f'specs.allows ({me}) g.Carry') + same),
 '// rule 4: the other robot keeps its mode, except in the joint events',
 ('fleet_orders_leave_the_other_alone', RMO + '(o : types.Order) ' + pr + say('o') + no('specs.is_call o') + left),
 ('fleet_call_brings_the_other', RMO + '(together : Bool) ' + pr + say('(types.SayCall together)') + f'specs.mode_of result (specs.partner r) ≡ specs.gate_next ({ot}) g.Come'),
 ('fleet_physics_leaves_the_other_alone', RMO + '(p : types.Physics) ' + pr + 'h ≡ types.Felt r p → ' + no('specs.reaches_other p') + left),
 ('fleet_topple_off_the_carry_leaves_the_other_alone', RMO + pr + felt('Toppled') + no(f'specs.is_carrying ({me})') + left),
 ('fleet_arrival_moves_the_other_only_from_idle', RMO + pr + felt('Arrived') + no(f'specs.is_idle ({ot})') + left),
 '// rule 5: a physics event applies only from the mode it belongs to',
 only('fleet_landing_only_from_falling', 'Landed', f'specs.is_falling ({me})'),
 only('fleet_steadying_only_from_falling', 'Steadied', f'specs.is_falling ({me})'),
 only('fleet_standing_up_only_from_getting_up', 'Stood', f'specs.is_getting_up ({me})'),
 only('fleet_walk_ends_only_from_walking', 'WalkEnded', f'specs.is_walking ({me})'),
 only('fleet_arrival_only_from_coming', 'Arrived', f'specs.is_coming ({me})'),
 only('fleet_giving_up_only_from_coming', 'GaveUp', f'specs.is_coming ({me})'),
 ('fleet_toppling_only_from_feet_or_carry', RMO + pr + felt('Toppled') + no(f'specs.on_its_feet ({me})') + no(f'specs.is_carrying ({me})') + same),
 only('fleet_follow_check_only_from_walking', 'FollowCheck', f'specs.is_walking ({me})'),
 ('fleet_follow_check_leaves_a_lone_walker', frm('(types.Afoot false)', felt('FollowCheck'), same)),
 ('fleet_carry_ends_only_for_carriers', RMO + pr + 'h ≡ types.CarryOver → ' + no(f'specs.is_carrying ({me})') + at('me')),
 '// rule 6: toppling',
 ('fleet_topple_on_its_feet_goes_down', RMO + pr + felt('Toppled') + f'specs.on_its_feet ({me}) ≡ true → ' + at('types.Floored')),
 ('fleet_topple_in_a_carry_ends_it_for_both', '(r : types.Robot) → s ≡ specs.pair r types.Hauling types.Hauling → ' + felt('Toppled') + 'result ≡ specs.pair r types.Floored types.Still'),
 '// rule 7: liveness',
 ('fleet_order_changes_the_mode_as_the_gate_says', RMO + '(o : types.Order) ' + pr + say('o') + f'specs.mode_of result r ≡ specs.gate_next ({me}) (specs.action o)'),
 ('fleet_get_up_remembers_then_walk', frm('types.Floored', say('(types.SayGetUp then_walk)'), at('types.Rising then_walk'), args=RO + '(then_walk : Bool) ')),
 ('fleet_call_remembers_together', RMO + '(together : Bool) ' + pr + say('(types.SayCall together)') + f'specs.on_its_feet ({ot}) ≡ true → specs.at result (specs.partner r) ≡ types.Called together'),
 ('fleet_walk_follows_nobody', RMO + pr + say('types.SayWalk') + f'specs.on_its_feet ({me}) ≡ true → ' + at('types.Afoot false')),
 ('fleet_carry_starts_for_both', 'h ≡ types.CarryAsked → specs.on_its_feet (specs.mode s.alpha) ≡ true → specs.on_its_feet (specs.mode s.bravo) ≡ true → result ≡ specs.both types.Hauling types.Hauling'),
 ('fleet_carry_ends_for_a_carrier', frm('types.Hauling', 'h ≡ types.CarryOver → ', at('types.Still'))),
 ('fleet_fall_settles', frm('types.Tumbling', felt('Landed'), at('types.Floored'))),
 ('fleet_fall_caught', frm('types.Tumbling', felt('Steadied'), at('types.Still'))),
 ('fleet_get_up_finishes', frm('(types.Rising false)', felt('Stood'), at('types.Still'))),
 ('fleet_get_up_then_walk_walks', frm('(types.Rising true)', felt('Stood'), at('types.Afoot false'))),
 ('fleet_walk_ends', frm('(types.Afoot following)', felt('WalkEnded'), at('types.Still'), args=RO + '(following : Bool) ')),
 ('fleet_lone_arrival_stands', frm('(types.Called false)', felt('Arrived'), at('types.Still'))),
 ('fleet_coming_gives_up', frm('(types.Called together)', felt('GaveUp'), at('types.Still'), args=RO + '(together : Bool) ')),
 '// walking together, each an assumption for the person to confirm (see LAWS.bend)',
 ('fleet_arrival_starts_the_walk_together', '(r : types.Robot) → s ≡ specs.pair r (types.Called true) types.Still → ' + felt('Arrived') + 'result ≡ specs.pair r (types.Afoot true) (types.Afoot false)'),
 ('fleet_arrival_joins_a_walking_caller', '(r : types.Robot) (following : Bool) → s ≡ specs.pair r (types.Called true) (types.Afoot following) → ' + felt('Arrived') + 'result ≡ specs.pair r (types.Afoot true) (types.Afoot following)'),
 ('fleet_arrival_waits_for_a_busy_caller', frm('(types.Called true)', felt('Arrived'), at('types.Still'), no(f'specs.is_idle ({ot})') + no(f'specs.is_walking ({ot})'))),
 ('fleet_follower_stops_with_its_leader', frm('(types.Afoot true)', felt('FollowCheck'), at('types.Still'), no(f'specs.is_walking ({ot})'))),
 ('fleet_follower_keeps_up_with_its_leader', frm('(types.Afoot true)', felt('FollowCheck'), at('types.Afoot true'), f'specs.is_walking ({ot}) ≡ true → ')),
 ('fleet_leaving_ends_a_mutual_following', '(r : types.Robot) → s ≡ specs.pair r (types.Afoot true) (types.Afoot true) → ' + say('types.SayStop') + 'result ≡ specs.pair r types.Still (types.Afoot false)'),
]
text = '\n'.join('    ' + (l if isinstance(l, str) else f'ensures {l[0]} {{ {l[1]} }}') for l in LAWS)
src = (H / 'gen/fleet.template.rt').read_text().replace('    //@LAWS', text); assert '//@' not in src
(H / 'fleet/src/lib.rt').write_text(src)
laws = set(re.findall(r'ensures (\w+) \{', src)); want = {w for w in re.findall(r'^law (\w+):', (H.parent / 'LAWS.bend').read_text(), re.M) if w.startswith('fleet_')}
print('laws stated:', len(laws & want), 'of', len(want), 'missing:', sorted(want - laws), 'other clauses:', sorted(laws - want))
