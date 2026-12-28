"""Writes tables/src/main.rt: the four tables that the host loads, in the format of the Bend files.
A raw row shows the lowest reading of its cell; the first field of a row changes fastest."""
import re, pathlib
H = pathlib.Path(__file__).resolve().parent.parent; out = []
snake = lambda s: re.sub(r'(?<!^)(?=[A-Z])', '_', s).lower()
def show(fn, ty, path, names):
    out.append(f"fn {fn}(x: {ty}) -> &'static str {{\n    match x {{\n" + ''.join(f'        {path}::{k} => "{v}",\n' for k, v in names) + '    }\n}\n')
def loops(vars_, body, d=1):
    """vars_: [(name, values)], outermost first"""
    s = ''
    for i, (n, v) in enumerate(vars_): s += '    ' * (d + i) + f'for {n} in {v} {{\n'
    s += '    ' * (d + len(vars_)) + body + '\n'
    for i in reversed(range(len(vars_))): s += '    ' * (d + i) + '}\n'
    return s
names = lambda xs, **k: [(x, k.get(x, snake(x))) for x in xs.split()]
show('mode_name', 'Mode', 'Mode', names('Idle Walking Coming Falling Down GettingUp Carrying'))
show('action_name', 'Action', 'Action', names('Walk Stop Fall GetUp Carry Call Come'))
show('reason_name', 'Reason', 'Reason', names('OnTheGround AlreadyStanding Busy'))
show('step_name', 'Step', 'Step', names('Approach Prepare Reach Seat Grip Lift Carry Lower LetGo Retreat', Prepare='ready'))
show('why_name', 'Why', 'Why', names('Fell Tipped NoLineUp NotSquare NoSeat NotClear NotLevel NotEven TooSlow NoSetDown OffRack'))
show('grips_name', 'Grips', 'Grips', names('Same Engage Release'))
show('broke_name', 'Broke', 'Broke', names('LeanOut HandOut TiltOut RateOut SlipOut RollOut', LeanOut='lean', HandOut='hand', TiltOut='tilt', RateOut='pitch_rate', SlipOut='slip', RollOut='roll'))
show('robot_name', 'Robot', 'Robot', names('Alpha Bravo'))
show('doing_name', 'Doing', 'Doing', [('Still', 'idle'), ('Afoot(false)', 'walking'), ('Afoot(true)', 'walking+following'), ('Called(false)', 'coming'), ('Called(true)', 'coming+together'), ('Tumbling', 'falling'), ('Floored', 'down'), ('Rising(false)', 'getting_up'), ('Rising(true)', 'getting_up+then_walk'), ('Hauling', 'carrying')])
show('order_name', 'Order', 'Order', [('SayWalk', 'walk'), ('SayStop', 'stop'), ('SayFall', 'fall'), ('SayGetUp(false)', 'get_up'), ('SayGetUp(true)', 'get_up+then_walk'), ('SayCall(false)', 'call'), ('SayCall(true)', 'call+together')])
show('physics_name', 'Physics', 'Physics', names('Landed Steadied Stood WalkEnded Arrived GaveUp Toppled FollowCheck'))
out.append('''fn bit(b: bool) -> u8 {
    if b { 1 } else { 0 }
}

fn yes_no(b: bool) -> &'static str {
    if b { "yes" } else { "no" }
}

#[unconfined]
fn say_verdict(v: Verdict) {
    match v {
        Verdict::Go(to, grips) => println!("go {} {}", step_name(to), grips_name(grips)),
        Verdict::Finish => println!("finish"),
        Verdict::Abort(why) => println!("abort {}", why_name(why)),
    }
}

#[unconfined]
fn say_watch(w: Watch) {
    match w {
        Watch::AllWell => println!("clear"),
        Watch::CallOff(why) => println!("abort {}", why_name(why)),
    }
}

#[unconfined]
fn say_guard(g: Guard) {
    match g {
        Guard::Proceed => println!("clear"),
        Guard::Alarm(why) => println!("abort {}", why_name(why)),
        Guard::Outside(broke) => println!("outside {}", broke_name(broke)),
    }
}
''')
MODES = '[Mode::Idle, Mode::Walking, Mode::Coming, Mode::Falling, Mode::Down, Mode::GettingUp, Mode::Carrying]'
ACTIONS = '[Action::Walk, Action::Stop, Action::Fall, Action::GetUp, Action::Carry, Action::Call, Action::Come]'
out.append('// 49 rows: every mode and action\n#[unconfined]\nfn gate_table() {\n' + loops([('mode', MODES), ('action', ACTIONS)], '''match gate::decide(mode, action) {
            gate::Verdict::Allowed(next) => println!("{} {} -> allowed {}", mode_name(mode), action_name(action), mode_name(next)),
            gate::Verdict::Refused(why) => println!("{} {} -> refused {}", mode_name(mode), action_name(action), reason_name(why)),
        }''') + '}\n')
# ---- the 102 step rows
STEPS = [('watch', 'watch', 'fallen held tipping'), ('approach', 'AtApproach', 'lined_up late'), ('ready', 'AtReady', 'turned hands_low late'), ('reach', 'AtReach', 'in_place late off_line'), ('seat', 'AtSeat', 'seated late hands_off'), ('grip', 'AtGrip', 'closed'),
    ('lift', 'AtLift', 'clear level even steady late'), ('carry', 'AtCarry', 'at_rack late'), ('lower', 'AtLower', 'down unloaded settled late'), ('let_go', 'AtLetGo', 'opened away'), ('retreat', 'AtRetreat', 'back late on_rack')]
body = ''
for word, con, f in STEPS:
    f = f.split(); say = f'say_watch(steps::watch({", ".join(f)}))' if con == 'watch' else f'say_verdict(steps::decide(Now::{con} {{ {", ".join(f)} }}))'
    body += loops([(x, '[false, true]') for x in f], f'print!("{word}{"".join(f" {x}={{}}" for x in f)} -> ", {", ".join(f"bit({x})" for x in f)});\n' + '    ' * (1 + len(f)) + say + ';')
out.append('// 102 rows: every step and combination of its facts\n#[unconfined]\nfn step_table() {\n' + body + '}\n')
# ---- the 3463 raw rows: per field, 0 and the first reading on the far side of each threshold (over: a limit tested with `>`)
over = lambda c: f'steps::{c}.wrapping_add(1)'
at = lambda c: f'steps::{c}'
def feet(p, who): return [(f'{q}_{who}', [at(f'{p}_{n}')]) for q, n in (('fore', 'FORE'), ('side', 'SIDE'), ('yaw', 'YAW'))]
off = lambda w: [(f'off_{w}', [over('REACH_OFF')])]
seat = lambda w: [(f'side_{w}', [at('SEAT_SIDE')]), (f'yaw_{w}', [at('SEAT_SQUARE')])]
liftf = [('clear', [over('LIFT_CLEAR')]), ('tilt', [at('LIFT_TILT')]), ('roll', [at('LIFT_ROLL')]), ('share_a', [at('LIFT_SHARE')]), ('share_b', [at('LIFT_SHARE')])]
lowf = [('up', [at('LOWER_UP')]), ('load', [at('LOWER_LOAD')]), ('bar', [at('LOWER_BAR')]), ('roll', [at('LOWER_ROLL')])]
RAW = [('watch', 'watch_raw', [('down', ['1']), ('grips', ['1']), ('lean_a', [over('TIP_LEAN')]), ('lean_b', [over('TIP_LEAN')])]),
    ('approach', 'InApproach', feet('APPROACH', 'a') + feet('APPROACH', 'b') + [('ticks', [at('APPROACH_LATE')])]), ('ready', 'InReady', [('hands', [at('READY_HANDS')]), ('ticks', [at('READY_TURNED'), at('READY_LATE')])]),
    ('reach', 'InReach', feet('REACH', 'a') + off('a') + feet('REACH', 'b') + off('b') + [('ticks', [at('REACH_LATE')])]), ('seat', 'InSeat', [('hands', [at('SEAT_HANDS')]), ('far', [over('SEAT_FAR')])] + seat('a') + seat('b') + [('ticks', [at('SEAT_MIN'), at('SEAT_LATE')])]),
    ('grip', 'InGrip', [('ticks', [at('GRIP_CLOSED')])]), ('lift_check', 'lift_check', liftf), ('lift', 'InLift', liftf + [('hold', [at('LIFT_HOLD')]), ('ticks', [at('LIFT_LATE')])]),
    ('carry', 'InCarry', [('left', [over('CARRY_LEFT')]), ('bar', [at('CARRY_BAR')]), ('ticks', [at('CARRY_MIN'), at('CARRY_LATE')])]), ('lower_check', 'lower_check', lowf), ('lower', 'InLower', lowf + [('rest', [at('LOWER_REST')]), ('ticks', [at('LOWER_LATE')])]),
    ('let_go', 'InLetGo', [('ticks', [at('LETGO_OPENED'), at('LETGO_AWAY')])]), ('retreat', 'InRetreat', [('ahead_a', [at('RETREAT_AHEAD')]), ('ahead_b', [at('RETREAT_AHEAD')]), ('over', ['1']), ('bar', [at('RETREAT_BAR')]), ('ticks', [at('RETREAT_MIN'), at('RETREAT_LATE')])])]
# lower's fields are asked in the order up, load, bar, roll
calls = []; rows = 0
def raw(word, call, fields, fn, pre='', args=''):
    global rows
    f = [n for n, _ in fields]; n = 1
    for _, v in fields: n *= 1 + len(v)
    rows += n
    body = f'print!("raw {word}{"".join(f" {x}={{}}" for x in f)} -> ", {", ".join(f)});\n' + '    ' * (1 + len(f)) + call + ';'
    out.append(f'#[unconfined]\nfn {fn}({args}) {{\n{pre}' + loops([(x, '[0u32, ' + ', '.join(v) + ']') for x, v in reversed(fields)], body) + '}\n'); calls.append((fn, bool(args)))
for word, con, fields in RAW:
    f = ', '.join(n for n, _ in fields)
    call = f'say_watch(steps::watch_raw({f}))' if con == 'watch_raw' else f'println!("{{}}", yes_no(steps::{con}({f})))' if 'check' in con else f'say_verdict(steps::decide_raw(Reading::{con} {{ {f} }}))'
    raw(word, call, fields, 'raw_' + word)
m = lambda q: f'max.{q}.wrapping_add(1)'
G = [('down', ['1']), ('grips', ['1']), ('lean_a', [m('lean'), over('TIP_LEAN')]), ('lean_b', [m('lean'), over('TIP_LEAN')])] + [(q, [m(q)]) for q in ('hand', 'tilt', 'rate', 'slip')]
for s, roll in (('Lift', []), ('Carry', [over('MON_ROLL_CARRY')]), ('Lower', [])):
    raw('guard_' + s.lower(), f'say_guard(steps::guard_raw(Step::{s}, down, grips, lean_a, lean_b, hand, tilt, rate, slip, roll))', G + [('roll', roll)], 'raw_guard_' + s.lower(), pre=f'    let max = steps::envelope_of(Step::{s});\n')
assert rows == 3463, rows
out.append('// 3463 rows: every side of every threshold\n#[unconfined]\nfn raw_table() {\n' + ''.join(f'    {c}();\n' for c, _ in calls) + '}\n')
D = '[Doing::Still, Doing::Afoot(false), Doing::Afoot(true), Doing::Called(false), Doing::Called(true), Doing::Tumbling, Doing::Floored, Doing::Rising(false), Doing::Rising(true), Doing::Hauling]'
O = '[Order::SayWalk, Order::SayStop, Order::SayFall, Order::SayGetUp(false), Order::SayGetUp(true), Order::SayCall(false), Order::SayCall(true)]'
Ph = '[' + ', '.join('Physics::' + p for p in 'Landed Steadied Stood WalkEnded Arrived GaveUp Toppled FollowCheck'.split()) + ']'
row = lambda h, fmt, args: f'let to = fleet::step(s, {h});\n@println!("{{}} {{}} | {fmt} -> {{}} {{}}", doing_name(alpha), doing_name(bravo), {args}doing_name(to.alpha), doing_name(to.bravo));'
ind = lambda s, d: s.replace('@', '    ' * d)
out.append('// the start, then 3200 rows: 100 states by 32 happenings\n#[unconfined]\nfn fleet_table() {\n    let first = fleet::start();\n    println!("start {} {}", doing_name(first.alpha), doing_name(first.bravo));\n    for alpha in ' + D + ' {\n        for bravo in ' + D + ' {\n            let s = Both { alpha, bravo };\n            for who in [Robot::Alpha, Robot::Bravo] {\n'
    + loops([('order', O)], ind(row('Happening::Said(who, order)', '{} {}', 'robot_name(who), order_name(order), '), 5), 4) + loops([('what', Ph)], ind(row('Happening::Felt(who, what)', '{} {}', 'robot_name(who), physics_name(what), '), 5), 4)
    + '            }\n            ' + ind(row('Happening::CarryAsked', 'carry', ''), 3) + '\n            ' + ind(row('Happening::CarryOver', 'carry_over', ''), 3) + '\n        }\n    }\n}\n')
head = '''//! Prints the four tables that the robots' host program loads, computed by the proved functions of `gate`, `steps` and
//! `fleet`: 49, 102, 3463 and 1 + 3200 lines. Printing itself is not covered by any contract.

#![targets("x86_64-linux")]

use fleet::{Both, Doing, Happening, Order, Physics, Robot};
use gate::{Action, Mode, Reason};
use steps::{Broke, Grips, Guard, Now, Reading, Step, Verdict, Watch, Why};

'''
(H / 'tables/src/main.rt').write_text(head + '\n'.join(out) + '\n#[unconfined]\nfn main() {\n    gate_table();\n    step_table();\n    raw_table();\n    fleet_table();\n}\n')
