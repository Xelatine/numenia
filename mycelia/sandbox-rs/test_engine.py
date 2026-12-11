"""Smoke test for the Rust bridge on the Go2 scene (no renderer)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.rust_engine import RustSandbox, RustSandboxError  # noqa: E402

SCENE = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "unitree_go2" / "scene.xml"


def main() -> int:
    with RustSandbox() as sandbox:
        state = sandbox.load(SCENE)
        assert state["engine"] == "rust", state
        assert state["mode"] == "idle", state["mode"]
        assert len(state["motors"]) == 12, state["motors"]
        assert "gait" not in state, "le pont expose encore une démarche"
        assert state["provenance"] is None, state["provenance"]

        obs = sandbox.observe()
        home = [{"id": motor["name"], "value": motor["target"]} for motor in obs["motors"]]
        ack = sandbox.targets(home, source="test", intent="debout")
        assert ack["seq"] == 1 and ack["provenance"]["count"] == 12, ack
        assert ack["provenance"]["channel"] == "entrées_nommées", ack["provenance"]
        state = sandbox.step(250)
        assert not state["fallen"], state["body"]
        assert state["mode"] == "matière", state["mode"]
        assert state["provenance"]["source"] == "test", state["provenance"]

        # A value outside the physical range is clipped and reported.
        ack = sandbox.targets([{"id": "FL_hip", "value": 99.0}], source="test", intent="clamp")
        assert abs(ack["targets"][0]) < 3.15, ack["targets"][0]
        assert ack["targets"][0] == ack["provenance"]["motors"][0]["value"], ack

        # The old action channels must be gone, not silently emulated.
        for command in ({"cmd": "trot", "direction": 1.0}, {"cmd": "mode", "mode": "trot"},
                        {"cmd": "instruct", "text": "avance"}, {"cmd": "command", "actuator": "FL_hip", "value": 0.5}):
            try:
                sandbox._call(command)
            except RustSandboxError as error:
                assert "commande inconnue" in str(error), str(error)
            else:
                raise AssertionError(f"canal supprimé encore accepté : {command}")

        state = sandbox.estop()
        assert state["safety"]["estop"] is True, state["safety"]
        assert state["mode"] == "sécurité", state["mode"]

        state = sandbox.reset()
        assert state["mode"] == "idle" and state["steps"] == 0, state
        assert state["provenance"] is None, state["provenance"]

        state = sandbox.step(100)
        assert abs(state["body"]["x"]) < 0.5, state["body"]

        bench = sandbox.bench(1000)
        print(f"ok: {bench['steps']} pas en {bench['seconds']:.3f} s "
              f"({bench['ms_per_step']:.3f} ms/pas), x={state['body']['x']:.2f}, "
              f"provenance seq={ack['seq']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
