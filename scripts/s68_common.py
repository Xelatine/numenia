#!/usr/bin/env python3
"""S68 — socle : nuits reelles, compteur, LoRA approfondi, dettes. 100 % hors ligne.

La fiche du constructeur n'entre JAMAIS dans un dataset.  Les sondes du compteur
sont TOUJOURS renouvelees et tenues a l'ecart.  Aucun push.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as S67  # noqa: E402

LAB = ROOT / "data" / "lab" / "s68"
LAB_S67 = ROOT / "data" / "lab" / "s67"
SESSION = "S68"
BASELINE_S67 = "b2772d8"
ORIGIN_ATTENDU = "d53b8bd"
S40_CORE_HASH = S67.S40_CORE_HASH
S64_JOURNAL_HASH = S67.S64_JOURNAL_HASH
S43_MEMOIRE_DIGEST = S67.S43_MEMOIRE_DIGEST
S43_DIALOGUES_DIGEST = S67.S43_DIALOGUES_DIGEST

now_iso = S67.now_iso
sha256_file = S67.sha256_file
sha256_texte = S67.sha256_texte
sha256_objet = S67.sha256_objet
load_json = S67.load_json
write_json = S67.write_json
load_yaml = S67.load_yaml
lire_jsonl = S67.lire_jsonl
ecrire_jsonl = S67.ecrire_jsonl
ajouter_jsonl = S67.ajouter_jsonl
rel = S67.rel
norm = S67.norm
mots = S67.mots
run = S67.run
git = S67.git


def journaliser(etiquette: str, evenement: str, artefacts=None, extra=None, lab=None) -> dict:
    """Journal loi 9 S68, separe du journal S64 (hash S64 preserve) et du journal S67."""
    lab = Path(lab) if lab else LAB
    lab.mkdir(parents=True, exist_ok=True)
    p = lab / "journal_loi9.jsonl"
    ligne = {
        "date": now_iso(),
        "session": SESSION,
        "etiquette": etiquette,
        "evenement": evenement,
        "origine": "S68 / consolidation reelle, compteur, LoRA approfondi, dettes",
        "loi9": {"code": 20, "label": f"evenement S68 : {etiquette}", "origine": "S68"},
        "artefacts": [{"path": rel(a), "sha256": sha256_file(a)} for a in (artefacts or [])],
    }
    if extra:
        ligne["extra"] = extra
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return ligne


def controle(cid: str, libelle: str, statut: str, gravite: str | None, methode: str, preuve=None, proposition=None) -> dict:
    assert statut in ("PASS", "ECHEC", "DETTE")
    return {
        "id": cid,
        "libelle": libelle,
        "statut": statut,
        "gravite": gravite if statut != "PASS" else None,
        "methode_independante": methode,
        "preuve": preuve if preuve is not None else {},
        "proposition": proposition if statut != "PASS" else None,
    }


def partie(partie_id: str, titre: str, methode: str, controles: list[dict], notes=None) -> dict:
    echecs = [c for c in controles if c["statut"] == "ECHEC"]
    dettes = [c for c in controles if c["statut"] == "DETTE"]
    passes = [c for c in controles if c["statut"] == "PASS"]
    return {
        "schema": "numenia.s68.partie/1",
        "session": SESSION,
        "partie": partie_id,
        "titre": titre,
        "date": now_iso(),
        "methode_independante": methode,
        "ok": len(echecs) == 0,
        "n_controles": len(controles),
        "n_pass": len(passes),
        "n_echec": len(echecs),
        "n_dette": len(dettes),
        "echecs": [c["id"] for c in echecs],
        "dettes": [c["id"] for c in dettes],
        "controles": controles,
        "notes": notes or [],
    }


def sauver(nom: str, res: dict) -> Path:
    LAB.mkdir(parents=True, exist_ok=True)
    p = LAB / f"{nom}.json"
    write_json(p, res)
    return p


class Chrono:
    def __init__(self):
        self.t0 = time.perf_counter()

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000.0, 3)
