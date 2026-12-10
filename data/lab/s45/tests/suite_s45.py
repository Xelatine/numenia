#!/usr/bin/env python3
"""S45 suite T45-R1..R9 — the debt table, checked against the measurements.

This suite does not re-run the 400-episode search or the 300 s life: those are
already published with their JSON/log.  It checks that every claim in the S45
verdict has a real evidence file and re-runs the two cheap live checks
(identity S40 and law 9).  A negative skill result is a published failure, not
a suite error.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from mycelia.robot.floors import check_floors  # noqa: E402
from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.salle.gestes import GestureBranch  # noqa: E402

LAB = ROOT / "data" / "lab" / "s45"
TEST_DIR = LAB / "tests"
S44_LOG = TEST_DIR / "s44_suite_s45.log"
S40_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
S45_GESTURE = LAB / "gestes" / "branch_s45.pt"
S44_MOTOR = ROOT / "data" / "lab" / "s44" / "motor" / "branch_s44.pt"


def read(name: str) -> dict:
    return json.loads((TEST_DIR / name).read_text(encoding="utf-8"))


def s44_ok() -> tuple[bool, dict]:
    text = S44_LOG.read_text(encoding="utf-8", errors="replace") if S44_LOG.exists() else ""
    rows = {}
    for line in text.splitlines():
        for name in ("T44-R1", "T44-R2", "T44-R3", "T44-R4", "T44-R5", "T44-R6", "T44-R7", "T44-R8"):
            if line.startswith(name + " OK") or line.startswith(name + " FAIL"):
                rows[name] = line.startswith(name + " OK")
    return bool(rows) and all(rows.values()), {"rows": rows, "log": str(S44_LOG.relative_to(ROOT))}


def r1() -> tuple[bool, dict]:
    record = check_floors("S45-T45-R1", write=False)
    ok = bool(
        record["restitution_passed"] >= 8
        and record["holdout_passed"] >= 6
        and record["holdout_hash_current"]
        and record["model_all_state_hash"] == S40_HASH
    )
    return ok, {
        "restitution": record.get("restitution_passed"),
        "holdout": record.get("holdout_passed"),
        "hash": record["model_all_state_hash"],
        "expected_hash": S40_HASH,
        "holdout_sealed": True,
    }


def r2() -> tuple[bool, dict]:
    data = json.loads((LAB / "motor" / "getup_search.json").read_text(encoding="utf-8"))
    best = data["best"]
    published = best["last_z"] < 0.75 or best["last_up"] < 0.90
    return False, {
        "requirement": "se relever debout 5 s",
        "result": "négatif publié" if published else "convergence non prouvée",
        "episodes": data["episodes_run"],
        "seed": data["seed"],
        "best_score": best["score"],
        "last_z": best["last_z"],
        "last_up": best["last_up"],
        "max_z": best["max_z"],
        "start_z": 0.266,
        "judge_5s": "non évalué : la précondition 1,0 s n'est jamais atteinte",
    }


def r3() -> tuple[bool, dict]:
    data = read("a2_a3_before.json")
    p5 = data["p5"]
    slope = data["slope"]
    probes = data["probes"]
    torso_contacts = [sum(row["torso_leg_contacts"].values()) for row in probes]
    return False, {
        "p5": {key: p5[key] for key in ("passed", "total", "mean_distance", "falls", "mean_seconds")},
        "slope": slope,
        "torso_leg_contacts": torso_contacts,
        "probes": [{key: row[key] for key in ("seed", "scene", "seconds", "distance", "height", "hip_min_rad", "knee_max_rad")} for row in probes],
        "diagnosis": "le torse ne bloque pas (0 contact) ; le contrôle échoue à 2,2 s",
    }


def r4() -> tuple[bool, dict]:
    data = read("a4_final.json")
    return len(data["successes"]) == 4, {
        "successes": data["successes"],
        "rows": {
            name: {
                key: row[key]
                for key in ("similarity", "amplitude_ratio", "correlation", "order_ok", "fell", "stable_at_end", "passed")
            }
            | {"aligned": row["lag"]["aligned"]}
            for name, row in data["rows"].items()
        },
        "hash": data["hash"],
        "parameters": data["parameters"],
        "law9_ok": data["law9"]["ok"],
    }


def r5() -> tuple[bool, dict]:
    data = read("b_vision_after.json")
    counts = {}
    for case in ("open_walk", "room_static", "room_moving"):
        rows = data[case]["rows"]
        counts[case] = {
            "judge": {label: sum(1 for row in rows if row["judge"]["class"] == label) for label in ("vide", "present", "mouvement")},
            "learned": {
                label: sum(1 for row in rows if ["vide", "present", "mouvement"][max(range(3), key=lambda i: row["probs"][i])] == label)
                for label in ("vide", "present", "mouvement")
            },
            "n": len(rows),
        }
    static_ok = counts["room_static"]["judge"]["present"] == 12
    moving_ok = counts["room_moving"]["judge"]["mouvement"] == 12
    return static_ok and moving_ok, {
        "counts": counts,
        "cost": data["cost"],
        "before": {"vision_values": 2304, "vision_json_bytes": 11414, "session_hz": 25},
        "after": {"vision_values": data["cost"]["vision_values"], "vision_json_bytes": data["cost"]["vision_json_bytes"], "session_hz": 10},
        "learned_bias": "12/12 mouvement sur statique ; classe live = juge S43",
    }


def r6() -> tuple[bool, dict]:
    ok, log = s44_ok()
    c4 = read("c4_collision.json")
    return bool(ok and c4["ok"]), {
        "s44": log,
        "c4": {key: c4[key] for key in ("avatar_limit_m", "wall_inner_m", "body_outer_m", "wall_gap_m", "ok", "checks")},
        "objects_in_room": c4["objects_in_room"],
    }


def r7() -> tuple[bool, dict]:
    c5 = read("c5_demo.json")
    guide = LAB / "voice_guide.md"
    return False, {
        "c5": {
            "similarity": c5["measured"]["similarity"],
            "amplitude_ratio": c5["measured"]["amplitude_ratio"],
            "correlation": c5["measured"]["correlation"],
            "order_ok": c5["measured"]["order_ok"],
            "stable_at_end": c5["measured"]["stable_at_end"],
            "passed": c5["measured"]["passed"],
            "capture": c5["capture"],
            "rows": c5["capture_rows"],
        },
        "d1": {
            "tested": False,
            "guide": str(guide.relative_to(ROOT)),
            "reason": "le micro du commanditaire n'est pas accessible à l'agent ; aucun taux réel à publier",
        },
    }


def r8() -> tuple[bool, dict]:
    gesture = GestureBranch.load(S45_GESTURE)
    law = gesture.validate_origins()
    first = gesture.state_hash()
    reloaded = GestureBranch.load(S45_GESTURE)
    motor = MotorVisionBranch.load(S44_MOTOR)
    motor_law = motor.validate_origins()
    ok = bool(law["ok"] and reloaded.state_hash() == first and motor_law["ok"])
    return ok, {
        "gesture_hash": first,
        "reload_hash": reloaded.state_hash(),
        "gesture_parameters": gesture.parameter_count(),
        "gesture_law9": {"ok": law["ok"], "unlabeled": law.get("unlabeled"), "parameters": law["parameters"]},
        "motor_hash": motor.state_hash(),
        "motor_parameters": motor.parameter_count(),
        "motor_law9": {"ok": motor_law["ok"], "unlabeled": motor_law.get("unlabeled"), "parameters": motor_law["parameters"]},
    }


def r9() -> tuple[bool, dict]:
    verdict = json.loads((LAB / "verdicts.json").read_text(encoding="utf-8"))
    rows = {row["id"]: row["status"] for row in verdict["debts"]}
    s43 = (ROOT / "data" / "lab" / "s43" / "verdicts.md").read_text(encoding="utf-8")
    e2 = "23 903" in s43 and "24 109" not in s43.split("## Addendum S45")[0]
    ok, log = s44_ok()
    return bool(e2 and ok and rows.get("E1", "").startswith("corrigé") and ("plan" in rows.get("E3", "") or rows.get("E3", "").startswith("corrigé"))), {
        "e2_verdict_line": e2,
        "e1": rows.get("E1"),
        "e3": rows.get("E3"),
        "self_tests": log,
        "duplication": "non réduite : plan E1 publié",
    }


TESTS = [
    ("T45-R1", 60, r1),
    ("T45-R2", 10, r2),
    ("T45-R3", 10, r3),
    ("T45-R4", 10, r4),
    ("T45-R5", 10, r5),
    ("T45-R6", 10, r6),
    ("T45-R7", 10, r7),
    ("T45-R8", 30, r8),
    ("T45-R9", 10, r9),
]


def main() -> None:
    suite = {"session": "S45", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "tests": {}}
    for name, budget, function in TESTS:
        started = time.perf_counter()
        try:
            ok, details = function()
            error = None
        except Exception as exc:  # noqa: BLE001 - publish the failure
            ok, details, error = False, {}, f"{type(exc).__name__}: {exc}"
        wall = round(time.perf_counter() - started, 3)
        suite["tests"][name] = {
            "passed": bool(ok),
            "budget_s": budget,
            "wall_s": wall,
            "under_budget": wall <= budget,
            "error": error,
            "details": details,
        }
        print(name, "PASS" if ok else "FAIL", f"{wall}s / {budget}s", error or "", flush=True)
    suite["all_passed"] = all(row["passed"] for row in suite["tests"].values())
    suite["all_under_budget"] = all(row["under_budget"] for row in suite["tests"].values())
    suite["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    (TEST_DIR / "suite_s45.json").write_text(json.dumps(suite, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({name: row["passed"] for name, row in suite["tests"].items()}, ensure_ascii=False), flush=True)
    raise SystemExit(0 if (suite["all_under_budget"] and suite["all_passed"]) else 1)


if __name__ == "__main__":
    main()
