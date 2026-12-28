"""geometry/src/Match.antt: the definitions, run on fractions, against the project's own sim/carry_math.py on the same inputs.
A number must be within 1e-13 (or 1e-13 of its size) of the float the Python gives, a yes or no the same: the tolerance and the
reading of inputs (0.006 is 6/1000, not the float next to it) of tests/test_model_match.py. Each claim is computed by antt; the Python runs here, in the sandbox. usage: gen_match.py carry_math.py N"""
import importlib.util, math, pathlib, random, sys
from fractions import Fraction as Q
spec = importlib.util.spec_from_file_location('cm', sys.argv[1]); cm = importlib.util.module_from_spec(spec); spec.loader.exec_module(cm)
rng = random.Random(20261226); N = int(sys.argv[2])
def q(x, exact=False): x = Q(repr(float(x))) if isinstance(x, float) and not exact else Q(x); s = f'(Q.nat {abs(x.numerator)} Q./ Q.nat {x.denominator})'; return s if x >= 0 else f'(Q.neg {s})'
def near(c, w): return rng.choice([c, -c, c * (1 + 1e-9), c * (1 - 1e-9), rng.uniform(-w, w), rng.uniform(-w, w)])
nums = {
  'codeIntegrateℚ': (cm.integrate, lambda: (rng.uniform(-.3, .3), near(rng.choice([.08, .015]), .3), .08, .015, .3)),
  'integrateForward': (cm.integrate_forward, lambda: (rng.uniform(-.3, .3), near(.015, .2), rng.choice([.08, .2]))),
  'integrateLateral': (cm.integrate_lateral, lambda: (rng.uniform(-.08, .08), near(.006, .1))),
  'integrateYaw': (cm.integrate_yaw, lambda: (rng.uniform(-.2, .2), near(.02, .5))),
  'cmdForwardℚ': (cm.forward_cmd, lambda: (rng.uniform(0, .4), rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.choice([.2, .3, .45]))),
  'cmdLateralℚ': (cm.lateral_cmd, lambda: (rng.uniform(-.2, .2), rng.uniform(-.08, .08), .2, rng.uniform(-.1, .1))),
  'cmdYawℚ': (cm.yaw_cmd, lambda: (rng.uniform(-.5, .5), rng.uniform(-.2, .2), .6)),
  'codeShiftStepℚ': (cm.shift_step, lambda: (rng.uniform(-.015, .015), near(.01, .5), .02)),
  'shareℚ': (cm.share, lambda: (rng.uniform(0, 60), rng.choice([1.0, 1.0000001, .5, rng.uniform(1, 80)])))}
tests = {
  'clearOkℚ': (cm.is_clear, lambda: (rng.choice([.0379, .0381, rng.uniform(0, .1)]),)),
  'levelOkℚ': (cm.is_level, lambda: (near(cm.LEVEL, .05), near(cm.ROLL, .06))),
  'shareOkℚ': (cm.share_ok, lambda: (rng.choice([.4199, .4201, .5799, .5801, rng.uniform(0, 1)]),)),
  'steadyOkℚ': (cm.is_steady, lambda: (rng.choice([.6, .5999999, rng.uniform(0, 1)]),))}
out = ['-- Written by gen_match.py: the definitions run on fractions, against the Python that runs in the simulator.', 'use reals.Rational.Rat as Q', 'from reals.Rational.Rat use ℚ',
       'from std.Bool use Bool, false, true', 'from std.Path use refl, ◌≡◌', 'from geometry.Fractions use', '    ' + ', '.join(sorted([n for n in [*nums, *tests] if not n.startswith(('code', 'cmd'))])),
       'from geometry.FractionField use decide_leℚ, decide_ltℚ, ℚ_F, ℚ_O', 'from geometry.Integrator ℚ_F ℚ_O decide_ltℚ use', '    cmdForward as cmdForwardℚ, cmdLateral as cmdLateralℚ, cmdYaw as cmdYawℚ, codeIntegrate as codeIntegrateℚ',
       'from geometry.LoadSharing ℚ_F ℚ_O decide_ltℚ use codeShiftStep as codeShiftStepℚ', 'use geometry.Basic', 'use geometry.Fractions', 'use geometry.Integrator', 'use geometry.LoadSharing', '',
       'within : (a b t : ℚ) → Bool', 'within a b t = Q.leb (Q.◌-◌ a b) t && Q.leb (Q.◌-◌ b a) t', '']
U = 'unfolding within Q.computes decide_leℚ decide_ltℚ Basic.pick Basic.min Basic.max Basic.abs Basic.clip Integrator.integrate Integrator.codeIntegrate Integrator.cmdForward Integrator.cmdLateral Integrator.cmdYaw LoadSharing.shiftStep LoadSharing.codeShiftStep Fractions.shareℚ Fractions.integrateForward Fractions.integrateLateral Fractions.integrateYaw Fractions.clearOkℚ Fractions.levelOkℚ Fractions.shareOkℚ Fractions.steadyOkℚ decide'
out[3] = 'from std.Bool use Bool, decide, false, true, ◌&&◌'; k = 0; seen = {}
for name, (f, gen) in {**nums, **tests}.items():
    for _ in range(N):
        a = gen(); v = f(*a); k += 1; args = ' '.join(q(x, name == 'levelOkℚ') for x in a)  # LEVEL and ROLL are the floats themselves
        if name in nums: out += [f'm{k} : within ({name} {args}) {q(v)} {q(Q(max(1, abs(v))) / 10 ** 13)} ≡ true']
        else: out += [f'm{k} : {name} {args} ≡ {str(v).lower()}']; seen.setdefault(name, set()).add(v)
        out += [U, f'm{k} = refl', '']
assert all(len(s) == 2 for s in seen.values()), seen
pathlib.Path(sys.argv[3] if len(sys.argv) > 3 else 'Match.antt').write_text('\n'.join(out)); print(k, 'claims')
