"""Integration test: /library session with the learned matter and Rust physics."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

os.environ["MYCELIA_RUST_LIBRARY"] = "1"

from mycelia.body.generic import GenericSession  # noqa: E402

SCENE = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "unitree_go2" / "scene.xml"


def wait(session: GenericSession, seconds: float = 2.5) -> dict:
    end = time.perf_counter() + seconds
    last = session.state()
    while time.perf_counter() < end:
        time.sleep(0.05)
        last = session.state()
    return last


def main() -> int:
    session = GenericSession()
    try:
        initial = session.load(str(SCENE))
        assert initial["engine"] == "rust", initial
        assert initial["matter"]["present"] is True, initial.get("matter_error")
        assert initial["matter"]["law9"]["coverage"] == 1.0, initial["matter"]["law9"]
        state = wait(session, 2.0)
        assert state["ok"], state
        assert state["engine"] == "rust", state
        assert state["frame_jpeg_b64"], "pas d'image"
        compact = session.state(include_frame=False)
        assert "frame_jpeg_b64" not in compact, "l'image voyage encore dans l'état compact"
        frame_seq, frame = session.frame()
        assert frame_seq > 0 and frame and frame[:3] == b"\xff\xd8\xff", (frame_seq, frame[:3] if frame else None)
        assert not state["fallen"], state["body"]
        assert state["matter"]["policy_hash"], state["matter"]

        start_seq = state["frame_seq"]
        start = time.perf_counter()
        state = wait(session, 1.5)
        fps = (state["frame_seq"] - start_seq) / (time.perf_counter() - start)
        assert fps > 15.0, f"page trop lente : {fps:.1f} images/s"

        camera = session.camera(azimuth=205.0)
        assert abs(float(camera["azimuth"]) - 205.0) < 0.1, camera
        camera = session.camera(reset=True)
        assert abs(float(camera["azimuth"]) - 135.0) < 0.1, camera
        camera = session.camera(follow=False, distance=3.0)
        assert camera["follow"] is False, camera
        camera = session.camera(reset=True)
        assert camera["follow"] is True, camera

        session.force("base", [10.0, 0.0, 0.0], [0.0, 0.0, 0.0], 2.0)
        state = wait(session, 0.2)
        assert state["force"] and state["force"]["force"][0] == 10.0, state["force"]
        session.clear_force()
        state = wait(session, 0.2)
        assert state["force"] is None, state["force"]

        before = session.state()
        result = session.instruct("avance")
        assert result["understood"] is True, result
        assert result["action"] == "intent", result
        state = wait(session, 5.0)
        assert state["mode"] == "matière", state["mode"]
        assert state["matter"]["intent"] == "forward", state["matter"]
        assert state["body"]["x"] - before["body"]["x"] > 0.25, (before["body"], state["body"])
        provenance = state["matter"]["last_provenance"]
        assert len(provenance["named_inputs"]) == 12, provenance
        assert provenance["policy_hash"] == state["matter"]["policy_hash"], provenance
        assert state["rust_provenance"]["source"] == provenance["policy_hash"], state["rust_provenance"]
        assert state["rust_provenance"]["channel"] == "entrées_nommées", state["rust_provenance"]

        result = session.instruct("tourne à gauche")
        assert result["understood"] is True, result
        state = wait(session, 2.0)
        assert state["matter"]["intent"] == "left", state["matter"]

        session.reset()
        state = wait(session, 1.0)
        assert state["mode"] == "matière", state["mode"]
        assert state["matter"]["intent"] == "stand", state["matter"]

        result = session.instruct("saute")
        assert result["understood"] is False, result
        assert "macro" in result["message"], result["message"]

        print(f"ok: moteur={state['engine']} {fps:.1f} fps x={state['body']['x']:.2f} "
              f"politique={state['matter']['policy_hash'][:12]}… image={len(state.get('frame_jpeg_b64', ''))} octets")
    finally:
        session.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
