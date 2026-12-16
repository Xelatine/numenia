"""C6 — the transportable package: matter, body and style are three layers.

    matter : motor branch + gesture branch + social memory + identity + law 9
    body   : the compiled MJCF, the named table and its hash
    style  : body.glb + decor.glb + mapping.json

The matter hash is computed only from the matter layer.  Changing the body or
the style cannot change it: the test exports three bodies and two styles and
compares the hashes byte for byte.  Loading is strict: manifest, files, table,
law 9, body compile and glTF magic are all checked; a missing byte is a
failure, never a fallback.
"""

from __future__ import annotations

import base64
import hashlib
import json
import tempfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import mujoco

from ..robot3d.branch import MotorVisionBranch
from ..salle.gestes import GestureBranch
from ..salle.package import S40_IDENTITY_HASH
from .spec import body_spec
from .style import check_mapping, read_glb_json, style_paths, write_style
from .table import load_table, summary as table_summary

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "data" / "lab" / "s46"
SCHEMA = "numenia.s46.package/1"
MOTOR_S44 = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
GESTURE_S45 = ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt"
MEMORY_S45 = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
DIALOGUE_S45 = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _read(path: str | Path, label: str) -> bytes:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"paquet S46 : {label} introuvable ({path})")
    return path.read_bytes()


def matter_hashes(
    *,
    motor_path: str | Path = MOTOR_S44,
    gesture_path: str | Path = GESTURE_S45,
    memory_path: str | Path = MEMORY_S45,
    dialogue_path: str | Path | None = DIALOGUE_S45,
) -> dict[str, Any]:
    motor = MotorVisionBranch.load(motor_path, strict=True)
    gestures = GestureBranch.load(gesture_path, strict=True)
    memory_bytes = _read(memory_path, "mémoire")
    memory_lines = [line for line in memory_bytes.decode("utf-8").splitlines() if line.strip()]
    for line in memory_lines:
        json.loads(line)
    dialogue_bytes = _read(dialogue_path, "dialogues") if dialogue_path and Path(dialogue_path).exists() else b""
    for line in dialogue_bytes.decode("utf-8").splitlines():
        if line.strip():
            json.loads(line)
    law9 = {"motor": motor.validate_origins(), "gestures": gestures.validate_origins()}
    summary = {
        "motor_hash": motor.state_hash(),
        "motor_parameters": motor.parameter_count(),
        "motor_all_hash": motor.all_state_hash(),
        "gesture_hash": gestures.state_hash(),
        "gesture_parameters": gestures.parameter_count(),
        "memory_sha": _sha(memory_bytes),
        "memory_events": len(memory_lines),
        "dialogue_sha": _sha(dialogue_bytes) if dialogue_bytes else None,
        "identity_hash": S40_IDENTITY_HASH,
        "law9_ok": bool(law9["motor"]["ok"] and law9["gestures"]["ok"]),
        "law9": law9,
    }
    matter_hash = _sha(_canonical({key: summary[key] for key in (
        "motor_hash", "gesture_hash", "memory_sha", "dialogue_sha", "identity_hash")}))
    return {"summary": summary, "matter_hash": matter_hash,
            "files": {"motor": _read(motor_path, "branche moteur"),
                      "gestures": _read(gesture_path, "branche gestes"),
                      "memory": memory_bytes,
                      **({"dialogue": dialogue_bytes} if dialogue_bytes else {})}}


def export_package(
    destination: str | Path,
    *,
    body: str,
    style: str = "ambre",
    matter: dict[str, Any] | None = None,
    tracking_path: str | Path | None = None,
) -> dict[str, Any]:
    spec = body_spec(body)
    table = load_table(body)
    matter = matter or matter_hashes()
    style_report = write_style(spec, style)
    paths = style_paths(body, style)
    body_glb = _read(paths["body"], "body.glb")
    decor_glb = _read(paths["decor"], "decor.glb")
    mapping_bytes = _read(paths["mapping"], "mapping.json")
    mapping = json.loads(mapping_bytes)
    table_bytes = _canonical(table)
    xml = spec.xml("flat")
    body_hash = _sha(_canonical({"xml": xml, "table_hash": table["hash"], "joints": len(spec.joints), "parts": len(spec.parts)}))
    style_hash = _sha(body_glb + decor_glb + mapping_bytes)
    tracking_bytes = _read(tracking_path, "tracking") if tracking_path else b""
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "created": datetime.now(timezone.utc).isoformat(),
        "identity": {"s40_suite": "8/8", "s40_holdout_sealed": "6/8", "s40_hash": S40_IDENTITY_HASH},
        "matter": {
            "summary": matter["summary"],
            "matter_hash": matter["matter_hash"],
            "files": {name: _b64(data) for name, data in sorted(matter["files"].items())},
        },
        "body": {
            "key": body,
            "label": spec.label,
            "xml": xml,
            "table_hash": table["hash"],
            "table_summary": table_summary(table),
            "table_zlib_b64": _b64(zlib.compress(table_bytes, 6)),
            "table_bytes": len(table_bytes),
            "body_hash": body_hash,
        },
        "style": {
            "key": style,
            "body_glb_b64": _b64(body_glb),
            "decor_glb_b64": _b64(decor_glb),
            "mapping": mapping,
            "mapping_sha": _sha(mapping_bytes),
            "style_hash": style_hash,
            "mapping_check": check_mapping(spec, mapping, read_glb_json(paths["body"])),
        },
        "tracking": ({"b64": _b64(tracking_bytes), "sha256": _sha(tracking_bytes), "bytes": len(tracking_bytes)}
                     if tracking_bytes else None),
        "rules": {"external_weights_bytes": 0, "system_prompt": False,
                  "body_is_a_parameter": True, "style_is_separate": True},
    }
    payload["manifest_hash"] = _sha(_canonical({key: value for key, value in payload.items() if key != "manifest_hash"}))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return {
        "schema": SCHEMA,
        "path": str(destination),
        "bytes": destination.stat().st_size,
        "manifest_hash": payload["manifest_hash"],
        "matter_hash": payload["matter"]["matter_hash"],
        "body_hash": body_hash,
        "style_hash": style_hash,
        "table_hash": table["hash"],
        "table_counts": payload["body"]["table_summary"]["counts"],
        "style_mapping_ok": payload["style"]["mapping_check"]["ok"],
        "identity": payload["identity"],
        "body": body,
        "style": style,
    }


class LoadedS46:
    def __init__(self, blob: dict[str, Any], directory: Path) -> None:
        self.blob = blob
        self.directory = directory
        self.summary = blob["matter"]["summary"]
        self.matter_hash = blob["matter"]["matter_hash"]
        for name, encoded in blob["matter"]["files"].items():
            filename = {"motor": "motor.pt", "gestures": "gestures.pt", "memory": "memoire.jsonl", "dialogue": "dialogues.jsonl"}[name]
            (directory / filename).write_bytes(base64.b64decode(encoded.encode("ascii"), validate=True))
        self.motor = MotorVisionBranch.load(directory / "motor.pt", strict=True)
        self.gestures = GestureBranch.load(directory / "gestures.pt", strict=True)
        memory_bytes = (directory / "memoire.jsonl").read_bytes()
        dialogue_path = directory / "dialogues.jsonl"
        dialogue_bytes = dialogue_path.read_bytes() if dialogue_path.exists() else b""
        self.memory_lines = len([line for line in memory_bytes.decode("utf-8").splitlines() if line.strip()])
        self.table = json.loads(zlib.decompress(base64.b64decode(blob["body"]["table_zlib_b64"].encode("ascii"))).decode("utf-8"))
        self.table_hash = self.table.get("hash")
        self.table_hash_ok = _sha(_canonical({key: value for key, value in self.table.items() if key != "hash"})) == self.table_hash
        self.body = blob["body"]
        self.style = blob["style"]
        self.model = mujoco.MjModel.from_xml_string(str(self.body["xml"]))
        spec_for_body = body_spec(self.body["key"])
        robot_bodies = {self.model.body(part.mujoco).id for part in spec_for_body.parts}
        robot_joints = sum(
            1 for index in range(int(self.model.njnt))
            if int(self.model.jnt_bodyid[index]) in robot_bodies
            and int(self.model.jnt_type[index]) != int(mujoco.mjtJoint.mjJNT_FREE)
        )
        self.body_compiled = {
            "bodies": len(robot_bodies),
            "joints": int(robot_joints),
            "actuators": int(self.model.nu),
        }
        self.body_glb = base64.b64decode(self.style["body_glb_b64"].encode("ascii"))
        self.decor_glb = base64.b64decode(self.style["decor_glb_b64"].encode("ascii"))
        self.mapping = dict(self.style["mapping"])
        spec = body_spec(self.body["key"])
        self.mapping_check = check_mapping(spec, self.mapping, read_glb_json_bytes(self.body_glb))
        self.law9 = {"motor": self.motor.validate_origins(), "gestures": self.gestures.validate_origins()}
        self.loaded_summary = {
            "motor_hash": self.motor.state_hash(),
            "gesture_hash": self.gestures.state_hash(),
            "memory_sha": _sha(memory_bytes),
            "dialogue_sha": _sha(dialogue_bytes) if dialogue_bytes else None,
            "identity_hash": S40_IDENTITY_HASH,
        }
        self.summary_matches = all(self.loaded_summary[key] == self.summary.get(key) for key in self.loaded_summary)
        self.recomputed_matter_hash = _sha(_canonical(self.loaded_summary))

    @property
    def present(self) -> bool:
        counts = self.table.get("counts", {})
        targets = self.table.get("targets", {})
        target_ok = all(int(counts.get(name, 0)) >= int(target) for name, target in targets.items() if name != "total")
        return bool(
            self.recomputed_matter_hash == self.matter_hash
            and self.summary_matches
            and self.law9["motor"]["ok"] and self.law9["gestures"]["ok"]
            and self.body_compiled["actuators"] == 20
            and self.body_compiled["joints"] == 20
            and self.body_compiled["bodies"] >= 14
            and self.table_hash == self.body["table_hash"]
            and self.table_hash_ok
            and target_ok
            and self.mapping_check["ok"]
            and self.body_glb[:4] == b"glTF" and self.decor_glb[:4] == b"glTF"
        )

    def report(self) -> dict[str, Any]:
        return {
            "schema": self.blob.get("schema"),
            "body": self.body["key"],
            "style": self.style["key"],
            "matter_hash": self.matter_hash,
            "recomputed_matter_hash": self.recomputed_matter_hash,
            "summary_matches": self.summary_matches,
            "table_hash_ok": self.table_hash_ok,
            "body_hash": self.body["body_hash"],
            "style_hash": self.style["style_hash"],
            "table_hash": self.table_hash,
            "table_counts": self.table.get("counts"),
            "body_compiled": self.body_compiled,
            "memory_events": self.memory_lines,
            "motor_hash": self.motor.state_hash(),
            "gesture_hash": self.gestures.state_hash(),
            "law9": self.law9,
            "mapping": self.mapping_check,
            "tracking": None if not self.blob.get("tracking") else {
                "bytes": self.blob["tracking"]["bytes"], "sha256": self.blob["tracking"]["sha256"]},
            "present": self.present,
        }

    def cleanup(self) -> None:
        import shutil

        shutil.rmtree(self.directory, ignore_errors=True)


def read_glb_json_bytes(data: bytes) -> dict[str, Any]:
    if data[:4] != b"glTF":
        raise ValueError("GLB invalide")
    length = int.from_bytes(data[12:16], "little")
    if int.from_bytes(data[16:20], "little") != 0x4E4F534A:
        raise ValueError("chunk JSON absent")
    return json.loads(data[20:20 + length].decode("utf-8").rstrip(" \x00"))


def load_package(path: str | Path, *, strict: bool = True) -> LoadedS46:
    raw = Path(path).read_bytes()
    blob = json.loads(raw.decode("utf-8"))
    if blob.get("schema") != SCHEMA:
        raise ValueError(f"schéma de paquet S46 inconnu : {blob.get('schema')!r}")
    declared = str(blob.get("manifest_hash", ""))
    actual = _sha(_canonical({key: value for key, value in blob.items() if key != "manifest_hash"}))
    if not declared or declared != actual:
        raise ValueError("hash de manifeste S46 invalide : un octet a changé")
    directory = Path(tempfile.mkdtemp(prefix="numenia-s46-package-"))
    try:
        loaded = LoadedS46(blob, directory)
        if strict and not loaded.present:
            raise ValueError("paquet S46 chargé mais matière, table, corps, style ou loi 9 invalide")
        return loaded
    except Exception:
        import shutil

        shutil.rmtree(directory, ignore_errors=True)
        raise
