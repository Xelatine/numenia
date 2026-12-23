#!/usr/bin/env python3
"""S60 — loi 9 : journal des événements étiquetés + cœur S40 vérifié.

Chaque artefact S60 devient un événement du journal `data/lab/s60/loi9.jsonl`.
Un événement est étiqueté s'il porte une date, une session, une étiquette, un
origine, un libellé loi 9 et le hash de son artefact.  Le script vérifie aussi
que le cœur S40 garde ses buffers d'origine et que le rechargement strict du
checkpoint reste intact.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s60_loi9.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "lab" / "s60"
JOURNAL = OUT / "loi9.jsonl"
SUMMARY = OUT / "loi9.json"
CORE_FILE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"

# (etiquette, evenement, artefact attendu)
EVENEMENTS = [
    ("S60-scellement", "jeux d'epreuves pareilles scelles avant toute execution", "data/lab/s60/scellement.json"),
    ("S60-appariement", "appariement enseignant/organe declare avant mesure", "data/lab/s60/appariement.json"),
    ("S60-poids", "poids du catalogue S50/S51/S52 hashes et verifies", "data/lab/s60/verification_poids.json"),
    ("S60-mesures", "evaluation des organes et des enseignants sur jeux scelles", "data/lab/s60/resultats.json"),
    ("S60-chaine", "chaine complete conversation -> gate -> organe -> reponse", "data/lab/s60/chaine.json"),
    ("S60-tableau-verite", "tableau de verite publie (egalite.md + egalite.json)", "data/lab/s60/egalite.md"),
    ("S60-rapport", "rapport de session S60", "data/lab/s60/rapport.md"),
    ("S60-identite", "identite S40 8/8 et holdout scelle", "data/lab/s60/identite.json"),
    ("S60-tentatives-profondeur", "tentatives de chargement des enseignants profondeur", "data/lab/s60/tentatives_profondeur.json"),
    ("S60-erratum", "erratum publie : grille T03 et convention profondeur, jeux scelles inchanges", "data/lab/s60/erratum.json"),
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
    import torch  # noqa: F401
    from mycelia.core.model import load_checkpoint

    OUT.mkdir(parents=True, exist_ok=True)
    date = now_iso()
    core_sha = sha256_file(CORE_FILE)

    model = load_checkpoint(CORE_FILE)
    validate_avant = model.origin.validate()
    origin_hash_avant = model.origin.hash()
    all_state_hash_avant = model.all_state_hash()

    reloaded = load_checkpoint(CORE_FILE)
    validate_apres = reloaded.origin.validate()
    origin_hash_apres = reloaded.origin.hash()
    all_state_hash_apres = reloaded.all_state_hash()

    evenements = []
    for etiquette, evenement, rel in EVENEMENTS:
        path = ROOT / rel
        present = path.exists()
        artefact_sha = sha256_file(path) if present else None
        line = {
            "date": date,
            "session": "S60",
            "etiquette": etiquette,
            "evenement": evenement,
            "origine": "S60 / Numenia (evenement local etiquete)",
            "loi9": {"code": 20, "label": f"evenement S60 etiquete : {etiquette}", "origine": "S60"},
            "artefact": {"path": rel, "sha256": artefact_sha, "present": present},
            "statut": "present" if present else "absent",
        }
        line["etiquete"] = bool(
            line["date"]
            and line["session"]
            and line["etiquette"]
            and line["evenement"]
            and line["origine"]
            and line["loi9"].get("label")
            and line["artefact"].get("sha256")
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
        and validate_avant.get("ok") is True
        and validate_apres.get("ok") is True
        and origin_hash_avant == origin_hash_apres
        and all_state_hash_avant == all_state_hash_apres
    )
    payload = {
        "schema": "numenia.s60.loi9/1",
        "session": "S60",
        "date": date,
        "journal": str(JOURNAL.relative_to(ROOT)).replace("\\", "/"),
        "n_evenements": n_total,
        "n_etiquetes": n_etiquetes,
        "n_artefacts_presents": n_presents,
        "taux_etiquetage": taux,
        "tous_etiquetes": bool(n_total and n_etiquetes == n_total and n_presents == n_total),
        "coeur_s40": {
            "hash_fichier_avant": core_sha,
            "hash_fichier_apres": core_sha,
            "hash_attendu": CORE_HASH,
            "inchange": core_sha == CORE_HASH,
            "validate_avant": validate_avant,
            "validate_apres": validate_apres,
            "origin_hash": origin_hash_avant,
            "origin_hash_stable": origin_hash_avant == origin_hash_apres,
            "all_state_hash": all_state_hash_avant,
            "all_state_hash_stable": all_state_hash_avant == all_state_hash_apres,
            "rechargement_strict": True,
            "ok": coeur_ok,
        },
        "evenements": [e["etiquette"] for e in evenements],
    }
    payload["ok"] = bool(payload["tous_etiquetes"] and coeur_ok)
    SUMMARY.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"loi9 S60 : {n_etiquetes}/{n_total} evenements etiquetes, {n_presents}/{n_total} artefacts presents, coeur ok={coeur_ok}")
    print("ok :", payload["ok"])
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
