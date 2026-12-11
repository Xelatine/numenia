"""Client for the Rust sandbox engine — one JSON line per request.

The engine is a bridge: it loads a MJCF, steps MuJoCo, applies a force and
clamps named motor inputs to physical limits.  It composes no movement.  Every
motor value comes from the caller as a named entry ``[moteur, id, valeur]``.
The matter decides; this module only transmits.

Start it through this class, or run the executable with ``--serve`` and write
JSON lines yourself::

    python -c "from mycelia.body.rust_engine import RustSandbox; s = RustSandbox(); s.load(path); s.step(1000); print(s.state())"
"""

from __future__ import annotations

import atexit
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]  # G:/mycelia
CRATE = ROOT / "mycelia" / "sandbox-rs"
EXE = CRATE / "target" / "release" / ("mycelia-sandbox.exe" if os.name == "nt" else "mycelia-sandbox")
MUJOCO_BIN = CRATE / ".mujoco" / "mujoco-3.17.0" / "bin"


class RustSandboxError(RuntimeError):
    pass


class RustSandbox:
    """A small process wrapper around ``mycelia-sandbox --serve``."""

    def __init__(self, *, executable: Path | None = None) -> None:
        exe = Path(executable) if executable else EXE
        if not exe.exists():
            raise RustSandboxError(
                f"binaire Rust absent : {exe}\n"
                "Construis-le : cd mycelia/sandbox-rs && cargo build --release"
            )
        env = os.environ.copy()
        if MUJOCO_BIN.exists():
            env["PATH"] = str(MUJOCO_BIN) + os.pathsep + env.get("PATH", "")
        self._process = subprocess.Popen(
            [str(exe), "--serve"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )
        atexit.register(self.close)

    def _call(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._process.stdin is None or self._process.stdout is None:
            raise RustSandboxError("le moteur Rust n'est pas démarré")
        self._process.stdin.write(json.dumps(payload) + "\n")
        self._process.stdin.flush()
        line = self._process.stdout.readline()
        if not line:
            error = self._process.stderr.read() if self._process.stderr else ""
            raise RustSandboxError(f"moteur Rust arrêté : {error[-800:]}")
        reply = json.loads(line)
        if not reply.get("ok", False):
            raise RustSandboxError(str(reply.get("error", "erreur inconnue")))
        return reply

    def load(self, path: str | Path) -> dict[str, Any]:
        return self._call({"cmd": "load", "path": str(Path(path).resolve())})

    def reset(self) -> dict[str, Any]:
        return self._call({"cmd": "reset"})

    def step(self, count: int = 1) -> dict[str, Any]:
        return self._call({"cmd": "step", "n": max(0, int(count))})

    def observe(self) -> dict[str, Any]:
        """Compact observation: body pose, joint positions, control and provenance."""
        return self._call({"cmd": "observe"})

    def step_obs(self, count: int = 1) -> dict[str, Any]:
        """Step and return the compact observation, without the full state."""
        return self._call({"cmd": "step_obs", "n": max(0, int(count))})

    def state(self) -> dict[str, Any]:
        return self._call({"cmd": "state"})

    def targets(self, motors: list[dict[str, Any]] | tuple, *, source: str = "", intent: str = "") -> dict[str, Any]:
        """Send named motor entries ``[{"id": name, "value": v}, ...]``.

        The engine resolves each id, clamps the value to the joint's physical
        range and records the accepted chain.  It does not invent a value.
        """
        entries = []
        for motor in motors:
            if isinstance(motor, dict):
                entries.append({"id": motor.get("id"), "value": float(motor.get("value", 0.0))})
            else:
                entries.append({"id": motor[0], "value": float(motor[1])})
        return self._call({
            "cmd": "targets", "motors": entries,
            "source": str(source), "intent": str(intent),
        })

    def force(self, body: str = "", force: list[float] | tuple[float, float, float] = (0.0, 0.0, 0.0),
              torque: list[float] | tuple[float, float, float] | None = None,
              duration_s: float = 0.5) -> dict[str, Any]:
        return self._call({
            "cmd": "force", "body": body, "force": list(force),
            "torque": list(torque or (0.0, 0.0, 0.0)), "duration_s": float(duration_s),
        })

    def command(self, actuator: int | str, value: float) -> dict[str, Any]:
        """One manual named input, for the operator's motor field."""
        return self._call({"cmd": "command", "actuator": actuator, "value": float(value)})

    def clear_force(self) -> dict[str, Any]:
        return self._call({"cmd": "clear_force"})

    def estop(self) -> dict[str, Any]:
        """Safety guard: freeze every target at the measured pose."""
        return self._call({"cmd": "estop"})

    def bench(self, count: int = 10_000) -> dict[str, Any]:
        return self._call({"cmd": "bench", "n": max(1, int(count))})

    def close(self) -> None:
        if self._process.poll() is not None:
            return
        try:
            self._call({"cmd": "close"})
        except (RustSandboxError, OSError):
            pass
        finally:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()

    def __enter__(self) -> "RustSandbox":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python -m mycelia.body.rust_engine MODEL.xml [steps]")
        raise SystemExit(2)
    with RustSandbox() as sandbox:
        sandbox.load(sys.argv[1])
        steps = int(sys.argv[2]) if len(sys.argv) > 2 else 500
        state = sandbox.step(steps)
        print(json.dumps({
            "engine": state["engine"], "steps": state["steps"], "time_s": round(state["time_s"], 3),
            "body": state["body"], "fallen": state["fallen"], "mode": state["mode"],
            "provenance": state.get("provenance"),
        }, ensure_ascii=False, indent=2))
