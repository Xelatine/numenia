"""Edge cases: force validation, force sequence and the manual arm entry."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.matter import load_policy  # noqa: E402
from mycelia.body.rust_engine import EXE, MUJOCO_BIN, RustSandbox, RustSandboxError  # noqa: E402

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
        assert not hasattr(sandbox, "command"), "écriture manuelle encore exposée"
        try:
            sandbox._call({"cmd": "command", "actuator": "joint1", "value": 0.25})
        except RustSandboxError as error:
            assert "commande inconnue" in str(error), str(error)
        else:
            raise AssertionError("commande manuelle encore acceptée")

    policy = load_policy(ROOT / "data" / "lab" / "s46b" / "policy" / "panda_reach.json")
    policy.set_intent("atteins", target=[0.55, 0.15, 0.52])
    assert policy.intent == "reach" and policy.target is not None
    policy.set_intent("tiens-toi")
    assert policy.intent == "stand", policy.intent
    assert policy.target is None, "la cible du bras n'a pas été vidée par l'arrêt"

    print("ok: force invalide refusée, seq=1/2, commande manuelle refusée, arrêt du bras")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
