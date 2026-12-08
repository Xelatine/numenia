#!/usr/bin/env python3
"""S44 suite T44-R1..R8 — corps, monde ouvert, transport, vie, voix, loi 9, pages.

    PYTHONPATH=/g/mycelia .venv/Scripts/python.exe data/lab/s44/tests/suite_s44.py --write

Judges, seeds and budgets are in data/lab/s44/juges.json and are read, never
rewritten here.  A failed check is published; a short trajectory is never
rounded into a success.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.robot.floors import check_floors  # noqa: E402
from mycelia.robot3d.branch import MotorVisionBranch  # noqa: E402
from mycelia.robot3d.demo import DEMO_SEEDS  # noqa: E402
from mycelia.robot3d.humanoid import body_description, scene_description  # noqa: E402
from mycelia.robot3d.life import ActivityRecorder, LifeController  # noqa: E402
from mycelia.robot3d.world import HumanoidWorld  # noqa: E402
from mycelia.salle.gestes import GestureBranch  # noqa: E402
from mycelia.salle.memoire import MemoireSociale  # noqa: E402
from mycelia.salle.package import S40_IDENTITY_HASH, export_package, load_package, verify_roundtrip  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402

LAB = ROOT / "data" / "lab" / "s44"
JUDGES = json.loads((LAB / "juges.json").read_text(encoding="utf-8"))
MOTOR = LAB / "motor" / "branch_s44.pt"
GESTURES = LAB / "gestes" / "branch_s44.pt"
MEMORY = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
RESULTS = LAB / "tests"
S40_HASH = JUDGES["identity_s40"]["hash"]


def normalise(text: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFD", str(text).lower()).encode("ascii", "ignore").decode("ascii").strip(" ?.!,")


def similarity(spoken: str, heard: str) -> float:
    import difflib

    return float(difflib.SequenceMatcher(None, normalise(spoken), normalise(heard)).ratio())


def temporary_session(*, scene: str, voice: bool = False) -> tuple[SalleSession, Path]:
    temporary = Path(tempfile.mkdtemp(prefix=f"s44-suite-{scene}-"))
    # A live fusion must never mutate the commander's production gesture
    # branch: work on a byte-for-byte copy, exactly like the S43 suite.
    gesture_copy = temporary / "gestures.pt"
    shutil.copy2(GESTURES, gesture_copy)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        scene=scene,
        gesture_path=gesture_copy,
        branch_path=MOTOR,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=voice,
        start_thread=True,
        seed=44000,
    )
    return session, temporary


def stop_session(session: SalleSession, temporary: Path) -> None:
    session.stop()
    shutil.rmtree(temporary, ignore_errors=True)


def test_r1() -> tuple[bool, dict]:
    record = check_floors("S44-suite-R1", write=False)
    ok = bool(
        record["restitution_passed"] >= 8
        and record["holdout_passed"] >= 6
        and record["holdout_hash_current"]
        and record["model_all_state_hash"] == S40_HASH
    )
    return ok, record


def test_r2() -> tuple[bool, dict]:
    body = body_description()
    world = HumanoidWorld("open", seed=44000, max_seconds=1.0, task="stand", vision=False)
    measured = {
        "nbody": int(world.model.nbody - 1),
        "njnt": int(world.model.njnt - 1),
        "nu": int(world.model.nu),
        "height_m": float(world.data.body("head").xpos[2] + 0.09 + 0.105),
        "mass_kg": round(float(world.model.body_mass[1:].sum()), 3),
        "scene": "open",
    }
    world.close()
    issues = []
    expected = JUDGES["body"]
    open_scene = scene_description("open")
    room_scene = scene_description("room")
    if not open_scene.get("open_world") or open_scene.get("walls"):
        issues.append("la scène open a encore des murs")
    if not room_scene.get("walls"):
        issues.append("la salle blanche n'est plus chargeable")
    if not expected["bodies_min"] <= measured["nbody"] <= expected["bodies_max"]:
        issues.append(f"corps {measured['nbody']} hors 14-20")
    if measured["nbody"] != expected["expected_bodies"]:
        issues.append(f"corps {measured['nbody']} != {expected['expected_bodies']}")
    if measured["njnt"] != expected["expected_joints"]:
        issues.append(f"articulations {measured['njnt']} != {expected['expected_joints']}")
    if measured["nu"] != 20:
        issues.append(f"servos {measured['nu']} != 20")
    if abs(measured["height_m"] - expected["expected_height_m"]) > 0.05:
        issues.append(f"taille {measured['height_m']:.3f} m hors tolérance")
    if abs(float(body.get("mass_kg", -1.0)) - measured["mass_kg"]) > 0.01:
        issues.append(f"masse décrite {body.get('mass_kg')} != mesurée {measured['mass_kg']}")
    branch = MotorVisionBranch.load(MOTOR)
    stand_rows = []
    walk_rows = []
    for seed in JUDGES["motor"]["stand_seeds"]:
        w = HumanoidWorld("open", seed=seed, max_seconds=float(JUDGES["motor"]["stand_seconds"]), task="stand", vision=False)
        life = LifeController(seed=44000)
        obs = w.observe()
        info = {"height": 0.0}
        while True:
            obs, _, done, info = w.step(life.apply(w, branch.act(obs, mode="stand", use_vision=False), mode="stand"))
            if done:
                break
        stand_rows.append({"seed": seed, "height": round(float(info["height"]), 4), "fallen": bool(w.fallen), "seconds": round(w.time, 2)})
        w.close()
    for seed in JUDGES["motor"]["walk_seeds"]:
        w = HumanoidWorld("open", seed=seed, max_seconds=float(JUDGES["motor"]["walk_seconds"]), task="walk", vision=False)
        life = LifeController(seed=44000)
        obs = w.observe()
        info = {"distance": 0.0}
        while True:
            obs, _, done, info = w.step(life.apply(w, branch.act(obs, mode="walk"), mode="walk", life_scale=0.7))
            if done:
                break
        walk_rows.append({"seed": seed, "distance": round(float(info["distance"]), 4), "fallen": bool(w.fallen), "seconds": round(w.time, 2)})
        w.close()
    stand_passes = sum(1 for row in stand_rows if not row["fallen"] and row["height"] >= JUDGES["motor"]["stand_height_min_m"])
    walk_passes = sum(1 for row in walk_rows if not row["fallen"] and row["distance"] >= JUDGES["motor"]["walk_distance_min_m"])
    if stand_passes < JUDGES["motor"]["required_stand_passes"]:
        issues.append(f"debout {stand_passes}/6")
    if walk_passes < JUDGES["motor"]["required_walk_passes"]:
        issues.append(f"marcher {walk_passes}/6")
    return not issues, {
        "issues": issues,
        "body": body,
        "measured": measured,
        "scenes": {"open": open_scene, "room": room_scene},
        "stand": stand_rows,
        "walk": walk_rows,
        "stand_passes": stand_passes,
        "walk_passes": walk_passes,
        "source": "CPG recalibrée (lean 0.62/0.88/0.34/0.24/1.2), tête linéaire conservée",
        "limit": "le degré 7 cm n'est pas repris ; la marche est une CPG + tête linéaire, pas une politique récompensée",
    }


def test_r3() -> tuple[bool, dict]:
    branch = MotorVisionBranch.load(MOTOR)
    world = HumanoidWorld("open", seed=44044, max_seconds=float(JUDGES["life"]["minimum_sim_s"]), task="stand", vision=False)
    life = LifeController(seed=44041)
    recorder = ActivityRecorder(window_s=float(JUDGES["life"]["window_s"]), threshold=float(JUDGES["life"]["joint_range_threshold_rad"]), control_hz=50.0)
    obs = world.observe()
    info: dict = {}
    for _ in range(int(JUDGES["life"]["minimum_samples"])):
        obs, _, done, info = world.step(life.apply(world, branch.act(obs, mode="stand", use_vision=False), mode="stand"))
        recorder.push(world.time, world.joints())
        if done:
            break
    report = recorder.report()
    world.close()
    # A recorder that calls a frozen pose "alive" is a false proof.  Feed it a
    # constant joint vector and require it to detect dead windows.
    frozen = ActivityRecorder(window_s=5.0, threshold=0.0015, control_hz=50.0)
    pose = np.linspace(0.0, 1.0, 20)
    for index in range(300):
        frozen.push(index / 50.0, pose)
    frozen_report = frozen.report()
    issues = []
    if frozen_report["dead_windows"] <= 0:
        issues.append("le détecteur de fenêtres mortes accepte une pose figée")
    if world.fallen:
        issues.append("chute pendant la session longue")
    if world.time < JUDGES["life"]["minimum_sim_s"] - 0.1:
        issues.append(f"durée {world.time:.1f} s < 300 s")
    if report["samples"] < JUDGES["life"]["minimum_samples"]:
        issues.append(f"échantillons {report['samples']} < 15000")
    if report["dead_windows"] != JUDGES["life"]["required_dead_windows"]:
        issues.append(f"fenêtres mortes {report['dead_windows']}")
    below = [index for index, value in enumerate(report.get("last_joint_range_rad") or []) if value < JUDGES["life"]["joint_range_threshold_rad"]]
    return not issues, {
        "issues": issues,
        "activity": report,
        "frozen_control": frozen_report,
        "joints_below_threshold_last_window": below,
        "limit": "le juge porte sur l'amplitude articulaire globale ; deux servos de roll proches de leur butée peuvent rester sous le seuil sur une fenêtre, limite publiée",
        "sim_s": round(world.time, 2),
        "height_m": round(float(info.get("height", 0.0)), 4),
        "fallen": bool(world.fallen),
    }


def test_r4() -> tuple[bool, dict]:
    temporary = Path(tempfile.mkdtemp(prefix="s44-transport-"))
    issues = []
    try:
        package = temporary / "numenia-open.json"
        manifest = export_package(
            package,
            scene="open",
            motor_path=MOTOR,
            gesture_path=GESTURES,
            memory_path=MEMORY,
            dialogue_path=ROOT / "data" / "lab" / "s43" / "dialogues.jsonl",
        )
        source = load_package(package)
        source_hash = source.branch.state_hash()
        source_gesture_hash = source.gestures.state_hash()
        source_memory = source.memory.digest()
        source_present = source.present
        source.cleanup()
        report_plaza = verify_roundtrip(package, target_scene="plaza")
        report_open = verify_roundtrip(package, target_scene="open")
        loaded = load_package(package)
        if not loaded.present:
            issues.append("paquet chargé sans présence")
        if loaded.branch.state_hash() != source_hash:
            issues.append("hash moteur différent après transport")
        if loaded.gestures.state_hash() != source_gesture_hash:
            issues.append("hash gestes différent après transport")
        source_lines = [line for line in MEMORY.read_text(encoding="utf-8").splitlines() if line.strip()]
        if loaded.memory.digest() != source_memory or len(loaded.memory.events) != len(source_lines) or len(loaded.memory.events) < JUDGES["transport"]["minimum_memory_events"]:
            issues.append(f"mémoire perdue : {len(loaded.memory.events)} événements pour {len(source_lines)} lignes")
        if not loaded.body_compiled["matches"]:
            issues.append(f"corps du paquet non compilé : {loaded.body_compiled}")
        if manifest["identity"]["s40_hash"] != S40_HASH:
            issues.append("identité S40 absente du paquet")
        # An explicit second export from the extracted material is the
        # return leg; it must produce the same matter hashes.
        return_package = temporary / "numenia-return.json"
        export_package(
            return_package,
            scene="plaza",
            motor_path=loaded.motor_path,
            gesture_path=loaded.gesture_path,
            memory_path=loaded.memory_path,
        )
        returned = load_package(return_package)
        if returned.branch.state_hash() != source_hash or returned.gestures.state_hash() != source_gesture_hash:
            issues.append("aller-retour : hashes différents")
        if returned.memory.digest() != source_memory:
            issues.append("aller-retour : mémoire différente")
        if not returned.body_compiled["matches"]:
            issues.append("aller-retour : corps non compilé")
        returned.cleanup()
        loaded.cleanup()
        # One changed byte in the motor payload must be refused.
        blob = json.loads(package.read_text(encoding="utf-8"))
        encoded = blob["files"]["motor"]
        blob["files"]["motor"] = ("A" if encoded[0] != "A" else "B") + encoded[1:]
        tampered = temporary / "tampered.json"
        tampered.write_text(json.dumps(blob, ensure_ascii=False), encoding="utf-8")
        refused = False
        try:
            load_package(tampered)
        except Exception:
            refused = True
        if JUDGES["transport"]["tamper_must_fail"] and not refused:
            issues.append("un octet modifié a été accepté")
        if not report_plaza["ok"] or not report_open["ok"]:
            issues.append("le corps ne tient pas dans la scène cible")
        if not report_plaza.get("body_signature_matches_target"):
            issues.append("signature du corps transporté différente de la cible")
        return not issues, {
            "issues": issues,
            "manifest": manifest,
            "source": {"branch": source_hash, "gestures": source_gesture_hash, "memory": source_memory, "present": source_present},
            "plaza": report_plaza,
            "open": report_open,
            "return_hashes": {"branch": returned.branch.state_hash() if returned else None, "gestures": returned.gestures.state_hash() if returned else None},
            "tamper_refused": refused,
            "scenes": JUDGES["transport"]["scenes"],
        }
    finally:
        shutil.rmtree(temporary, ignore_errors=True)


def test_r5() -> tuple[bool, dict]:
    session, temporary = temporary_session(scene="open", voice=True)
    rows = []
    issues = []
    try:
        for question in JUDGES["voice"]["questions"]:
            out = session.speech_test_text(question)
            cycle = out["cycle"]
            heard = out["heard"].get("text") or ""
            sim = similarity(question, heard)
            row = {
                "question": question,
                "heard": heard,
                "similarity": round(sim, 4),
                "answer": cycle.get("answer"),
                "route": cycle.get("route"),
                "source": cycle.get("source"),
                "stt_ms": cycle.get("stt_ms"),
                "thought_ms": cycle.get("thought_ms"),
                "answer_ms": cycle.get("answer_ms"),
                "voice_ms": cycle.get("voice_ms"),
                "total_ms": cycle.get("total_ms"),
                "wav_bytes": cycle.get("wav_bytes"),
                "steps": len(cycle.get("steps") or []),
                "non_intrusion": cycle.get("non_intrusion"),
                "mode_before": cycle.get("mode_before"),
                "mode_during": cycle.get("mode_during"),
                "mode_after": cycle.get("mode_after"),
                "walk_distance_before_m": cycle.get("walk_distance_before_m"),
                "walk_distance_after_m": cycle.get("walk_distance_after_m"),
                "scene": "open",
            }
            rows.append(row)
            if sim < JUDGES["voice"]["required_transcript_similarity"]:
                issues.append(f"{question} : transcription {sim:.2f}")
            if row["steps"] < JUDGES["thought"]["min_steps"]:
                issues.append(f"{question} : {row['steps']} pas de pensée")
            if (row["wav_bytes"] or 0) < 1000:
                issues.append(f"{question} : pas de voix")
            if not row["non_intrusion"]:
                issues.append(f"{question} : intrusion")
            if row["mode_before"] != "walk" or row["mode_during"] != "stand":
                issues.append(f"{question} : séquence marche→arrêt absente ({row['mode_before']}→{row['mode_during']})")
            if row["mode_after"] != "walk":
                issues.append(f"{question} : reprise de marche absente après la réponse ({row['mode_after']})")
    finally:
        stop_session(session, temporary)
    under = sum(1 for row in rows if (row["total_ms"] or 99999) < JUDGES["voice"]["target_total_ms"])
    if under < JUDGES["voice"]["required_under_target"]:
        issues.append(f"latence sous 3 s : {under}/3")
    if len(rows) < JUDGES["voice"]["required_cycles"]:
        issues.append("moins de 3 cycles")
    return not issues, {"issues": issues, "rows": rows, "under_target": under, "target_ms": JUDGES["voice"]["target_total_ms"], "scene": "open"}


def test_r6() -> tuple[bool, dict]:
    session, temporary = temporary_session(scene="room")
    issues = []
    results = {}
    try:
        for kind in ("verdict_absent", "base_modifiee", "regression"):
            result = session.fusion("lever_bras", kind)
            results[kind] = result
            if result.get("status") != "refusee":
                issues.append(f"{kind} non refusé")
            if kind == "regression" and not result["refusals"][-1].get("refused"):
                issues.append("la porte de régression n'a pas refusé")
        base_hash = session.gestes.state_hash()
        accepted = session.fusion("lever_bras", "accept")
        results["accept"] = accepted
        if accepted.get("status") != "fusionnee":
            issues.append(f"fusion acceptée non fusionnée : {accepted.get('status')}")
        if accepted.get("status") == "fusionnee" and session.gestes.state_hash() == base_hash:
            issues.append("la fusion acceptée n'a rien changé")
    finally:
        stop_session(session, temporary)
    return not issues, {"issues": issues, "results": results, "judge": JUDGES["fusion"], "scene": "room"}


def test_r7() -> tuple[bool, dict]:
    motor = MotorVisionBranch.load(MOTOR, strict=True)
    motor_again = MotorVisionBranch.load(MOTOR, strict=True)
    gestures = GestureBranch.load(GESTURES, strict=True)
    gestures_again = GestureBranch.load(GESTURES, strict=True)
    memory = MemoireSociale(MEMORY)
    issues = []
    motor_law = motor.validate_origins()
    gesture_law = gestures.validate_origins()
    if not motor_law["ok"] or motor_law["unlabeled_values"] != 0 or motor_law["bad"]:
        issues.append("loi 9 moteur incomplète")
    if not gesture_law["ok"] or gesture_law["unlabeled"] != 0 or gesture_law["bad"]:
        issues.append("loi 9 gestes incomplète")
    if motor.state_hash() != motor_again.state_hash():
        issues.append("deux rechargements moteur diffèrent")
    if gestures.state_hash() != gestures_again.state_hash():
        issues.append("deux rechargements gestes diffèrent")
    if motor.skills != motor_again.skills:
        issues.append("compétences moteur non restaurées")
    codes = set(gestures.codes())
    for event in memory.events:
        if int(event.get("code", -1)) not in codes:
            issues.append("événement mémoire sans code loi 9")
    if motor.parameter_count() < 1000 or gestures.parameter_count() < 1000:
        issues.append("paramètres manquants")
    return not issues, {
        "issues": issues,
        "motor": {"hash": motor.state_hash(), "parameters": motor.parameter_count(), "law9": motor_law},
        "gestures": {"hash": gestures.state_hash(), "parameters": gestures.parameter_count(), "law9": gesture_law},
        "memory_events": len(memory.events),
        "strict_reload": True,
    }


def http_get(path: str) -> tuple[int, str]:
    with urllib.request.urlopen(f"http://127.0.0.1:8768{path}", timeout=8) as response:
        return response.status, response.read().decode("utf-8", "replace")


def test_r8() -> tuple[bool, dict]:
    issues = []
    pages = {}
    for path, markers in {
        "/robot": ["S44", "monde ouvert", "lifebox", "id=\"world\"", "function draw(s)", "drawTrail"],
        "/salle": ["S44", "salle blanche", "chargeable"],
        "/brainmap": ["S44", "vie motrice", "pensée", "id=\"eye\"", "/open/state"],
        "/health": ["s44", "external_weights_bytes", "identity"],
    }.items():
        try:
            status, text = http_get(path)
            pages[path] = {"status": status, "markers": {marker: marker in text for marker in markers}, "bytes": len(text)}
            if status != 200:
                issues.append(f"{path} HTTP {status}")
            for marker in markers:
                if marker not in text:
                    issues.append(f"{path} sans {marker!r}")
        except Exception as error:
            pages[path] = {"error": f"{type(error).__name__}: {error}"}
            issues.append(f"{path} indisponible : {error}")
    open_state = None
    try:
        _status, text = http_get("/open/state")
        open_state = json.loads(text)
        if open_state.get("scene") != "open" or (open_state.get("body") or {}).get("bodies") != 18:
            issues.append("session open non branchée sur /open/state")
        if not open_state.get("life"):
            issues.append("vie open absente de /open/state")
    except Exception as error:
        issues.append(f"/open/state : {error}")
    state = None
    try:
        # One sample cannot tell a running demo from a frozen thread.  Require
        # two consecutive reads inside the same episode where simulated time
        # advances; a reset between reads is retried instead of skipping the
        # liveness check.
        reads: list[dict] = []
        confirmed = False
        for _attempt in range(6):
            _status, text = http_get("/robot/state")
            reads.append(json.loads(text))
            if reads[-1].get("between_episodes"):
                # The demo freezes the previous state for 0.9 s between two
                # episodes; that pause is not a dead thread.
                time.sleep(0.5)
                continue
            if len(reads) >= 2:
                before, after = reads[-2], reads[-1]
                if (
                    not before.get("between_episodes")
                    and after.get("episode") == before.get("episode")
                    and float(after.get("time", 0.0)) > float(before.get("time", 0.0))
                ):
                    confirmed = True
                    break
            time.sleep(0.8)
        if not confirmed:
            issues.append("démo figée : le temps simulé n'avance pas")
        state = reads[-1]
        if state.get("scene") != "open":
            issues.append(f"scène live {state.get('scene')}")
        if (state.get("body") or {}).get("bodies") != 18:
            issues.append("corps live absent")
        if "life" not in state:
            issues.append("vie live absente")
        if state.get("mode") != "walk":
            issues.append(f"démo live immobile ({state.get('mode')})")
        if state.get("seed") not in DEMO_SEEDS:
            issues.append(f"graine live non validée ({state.get('seed')})")
        if len(state.get("trail") or []) < 2:
            # The trail is reset with each episode; one short retry keeps the
            # reset boundary from failing an otherwise live demo.
            time.sleep(0.8)
            _status, text = http_get("/robot/state")
            state = json.loads(text)
        if len(state.get("trail") or []) < 2:
            issues.append("trace de marche absente")
    except Exception as error:
        issues.append(f"/robot/state : {error}")
    return not issues, {
        "issues": issues,
        "pages": pages,
        "open_session": {key: open_state.get(key) for key in ("scene", "body", "life")} if open_state else None,
        "live": {key: state.get(key) for key in ("scene", "mode", "seed", "body", "life", "law9_ok", "falls", "time", "distance")} | {"trail_points": len(state.get("trail") or [])} if state else None,
    }


TESTS = [
    ("T44-R1", 180, test_r1),
    ("T44-R2", 150, test_r2),
    ("T44-R3", 120, test_r3),
    ("T44-R4", 60, test_r4),
    ("T44-R5", 120, test_r5),
    ("T44-R6", 120, test_r6),
    ("T44-R7", 30, test_r7),
    ("T44-R8", 30, test_r8),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Suite S44 ; sans --write, ne modifie aucune preuve")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.write:
        RESULTS.mkdir(parents=True, exist_ok=True)
    suite = {"session": "S44", "tests": {}, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "budget_total_s": sum(budget for _name, budget, _fn in TESTS)}
    for name, budget, function in TESTS:
        started = time.perf_counter()
        try:
            ok, details = function()
            error = None
        except Exception as exc:
            ok, details, error = False, {}, f"{type(exc).__name__}: {exc}"
        wall = round(time.perf_counter() - started, 3)
        suite["tests"][name] = {"ok": bool(ok), "budget_s": budget, "wall_s": wall, "under_budget": wall <= budget, "error": error, "details": details}
        if args.write:
            (RESULTS / f"{name.lower().replace('-', '_')}.json").write_text(json.dumps(suite["tests"][name], indent=2, ensure_ascii=False), encoding="utf-8")
        print(name, "OK" if ok else "FAIL", f"{wall}s / {budget}s", error or "", flush=True)
    suite["all_ok"] = all(row["ok"] for row in suite["tests"].values())
    suite["all_under_budget"] = all(row["under_budget"] for row in suite["tests"].values())
    suite["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    if args.write:
        (RESULTS / "suite.json").write_text(json.dumps(suite, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_ok": suite["all_ok"], "all_under_budget": suite["all_under_budget"], "results": {name: row["ok"] for name, row in suite["tests"].items()}}, ensure_ascii=False), flush=True)
    # A published failure must also be visible to whatever runs the suite.
    raise SystemExit(0 if suite["all_ok"] and suite["all_under_budget"] else 1)


if __name__ == "__main__":
    main()
