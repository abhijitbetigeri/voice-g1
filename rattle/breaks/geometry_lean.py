"""The mistakes of geometry.py, made in the Lean proofs in lean/.
usage, with Lean and Mathlib's prebuilt cache in place: python3 breaks/geometry_lean.py LEAN_DIR OUT.jsonl WORKERS [PART/PARTS [FIRST]]
All files are joined into one behind a single `import Mathlib`, so one run lists the errors of every theorem (lake stops at the first bad file).
Lean keeps each definition twice, over the reals and over the fractions it can run; a change is made in both, as Rattle has only one.
"""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
L = Path(sys.argv[1]).resolve(); S = L / 'CarryProofs'
FILES = 'Constants Derived Basic LoadSharing Integrator LiftGate Roll Envelope Exec ExecCorrect'.split()
R = lambda file, old, new, n=1: (file, re.escape(old), new.replace('\\', r'\\'), n)
LV, RO = '3772926801081835 / 144115188075855872', '5030569068109113 / 144115188075855872'
ARG = 'Complex.arg ((x : ℂ) + (y : ℂ) * Complex.I)'
AT = R('Roll', ':= ' + ARG + '\n', ':= if y = 0 ∧ x < 0 then 0 else ' + ARG + '\n')
consts = [('CLEAR_SLACK', '0.012', '0.015'), ('LEVEL', LV, '0.03'), ('ROLL', RO, '0.07'), ('BEAM_HY', '1.3', '1.4'), ('BEAM_HX', '0.03', '0.07'), ('HOLD_S', '0.6', '0.5'), ('TICK', '0.02', '0.04'), ('BALANCED', '0.08', '0.1'),
  ('BEAM_MASS', '6.0', '7.0'), ('TRIM_MAX', '0.015', '0.02'), ('SEAT_SIDE', '0.012', '0.013'), ('OFF_LINE', '0.05', '0.06'), ('IX_LIMIT', '0.3', '0.4'), ('IY_LIMIT', '0.08', '0.1'), ('IW_LIMIT', '0.2', '0.3'), ('LEAK_OUT', '0.97', '0.98'),
  ('LEAK_DEAD', '0.995', '1.005'), ('VMAX_CARRY', '0.45', '0.5'), ('VMAX', '0.3', '0.4'), ('ENV_TILT_CARRY', '3300.0', '3400.0'), ('ENV_TILT_CARRY', '3300.0', '3200.0'), ('MEASURED_ACC_WALK', '6071.0', '6072.0'),
  ('MEASURED_MID_CARRY', '441.0', '442.0'), ('RACK_TOP', '0.83', '0.84'), ('MIN_LOAD', '1.0', '0.5'), ('GRIP_K_Z', '2500.0', '2600.0')]
jobs = [('no change', [])] + [(f'{n}: {a} -> {b}', [('Constants', rf'(?m)^(def {n} : [ℝℚ] := ){re.escape(a)}$', rf'\g<1>{b}', 2)]) for n, a, b in consts] + [
  ('clip forgets its upper limit', [R('Basic', ':= min (max x lo) hi', ':= max x lo'), R('Exec', ':= min (max x lo) hi', ':= max x lo')]),
  ('the integral grows outside the band', [R('Integrator', 'then i * kOut\n', 'then i + e\n'), R('Exec', 'then i * LEAK_OUT\n', 'then i + e\n')]),
  ('a reset sets the error, not 0', [R('Integrator', 'if (inp n).reset then 0\n', 'if (inp n).reset then (inp n).e\n')]),
  ('the trim is not clamped', [R('LoadSharing', 'then clip (shift + gain * err * dt) (-trimMax) trimMax else', 'then shift + gain * err * dt else'), R('Exec', 'then clip (shift + BALANCE_GAIN * err * dt) (-TRIM_MAX) TRIM_MAX\n', 'then shift + BALANCE_GAIN * err * dt\n')]),
  ('a failed tick does not reset the hold', [R(f, ' := if ok then good + dt else 0', ' := if ok then good + dt else good') for f in ('LiftGate', 'Exec')]),
  ('no least load for a share', [R(f, ' := if MIN_LOAD < T then L / T else 0', ' := L / T') for f in ('LiftGate', 'Exec')]),
  ('the roll test forgets the sign', [R('LiftGate', '|tilt| < LEVEL ∧ |roll| < ROLL\n\n/-- `carry_math.share_ok', '|tilt| < LEVEL ∧ roll < ROLL\n\n/-- `carry_math.share_ok'), R('Exec', 'decide (|roll| < ROLL)', 'decide (roll < ROLL)')]),
  ('atan2 is 0 on the negative axis', [AT]),
  ('atan2 is 0 on the negative axis, and the one proof that opens atan2 is adapted', [AT, R('Roll', '  unfold atan2\n', '  unfold atan2\n  split_ifs with hc\n  · simp [hc.1]\n')]),
  ('π one unit lower in its 20th digit', [R('Derived', '314159265358979323847', '314159265358979323846', 2)])]
def join(edits):
    src = {f: (S / f'{f}.lean').read_text() for f in FILES}
    for f, pat, new, n in edits:
        src[f], k = re.subn(pat, new, src[f]); assert k == n, (f, pat, k, n)
    out = 'import Mathlib\n'
    for f in FILES:
        t = re.sub(r'(?m)^import .*$', '', src[f]); out += t + ('\nend\n' if f not in ('Constants', 'Exec', 'ExecCorrect') else '\n')
    return out
def run(k):
    what, edits = jobs[k]; text = join(edits); f = L / f'Joined{k}.lean'; f.write_text(text)
    p = subprocess.run(['lake', 'env', 'lean', f.name], cwd=L, capture_output=True, text=True, timeout=1500); o = p.stdout + p.stderr; f.unlink()
    lines = text.splitlines(); names = set()
    for n in re.findall(r'(?m)^Joined\d+\.lean:(\d+):\d+: error', o):
        names.add(next((m[1] for i in range(int(n) - 1, -1, -1) if (m := re.match(r'(?:theorem|def|structure) (\w+)', lines[i]))), '?'))
    return {'change': what, 'verdict': 'accepted' if p.returncode == 0 else 'rejected', 'theorems': sorted(names), 'code': p.returncode, 'tail': '' if names else o[-300:]}
if __name__ == '__main__':
    for k in range(len(jobs)): join(jobs[k][1])
    with open(sys.argv[2], 'w') as f:
        def put(r): f.write(json.dumps(r, ensure_ascii=False) + '\n'); f.flush(); print(r['verdict'], '|', r['change'], '|', ', '.join(r['theorems']) or r['tail'], flush=True); return r
        if put(run(0))['verdict'] != 'accepted': sys.exit('the unchanged files must pass first')
        a, b = map(int, (sys.argv[4] if len(sys.argv) > 4 else '0/1').split('/'))
        with ThreadPoolExecutor(int(sys.argv[3])) as ex:
            for r in ex.map(run, range((int(sys.argv[5]) if len(sys.argv) > 5 else 1) + a, len(jobs), b)): put(r)
