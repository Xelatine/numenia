"""The local MJCF library — downloaded geometry, compiled and indexed.

This module does not invent a body.  It scans the files that were downloaded
from MuJoCo Menagerie and from NVIDIA's kitchen MJCF dataset, compiles each one
with the same MuJoCo compiler, and records what the file really contains:
bodies, joints, actuators, meshes, cameras, mass and extent.

No model weight is downloaded or loaded here.  A body is geometry; the motor
loop is local code.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import mujoco

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "data" / "lab" / "s46" / "library"
INDEX = LIBRARY / "library.json"
SOURCES = {
    "menagerie": {
        "url": "https://github.com/google-deepmind/mujoco_menagerie",
        "license": "licence par modèle dans menagerie/<modèle>/LICENSE",
    },
    "kitchen": {
        "url": "https://huggingface.co/datasets/nvidia/PhysicalAI-Robotics-Manipulation-Objects-Kitchen-MJCF",
        "license": "CC-BY-4.0",
    },
    "awesome": {
        "url": "https://github.com/robot-descriptions/awesome-robot-descriptions",
        "license": "liste de liens, voir le dépôt",
    },
}


def _actuator_name(model: mujoco.MjModel, index: int) -> str:
    name = model.actuator(index).name
    return name or f"actuator_{index}"


def _joint_name(model: mujoco.MjModel, index: int) -> str:
    name = model.joint(index).name
    return name or f"joint_{index}"


def inspect(path: Path, source: str) -> dict[str, Any]:
    row: dict[str, Any] = {
        "path": str(path.relative_to(LIBRARY)).replace("\\", "/"),
        "source": source,
        "name": path.stem,
        "parent": path.parent.name,
        "bytes": path.stat().st_size,
        "mtime_ns": path.stat().st_mtime_ns,
        "kind": "unknown",
        "compile_ok": False,
    }
    try:
        model = mujoco.MjModel.from_xml_path(str(path))
    except Exception as error:  # noqa: BLE001 - a failed compile is a published fact
        row["error"] = f"{type(error).__name__}: {error}"
        return row
    joints = [model.joint(index) for index in range(int(model.njnt))]
    row.update({
        "compile_ok": True,
        "nbody": int(model.nbody),
        "njnt": int(model.njnt),
        "nu": int(model.nu),
        "nq": int(model.nq),
        "nv": int(model.nv),
        "ncam": int(model.ncam),
        "nlight": int(model.nlight),
        "nmesh": int(model.nmesh),
        "ngeom": int(model.ngeom),
        "mass_kg": round(float(model.body_mass.sum()), 4),
        "extent": round(float(model.stat.extent), 4),
        "center": [round(float(value), 4) for value in model.stat.center],
        "timestep_s": round(float(model.opt.timestep), 6),
        "has_free": bool(any(model.jnt_type[index] == mujoco.mjtJoint.mjJNT_FREE for index in range(int(model.njnt)))),
        "joints": [_joint_name(model, index) for index in range(min(int(model.njnt), 40))],
        "actuators": [_actuator_name(model, index) for index in range(min(int(model.nu), 40))],
        "camera_names": [model.camera(index).name for index in range(min(int(model.ncam), 8))],
    })
    row["kind"] = "robot" if model.nu > 0 else ("world" if model.nbody > 3 else "object")
    row["scene"] = path.name.lower().startswith("scene")
    return row


def scan(*, sources: tuple[str, ...] | None = None, write: bool = True) -> dict[str, Any]:
    started = time.perf_counter()
    files: list[tuple[Path, str]] = []
    for source in (sources or tuple(SOURCES)):
        base = LIBRARY / source
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.xml")) + sorted(base.rglob("*.mjcf")):
            files.append((path, source))
    rows = []
    errors = []
    for index, (path, source) in enumerate(files, start=1):
        row = inspect(path, source)
        rows.append(row)
        if not row["compile_ok"]:
            errors.append({"path": row["path"], "error": row["error"]})
        if index % 100 == 0:
            print(f"scan {index}/{len(files)} · {round(time.perf_counter() - started, 1)} s", flush=True)
    by_parent: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row["compile_ok"] and row["nu"] > 0:
            by_parent.setdefault(row["parent"], []).append(row)
    best = []
    for parent, candidates in sorted(by_parent.items()):
        candidates.sort(key=lambda row: (row.get("name") == "scene", row.get("scene", False), row["nu"], row["nbody"], row["ncam"]), reverse=True)
        best.append(candidates[0])
    default = next((row for row in best if row["path"] == "menagerie/unitree_go2/scene.xml"),
                   next((row for row in best if "unitree_go2" in row["path"] and row.get("name") == "scene"),
                        next((row for row in best if "franka_emika_panda" in row["path"]), best[0] if best else None)))
    counts = {
        "files": len(rows),
        "compiled": sum(1 for row in rows if row["compile_ok"]),
        "failed": sum(1 for row in rows if not row["compile_ok"]),
        "robots": sum(1 for row in rows if row.get("kind") == "robot" and row["compile_ok"]),
        "worlds": sum(1 for row in rows if row.get("kind") == "world" and row["compile_ok"]),
        "objects": sum(1 for row in rows if row.get("kind") == "object" and row["compile_ok"]),
        "with_free": sum(1 for row in rows if row.get("has_free")),
        "with_actuators": sum(1 for row in rows if row.get("nu", 0) > 0),
        "sources": {source: sum(1 for row in rows if row["source"] == source) for source in SOURCES},
    }
    report = {
        "schema": "numenia.s46.mjcf-library/1",
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "wall_s": round(time.perf_counter() - started, 2),
        "sources": SOURCES,
        "counts": counts,
        "default": default["path"] if default else None,
        "best_by_model_dir": best,
        "errors": errors[:200],
        "rows": rows,
    }
    if write:
        INDEX.parent.mkdir(parents=True, exist_ok=True)
        INDEX.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def load_index() -> dict[str, Any]:
    if not INDEX.exists():
        return {"schema": "numenia.s46.mjcf-library/1", "rows": [], "counts": {}, "default": None,
                "errors": [], "sources": SOURCES}
    return json.loads(INDEX.read_text(encoding="utf-8"))


def resolve(path: str) -> Path:
    """Resolve one library path and refuse anything outside the library."""
    candidate = (LIBRARY / path).resolve()
    if LIBRARY.resolve() not in candidate.parents or candidate.suffix.lower() not in (".xml", ".mjcf"):
        raise ValueError(f"modèle hors bibliothèque : {path}")
    if not candidate.is_file():
        raise FileNotFoundError(path)
    return candidate


def neural_assets() -> list[dict[str, Any]]:
    """List policy files present in the downloaded repos; never load them."""
    rows = []
    for suffix in ("*.onnx", "*.pt", "*.pth", "*.safetensors", "*.npz"):
        for path in LIBRARY.rglob(suffix):
            rows.append({"path": str(path.relative_to(LIBRARY)).replace("\\", "/"),
                         "bytes": path.stat().st_size})
    return sorted(rows, key=lambda row: row["bytes"])


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("scan", "list", "neural"))
    parser.add_argument("--source", action="append", choices=tuple(SOURCES))
    args = parser.parse_args()
    if args.action == "scan":
        result = scan(sources=tuple(args.source) if args.source else None)
        print(json.dumps(result["counts"], ensure_ascii=False, indent=1))
        print("default", result["default"])
    elif args.action == "neural":
        print(json.dumps(neural_assets(), ensure_ascii=False, indent=1))
    else:
        index = load_index()
        print(json.dumps(index["counts"], ensure_ascii=False, indent=1))
