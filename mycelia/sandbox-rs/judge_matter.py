"""S46-B judges — measure the learned matter, never a hardcoded action.

Every run loads a checkpoint, sends its named motor targets to the Rust bridge
and records the real outcome.  The thresholds are read from
``data/lab/s46b/juges.json``; they were written before training.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.matter import load_policy  # noqa: E402
from mycelia.body.rust_engine import RustSandbox  # noqa: E402

LAB = ROOT / "data" / "lab" / "s46b"
POLICY_DIR = LAB / "policy"
GO2 = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "unitree_go2" / "scene.xml"
PANDA = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "franka_emika_panda" / "panda.xml"


def run_go2(policy, sandbox: RustSandbox, sentence: str, seconds: float) -> dict[str, Any]:
    policy.reset()
    policy.set_intent(sentence)
    sandbox.reset()
    obs = sandbox.observe()
    start = obs["body"]
    controls = int(round(seconds * 25.0))
    fallen = False
    min_height = 9.0
    last = obs
    for _ in range(controls):
        result = policy.act(obs, dt=0.04)
        sandbox.targets(result["named_inputs"], source=policy.state_hash, intent=result["intent"])
        obs = sandbox.step_obs(2)
        last = obs
        min_height = min(min_height, float(obs["body"]["height"]))
        if obs.get("fallen"):
            fallen = True
            break
    body = last["body"]
    yaw = float(body["yaw_deg"]) - float(start["yaw_deg"])
    while yaw > 180.0:
        yaw -= 360.0
    while yaw < -180.0:
        yaw += 360.0
    x0, y0 = float(start["x"]), float(start["y"])
    yaw0 = math.radians(float(start["yaw_deg"]))
    distance = (float(body["x"]) - x0) * math.cos(yaw0) + (float(body["y"]) - y0) * math.sin(yaw0)
    return {"sentence": sentence, "seconds": seconds, "distance_m": round(distance, 4),
            "yaw_change_deg": round(yaw, 3), "fallen": fallen,
            "min_height_m": round(min_height, 4), "steps": int(last["steps"]),
            "provenance_seq": (last.get("provenance") or {}).get("seq"),
            "policy_hash": policy.state_hash}


def judge_go2(path: Path, sentences: list[tuple[str, str, float]], thresholds: dict[str, Any]) -> dict[str, Any]:
    policy = load_policy(path)
    rows = []
    with RustSandbox() as sandbox:
        sandbox.load(GO2)
        for name, sentence, seconds in sentences:
            row = run_go2(policy, sandbox, sentence, seconds)
            row["judge"] = name
            if name == "stand":
                row["passed"] = bool(not row["fallen"])
            elif name == "forward":
                row["passed"] = bool(not row["fallen"] and row["distance_m"] >= thresholds["forward_m"])
            elif name == "back":
                row["passed"] = bool(not row["fallen"] and row["distance_m"] <= -thresholds["back_m"])
            elif name == "turn_left":
                row["passed"] = bool(not row["fallen"] and row["yaw_change_deg"] >= thresholds["turn_deg"])
            elif name == "turn_right":
                row["passed"] = bool(not row["fallen"] and row["yaw_change_deg"] <= -thresholds["turn_deg"])
            rows.append(row)
    return {"policy": str(path.name), "rows": rows,
            "passed": sum(1 for row in rows if row["passed"]), "total": len(rows)}


def judge_panda(path: Path, targets: list[list[float]], seconds: float = 2.5) -> dict[str, Any]:
    policy = load_policy(path)
    model = mujoco.MjModel.from_xml_path(str(PANDA))
    data = mujoco.MjData(model)
    rows = []
    with RustSandbox() as sandbox:
        sandbox.load(PANDA)
        for target in targets:
            policy.reset()
            policy.set_intent("atteins", target=target)
            sandbox.reset()
            obs = sandbox.observe()
            best = 9.0
            controls = int(round(seconds * 25.0))
            tip = None
            for _ in range(controls):
                qpos = np.asarray(obs.get("qpos", []), dtype=np.float64)
                if qpos.size == data.qpos.size:
                    data.qpos[:] = qpos
                    mujoco.mj_forward(model, data)
                tip = np.asarray(data.body("hand").xpos, dtype=np.float64)
                result = policy.act(obs, tip=tip, dt=0.04)
                sandbox.targets(result["named_inputs"], source=policy.state_hash, intent=result["intent"])
                obs = sandbox.step_obs(2)
                qpos = np.asarray(obs.get("qpos", []), dtype=np.float64)
                if qpos.size == data.qpos.size:
                    data.qpos[:] = qpos
                    mujoco.mj_forward(model, data)
                tip = np.asarray(data.body("hand").xpos, dtype=np.float64)
                best = min(best, float(np.linalg.norm(np.asarray(target) - tip)))
            rows.append({"target": target, "error_m": round(best, 5),
                         "final_m": [round(float(value), 4) for value in tip],
                         "passed": bool(best <= 0.05), "seconds": seconds,
                         "provenance_seq": (obs.get("provenance") or {}).get("seq")})
    return {"policy": str(path.name), "rows": rows,
            "passed": sum(1 for row in rows if row["passed"]), "total": len(rows)}


def main() -> int:
    judges = json.loads((LAB / "juges.json").read_text(encoding="utf-8"))
    thresholds = {"forward_m": 1.0, "back_m": 0.5, "turn_deg": 35.0}
    started = time.perf_counter()
    report: dict[str, Any] = {"session": "S46-B", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                             "judges": judges, "checkpoints": {}}
    scenarios = [("stand", "tiens-toi", 4.0), ("forward", "avance", 5.0),
                 ("back", "recule", 5.0), ("turn_left", "gauche", 4.0),
                 ("turn_right", "droite", 4.0)]
    for filename in ("go2_locotion.json", "go2_virage.json", "go2_arriere.json"):
        path = POLICY_DIR / filename
        if not path.exists():
            report["checkpoints"][filename] = {"present": False}
            continue
        report["checkpoints"][filename] = judge_go2(path, scenarios, thresholds)
        print(filename, report["checkpoints"][filename]["passed"], "/", report["checkpoints"][filename]["total"], flush=True)
    panda_path = POLICY_DIR / "panda_reach.json"
    if panda_path.exists():
        report["checkpoints"]["panda_reach.json"] = judge_panda(panda_path, judges["bras"]["targets"])
        print("panda", report["checkpoints"]["panda_reach.json"]["passed"], "/",
              report["checkpoints"]["panda_reach.json"]["total"], flush=True)
    report["wall_seconds"] = round(time.perf_counter() - started, 3)
    (LAB / "tests").mkdir(parents=True, exist_ok=True)
    (LAB / "tests" / "judges.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
