"""geometry/src/ConstantCasts.antt: each of the 52 constants is the same number among the fractions and the reals."""
import pathlib, re
S = pathlib.Path(__file__).resolve().parent.parent / 'geometry/src'
rows = re.findall(r'^(\w+) = nat (\d+) / nat (\d+)$', (S / 'Constants.antt').read_text(), re.M); assert len(rows) == 52
out = ['-- Written by gen_casts.py. Each constant, as a fraction the code computes with, is the real number the theorems are about.',
       'from reals.Dedekind use ℝ', 'from reals.Dedekind.Real use ℝ_field', 'from reals.Field.CompleteField use rat', 'from std.Path use ◌≡◌',
       'from geometry.FractionField use frac-cast, ℚ_F', 'from geometry.RealField use ℝ_F', 'use geometry.Constants', '']
for n, p, m in rows: out += [f'pub {n}_cast : rat {{R = ℝ}} (Constants.{n} ℚ_F) ≡ Constants.{n} ℝ_F', f'{n}_cast = frac-cast {p} {m}', '']
(S / 'ConstantCasts.antt').write_text('\n'.join(out)); print(len(rows))
