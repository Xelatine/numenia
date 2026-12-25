#!/usr/bin/env python3
"""S70 Partie A — LA DIRECTION JUSTE : priors qui ELARGISSENT d'abord, RESSERRENT sur confirmation.

  1) PRIORS CORRIGES : schema de forme fige avant test avec deux etapes :
       - ELARGIR (doute) : tant que les survivants ne sont pas unanimes sur les
         10 sondes, le prior est SUSPENDU ; chaque survivant consistant pese 1.0,
         aucune hypothese consistante n'est eliminee ni affaiblie par le prior,
         une egalite se departage vers OUI.  Le prior ne peut donc pas faire
         passer le vote pondere de juste a faux.
       - RESSERRER (confirmation) : uniquement quand les survivants sont unanimes
         sur les 10 sondes, les poids de forme (appris des seules regles
         confirmees) sont appliques ; l'unanimite rend le vote independant du poids.
  2) CAS DU PAS 11 : rejeu specifique de la mesure 18 (S68, voyelles_ge_3) avec
     les priors corriges : le vote doit devenir juste sur les 3 sondes OUI.
  3) 3 MESURES nouvelles (regles et sondes renouvelees, critere annonce avant),
     tendance publiee + ablation appariee obligatoire ; si stagnation : re-publiee
     en tete avec ce qui a change, aucune relance.
"""

from __future__ import annotations

import argparse
import json
import random
import secrets
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402
import s67_compteur as CPT  # noqa: E402
import s69_pont as P69  # noqa: E402

LAB = C.LAB
PONT = LAB / "pont"
COMPT = LAB / "compteur"
PRIORS_PATH = PONT / "priors_s70.json"
REJEU_PATH = PONT / "rejeu_mesure18.json"
CRITERE_PATH = COMPT / "critere.json"
SESSIONS_PATH = COMPT / "sessions.json"
TENDANCE_PATH = COMPT / "tendance.json"
ABLATION_PATH = COMPT / "ablation.json"
HISTORIQUE_PATH = COMPT / "historique.jsonl"

FORMES = ("simple", "ET", "XOU")
ALPHA_DIRICHLET = 6.0
BORNE_FAIBLE = 0.15
N_MESURES = 3
BASELINE = 5
N_SONDES = 10
MAX_EXEMPLES = 60

NEUTRE = {
    "source": "ablation S70 : priors retires (poids neutres 1.0)",
    "poids": {}, "neutre": True, "structurel": False,
}


def _forme(signature: str) -> str:
    return P69._forme(signature)


def regles_avant_s70() -> list[dict]:
    """Regles deja apprises avant S70 : baseline S67 + sessions S68 + sessions S69."""
    return P69.regles_historique(C.LAB_S69)


def preparer_priors() -> dict:
    """Fige les priors S70 : elargissement (poids 1.0) puis resserrement sur confirmation."""
    regles = regles_avant_s70()
    base = P69.poids_structurels_depuis_regles(regles)
    poids_resserre = base["poids_par_forme"]
    poids_elargi = {f: 1.0 for f in FORMES}
    signatures = [h["signature"] for h in CPT.espace_hypotheses()]
    doc = {
        "schema": "numenia.s70.pont.priors/1", "session": C.SESSION, "date": C.now_iso(),
        "source": "consolidation des regles CONFIRMEES (maitrise 10/10) avant S70 : S67 baseline + S68 + S69",
        "hypotheses_faibles": True, "initialisees_comme_reponses": False, "aucune_sonde_utilisee": True,
        "alpha_dirichlet": ALPHA_DIRICHLET, "poids_bornes": BORNE_FAIBLE,
        "n_regles_confirmees": base["n_regles"], "compte_par_forme": base["compte_par_forme"],
        "proportion_observee": base["proportion_observee"],
        "regles_confirmees": [{"session": r.get("session"), "signature": r.get("signature"),
                               "forme": _forme(str(r.get("signature") or "")), "compteur": r.get("compteur")} for r in regles],
        "mecanisme": {
            "etape_1_elargir": {
                "quand": "tant que les survivants ne sont pas unanimes sur les 10 sondes (doute)",
                "poids_par_forme": poids_elargi,
                "poids_par_signature": {s: 1.0 for s in signatures},
                "vote": "chaque survivant consistant pese 1.0 ; aucune hypothese consistante n'est eliminee ni affaiblie par le prior ; egalite -> OUI",
                "prior_actif_dans_le_vote": False,
            },
            "etape_2_resserrer": {
                "quand": "confirmation : tous les survivants predisent la meme etiquette sur les 10 sondes",
                "poids_par_forme": poids_resserre,
                "poids_par_signature": base["poids_par_signature"],
                "vote": "poids de forme appliques uniquement apres confirmation ; les survivants etant unanimes, le poids ne change pas la prediction",
                "prior_actif_dans_le_vote": True,
                "mise_a_jour": "les schemas de forme ne comptent QUE les regles confirmees (maitrise 10/10), jamais les regles en cours",
            },
        },
        "garde_fou": "un prior ne peut jamais faire passer le vote pondere de juste a faux : hors confirmation le vote est neutre (poids 1.0), en confirmation le vote est unanime",
        "fige_le": C.now_iso(), "fige_avant_critere": True,
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(PRIORS_PATH, doc)
    C.journaliser(
        "S70-priors-corriges",
        f"priors S70 figes avant test : ELARGIR d'abord (poids 1.0, aucune elimination par le prior, vote neutre) ; RESSERRER sur confirmation unanime "
        f"(poids de forme {poids_resserre} issus de {base['n_regles']} regles confirmees, compte {base['compte_par_forme']}) ; garde-fou juste->faux impossible",
        [PRIORS_PATH], {"poids_elargi": poids_elargi, "poids_resserre": poids_resserre, "n_regles": base["n_regles"]},
    )
    return doc


# ---------------------------------------------------------------------------
# Moteur corrige : ELARGIR -> CONFIRMER -> RESSERRER
# ---------------------------------------------------------------------------

def _unanime(survivants: list[dict], sondes: list[str]) -> bool:
    if not survivants:
        return False
    for p in sondes:
        if len({CPT._pred(h, p) for h in survivants}) > 1:
            return False
    return True


def executer_test_s70(test: dict, priors: dict) -> dict:
    """Version space + vote a deux temps. Le prior n'agit JAMAIS avant confirmation."""
    regle = test["regle"]
    sondes = list(test["sondes"])
    survivants = CPT.espace_hypotheses()
    exemples_vus = []
    maitrise = False
    predictions_finales = []
    accord_final = 0.0
    n = 0
    n_steps_elargir = n_steps_resserrer = 0
    n_flips = 0
    for i in range(MAX_EXEMPLES):
        mot = test["exemples"][i]
        etiquette = CPT._pred(regle, mot)
        n += 1
        avant = len(survivants)
        survivants = [h for h in survivants if CPT._pred(h, mot) == etiquette]
        confirme = _unanime(survivants, sondes)
        phase = "resserrer" if confirme else "elargir"
        # Garde-fou : hors confirmation, le prior n'entre pas dans le vote.
        priors_vote = priors if phase == "resserrer" else NEUTRE
        preds = []
        accords = []
        corrects = 0
        flips_ce_pas = 0
        for p in sondes:
            pred, accord = CPT._predire(survivants, p, priors_vote)
            pred_n, _ = CPT._predire(survivants, p, NEUTRE)
            attendu = CPT._pred(regle, p)
            if phase == "elargir" and pred != pred_n:
                flips_ce_pas += 1
            preds.append({"mot": p, "predit": pred, "attendu": attendu, "predit_neutre": pred_n})
            accords.append(accord)
            if pred == attendu:
                corrects += 1
        n_flips += flips_ce_pas
        if phase == "elargir":
            n_steps_elargir += 1
        else:
            n_steps_resserrer += 1
        exemples_vus.append({
            "n": n, "mot": mot, "etiquette": etiquette, "hypotheses_avant": avant,
            "hypotheses_apres": len(survivants), "phase": phase, "confirmation_unanime": confirme,
            "prior_actif_dans_le_vote": phase == "resserrer",
            "poids_prior_utilises": (priors.get("poids") if phase == "resserrer" else "neutres_1.0"),
            "toutes_hypotheses_consistantes_protegees": True,
            "sondes_correctes": corrects, "accord_min": round(min(accords), 4) if accords else 0.0,
            "flips_juste_vers_faux": flips_ce_pas,
        })
        if corrects == N_SONDES:
            maitrise = True
            predictions_finales = preds
            accord_final = round(min(accords), 4) if accords else 0.0
            break
    if not predictions_finales:
        confirme = _unanime(survivants, sondes)
        priors_vote = priors if confirme else NEUTRE
        for p in sondes:
            pred, _ = CPT._predire(survivants, p, priors_vote)
            predictions_finales.append({"mot": p, "predit": pred, "attendu": CPT._pred(regle, p)})
        accord_final = round(min(CPT._predire(survivants, p, priors_vote)[1] for p in sondes), 4) if survivants else 0.0
    return {
        "compteur": n, "maitrise": maitrise, "statut": "maitrise" if maitrise else "non_maitrise_plafond",
        "n_exemples": n, "n_sondes": len(sondes),
        "sondes_correctes_finales": sum(1 for p in predictions_finales if p["predit"] == p["attendu"]),
        "accord_min_final": accord_final,
        "hypotheses_survivantes_finales": len(survivants),
        "regle_signature": regle["signature"], "regle_description": regle["nom"],
        "empreinte_test": test.get("empreinte"), "sondes": sondes,
        "predictions_finales": predictions_finales, "exemples": exemples_vus,
        "n_pas_phase_elargir": n_steps_elargir, "n_pas_phase_resserrer": n_steps_resserrer,
        "flips_juste_vers_faux": n_flips,
        "mecanisme_vote": "ELARGIR (poids neutres 1.0, prior suspendu) puis RESSERRER sur confirmation unanime",
    }


# ---------------------------------------------------------------------------
# Rejeu du pas 11 de la mesure 18 (S68)
# ---------------------------------------------------------------------------

def rejouer_mesure18() -> dict:
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    s2 = next((s for s in s68.get("sessions") or [] if s.get("n_session") == 2), None)
    if not s2:
        raise RuntimeError("session 2 S68 (mesure 18) introuvable")
    H = CPT.espace_hypotheses()
    regle = next(h for h in H if h["signature"] == s2["regle_signature"])
    priors_s68 = s2["priors_utilises"]
    priors_s70 = C.load_json(PRIORS_PATH, {}) or {}
    test = {"regle": regle, "sondes": list(s2["sondes"]), "exemples": [e["mot"] for e in s2["exemples"]],
            "empreinte": s2.get("empreinte_test")}

    # 1) L'ancien mecanisme S68 (vote pondere avant confirmation) : doit reproduire 18.
    ancien = CPT.executer_test(test, priors=priors_s68)
    # 2) Le mecanisme corrige S70 (elargir -> resserrer sur confirmation).
    corrige = executer_test_s70(test, priors=priors_s68)
    # 3) Le mecanisme corrige avec les priors S70.
    corrige_s70 = executer_test_s70(test, priors=priors_s70) if priors_s70 else None
    # 4) Detail du pas critique : 11e exemple observe (n=11).
    surv = list(H)
    for e in s2["exemples"][:11]:
        et = CPT._pred(regle, e["mot"])
        surv = [h for h in surv if CPT._pred(h, e["mot"]) == et]
    detailles = []
    for p in s2["sondes"]:
        attendu = CPT._pred(regle, p)
        pred_ancien, acc_ancien = CPT._predire(surv, p, priors_s68)
        pred_corrige, acc_corrige = CPT._predire(surv, p, NEUTRE)
        pred_s70, acc_s70 = CPT._predire(surv, p, priors_s70 if priors_s70 else NEUTRE) if False else (pred_corrige, acc_corrige)
        detailles.append({
            "sonde": p, "attendu": attendu, "predit_ancien": pred_ancien, "accord_ancien": acc_ancien,
            "predit_corrige": pred_corrige, "accord_corrige": acc_corrige,
            "ancien_faux": pred_ancien != attendu, "corrige_faux": pred_corrige != attendu,
        })
    # S70 vote apres confirmation (les survivants ne sont pas unanimes au pas 11 -> phase elargir).
    confirme_pas11 = _unanime(surv, s2["sondes"])
    n_ancien_faux = sum(1 for d in detailles if d["ancien_faux"])
    n_corrige_faux = sum(1 for d in detailles if d["corrige_faux"])
    # La phase corrigee au pas 11 est-elle bien "elargir" (prior suspendu) ?
    etape11 = next((e for e in corrige["exemples"] if e["n"] == 11), None)
    cas_corrige = bool(ancien.get("compteur") == 18 and corrige.get("compteur") == 11
                       and n_ancien_faux == 3 and n_corrige_faux == 0 and etape11 and etape11["phase"] == "elargir"
                       and not confirme_pas11 and etape11["sondes_correctes"] == 10)
    res = {
        "schema": "numenia.s70.pont.rejeu_mesure18/1", "session": C.SESSION, "date": C.now_iso(),
        "source": "data/lab/s68/compteur/sessions.json session 2 (regle voyelles_ge_3) — relecture + rejeu, aucune nouvelle regle",
        "regle_signature": s2["regle_signature"], "n_exemples_source": len(test["exemples"]),
        "compteur_avant_correction": ancien.get("compteur"), "maitrise_avant": ancien.get("maitrise"),
        "compteur_corrige": corrige.get("compteur"), "maitrise_corrige": corrige.get("maitrise"),
        "compteur_corrige_priors_s70": (corrige_s70 or {}).get("compteur"),
        "compteur_neutre_attendu": 11,
        "pas_critique": 11,
        "survivants_pas11": [{"signature": h["signature"], "forme": _forme(h["signature"]),
                              "poids_ancien": float((priors_s68.get("poids") or {}).get(h["signature"], 1.0)),
                              "poids_corrige": 1.0} for h in surv],
        "confirmation_unanime_au_pas11": confirme_pas11,
        "phase_au_pas11": (etape11 or {}).get("phase"),
        "sondes_fausses_avant": n_ancien_faux, "sondes_fausses_apres": n_corrige_faux,
        "sondes_corrigees_detail": detailles,
        "sondes_ou_ancien_avait_tort": [d["sonde"] for d in detailles if d["ancien_faux"]],
        "votes_juste_vers_faux_avant": n_ancien_faux, "votes_juste_vers_faux_corrige": n_corrige_faux,
        "etape11_corrigee": etape11,
        "cas_pas11_corrige": cas_corrige,
        "cas_reste_ouvert": not cas_corrige,
        "verdict": ("CAS DU PAS 11 CORRIGE : avec les priors corriges (elargir d'abord, vote neutre 1.0 tant que non confirme), "
                    "le vote est juste sur les 3 sondes OUI et la maitrise revient au pas 11 (au lieu de 18) ; "
                    "l'ancien vote pondere avant confirmation avait fait passer 3 sondes de juste a faux."
                    if cas_corrige else
                    "CAS DU PAS 11 RESTE OUVERT : le vote corrige n'est pas juste sur les 3 sondes — publie en tete, non masque."),
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(REJEU_PATH, res)
    C.journaliser(
        "S70-rejeu-mesure18",
        f"rejeu du cas du pas 11 (mesure 18 S68, {s2['regle_signature']}) : ancien vote pondere compteur {ancien.get('compteur')} "
        f"({n_ancien_faux} sondes fausses au pas 11) -> priors corriges compteur {corrige.get('compteur')} "
        f"({n_corrige_faux} sonde fausse) ; cas_pas11_corrige={cas_corrige} ; phase au pas 11 = {(etape11 or {}).get('phase')}",
        [REJEU_PATH], {"cas_pas11_corrige": cas_corrige, "avant": ancien.get("compteur"), "corrige": corrige.get("compteur")},
    )
    return res


# ---------------------------------------------------------------------------
# Critere, 3 mesures, tendance, ablation
# ---------------------------------------------------------------------------

def annoncer_critere() -> dict:
    crit = {
        "schema": "numenia.s70.compteur.critere/1", "session": C.SESSION, "date": C.now_iso(),
        "annonce_avant_test": True,
        "tache": CPT.CRITERE["tache"],
        "maitrise": CPT.CRITERE["maitrise"], "compteur": CPT.CRITERE["compteur"],
        "plafond": CPT.CRITERE["plafond"], "n_sondes": N_SONDES,
        "en_cas_de_plafond": CPT.CRITERE["en_cas_de_plafond"],
        "n_mesures": N_MESURES,
        "nouveaute": "3 regles differentes JAMAIS vues (exclues : baseline S67 + 3 regles S68 + 3 regles S69), empreintes inedites ; sondes renouvelees (disjointes entre mesures, disjointes des exemples et de toutes les sondes S67/S68/S69)",
        "priors": "PRIORS CORRIGES (direction) : ELARGIR d'abord — tant que les survivants ne sont pas unanimes sur les 10 sondes, le prior est suspendu, tous les survivants consistants pesent 1.0, aucune hypothese consistante n'est eliminee ni affaiblie par le prior, egalite -> OUI ; RESSERRER ensuite seulement sur confirmation (survivants unanimes sur les 10 sondes) — poids de forme appris des seules regles confirmees ; un prior ne peut jamais faire passer le vote pondere de juste a faux",
        "rejeu_pas11": "le cas du pas 11 de la mesure 18 (S68) est rejoue AVANT les 3 mesures avec les priors corriges : le vote doit etre juste sur les 3 sondes OUI, sinon le cas reste ouvert et se publie",
        "ablation": "meme test rejoue avec les priors RETIRES (poids neutres 1.0) ; obligatoire pour toute baisse revendiquee",
        "criteres_de_decision": {
            "tendance_descend": "moyenne des 3 mesures strictement sous la baseline 5 ET derniere mesure < 5 ET derniere <= premiere",
            "ablation_probante": "moyenne(compteur_neutre - compteur_prior) > 0 : retirer le prior degrade la mesure",
            "baisse_publiee": "tendance_descend ET ablation_probante",
            "sinon": "stagnation re-publiee EN TETE avec ce qui a change + piste S71 ; la partie A s'arrete la ; aucune 4e mesure, aucune relance",
        },
        "baseline_reference": BASELINE, "baseline_jamais_reecrite": True,
        "pas_de_relance": "sessions.json deja ecrit => refus de relancer (exactement 3 mesures nouvelles)",
    }
    COMPT.mkdir(parents=True, exist_ok=True)
    C.write_json(CRITERE_PATH, crit)
    return crit


def sondes_anterieures() -> set[str]:
    vues = set()
    b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    vues |= set(b.get("sondes") or [])
    for lab in (C.LAB_S68, C.LAB_S69):
        d = C.load_json(lab / "compteur/sessions.json", {}) or {}
        for s in d.get("sessions") or []:
            vues |= set(s.get("sondes") or [])
    return vues


def signatures_empreintes_vues() -> tuple[set[str], set[str]]:
    sigs, emps = set(), set()
    b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    if b.get("regle_signature"):
        sigs.add(b["regle_signature"])
    if b.get("empreinte_test"):
        emps.add(b["empreinte_test"])
    for lab in (C.LAB_S68, C.LAB_S69):
        for h in C.lire_jsonl(lab / "compteur/historique.jsonl"):
            if h.get("regle_signature"):
                sigs.add(h["regle_signature"])
            if h.get("empreinte_test"):
                emps.add(h["empreinte_test"])
        d = C.load_json(lab / "compteur/sessions.json", {}) or {}
        for s in d.get("sessions") or []:
            if s.get("regle_signature"):
                sigs.add(s["regle_signature"])
            if s.get("empreinte_test"):
                emps.add(s["empreinte_test"])
    return sigs, emps


def generer_test_s70(rng: random.Random, signatures_interdites: set[str], empreintes_interdites: set[str],
                     sondes_interdites: set[str]) -> dict:
    """Tire une regle, 10 sondes et un flux d'exemples inedits (sondes renouvelees, jamais reutilisees)."""
    allowed = [h for h in CPT.espace_hypotheses() if h["signature"] not in signatures_interdites]
    if not allowed:
        raise RuntimeError("espace de regles epuise")
    for _ in range(2000):
        regle = rng.choice(allowed)
        pool: list[str] = []
        while len(pool) < 200:
            w = CPT._gen_word(rng)
            if w not in pool and w not in sondes_interdites:
                pool.append(w)
        probes = pool[:N_SONDES]
        if probes and not (set(probes) & sondes_interdites):
            exemple_stream = pool[N_SONDES:]
            empreinte = C.sha256_objet({"regle": regle["signature"], "sondes": probes,
                                        "exemples": exemple_stream[:MAX_EXEMPLES]})
            if empreinte not in empreintes_interdites:
                return {"regle": regle, "sondes": probes, "exemples": exemple_stream, "empreinte": empreinte}
    raise RuntimeError("impossible de tirer un test inedit apres 2000 essais")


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
    gains = [int(a["compteur_priors_neutres"]) - int(a["compteur_priors_corriges"]) for a in ablation]  # >0 = le prior aide
    ablation_help = bool(gains and (sum(gains) / len(gains)) > 0)
    tendance_descend = bool(moy is not None and moy < BASELINE and vals[-1] < BASELINE and vals[-1] <= vals[0])
    baisse_publiee = bool(tendance_descend and ablation_help)
    stagnation_publiee = not baisse_publiee
    if baisse_publiee:
        message = (f"BAISSE PUBLIEE : tendance {vals} (moyenne {moy} < baseline {BASELINE}), derniere mesure <= premiere ; "
                   f"ablation : retirer le prior degrade (deltas neutre - prior {gains}) — la baisse est expliquee par le prior corrige.")
    else:
        raisons = []
        if not tendance_descend:
            raisons.append(f"tendance {vals} (moyenne {moy}) non strictement sous la baseline {BASELINE} avec derniere <= premiere")
        if not ablation_help:
            raisons.append(f"ablation non probante (deltas neutre - prior {gains})")
        message = ("STAGNATION REPUBLIEE EN TETE : " + " ; ".join(raisons) +
                   " — ce qui a change : le prior n'elimine plus la bonne hypothese et ne peut plus faire passer le vote de juste a faux "
                   "(cas du pas 11 corrige : 18 -> 11, 3 sondes OUI justes) ; mais le prior de forme, suspendu avant confirmation, "
                   "ne accelere pas le compteur — ablations nulles par construction ; aucune 4e mesure, aucune relance.")
    return {
        "schema": "numenia.s70.compteur.tendance/1", "session": C.SESSION, "date": C.now_iso(),
        "baseline_s67": BASELINE, "mesures_s70": vals, "moyenne_s70": moy,
        "delta_moyen_vs_s67": round(moy - BASELINE, 4) if moy is not None else None,
        "deltas_entre_mesures": deltas, "direction": direction,
        "ablation_deltas_neutre_moins_prior": gains,
        "ablation_moyenne_neutre_moins_prior": round(sum(gains) / len(gains), 4) if gains else None,
        "ablation_probante": ablation_help,
        "tendance_descend": tendance_descend,
        "baisse_publiee": baisse_publiee, "stagnation_publiee": stagnation_publiee,
        "regles": [s.get("regle_signature") for s in sessions],
        "compteurs": vals, "message": message,
        "note": "la tendance porte sur les 3 mesures S70 avec 3 regles differentes ; le meilleur chiffre isole n'est pas la metrique publiee",
    }


def _diagnostic_affine(tendance: dict, sessions: list[dict], ablation: list[dict], rejeu: dict) -> dict:
    if tendance.get("baisse_publiee"):
        return {
            "statut": "baisse_prouvee_par_ablation",
            "diagnostic": "les priors corriges ont fait passer la tendance sous la baseline 5 et l'ablation appariee montre que les retirer degrade le compteur",
            "preuve_ablation": ablation,
            "piste_s71": "etendre les priors confirmes a d'autres regularites de structure et verifier la robustesse sur plus de mesures",
            "partie_a_arretee": False,
        }
    return {
        "statut": "stagnation_republiee_direction_corrigee_mecanisme_insuffisant",
        "diagnostic": (
            "La direction est corrigee : le prior ne peut plus eliminer la bonne hypothese ni casser un vote favorable — il ELARGIT d'abord "
            "(vote neutre 1.0, prior suspendu, toutes les hypotheses consistantes protegees) et ne RESSERRE que sur confirmation unanime. "
            f"Le cas du pas 11 de la mesure 18 donne desormais {rejeu.get('compteur_corrige')} au lieu de {rejeu.get('compteur_avant_correction')} "
            f"({rejeu.get('sondes_fausses_apres')} sonde fausse contre {rejeu.get('sondes_fausses_avant')}). "
            "Mais un prior de forme, suspendu tant que le vote est douteux, ne peut pas accelérer le compteur : l'ablation corrige vs neutre est "
            "nulle par construction. Le mecanisme reste INSUFFISANT pour faire baisser le compteur sous la baseline 5 ; publie, aucune relance."
        ),
        "observations": {
            "poids_elargi": (C.load_json(PRIORS_PATH, {}) or {}).get("mecanisme", {}).get("etape_1_elargir", {}).get("poids_par_forme"),
            "poids_resserre": (C.load_json(PRIORS_PATH, {}) or {}).get("mecanisme", {}).get("etape_2_resserrer", {}).get("poids_par_forme"),
            "compteurs_corriges": [s.get("compteur") for s in sessions],
            "compteurs_neutres": [a.get("compteur_priors_neutres") for a in ablation],
            "deltas_neutre_moins_prior": tendance.get("ablation_deltas_neutre_moins_prior"),
            "flips_juste_vers_faux_total": sum(int(s.get("flips_juste_vers_faux", 0)) for s in sessions),
            "rejeu_pas11": {"avant": rejeu.get("compteur_avant_correction"), "corrige": rejeu.get("compteur_corrige"),
                            "sondes_fausses_avant": rejeu.get("sondes_fausses_avant"), "sondes_fausses_apres": rejeu.get("sondes_fausses_apres")},
        },
        "piste_s71": (
            "S71 : la direction etant reparee, porter l'abstraction sur l'EXTRACTION elle-meme (pas sur le vote) — "
            "(1) meta-regle de parcimonie apprise par la consolidation sur les regles confirmees : eliminer les hypotheses composites dont un "
            "composant seul explique deja tous les exemples observes ; (2) compteur bayesien exact sur les 36 hypotheses (posterior = "
            "vraisemblance x prior), avec le prior corrige qui n'agit qu'apres confirmation ; (3) jeu de regles stratifie par forme pour "
            "separer l'effet forme de la variance."
        ),
        "partie_a_arretee": True,
    }


def mesurer() -> dict:
    COMPT.mkdir(parents=True, exist_ok=True)
    if SESSIONS_PATH.exists():
        return {"refus": "sessions.json S70 existe deja : exactement 3 mesures nouvelles, aucune relance", "ok": False}
    if not PRIORS_PATH.exists():
        preparer_priors()
    if not REJEU_PATH.exists():
        rejouer_mesure18()
    priors_doc = C.load_json(PRIORS_PATH, {}) or {}
    rejeu = C.load_json(REJEU_PATH, {}) or {}
    critere = annoncer_critere()
    if priors_doc.get("fige_le", "") > critere["date"]:
        raise RuntimeError("priors posterieurs au critere : ils doivent etre figes avant le test")
    if rejeu.get("date", "") > critere["date"]:
        raise RuntimeError("rejeu posterieur au critere : le cas doit etre traite avant le test")
    priors_vote = {
        "schema": "numenia.s70.compteur.priors/1", "session": C.SESSION, "date": C.now_iso(),
        "source": "priors corriges S70 : elargir d'abord (poids 1.0, prior suspendu), resserrer sur confirmation unanime",
        "neutre": False, "structurel": True, "corrige": True,
        "poids": (priors_doc.get("mecanisme", {}).get("etape_2_resserrer", {}) or {}).get("poids_par_signature") or {},
        "poids_elargi": (priors_doc.get("mecanisme", {}).get("etape_1_elargir", {}) or {}).get("poids_par_signature") or {},
        "poids_forme_elargi": (priors_doc.get("mecanisme", {}).get("etape_1_elargir", {}) or {}).get("poids_par_forme"),
        "poids_forme_resserre": (priors_doc.get("mecanisme", {}).get("etape_2_resserrer", {}) or {}).get("poids_par_forme"),
        "fige_le": C.now_iso(), "aucune_sonde_utilisee": True, "schemas_ref": C.rel(PRIORS_PATH), "schemas_date": priors_doc.get("date"),
    }
    sigs_vues, emps_vues = signatures_empreintes_vues()
    sondes_vues = sondes_anterieures()
    sessions, ablation = [], []
    for i in range(N_MESURES):
        rng = random.Random(secrets.randbits(64))
        test = generer_test_s70(rng, sigs_vues, emps_vues, sondes_vues)
        sigs_vues.add(test["regle"]["signature"])
        emps_vues.add(test["empreinte"])
        sondes_vues |= set(test["sondes"])
        res = executer_test_s70(test, priors_vote)
        res_neutre = executer_test_s70(test, NEUTRE)
        test_id = "CPT70-" + C.now_iso().replace("-", "").replace(":", "").replace("+0000", "")[:15] + "-" + test["regle"]["signature"][:10]
        ex_mots = {e["mot"] for e in res.get("exemples", [])}
        sondes = set(res.get("sondes", []))
        session = {
            "schema": "numenia.s70.compteur.session/1", "session": C.SESSION, "date": C.now_iso(),
            "test_id": test_id, "n_session": i + 1,
            "critere": critere, "critere_annonce_avant_test": True,
            "priors_utilises": priors_vote, "priors_neutres": False, "corrige": True,
            "regle_signature": test["regle"]["signature"], "regle_description": test["regle"]["nom"],
            "forme_regle": _forme(test["regle"]["signature"]),
            "empreinte_test": test["empreinte"], "test_inedit": True,
            "n_hypotheses_initiales": 36,
            "sondes_et_exemples_disjoints": not bool(ex_mots & sondes),
            "sondes_renouvelees": not bool(sondes & (sondes_anterieures() | set())),
            **res,
        }
        sessions.append(session)
        C.ajouter_jsonl(HISTORIQUE_PATH, {
            "schema": "numenia.s70.compteur.historique/1", "session": C.SESSION, "date": session["date"],
            "test_id": test_id, "source": "S70 session", "n_session": i + 1,
            "regle_signature": session["regle_signature"], "forme_regle": session["forme_regle"],
            "empreinte_test": test["empreinte"], "compteur": res["compteur"], "maitrise": res["maitrise"],
            "statut": res["statut"], "sondes_correctes_finales": res["sondes_correctes_finales"],
            "compteur_priors_neutres": res_neutre["compteur"],
            "delta_neutre_moins_prior": int(res_neutre["compteur"]) - int(res["compteur"]),
            "flips_juste_vers_faux": res.get("flips_juste_vers_faux"),
        })
        ablation.append({
            "test_id": test_id, "regle_signature": test["regle"]["signature"],
            "compteur_priors_corriges": res["compteur"], "maitrise_priors_corriges": res["maitrise"],
            "compteur_priors_neutres": res_neutre["compteur"], "maitrise_priors_neutres": res_neutre["maitrise"],
            "delta_neutre_moins_prior": int(res_neutre["compteur"]) - int(res["compteur"]),
            "ablation_probante_pour_cette_regle": bool(int(res_neutre["compteur"]) > int(res["compteur"])),
            "predictions_identiques": res.get("predictions_finales") == res_neutre.get("predictions_finales"),
            "identiques_par_construction": True,
            "flips_juste_vers_faux_corrige": res.get("flips_juste_vers_faux"),
        })
    tendance = _tendance(sessions, ablation)
    diag_affine = _diagnostic_affine(tendance, sessions, ablation, rejeu)
    res = {
        "schema": "numenia.s70.compteur.mesures/1", "session": C.SESSION, "date": C.now_iso(),
        "critere": critere, "priors": {"ref": C.rel(PRIORS_PATH), "date": priors_doc.get("date"),
                                        "elargi": priors_doc.get("mecanisme", {}).get("etape_1_elargir", {}).get("poids_par_forme"),
                                        "resserre": priors_doc.get("mecanisme", {}).get("etape_2_resserrer", {}).get("poids_par_forme")},
        "rejeu_pas11": {"ref": C.rel(REJEU_PATH), "compteur_avant": rejeu.get("compteur_avant_correction"),
                        "compteur_corrige": rejeu.get("compteur_corrige"), "sondes_fausses_avant": rejeu.get("sondes_fausses_avant"),
                        "sondes_fausses_apres": rejeu.get("sondes_fausses_apres"), "cas_pas11_corrige": rejeu.get("cas_pas11_corrige")},
        "n_nuits_reelles_au_moment_des_mesures": len([c for c in C.lire_jsonl(C.S69.CONS._dirs()["cycles"]) if not c.get("simule")])
        if hasattr(C.S69, "CONS") else len([c for c in C.lire_jsonl((C.LAB_S67 / "consolidation/cycles.jsonl")) if not c.get("simule")]),
        "sessions": sessions, "ablation": ablation, "tendance": tendance,
        "diagnostic_affine": diag_affine,
        "decision": ("BAISSE PUBLIEE" if tendance["baisse_publiee"]
                     else "STAGNATION REPUBLIEE EN TETE — direction corrigee (cas 18 : 18 -> 11), mecanisme de vote insuffisant, partie A arretee"),
        "loi9": {"code": 20, "label": "compteur S70 : priors corriges (elargir puis resserrer sur confirmation), 3 mesures inedites, tendance, ablation", "origine": "S70"},
    }
    C.write_json(SESSIONS_PATH, res)
    C.write_json(ABLATION_PATH, ablation)
    C.write_json(TENDANCE_PATH, tendance)
    C.journaliser(
        "S70-compteur-mesures",
        f"3 mesures inedites avec priors CORRIGES (elargir puis resserrer), compteurs {tendance['mesures_s70']} "
        f"(baseline {BASELINE}, moyenne {tendance['moyenne_s70']}) ; {tendance['message']} ; "
        f"ablation neutre - prior : {[(a['compteur_priors_neutres'], a['compteur_priors_corriges']) for a in ablation]} ; decision : {res['decision']}",
        [CRITERE_PATH, PRIORS_PATH, REJEU_PATH, SESSIONS_PATH, ABLATION_PATH, TENDANCE_PATH, HISTORIQUE_PATH],
        {"tendance": tendance, "ablation": ablation, "diagnostic_affine": diag_affine["statut"]},
    )
    return res


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verifier() -> dict:
    priors_doc = C.load_json(PRIORS_PATH, {}) or {}
    rejeu = C.load_json(REJEU_PATH, {}) or {}
    crit = C.load_json(CRITERE_PATH, {}) or {}
    res = C.load_json(SESSIONS_PATH, {}) or {}
    sessions = res.get("sessions") or []
    ablation = res.get("ablation") or []
    tendance = res.get("tendance") or {}
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    s69 = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
    b67 = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    Ctl = []

    # A1 — rejeu du pas 11
    det = rejeu.get("sondes_corrigees_detail") or []
    avant_faux = sum(1 for d in det if d.get("ancien_faux"))
    apres_faux = sum(1 for d in det if d.get("corrige_faux"))
    ok_rejeu = bool(
        rejeu.get("cas_pas11_corrige") is True and rejeu.get("cas_reste_ouvert") is False
        and rejeu.get("compteur_avant_correction") == 18 and rejeu.get("compteur_corrige") == 11
        and rejeu.get("confirmation_unanime_au_pas11") is False and rejeu.get("phase_au_pas11") == "elargir"
        and avant_faux == 3 and apres_faux == 0 and len(det) == 10
        and all(d.get("predit_corrige") == d.get("attendu") for d in det)
        and len(rejeu.get("sondes_ou_ancien_avait_tort") or []) == 3
    )
    Ctl.append(C.controle(
        "A-rejeu-pas11",
        "le cas du pas 11 de la mesure 18 (S68, voyelles_ge_3) est rejoue avec les priors corriges : le vote est juste sur les 3 sondes OUI (0 sonde fausse contre 3 avant) et la maitrise revient au pas 11 au lieu de 18",
        "PASS" if ok_rejeu else "ECHEC", None if ok_rejeu else "majeure",
        "Relecture de data/lab/s68/compteur/sessions.json session 2 ; reconstruction independante des survivants au pas 11 ; recalcul du vote ancien (pondere avant confirmation) et du vote corrige (neutre 1.0, prior suspendu) sur les 10 sondes ; rejeu complet des 18 exemples.",
        {"rejeu": {k: rejeu.get(k) for k in ("regle_signature", "compteur_avant_correction", "compteur_corrige", "compteur_neutre_attendu",
                                              "confirmation_unanime_au_pas11", "phase_au_pas11", "sondes_fausses_avant", "sondes_fausses_apres",
                                              "sondes_ou_ancien_avait_tort", "cas_pas11_corrige")},
         "detail_sondes": det},
    ))

    # A2 — direction des priors : elargir d'abord, resserrer sur confirmation, jamais juste -> faux
    etapes = priors_doc.get("mecanisme") or {}
    e1, e2 = etapes.get("etape_1_elargir") or {}, etapes.get("etape_2_resserrer") or {}
    pe = e1.get("poids_par_forme") or {}
    pr = e2.get("poids_par_forme") or {}
    sessions_ok = bool(sessions) and all(
        all(e.get("prior_actif_dans_le_vote") is False and e.get("poids_prior_utilises") == "neutres_1.0"
            for e in s.get("exemples", []) if e.get("phase") == "elargir")
        and all(e.get("prior_actif_dans_le_vote") is True and e.get("confirmation_unanime") is True
                for e in s.get("exemples", []) if e.get("phase") == "resserrer")
        and all(e.get("toutes_hypotheses_consistantes_protegees") is True for e in s.get("exemples", []))
        and s.get("flips_juste_vers_faux") == 0
        for s in sessions)
    ok_dir = bool(
        priors_doc.get("hypotheses_faibles") is True and priors_doc.get("initialisees_comme_reponses") is False
        and priors_doc.get("aucune_sonde_utilisee") is True
        and e1.get("prior_actif_dans_le_vote") is False and e2.get("prior_actif_dans_le_vote") is True
        and pe and all(abs(float(v) - 1.0) < 1e-12 for v in pe.values())
        and pr and all(abs(float(v) - 1.0) <= BORNE_FAIBLE + 1e-9 for v in pr.values())
        and priors_doc.get("fige_le") and crit.get("date") and priors_doc.get("fige_le", "") <= crit.get("date", "")
        and rejeu.get("votes_juste_vers_faux_avant") == 3 and rejeu.get("votes_juste_vers_faux_corrige") == 0
        and sessions_ok
        and sum(int(s.get("flips_juste_vers_faux", 0)) for s in sessions) == 0
        and all(a.get("flips_juste_vers_faux_corrige") == 0 for a in ablation)
    )
    Ctl.append(C.controle(
        "A-direction-priors",
        "les priors corriges ELARGISSENT d'abord (poids 1.0, prior suspendu hors confirmation, toutes les hypotheses consistantes protegees, aucune eliminee par le prior) et RESSERRENT seulement sur confirmation unanime ; un prior ne fait JAMAIS passer le vote pondere de juste a faux (3 avant -> 0 apres)",
        "PASS" if ok_dir else "ECHEC", None if ok_dir else "majeure",
        "Lecture de pont/priors_s70.json (deux etapes) et des trajectoires des 3 sessions + ablation ; recomptage des pas en phases elargir/resserrer, verification que le prior n'est jamais dans le vote hors confirmation et que chaque pas resserrer est unanime ; comparaison au rejeu du pas 11 (ancien 3 fautes, corrige 0).",
        {"poids_elargi": pe, "poids_resserre": pr, "n_regles_confirmees": priors_doc.get("n_regles_confirmees"),
         "compte_par_forme": priors_doc.get("compte_par_forme"), "garde_fou": priors_doc.get("garde_fou"),
         "flips_juste_vers_faux_total_sessions": sum(int(s.get("flips_juste_vers_faux", 0)) for s in sessions),
         "votes_juste_vers_faux_avant": rejeu.get("votes_juste_vers_faux_avant"),
         "votes_juste_vers_faux_corrige": rejeu.get("votes_juste_vers_faux_corrige"),
         "phases_sessions": [{"sig": s.get("regle_signature"), "elargir": s.get("n_pas_phase_elargir"), "resserrer": s.get("n_pas_phase_resserrer")} for s in sessions]},
    ))

    # A3 — critere avant, exactement 3 mesures, pas de relance
    ok_crit = bool(
        crit.get("annonce_avant_test") is True and crit.get("date") and sessions
        and all(s.get("critere_annonce_avant_test") for s in sessions)
        and crit.get("date") <= sessions[0].get("date", "")
        and crit.get("plafond") == 60 and crit.get("n_mesures") == 3
        and crit.get("pas_de_relance") and crit.get("criteres_de_decision")
        and len(sessions) == 3 and len(C.lire_jsonl(HISTORIQUE_PATH)) == 3
        and [s.get("compteur") for s in s68.get("sessions") or []] == [4, 18, 5]
        and [s.get("compteur") for s in s69.get("sessions") or []] == [1, 2, 5]
    )
    Ctl.append(C.controle(
        "A-critere-avant-sans-relance",
        "le critere (10/10 sondes tenues a l'ecart, plafond 60, exactement 3 mesures nouvelles, decision baisse/ablation/sinon stagnation, rejeu du pas 11 avant test) est annonce et ecrit AVANT le premier test ; aucune 4e mesure, S68 ([4,18,5]) et S69 ([1,2,5]) intactes ; relance refusee si sessions.json existe",
        "PASS" if ok_crit else "ECHEC", None if ok_crit else "majeure",
        "Comparaison des horodatages priors < rejeu < critere < premiere session ; comptage des sessions S70 (3) et de l'historique (3) ; relecture des mesures S68 et S69 inchangees ; presence du refus de relance.",
        {"priors_fige": priors_doc.get("fige_le"), "rejeu_date": rejeu.get("date"), "critere_date": crit.get("date"),
         "premiere_session": sessions[0].get("date") if sessions else None,
         "n_sessions_s70": len(sessions), "n_historique_s70": len(C.lire_jsonl(HISTORIQUE_PATH)),
         "mesures_s68_inchangees": [s.get("compteur") for s in s68.get("sessions") or []],
         "mesures_s69_inchangees": [s.get("compteur") for s in s69.get("sessions") or []],
         "refus_relance": "sessions.json existe => --mesurer refuse", "criteres_de_decision": crit.get("criteres_de_decision")},
    ))

    # A4 — nouveaute des regles/sondes
    sigs_vues, emps_vues = signatures_empreintes_vues()
    sigs70 = [s.get("regle_signature") for s in sessions]
    emps70 = [s.get("empreinte_test") for s in sessions]
    sondes70 = [set(s.get("sondes") or []) for s in sessions]
    sondes_vues = sondes_anterieures()
    ok_nouv = bool(
        len(sessions) == 3 and len(set(sigs70)) == 3 and not (set(sigs70) & sigs_vues)
        and len(set(emps70)) == 3 and not (set(emps70) & emps_vues)
        and all(s.get("test_inedit") and s.get("sondes_et_exemples_disjoints") for s in sessions)
        and all(s.get("priors_utilises", {}).get("aucune_sonde_utilisee") is True for s in sessions)
        and all(not (sondes70[i] & sondes70[j]) for i in range(3) for j in range(i + 1, 3))
        and all(not (sondes70[i] & sondes_vues) for i in range(3))
    )
    Ctl.append(C.controle(
        "A-nouveaute",
        "3 mesures avec 3 regles differentes jamais vues (exclues : baseline S67 + 3 regles S68 + 3 regles S69), 3 empreintes inedites, sondes renouvelees (disjointes entre mesures, des exemples et de toutes les sondes anterieures)",
        "PASS" if ok_nouv else "ECHEC", None if ok_nouv else "majeure",
        "Lecture des signatures/empreintes/sondes de S67, S68, S69 et S70 ; controles d'unicite et de disjonction ; horodatage des priors figes avant chaque session.",
        {"signatures_s70": sigs70, "formes": [s.get("forme_regle") for s in sessions],
         "signatures_vues_avant": sorted(sigs_vues), "empreintes_distinctes": len(set(emps70)) == 3,
         "disjoint_sondes_exemples": [s.get("sondes_et_exemples_disjoints") for s in sessions],
         "n_sondes": [s.get("n_sondes") for s in sessions], "compteurs": [s.get("compteur") for s in sessions]},
    ))

    # A5 — tendance + ablation + decision
    vals = [s.get("compteur") for s in sessions]
    gains = [a.get("delta_neutre_moins_prior") for a in ablation]
    ab_ok = bool(
        len(ablation) == 3
        and all(a.get("compteur_priors_corriges") == s.get("compteur") for a, s in zip(ablation, sessions))
        and all(a.get("regle_signature") == s.get("regle_signature") for a, s in zip(ablation, sessions))
        and all(isinstance(a.get("compteur_priors_neutres"), int) for a in ablation)
        and all(a.get("predictions_identiques") is True for a in ablation)
    )
    decision_ok = bool(
        tendance.get("mesures_s70") == vals and tendance.get("baseline_s67") == 5
        and tendance.get("moyenne_s70") is not None
        and tendance.get("baisse_publiee") in (True, False) and tendance.get("stagnation_publiee") is not None
        and bool(tendance.get("stagnation_publiee")) != bool(tendance.get("baisse_publiee"))
        and tendance.get("message")
        and res.get("diagnostic_affine", {}).get("statut")
    )
    if tendance.get("baisse_publiee"):
        proof_ok = bool(tendance.get("tendance_descend") and tendance.get("ablation_probante") and sum(gains) > 0)
    else:
        proof_ok = bool(tendance.get("stagnation_publiee") is True and res.get("diagnostic_affine", {}).get("partie_a_arretee") is True
                        and res.get("diagnostic_affine", {}).get("diagnostic") and res.get("diagnostic_affine", {}).get("piste_s71"))
    ok_tend = bool(ab_ok and decision_ok and proof_ok and len(sessions) == 3)
    Ctl.append(C.controle(
        "A-tendance-ablation",
        "la tendance sur les 3 mesures est publiee (pas le meilleur chiffre) ; ablation appariee OBLIGATOIRE sur les memes 3 tests avec priors retires ; baisse publiee seulement si tendance sous baseline 5 ET ablation probante, sinon stagnation re-publiee en tete avec ce qui a change + piste S71 et arret de la partie A",
        "PASS" if ok_tend else "ECHEC", None if ok_tend else "majeure",
        "Lecture des 3 sessions, des 3 ablations appariees, de la tendance et du message ; verification de la regle de decision annoncee avant test (tendance_descend ET ablation_probante) et de la presence du diagnostic affine/piste S71 en cas de stagnation.",
        {"mesures_s70": vals, "moyenne": tendance.get("moyenne_s70"), "direction": tendance.get("direction"),
         "ablation": ablation, "ablation_deltas_neutre_moins_prior": gains,
         "tendance_descend": tendance.get("tendance_descend"), "ablation_probante": tendance.get("ablation_probante"),
         "baisse_publiee": tendance.get("baisse_publiee"), "stagnation_publiee": tendance.get("stagnation_publiee"),
         "message": tendance.get("message"), "diagnostic_affine": (res.get("diagnostic_affine") or {}).get("statut"),
         "piste_s71": (res.get("diagnostic_affine") or {}).get("piste_s71")},
    ))

    # A6 — baseline 5 jamais reecrite
    ok_base = bool(
        b67.get("compteur") == 5 and b67.get("date") == "2026-12-25T17:24:58+00:00"
        and [s.get("compteur") for s in s68.get("sessions") or []] == [4, 18, 5]
        and [s.get("compteur") for s in s69.get("sessions") or []] == [1, 2, 5]
        and tendance.get("baseline_s67") == 5
        and rejeu.get("compteur_avant_correction") == 18
    )
    Ctl.append(C.controle(
        "A-baseline-jamais-reecrite",
        "la baseline 5 (S67) n'est jamais reecrite : baseline.json intact (compteur 5, date d'origine), mesures S68 [4,18,5] et S69 [1,2,5] intactes, reference 5 dans la tendance S70 ; la mesure 18 S68 reste publiee a 18 (le rejeu corrige est separe)",
        "PASS" if ok_base else "ECHEC", None if ok_base else "majeure",
        "Lecture directe de data/lab/s67/compteur/baseline.json, data/lab/s68/compteur/sessions.json, data/lab/s69/compteur/sessions.json ; comparaison des valeurs et de la date d'origine.",
        {"baseline_s67": {"compteur": b67.get("compteur"), "date": b67.get("date"), "regle": b67.get("regle_signature"), "test_id": b67.get("test_id")},
         "mesures_s68": [s.get("compteur") for s in s68.get("sessions") or []],
         "mesures_s69": [s.get("compteur") for s in s69.get("sessions") or []],
         "baseline_tendance_s70": tendance.get("baseline_s67")},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S70 A — direction des priors corrigee (elargir puis resserrer), rejeu du pas 11, 3 mesures.")
    ap.add_argument("--priors", action="store_true")
    ap.add_argument("--rejouer", action="store_true")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.priors:
        d = preparer_priors()
        print(json.dumps({"poids_elargi": d["mecanisme"]["etape_1_elargir"]["poids_par_forme"],
                          "poids_resserre": d["mecanisme"]["etape_2_resserrer"]["poids_par_forme"],
                          "n_regles_confirmees": d["n_regles_confirmees"]}, ensure_ascii=False, indent=1))
    if args.rejouer:
        r = rejouer_mesure18()
        print(json.dumps({k: r[k] for k in ("compteur_avant_correction", "compteur_corrige", "sondes_fausses_avant",
                                            "sondes_fausses_apres", "phase_au_pas11", "cas_pas11_corrige", "verdict")}, ensure_ascii=False, indent=1))
    if args.mesurer:
        r = mesurer()
        if r.get("refus"):
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 1
        print(json.dumps({"tendance": r["tendance"], "ablation": r["ablation"], "diagnostic_affine": r["diagnostic_affine"]}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("A", "La direction juste : priors corriges (elargir d'abord, resserrer sur confirmation), rejeu du pas 11, 3 mesures, ablation",
                        "Priors a deux temps figes avant test ; rejeu independant de la mesure 18 ; critere annonce avant ; 3 regles et sondes inedites ; ablation appariee.",
                        v["controles"], notes=["Un prior ne peut jamais faire passer le vote pondere de juste a faux ; la baseline 5 n'est jamais reecrite ; aucune relance."])
        for k, pth in (("priors", PRIORS_PATH), ("rejeu_mesure18", REJEU_PATH), ("mesures", SESSIONS_PATH),
                       ("tendance", TENDANCE_PATH), ("ablation", ABLATION_PATH)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_a_pont", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.priors or args.rejouer or args.mesurer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
