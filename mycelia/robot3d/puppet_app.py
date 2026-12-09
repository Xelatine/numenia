"""Numenia S44 - application de bureau du pantin articulé.

The twenty joint targets come from the frozen S44 controller stack (neural
head + CPG + measured life overlay); MuJoCo owns the body, the contacts and
the balance physics at 500 Hz.  The native viewer shows the model itself, a
true 3D joint skeleton and a live HUD.  No prerecorded animation is used:
the puppet is the measured simulation.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any

import mujoco
import mujoco.viewer
import numpy as np

from mycelia.robot3d.avatar import DEFAULT_VRM
from mycelia.robot3d.balance import force_report
from mycelia.robot3d.branch import MotorVisionBranch
from mycelia.robot3d.demo import BRANCH, BRANCH_FALLBACK, DEMO_SEEDS, measured_action
from mycelia.robot3d.humanoid import JOINT_NAMES, PART_ORDER, SCENES
from mycelia.robot3d.life import LifeController
from mycelia.robot3d.world import HumanoidWorld

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BRANCH = BRANCH if BRANCH.exists() else BRANCH_FALLBACK

# Part centres used by the overlay.  The physics model itself is the body.
BONES = (
    ("pelvis", "abdomen"),
    ("abdomen", "torso"),
    ("torso", "chest"),
    ("chest", "neck"),
    ("neck", "head"),
    ("chest", "upper_arm_l"),
    ("upper_arm_l", "forearm_l"),
    ("forearm_l", "hand_l"),
    ("chest", "upper_arm_r"),
    ("upper_arm_r", "forearm_r"),
    ("forearm_r", "hand_r"),
    ("pelvis", "thigh_l"),
    ("thigh_l", "shin_l"),
    ("shin_l", "foot_l"),
    ("pelvis", "thigh_r"),
    ("thigh_r", "shin_r"),
    ("shin_r", "foot_r"),
)

# The desktop puppet is a wooden articulated mannequin.  Only the colour
# changes: the twenty joints, the contacts and the physics stay the S44 body.
MANNEQUIN_PALETTE = {
    "pelvis": (0.42, 0.26, 0.14, 1.0),
    "abdomen": (0.62, 0.42, 0.25, 1.0),
    "torso": (0.48, 0.30, 0.17, 1.0),
    "chest": (0.55, 0.36, 0.21, 1.0),
    "neck": (0.74, 0.54, 0.35, 1.0),
    "head": (0.80, 0.60, 0.41, 1.0),
    "upper_arm_l": (0.70, 0.49, 0.31, 1.0),
    "upper_arm_r": (0.70, 0.49, 0.31, 1.0),
    "forearm_l": (0.75, 0.55, 0.36, 1.0),
    "forearm_r": (0.75, 0.55, 0.36, 1.0),
    "hand_l": (0.38, 0.23, 0.12, 1.0),
    "hand_r": (0.38, 0.23, 0.12, 1.0),
    "thigh_l": (0.56, 0.36, 0.21, 1.0),
    "thigh_r": (0.56, 0.36, 0.21, 1.0),
    "shin_l": (0.64, 0.44, 0.27, 1.0),
    "shin_r": (0.64, 0.44, 0.27, 1.0),
    "foot_l": (0.28, 0.17, 0.09, 1.0),
    "foot_r": (0.28, 0.17, 0.09, 1.0),
}

JOINT_COLOR = (1.0, 0.78, 0.20, 1.0)
BONE_COLOR = (0.20, 0.55, 1.0, 0.95)
TRAIL_COLOR = (0.20, 0.65, 1.0, 0.35)
XRAY_ALPHA = 0.20


def _paint_mannequin(model) -> None:
    for geom_id in range(model.ngeom):
        body_name = model.body(int(model.geom_bodyid[geom_id])).name
        rgba = MANNEQUIN_PALETTE.get(body_name)
        if rgba is not None:
            model.geom_rgba[geom_id] = rgba


def _resolve_branch(path: str | None) -> Path:
    chosen = Path(path) if path else DEFAULT_BRANCH
    if not chosen.exists():
        raise FileNotFoundError(f"branche motrice absente: {chosen}")
    return chosen


class Puppet:
    """The AI + physics core, independent from any window."""

    def __init__(
        self,
        *,
        seed: int = DEMO_SEEDS[0],
        scene: str = "open",
        task: str = "walk",
        max_seconds: float = 3600.0,
        branch_path: str | None = None,
        avatar_path: str | None = str(DEFAULT_VRM),
    ) -> None:
        self.branch_path = _resolve_branch(branch_path)
        self.branch = MotorVisionBranch.load(self.branch_path)
        self.branch_stamp = self._branch_stamp()
        self.life = LifeController(seed=int(seed))
        self.scene = scene
        self.task = task if task in ("walk", "stand") else "walk"
        self.max_seconds = float(max_seconds)
        self.world = HumanoidWorld(
            scene,
            seed=int(seed),
            max_seconds=self.max_seconds,
            task=self.task,
            vision=False,
            ball_collides=False,
            avatar_path=avatar_path,
        )
        if self.world.avatar is None:
            _paint_mannequin(self.world.model)
        self.body_geoms = tuple(
            (index, float(self.world.model.geom_rgba[index, 3]))
            for index in _body_geom_ids(self.world)
        )
        self.seed = int(seed)
        self.episode = 1
        self.episodes_done = 0
        self.falls = 0
        self.last_action = np.zeros(len(JOINT_NAMES), dtype=np.float64)
        self.push_force = 0.0
        self.push_until = 0.0
        self.trail: list[tuple[float, float]] = []
        self._last_trail: tuple[float, float] | None = None
        self._record_trail()
        self.branch_hash = self.branch.state_hash()
        self.parameter_count = self.branch.parameter_count()
        self.law9 = self.branch.validate_origins()
        print(f"avatar {self.world.avatar_name}", file=sys.stderr)

    def next_seed(self) -> int:
        try:
            index = DEMO_SEEDS.index(self.seed)
        except ValueError:
            index = -1
        return DEMO_SEEDS[(index + 1) % len(DEMO_SEEDS)]

    def reset(self, seed: int | None = None) -> None:
        selected = int(seed) if seed is not None else self.next_seed()
        self.seed = selected
        self.episode += 1
        self.life = LifeController(seed=selected)
        self.world.reset(seed=selected)
        self.push_until = 0.0
        self.trail = []
        self._last_trail = None
        self._record_trail()
        self.last_action = np.zeros(len(JOINT_NAMES), dtype=np.float64)

    def _record_trail(self) -> None:
        position = np.asarray(self.world.data.body("pelvis").xpos, dtype=np.float64)
        point = (float(position[0]), float(position[1]))
        if self._last_trail is None or math.hypot(point[0] - self._last_trail[0], point[1] - self._last_trail[1]) >= 0.20:
            self.trail.append(point)
            self._last_trail = point
            if len(self.trail) > 180:
                self.trail = self.trail[-180:]

    def step(self) -> bool:
        """One AI control tick, then the physics; returns True at episode end."""
        chest = self.world.model.body("chest").id
        if self.world.time < self.push_until:
            self.world.data.xfrc_applied[chest, 0] = self.push_force
        else:
            self.world.data.xfrc_applied[chest, 0] = 0.0
        action = measured_action(self.branch, self.world, self.life, mode=self.task)
        _, _, done, _ = self.world.step(action)
        if done and self.world.fallen:
            self.world.settle()
        self.last_action = action
        self._record_trail()
        if done:
            self.episodes_done += 1
            if self.world.fallen:
                self.falls += 1
            return True
        return False

    def push(self, force: float = 200.0, seconds: float = 0.3) -> None:
        """Shove the chest forward: the walk may fall, then the app waits for R."""
        self.push_force = float(force)
        self.push_until = float(self.world.time) + float(seconds)

    def status(self) -> dict[str, Any]:
        position = np.asarray(self.world.data.body("pelvis").xpos, dtype=np.float64)
        quat = np.asarray(self.world.data.body("pelvis").xquat, dtype=np.float64)
        qw, qx, qy, qz = (float(v) for v in quat)
        yaw = math.degrees(math.atan2(2.0 * (qw * qz + qx * qy), 1.0 - 2.0 * (qy * qy + qz * qz)))
        return {
            "episode": self.episode,
            "seed": self.seed,
            "time": float(self.world.time),
            "distance": float(self.world.distance),
            "falls": self.falls,
            "episodes_done": self.episodes_done,
            "height": float(position[2]),
            "yaw": float(yaw),
            "fell": bool(self.world.fallen),
            "contacts": list(self.world.contacts),
            "balance": force_report(self.world),
            "action_mean_abs": float(np.mean(np.abs(self.last_action))),
            "reward": float(self.world.total_reward),
            "avatar": self.world.avatar_name,
            "view": "3D" if self.world.avatar else "mannequin",
            "branch": self.branch_path.name,
            "branch_hash": self.branch_hash[:16],
            "parameters": self.parameter_count,
            "law9_ok": bool(self.law9.get("ok")),
            "joints": len(JOINT_NAMES),
        }

    def _branch_stamp(self) -> tuple[int, int]:
        stat = self.branch_path.stat()
        return (int(stat.st_mtime_ns), int(stat.st_size))

    def branch_changed(self) -> bool:
        try:
            return self._branch_stamp() != self.branch_stamp
        except OSError:
            return False

    def reload_branch(self) -> dict[str, Any]:
        """Swap the motor brain while the body keeps running."""
        branch = MotorVisionBranch.load(self.branch_path)
        if branch.observation_size != self.world.observation_size:
            raise ValueError(
                f"observation {branch.observation_size} au lieu de {self.world.observation_size}"
            )
        if branch.action_size != self.world.action_size:
            raise ValueError(f"action {branch.action_size} au lieu de {self.world.action_size}")
        self.branch = branch
        self.branch_hash = branch.state_hash()
        self.parameter_count = branch.parameter_count()
        self.law9 = branch.validate_origins()
        self.branch_stamp = self._branch_stamp()
        return {
            "hash": self.branch_hash,
            "parameters": self.parameter_count,
            "law9_ok": bool(self.law9.get("ok")),
        }


def _sphere(scene, position, radius: float, rgba) -> None:
    if scene.ngeom >= len(scene.geoms):
        return
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(
        geom,
        int(mujoco.mjtGeom.mjGEOM_SPHERE),
        np.asarray([radius, 0.0, 0.0], dtype=np.float64),
        np.asarray(position, dtype=np.float64),
        np.eye(3).reshape(-1).astype(np.float64),
        np.asarray(rgba, dtype=np.float32),
    )
    scene.ngeom += 1


def _capsule(scene, start, end, radius: float, rgba) -> None:
    if scene.ngeom >= len(scene.geoms):
        return
    a = np.asarray(start, dtype=np.float64)
    b = np.asarray(end, dtype=np.float64)
    delta = b - a
    length = float(np.linalg.norm(delta))
    if length < 1e-5:
        return
    direction = delta / length
    reference = np.asarray([1.0, 0.0, 0.0]) if abs(direction[0]) < 0.9 else np.asarray([0.0, 1.0, 0.0])
    right = np.cross(reference, direction)
    right /= max(float(np.linalg.norm(right)), 1e-9)
    up = np.cross(direction, right)
    orientation = np.column_stack((right, up, direction)).reshape(-1)
    geom = scene.geoms[scene.ngeom]
    mujoco.mjv_initGeom(
        geom,
        int(mujoco.mjtGeom.mjGEOM_CAPSULE),
        np.asarray([radius, length / 2.0, 0.0], dtype=np.float64),
        (a + b) / 2.0,
        orientation,
        np.asarray(rgba, dtype=np.float32),
    )
    scene.ngeom += 1


def _body_geom_ids(world) -> tuple[int, ...]:
    """Geom ids of the body the window shows: the avatar or the mannequin."""
    model = world.model
    if world.avatar is not None:
        return tuple(
            index for index in range(model.ngeom)
            if model.geom(index).name.startswith("av_geom_")
        )
    return tuple(
        index for index in range(model.ngeom)
        if model.body(int(model.geom_bodyid[index])).name in PART_ORDER
    )


def _set_body_alpha(puppet: "Puppet", alpha: float) -> None:
    """Translucent body while the skeleton is on, so the bones read in 3D."""
    model = puppet.world.model
    for geom_id, base in puppet.body_geoms:
        model.geom_rgba[geom_id, 3] = base * alpha


def _draw_avatar_skeleton(scene, data, avatar) -> None:
    """Skeleton of the visible body: the VRM bones, not the physics body."""
    positions = {
        name: np.asarray(data.mocap_pos[mocap_id], dtype=np.float64)
        for name, mocap_id in avatar.mocap_ids.items()
    }
    for point in positions.values():
        _sphere(scene, point, 0.038, JOINT_COLOR)
    for bone in avatar.bones:
        parent = bone["parent"]
        if parent is not None and parent in positions and bone["name"] in positions:
            _capsule(scene, positions[parent], positions[bone["name"]], 0.014, BONE_COLOR)
    # The VRM rig stops at the ankle.  The boot spans x -0.063..0.169 and
    # z -0.111..0.02 around the ankle: draw the toe and the heel on the sole.
    toe_local = np.asarray([0.160, 0.0, -0.085], dtype=np.float64)
    heel_local = np.asarray([-0.060, 0.0, -0.085], dtype=np.float64)
    rotation = np.zeros(9)
    for side in ("l", "r"):
        name = f"foot_{side}"
        if name not in positions:
            continue
        mujoco.mju_quat2Mat(rotation, np.asarray(data.mocap_quat[avatar.mocap_ids[name]], dtype=np.float64))
        foot = positions[name]
        rot = rotation.reshape(3, 3)
        toe = foot + rot @ toe_local
        heel = foot + rot @ heel_local
        _capsule(scene, foot, toe, 0.012, BONE_COLOR)
        _capsule(scene, foot, heel, 0.012, BONE_COLOR)
        _sphere(scene, toe, 0.026, JOINT_COLOR)
        _sphere(scene, heel, 0.020, JOINT_COLOR)


def _draw_scene(scene, puppet: "Puppet", *, overlay: bool = True) -> None:
    """Draw the 3D skeleton of the body that is visible, in its own rig."""
    if not overlay:
        return
    data = puppet.world.data
    model = puppet.world.model
    if puppet.world.avatar is not None:
        _draw_avatar_skeleton(scene, data, puppet.world.avatar)
    else:
        for name in JOINT_NAMES:
            joint_id = model.joint(name).id
            _sphere(scene, data.xanchor[joint_id], 0.028, JOINT_COLOR)
        for left, right in BONES:
            _capsule(scene, data.body(left).xpos, data.body(right).xpos, 0.010, BONE_COLOR)
        for side in ("l", "r"):
            foot = data.body(f"foot_{side}")
            rot = np.asarray(foot.xmat).reshape(3, 3)
            toe = np.asarray(foot.xpos) + rot @ np.asarray([0.17, 0.0, -0.03])
            heel = np.asarray(foot.xpos) + rot @ np.asarray([-0.09, 0.0, -0.03])
            _capsule(scene, foot.xpos, toe, 0.010, BONE_COLOR)
            _capsule(scene, foot.xpos, heel, 0.010, BONE_COLOR)
            _sphere(scene, toe, 0.024, JOINT_COLOR)
            _sphere(scene, heel, 0.018, JOINT_COLOR)
    for x, y in puppet.trail:
        _sphere(scene, (x, y, 0.018), 0.018, TRAIL_COLOR)


def _brand_window(title: str) -> str | None:
    """Rename this process's MuJoCo window on Windows; return the old title."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[str] = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _lparam):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != os.getpid():
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        if "mujoco" in buffer.value.lower():
            user32.SetWindowTextW(hwnd, title)
            found.append(buffer.value)
        return True

    user32.EnumWindows(callback_type(callback), 0)
    return found[0] if found else None


def _ensure_streams() -> None:
    """pythonw has no console: keep diagnostics in a temp file instead."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    stream = open(Path(tempfile.gettempdir()) / "numenia_puppet_app.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


_MUTEX = None


def _single_instance() -> bool:
    """One window per user session; a second launch exits cleanly."""
    global _MUTEX
    if sys.platform != "win32":
        return True
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _MUTEX = kernel32.CreateMutexW(None, True, "Local\\NumeniaPuppetS44")
    return bool(_MUTEX) and ctypes.get_last_error() != 183


class PuppetWindow:
    """Native window: the AI-driven articulated body and its physics."""

    def __init__(self, puppet: Puppet, *, follow: bool = True, overlay: bool = False, seconds: float = 0.0) -> None:
        self.puppet = puppet
        self.follow = bool(follow)
        self.overlay = bool(overlay)
        self.paused = False
        self.slow = False
        self.pending_reset = False
        self.pending_branch = False
        self.quit = False
        self._branch_gate = time.monotonic()
        self.finished = False
        self.stop_at = time.monotonic() + float(seconds) if seconds > 0 else None
        self.viewer = mujoco.viewer.launch_passive(
            puppet.world.model,
            puppet.world.data,
            key_callback=self._key,
            show_left_ui=False,
            show_right_ui=False,
        )
        self.viewer.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.viewer.cam.distance = 3.2
        self.viewer.cam.azimuth = 135.0
        self.viewer.cam.elevation = -12.0
        self._set_follow_target(immediate=True)
        branded = None
        for _ in range(20):
            branded = _brand_window("Numenia - Robot humanoide S44")
            if branded:
                break
            time.sleep(0.05)
        self._log(f"viewer opened ({branded or 'titre systeme'})")

    def _log(self, message: str) -> None:
        print(message, flush=True)

    def _key(self, key: int) -> None:
        import glfw

        if key == glfw.KEY_SPACE:
            self.paused = not self.paused
        elif key == glfw.KEY_R:
            self.pending_reset = True
        elif key == glfw.KEY_S:
            self.slow = not self.slow
        elif key == glfw.KEY_V:
            self.overlay = not self.overlay
        elif key == glfw.KEY_F:
            self.follow = not self.follow
        elif key == glfw.KEY_B:
            self.pending_branch = True
        elif key == glfw.KEY_T:
            self.puppet.push()
            self._log("poussee T")
        elif key == glfw.KEY_Q:
            self.quit = True
        elif key == glfw.KEY_ESCAPE:
            self.quit = True

    def _reload_branch(self, reason: str) -> None:
        try:
            info = self.puppet.reload_branch()
        except Exception as error:
            self._log(f"cerveau non recharge ({reason}): {type(error).__name__}: {error}")
            return
        self._log(
            f"cerveau recharge ({reason}) {info['hash'][:16]} params {info['parameters']} "
            f"loi9 {info['law9_ok']}"
        )

    def _set_follow_target(self, *, immediate: bool = False) -> None:
        if not self.follow:
            return
        position = np.asarray(self.puppet.world.data.body("pelvis").xpos, dtype=np.float64)
        target = np.asarray([position[0], position[1], max(0.95, position[2] + 0.12)], dtype=np.float64)
        if immediate:
            self.viewer.cam.lookat[:] = target
        else:
            self.viewer.cam.lookat[:] = 0.88 * np.asarray(self.viewer.cam.lookat) + 0.12 * target

    def _draw_overlay(self) -> None:
        _set_body_alpha(self.puppet, XRAY_ALPHA if self.overlay else 1.0)
        scene = self.viewer.user_scn
        scene.ngeom = 0
        _draw_scene(scene, self.puppet, overlay=self.overlay)

    def _hud(self) -> list[tuple[Any, Any, str, str]]:
        state = self.puppet.status()
        if self.paused:
            mode = "PAUSE"
        elif self.finished:
            mode = "CHUTE" if self.puppet.world.fallen else "FIN"
        else:
            mode = "MARCHE" if self.puppet.task == "walk" else "DEBOUT"
        contacts = "/".join("oui" if c else "non" for c in state["contacts"])
        left_top = "NUMENIA - ROBOT HUMANOIDE S44"
        right_top = f"episode {state['episode']}  graine {state['seed']}"
        left_bottom = f"IA S44 tete+CPG+vie -> {state['joints']} articulations"
        balance = state.get("balance") or {}
        force_line = ""
        if balance:
            zmp = balance.get("zmp", [0.0, 0.0])
            support = "oui" if balance.get("supported") else "non"
            force_line = (
                f"force L {balance['foot_left_n']:.0f} R {balance['foot_right_n']:.0f} N  "
                f"poids {balance['weight_n']:.0f} N  ZMP {zmp[0]:+.2f} {zmp[1]:+.2f}  "
                f"marge {balance['margin_m']:+.3f} m  appui {support}  "
                f"jambe {balance['leg_peak_nm']:.0f} Nm"
            )
        right_bottom = f"t {state['time']:.2f} s  d {state['distance']:.2f} m  chutes {state['falls']}  hauteur {state['height']:.2f} m"
        status = f"{mode}  contacts {contacts}  action|moy| {state['action_mean_abs']:.3f}  cap {state['yaw']:.0f} deg  vue {state['view']}"
        provenance = f"{state['avatar']}  {state['parameters']:,} params  R {state['reward']:.0f}  hash {state['branch_hash']}"
        controls = "Espace pause  R reset  S ralenti  V squelette 3D  F suivi  B cerveau  T pousser  Q quitter"
        if self.finished:
            status += "  - R pour relancer"
        return [
            (mujoco.mjtFontScale.mjFONTSCALE_150, mujoco.mjtGridPos.mjGRID_TOPLEFT, left_top, right_top),
            (mujoco.mjtFontScale.mjFONTSCALE_100, mujoco.mjtGridPos.mjGRID_TOPRIGHT, status, provenance),
            (mujoco.mjtFontScale.mjFONTSCALE_100, mujoco.mjtGridPos.mjGRID_BOTTOMLEFT, left_bottom, force_line),
            (mujoco.mjtFontScale.mjFONTSCALE_100, mujoco.mjtGridPos.mjGRID_BOTTOMRIGHT, right_bottom, controls),
        ]

    def run(self) -> None:
        viewer = self.viewer
        period = 1.0 / 50.0
        last_report = 0.0
        try:
            with viewer:
                while viewer.is_running() and not self.quit:
                    started = time.perf_counter()
                    now = time.monotonic()
                    if self.pending_branch:
                        self.pending_branch = False
                        self._reload_branch("manuel")
                    if now - self._branch_gate >= 1.0:
                        self._branch_gate = now
                        if self.puppet.branch_changed():
                            self._reload_branch("fichier")
                    if self.stop_at is not None and now >= self.stop_at:
                        break
                    if self.pending_reset:
                        self.pending_reset = False
                        self.finished = False
                        self.puppet.reset()
                        last_report = 0.0
                        self._set_follow_target(immediate=True)
                        self._log("reset")
                    if not self.paused and not self.finished:
                        if self.puppet.step():
                            self.finished = True
                            self._log("episode fini - R pour relancer")
                    self._set_follow_target()
                    self._draw_overlay()
                    viewer.set_texts(self._hud())
                    viewer.sync()
                    if self.puppet.world.time - last_report >= 1.0:
                        last_report = self.puppet.world.time
                        state = self.puppet.status()
                        self._log(
                            f"ep {state['episode']} seed {state['seed']} t {state['time']:.1f} "
                            f"d {state['distance']:.2f} chutes {state['falls']} "
                            f"action|moy| {state['action_mean_abs']:.3f}"
                        )
                    delay = started + period * (3.0 if self.slow else 1.0) - time.perf_counter()
                    if delay > 0:
                        time.sleep(delay)
        finally:
            try:
                viewer.close()
            except Exception:
                pass
            self.puppet.world.close()
            self._log("viewer closed")


def _write_png(path: Path, rgb: np.ndarray) -> None:
    """Write a small RGB PNG without adding an image dependency."""
    image = np.ascontiguousarray(rgb, dtype=np.uint8)
    height, width, _ = image.shape
    raw = b"".join(b"\x00" + image[row].tobytes() for row in range(height))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _snapshot(puppet: Puppet, path: Path, steps: int) -> dict[str, Any]:
    for _ in range(max(1, steps)):
        if puppet.step():
            break
    renderer = mujoco.Renderer(puppet.world.model, height=480, width=640)
    try:
        position = np.asarray(puppet.world.data.body("pelvis").xpos, dtype=np.float64)
        camera = mujoco.MjvCamera()
        camera.type = mujoco.mjtCamera.mjCAMERA_FREE
        camera.lookat[:] = [position[0], position[1], position[2] + 0.12]
        camera.distance = 3.0
        camera.azimuth = 135.0
        camera.elevation = -12.0
        renderer.update_scene(puppet.world.data, camera=camera)
        _draw_scene(renderer.scene, puppet, overlay=False)
        image = renderer.render()
        _write_png(path, image)
    finally:
        renderer.close()
    return {"snapshot": str(path), "steps": steps, **puppet.status()}


def _self_test(puppet: Puppet, steps: int) -> dict[str, Any]:
    actions: list[np.ndarray] = []
    for _ in range(max(1, steps)):
        ended = puppet.step()
        actions.append(puppet.last_action.copy())
        if ended:
            break
    values = np.asarray(actions, dtype=np.float64)
    state = puppet.status()
    balance = state.get("balance") or {}
    try:
        reload_info = puppet.reload_branch()
        reload_ok = True
    except Exception as error:
        reload_info = {"error": f"{type(error).__name__}: {error}"}
        reload_ok = False
    zmp = balance.get("zmp") or [float("nan"), float("nan")]
    finite_balance = bool(
        np.isfinite(balance.get("total_n", float("nan")))
        and np.isfinite(balance.get("margin_m", float("nan")))
        and all(np.isfinite(float(value)) for value in zmp)
    )
    result = {
        "ok": bool(np.isfinite(values).all() and values.size > 0 and reload_ok and finite_balance),
        "steps": len(actions),
        "action_shape": list(values.shape),
        "action_std": float(np.std(values)),
        "time": state["time"],
        "height": state["height"],
        "yaw": state["yaw"],
        "distance": state["distance"],
        "fell": state["fell"],
        "fall": state["fell"],
        "episodes_done": state["episodes_done"],
        "joints": state["joints"],
        "avatar": state["avatar"],
        "view": state["view"],
        "branch": state["branch"],
        "parameters": state["parameters"],
        "law9_ok": state["law9_ok"],
        "reload": reload_info,
        "balance": balance,
    }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Numenia S44 - application de bureau du pantin articulé")
    parser.add_argument("--seed", type=int, default=DEMO_SEEDS[0], help="graine de l'épisode")
    parser.add_argument("--scene", default="open", choices=sorted(SCENES), help="scène MuJoCo")
    parser.add_argument("--task", default="walk", choices=("walk", "stand"), help="tête motrice")
    parser.add_argument("--seconds", type=float, default=0.0, help="ferme la fenêtre après N secondes (0: infini)")
    parser.add_argument("--no-follow", action="store_true", help="ne pas suivre le bassin")
    parser.add_argument("--no-overlay", action="store_true", help="masquer les os et la trace")
    parser.add_argument("--self-test", action="store_true", help="vérifie IA + physique sans ouvrir de fenêtre")
    parser.add_argument("--steps", type=int, default=300, help="pas du test automatique")
    parser.add_argument("--snapshot", type=Path, default=None, help="rend une image PNG après N pas")
    parser.add_argument("--snapshot-steps", type=int, default=150, help="pas avant le rendu PNG")
    parser.add_argument("--branch", default=None, help="chemin explicite de la branche motrice")
    parser.add_argument("--avatar", default=str(DEFAULT_VRM), help="modèle VRM visible")
    parser.add_argument("--no-avatar", action="store_true", help="revenir au pantin en bois")
    args = parser.parse_args(argv)
    _ensure_streams()
    if not _single_instance():
        print("Une instance de Numenia est deja ouverte.")
        return 0

    try:
        puppet = Puppet(
            seed=args.seed,
            scene=args.scene,
            task=args.task,
            branch_path=args.branch,
            avatar_path=None if args.no_avatar else args.avatar,
        )
    except Exception as error:
        print(f"ERREUR: {type(error).__name__}: {error}", file=sys.stderr)
        return 2

    if args.self_test:
        result = _self_test(puppet, args.steps)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1

    if args.snapshot is not None:
        result = _snapshot(puppet, args.snapshot, args.snapshot_steps)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    try:
        window = PuppetWindow(
            puppet,
            follow=not args.no_follow,
            overlay=(not args.no_overlay) and puppet.world.avatar is None,
            seconds=args.seconds,
        )
    except Exception as error:
        print(f"ERREUR: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    window.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
