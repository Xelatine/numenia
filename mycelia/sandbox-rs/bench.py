"""Compare the Rust headless loop with the Python GenericBody loop.

Both engines receive the same Go2 scene, the same keyframe and the same
number of 20 ms control steps.  Rendering is excluded on both sides.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.generic import GenericBody  # noqa: E402
from mycelia.body.rust_engine import RustSandbox  # noqa: E402

SCENE = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "unitree_go2" / "scene.xml"
STEPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000


def python_bench() -> float:
    body = GenericBody(SCENE)
    body.step()  # warm-up
    start = time.perf_counter()
    for _ in range(STEPS):
        body.step()
    return time.perf_counter() - start


def rust_bench() -> float:
    with RustSandbox() as sandbox:
        sandbox.load(SCENE)
        sandbox.step(10)  # warm-up
        start = time.perf_counter()
        sandbox.step(STEPS)
        return time.perf_counter() - start


if __name__ == "__main__":
    py = python_bench()
    rust = rust_bench()
    print(f"steps={STEPS}")
    print(f"python: {py:.3f} s  ({py * 1000 / STEPS:.3f} ms/step)")
    print(f"rust:   {rust:.3f} s  ({rust * 1000 / STEPS:.3f} ms/step)")
    print(f"speedup: {py / rust:.1f}x")
