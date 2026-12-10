#!/usr/bin/env python3
"""C3: the portable package must survive open -> arene, hashes included.

The S44 test only crossed open/plaza.  S45 crosses into the 10x10 arena, the
scene the user asked for, with the S45 gesture branch and the S44 motor branch.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mycelia.salle.package import S40_IDENTITY_HASH, export_package, load_package, verify_roundtrip  # noqa: E402

OUT = ROOT / "data" / "lab" / "s45"
MOTOR = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"
GESTURES = ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt"
MEMORY = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
DIALOGUES = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"


def main() -> None:
    temporary = Path(tempfile.mkdtemp(prefix="s45-c3-"))
    package = temporary / "numenia-s45-open-to-arene.json"
    manifest = export_package(
        package,
        scene="open",
        motor_path=MOTOR,
        gesture_path=GESTURES,
        memory_path=MEMORY,
        dialogue_path=DIALOGUES,
    )
    source = load_package(package)
    source_hashes = {
        "motor": source.branch.state_hash(),
        "gestures": source.gestures.state_hash(),
        "memory": source.memory.digest(),
        "present": source.present,
    }
    source.cleanup()
    report = verify_roundtrip(package, target_scene="arene")
    loaded = load_package(package)
    checks = {
        "motor_hash": loaded.branch.state_hash() == source_hashes["motor"],
        "gesture_hash": loaded.gestures.state_hash() == source_hashes["gestures"],
        "memory": loaded.memory.digest() == source_hashes["memory"],
        "present": bool(loaded.present and source_hashes["present"]),
        "body_compiled": bool(loaded.body_compiled["matches"]),
        "identity_s40": manifest["identity"]["s40_hash"] == S40_IDENTITY_HASH,
        "target_arene": report.get("scenes", {}).get("arene") is not None or report.get("target_scene") == "arene",
    }
    payload = {
        "session": "S45",
        "judge": "paquet open -> arene : hashes moteur/gestes/mémoire identiques, corps compilé, identité S40, scène arene",
        "source_hashes": source_hashes,
        "loaded_hashes": {
            "motor": loaded.branch.state_hash(),
            "gestures": loaded.gestures.state_hash(),
            "memory": loaded.memory.digest(),
        },
        "identity_s40": manifest["identity"]["s40_hash"],
        "expected_identity": S40_IDENTITY_HASH,
        "report": report,
        "checks": checks,
        "ok": all(checks.values()),
    }
    loaded.cleanup()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tests" / "c3_arena.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=1, ensure_ascii=False))
    import shutil

    shutil.rmtree(temporary, ignore_errors=True)


if __name__ == "__main__":
    main()
