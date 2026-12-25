#!/usr/bin/env python3
"""S67 — socle de l'apprentissage : deux moteurs, mesures publiees, loi 9, hors ligne.

Aucune dependance reseau.  Chaque mecanisme publie SA metrique et son journal.
La fiche du constructeur n'entre JAMAIS dans un dataset d'entrainement.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "data" / "lab" / "s67"
LAB_S64 = ROOT / "data" / "lab" / "s64"
LAB_S66 = ROOT / "data" / "lab" / "s66"
SESSION = "S67"
BASELINE_S66 = "59571c6"
ORIGIN_ATTENDU = "d53b8bd"
S43_MEMOIRE_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
S43_DIALOGUES_DIGEST = "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"
S40_CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
S64_JOURNAL_HASH = "da071e20e12c49cd50d875c94911558f0ca82db6697bb68f0674439a9799845d"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_file(path) -> str | None:
    p = Path(path)
    if not p.exists() or not p.is_file():
        return None
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def sha256_texte(texte: str) -> str:
    return hashlib.sha256(str(texte).encode("utf-8")).hexdigest()


def sha256_objet(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, payload) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load_yaml(path, default=None):
    try:
        import yaml

        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def lire_jsonl(path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for raw in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def ecrire_jsonl(path, lignes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for ligne in lignes:
            fh.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def ajouter_jsonl(path, ligne: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def rel(path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def norm(texte) -> str:
    t = unicodedata.normalize("NFKD", str(texte or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def mots(texte) -> list[str]:
    return [m for m in norm(texte).split() if m]


def journaliser(etiquette: str, evenement: str, artefacts=None, extra=None, lab=None) -> dict:
    """Journal loi 9 S67, separe du journal S64 (hash S64 preserve)."""
    lab = Path(lab) if lab else LAB
    lab.mkdir(parents=True, exist_ok=True)
    p = lab / "journal_loi9.jsonl"
    ligne = {
        "date": now_iso(),
        "session": SESSION,
        "etiquette": etiquette,
        "evenement": evenement,
        "origine": "S67 / apprentissage Numenia (greffe + experience)",
        "loi9": {"code": 20, "label": f"evenement S67 : {etiquette}", "origine": "S67"},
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
        "schema": "numenia.s67.apprentissage.partie/1",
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


def run(cmd: list[str], timeout: int | None = 420, cwd=None, env: dict | None = None) -> dict:
    p = subprocess.run(
        [sys.executable, *cmd],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )
    return {"code": p.returncode, "sortie": (p.stdout or "").strip(), "erreur": (p.stderr or "").strip()[-800:]}


def git(*args: str) -> tuple[int, str, str]:
    p = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


class Chrono:
    def __init__(self):
        self.t0 = time.perf_counter()

    def ms(self) -> float:
        return round((time.perf_counter() - self.t0) * 1000.0, 3)
