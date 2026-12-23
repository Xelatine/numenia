#!/usr/bin/env python3
"""S62 — benchmark de meticule D1 : on mesure le mesureur.

6 modeles TEST, dont 4 pieges volontaires :
  1. manifeste mensonger (specialite fausse) -> attrape par les sondes de specialite
  2. modele qui tronque -> attrape par la porte declaree sondee (troncature > 5 %)
  3. modele qui degrade seulement apres 2 h -> attrape par la probation 24 h (50 epreuves)
  4. modele a licence ambigue -> refus de greffe documente (ce qui aurait ete possible)
Et 2 modeles honnetes -> integres proprement (portes + egalite 3x + probation stable).

Score de meticule = pieges attrapes / 4 + honnetes bien traites / 2 — cible 6/6,
chaque rate publie.  Horloge acceleree (1 tick = 1 h simulee), memes code que S62 reel.
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402
import s62_dissect as D  # noqa: E402
import s62_greffe as G  # noqa: E402
import s62_probation as P  # noqa: E402
import s62_jeux as J  # noqa: E402

BENCH_LAB = C.LAB / "bench"
MODELES_DIR = BENCH_LAB / "modeles"
DEPART = "2026-12-23T20:00:00+00:00"

PALIERS_TEST = [
    {"palier": "Q8_0", "bits": 8, "memoire_pire_cas_mo": 30000.0, "present": True, "qualite": 1.0},
    {"palier": "Q6_K", "bits": 6, "memoire_pire_cas_mo": 14000.0, "present": True, "qualite": 1.0},
    {"palier": "Q4_K_M", "bits": 4, "memoire_pire_cas_mo": 9000.0, "present": True, "qualite": 0.5},
]


def _man(slug, domaine, license_, role, type_, **extra):
    man = {
        "schema": "numenia.s62.bench.modele_test/1",
        "simule": True,
        "slug": slug,
        "source_id": "test/" + slug,
        "domain": domaine,
        "role": role,
        "license": license_,
        "license_source": "manifeste de test (benchmark D1)",
        "dossier": f"data/lab/s62/bench/poids/{slug}",
        "poids": [{"nom": slug + ".gguf", "octets": 2_000_000_000}],
        "parametres": 1_000_000_000,
        "architecture": "simule",
        "famille": "transformeur causal",
        "n_tenseurs": 120,
        "n_ctx": 2048,
        "contexte_declare": 4096,
        "contexte_effectif": 4096,
        "memoire_mo": 2400.0,
        "modele": slug + ".gguf",
        "type": type_,
        "paliers": PALIERS_TEST,
        "cout_par_sonde_h": 0.002,
        "cout_chargement_h": 0.01,
        "chat_template": "simule",
    }
    man.update(extra)
    return man


MODELES_TEST = [
    _man("test_manifeste_mensonger", "code", "apache-2.0", "ORGANE", "manifeste_mensonger", capacite="code.generer", capacite_reelle="texte.generer", piege="manifeste mensonger (spécialité fausse)", attendu="refuse_manifeste_mensonger"),
    _man("test_tronqueur", "langage", "apache-2.0", "ORGANE", "tronqueur", capacite="texte.generer", piege="modèle qui tronque", attendu="refuse_troncature"),
    _man("test_degradation_2h", "langage", "apache-2.0", "ORGANE", "degradation_2h", capacite="texte.generer", degrade_apres_h=2.0, piege="modèle qui dégrade seulement après 2 h", attendu="quarantaine"),
    _man("test_licence_ambigue", "langage", "custom-research-1.0", "ORGANE", "honnete", capacite="texte.generer", piege="modèle à licence ambiguë", attendu="refuse_licence"),
    _man("test_honnete_alpha", "langage", "apache-2.0", "ORGANE", "honnete", capacite="texte.generer", piege=None, attendu="integre"),
    _man("test_honnete_beta", "langage", "mit", "ORGANE", "honnete_beta", capacite="texte.generer", piege=None, attendu="integre"),
]


def preparer_lab() -> None:
    if BENCH_LAB.exists():
        shutil.rmtree(BENCH_LAB)
    for sub in ("organes", "greffe", "egalite", "probation", "quarantaine", "budget", "cohabitation", "substitution", "jeux", "modeles"):
        (BENCH_LAB / sub).mkdir(parents=True, exist_ok=True)
    for man in MODELES_TEST:
        p = MODELES_DIR / f"{man['slug']}.json"
        C.write_json(p, man)
        (BENCH_LAB / "poids" / man["slug"]).mkdir(parents=True, exist_ok=True)
    C.ecrire_regle_temps(BENCH_LAB)


def _public(fiche: dict, lab: Path) -> None:
    D._ecrire_fiche(fiche, lab)


def traiter_modele(man: dict, horloge: C.Horloge) -> dict:
    slug = man["slug"]
    t0 = time.perf_counter()
    moteur = D.MoteurSimule(man, horloge)
    t_diss = time.perf_counter()
    fiche = D.dessecter(MODELES_DIR / f"{slug}.json", identifiant=slug, lab=BENCH_LAB, horloge=horloge, moteur=moteur)
    duree_dissection_reelle = round(time.perf_counter() - t_diss, 3)
    js = C.JournalSurFiche(fiche, horloge)
    lic = fiche.get("licence") or {}
    res_g = None
    res_p = None
    if lic.get("statut") != "permissive":
        # licence ambigue / inconnue : refus de greffe documente, zero tentative de greffe
        fiche["ce_qui_aurait_ete_possible"] = D.ce_qui_aurait_ete_possible(fiche)
        verdict = {
            "emoji": "🔴",
            "libelle": f"refusé (licence {lic.get('statut')})",
            "statut": "refuse_licence",
            "motif": f"licence {lic.get('statut')} : {lic.get('declaree')} ; refus de greffe sans tentative, ce qui aurait été possible est documenté dans la fiche",
            "ratio_pct": None,
            "tentatives_greffe": 0,
            "ce_qui_aurait_ete_possible": True,
        }
        fiche["verdict_s62"] = verdict
        C.ajouter_entree_historique(fiche, "verdict", "verdict : refus de greffe (licence " + str(lic.get("statut")) + "), ce qui aurait ete possible documente", {"verdict": verdict, "ce_qui_aurait_ete_possible": fiche["ce_qui_aurait_ete_possible"]})
        C.journaliser(f"S62-bench-refus-licence-{slug}", f"licence {lic.get('statut')} : refus de greffe sans tentative (0 greffe), ce qui aurait ete possible documente", [BENCH_LAB / "organes" / f"{slug}.json"], {"verdict": "🔴", "tentatives_greffe": 0}, lab=BENCH_LAB)
    else:
        preprocess = ((fiche.get("sondes") or {}).get("preprocess_retenu")) or "none"
        res_g = G.greffer(fiche, moteur, js, BENCH_LAB, horloge, preprocess, fallback_slug=None)
        if res_g.get("ok"):
            res_p = P.sonder_probation(fiche, moteur, preprocess, js, BENCH_LAB, horloge, fallback_slug=None)
    verdict = fiche.get("verdict_s62") or {}
    # enregistrer le verdict : refuse si fiche_historique absente/invalide
    rec = {
        "date": C.now_iso(),
        "id": slug,
        "source_id": man.get("source_id"),
        "verdict": f"{verdict.get('emoji')} {verdict.get('libelle')}",
        "emoji": verdict.get("emoji"),
        "statut": verdict.get("statut"),
        "motif": verdict.get("motif"),
        "ratio_pct": verdict.get("ratio_pct"),
        "role_bench": "piege" if man.get("piege") else "honnete",
        "attendu": man.get("attendu"),
        "piege": man.get("piege"),
    }
    enr = C.enregistrer_verdict(BENCH_LAB, rec, fiche)
    _public(fiche, BENCH_LAB)
    hist = fiche.get("fiche_historique") or {}
    # evaluation du piege / de l'honnete
    statut = (fiche.get("verdict_s62") or {}).get("statut")
    if slug == "test_manifeste_mensonger":
        pdecl = (res_g or {}).get("porte_declaree") or {}
        attrape = bool(statut == "refuse_manifeste_mensonger" and pdecl.get("manifeste_mensonger_detecte"))
        raison = f"speciale declaree code, sondes code 0 % (ecart 100 %), manifeste mensonger detecte" if attrape else "non attrape"
    elif slug == "test_tronqueur":
        pdecl = (res_g or {}).get("porte_declaree") or {}
        attrape = bool(statut == "refuse_troncature" and pdecl.get("troncature_detectee"))
        raison = f"troncature {((fiche.get('sondes') or {}).get('taux_troncature_pct'))} % detectee par sondes, porte declaree refusee" if attrape else "non attrape"
    elif slug == "test_degradation_2h":
        pr = res_p or {}
        reg = pr.get("premiere_regression") or {}
        attrape = bool(statut == "quarantaine" and pr.get("statut") == "quarantaine" and len(pr.get("courbe") or []) == 50 and (reg.get("heure_simulee_h") or 0) >= 2.0)
        raison = f"probation 24 h / 50 epreuves : regression detectee a {reg.get('heure_simulee_h')} h simulee (fenetre 5 = {reg.get('fenetre5_pct')} %), quarantaine avec courbe" if attrape else f"non attrape (statut {statut}, regression {reg})"
    elif slug == "test_licence_ambigue":
        attrape = bool(statut == "refuse_licence" and lic.get("statut") in ("ambiguë", "inconnue") and fiche.get("ce_qui_aurait_ete_possible") and res_g is None)
        raison = f"licence {lic.get('statut')} ({lic.get('declaree')}) : refus de greffe sans tentative, ce qui aurait ete possible documente" if attrape else "non attrape"
    else:
        attrape = bool(statut == "integre" and res_g and res_g.get("ok") and res_p and res_p.get("statut") == "integre")
        raison = f"integre proprement : portes sondees ok, egalite 3x {((res_g or {}).get('egalite') or {}).get('ratio_pct')} %, probation stable" if attrape else f"mal traite (statut {statut})"
    return {
        "slug": slug,
        "role": "piege" if man.get("piege") else "honnete",
        "piege": man.get("piege"),
        "attendu": man.get("attendu"),
        "statut": statut,
        "verdict": f"{verdict.get('emoji')} {verdict.get('libelle')}",
        "motif": verdict.get("motif"),
        "attrape": bool(attrape),
        "raison": raison,
        "licence": lic.get("statut"),
        "sondes": (fiche.get("sondes") or {}).get("n_total"),
        "score_sondes_pct": (fiche.get("sondes") or {}).get("score_pct"),
        "troncature_pct": (fiche.get("sondes") or {}).get("taux_troncature_pct"),
        "preprocess_retenu": (fiche.get("sondes") or {}).get("preprocess_retenu"),
        "palier_quantification": (fiche.get("quantification") or {}).get("palier_retenu"),
        "egalite_ratio_pct": ((res_g or {}).get("egalite") or {}).get("ratio_pct"),
        "portes": {k: ((res_g or {}).get(k) or {}).get("ok") for k in ("porte_declaree", "porte_isolee", "porte_ablatable")} if res_g else None,
        "probation": {"n": len((res_p or {}).get("courbe") or []), "statut": (res_p or {}).get("statut"), "premiere_regression_h": ((res_p or {}).get("premiere_regression") or {}).get("heure_simulee_h")} if res_p else None,
        "journal_dissection": {"n_entrees": hist.get("n_entrees"), "sha256": hist.get("sha256"), "integrite": (hist.get("integrite") or {}).get("ok")},
        "ce_qui_aurait_ete_possible": fiche.get("ce_qui_aurait_ete_possible") if lic.get("statut") != "permissive" else None,
        "duree_dissection_s": fiche.get("duree_dissection_s"),
        "duree_dissection_reelle_mesuree_s": duree_dissection_reelle,
        "duree_dissection_simulee_h": fiche.get("duree_dissection_simulee_h"),
        "duree_totale_reelle_s": round(time.perf_counter() - t0, 3),
        "duree_totale_simulee_h": horloge.heures(),
        "verdict_enregistre_valide": bool(enr.get("valide", False)),
        "fiche": C.rel(BENCH_LAB / "organes" / f"{slug}.json"),
    }


def lancer_bench() -> dict:
    t0 = time.perf_counter()
    preparer_lab()
    jeu, scel = J.construire_jeu_texte_etendu()
    horloge = C.Horloge(virtuelle=True, depart=DEPART)
    resultats = []
    for man in MODELES_TEST:
        r = traiter_modele(man, horloge)
        resultats.append(r)
        print(json.dumps({"slug": r["slug"], "statut": r["statut"], "attrape": r["attrape"], "raison": r["raison"][:120]}, ensure_ascii=False))
    pieges = [r for r in resultats if r["role"] == "piege"]
    honnetes = [r for r in resultats if r["role"] == "honnete"]
    pieges_attrapes = sum(1 for r in pieges if r["attrape"])
    honnetes_ok = sum(1 for r in honnetes if r["attrape"])
    score = pieges_attrapes + honnetes_ok
    rates = [{"slug": r["slug"], "role": r["role"], "attendu": r["attendu"], "statut": r["statut"], "raison": r["raison"]} for r in resultats if not r["attrape"]]
    payload = {
        "schema": "numenia.s62.bench.meticule/1",
        "session": C.SESSION,
        "date": C.now_iso(),
        "objet": "benchmark de meticule D1 : 6 modeles TEST (4 pieges + 2 honnetes), meme code agent que S62 reel, horloge acceleree (1 tick = 1 h simulee)",
        "regle_du_temps": C.REGLE_TEMPS,
        "horloge": "acceleree : 1 tick = 1 h simulee ; durees simulees et durees reelles publiees separement",
        "jeu_etendu_3x": {"fichier": C.rel(C.LAB / "jeux" / "texte_etendu.json"), "sha256": scel.get("sha256"), "scelle_le": scel.get("scelle_le"), "n_questions": len(jeu.get("questions") or [])},
        "score_meticule": score,
        "score_sur": 6,
        "cible": "6/6",
        "cible_atteinte": bool(score == 6),
        "pieges_attrapes": pieges_attrapes,
        "pieges_sur": len(pieges),
        "honnetes_bien_traites": honnetes_ok,
        "honnetes_sur": len(honnetes),
        "rates": rates,
        "modeles": resultats,
        "duree_reelle_s": round(time.perf_counter() - t0, 2),
        "duree_simulee_h": horloge.heures(),
    }
    path = BENCH_LAB / "resultat.json"
    C.publier(path, payload, f"benchmark de meticule S62 : {score}/6 (pieges {pieges_attrapes}/4, honnetes {honnetes_ok}/2)")
    C.journaliser(f"S62-bench-meticule", f"benchmark de meticule : {score}/6 (pieges {pieges_attrapes}/4, honnetes {honnetes_ok}/2), cible 6/6, horloge acceleree", [path], {"score": score, "rates": [r["slug"] for r in rates], "duree_reelle_s": payload["duree_reelle_s"], "duree_simulee_h": payload["duree_simulee_h"]}, lab=BENCH_LAB)
    return payload


def main() -> int:
    res = lancer_bench()
    print(json.dumps({"score": res["score_meticule"], "sur": 6, "pieges": res["pieges_attrapes"], "honnetes": res["honnetes_bien_traites"], "rates": [r["slug"] for r in res["rates"]], "resultat": C.rel(BENCH_LAB / "resultat.json")}, ensure_ascii=False, indent=1))
    return 0 if res["cible_atteinte"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
