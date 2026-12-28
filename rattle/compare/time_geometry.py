"""Times both geometry checks on this machine. usage: LEAN_NUM_THREADS=8 python3 compare/time_geometry.py LEAN_DIR GEOMETRY_DIR RUNS lean|rattle"""
import os, shutil, statistics as st, subprocess, sys, tempfile, time
from pathlib import Path
L, G, N = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]); J = os.environ['LEAN_NUM_THREADS']
def t(cmd, cwd, **e):
    a = time.perf_counter(); p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env={**os.environ, **e}); x = time.perf_counter() - a
    assert p.returncode == 0, (cmd, (p.stdout + p.stderr)[-1500:]); return round(x, 2)
def show(what, xs): print(f'{what:<72} median {st.median(xs):7.2f} s  {xs}', flush=True)
print('threads given to each:', J)
def clear():
    b = L / '.lake/build'
    if b.exists(): shutil.rmtree(b)
def comment(f, mark, i): f.write_text(f.read_text() + f'\n{mark} edit {i}\n')
if sys.argv[4] == 'lean':
    clear(); t(['lake', 'build'], L)  # warm-up: Mathlib's files into memory
    xs = []
    for i in range(N): clear(); xs.append(t(['lake', 'build'], L))
    show('Lean: the project from scratch, Mathlib prebuilt', xs)
    show('Lean: nothing changed', [t(['lake', 'build'], L) for i in range(N)])
    f = L / 'CarryProofs/LoadSharing.lean'; keep = f.read_text(); xs = []
    for i in range(N): comment(f, '--', i); xs.append(t(['lake', 'build'], L))
    f.write_text(keep); show('Lean: a comment added to LoadSharing', xs)
    (L / 'Only.lean').write_text('import Mathlib\n'); show('Lean: loading Mathlib and nothing else', [t(['lake', 'env', 'lean', 'Only.lean'], L) for i in range(N)]); (L / 'Only.lean').unlink()
else:
    A = ['antt', 'check', '-j', J]
    with tempfile.TemporaryDirectory() as d:
        g = Path(d) / 'g'; shutil.copytree(G, g); os.symlink(G.parent / 'lib', Path(d) / 'lib', True); e = {'ANTT_CACHE_DIR': d + '/c'}; t(A + ['--no-cache', 'src'], g, **e)
        show('Rattle: everything from scratch, its library included', [t(A + ['--no-cache', 'src'], g, **e) for i in range(N)])
        t(A + ['src'], g, **e); show('Rattle: nothing changed', [t(A + ['src'], g, **e) for i in range(N)])
        f = g / 'src/LoadSharing.antt'; xs = []
        for i in range(N): comment(f, '--', i); xs.append(t(A + ['src'], g, **e))
        show('Rattle: a comment added to LoadSharing', xs)
