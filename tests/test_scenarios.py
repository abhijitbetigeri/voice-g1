"""Headless run of the four demo scenarios. Run: <newton venv python> -m tests.test_scenarios

Each scenario must end in the state the voice command asked for. Prints a line per
check and exits non-zero on the first failure.

The last part, f), is going back: the walk's two other directions ("backward", in reverse;
"back", turned around), on snow and on the ice, what is refused, stopping, and the limits
at the cargo rack and at the other robot. It comes after everything else, so the run up to
it is what it was before there was a direction.
"""

from __future__ import annotations

import sys
import time

from sim.world import World


def run(w: World, seconds: float):
    for _ in range(int(seconds * 50)):
        w.tick()


def until(w: World, cond, seconds: float) -> bool:
    """Tick until `cond()` holds, for at most `seconds`. Whether it came to hold."""
    for _ in range(int(seconds * 50)):
        if cond():
            return True
        w.tick()
    return bool(cond())


def said(w: World, seq: int, text: str) -> bool:
    """Whether an event since `seq` has `text` in it."""
    return any(text in e["text"] for e in w.events if e["seq"] > seq)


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
    # e) pick up the cargo beam together, carry it, set it down
    print(w.carry())
    check(all(v["mode"] == "carrying" for v in w.status().values()), "e) both robots are in the carry", w)
    r = w.command("alpha", "walk")
    check(r["ok"] is False, "e) a carrying robot refuses other commands: " + r["message"], w)
    lifted = 0.0
    for _ in range(90):
        run(w, 1.0)
        lifted = max(lifted, w.cargo()["z"])
        if w.carry_task is None:
            break
    run(w, 2.0)
    c = w.cargo()
    ok = c["state"] == "on the far rack" and all(v["upright"] and v["mode"] == "idle" for v in w.status().values())
    check(ok and lifted > 0.895, f"e) beam lifted to {lifted:.2f} m (it rests at 0.86) and delivered: {c}", w)
    r = w.carry()
    check(r["ok"] is False, "e) a second carry is refused: " + r["message"], w)

    # refused cases the voice agent must be able to explain
    print(w.command("alpha", "fall"))
    run(w, 3.0)
    r = w.command("bravo", "call", target="alpha")
    check(r["ok"] is False and "can't come" in r["message"], "a downed robot cannot be summoned: " + r["message"], w)
    r = w.command("alpha", "call", target="bravo", then_walk_together=False)
    check(r["ok"] is True, "a downed robot can still call for help: " + r["message"], w)
    r = w.carry()
    check(r["ok"] is False and "on the ground" in r["message"], "a downed robot cannot join a carry: " + r["message"], w)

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

    going_back(w)
    print(f"sim seconds {w.t:.1f} in wall {time.perf_counter() - t0:.1f} s")
    print("events:", *[e["text"] for e in w.events], sep="\n  ")


def going_back(w: World):  # noqa: PLR0915
    """f) The walk's other two directions. Alpha is walking forward on the ice, Bravo stands at its start."""
    import math

    def st(name: str = "alpha") -> dict:
        return w.status()[name]

    def gap() -> float:
        s = w.status()
        return math.hypot(s["alpha"]["x"] - s["bravo"]["x"], s["alpha"]["y"] - s["bravo"]["y"])

    def turn_deg(a: float, b: float) -> float:
        return abs((a - b + 180) % 360 - 180)

    # backward: in reverse, facing the same way, straight out of a forward walk on the ice
    x0, yaw0 = st()["x"], st()["yaw_deg"]
    r = w.command("alpha", "walk", direction="backward")
    print(r)
    run(w, 4.0)
    s = st()
    check(r["ok"] and r["message"] == "Alpha walking backward on the ice at 0.3 m/s." and s["upright"] and s["mode"] == "walking" and s["direction"] == "backward"
          and s["x"] < x0 - 0.3 and turn_deg(s["yaw_deg"], yaw0) < 25 and "Alpha is walking backward" in w.describe(),
          f"f) out of a forward walk on the ice alpha walks backward, facing the same way: {x0 - s['x']:.2f} m back in 4 s, turned {turn_deg(s['yaw_deg'], yaw0):.0f} deg", w)  # fmt: skip
    print(w.command("alpha", "stop"))
    run(w, 2.0)
    s = st()
    check(s["mode"] == "idle" and s["upright"] and s["direction"] == "", "f) stop works as before: alpha stands", w)

    # a direction that is not one of the three, a bad speed for a walk in reverse, backing onto the ice: refused, nothing changed
    before, seq = w.status(), w.seq
    replies = [w.command("alpha", "walk", direction=bad) for bad in ("sideways", "backwards", 5, True, ["back"], {"way": "back"})]
    ok = all(r["ok"] is False and "the direction must be 'forward', 'backward' or 'back'" in r["message"] for r in replies)
    r1 = w.command("alpha", "walk", direction="backward", speed="fast")
    r2 = w.command("bravo", "walk", direction="backward", surface="ice")
    check(ok and r1["ok"] is False and "between 0.2 and 0.3" in r1["message"] and r2["ok"] is False and "is not on the ice" in r2["message"]
          and w.seq == seq and {k: v["mode"] for k, v in w.status().items()} == {k: v["mode"] for k, v in before.items()},
          f"f) six directions that are not forward, backward or back, a walk backward at speed 'fast' and backing onto the ice are refused and change nothing: {replies[0]['message']} | {r1['message']} | {r2['message']}", w)  # fmt: skip

    # backward, asked faster than it goes: brought to its limit, across the edge of the ice onto the snow, and it ends by itself after 3 m
    p0, seq = (st()["x"], st()["y"]), w.seq
    r = w.command("alpha", "walk", direction="backward", speed=0.8)
    print(r)
    ended = until(w, lambda: st()["mode"] != "walking", 25.0)
    run(w, 1.5)
    s = st()
    d = math.hypot(s["x"] - p0[0], s["y"] - p0[1])
    check(r["ok"] and r["message"].endswith("at 0.3 m/s, its limit in reverse.") and ended and said(w, seq, "Alpha backed up 3 m and stopped.") and s["mode"] == "idle" and s["upright"]
          and 2.7 < d < 3.5 and not s["on_ice"], f"f) asked to walk backward at 0.8 alpha goes at 0.3, off the ice onto the snow, and stops by itself {d:.2f} m back", w)  # fmt: skip

    # back: it turns around on the spot, then walks the other way
    p0, yaw0, seq = (s["x"], s["y"]), s["yaw_deg"], w.seq
    r = w.command("alpha", "walk", direction="back")
    print(r)
    s = st()
    check(r["ok"] and r["message"] == "Alpha is turning around to walk back at 0.5 m/s." and s["mode"] == "walking" and s["direction"] == "back" and s["turning"] is True,
          "f) told to go back, alpha starts by turning around", w)  # fmt: skip
    turned = until(w, lambda: said(w, seq, "Alpha turned around and is walking back at 0.5 m/s."), 8.0)
    s1 = st()
    wander = math.hypot(s1["x"] - p0[0], s1["y"] - p0[1])
    run(w, 3.0)
    s = st()
    check(turned and wander < 0.5 and turn_deg(s["yaw_deg"], yaw0 + 180) < 25 and s["x"] < s1["x"] - 0.5 and s["upright"] and s["mode"] == "walking" and s["direction"] == "back" and s["turning"] is False,
          f"f) alpha turned around on the spot (it moved {wander:.2f} m) and walks back the way it came, facing where it goes: {s1['x'] - s['x']:.2f} m in 3 s", w)  # fmt: skip
    print(w.command("alpha", "stop"))
    run(w, 1.5)

    # "go back onto the ice" from off it: it turns to face the ice and walks there, at a walk back's limit
    seq = w.seq
    r = w.command("alpha", "walk", surface="ice", direction="back", speed=0.8)
    print(r)
    on = until(w, lambda: st()["on_ice"], 20.0)
    s = st()
    check(r["ok"] and r["message"] == "Alpha is turning to walk back onto the ice at 0.5 m/s, its limit for a walk back." and on and s["upright"] and s["direction"] == "back"
          and said(w, seq, "Alpha turned to the ice and is walking back onto it at 0.5 m/s."), "f) told to go back onto the ice from the snow, alpha turns to the ice and walks onto it", w)  # fmt: skip

    # the cargo rack. A forward walk stops short of it, as before ...
    print(w.command("alpha", "walk"))
    at_rack = until(w, lambda: st()["mode"] == "idle", 30.0)
    run(w, 1.0)
    s = st()
    check(at_rack and 8.4 < s["x"] < 9.1 and s["upright"], f"f) (as before) a forward walk stops short of the cargo rack, at x={s['x']}", w)
    # ... from there it may walk backward, away from the rack ...
    xr = s["x"]
    r = w.command("alpha", "walk", direction="backward")
    print(r)
    run(w, 4.0)
    s = st()
    check(r["ok"] and s["x"] < xr - 0.4 and s["mode"] == "walking" and s["upright"], f"f) standing in front of the cargo rack, alpha walks backward away from it: {xr - s['x']:.2f} m in 4 s", w)
    # ... turn around (straight out of the walk in reverse) ...
    seq = w.seq
    r = w.command("alpha", "walk", direction="back")
    print(r)
    turned = until(w, lambda: said(w, seq, "Alpha turned around"), 8.0)
    check(r["ok"] and turned and st()["upright"], "f) and turns around, its back to the rack now", w)
    # ... and walking backward towards the rack it stops where a forward walk stops
    seq = w.seq
    r = w.command("alpha", "walk", direction="backward")
    print(r)
    stopped = until(w, lambda: st()["mode"] == "idle", 20.0)
    run(w, 1.0)
    s = st()
    check(r["ok"] and stopped and said(w, seq, "Alpha reached the cargo rack and stopped.") and 8.4 < s["x"] < 9.0 and s["upright"],
          f"f) walking backward towards the cargo rack, alpha stops short of it, at x={s['x']}", w)  # fmt: skip
    seq = w.seq
    r1 = w.command("alpha", "walk", direction="backward")
    r2 = w.command("alpha", "walk", direction="back")
    check(r1["ok"] is False and "cargo rack" in r1["message"] and r2["ok"] is False and "cargo rack" in r2["message"] and w.seq == seq and st()["mode"] == "idle",
          f"f) its back to the rack, alpha is refused a walk backward and a walk back, and nothing changes: {r1['message']}", w)  # fmt: skip

    # the other robot. Alpha walks away from the rack and radios Bravo over; Bravo comes to stand beside it.
    print(w.command("alpha", "walk"))
    seq = w.seq
    print(w.command("alpha", "call", target="bravo", then_walk_together=False))
    run(w, 9.0)
    print(w.command("alpha", "stop"))
    arrived = until(w, lambda: st("bravo")["mode"] == "idle", 40.0)
    check(arrived and said(w, seq, "Bravo reached Alpha.") and 0.5 < gap() < 1.8, f"f) set-up: bravo stands beside alpha, {gap():.2f} m away", w)
    # Alpha walks on a little, then backward: Bravo is now behind it and to one side, and Alpha stops before it gets there
    print(w.command("alpha", "walk"))
    run(w, 5.0)
    print(w.command("alpha", "stop"))
    run(w, 1.5)
    g0, seq = gap(), w.seq
    r = w.command("alpha", "walk", direction="backward")
    print(r)
    stopped = until(w, lambda: st()["mode"] == "idle", 14.0)
    run(w, 1.0)
    s = w.status()
    check(r["ok"] and stopped and said(w, seq, "Alpha stopped: Bravo is in its way.") and gap() > 1.0 and s["alpha"]["upright"] and s["bravo"]["upright"],
          f"f) walking backward towards bravo (from {g0:.2f} m), alpha stops with bravo in its way, {gap():.2f} m from it", w)  # fmt: skip
    seq = w.seq
    r1 = w.command("alpha", "walk", direction="backward")
    r2 = w.command("alpha", "walk", direction="back")
    check(r1["ok"] is False and "Bravo is in its way" in r1["message"] and r2["ok"] is False and "Bravo is in its way" in r2["message"] and w.seq == seq and st()["mode"] == "idle",
          f"f) with bravo in its way alpha is refused a walk backward and a walk back, and nothing changes: {r1['message']}", w)  # fmt: skip

    # walking together, and the leader is told to go back: the follower stops and stands, the leader goes back alone
    print(w.command("alpha", "call", target="bravo"))
    both = until(w, lambda: all(v["mode"] == "walking" for v in w.status().values()), 30.0)
    run(w, 5.0)
    check(both and 0.5 < gap() < 1.8, f"f) set-up: alpha and bravo walk together, {gap():.2f} m apart", w)
    seq = w.seq
    r = w.command("alpha", "walk", direction="back")
    print(r)
    run(w, 1.0)
    s = w.status()
    check(r["ok"] and said(w, seq, "Bravo stopped following: Alpha is going back.") and s["bravo"]["mode"] == "idle" and s["alpha"]["mode"] == "walking" and s["alpha"]["direction"] == "back",
          "f) the leader is told to go back: the follower stops following and stands", w)  # fmt: skip
    turned = until(w, lambda: said(w, seq, "Alpha turned around"), 8.0)
    x1 = st()["x"]
    run(w, 3.0)
    s = w.status()
    check(turned and abs(s["alpha"]["x"] - x1) > 0.5 and s["alpha"]["upright"] and s["alpha"]["mode"] == "walking" and s["bravo"]["upright"] and s["bravo"]["mode"] == "idle" and gap() > 1.0,
          f"f) the leader turned around beside the standing follower and walks back alone; they are {gap():.2f} m apart", w)  # fmt: skip
    print(w.command("alpha", "stop"))

    # a robot on the ground is not told to walk, whichever way
    down = False
    for _ in range(4):
        print(w.command("bravo", "fall"))
        until(w, lambda: st("bravo")["mode"] != "falling", 5.0)
        if st("bravo")["mode"] == "down":
            down = True
            break
    seq = w.seq
    r1 = w.command("bravo", "walk", direction="backward")
    r2 = w.command("bravo", "walk", direction="back")
    check(down and r1["ok"] is False and r2["ok"] is False and "can't walk while down" in r1["message"] and "can't walk while down" in r2["message"] and st("bravo")["mode"] == "down" and w.seq == seq,
          f"f) a downed robot is refused a walk backward and a walk back: {r1['message']}", w)  # fmt: skip
    print(w.command("bravo", "get_up"))
    run(w, 3.0)
    check(st("bravo")["mode"] == "idle" and st("bravo")["upright"] and st("alpha")["upright"], "f) and gets up again; both robots are on their feet at the end", w)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
