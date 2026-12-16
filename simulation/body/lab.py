"""S46 live lab — one body, one table, one learned map, one tracking journal.

The thread owns the MuJoCo world (GLFW renderer included).  HTTP calls submit
jobs to that thread, exactly like the S43 room.  The page never talks to
MuJoCo: it reads the tracking stream and the measurements.
"""

from __future__ import annotations

import hashlib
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
from ..robot3d.life import LifeController
from .anatomy import Anatomy, load_map, run_exploration
from .competences import QUAD_PHASE, _quad_params
from .spec import BODY_ORDER, STYLES, body_spec
from .table import load_table, summary as table_summary
from .tracking import PoseRecorder, TRACKING
from .transport import matter_hashes
from .world import BodyWorld

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
MOTOR_S44 = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
LIVE_SECONDS = 20.0


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(value if isinstance(value, bytes) else _canonical(value)).hexdigest()


class S46Lab:
    def __init__(self, *, active: str = "bipede", style: str = "ambre", floors_provider=None) -> None:
        self.floors_provider = floors_provider
        self.style = style if style in STYLES else "ambre"
        self.active = active if active in BODY_ORDER else "bipede"
        self.tables: dict[str, dict[str, Any]] = {}
        self.maps: dict[str, Anatomy] = {}
        self.competences = self._read_json(LAB / "tests" / "competences.json") or {}
        self.matter = matter_hashes()
        self._world: BodyWorld | None = None
        self._branch: MotorVisionBranch | None = None
        self._life: LifeController | None = None
        self._recorder: PoseRecorder | None = None
        self._thread: threading.Thread | None = None
        self._running = False
        self._jobs: queue.Queue = queue.Queue()
        self._lock = threading.RLock()
        self._state: dict[str, Any] = {"ok": True, "active": self.active, "style": self.style, "starting": True}
        self._global_t = 0.0
        self._falls = 0
        self._episodes = 1
        self._episode_start = 0.0
        self._fall_at: float | None = None
        self._last_command: dict[str, Any] | None = None
        self._last_inputs: dict[str, Any] | None = None
        self._hold_until = 0.0
        self._switch_report: dict[str, Any] | None = None
        self._style_report: dict[str, Any] | None = None
        self._vision_error: str | None = None
        self._frame_counter = 0
        self._started_at = time.time()
        self._load_body(self.active)

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any] | None:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    # ------------------------------------------------------------------ setup
    def _stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self._thread = None
        if self._recorder is not None:
            try:
                self._recorder.close()
            except Exception:
                pass
            self._recorder = None
        if self._world is not None:
            try:
                self._world.close()
            except Exception:
                pass
            self._world = None

    def _load_body(self, key: str, *, style: str | None = None) -> dict[str, Any]:
        self._stop()
        if style is not None:
            self.style = style if style in STYLES else self.style
        self.active = key
        spec = body_spec(key)
        table = self.tables.get(key) or load_table(key)
        self.tables[key] = table
        anatomy = self.maps.get(key)
        if anatomy is None:
            saved = load_map(key)
            if saved is None:
                result = run_exploration(spec, table)
                anatomy = result["anatomy"]
            else:
                from .anatomy import score_map

                anatomy = Anatomy(saved, saved.get("score") or score_map(saved, table))
            self.maps[key] = anatomy
        from .style import write_style

        self._style_report = write_style(spec, self.style)
        scene = "open" if key == "bipede" else "flat"
        self._world = BodyWorld(spec, scene=scene, seed=46100, max_seconds=3600.0, vision=True,
                                vision_every=5, table=table)
        self._branch = MotorVisionBranch.load(MOTOR_S44) if key == "bipede" else None
        self._life = LifeController(seed=46100) if key == "bipede" else None
        self._vision_error = None
        TRACKING.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        self._recorder = PoseRecorder(TRACKING / f"live_{key}_{self.style}_{stamp}.jsonl", key,
                                      mode="marche" if key == "bipede" else ("trot" if key == "quadrupede" else "atteinte"))
        self._global_t = 0.0
        self._falls = 0
        self._episodes = 1
        self._episode_start = 0.0
        self._fall_at = None
        self._frame_counter = 0
        self._last_inputs = None
        self._hold_until = 0.0
        self._running = True
        self._thread = threading.Thread(target=self._loop, name=f"s46-{key}", daemon=True)
        self._thread.start()
        table_hash = table["hash"]
        body_hash = _sha({"xml": spec.xml("flat"), "table_hash": table_hash, "joints": len(spec.joints), "parts": len(spec.parts)})
        return {
            "body": key, "label": spec.label, "style": self.style,
            "table_hash": table_hash, "body_hash": body_hash,
            "anatomy": {
                "score": anatomy.score["score"], "exact": anatomy.score["exact"], "total": anatomy.score["total"],
                "score_segment": anatomy.score["score_segment"], "score_axe": anatomy.score["score_axe"],
                "signe_ok": anatomy.score["signe_ok"], "passed": anatomy.score["passed"],
            },
            "matter_hash": self.matter["matter_hash"],
            "style_hash": self._style_report["style_hash"],
            "mapping_ok": self._style_report["mapping_check"]["ok"],
        }

    def _loop(self) -> None:
        period = 1.0 / 50.0
        next_tick = time.perf_counter()
        last_state = 0.0
        last_inputs = 0.0
        try:
            if self._world is not None:
                self._world.ensure_vision()
        except Exception as error:  # noqa: BLE001 - the page must still run
            self._vision_error = f"{type(error).__name__}: {error}"
        while self._running:
            job = None
            try:
                job = self._jobs.get_nowait()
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
                next_tick = time.perf_counter()
                continue
            world = self._world
            if world is None:
                time.sleep(period)
                continue
            try:
                self._tick(world)
                now = time.perf_counter()
                if now - last_state >= 0.05:
                    last_state = now
                    self._state = self._snapshot(include_inputs=(now - last_inputs >= 1.0))
                    if now - last_inputs >= 1.0:
                        last_inputs = now
            except Exception as error:  # noqa: BLE001
                self._state = {"ok": False, "error": f"{type(error).__name__}: {error}", "active": self.active}
                time.sleep(0.4)
            next_tick += period
            delay = next_tick - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            else:
                next_tick = time.perf_counter()
        if self._world is not None:
            self._world.close()
            self._world = None

    def _tick(self, world: BodyWorld) -> None:
        if world.fallen or world.unstable:
            if self._fall_at is None:
                self._fall_at = time.perf_counter()
            if time.perf_counter() - self._fall_at >= 1.4:
                self._reset(world)
                return
            world.advance()
        elif time.perf_counter() < self._hold_until:
            world.advance()
        elif world.time - self._episode_start > LIVE_SECONDS:
            self._reset(world)
            return
        elif self.active == "bipede":
            action = self._branch.act(world.observation(), mode="walk", use_vision=False)
            action = self._life.apply(world, action, mode="walk", life_scale=0.7)
            world.step(action)
        elif self.active == "quadrupede":
            params = _quad_params()
            index = {joint.mujoco: i for i, joint in enumerate(world.spec.joints)}
            phase = 2.0 * math.pi * params["hz"] * self._global_t
            for leg, offset in QUAD_PHASE.items():
                wave = math.sin(phase + offset)
                world.set_joint(index[f"hanche_tangage_{leg}"], -0.30 + params["amp"] * wave)
                world.set_joint(index[f"genou_{leg}"], 0.60 + params["lift"] * max(0.0, math.sin(phase + offset + params["knee_phase"])))
                world.set_joint(index[f"cheville_{leg}"], -0.30 - 0.6 * params["amp"] * wave)
            world.advance()
        else:
            index = {joint.mujoco: i for i, joint in enumerate(world.spec.joints)}
            world.set_joint(index["coude_tangage"], 0.35 + 0.25 * math.sin(2.0 * math.pi * 0.4 * self._global_t))
            world.set_joint(index["poignet_tangage"], 0.20 * math.sin(2.0 * math.pi * 0.25 * self._global_t))
            world.advance()
        self._global_t += 1.0 / 50.0
        self._frame_counter += 1
        if self._recorder is not None:
            self._recorder.push(self._global_t, world.segment_rows(), fallen=world.fallen)
            if self._frame_counter >= 6_000:
                self._rotate_recorder(world)

    def _reset(self, world: BodyWorld) -> None:
        if world.fallen:
            self._falls += 1
        self._episodes += 1
        world.reset(seed=46100 + self._episodes)
        world.settle(0.25)
        self._episode_start = world.time
        self._fall_at = None

    def _rotate_recorder(self, world: BodyWorld) -> None:
        if self._recorder is not None:
            self._recorder.close()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        self._recorder = PoseRecorder(TRACKING / f"live_{self.active}_{self.style}_{stamp}.jsonl", self.active,
                                      mode="marche" if self.active == "bipede" else ("trot" if self.active == "quadrupede" else "atteinte"))
        self._frame_counter = 0
        self._prune_live()

    def _prune_live(self) -> None:
        """Keep a bounded life archive: 24 live journals per body, newest kept."""
        files = sorted(TRACKING.glob(f"live_{self.active}_*.jsonl"), key=lambda item: item.stat().st_mtime)
        for path in files[:-24]:
            try:
                path.unlink()
            except OSError:
                pass

    def _run_job(self, function, *, timeout: float = 60.0):
        if threading.current_thread() is self._thread:
            return function()
        box: dict[str, Any] = {}
        event = threading.Event()
        self._jobs.put((function, box, event))
        if not event.wait(timeout):
            raise TimeoutError("le banc S46 n'a pas répondu dans le budget")
        if box.get("error") is not None:
            raise box["error"]
        return box.get("result")

    # ------------------------------------------------------------------ snapshot
    def _snapshot(self, *, include_inputs: bool = False) -> dict[str, Any]:
        started = time.perf_counter()
        world = self._world
        if world is None:
            return {"ok": False, "error": "monde absent", "active": self.active, "style": self.style}
        table = self.tables[self.active]
        anatomy = self.maps[self.active]
        rotation = np.asarray(world.data.body(world.root_body_id).xmat, dtype=np.float64).reshape(3, 3)
        position = np.asarray(world.data.body(world.root_body_id).xpos, dtype=np.float64)
        recorder = self._recorder
        state: dict[str, Any] = {
            "ok": True,
            "active": self.active,
            "label": world.spec.label,
            "style": self.style,
            "scene": world.scene,
            "mode": "marche" if self.active == "bipede" else ("trot" if self.active == "quadrupede" else "atteinte"),
            "sim_time_s": round(float(world.time), 3),
            "session_time_s": round(self._global_t, 3),
            "fallen": bool(world.fallen),
            "unstable": bool(world.unstable),
            "status": "chute" if world.fallen else ("instable" if world.unstable else "stable"),
            "height_m": round(float(position[2]), 4),
            "upright": round(float(rotation[2, 2]), 4),
            "contacts": list(world.contacts),
            "joints": [round(float(v), 5) for v in world.joint_values()],
            "segments": world.segment_rows(),
            "episode": self._episodes,
            "falls": self._falls,
            "table": table_summary(table),
            "table_hash": table["hash"],
            "zones": len(table["zones"]),
            "anatomy": {
                "score": anatomy.score["score"], "exact": anatomy.score["exact"], "total": anatomy.score["total"],
                "score_segment": anatomy.score["score_segment"], "score_axe": anatomy.score["score_axe"],
                "loi9": anatomy.score["loi9"], "passed": anatomy.score["passed"],
                "table_hash": anatomy.probe.get("table_hash"),
                "rows": [
                    {"entry": row["entry"], "articulation": row["articulation"],
                     "segment": row["segment_appris"], "axe": row["axe_appris"],
                     "verite_segment": (row.get("verite") or {}).get("segment"),
                     "verite_axe": (row.get("verite") or {}).get("axe"),
                     "exact": row.get("exact"), "gain": row.get("gain_mesure")}
                    for row in anatomy.score["rows"]
                ],
            },
            "matter": {
                "hash": self.matter["matter_hash"],
                "motor": self.matter["summary"]["motor_hash"],
                "gesture": self.matter["summary"]["gesture_hash"],
                "memory_sha": self.matter["summary"]["memory_sha"],
                "memory_events": self.matter["summary"]["memory_events"],
                "identity": self.matter["summary"]["identity_hash"],
                "law9_ok": self.matter["summary"]["law9_ok"],
            },
            "style_assets": {
                "hash": self._style_report["style_hash"] if self._style_report else None,
                "mapping_ok": self._style_report["mapping_check"]["ok"] if self._style_report else None,
                "body_bytes": self._style_report["body_glb"]["bytes"] if self._style_report else None,
                "decor_bytes": self._style_report["decor_glb"]["bytes"] if self._style_report else None,
            },
            "tracking": {
                "file": recorder.path.name if recorder else None,
                "frames": recorder.frames if recorder else 0,
                "bytes": recorder.path.stat().st_size if recorder and recorder.path.exists() else 0,
                "hz": 50,
                "monotonic": recorder.monotonic if recorder else None,
            },
            "last_command": self._last_command,
            "switch_report": self._switch_report,
            "competences": self._competence_summary(),
            "style_options": list(STYLES),
            "body_options": list(BODY_ORDER),
            "vision_error": self._vision_error,
            "floors": self.floors_provider() if self.floors_provider else None,
            "uptime_s": round(time.time() - self._started_at, 2),
        }
        if include_inputs or self._last_inputs is None:
            try:
                self._last_inputs = world.input_snapshot()
                self._last_inputs["video"] = {key: round(float(value), 2) for key, value in (self._last_inputs.get("video") or {}).items()}
            except Exception as error:  # noqa: BLE001 - inputs must not stop the page
                self._last_inputs = {"error": f"{type(error).__name__}: {error}"}
        state["inputs"] = self._last_inputs
        state["snapshot_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
        state["generated_ms"] = round(time.perf_counter() * 1000.0, 3)
        return state

    # ------------------------------------------------------------------ public
    def _competence_summary(self) -> dict[str, Any]:
        data = self.competences or {}
        bipede_rows = data.get("bipede") or []
        bras = data.get("bras") or {}
        quad = data.get("quadrupede") or {}
        return {
            "bipede": {"passed": bool(data.get("bipede_passed", 0) >= 2),
                       "detail": f"{data.get('bipede_passed', 0)}/3 graines ; 46020 = " +
                                 (f"{bipede_rows[0]['distance_m']} m" if bipede_rows else "—")},
            "bras": {"passed": bool(bras.get("passed")), "detail": f"erreur {bras.get('error_m', '—')} m, {bras.get('trials_used', '—')} essais"},
            "quadrupede": {"passed": bool(quad.get("passed")), "detail": f"{quad.get('passed_tests', 0)}/3 graines, meilleur {((quad.get('best') or {}).get('distance_m', '—'))} m"},
        }

    def state(self) -> dict[str, Any]:
        with self._lock:
            state = dict(self._state)
        state["table_options"] = {key: self.tables[key]["counts"] for key in BODY_ORDER if key in self.tables}
        return state

    def health(self) -> dict[str, Any]:
        state = self.state()
        return {
            "ok": bool(state.get("ok", False)),
            "active": state.get("active"),
            "style": state.get("style"),
            "status": state.get("status"),
            "table_hash": state.get("table_hash"),
            "table_counts": (state.get("table") or {}).get("counts"),
            "zones": state.get("zones"),
            "anatomy": (state.get("anatomy") or {}).get("score"),
            "anatomy_exact": (state.get("anatomy") or {}).get("exact"),
            "anatomy_total": (state.get("anatomy") or {}).get("total"),
            "matter_hash": state.get("matter", {}).get("hash"),
            "style_hash": (state.get("style_assets") or {}).get("hash"),
            "mapping_ok": (state.get("style_assets") or {}).get("mapping_ok"),
            "tracking_frames": (state.get("tracking") or {}).get("frames"),
            "tracking_file": (state.get("tracking") or {}).get("file"),
            "falls": state.get("falls"),
            "episode": state.get("episode"),
            "snapshot_ms": state.get("snapshot_ms"),
            "identity_hash": self.matter["summary"]["identity_hash"],
            "external_weights_bytes": 0,
            "system_prompt": False,
            "bodies": list(BODY_ORDER),
        }

    def switch_body(self, key: str, *, style: str | None = None) -> dict[str, Any]:
        if key not in BODY_ORDER:
            raise KeyError(f"corps inconnu : {key}")
        with self._lock:
            before = self.matter["matter_hash"]
            before_body = _sha({"active": self.active, "table": self.tables[self.active]["hash"]})
            report = self._load_body(key, style=style)
            after_matter = matter_hashes()
            self.matter = after_matter
            self._switch_report = {
                **report,
                "matter_before": before,
                "matter_after": after_matter["matter_hash"],
                "matter_identical": before == after_matter["matter_hash"],
                "body_before": before_body,
                "changed_body": True,
                "at": datetime.now(timezone.utc).isoformat(),
            }
            self._state = self._snapshot(include_inputs=True)
            return self._switch_report

    def explore(self, key: str | None = None) -> dict[str, Any]:
        key = key or self.active
        spec = body_spec(key)
        table = self.tables.get(key) or load_table(key)
        with self._lock:
            result = run_exploration(spec, table)
            self.maps[key] = result["anatomy"]
            if key == self.active:
                self._state = self._snapshot(include_inputs=False)
            return {"ok": True, "body": key, "score": result["score"], "saved": result["saved"]}

    def command(self, text: str, degrees: float = 20.0) -> dict[str, Any]:
        articulation = self._parse_articulation(text)
        with self._lock:
            anatomy = self.maps[self.active]
            world = self._world
            if world is None:
                raise RuntimeError("monde absent")
            result = self._run_job(lambda: anatomy.command(world, articulation, degrees))
            self._last_command = result
            self._hold_until = time.perf_counter() + 0.8
            self._state = self._snapshot(include_inputs=True)
            return result

    def _parse_articulation(self, text: str) -> str:
        table = self.tables[self.active]
        lowered = text.lower().strip()
        for row in table["entries"].values():
            if row["type"] == "moteur" and row.get("commande") and row["id"].lower() in lowered:
                return row["articulation"]
        joints = [row["name"] for row in table["joints"]]
        for name in joints:
            if name.lower() in lowered:
                return name
        words = lowered.replace("_", " ").replace("°", " ")
        cleaned = " ".join(words.split())
        for name in joints:
            parts = name.lower().replace("_", " ").split()
            stem = " ".join(parts[:-1])
            if stem and stem in cleaned:
                return name
        raise KeyError(f"articulation non reconnue : {text!r}")

    def replay(self, name: str) -> dict[str, Any]:
        safe = Path(name).name
        path = TRACKING / safe
        if not path.exists() or path.suffix != ".jsonl":
            raise FileNotFoundError(f"journal introuvable : {name}")
        rows = []
        with path.open("r", encoding="utf-8") as handle:
            for index, line in enumerate(handle):
                if index >= 1800:
                    break
                if line.strip():
                    rows.append(json.loads(line))
        return {"ok": True, "name": safe, "frames": len(rows), "rows": rows,
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    def sessions(self) -> list[dict[str, Any]]:
        rows = []
        if TRACKING.exists():
            for path in sorted(TRACKING.glob("*.jsonl"), key=lambda item: item.stat().st_mtime, reverse=True)[:30]:
                rows.append({"name": path.name, "bytes": path.stat().st_size,
                             "mtime": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()})
        return rows

    def stop(self) -> None:
        self._stop()
