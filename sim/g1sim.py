"""The physics scene: two policy-driven G1s, snow, an ice sheet, a cargo beam and two racks.

`G1Sim` extends the vendored `FleetSim` (sim/vendor) with what the voice tasks need:

  * a free rigid body, the cargo beam, resting on a rack, and a second rack to carry it to
  * an external-force hook (the shove that makes a robot fall)
  * an arm override: a task can hold the arm joints in a pose while the policy keeps the legs
  * grips: a spring-damper between a robot's wrist and a point on the beam. The G1's fingers
    cannot grasp, so this stands in for a gripper (think of a magnet). The beam's weight goes
    through these springs into the arms, so the walking policy really carries the load.
  * `set_pose` / `restore` for the keyframed get-up and for resetting the scene

The constructor repeats `FleetSim.__init__` (vendor commit b58b212) because the beam has to be
added to the model before it is finalized and the vendored constructor has no hook for that.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import warp as wp
import yaml

import newton
import newton.utils
from newton import JointTargetMode

sys.path.insert(0, str(Path(__file__).parent / "vendor"))

from fleet_sim import FleetSim, add_snowfield  # noqa: E402
from g1_collision import add_body_collisions  # noqa: E402
from g1_newton import CONE, DECIMATION, SIM_HZ, paint_g1  # noqa: E402

# Policy joint order (g1_29dof.yaml, 43 driven joints): legs 0-11, waist 12-14,
# left arm 15-21, left fingers 22-28, right arm 29-35, right fingers 36-42.
ARM_JOINTS = list(range(15, 43))
# (left, right) joint indices. The right hand's finger joints are mirrored: its fingers flex
# with positive angles where the left hand's flex with negative ones.
SHOULDER_PITCH = (15, 29)
ELBOWS = (18, 32)
WRIST_ROLL = (19, 33)
FINGERS_PROXIMAL = ((22, 24), (36, 38))  # index_0, middle_0
FINGERS_DISTAL = ((23, 25), (37, 39))  # index_1, middle_1
THUMB_1 = (27, 41)
THUMB_2 = (28, 42)
# Joints the policy is not shown while a task scripts the arms: wrists and fingers.
HIDDEN_JOINTS = list(range(19, 29)) + list(range(33, 43))
SIDES = ("left", "right")
HAND_LINKS = ("shoulder_pitch_link", "elbow_link", "wrist_yaw_link", "hand_index_0_link", "hand_index_1_link", "hand_middle_0_link", "hand_thumb_2_link")

# ---- cargo beam and racks (metres). The carry runs along +x.
BEAM_HX, BEAM_HY, BEAM_HZ = 0.03, 1.30, 0.03  # 2.6 m long, 6 cm square: a section a G1 hand can close on
BEAM_MASS = 6.0
# The beam rests with its underside here, so its centre is at 0.86 m: where a G1's hands are
# with its arms relaxed. Lower than that and the robot has to reach forward and down to get
# under it, which tips it over (seen at 0.80 m).
RACK_TOP = 0.83
LANE_Y = 0.5  # centre line of the carry: the robots stand at LANE_Y -/+ 0.5
PICK_X = 9.6  # on the ice
DROP_X = 12.8  # past the end of the ice, on snow
POST_DY = 1.18  # posts stand outside the two robots
POST_H = 0.06
BEAM_COLOR = (0.93, 0.62, 0.10)
POST_COLOR = (0.30, 0.34, 0.40)

# Where the bar sits in a hand, measured from the knuckles (the proximal finger joints):
# just behind them and one palm-thickness plus half a bar above the palm.
GRASP_BACK, GRASP_ABOVE = 0.012, 0.045

# Grip spring between each hand's grasp point and the beam, in the beam's own frame: stiff
# vertically (it carries the weight), softer fore-aft, and nearly free along the beam so two
# robots a few centimetres out of step do not fight each other through it.
GRIP_K = np.array([500.0, 60.0, 2500.0])
GRIP_D = np.array([25.0, 6.0, 45.0])
# The four wrists hold the beam along one line, which on its own leaves the beam free to
# roll about that line. A hand that clamps a beam resists that twist; this is that
# resistance, per grip, with the reaction torque going into the wrist.
# It is sized from the beam's own inertia about its long axis, so that the four grips together
# give a 50 rad/s, 0.7-damped twist mode whatever the beam's section. (Fixed values tuned for
# a thick beam made a thin one blow up: the force is applied explicitly each 5 ms substep.)
_BEAM_AXIS_INERTIA = BEAM_MASS * (BEAM_HX**2 + BEAM_HZ**2) / 3.0
GRIP_TWIST_K = 50.0**2 * _BEAM_AXIS_INERTIA / 4.0  # N m / rad per grip
GRIP_TWIST_D = 2.0 * 0.7 * 50.0 * _BEAM_AXIS_INERTIA / 4.0  # N m s / rad per grip


UP = np.array([0.0, 0.0, 1.0])


def quat_rotate_inv(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    u, w = -q[:3], q[3]
    return v + 2.0 * np.cross(u, np.cross(u, v) + w * v)


def quat_rotate(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    u, w = q[:3], q[3]
    return v + 2.0 * np.cross(u, np.cross(u, v) + w * v)


def post_positions() -> list[tuple[float, float]]:
    return [(x, LANE_Y + s * POST_DY) for x in (PICK_X, DROP_X) for s in (-1.0, 1.0)]


class G1Sim(FleetSim):
    def __init__(self, starts, patches=(), *, snow_mu: float, ice_mu: float, seed: int = 0):  # noqa: PLR0915
        self.n = len(starts)
        self.patches = list(patches)
        self.flush = False
        self.ground_bounds = None
        self.device = wp.get_device()
        asset_dir = newton.utils.download_asset("unitree_g1")
        with open(asset_dir / "rl_policies" / "g1_29dof.yaml", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        self.nj = nj = int(cfg["num_dofs"])
        self.action_scale = float(cfg["action_scale"])
        self.default_q = np.asarray(cfg["mjw_joint_pos"], dtype=np.float32)

        def new_builder():
            b = newton.ModelBuilder(up_axis=newton.Axis.Z)
            newton.solvers.SolverMuJoCo.register_custom_attributes(b)
            b.default_joint_cfg = newton.ModelBuilder.JointDofConfig(armature=0.1, limit_ke=1.0e2, limit_kd=1.0e0)
            b.default_shape_cfg.ke = 5.0e4
            b.default_shape_cfg.kd = 5.0e2
            b.default_shape_cfg.kf = 1.0e3
            b.default_shape_cfg.mu = 0.75
            b.rigid_gap = 0.0
            return b

        robot = new_builder()
        robot.add_usd(
            str(asset_dir / "usd" / "g1_isaac.usd"),
            xform=wp.transform(wp.vec3(0, 0, 0.8)),
            collapse_fixed_joints=False,
            enable_self_collisions=False,
            joint_ordering="dfs",
            hide_collision_shapes=True,
        )
        robot.approximate_meshes("convex_hull")
        paint_g1(robot, asset_dir)
        add_body_collisions(robot)
        for i in range(nj):
            robot.joint_target_ke[i + 6] = cfg["mjw_joint_stiffness"][i]
            robot.joint_target_kd[i + 6] = cfg["mjw_joint_damping"][i]
            robot.joint_armature[i + 6] = cfg["mjw_joint_armature"][i]
            robot.joint_target_mode[i + 6] = int(JointTargetMode.POSITION)
        self.bodies_per_robot = robot.body_count
        labels = [lbl.split("/")[-1] for lbl in robot.body_label]
        self.foot_local = [labels.index(name) for name in ("left_ankle_roll_link", "right_ankle_roll_link")]
        hand_local = [{name: labels.index(f"{side}_{name}") for name in HAND_LINKS} for side in SIDES]
        self.com_local = [np.asarray(robot.body_com[h["wrist_yaw_link"]], dtype=np.float64) for h in hand_local]
        pelvis_local = labels.index("pelvis")

        builder = new_builder()
        for _ in range(self.n):
            builder.add_builder(robot)
        robot_shapes = builder.shape_count

        # The cargo beam: one free body. Density, not mass, so it gets an inertia.
        volume = 8.0 * BEAM_HX * BEAM_HY * BEAM_HZ
        beam_cfg = newton.ModelBuilder.ShapeConfig(density=BEAM_MASS / volume, mu=0.8, ke=5.0e4, kd=5.0e2, kf=1.0e3)
        self.beam_rest = np.array([PICK_X, LANE_Y, RACK_TOP + BEAM_HZ], dtype=np.float32)
        self.beam_body = builder.add_body(xform=wp.transform(wp.vec3(*self.beam_rest.tolist()), wp.quat_identity()), label="cargo_beam")
        beam_shape = builder.add_shape_box(self.beam_body, hx=BEAM_HX, hy=BEAM_HY, hz=BEAM_HZ, cfg=beam_cfg, label="cargo_beam", color=BEAM_COLOR)
        # Hands pass under and around the beam while gripping it; contact between the two would
        # fight the grip springs. The beam still collides with the racks and the ground.
        for s in range(robot_shapes):
            builder.add_shape_collision_filter_pair(beam_shape, s)
        post_cfg = newton.ModelBuilder.ShapeConfig(mu=0.9, ke=5.0e4, kd=5.0e2, kf=1.0e3)
        for k, (px, py) in enumerate(post_positions()):
            builder.add_shape_box(
                body=-1, xform=wp.transform(wp.vec3(px, py, RACK_TOP / 2)), hx=POST_H, hy=POST_H, hz=RACK_TOP / 2,
                cfg=post_cfg, label=f"rack_post_{k}", color=POST_COLOR,
            )  # fmt: skip

        add_snowfield(builder, self.patches, snow_mu, ice_mu)
        self.nq, self.nv = 7 + nj, 6 + nj
        self.beam_q = self.n * self.nq  # the beam's 7 coordinates follow the robots'
        self.beam_v = self.n * self.nv
        if builder.joint_coord_count != self.beam_q + 7 or builder.joint_dof_count != self.beam_v + 6:
            raise RuntimeError(f"unexpected layout: {builder.joint_coord_count} coords / {builder.joint_dof_count} dofs")

        rng = np.random.default_rng(seed)
        q0 = np.zeros(self.beam_q + 7, dtype=np.float32)
        for r, (x, y, yaw) in enumerate(starts):
            o = r * self.nq
            q0[o : o + 3] = (x, y, 0.76)
            q0[o + 3 : o + 7] = (0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2))
            q0[o + 7 : o + self.nq] = self.default_q + rng.uniform(-0.03, 0.03, nj)
        q0[self.beam_q : self.beam_q + 3] = self.beam_rest
        q0[self.beam_q + 6] = 1.0
        builder.joint_q[:] = q0.tolist()

        self.model = builder.finalize()
        self.model.set_gravity((0.0, 0.0, -9.81))
        self.solver = newton.solvers.SolverMuJoCo(
            self.model, use_mujoco_cpu=True, solver="newton", cone=CONE, nconmax=80 * self.n + 40, njmax=320 * self.n + 160
        )
        self.state_0 = self.model.state()
        self.state_1 = self.model.state()
        self.control = self.model.control()
        self.control.joint_target_q = wp.zeros(self.beam_q + 7, dtype=wp.float32, device=self.device)
        newton.eval_fk(self.model, self.state_0.joint_q, self.state_0.joint_qd, self.state_0)

        from warp_nn.runtime import OnnxRuntime  # noqa: PLC0415

        self.policy = OnnxRuntime(str(asset_dir / "rl_policies" / "mjw_g1_29DOF.onnx"), device=self.device)
        self._in = self.policy.inputs[0].name
        self._out = self.policy.outputs[0].name
        self._obs = wp.zeros((1, 12 + 3 * nj), dtype=wp.float32, device=self.device)
        self.policy.prepare({self._in: self._obs})
        self.prev_act = np.zeros((self.n, nj), dtype=np.float32)
        self.down = np.zeros(self.n, dtype=bool)
        self.t = 0
        self._q = q0.copy()
        self._q0 = q0.copy()
        self._qd = np.zeros(self.beam_v + 6, dtype=np.float32)
        self.slip = np.zeros(self.n)

        self.pelvis = [r * self.bodies_per_robot + pelvis_local for r in range(self.n)]
        # per robot, per side: body index of each arm/hand link
        self.hand = [[{k: r * self.bodies_per_robot + i for k, i in h.items()} for h in hand_local] for r in range(self.n)]
        self.wrists = [[h["wrist_yaw_link"] for h in self.hand[r]] for r in range(self.n)]
        self.grasp_local = self._grasp_points_in_wrist_frame()
        self.forces: dict[int, np.ndarray] = {}  # robot -> world force at the pelvis, N
        self.arm_pose: list[np.ndarray | None] = [None] * self.n  # joint targets for ARM_JOINTS
        self.arm_blend = np.zeros(self.n)  # 0 = the policy's own arms, 1 = arm_pose
        self.grips: list[dict] = []
        self.grip_force = 0.0  # total upward force the grips put on the beam, N (low-passed)

    # -- poses ---------------------------------------------------------------

    def _push_state(self):
        self.state_0.joint_q.assign(self._q)
        self.state_0.joint_qd.assign(self._qd)

    def set_pose(self, r: int, q: np.ndarray):
        """Teleport robot r to coordinates q (7 + nj) with zero velocity. Get-up only."""
        o, v = r * self.nq, r * self.nv
        self._q[o : o + self.nq] = q
        self._qd[v : v + self.nv] = 0.0
        self._push_state()

    def restore(self):
        """Back to the start without rebuilding the model (a rebuild takes seconds)."""
        self._q = self._q0.copy()
        self._qd = np.zeros_like(self._qd)
        self._push_state()
        self.prev_act[:] = 0
        self.down[:] = False
        self.slip[:] = 0
        self.forces.clear()
        self.grips.clear()
        self.grip_force = 0.0
        self.arm_pose = [None] * self.n
        self.arm_blend[:] = 0

    def beam_pose(self) -> tuple[np.ndarray, np.ndarray]:
        """Position and quaternion (x y z w) of the beam."""
        return self._q[self.beam_q : self.beam_q + 3].copy(), self._q[self.beam_q + 3 : self.beam_q + 7].copy()

    def pitch(self, r: int) -> float:
        """Robot r's lean about its own lateral axis, rad. Positive is forward."""
        o = r * self.nq
        up = quat_rotate(self._q[o + 3 : o + 7], UP)
        yaw = self.pose(r)[2]
        return float(math.atan2(up[0] * math.cos(yaw) + up[1] * math.sin(yaw), up[2]))

    def tilt_cos(self, r: int) -> float:
        """Cosine of robot r's lean from vertical: 1 upright, 0 horizontal."""
        o = r * self.nq
        return float(quat_rotate(self._q[o + 3 : o + 7], UP)[2])

    def _grasp_points_in_wrist_frame(self) -> list[np.ndarray]:
        """Where a bar sits in each hand, as a fixed point in that hand's wrist frame.

        Built from the hand's own geometry at the start pose: the knuckle line (index and
        middle proximal joints), the direction the fingers point, and the palm normal, which
        is the side the thumb is on. Same for both robots.
        """
        bq = self.state_0.body_q.numpy()
        out = []
        for h in self.hand[0]:
            p = {k: bq[b][:3].astype(np.float64) for k, b in h.items()}
            knuckles = 0.5 * (p["hand_index_0_link"] + p["hand_middle_0_link"])
            fingers = p["hand_index_1_link"] - p["hand_index_0_link"]
            fingers /= np.linalg.norm(fingers)
            normal = np.cross(p["hand_index_0_link"] - p["hand_middle_0_link"], fingers)
            normal /= np.linalg.norm(normal)
            if normal @ (p["hand_thumb_2_link"] - knuckles) < 0:
                normal = -normal
            point = knuckles - GRASP_BACK * fingers + GRASP_ABOVE * normal
            out.append(quat_rotate_inv(bq[h["wrist_yaw_link"]][3:7].astype(np.float64), point - p["wrist_yaw_link"]))
        return out

    def grasp_points(self, r: int, bq: np.ndarray | None = None) -> np.ndarray:
        """World position of the grasp point of robot r's left and right hand."""
        bq = self.state_0.body_q.numpy() if bq is None else bq
        return np.array([bq[b][:3] + quat_rotate(bq[b][3:7], self.grasp_local[s]) for s, b in enumerate(self.wrists[r])])

    def arm_centres(self, r: int, bq: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
        """World positions of robot r's shoulder-pitch and elbow joints, left and right."""
        bq = self.state_0.body_q.numpy() if bq is None else bq
        return (
            np.array([bq[h["shoulder_pitch_link"]][:3] for h in self.hand[r]]),
            np.array([bq[h["elbow_link"]][:3] for h in self.hand[r]]),
        )

    def loads(self) -> list[list[float]]:
        """Upward force each hand puts on the beam, N, per robot [left, right] (low-passed)."""
        out = [[0.0, 0.0] for _ in range(self.n)]
        for g in self.grips:
            out[g["robot"]][g["side"]] = g["fz"]
        return out

    def beam_tilt(self) -> float:
        """How far the beam's long axis is from level, rad."""
        return float(math.asin(np.clip(quat_rotate(self.beam_pose()[1], np.array([0.0, 1.0, 0.0]))[2], -1.0, 1.0)))

    def beam_roll(self) -> float:
        """How far the beam's section has turned about its long axis, rad. 0 is upright.

        From how far up the beam's fore-aft axis and its top face point: positive when the
        forward edge is the higher one.
        """
        q = self.beam_pose()[1]
        return float(math.atan2(quat_rotate(q, np.array([1.0, 0.0, 0.0]))[2], quat_rotate(q, UP)[2]))

    # -- grips ---------------------------------------------------------------

    def grip(self, r: int):
        """Link both hands of robot r to the beam, each at its grasp point as it is right now."""
        bq = self.state_0.body_q.numpy()
        xb, qb = bq[self.beam_body][:3], bq[self.beam_body][3:7]
        for side, (b, point) in enumerate(zip(self.wrists[r], self.grasp_points(r, bq))):
            self.grips.append({"robot": r, "side": side, "wrist": b, "local": quat_rotate_inv(qb, point - xb), "fz": 0.0})

    def release(self, r: int | None = None):
        self.grips = [g for g in self.grips if r is not None and g["robot"] != r]

    def _grip_wrench(self, bf: np.ndarray) -> float:
        bq = self.state_0.body_q.numpy()
        bqd = self.state_0.body_qd.numpy()
        xb, qb = bq[self.beam_body][:3], bq[self.beam_body][3:7]
        vb, wb = bqd[self.beam_body][:3], bqd[self.beam_body][3:6]
        axis = quat_rotate(qb, np.array([0.0, 1.0, 0.0]))  # the beam's long axis
        up_b = quat_rotate(qb, UP)
        lift = 0.0
        for g in self.grips:
            arm = quat_rotate(qb, g["local"])
            qw = bq[g["wrist"]][3:7]
            reach = quat_rotate(qw, self.grasp_local[g["side"]])  # wrist origin to grasp point
            e = bq[g["wrist"]][:3] + reach - (xb + arm)
            ev = bqd[g["wrist"]][:3] + np.cross(bqd[g["wrist"]][3:6], reach) - (vb + np.cross(wb, arm))
            f = quat_rotate(qb, GRIP_K * quat_rotate_inv(qb, e) + GRIP_D * quat_rotate_inv(qb, ev))
            tau = (GRIP_TWIST_K * float(np.cross(up_b, UP) @ axis) - GRIP_TWIST_D * float(wb @ axis)) * axis
            bf[self.beam_body, :3] += f
            bf[self.beam_body, 3:] += np.cross(arm, f) + tau
            # the reaction acts on the hand at the grasp point; body forces apply at the link's COM
            lever = reach - quat_rotate(qw, self.com_local[g["side"]])
            bf[g["wrist"], :3] -= f
            bf[g["wrist"], 3:] -= tau + np.cross(lever, f)
            g["fz"] = 0.9 * g["fz"] + 0.1 * float(f[2])
            g["fx"] = 0.9 * g.get("fx", 0.0) + 0.1 * float(f[0])  # fore-aft force on the beam; the hand feels the opposite
            lift += float(f[2])
        return lift

    # -- stepping ------------------------------------------------------------

    def step(self, commands: np.ndarray):
        """commands: (n, 3) of forward m/s, lateral m/s, yaw rate rad/s, body frame."""
        nj, nq, nv = self.nj, self.nq, self.nv
        targets = np.zeros(self.beam_q + 7, dtype=np.float32)
        obs = np.zeros(12 + 3 * nj, dtype=np.float32)
        for r in range(self.n):
            qo, vo = r * nq, r * nv
            jq = self._q[qo + 7 : qo + nq]
            if self.down[r]:
                targets[qo + 7 : qo + nq] = jq  # a fallen robot goes limp at its current pose
                continue
            quat = self._q[qo + 3 : qo + 7]
            obs[0:3] = quat_rotate_inv(quat, self._qd[vo : vo + 3])
            obs[3:6] = quat_rotate_inv(quat, self._qd[vo + 3 : vo + 6])
            obs[6:9] = quat_rotate_inv(quat, np.array([0.0, 0.0, -1.0]))
            obs[9:12] = commands[r]
            obs[12 : 12 + nj] = jq - self.default_q
            obs[12 + nj : 12 + 2 * nj] = self._qd[vo + 6 : vo + nv]
            obs[12 + 2 * nj :] = self.prev_act[r]
            s = float(self.arm_blend[r]) if self.arm_pose[r] is not None else 0.0
            if s > 0:
                # The policy must not see the wrists and fingers a task is scripting. It was never
                # trained on closed fingers or turned wrists, and it reacts to them: closing the
                # hands made it roll its waist 6 degrees (measured). So while the arms are
                # overridden it is told those joints are where it last asked them to be, and still.
                # It DOES see its real shoulders and elbows. Hiding those too stopped it leaning
                # back against a load held out in front, and it pitched over when it set off.
                arm = np.asarray(HIDDEN_JOINTS)
                obs[12 + arm] = (1 - s) * obs[12 + arm] + s * self.action_scale * self.prev_act[r][arm]
                obs[12 + nj + arm] *= 1 - s
                # Of the shoulders and elbows it sees the average of left and right, not each
                # side. A robot standing slightly twisted while both hands stay on the bar has
                # one arm forward and one back; shown that, the policy turns further (it is how
                # its arms look mid-stride), which twists the arms more.
                for left, right in (SHOULDER_PITCH, ELBOWS):
                    for base in (12, 12 + nj):
                        mean = 0.5 * (obs[base + left] + obs[base + right])
                        obs[base + left] = (1 - s) * obs[base + left] + s * mean
                        obs[base + right] = (1 - s) * obs[base + right] + s * mean
            self._obs.assign(obs[None, :])
            act = self.policy({self._in: self._obs})[self._out].numpy()[0]
            self.prev_act[r] = act
            tq = self.default_q + self.action_scale * act
            if self.arm_pose[r] is not None and self.arm_blend[r] > 0:
                s = float(self.arm_blend[r])
                tq[ARM_JOINTS] = (1 - s) * tq[ARM_JOINTS] + s * self.arm_pose[r]
            targets[qo + 7 : qo + nq] = tq
        self.control.joint_target_q.assign(targets)

        bf = np.zeros((self.model.body_count, 6), dtype=np.float32)
        for r, f in self.forces.items():
            bf[self.pelvis[r], :3] = f
        external = bool(self.forces) or bool(self.grips)
        dt = 1.0 / SIM_HZ
        lift = 0.0
        for _ in range(DECIMATION):
            self.state_0.clear_forces()
            if self.grips:
                # Recomputed every 5 ms substep: at the 20 ms control step this spring on a 6 kg
                # beam is too stiff to integrate explicitly.
                step_bf = bf.copy()
                lift = self._grip_wrench(step_bf)
                self.state_0.body_f.assign(step_bf)
            elif external:
                self.state_0.body_f.assign(bf)
            self.solver.step(self.state_0, self.state_1, self.control, None, dt)
            self.state_0, self.state_1 = self.state_1, self.state_0
        self.grip_force = 0.8 * self.grip_force + 0.2 * lift if self.grips else 0.0
        self._q = self.state_0.joint_q.numpy()
        self._qd = self.state_0.joint_qd.numpy()
        self.t += 1
        self._update_slip()
        for r in range(self.n):
            if not self.down[r] and not self.upright(r):
                self.down[r] = True
