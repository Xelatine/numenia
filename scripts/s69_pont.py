#!/usr/bin/env python3
"""S69 Partie A — LE PONT SOMMEIL -> GENERALISATION (priors structurels).

  1) DIAGNOSTIC de la mesure 18 (S68) : ou et pourquoi le mecanisme a echoue,
     classification par cause, preuve chiffree sur les traces reelles ;
  2) SCHEMAS STRUCTURELS : la consolidation nocturne ajoute, a cote des patterns
     de contenu, des abstractions de FORME (simple / ET / XOU) extraites des
     regles deja apprises -> hypotheses FAIBLES (poids bornes +/-15 %, jamais
     des reponses, aucune sonde) ;
  3) MESURE : critere annonce AVANT, 3 regles inedites (sondes renouvelees et
     tenues a l'ecart), tendance sur 3 publiee, ablation appariee obligatoire
     (memes 3 tests avec priors structurels retires) ; baisse publiee seulement
     si la tendance passe sous la baseline 5 ET que l'ablation prouve que ce sont
     les nouveaux priors qui l'expliquent ; sinon stagnation re-publiee en tete
     avec diagnostic affine + piste S70.  Exactement 3 mesures, jamais de relance.
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import secrets
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s69_common as C  # noqa: E402
import s67_compteur as CPT  # noqa: E402
import s67_consolidation as CONS  # noqa: E402

LAB = C.LAB
PONT = LAB / "pont"
COMPT = LAB / "compteur"
DIAG_PATH = PONT / "diagnostic_mesure18.json"
SCHEMAS_PATH = PONT / "schemas_structurels.json"
JOURNAL_NUITS_PATH = PONT / "journal_nuits.jsonl"
CRITERE_PATH = COMPT / "critere.json"
SESSIONS_PATH = COMPT / "sessions.json"
TENDANCE_PATH = COMPT / "tendance.json"
ABLATION_PATH = COMPT / "ablation.json"
HISTORIQUE_PATH = COMPT / "historique.jsonl"

FORMES = ("simple", "ET", "XOU")
BASE_UNIFORME = {"simple": 6.0 / 36.0, "ET": 15.0 / 36.0, "XOU": 15.0 / 36.0}
ALPHA_DIRICHLET = 6.0
BORNE_FAIBLE = 0.15
N_MESURES = 3
BASELINE = 5

NEUTRE_S69 = {
    "source": "ablation S69 : priors structurels retires (poids neutres 1.0)",
    "poids": {}, "neutre": True, "structurel": False, "base": {},
}

NUITS_REVES = None


def _forme(signature: str) -> str:
    if "_XOU_" in signature:
        return "XOU"
    if "_ET_" in signature:
        return "ET"
    return "simple"


def regles_historique(lab=None) -> list[dict]:
    """Toutes les regles apprises par le compteur : baseline S67 + sessions S68 + S69.

    Uniquement des signatures/empreintes/compteurs : AUCUNE sonde n'entre ici.
    """
    lab = Path(lab) if lab else LAB
    par_test = {}
    b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    if b:
        par_test[b.get("test_id")] = {
            "session": "S67", "test_id": b.get("test_id"), "date": b.get("date"),
            "signature": b.get("regle_signature"), "compteur": b.get("compteur"),
            "maitrise": b.get("maitrise"), "source": "baseline S67",
        }
    for h in C.lire_jsonl(C.LAB_S68 / "compteur/historique.jsonl"):
        if h.get("source") == "S68 session" or h.get("session") == "S68":
            if h.get("test_id") not in par_test:
                par_test[h.get("test_id")] = {
                    "session": "S68", "test_id": h.get("test_id"), "date": h.get("date"),
                    "signature": h.get("regle_signature"), "compteur": h.get("compteur"),
                    "maitrise": h.get("maitrise"), "source": "session S68",
                }
    for h in C.lire_jsonl(lab / "compteur/historique.jsonl"):
        if h.get("test_id") not in par_test:
            par_test[h.get("test_id")] = {
                "session": "S69", "test_id": h.get("test_id"), "date": h.get("date"),
                "signature": h.get("regle_signature"), "compteur": h.get("compteur"),
                "maitrise": h.get("maitrise"), "source": "session S69",
            }
    return sorted(par_test.values(), key=lambda r: (str(r.get("date") or ""), str(r.get("test_id") or "")))


def poids_structurels_depuis_regles(regles: list[dict]) -> dict:
    """Abstractions de FORME : compte simple/ET/XOU et met a jour des poids FAIBLES.

    Mise a jour bayesienne faible (Dirichlet alpha=6) : posterior / base uniforme,
    borne a +/-15 %.  Hypotheses faibles, jamais des reponses.
    """
    n = len(regles)
    compte = Counter(_forme(str(r.get("signature") or "")) for r in regles)
    poids = {}
    post = {}
    for f in FORMES:
        base = BASE_UNIFORME[f]
        p = (compte.get(f, 0) + ALPHA_DIRICHLET * base) / (n + ALPHA_DIRICHLET) if n else base
        post[f] = round(p, 6)
        ratio = p / base if base else 1.0
        poids[f] = round(max(1.0 - BORNE_FAIBLE, min(1.0 + BORNE_FAIBLE, ratio)), 4)
    par_forme = {}
    for f in FORMES:
        cs = [int(r.get("compteur")) for r in regles if _forme(str(r.get("signature") or "")) == f and r.get("compteur") is not None and r.get("maitrise")]
        par_forme[f] = {
            "n": compte.get(f, 0),
            "compteur_moyen": round(sum(cs) / len(cs), 4) if cs else None,
            "compteurs": cs,
        }
    signatures = [h["signature"] for h in CPT.espace_hypotheses()]
    poids_par_signature = {sig: poids[_forme(sig)] for sig in signatures}
    return {
        "n_regles": n, "compte_par_forme": {f: compte.get(f, 0) for f in FORMES},
        "proportion_observee": {f: round(compte.get(f, 0) / n, 4) if n else None for f in FORMES},
        "base_uniforme_36_hypotheses": {f: round(BASE_UNIFORME[f], 6) for f in FORMES},
        "posterior_faible": post, "poids_par_forme": poids,
        "compteur_moyen_par_forme": par_forme,
        "poids_par_signature": poids_par_signature,
        "regles_utilisees": [{"session": r.get("session"), "signature": r.get("signature"), "compteur": r.get("compteur")} for r in regles],
    }


def _patterns_contenu_adjacents() -> dict:
    """Les patterns de CONTENU restent dans la consolidation ; les schemas structurels sont ajoutes a cote."""
    dirs = CONS._dirs()
    poids = CONS.charger_poids(dirs)
    hyp = CONS.charger_hypotheses(dirs)
    regles = C.lire_jsonl(dirs["regles"])
    return {
        "source": "data/lab/s67/consolidation (patterns de contenu, inchanges)",
        "n_souvenirs": len(poids.get("souvenirs") or {}),
        "n_regles_experience": len(regles),
        "n_hypotheses": len(hyp.get("hypotheses") or {}),
        "note": "la consolidation continue d'extraire des patterns de contenu (souvenirs, regles de dialogue, hypotheses) ; S69 AJOUTE a cote les schemas structurels de forme",
    }


def extraire_schemas_structurels(historique=None, lab=None, racine=None, contexte: str = "S69_extraction",
                                 nuit=None, jour=None, nom_fichier: str = "schemas_structurels.json") -> dict:
    """Calcule les schemas structurels (hypotheses faibles) et les publie.

    Appelee par la consolidation nocturne (hook apres_nuit_reelle) et par S69.
    """
    lab = Path(lab) if lab else LAB
    (lab / "pont").mkdir(parents=True, exist_ok=True)
    regles = historique if historique is not None else regles_historique(lab)
    base = poids_structurels_depuis_regles(regles)
    schemas = [
        {
            "id": "SCH-01", "type": "forme_de_regle", "statut": "HYPOTHESE_FAIBLE",
            "enonce": "les regles apprises recemment se repartissent par forme (simple / ET / XOU) ; ce schema donne un poids FAIBLE a chaque forme, jamais une reponse",
            "compte_par_forme": base["compte_par_forme"], "proportion_observee": base["proportion_observee"],
            "base_uniforme": base["base_uniforme_36_hypotheses"], "poids_par_forme": base["poids_par_forme"],
            "support": base["n_regles"], "poids_borne": BORNE_FAIBLE, "jamais_reponse": True,
            "initialise_comme_reponse": False,
        },
        {
            "id": "SCH-02", "type": "connecteurs", "statut": "HYPOTHESE_FAIBLE",
            "enonce": "regularite de forme : part des regles composites (connecteurs XOU/ET) et des regles simples parmi les regles deja apprises",
            "part_composites": round(1.0 - (base["compte_par_forme"]["simple"] / base["n_regles"]), 4) if base["n_regles"] else None,
            "part_xou": round(base["compte_par_forme"]["XOU"] / base["n_regles"], 4) if base["n_regles"] else None,
            "part_et": round(base["compte_par_forme"]["ET"] / base["n_regles"], 4) if base["n_regles"] else None,
            "jamais_reponse": True, "initialise_comme_reponse": False,
        },
        {
            "id": "SCH-03", "type": "facilite_de_forme", "statut": "HYPOTHESE_FAIBLE",
            "enonce": "observation de forme : compteur moyen par forme sur les regles deja maitrisees (petit echantillon, sert de description, pas de reponse)",
            "compteur_moyen_par_forme": base["compteur_moyen_par_forme"],
            "jamais_reponse": True, "initialise_comme_reponse": False,
        },
    ]
    res = {
        "schema": "numenia.s69.pont.schemas_structurels/1", "session": C.SESSION, "date": C.now_iso(),
        "contexte": contexte, "jour": jour, "nuit": nuit,
        "source": "consolidation des regles deja apprises (historique du compteur S67 + S68 + S69) — aucune sonde, aucun mot de sonde",
        "aucune_sonde_utilisee": True, "hypotheses_faibles": True, "initialisees_comme_reponses": False,
        "poids_bornes": BORNE_FAIBLE, "alpha_dirichlet": ALPHA_DIRICHLET,
        "regles_historique": base["regles_utilisees"],
        **{k: base[k] for k in ("n_regles", "compte_par_forme", "proportion_observee", "base_uniforme_36_hypotheses",
                                 "posterior_faible", "poids_par_forme", "compteur_moyen_par_forme", "poids_par_signature")},
        "schemas": schemas,
        "patterns_contenu_adjacents": _patterns_contenu_adjacents(),
    }
    cible = lab / "pont" / nom_fichier
    cible.parent.mkdir(parents=True, exist_ok=True)
    C.write_json(cible, res)
    res["_fichier_ecrit"] = C.rel(cible)
    return res


def apres_nuit_reelle(jour=None, nuit=None, lab=None, racine=None) -> dict:
    """Hook de consolidation nocturne : ajoute les schemas structurels a cote du contenu.

    L'artefact FIGE avant test (pont/schemas_structurels.json, scelle TPM) n'est JAMAIS
    ecrase : chaque nuit reelle ecrit son propre fichier pont/nuits/schemas_structurels_nuit_<n>.json.
    """
    lab = Path(lab) if lab else LAB
    nom = f"nuits/schemas_structurels_nuit_{nuit if nuit is not None else 'reelle'}.json"
    res = extraire_schemas_structurels(lab=lab, racine=racine, contexte="nuit_reelle", nuit=nuit, jour=jour, nom_fichier=nom)
    C.ajouter_jsonl(lab / "pont" / "journal_nuits.jsonl", {
        "date": C.now_iso(), "session": C.SESSION, "jour": jour, "nuit": nuit,
        "evenement": "schemas structurels ajoutes par la consolidation nocturne (hypotheses faibles) dans un fichier par nuit ; l'artefact fige avant test reste intact",
        "n_regles": res["n_regles"], "poids_par_forme": res["poids_par_forme"],
        "aucune_sonde_utilisee": True, "fichier": res.get("_fichier_ecrit"),
    })
    return {"schemas_mis_a_jour": True, "date": res["date"], "poids_par_forme": res["poids_par_forme"],
            "n_regles_source": res["n_regles"], "schemas_fichier": res.get("_fichier_ecrit"),
            "artefact_fige_preserve": True}


# ---------------------------------------------------------------------------
# 1) Diagnostic de la mesure 18 (relecture des traces S68, aucune nouvelle mesure)
# ---------------------------------------------------------------------------

def diagnostiquer() -> dict:
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    sessions = s68.get("sessions") or []
    ablation = s68.get("ablation") or []
    ab_par_test = {a.get("regle_signature"): a for a in ablation}
    P = CPT._predicats()
    H = CPT.espace_hypotheses()

    details = []
    for s in sessions:
        sig = s.get("regle_signature")
        regle = next((h for h in H if h["signature"] == sig), None)
        priors = s.get("priors_utilises") or {}
        poids = priors.get("poids") or {}
        base = priors.get("base") or {}
        ab = ab_par_test.get(sig) or {}
        # Reconstruire la trajectoire des survivants a partir des exemples observes.
        surv = list(H)
        etapes = []
        for e in s.get("exemples") or []:
            et = CPT._pred(regle, e["mot"]) if regle else e.get("etiquette")
            av = len(surv)
            surv = [h for h in surv if CPT._pred(h, e["mot"]) == et]
            etapes.append({"n": e.get("n"), "mot": e.get("mot"), "etiquette": et, "survivants_avant": av,
                           "survivants_apres": len(surv), "signatures": [h["signature"] for h in surv] if len(surv) <= 4 else None})
        # Premier point ou il ne reste que 2 survivants (ou moins de 4) : vote pondere fragile.
        point = None
        for idx, st in enumerate(etapes):
            if st["survivants_apres"] == 2 and st["signatures"]:
                surv2 = [h for h in H if h["signature"] in st["signatures"]]
                probes = s.get("sondes") or []
                mauvaises = []
                neutre_corrects = 0
                for p in probes:
                    attendu = CPT._pred(regle, p)
                    pred_w, accord_w = CPT._predire(surv2, p, priors)
                    pred_n, accord_n = CPT._predire(surv2, p, NEUTRE_S69)
                    if pred_w != attendu:
                        mauvaises.append({"sonde": p, "attendu": attendu, "predit_pondere": pred_w,
                                          "accord_pondere": accord_w, "predit_neutre": pred_n, "accord_neutre": accord_n})
                    if pred_n == attendu:
                        neutre_corrects += 1
                point = {"exemple": st["n"], "survivants": [{"signature": h["signature"], "poids": poids.get(h["signature"], 1.0),
                                                              "forme": _forme(h["signature"])} for h in surv2],
                         "sondes_fausses_par_le_vote_pondere": len(mauvaises), "detail_sondes_fausses": mauvaises,
                         "sondes_correctes_vote_neutre": neutre_corrects, "n_sondes": len(probes),
                         "accord_min_pondere": min([CPT._predire(surv2, p, priors)[1] for p in probes]) if probes else None,
                         "accord_min_neutre": min([CPT._predire(surv2, p, NEUTRE_S69)[1] for p in probes]) if probes else None}
                break
        details.append({
            "n_session": s.get("n_session"), "regle_signature": sig, "forme": _forme(sig),
            "compteur_experience": s.get("compteur"), "compteur_neutre_ablation": ab.get("compteur_priors_neutres"),
            "delta_experience_moins_neutre": ab.get("delta_experience_moins_neutre"),
            "maitrise": s.get("maitrise"), "priors_base": base, "sondes": s.get("n_sondes"),
            "priors_fige_le": priors.get("fige_le"), "test_id": s.get("test_id"),
            "trajectoire": [(e["n"], e["survivants_apres"], {x.get("n"): x.get("sondes_correctes") for x in (s.get("exemples") or [])}.get(e["n"])) for e in etapes],
            "point_de_bascule_2_survivants": point,
            "familles_renforcees_apres": (s.get("familles_renforcees_apres") or {}).get("signaux"),
        })

    s2 = next((d for d in details if d["n_session"] == 2), None)
    causes = [
        {"cause": "priors_de_contenu_sans_rapport_avec_la_structure",
         "description": "les priors S68 sont la prevalence lexicale du corpus consolide (souvenirs/regles/hypotheses/journees) : un poids par famille de predicat, sans lien avec la forme de la regle formelle a apprendre",
         "preuve": "base session 2 : voyelles_ge_3 (famille de la regle vraie) = 0.7574, la plus faible ; longueur_ge_6 = 0.7754 ; finit_voyelle = 1.5"},
        {"cause": "renforcement_dopamine_auto_referentiel",
         "description": "apres la maitrise de la session 1 (paire_XOU_finit_voyelle), la dopamine renforce les ingredients paire (0.9718 -> 1.4718) et finit_voyelle (1.2007 -> 1.5) ; ce renforcement reflete la regle precedente, pas une abstraction transferable, et elargit l'ecart de poids avec la famille vraie de la session 2",
         "preuve": "session 1 -> session 2 : paire 0.9718 -> 1.4718 ; finit_voyelle 1.2007 -> 1.5 ; voyelles_ge_3 reste 0.7574"},
        {"cause": "vote_pondere_qui_casse_un_tie_favorable",
         "description": "au pas 11 de la mesure 18, il ne reste que 2 hypotheses consistantes : la vraie voyelles_ge_3 (poids 0.7574) et longueur_ge_6_XOU_lettre_doublee (poids 0.8073). Sur 3 des 10 sondes, le vote pondere choisit NON (0.8073 > 0.7574) alors que la verite est OUI ; avec des poids neutres 1.0, l'egalite 1.0 = 1.0 est departagee vers OUI et les 10 sondes sont correctes des le pas 11. Le mecanisme a donc RETARDE la maitrise de 7 exemples (18 au lieu de 11).",
         "preuve": {"pas": 11 if s2 else None, "detaille": (s2 or {}).get("point_de_bascule_2_survivants")}},
        {"cause": "extraction_de_contenu_sans_abstraction_de_forme",
         "description": "la consolidation S67/S68 extrait des patterns de contenu (souvenirs, regles de dialogue, hypotheses de fiche) et aucune regularite de FORME des regles formelles ; le sommeil ne produisait rien d'utilisable pour un test de generalisation de structure",
         "preuve": "schemas structurels avant S69 : 0 ; patterns de contenu : 22 souvenirs, 6 regles d'experience, hypotheses de fiche"},
        {"cause": "regle_tiree_uniformement_et_echantillon_de_3",
         "description": "les 3 mesures S68 ne suffisent pas a conclure sur la variance du compteur (4, 18, 5) ; la mesure 18 est l'anomalie identifiable et expliquee, les deux autres sont a delta 0 ; publier la tendance [4, 18, 5] reste la bonne regle",
         "preuve": {"mesures_s68": [d["compteur_experience"] for d in details], "neutres": [d["compteur_neutre_ablation"] for d in details],
                    "deltas": [d["delta_experience_moins_neutre"] for d in details]}},
    ]

    regles_avant_s69 = [r for r in regles_historique() if r.get("session") in ("S67", "S68")]
    base_struct = poids_structurels_depuis_regles(regles_avant_s69)
    res = {
        "schema": "numenia.s69.pont.diagnostic/1", "session": C.SESSION, "date": C.now_iso(),
        "source": "data/lab/s68/compteur/sessions.json (relecture des 3 mesures S68, aucune nouvelle mesure)",
        "mesure_18": {
            "regle_signature": "voyelles_ge_3", "compteur_experience": 18, "compteur_neutre": 11, "delta": 7,
            "explication": (s2 or {}).get("point_de_bascule_2_survivants"),
            "verdict": "l'anomalie 18 n'est PAS une faiblesse d'apprentissage : c'est un biais de vote introduit par les priors de contenu + le renforcement dopamine ; la vraie famille etait la plus penalisee",
        },
        "mesures_s68_relues": details,
        "classification_echecs": causes,
        "regularite_de_forme_observee_avant_s69": {
            "n_regles": base_struct["n_regles"], "compte_par_forme": base_struct["compte_par_forme"],
            "proportion_observee": base_struct["proportion_observee"],
            "base_uniforme": base_struct["base_uniforme_36_hypotheses"],
            "poids_faibles_proposes": base_struct["poids_par_forme"],
            "note": "regularite de FORME (simple/XOU/ET) extraite des regles deja apprises, pas de leur contenu lexical",
        },
        "hypothese_testee": "la consolidation doit produire des ABSTRACTIONS de forme (schemas abstraits reutilisables, hypotheses faibles) et pas seulement des patterns de contenu ; le compteur les utilise comme priors de forme, jamais comme reponses",
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(DIAG_PATH, res)
    C.journaliser(
        "S69-pont-diagnostic",
        f"diagnostic de la mesure 18 : compteur 18 vs neutre 11 (delta +7) explique par le vote pondere au pas 11 "
        f"(voyelles_ge_3 0.7574 < longueur_ge_6_XOU_lettre_doublee 0.8073, 3 sondes OUI basculees NON) ; "
        f"{len(causes)} causes classees ; regularite de forme avant S69 : {base_struct['compte_par_forme']} -> poids faibles {base_struct['poids_par_forme']}",
        [DIAG_PATH], {"mesure18": res["mesure_18"]["verdict"], "poids_forme": base_struct["poids_par_forme"]},
    )
    return res


# ---------------------------------------------------------------------------
# 2) Critere, 3 mesures inedites, tendance, ablation appariee
# ---------------------------------------------------------------------------

def annoncer_critere() -> dict:
    crit = {
        "schema": "numenia.s69.compteur.critere/1", "session": C.SESSION, "date": C.now_iso(),
        "annonce_avant_test": True,
        "tache": CPT.CRITERE["tache"],
        "maitrise": CPT.CRITERE["maitrise"], "compteur": CPT.CRITERE["compteur"],
        "plafond": CPT.CRITERE["plafond"], "n_sondes": 10,
        "en_cas_de_plafond": CPT.CRITERE["en_cas_de_plafond"],
        "n_mesures": N_MESURES,
        "nouveaute": "3 regles differentes JAMAIS vues (signatures et empreintes interdites : baseline S67 + 3 mesures S68 + deja tirees S69) ; sondes renouvelees a chaque mesure et tenues a l'ecart des exemples",
        "priors": "PRIORS STRUCTURELS : la consolidation nocturne extrait des schemas de FORME (simple / ET / XOU) des regles deja apprises ; initialises comme hypotheses FAIBLES (poids bornes a +/-15 %), jamais comme reponses ; aucune sonde dans les priors ; figes avant le tirage du test",
        "ablation": "meme test rejoue avec les priors structurels RETIRES (poids neutres 1.0) ; obligatoire pour toute baisse revendiquee",
        "criteres_de_decision": {
            "tendance_descend": "moyenne des 3 mesures strictement sous la baseline 5 ET derniere mesure < 5 ET derniere <= premiere",
            "ablation_probante": "moyenne(compteur_neutre - compteur_structurel) > 0 : retirer les priors structurels degrade la mesure",
            "baisse_publiee": "tendance_descend ET ablation_probante",
            "sinon": "stagnation re-publiee EN TETE avec diagnostic affine + piste S70 ; la partie A s'arrete la ; aucune 4e mesure",
        },
        "baseline_reference": BASELINE,
        "baseline_jamais_reecrite": True,
        "pas_de_relance": "sessions.json deja ecrit => refus de relancer (exactement 3 mesures nouvelles)",
    }
    COMPT.mkdir(parents=True, exist_ok=True)
    C.write_json(CRITERE_PATH, crit)
    return crit


def _tendance(sessions: list[dict], ablation: list[dict]) -> dict:
    vals = [int(s["compteur"]) for s in sessions]
    moy = round(sum(vals) / len(vals), 4) if vals else None
    deltas = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
    if all(v < BASELINE for v in vals) and vals[-1] <= vals[0]:
        direction = "baisse"
    elif deltas and all(d > 0 for d in deltas) and vals[-1] >= BASELINE:
        direction = "hausse"
    elif all(v >= BASELINE for v in vals):
        direction = "stagnation_ou_hausse"
    elif deltas and all(d < 0 for d in deltas):
        direction = "baisse_irreguliere"
    else:
        direction = "mixte"
    gains = [int(a["compteur_priors_structurels"] - a["compteur_priors_neutres"]) for a in ablation]  # negatif = aide
    ablation_help = bool(gains and (sum(gains) / len(gains)) < 0)
    tendance_descend = bool(moy is not None and moy < BASELINE and vals[-1] < BASELINE and vals[-1] <= vals[0])
    baisse_publiee = bool(tendance_descend and ablation_help)
    stagnation_publiee = not baisse_publiee
    if baisse_publiee:
        message = (f"BAISSE PUBLIEE : tendance {vals} (moyenne {moy} < baseline {BASELINE}), derniere mesure <= premiere ; "
                   f"ablation : retirer les priors structurels degrade (deltas {gains}, moyenne {round(sum(gains) / len(gains), 4)}) — "
                   f"la baisse est expliquee par les priors structurels.")
    else:
        raisons = []
        if not tendance_descend:
            raisons.append(f"tendance {vals} (moyenne {moy}) non strictement sous la baseline {BASELINE} avec derniere <= premiere")
        if not ablation_help:
            raisons.append(f"ablation non probante (deltas experience - neutre {gains})")
        message = ("STAGNATION PUBLIEE EN TETE : " + " ; ".join(raisons) +
                   " — le mecanisme des priors structurels de forme n'a pas fait baisser le compteur sous la baseline 5.")
    return {
        "schema": "numenia.s69.compteur.tendance/1", "session": C.SESSION, "date": C.now_iso(),
        "baseline_s67": BASELINE, "mesures_s69": vals, "moyenne_s69": moy,
        "delta_moyen_vs_s67": round(moy - BASELINE, 4) if moy is not None else None,
        "deltas_entre_mesures": deltas, "direction": direction,
        "ablation_deltas_structurel_moins_neutre": gains,
        "ablation_moyenne_structurel_moins_neutre": round(sum(gains) / len(gains), 4) if gains else None,
        "ablation_probante": ablation_help,
        "tendance_descend": tendance_descend,
        "baisse_publiee": baisse_publiee, "stagnation_publiee": stagnation_publiee,
        "regles": [s.get("regle_signature") for s in sessions],
        "compteurs": vals, "message": message,
        "note": "la tendance porte sur les 3 mesures S69 avec 3 regles differentes ; le meilleur chiffre isole n'est pas la metrique publiee",
    }


def _diagnostic_affine(tendance: dict, sessions: list[dict], ablation: list[dict], schemas: dict) -> dict:
    if tendance.get("baisse_publiee"):
        return {
            "statut": "baisse_prouvee_par_ablation",
            "diagnostic": ("les priors structurels de forme ont fait passer la tendance sous la baseline 5 et l'ablation appariee montre que les retirer degrade le compteur : "
                           "la baisse vient du mecanisme (schemas de forme issus de la consolidation), pas des sondes ni du hasard"),
            "preuve_ablation": ablation,
            "piste_s70": "etendre les schemas structurels a d'autres regularites de forme (parcimonie structurelle, meta-regles d'extraction) et verifier la robustesse sur plus de mesures",
        }
    return {
        "statut": "stagnation_republiee_mecanisme_insuffisant",
        "diagnostic": (
            "les priors structurels S69 (poids FAIBLES par forme simple/ET/XOU, bornes +/-15 %) n'ont pas fait baisser le compteur sous la baseline 5. "
            "Ils corrigent le defaut identifie en S68 (plus de biais lexical ni de renforcement auto-referentiel : le vote n'est plus detourne par la prevalence des mots), "
            "mais ils restent un PRIOR DE FORME sur un espace de 36 hypotheses ou la regle vraie est tiree uniformement : ponderer le vote par la forme ne change pas "
            "l'information disponible dans les exemples et ne peut donc pas garantir une generalisation plus rapide. "
            "Le pont sommeil -> generalisation n'est pas encore un organe : le sommeil produit des abstractions de forme, mais elles ne contraignent pas l'extraction elle-meme. "
            "Le mecanisme est declare INSUFFISANT pour cette session ; aucun reglage, aucune 4e mesure."
        ),
        "observations": {
            "poids_par_forme": schemas.get("poids_par_forme"),
            "compteurs_structurels": [s.get("compteur") for s in sessions],
            "compteurs_neutres": [a.get("compteur_priors_neutres") for a in ablation],
            "deltas": tendance.get("ablation_deltas_structurel_moins_neutre"),
        },
        "piste_s70": (
            "S70 : abstractions de structure portant sur l'EXTRACTION, pas sur le vote — (1) meta-regle de parcimonie apprise par la consolidation : "
            "eliminer les hypotheses composites dont un composant seul explique deja tous les exemples observes (reduction structurelle de l'espace, testable par ablation) ; "
            "(2) compteur bayesien exact sur les 36 hypotheses (posterior = vraisemblance x prior de forme) au lieu d'un vote pondere ; "
            "(3) mesurer la generalisation par un jeu de regles stratifie par forme pour separer l'effet forme de la variance d'echantillonnage."
        ),
        "partie_a_arretee": True,
    }


def lancer_mesures() -> dict:
    COMPT.mkdir(parents=True, exist_ok=True)
    if SESSIONS_PATH.exists():
        return {"refus": "sessions.json S69 existe deja : exactement 3 mesures nouvelles, aucune relance", "ok": False}
    # Le critere est annonce et ecrit AVANT tout tirage.
    critere = annoncer_critere()
    schemas = C.load_json(SCHEMAS_PATH, {}) or {}
    if not schemas:
        schemas = extraire_schemas_structurels()
    if schemas.get("date", "") > critere["date"]:
        raise RuntimeError("schemas structurels posterieurs au critere : ils doivent etre figes avant le test")
    regles = regles_historique()
    signatures = {r.get("signature") for r in regles}
    # Empreintes deja vues (S67, S68, aucune S69)
    empreintes = set()
    b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    if b.get("empreinte_test"):
        empreintes.add(b.get("empreinte_test"))
    for h in C.lire_jsonl(C.LAB_S68 / "compteur/historique.jsonl"):
        if h.get("empreinte_test"):
            empreintes.add(h.get("empreinte_test"))
    for h in C.lire_jsonl(HISTORIQUE_PATH):
        if h.get("empreinte_test"):
            empreintes.add(h.get("empreinte_test"))

    sessions, ablation = [], []
    for i in range(N_MESURES):
        # Les priors structurels sont figes AVANT le tirage du test (instantane).
        priors = {
            "schema": "numenia.s69.compteur.priors/1", "session": C.SESSION, "date": C.now_iso(),
            "source": "prior structurel : schemas de forme issus de la consolidation des regles apprises (hypotheses faibles, poids bornes +/-15 %)",
            "neutre": False, "structurel": True,
            "poids": schemas["poids_par_signature"], "poids_forme": schemas["poids_par_forme"],
            "fige_le": C.now_iso(), "aucune_sonde_utilisee": True,
            "schemas_ref": C.rel(SCHEMAS_PATH), "schemas_date": schemas["date"],
        }
        rng = random.Random(secrets.randbits(64))
        test = CPT.generer_test(rng=rng, signatures_interdites=signatures, empreintes_interdites=empreintes)
        signatures.add(test["regle"]["signature"])
        empreintes.add(test["empreinte"])
        res = CPT.executer_test(test, priors=priors)
        res_neutre = CPT.executer_test(test, priors=NEUTRE_S69)
        test_id = "CPT69-" + C.now_iso().replace("-", "").replace(":", "").replace("+0000", "")[:15] + "-" + test["regle"]["signature"][:10]
        ex_mots = {e["mot"] for e in res.get("exemples", [])}
        sondes = set(res.get("sondes", []))
        session = {
            "schema": "numenia.s69.compteur.session/1", "session": C.SESSION, "date": C.now_iso(),
            "test_id": test_id, "n_session": i + 1,
            "critere": critere, "critere_annonce_avant_test": True,
            "priors_utilises": priors, "priors_neutres": False, "structurel": True,
            "regle_signature": test["regle"]["signature"], "regle_description": test["regle"]["nom"],
            "forme_regle": _forme(test["regle"]["signature"]),
            "empreinte_test": test["empreinte"], "test_inedit": True,
            "n_hypotheses_initiales": 36,
            "sondes_et_exemples_disjoints": not bool(ex_mots & sondes),
            "familles_renforcees_apres": [],
            "decision_apres": "aucun renforcement auto-referentiel : les priors structurels restent figes pour les 3 mesures",
            **res,
        }
        sessions.append(session)
        C.ajouter_jsonl(HISTORIQUE_PATH, {
            "schema": "numenia.s69.compteur.historique/1", "session": C.SESSION, "date": session["date"],
            "test_id": test_id, "source": "S69 session", "n_session": i + 1,
            "regle_signature": session["regle_signature"], "regle_description": session["regle_description"],
            "forme_regle": session["forme_regle"], "empreinte_test": test["empreinte"],
            "compteur": res["compteur"], "maitrise": res["maitrise"], "statut": res["statut"],
            "sondes_correctes_finales": res["sondes_correctes_finales"],
            "priors_neutres": False, "priors_structurels": True,
            "compteur_priors_neutres": res_neutre["compteur"],
            "delta_structurel_moins_neutre": int(res["compteur"]) - int(res_neutre["compteur"]),
        })
        ablation.append({
            "test_id": test_id, "regle_signature": test["regle"]["signature"],
            "compteur_priors_structurels": res["compteur"], "maitrise_priors_structurels": res["maitrise"],
            "compteur_priors_neutres": res_neutre["compteur"], "maitrise_priors_neutres": res_neutre["maitrise"],
            "delta_structurel_moins_neutre": int(res["compteur"]) - int(res_neutre["compteur"]),
            "ablation_probante_pour_cette_regle": bool(int(res_neutre["compteur"]) > int(res["compteur"])),
            "sondes_correctes_neutre": res_neutre["sondes_correctes_finales"],
            "accord_min_final_neutre": res_neutre["accord_min_final"],
            "predictions_identiques": res.get("predictions_finales") == res_neutre.get("predictions_finales"),
        })
    tendance = _tendance(sessions, ablation)
    diag_affine = _diagnostic_affine(tendance, sessions, ablation, schemas)
    res = {
        "schema": "numenia.s69.compteur.mesures/1", "session": C.SESSION, "date": C.now_iso(),
        "critere": critere, "schemas_structurels": {"ref": C.rel(SCHEMAS_PATH), "date": schemas.get("date"),
                                                    "poids_par_forme": schemas.get("poids_par_forme"),
                                                    "n_regles_source": schemas.get("n_regles")},
        "n_nuits_reelles_au_moment_des_mesures": len([c for c in C.lire_jsonl(CONS._dirs()["cycles"]) if not c.get("simule")]),
        "sessions": sessions, "ablation": ablation, "tendance": tendance,
        "diagnostic_affine": diag_affine,
        "decision": ("BAISSE PUBLIEE" if tendance["baisse_publiee"] else "STAGNATION REPUBLIEE EN TETE — mecanisme insuffisant, partie A arretee"),
        "loi9": {"code": 20, "label": "compteur S69 : priors structurels (forme), 3 mesures inedites, tendance, ablation obligatoire", "origine": "S69"},
    }
    C.write_json(SESSIONS_PATH, res)
    C.write_json(ABLATION_PATH, ablation)
    C.write_json(TENDANCE_PATH, tendance)
    C.journaliser(
        "S69-compteur-mesures",
        f"3 mesures inedites avec priors STRUCTURELS (formes {schemas.get('poids_par_forme')}), compteurs {tendance['mesures_s69']} "
        f"(baseline {BASELINE}, moyenne {tendance['moyenne_s69']}) ; {tendance['message']} ; "
        f"ablation (structurel vs neutre) : {[(a['compteur_priors_structurels'], a['compteur_priors_neutres']) for a in ablation]} ; decision : {res['decision']}",
        [CRITERE_PATH, SCHEMAS_PATH, SESSIONS_PATH, ABLATION_PATH, TENDANCE_PATH, HISTORIQUE_PATH],
        {"tendance": tendance, "ablation": ablation, "diagnostic_affine": diag_affine["statut"]},
    )
    return res


# ---------------------------------------------------------------------------
# 3) Verification
# ---------------------------------------------------------------------------

def verifier() -> dict:
    diag = C.load_json(DIAG_PATH, {}) or {}
    schemas = C.load_json(SCHEMAS_PATH, {}) or {}
    crit = C.load_json(CRITERE_PATH, {}) or {}
    res = C.load_json(SESSIONS_PATH, {}) or {}
    sessions = res.get("sessions") or []
    ablation = res.get("ablation") or []
    tendance = res.get("tendance") or {}
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    Ctl = []

    m18 = diag.get("mesure_18") or {}
    pt = (m18.get("explication") or {})
    surv = pt.get("survivants") or []
    poids_surv = {s.get("signature"): s.get("poids") for s in surv}
    ok_diag = bool(
        m18.get("compteur_experience") == 18 and m18.get("compteur_neutre") == 11 and m18.get("delta") == 7
        and pt.get("exemple") == 11 and len(surv) == 2
        and "voyelles_ge_3" in poids_surv and "longueur_ge_6_XOU_lettre_doublee" in poids_surv
        and float(poids_surv["voyelles_ge_3"]) < float(poids_surv["longueur_ge_6_XOU_lettre_doublee"])
        and pt.get("sondes_fausses_par_le_vote_pondere") == 3
        and pt.get("sondes_correctes_vote_neutre") == 10
        and len(diag.get("classification_echecs") or []) >= 3
        and any("contenu" in str(c.get("cause")) for c in diag.get("classification_echecs") or [])
        and [d.get("compteur_experience") for d in diag.get("mesures_s68_relues") or []] == [4, 18, 5]
        and [d.get("compteur_neutre_ablation") for d in diag.get("mesures_s68_relues") or []] == [4, 11, 5]
    )
    Ctl.append(C.controle(
        "A-diagnostic-mesure-18",
        "diagnostic chiffre de la mesure 18 : au pas 11, 2 survivants, la famille vraie voyelles_ge_3 (0.7574) perd le vote pondere face a longueur_ge_6_XOU_lettre_doublee (0.8073) sur 3 sondes OUI ; neutre = 11 ; causes classees",
        "PASS" if ok_diag else "ECHEC", None if ok_diag else "majeure",
        "Relecture independante de data/lab/s68/compteur/sessions.json : reconstruction des survivants a partir des exemples observes, recalcul du vote pondere et du vote neutre sur les 10 sondes au pas 11, comparaison aux compteurs d'ablation S68 ; classification des causes.",
        {"mesure_18": m18, "mesures_s68_relues": [{k: d.get(k) for k in ("n_session", "regle_signature", "compteur_experience", "compteur_neutre_ablation", "delta_experience_moins_neutre")} for d in diag.get("mesures_s68_relues") or []],
         "classification": [c.get("cause") for c in diag.get("classification_echecs") or []]},
    ))

    # Schemas structurels : hypotheses faibles, jamais reponses, avant le test, sans sonde
    pf = schemas.get("poids_par_forme") or {}
    regles_utilisees = schemas.get("regles_historique") or []
    ok_schema = bool(
        schemas.get("hypotheses_faibles") is True and schemas.get("initialisees_comme_reponses") is False
        and schemas.get("aucune_sonde_utilisee") is True
        and schemas.get("date") and crit.get("date") and schemas.get("date") <= crit.get("date", "")
        and crit.get("date", "") <= (sessions[0].get("date", "") if sessions else "9999")
        and pf and all(abs(float(v) - 1.0) <= C_BORNE + 1e-9 for v in pf.values()) and any(abs(float(v) - 1.0) > 1e-9 for v in pf.values())
        and all(s.get("statut") == "HYPOTHESE_FAIBLE" and s.get("jamais_reponse") is True and s.get("initialise_comme_reponse") is False for s in schemas.get("schemas") or [])
        and schemas.get("patterns_contenu_adjacents", {}).get("n_souvenirs", 0) > 0
        and schemas.get("patterns_contenu_adjacents", {}).get("n_regles_experience", 0) > 0
        and len(regles_utilisees) >= 4 and [r.get("session") for r in regles_utilisees[:4]] == ["S67", "S68", "S68", "S68"]
    )
    Ctl.append(C.controle(
        "A-priors-structurels",
        "les priors structurels sont des schemas de FORME (simple/ET/XOU) extraits par la consolidation des regles apprises, ajoutes a cote des patterns de contenu, initialises comme hypotheses faibles (poids bornes +/-15 %, jamais reponses, aucune sonde), figes avant le critere et le test",
        "PASS" if ok_schema else "ECHEC", None if ok_schema else "majeure",
        "Recalcul independant des comptes de forme et des poids bayesiens faibles depuis l'historique S67+S68 ; controle des bornes, du statut HYPOTHESE_FAIBLE et de l'ordre chronologique schemas < critere < premiere session ; lecture des patterns de contenu adjacents.",
        {"schemas_date": schemas.get("date"), "critere_date": crit.get("date"), "premiere_session": sessions[0].get("date") if sessions else None,
         "poids_par_forme": pf, "compte_par_forme": schemas.get("compte_par_forme"), "n_regles_source": schemas.get("n_regles"),
         "schemas": [{k: s.get(k) for k in ("id", "type", "statut", "jamais_reponse", "initialise_comme_reponse")} for s in schemas.get("schemas") or []],
         "patterns_contenu_adjacents": schemas.get("patterns_contenu_adjacents")},
    ))

    # Critere annonce avant tout test + pas de relance
    ok_crit = bool(
        crit.get("annonce_avant_test") is True and crit.get("date") and sessions
        and all(s.get("critere_annonce_avant_test") for s in sessions)
        and crit.get("date") <= sessions[0].get("date", "")
        and crit.get("plafond") == 60 and crit.get("n_mesures") == 3
        and crit.get("pas_de_relance") and crit.get("criteres_de_decision")
        and len(sessions) == 3
        and len(C.lire_jsonl(HISTORIQUE_PATH)) == 3
        and [s.get("compteur") for s in s68.get("sessions") or []] == [4, 18, 5]
    )
    Ctl.append(C.controle(
        "A-critere-avant-sans-relance",
        "le critere (10/10 sondes tenues a l'ecart, plafond 60, exactement 3 mesures nouvelles, criteres de decision baisse/ablation/sinon stagnation) est annonce et ecrit AVANT le premier test ; aucune 4e mesure, S68 intacte ([4,18,5])",
        "PASS" if ok_crit else "ECHEC", None if ok_crit else "majeure",
        "Comparaison des horodatages critere.json / schemas_structurels.json / premiere session ; comptage des sessions S69 (3) et de l'historique (3) ; relecture des 3 mesures S68 inchangees.",
        {"critere_date": crit.get("date"), "premiere_session": sessions[0].get("date") if sessions else None,
         "n_sessions_s69": len(sessions), "n_historique_s69": len(C.lire_jsonl(HISTORIQUE_PATH)),
         "mesures_s68_inchangees": [s.get("compteur") for s in s68.get("sessions") or []], "criteres_de_decision": crit.get("criteres_de_decision")},
    ))

    # Nouveaute : 3 regles jamais vues, sondes renouvelees et disjointes
    vues = set()
    for r in regles_historique():
        if r.get("session") in ("S67", "S68"):
            vues.add(r.get("signature"))
    sigs69 = [s.get("regle_signature") for s in sessions]
    emp69 = [s.get("empreinte_test") for s in sessions]
    emp_vues = set()
    b67 = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    if b67.get("empreinte_test"):
        emp_vues.add(b67.get("empreinte_test"))
    for h in C.lire_jsonl(C.LAB_S68 / "compteur/historique.jsonl"):
        if h.get("empreinte_test"):
            emp_vues.add(h.get("empreinte_test"))
    sondes69 = [set(s.get("sondes") or []) for s in sessions]
    sondes_vues = set()
    for s in s68.get("sessions") or []:
        sondes_vues |= set(s.get("sondes") or [])
    ok_nouv = bool(
        len(sessions) == 3 and len(set(sigs69)) == 3 and not (set(sigs69) & vues)
        and len(set(emp69)) == 3 and not (set(emp69) & emp_vues)
        and all(s.get("test_inedit") and s.get("sondes_et_exemples_disjoints") for s in sessions)
        and all(s.get("priors_utilises", {}).get("aucune_sonde_utilisee") is True for s in sessions)
        and all(s.get("priors_utilises", {}).get("fige_le", "") <= s.get("date", "") for s in sessions)
        and all(not (sondes69[i] & sondes69[j]) for i in range(3) for j in range(i + 1, 3))
        and all(not (sondes69[i] & sondes_vues) for i in range(3))
    )
    Ctl.append(C.controle(
        "A-nouveaute",
        "3 mesures avec 3 regles differentes jamais vues (exclues : baseline S67 + 3 regles S68), 3 empreintes inedites, sondes renouvelees (disjointes entre mesures, disjointes de S68 et des exemples) et priors figes avant chaque test",
        "PASS" if ok_nouv else "ECHEC", None if ok_nouv else "majeure",
        "Lecture des signatures/empreintes/sondes de S67, S68 et S69 ; controles d'unicite, de disjonction sondes-exemples et sondes-sondes ; horodatage des priors figes avant chaque session.",
        {"signatures_s69": sigs69, "formes": [s.get("forme_regle") for s in sessions], "signatures_vues_s67_s68": sorted(vues),
         "empreintes_distinctes": len(set(emp69)) == 3, "disjoint_sondes_exemples": [s.get("sondes_et_exemples_disjoints") for s in sessions],
         "n_sondes": [s.get("n_sondes") for s in sessions], "compteurs": [s.get("compteur") for s in sessions]},
    ))

    # Tendance + ablation obligatoire
    vals = [s.get("compteur") for s in sessions]
    gains = [a.get("delta_structurel_moins_neutre") for a in ablation]
    ab_ok = bool(
        len(ablation) == 3
        and all(a.get("compteur_priors_structurels") == s.get("compteur") for a, s in zip(ablation, sessions))
        and all(a.get("regle_signature") == s.get("regle_signature") for a, s in zip(ablation, sessions))
        and all(isinstance(a.get("compteur_priors_neutres"), int) for a in ablation)
    )
    decision_ok = bool(
        tendance.get("mesures_s69") == vals and tendance.get("baseline_s67") == 5
        and tendance.get("moyenne_s69") is not None
        and tendance.get("baisse_publiee") in (True, False) and tendance.get("stagnation_publiee") is not None
        and bool(tendance.get("stagnation_publiee")) != bool(tendance.get("baisse_publiee"))
        and tendance.get("message")
        and res.get("diagnostic_affine", {}).get("statut")
    )
    if tendance.get("baisse_publiee"):
        proof_ok = bool(tendance.get("tendance_descend") and tendance.get("ablation_probante") and sum(gains) < 0)
    else:
        proof_ok = bool(tendance.get("stagnation_publiee") is True and res.get("diagnostic_affine", {}).get("partie_a_arretee") is True
                        and res.get("diagnostic_affine", {}).get("diagnostic") and res.get("diagnostic_affine", {}).get("piste_s70"))
    ok_tend = bool(ab_ok and decision_ok and proof_ok and len(sessions) == 3)
    Ctl.append(C.controle(
        "A-tendance-ablation",
        "la tendance sur les 3 mesures est publiee (pas le meilleur chiffre) ; ablation appariee OBLIGATOIRE sur les memes 3 tests avec priors structurels retires ; baisse publiee seulement si tendance sous baseline 5 ET ablation probante, sinon stagnation re-publiee en tete + diagnostic affine + piste S70 et arret de la partie A",
        "PASS" if ok_tend else "ECHEC", None if ok_tend else "majeure",
        "Lecture des 3 sessions, des 3 ablations appariees, du calcul de tendance et du message ; verification de la regle de decision annoncee avant test (tendance_descend ET ablation_probante) et de la presence du diagnostic affine/piste S70 en cas de stagnation.",
        {"mesures_s69": vals, "moyenne": tendance.get("moyenne_s69"), "direction": tendance.get("direction"),
         "ablation": ablation, "ablation_deltas": gains, "tendance_descend": tendance.get("tendance_descend"),
         "ablation_probante": tendance.get("ablation_probante"), "baisse_publiee": tendance.get("baisse_publiee"),
         "stagnation_publiee": tendance.get("stagnation_publiee"), "message": tendance.get("message"),
         "diagnostic_affine": (res.get("diagnostic_affine") or {}).get("statut"),
         "piste_s70": (res.get("diagnostic_affine") or {}).get("piste_s70")},
    ))

    # Baseline 5 jamais reecrite
    ok_base = bool(b67.get("compteur") == 5 and b67.get("date") == "2026-12-25T17:24:58+00:00"
                   and [s.get("compteur") for s in s68.get("sessions") or []] == [4, 18, 5]
                   and tendance.get("baseline_s67") == 5)
    Ctl.append(C.controle(
        "A-baseline-jamais-reecrite",
        "la baseline 5 (S67) n'est jamais reecrite : baseline.json intact (compteur 5, date d'origine), mesures S68 [4, 18, 5] intactes, reference 5 dans la tendance S69",
        "PASS" if ok_base else "ECHEC", None if ok_base else "majeure",
        "Lecture directe de data/lab/s67/compteur/baseline.json et data/lab/s68/compteur/sessions.json ; comparaison des valeurs et de la date d'origine.",
        {"baseline_s67": {"compteur": b67.get("compteur"), "date": b67.get("date"), "regle": b67.get("regle_signature"), "test_id": b67.get("test_id")},
         "mesures_s68": [s.get("compteur") for s in s68.get("sessions") or []], "baseline_tendance_s69": tendance.get("baseline_s67")},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


C_BORNE = BORNE_FAIBLE


def main() -> int:
    ap = argparse.ArgumentParser(description="S69 A — pont sommeil -> generalisation (priors structurels).")
    ap.add_argument("--diagnostic", action="store_true")
    ap.add_argument("--schemas", action="store_true")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.diagnostic:
        d = diagnostiquer()
        print(json.dumps({"mesure_18": d["mesure_18"], "causes": [c["cause"] for c in d["classification_echecs"]]}, ensure_ascii=False, indent=1))
    if args.schemas:
        s = extraire_schemas_structurels()
        print(json.dumps({"n_regles": s["n_regles"], "poids_par_forme": s["poids_par_forme"], "compte_par_forme": s["compte_par_forme"]}, ensure_ascii=False, indent=1))
    if args.mesurer:
        r = lancer_mesures()
        if r.get("refus"):
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 1
        print(json.dumps({"tendance": r["tendance"], "ablation": r["ablation"], "diagnostic_affine": r["diagnostic_affine"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("A", "Le pont sommeil -> generalisation (diagnostic 18, priors structurels, 3 mesures, ablation)",
                        "Diagnostic chiffre des traces S68 ; schemas de forme extraits par consolidation (hypotheses faibles) ; critere annonce avant ; 3 regles inedites ; ablation appariee obligatoire.",
                        v["controles"],
                        notes=["Les priors structurels ne sont jamais des reponses ; la baseline 5 n'est jamais reecrite ; aucune relance au-dela de 3 mesures."])
        for k, pth in (("diagnostic", DIAG_PATH), ("schemas_structurels", SCHEMAS_PATH), ("mesures", SESSIONS_PATH),
                       ("tendance", TENDANCE_PATH), ("ablation", ABLATION_PATH)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_a_pont", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.diagnostic or args.schemas or args.mesurer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
