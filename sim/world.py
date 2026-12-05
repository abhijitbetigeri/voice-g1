"""Two G1 humanoids on a snowfield with an ice sheet, driven by spoken intents.

Physics is the Newton-shipped G1 29-DoF walking policy under MuJoCo's C engine
(vendored from himalaya-hack/newton_track, see sim/vendor). This file adds the
behaviours a voice agent asks for:

  walk      policy walks forward, holding a heading (onto the ice if asked)
  stop      policy stands still
  fall      a hard shove at the pelvis while the policy is running; it falls for real
  get_up    KEYFRAMED recovery: the pose is interpolated from where it lies to standing,
            then handed back to the policy. The policy has no get-up skill; this is
            animation, not learned control. Say so if anyone asks.
  come_to   policy walks to a spot beside another robot (closed-loop go-to)
  together  two robots walk side by side, the follower holding formation

Which command is allowed in which mode comes from the transition table that the
Bend program in gate/ computes (see gate/LAWS.bend). Python only executes.
"""

from __future__ import annotations

import math
import threading
import time
from pathlib import Path

import numpy as np

import sys

sys.path.insert(0, str(Path(__file__).parent / "vendor"))

from fleet_sim import FleetSim, IcePatch, quat_rotate  # noqa: E402
from g1_newton import DECIMATION, SIM_HZ  # noqa: E402

from .gate import Gate  # noqa: E402

NAMES = ["alpha", "bravo"]
ICE = IcePatch(x=6.0, y=0.0, hx=6.0, hy=3.0)  # x 0..12, y -3..3
ICE_MU = 0.2  # cold dry ice. The policy walks here; at 0.1 it falls on every seed (NEWTON_TRACK.md)
SNOW_MU = 0.4
STARTS = [(-1.0, 0.0, 0.0), (-2.5, 4.5, 0.0)]  # alpha at the ice edge, bravo off to the side on snow

WALK_SPEED = 0.5
GETUP_S = 2.4
PUSH_N = 420.0
PUSH_S = 0.25


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def slerp(q0: np.ndarray, q1: np.ndarray, t: float) -> np.ndarray:
    d = float(np.dot(q0, q1))
    if d < 0:
        q1, d = -q1, -d
    if d > 0.9995:
        q = q0 + t * (q1 - q0)
        return q / np.linalg.norm(q)
    th = math.acos(d)
    return (math.sin((1 - t) * th) * q0 + math.sin(t * th) * q1) / math.sin(th)


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Refusal(Exception):
    """A command the gate allowed for this robot but that cannot be carried out (bad target, callee unable)."""


class VoiceSim(FleetSim):
    """FleetSim with an external-force hook and a kinematic override for the get-up."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.pelvis = [
            r * self.bodies_per_robot + next(i for i, lbl in enumerate(self.model.body_label[: self.bodies_per_robot]) if lbl.endswith("/pelvis"))
            for r in range(self.n)
        ]
        self.forces: dict[int, np.ndarray] = {}  # robot -> world force at the pelvis, N
        self._q0 = self._q.copy()

    def restore(self):
        """Back to the start pose without rebuilding the model (a rebuild takes seconds)."""
        self._q = self._q0.copy()
        self._qd = np.zeros_like(self._qd)
        self.state_0.joint_q.assign(self._q)
        self.state_0.joint_qd.assign(self._qd)
        self.prev_act[:] = 0
        self.down[:] = False
        self.slip[:] = 0
        self.forces.clear()

    def set_pose(self, r: int, q: np.ndarray):
        """Teleport robot r to coordinates q (7 + nj) with zero velocity. Get-up only."""
        o, v = r * self.nq, r * self.nv
        self._q[o : o + self.nq] = q
        self._qd[v : v + self.nv] = 0.0
        self.state_0.joint_q.assign(self._q)
        self.state_0.joint_qd.assign(self._qd)

    def step(self, commands: np.ndarray):
        nj, nq, nv = self.nj, self.nq, self.nv
        targets = np.zeros(self.n * nq, dtype=np.float32)
        obs = np.zeros(12 + 3 * nj, dtype=np.float32)
        for r in range(self.n):
            qo, vo = r * nq, r * nv
            jq = self._q[qo + 7 : qo + nq]
            if self.down[r]:
                targets[qo + 7 : qo + nq] = jq
                continue
            quat = self._q[qo + 3 : qo + 7]
            obs[0:3] = quat_rotate_inv(quat, self._qd[vo : vo + 3])
            obs[3:6] = quat_rotate_inv(quat, self._qd[vo + 3 : vo + 6])
            obs[6:9] = quat_rotate_inv(quat, np.array([0.0, 0.0, -1.0]))
            obs[9:12] = commands[r]
            obs[12 : 12 + nj] = jq - self.default_q
            obs[12 + nj : 12 + 2 * nj] = self._qd[vo + 6 : vo + nv]
            obs[12 + 2 * nj :] = self.prev_act[r]
            self._obs.assign(obs[None, :])
            act = self.policy({self._in: self._obs})[self._out].numpy()[0]
            self.prev_act[r] = act
            targets[qo + 7 : qo + nq] = self.default_q + self.action_scale * act
        self.control.joint_target_q.assign(targets)

        bf = None
        if self.forces:
            bf = np.zeros((self.model.body_count, 6), dtype=np.float32)
            for r, f in self.forces.items():
                bf[self.pelvis[r], :3] = f
        dt = 1.0 / SIM_HZ
        for _ in range(DECIMATION):
            self.state_0.clear_forces()
            if bf is not None:
                self.state_0.body_f.assign(bf)
            self.solver.step(self.state_0, self.state_1, self.control, None, dt)
            self.state_0, self.state_1 = self.state_1, self.state_0
        self._q = self.state_0.joint_q.numpy()
        self._qd = self.state_0.joint_qd.numpy()
        self.t += 1
        self._update_slip()
        for r in range(self.n):
            if not self.down[r] and not self.upright(r):
                self.down[r] = True


def quat_rotate_inv(q, v):
    u, w = -q[:3], q[3]
    return v + 2.0 * np.cross(u, np.cross(u, v) + w * v)


class World:
    """Owns the sim and one behaviour per robot. Thread-safe: `command` from any thread,
    `tick` from the sim thread."""

    def __init__(self, seed: int = 0):
        self.lock = threading.RLock()
        self.gate = Gate()
        self.seed = seed
        self.events: list[dict] = []  # spoken-worthy happenings for the UI and the agent
        self.seq = 0
        self._build()

    def _build(self):
        if getattr(self, "sim", None) is None:
            self.sim = VoiceSim(STARTS, [ICE], snow_mu=SNOW_MU, ice_mu=ICE_MU, seed=self.seed)
        else:
            self.sim.restore()
        n = self.sim.n
        self.mode = ["idle"] * n
        self.cmd = np.zeros((n, 3), dtype=np.float32)
        self.heading = [s[2] for s in STARTS]
        self.timer = [0.0] * n
        self.speed = [WALK_SPEED] * n
        self.after: list[tuple | None] = [None] * n
        self.getup_from: list[np.ndarray | None] = [None] * n
        self.goto: list[dict | None] = [None] * n
        self.partner: list[int | None] = [None] * n
        self.anchor: list[tuple | None] = [None] * n  # where an idle robot stopped
        self.correcting = [False] * n
        self.t = 0.0

    # ------------------------------------------------------------- queries

    def idx(self, name: str) -> int:
        name = (name or "").strip().lower()
        if name not in NAMES:
            raise KeyError(f"no robot called '{name}'. Robots: {', '.join(NAMES)}")
        return NAMES.index(name)

    def status(self) -> dict:
        with self.lock:
            out = {}
            for r, name in enumerate(NAMES):
                x, y, yaw = self.sim.pose(r)
                out[name] = {
                    "mode": self.mode[r],
                    "x": round(x, 2),
                    "y": round(y, 2),
                    "yaw_deg": round(math.degrees(yaw)),
                    "on_ice": self.sim.on_ice(r),
                    "upright": not bool(self.sim.down[r]),
                }
            return out

    def describe(self) -> str:
        s = self.status()
        parts = []
        for name, v in s.items():
            where = "on the ice" if v["on_ice"] else "on snow"
            parts.append(f"{name.title()} is {v['mode'].replace('_', ' ')} {where} at x={v['x']}, y={v['y']}")
        return ". ".join(parts) + "."

    def _event(self, robot: str, text: str):
        self.seq += 1
        self.events.append({"seq": self.seq, "t": round(self.t, 2), "robot": robot, "text": text})
        self.events = self.events[-50:]

    # ------------------------------------------------------------- commands

    def command(self, robot: str, action: str, **kw) -> dict:
        """One spoken intent. Returns {ok, message} for the voice agent to read out."""
        with self.lock:
            try:
                r = self.idx(robot)
            except KeyError as e:
                return {"ok": False, "message": str(e)}
            name = NAMES[r].title()
            verdict = self.gate.decide(self.mode[r], action)
            if not verdict.allowed:
                return {"ok": False, "message": f"{name} can't {action.replace('_', ' ')} while {self.mode[r].replace('_', ' ')}. {verdict.hint}".strip()}
            fn = getattr(self, f"_do_{action}")
            try:
                msg = fn(r, **kw)
            except Refusal as e:
                return {"ok": False, "message": str(e)}
            self.mode[r] = verdict.next_mode
            self._event(NAMES[r], msg)
            return {"ok": True, "message": msg}

    def _clear(self, r: int):
        self.cmd[r] = 0
        self.goto[r] = None
        self.after[r] = None
        if self.partner[r] is not None:
            p = self.partner[r]
            self.partner[r] = None
            if self.partner[p] == r:
                self.partner[p] = None

    def _do_walk(self, r, surface: str = "", speed: float | None = None, direction: str = "forward") -> str:
        self._clear(r)
        x, y, yaw = self.sim.pose(r)
        if surface == "ice" and not self.sim.on_ice(r):
            self.heading[r] = math.atan2(ICE.y - y, ICE.x - x)
        elif abs(wrap(self.heading[r] - yaw)) > 0.6:
            self.heading[r] = yaw
        sp = float(speed) if speed else WALK_SPEED
        self.speed[r] = max(0.15, min(sp, 0.8))
        self.timer[r] = 0.0
        where = " onto the ice" if surface == "ice" else ""
        return f"{NAMES[r].title()} walking{where} at {self.speed[r]:.1f} m/s."

    def _do_stop(self, r) -> str:
        self._clear(r)
        self.heading[r] = self.sim.pose(r)[2]
        return f"{NAMES[r].title()} stopped."

    def _do_fall(self, r) -> str:
        self._clear(r)
        x, y, yaw = self.sim.pose(r)
        self.heading[r] = yaw if self.mode[r] != "walking" else self.heading[r]
        # Shove backward-left so it goes down onto its back, away from its own feet.
        f = np.array([-math.cos(yaw) * 0.9 + math.sin(yaw) * 0.3, -math.sin(yaw) * 0.9 - math.cos(yaw) * 0.3, 0.0])
        self.sim.forces[r] = (PUSH_N * f / np.linalg.norm(f)).astype(np.float32)
        self.cmd[r] = (0.6, 0.0, 0.0)  # keep it stepping into the slip
        self.timer[r] = 0.0
        return f"{NAMES[r].title()} is losing its footing."

    def _do_get_up(self, r, then_walk: bool = False) -> str:
        self._clear(r)
        o = r * self.sim.nq
        self.getup_from[r] = self.sim._q[o : o + self.sim.nq].copy()
        self.timer[r] = 0.0
        if then_walk:
            self.after[r] = ("walk", {})
        return f"{NAMES[r].title()} getting up" + (", then walking." if then_walk else ".")

    def _do_call(self, r, target: str = "", then_walk_together: bool = True) -> str:
        try:
            k = self.idx(target)
        except KeyError as e:
            raise Refusal(str(e)) from None
        if k == r:
            raise Refusal("A robot can't call itself.")
        verdict = self.gate.decide(self.mode[k], "come")
        if not verdict.allowed:
            raise Refusal(f"{NAMES[r].title()} radioed {NAMES[k].title()}, but {NAMES[k].title()} is {self.mode[k].replace('_', ' ')} and can't come. {verdict.hint}".strip())
        self._clear(k)
        self.goto[k] = {"leader": r, "together": bool(then_walk_together)}
        self.mode[k] = verdict.next_mode
        self.timer[k] = 0.0
        self._event(NAMES[k], f"{NAMES[k].title()}: copy, on my way to {NAMES[r].title()}.")
        tail = " Then they'll walk together." if then_walk_together else ""
        return f"{NAMES[r].title()} called {NAMES[k].title()}. {NAMES[k].title()} is on its way.{tail}"

    def reset(self):
        with self.lock:
            self._build()
            self._event("world", "Scene reset.")

    # ------------------------------------------------------------- control loop

    def tick(self):
        """Advance one 20 ms control step."""
        with self.lock:
            dt = 1.0 / 50
            sim = self.sim
            for r in range(sim.n):
                self.timer[r] += dt
                m = self.mode[r]
                x, y, yaw = sim.pose(r)
                if m == "falling":
                    if self.timer[r] > PUSH_S:
                        sim.forces.pop(r, None)
                    if sim.down[r]:
                        sim.forces.pop(r, None)
                        self.mode[r] = "down"
                        self.cmd[r] = 0
                        self._event(NAMES[r], f"{NAMES[r].title()} is down.")
                    elif self.timer[r] > 3.0:
                        sim.forces.pop(r, None)
                        self.mode[r] = "idle"
                        self.cmd[r] = 0
                        self._event(NAMES[r], f"{NAMES[r].title()} caught itself and is still standing.")
                elif m == "getting_up":
                    self._getup_step(r)
                elif m == "walking":
                    err = wrap(self.heading[r] - yaw)
                    self.cmd[r] = (self.speed[r], 0.0, float(np.clip(1.5 * err, -0.8, 0.8)))
                    if self.partner[r] is not None:
                        self._formation(r, self.partner[r])
                    if self.timer[r] > 40.0 or abs(y) > 8 or x > 14 or x < -8:
                        self._clear(r)
                        self.mode[r] = "idle"
                        self._event(NAMES[r], f"{NAMES[r].title()} reached the end of the field and stopped.")
                elif m == "coming":
                    self._goto_step(r)
                elif m == "idle":
                    # The policy creeps at zero command (measured -3.7 deg/s in yaw and about
                    # 0.6 cm/s in position, snow or ice). Hold the heading it stopped on, and
                    # step back to the spot it stopped on once it has drifted 25 cm.
                    if self.anchor[r] is None:
                        self.anchor[r] = (x, y)
                        self.correcting[r] = False
                    ex, ey = self.anchor[r][0] - x, self.anchor[r][1] - y
                    off = math.hypot(ex, ey)
                    self.correcting[r] = off > 0.25 or (self.correcting[r] and off > 0.06)
                    vx = vy = 0.0
                    if self.correcting[r]:
                        c, s_ = math.cos(yaw), math.sin(yaw)
                        vx = float(np.clip(1.2 * (c * ex + s_ * ey), -0.25, 0.25))
                        vy = float(np.clip(1.2 * (-s_ * ex + c * ey), -0.2, 0.2))
                    self.cmd[r] = (vx, vy, float(np.clip(1.5 * wrap(self.heading[r] - yaw), -0.5, 0.5)))
                elif m == "down":
                    self.cmd[r] = 0
                if self.mode[r] != "idle":
                    self.anchor[r] = None
                # a robot that topples on its own (slipped, bumped) is down whatever it was doing
                if sim.down[r] and self.mode[r] not in ("down", "getting_up", "falling"):
                    if self.mode[r] != "walking":
                        self.heading[r] = yaw
                    self._clear(r)
                    self.mode[r] = "down"
                    self._event(NAMES[r], f"{NAMES[r].title()} slipped and fell.")
            sim.step(self.cmd)
            self.t += dt

    def _getup_step(self, r: int):
        sim = self.sim
        q0 = self.getup_from[r]
        t = self.timer[r] / GETUP_S
        # Stand up facing the way it was going before it fell. The torso's own forward axis
        # is useless here: lying on its back it points at the sky.
        yaw = self.heading[r]
        q_up = np.array([0, 0, math.sin(yaw / 2), math.cos(yaw / 2)], dtype=np.float32)
        q = q0.copy()
        # Two beats: tuck the legs first (knees up, hips flexed), then rise to stand.
        crouch = sim.default_q.copy()
        a = ease(t / 0.45)
        b = ease((t - 0.45) / 0.55)
        joints = (1 - a) * q0[7:] + a * crouch
        joints = (1 - b) * joints + b * sim.default_q
        q[7:] = joints
        q[3:7] = slerp(q0[3:7].astype(np.float64), q_up.astype(np.float64), ease(t / 0.7)).astype(np.float32)
        q[2] = (1 - ease(t)) * q0[2] + ease(t) * 0.79
        sim.set_pose(r, q)
        if t >= 1.0:
            sim.down[r] = False
            sim.prev_act[r] = 0
            self.mode[r] = "idle"
            self._event(NAMES[r], f"{NAMES[r].title()} is back on its feet.")
            nxt, self.after[r] = self.after[r], None
            if nxt:
                self.command(NAMES[r], nxt[0], **nxt[1])

    def _beside(self, leader: int, me: int) -> tuple[float, float]:
        lx, ly, lyaw = self.sim.pose(leader)
        mx, my, _ = self.sim.pose(me)
        left = np.array([-math.sin(lyaw), math.cos(lyaw)])
        side = 1.0 if np.dot(np.array([mx - lx, my - ly]), left) >= 0 else -1.0
        p = np.array([lx, ly]) + side * 1.0 * left
        return float(p[0]), float(p[1])

    def _goto_step(self, r: int):
        g = self.goto[r]
        k = g["leader"]
        tx, ty = self._beside(k, r)
        x, y, yaw = self.sim.pose(r)
        dx, dy = tx - x, ty - y
        dist = math.hypot(dx, dy)
        if dist > 0.3:
            err = wrap(math.atan2(dy, dx) - yaw)
            v = 0.5 * max(0.0, math.cos(err)) * min(1.0, dist / 1.0) + 0.05
            self.cmd[r] = (v, 0.0, float(np.clip(1.5 * err, -0.8, 0.8)))
            if self.timer[r] > 40:
                self._clear(r)
                self.mode[r] = "idle"
                self._event(NAMES[r], f"{NAMES[r].title()} couldn't reach {NAMES[k].title()} and stopped.")
            return
        lyaw = self.sim.pose(k)[2]
        err = wrap(lyaw - yaw)
        if abs(err) > 0.15:
            self.cmd[r] = (0.0, 0.0, float(np.clip(1.5 * err, -0.6, 0.6)))
            return
        self.cmd[r] = 0
        self.goto[r] = None
        self.heading[r] = yaw
        self.mode[r] = "idle"
        self._event(NAMES[r], f"{NAMES[r].title()} reached {NAMES[k].title()}.")
        if g["together"]:
            self._walk_together(k, r)

    def _walk_together(self, leader: int, follower: int):
        if self.mode[leader] not in ("idle", "walking"):
            self._event(NAMES[follower], f"{NAMES[follower].title()} is waiting: {NAMES[leader].title()} is {self.mode[leader].replace('_', ' ')}.")
            return
        lyaw = self.heading[leader]
        for r in (leader, follower):
            self.goto[r] = None
            self.heading[r] = lyaw
            self.speed[r] = 0.4
            self.timer[r] = 0.0
            self.mode[r] = "walking"
        self.partner[follower] = leader
        self._event("world", f"{NAMES[leader].title()} and {NAMES[follower].title()} are walking together.")

    def _formation(self, me: int, leader: int):
        """Follower holds its slot beside the leader: lateral and along-track corrections."""
        lx, ly, lyaw = self.sim.pose(leader)
        x, y, yaw = self.sim.pose(me)
        if self.mode[leader] != "walking":
            self.cmd[me] = 0
            self.mode[me] = "idle"
            self.partner[me] = None
            return
        fwd = np.array([math.cos(lyaw), math.sin(lyaw)])
        left = np.array([-fwd[1], fwd[0]])
        d = np.array([x - lx, y - ly])
        side = 1.0 if d @ left >= 0 else -1.0
        along = float(d @ fwd)
        lat_err = side * 1.0 - float(d @ left)
        self.heading[me] = lyaw
        err = wrap(lyaw - yaw)
        self.cmd[me] = (
            float(np.clip(self.speed[leader] - 0.6 * along, 0.1, 0.7)),
            float(np.clip(0.8 * lat_err, -0.25, 0.25)),
            float(np.clip(1.5 * err, -0.8, 0.8)),
        )

    # ------------------------------------------------------------- streaming

    def frame(self) -> np.ndarray:
        """Body poses for the viewer: (n_bodies, 7) float32 of x y z qx qy qz qw."""
        with self.lock:
            return self.sim.state_0.body_q.numpy().astype(np.float32).copy()


class Runner(threading.Thread):
    """Runs the world in real time."""

    def __init__(self, world: World):
        super().__init__(daemon=True)
        self.world = world
        self.running = True

    def run(self):
        dt = 1.0 / 50
        nxt = time.perf_counter()
        while self.running:
            try:
                self.world.tick()
            except Exception as e:  # keep the demo alive; a bad tick resets the scene
                print("tick failed, resetting:", e, flush=True)
                self.world.reset()
            nxt += dt
            delay = nxt - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                nxt = time.perf_counter()
