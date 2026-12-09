"""Le monde 3D S42 — un humanoïde articulé, des scènes nommées, une caméra.

MuJoCo steps the physics at 500 Hz; the policy acts at 50 Hz (ten substeps per
action).  Every observation is measured from the engine: root height and
orientation, root velocities in the body frame, the twenty joint angles and
velocities, foot contacts, a phase clock, the previous action, and (optionally)
a 48x48 grayscale camera image from the head.

Spawn jitter is seeded.  The same seed gives the same episode; a different
seed gives a different one.  The judge seeds are frozen in ``data/lab/s42``.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

import mujoco
import numpy as np

from .avatar import AvatarRig
from .humanoid import (
    ACTION_SCALE,
    AVATAR_JOINTS,
    AVATAR_START,
    JOINT_NAMES,
    PART_ORDER,
    RAMP_ANGLE,
    ROOM_HALF,
    ROOM_HEIGHT,
    SCENES,
    STANCE,
    build_xml,
    scene_description,
    scene_objects,
    terrain_height,
)

CONTROL_HZ = 50
PHYSICS_HZ = 500
OBSERVATION_SIZE = 1 + 3 + 3 + 3 + len(JOINT_NAMES) * 2 + 2 + 2 + len(JOINT_NAMES)
VISION_SIZE = 48

def occupancy(frame: np.ndarray, dark: int = 110) -> float:
    """Fraction of the head camera that is darker than the white room."""
    values = np.asarray(frame, dtype=np.uint8)
    if values.size == 0:
        return 0.0
    return float((values < dark).mean())


def motion(previous: np.ndarray | None, current: np.ndarray) -> float:
    """Mean absolute difference between two frames, in gray levels (0..255)."""
    if previous is None or np.shape(previous) != np.shape(current):
        return 0.0
    return float(np.abs(np.asarray(current, dtype=np.int16) - np.asarray(previous, dtype=np.int16)).mean())


PART_GEOM = {
    "pelvis": ("box", (0.135, 0.088, 0.070), (0.0, 0.0, 0.0)),
    "abdomen": ("capsule", (0.105, 0.090), (0.0, 0.0, 0.0)),
    "torso": ("box", (0.145, 0.090, 0.085), (0.0, 0.0, 0.02)),
    "chest": ("box", (0.175, 0.102, 0.145), (0.0, 0.0, 0.12)),
    "neck": ("capsule", (0.045, 0.045), (0.0, 0.0, 0.015)),
    "head": ("sphere", (0.105,), (0.0, 0.0, 0.09)),
    "upper_arm_l": ("capsule", (0.045, 0.095), (0.0, 0.0, -0.14)),
    "forearm_l": ("capsule", (0.040, 0.090), (0.0, 0.0, -0.13)),
    "hand_l": ("box", (0.035, 0.022, 0.055), (0.0, 0.0, -0.02)),
    "upper_arm_r": ("capsule", (0.045, 0.095), (0.0, 0.0, -0.14)),
    "forearm_r": ("capsule", (0.040, 0.090), (0.0, 0.0, -0.13)),
    "hand_r": ("box", (0.035, 0.022, 0.055), (0.0, 0.0, -0.02)),
    "thigh_l": ("capsule", (0.070, 0.120), (0.0, 0.0, -0.19)),
    "shin_l": ("capsule", (0.055, 0.125), (0.0, 0.0, -0.18)),
    "foot_l": ("box", (0.130, 0.050, 0.030), (0.04, 0.0, -0.03)),
    "thigh_r": ("capsule", (0.070, 0.120), (0.0, 0.0, -0.19)),
    "shin_r": ("capsule", (0.055, 0.125), (0.0, 0.0, -0.18)),
    "foot_r": ("box", (0.130, 0.050, 0.030), (0.04, 0.0, -0.03)),
}


class HumanoidWorld:
    """One episode of the 3D humanoid on a named scene."""

    action_size = len(JOINT_NAMES)
    observation_size = OBSERVATION_SIZE

    def __init__(
        self,
        scene: str = "flat",
        *,
        seed: int = 0,
        max_seconds: float = 10.0,
        task: str = "stand",
        vision: bool = False,
        vision_every: int = 5,
        ball_collides: bool = False,
        ball_static: bool = False,
        control_hz: int = CONTROL_HZ,
        physics_hz: int = PHYSICS_HZ,
        defer_vision: bool = False,
        avatar_path: str | None = None,
    ) -> None:
        if scene not in SCENES:
            raise ValueError(f"scène inconnue : {scene}")
        if physics_hz % control_hz:
            raise ValueError("physics_hz doit être un multiple de control_hz")
        self.scene = scene
        self.seed = int(seed)
        self.rng = np.random.default_rng(self.seed)
        self.task = task
        self.max_steps = int(round(max_seconds * control_hz))
        self.control_hz = int(control_hz)
        self.physics_hz = int(physics_hz)
        self.control_dt = 1.0 / control_hz
        self.substeps = physics_hz // control_hz
        self.vision_every = max(1, int(vision_every))
        self.ball_collides = bool(ball_collides)
        self.ball_static = bool(ball_static)
        self.avatar = AvatarRig.load(avatar_path) if avatar_path else None
        self.avatar_name = self.avatar.name if self.avatar else "mannequin"
        self.model = mujoco.MjModel.from_xml_string(
            build_xml(scene, ball_collides=ball_collides, ball_static=ball_static, avatar=self.avatar)
        )
        self.data = mujoco.MjData(self.model)
        if self.avatar is not None:
            self.avatar.bind(self.model)
            self.set_humanoid_visible(False)
        self.joint_ids = [self.model.joint(name).id for name in JOINT_NAMES]
        self.qpos_adr = np.array([self.model.jnt_qposadr[jid] for jid in self.joint_ids])
        self.dof_adr = np.array([self.model.jnt_dofadr[jid] for jid in self.joint_ids])
        self.act_ids = [self.model.actuator(f"act_{name}").id for name in JOINT_NAMES]
        self.root_qpos = int(self.model.jnt_qposadr[self.model.joint("root").id])
        self.root_dof = int(self.model.jnt_dofadr[self.model.joint("root").id])
        self.stance = np.asarray([STANCE[name] for name in JOINT_NAMES], dtype=np.float64)
        self.foot_geoms = {
            self.model.geom("foot_l_geom").id,
            self.model.geom("foot_r_geom").id,
        }
        if scene == "slope":
            self.terrain_geoms = {self.model.geom("ramp").id}
        elif scene == "step":
            self.terrain_geoms = {self.model.geom("floor").id, self.model.geom("step").id}
        else:
            self.terrain_geoms = {self.model.geom("floor").id}
            for item in scene_objects(scene):
                if any(self.model.geom(i).name == item["name"] for i in range(self.model.ngeom)):
                    self.terrain_geoms.add(self.model.geom(item["name"]).id)
        self.is_room = scene == "room"
        self.mocap_id = int(self.model.body("avatar").mocapid[0]) if self.is_room else -1
        self.avatar_qpos_adr = (
            np.array([self.model.jnt_qposadr[self.model.joint(name).id] for name in AVATAR_JOINTS])
            if self.is_room else np.zeros(0, dtype=int)
        )
        self.avatar_act_ids = (
            [self.model.actuator(f"act_{name}").id for name in AVATAR_JOINTS]
            if self.is_room else []
        )
        self.avatar_yaw = 0.0
        self.avatar_target = np.zeros(len(AVATAR_JOINTS), dtype=np.float64)
        # A GLFW context belongs to the thread that created it.  A session that
        # steps the body in a dedicated thread passes defer_vision=True and the
        # loop thread creates the renderer on first use.
        self.vision_enabled = bool(vision)
        self.renderer: mujoco.Renderer | None = None
        if vision and not defer_vision:
            self.renderer = mujoco.Renderer(self.model, height=VISION_SIZE, width=VISION_SIZE)
        self._prev_action = np.zeros(self.action_size, dtype=np.float64)
        self.last_frame: np.ndarray | None = None
        if self.is_room:
            # The head camera looks at the room, not at the robot's own torso:
            # the white-room perception must not count its own body as a visitor.
            self.set_humanoid_visible(False)
        self.avatar_entered_at: float | None = None
        self.reset()

    # ------------------------------------------------------------------ reset
    def reset(self, seed: int | None = None) -> np.ndarray:
        if seed is not None:
            self.seed = int(seed)
            self.rng = np.random.default_rng(self.seed)
        mujoco.mj_resetData(self.model, self.data)
        a = RAMP_ANGLE if self.scene == "slope" else 0.0
        spawn_x = 0.8 if self.scene == "slope" else 0.0
        x = spawn_x + float(self.rng.uniform(-0.02, 0.02))
        y = float(self.rng.uniform(-0.02, 0.02))
        root_z = x * math.tan(a) + 0.82 * math.cos(a)
        self.data.qpos[self.root_qpos : self.root_qpos + 3] = (x, y, root_z)
        # Lean the whole body with the ramp; the feet stay parallel to it.
        self.data.qpos[self.root_qpos + 3 : self.root_qpos + 7] = (math.cos(a / 2.0), 0.0, -math.sin(a / 2.0), 0.0)
        for index, adr in enumerate(self.qpos_adr):
            self.data.qpos[adr] = self.stance[index] + float(self.rng.uniform(-0.02, 0.02))
        self.data.qvel[self.root_dof : self.root_dof + 6] = (float(self.rng.uniform(-0.05, 0.05)), 0.0, 0.0, 0.0, 0.0, float(self.rng.uniform(-0.03, 0.03)))
        for adr in self.dof_adr:
            self.data.qvel[adr] = float(self.rng.uniform(-0.05, 0.05))
        # The room adds the avatar's four arm servos after the twenty motors;
        # only the humanoid channels take the stance.
        self.data.ctrl[self.act_ids] = self.stance
        if self.scene == "moving":
            self.set_ball((2.8, 1.4, 1.15), (-0.7, -0.7, 0.0) if not self.ball_static else (0.0, 0.0, 0.0))
        if self.is_room:
            self.avatar_entered_at = None
            self.set_avatar(*AVATAR_START, yaw=math.pi, joints=np.zeros(len(AVATAR_JOINTS)))
        mujoco.mj_forward(self.model, self.data)
        if self.avatar is not None:
            self.avatar.pose(self.model, self.data)
            mujoco.mj_forward(self.model, self.data)
        self.steps = 0
        self.time = 0.0
        self.total_reward = 0.0
        self.fallen = False
        self.contacts = [False, False]
        root_position = np.asarray(self.data.body("pelvis").xpos)
        self.start_x = float(root_position[0])
        self.max_x = float(root_position[0])
        self.distance = 0.0
        self._prev_action[:] = 0.0
        self.box_start_x = self._body_x("pushbox")
        self.box_pushed = 0.0
        self.ball_entered_at: float | None = None
        self._observe_contacts()
        if self.renderer is not None:
            self.last_frame = self.render_vision()
        return self.observe()

    def _body_x(self, name: str) -> float:
        if any(self.model.body(i).name == name for i in range(self.model.nbody)):
            return float(self.data.body(name).xpos[0])
        return 0.0

    # ------------------------------------------------------------------ sensors
    def _observe_contacts(self) -> None:
        contacts = [False, False]
        for index in range(int(self.data.ncon)):
            contact = self.data.contact[index]
            pair = {int(contact.geom1), int(contact.geom2)}
            if not (pair & self.foot_geoms):
                continue
            if pair & self.terrain_geoms:
                if int(contact.geom1) in self.foot_geoms:
                    contacts[0 if int(contact.geom1) == self.model.geom("foot_l_geom").id else 1] = True
                if int(contact.geom2) in self.foot_geoms:
                    contacts[0 if int(contact.geom2) == self.model.geom("foot_l_geom").id else 1] = True
        self.contacts = contacts

    def _root_frame(self) -> tuple[np.ndarray, np.ndarray]:
        rotation = self.data.body("pelvis").xmat.reshape(3, 3)
        return rotation, np.asarray(self.data.body("pelvis").xpos)

    def observe(self) -> np.ndarray:
        rotation, position = self._root_frame()
        height = float(position[2]) - terrain_height(self.scene, float(position[0]))
        gravity = -rotation[2, :]
        linear = rotation.T @ np.asarray(self.data.qvel[0:3])
        angular = rotation.T @ np.asarray(self.data.qvel[3:6])
        angles = np.asarray([self.data.qpos[adr] for adr in self.qpos_adr])
        rates = np.asarray([self.data.qvel[adr] for adr in self.dof_adr])
        phase = 2.0 * math.pi * 1.2 * self.time
        values = np.concatenate(
            [
                np.asarray([height / 1.2]),
                gravity,
                linear / 2.0,
                angular / 4.0,
                angles / 2.0,
                rates / 10.0,
                np.asarray(self.contacts, dtype=np.float64),
                np.asarray([math.sin(phase), math.cos(phase)]),
                self._prev_action,
            ]
        )
        if values.size != OBSERVATION_SIZE:
            raise RuntimeError(f"observation de {values.size} valeurs au lieu de {OBSERVATION_SIZE}")
        if not np.isfinite(values).all():
            raise FloatingPointError("capteur non fini")
        return values

    def ball_visible(self) -> bool:
        if self.scene != "moving":
            return False
        camera = self.data.camera("head_cam")
        position = np.asarray(self.data.body("ball").xpos) - np.asarray(camera.xpos)
        rotation = np.asarray(camera.xmat).reshape(3, 3)
        local = rotation.T @ position
        if local[2] >= -0.05:
            return False
        fovy = math.radians(70.0)
        if abs(local[1] / -local[2]) > math.tan(fovy / 2.0):
            return False
        if abs(local[0] / -local[2]) > math.tan(fovy / 2.0):
            return False
        return True

    # ------------------------------------------------------------- avatar (S43)
    def set_avatar(
        self,
        x: float | None = None,
        y: float | None = None,
        *,
        z: float | None = None,
        yaw: float | None = None,
        joints=None,
    ) -> None:
        """Place the commander's body; the root is kinematic, the arms servo."""
        if not self.is_room:
            return
        current = np.asarray(self.data.mocap_pos[self.mocap_id][:2], dtype=np.float64)
        px = float(current[0]) if x is None else float(x)
        py = float(current[1]) if y is None else float(y)
        limit = ROOM_HALF - 0.35
        px = max(-limit, min(limit, px))
        py = max(-limit, min(limit, py))
        pz = 0.0 if z is None else float(z)
        self.data.mocap_pos[self.mocap_id] = (px, py, pz)
        if yaw is not None:
            self.avatar_yaw = float(yaw)
        self.data.mocap_quat[self.mocap_id] = (
            math.cos(self.avatar_yaw / 2.0), 0.0, 0.0, math.sin(self.avatar_yaw / 2.0)
        )
        if joints is not None:
            self.avatar_target = np.asarray(joints, dtype=np.float64).reshape(len(AVATAR_JOINTS))
        for index, actuator_id in enumerate(self.avatar_act_ids):
            low, high = self.model.jnt_range[self.model.joint(AVATAR_JOINTS[index]).id]
            self.data.ctrl[actuator_id] = float(np.clip(self.avatar_target[index], low, high))
        # Make the new pose readable immediately (xpos/quat), otherwise a page
        # request right after a move reads the previous frame's position.
        mujoco.mj_forward(self.model, self.data)

    def joints(self) -> list[float]:
        """The twenty measured joint angles, in action order."""
        return [float(self.data.qpos[adr]) for adr in self.qpos_adr]

    def avatar_pose(self) -> dict[str, Any]:
        if not self.is_room:
            return {"present": False}
        body = self.data.body("avatar")
        return {
            "present": True,
            "pos": [round(float(v), 5) for v in body.xpos],
            "yaw": round(float(self.avatar_yaw), 5),
            "joints": [round(float(self.data.qpos[adr]), 5) for adr in self.avatar_qpos_adr],
            "targets": [round(float(v), 5) for v in self.avatar_target],
        }

    def avatar_visible(self) -> bool:
        """Geometric answer: is the avatar inside the head camera's frustum?"""
        if not self.is_room:
            return False
        camera = self.data.camera("head_cam")
        rotation = np.asarray(camera.xmat).reshape(3, 3)
        fovy = math.radians(70.0)
        for name in ("avatar_head", "avatar_torso"):
            position = np.asarray(self.data.geom(name).xpos)
            local = rotation.T @ (position - np.asarray(camera.xpos))
            if local[2] >= -0.05:
                continue
            if abs(local[1] / -local[2]) > math.tan(fovy / 2.0):
                continue
            if abs(local[0] / -local[2]) > math.tan(fovy / 2.0):
                continue
            return True
        return False

    def camera_bearing(self) -> float | None:
        """Horizontal angle to the avatar in the camera frame (0 = centred)."""
        if not self.is_room:
            return None
        camera = self.data.camera("head_cam")
        rotation = np.asarray(camera.xmat).reshape(3, 3)
        target = np.asarray(self.data.body("avatar").xpos) + np.array([0.0, 0.0, 1.2])
        local = rotation.T @ (target - np.asarray(camera.xpos))
        if local[2] >= -0.05:
            return None
        return float(math.atan2(local[0], -local[2]))

    def set_ball(self, position: tuple[float, float, float], velocity: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> None:
        if self.scene != "moving":
            return
        joint = self.model.joint("ball_joint")
        adr = int(self.model.jnt_qposadr[joint.id])
        self.data.qpos[adr : adr + 3] = position
        self.data.qpos[adr + 3 : adr + 7] = (1.0, 0.0, 0.0, 0.0)
        dof = int(self.model.jnt_dofadr[joint.id])
        self.data.qvel[dof : dof + 3] = velocity
        self.data.qvel[dof + 3 : dof + 6] = 0.0

    # ------------------------------------------------------------------ physics
    def step(self, action: np.ndarray) -> tuple[np.ndarray, float, bool, dict[str, Any]]:
        if self.fallen:
            raise RuntimeError("épisode terminé")
        action = np.clip(np.asarray(action, dtype=np.float64).reshape(self.action_size), -1.0, 1.0)
        self._prev_action = action.copy()
        target = self.stance + ACTION_SCALE * action
        for index, actuator_id in enumerate(self.act_ids):
            low, high = self.model.jnt_range[self.joint_ids[index]]
            self.data.ctrl[actuator_id] = float(np.clip(target[index], low, high))
        # Heading stabiliser for the avatar view: the walk direction is +X.
        # The policy is free to turn the root, but a human walks forward; a
        # small yaw spring keeps the visible body facing the path without
        # touching the twenty AI joints.  Other HumanoidWorld users keep the
        # raw policy behaviour.
        if self.avatar is not None:
            quat = self.data.qpos[self.root_qpos + 3 : self.root_qpos + 7]
            w, x, y, z = (float(v) for v in quat)
            yaw = math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
            yaw = (yaw + math.pi) % (2.0 * math.pi) - math.pi
            self.data.qfrc_applied[self.root_dof + 5] = -200.0 * yaw - 40.0 * float(self.data.qvel[self.root_dof + 5])
        else:
            self.data.qfrc_applied[self.root_dof + 5] = 0.0
        for _ in range(self.substeps):
            mujoco.mj_step(self.model, self.data)
        self._refresh_after_physics(1)
        rotation, position = self._root_frame()
        height = float(position[2]) - terrain_height(self.scene, float(position[0]))
        upright = float(rotation[2, 2])
        self.fallen = bool(height < 0.45 or upright < 0.50)
        self.max_x = max(self.max_x, float(position[0]))
        self.distance = float(position[0]) - self.start_x
        self.box_pushed = max(0.0, self._body_x("pushbox") - self.box_start_x) if self.scene == "box" else 0.0
        if self.ball_visible() and self.ball_entered_at is None:
            self.ball_entered_at = self.time
        if self.is_room and self.avatar_entered_at is None and self.avatar_visible():
            self.avatar_entered_at = self.time
        done = self.fallen or self.steps >= self.max_steps
        if self.renderer is not None and self.steps % self.vision_every == 0:
            self.last_frame = self.render_vision()
        velocity = float(self.data.qvel[self.root_dof])
        reward = self._reward(action, velocity, height, upright)
        if self.fallen:
            reward -= 20.0
        self.total_reward += reward
        info = {
            "distance": self.distance,
            "height": height,
            "upright": upright,
            "contacts": list(self.contacts),
            "fallen": self.fallen,
            "time": self.time,
            "box_pushed": self.box_pushed,
        }
        return self.observe(), float(reward), done, info

    def _refresh_after_physics(self, steps_add: int) -> None:
        """Pose the avatar, advance the clock and read the contacts."""
        if self.avatar is not None:
            self.avatar.pose(self.model, self.data)
            mujoco.mj_forward(self.model, self.data)
        self.steps += int(steps_add)
        self.time = self.steps * self.control_dt
        self._observe_contacts()

    def settle(self, seconds: float = 1.2) -> None:
        """Let gravity lay the fallen body on the floor before the freeze."""
        if not self.fallen:
            return
        for index, actuator_id in enumerate(self.act_ids):
            self.data.ctrl[actuator_id] = float(self.stance[index])
        count = max(1, int(round(seconds / float(self.model.opt.timestep))))
        for _ in range(count):
            mujoco.mj_step(self.model, self.data)
        self._refresh_after_physics(max(1, int(round(seconds / self.control_dt))))
        position = np.asarray(self.data.body("pelvis").xpos, dtype=np.float64)
        self.distance = float(position[0]) - self.start_x

    def _reward(self, action: np.ndarray, velocity: float, height: float, upright: float) -> float:
        alive = 0.0 if self.fallen else 1.0
        height_ratio = min(max(height / 0.82, 0.0), 1.5)
        effort = 0.01 * float(np.mean(action**2))
        if self.task == "stand":
            return 1.0 * alive + 0.5 * max(0.0, upright) + 0.3 * height_ratio - effort
        stepping = 1.0 if self.contacts[0] != self.contacts[1] else 0.0
        forward = max(0.0, min(1.5, velocity))
        reward = 0.5 * alive + 3.0 * forward + 0.2 * max(0.0, upright) + 0.1 * height_ratio + 0.2 * stepping - effort
        if self.task == "push":
            reward += 8.0 * min(self.box_pushed, 0.6)
        return reward

    # ------------------------------------------------------------------ vision
    def ensure_vision(self) -> "mujoco.Renderer | None":
        if self.vision_enabled and self.renderer is None:
            self.renderer = mujoco.Renderer(self.model, height=VISION_SIZE, width=VISION_SIZE)
        return self.renderer

    def render_vision(self) -> np.ndarray:
        if self.ensure_vision() is None:
            raise RuntimeError("vision désactivée")
        self.renderer.update_scene(self.data, camera="head_cam")
        rgb = self.renderer.render()
        gray = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.uint8)
        return gray

    def set_humanoid_visible(self, visible: bool) -> None:
        """Hide the robot's own geoms for a clean vision dataset (not used live)."""
        alpha = 1.0 if visible else 0.0
        for index in range(self.model.ngeom):
            body_id = int(self.model.geom_bodyid[index])
            name = self.model.body(body_id).name
            if name in PART_ORDER:
                self.model.geom_rgba[index, 3] = alpha

    # ------------------------------------------------------------------ views
    def render_geometry(self) -> dict[str, Any]:
        parts = []
        for name in PART_ORDER:
            body = self.data.body(name)
            kind, size, local = PART_GEOM[name]
            parts.append(
                {
                    "name": name,
                    "kind": kind,
                    "size": [round(float(v), 5) for v in size],
                    "local": [round(float(v), 5) for v in local],
                    "pos": [round(float(v), 5) for v in body.xpos],
                    "quat": [round(float(v), 5) for v in body.xquat],
                }
            )
        state: dict[str, Any] = {
            "ok": True,
            "scene": self.scene,
            "scene_info": scene_description(self.scene),
            "objects": scene_objects(self.scene),
            "time": round(self.time, 4),
            "distance": round(self.distance, 4),
            "fallen": self.fallen,
            "contacts": list(self.contacts),
            "height": round(float(self.data.body("pelvis").xpos[2]) - terrain_height(self.scene, float(self.data.body("pelvis").xpos[0])), 4),
            "joints": [round(float(self.data.qpos[adr]), 4) for adr in self.qpos_adr],
            "actions": [round(float(v), 4) for v in self._prev_action],
            "parts": parts,
            "camera": {
                "pos": [round(float(v), 5) for v in self.data.camera("head_cam").xpos],
                "mat": [round(float(v), 5) for v in np.asarray(self.data.camera("head_cam").xmat)],
            },
            "reward": round(self.total_reward, 4),
            "box_pushed": round(self.box_pushed, 4),
            "ball_visible": self.ball_visible(),
            "ball_entered_at": self.ball_entered_at,
        }
        if self.scene == "slope":
            state["ramp"] = {
                "pos": [4.0, 0.0, 4.0 * math.tan(RAMP_ANGLE) - 0.1 / math.cos(RAMP_ANGLE)],
                "size": [6.0, 2.5, 0.1],
                "euler": [0.0, -RAMP_ANGLE, 0.0],
            }
        if self.scene == "step":
            state["step"] = {"pos": [1.575, 0.0, 0.035], "size": [0.175, 1.5, 0.035]}
        if self.scene == "box":
            body = self.data.body("pushbox")
            state["box"] = {
                "pos": [round(float(v), 5) for v in body.xpos],
                "quat": [round(float(v), 5) for v in body.xquat],
                "size": [0.175, 0.175, 0.175],
            }
        if self.scene == "moving":
            body = self.data.body("ball")
            dof = int(self.model.jnt_dofadr[self.model.joint("ball_joint").id])
            state["ball"] = {
                "pos": [round(float(v), 5) for v in body.xpos],
                "vel": [round(float(v), 5) for v in self.data.qvel[dof : dof + 3]],
                "size": 0.20,
            }
        if self.last_frame is not None:
            state["vision"] = self.last_frame.flatten().astype(int).tolist()
            state["vision_size"] = VISION_SIZE
        if self.is_room:
            state["room"] = {"half": ROOM_HALF, "height": ROOM_HEIGHT}
            state["avatar"] = self.avatar_pose_texture()
            state["avatar_visible"] = self.avatar_visible()
            state["camera_bearing"] = (
                round(float(self.camera_bearing()), 5) if self.camera_bearing() is not None else None
            )
            state["avatar_entered_at"] = self.avatar_entered_at
            if self.last_frame is not None:
                state["occupancy"] = round(occupancy(self.last_frame), 4)
                previous = getattr(self, "_previous_frame", None)
                state["motion"] = round(motion(previous, self.last_frame), 4) if previous is not None else 0.0
                self._previous_frame = self.last_frame.copy()
        return state

    def avatar_pose_texture(self) -> dict[str, Any]:
        """Avatar geometry for the page: one row per drawn part."""
        if not self.is_room:
            return {"present": False, "parts": []}
        parts = []
        for name, kind, size in (
            ("avatar_torso", "capsule", [0.20, 0.34]),
            ("avatar_head", "sphere", [0.115]),
            ("avatar_upper_arm_l", "capsule", [0.045, 0.15]),
            ("avatar_forearm_l_geom", "capsule", [0.040, 0.14]),
            ("avatar_upper_arm_r", "capsule", [0.045, 0.15]),
            ("avatar_forearm_r_geom", "capsule", [0.040, 0.14]),
            ("avatar_thigh_l_geom", "capsule", [0.075, 0.16]),
            ("avatar_shin_l_geom", "capsule", [0.060, 0.16]),
            ("avatar_thigh_r_geom", "capsule", [0.075, 0.16]),
            ("avatar_shin_r_geom", "capsule", [0.060, 0.16]),
        ):
            geom = self.data.geom(name)
            body = self.data.body(int(self.model.geom_bodyid[geom.id]))
            parts.append(
                {
                    "name": name,
                    "kind": kind,
                    "size": size,
                    "pos": [round(float(v), 5) for v in geom.xpos],
                    "quat": [round(float(v), 5) for v in body.xquat],
                }
            )
        pose = self.avatar_pose()
        return {**pose, "parts": parts}

    def matter_hash(self) -> str:
        digest = hashlib.sha256()
        digest.update(np.asarray(self.data.qpos, dtype=np.float64).tobytes())
        digest.update(np.asarray(self.data.qvel, dtype=np.float64).tobytes())
        digest.update(np.asarray(self.data.ctrl, dtype=np.float64).tobytes())
        return digest.hexdigest()

    def close(self) -> None:
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None