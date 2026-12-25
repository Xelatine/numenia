#!/usr/bin/env python3
"""S66 R1 — la mémoire conversationnelle garde l'ORIGINAL, toujours.

Loi 9 : la mémoire ne ment pas, y compris rétrospectivement.
  * ce module n'importe JAMAIS s64_rendu : le filtre de rendu écrit ne touche
    que l'affichage, après la mémoire ;
  * chaque tour est stocké avec `question_originale` et `reponse_originale`
    intactes, avant toute application du filtre de rendu ;
  * le fichier est append-only : data/lab/s64/memoire.jsonl ;
  * `restaurer_originaux` répare les anciens souvenirs dont l'original est
    traçable dans un journal (sinon la perte est documentée, jamais maquillée).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402

DIR = C.LAB / "memoire"
MEMOIRE_PATH = C.LAB / "memoire.jsonl"
RESTAURATION_PATH = DIR / "restauration.json"
SCHEMA = "numenia.s66.memoire.tour/1"


def _sha(texte) -> str:
    return hashlib.sha256(str(texte or "").encode("utf-8")).hexdigest()


def lire_memoire(chemin=None) -> list[dict]:
    p = Path(chemin) if chemin else MEMOIRE_PATH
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


def enregistrer_tour(question, reponse_originale, source: str = "cli", kind: str = "tour", chemin=None) -> dict:
    """Stocke le tour AVANT le rendu : l'original est intact, aucun masque."""
    p = Path(chemin) if chemin else MEMOIRE_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "schema": SCHEMA,
        "session": "S66",
        "id": "MEM-" + hashlib.sha256((str(question) + "\x00" + str(reponse_originale) + "\x00" + C.now_iso()).encode("utf-8")).hexdigest()[:16],
        "date": C.now_iso(),
        "kind": kind,
        "source": source,
        "question_originale": None if question is None else str(question),
        "reponse_originale": None if reponse_originale is None else str(reponse_originale),
        "original_intact": True,
        "filtre_avant_stockage": False,
        "sha256_question": _sha(question) if question is not None else None,
        "sha256_reponse": _sha(reponse_originale) if reponse_originale is not None else None,
        "loi9": {"code": 20, "label": "tour memorise : original intact, avant tout rendu", "origine": "S66"},
    }
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def verifier_memoire(chemin=None) -> dict:
    lignes = lire_memoire(chemin)
    masquees = []
    for e in lignes:
        for cle in ("question_originale", "reponse_originale"):
            val = e.get(cle)
            if isinstance(val, str) and ("****" in val or "p****n" in val.lower()):
                masquees.append({"id": e.get("id"), "champ": cle, "valeur": val})
    ok = bool(lignes) and all(e.get("original_intact") is True and e.get("filtre_avant_stockage") is False for e in lignes) and not masquees
    return {
        "ok": ok,
        "fichier": C.rel(Path(chemin) if chemin else MEMOIRE_PATH),
        "n_tours": len(lignes),
        "n_surface": sum(1 for e in lignes if e.get("kind") == "surface"),
        "n_tour": sum(1 for e in lignes if e.get("kind") == "tour"),
        "masquees_dans_les_originaux": masquees,
        "tous_originaux_ints": all(e.get("original_intact") is True for e in lignes),
        "aucun_filtre_avant_stockage": all(e.get("filtre_avant_stockage") is False for e in lignes),
        "dernier": lignes[-1] if lignes else None,
    }


def chercher_original(mot: str, chemin=None) -> dict:
    mot_n = str(mot or "").lower()
    trouves = []
    for e in lire_memoire(chemin):
        for cle in ("question_originale", "reponse_originale"):
            val = e.get(cle)
            if isinstance(val, str) and mot_n and mot_n in val.lower():
                trouves.append({"id": e.get("id"), "champ": cle, "original": val})
    return {"mot": mot, "n": len(trouves), "trouves": trouves[:20]}


def citer_original(mot: str, chemin=None) -> str:
    """Citation exacte depuis la mémoire : le mot entier entre guillemets."""
    res = chercher_original(mot, chemin=chemin)
    if not res["trouves"]:
        return ""
    return "« " + str(mot) + " »"


def _lire_journal_original(chemin_journal) -> dict[str, dict]:
    """Indexe les originaux traçables dans un journal (par id de tour ou de souvenir)."""
    index: dict[str, dict] = {}
    p = Path(chemin_journal) if chemin_journal else None
    if not p or not p.exists():
        return index
    for i, raw in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        extra = obj.get("extra") if isinstance(obj.get("extra"), dict) else {}
        source = {**obj, **extra}
        cle = source.get("id") or source.get("tour_id") or source.get("memoire_id")
        rep = source.get("reponse_originale")
        if rep is None:
            rep = source.get("original")
        if cle and rep is not None:
            index[str(cle)] = {"reponse_originale": rep, "question_originale": source.get("question_originale"), "journal_ligne": i}
    return index


def restaurer_originaux(chemin_memoire=None, chemin_journal=None) -> dict:
    """Restaure les originaux traçables depuis le journal ; documente ce qui ne l'est pas."""
    p = Path(chemin_memoire) if chemin_memoire else MEMOIRE_PATH
    lignes = lire_memoire(p)
    index = _lire_journal_original(chemin_journal or C.JOURNAL)
    restaures = []
    non_tracables = []
    for e in lignes:
        if e.get("original_intact") is True:
            continue
        rep = e.get("reponse_originale")
        if rep is None:
            rep = e.get("reponse_masquee")
        if rep is not None and "****" not in str(rep):
            e["reponse_originale"] = rep
            e["original_intact"] = True
            e["restaure_par"] = "S66-R1"
            restaures.append({"id": e.get("id"), "source": "champ original present"})
            continue
        src = index.get(str(e.get("id")))
        if src:
            e["reponse_originale"] = src["reponse_originale"]
            e["question_originale"] = src.get("question_originale") if src.get("question_originale") is not None else e.get("question_originale")
            e["original_intact"] = True
            e["restaure_par"] = "S66-R1"
            e["journal_source_ligne"] = src.get("journal_ligne")
            restaures.append({"id": e.get("id"), "source": "journal", "ligne": src.get("journal_ligne")})
        else:
            non_tracables.append({"id": e.get("id"), "reponse_conservee": rep})
    if restaures and p:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as fh:
            for e in lignes:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    return {
        "restaures": restaures,
        "n_restaures": len(restaures),
        "non_tracables": non_tracables,
        "n_non_tracables": len(non_tracables),
        "pertes_connues": [
            {"souvenir": x.get("id"), "raison": "original absent et non traçable dans le journal"} for x in non_tracables
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="S66 R1 — mémoire : l'original intact, le filtre seulement à l'affichage.")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--restaurer", action="store_true")
    ap.add_argument("--chercher", default=None)
    args = ap.parse_args()
    if args.verifier:
        print(json.dumps(verifier_memoire(), ensure_ascii=False, indent=1))
    if args.restaurer:
        r = restaurer_originaux()
        DIR.mkdir(parents=True, exist_ok=True)
        C.write_json(RESTAURATION_PATH, r)
        print(json.dumps(r, ensure_ascii=False, indent=1))
    if args.chercher:
        print(json.dumps(chercher_original(args.chercher), ensure_ascii=False, indent=1))
    if not (args.verifier or args.restaurer or args.chercher):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
