"""Every single-entry mistake in the gate's table, tried in Bend, Lean and Rattle.
The table has 16 entries as written (7 on the feet, 7 on the ground, 2 in motion); each is replaced by every other verdict.
An independent oracle (the 15 laws restated in Python) says which mistakes really break a law.
usage: python3 compare/mutate.py OUT.jsonl [workers]"""
import json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
M = "Idle Walking Coming Falling Down GettingUp Carrying".split(); A = "Walk Stop Fall GetUp Carry Call Come".split(); R = "OnTheGround AlreadyStanding Busy".split()
FEET = M[:3]; snake = lambda s: re.sub(r"(?<!^)(?=[A-Z])", "_", s).lower()
al, no = (lambda m: ("A", m)), (lambda r: ("R", r))
BASE = {("feet", "Walk"): al("Walking"), ("feet", "Stop"): al("Idle"), ("feet", "Fall"): al("Falling"), ("feet", "GetUp"): no("AlreadyStanding"), ("feet", "Carry"): al("Carrying"), ("feet", "Call"): al("here"), ("feet", "Come"): al("Coming"),
        **{("ground", a): no("OnTheGround") for a in A}, ("ground", "GetUp"): al("GettingUp"), ("ground", "Call"): al("Down"), ("motion", "Call"): al("here"), ("motion", "_"): no("Busy")}

def table(b):
    t = {}
    for m in M:
        g = "feet" if m in FEET else "ground" if m == "Down" else "motion"
        for a in A:
            v = b.get((g, a)) or b[(g, "_")]; t[m, a] = al(m) if v == al("here") else v
    return t
def broken(b):
    t = table(b); ok = lambda m, a: t[m, a][0] == "A"; nxt = lambda m, a: t[m, a][1] if ok(m, a) else m; rest = [a for a in A if a != "Call"]
    laws = {"down_never_walks": t["Down", "Walk"] == no("OnTheGround"), "get_up_needs_down": all(m == "Down" or not ok(m, "GetUp") for m in M), "down_stays_down_until_get_up": all(nxt("Down", a) == "Down" for a in A if a != "GetUp"),
        "fallen_robot_cannot_be_summoned": not ok("Down", "Come"), "falling_is_uninterruptible": not any(ok("Falling", a) for a in rest), "getting_up_is_uninterruptible": not any(ok("GettingUp", a) for a in rest),
        "call_always_works": all(t[m, "Call"] == al(m) for m in M), "down_can_get_up": t["Down", "GetUp"] == al("GettingUp"), "on_feet_walks": all(t[m, "Walk"] == al("Walking") for m in FEET), "on_feet_stops": all(t[m, "Stop"] == al("Idle") for m in FEET), "on_feet_falls": all(t[m, "Fall"] == al("Falling") for m in FEET),
        "on_feet_comes": all(t[m, "Come"] == al("Coming") for m in FEET), "down_cannot_carry": t["Down", "Carry"] == no("OnTheGround"), "carrying_is_uninterruptible": not any(ok("Carrying", a) for a in rest), "on_feet_carries": all(t[m, "Carry"] == al("Carrying") for m in FEET)}
    return sorted(k for k, v in laws.items() if not v)

def swap(text, start, end, old, new):
    i = text.index(start); j = text.index(end, i + len(start)); part = text[i:j]; assert part.count(old) == 1, (start, old, part.count(old)); return text[:i] + part.replace(old, new) + text[j:]
say = {"bend": lambda v: ("here" if v[1] == "here" else v[1] + "{}", "Allowed{%s}")[::-1] if v[0] == "A" else ("Refused{%s}", v[1] + "{}")}
def bend(v): return "Allowed{%s}" % ("here" if v[1] == "here" else v[1] + "{}") if v[0] == "A" else "Refused{%s{}}" % v[1]
def lean(v): return ".allowed " + ("here" if v[1] == "here" else "." + snake(v[1])) if v[0] == "A" else ".refused ." + snake(v[1])
def ratl(v): return "Verdict::Allowed(%s)" % ("mode" if v[1] == "here" else "Mode::" + v[1]) if v[0] == "A" else "Verdict::Refused(Reason::%s)" % v[1]
def run(cmd, cwd): p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300); return p.returncode, re.sub(r"\x1b\[[0-9;]*m", "", p.stdout + p.stderr)

def try_bend(d, g, a, v):
    shutil.copytree(HERE / "bend", d / "b"); f = d / "b/gate/gate.bend"; s = f.read_text(); fn, end = {"feet": ("def on_feet(", "\ndef on_ground("), "ground": ("def on_ground(", "\n# Mid-fall"), "motion": ("def in_motion(", "\ndef decide(")}[g]; pat = "_" if a == "_" else a + "{}"
    f.write_text(swap(s, fn, end, f"    case {pat}:\n      {bend(BASE[g, a])}\n", f"    case {pat}:\n      {bend(v)}\n")); c, o = run(["bend", "PROOF.bend"], d / "b")
    if c == 0 and "ALL PROOFS CHECK" in o: return "accepted", []
    m = re.findall(r"^Location: Laws\.(\w+)", o, re.M); return ("rejected", m) if "SOME PROOFS FAIL" in o and m else ("ERROR " + o[:300], [])
def try_lean(d, g, a, v):
    s = (HERE / "lean/Gate.lean").read_text(); fn, end = {"feet": ("def on_feet ", "\ndef on_ground "), "ground": ("def on_ground ", "\ndef in_motion "), "motion": ("def in_motion ", "\ndef decision ")}[g]; pat = "_" if a == "_" else "." + snake(a)
    s = swap(s, fn, end, f"  | {pat} => {lean(BASE[g, a])}\n", f"  | {pat} => {lean(v)}\n"); (d / "Gate.lean").write_text(s); c, o = run(["lean", "Gate.lean"], d)
    if c == 0: return "accepted", []
    L = s.splitlines(); m = {re.match(r"theorem (\w+)", L[int(n) - 1]) for n in re.findall(r"Gate\.lean:(\d+):\d+: error", o)}; return ("rejected", sorted(x[1] for x in m)) if m and None not in m else ("ERROR " + o[:300], [])
def try_rattle(d, g, a, v):
    shutil.copytree(HERE / "rattle", d / "r", ignore=shutil.ignore_patterns("target")); f = d / "r/src/main.rt"; s = f.read_text(); fn, end = {"feet": ("// on its feet", "// on the ground"), "ground": ("// on the ground", "// mid-fall"), "motion": ("// mid-fall", "\nfn show_mode")}[g]; pat = "_" if a == "_" else "Action::" + a
    f.write_text(swap(s, fn, end, f"{pat} => {ratl(BASE[g, a])},", f"{pat} => {ratl(v)},")); c, o = run(["cargo-rattle", "prove"], d / "r")
    if c == 0 and "Proved `gate`" in o: return "accepted", []
    m = sorted({x for x in re.findall(r"decide-returns-clause-([\w]+?)(?:-goal)?\b", o)}); return ("rejected", m) if "goals that its tactic doesn't prove" in o else ("ERROR " + o[-600:], [])

def one(job):
    (g, a), v = job; b = {**BASE, (g, a): v}; r = {"entry": f"{g}.{a}", "new": "".join(v), "oracle": broken(b)}
    for n, f in (("bend", try_bend), ("lean", try_lean), ("rattle", try_rattle)):
        with tempfile.TemporaryDirectory() as t: r[n], r[n + "_laws"] = f(Path(t), g, a, v)
    return r
if __name__ == "__main__":
    assert not broken(BASE); jobs = [(k, v) for k, old in BASE.items() for v in [al(m) for m in M] + [no(x) for x in R] if v != old]
    if len(sys.argv) > 3: jobs = jobs[:: int(sys.argv[3])]
    with open(sys.argv[1], "w") as f, ThreadPoolExecutor(int(sys.argv[2])) as ex:
        for r in ex.map(one, jobs): f.write(json.dumps(r) + "\n"); f.flush()
    print("done", len(jobs))
