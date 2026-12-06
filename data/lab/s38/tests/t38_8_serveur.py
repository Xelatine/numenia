#!/usr/bin/env python3
"""T38-8 — test HTTP réel du serveur 127.0.0.1:8768.

Le test parle au serveur déjà lancé, jamais à un client Flask en mémoire : c'est
le port, le health et le cycle HTTP qui sont jugés.  Il laisse une entrée de
journal réelle, avec son budget mesuré.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
LAB = ROOT / "data" / "lab" / "s38"
BASE = "http://127.0.0.1:8768"
STAMP = time.strftime("%Y%m%dT%H%M%S")
EXPECTED = f"S38-{STAMP}"
FACT = f"je m'appelle {EXPECTED}"
QUESTION = "comment je m'appelle ?"


def call(path: str, body: dict | None = None, timeout: float = 10.0):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        BASE + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def record(test_id: str, measure: dict) -> None:
    path = LAB / "budget.json"
    blob = json.loads(path.read_text(encoding="utf-8"))
    for item in blob["tests"]:
        if item["id"] == test_id:
            item["mesure"] = measure
            item["statut"] = "execute" if measure.get("ok") else "ecarte"
    blob["etat"] = "execution_en_cours"
    path.write_text(json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    started = time.perf_counter()
    result: dict = {
        "schema": "numenia.s38.test/1",
        "test": "T38-8",
        "titre": "Serveur local 127.0.0.1:8768",
        "juge": "health 200, chat avec fait, proposition, verdict oui, rappel original avec étiquette",
        "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "graine": 42,
        "base_url": BASE,
        "fait": FACT,
        "attendu": EXPECTED,
        "premiere_mesure": {
            "quand": "2026-12-06T00:16:05",
            "verdict": "ÉCARTÉE",
            "raison": "une question « comment je m'appelle ? » apprenait la valeur « ? » ; le prétest a refusé la fusion",
            "delta": 2,
            "statut_verdict": "refusee_automatiquement",
            "source": "log de session, JSON final écrasé par la re-mesure ; le défaut n°1 le documente",
            "correction": "parse_facts refuse toute chaîne contenant « ? » ; fait unique par exécution ensuite",
        },
    }
    try:
        health_status, health = call("/health")
        session_status, session = call("/api/session", {})
        chat_status, chat = call("/api/chat", {"session_id": session["session_id"], "message": FACT})
        question_status, question = call("/api/chat", {"session_id": session["session_id"], "message": QUESTION})
        proposal_status, proposal = call("/api/fusion/propose", {"session_id": session["session_id"]})
        verdict_status, verdict = call(
            "/api/fusion/verdict", {"session_id": session["session_id"], "verdict": "oui"}
        )
        second_status, second = call("/api/session", {})
        after_status, after = call("/api/chat", {"session_id": second["session_id"], "message": QUESTION})
        journal_status, journal = call("/api/journal")
        ok = (
            health_status == 200
            and health.get("ok") is True
            and health.get("host") == "127.0.0.1"
            and health.get("port") == 8768
            and health.get("floor", {}).get("justes") == 1418
            and session_status == 200
            and chat_status == 200
            and question_status == 200
            and question.get("answer") == EXPECTED
            and "conversation du" in question.get("origin", "")
            and proposal_status == 200
            and proposal.get("delta") == 1
            and proposal.get("tests", {}).get("tenu") is True
            and verdict_status == 200
            and verdict.get("statut") == "fusionnee"
            and verdict.get("nb_connexions_transferees") == 1
            and after_status == 200
            and after.get("answer") == EXPECTED
            and "conversation du" in after.get("origin", "")
            and journal_status == 200
            and any(item.get("statut") == "fusionnee" for item in journal.get("entries", []))
        )
        result.update(
            {
                "plancher_1418": health.get("floor"),
                "verdict": "FERME" if ok else "ÉCARTÉE",
                "raison": "health 200, cycle HTTP complet, rappel original avec étiquette"
                if ok else "une étape HTTP a échoué",
                "http": {
                    "health": {"status": health_status, "body": health},
                    "session": {"status": session_status, "body": session},
                    "chat_fait": {"status": chat_status, "body": chat},
                    "chat_question": {"status": question_status, "body": question},
                    "proposition": {"status": proposal_status, "body": proposal},
                    "verdict": {"status": verdict_status, "body": verdict},
                    "session_apres": {"status": second_status, "body": second},
                    "chat_apres": {"status": after_status, "body": after},
                    "journal": {"status": journal_status, "entries": len(journal.get("entries", []))},
                },
                "limites": [
                    "un seul cycle HTTP, une seule session de test",
                    "le test laisse volontairement une entrée réelle dans le journal",
                    "le fait est unique par exécution (timestamp) pour rester rejouable",
                ],
            }
        )
    except Exception as exc:  # noqa: BLE001 - serveur absent = résultat
        result.update(
            {
                "verdict": "ÉCARTÉE",
                "raison": f"{type(exc).__name__}: {exc}",
                "plancher_1418": {"n": 0, "justes": 0, "tenu": False},
                "limites": ["serveur non joignable au moment du test"],
            }
        )
    elapsed = time.perf_counter() - started
    result["budget_mesure"] = {
        "secondes": round(elapsed, 3),
        "pas": 0,
        "parametres": 0,
        "telecharges_octets": 0,
    }
    path = LAB / "tests" / "t38_8.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record("T38-8", {"ok": result["verdict"] == "FERME", "secondes": round(elapsed, 3), "pas": 0, "parametres": 0, "telecharges_octets": 0})
    print("T38-8", result["verdict"], result["raison"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
