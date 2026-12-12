"""The walking-back part of tests/test_scenarios.py on its own. Run: <newton venv python> -m tests.test_walk_back <seed>

tests.test_scenarios reaches its last part, f) going back, only if everything before it
passed, and the carry before it does not deliver on every seed. This starts a fresh scene,
walks Alpha onto the ice as the scenarios do after their reset, and runs that same part.
"""

from __future__ import annotations

import sys
import time

from sim.world import World
from tests.test_scenarios import check, going_back, run


def main(seed: int = 0):
    t0 = time.perf_counter()
    w = World(seed=seed)
    run(w, 2.0)
    print(w.command("alpha", "walk", surface="ice"))
    run(w, 6.0)
    check(w.status()["alpha"]["on_ice"] and w.status()["alpha"]["upright"], "alpha walks onto the ice", w)
    going_back(w)
    print(f"sim seconds {w.t:.1f} in wall {time.perf_counter() - t0:.1f} s")
    print("events:", *[e["text"] for e in w.events], sep="\n  ")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
