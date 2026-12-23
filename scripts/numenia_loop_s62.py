#!/usr/bin/env python3
"""S62 — la boucle sans pression de duree : aucun timeout global, aucune limite arbitraire.

Chaque IA deposee dans models/inbox/ est :
  1. dissectee en profondeur (>= 20 sondes, seuils reels, quantification) avec
     journal de dissection obligatoire (fiche_historique) ;
  2. licence non commerciale -> refus ABSOLU et instantane ; licence ambigue ->
     refus de greffe documente ;
  3. refus technique -> portes : runtime natif, substitution locale deja
     presente, portage leger (3 voies documentees) ;
  4. greffee par le tunnel S48 avec portes sondees (specs < 5 %, pollution 20
     cas, ablation 5 niveaux, egalite S60 sur jeu etendu 3x scelle) ;
  5. mise en probation : 50 epreuves de fusion mixte sur 24 h, quarantaine avec
     courbe complete si regression ;
  6. verdict publie seulement avec fiche_historique valide (sinon INVALIDE).

Aucun timeout global n'est pose : la seule limite est physique (RAM, disque) et
constitutionnelle.  Usage :
    .venv/Scripts/python.exe scripts/numenia_loop_s62.py --statut
    .venv/Scripts/python.exe scripts/numenia_loop_s62.py --once
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_dissect as D  # noqa: E402
import s62_greffe as G  # noqa: E402
import s62_probation as P  # noqa: E402

ETAT = C.LAB / "boucle" / "etat.json"
VERDICTS = C.LAB / "verdicts.json"
ETAT_S61 = C.S61 / "boucle" / "etat.json"


def _etat() -> dict:
    return C.load_json(ETAT, {"schema": "numenia.s62.boucle.etat/1", "session": C.SESSION, "traites": {}}) or {"schema": "numenia.s62.boucle.etat/1", "session": C.SESSION, "traites": {}}


def _ecrire_etat(etat: dict) -> None:
    C.write_json(ETAT, etat)


def empreinte_item(item: Path) -> str:
    if item.is_file():
        return C.sha256_objet({"entree": C.rel(item), "sha256": C.sha256_file(item)})
    man = item / "manifest.json"
    return C.sha256_objet({"entree": C.rel(item), "manifeste": C.sha256_file(man) if man.exists() else None, "fichiers": sorted(p.name for p in item.iterdir())[:50]})


def detecter_inbox() -> list[Path]:
    C.INBOX.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(C.INBOX.iterdir()):
        if p.name.startswith(".") or p.name.lower() in {"readme.md", "readme.txt", "traites"}:
            continue
        if p.is_dir() or p.suffix.lower() in {".json", ".gguf", ".safetensors", ".onnx", ".pt", ".pth", ".bin"}:
            out.append(p)
    return out


def _moteur_depuis_fiche(fiche: dict):
    if fiche.get("simule"):
        return None
    dossier = ROOT / fiche.get("dossier", "")
    if not dossier.exists():
        return None
    ggufs = sorted(dossier.glob("*.gguf"))
    mains = [g for g in ggufs if "mmproj" not in g.name.lower()] or ggufs
    if not mains or fiche.get("capacite") != "texte.generer":
        return None
    return D.MoteurGGUF(C.rel(max(mains, key=lambda p: p.stat().st_size)), preprocess="none", n_ctx=2048)


def traiter_item(item: Path, horloge: C.Horloge) -> dict:
    debut = C.now_iso()
    empreinte = empreinte_item(item)
    C.ecrire_regle_temps()
    fiche = D.dessecter(item, lab=C.LAB, horloge=horloge)
    slug = fiche["id"]
    verdict = dict(fiche.get("verdict_s62") or {})
    res_g = None
    res_p = None
    preprocess = ((fiche.get("sondes") or {}).get("preprocess_retenu")) or "none"
    moteur = _moteur_depuis_fiche(fiche)
    if (fiche.get("licence") or {}).get("statut") == "permissive" and moteur is not None:
        js = C.JournalSurFiche(fiche, horloge)
        res_g = G.greffer(fiche, moteur, js, C.LAB, horloge, preprocess, fallback_slug=None)
        if res_g.get("ok"):
            res_p = P.sonder_probation(fiche, moteur, preprocess, js, C.LAB, horloge, fallback_slug=None)
        verdict = dict(fiche.get("verdict_s62") or {})
        D._ecrire_fiche(fiche, C.LAB)
    rec = {
        "date": debut,
        "empreinte": empreinte,
        "entree": C.rel(item),
        "id": slug,
        "source_id": fiche.get("source_id"),
        "verdict": f"{verdict.get('emoji')} {verdict.get('libelle')}",
        "emoji": verdict.get("emoji"),
        "statut": verdict.get("statut"),
        "motif": verdict.get("motif"),
        "ratio_pct": verdict.get("ratio_pct"),
        "duree_dissection_s": fiche.get("duree_dissection_s"),
        "probation": {"statut": (res_p or {}).get("statut"), "premiere_regression_h": ((res_p or {}).get("premiere_regression") or {}).get("heure_simulee_h")} if res_p else None,
    }
    enr = C.enregistrer_verdict(C.LAB, rec, fiche)
    C.journaliser(
        f"S62-ingestion-{slug}",
        f"ingestion S62 : {verdict.get('emoji')} {verdict.get('libelle')} (dissection {fiche.get('duree_dissection_s')} s, historique {((fiche.get('fiche_historique') or {}).get('n_entrees'))} entrees)",
        [C.LAB / "organes" / f"{slug}.json"],
        {"statut": verdict.get("statut"), "valide": bool(enr.get("valide", False))},
        lab=C.LAB,
    )
    return enr


def once(verbeux: bool = True) -> list[dict]:
    etat = _etat()
    etat61 = (C.load_json(ETAT_S61, {}) or {}).get("traites", {}) or {}
    resultats = []
    for item in detecter_inbox():
        emp = empreinte_item(item)
        if emp in etat.get("traites", {}) or emp in etat61:
            continue
        rec = traiter_item(item, C.Horloge())
        etat.setdefault("traites", {})[emp] = {"id": rec.get("id"), "date": rec.get("date"), "verdict": rec.get("verdict"), "statut": rec.get("statut"), "motif": rec.get("motif")}
        _ecrire_etat(etat)
        resultats.append(rec)
        if verbeux:
            print(json.dumps({k: rec.get(k) for k in ("id", "verdict", "statut", "duree_dissection_s", "motif")}, ensure_ascii=False))
    if verbeux and not resultats:
        print("inbox S62 : aucun nouvel element (les depots deja traites S61/S62 sont herites)")
    C.ecrire_regle_temps()
    return resultats


def statut() -> dict:
    etat = _etat()
    v = C.load_json(VERDICTS, {}) or {}
    return {
        "session": C.SESSION,
        "regle_du_temps": C.REGLE_TEMPS,
        "pression_de_duree": "aucun timeout global, aucune limite arbitraire de tentatives ; limite physique (RAM/disque) + constitution",
        "inbox": [C.rel(p) for p in detecter_inbox()],
        "traites_s62": len(etat.get("traites", {})),
        "verdicts_s62": [{"id": e.get("id"), "statut": e.get("statut"), "verdict": e.get("verdict")} for e in v.get("entrees", [])],
        "probation": "50 epreuves de fusion mixte / 24 h ; quarantaine avec courbe complete si regression",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--statut", action="store_true")
    ap.add_argument("--boucle", type=float, default=None, help="intervalle entre deux passages (aucun timeout sur les traitements)")
    args = ap.parse_args()
    if args.statut:
        print(json.dumps(statut(), ensure_ascii=False, indent=1))
        return 0
    if args.once:
        once()
        return 0
    if args.boucle is not None:
        print("boucle S62 : aucune pression de duree (Ctrl+C pour arreter)")
        try:
            while True:
                once()
                time.sleep(max(1.0, float(args.boucle)))
        except KeyboardInterrupt:
            print("boucle S62 arretee")
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
