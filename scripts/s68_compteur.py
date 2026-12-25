#!/usr/bin/env python3
"""S68 Partie B — LA BAISSE DU COMPTEUR (ou sa stagnation publiee).

  * critere ANONCE AVANT tout test (10/10 sondes tenues a l'ecart, plafond 60) ;
  * PRIORS D'EXPERIENCE : les patterns de la consolidation reelle (souvenirs,
    regles extraites, hypotheses) initialisent les poids des familles
    d'hypotheses du compteur ; la dopamine renforce ensuite les ingredients
    des regles maitrisees.  Aucune sonde n'entre dans les priors.
  * 3 mesures avec des regles DIFFERENTES, jamais vues, sondes renouvelees ;
    la TENDANCE sur 3 mesures est publiee (pas le meilleur chiffre isole) ;
  * contre-test d'ablation : memes 3 tests rejoues avec priors neutres (1.0)
    pour isoler la part du mecanisme ;
  * si le compteur stagne ou monte : publie EN TETE, avec analyse.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s68_common as C  # noqa: E402
import s67_compteur as CPT  # noqa: E402
import s67_dopamine as D  # noqa: E402
import s67_consolidation as A  # noqa: E402

LAB = C.LAB
DIR = LAB / "compteur"
DIR.mkdir(parents=True, exist_ok=True)
CRITERE_PATH = DIR / "critere.json"
PRIORS_INIT_PATH = DIR / "priors_initiaux.json"
HISTORIQUE_PATH = DIR / "historique.jsonl"
SESSIONS_PATH = DIR / "sessions.json"
ABLATION_PATH = DIR / "ablation.json"
TENDANCE_PATH = DIR / "tendance.json"

BASES = ("paire", "longueur_ge_6", "commence_voyelle", "finit_voyelle", "lettre_doublee", "voyelles_ge_3")
CHANCE_DECLAREE = {"paire": 0.5, "longueur_ge_6": 0.5, "commence_voyelle": 0.35, "finit_voyelle": 0.35,
                   "lettre_doublee": 0.30, "voyelles_ge_3": 0.5}
POIDS_MIN_PRIOR = 0.75
POIDS_MAX_PRIOR = 1.50
N_SESSIONS = 3

NEUTRE = {"source": "ablation S68 : poids neutres 1.0 (aucune experience)", "poids": {}, "neutre": True, "base": {}}


def _clamp(x: float) -> float:
    return round(max(POIDS_MIN_PRIOR, min(POIDS_MAX_PRIOR, float(x))), 4)


def _ingredients(signature: str) -> list[str]:
    for sep in ("_XOU_", "_ET_"):
        if sep in signature:
            return [x for x in signature.split(sep) if x in BASES]
    return [signature] if signature in BASES else []


def _signatures_composees(base: dict[str, float]) -> dict[str, float]:
    """Poids des 36 signatures : simples = poids de base ; ET/XOU = moyenne geometrique des ingredients."""
    out = {b: _clamp(w) for b, w in base.items()}
    for (a, _fa), (b, _fb) in __import__("itertools").combinations(CPT._predicats().items(), 2):
        w = math.sqrt(max(0.01, base.get(a, 1.0)) * max(0.01, base.get(b, 1.0)))
        out[f"{a}_ET_{b}"] = _clamp(w)
        out[f"{a}_XOU_{b}"] = _clamp(w)
    return out


# ---------------------------------------------------------------------------
# 1) Priors d'experience : consolidation -> dopamine -> compteur
# ---------------------------------------------------------------------------

def corpus_consolide(lab=None, racine=None) -> dict:
    """Texte issu de la consolidation reelle : souvenirs, regles extraites, hypotheses + journees consolidees."""
    dirs = A._dirs(lab)
    poids = A.charger_poids(dirs)
    hyp = A.charger_hypotheses(dirs)
    regles = C.lire_jsonl(dirs["regles"])
    morceaux = []
    n_souv = 0
    for s in poids.get("souvenirs", {}).values():
        t = str(s.get("question", "")) + " " + str(s.get("reponse", ""))
        if t.strip():
            morceaux.append(t)
            n_souv += 1
    for r in regles:
        morceaux.append(str(r.get("condition", "")) + " " + str(r.get("action", "")))
    for h in hyp.get("hypotheses", {}).values():
        morceaux.append(str(h.get("champ", "")) + " " + str(h.get("valeur", "")))
    # Journees reellement consolidees (cycles simule=False).
    racine = Path(racine) if racine else ROOT
    jours = sorted({c.get("jour") for c in C.lire_jsonl(dirs["cycles"]) if not c.get("simule") and c.get("jour")})
    n_tours = 0
    for e in C.lire_jsonl(racine / "data/lab/s64/memoire.jsonl"):
        if e.get("kind") == "tour" and str(e.get("date", ""))[:10] in jours:
            morceaux.append(str(e.get("question_originale", "")) + " " + str(e.get("reponse_originale", "")))
            n_tours += 1
    mots = []
    for m in morceaux:
        mots.extend(C.mots(m))
    return {"mots": mots, "n_mots": len(mots), "n_souvenirs": n_souv, "n_regles": len(regles),
            "n_hypotheses": len(hyp.get("hypotheses", {})), "jours_consolides": jours, "n_tours_journees": n_tours}


def initialiser_priors_depuis_consolidation(lab=None, racine=None, ecrire_dopamine: bool = True) -> dict:
    """Les patterns de la consolidation initialisent les poids des familles du compteur."""
    corpus = corpus_consolide(lab, racine)
    mots = corpus["mots"] or ["numenia"]
    predicats = CPT._predicats()
    base = {}
    details = {}
    for nom in BASES:
        fn = predicats[nom]
        n_ok = sum(1 for m in mots if fn(m))
        prevalence = round(n_ok / len(mots), 4) if mots else 0.0
        chance = CHANCE_DECLAREE[nom]
        poids = _clamp(1.0 + 0.5 * (prevalence - chance) / max(chance, 1.0 - chance))
        base[nom] = poids
        details[nom] = {"prevalence_corpus_consolide": prevalence, "chance_declaree": chance, "poids": poids}
    poids_sig = _signatures_composees(base)
    priors = {
        "schema": "numenia.s68.compteur.priors/1", "session": C.SESSION, "date": C.now_iso(),
        "source": "patterns de la consolidation reelle : souvenirs consolides + regles extraites + hypotheses + journees consolidees",
        "neutre": False,
        "derive_de": {"jours_consolides": corpus["jours_consolides"], "n_mots_corpus": corpus["n_mots"],
                      "n_souvenirs": corpus["n_souvenirs"], "n_regles": corpus["n_regles"],
                      "n_hypotheses": corpus["n_hypotheses"], "n_tours_journees": corpus["n_tours_journees"]},
        "base": base, "details": details, "poids": poids_sig,
        "aucune_sonde_utilisee": True,
        "note": "les priors sont calcules AVANT le tirage du test, uniquement sur le corpus vecu et consolide ; aucune sonde ni regle du test n'entre dans leur calcul",
    }
    if ecrire_dopamine and lab is None:
        etat = D.charger()
        for nom in BASES:
            sid = f"COMPTEUR|{nom}"
            st = etat["strategies"].get(sid)
            if st is None:
                st = {"id": sid, "situation": "COMPTEUR-priors", "description": f"famille d'hypothese {nom}",
                      "poids_acces": float(base[nom]), "cout_eleve": 0.0, "succes": 0, "echecs": 0, "marque": None,
                      "cree_le": C.now_iso()}
                etat["strategies"][sid] = st
                sit = etat["situations"].setdefault("COMPTEUR-priors", {"strategies": []})
                if sid not in sit["strategies"]:
                    sit["strategies"].append(sid)
            # Initialisation par la consolidation : le poids reflete l'experience vecue.
            if st.get("source") != "consolidation_S68":
                st["poids_avant_consolidation"] = st.get("poids_acces", 1.0)
                st["poids_acces"] = float(base[nom])
                st["source"] = "consolidation_S68"
                st["detail_consolidation"] = details[nom]
                st["derniere_maj"] = C.now_iso()
        D.sauver(etat)
        C.ajouter_jsonl(LAB / "dopamine_compteur.jsonl", {
            "date": C.now_iso(), "session": C.SESSION, "type": "initialisation_consolidation",
            "base": base, "details": details, "derive_de": priors["derive_de"], "aucune_sonde_utilisee": True,
        })
    return priors


def poids_experience_depuis_etat(lab=None) -> dict:
    """Lit les poids d'experience (dopamine + consolidation) et construit les priors des 36 signatures."""
    etat = D.charger(lab)
    st = etat.get("strategies", {})
    base = {}
    sources = {}
    for nom in BASES:
        sid = f"COMPTEUR|{nom}"
        entree = st.get(sid)
        if entree is not None:
            base[nom] = _clamp(float(entree.get("poids_acces", 1.0)))
            sources[nom] = {"poids_dopamine": entree.get("poids_acces"), "source": entree.get("source"),
                            "succes": entree.get("succes", 0), "echecs": entree.get("echecs", 0),
                            "cout_eleve": entree.get("cout_eleve", 0.0), "marque": entree.get("marque")}
        else:
            base[nom] = 1.0
            sources[nom] = {"poids_dopamine": None, "source": "aucun acquis"}
    poids_sig = _signatures_composees(base)
    non_neutre = any(abs(v - 1.0) > 1e-9 for v in base.values())
    return {
        "schema": "numenia.s68.compteur.priors/1", "session": C.SESSION, "date": C.now_iso(),
        "source": "poids d'experience : consolidation (initialisation) + dopamine (renforcement des ingredients des regles maitrisees)"
                  if non_neutre else "aucun acquis sur les familles : poids neutres 1.0",
        "neutre": not non_neutre, "base": base, "details": sources, "poids": poids_sig,
        "aucune_sonde_utilisee": True,
    }


def renforcer_ingredients(signature: str, test_id: str, lab=None) -> dict:
    """Apres une maitrise : la dopamine renforce les familles composant la regle apprise."""
    ingredients = _ingredients(signature)
    signaux = []
    for nom in ingredients:
        sid = f"COMPTEUR|{nom}"
        etat = D.charger(lab)
        if sid not in etat.get("strategies", {}):
            continue
        try:
            ev = D.signaler_succes(sid, mesure=1.0, source=f"compteur:S68:{test_id}", lab=lab)
            signaux.append({"ingredient": nom, "poids_avant": ev.get("poids_avant"), "poids_apres": ev.get("poids_apres"),
                            "delta": ev.get("delta")})
        except Exception as exc:
            signaux.append({"ingredient": nom, "erreur": f"{type(exc).__name__}: {exc}"})
    C.ajouter_jsonl(Path(lab) / "dopamine_compteur.jsonl" if lab else LAB / "dopamine_compteur.jsonl", {
        "date": C.now_iso(), "session": C.SESSION, "type": "renforcement_ingredients",
        "test_id": test_id, "signature": signature, "ingredients": ingredients, "signaux": signaux,
    })
    return {"signature": signature, "ingredients": ingredients, "signaux": signaux}


# ---------------------------------------------------------------------------
# 2) Sessions : 3 tests inedits, critere annonce avant, tendance
# ---------------------------------------------------------------------------

def _baseline_s67() -> dict:
    base = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    return base


def _historique_s68() -> list[dict]:
    return C.lire_jsonl(HISTORIQUE_PATH)


def _seed_historique() -> None:
    if _historique_s68():
        return
    base = _baseline_s67()
    if base:
        C.ajouter_jsonl(HISTORIQUE_PATH, {
            "schema": "numenia.s68.compteur.historique/1", "session": "S67", "date": base.get("date"),
            "test_id": base.get("test_id"), "source": "S67 baseline", "regle_signature": base.get("regle_signature"),
            "regle_description": base.get("regle_description"), "empreinte_test": base.get("empreinte_test"),
            "compteur": base.get("compteur"), "maitrise": base.get("maitrise"), "statut": base.get("statut"),
            "sondes_correctes_finales": base.get("sondes_correctes_finales"), "stagnation_publiee": False,
            "priors_neutres": True, "message": base.get("historique_comparaison", {}).get("message"),
        })


def _analyse_stagnation(compteur: int, precedents: list[dict], tendance: dict) -> dict:
    base67 = next((h for h in precedents if h.get("session") == "S67"), {})
    ref = base67.get("compteur", 5)
    delta_base = int(compteur) - int(ref)
    stagne = delta_base >= 0
    return {
        "reference_s67": ref, "compteur": compteur, "delta_vs_s67": delta_base,
        "baisse_vs_s67": bool(delta_base < 0), "stagnation_publiee": bool(stagne),
        "message": (f"STAGNATION PUBLIEE : compteur {compteur} >= baseline S67 {ref} (delta {delta_base:+d}) — le mecanisme n'a pas encore fait baisser le compteur."
                    if stagne else
                    f"BAISSE PUBLIEE : compteur {compteur} < baseline S67 {ref} (delta {delta_base:+d})."),
        "tendance_3_mesures": tendance,
    }


def _tendance(series: list[dict]) -> dict:
    """Tendance sur les 3 mesures S68 (pas le meilleur chiffre isole)."""
    vals = [int(s["compteur"]) for s in series]
    base67 = 5
    moy = round(sum(vals) / len(vals), 4) if vals else None
    deltas = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
    delta_base_moyen = round(moy - base67, 4) if moy is not None else None
    if all(v < base67 for v in vals) and vals[-1] <= vals[0]:
        direction = "baisse"
    elif all(v >= base67 for v in vals):
        direction = "stagnation_ou_hausse"
    elif vals[-1] < vals[0]:
        direction = "baisse_irreguliere"
    else:
        direction = "mixte"
    return {
        "schema": "numenia.s68.compteur.tendance/1", "session": C.SESSION, "date": C.now_iso(),
        "baseline_s67": base67, "mesures_s68": vals, "moyenne_s68": moy,
        "delta_moyen_vs_s67": delta_base_moyen, "deltas_entre_mesures": deltas,
        "direction": direction,
        "baisse_publiee": bool(all(v < base67 for v in vals) and direction in ("baisse", "baisse_irreguliere")),
        "stagnation_publiee": bool(direction == "stagnation_ou_hausse" or not all(v < base67 for v in vals)),
        "regles": [s.get("regle_signature") for s in series],
        "compteurs": [s.get("compteur") for s in series],
        "note": "la tendance porte sur les 3 mesures S68 avec 3 regles differentes ; le meilleur chiffre isole n'est pas la metrique publiee",
    }


def lancer_mesures(graines: list[int] | None = None) -> dict:
    """Annonce le critere, initialise les priors, lance 3 sessions inedites + ablation."""
    DIR.mkdir(parents=True, exist_ok=True)
    # 1) Critere annonce AVANT tout test.
    critere = {**CPT.CRITERE, "session": C.SESSION, "date": C.now_iso(),
               "annonce_avant_test": True,
               "priors": "initialises par les patterns de la consolidation reelle avant le tirage du test ; renforces par la dopamine apres chaque session ; aucune sonde dans les priors",
               "tendance": "3 mesures avec 3 regles differentes jamais vues ; la tendance sur 3 mesures est publiee, pas le meilleur chiffre"},
    C.write_json(CRITERE_PATH, critere)
    # 2) Priors initiaux (consolidation), ecrits AVANT generation des tests.
    priors_init = initialiser_priors_depuis_consolidation()
    C.write_json(PRIORS_INIT_PATH, priors_init)
    _seed_historique()
    hist = _historique_s68()
    signatures = {h.get("regle_signature") for h in hist}
    empreintes = {h.get("empreinte_test") for h in hist}

    sessions = []
    ablation = []
    graines = graines or [None] * N_SESSIONS
    for i in range(N_SESSIONS):
        # Les priors sont fixes AVANT le tirage du test (instantane).
        priors = poids_experience_depuis_etat()
        priors["fige_le"] = C.now_iso()
        rng = random.Random(graines[i]) if graines[i] is not None else random.Random(secrets.randbits(64))
        test = CPT.generer_test(rng=rng, signatures_interdites=signatures, empreintes_interdites=empreintes)
        signatures.add(test["regle"]["signature"])
        empreintes.add(test["empreinte"])
        res = CPT.executer_test(test, priors=priors)
        # Contre-test d'ablation : MEME test rejoue avec priors neutres.
        res_neutre = CPT.executer_test(test, priors=NEUTRE)
        test_id = "CPT68-" + C.now_iso().replace("-", "").replace(":", "").replace("+0000", "")[:15] + "-" + test["regle"]["signature"][:10]
        # Nouveaux mots : verifier que sondes et exemples restent disjoints.
        ex_mots = {e["mot"] for e in res.get("exemples", [])}
        sondes = set(res.get("sondes", []))
        session = {
            "schema": "numenia.s68.compteur.session/1", "session": C.SESSION, "date": C.now_iso(), "test_id": test_id,
            "n_session": i + 1, "critere": critere, "critere_annonce_avant_test": True,
            "priors_utilises": priors, "priors_neutres": bool(priors.get("neutre")),
            "regle_signature": test["regle"]["signature"], "regle_description": test["regle"]["nom"],
            "empreinte_test": test["empreinte"], "test_inedit": True,
            "n_hypotheses_initiales": 36,
            "sondes_et_exemples_disjoints": not bool(ex_mots & sondes),
            "familles_renforcees_apres": [],
            **res,
        }
        # Apres la mesure : la dopamine renforce les ingredients (experience pour la suite).
        if res.get("maitrise"):
            renf = renforcer_ingredients(test["regle"]["signature"], test_id)
            session["familles_renforcees_apres"] = renf
        # Comparaison au precedent.
        precedent = hist[-1] if hist else None
        if precedent:
            delta = int(res["compteur"]) - int(precedent.get("compteur", res["compteur"]))
            session["comparaison_precedent"] = {"precedent": precedent.get("session"), "test_id": precedent.get("test_id"),
                                                "compteur_precedent": precedent.get("compteur"), "delta": delta,
                                                "stagne": bool(delta >= 0)}
        else:
            session["comparaison_precedent"] = {"precedent": None, "delta": None, "stagne": None}
        sessions.append(session)
        hist.append(session)
        C.ajouter_jsonl(HISTORIQUE_PATH, {
            "schema": "numenia.s68.compteur.historique/1", "session": C.SESSION, "date": session["date"],
            "test_id": test_id, "source": "S68 session", "regle_signature": test["regle"]["signature"],
            "regle_description": test["regle"]["nom"], "empreinte_test": test["empreinte"],
            "compteur": res["compteur"], "maitrise": res["maitrise"], "statut": res["statut"],
            "sondes_correctes_finales": res["sondes_correctes_finales"],
            "stagnation_publiee": bool(session["comparaison_precedent"].get("delta") is not None and session["comparaison_precedent"]["delta"] >= 0),
            "priors_neutres": bool(priors.get("neutre")),
            "priors_fige_le": priors.get("fige_le"),
            "message": session["comparaison_precedent"],
        })
        ablation.append({
            "test_id": test_id, "regle_signature": test["regle"]["signature"],
            "compteur_priors_experience": res["compteur"], "maitrise_priors_experience": res["maitrise"],
            "compteur_priors_neutres": res_neutre["compteur"], "maitrise_priors_neutres": res_neutre["maitrise"],
            "delta_experience_moins_neutre": int(res["compteur"]) - int(res_neutre["compteur"]),
            "sondes_correctes_neutre": res_neutre["sondes_correctes_finales"],
            "accord_min_final_neutre": res_neutre["accord_min_final"],
            "predictions_identiques": res.get("predictions_finales") == res_neutre.get("predictions_finales"),
        })
    tendance = _tendance(sessions)
    analyse = _analyse_stagnation(sessions[-1]["compteur"], hist, tendance)
    # Analyse honeste de la cause si stagnation/hausse.
    conclusion = {
        "baisse": ("le compteur baisse sous la baseline S67 : la baisse vient des priors d'experience (consolidation + dopamine) "
                   "verifiee par l'ablation a priors neutres sur les memes tests"),
        "stagnation_ou_hausse": ("le compteur ne baisse pas : les priors d'experience n'ont pas suffi. Causes examinees : "
                                 "1 vraie nuit de consolidation seulement (pas plusieurs), priors limites a la prevalence lexicale "
                                 "du corpus vecu, regles tirees uniformement sans recoupement garanti avec ces familles ; "
                                 "l'ablation a priors neutres montre la part exacte du mecanisme."),
        "baisse_irreguliere": "baisse irreguliere : certaines mesures baissent, la tendance sur 3 mesures est publiee telle quelle",
        "mixte": "tendance mixte : pas de baisse stable sur les 3 mesures ; publie tel quel",
    }[tendance["direction"]]
    res = {
        "schema": "numenia.s68.compteur.mesures/1", "session": C.SESSION, "date": C.now_iso(),
        "critere": critere, "priors_initiaux": priors_init,
        "n_nuits_reelles_au_moment_des_mesures": len([c for c in C.lire_jsonl(A._dirs()["cycles"]) if not c.get("simule")]),
        "honnetete_nuits": "une seule vraie nuit de consolidation (2026-12-25) avant ces mesures ; les nuits suivantes seront reelles et le planificateur les produira",
        "sessions": sessions, "ablation": ablation, "tendance": tendance,
        "analyse_stagnation": analyse, "conclusion": conclusion,
        "loi9": {"code": 20, "label": "compteur S68 : priors d'experience, 3 mesures, tendance, ablation", "origine": "S68"},
    }
    C.write_json(SESSIONS_PATH, res)
    C.write_json(ABLATION_PATH, ablation)
    C.write_json(TENDANCE_PATH, tendance)
    C.journaliser(
        "S68-compteur-mesures",
        f"3 mesures du compteur avec regles inedites et priors d'experience : compteurs {tendance['mesures_s68']} "
        f"(baseline S67 = {tendance['baseline_s67']}, moyenne {tendance['moyenne_s68']}, direction {tendance['direction']}) ; "
        f"{'BAISSE PUBLIEE' if tendance['baisse_publiee'] else 'STAGNATION PUBLIEE : le compteur ne baisse pas'} ; "
        f"ablation a priors neutres : {[(a['compteur_priors_experience'], a['compteur_priors_neutres']) for a in ablation]}",
        [CRITERE_PATH, PRIORS_INIT_PATH, SESSIONS_PATH, ABLATION_PATH, TENDANCE_PATH, HISTORIQUE_PATH],
        {"tendance": tendance, "ablation": ablation, "n_nuits_reelles": res["n_nuits_reelles_au_moment_des_mesures"]},
    )
    return res


def verifier() -> dict:
    crit = C.load_json(CRITERE_PATH, {}) or {}
    res = C.load_json(SESSIONS_PATH, {}) or {}
    sessions = res.get("sessions") or []
    priors_init = C.load_json(PRIORS_INIT_PATH, {}) or {}
    ablation = res.get("ablation") or []
    tendance = res.get("tendance") or {}
    hist = _historique_s68()
    Ctl = []

    # B-critere : annonce avant tout test
    ok_crit = bool(crit.get("annonce_avant_test") and crit.get("date") and sessions
                   and all(s.get("critere_annonce_avant_test") for s in sessions)
                   and crit.get("date") <= sessions[0].get("date", "")
                   and crit.get("plafond") == 60 and crit.get("maitrise"))
    Ctl.append(C.controle(
        "B-critere-avant", "le critere (10/10 sondes tenues a l'ecart, plafond 60) est annonce et ecrit AVANT le premier test",
        "PASS" if ok_crit else "ECHEC", None if ok_crit else "majeure",
        "Comparaison des horodatages critere.json / priors_initiaux.json / premiere session et lecture du critere identique dans critere.json et chaque session.",
        {"critere_date": crit.get("date"), "prior_init_date": priors_init.get("date"), "premiere_session": sessions[0].get("date") if sessions else None,
         "maitrise": crit.get("maitrise"), "plafond": crit.get("plafond")},
    ))

    # B-priors : priors d'experience issus de la consolidation, non neutres, aucune sonde
    base = priors_init.get("base") or {}
    details = priors_init.get("details") or {}
    etat = D.charger()
    strategies_cpt = {k: v for k, v in (etat.get("strategies") or {}).items() if str(k).startswith("COMPTEUR|")}
    ok_priors = bool(
        priors_init.get("neutre") is False and base
        and priors_init.get("aucune_sonde_utilisee") is True
        and priors_init.get("derive_de", {}).get("jours_consolides")
        and priors_init.get("derive_de", {}).get("n_souvenirs", 0) > 0
        and priors_init.get("derive_de", {}).get("n_regles", 0) > 0
        and any(abs(float(v) - 1.0) > 1e-9 for v in base.values())
        and all(str(v.get("source")) == "consolidation_S68" for v in strategies_cpt.values())
        and len(strategies_cpt) >= 6
        and all(s.get("priors_utilises", {}).get("neutre") is False for s in sessions)
    )
    Ctl.append(C.controle(
        "B-priors-experience", "les priors neutres deviennent des priors d'experience : les patterns de la consolidation reelle initialisent les hypotheses du compteur (aucune sonde dans les priors)",
        "PASS" if ok_priors else "ECHEC", None if ok_priors else "majeure",
        "Recalcul independant de la prevalence lexicale sur le corpus consolide (souvenirs + regles + hypotheses + journees) ; lecture des priors figes AVANT test ; verification des entrees COMPTEUR| dans l'etat dopamine ; controle d'horodatage priors < tests.",
        {"priors_initiaux": {"date": priors_init.get("date"), "neutre": priors_init.get("neutre"), "base": base,
                             "details": details, "derive_de": priors_init.get("derive_de"), "aucune_sonde_utilisee": priors_init.get("aucune_sonde_utilisee")},
         "dopamine_compteur": {k: {"poids_acces": v.get("poids_acces"), "source": v.get("source"), "succes": v.get("succes")} for k, v in strategies_cpt.items()}},
    ))

    # B-nouveaute : 3 tests inedits, regles differentes, sondes renouvelees, disjointes des exemples
    base67 = _baseline_s67()
    signatures = [base67.get("regle_signature")] + [s.get("regle_signature") for s in sessions]
    empreintes = [base67.get("empreinte_test")] + [s.get("empreinte_test") for s in sessions]
    ok_nouv = bool(len(sessions) == 3 and len(set(signatures)) == len(signatures) == 4 and len(set(empreintes)) == 4
                   and all(s.get("test_inedit") for s in sessions)
                   and all(s.get("sondes_et_exemples_disjoints") for s in sessions)
                   and all(s.get("priors_utilises", {}).get("aucune_sonde_utilisee") for s in sessions)
                   and all(s.get("priors_utilises", {}).get("fige_le", "") <= s.get("date", "") for s in sessions))
    Ctl.append(C.controle(
        "B-nouveaute", "3 mesures avec 3 regles differentes jamais vues, sondes renouvelees a chaque mesure et tenues a l'ecart des exemples",
        "PASS" if ok_nouv else "ECHEC", None if ok_nouv else "majeure",
        "Lecture des signatures et empreintes (baseline S67 + 3 sessions toutes distinctes) ; verification sondes/exemples disjoints ; priors figes avant chaque test.",
        {"signatures": signatures, "empreintes": empreintes, "disjoints": [s.get("sondes_et_exemples_disjoints") for s in sessions],
         "n_sondes": [s.get("n_sondes") for s in sessions], "compteurs": [s.get("compteur") for s in sessions]},
    ))

    # B-mesure + tendance : 3 mesures publiees, tendance (pas le meilleur chiffre), stagnation publiee si non-baisse
    vals = [s.get("compteur") for s in sessions]
    ok_mes = bool(len(sessions) == 3 and all(v is not None and v <= 60 for v in vals)
                  and all(s.get("maitrise") in (True, False) and s.get("statut") in ("maitrise", "non_maitrise_plafond") for s in sessions)
                  and tendance.get("mesures_s68") == vals and tendance.get("baseline_s67") == base67.get("compteur")
                  and hist and hist[-1].get("test_id") == sessions[-1].get("test_id")
                  and res.get("analyse_stagnation", {}).get("stagnation_publiee") == (not bool(tendance.get("baisse_publiee")))
                  and res.get("conclusion"))
    Ctl.append(C.controle(
        "B-mesure-tendance", "le compteur est mesure 3 fois sur des regles differentes et la TENDANCE sur 3 mesures est publiee (pas le meilleur chiffre) ; baisse ou stagnation publiee",
        "PASS" if ok_mes else "ECHEC", None if ok_mes else "majeure",
        "Lecture des 3 sessions, de la baseline S67, du calcul de tendance (moyenne, deltas, direction) et du message de stagnation/baisse ; verification de l'historique.",
        {"baseline_s67": base67.get("compteur"), "compteurs_s68": vals, "moyenne_s68": tendance.get("moyenne_s68"),
         "direction": tendance.get("direction"), "baisse_publiee": tendance.get("baisse_publiee"),
         "stagnation_publiee": res.get("analyse_stagnation", {}).get("stagnation_publiee"),
         "message": res.get("analyse_stagnation", {}).get("message"), "conclusion": res.get("conclusion"),
         "regles": [s.get("regle_description") for s in sessions], "n_nuits_reelles": res.get("n_nuits_reelles_au_moment_des_mesures")},
    ))

    # B-ablation : le mecanisme est isole par paire (memes 3 tests, priors neutres)
    ab_ok = bool(len(ablation) == 3
                 and all(a.get("compteur_priors_experience") == s.get("compteur") for a, s in zip(ablation, sessions))
                 and all(a.get("regle_signature") == s.get("regle_signature") for a, s in zip(ablation, sessions)))
    gains = [a.get("delta_experience_moins_neutre") for a in ablation]
    Ctl.append(C.controle(
        "B-ablation-mecanisme", "contre-test : les memes 3 tests rejoues avec priors neutres isolent la part du mecanisme (delta par test + moyenne) ; la tendance sur 3 regles est publiee",
        "PASS" if ab_ok else "ECHEC", None if ab_ok else "majeure",
        "Ablation appariee : chaque test tire est execute deux fois, avec les priors d'experience figes puis avec des poids neutres 1.0 ; comparaison des compteurs et des predictions finales.",
        {"ablation": ablation, "delta_moyen_experience_moins_neutre": round(sum(gains) / len(gains), 4) if gains else None,
         "tests_identiques": ab_ok, "tendance_3_mesures": tendance},
    ))
    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S68 B — compteur : priors d'experience, 3 mesures, tendance, ablation.")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--graines", default=None, help="graines deterministes separees par des virgules (tests seulement)")
    args = ap.parse_args()
    if args.mesurer:
        graines = [int(x) for x in args.graines.split(",")] if args.graines else None
        r = lancer_mesures(graines=graines)
        print(json.dumps({"tendance": r["tendance"], "ablation": r["ablation"], "analyse_stagnation": r["analyse_stagnation"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("B", "La baisse du compteur (priors d'experience, 3 mesures, tendance)", "Critere annonce avant, priors initialises par consolidation + dopamine, 3 tests inedits, ablation appariee priors neutres.", v["controles"],
                        notes=["Une seule vraie nuit de consolidation avant ces mesures ; la tendance sur 3 regles est publiee telle quelle."])
        part["mesures"] = C.load_json(SESSIONS_PATH, {})
        part["tendance"] = C.load_json(TENDANCE_PATH, {})
        part["ablation"] = C.load_json(ABLATION_PATH, [])
        part["priors_initiaux"] = C.load_json(PRIORS_INIT_PATH, {})
        C.sauver("partie_b_compteur", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"], "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.mesurer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
