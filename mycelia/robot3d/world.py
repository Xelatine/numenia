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

from .humanoid import (
    ACTION_SCALE,
    JOINT_NAMES,
    PART_ORDER,
    RAMP_ANGLE,
    SCENES,
    STANCE,
    build_xml,
    scene_description,
    terrain_height,
)

CONTROL_HZ = 50
PHYSICS_HZ = 500
OBSERVATION_SIZE = 1 + 3 + 3 + 3 + len(JOINT_NAMES) * 2 + 2 + 2 + len(JOINT_NAMES)
VISION_SIZE = 48

PART_GEOM = {
    "pelvis": ("box", (0.140, 0.090, 0.080), (0.0, 0.0, 0.0)),
    "torso": ("box", (0.170, 0.100, 0.190), (0.0, 0.0, 0.12)),
    "head": ("sphere", (0.110,), (0.0, 0.0, 0.11)),
    "upper_arm_l": ("capsule", (0.045, 0.095), (0.0, 0.0, -0.14)),
    "forearm_l": ("capsule", (0.040, 0.090), (0.0, 0.0, -0.13)),
    "upper_arm_r": ("capsule", (0.045, 0.095), (0.0, 0.0, -0.14)),
    "forearm_r": ("capsule", (0.040, 0.090), (0.0, 0.0, -0.13)),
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
        self.model = mujoco.MjModel.from_xml_string(
            build_xml(scene, ball_collides=ball_collides, ball_static=ball_static)
        )
        self.data = mujoco.MjData(self.model)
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
        self.renderer: mujoco.Renderer | None = None
        if vision:
            self.renderer = mujoco.Renderer(self.model, height=VISION_SIZE, width=VISION_SIZE)
        self._prev_action = np.zeros(self.action_size, dtype=np.float64)
        self.last_frame: np.ndarray | None = None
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
        self.data.ctrl[:] = self.stance
        if self.scene == "moving":
            self.set_ball((2.8, 1.4, 1.15), (-0.7, -0.7, 0.0) if not self.ball_static else (0.0, 0.0, 0.0))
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
        for _ in range(self.substeps):
            mujoco.mj_step(self.model, self.data)
        self.steps += 1
        self.time = self.steps * self.control_dt
        self._observe_contacts()
        rotation, position = self._root_frame()
        height = float(position[2]) - terrain_height(self.scene, float(position[0]))
        upright = float(rotation[2, 2])
        self.fallen = bool(height < 0.45 or upright < 0.50)
        self.max_x = max(self.max_x, float(position[0]))
        self.distance = float(position[0]) - self.start_x
        self.box_pushed = max(0.0, self._body_x("pushbox") - self.box_start_x) if self.scene == "box" else 0.0
        if self.ball_visible() and self.ball_entered_at is None:
            self.ball_entered_at = self.time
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
    def render_vision(self) -> np.ndarray:
        if self.renderer is None:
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
        return state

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