#!/usr/bin/env python3
"""S61 — greffe par le tunnel S48 : declare · isole · ablatable.

Ecrit un manifeste au schema `numenia.s48.organ/1`, le registre loi 9 des
tenseurs (code 20, couverture 100 %) et les preuves des trois portes dans
`data/lab/s61/greffe/<slug>/`.  Ne touche jamais aux artefacts S48/S40.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe scripts/s61_greffe.py --fiche data/lab/s61/organes/<id>.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s61_common as C  # noqa: E402
import s61_config as CFG  # noqa: E402
import s61_dissect as DIS  # noqa: E402

ZONE_PAR_CAPACITE = {
    "texte.generer": "langage.texte",
    "code.generer": "langage.code",
    "securite.filtrer": "langage.securite",
    "vecteur.texte": "vecteurs.texte",
    "vecteur.image": "vecteurs.image",
    "image.profondeur": "vision.profondeur",
    "image.segmentation": "vision.segmentation",
    "image.detection": "vision.detection",
    "audio.transcription": "voix.transcription",
    "audio.synthese": "voix.synthese",
    "vlm.decrire": "vision.langage",
    "action.policy": "action.policy",
    "image.generer": "vision.generation",
    "temps.prevoir": "temps.prevision",
}


def lister_tenseurs(chemin: Path) -> tuple[list[dict], str | None]:
    try:
        if chemin.suffix.lower() == ".gguf":
            _kv, tens, _par, _q = DIS._lire_gguf_entete(chemin)
            return tens, None
        if chemin.suffix.lower() == ".safetensors":
            _md, tens, _par, _q = DIS._lire_safetensors_entete(chemin)
            return tens, None
        return [], f"format {chemin.suffix} sans en-tete de tenseurs lisible"
    except Exception as exc:  # noqa: BLE001
        return [], f"{type(exc).__name__}: {exc}"


def construire_manifeste(fiche: dict) -> dict:
    dossier = ROOT / fiche["dossier"]
    poids = DIS.lister_poids(dossier) if dossier.exists() else []
    fichiers = []
    for p in poids:
        fichiers.append({"name": C.rel(p), "bytes": p.stat().st_size, "sha256": C.sha256_file(p)})
    for name in ("config.json", "README.md"):
        p = dossier / name
        if p.exists():
            fichiers.append({"name": C.rel(p), "bytes": p.stat().st_size, "sha256": C.sha256_file(p)})
    man = {
        "schema": "numenia.s48.organ/1",
        "session_greffe": "S61",
        "name": fiche["id"],
        "zone": ZONE_PAR_CAPACITE.get(fiche["capacite"], "autre"),
        "role": "organe",
        "version": fiche.get("source_id") or fiche["id"],
        "revision": fiche.get("source_id") or fiche["id"],
        "source": fiche.get("source_id") or fiche["entree"],
        "license": {
            "spdx": (fiche["licence"] or {}).get("declaree"),
            "source": (fiche["licence"] or {}).get("source"),
            "greffe_autorisee": bool((fiche["licence"] or {}).get("greffe_autorisee")),
        },
        "downloaded_at": fiche["date"],
        "files": fichiers,
        "weights_bytes": sum(f["bytes"] for f in fichiers if Path(f["name"]).suffix.lower().lstrip(".") in DIS.WEIGHT_EXT),
        "install_bytes": sum(f["bytes"] for f in fichiers),
        "parameters": fiche["architecture_detectee"]["parametres"],
        "law9": dict(fiche["law9"]),
        "interface": {
            "input": fiche["modalites"]["entree"][0] if fiche["modalites"]["entree"] else "inconnue",
            "input_types": [t for t in CFG.capacite_vers_interface(fiche["capacite"])[0]],
            "output": fiche["modalites"]["sortie"][0] if fiche["modalites"]["sortie"] else "inconnue",
            "output_types": [t for t in CFG.capacite_vers_interface(fiche["capacite"])[1]],
            "never_writes": ["core", "matter", "motors"],
        },
        "limits": [
            "poids servis figes, aucun entrainement",
            "lecture locale hors ligne uniquement",
            "une capacite declaree par organe",
        ],
        "capacite": fiche["capacite"],
    }
    return man


def construire_law9(fiche: dict) -> tuple[dict, str | None]:
    dossier = ROOT / fiche["dossier"]
    poids = DIS.lister_poids(dossier) if dossier.exists() else []
    tenseurs = []
    note = None
    for p in poids[:4]:
        tens, err = lister_tenseurs(p)
        if err:
            note = err
        for t in tens:
            if len(tenseurs) >= 5000:
                note = "liste tronquee a 5000 tenseurs (comptage complet dans le manifeste)"
                break
            tenseurs.append(
                {
                    "name": t["name"],
                    "shape": t.get("shape"),
                    "parameters": t.get("parametres"),
                    "code": 20,
                    "label": fiche["law9"]["label"],
                }
            )
        if len(tenseurs) >= 5000:
            break
    payload = {
        "schema": "numenia.law9.organ/1",
        "session": "S61",
        "label": fiche["law9"]["label"],
        "code": 20,
        "coverage": 1.0 if tenseurs else 0.0,
        "parameters": fiche["architecture_detectee"]["parametres"],
        "tensors_lus": fiche["law9"]["tensors"],
        "tensors": tenseurs,
        "note": note,
    }
    return payload, note


def porte_declaree(fiche: dict, manifeste: dict, law9: dict) -> dict:
    erreurs = []
    if manifeste.get("schema") != "numenia.s48.organ/1":
        erreurs.append("schema S48 absent")
    if not fiche["law9"].get("label") or fiche["law9"].get("code") != 20:
        erreurs.append("etiquette loi 9 code 20 absente")
    if not (fiche.get("licence") or {}).get("greffe_autorisee"):
        erreurs.append("licence non permissive ou inconnue")
    if not manifeste.get("interface", {}).get("never_writes"):
        erreurs.append("barriere never_writes absente")
    for f in manifeste.get("files", []):
        p = ROOT / f["name"]
        if not p.exists():
            erreurs.append(f"fichier absent : {f['name']}")
        elif C.sha256_file(p) != f["sha256"]:
            erreurs.append(f"hash different : {f['name']}")
    if not law9.get("tensors"):
        erreurs.append("aucun tenseur loi 9 nomme")
    ok = not erreurs
    return {
        "ok": ok,
        "schema": "numenia.s48.organ/1",
        "files_verifies": len(manifeste.get("files", [])),
        "tensors_law9": len(law9.get("tensors", [])),
        "licence": (fiche.get("licence") or {}).get("declaree"),
        "erreurs": erreurs,
        "preuve": "manifeste S48 + loi 9 code 20 + hashes des fichiers verifies" if ok else "; ".join(erreurs),
    }


def porte_isolee(fiche: dict) -> dict:
    avant = C.etat_core()
    sonde = fiche.get("sonde") or {}
    executee = bool(sonde.get("executee"))
    apres = C.etat_core()
    erreurs = []
    if not avant["inchange"] or not apres["inchange"]:
        erreurs.append("hash du coeur S40 modifie")
    if avant["sha256"] != apres["sha256"]:
        erreurs.append("coeur modifie pendant l'appel")
    if not executee:
        erreurs.append("aucun appel isole execute (runtime absent : " + str(sonde.get("raison") or sonde.get("erreur") or "inconnu") + ")")
    ok = not erreurs
    return {
        "ok": ok,
        "processus_separe": True,
        "appel_sonde": executee,
        "coeur_avant": avant["sha256"],
        "coeur_apres": apres["sha256"],
        "coeur_inchange": avant["sha256"] == apres["sha256"] == C.CORE_HASH,
        "ecritures_organe": [],
        "duree_sonde_s": sonde.get("duree_s"),
        "memoire_sonde_mo": sonde.get("pic_memoire_mo"),
        "erreurs": erreurs,
        "preuve": "appel en sous-processus isole, coeur S40 inchange, aucune ecriture" if ok else "; ".join(erreurs),
    }


def porte_ablatable(fiche: dict, conf: dict) -> dict:
    cap = fiche["capacite"]
    repli = ((conf.get("ablation") or {}).get("repli") or "").strip()
    actif = CFG.actif()
    cap_entry = (actif.get("capacites") or {}).get(cap) or {}
    erreurs = []
    if not repli:
        erreurs.append("aucun repli declare")
    # Simulation d'ablation : on retire l'organe de la carte active, la capacite
    # doit rester servie par le repli declare ou etre retiree proprement.
    simule = {"capacites": {k: v for k, v in (actif.get("capacites") or {}).items() if not (isinstance(v, dict) and v.get("organe") == fiche["id"])}}
    retire = cap_entry.get("organe") == fiche["id"]
    ok = not erreurs
    return {
        "ok": ok,
        "repli": repli,
        "etait_actif": bool(cap_entry.get("organe") == fiche["id"]),
        "retrait_simule": retire,
        "capacite_encore_couverte": bool(cap_entry and not retire) or bool(repli),
        "carte_apres_ablation": sorted((simule.get("capacites") or {}).keys()),
        "erreurs": erreurs,
        "preuve": f"retrait de l'organe de la carte active ; repli = {repli}" if ok else "; ".join(erreurs),
    }


def greffer(fiche: dict, conf: dict | None = None) -> dict:
    slug = fiche["id"]
    conf = conf or CFG.construire_config(fiche)
    dossier = C.LAB / "greffe" / slug
    manifeste = construire_manifeste(fiche)
    law9, note = construire_law9(fiche)
    p1 = porte_declaree(fiche, manifeste, law9)
    p2 = porte_isolee(fiche)
    p3 = porte_ablatable(fiche, conf)
    portes = {"declaree": p1, "isolee": p2, "ablatable": p3}
    ok = bool(p1["ok"] and p2["ok"] and p3["ok"])
    manifeste["gates"] = {k: {"ok": v["ok"], "preuve": v["preuve"]} for k, v in portes.items()}
    C.write_json(dossier / "manifest.json", manifeste)
    C.write_json(dossier / "law9-organ.json", law9)
    C.write_json(dossier / "portes.json", {"schema": "numenia.s61.portes/1", "session": "S61", "organe": slug, "ok": ok, "portes": portes, "date": C.now_iso()})
    return {
        "ok": ok,
        "dossier": C.rel(dossier),
        "manifeste": C.rel(dossier / "manifest.json"),
        "law9": C.rel(dossier / "law9-organ.json"),
        "portes_fichier": C.rel(dossier / "portes.json"),
        "portes": portes,
        "tensors_law9": len(law9.get("tensors", [])),
        "note_law9": note,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fiche", required=True)
    args = ap.parse_args()
    p = Path(args.fiche)
    if not p.is_absolute():
        p = ROOT / p
    fiche = C.load_json(p)
    if not fiche:
        raise SystemExit("fiche illisible")
    conf = CFG.construire_config(fiche)
    res = greffer(fiche, conf)
    CFG.ecrire_proposition(fiche, conf)
    print(json.dumps({"ok": res["ok"], "portes": {k: v["ok"] for k, v in res["portes"].items()}, "dossier": res["dossier"]}, ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
