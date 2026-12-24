#!/usr/bin/env python3
"""S64 — socle commun de la naissance (100 % hors ligne, loi 9, sans pression de duree).

La naissance n'ecrit aucun lore invente : chaque fait de biographie cite sa
source (journal loi 9 + hash).  La memoire conversationnelle et le graphe S43
ne sont jamais modifies : la biographie est un NOUVEAU fichier.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "data" / "lab" / "s64"
CONFIGS = ROOT / "configs" / "s64"
CONSTRUCTEUR_DIR = ROOT / "data" / "constructeur"
OEUVRES = ROOT / "data" / "oeuvres"
JOURNAL = LAB / "journal.jsonl"

S40 = ROOT / "data" / "lab" / "s40"
S40_IDENTITY_EVAL = S40 / "core" / "identity_eval.json"
S40_IDENTITY_HOLDOUT = S40 / "core" / "identity_eval_holdout_s40.json"
S61_JOURNAL = ROOT / "data" / "lab" / "s61" / "journal.jsonl"
S62_JOURNAL = ROOT / "data" / "lab" / "s62" / "journal.jsonl"

# Memoire et graphe S43 : digests attendus, jamais reecrits.
MEMOIRE = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"
DIALOGUES = ROOT / "data" / "lab" / "s43" / "dialogues.jsonl"
MEMOIRE_DIGEST = "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"
DIALOGUES_DIGEST = "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"

# Coeur S40 : jamais modifie (l'enfance est archivee, pas effacee).
CORE = S40 / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
MATIERE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"

ORIGIN_ATTENDU = "d53b8bd"
SESSION = "S64"
REGLE_TEMPS = "un verdict rendu en 5 minutes est suspect — un verdict rendu après une nuit est normal"
REGLE_CONSTITUTION = (
    "la vitesse n'est pas une vertu, la minutie en est une ; "
    "un refus sans tentatives documentees est un abandon, pas un verdict ; "
    "un diagnostic absent est une quarantaine infinie deguisee"
)
PHRASE_NAISSANCE = (
    "Numenia est née : elle sait d'où elle vient, qui l'a construite, comment elle parle — "
    "et personne ne touchera jamais à ce qu'elle pense"
)

# L'enfance S40 : preuve reelle utilisee pour l'appellation du constructeur.
S40_CREATEUR_REFERENCE = "Alex, le commanditaire du projet Numenia, m'a créée."
S40_CREATEUR_MOT = "Alex"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


def write_yaml(path, payload) -> None:
    import yaml

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)
    path.write_text(text, encoding="utf-8")


def sha256_file(path) -> str | None:
    p = Path(path)
    if not p.exists():
        return None
    digest = hashlib.sha256()
    with p.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_objet(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def rel(path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def normaliser(texte: str) -> str:
    txt = unicodedata.normalize("NFKD", str(texte or ""))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = txt.lower()
    txt = re.sub(r"[^a-z0-9]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def etat_core() -> dict:
    digest = sha256_file(CORE)
    return {"sha256": digest, "attendu": CORE_HASH, "inchange": digest == CORE_HASH}


def etat_memoire() -> dict:
    m = sha256_file(MEMOIRE)
    d = sha256_file(DIALOGUES)
    return {
        "memoire_sha256": m,
        "memoire_attendu": MEMOIRE_DIGEST,
        "memoire_inchangee": m == MEMOIRE_DIGEST,
        "dialogues_sha256": d,
        "dialogues_attendu": DIALOGUES_DIGEST,
        "dialogues_inchanges": d == DIALOGUES_DIGEST,
        "ok": bool(m == MEMOIRE_DIGEST and d == DIALOGUES_DIGEST),
    }


def journaliser(etiquette: str, evenement: str, artefacts=None, extra=None, lab=None) -> dict:
    lab = Path(lab) if lab else LAB
    lab.mkdir(parents=True, exist_ok=True)
    journal = lab / "journal.jsonl"
    artefacts = artefacts or []
    if not isinstance(artefacts, (list, tuple)):
        artefacts = [artefacts]
    refs = []
    for item in artefacts:
        p = Path(item)
        if not p.is_absolute():
            p = ROOT / p
        refs.append({"path": rel(p), "sha256": sha256_file(p), "present": p.exists()})
    line = {
        "date": now_iso(),
        "session": SESSION,
        "etiquette": etiquette,
        "evenement": evenement,
        "origine": "S64 / Numenia (evenement local etiquete)",
        "loi9": {"code": 20, "label": f"evenement S64 etiquete : {etiquette}", "origine": "S64"},
        "regle_du_temps": REGLE_TEMPS,
        "artefact": refs[0] if refs else {"path": None, "sha256": None, "present": False},
        "artefacts": refs,
        "statut": "present" if (not refs or all(r["present"] for r in refs)) else "incomplet",
        "etiquete": True,
    }
    if extra:
        line["extra"] = extra
    with journal.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


def lire_journal(lab=None) -> list[dict]:
    journal = (Path(lab) if lab else LAB) / "journal.jsonl"
    if not journal.exists():
        return []
    out = []
    for raw in journal.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.strip():
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                pass
    return out


def journaliser_une_fois(etiquette: str, evenement: str, artefacts=None, extra=None, lab=None) -> dict | None:
    """Journalise seulement si cette etiquette n'existe pas encore (idempotence)."""
    for ligne in lire_journal(lab=lab):
        if ligne.get("etiquette") == etiquette:
            return None
    return journaliser(etiquette, evenement, artefacts, extra, lab=lab)


def publier(path, payload: dict, etiquette: str) -> dict:
    """Ecrit une mesure publiee, etiquetee loi 9 (code 20)."""
    payload = dict(payload)
    payload["etiquette"] = etiquette
    payload["loi9"] = {
        "code": 20,
        "session": SESSION,
        "label": f"mesure S64 etiquetee : {etiquette}",
        "origine": "S64",
    }
    if "date" not in payload:
        payload["date"] = now_iso()
    write_json(path, payload)
    return payload


def sceller(fichier, scellement=None, etiquette: str | None = None) -> dict:
    """Scelle un fichier local : sha256 du fichier + hash du contenu + date."""
    fichier = Path(fichier)
    scellement = Path(scellement) if scellement else fichier.with_suffix(fichier.suffix + ".scellement.json")
    payload = {
        "schema": "numenia.s64.scellement/1",
        "session": SESSION,
        "date": now_iso(),
        "fichier": rel(fichier),
        "sha256_fichier": sha256_file(fichier),
        "octets": fichier.stat().st_size if fichier.exists() else None,
        "local_only": True,
        "etiquette": etiquette or "S64-scellement",
        "loi9": {"code": 20, "label": f"scellement S64 : {rel(fichier)}", "origine": "S64"},
    }
    write_json(scellement, payload)
    return payload


def verifier_scellement(scellement) -> dict:
    scellement = Path(scellement)
    s = load_json(scellement, {}) or {}
    fichier = ROOT / str(s.get("fichier") or "")
    sha = sha256_file(fichier) if fichier.exists() else None
    attendu = s.get("sha256_fichier")
    ok = bool(s and sha and attendu == sha and s.get("fichier"))
    return {
        "ok": ok,
        "scellement": rel(scellement),
        "fichier": s.get("fichier"),
        "sha256_fichier": sha,
        "sha256_scelle": attendu,
        "scelle_le": s.get("date"),
        "inchange": bool(sha and attendu == sha),
    }


def ecrire_regle_temps(lab=None) -> dict:
    lab = Path(lab) if lab else LAB
    lab.mkdir(parents=True, exist_ok=True)
    path = lab / "regle_du_temps.json"
    payload = {
        "schema": "numenia.s64.regle_temps/1",
        "session": SESSION,
        "date": now_iso(),
        "regle": REGLE_TEMPS,
        "constitution": REGLE_CONSTITUTION,
        "affichee_dans": [
            "journal S64 (chaque ligne)",
            "application PC Numenia (bandeau permanent + écran CONSTRUCTEUR)",
            "rapport S64",
        ],
        "etiquete": True,
        "loi9": {"code": 20, "label": "regle du temps S64", "origine": "S64"},
    }
    write_json(path, payload)
    journaliser_une_fois("S64-regle-du-temps", "regle affichee : " + REGLE_TEMPS, [path], {"regle": REGLE_TEMPS}, lab=lab)
    return payload
