#!/usr/bin/env python3
"""S62 — agent integrateur : traduit un objectif en plan et config executable (donnees S62).

L'agent propose (organes, gate, seuils, pipeline) ; l'operateur valide ou
corrige.  Rien ne s'applique sans validation, sauf mode --auto explicite.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s62_planificateur.py --exemples
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402

def _actif() -> dict:
    p = C.CONFIGS / "actif.yaml"
    try:
        import yaml

        d = yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {}
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _charger_config(ident: str) -> dict:
    try:
        import yaml

        p = C.CONFIGS / "organes" / f"{ident}.yaml"
        d = yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else {}
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _lister_configs() -> list[dict]:
    out = []
    base = C.CONFIGS / "organes"
    if base.exists():
        import yaml

        for p in sorted(base.glob("*.yaml")):
            try:
                d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            except Exception:
                continue
            if isinstance(d, dict):
                d["_meta"] = {"base": C.rel(base)}
                out.append(d)
    return out


OBJ_DIR = C.LAB / "objectifs"
OBJ_CONFIGS = C.CONFIGS / "objectifs"
ENTREES_FILE = C.CONFIGS / "entrees.yaml"
SORTIES_FILE = C.CONFIGS / "sorties.yaml"
FORMATS_ENTREE = {"fichier", "dossier surveille", "dossier_surveille", "micro", "camera", "texte"}
FORMATS_SORTIE = {"texte_ecran", "voix", "fichier", "numenia.act"}


def _slug(nom: str) -> str:
    s = C.normaliser(nom).replace(" ", "-")
    return re.sub(r"-+", "-", s).strip("-") or "objectif"


def _texte(valeur) -> str:
    return C.normaliser(" ".join(str(x) for x in valeur) if isinstance(valeur, list) else str(valeur or ""))


def _organe_texte() -> dict:
    actif = _actif()
    entry = (actif.get("capacites") or {}).get("texte.generer")
    if isinstance(entry, dict) and entry.get("mode") == "direct" and entry.get("valide_par_operateur"):
        conf = _charger_config(entry.get("organe") or "")
        return {
            "capacite": "texte.generer",
            "organe": entry.get("modele_id") or entry.get("organe"),
            "source": "configs/s62/actif.yaml",
            "seuil_gate": float((conf.get("appel") or {}).get("seuil_gate", 0.95)),
            "statut": "valide",
        }
    gate = C.load_json(ROOT / "data" / "lab" / "s56" / "gate" / "gate.json", {}) or {}
    return {
        "capacite": "texte.generer",
        "organe": "chaine S56 (gate -> organe)",
        "source": "data/lab/s56/gate/gate.json",
        "seuil_gate": float(gate.get("seuil", 0.7772)),
        "statut": "socle",
    }


def _organe_par_capacite(capacite: str, defaut: dict) -> dict:
    for conf in _lister_configs():
        if conf.get("statut") == "valide" and (conf.get("appel") or {}).get("capacite") == capacite:
            return {"capacite": capacite, "organe": conf.get("source_id") or conf.get("id"), "source": conf.get("_meta", {}).get("base"), "seuil_gate": float((conf.get("appel") or {}).get("seuil_gate", 0.95)), "statut": "valide"}
    return defaut


def proposer(objectif: dict, valider: bool = False) -> dict:
    nom = str(objectif.get("nom") or "").strip()
    description = str(objectif.get("description") or "").strip()
    if not nom or not description:
        raise ValueError("objectif : nom et description obligatoires")
    entrees = objectif.get("entrées")
    if entrees is None:
        entrees = objectif.get("entrees") or []
    sorties = objectif.get("sorties") or []
    contraintes = objectif.get("contraintes") or {}
    if isinstance(entrees, str):
        entrees = [entrees]
    if isinstance(sorties, str):
        sorties = [sorties]
    desc = _texte(description) + " " + _texte(entrees) + " " + _texte(sorties)
    formats_entree = {C.normaliser(e.get("format") if isinstance(e, dict) else e) for e in entrees}
    formats_sortie = {C.normaliser(s.get("format") if isinstance(s, dict) else s) for s in sorties}

    besoins = {
        "dossier": bool(re.search(r"dossier|surveille|inbox|nouveautes", desc)) or any("dossier" in f for f in formats_entree),
        "vision": bool(re.search(r"image|camera|scene|photo|visuel|vois|regarde", desc)) or any(f in {"camera", "fichier"} for f in formats_entree) and "image" in desc,
        "voix_sortie": bool(re.search(r"voix|voix haute|oral|parle|dis a voix", desc)) or "voix" in formats_sortie,
        "voix_entree": bool(re.search(r"micro|ecoute|transcri", desc)) or "micro" in formats_entree,
        "action": bool(re.search(r"action|robot|bouger|saisir|arreter|chemin|commande", desc)) or "numenia act" in formats_sortie or "numenia.act" in formats_sortie,
        "texte": True,
    }
    organes = []
    if besoins["texte"]:
        organes.append(_organe_texte())
    if besoins["vision"]:
        organes.append(_organe_par_capacite("image.profondeur", {"capacite": "image.profondeur", "organe": "s50/dav2-small", "source": "socle S54", "seuil_gate": 0.0, "statut": "socle"}))
        organes.append(_organe_par_capacite("image.segmentation", {"capacite": "image.segmentation", "organe": "s50/sam2.1-small", "source": "socle S54", "seuil_gate": 0.0, "statut": "socle"}))
        organes.append({"capacite": "image.description", "organe": "traducteur structure local vision_vers_texte (VLM: 🔴 n/d, aucun VLM executable hors ligne)", "source": "scripts/s61_traduction.py", "seuil_gate": 0.0, "statut": "socle"})
    if besoins["voix_entree"]:
        organes.append(_organe_par_capacite("audio.transcription", {"capacite": "audio.transcription", "organe": "s50/parakeet-tdt-0.6b-v3", "source": "socle S60", "seuil_gate": 0.0, "statut": "socle"}))
    if besoins["voix_sortie"]:
        organes.append(_organe_par_capacite("audio.synthese", {"capacite": "audio.synthese", "organe": "voix locale Piper fr_FR-siwis-medium", "source": "data/lab/s31/voix/fr_FR-siwis-medium.onnx (deja presente)", "seuil_gate": 0.0, "statut": "socle"}))
    if besoins["action"]:
        organes.append({"capacite": "action.serialiser", "organe": "schema scelle numenia.act + agent BFS local", "source": "data/lab/s61/numenia.act.schema.json", "seuil_gate": 0.0, "statut": "socle"})
    if besoins["dossier"]:
        organes.append({"capacite": "surveillance.dossier", "organe": "boucle numenia_loop sur models/inbox", "source": "scripts/numenia_loop_s62.py", "seuil_gate": 0.0, "statut": "socle"})

    pipeline = []
    if besoins["dossier"]:
        pipeline.append({"etape": "surveiller", "entree": "dossier models/inbox", "sortie": "nouveaux manifestes/IA", "organe": "numenia_loop", "action": "detecter -> disséquer -> greffer -> égalité -> fusion"})
    if besoins["voix_entree"]:
        pipeline.append({"etape": "écouter", "entree": "micro local", "sortie": "texte/1", "organe": "s50/parakeet-tdt-0.6b-v3"})
    if besoins["vision"]:
        pipeline.append({"etape": "voir", "entree": "image.rgb/1", "sortie": "description structuree + profondeur + masque", "organe": "dav2-small + sam2.1-small + traducteur structure"})
    pipeline.append({"etape": "raisonner", "entree": "texte/1", "sortie": "texte/1", "organe": _organe_texte()["organe"], "seuil_gate": _organe_texte()["seuil_gate"]})
    if besoins["action"]:
        pipeline.append({"etape": "agir", "entree": "decision texte", "sortie": "numenia.act/1", "organe": "traducteur texte_vers_action + schema scelle", "controle": "validation du schema avant execution"})
    if besoins["voix_sortie"]:
        pipeline.append({"etape": "parler", "entree": "texte/1", "sortie": "audio.wav/1", "organe": "Piper local (voix deja presente)"})
    if any(f == "texte ecran" or f == "texte_ecran" for f in formats_sortie) or not (besoins["voix_sortie"] or besoins["action"]):
        pipeline.append({"etape": "afficher", "entree": "texte/1", "sortie": "texte ecran", "organe": "interface locale"})
    pipeline.append({"etape": "tracer", "entree": "evenement", "sortie": "journal loi 9", "organe": "journal S62 etiquete"})

    memoire_estimee = sum(
        float(((C.load_json(C.LAB / "organes" / f"{o['organe']}.json", {}) or {}).get("budget_memoire") or {}).get("memoire_travail_estimee_mo") or 0.0)
        for o in organes
        if o.get("organe")
    )
    cout = {
        "memoire_estimee_mo": round(memoire_estimee, 1),
        "latence_estimee_s": round(2.0 + 1.0 * sum(1 for o in organes if o["capacite"] == "texte.generer") + 1.5 * besoins["vision"] + 1.0 * besoins["voix_sortie"], 1),
        "regle": "estimation avant execution, publiee",
    }
    plan = {
        "schema": "numenia.s62.plan/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "nom": nom,
        "slug": _slug(nom),
        "description": description,
        "entrees": entrees,
        "sorties": sorties,
        "contraintes": contraintes,
        "besoins_detectes": besoins,
        "organes": organes,
        "pipeline": pipeline,
        "config_executable": {
            "organes": [{"capacite": o["capacite"], "organe": o["organe"], "seuil_gate": o["seuil_gate"]} for o in organes],
            "seuil_gate_texte": _organe_texte()["seuil_gate"],
            "entrees": entrees,
            "sorties": sorties,
            "contraintes": contraintes,
            "journal": "loi9",
            "tunnel": "S48 (declaree . isolee . ablatable)",
            "egalite": "S60 avant toute greffe",
            "hors_ligne": True,
        },
        "cout_estime": cout,
        "controles": ["aucune greffe sans tunnel S48", "egalite S60 avant integration", "score de fusion recalcule", "loi 9 sur chaque evenement"],
        "statut": "valide" if valider else "propose",
        "valide_par_operateur": bool(valider),
        "propose_par": "agent integrateur S62",
    }
    return plan


def enregistrer(plan: dict) -> dict:
    slug = plan["slug"]
    C.write_json(OBJ_DIR / f"{slug}.json", plan)
    OBJ_CONFIGS.mkdir(parents=True, exist_ok=True)
    # proposition lisible ; la config executable n'est ecrite en .yaml que si validee
    if plan.get("valide_par_operateur"):
        (OBJ_CONFIGS / f"{slug}.yaml").write_text(yaml.safe_dump(plan["config_executable"], allow_unicode=True, sort_keys=False), encoding="utf-8")
        plan["config_fichier"] = C.rel(OBJ_CONFIGS / f"{slug}.yaml")
    else:
        plan["config_fichier"] = None
    C.write_json(OBJ_DIR / f"{slug}.json", plan)
    return plan


def _dans_racine(p: Path) -> bool:
    try:
        p.resolve().relative_to(ROOT.resolve())
        return True
    except (ValueError, OSError):
        return False


def _lire_yaml(path: Path, defaut: dict) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
        return data if isinstance(data, dict) else defaut
    except Exception:
        return defaut


def _ecrire_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def declarer_entree(nom: str, source: str, format_: str) -> dict:
    nom, source = str(nom or "").strip(), str(source or "").strip()
    fmt = C.normaliser(format_)
    if not nom or not source:
        raise ValueError("entree : nom et source obligatoires")
    if fmt not in {C.normaliser(f) for f in FORMATS_ENTREE}:
        raise ValueError(f"format d'entree refuse : {format_} (acceptes : {sorted(FORMATS_ENTREE)})")
    if fmt in {"fichier", "dossier surveille"}:
        p = Path(source)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            raise ValueError(f"source locale introuvable : {source}")
        if not _dans_racine(p):
            raise ValueError("source hors du dossier du projet : refuse")
    data = _lire_yaml(ENTREES_FILE, {"schema": "numenia.s62.entrees/1", "entrees": []})
    item = {"nom": nom, "source": source, "format": format_, "date": C.now_iso(), "declare_par": "operateur"}
    entrees = [e for e in (data.get("entrees") or []) if isinstance(e, dict) and e.get("nom") != nom]
    entrees.append(item)
    data["entrees"] = entrees
    _ecrire_yaml(ENTREES_FILE, data)
    C.journaliser("S62-declaration-entree", f"entree declaree : {nom} ({format_}) -> {source}", [ENTREES_FILE], {"nom": nom, "format": format_})
    return item


def declarer_sortie(nom: str, cible: str, format_: str) -> dict:
    nom, cible = str(nom or "").strip(), str(cible or "").strip()
    fmt = C.normaliser(format_)
    acceptes = {C.normaliser(f) for f in FORMATS_SORTIE}
    if not nom or not cible:
        raise ValueError("sortie : nom et cible obligatoires")
    if fmt not in acceptes:
        raise ValueError(f"format de sortie refuse : {format_} (acceptes : {sorted(FORMATS_SORTIE)})")
    data = _lire_yaml(SORTIES_FILE, {"schema": "numenia.s62.sorties/1", "sorties": []})
    item = {"nom": nom, "cible": cible, "format": format_, "date": C.now_iso(), "declare_par": "operateur"}
    sorties = [s for s in (data.get("sorties") or []) if isinstance(s, dict) and s.get("nom") != nom]
    sorties.append(item)
    data["sorties"] = sorties
    _ecrire_yaml(SORTIES_FILE, data)
    C.journaliser("S62-declaration-sortie", f"sortie declaree : {nom} ({format_}) -> {cible}", [SORTIES_FILE], {"nom": nom, "format": format_})
    return item


EXEMPLES = [
    {
        "nom": "veille de l'inbox",
        "description": "surveille le dossier models/inbox et décris les nouveautés à voix haute",
        "entrées": [{"nom": "inbox", "source": "models/inbox", "format": "dossier surveille"}],
        "sorties": [{"nom": "voix", "cible": "haut-parleur local", "format": "voix"}],
        "contraintes": {"hors_ligne": True, "sans_validation": False},
    },
    {
        "nom": "lecture de scène",
        "description": "regarde une image locale, décris les objets visibles et réponds à une question à l'écrit",
        "entrées": [{"nom": "image", "source": "data/lab/s61/banque_v3/assets/2d/D01.png", "format": "fichier"}],
        "sorties": [{"nom": "texte", "cible": "écran local", "format": "texte_ecran"}],
        "contraintes": {"hors_ligne": True, "description_structuree_obligatoire": True},
    },
    {
        "nom": "robot de service",
        "description": "reçois une image et un objectif, calcule un chemin et envoie les commandes pour bouger, saisir et s'arrêter",
        "entrées": [{"nom": "scène", "source": "caméra locale", "format": "camera"}, {"nom": "objectif", "source": "texte opérateur", "format": "texte"}],
        "sorties": [{"nom": "actions", "cible": "contrôleur local", "format": "numenia.act"}],
        "contraintes": {"hors_ligne": True, "schema_scelle": "numenia.act"},
    },
]


def exemples() -> dict:
    out = {}
    for obj in EXEMPLES:
        plan = proposer(obj, valider=False)
        enregistrer(plan)
        out[plan["slug"]] = plan
    C.write_json(OBJ_DIR / "exemples.json", out)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exemples", action="store_true")
    args = ap.parse_args()
    if args.exemples:
        res = exemples()
        for slug, plan in res.items():
            print(slug, "->", len(plan["organes"]), "organes,", len(plan["pipeline"]), "etapes, statut", plan["statut"])
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
