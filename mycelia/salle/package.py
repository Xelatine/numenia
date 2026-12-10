"""Le paquet Numenia S44 — un seul artefact relocalisable.

The package contains the measured body description, the MJCF that was actually
built for the source scene, the motor-vision branch, the reconstructed gesture
branch, the social memory (JSONL) and the law-9 registry inside each branch.
Every byte is hashed.  Loading is strict: a missing file, a changed byte, an
unknown schema or an unlabeled weight is a failure, never a fallback.

The package is JSON (base64 for binary branches) so it can be copied by a
human, a file share or a future transport without a hidden side file.
"""

from __future__ import annotations

import base64
import hashlib
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..robot3d.humanoid import PART_ORDER, body_description, build_xml, scene_description
from ..robot3d.branch import MotorVisionBranch
from .gestes import GestureBranch
from .memoire import MemoireSociale

SCHEMA = "numenia.s44.package/1"
S40_IDENTITY_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def body_signature(model) -> dict[str, Any]:
    """The compiled robot only, not the terrain nor the scene props.

    S45 C3: the arena adds a ball and walls as MuJoCo bodies.  Comparing the
    whole model made an open -> arene package look like a different body even
    though all 18 robot segments were identical.  Filter by PART_ORDER; the
    body_compiled counts still check the full model (18/20/20).
    """
    robot = set(PART_ORDER)
    bodies = []
    for index in range(1, int(model.nbody)):
        name = model.body(index).name
        if name not in robot:
            continue
        bodies.append(
            (
                name,
                tuple(round(float(v), 6) for v in model.body_mass[index : index + 1]),
                tuple(round(float(v), 6) for v in model.body_pos[index]),
                tuple(round(float(v), 6) for v in model.body_inertia[index]),
            )
        )
    geoms = []
    for index in range(int(model.ngeom)):
        body_id = int(model.geom_bodyid[index])
        if body_id <= 0 or model.body(body_id).name not in robot:
            continue
        geoms.append((model.geom(index).name, tuple(round(float(v), 6) for v in model.geom_size[index]), tuple(round(float(v), 6) for v in model.geom_pos[index])))
    joints = []
    for index in range(int(model.njnt)):
        body_id = int(model.jnt_bodyid[index])
        if body_id <= 0 or model.body(body_id).name not in robot:
            continue
        joints.append((model.joint(index).name, round(float(model.jnt_range[index][0]), 6), round(float(model.jnt_range[index][1]), 6)))
    return {"bodies": bodies, "geoms": geoms, "joints": joints, "nbody": len(bodies), "njnt": len(joints)}


def _read(path: str | Path, label: str) -> bytes:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"paquet : {label} introuvable ({path})")
    return path.read_bytes()


def export_package(
    destination: str | Path,
    *,
    scene: str,
    motor_path: str | Path,
    gesture_path: str | Path,
    memory_path: str | Path,
    dialogue_path: str | Path | None = None,
) -> dict[str, Any]:
    """Write one JSON package and return its manifest (hashes included)."""
    files = {
        "motor": _read(motor_path, "branche moteur"),
        "gestures": _read(gesture_path, "branche gestes"),
        "memory": _read(memory_path, "mémoire"),
    }
    if dialogue_path is not None and Path(dialogue_path).exists():
        files["dialogue"] = Path(dialogue_path).read_bytes()
    body = body_description()
    body["scene"] = scene
    body["scene_info"] = scene_description(scene)
    body["xml"] = build_xml(scene)
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "created": datetime.now(timezone.utc).isoformat(),
        "body": body,
        "source_scene": scene,
        "identity": {
            "s40_suite": "8/8",
            "s40_holdout_sealed": "6/8",
            "s40_hash": S40_IDENTITY_HASH,
        },
        "files": {name: base64.b64encode(data).decode("ascii") for name, data in sorted(files.items())},
        "hashes": {name: _sha(data) for name, data in sorted(files.items())},
    }
    payload["manifest_hash"] = _sha(_canonical(payload))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return {
        "schema": SCHEMA,
        "path": str(destination),
        "bytes": destination.stat().st_size,
        "manifest_hash": payload["manifest_hash"],
        "hashes": payload["hashes"],
        "body": {key: body[key] for key in ("bodies", "joints", "height_m", "root_height_m", "external_weights")},
        "identity": payload["identity"],
    }


class LoadedPackage:
    """Verified package material, extracted into a private temporary directory."""

    def __init__(self, blob: dict[str, Any], directory: Path) -> None:
        self.blob = blob
        self.directory = directory
        self.body = dict(blob["body"])
        self.source_scene = str(blob["source_scene"])
        self.manifest_hash = str(blob["manifest_hash"])
        self.hashes = dict(blob["hashes"])
        self.motor_path = directory / "motor.pt"
        self.gesture_path = directory / "gestures.pt"
        self.memory_path = directory / "memoire.jsonl"
        self.dialogue_path = directory / "dialogues.jsonl"
        self.branch = MotorVisionBranch.load(self.motor_path, strict=True)
        self.gestures = GestureBranch.load(self.gesture_path, strict=True)
        self.memory = MemoireSociale(self.memory_path, session="S44-transport")
        # The package carries the MJCF that was actually built.  Compile it,
        # rather than trusting the summary JSON: a body cannot be transported
        # by a manifest alone.
        import mujoco

        xml = str(self.body.get("xml", ""))
        if not xml:
            raise ValueError("paquet sans XML de corps")
        self.model = mujoco.MjModel.from_xml_string(xml)
        self.body_compiled = {
            "bodies": int(self.model.nbody - 1),
            "joints": int(self.model.njnt - 1),
            "actuators": int(self.model.nu),
            "matches": bool(
                int(self.model.nbody - 1) == int(self.body.get("bodies", -1))
                and int(self.model.njnt - 1) == int(self.body.get("joints", -1))
                and int(self.model.nu) == 20
            ),
        }
        self.body_signature = body_signature(self.model)
        self.law9 = {
            "motor": self.branch.validate_origins(),
            "gestures": self.gestures.validate_origins(),
        }

    @property
    def present(self) -> bool:
        return bool(
            self.branch.validate_origins()["ok"]
            and self.gestures.validate_origins()["ok"]
            and self.body["bodies"] >= 14
            and self.body_compiled["matches"]
        )

    def summary(self) -> dict[str, Any]:
        return {
            "source_scene": self.source_scene,
            "manifest_hash": self.manifest_hash,
            "body": {key: self.body[key] for key in ("schema", "bodies", "joints", "height_m")},
            "body_compiled": self.body_compiled,
            "body_signature_hash": hashlib.sha256(_canonical(self.body_signature)).hexdigest(),
            "memory_events": len(self.memory.events),
            "memory_digest": self.memory.digest(),
            "motor_hash": self.branch.state_hash(),
            "gesture_hash": self.gestures.state_hash(),
            "law9": self.law9,
            "present": self.present,
        }

    def cleanup(self) -> None:
        import shutil

        shutil.rmtree(self.directory, ignore_errors=True)


def load_package(path: str | Path, *, strict: bool = True) -> LoadedPackage:
    """Verify a package byte-for-byte, extract, then load both branches strictly."""
    raw = Path(path).read_bytes()
    try:
        blob = json.loads(raw.decode("utf-8"))
    except Exception as error:
        raise ValueError("paquet illisible : JSON invalide") from error
    if blob.get("schema") != SCHEMA:
        raise ValueError(f"schéma de paquet inconnu : {blob.get('schema')!r}")
    if "manifest_hash" not in blob or "files" not in blob or "hashes" not in blob:
        raise ValueError("paquet incomplet : manifeste/hashes/files absents")
    declared = str(blob["manifest_hash"])
    unsigned = {key: value for key, value in blob.items() if key != "manifest_hash"}
    actual = _sha(_canonical(unsigned))
    if declared != actual:
        raise ValueError("hash de manifeste invalide : un octet a été perdu ou modifié")
    if set(blob["files"]) != set(blob["hashes"]):
        raise ValueError("liste de fichiers incohérente")
    directory = Path(tempfile.mkdtemp(prefix="numenia-s44-package-"))
    try:
        for name, encoded in sorted(blob["files"].items()):
            data = base64.b64decode(encoded.encode("ascii"), validate=True)
            if _sha(data) != blob["hashes"][name]:
                raise ValueError(f"hash invalide pour {name} : octet perdu")
            filename = {"motor": "motor.pt", "gestures": "gestures.pt", "memory": "memoire.jsonl", "dialogue": "dialogues.jsonl"}[name]
            (directory / filename).write_bytes(data)
        body = blob.get("body") or {}
        if body.get("bodies", 0) < 14 or body.get("joints", 0) < 14:
            raise ValueError("corps du paquet incomplet")
        # Strict memory: a line that the loose social-memory loader would
        # silently skip is a transported event lost.  Refuse it here.
        memory_path = directory / "memoire.jsonl"
        if memory_path.exists():
            lines = [line for line in memory_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            parsed = 0
            for line in lines:
                try:
                    json.loads(line)
                    parsed += 1
                except json.JSONDecodeError as error:
                    raise ValueError("mémoire du paquet : ligne JSON invalide") from error
            if parsed != len(lines):
                raise ValueError("mémoire du paquet incomplète")
        package = LoadedPackage(blob, directory)
        if strict and not package.present:
            raise ValueError("paquet chargé mais loi 9 ou corps invalide")
        return package
    except Exception:
        import shutil

        shutil.rmtree(directory, ignore_errors=True)
        raise


def verify_roundtrip(package_path: str | Path, *, target_scene: str) -> dict[str, Any]:
    """Load a package, test the body in another scene, and reload both branches."""
    package = load_package(package_path)
    try:
        from ..robot3d.world import HumanoidWorld

        world = HumanoidWorld(target_scene, seed=44044, max_seconds=2.0, task="stand", vision=False)
        for _ in range(50):
            world.step(package.branch.act(world.observe(), mode="stand", use_vision=False))
        upright = not world.fallen
        height = float(world.data.body("pelvis").xpos[2])
        target_signature = body_signature(world.model)
        target_compiled = package.body_signature == target_signature
        world.close()
        # Strict reload of both branches from the extracted bytes is the
        # transport persistence check; body and law 9 must survive it.
        motor2 = MotorVisionBranch.load(package.motor_path, strict=True)
        gestures2 = GestureBranch.load(package.gesture_path, strict=True)
        report = {
            "ok": bool(upright and package.present and package.body_compiled["matches"] and target_compiled and motor2.validate_origins()["ok"] and gestures2.validate_origins()["ok"]),
            "target_scene": target_scene,
            "body_compiled": package.body_compiled,
            "body_signature_matches_target": bool(target_compiled),
            "upright_after_1s": upright,
            "height_m": round(height, 4),
            "body": package.summary()["body"],
            "memory_events": len(package.memory.events),
            "memory_digest": package.memory.digest(),
            "motor_hash": motor2.state_hash(),
            "gesture_hash": gestures2.state_hash(),
            "manifest_hash": package.manifest_hash,
            "law9": {"motor": motor2.validate_origins()["ok"], "gestures": gestures2.validate_origins()["ok"]},
        }
        return report
    finally:
        package.cleanup()
