#!/usr/bin/env python3
"""S66 — socle de la réparation : contre-tests indépendants, hors ligne, loi 9."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "data" / "lab" / "s66"
LAB_S64 = ROOT / "data" / "lab" / "s64"
PREUVES = LAB / "preuves_visuelles"
SESSION = "S66"
BASELINE_S64 = "ddb47ff"
BASE_S65 = "49226b9"
ORIGIN_ATTENDU = "d53b8bd"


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
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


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


def rel(path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def norm(texte) -> str:
    import re
    import unicodedata

    t = unicodedata.normalize("NFKD", str(texte or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def run(cmd: list[str], timeout: int | None = 180, cwd=None) -> dict:
    p = subprocess.run(
        [sys.executable, *cmd],
        cwd=str(cwd or ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return {"code": p.returncode, "sortie": (p.stdout or "").strip(), "erreur": (p.stderr or "").strip()[-800:]}


def git(*args: str) -> tuple[int, str, str]:
    p = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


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
        "schema": "numenia.s66.reparation.partie/1",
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
    p = LAB / f"partie_{nom}.json"
    write_json(p, res)
    return p


def journaliser(etiquette: str, evenement: str, artefacts=None, extra=None) -> dict:
    """Journal loi 9 S66 (séparé du journal S64 pour ne pas invalider sa biographie)."""
    LAB.mkdir(parents=True, exist_ok=True)
    p = LAB / "journal_loi9.jsonl"
    ligne = {
        "date": now_iso(),
        "session": SESSION,
        "etiquette": etiquette,
        "evenement": evenement,
        "origine": "S66 / reparation Numenia",
        "loi9": {"code": 20, "label": f"evenement S66 : {etiquette}", "origine": "S66"},
        "artefacts": [{"path": rel(a), "sha256": sha256_file(a)} for a in (artefacts or [])],
    }
    if extra:
        ligne["extra"] = extra
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return ligne
