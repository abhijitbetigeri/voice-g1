"""geometry/src/Cosine.antt: the cosine is positive just below π/2 and negative just above it, each to 21 digits.
Every line it writes is a claim that antt proves; the numbers are only where to round."""
import math, pathlib
from fractions import Fraction as Q
TOP = 28; D = 10 ** 34
points = {'low': (157079632679489661923, 10 ** 20), 'high': (314159265358979323847, 2 * 10 ** 20)}
sign = lambda k: (1, 0, -1, 0)[k % 4]
num = lambda n: (f'whole {n}' if n >= 0 else f'neg (whole {-n})') + ' / D'
out = ['-- Written by gen_cosine.py. The cosine just below and just above π/2, by 28 terms of its series, each step rounded outward.',
'from geometry.RealField use L, below-self',
'from reals.Analysis.Series use divided, divided-suc, divided-zero, next, partial, partial-suc, partial-zero',
'from reals.Analysis.Trig use cos, cos_remainder, wave, wave-one, wave-zero, wave_step',
'from reals.Dedekind use ℝ', 'from reals.Dedekind.Real use ℝ_archimedean, ℝ_complete, ℝ_field',
'from reals.Field.CompleteField use neg, rat, whole, 𝟘, 𝟙, ◌*◌, ◌<◌, In',
'from reals_classical.Classical use ◌⁻¹',
'from solver.Linarith use found, linarith, over, ◌&◌', 'from solver.Ring use atoms', 'from std.Path use ap, ◌≡◌', '',
'infixl 70 ◌/◌', 'abbrev ◌/◌ : ℝ → ℝ → ℝ', 'x / y = x * y ⁻¹', '',
'abbrev D : ℝ', f'D = whole {D}', '', '-- the signs of the series', 'wave0 : rat {R = ℝ} (wave 0) ≡ 𝟘', 'wave0 = wave-zero', '', 'wave1 : rat {R = ℝ} (wave 1) ≡ 𝟙', 'wave1 = wave-one', '']
for k in range(2, TOP + 1):
    v = {1: '𝟙', 0: '𝟘', -1: 'neg 𝟙'}[sign(k - 1)]
    out += [f'wave{k} : rat {{R = ℝ}} (wave {k}) ≡ {v}', f'wave{k} = linarith (over L & wave_step {{R = ℝ}} {k - 2} & wave{k - 2}) (reify atoms) found tt', '']
for name, (a, b) in points.items():
    x = Q(a, b); lo = hi = Q(1); slo = shi = Q(0)
    out += [f'abbrev pub {name} : ℝ', f'{name} = whole {a} / whole {b}', '',
            f'{name}-t0 : In (𝟙) (𝟙) (divided 0 {name})', f'{name}-t0 =', f'    (linarith (over L & divided-zero {name}) (reify atoms) found tt,', f'      linarith (over L & divided-zero {name}) (reify atoms) found tt)', '',
            f'{name}-s0 : In (𝟘) (𝟘) (partial (next wave) 0 {name})', f'{name}-s0 =', f'    (linarith (over L & partial-zero (next wave) {name}) (reify atoms) found tt,', f'      linarith (over L & partial-zero (next wave) {name}) (reify atoms) found tt)', '']
    for k in range(1, TOP + 1):
        s = sign(k - 1); ends = (slo + lo, shi + hi) if s == 1 else (slo - hi, shi - lo) if s == -1 else (slo, shi)
        slo, shi = Q(math.floor(ends[0] * D), D), Q(math.ceil(ends[1] * D), D)
        lo, hi = Q(math.floor(x * lo / k * D), D), Q(math.ceil(x * hi / k * D), D)
        n = lambda q: num(int(q * D))
        f = f'over L & divided-suc {k - 1} {name} & {name}-t{k - 1}.'
        g = f'over L & partial-suc (next wave) {k - 1} {name} & ap (◌* divided {k - 1} {name}) wave{k} & {name}-s{k - 1}.0 & {name}-s{k - 1}.1 & {name}-t{k - 1}.0 & {name}-t{k - 1}.1'
        out += [f'{name}-t{k} : In ({n(lo)}) ({n(hi)}) (divided {k} {name})', f'{name}-t{k} =', f'    (linarith ({f}0) (reify atoms) found tt,', f'      linarith ({f}1) (reify atoms) found tt)', '',
                f'{name}-s{k} : In ({n(slo)}) ({n(shi)}) (partial (next wave) {k} {name})', f'{name}-s{k} =', f'    (linarith ({g}) (reify atoms) found tt,', f'      linarith ({g}) (reify atoms) found tt)', '']
    r = f'cos_remainder {TOP} {name} {name} (below-self {name} (linarith (over L) (reify atoms) found tt)) (linarith (over L) (reify atoms) found tt)'
    pos = name == 'low'
    if pos: assert slo - 2 * hi > 0
    else: assert shi + 2 * hi < 0
    out += [f'pub cos-{name} : ' + (f'𝟘 < cos {name}' if pos else f'cos {name} < 𝟘'), f'cos-{name} =', f'    linarith (over L & ({r}).{0 if pos else 1} & {name}-s{TOP}.{0 if pos else 1} & {name}-t{TOP}.1) (reify atoms) found tt', '']
(pathlib.Path(__file__).resolve().parent.parent / 'geometry/src/Cosine.antt').write_text('\n'.join(out))
