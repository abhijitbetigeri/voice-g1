"""geometry/src/Constants.antt from the project's own lean/CarryProofs/Constants.lean: the 52 constants as exact fractions."""
import pathlib, re
from fractions import Fraction
here = pathlib.Path(__file__).resolve().parent.parent
lean = (here.parent / 'lean/CarryProofs/Constants.lean').read_text()
rows = re.findall(r'^def (\w+) : ℝ := (.+)$', lean, re.M)
assert len(rows) == 52, len(rows)
out = ['-- Written by gen_constants.py from lean/CarryProofs/Constants.lean, which the project generates from its Python. Do not edit.',
       'from solver.Algebra use Field', 'mod Constants {ℓ} {R : Type ℓ} (F : Field R) where', '',
       'infixl 70 ◌/◌', 'open F use ◌/◌, ring.semiring.nat', '']
for name, value in rows:
    q = Fraction(value.replace(' ', ''))
    out += [f'abbrev pub {name} : R', f'{name} = nat {q.numerator} / nat {q.denominator}']
(here / 'geometry/src/Constants.antt').write_text('\n'.join(out) + '\n')
print(len(rows), 'constants')
