"""Can the geometry's theorems fail? Each change is made in a scratch copy of geometry/ and the whole of it is checked.
usage: python3 breaks/geometry.py OUT.jsonl WORKERS [regex on the change]"""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
G = Path(__file__).resolve().parent.parent / 'geometry'
C = lambda name, old, new: ('Constants.antt', f'{name} = {old}\n', f'{name} = {new}\n', f'{name}: {old} -> {new}')
jobs = [C('CLEAR_SLACK', 'nat 3 / nat 250', 'nat 15 / nat 1000'), C('LEVEL', 'nat 3772926801081835 / nat 144115188075855872', 'nat 3 / nat 100'), C('ROLL', 'nat 5030569068109113 / nat 144115188075855872', 'nat 7 / nat 100'),
  C('BEAM_HY', 'nat 13 / nat 10', 'nat 14 / nat 10'), C('BEAM_HX', 'nat 3 / nat 100', 'nat 7 / nat 100'), C('HOLD_S', 'nat 3 / nat 5', 'nat 1 / nat 2'), C('TICK', 'nat 1 / nat 50', 'nat 1 / nat 25'), C('BALANCED', 'nat 2 / nat 25', 'nat 1 / nat 10'),
  C('BEAM_MASS', 'nat 6 / nat 1', 'nat 7 / nat 1'), C('TRIM_MAX', 'nat 3 / nat 200', 'nat 1 / nat 50'), C('SEAT_SIDE', 'nat 3 / nat 250', 'nat 13 / nat 1000'), C('OFF_LINE', 'nat 1 / nat 20', 'nat 6 / nat 100'), C('IX_LIMIT', 'nat 3 / nat 10', 'nat 2 / nat 5'),
  C('IY_LIMIT', 'nat 2 / nat 25', 'nat 1 / nat 10'), C('IW_LIMIT', 'nat 1 / nat 5', 'nat 3 / nat 10'), C('LEAK_OUT', 'nat 97 / nat 100', 'nat 98 / nat 100'), C('LEAK_DEAD', 'nat 199 / nat 200', 'nat 201 / nat 200'), C('VMAX_CARRY', 'nat 9 / nat 20', 'nat 1 / nat 2'), C('VMAX', 'nat 3 / nat 10', 'nat 2 / nat 5'),
  C('ENV_TILT_CARRY', 'nat 3300 / nat 1', 'nat 3400 / nat 1'), C('ENV_TILT_CARRY', 'nat 3300 / nat 1', 'nat 3200 / nat 1'), C('MEASURED_ACC_WALK', 'nat 6071 / nat 1', 'nat 6072 / nat 1'), C('MEASURED_MID_CARRY', 'nat 441 / nat 1', 'nat 442 / nat 1'), C('RACK_TOP', 'nat 83 / nat 100', 'nat 84 / nat 100'),
  C('MIN_LOAD', 'nat 1 / nat 1', 'nat 1 / nat 2'), C('GRIP_K_Z', 'nat 2500 / nat 1', 'nat 2600 / nat 1'),
  ('Basic.antt', 'clip x lo hi = min (max x lo) hi', 'clip x lo hi = max x lo', 'clip forgets its upper limit'), ('Basic.antt', 'abs x = pick (decide_lt x 𝟘) (neg x) x', 'abs x = x', '|x| is x'),
  ('Integrator.antt', '(i * kOut)\n', '(i + e)\n', 'the integral grows outside the band'), ('Integrator.antt', 'tick kOut kDead step limit before x true = 𝟘', 'tick kOut kDead step limit before x true = x.e', 'a reset sets the error, not 0'),
  ('LoadSharing.antt', '(clip (shift + gain * err * dt) (neg trimMax) trimMax) shift', '(shift + gain * err * dt) shift', 'the trim is not clamped'),
  ('LiftGate.antt', 'goodStep good false dt = 𝟘', 'goodStep good false dt = good', 'a failed tick does not reset the hold'), ('LiftGate.antt', 'share a t = pick (decide_lt MIN_LOAD t) (a / t) 𝟘', 'share a t = a / t', 'no least load for a share'),
  ('LiftGate.antt', 'levelOk tilt roll = (abs tilt < LEVEL) × (abs roll < ROLL)', 'levelOk tilt roll = (abs tilt < LEVEL) × (roll < ROLL)', 'the roll test forgets the sign'),
  ('Reals.antt', 'atan2_at y x (no _) (yes _) = π', 'atan2_at y x (no _) (yes _) = 𝟘', 'atan2 is 0 on the negative axis'), ('Angles.antt', 'nat 314159265358979323847', 'nat 314159265358979323846', 'π one unit lower in its 20th digit')]
def run(job):
    file, old, new, what = job
    with tempfile.TemporaryDirectory() as t:
        t = Path(t) / 'g'; shutil.copytree(G, t); os.symlink(G.parent / 'lib', t.parent / 'lib', True); f = t / 'src' / file; s = f.read_text(); assert s.count(old) == 1, (what, s.count(old)); f.write_text(s.replace(old, new))
        p = subprocess.run(['antt', 'check', '-j', '1', 'src'], cwd=t, capture_output=True, text=True, timeout=300, env={**os.environ, 'ANTT_CACHE_DIR': str(Path(t).parent / 'c')}); o = p.stdout + p.stderr
    names = sorted({n for n in re.findall(r"in `([^`]+)`(?:\)|:)", '\n'.join(l for l in o.splitlines() if re.search(r'antt:\d+:\d+: (?!note|warning)', l) and 'Depends' not in l))} - {'m' + str(i) for i in range(999)})
    return {'change': what, 'verdict': 'accepted' if p.returncode == 0 else 'rejected', 'theorems': names, 'code': p.returncode, 'tail': '' if names else o[-300:]}
if __name__ == '__main__':
    jobs = [j for j in jobs if re.search(sys.argv[3] if len(sys.argv) > 3 else '', j[3])]
    with open(sys.argv[1], 'w') as f, ThreadPoolExecutor(int(sys.argv[2])) as ex:
        for r in ex.map(run, jobs): f.write(json.dumps(r, ensure_ascii=False) + '\n'); f.flush(); print(r['verdict'], '|', r['change'], '|', ', '.join(r['theorems'])[:230] or r['tail'])
