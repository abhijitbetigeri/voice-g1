"""The two-robot carry on its own, headless. Run: <newton venv python> -m tests.test_carry [seed]

1. From the start positions: line up, take the bar in the hands, lift, carry, set down.
   Checked: the bar is IN the hands (each grasp point on the bar), it is lifted clear, level
   and evenly loaded BEFORE either robot moves, the load stays balanced while walking, the
   total hand force equals the bar's weight, and it ends on the far rack with both standing.
2. A shove (physics, not a command) on one carrier mid-carry: both must let go, the task
   must end, and the other robot must stay on its feet.
"""

from __future__ import annotations

import sys

import numpy as np

from sim.carry import BALANCED, LEVEL, LIFT_CLEAR
from sim.g1sim import BEAM_HZ, BEAM_MASS, PICK_X, RACK_TOP
from sim.world import World


def check(cond: bool, what: str):
    print(("PASS " if cond else "FAIL ") + what, flush=True)
    if not cond:
        sys.exit(1)


def main(seed: int = 0):  # noqa: PLR0915
    w = World(seed=seed)
    sim = w.sim
    rest = RACK_TOP + BEAM_HZ
    weight = BEAM_MASS * 9.81
    for _ in range(50):
        w.tick()
    check(w.carry()["ok"], "carry accepted from the start positions")
    peak, lean, loads, off_bar, report, grip_off = 0.0, 1.0, [], 0.0, None, None
    shoulder_z = []
    for _ in range(50 * 130):
        w.tick()
        t = w.carry_task
        if t is None:
            break
        bar = sim.beam_pose()[0]
        peak = max(peak, float(bar[2]))
        if sim.grips:
            lean = min(lean, sim.tilt_cos(0), sim.tilt_cos(1))
            if grip_off is None:  # how far each hand was from the bar's centre line when it closed
                grip_off = max(float(np.hypot(g["local"][0], g["local"][2])) for g in sim.grips)
        if t.phase == "carry" and t.t > 1.5:
            loads.append([sum(x) for x in sim.loads()])
            hands = np.vstack([sim.grasp_points(r) for r in (0, 1)])
            off_bar = max(off_bar, float(np.max(np.hypot(hands[:, 0] - bar[0], hands[:, 2] - bar[2]))))
            shoulder_z.append(float(np.mean([s[2] for r in (0, 1) for s in sim.arm_centres(r)[0]])))
        report = t.lift_report or report
    for _ in range(100):
        w.tick()
    c, s = w.cargo(), w.status()
    check(len(loads) > 0, "the robots got as far as walking with the bar. Last event: " + w.events[-1]["text"])
    loads = np.array(loads)
    share = loads[:, 0] / loads.sum(1)

    check(grip_off is not None and grip_off < 0.015, f"hands closed on the bar: worst hand {grip_off * 1000:.0f} mm from its centre line")
    check(report is not None, "the robots reported a completed lift before moving off")
    check(report["clear"] > LIFT_CLEAR - 0.012 and abs(report["tilt_deg"]) < np.degrees(LEVEL),
          f"lifted before moving: {report['clear'] * 100:.1f} cm clear of the rack, {report['tilt_deg']:+.1f} deg from level")  # fmt: skip
    check(abs(report["bar_x"] - PICK_X) < 0.08 and all(abs(x - (PICK_X - 0.27)) < 0.08 for x in report["robot_x"].values()),
          f"...and nobody had moved yet: bar at x {report['bar_x']:.2f} (rack {PICK_X}), robots at {[round(x, 2) for x in report['robot_x'].values()]}")  # fmt: skip
    la, lb = report["loads"]["alpha"], report["loads"]["bravo"]
    check(abs(la / (la + lb) - 0.5) < BALANCED, f"load balanced at lift-off: Alpha {la:.1f} N, Bravo {lb:.1f} N")
    check(abs(float(share.mean()) - 0.5) < 0.04, f"load balanced while walking: Alpha {loads[:, 0].mean():.1f} N, Bravo {loads[:, 1].mean():.1f} N ({share.mean() * 100:.1f}% / {100 - share.mean() * 100:.1f}%)")
    check(abs(float(loads.sum(1).mean()) - weight) < 0.05 * weight, f"total hand force while walking {loads.sum(1).mean():.1f} N vs bar weight {weight:.1f} N")
    check(off_bar < 0.03, f"the bar stayed in the hands while walking: worst hand {off_bar * 1000:.0f} mm from its centre line")
    check(peak < np.mean(shoulder_z) - 0.10, f"carried at hand height: bar peaked at {peak:.2f} m, shoulders at {np.mean(shoulder_z):.2f} m")
    check(c["state"] == "on the far rack", f"bar ends on the far rack: {c['state']} at x {c['x']}")
    check(all(v["upright"] and v["mode"] == "idle" for v in s.values()), "both robots standing and idle afterwards")
    print(f"     worst lean while holding: {np.degrees(np.arccos(lean)):.1f} deg; whole task took {w.t:.0f} s of sim time; bar rest height {rest:.2f} m")

    w.reset()
    for _ in range(50):
        w.tick()
    w.carry()
    pushed = None
    for _ in range(50 * 110):
        w.tick()
        t = w.carry_task
        if t and t.phase == "carry" and t.t > 4.0 and pushed is None:
            pushed = w.t
            sim.forces[0] = np.array([-380.0, 120.0, 0.0], dtype=np.float32)
        if pushed and w.t - pushed > 0.3:
            sim.forces.pop(0, None)
        if pushed and w.t - pushed > 6:
            break
    s, c = w.status(), w.cargo()
    check(pushed is not None and w.carry_task is None and not sim.grips, "a shoved carrier ends the task and every grip is released")
    check(c["state"] == "on the ground", f"the bar was dropped: {c['state']}")
    check(s["bravo"]["upright"] and s["bravo"]["mode"] == "idle", f"the other robot stays on its feet: {s['bravo']['mode']}")
    check(not w.carry()["ok"], "a new carry is refused while the bar is on the ground")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
