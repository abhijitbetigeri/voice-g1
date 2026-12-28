"""Can each ported law fail? Two kinds of deliberate damage to the crates, each proved in a scratch copy.
  bodies      every function that carries laws gets a wrong body (always the same answer, or nothing changes); round i uses its i-th wrong body
  thresholds  each of the 59 thresholds one unit lower and one unit higher (the specs use the same constant, so only the laws' own numbers can object)
usage: python3 breaks/laws.py OUT.jsonl WORKERS [bodies|thresholds]     (ONLY=regex on 'NAME newvalue' picks thresholds)"""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
F = Path(__file__).resolve().parent.parent
STEP = 'Approach Prepare Reach Seat Grip Lift Carry Lower LetGo Retreat'.split(); WHY = 'Fell Tipped NoLineUp NotSquare NoSeat NotClear NotLevel NotEven TooSlow NoSetDown OffRack'.split()
V = [f'Verdict::Go(Step::{s}, Grips::{g})' for g in ('Same', 'Engage', 'Release') for s in STEP] + ['Verdict::Finish'] + [f'Verdict::Abort(Why::{w})' for w in WHY]
W = ['Watch::AllWell', 'Watch::CallOff(Why::Fell)', 'Watch::CallOff(Why::Tipped)', 'Watch::CallOff(Why::OffRack)']
G = ['Guard::Proceed', 'Guard::Alarm(Why::Fell)', 'Guard::Alarm(Why::Tipped)', 'Guard::Outside(Broke::LeanOut)', 'Guard::Outside(Broke::HandOut)', 'Guard::Outside(Broke::RollOut)']
D = ['Still', 'Afoot(false)', 'Afoot(true)', 'Called(false)', 'Called(true)', 'Tumbling', 'Floored', 'Rising(false)', 'Rising(true)', 'Hauling']
M = 'Idle Walking Coming Falling Down GettingUp Carrying'.split()
L = lambda n: 'Limits { ' + ', '.join(f'{q}: {n}' for q in 'lean hand tilt rate slip'.split()) + ' }'
two = lambda a, b: f'Both {{ alpha: Doing::{a}, bravo: Doing::{b} }}'
WRONG = {('steps', 'watch'): W, ('steps', 'decide'): V, ('steps', 'decide_raw'): V, ('steps', 'tick'): ['State::Over(true)', 'State::On(Step::Lift, true)', 'st'], ('steps', 'run'): ['State::Over(true)', 'State::On(Step::Approach, true)'],
    ('steps', 'facts_of'): ['Now::AtGrip { closed: true }', 'Now::AtCarry { at_rack: true, late: false }'], ('steps', 'lift_check'): ['true', 'false'], ('steps', 'lower_check'): ['true', 'false'], ('steps', 'watch_raw'): W,
    ('steps', 'monitored'): ['true', 'false'], ('steps', 'watches_roll'): ['true', 'false'], ('steps', 'envelope_of'): [L(0), L(5000)], ('steps', 'guard_raw'): G,
    ('gate', 'decide'): [f'Verdict::Allowed(Mode::{m})' for m in M] + [f'Verdict::Refused(Reason::{r})' for r in ('OnTheGround', 'AlreadyStanding', 'Busy')],
    ('fleet', 'step'): ['s'] + [two(a, b) for a, b in zip(D, D[3:] + D[:3])] + [two(a, a) for a in D], ('fleet', 'run'): ['s', two('Hauling', 'Still'), two('Still', 'Hauling')]}

def rebody(s, fn, body):
    i = s.index(f'pub fn {fn}('); j = s.index('\n{\n', i); k = s.index('\n}\n', j); return s[:j] + '\n{\n    ' + body + s[k:]
def prove(crate, edit):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for c in ('gate', crate): shutil.copytree(F / c, t / c, ignore=shutil.ignore_patterns('target', 'out.txt'), dirs_exist_ok=True)
        f = t / crate / 'src/lib.rt'; old = f.read_text(); new = edit(old); assert new != old; f.write_text(new)
        p = subprocess.run(['cargo-rattle', 'prove', '--no-values', '--no-unfold', '-j', '1'], cwd=t / crate, capture_output=True, text=True, timeout=400); o = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout + p.stderr)
    if p.returncode == 0 and 'Proved' in o: return 'accepted', []
    bad = sorted(set(re.findall(r'goal returns-clause-(\w+),', o))); return ('rejected', bad) if bad else ('ERROR ' + o[:500], [])
def bodies(job):
    crate, i = job; todo = [(fn, w[i]) for (c, fn), w in WRONG.items() if c == crate and i < len(w)]
    def edit(s):
        for fn, b in todo: s = rebody(s, fn, b)
        return s
    v, bad = prove(crate, edit); return {'kind': 'bodies', 'crate': crate, 'change': [f'{a}: {b}' for a, b in todo], 'verdict': v, 'laws': bad}
def threshold(job):
    name, old, new = job; v, bad = prove('steps', lambda s: s.replace(f'pub const {name}: u32 = {old};', f'pub const {name}: u32 = {new};')); return {'kind': 'threshold', 'change': f'{name} {old} -> {new}', 'verdict': v, 'laws': bad}
if __name__ == '__main__':
    only = sys.argv[3] if len(sys.argv) > 3 else ''; jobs = []
    if only != 'thresholds': jobs += [(bodies, (c, i)) for c in ('gate', 'steps', 'fleet') for i in range(max(len(w) for (k, _), w in WRONG.items() if k == c))]
    if only != 'bodies': jobs += [(threshold, (n, int(x), int(x) + d)) for n, x in re.findall(r'^pub const (\w+): u32 = (\d+);', (F / 'steps/src/lib.rt').read_text(), re.M) for d in (-1, 1) if int(x) + d < 2 ** 32 and re.search(os.environ.get('ONLY', ''), f'{n} {int(x) + d}')]
    laws = {n for c in ('gate', 'steps', 'fleet') for n in re.findall(r'ensures (\w+) \{', (F / c / 'src/lib.rt').read_text())} - {'is'}; hit = set()
    with open(sys.argv[1], 'w') as f, ThreadPoolExecutor(int(sys.argv[2])) as ex:
        for r in ex.map(lambda j: j[0](j[1]), jobs): f.write(json.dumps(r) + '\n'); f.flush(); hit |= set(r['laws'])
    print(len(jobs), 'runs; laws tripped:', len(hit & laws), 'of', len(laws)); print('never tripped:', sorted(laws - hit))
