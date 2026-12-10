"""La vue 3D en direct : géométrie mesurée, caméra de tête, réaction visuelle.

A background thread steps the MuJoCo humanoid at 50 Hz and publishes the
measured geometry at 20 Hz.  The page draws it; nothing is a canned animation.
The live scene is ``open``: an extended ground, a few solid objects and no
walls.  The head camera still reports its 48x48 view, but S44 keeps it out of
the motor loop; the body is walked by the measured CPG (the balance loop keeps
it upright) and kept alive by the continuous life overlay.  The page also
receives the last six seconds of the walked path.
"""

from __future__ import annotations

import math
import threading
import time
from pathlib import Path

import numpy as np
import torch

from .branch import MotorVisionBranch
from .humanoid import body_description
from .life import ActivityRecorder, LifeController
from .world import HumanoidWorld, motion, occupancy

ROOT = Path(__file__).resolve().parents[2]
BRANCH = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
BRANCH_FALLBACK = ROOT / "data" / "lab" / "s42" / "motor" / "branch_s42.pt"

LIFE_SCALE = 0.7
# The demo cycles a fixed set of seeds validated for the 60 s episode.  This
# is not a general validation: 44019, for instance, falls at 1.56 s in the
# same loop, so the demo must not run arbitrary seeds.
DEMO_SEEDS = tuple(range(44001, 44011))


def _vision_judge() -> dict:
    """The S43 published thresholds are the only owner of the live class."""
    import json

    path = ROOT / "data" / "lab" / "s43" / "juges.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["vision"]
    except Exception as error:
        raise RuntimeError(f"juge de vision illisible : {path}") from error


VISION_JUDGE = _vision_judge()


def measured_action(
    branch: MotorVisionBranch,
    world: HumanoidWorld,
    life: LifeController,
    *,
    mode: str = "walk",
    frame_pair: np.ndarray | None = None,
) -> np.ndarray:
    """One control step shared by the demo and walk_horizon.py.

    The head camera feeds diagnosis and the brainmap, but it is not a motor
    input in S44: no camera session may steer the body.  The same life overlay
    is applied in both places so the published evidence cannot drift from the
    demo.
    """
    observation = world.observe()
    action = branch.act(observation, mode=mode, frame_pair=frame_pair, use_vision=False)
    return life.apply(world, action, mode=mode, life_scale=LIFE_SCALE)


class Robot3DDemo:
    def __init__(self, branch_path: str | Path | None = None, *, update_hz: float = 20.0, task: str = "walk") -> None:
        self.branch_path = Path(branch_path) if branch_path else (BRANCH if BRANCH.exists() else BRANCH_FALLBACK)
        self.branch: MotorVisionBranch | None = None
        self.error: str | None = None
        self.life = LifeController(seed=44000)
        self.activity = ActivityRecorder(control_hz=50.0)
        self.task = task if task in ("stand", "walk") else "walk"
        self.life_mode = self.task
        if self.branch_path.exists():
            try:
                self.branch = MotorVisionBranch.load(self.branch_path)
            except Exception as error:
                self.error = f"{type(error).__name__}: {error}"
        else:
            self.error = "branche S42 absente"
        self.update_hz = float(update_hz)
        self.lock = threading.RLock()
        self.running = False
        self.episode = 0
        self.falls = 0
        self.best_distance = 0.0
        self.trail: list[tuple[float, float, float]] = []
        self.path: list[list[float]] = []
        self.current_seed: int | None = None
        self.scene = "open"
        self.mode = self.task
        self.world: HumanoidWorld | None = None
        self.prev_frame: np.ndarray | None = None
        self._thread: threading.Thread | None = None
        if self.branch is not None:
            self.law9 = self.branch.validate_origins()
            self.branch_hash = self.branch.state_hash()
            self.world = self._new_world()
            self._state = self._snapshot()
        else:
            self._state = {"ok": False, "error": self.error}

    def _new_world(self) -> HumanoidWorld:
        self.episode += 1
        self.prev_frame = None
        self.trail = []
        self.path = []
        self.current_seed = DEMO_SEEDS[(self.episode - 1) % len(DEMO_SEEDS)]
        return HumanoidWorld(
            self.scene,
            seed=self.current_seed,
            max_seconds=60.0,
            task=self.task,
            vision=True,
            vision_every=5,
            ball_collides=False,
            # The renderer is created by the loop thread: a GLFW context used
            # from another thread silently returned black frames (S42 live
            # camera).  S43 fixes it here so /robot shows a real camera.
            defer_vision=True,
        )

    def start(self) -> None:
        if self.branch is None:
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, name="s42-robot3d-demo", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False

    def _frame_pair(self, frame: np.ndarray | None) -> np.ndarray | None:
        if frame is None:
            return None
        if self.prev_frame is None:
            return np.stack([frame, frame])
        return np.stack([self.prev_frame, frame])

    def _snapshot(self) -> dict:
        if self.world is None:
            return {"ok": False, "error": self.error or "démo absente"}
        state = self.world.render_geometry()
        state.update(
            {
                "episode": self.episode,
                "seed": self.current_seed,
                "falls": self.falls,
                "best_distance": round(self.best_distance, 4),
                "between_episodes": False,
                "last_end": None,
                "mode": self.mode,
                # Prune at read time too: a snapshot can sit between two
                # recordings, and the page must never receive an older point.
                "trail": [
                    [round(x, 4), round(y, 4)]
                    for stamp, x, y in self.trail
                    if stamp >= float(self.world.time) - 6.0
                ],
                "path": [list(point) for point in self.path],
                "scene_info": state.get("scene_info"),
                "objects": state.get("objects", []),
                "body": body_description(),
                "life": {
                    "mode": self.life_mode,
                    "sim_time_s": round(float(self.world.time), 3),
                    **self.activity.report(),
                },
                "branch_hash": self.branch_hash if self.branch else None,
                "law9_ok": self.law9["ok"] if self.branch else False,
                "skills": self.branch.skills if self.branch else [],
            }
        )
        if self.branch is not None and self.world.last_frame is not None:
            frame = self.world.last_frame
            # B1: the learned argmax is biased on a static visitor (12/12
            # "mobile" in S45).  The live class uses the published occupancy /
            # motion judge; the learned probabilities stay visible for diagnosis.
            if frame is not getattr(self, "_judge_frame", None):
                area = occupancy(frame)
                movement = motion(getattr(self, "_judge_previous", None), frame)
                self._judge_frame = frame
                self._judge_previous = frame
                if area < float(VISION_JUDGE["presence_occupancy_min"]):
                    label = "vide"
                elif movement >= float(VISION_JUDGE["motion_threshold"]):
                    label = "mouvement"
                else:
                    label = "present"
                self._vision_judge = {
                    "class": label,
                    "occupancy": round(float(area), 4),
                    "motion": round(float(movement), 3),
                    "source": "juge S43 occupation/mouvement ; argmax appris affiché pour diagnostic",
                }
            state["vision_judge"] = getattr(self, "_vision_judge", {"class": None})
            pair = self._frame_pair(frame)
            if pair is not None:
                started = time.perf_counter()
                probabilities = self.branch.classify(pair)
                features = self.branch.vision_features(pair)
                state["vision_probs"] = [round(float(v), 4) for v in probabilities]
                state["vision_features"] = [round(float(v), 4) for v in features]
                state["vision_latency_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
                with torch.no_grad():
                    reaction = self.branch.reaction(torch.as_tensor(features, dtype=torch.float32)).numpy()
                state["reaction"] = [round(float(v), 4) for v in np.clip(0.6 * reaction, -1.0, 1.0)]
        return state

    def _record_trail(self) -> None:
        """Keep the last six seconds of the walked path for the page."""
        if self.world is None:
            return
        stamp = float(self.world.time)
        position = np.asarray(self.world.data.body("pelvis").xpos, dtype=np.float64)
        x, y = float(position[0]), float(position[1])
        self.trail.append((stamp, x, y))
        while self.trail and self.trail[0][0] < stamp - 6.0:
            self.trail.pop(0)
        if not self.path or math.hypot(x - self.path[-1][0], y - self.path[-1][1]) >= 0.10:
            self.path.append([round(x, 4), round(y, 4)])
            if len(self.path) > 600:
                self.path = self.path[-600:]

    def _loop(self) -> None:
        if self.world is None or self.branch is None:
            return
        try:
            self.world.ensure_vision()
        except Exception as error:
            with self.lock:
                self._state = {"ok": False, "error": f"vision : {type(error).__name__}: {error}"}
            return
        step_period = 1.0 / 50.0
        state_period = 1.0 / self.update_hz
        next_step = time.perf_counter()
        last_state = 0.0
        while self.running:
            try:
                with self.lock:
                    world = self.world
                    if world is None:
                        break
                    if world.last_frame is None and getattr(world, "defer_vision", False):
                        world.ensure_vision()
                        world.last_frame = world.render_vision()
                    frame = world.last_frame
                    pair = self._frame_pair(frame)
                    action = measured_action(self.branch, world, self.life, mode=self.mode, frame_pair=pair)
                    _, _, done, info = world.step(action)
                    self.activity.push(world.time, world.joints())
                    self.prev_frame = frame if frame is not None else self.prev_frame
                    self.best_distance = max(self.best_distance, float(world.distance))
                    if done:
                        fallen = bool(world.fallen)
                        if fallen:
                            self.falls += 1
                        state = self._snapshot()
                        state["between_episodes"] = True
                        state["last_end"] = "chute" if fallen else "temps écoulé"
                        self._state = state
                        time.sleep(0.9)
                        self.world = self._new_world()
                        self.prev_frame = None
                        try:
                            self.world.ensure_vision()
                            self.world.last_frame = self.world.render_vision()
                            self._state = self._snapshot()
                        except Exception as error:
                            self._state = {"ok": False, "error": f"vision : {type(error).__name__}: {error}"}
                        next_step = time.perf_counter()
                        continue
                    now = time.perf_counter()
                    if now - last_state >= state_period:
                        last_state = now
                        self._record_trail()
                        with self.lock:
                            self._state = self._snapshot()
                next_step += step_period
                delay = next_step - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
                else:
                    next_step = time.perf_counter()
            except Exception as error:
                with self.lock:
                    self._state = {"ok": False, "error": f"{type(error).__name__}: {error}"}
                time.sleep(1.0)

    def state(self) -> dict:
        with self.lock:
            return dict(self._state)

    def status(self) -> dict:
        return {
            "running": bool(self.running and self._thread is not None and self._thread.is_alive()),
            "branch_loaded": self.branch is not None,
            "branch_path": str(self.branch_path),
            "branch_hash": self.branch_hash if self.branch else None,
            "parameter_count": self.branch.parameter_count() if self.branch else 0,
            "law9_ok": self.branch.validate_origins()["ok"] if self.branch else False,
            "skills": self.branch.skills if self.branch else [],
            "episode": self.episode,
            "seed": self.current_seed,
            "falls": self.falls,
            "best_distance": round(self.best_distance, 4),
            "scene": self.scene,
            "mode": self.mode,
            "body": body_description(),
            "life": self.activity.report(),
            "error": self.error,
        }