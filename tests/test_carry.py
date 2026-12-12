"""The two-robot carry on its own, headless. Run: <newton venv python> -m tests.test_carry [seed]

1. From the start positions: line up, take the bar in the hands, lift, carry, set down.
   Checked: the bar is IN the hands (each grasp point on the bar), the hands were seated by
   the seat step's own test with both robots square to the bar and centred on their slots
   when the grips closed (not by the step's timeout), it is lifted clear, level
   and evenly loaded BEFORE either robot moves, it STAYS clear of the pickup rack's posts
   as the robots walk off with it, the load stays balanced while walking, the total hand
   force equals the bar's weight, and it ends on the far rack with both standing.
   Before that, the roll measurement itself: a bar turned about its long axis by a known
   angle reads that angle, and the lift check's level test refuses 3 and 37 degrees.
2. A shove (physics, not a command) on one carrier mid-carry: both must let go, the task
   must end, and the other robot must stay on its feet.

The monitor (sim/monitor.py) watches both. In the first run it must not call the carry
off; what it recorded is printed before the checks (lift duration, the lowest the bar's
underside came over the pickup posts after the lift check passed, roll and overshoot when
the grips let go, how reach and seat went on, the largest reading of each guarded quantity
per step). In the second, what called the carry off and when is printed.
"""

from __future__ import annotations

import math
import sys

import numpy as np

from sim import carry_math
from sim.carry import BALANCED, LEVEL, LIFT_CLEAR, LOWER_BAR, LOWER_ROLL_DEG, ROLL, SEAT_SIDE, SEAT_SQUARE_DEG, wrap
from sim.g1sim import BEAM_HZ, BEAM_MASS, PICK_X, RACK_TOP
from sim.world import World


# After the lift check has passed, the bar's underside must stay at least this far above the
# pickup rack's post tops until it has left them (tilt and roll included; the monitor records
# the lowest it came, sim/monitor.py). The lift check itself only holds on the ticks it
# passed: before the wrists held the hands' height (sim/carry.py, `_wrists`) the bar came
# back down to within 1 mm of the posts in two carries out of three and struck them.
POSTS_CLEAR = 0.010  # m


def check(cond: bool, what: str):
    print(("PASS " if cond else "FAIL ") + what, flush=True)
    if not cond:
        sys.exit(1)


def check_roll_measurement(sim):
    """`sim.beam_roll()` on a bar turned about its long axis by a known angle. Reads only.

    The pose is handed to the two measurements in place of the simulated one; the
    simulation's state is not touched. Turning the bar by +x degrees about its long (y)
    axis lowers its forward edge, which `beam_roll` reports as -x.
    """
    real = sim.beam_pose
    worst, verdicts = 0.0, {}
    try:
        for deg in (0.0, 1.0, -1.0, 1.9, 2.1, 3.0, -3.0, 37.0):
            half = math.radians(deg) / 2
            turned = np.array([0.0, math.sin(half), 0.0, math.cos(half)], dtype=np.float32)
            sim.beam_pose = lambda turned=turned: (real()[0], turned)
            worst = max(worst, abs(sim.beam_roll() + math.radians(deg)), abs(sim.beam_tilt()))
            verdicts[deg] = carry_math.is_level(sim.beam_tilt(), sim.beam_roll())
    finally:
        del sim.beam_pose
    check(worst < 1e-6, f"roll is measured: a bar turned 0 to 37 deg about its long axis reads that angle to {worst:.1e} rad, and no tilt")
    limit = math.degrees(ROLL)
    check(all(ok == (abs(deg) < limit) for deg, ok in verdicts.items()),
          f"...and the level test passes it only under {limit:.1f} deg: " + ", ".join(f"{deg:g} {'yes' if ok else 'no'}" for deg, ok in verdicts.items()))  # fmt: skip


def show_record(rec: dict, what: str):
    """What the monitor recorded for one carry. It only reports; the readings in `max` are
    in the guard's units (millidegrees, tenths of a mm, millidegrees a second, mm a second)."""
    off = rec["called_off"]
    rel = rec["release"] or {}
    print(f"     monitor, {what}: lift took {rec['lift_ticks']} ticks; reach went on by its {rec['advanced'].get('reach')}, seat by its {rec['advanced'].get('seat')}")
    low = rec["post_clear_min_dmm"]
    print("     monitor: underside over the pickup posts after the lift check passed, lowest: "
          + ("not measured (the carry did not get that far)" if low is None else f"{low / 10:.1f} mm, on tick {rec['post_clear_min_tick']} of the carry"))  # fmt: skip
    if rel:
        print(f"     monitor: grips let go in {rel['step']} (tick {rel['tick']}) with the bar rolled {rel['roll_mdeg'] / 1000:+.2f} deg and {rel['past_rack_dmm'] / 10:+.1f} mm past the far rack")
    if rec.get("set_down"):
        sd = rec["set_down"]
        print(f"     monitor: the set-down went on to letting go on its tick {sd['ticks']} with the bar {sd['bar'] / 10:.1f} mm from the far rack, rolled {sd['roll'] / 1000:.2f} deg, {sd['up'] / 10:.1f} mm up, {sd['load'] / 1000:.1f} N in the hands")
    for step, top in rec["max"].items():
        print(f"     monitor: largest in {step}: " + ", ".join(f"{k} {v}" for k, v in top.items()))
    print("     monitor: " + ("did not call the carry off" if off is None else
          f"guard answered '{off['answer']}' in {off['step']} on its tick {off['tick']}: " + ", ".join(f"{k} {v}" for k, v in off.items() if k not in ("answer", "step", "tick"))), flush=True)  # fmt: skip


def main(seed: int = 0):  # noqa: PLR0915
    w = World(seed=seed)
    sim = w.sim
    rest = RACK_TOP + BEAM_HZ
    weight = BEAM_MASS * 9.81
    for _ in range(50):
        w.tick()
    check_roll_measurement(sim)
    check(w.carry()["ok"], "carry accepted from the start positions")
    peak, lean, loads, off_bar, report, grip_off = 0.0, 1.0, [], 0.0, None, None
    turned, aside = None, None  # when the grips closed: the worse robot's heading, deg, and its hands' distance from centred on its slot, m
    shoulder_z = []
    task = w.carry_task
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
                # ... and how squarely each robot stood to the bar, with its hands how far from centred on its
                # slot: the seat step's two tests, read one tick after the grips engaged
                turned = max(abs(math.degrees(wrap(sim.pose(r)[2]))) for r in (0, 1))
                aside = max(abs(float(np.mean(sim.grasp_points(r)[:, 1])) - t.slot[r]) for r in (0, 1))
        if t.phase == "carry" and t.t > 1.5:
            loads.append([sum(x) for x in sim.loads()])
            hands = np.vstack([sim.grasp_points(r) for r in (0, 1)])
            off_bar = max(off_bar, float(np.max(np.hypot(hands[:, 0] - bar[0], hands[:, 2] - bar[2]))))
            shoulder_z.append(float(np.mean([s[2] for r in (0, 1) for s in sim.arm_centres(r)[0]])))
        report = t.lift_report or report
    for _ in range(100):
        w.tick()
    c, s = w.cargo(), w.status()
    show_record(task.monitor.record, "the carry")
    check(len(loads) > 0, "the robots got as far as walking with the bar. Last event: " + w.events[-1]["text"])
    check(task.monitor.record["called_off"] is None, "the monitor did not call the carry off: every reading stayed inside its envelope")
    loads = np.array(loads)
    share = loads[:, 0] / loads.sum(1)

    check(grip_off is not None and grip_off < 0.015, f"hands closed on the bar: worst hand {grip_off * 1000:.0f} mm from its centre line")
    went_on = task.monitor.record["advanced"]
    check(went_on.get("seat") == "test", f"the hands were seated by the seat step's own test, not by its 7 s timeout (reach went on by its {went_on.get('reach')}, seat by its {went_on.get('seat')})")
    check(turned is not None and turned < SEAT_SQUARE_DEG and aside < SEAT_SIDE,
          f"...and the robots stood square when the grips closed: the worse one turned {turned:.1f} deg (limit {SEAT_SQUARE_DEG}), its hands {aside * 1000:.0f} mm off its slot (limit {SEAT_SIDE * 1000:.0f})")  # fmt: skip
    check(report is not None, "the robots reported a completed lift before moving off")
    check(report["clear"] > LIFT_CLEAR - 0.012 and abs(report["tilt_deg"]) < np.degrees(LEVEL),
          f"lifted before moving: {report['clear'] * 100:.1f} cm clear of the rack, {report['tilt_deg']:+.1f} deg from level")  # fmt: skip
    check(abs(report["roll_deg"]) < np.degrees(ROLL),
          f"...and not rolled: {report['roll_deg']:+.2f} deg about its long axis (limit {np.degrees(ROLL):.1f})")  # fmt: skip
    check(abs(report["bar_x"] - PICK_X) < 0.08 and all(abs(x - (PICK_X - 0.27)) < 0.08 for x in report["robot_x"].values()),
          f"...and nobody had moved yet: bar at x {report['bar_x']:.2f} (rack {PICK_X}), robots at {[round(x, 2) for x in report['robot_x'].values()]}")  # fmt: skip
    low = task.monitor.record["post_clear_min_dmm"]
    check(low is not None and low >= POSTS_CLEAR * 1e4,
          "the bar stayed clear of the pickup rack as the robots walked off: its underside came no lower than "
          + ("(not measured)" if low is None else f"{low / 10:.1f} mm") + f" above the posts after the lift check passed (at least {POSTS_CLEAR * 1000:.0f} mm wanted)")  # fmt: skip
    la, lb = report["loads"]["alpha"], report["loads"]["bravo"]
    check(abs(la / (la + lb) - 0.5) < BALANCED, f"load balanced at lift-off: Alpha {la:.1f} N, Bravo {lb:.1f} N")
    check(abs(float(share.mean()) - 0.5) < 0.04, f"load balanced while walking: Alpha {loads[:, 0].mean():.1f} N, Bravo {loads[:, 1].mean():.1f} N ({share.mean() * 100:.1f}% / {100 - share.mean() * 100:.1f}%)")
    check(abs(float(loads.sum(1).mean()) - weight) < 0.05 * weight, f"total hand force while walking {loads.sum(1).mean():.1f} N vs bar weight {weight:.1f} N")
    check(off_bar < 0.03, f"the bar stayed in the hands while walking: worst hand {off_bar * 1000:.0f} mm from its centre line")
    check(peak < np.mean(shoulder_z) - 0.10, f"carried at hand height: bar peaked at {peak:.2f} m, shoulders at {np.mean(shoulder_z):.2f} m")
    rel, sd = task.monitor.record["release"], task.monitor.record["set_down"]
    check(sd is not None and sd["bar"] < LOWER_BAR * 1e4 and sd["roll"] < LOWER_ROLL_DEG * 1e3,
          "the set-down went on to letting go with the bar on the rack: " + ("it never did" if sd is None else f"{sd['bar'] / 10:.1f} mm from the far rack (limit {LOWER_BAR * 1e3:.0f}), rolled {sd['roll'] / 1000:.2f} deg (limit {LOWER_ROLL_DEG:.1f})"))  # fmt: skip
    check(rel is not None and rel["step"] == "let_go" and abs(rel["past_rack_dmm"]) < LOWER_BAR * 1e4 and abs(rel["roll_mdeg"]) < LOWER_ROLL_DEG * 1e3,
          "...and it was still there when the grips opened, 22 ticks later: " + ("they did not open in let_go" if rel is None or rel["step"] != "let_go" else f"{rel['past_rack_dmm'] / 10:+.1f} mm past the far rack, rolled {rel['roll_mdeg'] / 1000:+.2f} deg"))  # fmt: skip
    check(c["state"] == "on the far rack", f"bar ends on the far rack: {c['state']} at x {c['x']}")
    check(all(v["upright"] and v["mode"] == "idle" for v in s.values()), "both robots standing and idle afterwards")
    print(f"     worst lean while holding: {np.degrees(np.arccos(lean)):.1f} deg; whole task took {w.t:.0f} s of sim time; bar rest height {rest:.2f} m")

    w.reset()
    for _ in range(50):
        w.tick()
    w.carry()
    task = w.carry_task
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
    show_record(task.monitor.record, "the shoved carry")
    print(f"     monitor: the shove began {round((pushed or 0) * 50)} ticks into the run; afterwards {', '.join(k + (' on its feet' if v['upright'] else ' down') for k, v in s.items())}", flush=True)
    check(pushed is not None and w.carry_task is None and not sim.grips, "a shoved carrier ends the task and every grip is released")
    check(c["state"] == "on the ground", f"the bar was dropped: {c['state']}")
    check(s["bravo"]["upright"] and s["bravo"]["mode"] == "idle", f"the other robot stays on its feet: {s['bravo']['mode']}")
    check(not w.carry()["ok"], "a new carry is refused while the bar is on the ground")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
