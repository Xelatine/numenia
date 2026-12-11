"""S46-B — the proof that the matter decides.

T1  the bridge source contains no prepared motor sequence;
T2  ablating the motor weights degrades the behaviour;
T3  every movement traces weights -> features -> named inputs -> motor values;
T4  two bodies (Go2 and Panda) carry a competence learned from scratch.

The suite also writes R1..R6 to ``data/lab/s46b/tests/suite.json``.
Nothing is a fake green: a failed judge stays in the report.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import re
import sys
import tempfile
import time
import tokenize
from pathlib import Path
from typing import Any

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from mycelia.body.matter import (  # noqa: E402
    MatterPolicy, build_payload, forward, load_policy, policy_for_model,
)
from mycelia.body.rust_engine import RustSandbox  # noqa: E402
from mycelia.salle.package import S40_IDENTITY_HASH  # noqa: E402

LAB = ROOT / "data" / "lab" / "s46b"
POLICY = LAB / "policy"
TESTS = LAB / "tests"
GO2 = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "unitree_go2" / "scene.xml"
PANDA = ROOT / "data" / "lab" / "s46" / "library" / "menagerie" / "franka_emika_panda" / "panda.xml"
REPORT: dict[str, Any] = {"session": "S46-B", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tests": {}}


def _wrap(value: float) -> float:
    while value > 180.0:
        value -= 360.0
    while value < -180.0:
        value += 360.0
    return value


def run_go2(policy, sandbox: RustSandbox, sentence: str, seconds: float,
            log: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    policy.reset()
    policy.set_intent(sentence)
    sandbox.reset()
    obs = sandbox.observe()
    start = obs["body"]
    controls = int(round(seconds * 25.0))
    fallen = False
    last = obs
    for _ in range(controls):
        result = policy.act(obs, dt=0.04)
        assert result.get("ok"), result
        if log is not None:
            log.append({
                "features": result["features"],
                "features_hash": result["features_hash"],
                "named_inputs": result["named_inputs"],
                "policy_hash": result["policy_hash"],
                "intent": result["intent"],
            })
        ack = sandbox.targets(result["named_inputs"], source=result["policy_hash"], intent=result["intent"])
        assert ack["provenance"]["source"] == result["policy_hash"], ack["provenance"]
        obs = sandbox.step_obs(2)
        last = obs
        if obs.get("fallen"):
            fallen = True
            break
    body = last["body"]
    distance = (float(body["x"]) - float(start["x"])) * math.cos(math.radians(float(start["yaw_deg"]))) + \
               (float(body["y"]) - float(start["y"])) * math.sin(math.radians(float(start["yaw_deg"])))
    return {"sentence": sentence, "seconds": seconds, "distance_m": round(distance, 4),
            "yaw_change_deg": round(_wrap(float(body["yaw_deg"]) - float(start["yaw_deg"])), 3),
            "fallen": fallen, "min_height_m": round(min(float(obs["body"]["height"]), 9.0), 4),
            "policy_hash": getattr(policy, "state_hash", None),
            "provenance": last.get("provenance")}


# ---------------------------------------------------------------------- T1
def t1_source_audit() -> dict[str, Any]:
    rust = (ROOT / "mycelia" / "sandbox-rs" / "src" / "main.rs").read_text(encoding="utf-8")
    rust = re.sub(r"/\*.*?\*/", "", rust, flags=re.S)
    rust = re.sub(r"//[^\n]*", "", rust)
    forbidden_rust = ("TROT_", "set_trot", "gait", "instruct", "jump", "salute", "pousser")
    hits_rust = [word for word in forbidden_rust if re.search(rf"\b{re.escape(word)}", rust)]

    def names(path: Path) -> set[str]:
        found = set()
        source = path.read_text(encoding="utf-8")
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.NAME:
                found.add(token.string)
        return found

    bridge = names(ROOT / "mycelia" / "body" / "generic.py")
    forbidden_python = {"TROT_A", "TROT_B", "TROT_FREQ", "LEG_PHASE", "LEG_ORDER",
                        "set_trot", "_trot_target", "_gait_force", "_arm_pose", "_instruct_force"}
    hits_bridge = sorted(bridge & forbidden_python)
    html = (ROOT / "mycelia" / "body" / "library.html").read_text(encoding="utf-8")
    forbidden_html = ("/library/command", "data-quick", "sendMotor", 'data-mode="manual"')
    hits_html = [word for word in forbidden_html if word in html]
    return {"ok": not hits_rust and not hits_bridge and not hits_html, "rust_hits": hits_rust,
            "bridge_hits": hits_bridge, "html_hits": hits_html,
            "checked": ["src/main.rs", "body/generic.py", "body/library.html"]}


# ---------------------------------------------------------------------- T2
def _rebuild(payload: dict[str, Any], params: np.ndarray, name: str) -> MatterPolicy:
    duplicated = copy.deepcopy(payload)
    duplicated["parameters"] = [float(value) for value in params]
    duplicated["name"] = name
    rebuilt = build_payload(str(duplicated["kind"]), params, duplicated["motors"],
                            name=name, training=duplicated.get("training") or {"sessions": "S46-B"})
    return MatterPolicy(rebuilt, Path(tempfile.gettempdir()) / f"{name}.json")


def t2_ablation() -> dict[str, Any]:
    payload = json.loads((POLICY / "go2_avant.json").read_text(encoding="utf-8"))
    healthy = MatterPolicy(payload, POLICY / "go2_avant.json")
    with RustSandbox() as sandbox:
        sandbox.load(GO2)
        base = run_go2(healthy, sandbox, "avance", 5.0)
        params = np.asarray(payload["parameters"], dtype=np.float64).copy()
        motors = payload["motors"]
        thigh_rows = [index for index, motor in enumerate(motors) if "thigh" in str(motor["name"]).lower()]
        weights, bias, scale, clock = params[:144].reshape(12, 12), params[144:156], params[156:168], params[168]
        for row in thigh_rows:
            weights[row, :] = 0.0
            bias[row] = 0.0
        ablated = _rebuild(payload, np.concatenate([weights.reshape(-1), bias, scale, [clock]]), "go2_ablation")
        cut = run_go2(ablated, sandbox, "avance", 5.0)
        rng = np.random.default_rng(46099)
        noisy = _rebuild(payload, params + rng.normal(0.0, 0.35, params.size), "go2_bruit")
        noise = run_go2(noisy, sandbox, "avance", 5.0)
    degraded = bool(cut["fallen"] or cut["distance_m"] < max(0.4, base["distance_m"] * 0.55))
    noisy_degraded = bool(noise["fallen"] or noise["distance_m"] < base["distance_m"])
    return {"ok": bool(base["distance_m"] >= 1.0 and degraded),
            "baseline_m": base["distance_m"], "thigh_cut_m": cut["distance_m"],
            "thigh_cut_fallen": cut["fallen"], "noise_m": noise["distance_m"],
            "thigh_rows": thigh_rows, "degraded": degraded, "noisy_degraded": noisy_degraded}


# ---------------------------------------------------------------------- T3
def t3_provenance() -> dict[str, Any]:
    policy = policy_for_model(GO2)
    assert policy is not None
    with RustSandbox() as sandbox:
        sandbox.load(GO2)
        log: list[dict[str, Any]] = []
        row = run_go2(policy, sandbox, "avance", 0.6, log=log)
    checked = 0
    for sample in log:
        head = getattr(policy, "active", policy)
        offsets, _ = forward(head.kind, head.params, np.asarray(sample["features"], dtype=np.float64))
        homes = np.asarray([motor.home for motor in head.motors])
        lows = np.asarray([motor.low for motor in head.motors])
        highs = np.asarray([motor.high for motor in head.motors])
        expected = np.clip(homes + offsets, lows, highs)
        actual = np.asarray([entry["value"] for entry in sample["named_inputs"]])
        if not np.allclose(expected, actual, atol=1e-6):
            raise AssertionError("la chaîne poids -> entrées nommées ne se recompose pas")
        checked += 1
    TESTS.mkdir(parents=True, exist_ok=True)
    with (TESTS / "provenance.jsonl").open("w", encoding="utf-8") as handle:
        for sample in log:
            handle.write(json.dumps({"weights_hash": policy.state_hash, **sample}, ensure_ascii=False) + "\n")
    return {"ok": checked >= 5, "samples": checked, "row": row,
            "journal": "data/lab/s46b/tests/provenance.jsonl"}


# ---------------------------------------------------------------------- T4
def judge_ensemble() -> dict[str, Any]:
    policy = policy_for_model(GO2)
    assert policy is not None
    cases = [("stand", "tiens-toi", 4.0), ("forward", "avance", 5.0), ("back", "recule", 5.0),
             ("turn_left", "gauche", 4.0), ("turn_right", "droite", 4.0)]
    rows = []
    with RustSandbox() as sandbox:
        sandbox.load(GO2)
        for name, sentence, seconds in cases:
            row = run_go2(policy, sandbox, sentence, seconds)
            if name == "stand":
                row["passed"] = not row["fallen"]
            elif name == "forward":
                row["passed"] = bool(not row["fallen"] and row["distance_m"] >= 1.0)
            elif name == "back":
                row["passed"] = bool(not row["fallen"] and row["distance_m"] <= -0.5)
            elif name == "turn_left":
                row["passed"] = bool(not row["fallen"] and row["yaw_change_deg"] >= 35.0)
            else:
                row["passed"] = bool(not row["fallen"] and row["yaw_change_deg"] <= -35.0)
            row["judge"] = name
            rows.append(row)
    return {"rows": rows, "passed": sum(1 for row in rows if row["passed"]), "total": len(rows)}


def judge_panda() -> dict[str, Any]:
    policy = load_policy(POLICY / "panda_reach.json")
    targets = json.loads((LAB / "juges.json").read_text(encoding="utf-8"))["bras"]["targets"]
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
            tip = None
            for _ in range(63):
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
            rows.append({"target": target, "error_m": round(best, 5), "passed": bool(best <= 0.05)})
    return {"rows": rows, "passed": sum(1 for row in rows if row["passed"]), "total": len(rows)}


# ---------------------------------------------------------------------- R1..R6
def r1_identity() -> dict[str, Any]:
    general = json.loads((ROOT / "data" / "lab" / "s40" / "core" / "identity_eval_general.json").read_text(encoding="utf-8"))
    holdout = json.loads((ROOT / "data" / "lab" / "s40" / "core" / "identity_holdout_result.json").read_text(encoding="utf-8"))
    seal = json.loads((ROOT / "data" / "lab" / "s40" / "core" / "holdout_seal.json").read_text(encoding="utf-8"))
    holdout_path = ROOT / seal["path"]
    seal_ok = hashlib.sha256(holdout_path.read_bytes()).hexdigest() == seal["sha256"]
    return {"ok": bool(general["passed"] == 8 and holdout["passed"] == 6 and seal_ok),
            "restitution": f"{general['passed']}/{general['questions']}",
            "holdout": f"{holdout['passed']}/{holdout['questions']}",
            "holdout_seal_ok": seal_ok, "identity_hash": S40_IDENTITY_HASH}


def r2_audit() -> dict[str, Any]:
    audit = json.loads((LAB / "audit_actions.json").read_text(encoding="utf-8"))
    actions = audit["actions"]
    return {"ok": all(row.get("removed") for row in actions) and len(actions) >= 10,
            "removed": len(actions), "actions": [row["id"] for row in actions],
            "outside_perimeter": [row["id"] for row in audit.get("outside_perimeter", [])]}


def r3_skills(go2: dict[str, Any], panda: dict[str, Any]) -> dict[str, Any]:
    by_name = {row["judge"]: row for row in go2["rows"]}
    passed = go2["passed"] + panda["passed"]
    total = go2["total"] + panda["total"]
    essential = by_name["forward"]["passed"] and panda["passed"] >= 1
    not_relearned = ["saut", "poussee", "danse", "salut"]
    return {"ok": bool(essential), "status": "partiel", "passed": passed, "total": total,
            "not_relearned": not_relearned,
            "scope": "8 compétences entraînées ; les 4 anciennes actions restantes sont supprimées, pas revendiquées",
            "go2": {name: {"passed": row["passed"], "detail": {
                "distance_m": row.get("distance_m"), "yaw_deg": row.get("yaw_change_deg"),
                "fallen": row.get("fallen")}}
                for name, row in by_name.items()},
            "bras": {"passed": panda["passed"], "total": panda["total"]}}


def r6_law9() -> dict[str, Any]:
    files = ["go2_debout.json", "go2_avant.json", "go2_virage.json", "go2_arriere.json", "panda_reach.json"]
    rows = []
    for filename in files:
        path = POLICY / filename
        policy = load_policy(path)
        rows.append({"file": filename, "hash": policy.state_hash,
                     "parameters": int(policy.params.size),
                     "origins": len(policy.origins),
                     "coverage": policy.law9["coverage"],
                     "reload_ok": load_policy(path).state_hash == policy.state_hash})
    payload = json.loads((POLICY / "go2_avant.json").read_text(encoding="utf-8"))
    broken = copy.deepcopy(payload)
    broken["parameters"][0] = float(broken["parameters"][0]) + 0.01
    temporary = Path(tempfile.gettempdir()) / "s46b_tampered.json"
    temporary.write_text(json.dumps(broken), encoding="utf-8")
    try:
        load_policy(temporary)
        strict = False
    except ValueError:
        strict = True
    finally:
        temporary.unlink(missing_ok=True)
    return {"ok": all(row["coverage"] == 1.0 and row["origins"] == row["parameters"] and row["reload_ok"] for row in rows) and strict,
            "strict_reload_refused": strict, "rows": rows}


def main() -> int:
    started = time.perf_counter()
    results: dict[str, Any] = {}
    for name, function in (("T1", t1_source_audit), ("T2", t2_ablation), ("T3", t3_provenance)):
        begin = time.perf_counter()
        try:
            result = function()
        except Exception as error:  # noqa: BLE001 - a failed proof is a result
            result = {"ok": False, "error": f"{type(error).__name__}: {error}"}
        result["seconds"] = round(time.perf_counter() - begin, 3)
        results[name] = result
        print(name, "vert" if result["ok"] else "ÉCHEC", result.get("error", ""), flush=True)
    begin = time.perf_counter()
    go2 = judge_ensemble()
    panda = judge_panda()
    results["T4"] = {"ok": bool(go2["passed"] >= 3 and panda["passed"] >= 1),
                     "go2": go2, "panda": panda, "seconds": round(time.perf_counter() - begin, 3)}
    print("T4", "vert" if results["T4"]["ok"] else "ÉCHEC", f"Go2 {go2['passed']}/{go2['total']} "
          f"Panda {panda['passed']}/{panda['total']}", flush=True)
    for name, function in (("R1", r1_identity), ("R2", r2_audit), ("R6", r6_law9)):
        begin = time.perf_counter()
        result = function()
        result["seconds"] = round(time.perf_counter() - begin, 3)
        results[name] = result
        print(name, "vert" if result["ok"] else "ÉCHEC", flush=True)
    results["R3"] = {"seconds": 0.0, **r3_skills(go2, panda)}
    results["R4"] = {"ok": bool(results["T2"]["ok"] and results["T3"]["ok"]),
                     "ablation": results["T2"], "provenance": results["T3"], "seconds": 0.0}
    results["R5"] = {"ok": bool(go2["passed"] >= 1 and panda["passed"] >= 1),
                     "go2_passed": go2["passed"], "panda_passed": panda["passed"], "seconds": 0.0}
    REPORT["tests"] = results
    REPORT["wall_seconds"] = round(time.perf_counter() - started, 3)
    REPORT["green"] = sum(1 for value in results.values() if value.get("ok"))
    REPORT["total"] = len(results)
    TESTS.mkdir(parents=True, exist_ok=True)
    (TESTS / "suite.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"suite: {REPORT['green']}/{REPORT['total']} verts en {REPORT['wall_seconds']:.1f} s", flush=True)
    return 0 if REPORT["green"] == REPORT["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
