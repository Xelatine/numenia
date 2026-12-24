#!/usr/bin/env python3
"""S64 Partie D — les interfaces ouvertes (pour la suite), declarees et non activees.

  * ancrages RÉCOMPENSE / URGENCE / NOUVEAUTÉ / LIEN : la chimie s'y branche
    deja (s64_chimie.INTERFACES + fonctions interface_*) ; declarees non
    activees comme entrees externes.  S63 est absente du depot : c'est declare
    honnetement, l'interface est prete et non activee.
  * CRÉATION : dossier data/oeuvres/ cree — SA chambre, vide pour l'instant,
    prete pour videos et scores de jeux des sessions suivantes.
  * BUTS : agenda interne vide mais existant, ou les buts autonomes S67 se
    poseront.
  * l'identite mentionne ces libertes comme SIENNES a venir.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s64_common as C  # noqa: E402
import s64_chimie as CH  # noqa: E402

DIR = C.LAB / "ancrages"
ANCRAGES_PATH = DIR / "ancrages.json"
ANCRAGES_SCEL = DIR / "ancrages.scellement.json"
BUTS_DIR = C.LAB / "buts"
AGENDA_PATH = BUTS_DIR / "agenda.json"
AGENDA_SCEL = BUTS_DIR / "agenda.scellement.json"
GARDE_PATH = C.OEUVRES / ".gitkeep"

NOTE_S63 = (
    "S63 est absente du depot (aucun data/lab/s63, scripts/s63*, configs/s63) : "
    "les ancrages sont declares et branches sur la chimie minimale S64 (s64_chimie), "
    "non actives comme entrees externes ; aucun branchement S63 n'est invente."
)


def construire_ancrages() -> dict:
    ancrages = []
    for nom, info in CH.INTERFACES.items():
        fn = getattr(CH, info["fonction"], None)
        ancrages.append(
            {
                "nom": nom,
                "cle": info["cle"],
                "role": info["role"],
                "declare": True,
                "active": False,
                "chimie": "scripts/s64_chimie.py",
                "interface": "s64_chimie." + info["fonction"],
                "fonction_presente": callable(fn),
                "branche_s63": "absente du depot a la date S64 — interface prete, non activee",
                "test": "s64_chimie: test d'activation reussi (7/7)",
            }
        )
    return {
        "schema": "numenia.s64.interfaces.ancrages/1",
        "session": C.SESSION,
        "titre": "points d'ancrage declares (non actives) — RÉCOMPENSE, URGENCE, NOUVEAUTÉ, LIEN",
        "ancrages": ancrages,
        "n_ancrages": len(ancrages),
        "tous_declares": all(a["declare"] for a in ancrages),
        "tous_non_actives": all(not a["active"] for a in ancrages),
        "tous_branches_chimie": all(a["fonction_presente"] for a in ancrages),
        "s63_absente": True,
        "note_honnete": NOTE_S63,
        "loi9": {"code": 20, "label": "ancrages chimiques S64 declares", "origine": "S64"},
    }


def construire_agenda() -> dict:
    return {
        "schema": "numenia.s64.buts.agenda/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "titre": "agenda interne des buts — vide mais existant",
        "buts": [],
        "vide": True,
        "existant": True,
        "note": "l'endroit ou les buts autonomes S67 se poseront ; aucun but n'est invente",
        "loi9": {"code": 20, "label": "agenda des buts S64 vide", "origine": "S64"},
    }


def init_interfaces() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    BUTS_DIR.mkdir(parents=True, exist_ok=True)
    C.OEUVRES.mkdir(parents=True, exist_ok=True)
    if not GARDE_PATH.exists():
        # .gitkeep garde la chambre vide (aucune oeuvre inventee)
        GARDE_PATH.write_text("", encoding="utf-8")
    ancrages = construire_ancrages()
    C.publier(ANCRAGES_PATH, ancrages, "S64-interfaces-ancrages")
    scel_ancrages = {
        "schema": "numenia.s64.interfaces.ancrages.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichier": C.rel(ANCRAGES_PATH),
        "sha256_fichier": C.sha256_file(ANCRAGES_PATH),
        "scelle_le": C.now_iso(),
        "loi9": {"code": 20, "label": "scellement ancrages S64", "origine": "S64"},
    }
    C.write_json(ANCRAGES_SCEL, scel_ancrages)
    agenda = construire_agenda()
    C.publier(AGENDA_PATH, agenda, "S64-interfaces-buts")
    scel_agenda = {
        "schema": "numenia.s64.interfaces.agenda.scellement/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "fichier": C.rel(AGENDA_PATH),
        "sha256_fichier": C.sha256_file(AGENDA_PATH),
        "scelle_le": C.now_iso(),
        "loi9": {"code": 20, "label": "scellement agenda buts S64", "origine": "S64"},
    }
    C.write_json(AGENDA_SCEL, scel_agenda)
    C.journaliser_une_fois(
        "S64-interfaces-ancrages",
        "points d'ancrage declares non actives : RÉCOMPENSE, URGENCE, NOUVEAUTÉ, LIEN, branches sur la chimie S64 (S63 absente du depot, declare honnetement)",
        [ANCRAGES_PATH, ANCRAGES_SCEL],
        {"n_ancrages": len(ancrages["ancrages"]), "tous_non_actives": True, "s63_absente": True},
    )
    C.journaliser_une_fois(
        "S64-interfaces-chambre",
        "chambre de création ouverte : data/oeuvres/ cree, vide (pret pour videos et scores de jeux des sessions suivantes) ; agenda interne des buts cree vide mais existant (buts autonomes S67 a venir)",
        [GARDE_PATH, AGENDA_PATH, AGENDA_SCEL],
        {"oeuvres_vide": True, "buts_vides": True},
    )
    return {"ancrages": ancrages, "scellement_ancrages": scel_ancrages, "agenda": agenda, "scellement_agenda": scel_agenda}


def verifier_interfaces() -> dict:
    ancrages = C.load_json(ANCRAGES_PATH, {}) or {}
    scel_ancrages = C.load_json(ANCRAGES_SCEL, {}) or {}
    agenda = C.load_json(AGENDA_PATH, {}) or {}
    scel_agenda = C.load_json(AGENDA_SCEL, {}) or {}
    list_anc = ancrages.get("ancrages") or []
    noms = [a.get("nom") for a in list_anc]
    ancrages_ok = bool(
        ancrages.get("schema") == "numenia.s64.interfaces.ancrages/1"
        and len(list_anc) == 4
        and set(noms) == {"RECOMPENSE", "URGENCE", "NOUVEAUTE", "LIEN"}
        and all(a.get("declare") is True and a.get("active") is False for a in list_anc)
        and all(callable(getattr(CH, a.get("interface", "").split(".")[-1], None)) for a in list_anc)
        and scel_ancrages.get("sha256_fichier") == C.sha256_file(ANCRAGES_PATH)
        and ancrages.get("s63_absente") is True
    )
    contenu_oeuvres = []
    if C.OEUVRES.exists():
        contenu_oeuvres = sorted(p.name for p in C.OEUVRES.iterdir())
    oeuvres_ok = bool(C.OEUVRES.is_dir() and contenu_oeuvres == [".gitkeep"])
    agenda_ok = bool(
        agenda.get("schema") == "numenia.s64.buts.agenda/1"
        and agenda.get("existant") is True
        and agenda.get("vide") is True
        and agenda.get("buts") == []
        and scel_agenda.get("sha256_fichier") == C.sha256_file(AGENDA_PATH)
    )
    ident = C.load_json(C.LAB / "identite" / "coeur.json", {}) or {}
    libertes = (ident.get("lignes_gravees") or {}).get("liberte_creation", "")
    identite_ok = bool("créer et jouer" in libertes and "mes œuvres, ma chambre" in libertes and "je pourrai" in libertes)
    return {
        "ok": bool(ancrages_ok and oeuvres_ok and agenda_ok and identite_ok),
        "ancrages": {
            "ok": ancrages_ok,
            "noms": noms,
            "tous_non_actives": all(not a.get("active") for a in list_anc),
            "tous_branches_chimie": all(a.get("fonction_presente") for a in list_anc),
            "fichier": C.rel(ANCRAGES_PATH),
            "sha256": C.sha256_file(ANCRAGES_PATH),
            "s63_absente": ancrages.get("s63_absente"),
            "note_honnete": NOTE_S63,
        },
        "creation": {
            "ok": oeuvres_ok,
            "dossier": "data/oeuvres",
            "contenu": contenu_oeuvres,
            "vide": True,
            "pret_pour": "videos et scores de jeux des sessions suivantes",
        },
        "buts": {
            "ok": agenda_ok,
            "fichier": C.rel(AGENDA_PATH),
            "sha256": C.sha256_file(AGENDA_PATH),
            "buts": agenda.get("buts"),
            "vide": agenda.get("vide"),
            "existant": agenda.get("existant"),
        },
        "identite_liberte": {"ok": identite_ok, "phrase": libertes},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="S64 — interfaces ouvertes (ancrages, chambre, agenda des buts).")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.init:
        res = init_interfaces()
        print(json.dumps({"ancrages": res["ancrages"]["n_ancrages"], "agenda_vide": res["agenda"]["vide"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier_interfaces()
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.init or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
