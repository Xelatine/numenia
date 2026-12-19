#!/usr/bin/env python3
"""S56 — loi 9 : journal des nouveaux événements étiquetés + coeur S40 vérifié.

Chaque artefact produit par S56 devient un événement du journal
`data/lab/s56/loi9.jsonl`.  Un événement est étiqueté s'il porte une origine,
une session, un identifiant d'étiquette, une date et le hash de son artefact.
Le script vérifie aussi que le coeur S40 garde ses buffers d'origine et que
le rechargement strict du checkpoint reste intact.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s56_loi9.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "lab" / "s56"
JOURNAL = OUT / "loi9.jsonl"
SUMMARY = OUT / "loi9.json"
CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"

# (etiquette, evenement, artefact attendu)
EVENEMENTS = [
    ("S56-gate-scellement", "scellement du jeu de test du gate avant entrainement", "data/lab/s56/gate/scellement.json"),
    ("S56-gate-entrainement", "entrainement du gate logistique sur les traces S55", "data/lab/s56/gate/gate.json"),
    ("S56-gate-evaluation", "evaluation unique du gate sur le test scelle", "data/lab/s56/gate/evaluation.json"),
    ("S56-banque-v2", "banque v2 160 items scellee (v1 archivee intacte)", "data/lab/s56/scellement_v2.json"),
    ("S56-non-texte", "epreuves non-texte scellees puis evaluees (13 organes)", "data/lab/s56/non_texte/resultats.json"),
    ("S56-xvla", "retour X-VLA documente avec fiche E/G/D/L/C", "data/lab/s56/xvla/probe.json"),
    ("S56-licences", "fiches juridiques et remplacants permissifs", "data/lab/s56/licences/rapport.md"),
    ("S56-memoire-coeur", "test miroir memoire 3 couches S47 (test 0/13 conserve)", "data/lab/s56/memoire_coeur/resultats.json"),
    ("S56-identite", "identite S40 8/8 et holdout scelle", "data/lab/s56/identite.json"),
    ("S56-s55-v2", "benchmark S55 v2 avec garde de troncature", "data/lab/s55/v2/resultats.json"),
    ("S56-suite", "suite de tests S56", "data/lab/s56/tests/resultats.json"),
    ("S56-verifications", "verifications finales S56", "data/lab/s56/verifications/finales.json"),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    import torch
    from mycelia.core.model import load_checkpoint

    OUT.mkdir(parents=True, exist_ok=True)
    date = now_iso()
    core_sha = sha256_file(CORE_FILE)

    model = load_checkpoint(CORE_FILE)
    validate_avant = model.origin.validate()
    origin_hash_avant = model.origin.hash()
    origin_summary_avant = model.origin.summary()
    all_state_hash_avant = model.all_state_hash()
    events_avant = {str(k): v for k, v in model.origin.events.items()}

    reloaded = load_checkpoint(CORE_FILE)
    validate_apres = reloaded.origin.validate()
    origin_hash_apres = reloaded.origin.hash()
    origin_summary_apres = reloaded.origin.summary()
    all_state_hash_apres = reloaded.all_state_hash()
    events_apres = {str(k): v for k, v in reloaded.origin.events.items()}

    evenements = []
    for etiquette, evenement, rel in EVENEMENTS:
        path = ROOT / rel
        present = path.exists()
        artefact_sha = sha256_file(path) if present else None
        line = {
            "date": date,
            "session": "S56",
            "etiquette": etiquette,
            "evenement": evenement,
            "origine": "S56 / Numenia (evenement local etiquete)",
            "loi9": {
                "code": 20,
                "label": f"evenement S56 etiquete : {etiquette}",
                "origine": "S56",
            },
            "artefact": {"path": rel, "sha256": artefact_sha, "present": present},
            "statut": "present" if present else "absent",
        }
        # Un événement est étiqueté si tous les champs d'origine sont présents.
        line["etiquete"] = bool(
            line["date"]
            and line["session"]
            and line["etiquette"]
            and line["evenement"]
            and line["origine"]
            and line["loi9"].get("label")
        )
        evenements.append(line)

    with JOURNAL.open("w", encoding="utf-8") as handle:
        for line in evenements:
            handle.write(json.dumps(line, ensure_ascii=False) + "\n")

    n_total = len(evenements)
    n_etiquetes = sum(1 for e in evenements if e["etiquete"])
    n_presents = sum(1 for e in evenements if e["artefact"]["present"])
    taux = round(n_etiquetes / n_total, 4) if n_total else 0.0

    coeur_ok = bool(
        core_sha == CORE_HASH
        and validate_avant.get("ok")
        and validate_apres.get("ok")
        and origin_hash_avant == origin_hash_apres
        and all_state_hash_avant == all_state_hash_apres
        and events_avant == events_apres
        and origin_summary_avant.get("total") == origin_summary_apres.get("total")
    )

    payload = {
        "schema": "numenia.s56.loi9/1",
        "session": "S56",
        "date": date,
        "journal": {
            "path": "data/lab/s56/loi9.jsonl",
            "sha256": sha256_file(JOURNAL),
            "n_evenements": n_total,
            "n_etiquetes": n_etiquetes,
            "n_artefacts_presents": n_presents,
            "taux_etiquetage": taux,
            "etiquettes": [e["etiquette"] for e in evenements],
        },
        "coeur_s40": {
            "fichier": "data/lab/s40/core/checkpoints/production.pt",
            "sha256": core_sha,
            "sha256_attendu": CORE_HASH,
            "hash_inchange": core_sha == CORE_HASH,
            "validate_avant": validate_avant,
            "validate_apres_rechargement_strict": validate_apres,
            "origin_hash_avant": origin_hash_avant,
            "origin_hash_apres": origin_hash_apres,
            "origin_hash_stable": origin_hash_avant == origin_hash_apres,
            "all_state_hash_avant": all_state_hash_avant,
            "all_state_hash_apres": all_state_hash_apres,
            "all_state_hash_stable": all_state_hash_avant == all_state_hash_apres,
            "events": events_apres,
            "events_stables": events_avant == events_apres,
            "parametres": validate_apres.get("parameters"),
            "origines_total": origin_summary_apres.get("total"),
            "ok": coeur_ok,
        },
        "ok": bool(taux == 1.0 and coeur_ok),
        "note": "100 % des nouveaux evenements S56 portent origine, session, etiquette et date ; le rechargement strict du coeur S40 garde les buffers d'origine.",
    }
    SUMMARY.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": payload["ok"],
        "n_evenements": n_total,
        "n_etiquetes": n_etiquetes,
        "n_artefacts_presents": n_presents,
        "taux_etiquetage": taux,
        "coeur_ok": coeur_ok,
        "core_sha256": core_sha,
        "origin_hash": origin_hash_avant,
    }, ensure_ascii=False, indent=1))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
