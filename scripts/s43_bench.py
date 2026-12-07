#!/usr/bin/env python3
"""S43 bench — la salle blanche, mesurée essai par essai.

    PYTHONPATH=/g/mycelia .venv/Scripts/python.exe scripts/s43_bench.py --fresh

Judges are in ``data/lab/s43/juges.json`` and are read, never rewritten by this
script.  Seeds are fixed and printed.  Every trial is a line; a failure stays a
failure.  The bench writes ``data/lab/s43/benches/s43_bench.json``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import unicodedata
from datetime import datetime, timezone

import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.robot.floors import check_floors  # noqa: E402
from mycelia.salle.gestes import GESTURES, GESTURE_NAMES, GestureBranch  # noqa: E402

GESTURE_LABELS = {name: GESTURES[name]["label"] for name in GESTURE_NAMES}
from mycelia.salle.memoire import MemoireSociale  # noqa: E402
from mycelia.salle.session import DIALOGUES, GESTURE_BRANCH, MEMORY, SalleSession  # noqa: E402
from mycelia.salle.voix import TOOL_OREILLE, TOOL_VOIX  # noqa: E402

LAB = ROOT / "data" / "lab" / "s43"
JUDGES_PATH = LAB / "juges.json"
OUT = LAB / "benches" / "s43_bench.json"

VISION_SEEDS = {
    "vide": [43500 + i for i in range(10)],
    "present": [43510 + i for i in range(10)],
    "mouvement": [43520 + i for i in range(10)],
}
TRACKING_SEEDS = [43540, 43541, 43542]
VOICE_SEEDS = [43560, 43561, 43562]
GESTURE_SEEDS = {name: 43580 + i for i, name in enumerate(GESTURE_NAMES)}
FUSION_SEED = 6200


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _norm(text: str) -> str:
    return (
        unicodedata.normalize("NFD", str(text).lower())
        .encode("ascii", "ignore")
        .decode("ascii")
        .strip(" ?.!,")
    )


def transcript_similarity(spoken: str, heard: str) -> float:
    import difflib

    return float(difflib.SequenceMatcher(None, _norm(spoken), _norm(heard)).ratio())


def sample_presence(session: SalleSession, *, samples: int = 5, pause: float = 0.18) -> dict:
    rows = []
    for _ in range(samples):
        time.sleep(pause)
        state = session.state()
        rows.append(
            {
                "class": state.get("presence_class"),
                "occupancy": (state.get("perception") or {}).get("occupancy"),
                "motion": (state.get("perception") or {}).get("motion"),
                "visible": state.get("avatar_visible"),
            }
        )
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["class"]] = counts.get(row["class"], 0) + 1
    majority = max(counts, key=counts.get) if counts else None
    return {"majority": majority, "counts": counts, "rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", action="store_true", help="efface gestes/mémoire/dialogues avant de mesurer")
    parser.add_argument("--skip-voice", action="store_true")
    args = parser.parse_args()

    judges = json.loads(JUDGES_PATH.read_text(encoding="utf-8"))
    bench_memory = LAB / "benches" / "memoire_bench_s43.jsonl"
    bench_dialogue = LAB / "benches" / "dialogues_bench_s43.jsonl"
    if args.fresh:
        shutil.rmtree(GESTURE_BRANCH.parent, ignore_errors=True)
        for path in (bench_memory, bench_dialogue):
            if path.exists():
                path.unlink()

    results: dict = {"session": "S43", "started": now(), "judges": "data/lab/s43/juges.json", "seeds": {
        "vision": VISION_SEEDS, "tracking": TRACKING_SEEDS, "voice": VOICE_SEEDS,
        "gestures": GESTURE_SEEDS, "fusion": FUSION_SEED,
    }}
    started = time.perf_counter()
    engine = CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core")
    session = SalleSession(
        engine,
        with_voice=not args.skip_voice,
        start_thread=True,
        seed=44000,
        memory_path=bench_memory,
        dialogue_path=bench_dialogue,
    )
    time.sleep(0.8)

    # ---------------------------------------------------------------- floors
    t0 = time.perf_counter()
    floors_before = check_floors("S43-before", write=True)
    floors_after = None
    results["floors"] = {"before": floors_before, "wall_s": round(time.perf_counter() - t0, 2)}

    # ----------------------------------------------------------- observation
    t0 = time.perf_counter()
    observation_before = session.engine.model.all_state_hash()
    session.place_avatar(1.8, 0.6)
    for index in range(10):
        session.move_avatar(0.12 if index % 2 == 0 else -0.12, 0.10 if index < 5 else -0.10)
        time.sleep(0.7)
    observation_after = session.engine.model.all_state_hash()
    results["observation"] = {
        "hash_before": observation_before,
        "hash_after": observation_after,
        "s40_expected": "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b",
        "seconds": 7.0,
        "ok": observation_before == observation_after == "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b",
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- vision
    t0 = time.perf_counter()
    vision_rows = []
    for name, seeds in VISION_SEEDS.items():
        for seed in seeds:
            if name == "vide":
                session.place_avatar(-2.4, 2.4)
                samples = sample_presence(session)
            elif name == "present":
                session.place_avatar(2.0, 0.25)
                samples = sample_presence(session)
            else:
                session.place_avatar(1.9, -0.35)
                time.sleep(0.5)
                rows = []
                for index in range(12):
                    session.move_avatar(
                        0.04 if index % 2 == 0 else -0.04,
                        0.05 if index < 6 else -0.05,
                    )
                    time.sleep(0.15)
                    state = session.state()
                    rows.append(
                        {
                            "class": state.get("presence_class"),
                            "occupancy": (state.get("perception") or {}).get("occupancy"),
                            "motion": (state.get("perception") or {}).get("motion"),
                            "visible": state.get("avatar_visible"),
                        }
                    )
                counts: dict[str, int] = {}
                for row in rows:
                    counts[row["class"]] = counts.get(row["class"], 0) + 1
                samples = {"majority": max(counts, key=counts.get) if counts else None, "counts": counts, "rows": rows}
            vision_rows.append({"split": name, "seed": seed, **samples})
    vision_pass = {name: sum(1 for row in vision_rows if row["split"] == name and row["majority"] == name) for name in VISION_SEEDS}
    results["vision"] = {
        "rows": vision_rows,
        "passed": vision_pass,
        "required": judges["vision"]["required"],
        "ok": vision_pass["vide"] >= 10 and vision_pass["present"] >= 9 and vision_pass["mouvement"] >= 9,
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- tracking
    t0 = time.perf_counter()
    tracking_rows = []
    tracking_paths = [(1.3, -1.3), (-1.3, 1.3), (1.3, -0.9)]
    for index, seed in enumerate(TRACKING_SEEDS):
        start_y, end_y = tracking_paths[index]
        session.place_avatar(1.6, start_y)
        time.sleep(2.4)
        session.place_avatar(1.6, end_y)
        before = session.state().get("camera_bearing")
        time.sleep(2.4)
        after = session.state().get("camera_bearing")
        visible = session.state().get("avatar_visible")
        radius = float(judges["vision"]["tracking_radius_rad"])
        improved = bool(
            before is not None
            and after is not None
            and abs(before) > 0.30
            and abs(after) <= radius
            and abs(after) < abs(before) - 0.10
        )
        tracking_rows.append(
            {
                "seed": seed,
                "position": [1.6, end_y],
                "bearing_before": before,
                "bearing_after": after,
                "visible_after": visible,
                "passed": bool(improved and visible),
            }
        )
    results["tracking"] = {
        "rows": tracking_rows,
        "ok": sum(1 for row in tracking_rows if row["passed"]) >= 2,
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- voice
    t0 = time.perf_counter()
    voice_rows = []
    if not args.skip_voice:
        session.place_avatar(2.0, 0.2)
        time.sleep(0.6)
        for index, question in enumerate(judges["voice"]["questions"][:3]):
            try:
                cycle = session.speech_test_text(question)
            except Exception as error:  # noqa: BLE001 - published as a failure
                voice_rows.append({"seed": VOICE_SEEDS[index], "question": question, "error": f"{type(error).__name__}: {error}", "passed": False})
                continue
            similarity = transcript_similarity(question, cycle["heard"].get("text") or "")
            row = {
                "seed": VOICE_SEEDS[index],
                "question": question,
                "heard": cycle["heard"].get("text"),
                "transcript_similarity": round(similarity, 4),
                "answer": cycle["cycle"].get("answer"),
                "route": cycle["cycle"].get("route"),
                "source": cycle["cycle"].get("source"),
                "stt_ms": cycle["cycle"].get("stt_ms"),
                "thought_ms": cycle["cycle"].get("thought_ms"),
                "answer_ms": cycle["cycle"].get("answer_ms"),
                "voice_ms": cycle["cycle"].get("voice_ms"),
                "total_ms": cycle["cycle"].get("total_ms"),
                "overhead_ms": cycle["cycle"].get("overhead_ms"),
                "wav_bytes": cycle["cycle"].get("wav_bytes"),
                "non_intrusion": cycle["cycle"].get("non_intrusion"),
                "passed": bool(
                    similarity >= judges["voice"]["required_transcript_similarity"]
                    and cycle["cycle"].get("wav_bytes", 0) > 1000
                    and cycle["cycle"].get("non_intrusion")
                ),
            }
            voice_rows.append(row)
    results["voice"] = {
        "rows": voice_rows,
        "passed": sum(1 for row in voice_rows if row.get("passed")),
        "required": judges["voice"]["required_successes"],
        "target_total_ms": judges["voice"]["target_total_ms"],
        "under_target": sum(1 for row in voice_rows if (row.get("total_ms") or 1e9) <= judges["voice"]["target_total_ms"]),
        "ok": bool(voice_rows) and sum(1 for row in voice_rows if row.get("passed")) >= judges["voice"]["required_successes"],
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- thought
    t0 = time.perf_counter()
    session.place_avatar(2.0, 0.1)
    time.sleep(0.8)
    thought_rows = []
    for question in judges["thought"]["cases"]:
        with_thought = session.ask(question, thought=True)
        without = session.ask(question, thought=False)
        thought_rows.append(
            {
                "question": question,
                "with_thought": {"answer": with_thought["answer"], "route": with_thought["route"], "steps": len(with_thought["steps"]), "thought_ms": with_thought["thought_ms"], "source": with_thought["source"]},
                "without_thought": {"answer": without["answer"], "route": without["route"], "steps": len(without["steps"]), "answer_ms": without["answer_ms"]},
                "changed": with_thought["answer"].strip() != without["answer"].strip(),
            }
        )
    results["thought"] = {
        "rows": thought_rows,
        "steps_min": min((row["with_thought"]["steps"] for row in thought_rows), default=0),
        "changed": sum(1 for row in thought_rows if row["changed"]),
        "ok": bool(thought_rows) and min(row["with_thought"]["steps"] for row in thought_rows) >= judges["thought"]["min_steps"]
        and sum(1 for row in thought_rows if row["changed"]) >= judges["thought"]["required_changed_cases"],
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- gestures
    t0 = time.perf_counter()
    gesture_rows = {}
    for name in GESTURE_NAMES:
        demo = session.demonstrate(name)
        imitation = session.imitate(name)
        measured = imitation["measured"]
        gesture_rows[name] = {
            "seed": GESTURE_SEEDS[name],
            "code": demo["code"],
            "label": demo["label_law9"],
            "template_sha": demo["learned"]["template_sha"],
            "camera_frames": demo["camera_frames_recorded"],
            "demo_occupancy": demo["camera_occupancy"],
            "demo_motion": demo["camera_motion"],
            "similarity": measured["similarity"],
            "amplitude_ratio": measured["amplitude_ratio"],
            "correlation": measured["correlation"],
            "order_ok": measured["order_ok"],
            "fell": measured["fell"],
            "passed": measured["passed"],
            "steps": measured["steps"],
        }
    successes = [name for name, row in gesture_rows.items() if row["passed"]]
    results["gestures"] = {
        "rows": gesture_rows,
        "successes": successes,
        "failures": [name for name in GESTURE_NAMES if name not in successes],
        "target": judges["gestures"]["successes_target"],
        "ok": len(successes) >= 2,
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- memory
    t0 = time.perf_counter()
    bench_session = session.memoire.session
    digest_before = session.memoire.digest()
    branch_hash_before = session.gestes.state_hash()
    reloaded_branch = GestureBranch.load(GESTURE_BRANCH)
    reloaded_memory = MemoireSociale(bench_memory)
    reloaded_memory.load()
    labels = [event.get("label") for event in reloaded_branch.events.values()]
    presence = reloaded_memory.presence_events()
    gestures_memory = reloaded_memory.gesture_events()
    memory_ok = bool(
        reloaded_branch.state_hash() == branch_hash_before
        and reloaded_memory.digest() == digest_before
        and reloaded_memory.events[-1].get("session") == session.memoire.session
        and presence
        and any("vu le commanditaire" in str(event.get("label")) for event in presence)
        and all(
            any(GESTURE_LABELS[name] in str(label) and bench_session in str(label) for label in labels)
            for name in session.gestes.gestures
        )
        and all(bench_session in str(event.get("label")) for event in gestures_memory)
        and len(gestures_memory) >= len(session.gestes.gestures)
    )
    results["memory"] = {
        "branch_hash_before": branch_hash_before,
        "branch_hash_after": reloaded_branch.state_hash(),
        "memory_digest_before": digest_before,
        "memory_digest_after": reloaded_memory.digest(),
        "session": reloaded_memory.session,
        "presence_events": len(presence),
        "gesture_events": len(gestures_memory),
        "labels": labels,
        "recall": reloaded_memory.recall_text(),
        "bench_session": bench_session,
        "labels_carry_bench_session": all(bench_session in str(label) for label in labels),
        "ok": bool(memory_ok),
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- fusion
    t0 = time.perf_counter()
    fusion_name = successes[0] if successes else (sorted(session.gestes.gestures)[0] if session.gestes.gestures else None)
    fusion: dict = {"gesture": fusion_name, "refusals": []}
    if fusion_name is not None:
        for kind in ("verdict_absent", "base_modifiee", "regression"):
            record = session.fusion(fusion_name, kind)
            fusion["refusals"].append({"kind": kind, "status": record.get("status"), "detail": record})
        accepted = session.fusion(fusion_name, "accept")
        fusion["acceptance"] = accepted
        fusion["status"] = accepted.get("status")
        fusion["base_hash"] = accepted.get("base_hash")
        fusion["base_similarity"] = accepted.get("base_similarity")
        fusion["similarity_after"] = accepted.get("similarity_after")
        fusion["ok"] = bool(
            len(fusion["refusals"]) == 3
            and all(row["detail"].get("status") == "refusee" for row in fusion["refusals"])
            and accepted.get("status") == "fusionnee"
        )
        fusion["branch_hash_after"] = session.gestes.state_hash()
    results["fusion"] = {"rows": fusion, "ok": bool(fusion.get("ok")), "wall_s": round(time.perf_counter() - t0, 2)}

    # ---------------------------------------------------------------- law 9
    t0 = time.perf_counter()
    law9 = session.gestes.validate_origins()
    tools = {
        "voix": TOOL_VOIX,
        "oreille": TOOL_OREILLE,
        "poids_dans_la_matiere": 0,
        "appels": 0,
        "documentes": True,
    }
    results["law9"] = {
        "gestures": law9,
        "parameters": session.gestes.parameter_count(),
        "tools": tools,
        "s40_hash": session.engine.model.all_state_hash(),
        "s40_hash_expected": "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b",
        "ok": bool(law9["ok"] and law9["parameters"] > 0 and tools["poids_dans_la_matiere"] == 0),
        "wall_s": round(time.perf_counter() - t0, 2),
    }

    # ---------------------------------------------------------------- floors again
    t0 = time.perf_counter()
    floors_after = check_floors("S43-after", write=True)
    results["floors"]["after"] = floors_after
    results["floors"]["ok"] = bool(
        floors_before["restitution_passed"] >= 8
        and floors_after["restitution_passed"] >= 8
        and floors_before["holdout_passed"] >= 6
        and floors_after["holdout_passed"] >= 6
        and floors_after["model_all_state_hash"] == results["law9"]["s40_hash_expected"]
    )
    results["floors"]["wall_s"] = round(results["floors"]["wall_s"] + (time.perf_counter() - t0), 2)

    results["wall_s"] = round(time.perf_counter() - started, 1)
    results["budget_s"] = judges["budgets_s"]["total"]
    results["under_budget"] = results["wall_s"] <= results["budget_s"]
    results["checks"] = {name: bool(results[name].get("ok")) for name in ("observation", "vision", "tracking", "voice", "thought", "gestures", "memory", "fusion", "law9", "floors")}
    results["finished"] = now()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    session.stop()
    print(json.dumps({"checks": results["checks"], "wall_s": results["wall_s"], "under_budget": results["under_budget"], "out": str(OUT)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
