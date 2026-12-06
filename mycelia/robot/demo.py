"""Vue en direct de la simulation : le robot tente de marcher, pour de vrai.

A background thread steps the Pymunk body with the trained motor branch.  It
publishes the *measured* geometry (positions, angles, contacts, ray distances)
for the page's canvas; nothing is animated from a canned trajectory.  The page
polls this state; it never receives a video or a CDN resource.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from .body import BipedBody
from .policy import MotorBranch

ROOT = Path(__file__).resolve().parents[2]
BRANCH = ROOT / "data" / "lab" / "s41" / "motor" / "branch_flat.pt"


class RobotDemo:
    def __init__(self, branch_path: str | Path | None = None, *, update_hz: float = 20.0) -> None:
        self.branch_path = Path(branch_path) if branch_path else BRANCH
        self.branch = MotorBranch.load(self.branch_path) if self.branch_path.exists() else None
        self.update_hz = float(update_hz)
        self.lock = threading.RLock()
        self.running = False
        self.episode = 0
        self.falls = 0
        self.best_distance = 0.0
        self.seed_base = 97000
        self.body = self._new_body()
        self._state = self.body.render_geometry()
        self._thread: threading.Thread | None = None

    def _new_body(self) -> BipedBody:
        self.episode += 1
        return BipedBody("flat", seed=self.seed_base + self.episode, max_seconds=30.0)

    def start(self) -> None:
        if self.branch is None:
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, name="s41-robot-demo", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False

    def _loop(self) -> None:
        steps_per_update = max(1, round(60.0 / self.update_hz))
        while self.running:
            try:
                observation = self.body.observe()
                for _ in range(steps_per_update):
                    action = self.branch.act(observation).cpu().numpy()
                    observation, _reward, done, _info = self.body.step(action)
                    if done:
                        with self.lock:
                            fallen = self.body.fallen
                            if fallen:
                                self.falls += 1
                            self.best_distance = max(self.best_distance, float(self.body.distance))
                            self._state = self.body.render_geometry()
                            self._state["episode"] = self.episode
                            self._state["falls"] = self.falls
                            self._state["best_distance"] = round(self.best_distance, 4)
                            self._state["between_episodes"] = True
                        time.sleep(0.9)
                        with self.lock:
                            self.body = self._new_body()
                        break
                with self.lock:
                    state = self.body.render_geometry()
                    state["episode"] = self.episode
                    state["falls"] = self.falls
                    state["best_distance"] = round(self.best_distance, 4)
                    state["between_episodes"] = False
                    state["branch_hash"] = self.branch.state_hash()
                    self._state = state
            except Exception as error:  # keep the server alive, publish the error
                with self.lock:
                    self._state = {"ok": False, "error": f"{type(error).__name__}: {error}"}
                time.sleep(1.0)
            time.sleep(1.0 / self.update_hz)

    def state(self) -> dict:
        with self.lock:
            return dict(self._state)

    def status(self) -> dict:
        return {
            "running": bool(self.running and self._thread is not None and self._thread.is_alive()),
            "branch_loaded": self.branch is not None,
            "branch_path": str(self.branch_path),
            "branch_hash": self.branch.state_hash() if self.branch else None,
            "episode": self.episode,
            "falls": self.falls,
            "best_distance": round(self.best_distance, 4),
        }
