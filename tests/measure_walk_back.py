"""Not a test: measures what the walking policy does in reverse and when it turns around.

    python -m tests.measure_walk_back <seed> [parts]         one seed (in the cloud: cloud/walk_back.sh); parts such as "1", "23" or "123"
    python -m tests.measure_walk_back --aggregate <log> ...  the tables over several seeds' logs

The limits of the walk tool's "backward" and "back" directions (sim/world.py: BACK_SPEEDS,
BACK_ICE, TURN_RATE) were set from what this prints. It drives the physics scene of
sim/g1sim.py directly (the same robots, snow at 0.4, the ice sheet at 0.2, the racks), with
no World on top, so what is measured is the policy and the heading controller, not the
behaviours. Robot 0 stands on snow and robot 1 on the ice; both are given the same commands
and measured apart. A seed changes only the robots' initial joint angles.

Per seed, each from a fresh scene and after 1 s of standing:

  rev   walk in reverse at v (0.1 to 0.8 m/s) for 12 s, then stand for 3 s. `hold` 1: the
        yaw rate is the walking heading controller's (1.5 x error, at most 0.8 rad/s), as a
        walk in sim/world.py; `hold` 0: yaw rate 0, to see which way the policy drifts.
  turn  turn 180 degrees: yaw rate `cap` in one direction until the error is under 1 rad,
        then the heading controller, with forward speed `v` (0 is on the spot; more is an
        arc, which is what a forward walk with its heading reversed does today).
  back  the whole "back": turn on the spot at 0.8 rad/s until the error is under 0.3 rad,
        then walk at 0.5 m/s along the new heading.
  edge  reverse across the edge of the ice (it stands 2 mm proud): robot 0 from snow onto
        the ice, robot 1 from the ice onto snow.
  swap  forward at 0.5 m/s for 4 s and straight into reverse at v, and the other way round.

Part 2, the cases the first part left open (what a command can meet in a running scene):

  swap2    forward at fv (0.5 or 0.8 m/s, the fastest a walk goes) for 4 s, then reverse at v,
           straight away (pause 0) or after standing for `pause` seconds.
  back2    the whole "back" out of a forward walk at 0.8 m/s (from "walk") or from standing
           (from "stand"): turn on the spot, then walk at v (0.5 or 0.8 m/s).
  revturn  reverse at 0.3 m/s while the heading controller takes out an error of 0.6 rad, the
           largest a walk starts with.
  revlong  reverse at v for 22 s: long enough for 3 m at the slowest speed that moves on ice.

Part 3, after part 2 showed that a forward walk at 0.8 m/s on ice often falls by itself:

  fwd3     walk forward at v (0.5, 0.65, 0.8 m/s) from standing for 8 s. This is the walk as
           it always was; it is here so that what is new can be told from what is not.
  stop3    forward at fv for 4 s, then stand for 5 s.
  back3    the whole "back" out of a forward walk at fv (0.5 or 0.8 m/s): stand for `pause`
           seconds (yaw rate 0), turn on the spot, then walk at 0.5 m/s. `tf` counts from
           the start of the run: under 4 s it fell in the forward walk, before the command.

One line per run and robot: "WB {json}". Fields: fell (0/1), tf (s after the command began;
after 12 s it fell while stopping), dist (m travelled along the commanded direction), spd
(mean speed from 2 s in to the end of the walk, m/s; compare with v), lat (m sideways, to
the robot's left), dyaw (degrees turned, left positive), tilt (largest lean, degrees),
left (s at which it left its surface, if it did; the figures stop there).
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DT = 1.0 / 50
SETTLE_S = 1.0
SURF = ("snow", "ice")
SNOW_AT = (-3.0, 6.0)  # robot 0: open snow, 3 m from the ice
ICE_AT = (8.3, 0.0)  # robot 1: on the ice just before the pickup rack, backing away from it down the sheet
ICE_MID = (6.0, 0.0)
REV_SPEEDS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.65, 0.8)
RAW_SPEEDS = (0.1, 0.2, 0.3, 0.4, 0.5)
WALK_S, STAND_S = 12.0, 3.0


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def hold(err: float, cap: float = 0.8) -> float:
    return float(np.clip(1.5 * err, -cap, cap))


def place(sim, r: int, x: float, y: float, yaw: float):
    o = r * sim.nq
    q = sim._q0[o : o + sim.nq].copy()
    q[0], q[1] = x, y
    q[3:7] = (0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2))
    sim.set_pose(r, q)


def simulate(sim, starts, seconds: float, command):
    """Fresh scene, robots at `starts`, SETTLE_S of standing, then `seconds` of
    `command(r, t, x, y, yaw) -> (forward, sideways, yaw rate)`. Returns per robot the
    samples (t, x, y, yaw unwrapped, cos of lean, on ice) up to the tick it went down, and
    when that was (None if it stayed up)."""
    sim.restore()
    for r, (x, y, yaw) in enumerate(starts):
        place(sim, r, x, y, yaw)
    n = sim.n
    cmd = np.zeros((n, 3), dtype=np.float32)
    traj = [[] for _ in range(n)]
    fell = [None] * n
    last = [s[2] for s in starts]
    for i in range(-int(SETTLE_S / DT), int(seconds / DT)):
        t = i * DT
        for r in range(n):
            x, y, yaw = sim.pose(r)
            yaw = last[r] + wrap(yaw - last[r])
            last[r] = yaw
            if sim.down[r]:
                if fell[r] is None:
                    fell[r] = t
                cmd[r] = 0
                continue
            if t >= 0:
                traj[r].append((t, x, y, yaw, sim.tilt_cos(r), sim.on_ice(r)))
                cmd[r] = command(r, t, x, y, yaw)
            else:
                cmd[r] = (0.0, 0.0, hold(wrap(starts[r][2] - yaw), 0.5))
        sim.step(cmd)
    return traj, fell


def line_stats(tr, fell, yaw0: float, travel: float, t0: float, t1: float, surf: str) -> dict:
    """Figures for a straight stretch between t0 and t1 of a run: `travel` is the direction
    it was told to move in, `yaw0` the way it faced. Stops where it fell or left its surface."""
    out = {"fell": int(fell is not None), "tf": None if fell is None else round(fell, 2)}
    want_ice = surf == "ice"
    left = next((s[0] for s in tr if s[0] >= t0 and s[5] != want_ice), None) if surf else None  # surf "": it is meant to change surface
    end = min(t1, tr[-1][0] if tr else t0, left if left is not None else t1)
    seg = [s for s in tr if t0 <= s[0] <= end]
    out["left"] = None if left is None else round(left, 2)
    if len(seg) < 2:
        return out | {"dist": 0.0, "spd": None, "lat": 0.0, "dyaw": 0.0, "tilt": 0.0}
    a = (math.cos(travel), math.sin(travel))
    nl = (-math.sin(yaw0), math.cos(yaw0))
    p0 = seg[0]

    def along(s):
        return (s[1] - p0[1]) * a[0] + (s[2] - p0[2]) * a[1]

    late = [s for s in seg if s[0] >= t0 + 2.0]
    spd = (along(late[-1]) - along(late[0])) / (late[-1][0] - late[0][0]) if len(late) > 50 else None
    out["dist"] = round(along(seg[-1]), 2)
    out["spd"] = None if spd is None else round(spd, 3)
    out["lat"] = round((seg[-1][1] - p0[1]) * nl[0] + (seg[-1][2] - p0[2]) * nl[1], 2)
    out["dyaw"] = round(math.degrees(seg[-1][3] - p0[3]), 1)
    out["tilt"] = round(math.degrees(math.acos(max(-1.0, min(1.0, min(s[4] for s in seg))))), 1)
    return out


def emit(seed: int, kind: str, r: int, **fields):
    print("WB " + json.dumps({"k": kind, "surf": SURF[r], "seed": seed, **fields}), flush=True)


def build(seed: int):
    from sim.g1sim import G1Sim
    from sim.world import ICE, ICE_MU, SNOW_MU

    sim = G1Sim([(*SNOW_AT, 0.0), (*ICE_AT, 0.0)], [ICE], snow_mu=SNOW_MU, ice_mu=ICE_MU, seed=seed)
    print(f"seed {seed}: scene built; snow {SNOW_MU}, ice {ICE_MU}", flush=True)
    return sim


def measure2(sim, seed: int):
    sign = 1.0 if seed % 2 == 0 else -1.0
    far = [(*SNOW_AT, 0.0), (2.0, 0.0, 0.0)]  # robot 1 near the start of the ice, with the length of it ahead

    # swap2: out of a forward walk into reverse
    for fv, v, pause in ((0.5, 0.2, 0.0), (0.5, 0.4, 0.0), (0.8, 0.2, 0.0), (0.8, 0.3, 0.0), (0.8, 0.4, 0.0), (0.8, 0.3, 1.0), (0.8, 0.3, 0.5)):

        def command(r, t, x, y, yaw, fv=fv, v=v, pause=pause):
            return (fv if t < 4.0 else 0.0 if t < 4.0 + pause else -v, 0.0, hold(wrap(0.0 - yaw)))

        traj, fell = simulate(sim, far, 11.0, command)
        for r in range(sim.n):
            emit(seed, "swap2", r, fv=fv, v=v, pause=pause, **line_stats(traj[r], fell[r], 0.0, math.pi, 4.0 + pause, 11.0, SURF[r]))

    # back2: the whole "back", out of a walk or from standing, at the speeds a walk may have
    for start, v in (("walk", 0.5), ("walk", 0.8), ("stand", 0.8)):
        t_cmd = 4.0 if start == "walk" else 0.0
        state = [{"turning": True, "t_turn": None, "at": None} for _ in range(sim.n)]

        def command(r, t, x, y, yaw, v=v, t_cmd=t_cmd, state=state):
            if t < t_cmd:
                return (0.8, 0.0, hold(wrap(0.0 - yaw)))
            err = math.pi * sign - yaw
            st = state[r]
            if st["at"] is None:
                st["at"] = (x, y)
            if st["turning"] and abs(err) < 0.3:
                st["turning"], st["t_turn"] = False, t
            if st["turning"]:
                return (0.0, 0.0, sign * 0.8 if abs(err) > 1.0 else hold(err))
            return (v, 0.0, hold(err))

        at_start = [(*SNOW_AT, 0.0), (5.0 if start == "walk" else 8.0, 0.0, 0.0)]  # so that the walk back stays on the ice
        traj, fell = simulate(sim, at_start, t_cmd + 11.0, command)
        for r in range(sim.n):
            tt, at = state[r]["t_turn"], state[r]["at"]
            turn = [s for s in traj[r] if s[0] >= t_cmd and (tt is None or s[0] <= tt)]
            wander = round(max((math.hypot(s[1] - at[0], s[2] - at[1]) for s in turn), default=0.0), 2) if at else None
            stats = line_stats(traj[r], fell[r], math.pi, math.pi, tt, t_cmd + 11.0, SURF[r]) if tt is not None else {"fell": int(fell[r] is not None), "tf": fell[r]}
            emit(seed, "back2", r, start=start, v=v, t_turn=None if tt is None else round(tt - t_cmd, 2), wander=wander, **stats)

    # revturn: reverse while the heading controller takes out 0.6 rad
    def command(r, t, x, y, yaw):
        return (-0.3, 0.0, hold(wrap(0.6 * sign - yaw)))

    mid = [(*SNOW_AT, 0.0), (*ICE_MID, 0.0)]
    traj, fell = simulate(sim, mid, 8.0, command)
    for r in range(sim.n):
        t10 = next((s[0] for s in traj[r] if abs(0.6 * sign - s[3]) < 0.1), None)
        emit(seed, "revturn", r, fell=int(fell[r] is not None), tf=None if fell[r] is None else round(fell[r], 2), t10=None if t10 is None else round(t10, 2),
             tilt=round(math.degrees(math.acos(max(-1.0, min(1.0, min((s[4] for s in traj[r]), default=1.0))))), 1))  # fmt: skip

    # revlong: 22 s in reverse
    starts = [(*SNOW_AT, 0.0), (*ICE_AT, 0.0)]
    for v in (0.2, 0.3):

        def command(r, t, x, y, yaw, v=v):
            return (-v, 0.0, hold(wrap(0.0 - yaw)))

        traj, fell = simulate(sim, starts, 22.0, command)
        for r in range(sim.n):
            tr = traj[r]
            t3 = next((s[0] for s in tr if math.hypot(s[1] - starts[r][0], s[2] - starts[r][1]) >= 3.0), None)
            emit(seed, "revlong", r, v=v, t3=None if t3 is None else round(t3, 2), **line_stats(tr, fell[r], 0.0, math.pi, 0.0, 22.0, SURF[r]))
    print(f"RESULT seed {seed}: part 2 measured", flush=True)


def measure3(sim, seed: int):
    sign = 1.0 if seed % 2 == 0 else -1.0
    near = [(*SNOW_AT, 0.0), (2.0, 0.0, 0.0)]

    for v in (0.5, 0.65, 0.8):

        def command(r, t, x, y, yaw, v=v):
            return (v, 0.0, hold(wrap(0.0 - yaw)))

        traj, fell = simulate(sim, near, 8.0, command)
        for r in range(sim.n):
            emit(seed, "fwd3", r, v=v, **line_stats(traj[r], fell[r], 0.0, 0.0, 0.0, 8.0, SURF[r]))

    for fv in (0.5, 0.8):

        def command(r, t, x, y, yaw, fv=fv):
            return (fv, 0.0, hold(wrap(0.0 - yaw))) if t < 4.0 else (0.0, 0.0, hold(wrap(0.0 - yaw), 0.5))

        traj, fell = simulate(sim, near, 9.0, command)
        for r in range(sim.n):
            tr = traj[r]
            at4 = next((s for s in tr if s[0] >= 4.0), None)
            slid = round(math.hypot(tr[-1][1] - at4[1], tr[-1][2] - at4[2]), 2) if at4 else None
            emit(seed, "stop3", r, fv=fv, fell=int(fell[r] is not None), tf=None if fell[r] is None else round(fell[r], 2), before=int(fell[r] is not None and fell[r] < 4.0), slid=slid,
                 tilt=round(math.degrees(math.acos(max(-1.0, min(1.0, min((s[4] for s in tr if s[0] >= 4.0), default=1.0))))), 1))  # fmt: skip

    for fv, pause in ((0.5, 0.0), (0.5, 1.0), (0.8, 0.0), (0.8, 1.0)):
        state = [{"turning": True, "t_turn": None, "at": None} for _ in range(sim.n)]

        def command(r, t, x, y, yaw, fv=fv, pause=pause, state=state):
            if t < 4.0:
                return (fv, 0.0, hold(wrap(0.0 - yaw)))
            st = state[r]
            if st["at"] is None:
                st["at"] = (x, y)
            if t < 4.0 + pause:
                return (0.0, 0.0, 0.0)
            err = math.pi * sign - yaw
            if st["turning"] and abs(err) < 0.3:
                st["turning"], st["t_turn"] = False, t
            if st["turning"]:
                return (0.0, 0.0, sign * 0.8 if abs(err) > 1.0 else hold(err))
            return (0.5, 0.0, hold(err))

        at_start = [(*SNOW_AT, 0.0), (5.0, 0.0, 0.0)]
        traj, fell = simulate(sim, at_start, 16.0, command)
        for r in range(sim.n):
            tt, at = state[r]["t_turn"], state[r]["at"]
            turn = [s for s in traj[r] if s[0] >= 4.0 and (tt is None or s[0] <= tt)]
            wander = round(max((math.hypot(s[1] - at[0], s[2] - at[1]) for s in turn), default=0.0), 2) if at else None
            stats = line_stats(traj[r], fell[r], math.pi, math.pi, tt, 16.0, SURF[r]) if tt is not None else {"fell": int(fell[r] is not None), "tf": fell[r]}
            emit(seed, "back3", r, fv=fv, pause=pause, before=int(fell[r] is not None and fell[r] < 4.0), t_turn=None if tt is None else round(tt - 4.0 - pause, 2), wander=wander, **stats)
    print(f"RESULT seed {seed}: part 3 measured", flush=True)


def measure(sim, seed: int):  # noqa: PLR0915
    starts = [(*SNOW_AT, 0.0), (*ICE_AT, 0.0)]

    # rev: reverse along the heading, then stand
    for holding, speeds in ((1, REV_SPEEDS), (0, RAW_SPEEDS)):
        for v in speeds:

            def command(r, t, x, y, yaw, v=v, holding=holding):
                if t >= WALK_S:
                    return (0.0, 0.0, hold(wrap(0.0 - yaw), 0.5))
                return (-v, 0.0, hold(wrap(0.0 - yaw)) if holding else 0.0)

            traj, fell = simulate(sim, starts, WALK_S + STAND_S, command)
            for r in range(sim.n):
                emit(seed, "rev", r, hold=holding, v=v, **line_stats(traj[r], fell[r], 0.0, math.pi, 0.0, WALK_S, SURF[r]))

    # turn: 180 degrees, on the spot (v 0) or in an arc (v > 0)
    sign = 1.0 if seed % 2 == 0 else -1.0
    mid = [(*SNOW_AT, 0.0), (*ICE_MID, 0.0)]
    for v, cap in ((0.0, 0.8), (0.0, 0.5), (0.2, 0.8), (0.5, 0.8)):

        def command(r, t, x, y, yaw, v=v, cap=cap):
            err = math.pi * sign - yaw  # the target is half a turn on, in the chosen direction; yaw is unwrapped
            return (v, 0.0, sign * cap if abs(err) > 1.0 else hold(err, cap))

        traj, fell = simulate(sim, mid, 12.0, command)
        for r in range(sim.n):
            tr = traj[r]
            errs = [abs(math.pi * sign - s[3]) for s in tr]
            t15 = next((s[0] for s, e in zip(tr, errs) if e < 0.15), None)
            t30 = next((s[0] for s, e in zip(tr, errs) if e < 0.3), None)
            upto = [s for s in tr if t15 is None or s[0] <= t15]
            x0, y0 = mid[r][0], mid[r][1]
            emit(seed, "turn", r, v=v, cap=cap, fell=int(fell[r] is not None), tf=None if fell[r] is None else round(fell[r], 2),
                 t30=None if t30 is None else round(t30, 2), t15=None if t15 is None else round(t15, 2),
                 wander=round(max((math.hypot(s[1] - x0, s[2] - y0) for s in upto), default=0.0), 2),
                 off=round(math.hypot(upto[-1][1] - x0, upto[-1][2] - y0), 2) if upto else None,
                 end_err=round(math.degrees(errs[-1]), 1) if errs else None,
                 tilt=round(math.degrees(math.acos(max(-1.0, min(1.0, min((s[4] for s in tr), default=1.0))))), 1))  # fmt: skip

    # back: turn on the spot, then walk the other way
    state = [{"turning": True, "t_turn": None} for _ in range(sim.n)]

    def command(r, t, x, y, yaw):
        err = math.pi * sign - yaw
        st = state[r]
        if st["turning"] and abs(err) < 0.3:
            st["turning"], st["t_turn"] = False, t
        if st["turning"]:
            return (0.0, 0.0, sign * 0.8 if abs(err) > 1.0 else hold(err))
        return (0.5, 0.0, hold(err))

    traj, fell = simulate(sim, mid, 13.0, command)
    for r in range(sim.n):
        tt = state[r]["t_turn"]
        stats = line_stats(traj[r], fell[r], math.pi, math.pi, tt, 13.0, SURF[r]) if tt is not None else {"fell": int(fell[r] is not None), "tf": fell[r]}
        emit(seed, "back", r, t_turn=None if tt is None else round(tt, 2), **stats)

    # edge: reverse across the edge of the ice, both ways
    edge = [(-1.2, 1.5, math.pi), (1.2, -1.5, 0.0)]  # robot 0 backs onto the ice (+x), robot 1 backs off it (-x)
    for v in (0.2, 0.3, 0.5):

        def command(r, t, x, y, yaw, v=v):
            return (-v, 0.0, hold(wrap(edge[r][2] - yaw)))

        traj, fell = simulate(sim, edge, 10.0, command)
        for r in range(sim.n):
            tr = traj[r]
            start_ice = bool(tr[0][5]) if tr else None
            crossed = next((s[0] for s in tr if s[5] != start_ice), None)
            s = line_stats(tr, fell[r], edge[r][2], edge[r][2] + math.pi, 0.0, 10.0, "")
            s.pop("left", None)
            emit(seed, "edge", r, v=v, way="snow->ice" if r == 0 else "ice->snow", crossed=None if crossed is None else round(crossed, 2),
                 x_end=round(tr[-1][1], 2) if tr else None, **s)  # fmt: skip

    # swap: forward straight into reverse, and reverse straight into forward
    for first, v in (("fwd", 0.3), ("fwd", 0.5), ("rev", 0.3)):

        def command(r, t, x, y, yaw, first=first, v=v):
            forward = (t < 4.0) == (first == "fwd")
            return (0.5 if forward else -v, 0.0, hold(wrap(0.0 - yaw)))

        sw = [(*SNOW_AT, 0.0), (*ICE_MID, 0.0)]
        traj, fell = simulate(sim, sw, 10.0, command)
        for r in range(sim.n):
            s = line_stats(traj[r], fell[r], 0.0, math.pi if first == "fwd" else 0.0, 4.0, 10.0, SURF[r])
            emit(seed, "swap", r, first=first, v=v, **s)
    print(f"RESULT seed {seed}: part 1 measured", flush=True)


# --------------------------------------------------------------------------- tables


def med(xs) -> str:
    xs = [x for x in xs if x is not None]
    if not xs:
        return "-"
    return f"{statistics.median(xs):.2f} ({min(xs):.2f}..{max(xs):.2f})"


def aggregate(paths: list[str]) -> int:
    rows = []
    for p in paths:
        for line in Path(p).read_text(errors="replace").splitlines():
            if line.startswith("WB "):
                rows.append(json.loads(line[3:]))
    if not rows:
        print("no WB lines found")
        return 2
    seeds = sorted({r["seed"] for r in rows})
    print(f"\n===== walking in reverse and turning around: {len(seeds)} seed(s) {seeds[0]}..{seeds[-1]}, {len(rows)} runs")
    print("figures are median (smallest..largest) over the seeds; `fell` counts runs")

    def table(title: str, kind: str, keys: tuple, cols: list[tuple[str, str]], note: str = ""):
        print(f"\n--- {title}")
        if note:
            print(note)
        groups: dict = {}
        for r in rows:
            if r["k"] == kind:
                groups.setdefault(tuple(r.get(k) for k in keys) + (r["surf"],), []).append(r)
        for g in sorted(groups, key=lambda g: tuple(str(x) for x in g)):
            rs = groups[g]
            fell = [r for r in rs if r.get("fell")]
            early = [r for r in rs if r.get("before")]  # down in the forward walk, before the command that is being measured
            head = " ".join(f"{k}={v}" for k, v in zip(keys, g)) + f" {g[-1]:<4}"
            fall = f"fell {len(fell)}/{len(rs)}" + (f" at {med([r.get('tf') for r in fell])} s, after {med([r.get('dist') for r in fell])} m" if fell else "")
            if any("before" in r for r in rs):
                fall += f" ({len(early)} of them in the forward walk before the command; {len(fell) - len(early)} of the other {len(rs) - len(early)} after it)"
            left = [r for r in rs if r.get("left") is not None]
            print(f"TABLE {kind} {head} | {fall} | " + " | ".join(f"{name} {med([r.get(k) for r in rs])}" for name, k in cols)
                  + (f" | left its surface in {len(left)} run(s)" if left else ""))  # fmt: skip

    kinds = {r["k"] for r in rows}

    def table(title, kind, keys, cols, note="", _table=table):  # only the parts that were run
        if kind in kinds:
            _table(title, kind, keys, cols, note)

    table("reverse, heading held (12 s, then a stop)", "rev", ("hold", "v"), [("speed m/s", "spd"), ("dist m", "dist"), ("sideways m", "lat"), ("turned deg", "dyaw"), ("lean deg", "tilt")],
          "hold=1: the walking heading controller; hold=0: yaw rate 0. `speed` is to be compared with v.")  # fmt: skip
    table("turning 180 degrees (v 0: on the spot; v > 0: an arc)", "turn", ("v", "cap"), [("to 0.3 rad s", "t30"), ("to 0.15 rad s", "t15"), ("wandered m", "wander"), ("ended off m", "off"), ("error at 12 s deg", "end_err"), ("lean deg", "tilt")])  # fmt: skip
    table("back: turn on the spot, then walk at 0.5 m/s", "back", (), [("turn s", "t_turn"), ("speed m/s", "spd"), ("sideways m", "lat"), ("lean deg", "tilt")])
    table("reverse across the edge of the ice", "edge", ("way", "v"), [("crossed at s", "crossed"), ("speed m/s", "spd"), ("dist m", "dist"), ("sideways m", "lat"), ("lean deg", "tilt")])
    table("forward straight into reverse (first=fwd) and reverse straight into forward (first=rev)", "swap", ("first", "v"), [("speed m/s", "spd"), ("dist m", "dist"), ("lean deg", "tilt")])
    table("forward at fv, then reverse at v (after standing `pause` s)", "swap2", ("fv", "v", "pause"), [("speed m/s", "spd"), ("dist m", "dist"), ("lean deg", "tilt")])
    table("back out of a walk at 0.8 m/s or from standing: turn on the spot, then walk at v", "back2", ("start", "v"), [("turn s", "t_turn"), ("wandered m", "wander"), ("speed m/s", "spd"), ("sideways m", "lat"), ("lean deg", "tilt")])
    table("reverse at 0.3 m/s while turning 0.6 rad", "revturn", (), [("to 0.1 rad s", "t10"), ("lean deg", "tilt")])
    table("forward from standing, as a walk always was (8 s)", "fwd3", ("v",), [("speed m/s", "spd"), ("dist m", "dist"), ("lean deg", "tilt")])
    table("forward at fv for 4 s, then stand", "stop3", ("fv",), [("slid m", "slid"), ("lean deg", "tilt")])
    table("back out of a forward walk at fv: stand `pause` s, turn on the spot, walk at 0.5 m/s", "back3", ("fv", "pause"), [("turn s", "t_turn"), ("wandered m", "wander"), ("speed m/s", "spd"), ("lean deg", "tilt")])
    table("reverse for 22 s", "revlong", ("v",), [("3 m after s", "t3"), ("speed m/s", "spd"), ("dist m", "dist"), ("sideways m", "lat"), ("turned deg", "dyaw"), ("lean deg", "tilt")])
    bad = [r for r in rows if r.get("fell")]
    print(f"\nRESULT walk-back measurement: {len(rows)} runs over {len(seeds)} seeds, {len(bad)} ended with the robot down")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--aggregate":
        sys.exit(aggregate(sys.argv[2:]))
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2600
    parts = sys.argv[2] if len(sys.argv) > 2 else "123"
    scene = build(seed)
    if "1" in parts:
        measure(scene, seed)
    if "2" in parts:
        measure2(scene, seed)
    if "3" in parts:
        measure3(scene, seed)
    print(f"RESULT seed {seed}: measured", flush=True)
