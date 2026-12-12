#!/usr/bin/env bash
# Runs inside a cloud job (see cloud/job.sh): the same tests in two copies of the repo, as
# cloud/sim_test.sh does it, where the newer copy's test has a part the older one does not
# have at its end. cloud/sim_test.sh calls two traces identical only if they are the same
# to the last line; this one asks that the older copy's trace be the BEGINNING of the newer
# copy's, line for line, and reports what the newer copy adds.
#
#   mkdir -p <dir>/base <dir>/over     # base: the repo as it was; over: only the files that differ or are new, at their paths
#   SRC=<dir> FLAVOR=cpu-upgrade TIMEOUT=30m DETACH=1 \
#   JOB_ENV="TESTS=tests.test_scenarios:2400,2401;tests.test_walk_back:2400,2401;tests.test_fleet PREFIX=tests.test_scenarios NEW_ONLY=tests.test_walk_back" \
#     cloud/job.sh cloud/back_compare.sh base/sim base/gate base/carry base/cloud/sim_test.sh base/tests/__init__.py base/tests/test_scenarios.py base/tests/test_fleet.py \
#       over/sim/world.py over/tests/test_scenarios.py over/tests/test_walk_back.py
#
# The new copy is built in the job as base with over laid on top: two whole copies of the
# repo are more than a job's payload may hold (HTTP 413). A directory new/, if sent, is used
# as it is instead.
#
#   TESTS     as cloud/sim_test.sh. Both copies run all of it.
#   PREFIX    the test modules (comma-separated) whose base trace must be the beginning of the new one.
#   NEW_ONLY  the test modules only the new copy has: they must pass there.
#   Every other test in TESTS must pass in both copies.
#
# The job's exit status is 0 only if all of that holds. A seed on which the base copy's
# test fails (the carry does not deliver on every seed) must fail the same way in the new
# copy, at the same line: that is still "the same up to there", and it is said in the report.
set -uo pipefail
if [ ! -d new ]; then
  [ -d over ] || { echo "send base/ and over/ (or new/)"; exit 2; }
  cp -r base new && cp -r over/. new/ || exit 2
  echo "=== the new copy is base with these laid over it:"; (cd over && find . -type f | sort | sed 's/^/    /')
fi
echo "=== files that differ between the two copies:"; diff -rq base new | sed 's/^/    /'
export TREES=base,new
bash base/cloud/sim_test.sh
echo "=== cloud/sim_test.sh ended with $? (it fails on any difference; the comparison that counts here follows)"

python - <<'PY'
import os, sys
from pathlib import Path

LOGS = Path("/tmp/sim_test_logs")
prefix = [m for m in os.environ.get("PREFIX", "").split(",") if m]
new_only = [m for m in os.environ.get("NEW_ONLY", "").split(",") if m]
runs = []
for spec in os.environ.get("TESTS", "").split(";"):
    if not spec:
        continue
    mod, _, seeds = spec.partition(":")
    runs += [(mod, s) for s in (seeds.split(",") if seeds else ["-"])]


def rc(tree, mod, seed):
    p = LOGS / f"{tree}__{mod}__{seed}.rc"
    return p.read_text().split()[0] if p.exists() else "missing"


def lines(tree, mod, seed):
    p = LOGS / f"{tree}__{mod}__{seed}.log"
    text = p.read_text(errors="replace") if p.exists() else ""
    return [l for l in text.splitlines() if l.startswith(("TRACE ", "PASS ", "FAIL ")) and " ms, " not in l]


bad = 0
print("\n=== the base copy's trace as the beginning of the new copy's")
for mod, seed in runs:
    b, n = rc("base", mod, seed), rc("new", mod, seed)
    if mod in new_only:
        ok = n == "0"
        got = lines("new", mod, seed)
        print(f"NEWTEST test={mod} seed={seed}: new exit={n} {'PASSED' if ok else 'FAILED'} ({sum(l.startswith('PASS ') for l in got)} checks passed, {sum(l.startswith('FAIL ') for l in got)} failed)")
        bad += not ok
    elif mod in prefix and seed != "-":
        old, new = lines("base", mod, seed), lines("new", mod, seed)
        same = new[: len(old)] == old and len(old) > 0
        extra = new[len(old):]
        if same:
            print(f"PREFIX test={mod} seed={seed}: IDENTICAL for all {len(old)} lines of the base trace ({sum(l.startswith('TRACE ') for l in old)} trace, {sum(not l.startswith('TRACE ') for l in old)} check lines); "
                  f"the new copy goes on for {len(extra)} more ({sum(l.startswith('PASS ') for l in extra)} checks passed, {sum(l.startswith('FAIL ') for l in extra)} failed). exit base={b} new={n}")
        else:
            at = next((i for i, (x, y) in enumerate(zip(old, new)) if x != y), min(len(old), len(new)))
            print(f"PREFIX test={mod} seed={seed}: DIFFERENT at line {at + 1} of {len(old)} (base) / {len(new)} (new). exit base={b} new={n}")
            print("  base: " + (old[at][:300] if at < len(old) else "(ended)"))
            print("  new:  " + (new[at][:300] if at < len(new) else "(ended)"))
        if b != "0" and same:
            print(f"  NOTE seed {seed}: the base copy's own run fails (exit {b}), at: {next((l[:200] for l in old if l.startswith('FAIL ')), '?')}"
                  + ("; the new copy fails at the same line and never reaches its new part" if not extra else ""))
        # the same up to there; and where the base passes, the new copy must pass its new part as well
        bad += (not same) or (b == "0" and n != "0") or (b != "0" and (n == "0" or bool(extra)))
    else:
        ok = b == "0" and n == "0"
        print(f"BOTH test={mod} seed={seed}: exit base={b} new={n} {'PASSED in both' if ok else 'NOT passed in both'}")
        bad += not ok
print(f"\nRESULT back_compare: {len(runs)} runs in each copy, {bad} not as required")
sys.exit(1 if bad else 0)
PY
rc=$?
echo "=== done, exit $rc"
exit $rc
