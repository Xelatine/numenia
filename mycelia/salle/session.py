"""Une scène Numenia en direct — monde, perception, pensée, voix, gestes.

One session owns one scene (open by default for S44, or the loadable white
room), the 18-segment S44 body, one law-9 gesture branch, one social memory and
the two local voice organs.

Every access to the MuJoCo world happens in ONE thread: a GLFW context belongs
to the thread that created it, and rendering the head camera from an HTTP thread
returned black frames.  The room loop therefore owns the renderer; callers
submit jobs and wait for the result.  A job (a demonstration, an imitation, a
fusion probe) steps the world itself, so its measurement is deterministic.

Nothing here trains the S40 brain.  Every language answer comes from
``CoreEngine.chat`` with its weights unchanged; perception, memory and gesture
answers come from what the room measured and say so.
"""

from __future__ import annotations

import base64
import json
import math
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ..robot3d.branch import MotorVisionBranch
from ..robot3d.humanoid import ACTION_SCALE, body_description
from ..robot3d.life import ActivityRecorder, LifeController
from ..robot3d.world import HumanoidWorld, motion, occupancy
from .gestes import GESTURES, GESTURE_NAMES, JUDGE, GestureBranch, probe_jacobian
from .memoire import MemoireSociale
from .pensee import Pensee
from .voix import Organes

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s43"
LAB_S44 = ROOT / "data" / "lab" / "s44"
BRANCH_S42 = ROOT / "data" / "lab" / "s42" / "motor" / "branch_s42.pt"
BRANCH_S44 = LAB_S44 / "motor" / "branch_s44.pt"
LAB_S45 = ROOT / "data" / "lab" / "s45"
GESTURE_BRANCH_S43 = LAB / "gestes" / "branch_s43.pt"
GESTURE_BRANCH_S44 = LAB_S44 / "gestes" / "branch_s44.pt"
GESTURE_BRANCH_S45 = LAB_S45 / "gestes" / "branch_s45.pt"
# S45: the live room must show the branch that was measured, not the S44 one.
GESTURE_BRANCH = GESTURE_BRANCH_S45 if GESTURE_BRANCH_S45.exists() else (GESTURE_BRANCH_S44 if GESTURE_BRANCH_S44.exists() else GESTURE_BRANCH_S43)
MEMORY = LAB / "memoire.jsonl"
DIALOGUES = LAB / "dialogues.jsonl"
DEMOS = LAB / "gestes"

def _vision_judge() -> dict:
    """The published judge is the only owner of the thresholds."""
    path = LAB / "juges.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["vision"]
    except Exception as error:
        raise RuntimeError(f"juge de vision illisible : {path}") from error


VISION_JUDGE = _vision_judge()
PRESENCE_OCCUPANCY = float(VISION_JUDGE["presence_occupancy_min"])
MOTION_THRESHOLD = float(VISION_JUDGE["motion_threshold"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SalleSession:
    def __init__(
        self,
        engine,
        *,
        seed: int = 44000,
        gesture_path: str | Path | None = None,
        memory_path: str | Path | None = None,
        dialogue_path: str | Path | None = None,
        with_voice: bool = True,
        start_thread: bool = True,
        floors_provider=None,
        scene: str = "room",
        branch_path: str | Path | None = None,
        task: str | None = None,
    ) -> None:
        self.engine = engine
        self.seed = int(seed)
        self.scene = str(scene)
        self.task = task if task in ("stand", "walk") else ("walk" if self.scene == "open" else "stand")
        self.world = HumanoidWorld(
            self.scene,
            seed=self.seed,
            max_seconds=3600.0,
            task=self.task,
            vision=True,
            vision_every=5,
            defer_vision=True,
        )
        self.branch = MotorVisionBranch.load(branch_path or (BRANCH_S44 if BRANCH_S44.exists() else BRANCH_S42))
        self.branch.use_vision = False
        self.branch_hash = self.branch.state_hash()
        self.gesture_path = Path(gesture_path) if gesture_path else GESTURE_BRANCH
        self.memoire = MemoireSociale(memory_path or MEMORY)
        self.dialogue_path = Path(dialogue_path) if dialogue_path else DIALOGUES
        self.gestes = GestureBranch.load(self.gesture_path) if self.gesture_path.exists() else GestureBranch()
        self.jacobian_meta = self.gestes.meta.get("jacobian")
        self.pensee = Pensee(engine, self.memoire, self.gestes, floors_provider=floors_provider)
        self.organes = Organes() if with_voice else None
        self.floors_provider = floors_provider
        self.branch_lock = threading.RLock()
        self.jobs: queue.Queue = queue.Queue()
        self.running = False
        self.falls = 0
        self.episodes = 1
        self.presence_recorded = False
        self.user_presented = False
        self.jacobian_meta = self.gestes.meta.get("jacobian")
        self.last_cycle: dict | None = None
        self.last_gesture: dict | None = None
        self.last_fusion: dict | None = None
        self.demos: dict[str, dict] = {}
        self.has_avatar = bool(self.world.is_room)
        self._avatar_last = (
            np.array(self.world.avatar_pose()["pos"][:2], dtype=np.float64)
            if self.has_avatar else np.zeros(2, dtype=np.float64)
        )
        self._avatar_phase = 0
        self._avatar_moving = False
        self._last_moving_at = 0.0
        self._previous_frame: np.ndarray | None = None
        self.life = LifeController(seed=self.seed)
        self.activity = ActivityRecorder(control_hz=50.0)
        self.life_mode = self.task
        self.life_scale = 0.7 if self.scene == "open" else 1.0
        self._thread: threading.Thread | None = None
        self.started_at = time.time()
        self.text_hash_start = self.engine.model.all_state_hash()
        self.text_hash_last = self.text_hash_start
        self._state: dict = {
            "ok": True,
            "presence_class": "vide",
            "avatar_visible": False,
            "perception": {"class": "vide", "occupancy": 0.0, "motion": 0.0},
            "scene": self.scene,
            "body": body_description(),
            "life": {"mode": self.life_mode, "dead_windows": 0, "samples": 0},
        }
        if self.organes is not None:
            try:
                self.organes.prepare()
                self.organes_error = None
            except Exception as error:
                self.organes_error = f"{type(error).__name__}: {error}"
        if start_thread:
            self.start()

    # ------------------------------------------------------------- thread
    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, name="s43-salle", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._thread = None

    def _run_job(self, function, *, timeout: float = 180.0):
        """Run ``function`` in the room thread and return its result."""
        if threading.current_thread() is self._thread:
            return function()
        box: dict[str, Any] = {}
        event = threading.Event()
        self.jobs.put((function, box, event))
        if not event.wait(timeout):
            raise TimeoutError("la salle n'a pas répondu dans le budget")
        if box.get("error") is not None:
            raise box["error"]
        return box.get("result")

    def _loop(self) -> None:
        period = 1.0 / 50.0
        next_step = time.perf_counter()
        last_state = 0.0
        try:
            self.world.ensure_vision()
        except Exception as error:
            self._state = {"ok": False, "error": f"vision : {type(error).__name__}: {error}"}
        while self.running:
            job = None
            try:
                job = self.jobs.get_nowait()
            except queue.Empty:
                job = None
            if job is not None:
                function, box, event = job
                try:
                    box["result"] = function()
                except Exception as error:  # noqa: BLE001 - reported to the caller
                    box["error"] = error
                finally:
                    event.set()
                next_step = time.perf_counter()
                continue
            try:
                observation = self.world.observe()
                action = self.branch.act(observation, mode=self.life_mode, use_vision=False)
                action = self._tracking_action(action)
                action = self.life.apply(self.world, action, mode=self.life_mode, life_scale=self.life_scale)
                _, _, done, _info = self.world.step(action)
                self.activity.push(self.world.time, self.world.joints())
                self._update_motion()
                if done:
                    if self.world.fallen:
                        self.falls += 1
                    self.episodes += 1
                    if self.has_avatar:
                        pose = self.world.avatar_pose()
                    self.world.reset(seed=self.seed + self.episodes)
                    if self.has_avatar:
                        self.world.set_avatar(pose["pos"][0], pose["pos"][1])
                        self._avatar_last = np.array(self.world.avatar_pose()["pos"][:2], dtype=np.float64)
                    self._previous_frame = None
                    next_step = time.perf_counter()
                now = time.perf_counter()
                if now - last_state >= 0.05:
                    last_state = now
                    self._state = self._snapshot()
            except Exception as error:
                self._state = {"ok": False, "error": f"{type(error).__name__}: {error}"}
                time.sleep(0.4)
            next_step += period
            delay = next_step - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                next_step = time.perf_counter()
        self.world.close()

    def _tracking_action(self, action: np.ndarray) -> np.ndarray:
        """Absolute gaze controller: neck + waist, split 65/35."""
        if not self.has_avatar:
            return action
        """

        The camera bearing is measured; the neck angle is measured; the target
        is ``neck - bearing`` (a negative bearing means the avatar is on the
        left, so the neck angle must grow).  When the avatar leaves the field,
        the body vector from the pelvis gives the azimuth so the head can
        reacquire; the verdict says vision confirms, it does not invent.
        """
        bearing = self.world.camera_bearing()
        if bearing is None:
            pelvis = self.world.data.body("pelvis")
            target = np.asarray(self.world.data.body("avatar").xpos) - np.asarray(pelvis.xpos)
            rotation = np.asarray(pelvis.xmat).reshape(3, 3)
            yaw_target = math.atan2(float(target[1]), float(target[0]))
            yaw_body = math.atan2(float(rotation[1, 0]), float(rotation[0, 0]))
            desired = (yaw_target - yaw_body + math.pi) % (2.0 * math.pi) - math.pi
        else:
            current_neck = float(self.world.data.qpos[self.world.qpos_adr[3]])
            desired = float(np.clip(current_neck - bearing, -1.25, 1.25))
        action[1] = float(np.clip(0.35 * desired / ACTION_SCALE, -1.0, 1.0))
        action[3] = float(np.clip(0.65 * desired / ACTION_SCALE, -1.0, 1.0))
        return action

    def _update_motion(self) -> None:
        if not self.has_avatar:
            self._avatar_moving = False
            return
        pose = self.world.avatar_pose()
        current = np.asarray(pose["pos"][:2], dtype=np.float64)
        delta = float(np.linalg.norm(current - self._avatar_last))
        now = time.perf_counter()
        if delta > 0.002:
            self._last_moving_at = now
        self._avatar_moving = (now - self._last_moving_at) < 0.6
        self._avatar_last = current

    # ------------------------------------------------------------- perception
    def _perception(self) -> dict:
        frame = self.world.last_frame
        area = occupancy(frame) if frame is not None else 0.0
        movement = motion(self._previous_frame, frame) if frame is not None else 0.0
        if frame is not None:
            self._previous_frame = frame.copy()
        if area >= PRESENCE_OCCUPANCY:
            presence = "mouvement" if movement >= MOTION_THRESHOLD else "present"
        else:
            presence = "vide"
        return {"class": presence, "occupancy": round(float(area), 4), "motion": round(float(movement), 3)}

    def _snapshot(self) -> dict:
        state = self.world.render_geometry()
        perception = self._perception()
        pose = self.world.avatar_pose()
        camera = np.asarray(self.world.data.camera("head_cam").xpos)
        if pose.get("present"):
            avatar = np.asarray(pose["pos"]) + np.array([0.0, 0.0, 1.1])
            distance = float(np.linalg.norm((avatar - camera)[:2]))
        else:
            distance = None
        state.update(
            {
                "ok": True,
                "scene": self.scene,
                "body": body_description(),
                "perception": perception,
                "presence_class": perception["class"],
                "avatar_moving": bool(self._avatar_moving),
                "avatar_distance": round(distance, 4) if distance is not None else None,
                "avatar_visible": bool(pose.get("present")) and self.world.avatar_visible(),
                "falls": self.falls,
                "episode": self.episodes,
                "mode": self.life_mode,
                "life": {
                    "mode": self.life_mode,
                    "scale": self.life_scale,
                    "sim_time_s": round(float(self.world.time), 3),
                    **self.activity.report(),
                },
                "law9_ok": self.gestes.validate_origins()["ok"],
                "branch_hash": self.branch_hash,
                "between_episodes": False,
            }
        )
        if (
            state.get("avatar_visible")
            and perception["occupancy"] >= PRESENCE_OCCUPANCY
            and self.user_presented
            and not self.presence_recorded
        ):
            try:
                self._record_presence(perception, state)
            except Exception as error:
                state["presence_error"] = f"{type(error).__name__}: {error}"
        return state

    def _record_presence(self, perception: dict, state: dict) -> None:
        with self.branch_lock:
            label = f"vu le commanditaire, session {self.memoire.session}"
            code = self.gestes.mark_presence(label, self.memoire.session)
            self.gestes.save(self.gesture_path, meta={"last": "presence"})
        self.memoire.presence(
            code=code,
            label=label,
            visible=True,
            bearing=state.get("camera_bearing"),
            distance=state.get("avatar_distance"),
            occupancy=perception["occupancy"],
        )
        self.presence_recorded = True

    # ------------------------------------------------------------- avatar
    def move_avatar(self, dx: float = 0.0, dy: float = 0.0, *, yaw: float | None = None, joints=None) -> dict:
        def job():
            pose = self.world.avatar_pose()
            x, y = pose["pos"][0], pose["pos"][1]
            nx, ny = x + float(dx), y + float(dy)
            facing = math.atan2(-ny, -nx) if (abs(nx) + abs(ny)) > 0.05 else pose["yaw"]
            pose_joints = joints
            if pose_joints is None and (abs(dx) + abs(dy)) > 0.0:
                self._avatar_phase = (self._avatar_phase + 1) % 2
                pose_joints = self._walk_pose(self._avatar_phase)
            extra = {} if pose_joints is None else {"joints": np.asarray(pose_joints, dtype=np.float64)}
            self.user_presented = True
            self.world.set_avatar(nx, ny, yaw=yaw if yaw is not None else facing, **extra)
            self._update_motion()
            self._state = self._snapshot()
            return {"ok": True, "avatar": self.world.avatar_pose()}
        return self._run_job(job)

    @staticmethod
    def _walk_pose(phase: int) -> np.ndarray:
        """A visible stride for the commander's avatar; the camera must see it."""
        joints = np.zeros(10)
        sign = 1.0 if phase == 0 else -1.0
        joints[0] = 1.30 * sign
        joints[1] = 1.00 * sign
        joints[2] = 1.60 if sign > 0 else 0.0
        joints[3] = -1.30 * sign
        joints[4] = -1.00 * sign
        joints[5] = 0.0 if sign > 0 else 1.60
        joints[6] = 0.80 * sign
        joints[7] = 0.70 if sign > 0 else 0.05
        joints[8] = -0.80 * sign
        joints[9] = 0.05 if sign > 0 else 0.70
        return joints

    def place_avatar(self, x: float, y: float, *, yaw: float | None = None) -> dict:
        def job():
            self.world.set_avatar(float(x), float(y), yaw=yaw if yaw is not None else math.pi, joints=np.zeros(10))
            self._avatar_phase = 0
            self._update_motion()
            self._state = self._snapshot()
            return {"ok": True, "avatar": self.world.avatar_pose()}
        return self._run_job(job)

    # ------------------------------------------------------------- gestures
    def _jacobian(self) -> tuple[np.ndarray, dict]:
        if self.gestes.jacobian is not None:
            saved = self.gestes.meta.get("jacobian") or {}
            return np.asarray(self.gestes.jacobian, dtype=np.float64), {
                "source": "branch",
                "fallback": saved.get("fallback", []),
                "fallback_count": saved.get("fallback_count", 0),
                "seed": saved.get("seed"),
                "steps": saved.get("steps"),
                "probe": saved.get("probe"),
            }

        def factory(seed: int):
            return HumanoidWorld("room", seed=seed, max_seconds=10.0, task="stand", vision=False)

        measured = probe_jacobian(factory, seed=43000)
        return np.asarray(measured["diagonal"], dtype=np.float64), {
            "source": "probe",
            "seed": measured.get("seed"),
            "steps": measured.get("steps"),
            "probe": measured.get("probe"),
            "fallback": measured.get("fallback", []),
            "fallback_count": measured.get("fallback_count", 0),
        }

    def _restore_avatar(self, pose: dict) -> None:
        """The demonstration must not teleport the commander's avatar."""
        if not pose or not pose.get("present"):
            return
        self.world.reset(seed=self.seed + 709)
        self.world.set_avatar(
            float(pose["pos"][0]),
            float(pose["pos"][1]),
            yaw=float(pose.get("yaw", math.pi)),
            joints=np.asarray(pose["joints"], dtype=np.float64),
        )
        for _ in range(4):
            self.world.step(self.branch.act(self.world.observe(), mode="stand"))
        self._avatar_phase = 0
        self._avatar_last = np.array(self.world.avatar_pose()["pos"][:2], dtype=np.float64)
        self._previous_frame = None
        self._update_motion()

    def _demo_job(self, name: str) -> dict:
        duration = float(GESTURES[name]["duration_s"])
        steps = max(20, int(round(duration * 50)))
        demo_rows: list[list[float]] = []
        frames: list[np.ndarray] = []
        started = time.perf_counter()
        previous = self.world.avatar_pose()
        self.world.reset(seed=self.seed + 500)
        self.world.set_avatar(1.95, 0.30, yaw=math.pi, joints=np.zeros(10))
        for _ in range(8):
            self.world.step(self.branch.act(self.world.observe(), mode="stand"))
        for index in range(steps):
            u = index / (steps - 1)
            target = GESTURES[name]["trajectory"](u)
            drop = float(GESTURES[name]["root_drop"](target))
            self.world.set_avatar(1.95, 0.30, z=drop, yaw=math.pi, joints=target)
            action = self.branch.act(self.world.observe(), mode="stand")
            action = self._tracking_action(action)
            self.world.step(action)
            demo_rows.append(list(self.world.avatar_pose()["joints"]))
            if self.world.last_frame is not None and index % max(1, steps // 8) == 0:
                frames.append(self.world.last_frame.copy())
        jacobian, jacobian_meta = self._jacobian()
        self.jacobian_meta = jacobian_meta
        with self.branch_lock:
            learned = self.gestes.learn(
                name,
                np.asarray(demo_rows, dtype=np.float64),
                jacobian=jacobian,
                session=self.memoire.session,
                threshold_note="carte construite sur le jacobien mesuré du corps, pas un réseau entraîné par gradient",
            )
            digest = self.gestes.save(self.gesture_path, meta={"last": f"demo:{name}", "jacobian": jacobian_meta})
        event = self.gestes.events[learned["code"]]
        record = self.memoire.gesture(
            code=learned["code"],
            label=event["label"],
            name=name,
            similarity=None,
            passed=None,
            template_sha=learned["template_sha"],
        )
        self._restore_avatar(previous)
        self._state = self._snapshot()
        return {
            "ok": True,
            "gesture": name,
            "label": GESTURES[name]["label"],
            "steps": steps,
            "duration_s": duration,
            "demo_frames": int(np.asarray(demo_rows).shape[0]),
            "camera_frames_recorded": len(frames),
            "camera_frame_shape": list(frames[0].shape) if frames else None,
            "camera_occupancy": [round(float(occupancy(frame)), 4) for frame in frames],
            "camera_motion": [round(float(motion(frames[i - 1], frames[i])), 3) for i in range(1, len(frames))],
            "learned": learned,
            "code": learned["code"],
            "label_law9": event["label"],
            "memory": record,
            "artifact_sha256": digest,
            "wall_ms": round((time.perf_counter() - started) * 1000.0, 1),
        }

    def demonstrate(self, name: str) -> dict:
        if name not in GESTURES:
            raise KeyError(f"geste inconnu : {name}")
        demo = self._run_job(lambda: self._demo_job(name))
        self.demos[name] = demo
        DEMOS.mkdir(parents=True, exist_ok=True)
        (DEMOS / f"demo_{name}.json").write_text(json.dumps(demo, ensure_ascii=False, indent=1), encoding="utf-8")
        self.last_gesture = {"kind": "demonstration", **{k: demo[k] for k in ("gesture", "code", "label_law9", "wall_ms")}}
        return demo

    def _replay(
        self,
        name: str,
        *,
        weight=None,
        bias=None,
        alpha=None,
        steps: int | None = None,
        reset: bool = True,
    ) -> dict:
        """Execute a gesture in the room and measure the body's real tracking."""
        row = self.gestes.gestures[name]
        template = np.asarray(row["template"], dtype=np.float64)
        used_weight = np.asarray(weight if weight is not None else row["weight"], dtype=np.float64)
        used_bias = np.asarray(bias if bias is not None else row["bias"], dtype=np.float64)
        scale = float(alpha if alpha is not None else row["alpha"])
        duration = float(row.get("duration_s", GESTURES[name]["duration_s"]))
        count = int(steps or max(20, round(duration * 50)))
        previous = self.world.avatar_pose() if reset else None
        if reset:
            self.world.reset(seed=self.seed + 700)
            self.world.set_avatar(1.95, 0.30, yaw=math.pi, joints=np.zeros(10))
            for _ in range(6):
                self.world.step(self.branch.act(self.world.observe(), mode="stand"))
        real_rows: list[np.ndarray] = []
        target_rows: list[np.ndarray] = []
        frames: list[np.ndarray] = []
        for index in range(count):
            u = index / (count - 1)
            position = u * (template.shape[0] - 1)
            lower = int(math.floor(position))
            upper = min(template.shape[0] - 1, lower + 1)
            frac = position - lower
            q_avatar = template[lower] * (1.0 - frac) + template[upper] * frac
            action = np.clip(scale * (used_weight @ q_avatar + used_bias), -1.0, 1.0)
            self.world.set_avatar(1.95, 0.30, z=float(GESTURES[name]["root_drop"](q_avatar)), yaw=math.pi, joints=q_avatar)
            self.world.step(action)
            real_rows.append(np.asarray(self.world.joints(), dtype=np.float64))
            target_rows.append(self.gestes.target_joints(name, q_avatar))
            if self.world.last_frame is not None and index % max(1, count // 6) == 0:
                frames.append(self.world.last_frame.copy())
            if self.world.fallen:
                break
        while len(real_rows) < count:
            real_rows.append(real_rows[-1])
            target_rows.append(target_rows[-1])
        real = np.asarray(real_rows)
        target = np.asarray(target_rows)
        fell = bool(self.world.fallen)
        # The gesture judge must require the body to be standing at the end,
        # not only to have good joint tracking.  A crouch that falls has a good
        # score today; S45 adds this measured condition.  Read the state before
        # the avatar restoration resets the world.
        final_rotation = np.asarray(self.world.data.body("pelvis").xmat, dtype=np.float64).reshape(3, 3)
        final_height = float(self.world.data.body("pelvis").xpos[2])
        final_upright = float(final_rotation[2, 2])
        stable_at_end = bool(not fell and final_height >= 0.70 and final_upright >= 0.85)
        stance = np.asarray([self.world.stance[i] for i in range(20)])
        defining = list(GESTURES[name]["defining"])
        delta_real = real[:, defining] - stance[defining]
        delta_target = target[:, defining] - stance[defining]
        amplitude = float(np.max(np.abs(delta_target)))
        error = float(np.sqrt(np.mean((delta_real - delta_target) ** 2)))
        similarity = float(np.clip(1.0 - error / (amplitude + 1e-9), 0.0, 1.0))
        amp_real = float(np.mean(np.ptp(delta_real, axis=0)))
        amp_target = float(np.mean(np.ptp(delta_target, axis=0)))
        amplitude_ratio = amp_real / max(amp_target, 1e-6)
        correlations = []
        for position in range(len(defining)):
            x = delta_target[:, position]
            y = delta_real[:, position]
            if np.std(x) > 1e-6 and np.std(y) > 1e-6:
                correlations.append(float(np.corrcoef(x, y)[0, 1]))
        corr = float(np.mean(correlations)) if correlations else 0.0
        velocity = np.diff(delta_real[:, 1]) if delta_real.shape[1] > 1 else np.zeros(0)
        oscillations = int(np.sum(np.sign(velocity[:-1]) != np.sign(velocity[1:]))) if velocity.size > 2 else 0
        order_ok = self._order_ok(name, delta_real, oscillations)
        passed = bool(
            similarity >= JUDGE["similarity_min"]
            and JUDGE["amplitude_ratio_min"] <= amplitude_ratio <= JUDGE["amplitude_ratio_max"]
            and corr >= JUDGE["correlation_min"]
            and order_ok
            and not fell
            and stable_at_end
        )
        if reset:
            self._restore_avatar(previous)
        return {
            "similarity": round(similarity, 4),
            "amplitude_ratio": round(amplitude_ratio, 4),
            "correlation": round(corr, 4),
            "order_ok": bool(order_ok),
            "oscillations": oscillations,
            "passed": passed,
            "fell": fell,
            "stable_at_end": stable_at_end,
            "final_height": round(final_height, 4),
            "final_upright": round(final_upright, 4),
            "steps": count,
            "amplitude_rad": round(amplitude, 4),
            "error_rad": round(error, 4),
            "humanoid_joints": real[:, defining].round(4).tolist(),
            "target_joints": target[:, defining].round(4).tolist(),
            "camera_frames": len(frames),
            "camera_occupancy": [round(float(occupancy(frame)), 4) for frame in frames],
        }

    def _order_ok(self, name: str, delta_real: np.ndarray, oscillations: int) -> bool:
        kind = GESTURES[name]["order"]
        if kind == "shoulder_peak_late":
            shoulder = delta_real[:, 0]
            peak = float(np.max(np.abs(shoulder)))
            return bool(peak > 0.10 and np.mean(np.abs(shoulder[-max(3, len(shoulder) // 10):])) > 0.55 * peak)
        if kind == "elbow_oscillates":
            return bool(oscillations >= 2)
        if kind == "both_shoulders_peak_together":
            a = float(np.max(np.abs(delta_real[:, 0])))
            b = float(np.max(np.abs(delta_real[:, 1])))
            ta = int(np.argmax(np.abs(delta_real[:, 0])))
            tb = int(np.argmax(np.abs(delta_real[:, 1])))
            return bool(a > 0.10 and b > 0.10 and abs(ta - tb) <= max(3, len(delta_real) // 6))
        if kind == "knees_and_hips_together":
            knees = np.max(np.abs(delta_real[:, [1, 3]]), axis=1)
            hips = np.max(np.abs(delta_real[:, [0, 2]]), axis=1)
            return bool(float(np.max(knees)) > 0.10 and float(np.max(hips)) > 0.10)
        return True

    def _imitate_job(self, name: str) -> dict:
        started = time.perf_counter()
        measured = self._replay(name)
        with self.branch_lock:
            row = self.gestes.gestures[name]
            row["similarity"] = measured["similarity"]
            row["passed"] = measured["passed"]
            event = self.gestes.events.get(int(row.get("code", 0)), {})
            self.gestes.save(self.gesture_path, meta={"last": f"imitate:{name}"})
        record = self.memoire.gesture(
            code=int(row.get("code", 0)),
            label=event.get("label", row.get("label")),
            name=name,
            similarity=measured["similarity"],
            passed=measured["passed"],
            template_sha=row.get("template_sha"),
        )
        self._state = self._snapshot()
        return {
            "ok": True,
            "gesture": name,
            "label": GESTURES[name]["label"],
            "measured": measured,
            "judge": JUDGE,
            "memory": record,
            "wall_ms": round((time.perf_counter() - started) * 1000.0, 1),
            "law9": self.gestes.events.get(int(self.gestes.gestures[name].get("code", 0)), {}),
        }

    def imitate(self, name: str) -> dict:
        if name not in self.gestes.gestures:
            raise KeyError(f"geste non appris : {name}")
        result = self._run_job(lambda: self._imitate_job(name))
        self.last_gesture = {"kind": "imitation", "gesture": name, **result["measured"]}
        DEMOS.mkdir(parents=True, exist_ok=True)
        (DEMOS / f"imitation_{name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        return result

    def learn_all(self) -> dict:
        rows = {}
        for name in GESTURE_NAMES:
            rows[name] = {"demo": self.demonstrate(name), "imitation": self.imitate(name)}
        successes = [name for name, row in rows.items() if row["imitation"]["measured"]["passed"]]
        return {
            "ok": True,
            "gestures": rows,
            "successes": successes,
            "failure": [name for name in GESTURE_NAMES if name not in successes],
            "target": JUDGE["successes_target"],
        }

    # ------------------------------------------------------------- fusion
    def fusion_probe(self, name: str, *, weight=None, bias=None, alpha=None) -> dict:
        return self._run_job(lambda: self._replay(name, weight=weight, bias=bias, alpha=alpha))

    def fusion(self, name: str, kind: str) -> dict:
        """Deliberate gate: 3 refusals then one accepted fusion on a copy."""
        if name not in self.gestes.gestures:
            raise KeyError(f"geste non appris : {name}")
        row = self.gestes.gestures[name]
        base_weight = np.asarray(row["weight"], dtype=np.float64).copy()
        base_bias = np.asarray(row["bias"], dtype=np.float64).copy()
        base_alpha = float(row["alpha"])
        base_hash = self.gestes.state_hash()
        base_measure = self.fusion_probe(name)
        result: dict[str, Any] = {
            "ok": True,
            "gesture": name,
            "base_similarity": base_measure["similarity"],
            "base_hash": base_hash,
            "judge": "verdict requis ; base gelée ; pas de régression de similarité",
            "refusals": [],
        }
        if kind == "verdict_absent":
            result["refusals"].append({"reason": "verdict_absent", "applied": False})
            result["status"] = "refusee"
            self.last_fusion = result
            return result
        if kind == "base_modifiee":
            with self.branch_lock:
                self.gestes.gestures[name]["alpha"] = base_alpha * 1.7
                try:
                    detected = self.gestes.state_hash() != base_hash
                finally:
                    self.gestes.gestures[name]["alpha"] = base_alpha
            result["refusals"].append({"reason": "base_modifiee", "detected": bool(detected), "applied": False})
            result["status"] = "refusee"
            self.last_fusion = result
            return result
        if kind == "regression":
            after = self.fusion_probe(name, weight=base_weight * 0.20)
            refused = after["similarity"] < base_measure["similarity"] - 0.02
            result["refusals"].append(
                {
                    "reason": "regression",
                    "similarity_after": after["similarity"],
                    "delta": round(after["similarity"] - base_measure["similarity"], 4),
                    "refused": bool(refused),
                    "applied": False,
                }
            )
            result["status"] = "refusee"
            self.last_fusion = result
            return result
        if kind == "accept":
            if self.gestes.state_hash() != base_hash:
                result["refusals"].append({"reason": "base_modifiee", "applied": False})
                result["status"] = "refusee"
                self.last_fusion = result
                return result
            gain = base_weight * 1.01
            after = self.fusion_probe(name, weight=gain)
            if after["similarity"] < base_measure["similarity"] - 0.02:
                result["refusals"].append({"reason": "regression", "similarity_after": after["similarity"], "applied": False})
                result["status"] = "refusee"
                self.last_fusion = result
                return result
            with self.branch_lock:
                row["weight"] = gain
                code = self.gestes.mark(
                    name,
                    f"geste {GESTURES[name]['label']}, affiné par fusion verdictée, session {self.memoire.session}",
                    self.memoire.session,
                    extra={
                        "fusion": "acceptee",
                        "similarity_before": base_measure["similarity"],
                        "similarity_after": after["similarity"],
                    },
                )
                self.gestes.save(self.gesture_path, meta={"last": f"fusion:{name}"})
            result.update(
                {
                    "status": "fusionnee",
                    "code": code,
                    "similarity_after": after["similarity"],
                    "applied": True,
                    "verdict": "oui",
                }
            )
            self.last_fusion = result
            return result
        raise ValueError(f"type de fusion inconnu : {kind}")

    # ------------------------------------------------------------- voice
    def _pause_for_answer(self) -> str | None:
        """Finish the current step and hold a stable stance while thinking."""
        if self.scene == "open" and self.life_mode == "walk":
            self.life_mode = "stand"
            time.sleep(0.18)
            return "walk"
        return None

    def _resume_after_answer(self, resume: str | None) -> None:
        if resume is not None:
            self.life_mode = resume

    def context(self) -> dict:
        state = self._state
        return {
            "avatar_visible": state.get("avatar_visible"),
            "avatar_moving": state.get("avatar_moving"),
            "avatar_distance": state.get("avatar_distance"),
            "avatar_bearing": state.get("camera_bearing"),
            "presence_class": state.get("presence_class"),
            "occupancy": (state.get("perception") or {}).get("occupancy"),
        }

    def hear(self, payload: bytes, *, speak: bool | None = None) -> dict:
        started = time.perf_counter()
        if self.organes is None:
            raise RuntimeError("organes vocaux désactivés")
        heard = self.organes.ecouter(payload)
        text = " ".join(str(heard.get("text", "")).split())
        if not text:
            return {"ok": False, "error": "aucune parole reconnue", "heard": heard}
        hash_before = self.engine.model.all_state_hash()
        mode_before = self.life_mode
        distance_before = float(getattr(self.world, "distance", 0.0))
        resume = self._pause_for_answer()
        mode_during = "stand" if resume == "walk" else self.life_mode
        audio = None
        voice_ms = 0.0
        try:
            spoken = self.pensee.answer(text, self.context(), thought=True)
            hash_after = self.engine.model.all_state_hash()
            self.text_hash_last = hash_after
            # The answer is spoken while the stance is still held; only after
            # the local voice has finished does walking resume.
            if speak is not False:
                audio = self.organes.dire(spoken["answer"])
                voice_ms = audio["synth_ms"]
        finally:
            self._resume_after_answer(resume)
        mode_after = self.life_mode
        distance_after = float(getattr(self.world, "distance", 0.0))
        total_ms = (time.perf_counter() - started) * 1000.0
        cycle = {
            "ok": True,
            "heard": heard["text"],
            "stt_ms": heard["stt_ms"],
            "audio_ms": heard["audio_ms"],
            "thought_ms": spoken["thought"]["total_ms"],
            "answer_ms": spoken["answer_ms"],
            "voice_ms": voice_ms,
            "total_ms": round(total_ms, 1),
            "route": spoken["route"],
            "steps": spoken["thought"]["steps"],
            "answer": spoken["answer"],
            "source": spoken["source"],
            "origin": spoken["source"],
            "non_intrusion": bool(hash_before == hash_after),
            "mode_before": mode_before,
            "mode_during": mode_during,
            "mode_after": mode_after,
            "walk_distance_before_m": round(distance_before, 4),
            "walk_distance_after_m": round(distance_after, 4),
            "hash_before": hash_before,
            "hash_after": hash_after,
            "wav_b64": base64.b64encode(audio["wav"]).decode("ascii") if audio else None,
            "wav_bytes": len(audio["wav"]) if audio else 0,
            "at": _now(),
        }
        cycle["overhead_ms"] = round(
            max(
                0.0,
                total_ms
                - float(heard["stt_ms"])
                - float(spoken["thought"]["total_ms"])
                - float(spoken["answer_ms"])
                - float(voice_ms),
            ),
            1,
        )
        self.last_cycle = cycle
        self.dialogue_path.parent.mkdir(parents=True, exist_ok=True)
        with self.dialogue_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({k: v for k, v in cycle.items() if k != "wav_b64"}, ensure_ascii=False) + "\n")
        return cycle

    def ask(self, text: str, *, thought: bool = True) -> dict:
        """Same thought path without the microphone (page fallback, tests)."""
        started = time.perf_counter()
        hash_before = self.engine.model.all_state_hash()
        mode_before = self.life_mode
        distance_before = float(getattr(self.world, "distance", 0.0))
        resume = self._pause_for_answer()
        mode_during = "stand" if resume == "walk" else self.life_mode
        try:
            spoken = self.pensee.answer(text, self.context(), thought=thought)
        finally:
            self._resume_after_answer(resume)
        mode_after = self.life_mode
        distance_after = float(getattr(self.world, "distance", 0.0))
        hash_after = self.engine.model.all_state_hash()
        self.text_hash_last = hash_after
        return {
            "ok": True,
            "question": text,
            "answer": spoken["answer"],
            "route": spoken["route"],
            "steps": spoken["thought"]["steps"],
            "thought_ms": spoken["thought"]["total_ms"],
            "answer_ms": spoken["answer_ms"],
            "total_ms": round((time.perf_counter() - started) * 1000.0, 3),
            "source": spoken["source"],
            "non_intrusion": bool(hash_before == hash_after),
            "mode_before": mode_before,
            "mode_during": mode_during,
            "mode_after": mode_after,
            "walk_distance_before_m": round(distance_before, 4),
            "walk_distance_after_m": round(distance_after, 4),
            "hash_before": hash_before,
            "hash_after": hash_after,
        }

    def say(self, text: str) -> dict:
        """Typed input: same thought path, plus the local voice."""
        result = self.ask(text, thought=True)
        resume = self._pause_for_answer()
        try:
            audio = self.organes.dire(result["answer"]) if self.organes is not None else None
        finally:
            self._resume_after_answer(resume)
        result["mode_during"] = "stand" if resume == "walk" else result.get("mode_during")
        result["mode_after"] = self.life_mode
        if audio is not None:
            result["wav_b64"] = base64.b64encode(audio["wav"]).decode("ascii")
            result["wav_bytes"] = len(audio["wav"])
            result["voice_ms"] = audio["synth_ms"]
            result["total_ms"] = round(float(result["total_ms"]) + float(audio["synth_ms"]), 1)
            overhead_ms = round(
                max(
                    0.0,
                    float(result["total_ms"])
                    - float(result["thought_ms"])
                    - float(result["answer_ms"])
                    - float(result["voice_ms"]),
                ),
                1,
            )
            result["overhead_ms"] = overhead_ms
            self.last_cycle = {
                "ok": True,
                "heard": None,
                "stt_ms": 0.0,
                "audio_ms": 0.0,
                "thought_ms": result["thought_ms"],
                "answer_ms": result["answer_ms"],
                "voice_ms": result["voice_ms"],
                "total_ms": result["total_ms"],
                "overhead_ms": overhead_ms,
                "route": result["route"],
                "steps": result["steps"],
                "answer": result["answer"],
                "source": result["source"],
                "origin": result["source"],
                "non_intrusion": result["non_intrusion"],
                "hash_before": result["hash_before"],
                "hash_after": result["hash_after"],
                "wav_bytes": result["wav_bytes"],
                "at": _now(),
            }
        return result

    def speech_test_text(self, text: str) -> dict:
        """Used by the suite: real Piper audio -> real Vosk words -> answer."""
        audio = self.organes.dire(text)
        cycle = self.hear(audio["wav"])
        return {
            "spoken": text,
            "audio": {k: v for k, v in audio.items() if k != "wav"},
            "heard": {"text": cycle.get("heard"), "stt_ms": cycle.get("stt_ms"), "audio_ms": cycle.get("audio_ms")},
            "cycle": {k: v for k, v in cycle.items() if k != "wav_b64"},
        }

    # ------------------------------------------------------------- report
    def state(self) -> dict:
        state = dict(self._state)
        with self.branch_lock:
            rows = [
                {
                    "name": name,
                    "label": row.get("label"),
                    "code": row.get("code"),
                    "similarity": row.get("similarity"),
                    "passed": row.get("passed"),
                }
                for name, row in self.gestes.gestures.items()
            ]
            law9 = self.gestes.validate_origins()
            gestures_hash = self.gestes.state_hash()
            gesture_parameters = self.gestes.parameter_count()
        last_cycle = {k: v for k, v in (self.last_cycle or {}).items() if k != "wav_b64"}
        state.update(
            {
                "ok": state.get("ok", True),
                "gestures": {
                    "library": {name: GESTURES[name]["label"] for name in GESTURE_NAMES},
                    "learned": sorted(self.gestes.gestures),
                    "judge": JUDGE,
                    "rows": rows,
                    "law9": law9,
                    "hash": gestures_hash,
                    "parameters": gesture_parameters,
                    "jacobian": self.jacobian_meta,
                },
                "thought": {"last": self.pensee.last(), "journal": self.pensee.journal[-8:]},
                "voice": self.organes.status() if self.organes is not None else {"present": False},
                "last_cycle": last_cycle,
                "memory": self.memoire.summary(),
                "last_gesture": self.last_gesture,
                "last_fusion": self.last_fusion,
                "non_intrusion": bool(last_cycle.get("non_intrusion", True)),
                "text_intact": self.text_hash_last == self.text_hash_start,
                "session": self.memoire.session,
                "uptime_s": round(time.time() - self.started_at, 2),
                "floors": self.floors_provider() if self.floors_provider else None,
                "tools": self.organes.status() if self.organes is not None else None,
            }
        )
        return state
