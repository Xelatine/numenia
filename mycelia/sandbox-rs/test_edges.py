"""Edge cases: force validation, force sequence and the manual arm entry."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.rust_engine import EXE, MUJOCO_BIN, RustSandbox  # noqa: E402

LIBRARY = ROOT / "data" / "lab" / "s46" / "library" / "menagerie"
GO2 = LIBRARY / "unitree_go2" / "scene.xml"
PANDA = LIBRARY / "franka_emika_panda" / "panda.xml"


def raw_force(payload: str) -> dict:
    env = os.environ.copy()
    env["PATH"] = str(MUJOCO_BIN) + os.pathsep + env.get("PATH", "")
    process = subprocess.Popen([str(EXE), "--serve"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               text=True, encoding="utf-8", env=env)
    assert process.stdin is not None and process.stdout is not None
    process.stdin.write(json.dumps({"cmd": "load", "path": str(GO2)}) + "\n")
    process.stdin.write(payload)
    process.stdin.close()
    process.stdout.readline()  # load reply
    reply = json.loads(process.stdout.readline())
    process.wait(timeout=5)
    return reply


def main() -> int:
    reply = raw_force(json.dumps({"cmd": "force", "force": []}) + "\n")
    assert reply["ok"] is False and "3 nombres" in reply["error"], reply

    with RustSandbox() as sandbox:
        sandbox.load(GO2)
        first = sandbox.force("base", (10.0, 0.0, 0.0), duration_s=1.0)
        second = sandbox.force("base", (20.0, 0.0, 0.0), duration_s=1.0)
        assert first["force"]["seq"] == 1, first["force"]
        assert second["force"]["seq"] == 2, second["force"]

    with RustSandbox() as sandbox:
        sandbox.load(PANDA)
        reply = sandbox.command("joint1", 0.25)
        assert reply["seq"] == 1, reply
        state = sandbox.state()
        assert state["mode"] == "manuel", state["mode"]
        assert state["provenance"]["channel"] == "entrée_nommée", state["provenance"]
        assert state["provenance"]["motors"][0]["id"] == "actuator1", state["provenance"]
        assert abs(state["motors"][0]["target"] - 0.25) < 1e-6, state["motors"][0]

    print("ok: force invalide refusée, seq=1/2, entrée manuelle Panda")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
