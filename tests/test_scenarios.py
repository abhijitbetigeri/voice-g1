"""Headless run of the four demo scenarios. Run: <newton venv python> -m tests.test_scenarios

Each scenario must end in the state the voice command asked for. Prints a line per
check and exits non-zero on the first failure.
"""

from __future__ import annotations

import sys
import time

from sim.world import World


def run(w: World, seconds: float):
    for _ in range(int(seconds * 50)):
        w.tick()


def check(cond: bool, what: str, w: World):
    s = w.status()
    print(("PASS " if cond else "FAIL ") + what, "|", {k: (v["mode"], v["x"], v["y"], v["on_ice"]) for k, v in s.items()}, flush=True)
    if not cond:
        print("events:", *[e["text"] for e in w.events], sep="\n  ")
        sys.exit(1)


def main(seed: int = 0):
    t0 = time.perf_counter()
    w = World(seed=seed)
    run(w, 1.0)

    # a) walk on ice
    print(w.command("alpha", "walk", surface="ice"))
    run(w, 8.0)
    s = w.status()["alpha"]
    check(s["upright"] and s["on_ice"] and s["mode"] == "walking", "a) alpha walks onto the ice and keeps walking", w)

    # b) fall
    print(w.command("alpha", "fall"))
    run(w, 3.0)
    check(w.status()["alpha"]["mode"] == "down", "b) alpha falls and is down", w)
    print(w.command("alpha", "walk"), "(expect refused)")

    # c) get up and walk again
    print(w.command("alpha", "get_up", then_walk=True))
    run(w, 3.0)
    check(w.status()["alpha"]["mode"] == "walking" and w.status()["alpha"]["upright"], "c) alpha is up and walking", w)
    run(w, 5.0)
    check(w.status()["alpha"]["upright"] and w.status()["alpha"]["mode"] == "walking", "c) alpha still walking 5 s later, on ice", w)

    # d) call the other robot, then walk together
    print(w.command("alpha", "stop"))
    print(w.command("alpha", "call", target="bravo", then_walk_together=True))
    for _ in range(40):
        run(w, 1.0)
        if w.status()["bravo"]["mode"] == "walking":
            break
    check(w.status()["bravo"]["mode"] == "walking" and w.status()["alpha"]["mode"] == "walking", "d) bravo arrived and both walk", w)
    run(w, 6.0)
    s = w.status()
    import math

    gap = math.hypot(s["alpha"]["x"] - s["bravo"]["x"], s["alpha"]["y"] - s["bravo"]["y"])
    check(s["alpha"]["upright"] and s["bravo"]["upright"] and 0.5 < gap < 1.8, f"d) walking together 6 s later, gap {gap:.2f} m", w)
    # refused cases the voice agent must be able to explain
    print(w.command("alpha", "fall"))
    run(w, 3.0)
    r = w.command("bravo", "call", target="alpha")
    check(r["ok"] is False and "can't come" in r["message"], "a downed robot cannot be summoned: " + r["message"], w)
    r = w.command("alpha", "call", target="bravo", then_walk_together=False)
    check(r["ok"] is True, "a downed robot can still call for help: " + r["message"], w)

    # reset restores the start without rebuilding the model
    t1 = time.perf_counter()
    w.reset()
    dt_reset = time.perf_counter() - t1
    run(w, 2.0)
    s = w.status()
    ok = all(v["mode"] == "idle" and v["upright"] for v in s.values()) and abs(s["alpha"]["x"] + 1.0) < 0.2 and abs(s["bravo"]["y"] - 4.5) < 0.2
    check(ok and dt_reset < 0.5, f"reset in {dt_reset * 1000:.0f} ms, both standing at the start", w)
    print(w.command("alpha", "walk", surface="ice"))
    run(w, 6.0)
    check(w.status()["alpha"]["on_ice"] and w.status()["alpha"]["upright"], "walks onto the ice again after reset", w)
    print(f"sim seconds {w.t:.1f} in wall {time.perf_counter() - t0:.1f} s")
    print("events:", *[e["text"] for e in w.events], sep="\n  ")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
