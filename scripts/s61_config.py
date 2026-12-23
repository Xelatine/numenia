#!/usr/bin/env python3
"""S61 — parametrage automatique des organes ingeres.

L'agent propose une config complete (appel, budget, entrees, sorties, portes
declaree/isolee/ablatable, ablation).  L'operateur surcharge tout via
`configs/s61/surcharges/<slug>.yaml` : la surcharge gagne toujours.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402

BASE_DIR = C.CONFIGS / "organes"
SURCH_DIR = C.CONFIGS / "surcharges"
ACTIF_FILE = C.CONFIGS / "actif.yaml"


def _fusion_profonde(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _fusion_profonde(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def capacite_vers_interface(cap: str) -> tuple[list[str], list[str]]:
    return {
        "texte.generer": (["texte/1"], ["texte/1"]),
        "code.generer": (["texte/1"], ["code/1"]),
        "securite.filtrer": (["texte/1"], ["securite/1"]),
        "vecteur.texte": (["texte/1"], ["vecteur.texte/1"]),
        "vecteur.image": (["image.rgb/1"], ["vecteur.image/1"]),
        "image.profondeur": (["image.rgb/1"], ["grille.profondeur/1"]),
        "image.segmentation": (["image.rgb/1"], ["masque/1"]),
        "image.detection": (["image.rgb/1"], ["detections/1"]),
        "audio.transcription": (["audio.wav/1"], ["texte/1"]),
        "audio.synthese": (["texte/1"], ["audio.wav/1"]),
        "vlm.decrire": (["image.rgb/1", "texte/1"], ["texte/1"]),
        "action.policy": (["image.rgb/1", "texte/1", "etat/1"], ["numenia.act/1"]),
        "image.generer": (["texte/1"], ["image.rgb/1"]),
        "temps.prevoir": (["series/1"], ["series/1"]),
    }.get(cap, ([], []))


def construire_config(fiche: dict, egalite: dict | None = None, portes: dict | None = None) -> dict:
    cap = fiche["capacite"]
    ent, sor = capacite_vers_interface(cap)
    if not ent:
        ent = [f"{m}/1" for m in fiche["modalites"]["entree"]]
        sor = [f"{m}/1" for m in fiche["modalites"]["sortie"]]
    sonde = fiche.get("sonde") or {}
    budget = fiche.get("budget_memoire") or {}
    conf = {
        "schema": "numenia.s61.config.organe/1",
        "session": C.SESSION,
        "id": fiche["id"],
        "source_id": fiche.get("source_id"),
        "propose_par": "agent S61 (parametrage automatique)",
        "valide_par_operateur": False,
        "statut": "propose",
        "fiche": f"data/lab/s61/organes/{fiche['id']}.json",
        "appel": {
            "capacite": cap,
            "mode": "chat" if cap == "texte.generer" else "direct",
            "seuil_gate": 0.95,
            "direct": True,
            "max_tokens": 128 if cap == "texte.generer" else 0,
            "temperature": 0.0,
            "timeout_s": 900 if cap == "texte.generer" else 600,
            "quand_appeler": "quand la capacite " + cap + " est demandee et que la porte gate >= seuil_gate ; sinon repli",
        },
        "budget": {
            "poids_go": (fiche.get("architecture_detectee") or {}).get("taille_go"),
            "memoire_estimee_mo": budget.get("memoire_travail_estimee_mo"),
            "memoire_observee_mo": budget.get("memoire_observee_mo") or sonde.get("pic_memoire_mo"),
            "latence_observee_s": sonde.get("duree_s"),
        },
        "entrees": ent,
        "sorties": sor,
        "portes": portes or {"declaree": {"ok": None, "preuve": None}, "isolee": {"ok": None, "preuve": None}, "ablatable": {"ok": None, "preuve": None}},
        "ablation": {
            "desactiver": f"configs/s61/actif.yaml (retirer {fiche['id']}) ou surcharge statut=quarantaine",
            "commande": f".venv/Scripts/python.exe scripts/numenia_loop.py --desactiver {fiche['id']}",
            "repli": "chaine S56 (gate) ou service retire proprement",
        },
        "surcharge_operateur": "configs/s61/surcharges/" + fiche["id"] + ".yaml (gagne sur tout champ)",
        "egalite": egalite or {"statut": "non evaluee"},
    }
    return conf


def ecrire_proposition(fiche: dict, conf: dict) -> Path:
    path = BASE_DIR / f"{fiche['id']}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    # ne jamais ecraser une config deja validee par l'operateur
    if path.exists():
        old = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if old.get("valide_par_operateur"):
            return path
    path.write_text(yaml.safe_dump(conf, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def charger_config(slug: str) -> dict:
    base = BASE_DIR / f"{slug}.yaml"
    surch = SURCH_DIR / f"{slug}.yaml"
    conf = {}
    if base.exists():
        conf = yaml.safe_load(base.read_text(encoding="utf-8")) or {}
    meta = {"base": C.rel(base) if base.exists() else None, "surcharge": None, "surcharge_appliquee": False}
    if surch.exists():
        over = yaml.safe_load(surch.read_text(encoding="utf-8")) or {}
        conf = _fusion_profonde(conf, over)
        meta["surcharge"] = C.rel(surch)
        meta["surcharge_appliquee"] = True
    conf["_meta"] = meta
    return conf


def lister_configs() -> list[dict]:
    out = []
    if BASE_DIR.exists():
        for p in sorted(BASE_DIR.glob("*.yaml")):
            out.append(charger_config(p.stem))
    return out


def actif() -> dict:
    if not ACTIF_FILE.exists():
        return {"schema": "numenia.s61.actif/1", "capacites": {}}
    data = yaml.safe_load(ACTIF_FILE.read_text(encoding="utf-8")) or {}
    data.setdefault("capacites", {})
    return data


def definir_actif(capacite: str, slug: str, modele_id: str | None, mode: str = "direct") -> None:
    data = actif()
    data.setdefault("capacites", {})[capacite] = {
        "organe": slug,
        "modele_id": modele_id,
        "mode": mode,
        "valide_par_operateur": True,
        "date": C.now_iso(),
    }
    ACTIF_FILE.parent.mkdir(parents=True, exist_ok=True)
    ACTIF_FILE.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def retirer_actif(slug: str) -> list[str]:
    data = actif()
    retires = []
    for cap, entry in list((data.get("capacites") or {}).items()):
        if isinstance(entry, dict) and entry.get("organe") == slug:
            data["capacites"].pop(cap)
            retires.append(cap)
    if retires:
        ACTIF_FILE.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return retires


def marquer_statut(slug: str, statut: str, raison: str = "") -> dict:
    """Ecrit la surcharge minimale de statut (proposition -> valide/quarantaine)."""
    path = SURCH_DIR / f"{slug}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    over = {}
    if path.exists():
        over = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    over["statut"] = statut
    over["valide_par_operateur"] = statut == "valide"
    if raison:
        over["raison_statut"] = raison
    over["date_statut"] = C.now_iso()
    path.write_text(yaml.safe_dump(over, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return over
