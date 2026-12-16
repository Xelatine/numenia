"""One MuJoCo world for any of the three bodies.

The body is a parameter: the world reads the MJCF, the joint names and the
named table, then exposes the same measurements (segments, joints, contacts,
balance, touch, video).  It never draws and never trains.
"""

from __future__ import annotations

import math
from typing import Any

import mujoco
import numpy as np

from ..robot3d.humanoid import ACTION_SCALE
from .spec import BodySpec
from .table import TouchReader, touch_geometry, video_values

CONTROL_HZ = 50
PHYSICS_HZ = 500
VISION_SIZE = 24
ODOR_SOURCE = (1.5, 0.0, 0.4)


class BodyWorld:
    def __init__(
        self,
        spec: BodySpec,
        *,
        scene: str = "flat",
        seed: int = 46000,
        max_seconds: float = 3600.0,
        vision: bool = False,
        vision_every: int = 5,
        table: dict[str, Any] | None = None,
    ) -> None:
        self.spec = spec
        self.scene = scene
        self.seed = int(seed)
        self.rng = np.random.default_rng(self.seed)
        self.model = mujoco.MjModel.from_xml_string(spec.xml(scene))
        self.data = mujoco.MjData(self.model)
        self.control_hz = CONTROL_HZ
        self.physics_hz = PHYSICS_HZ
        self.substeps = PHYSICS_HZ // CONTROL_HZ
        self.control_dt = 1.0 / CONTROL_HZ
        self.max_steps = int(round(max_seconds * CONTROL_HZ))
        self.joint_ids = [self.model.joint(j.mujoco).id for j in spec.joints]
        self.qpos_adr = np.asarray([self.model.jnt_qposadr[jid] for jid in self.joint_ids], dtype=int)
        self.dof_adr = np.asarray([self.model.jnt_dofadr[jid] for jid in self.joint_ids], dtype=int)
        self.act_ids = [self.model.actuator(f"act_{j.mujoco}").id for j in spec.joints]
        self.stance = np.asarray([j.home for j in spec.joints], dtype=np.float64)
        self.ranges = np.asarray([[j.low, j.high] for j in spec.joints], dtype=np.float64)
        root_part = spec.part(spec.root)
        self.root_mujoco = root_part.mujoco
        self.root_body_id = self.model.body(self.root_mujoco).id
        self.root_qpos = None
        self.root_dof = 0
        for index in range(int(self.model.njnt)):
            if self.model.jnt_bodyid[index] == self.root_body_id and self.model.jnt_type[index] == mujoco.mjtJoint.mjJNT_FREE:
                self.root_qpos = int(self.model.jnt_qposadr[index])
                self.root_dof = int(self.model.jnt_dofadr[index])
                break
        self.fixed_root = self.root_qpos is None
        self.actuator_names = [self.model.actuator(i).name for i in range(int(self.model.nu))]
        self.part_by_mujoco = {part.mujoco: part for part in spec.parts}
        self.mujoco_by_part = {part.name: part.mujoco for part in spec.parts}
        self.geom_body = {int(self.model.geom(i).id): int(self.model.geom_bodyid[i]) for i in range(int(self.model.ngeom))}
        self.foot_geoms = {
            int(self.model.geom(f"{part.mujoco}_geom").id)
            for part in spec.parts
            if (part.name.startswith("pied") or part.name == "pied")
            and any(self.model.geom(i).name == f"{part.mujoco}_geom" for i in range(int(self.model.ngeom)))
        }
        self.robot_geoms = {
            int(self.model.geom(i).id)
            for i in range(int(self.model.ngeom))
            if int(self.model.geom_bodyid[i]) in {self.model.body(part.mujoco).id for part in spec.parts}
        }
        self.vision_enabled = bool(vision)
        self.vision_every = max(1, int(vision_every))
        self.renderer: mujoco.Renderer | None = None
        self.last_frame: np.ndarray | None = None
        self.table = table
        self.touch_reader = TouchReader(table) if table else None
        self.touch_rows = []
        self.touch_rows_by_part: dict[str, dict[str, Any]] = {}
        if table is not None:
            geometry = touch_geometry(table)
            self.touch_ids = geometry["ids"]
            for part_name, block in geometry["parts"].items():
                positions = np.asarray(block["positions"], dtype=np.float64)
                self.touch_rows_by_part[part_name] = {
                    "first": int(block["first"]),
                    "count": len(positions),
                    "positions": positions,
                    "ids": block["ids"],
                }
        self._prev_action = np.zeros(len(spec.joints), dtype=np.float64)
        self.steps = 0
        self.time = 0.0
        self.fallen = False
        self.unstable = False
        self.contacts = [False, False]
        self.contact_points: list[dict[str, Any]] = []
        self.start = np.zeros(3)
        self.total_reward = 0.0
        self.reset()

    # ------------------------------------------------------------------ reset
    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.seed = int(seed)
            self.rng = np.random.default_rng(self.seed)
        mujoco.mj_resetData(self.model, self.data)
        for index, joint in enumerate(self.spec.joints):
            adr = int(self.qpos_adr[index])
            jitter = float(self.rng.uniform(-0.015, 0.015))
            self.data.qpos[adr] = float(np.clip(joint.home + jitter, joint.low, joint.high))
            self.data.qvel[int(self.dof_adr[index])] = float(self.rng.uniform(-0.02, 0.02))
        if self.root_qpos is not None:
            root_z = {"bipede": 0.82, "quadrupede": 0.45}.get(self.spec.key, 0.80)
            self.data.qpos[self.root_qpos : self.root_qpos + 3] = (
                float(self.rng.uniform(-0.02, 0.02)),
                float(self.rng.uniform(-0.02, 0.02)),
                root_z,
            )
            self.data.qpos[self.root_qpos + 3 : self.root_qpos + 7] = (1.0, 0.0, 0.0, 0.0)
            self.data.qvel[self.root_dof : self.root_dof + 6] = 0.0
        self.data.ctrl[:] = 0.0
        for index, actuator_id in enumerate(self.act_ids):
            self.data.ctrl[actuator_id] = self.data.qpos[int(self.qpos_adr[index])]
        mujoco.mj_forward(self.model, self.data)
        self.steps = 0
        self.time = 0.0
        self.total_reward = 0.0
        self.fallen = False
        self.unstable = False
        self._prev_action[:] = 0.0
        self.start = np.asarray(self.data.body(self.root_body_id).xpos, dtype=np.float64).copy()
        self._observe_contacts()
        if self.renderer is not None:
            self.last_frame = self.render_vision()

    # ------------------------------------------------------------------ physics
    def _clip_joint(self, index: int, value: float) -> float:
        low, high = self.ranges[index]
        return float(np.clip(value, low, high))

    def set_joint(self, index: int, radians: float) -> None:
        self.data.ctrl[self.act_ids[index]] = self._clip_joint(index, radians)

    def set_joint_by_name(self, name: str, radians: float) -> None:
        for index, joint in enumerate(self.spec.joints):
            if joint.name == name or joint.mujoco == name:
                self.set_joint(index, radians)
                return
        raise KeyError(f"articulation inconnue : {name}")

    def step(self, action: np.ndarray) -> tuple[dict[str, Any], float, bool, dict[str, Any]]:
        action = np.clip(np.asarray(action, dtype=np.float64).reshape(len(self.spec.joints)), -1.0, 1.0)
        self._prev_action = action.copy()
        for index, actuator_id in enumerate(self.act_ids):
            target = self.stance[index] + ACTION_SCALE * action[index]
            self.data.ctrl[actuator_id] = self._clip_joint(index, target)
        return self.advance()

    def advance(self, substeps: int | None = None) -> tuple[dict[str, Any], float, bool, dict[str, Any]]:
        count = self.substeps if substeps is None else max(1, int(substeps))
        # The S44 walking branch was measured with the humanoid heading spring.
        # Reproduce it on the biped so the S46 body is the same controlled body.
        if self.spec.key == "bipede" and self.root_qpos is not None:
            quat = self.data.qpos[self.root_qpos + 3 : self.root_qpos + 7]
            w, x, y, z = (float(v) for v in quat)
            yaw = math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
            error = (yaw + math.pi) % (2.0 * math.pi) - math.pi
            error = max(-0.25, min(0.25, error))
            self.data.qfrc_applied[self.root_dof + 5] = -200.0 * error - 40.0 * float(self.data.qvel[self.root_dof + 5])
        for _ in range(count):
            mujoco.mj_step(self.model, self.data)
        self.steps += 1
        self.time = self.steps * self.control_dt
        rotation = np.asarray(self.data.body(self.root_body_id).xmat, dtype=np.float64).reshape(3, 3)
        position = np.asarray(self.data.body(self.root_body_id).xpos, dtype=np.float64)
        upright = float(rotation[2, 2])
        height = float(position[2])
        threshold = {"bipede": 0.45, "quadrupede": 0.20}.get(self.spec.key, 0.05)
        self.fallen = bool(not self.fixed_root and (height < threshold or upright < 0.50))
        self._observe_contacts()
        done = self.fallen or self.steps >= self.max_steps
        if self.renderer is not None and self.steps % self.vision_every == 0:
            self.last_frame = self.render_vision()
        return self.segments(), float(0.0), done, {
            "fallen": self.fallen, "height": height, "upright": upright,
            "contacts": list(self.contacts), "time": self.time,
        }

    def hold(self, seconds: float, action: np.ndarray | None = None) -> None:
        action = np.zeros(len(self.spec.joints)) if action is None else np.asarray(action, dtype=np.float64)
        for _ in range(max(1, int(round(seconds * self.control_hz)))):
            self.step(action)

    def settle(self, seconds: float = 0.6) -> None:
        zero = np.zeros(len(self.spec.joints))
        self.hold(seconds, zero)

    # ------------------------------------------------------------------ sensors
    def _observe_contacts(self) -> None:
        contacts = [False, False]
        points: list[dict[str, Any]] = []
        for index in range(int(self.data.ncon)):
            contact = self.data.contact[index]
            pair = {int(contact.geom1), int(contact.geom2)}
            if not (pair & self.robot_geoms):
                continue
            force = np.zeros(6)
            mujoco.mj_contactForce(self.model, self.data, index, force)
            magnitude = float(np.linalg.norm(force[:3]))
            point = np.asarray(contact.pos, dtype=np.float64)
            for geom in pair:
                body_id = int(self.model.geom_bodyid[geom])
                body_name = self.model.body(body_id).name
                part = self.part_by_mujoco.get(body_name)
                if part is None:
                    continue
                if part.name.startswith("pied"):
                    if "gauche" in part.name:
                        contacts[0] = True
                    if "droite" in part.name or part.name.endswith("_droit"):
                        contacts[1] = True
                    points.append({"part": part.name, "point": point.tolist(), "force": magnitude, "geom": int(geom)})
                elif magnitude > 0.0:
                    points.append({"part": part.name, "point": point.tolist(), "force": magnitude, "geom": int(geom)})
        self.contacts = contacts
        self.contact_points = points

    def joint_values(self) -> np.ndarray:
        return np.asarray([self.data.qpos[adr] for adr in self.qpos_adr], dtype=np.float64)

    def segment_rows(self) -> list[dict[str, Any]]:
        rows = []
        for part in self.spec.parts:
            body = self.data.body(part.mujoco)
            rows.append(
                {
                    "name": part.name,
                    "mujoco": part.mujoco,
                    "parent": part.parent,
                    "pos": [round(float(v), 6) for v in body.xpos],
                    "quat": [round(float(v), 6) for v in body.xquat],
                }
            )
        return rows

    def segments(self) -> list[dict[str, Any]]:
        return self.segment_rows()

    def balance(self) -> dict[str, float]:
        rotation = np.asarray(self.data.body(self.root_body_id).xmat, dtype=np.float64).reshape(3, 3)
        position = np.asarray(self.data.body(self.root_body_id).xpos, dtype=np.float64)
        pitch = math.degrees(math.atan2(float(-rotation[2, 0]), float(rotation[2, 2])))
        roll = math.degrees(math.atan2(float(rotation[2, 1]), float(rotation[2, 2])))
        yaw = math.degrees(math.atan2(float(rotation[1, 0]), float(rotation[0, 0])))
        if self.root_qpos is not None:
            velocity = np.asarray(self.data.qvel[self.root_dof : self.root_dof + 3], dtype=np.float64)
        else:
            velocity = np.zeros(3)
        left = 1.0 if self.contacts[0] else 0.0
        right = 1.0 if self.contacts[1] else 0.0
        feet = [point for point in self.contact_points if point["part"].startswith("pied")]
        if feet:
            cop_x = float(np.mean([point["point"][0] for point in feet])) - float(position[0])
            margin = 0.09 if left and right else 0.03
        else:
            cop_x = 0.0
            margin = -0.10
        return {
            "balance_roulis_deg": roll, "balance_tangage_deg": pitch, "balance_lacet_deg": yaw,
            "balance_hauteur_m": float(position[2]), "balance_vitesse_x": float(velocity[0]),
            "balance_vitesse_y": float(velocity[1]), "balance_appui_gauche": left,
            "balance_appui_droit": right, "balance_centre_pression_x": cop_x,
            "balance_marge_m": margin,
        }

    def smell(self) -> float:
        head = next((part for part in self.spec.parts if part.name in ("tete", "paume")), self.spec.parts[0])
        position = np.asarray(self.data.body(head.mujoco).xpos, dtype=np.float64)
        distance = float(np.linalg.norm(position - np.asarray(ODOR_SOURCE)))
        return float(math.exp(-(distance ** 2) / 0.8))

    def touch_values(self) -> list[float]:
        count = len(self.touch_ids) if self.touch_rows_by_part else 0
        values = np.zeros(count, dtype=np.float64)
        if not self.touch_rows_by_part:
            return values.tolist()
        for point in self.contact_points:
            block = self.touch_rows_by_part.get(point["part"])
            if block is None or block["count"] == 0:
                continue
            body = self.data.body(self.mujoco_by_part[point["part"]])
            rotation = np.asarray(body.xmat, dtype=np.float64).reshape(3, 3)
            local = rotation.T @ (np.asarray(point["point"], dtype=np.float64) - np.asarray(body.xpos, dtype=np.float64))
            distances = np.linalg.norm(block["positions"] - local, axis=1)
            index = int(np.argmin(distances))
            value = float(np.clip(point["force"] / 40.0, 0.05, 1.0))
            values[block["first"] + index] = max(values[block["first"] + index], value)
        return values.tolist()

    def video(self) -> dict[str, float]:
        if self.table is None or self.last_frame is None:
            return {}
        return video_values(self.table, np.asarray(self.last_frame, dtype=np.float64).reshape(-1), size=VISION_SIZE)

    def audio(self) -> dict[str, float]:
        """Four local, synthetic channels — contacts, motors, air, no microphone.

        The table addresses them like any other entry; they are derived from the
        simulated body, never from a hidden recording.  This keeps the four
        audio entries useful without pretending a microphone exists.
        """
        left = sum(point["force"] for point in self.contact_points
                   if point["part"].startswith("pied") and "gauche" in point["part"])
        right = sum(point["force"] for point in self.contact_points
                    if point["part"].startswith("pied")
                    and ("droite" in point["part"] or point["part"].endswith("_droit")))
        rates = np.asarray([self.data.qvel[adr] for adr in self.dof_adr], dtype=np.float64)
        motor = float(np.mean(np.abs(rates))) / 10.0
        if self.root_dof is not None:
            air = float(np.linalg.norm(self.data.qvel[self.root_dof:self.root_dof + 2])) / 2.0
        else:
            air = 0.0
        return {
            "a000": round(float(np.clip(left / 40.0, 0.0, 1.0)), 4),
            "a001": round(float(np.clip(right / 40.0, 0.0, 1.0)), 4),
            "a002": round(float(np.clip(motor, 0.0, 1.0)), 4),
            "a003": round(float(np.clip(0.04 + air, 0.0, 1.0)), 4),
        }

    def observation(self) -> np.ndarray:
        """The S44 74-value observation, for the biped motor branch."""
        rotation = np.asarray(self.data.body(self.root_body_id).xmat, dtype=np.float64).reshape(3, 3)
        position = np.asarray(self.data.body(self.root_body_id).xpos, dtype=np.float64)
        height = float(position[2])
        gravity = -rotation[2, :]
        if self.root_qpos is not None:
            linear = rotation.T @ np.asarray(self.data.qvel[self.root_dof : self.root_dof + 3], dtype=np.float64)
            angular = rotation.T @ np.asarray(self.data.qvel[self.root_dof + 3 : self.root_dof + 6], dtype=np.float64)
        else:
            linear = np.zeros(3)
            angular = np.zeros(3)
        angles = self.joint_values()
        rates = np.asarray([self.data.qvel[adr] for adr in self.dof_adr], dtype=np.float64)
        phase = 2.0 * math.pi * 1.2 * self.time
        values = np.concatenate([
            np.asarray([height / 1.2]), gravity, linear / 2.0, angular / 4.0,
            angles / 2.0, rates / 10.0, np.asarray(self.contacts, dtype=np.float64),
            np.asarray([math.sin(phase), math.cos(phase)]), self._prev_action,
        ])
        return values

    def ensure_vision(self) -> "mujoco.Renderer | None":
        if self.vision_enabled and self.renderer is None:
            self.renderer = mujoco.Renderer(self.model, height=VISION_SIZE, width=VISION_SIZE)
        return self.renderer

    def render_vision(self) -> np.ndarray:
        if self.ensure_vision() is None:
            raise RuntimeError("vision désactivée")
        self.renderer.update_scene(self.data, camera=self.spec.camera)
        rgb = self.renderer.render()
        gray = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.uint8)
        return gray

    def input_snapshot(self) -> dict[str, Any]:
        """The live named inputs, small enough for the page."""
        balance = self.balance()
        touch = self.touch_values()
        touch_cost = self.touch_reader.cost(touch) if self.touch_reader is not None else None
        return {
            "balance": balance,
            "smell": self.smell(),
            "audio": self.audio(),
            "video": self.video(),
            "touch": touch_cost,
        }

    def close(self) -> None:
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None
