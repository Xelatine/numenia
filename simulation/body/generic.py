"""A generic MJCF body — compile a downloaded file, relay named motor values.

This is the bridge the commander asked for: Numenia can take any local MJCF,
use its actuators, apply a force and see the environment.  The scene is the
model's own empty scene (floor / sky / light); no props are added.

Since S46-B this module composes no movement.  It has no gait, no dance, no
arm pose and no push macro.  Every motor target comes from the matter (a
learned checkpoint) as a named entry ``[moteur, id, valeur]``.  Direct-force
motors get a small PD loop so a target can be spoken in joint angles; position
servos are driven directly.  The PD gains are transmission constants, not a
skill.  The manual motor field is gone: the matter is the only writer.
"""

from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any

import mujoco
import numpy as np
from PIL import Image

from .library import LIBRARY, load_index, resolve
from .matter import MatterPolicy, policy_for_model
from .rust_engine import RustSandbox

FRAME_W = 640
FRAME_H = 420
PD_KP = 80.0
PD_KD = 2.0


def _norm(text: str) -> str:
    folded = unicodedata.normalize("NFD", str(text).lower())
    folded = "".join(char for char in folded if unicodedata.category(char) != "Mn")
    return re.sub(r"\s+", " ", folded).strip()


class GenericBody:
    def __init__(self, path: Path, *, width: int = FRAME_W, height: int = FRAME_H) -> None:
        self.path = Path(path)
        self.model = mujoco.MjModel.from_xml_path(str(self.path))
        self.data = mujoco.MjData(self.model)
        self.width = width
        self.height = height
        self.renderer: mujoco.Renderer | None = None
        self.frame_error: str | None = None
        self.force_arrow_error: str | None = None
        # The camera must be built in the thread that creates the renderer:
        # a MjvCamera from the main thread makes WGL fail on Windows.
        self.camera: mujoco.MjvCamera | None = None
        self.camera_azimuth = 135.0
        self.camera_follow = True
        self.camera_elevation = -20.0
        self.camera_distance: float | None = None

        self.has_keyframe = int(self.model.nkey) > 0
        self.home_key = self.model.key(0).name if self.has_keyframe else None
        if self.has_keyframe:
            mujoco.mj_resetDataKeyframe(self.model, self.data, 0)
            self.home_qpos = np.asarray(self.data.qpos, dtype=np.float64).copy()
            self.home_ctrl = np.asarray(self.model.key_ctrl[0], dtype=np.float64).copy()
        else:
            mujoco.mj_resetData(self.model, self.data)
            self.home_qpos = np.asarray(self.data.qpos, dtype=np.float64).copy()
            self.home_ctrl = np.zeros(int(self.model.nu), dtype=np.float64)

        self.ctrl_low = np.asarray(self.model.actuator_ctrlrange[:, 0], dtype=np.float64) if self.model.nu else np.zeros(0)
        self.ctrl_high = np.asarray(self.model.actuator_ctrlrange[:, 1], dtype=np.float64) if self.model.nu else np.zeros(0)
        self.ctrl_limited = np.asarray(self.model.actuator_ctrllimited, dtype=bool) if self.model.nu else np.zeros(0, dtype=bool)
        for index in range(int(self.model.nu)):
            if not self.ctrl_limited[index] or self.ctrl_high[index] <= self.ctrl_low[index]:
                self.ctrl_low[index], self.ctrl_high[index] = -1.0, 1.0
        self.has_free = any(int(self.model.jnt_type[index]) == int(mujoco.mjtJoint.mjJNT_FREE)
                            for index in range(int(self.model.njnt)))
        self.root_body = 1 if self.model.nbody > 1 and self.has_free else (1 if self.model.nbody > 1 else 0)
        self.root_body = min(self.root_body, max(0, int(self.model.nbody) - 1))
        self.yaw_dof = None
        for joint_index in range(int(self.model.njnt)):
            if int(self.model.jnt_type[joint_index]) == int(mujoco.mjtJoint.mjJNT_FREE):
                self.yaw_dof = int(self.model.jnt_dofadr[joint_index]) + 5
                break

        self.actuators = self._build_actuators()
        self.actuator_info = self.actuators
        self.joints = self._build_joints()
        self.actuator_by_joint: dict[int, dict[str, Any]] = {}
        for actuator in self.actuators:
            if actuator["joint_id"] >= 0 and actuator["joint_id"] not in self.actuator_by_joint:
                self.actuator_by_joint[actuator["joint_id"]] = actuator

        # The only values the bridge will use.  They start at the model's home
        # keyframe and change only through a named input or the matter.
        self.targets = {actuator["index"]: float(actuator["home"]) for actuator in self.actuators}
        self.mode_label = "matière"
        self.last_provenance: dict[str, Any] | None = None
        self.last_rust_provenance: dict[str, Any] | None = None
        self.steps = 0
        self.time = 0.0
        self.last_frame: bytes | None = None
        self.frame_seq = 0
        self.last_frame_at = 0.0
        self.substeps = max(1, int(round(0.02 / max(1e-6, float(self.model.opt.timestep)))))
        self.force_state: dict[str, Any] | None = None
        self.force_seq = 0
        self.last_instruction: dict[str, Any] | None = None
        self.instruction_seq = 0
        self.bodies = [
            {"id": index, "name": self.model.body(index).name or f"body_{index}",
             "mass_kg": round(float(self.model.body_mass[index]), 4)}
            for index in range(1, int(self.model.nbody))
        ]
        self._set_initial_ctrl()
        mujoco.mj_forward(self.model, self.data)

    # ------------------------------------------------------------------ build
    def _build_actuators(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for index in range(int(self.model.nu)):
            joint_id = int(self.model.actuator_trnid[index, 0])
            valid = 0 <= joint_id < int(self.model.njnt)
            qposadr = int(self.model.jnt_qposadr[joint_id]) if valid else -1
            dofadr = int(self.model.jnt_dofadr[joint_id]) if valid else -1
            joint_type = int(self.model.jnt_type[joint_id]) if valid else -1
            hingeish = valid and joint_type in (int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE))
            bias = int(self.model.actuator_biastype[index])
            bias_prm = np.asarray(self.model.actuator_biasprm[index], dtype=np.float64)
            position = bool(hingeish and bias == int(mujoco.mjtBias.mjBIAS_AFFINE) and abs(bias_prm[1]) > 1e-9)
            direct = bool(hingeish and not position)
            joint = self.model.joint(joint_id) if valid else None
            joint_name = joint.name if joint is not None and joint.name else None
            if direct:
                if bool(self.model.jnt_limited[joint_id]):
                    cmd_low, cmd_high = float(self.model.jnt_range[joint_id, 0]), float(self.model.jnt_range[joint_id, 1])
                else:
                    cmd_low, cmd_high = -math.pi, math.pi
                home = float(self.home_qpos[qposadr])
            else:
                cmd_low, cmd_high = float(self.ctrl_low[index]), float(self.ctrl_high[index])
                home = float(self.home_ctrl[index])
            if cmd_high <= cmd_low:
                cmd_low, cmd_high = -1.0, 1.0
            rows.append({
                "index": index,
                "name": self.model.actuator(index).name or f"actuator_{index}",
                "joint_id": joint_id if valid else -1,
                "joint": joint_name,
                "joint_type": joint_type,
                "qposadr": qposadr,
                "dofadr": dofadr,
                "direct": direct,
                "position": position,
                "ctrl_low": float(self.ctrl_low[index]),
                "ctrl_high": float(self.ctrl_high[index]),
                "cmd_low": round(cmd_low, 6),
                "cmd_high": round(cmd_high, 6),
                "home": round(home, 6),
                "unit": "deg" if joint_type == int(mujoco.mjtJoint.mjJNT_HINGE) else "m",
            })
        return rows

    def _build_joints(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for index in range(int(self.model.njnt)):
            joint = self.model.joint(index)
            joint_type = int(self.model.jnt_type[index])
            if joint_type not in (int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE)):
                continue
            limited = bool(self.model.jnt_limited[index])
            low, high = (float(self.model.jnt_range[index, 0]), float(self.model.jnt_range[index, 1])) if limited else (-math.pi, math.pi)
            rows.append({
                "index": index,
                "name": joint.name or f"joint_{index}",
                "type": "hinge" if joint_type == int(mujoco.mjtJoint.mjJNT_HINGE) else "slide",
                "qposadr": int(self.model.jnt_qposadr[index]),
                "low": round(low, 6),
                "high": round(high, 6),
                "unit": "deg" if joint_type == int(mujoco.mjtJoint.mjJNT_HINGE) else "m",
            })
        return rows

    def _set_initial_ctrl(self) -> None:
        self.data.ctrl[:] = 0.0
        for actuator in self.actuators:
            if actuator["position"]:
                self.data.ctrl[actuator["index"]] = float(actuator["home"])

    # ------------------------------------------------------------------ view
    def body_center(self) -> np.ndarray:
        """Centre des corps (hors monde) : recadre le robot, pas le sol."""
        if self.model.nbody <= 1:
            return np.asarray(self.model.stat.center, dtype=np.float64)
        points = np.asarray(self.data.xpos[1:], dtype=np.float64)
        return (points.min(axis=0) + points.max(axis=0)) / 2.0

    def body_extent(self) -> float:
        if self.model.nbody <= 1:
            return max(0.15, float(self.model.stat.extent))
        points = np.asarray(self.data.xpos[1:], dtype=np.float64)
        return max(0.15, float(np.max(points.max(axis=0) - points.min(axis=0))) / 2.0)

    def ensure_renderer(self) -> None:
        if self.renderer is not None or self.frame_error:
            return
        try:
            self.camera = mujoco.MjvCamera()
            self.camera.type = mujoco.mjtCamera.mjCAMERA_FREE
            self.camera.azimuth = self.camera_azimuth
            self.camera.elevation = self.camera_elevation
            if self.camera_distance is None:
                self.camera_distance = max(0.9, self.body_extent() * 3.4)
            self.camera.distance = self.camera_distance
            self.camera.lookat[:] = self.body_center()
            self.renderer = mujoco.Renderer(self.model, height=self.height, width=self.width)
        except Exception as error:  # noqa: BLE001 - the page must still show the motors
            self.frame_error = f"{type(error).__name__}: {error}"

    def set_camera(self, azimuth: float | None = None, elevation: float | None = None,
                   distance: float | None = None, follow: bool | None = None) -> dict[str, Any]:
        if follow is not None:
            self.camera_follow = bool(follow)
        if azimuth is not None:
            self.camera_azimuth = float(azimuth) % 360.0
        if elevation is not None:
            self.camera_elevation = float(np.clip(elevation, -85.0, 85.0))
        if distance is not None:
            self.camera_distance = float(np.clip(distance, 0.3, 8.0))
        if self.camera is not None:
            self.camera.azimuth = self.camera_azimuth
            self.camera.elevation = self.camera_elevation
            if self.camera_distance is not None:
                self.camera.distance = self.camera_distance
        return {"ok": True, "azimuth": round(self.camera_azimuth, 2),
                "elevation": round(self.camera_elevation, 2),
                "distance": round(self.camera_distance, 3) if self.camera_distance is not None else None,
                "follow": self.camera_follow}

    def reset_camera(self) -> dict[str, Any]:
        self.camera_azimuth = 135.0
        self.camera_elevation = -20.0
        self.camera_follow = True
        self.camera_distance = max(0.9, self.body_extent() * 3.4)
        if self.camera is not None:
            self.camera.azimuth = self.camera_azimuth
            self.camera.elevation = self.camera_elevation
            self.camera.distance = self.camera_distance
        return self.set_camera()

    def _draw_vectors(self) -> None:
        if self.renderer is None or not self.force_state:
            return
        scene = self.renderer.scene
        if scene is None:
            return
        body_id = int(self.force_state["body_id"])
        start = np.asarray(self.data.xpos[body_id], dtype=np.float64).copy()
        start[2] += 0.12
        for vector, color in ((self.force_state["force"], np.array([1.0, 0.12, 0.04, 1.0])),
                              (self.force_state["torque"], np.array([1.0, 0.75, 0.15, 1.0]))):
            magnitude = float(np.linalg.norm(vector))
            if magnitude < 1e-6:
                continue
            try:
                index = int(scene.ngeom)
                if index >= len(scene.geoms):
                    return
                geom = scene.geoms[index]
                length = min(0.8, 0.25 + magnitude / 250.0)
                end = start + (np.asarray(vector, dtype=np.float64) / magnitude) * length
                mujoco.mjv_initGeom(geom, mujoco.mjtGeom.mjGEOM_ARROW, np.zeros(3), np.zeros(3),
                                    np.eye(3).flatten(), color)
                mujoco.mjv_connector(geom, mujoco.mjtGeom.mjGEOM_ARROW, 0.03, start, end)
                scene.ngeom = index + 1
                self.force_arrow_error = None
            except Exception as error:  # noqa: BLE001 - never stop the camera for an arrow
                self.force_arrow_error = f"{type(error).__name__}: {error}"

    def render(self) -> bytes | None:
        self.ensure_renderer()
        if self.renderer is None:
            return None
        if self.camera is not None:
            if self.camera_follow:
                self.camera.lookat[:] = self.body_center()
            else:
                self.camera.lookat[:] = np.asarray(self.model.stat.center, dtype=np.float64)
        self.renderer.update_scene(self.data, camera=self.camera)
        self._draw_vectors()
        rgb = self.renderer.render()
        buffer = io.BytesIO()
        Image.fromarray(rgb).save(buffer, format="JPEG", quality=82)
        self.last_frame = buffer.getvalue()
        self.frame_seq += 1
        self.last_frame_at = time.perf_counter()
        return self.last_frame

    # ------------------------------------------------------------------ reset
    def reset(self) -> None:
        if self.has_keyframe:
            mujoco.mj_resetDataKeyframe(self.model, self.data, 0)
        else:
            mujoco.mj_resetData(self.model, self.data)
        self.targets = {actuator["index"]: float(actuator["home"]) for actuator in self.actuators}
        self._set_initial_ctrl()
        mujoco.mj_forward(self.model, self.data)
        self.mode_label = "matière"
        self.force_state = None
        self.steps = 0
        self.time = 0.0
        self.last_frame = None
        self.last_instruction = None
        self.last_provenance = None

    # ------------------------------------------------------------------ controls
    def hold(self) -> dict[str, Any]:
        """Safety idle: targets return to the home keyframe.  Not a skill."""
        self.targets = {actuator["index"]: float(actuator["home"]) for actuator in self.actuators}
        self.mode_label = "repos"
        return {"ok": True, "mode": "repos", "targets": [round(self.targets[a["index"]], 6) for a in self.actuators]}

    def manual(self) -> dict[str, Any]:
        raise RuntimeError("mode manuel supprimé : la matière est l'unique source de mouvement")

    def set_named_targets(self, entries: list[dict[str, Any]]) -> None:
        """Relay named values; the bridge clips each one to its physical range."""
        for entry in entries:
            actuator = self._actuator(entry["id"])
            self.targets[actuator["index"]] = float(np.clip(float(entry["value"]), actuator["cmd_low"], actuator["cmd_high"]))

    def command(self, index_or_name: int | str, value: float) -> dict[str, Any]:
        raise RuntimeError("écriture manuelle supprimée : la matière est l'unique source de mouvement")

    def tip_position(self) -> np.ndarray | None:
        for name in ("hand", "attachment_site", "tool", "gripper"):
            try:
                return np.asarray(self.data.body(name).xpos, dtype=np.float64).copy()
            except Exception:
                continue
        return None

    def matter_observation(self) -> dict[str, Any]:
        values = [float(self.data.qpos[actuator["qposadr"]]) for actuator in self.actuators
                  if actuator["qposadr"] >= 0]
        return {"joint_values": values, "qvel": np.asarray(self.data.qvel, dtype=np.float64).copy(),
                "body": self.body_frame() or {}, "time_s": round(self.time, 4)}

    def _actuator(self, index_or_name: int | str) -> dict[str, Any]:
        if isinstance(index_or_name, int) or str(index_or_name).isdigit():
            index = int(index_or_name)
            for actuator in self.actuators:
                if actuator["index"] == index:
                    return actuator
        else:
            for actuator in self.actuators:
                if actuator["name"] == index_or_name or actuator["joint"] == index_or_name:
                    return actuator
            needle = _norm(str(index_or_name))
            for actuator in self.actuators:
                if needle in _norm(actuator["name"]) or (actuator["joint"] and needle in _norm(actuator["joint"])):
                    return actuator
        raise KeyError(f"actionneur inconnu : {index_or_name}")

    def _target(self, actuator: dict[str, Any]) -> float:
        target = float(self.targets.get(actuator["index"], actuator["home"]))
        return float(np.clip(target, actuator["cmd_low"], actuator["cmd_high"]))

    def step(self) -> None:
        self.data.xfrc_applied[:] = 0.0
        if self.force_state is not None:
            until = float(self.force_state["until_sim"])
            if self.time <= until:
                body_id = int(self.force_state["body_id"])
                self.data.xfrc_applied[body_id, :3] = self.force_state["force"]
                self.data.xfrc_applied[body_id, 3:] = self.force_state["torque"]
            else:
                self.force_state = None
        for actuator in self.actuators:
            target = self._target(actuator)
            index = actuator["index"]
            if actuator["direct"] and actuator["qposadr"] >= 0 and actuator["dofadr"] >= 0:
                position = float(self.data.qpos[actuator["qposadr"]])
                velocity = float(self.data.qvel[actuator["dofadr"]])
                torque = PD_KP * (target - position) - PD_KD * velocity
                self.data.ctrl[index] = float(np.clip(torque, actuator["ctrl_low"], actuator["ctrl_high"]))
            else:
                self.data.ctrl[index] = float(np.clip(target, actuator["ctrl_low"], actuator["ctrl_high"]))
        for _ in range(self.substeps):
            mujoco.mj_step(self.model, self.data)
        self.steps += 1
        self.time += self.substeps * float(self.model.opt.timestep)

    def sync_from_rust(self, state: dict[str, Any]) -> None:
        """Copy the Rust engine pose into the Python data used by the viewer."""
        qpos = np.asarray(state.get("qpos", ()), dtype=np.float64)
        qvel = np.asarray(state.get("qvel", ()), dtype=np.float64)
        if qpos.size == self.data.qpos.size:
            self.data.qpos[:] = qpos
        if qvel.size == self.data.qvel.size:
            self.data.qvel[:] = qvel
        self.time = float(state.get("time_s", self.time))
        self.steps = int(state.get("steps", self.steps))
        self.last_rust_provenance = state.get("provenance")
        if self.force_state is not None and self.time > float(self.force_state["until_sim"]):
            self.force_state = None
        motors = state.get("motors", [])
        if len(motors) == int(self.model.nu):
            for index, motor in enumerate(motors):
                self.data.ctrl[index] = float(motor.get("ctrl", self.data.ctrl[index]))
                if index in self.targets and "target" in motor:
                    self.targets[index] = float(motor["target"])
        self.data.time = self.time
        mujoco.mj_forward(self.model, self.data)

    # ------------------------------------------------------------------ forces
    def _body(self, body: int | str | None) -> tuple[int, str]:
        if body is None or body == "":
            return self.root_body, self.model.body(self.root_body).name or "base"
        if isinstance(body, int) or str(body).isdigit():
            body_id = int(body)
            if 0 <= body_id < int(self.model.nbody):
                return body_id, self.model.body(body_id).name or f"body_{body_id}"
        needle = _norm(str(body))
        for index in range(1, int(self.model.nbody)):
            name = self.model.body(index).name or ""
            if needle == _norm(name):
                return index, name
        for index in range(1, int(self.model.nbody)):
            name = self.model.body(index).name or ""
            if needle and needle in _norm(name):
                return index, name
        raise KeyError(f"corps inconnu : {body}")

    def apply_force(self, body: int | str | None, force: list[float], torque: list[float] | None = None,
                    duration_s: float = 0.5) -> dict[str, Any]:
        body_id, name = self._body(body)
        vector = np.asarray(force, dtype=np.float64).reshape(3)
        spin = np.asarray(torque or [0.0, 0.0, 0.0], dtype=np.float64).reshape(3)
        if not np.all(np.isfinite(vector)) or not np.all(np.isfinite(spin)):
            raise ValueError("force invalide")
        magnitude = float(np.linalg.norm(vector))
        if magnitude > 500.0:
            vector *= 500.0 / magnitude
        spin_magnitude = float(np.linalg.norm(spin))
        if spin_magnitude > 200.0:
            spin *= 200.0 / spin_magnitude
        if float(np.linalg.norm(vector)) < 1e-9 and float(np.linalg.norm(spin)) < 1e-9:
            raise ValueError("force nulle")
        duration = float(np.clip(duration_s, 0.02, 30.0))
        self.force_state = {
            "body_id": body_id,
            "body": name,
            "force": vector.copy(),
            "torque": spin.copy(),
            "duration_s": round(duration, 3),
            "until_sim": self.time + duration,
            "applied_at_s": round(self.time, 3),
            "seq": self.force_seq + 1,
        }
        self.force_seq += 1
        return self.force_payload()

    def clear_force(self) -> dict[str, Any]:
        self.force_state = None
        self.data.xfrc_applied[:] = 0.0
        return {"ok": True, "force": None}

    def force_payload(self) -> dict[str, Any] | None:
        if self.force_state is None:
            return None
        state = self.force_state
        return {
            "body": state["body"],
            "body_id": state["body_id"],
            "force": [round(float(value), 3) for value in state["force"]],
            "torque": [round(float(value), 3) for value in state["torque"]],
            "duration_s": state["duration_s"],
            "remaining_s": max(0.0, round(float(state["until_sim"]) - self.time, 3)),
            "seq": state["seq"],
        }

    # ------------------------------------------------------------------ instruction
    def set_instruction(self, text: str, message: str, *, understood: bool = True,
                        action: str | None = None,
                        provenance: dict[str, Any] | None = None) -> dict[str, Any]:
        """Record a language event.  It carries no motor value by itself."""
        sequence = int((self.last_instruction or {}).get("seq", 0)) + 1
        self.last_instruction = {
            "text": text,
            "message": message,
            "understood": understood,
            "action": action,
            "seq": sequence,
            "at_s": round(self.time, 3),
        }
        if provenance is not None:
            self.last_provenance = provenance
        return {"ok": True, "understood": understood, **self.last_instruction,
                "policy_hash": (provenance or {}).get("policy_hash")}

    # ------------------------------------------------------------------ state
    def body_frame(self) -> dict[str, float] | None:
        if not self.has_free or self.root_body <= 0:
            return None
        position = np.asarray(self.data.body(self.root_body).xpos, dtype=np.float64)
        rotation = np.asarray(self.data.body(self.root_body).xmat, dtype=np.float64).reshape(3, 3)
        yaw = math.degrees(math.atan2(float(rotation[1, 0]), float(rotation[0, 0])))
        return {"height": round(float(position[2]), 5), "upright": round(float(rotation[2, 2]), 5),
                "x": round(float(position[0]), 5), "y": round(float(position[1]), 5),
                "yaw_deg": round(yaw, 2)}

    def state(self, *, include_frame: bool = True) -> dict[str, Any]:
        frame = self.body_frame()
        fallen = bool(frame is not None and (frame["height"] < 0.12 or frame["upright"] < 0.45))
        joints = []
        for row in self.joints:
            value = float(self.data.qpos[row["qposadr"]])
            actuator = self.actuator_by_joint.get(row["index"])
            target = self._target(actuator) if actuator is not None else value
            unit = row["unit"]
            joints.append({
                "name": row["name"], "type": row["type"], "unit": unit,
                "value": round(value, 6),
                "angle_deg": round(math.degrees(value), 2) if unit == "deg" else None,
                "target": round(float(target), 6),
                "target_deg": round(math.degrees(target), 2) if unit == "deg" else None,
                "low": round(math.degrees(row["low"]), 2) if unit == "deg" else row["low"],
                "high": round(math.degrees(row["high"]), 2) if unit == "deg" else row["high"],
                "actuator": actuator["name"] if actuator is not None else None,
            })
        motors = []
        for actuator in self.actuators:
            target = self._target(actuator)
            actual = float(self.data.qpos[actuator["qposadr"]]) if actuator["qposadr"] >= 0 else None
            motors.append({
                "name": actuator["name"], "joint": actuator["joint"],
                "value": round(target, 5), "target": round(target, 5),
                "actual": round(actual, 5) if actual is not None else None,
                "ctrl": round(float(self.data.ctrl[actuator["index"]]), 5),
                "low": actuator["cmd_low"], "high": actuator["cmd_high"],
                "unit": actuator["unit"], "direct": actuator["direct"],
                "position": actuator["position"],
            })
        payload: dict[str, Any] = {
            "ok": True,
            "path": str(self.path.relative_to(LIBRARY)).replace("\\", "/"),
            "name": self.path.stem,
            "kind": "robot" if self.model.nu > 0 else "world",
            "mode": self.mode_label,
            "time_s": round(self.time, 4),
            "steps": self.steps,
            "nbody": int(self.model.nbody), "njnt": int(self.model.njnt), "nu": int(self.model.nu),
            "mass_kg": round(float(self.model.body_mass.sum()), 4),
            "extent": round(float(self.model.stat.extent), 4),
            "fallen": fallen, "body": frame,
            "contacts": int(self.data.ncon),
            "bodies": self.bodies,
            "motors": motors,
            "joints": joints,
            "provenance": self.last_provenance,
            "rust_provenance": self.last_rust_provenance,
            "force": self.force_payload(),
            "camera": {"azimuth": round(self.camera_azimuth, 2),
                       "elevation": round(self.camera_elevation, 2),
                       "distance": round(self.camera_distance, 3) if self.camera_distance is not None else None,
                       "follow": self.camera_follow},
            "instruction": self.last_instruction,
            "home_key": self.home_key,
            "frame_error": self.frame_error,
            "force_arrow_error": self.force_arrow_error,
            "frame_seq": self.frame_seq,
            "frame_ms": round((time.perf_counter() - self.last_frame_at) * 1000.0, 2) if self.last_frame_at else None,
        }
        if self.last_frame is not None:
            payload["frame_width"] = self.width
            payload["frame_height"] = self.height
        if include_frame and self.last_frame is not None:
            payload["frame_jpeg_b64"] = base64.b64encode(self.last_frame).decode("ascii")
        return payload

    def close(self) -> None:
        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None


class GenericSession:
    """One generic body in a 25 Hz thread; the page reads the state and the view.

    For the two models ported to the Rust engine (Go2 and Panda), the physics
    and the controller run in Rust; Python only keeps the model used to render
    the image and to expose the same state shape.  Other models keep the pure
    Python loop.  ``MYCELIA_RUST_LIBRARY=0`` forces the Python loop.
    """

    def __init__(self) -> None:
        self._body: GenericBody | None = None
        self._rust: RustSandbox | None = None
        self._matter: MatterPolicy | None = None
        self._matter_error: str | None = None
        self._manual = False
        self._engine = "python"
        self._rust_error: str | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._lock = threading.RLock()
        self._step_lock = threading.RLock()
        self._state: dict[str, Any] = {"ok": False, "error": "aucun modèle chargé"}
        self._started_at: float | None = None

    @staticmethod
    def _use_rust(path: Path) -> bool:
        if os.environ.get("MYCELIA_RUST_LIBRARY", "1").strip() == "0":
            return False
        target = str(path).lower().replace("\\", "/")
        return "unitree_go2/" in target or "franka_emika_panda/" in target

    def load(self, path: str) -> dict[str, Any]:
        target = resolve(path)
        with self._lock:
            self.stop()
            body = GenericBody(target)
            try:
                matter = policy_for_model(target)
                self._matter_error = None if matter is not None else \
                    "aucune matière entraînée pour ce corps ; le pont ne compose pas de mouvement"
            except Exception as error:  # noqa: BLE001 - report, never invent a gait
                matter = None
                self._matter_error = f"{type(error).__name__}: {error}"
            rust: RustSandbox | None = None
            if self._use_rust(target):
                try:
                    rust = RustSandbox()
                    body.sync_from_rust(rust.load(target))
                except Exception as error:  # noqa: BLE001 - fall back, do not break the page
                    self._rust_error = f"{type(error).__name__}: {error}"
                    if rust is not None:
                        rust.close()
                    rust = None
            self._body = body
            self._rust = rust
            self._matter = matter
            self._manual = False
            if matter is not None:
                matter.reset()
                body.mode_label = "matière"
            else:
                body.mode_label = "repos"
            self._engine = "rust" if rust is not None else "python"
            self._running = True
            self._started_at = time.perf_counter()
            self._thread = threading.Thread(target=self._loop, name="s46-generic", daemon=True)
            self._thread.start()
            payload = body.state(include_frame=False)
            payload["engine"] = self._engine
            payload["rust_error"] = self._rust_error
            payload["matter"] = matter.state() if matter is not None else \
                {"ok": False, "present": False, "error": self._matter_error}
            payload["matter_error"] = self._matter_error
            payload["manual"] = False
            return payload

    def _loop(self) -> None:
        body = self._body
        rust = self._rust
        if body is None:
            return
        period = 1.0 / 25.0
        next_tick = time.perf_counter()
        try:
            while self._running and self._body is body:
                try:
                    with self._step_lock:
                        if self._matter is not None and not self._manual:
                            try:
                                observation = body.matter_observation()
                                result = self._matter.act(observation, tip=body.tip_position(), dt=0.04)
                                if result.get("ok"):
                                    body.last_provenance = result
                                    if rust is not None:
                                        rust.targets(result["named_inputs"], source=result["policy_hash"],
                                                     intent=result["intent"])
                                    else:
                                        body.set_named_targets(result["named_inputs"])
                                else:
                                    body.mode_label = "repos"
                            except Exception as error:  # noqa: BLE001 - safety, not a fallback skill
                                self._matter_error = f"{type(error).__name__}: {error}"
                                self._matter = None
                                body.hold()
                                if rust is not None:
                                    try:
                                        rust.estop()
                                    except Exception:
                                        pass
                        if rust is not None:
                            try:
                                body.sync_from_rust(rust.step_obs(2))
                            except Exception as error:  # noqa: BLE001 - fall back once
                                self._rust_error = f"{type(error).__name__}: {error}"
                                self._engine = "python"
                                self._rust = None
                                rust.close()
                                rust = None
                                body.step()
                                body.step()
                        else:
                            body.step()
                            body.step()
                        body.render()
                        self._state = body.state(include_frame=False)
                        self._state["engine"] = self._engine
                        self._state["rust_error"] = self._rust_error
                        self._state["matter"] = self._matter.state() if self._matter is not None else \
                            {"ok": False, "present": False, "error": self._matter_error}
                        self._state["matter_error"] = self._matter_error
                        self._state["manual"] = self._manual
                except Exception as error:  # noqa: BLE001 - publish, keep the page alive
                    self._state = {"ok": False, "error": f"{type(error).__name__}: {error}",
                                   "path": str(body.path.relative_to(LIBRARY)).replace("\\", "/")}
                next_tick += period
                delay = next_tick - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
                else:
                    next_tick = time.perf_counter()
        finally:
            if rust is not None:
                rust.close()
            body.close()

    def state(self, *, include_frame: bool = True) -> dict[str, Any]:
        with self._lock:
            state = dict(self._state)
            body = self._body
            if not include_frame:
                state.pop("frame_jpeg_b64", None)
        if include_frame and "frame_jpeg_b64" not in state and body is not None and body.last_frame:
            state["frame_jpeg_b64"] = base64.b64encode(body.last_frame).decode("ascii")
            state["frame_width"] = body.width
            state["frame_height"] = body.height
        state["uptime_s"] = round(time.perf_counter() - self._started_at, 2) if self._started_at else None
        state.setdefault("engine", self._engine)
        state["matter"] = self._matter.state() if self._matter is not None else \
            {"ok": False, "present": False, "error": self._matter_error}
        state["matter_error"] = self._matter_error
        state["manual"] = self._manual
        return state

    def frame(self) -> tuple[int, bytes | None]:
        """Latest rendered JPEG, for the continuous image stream."""
        with self._lock:
            body = self._body
        if body is None:
            return 0, None
        return int(body.frame_seq), body.last_frame

    def running(self) -> bool:
        with self._lock:
            return bool(self._running and self._body is not None)

    def _forward_rust(self, method: str, *args: Any) -> None:
        if self._rust is None:
            return
        try:
            getattr(self._rust, method)(*args)
        except Exception as error:  # noqa: BLE001 - the Python state stays usable
            self._rust_error = f"{type(error).__name__}: {error}"

    def command(self, actuator: int | str, value: float) -> dict[str, Any]:
        raise RuntimeError("écriture manuelle supprimée : la matière est l'unique source de mouvement")

    def hold(self) -> dict[str, Any]:
        """Idle safety: the matter receives stand, or targets return home."""
        with self._lock, self._step_lock:
            if self._body is None:
                raise RuntimeError("aucun modèle chargé")
            self._manual = False
            if self._matter is not None:
                intent = self._matter.set_intent("tiens-toi")
                self._body.mode_label = "matière"
                return {"ok": True, "mode": "matière", "intent": intent.get("intent")}
            return self._body.hold()

    def manual(self) -> dict[str, Any]:
        raise RuntimeError("mode manuel supprimé : la matière est l'unique source de mouvement")

    def force(self, body: int | str | None, force: list[float], torque: list[float] | None,
              duration_s: float) -> dict[str, Any]:
        with self._lock, self._step_lock:
            if self._body is None:
                raise RuntimeError("aucun modèle chargé")
            result = self._body.apply_force(body, force, torque, duration_s)
            self._forward_rust("force", "" if body is None else str(body), force, torque, duration_s)
            return {"ok": True, **result}

    def clear_force(self) -> dict[str, Any]:
        with self._lock, self._step_lock:
            if self._body is None:
                raise RuntimeError("aucun modèle chargé")
            result = self._body.clear_force()
            self._forward_rust("clear_force")
            return result

    def camera(self, azimuth: float | None = None, elevation: float | None = None,
               distance: float | None = None, follow: bool | None = None,
               reset: bool = False) -> dict[str, Any]:
        with self._lock, self._step_lock:
            if self._body is None:
                raise RuntimeError("aucun modèle chargé")
            if reset:
                return self._body.reset_camera()
            return self._body.set_camera(azimuth, elevation, distance, follow)

    def instruct(self, text: str) -> dict[str, Any]:
        raw = " ".join(str(text).split())[:400]
        folded = _norm(raw)
        with self._lock, self._step_lock:
            body = self._body
            if body is None:
                raise RuntimeError("aucun modèle chargé")
            if any(word in folded for word in ("reinitialise", "reinitialiser", "reset", "remets", "redresse")):
                self.reset()
                return body.set_instruction(raw, "Corps remis dans sa pose d'origine.", action="reset")
            if any(word in folded for word in ("arrete", "stop", "immobile", "repos", "tiens", "debout", "hold")):
                self._manual = False
                if self._matter is not None:
                    intent = self._matter.set_intent("tiens-toi")
                    body.mode_label = "matière"
                    return body.set_instruction(raw, f"La matière tient la position (intent {intent.get('intent')}).",
                                                action="intent", provenance=self._matter.state())
                body.hold()
                return body.set_instruction(raw, "Position de repos : cibles revenues à la pose d'origine.", action="hold")
            if self._matter is None:
                return body.set_instruction(
                    raw, "Ce corps n'a pas de matière entraînée. Le pont ne compose aucun mouvement ; "
                         "utilise une entrée moteur nommée ou applique une force.", understood=False)
            self._manual = False
            intent = self._matter.set_intent(raw)
            if intent.get("error"):
                return body.set_instruction(raw, intent["error"], understood=False)
            if intent.get("understood") is False:
                return body.set_instruction(
                    raw, "La matière ne connaît pas cet intent. Elle ne joue aucune macro ; "
                         "essaie avance, recule, gauche, droite, tiens-toi.", understood=False)
            body.mode_label = "matière"
            policy = self._matter.state()
            message = (f"La matière a reçu l'intent « {intent.get('intent')} » ; elle compose les valeurs "
                       f"moteur (politique {policy['policy_hash'][:12]}…).")
            return body.set_instruction(raw, message, action="intent", provenance=policy)

    def reach(self, target: list[float]) -> dict[str, Any]:
        with self._lock, self._step_lock:
            if self._body is None:
                raise RuntimeError("aucun modèle chargé")
            if self._matter is None or self._matter.kind != "bras":
                raise ValueError("ce corps n'a pas de matière d'atteinte")
            values = [float(value) for value in target]
            if len(values) != 3 or not all(math.isfinite(value) for value in values):
                raise ValueError("cible x,y,z attendue")
            self._manual = False
            intent = self._matter.set_intent("atteins", target=values)
            self._body.mode_label = "matière"
            return {"ok": True, "target": values, "intent": intent.get("intent"),
                    "policy_hash": self._matter.state_hash}

    def reset(self) -> dict[str, Any]:
        with self._lock, self._step_lock:
            if self._body is None:
                raise RuntimeError("aucun modèle chargé")
            self._manual = False
            self._body.reset()
            self._forward_rust("reset")
            if self._matter is not None:
                self._matter.reset()
                self._body.mode_label = "matière"
            payload = self._body.state(include_frame=False)
            payload["engine"] = self._engine
            payload["matter"] = self._matter.state() if self._matter is not None else \
                {"ok": False, "present": False, "error": self._matter_error}
            payload["matter_error"] = self._matter_error
            payload["manual"] = False
            return payload

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._thread = None
        if self._rust is not None:
            self._rust.close()
            self._rust = None
        self._engine = "python"
        self._rust_error = None
        self._matter = None
        self._manual = False
        # The renderer is closed by the thread that created it (see _loop.finally).
        self._body = None
        self._started_at = None
        self._state = {"ok": False, "error": "aucun modèle chargé"}


def index_summary() -> dict[str, Any]:
    index = load_index()
    return {"counts": index.get("counts", {}), "default": index.get("default"),
            "sources": index.get("sources", {}), "scanned_at": index.get("scanned_at"),
            "errors": len(index.get("errors", []))}


def list_models(*, query: str = "", kind: str = "", source: str = "", limit: int = 200, offset: int = 0) -> dict[str, Any]:
    index = load_index()
    rows = index.get("rows", [])
    needle = query.strip().lower()
    if needle:
        rows = [row for row in rows if needle in row.get("path", "").lower()]
    if kind:
        rows = [row for row in rows if row.get("kind") == kind]
    if source:
        rows = [row for row in rows if row.get("source") == source]
    total = len(rows)
    rows = rows[offset:offset + limit]
    return {"ok": True, "total": total, "offset": offset, "limit": limit, "rows": rows}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--seconds", type=float, default=2.0)
    args = parser.parse_args()
    body = GenericBody(resolve(args.path))
    for _ in range(int(args.seconds * 50)):
        body.step()
        if body.steps % 5 == 0:
            body.render()
    print(json.dumps(body.state(include_frame=False), ensure_ascii=False, indent=1))
    body.close()
