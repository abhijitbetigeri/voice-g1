"""Do the ported geometry theorems say what the Lean ones say? Both statements are put in one spelling (variables by position,
numbers as fractions, `a > b` as `b < a`, brackets dropped) and compared piece by piece. What differs is printed, to be read by a person."""
import re, sys, pathlib
from fractions import Fraction as Q
H = pathlib.Path(__file__).resolve().parent.parent; L = H.parent / 'lean/CarryProofs'; A = H / 'geometry/src'
def lean_split(t):
    """binders and the conclusion"""
    out, i = [], 0; t = t.strip()
    while t[i:].lstrip().startswith(('(', '{')):
        i += len(t[i:]) - len(t[i:].lstrip()); d = 0; j = i
        while True:
            d += t[j] in '({⟨'; d -= t[j] in ')}⟩'; j += 1
            if d == 0: break
        out.append(t[i + 1:j - 1]); i = j
    return out, t[i:].lstrip().lstrip(':').strip()
def top_arrows(t):
    parts, d, cur, i = [], 0, '', 0
    while i < len(t):
        c = t[i]; d += c in '(['; d -= c in ')]'
        if c == '→' and d == 0: parts.append(cur); cur = ''
        else: cur += c
        i += 1
    return parts + [cur]
TYPES = r'ℝ|R|ℕ|ℕ → ℝ|ℕ → R|ℕ → Bool|ℕ → Input'
def canon(s, names, lean):
    s = ' ' + re.sub(r'\s+', ' ', s) + ' '
    if lean:
        for _ in range(4): s = re.sub(r'\|([^|]*)\|', r' abs (\1) ', s)
        s = s.replace('Real.arcsin', 'arcsin').replace('Real.pi', 'π').replace('∧', '×').replace(' = ', ' ≡ ').replace(': ℝ)', ')').replace('∨', '⊎').replace('(k : ℝ)', 'k')
        s = re.sub(r'\d+\.\d+', lambda m: f' {Q(m[0])} ', s)
        s = re.sub(r'(?<![\w./])-(?=[\w(]| ?abs)', ' neg ', s); s = re.sub(r'≠ 0', '≡ 0 → ⊥', s)
        s = re.sub(r'\((\d+)\)', r'\1', s)
    else:
        s = s.replace('𝟘', '0').replace('𝟙', '1'); s = re.sub(r'\bnat (\d+)', r'\1', s); s = s.replace('N.', ''); s = re.sub(r'¬ \((.*?)\)', r'\1 → ⊥', s)
    s = re.sub(r'(?<![\w^])(\d+) / (\d+)', lambda m: f' {Q(int(m[1]), int(m[2]))} ', s)
    s = re.sub(r'[()]', ' ', s)
    tok = [names.get(x, x) for x in re.findall(r"[^\s,]+", s)]
    tok = [x for x in tok if x not in (':', 'R', 'ℝ')]
    for op, f in (('>', '<'), ('≥', '≤')):
        if op in tok and '×' not in tok and '→' not in tok: i = tok.index(op); tok = tok[i + 1:] + [f] + tok[:i]
    return ' '.join(tok)
port = '\n'.join(p.read_text() for p in sorted(A.glob('*.antt')) if p.name not in ('Carry.antt',)); same = differ = 0
for f in 'Basic Derived LoadSharing LiftGate Integrator Roll Envelope'.split():
    src = re.sub(r'/-.*?-/', '', (L / f'{f}.lean').read_text(), flags=re.S)
    for name, body in re.findall(r'^theorem (\w+)(.*?):= ?(?:by|\n|fun|⟨|\w)', src, re.M | re.S):
        bs, concl = lean_split(body); n1, h1 = [], []
        for b in bs:
            v, t = b.split(':', 1)
            if re.fullmatch(TYPES, t.strip()): n1 += v.split()
            else: h1.append(t)
        h1 += top_arrows(concl) if '∃' not in concl and '∀' not in concl else [concl]
        m = re.search(rf'^pub {name} :(.*?)(?=^(?:unfolding .*\n)?{name}\b)', port, re.M | re.S); parts = top_arrows(m[1]); n2, h2 = [], []
        for p in parts:
            q = p.strip()
            while True:
                b = re.match(rf'\(([^():]+) : ({TYPES}|[^()]*?)\)\s*', q)
                if not b or not re.fullmatch(TYPES, b[2].strip()): break
                n2 += b[1].split(); q = q[b.end():]
            if q: h2.append(q)
        a = [canon(x, {v: f'v{i}' for i, v in enumerate(n1)}, True) for x in h1]; b = [canon(x, {v: f'v{i}' for i, v in enumerate(n2)}, False) for x in h2]
        if a == b and len(n1) == len(n2): same += 1; continue
        differ += 1; print(f'== {f}.{name}  variables {len(n1)}/{len(n2)}  pieces {len(a)}/{len(b)}')
        for x, y in zip(a + [''] * len(b), b + [''] * len(a)):
            if x != y: print('   lean', x[:330]); print('   antt', y[:330])
print(same, 'the same,', differ, 'to read')
