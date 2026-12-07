#!/usr/bin/env python3
"""S43 suite T43-R1..R8 — real checks, fixed budgets, no retraining.

    PYTHONPATH=/g/mycelia .venv/Scripts/python.exe data/lab/s43/tests/suite_s43.py

The suite reads the bench tables and re-executes the live checks.  A published
limit is not a suite failure: R5 is green when the four gestures are measured
and the target (2-3 mastered) is met honestly.  A failed check is published,
never smoothed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from mycelia.core.chat import CoreEngine  # noqa: E402
from mycelia.robot.floors import check_floors  # noqa: E402
from mycelia.salle.gestes import GESTURES, GESTURE_NAMES, GestureBranch  # noqa: E402
from mycelia.salle.memoire import MemoireSociale  # noqa: E402
from mycelia.salle.session import DIALOGUES, GESTURE_BRANCH, MEMORY, SalleSession  # noqa: E402
from mycelia.salle.voix import TOOL_OREILLE, TOOL_VOIX  # noqa: E402

LAB = ROOT / "data" / "lab" / "s43"
BENCH = LAB / "benches" / "s43_bench.json"
RESULTS = LAB / "tests"
S40_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
JUDGES = json.loads((LAB / "juges.json").read_text(encoding="utf-8"))


def bench() -> dict:
    return json.loads(BENCH.read_text(encoding="utf-8"))


def transcript_similarity(spoken: str, heard: str) -> float:
    import difflib
    import unicodedata

    def norm(text: str) -> str:
        return unicodedata.normalize("NFD", str(text).lower()).encode("ascii", "ignore").decode("ascii").strip(" ?.!,")

    return float(difflib.SequenceMatcher(None, norm(spoken), norm(heard)).ratio())


def make_session(*, voice: bool = False) -> SalleSession:
    """A live check must not write into the commander's production memory."""
    temporary = Path(tempfile.mkdtemp(prefix="s43-suite-"))
    branch = temporary / "branch.pt"
    shutil.copy2(GESTURE_BRANCH, branch)
    session = SalleSession(
        CoreEngine(base_dir=ROOT / "data" / "lab" / "s40" / "core"),
        gesture_path=branch,
        memory_path=temporary / "memoire.jsonl",
        dialogue_path=temporary / "dialogues.jsonl",
        with_voice=voice,
        start_thread=True,
        seed=44000,
    )
    session._suite_tmp = str(temporary)
    return session


def end_session(session: SalleSession) -> None:
    session.stop()
    shutil.rmtree(getattr(session, "_suite_tmp", ""), ignore_errors=True)


def sample(session: SalleSession, count: int = 5, pause: float = 0.18) -> list[dict]:
    rows = []
    for _ in range(count):
        time.sleep(pause)
        state = session.state()
        rows.append({"class": state.get("presence_class"), "occupancy": (state.get("perception") or {}).get("occupancy"), "motion": (state.get("perception") or {}).get("motion"), "visible": state.get("avatar_visible"), "ok": state.get("ok")})
    return rows


def majority(rows: list[dict]) -> str | None:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["class"]] = counts.get(row["class"], 0) + 1
    return max(counts, key=counts.get) if counts else None


def test_r1() -> tuple[bool, dict]:
    record = check_floors("S43-suite-R1", write=False)
    ok = bool(record["restitution_passed"] >= 8 and record["holdout_passed"] >= 6 and record["holdout_hash_current"] and record["model_all_state_hash"] == S40_HASH)
    return ok, record


def test_r2() -> tuple[bool, dict]:
    table = bench()["voice"]
    rows = table["rows"]
    issues = []
    if len(rows) != 3:
        issues.append(f"3 questions attendues, {len(rows)} lignes")
    for row in rows:
        for key in ("heard", "answer", "route", "source", "stt_ms", "thought_ms", "answer_ms", "voice_ms", "total_ms", "wav_bytes", "non_intrusion"):
            if row.get(key) is None:
                issues.append(f"{row.get('question')} : {key} absent")
        if (row.get("transcript_similarity") or 0) < JUDGES["voice"]["required_transcript_similarity"]:
            issues.append(f"{row.get('question')} : transcription {row.get('transcript_similarity')}")
        if (row.get("wav_bytes") or 0) < 1000:
            issues.append(f"{row.get('question')} : audio de sortie absent")
        if not row.get("non_intrusion"):
            issues.append(f"{row.get('question')} : intrusion détectée")
    if sum(1 for row in rows if row.get("passed")) < JUDGES["voice"]["required_successes"]:
        issues.append("moins de 2 cycles réussis")
    session = make_session(voice=True)
    try:
        live = session.speech_test_text("Qui es-tu ?")
        cycle = live["cycle"]
        similarity = transcript_similarity("Qui es-tu ?", live["heard"].get("text") or "")
        live_ok = bool(similarity >= JUDGES["voice"]["required_transcript_similarity"] and cycle.get("wav_bytes", 0) > 1000 and live["heard"].get("text"))
        if not live_ok:
            issues.append(f"cycle en direct : {live['heard'].get('text')!r} / {cycle.get('wav_bytes')} octets")
    finally:
        end_session(session)
    return not issues, {"issues": issues, "rows": rows, "live": {"heard": live["heard"], "similarity": round(similarity, 4), "cycle": {k: cycle.get(k) for k in ("answer", "route", "source", "stt_ms", "thought_ms", "answer_ms", "voice_ms", "total_ms", "overhead_ms", "wav_bytes", "non_intrusion")}}, "target_ms": JUDGES["voice"]["target_total_ms"]}


def test_r3() -> tuple[bool, dict]:
    table = bench()["thought"]
    rows = table["rows"]
    issues = []
    if len(rows) < 2:
        issues.append("cas de pensée manquants")
    if min((row["with_thought"]["steps"] for row in rows), default=0) < JUDGES["thought"]["min_steps"]:
        issues.append("moins de 3 pas de pensée")
    if sum(1 for row in rows if row["changed"]) < JUDGES["thought"]["required_changed_cases"]:
        issues.append("la pensée ne change aucune réponse")
    session = make_session()
    try:
        session.place_avatar(2.0, 0.1)
        time.sleep(0.7)
        with_thought = session.ask("Tu me vois ?", thought=True)
        without = session.ask("Tu me vois ?", thought=False)
        changed = with_thought["answer"].strip() != without["answer"].strip()
        if len(with_thought["steps"]) < JUDGES["thought"]["min_steps"]:
            issues.append("pas de boucle interne en direct")
        if not changed:
            issues.append("en direct, la pensée ne change pas la réponse")
    finally:
        end_session(session)
    journal = DIALOGUES.read_text(encoding="utf-8").splitlines() if DIALOGUES.exists() else []
    last = [json.loads(line) for line in journal[-8:] if line.strip()]
    ordered = bool(last and len(last[-1].get("steps") or []) >= JUDGES["thought"]["min_steps"] and last[-1].get("answer"))
    if not ordered:
        issues.append(f"journal : pas de pensée avant la réponse ({[(row.get('steps') and len(row['steps']), row.get('answer') is not None) for row in last[-2:]]})")
    return not issues, {"issues": issues, "rows": rows, "changed": table["changed"], "steps_min": table["steps_min"], "live": {"with_thought": {"answer": with_thought["answer"], "route": with_thought["route"], "steps": len(with_thought["steps"]), "thought_ms": with_thought["thought_ms"]}, "without_thought": {"answer": without["answer"], "route": without["route"]}, "changed": changed}, "journal_tail": last[-3:]}


def test_r4() -> tuple[bool, dict]:
    table = bench()
    vision = table["vision"]
    tracking = table["tracking"]
    issues = []
    from mycelia.salle.session import MOTION_THRESHOLD

    if MOTION_THRESHOLD != JUDGES["vision"]["motion_threshold"]:
        issues.append(f"seuil de mouvement code {MOTION_THRESHOLD} != juge {JUDGES['vision']['motion_threshold']}")
    for split, required in JUDGES["vision"]["required"].items():
        if vision["passed"].get(split, 0) < required:
            issues.append(f"{split} : {vision['passed'].get(split, 0)}/{required}")
    if sum(1 for row in tracking["rows"] if row["passed"]) < 2:
        issues.append("suivi insuffisant")
    session = make_session()
    live = {}
    try:
        session.place_avatar(-2.4, 2.4)
        empty = sample(session)
        session.place_avatar(2.0, 0.25)
        present = sample(session)
        session.place_avatar(1.9, -0.35)
        time.sleep(0.4)
        moving_rows = []
        for index in range(12):
            session.move_avatar(
                0.04 if index % 2 == 0 else -0.04,
                0.05 if index < 6 else -0.05,
            )
            time.sleep(0.15)
            state = session.state()
            moving_rows.append({"class": state.get("presence_class"), "occupancy": (state.get("perception") or {}).get("occupancy"), "motion": (state.get("perception") or {}).get("motion"), "visible": state.get("avatar_visible")})
        session.place_avatar(1.6, 1.3)
        time.sleep(2.4)
        session.place_avatar(1.6, -1.3)
        bearing_before = session.state().get("camera_bearing")
        time.sleep(2.4)
        bearing = session.state().get("camera_bearing")
        improved = bool(
            bearing_before is not None
            and bearing is not None
            and abs(bearing_before) > 0.30
            and abs(bearing) < abs(bearing_before) - 0.10
        )
        live = {
            "vide": {"class": majority(empty), "rows": empty},
            "present": {"class": majority(present), "rows": present},
            "mouvement": {"class": majority(moving_rows), "rows": moving_rows},
            "tracking": {
                "bearing_before": bearing_before,
                "bearing": bearing,
                "improved": improved,
                "visible": session.state().get("avatar_visible"),
            },
        }
        if live["vide"]["class"] != "vide":
            issues.append(f"salle vide classée {live['vide']['class']}")
        if live["present"]["class"] != "present":
            issues.append(f"présence classée {live['present']['class']}")
        if live["mouvement"]["class"] != "mouvement":
            issues.append(f"mouvement classé {live['mouvement']['class']}")
        if bearing is None or abs(bearing) > JUDGES["vision"]["tracking_radius_rad"] or not improved:
            issues.append(f"suivi en direct : before {bearing_before} after {bearing}")
    finally:
        end_session(session)
    return not issues, {"issues": issues, "passed": vision["passed"], "tracking_rows": tracking["rows"], "live": live}


def test_r5() -> tuple[bool, dict]:
    table = bench()["gestures"]
    rows = table["rows"]
    issues = []
    if set(rows) != set(GESTURE_NAMES):
        issues.append(f"gestes manquants : {sorted(set(GESTURE_NAMES) - set(rows))}")
    for name, row in rows.items():
        for key in ("similarity", "amplitude_ratio", "correlation", "order_ok", "fell", "passed", "code", "label"):
            if row.get(key) is None:
                issues.append(f"{name} : {key} absent")
        if row["passed"] and row["fell"]:
            issues.append(f"{name} : chute comptée comme réussite")
        if not row["passed"] and name not in table["failures"]:
            issues.append(f"{name} : échec non publié")
    from mycelia.salle.gestes import JUDGE as GESTURE_JUDGE

    for key in ("similarity_min", "amplitude_ratio_min", "amplitude_ratio_max", "correlation_min"):
        if GESTURE_JUDGE[key] != JUDGES["gestures"][key]:
            issues.append(f"juge geste {key} {GESTURE_JUDGE[key]} != {JUDGES['gestures'][key]}")
    if not 2 <= len(table["successes"]) <= 3:
        issues.append(f"succès {len(table['successes'])} hors cible 2-3")
    if len(table["successes"]) < 2:
        issues.append("moins de 2 gestes maîtrisés")
    return not issues, {"issues": issues, "rows": rows, "successes": table["successes"], "failures": table["failures"], "judge": JUDGES["gestures"]}


def test_r6() -> tuple[bool, dict]:
    import torch

    branch = GestureBranch.load(GESTURE_BRANCH, strict=True)
    branch_again = GestureBranch.load(GESTURE_BRANCH, strict=True)
    blob = torch.load(GESTURE_BRANCH, map_location="cpu", weights_only=False)
    memory = MemoireSociale(MEMORY)
    before = hashlib.sha256(MEMORY.read_bytes()).hexdigest()
    memory.load()
    after = hashlib.sha256(MEMORY.read_bytes()).hexdigest()
    labels = [event.get("label") for event in branch.events.values()]
    presence = memory.presence_events()
    gestures = memory.gesture_events()
    recall = memory.recall_text()
    issues = []
    if branch.state_hash() != blob.get("hash"):
        issues.append("hash de branche différent du fichier")
    if branch_again.state_hash() != branch.state_hash():
        issues.append("deux rechargements diffèrent")
    if before != after or memory.digest() != before:
        issues.append("le rechargement de la mémoire a modifié le fichier")
    if not presence or not any("vu le commanditaire" in str(event.get("label")) for event in presence):
        issues.append("aucune présence étiquetée")
    missing = [name for name in GESTURES if not any(GESTURES[name]["label"] in str(label) for label in labels)]
    if missing:
        issues.append(f"gestes sans étiquette : {missing}")
    if not gestures:
        issues.append("aucun geste mémorisé")
    if "session" not in recall or "appris" not in recall:
        issues.append(f"rappel incomplet : {recall}")
    import re as _re

    gesture_labels = [label for label in labels if str(label).startswith("geste ")]
    label_sessions = {m.group(1) for label in gesture_labels for m in _re.finditer(r"(S43-\d{8}-\d{6})", str(label))}
    event_sessions = {str(event.get("session")) for event in gestures}
    if len(label_sessions) != 1 or not label_sessions <= event_sessions:
        issues.append(f"sessions des étiquettes {sorted(label_sessions)} absentes des gestes mémorisés {sorted(event_sessions)}")
    for name, row in branch.gestures.items():
        if row["template"].shape != (24, 10):
            issues.append(f"{name} : gabarit {row['template'].shape}")
    return not issues, {"issues": issues, "branch_hash": branch.state_hash(), "saved_hash": blob.get("hash"), "memory_digest": memory.digest(), "memory_unchanged": before == after, "presence_events": len(presence), "gesture_events": len(gestures), "labels": labels, "recall": recall, "session": memory.events[-1].get("session") if memory.events else None}


def test_r7() -> tuple[bool, dict]:
    table = bench()["fusion"]
    issues = []
    refusals = table["rows"].get("refusals", [])
    if len(refusals) != 3:
        issues.append(f"{len(refusals)} refus sur 3")
    kinds = {row["kind"]: row["detail"].get("status") for row in refusals}
    for kind in ("verdict_absent", "base_modifiee", "regression"):
        if kinds.get(kind) != "refusee":
            issues.append(f"{kind} : {kinds.get(kind)}")
    if table["rows"].get("status") != "fusionnee":
        issues.append(f"fusion non acceptée : {table['rows'].get('status')}")
    if table["rows"].get("branch_hash_after") == table["rows"].get("base_hash"):
        issues.append("la fusion acceptée n'a rien changé")
    if (table["rows"].get("similarity_after") or 0) < (table["rows"].get("base_similarity") or 0) - 0.02:
        issues.append("la fusion acceptée a fait baisser la similarité")
    session = make_session()
    try:
        live = session.fusion("lever_bras", "regression")
        if live.get("status") != "refusee" or not live["refusals"][-1].get("refused"):
            issues.append("la porte de régression n'a pas refusé en direct")
        direct = session.fusion("lever_bras", "verdict_absent")
        if direct.get("status") != "refusee":
            issues.append("verdict absent accepté en direct")
    finally:
        end_session(session)
    return not issues, {"issues": issues, "rows": table["rows"], "live": {"regression": live, "verdict_absent": direct}}


def test_r8() -> tuple[bool, dict]:
    import torch

    branch = GestureBranch.load(GESTURE_BRANCH, strict=True)
    blob = torch.load(GESTURE_BRANCH, map_location="cpu", weights_only=False)
    law = branch.validate_origins()
    memory = MemoireSociale(MEMORY)
    codes = set(branch.codes())
    issues = []
    if not law["ok"] or law["unlabeled"] != 0 or law["bad"]:
        issues.append(f"loi 9 incomplète : {law}")
    if law["parameters"] < 1:
        issues.append("aucun paramètre")
    if branch.parameter_count() != law["parameters"]:
        issues.append("compte de paramètres incohérent")
    if not branch.codes() or set(branch.events) - set(branch.codes()):
        issues.append("codes d'événements non restaurés")
    for event in memory.events:
        if int(event.get("code", -1)) not in codes:
            issues.append(f"événement sans code connu : {event.get('kind')}")
    for tool in (TOOL_VOIX, TOOL_OREILLE):
        if tool.get("dans_la_matiere") is not False or "hors matière" not in str(tool.get("loi9")):
            issues.append(f"outil non documenté hors matière : {tool.get('outil')}")
        if int(tool.get("poids_outil_octets", 0)) <= 0:
            issues.append(f"outil sans poids mesurés : {tool.get('outil')}")
    if blob["hash"] != branch.state_hash():
        issues.append("hash non strict")
    return not issues, {"issues": issues, "law9": law, "parameters": branch.parameter_count(), "codes": branch.codes(), "tools": {"voix": TOOL_VOIX, "oreille": TOOL_OREILLE, "poids_dans_la_matiere": 0, "appels": 0}, "branch_hash": branch.state_hash(), "meta": blob.get("meta")}


TESTS = [
    ("T43-R1", 180, test_r1),
    ("T43-R2", 120, test_r2),
    ("T43-R3", 90, test_r3),
    ("T43-R4", 120, test_r4),
    ("T43-R5", 60, test_r5),
    ("T43-R6", 60, test_r6),
    ("T43-R7", 120, test_r7),
    ("T43-R8", 60, test_r8),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Suite S43 ; sans --write, ne modifie aucune preuve")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.write:
        RESULTS.mkdir(parents=True, exist_ok=True)
    suite = {"tests": {}, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "budget_total_s": sum(budget for _name, budget, _fn in TESTS)}
    for name, budget, function in TESTS:
        started = time.perf_counter()
        try:
            ok, details = function()
            error = None
        except Exception as exc:  # a crash is a failed test
            ok, details, error = False, {}, f"{type(exc).__name__}: {exc}"
        wall = round(time.perf_counter() - started, 3)
        suite["tests"][name] = {"ok": bool(ok), "budget_s": budget, "wall_s": wall, "under_budget": wall <= budget, "error": error, "details": details}
        if args.write:
            (RESULTS / f"{name.lower().replace('-', '_')}.json").write_text(json.dumps(suite["tests"][name], indent=2, ensure_ascii=False), encoding="utf-8")
        print(name, "OK" if ok else "FAIL", f"{wall}s / {budget}s", error or "", flush=True)
    suite["all_ok"] = all(row["ok"] for row in suite["tests"].values())
    suite["all_under_budget"] = all(row["under_budget"] for row in suite["tests"].values())
    if args.write:
        (RESULTS / "suite.json").write_text(json.dumps(suite, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_ok": suite["all_ok"], "all_under_budget": suite["all_under_budget"], "results": {name: row["ok"] for name, row in suite["tests"].items()}}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
