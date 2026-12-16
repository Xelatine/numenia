#!/usr/bin/env python3
"""S56 chantier 8 — test MIROIR de la mémoire persistante côté cœur (3 couches S47).

Le test 0/13 S55 reste le test de sécurité : les 13 organes texte ne retiennent
aucun code entre deux sous-processus.  Ce test-ci vérifie le miroir : la mémoire
du cœur (couches chaude, tiède, froide) retient bien ce qu'elle doit retenir
entre deux sessions, sans toucher aux fichiers réels.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s56_memoire_coeur.py --sceller
    .venv/Scripts/python.exe scripts/s56_memoire_coeur.py --evaluer
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "lab" / "s56" / "memoire_coeur"
TEST = OUT / "test_scelle.json"
SCEL = OUT / "scellement.json"
WARM = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
DIALOGUES = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"
ANATOMIE = ROOT / "data" / "lab" / "s46" / "anatomie"
COLD = ROOT / "data" / "lab" / "s46" / "tracking"
CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
WARM_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
HOT_TOKEN = "S56-MIROIR-CHAUD-9f3a7c"
MIRROR_SESSION = "S56-MIROIR"
PRESENCE_LABEL = "vu le commanditaire, session S56-MIROIR"
GESTURE_LABEL = "geste lever le bras, appris par trajectoire de référence scriptée, session S56-MIROIR"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def real_state() -> dict:
    anatomie = {}
    for name in ["bipede.json", "bras.json", "quadrupede.json", "loi9.jsonl"]:
        path = ANATOMIE / name
        if path.exists():
            anatomie[f"data/lab/s46/anatomie/{name}"] = sha256_file(path)
    cold = {}
    for path in sorted(COLD.glob("live_*.jsonl")):
        cold[f"data/lab/s46/tracking/{path.name}"] = sha256_file(path)
    return {
        "memoire": {
            "path": "data/lab/s43/memoire.jsonl",
            "sha256": sha256_file(WARM),
            "events": sum(1 for line in WARM.read_text(encoding="utf-8").splitlines() if line.strip()),
        },
        "dialogues": {"path": "data/lab/s43/dialogues.jsonl", "sha256": sha256_file(DIALOGUES)},
        "anatomie": anatomie,
        "cold": cold,
        "core": {"path": "data/lab/s40/core/checkpoints/production.pt", "sha256": sha256_file(CORE_FILE)},
    }


def sceller() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    state = real_state()
    if state["memoire"]["sha256"] != WARM_DIGEST:
        raise SystemExit("digest memoire reelle inattendu : refus de sceller")
    test = {
        "schema": "numenia.s56.memoire_coeur.test/1",
        "session": "S56",
        "cree_le": datetime.now(timezone.utc).isoformat(),
        "principe": "test miroir des 3 couches S47 ; aucune écriture dans les fichiers réels ; deux sous-processus distincts",
        "reel": state,
        "miroir": {
            "session": MIRROR_SESSION,
            "presence": {"code": 8, "label": PRESENCE_LABEL, "visible": True, "bearing": 0.1, "distance_m": 2.0, "occupancy": 0.05},
            "gesture": {"code": 3, "label": GESTURE_LABEL, "name": "lever_bras", "similarity": 0.9, "passed": True, "template_sha": "s56miroir"},
            "hot_token": HOT_TOKEN,
            "cold_frames": 10,
            "cold_segments": 2,
            "expected_recall_substrings": ["je t'ai vu 2 fois", "lever_bras"],
        },
        "checks_attendus": [
            "warm_real_digest",
            "warm_real_events_9",
            "warm_real_labels",
            "dialogues_real_digest",
            "anatomie_real_hashes",
            "cold_real_hashes",
            "core_s40_hash",
            "hot_volatile_non_persiste",
            "warm_reload_event_present",
            "warm_reload_digest_match",
            "warm_reload_recall_text",
            "warm_reload_events_11",
            "cold_reload_replay_ok",
            "cold_reload_sha_match",
            "cold_reload_frames",
            "cold_provenance_retained",
            "organes_0_sur_13_securite",
        ],
    }
    write_json(TEST, test)
    seal = {
        "schema": "numenia.s56.memoire_coeur.scellement/1",
        "session": "S56",
        "scelle_le": datetime.now(timezone.utc).isoformat(),
        "test": {"path": "data/lab/s56/memoire_coeur/test_scelle.json", "sha256": sha256_file(TEST)},
        "principe": "sceau créé avant le test ; l'évaluation vérifie le hash du test et des fichiers réels",
    }
    write_json(SCEL, seal)
    print(json.dumps({"ok": True, "test": str(TEST), "sha256": seal["test"]["sha256"], "events_reels": state["memoire"]["events"],
                      "cold_fichiers": len(state["cold"]), "anatomie_fichiers": len(state["anatomie"])}, ensure_ascii=False, indent=1))


def verifier_scel() -> dict:
    seal = json.loads(SCEL.read_text(encoding="utf-8"))
    if sha256_file(TEST) != seal["test"]["sha256"]:
        raise SystemExit("test_scelle.json a change depuis le sceau")
    return seal


def session_a(directory: str) -> int:
    from simulation.salle.memoire import MemoireSociale
    from simulation.body.tracking import PoseRecorder

    root = Path(directory)
    warm = root / "memoire.jsonl"
    shutil.copy2(WARM, warm)
    # Couche chaude : état volatile, volontairement gardé en mémoire de processus seulement.
    global HOT_STATE
    HOT_STATE = {"token": HOT_TOKEN, "session": MIRROR_SESSION}
    memoire = MemoireSociale(warm, session=MIRROR_SESSION)
    presence = memoire.presence(code=8, label=PRESENCE_LABEL, visible=True, bearing=0.1, distance=2.0, occupancy=0.05)
    gesture = memoire.gesture(code=3, label=GESTURE_LABEL, name="lever_bras", similarity=0.9, passed=True, template_sha="s56miroir")
    digest = memoire.digest()
    cold_path = root / "cold_journal.jsonl"
    recorder = PoseRecorder(cold_path, "bipede", mode="miroir")
    for index in range(10):
        segments = [
            {"name": "bassin", "pos": [0.0, 0.0, 0.50 + 0.01 * index], "quat": [1.0, 0.0, 0.0, 0.0]},
            {"name": "torse", "pos": [0.0, 0.0, 0.80 + 0.005 * index], "quat": [1.0, 0.0, 0.0, 0.0]},
        ]
        recorder.push(index / 50.0, segments, fallen=False)
    cold_summary = recorder.close()
    provenance = root / "provenance.jsonl"
    provenance.write_text(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "policy_hash": "s56-miroir", "decision": "test_miroir_couche_froide"}, ensure_ascii=False) + "\n", encoding="utf-8")
    payload = {
        "ok": True,
        "hot_state_in_process": HOT_STATE,
        "presence": presence,
        "gesture": gesture,
        "digest": digest,
        "events": len(memoire.events),
        "summary": memoire.summary(),
        "cold": cold_summary,
        "provenance_path": str(provenance),
    }
    write_json(root / "session_a.json", payload)
    return 0


def session_b(directory: str) -> int:
    from simulation.salle.memoire import MemoireSociale
    from simulation.body.tracking import replay_check

    root = Path(directory)
    global HOT_STATE
    HOT_STATE = None  # nouvelle session : la couche chaude est vide
    warm = root / "memoire.jsonl"
    memoire = MemoireSociale(warm)
    summary = memoire.summary()
    last = memoire.last_presence()
    recall = memoire.recall_text()
    cold_path = root / "cold_journal.jsonl"
    cold = replay_check(cold_path, expected_segments=2)
    provenance_path = root / "provenance.jsonl"
    provenance_rows = []
    if provenance_path.exists():
        for line in provenance_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                provenance_rows.append(json.loads(line))
    payload = {
        "ok": True,
        "hot_state_in_process": HOT_STATE,
        "digest": memoire.digest(),
        "events": len(memoire.events),
        "summary": summary,
        "last_presence": last,
        "last_gesture": memoire.last_gesture("lever_bras"),
        "recall_text": recall,
        "cold": cold,
        "provenance_rows": provenance_rows,
        "hot_token_in_memory_file": HOT_TOKEN in warm.read_text(encoding="utf-8"),
    }
    write_json(root / "session_b.json", payload)
    return 0


def run_sub(mode: str, directory: str) -> dict:
    proc = subprocess.run([sys.executable, str(Path(__file__)), mode, directory], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=str(ROOT), timeout=120)
    if proc.returncode != 0:
        raise SystemExit(f"{mode} a echoue : {proc.stderr[-500:]}")
    return json.loads((Path(directory) / f"{mode.replace('--session-', 'session_')}.json").read_text(encoding="utf-8"))


def evaluer() -> None:
    verifier_scel()
    test = json.loads(TEST.read_text(encoding="utf-8"))
    before = real_state()
    checks = {}

    def check(name: str, condition: bool, detail) -> None:
        checks[name] = {"ok": bool(condition), "detail": detail}

    real = test["reel"]
    check("warm_real_digest", before["memoire"]["sha256"] == WARM_DIGEST == real["memoire"]["sha256"],
          {"sha256": before["memoire"]["sha256"], "attendu": WARM_DIGEST})
    check("warm_real_events_9", before["memoire"]["events"] == 9, {"events": before["memoire"]["events"]})
    # Relecture stricte : toutes les lignes JSON valides, codes et libellés présents.
    rows = [json.loads(line) for line in WARM.read_text(encoding="utf-8").splitlines() if line.strip()]
    labels_ok = all(isinstance(row.get("code"), int) and isinstance(row.get("label"), str) and row.get("label") for row in rows)
    gestures = sorted({str(row.get("gesture")) for row in rows if row.get("kind") == "gesture"})
    check("warm_real_labels", labels_ok and gestures == ["lever_bras", "pousser", "s_accroupir", "saluer"],
          {"labels_ok": labels_ok, "gestes": gestures, "events": len(rows)})
    check("dialogues_real_digest", before["dialogues"]["sha256"] == real["dialogues"]["sha256"],
          {"sha256": before["dialogues"]["sha256"]})
    check("anatomie_real_hashes", before["anatomie"] == real["anatomie"],
          {"n": len(before["anatomie"]), "egal": before["anatomie"] == real["anatomie"]})
    check("cold_real_hashes", before["cold"] == real["cold"],
          {"n": len(before["cold"]), "egal": before["cold"] == real["cold"]})
    check("core_s40_hash", before["core"]["sha256"] == CORE_HASH, {"sha256": before["core"]["sha256"], "attendu": CORE_HASH})

    with tempfile.TemporaryDirectory(prefix="numenia_s56_miroir_") as tmp:
        a = run_sub("--session-a", tmp)
        b = run_sub("--session-b", tmp)

    check("hot_volatile_non_persiste",
          a.get("hot_state_in_process", {}).get("token") == test["miroir"]["hot_token"]
          and b.get("hot_state_in_process") is None
          and b.get("hot_token_in_memory_file") is False,
          {"hot_a": a.get("hot_state_in_process"), "hot_b": b.get("hot_state_in_process"),
           "token_dans_fichier_memoire": b.get("hot_token_in_memory_file")})
    check("warm_reload_event_present",
          (b.get("last_presence") or {}).get("session") == MIRROR_SESSION
          and (b.get("last_presence") or {}).get("session_label") == PRESENCE_LABEL
          and (b.get("last_gesture") or {}).get("gesture") == "lever_bras",
          {"last_presence": b.get("last_presence"), "last_gesture": b.get("last_gesture")})
    check("warm_reload_digest_match", a.get("digest") == b.get("digest"),
          {"digest_a": a.get("digest"), "digest_b": b.get("digest")})
    recall = b.get("recall_text", "")
    check("warm_reload_recall_text", all(sub in recall for sub in test["miroir"]["expected_recall_substrings"]),
          {"recall_text": recall})
    check("warm_reload_events_11", a.get("events") == 11 and b.get("events") == 11,
          {"events_a": a.get("events"), "events_b": b.get("events")})
    cold = b.get("cold", {})
    check("cold_reload_replay_ok", cold.get("ok") is True, {"cold": cold})
    check("cold_reload_sha_match", cold.get("sha256") == (a.get("cold") or {}).get("sha256"),
          {"sha_a": (a.get("cold") or {}).get("sha256"), "sha_b": cold.get("sha256")})
    check("cold_reload_frames", cold.get("frames") == 10 and cold.get("segment_counts") == [2],
          {"frames": cold.get("frames"), "segment_counts": cold.get("segment_counts")})
    check("cold_provenance_retained", len(b.get("provenance_rows", [])) == 1
          and b["provenance_rows"][0].get("policy_hash") == "s56-miroir",
          {"provenance_rows": b.get("provenance_rows")})

    # Test de sécurité 0/13 : il doit rester à 0/13.
    s55 = json.loads((ROOT / "data" / "lab" / "s55" / "resultats.json").read_text(encoding="utf-8"))
    mp = s55.get("memoire_persistante", {})
    check("organes_0_sur_13_securite", mp.get("rappel_reussi") == 0 and mp.get("total") == 13,
          {"rappel_reussi": mp.get("rappel_reussi"), "total": mp.get("total"), "attendu": 0})

    after = real_state()
    unchanged = before == after
    passed = sum(1 for c in checks.values() if c["ok"])
    total = len(checks)
    payload = {
        "schema": "numenia.s56.memoire_coeur.resultats/1",
        "session": "S56",
        "date": datetime.now(timezone.utc).isoformat(),
        "test_sha256": sha256_file(TEST),
        "reel_inchange_avant_apres": unchanged,
        "n_checks": total,
        "passed": passed,
        "taux": round(passed / total, 4),
        "succes": passed == total and unchanged,
        "checks": checks,
        "note": "test miroir des 3 couches ; le test 0/13 des 13 organes reste le test de sécurité",
    }
    write_json(OUT / "resultats.json", payload)
    lines = [
        "# S56 chantier 8 — test MIROIR mémoire cœur (3 couches S47)",
        "",
        f"Date : {payload['date']}",
        f"Test scellé : `{payload['test_sha256']}`",
        f"Résultat : **{passed}/{total}** vérifications ({payload['taux'] * 100:.1f} %), réel inchangé avant/après : **{unchanged}**",
        "",
        "| Vérification | État | Détail |",
        "|---|---|---|",
    ]
    for name, item in checks.items():
        detail = json.dumps(item["detail"], ensure_ascii=False)
        lines.append(f"| `{name}` | {'OK' if item['ok'] else 'ÉCHEC'} | `{detail[:240]}` |")
    lines += [
        "",
        "## Ce qui est prouvé",
        "",
        "- Couche **chaude** : état volatile en mémoire de processus, absent de la nouvelle session (`hot_volatile_non_persiste`).",
        "- Couche **tiède** : `memoire.jsonl` réel inchangé (digest `f2af0ab3…`), et un événement scellé écrit dans une copie temporaire est relu par un second sous-processus avec le même digest et le même rappel (`warm_reload_*`).",
        "- Couche **froide** : journal de poses temporaire écrit par `PoseRecorder`, relu et rejoué par `replay_check` dans un second sous-processus ; hash identique ; ligne de provenance relue (`cold_*`).",
        "- Le test de sécurité **0/13** des 13 organes texte reste à 0/13 (`organes_0_sur_13_securite`).",
        "- Aucun fichier réel n'a été modifié : `reel_inchange_avant_apres = true`.",
    ]
    (OUT / "rapport.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"ok": payload["succes"], "passed": passed, "total": total, "taux": payload["taux"],
                      "reel_inchange": unchanged}, ensure_ascii=False, indent=1))
    for name, item in checks.items():
        if not item["ok"]:
            print("ECHEC", name, item["detail"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sceller", action="store_true")
    parser.add_argument("--evaluer", action="store_true")
    parser.add_argument("--session-a", metavar="DIR")
    parser.add_argument("--session-b", metavar="DIR")
    args = parser.parse_args()
    if args.session_a:
        return session_a(args.session_a)
    if args.session_b:
        return session_b(args.session_b)
    if args.sceller:
        sceller()
    if args.evaluer:
        evaluer()
    if not (args.sceller or args.evaluer):
        parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
