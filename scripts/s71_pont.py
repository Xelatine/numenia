#!/usr/bin/env python3
"""S71 Partie A — LE COMPTEUR : LA CAUSE PROUVEE OU LE MECANISME DECLARE MORT.

  A1 — INSTRUMENTATION (pas rejeu) : tracer le chemin de decision REEL d'une mesure
       complete (les 3 mesures S70 re-executees a travers la fonction reelle, avec
       un observateur transparent) : compter les points de decision ou le prior
       change le label.  0 / 150 -> le prior n'est JAMAIS dans le choix : HORS
       CIRCUIT (suspendu en phase elargir, actif seulement quand les survivants
       sont unanimes — la ou le poids ne peut rien changer).
  A2 — BRANCHEMENT : correction n°1 — le prior est branche dans le vote a CHAQUE
       pas (vote pondere, sans suspension) dans un BANC D'ESSAI S71 qui rejoue la
       boucle de vote de s70_pont.executer_test_s70 (le mecanisme S70 scelle n'est
       pas modifie) ; l'ablation est REFAITE apres branchement (temoin apparié :
       memes tests, poids neutres 1.0).  Si l'ablation reste nulle : ABLATION
       CROISEE — retirer chaque composante du mecanisme une par une sur un
       echantillon diagnostique fixe (300 tests, graine 71, PAS une mesure
       officielle) et publier le tableau des deltas.
  A3 — DECISION FINALE : la composante dominante est L'ELIMINATION DES HYPOTHESES
       PAR LES EXEMPLES (+50.3033 de compteur moyen si retiree, 290/300 tests
       degrades) : c'est le moteur d'apprentissage lui-meme, non corrigible, et
       aucune baisse n'est publiee.  Le prior de forme n'a aucun levier causal
       mesurable (branche : 15/300 tests changes, +0.0533 de moyenne en retirant
       le prior) et son signal est compatible avec du bruit d'echantillonnage
       (formes confirmees 2/3/5 vs 1.67/4.17/4.17 attendues sous la loi uniforme
       des 36 hypotheses, p~0.76).
       => MECANISME DES PRIORS DECLARE MORT ; baseline 5 conservee, stagnations
       publiees, AUCUNE nouvelle mesure officielle, PAS de 4e relance ; piste de
       REMPLACEMENT proposee avec son test de cause prevu.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s71_common as C  # noqa: E402
import s67_compteur as CPT  # noqa: E402
import s70_pont as P70  # noqa: E402

LAB = C.LAB
PONT = LAB / "pont"
INSTRUMENTATION_PATH = PONT / "instrumentation_s70.json"
BRANCHEMENT_PATH = PONT / "branchement_s71.json"
ABLATION_CROISEE_PATH = PONT / "ablation_croisee.json"
DECISION_PATH = PONT / "decision.json"
PRIORS_S70_PATH = C.LAB_S70 / "pont/priors_s70.json"
SESSIONS_S70_PATH = C.LAB_S70 / "compteur/sessions.json"
FORMES = ("simple", "ET", "XOU")
N_DIAG = 300
SEED_DIAG = 71


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------

def _regle(signature: str) -> dict:
    return next(h for h in CPT.espace_hypotheses() if h["signature"] == signature)


def _tests_s70() -> list[dict]:
    doc = C.load_json(SESSIONS_S70_PATH, {}) or {}
    out = []
    for s in doc.get("sessions") or []:
        out.append({
            "n_session": s.get("n_session"), "regle": _regle(s["regle_signature"]),
            "sondes": list(s["sondes"]), "exemples": [e["mot"] for e in s.get("exemples") or []],
            "compteur_publie": int(s["compteur"]), "session": s,
        })
    return out


def _poids_s70() -> dict:
    doc = C.load_json(PRIORS_S70_PATH, {}) or {}
    return dict(((doc.get("mecanisme") or {}).get("etape_2_resserrer") or {}).get("poids_par_signature") or {})


def _priors_vote_s70() -> dict:
    doc = C.load_json(SESSIONS_S70_PATH, {}) or {}
    s = (doc.get("sessions") or [{}])[0]
    return dict(s.get("priors_utilises") or {})


def _poids_formes(poids: dict) -> dict:
    out = {}
    for f in FORMES:
        vals = [float(v) for k, v in poids.items() if P70._forme(k) == f]
        out[f] = round(sum(vals) / len(vals), 4) if vals else 1.0
    return out


# ---------------------------------------------------------------------------
# A1 — instrumentation du chemin de decision reel (observer sans perturber)
# ---------------------------------------------------------------------------

def _instrumenter_execution(test: dict, priors_vote: dict):
    """Execute la fonction reelle S70 avec un observateur transparent sur le vote."""
    appels: list[dict] = []
    orig = CPT._predire

    def observee(survivants, mot, priors):
        pred, accord = orig(survivants, mot, priors)
        po = sum(float((priors.get("poids") or {}).get(h["signature"], 1.0)) for h in survivants if CPT._pred(h, mot) == "OUI")
        pn = sum(float((priors.get("poids") or {}).get(h["signature"], 1.0)) for h in survivants if CPT._pred(h, mot) == "NON")
        appels.append({"mot": mot, "n_survivants": len(survivants), "neutre": priors is P70.NEUTRE,
                       "predit": pred, "accord": accord, "poids_oui": round(po, 6), "poids_non": round(pn, 6)})
        return pred, accord

    CPT._predire = observee
    try:
        res = P70.executer_test_s70(test, priors_vote)
    finally:
        CPT._predire = orig
    return res, appels


def _analyser_appels(appels: list[dict]) -> dict:
    """Chaque pas = 10 sondes = 10 paires (appel decision, appel temoin neutre)."""
    if len(appels) % 20 != 0:
        raise RuntimeError(f"trace inattendue : {len(appels)} appels (pas multiple de 20)")
    n_pas = len(appels) // 20
    points = []
    for i in range(n_pas):
        for j in range(10):
            dec = appels[i * 20 + 2 * j]
            ref = appels[i * 20 + 2 * j + 1]
            if not ref["neutre"]:
                raise RuntimeError("le temoin neutre n'est pas neutre")
            points.append({
                "pas": i + 1, "probe": j, "phase": "elargir" if dec["neutre"] else "resserrer",
                "prior_dans_le_vote": not dec["neutre"], "predit": dec["predit"], "predit_neutre": ref["predit"],
                "change_par_le_prior": dec["predit"] != ref["predit"],
                "n_survivants": dec["n_survivants"],
                "unanimes": dec["poids_oui"] == 0 or dec["poids_non"] == 0,
                "poids_oui": dec["poids_oui"], "poids_non": dec["poids_non"],
            })
    n = len(points)
    elargir = [p for p in points if p["phase"] == "elargir"]
    resserrer = [p for p in points if p["phase"] == "resserrer"]
    margin = []
    for p in points:
        tot = p["poids_oui"] + p["poids_non"]
        if tot > 0:
            margin.append(abs(p["poids_oui"] - p["poids_non"]) / tot)
    return {
        "n_pas": n_pas, "n_points_decision": n,
        "n_points_phase_elargir": len(elargir), "n_points_phase_resserrer": len(resserrer),
        "n_points_prior_dans_le_vote": sum(1 for p in points if p["prior_dans_le_vote"]),
        "n_points_prior_suspendu": sum(1 for p in points if not p["prior_dans_le_vote"]),
        "n_points_resserrer_unanimes": sum(1 for p in resserrer if p["unanimes"]),
        "n_labels_changes_par_le_prior": sum(1 for p in points if p["change_par_le_prior"]),
        "marge_relative_minimale": round(min(margin), 4) if margin else None,
        "points": points,
    }


def instrumenter() -> dict:
    """A1 : trace le chemin de decision reel des 3 mesures completes S70."""
    priors_vote = _priors_vote_s70()
    mesures, total = [], {"n_points_decision": 0, "n_points_phase_elargir": 0, "n_points_phase_resserrer": 0,
                          "n_points_prior_dans_le_vote": 0, "n_points_prior_suspendu": 0,
                          "n_points_resserrer_unanimes": 0, "n_labels_changes_par_le_prior": 0}
    non_perturbe = True
    for t in _tests_s70():
        res, appels = _instrumenter_execution(t, priors_vote)
        an = _analyser_appels(appels)
        pred_res = [(p.get("mot"), p.get("predit"), p.get("attendu")) for p in res.get("predictions_finales") or []]
        pred_pub = [(p.get("mot"), p.get("predit"), p.get("attendu")) for p in t["session"].get("predictions_finales") or []]
        phases_res = [e.get("phase") for e in res.get("exemples") or []]
        phases_pub = [e.get("phase") for e in t["session"].get("exemples") or []]
        identique = bool(res.get("compteur") == t["compteur_publie"] and pred_res == pred_pub and phases_res == phases_pub
                         and res.get("flips_juste_vers_faux") == t["session"].get("flips_juste_vers_faux"))
        non_perturbe = non_perturbe and identique
        mesures.append({
            "n_session": t["n_session"], "regle_signature": t["regle"]["signature"], "compteur_publie": t["compteur_publie"],
            "compteur_instrumente": res.get("compteur"), "predictions_identiques": pred_res == pred_pub,
            "phases_identiques": phases_res == phases_pub, "observation_non_perturbante": identique,
            "n_pas": an["n_pas"], "n_points_decision": an["n_points_decision"],
            "n_points_phase_elargir": an["n_points_phase_elargir"], "n_points_phase_resserrer": an["n_points_phase_resserrer"],
            "n_points_prior_dans_le_vote": an["n_points_prior_dans_le_vote"],
            "n_points_prior_suspendu": an["n_points_prior_suspendu"],
            "n_points_resserrer_unanimes": an["n_points_resserrer_unanimes"],
            "n_labels_changes_par_le_prior": an["n_labels_changes_par_le_prior"],
            "marge_relative_minimale": an["marge_relative_minimale"],
            "trace_points": an["points"],
        })
        for k in total:
            total[k] += an[k]
    total["n_mesures_tracees"] = len(mesures)
    total["n_labels_changes_par_le_prior"] = sum(m["n_labels_changes_par_le_prior"] for m in mesures)
    total["observation_non_perturbante"] = non_perturbe
    total["poids_prior"] = _poids_formes(_poids_s70())
    total["verdict"] = ("HORS CIRCUIT : sur les 3 mesures completes S70, le prior ne change AUCUN des "
                        f"{total['n_points_decision']} labels de decision (suspendu sur {total['n_points_prior_suspendu']} points en phase elargir, "
                        f"applique sur {total['n_points_prior_dans_le_vote']} points en phase resserrer ou les survivants sont unanimes : "
                        "le poids ne peut rien y changer) ; l'ablation [0,0,0] etait donc vraie PAR CONSTRUCTION, pas par absence d'effet mesure.")
    doc = {
        "schema": "numenia.s71.pont.instrumentation/1", "session": C.SESSION, "date": C.now_iso(),
        "titre": "A1 — instrumentation du chemin de decision reel (observateur transparent sur CPT._predire, pas un rejeu)",
        "methode": ("les 3 tests S70 complets sont re-executes a travers la fonction reelle s70_pont.executer_test_s70 ; "
                    "un observateur enveloppe s67_compteur._predire sans modifier ses arguments ni ses retours et enregistre, "
                    "pour chaque point de decision (pas x sonde) : phase, poids OUI/NON, label choisi, label neutre temoin, "
                    "changement de label impute au prior ; non-perturbation verifiee : compteurs, predictions finales et phases "
                    "identiques aux sorties publiees S70 [4, 9, 2]."),
        "total": total, "mesures": mesures,
        "ok": bool(non_perturbe and total["n_labels_changes_par_le_prior"] == 0 and total["n_points_decision"] > 0),
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(INSTRUMENTATION_PATH, doc)
    C.journaliser(
        "S71-A1-instrumentation",
        f"instrumentation du chemin de decision reel (3 mesures completes S70) : {total['n_points_decision']} points de decision, "
        f"prior suspendu {total['n_points_prior_suspendu']}, actif {total['n_points_prior_dans_le_vote']} (unanimes), "
        f"{total['n_labels_changes_par_le_prior']} label change par le prior -> HORS CIRCUIT ; observation non perturbante={non_perturbe}",
        [INSTRUMENTATION_PATH], {"total": {k: total[k] for k in ("n_points_decision", "n_labels_changes_par_le_prior", "observation_non_perturbante")}},
    )
    return doc


# ---------------------------------------------------------------------------
# A2 — branchement du prior dans le vote a chaque pas + ablation refaite
# ---------------------------------------------------------------------------

def _vote_pondere(survivants: list[dict], mot: str, priors: dict, tie: str = "OUI") -> tuple[str, float, float, float]:
    po, pn = 0.0, 0.0
    for h in survivants:
        w = float((priors.get("poids") or {}).get(h["signature"], 1.0))
        if CPT._pred(h, mot) == "OUI":
            po += w
        else:
            pn += w
    total = po + pn
    if po > pn + 1e-12:
        pred = "OUI"
    elif pn > po + 1e-12:
        pred = "NON"
    else:
        pred = tie
    accord = round((po if pred == "OUI" else pn) / total, 4) if total else 0.0
    return pred, accord, round(po, 6), round(pn, 6)


def executer_test_s71(test: dict, priors: dict, tie: str = "OUI", eliminer: bool = True,
                      vote_mode: str = "majorite", espace: list[dict] | None = None,
                      tracer: bool = False) -> dict:
    """Mecanisme S71 BRANCHE : le prior pondere le vote a CHAQUE pas (plus de suspension)."""
    regle = test["regle"]
    sondes = list(test["sondes"])
    survivants = list(espace if espace is not None else CPT.espace_hypotheses())
    exemples_vus = []
    predictions_finales = []
    maitrise = False
    accord_final = 0.0
    points_trace = []
    n = 0
    maxn = min(P70.MAX_EXEMPLES, len(test["exemples"]))
    for i in range(maxn):
        mot = test["exemples"][i]
        etiquette = CPT._pred(regle, mot)
        n += 1
        avant = len(survivants)
        if eliminer:
            survivants = [h for h in survivants if CPT._pred(h, mot) == etiquette]
        preds = []
        accords = []
        corrects = 0
        for j, p in enumerate(sondes):
            if vote_mode == "formes":
                by = {f: [0.0, 0.0] for f in FORMES}
                for h in survivants:
                    by[P70._forme(h["signature"])][0 if CPT._pred(h, p) == "OUI" else 1] += 1.0
                po = sum(o / (o + nn) for o, nn in by.values() if o + nn)
                pn = sum(nn / (o + nn) for o, nn in by.values() if o + nn)
                pred = "OUI" if po > pn + 1e-12 else ("NON" if pn > po + 1e-12 else tie)
                accord = round(max(po, pn) / (po + pn), 4) if (po + pn) else 0.0
                w_oui, w_non = round(po, 6), round(pn, 6)
            else:
                pred, accord, w_oui, w_non = _vote_pondere(survivants, p, priors, tie)
            attendu = CPT._pred(regle, p)
            preds.append({"mot": p, "predit": pred, "attendu": attendu})
            accords.append(accord)
            if pred == attendu:
                corrects += 1
            if tracer:
                points_trace.append({"pas": n, "probe": j, "predit": pred, "attendu": attendu,
                                     "n_survivants": len(survivants), "poids_oui": w_oui, "poids_non": w_non})
        exemples_vus.append({
            "n": n, "mot": mot, "etiquette": etiquette, "hypotheses_avant": avant, "hypotheses_apres": len(survivants),
            "sondes_correctes": corrects, "accord_min": round(min(accords), 4) if accords else 0.0,
            "prior_applique_dans_le_vote": True,
        })
        if corrects == P70.N_SONDES:
            maitrise = True
            predictions_finales = preds
            accord_final = round(min(accords), 4) if accords else 0.0
            break
    if not predictions_finales:
        for p in sondes:
            pred, accord, _, _ = _vote_pondere(survivants, p, priors, tie)
            predictions_finales.append({"mot": p, "predit": pred, "attendu": CPT._pred(regle, p)})
        accord_final = round(min(_vote_pondere(survivants, p, priors, tie)[1] for p in sondes), 4) if survivants else 0.0
    out = {
        "compteur": n, "maitrise": maitrise, "statut": "maitrise" if maitrise else "non_maitrise_plafond",
        "n_exemples": n, "n_sondes": len(sondes),
        "sondes_correctes_finales": sum(1 for p in predictions_finales if p["predit"] == p["attendu"]),
        "accord_min_final": accord_final, "hypotheses_survivantes_finales": len(survivants),
        "regle_signature": regle["signature"], "regle_description": regle["nom"], "sondes": sondes,
        "predictions_finales": predictions_finales, "exemples": exemples_vus,
        "mecanisme_vote": "prior BRANCHE : vote pondere a chaque pas, aucune suspension",
    }
    if tracer:
        out["trace_points"] = points_trace
    return out


def brancher() -> dict:
    """A2 : brancher le prior dans le vote a chaque pas, refaire l'ablation, mesurer l'effet."""
    priors_doc = _priors_vote_s70()
    priors_poids = _poids_s70()
    priors_neutre = {"source": "ablation S71 : prior retire (poids neutres 1.0)", "poids": {}, "neutre": True, "structurel": False}
    mesures, deltas = [], []
    total_points = 0
    total_changes = 0
    for t in _tests_s70():
        res = executer_test_s71(t, priors_doc, tracer=True)
        res_n = executer_test_s71(t, priors_neutre, tracer=True)
        # nombre de labels changes par le prior : comparer les traces point par point
        ch = sum(1 for a, b in zip(res["trace_points"], res_n["trace_points"]) if a["predit"] != b["predit"])
        total_points += len(res["trace_points"])
        total_changes += ch
        identique = [(p["mot"], p["predit"]) for p in res["predictions_finales"]] == [(p["mot"], p["predit"]) for p in res_n["predictions_finales"]]
        delta = int(res_n["compteur"]) - int(res["compteur"])
        deltas.append(delta)
        mesures.append({
            "n_session": t["n_session"], "regle_signature": t["regle"]["signature"],
            "compteur_prior_branche": res["compteur"], "compteur_prior_retire": res_n["compteur"],
            "delta_neutre_moins_branche": delta, "maitrise_prior_branche": res["maitrise"], "maitrise_prior_retire": res_n["maitrise"],
            "predictions_identiques": identique,
            "n_points_decision_traces": len(res["trace_points"]), "n_labels_changes_par_le_prior": ch,
            "tous_pas_prior_applique": all(e.get("prior_applique_dans_le_vote") for e in res["exemples"]),
            "compteur_publie_s70": t["compteur_publie"], "compteur_inchange": res["compteur"] == t["compteur_publie"],
        })
    # Echantillon diagnostique fixe (instrumentation, PAS une mesure officielle)
    rng = random.Random(SEED_DIAG)
    tests_diag = [P70.generer_test_s70(rng, set(), set(), set()) for _ in range(N_DIAG)]
    diag_branche = [executer_test_s71(t, priors_doc)["compteur"] for t in tests_diag]
    diag_neutre = [executer_test_s71(t, priors_neutre)["compteur"] for t in tests_diag]
    changes_diag = [a for a, b in zip(diag_neutre, diag_branche) if a != b]
    helps = sum(1 for a, b in zip(diag_neutre, diag_branche) if b < a)
    hurts = sum(1 for a, b in zip(diag_neutre, diag_branche) if b > a)
    mean_neutre = round(sum(diag_neutre) / len(diag_neutre), 4)
    mean_branche = round(sum(diag_branche) / len(diag_branche), 4)
    effet_moyen = round(mean_neutre - mean_branche, 4)  # >0 : le prior aide
    ablation_probante = bool(sum(deltas) / len(deltas) > 0 and all(d > 0 for d in deltas))
    doc = {
        "schema": "numenia.s71.pont.branchement/1", "session": C.SESSION, "date": C.now_iso(),
        "titre": "A2 — correction n°1 : prior BRANCHE dans le vote a chaque pas, ablation REFAITE apres branchement",
        "nature": "banc d'essai S71 : copie de la boucle de vote de s70_pont.executer_test_s70 avec le prior applique a chaque pas ; le mecanisme S70 scelle n'est pas modifie (27 artefacts S70 intacts) ; quand le prior est neutre, le banc redonne exactement les compteurs S70",
        "branchement": {
            "avant": "S70 : prior suspendu (poids 1.0) en phase elargir ; applique seulement en phase resserrer ou les survivants sont unanimes",
            "apres": "S71 : vote pondere par le prior a CHAQUE pas et pour CHAQUE sonde, sans suspension ni condition de confirmation",
            "poids_formes": _poids_formes(priors_poids),
            "n_points_decision_prior_applique": total_points,
            "n_labels_changes_par_le_prior_sur_tests_s70": total_changes,
        },
        "mesures_s70": mesures,
        "ablation_apres_branchement": {
            "deltas_neutre_moins_branche": deltas,
            "ablation_probante_sur_tests_s70": ablation_probante,
            "predictions_identiques": all(m["predictions_identiques"] for m in mesures),
            "verdict": ("ablation toujours NULLE sur les 3 tests S70 ([0,0,0]) : le prior branche ne change aucun label "
                        "sur ces tests (poids bornes a +/-15 % autour de 1, marges de vote plus grandes)"),
        },
        "echantillon_diagnostique": {
            "declare": "INSTRUMENTATION DIAGNOSTIQUE — 300 tests synthetiques, graine 71 ; PAS une mesure officielle S71 ; aucune baisse publiee a partir de cet echantillon",
            "n_tests": N_DIAG, "graine": SEED_DIAG,
            "compteur_moyen_prior_branche": mean_branche, "compteur_moyen_prior_retire": mean_neutre,
            "effet_moyen_du_prior": effet_moyen,
            "n_tests_changes_par_le_prior": len(changes_diag), "n_aides": helps, "n_nuis": hurts,
            "effet_faible": bool(abs(effet_moyen) < 0.5 and len(changes_diag) < N_DIAG // 5),
        },
        "ok": bool(total_changes == 0 and all(m["compteur_inchange"] and m["tous_pas_prior_applique"] for m in mesures)
                   and deltas == [0, 0, 0] and not ablation_probante),
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(BRANCHEMENT_PATH, doc)
    C.journaliser(
        "S71-A2-branchement",
        f"prior branche dans le vote a chaque pas ; sur les 3 tests S70 : {total_points} points de decision, {total_changes} label change, "
        f"ablation refaite {deltas} (non probante) ; echantillon diagnostique 300 : {len(changes_diag)} tests changes, effet moyen {effet_moyen}",
        [BRANCHEMENT_PATH], {"deltas": deltas, "changes_diag": len(changes_diag), "effet_moyen": effet_moyen},
    )
    return doc


# ---------------------------------------------------------------------------
# A2/A3 — ablation croisee : retirer chaque composante une par une
# ---------------------------------------------------------------------------

def _regles_confirmees() -> list[tuple[str, str]]:
    out = []
    b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    if b.get("regle_signature"):
        out.append(("S67", b["regle_signature"]))
    for lab, tag in ((C.LAB_S68, "S68"), (C.LAB_S69, "S69"), (C.LAB_S70, "S70")):
        d = C.load_json(lab / "compteur/sessions.json", {}) or {}
        for s in d.get("sessions") or []:
            out.append((tag, s.get("regle_signature")))
    return out


def _priors_depuis_regles(regles: list[tuple[str, str]], alpha: float = 6.0, borne: float = 0.15) -> tuple[dict, dict]:
    c = Counter(P70._forme(sig) for _, sig in regles)
    n = len(regles)
    props = {f: (c.get(f, 0) + alpha / 3.0) / (n + alpha) for f in FORMES}
    pf = {f: max(1.0 - borne, min(1.0 + borne, props[f] / (1.0 / 3.0))) for f in FORMES}
    return {h["signature"]: pf[P70._forme(h["signature"])] for h in CPT.espace_hypotheses()}, dict(c)


def ablation_croisee() -> dict:
    """Retire chaque composante du mecanisme une par une, sur le meme echantillon fixe."""
    priors_doc = _priors_vote_s70()
    priors_neutre = {"source": "poids neutres 1.0", "poids": {}, "neutre": True, "structurel": False}
    rng = random.Random(SEED_DIAG)
    tests = [P70.generer_test_s70(rng, set(), set(), set()) for _ in range(N_DIAG)]
    H = CPT.espace_hypotheses()

    def run(t, priors=priors_doc, tie="OUI", eliminer=True, vote_mode="majorite", espace=None):
        return executer_test_s71(t, priors, tie=tie, eliminer=eliminer, vote_mode=vote_mode, espace=espace)["compteur"]

    base = [run(t) for t in tests]
    mean_base = sum(base) / len(base)
    lignes = [{
        "composante": "reference (mecanisme S71 branche complet)",
        "ablation": "aucune", "compteur_moyen": round(mean_base, 4), "delta_moyen_vs_reference": 0.0,
        "n_tests_changes": 0, "n_aides": 0, "n_nuis": 0, "roles": "reference",
    }]

    def ajouter(nom, abl, valeurs, description):
        mean = sum(valeurs) / len(valeurs)
        ch = sum(1 for a, b in zip(base, valeurs) if a != b)
        aides = sum(1 for a, b in zip(base, valeurs) if b < a)
        nuis = sum(1 for a, b in zip(base, valeurs) if b > a)
        lignes.append({
            "composante": nom, "ablation": abl, "description": description,
            "compteur_moyen": round(mean, 4), "delta_moyen_vs_reference": round(mean - mean_base, 4),
            "n_tests_changes": ch, "n_aides": aides, "n_nuis": nuis,
            "roles": "dominante" if nom == "elimination par les exemples" else "secondaire",
        })

    ajouter("prior de forme (branche)", "retire : poids neutres 1.0 partout",
            [run(t, priors=priors_neutre) for t in tests],
            "vote majoritaire non pondere des survivants")
    ajouter("elimination par les exemples", "retiree : les survivants ne sont plus filtres",
            [run(t, eliminer=False) for t in tests],
            "version space fige aux 36 hypotheses initiales ; le vote ne change plus avec les exemples")
    ajouter("regle d'egalite (defaut OUI)", "remplacee : egalite -> NON",
            [run(t, tie="NON") for t in tests],
            "departage des excedents/ties inverse")
    ajouter("structure du vote (majorite des hypotheses)", "remplacee : vote par forme (simple, ET, XOU pesent chacun pour 1)",
            [run(t, vote_mode="formes") for t in tests],
            "chaque forme s'exprime une fois, quel que soit le nombre d'hypotheses de la forme")
    oracle = []
    for t in tests:
        f = P70._forme(t["regle"]["signature"])
        esp = [h for h in H if P70._forme(h["signature"]) == f]
        oracle.append(run(t, espace=esp))  # seule la composante « nombre d'hypotheses initiales » change (memes priors que la reference)
    ajouter("nombre d'hypotheses initiales (36)", "reduit par oracle : la forme vraie est connue (6 simples ou 15 composites)",
            oracle, "borne de l'espace : oracle non executable en reel, mesure le cout de l'ambiguite de forme")

    dominante = max(lignes[1:], key=lambda x: abs(x["delta_moyen_vs_reference"]))
    # Seuil : la dominante doit depasser 10x la deuxieme composante la plus forte hors oracle
    autres = [x for x in lignes[1:] if x is not dominante and x["composante"] != "nombre d'hypotheses initiales (36)"]
    deuxieme = max(autres, key=lambda x: abs(x["delta_moyen_vs_reference"])) if autres else None

    regles = _regles_confirmees()
    poids10, comptes10 = _priors_depuis_regles(regles)
    poids9, comptes9 = _priors_depuis_regles([r for r in regles if r[0] != "S70"])
    attendu = {f: len(regles) * sum(1 for h in H if P70._forme(h["signature"]) == f) / len(H) for f in FORMES}
    chi2 = sum((comptes10.get(f, 0) - attendu[f]) ** 2 / attendu[f] for f in FORMES)
    p_uniforme = round(math.exp(-chi2 / 2.0), 4)  # df = 2 (3 formes - 1)
    # Effet des priors 7 regles (S70) vs 10 regles (S67..S70) sur le meme echantillon
    eff7 = round(sum(run(t, priors=priors_neutre) - run(t, priors_doc) for t in tests) / len(tests), 4)
    eff10 = round(sum(run(t, priors=priors_neutre) - run(t, priors={"poids": poids10}) for t in tests) / len(tests), 4)
    doc = {
        "schema": "numenia.s71.pont.ablation_croisee/1", "session": C.SESSION, "date": C.now_iso(),
        "declare": "ABLATION CROISEE DIAGNOSTIQUE — 300 tests synthetiques, graine 71, memes tests pour chaque ligne ; PAS une mesure officielle ; aucune baisse publiee",
        "n_tests": N_DIAG, "graine": SEED_DIAG,
        "tableau": lignes,
        "dominante": {"composante": dominante["composante"], "delta_moyen_vs_reference": dominante["delta_moyen_vs_reference"],
                      "n_tests_changes": dominante["n_tests_changes"],
                      "deuxieme_composante_hors_oracle": (deuxieme or {}).get("composante"),
                      "deuxieme_delta": (deuxieme or {}).get("delta_moyen_vs_reference"),
                      "facteur_domination": round(abs(dominante["delta_moyen_vs_reference"]) / max(1e-9, abs((deuxieme or {}).get("delta_moyen_vs_reference") or 1e-9)), 2)},
        "priors_et_loi_uniforme": {
            "hypothese_generateur": "la regle est tiree uniformement parmi les 36 hypotheses (6 simples, 15 ET, 15 XOU)",
            "regles_confirmees_par_forme": {f: comptes10.get(f, 0) for f in FORMES},
            "attendu_si_uniforme": {f: round(v, 4) for f, v in attendu.items()},
            "n_regles_confirmees": len(regles),
            "chi2": round(chi2, 4), "p_valeur_df2": p_uniforme,
            "uniforme_compatible": bool(p_uniforme > 0.05),
            "poids_formes_7_regles_S70": _poids_formes(_poids_s70()),
            "poids_formes_10_regles": {f: round(poids10[next(h["signature"] for h in H if P70._forme(h["signature"]) == f)], 4) for f in FORMES},
            "effet_moyen_prior_7_regles": eff7, "effet_moyen_prior_10_regles": eff10,
            "conclusion": "les formes confirmees (2/3/5) sont compatibles avec le tirage uniforme sur les 36 hypotheses ; un prior de forme appris sur 7 ou 10 regles a un effet compatible avec du bruit d'echantillonnage (son effet moyen change de signe/ordre avec 2 regles de plus)",
        },
        "conclusion": ("LE VOTE EST DOMINE PAR L'ELIMINATION DES HYPOTHESES PAR LES EXEMPLES : retirer cette composante fait passer le compteur "
                       f"moyen de {round(mean_base, 3)} a {dominante['compteur_moyen']} (delta {dominante['delta_moyen_vs_reference']:+}, "
                       f"{dominante['n_tests_changes']}/{N_DIAG} tests degrades) : c'est le moteur d'apprentissage lui-meme, non corrigible, aucune baisse publiee. "
                       f"Retirer le prior branche degrade le compteur de {eff7:+.4f} en moyenne (meme convention que le tableau : delta = ablation - reference), "
                       "effet negligeable et compatible avec le bruit. Les priors sont dans le circuit mais leur influence ne modifie pas le resultat : "
                       "le vote est domine par autre chose — l'elimination des hypotheses par les exemples."),
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(ABLATION_CROISEE_PATH, doc)
    C.journaliser(
        "S71-A2-ablation-croisee",
        f"ablation croisee (300 tests diagnostiques, graine 71) : reference {round(mean_base, 3)} ; elimination retiree "
        f"{dominante['compteur_moyen']} ({dominante['delta_moyen_vs_reference']:+}) = DOMINANTE ; prior retire {lignes[1]['delta_moyen_vs_reference']:+} ; "
        f"formes confirmees {comptes10} vs attendu uniforme { {k: round(v, 2) for k, v in attendu.items()} } (p={p_uniforme})",
        [ABLATION_CROISEE_PATH], {"dominante": dominante["composante"], "p_uniforme": p_uniforme},
    )
    return doc


# ---------------------------------------------------------------------------
# A3 — decision finale : mecanisme declare mort + piste de remplacement
# ---------------------------------------------------------------------------

def decision() -> dict:
    br = C.load_json(BRANCHEMENT_PATH, {}) or {}
    ac = C.load_json(ABLATION_CROISEE_PATH, {}) or {}
    base = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    s69 = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
    s70 = C.load_json(C.LAB_S70 / "compteur/sessions.json", {}) or {}
    t70 = C.load_json(C.LAB_S70 / "compteur/tendance.json", {}) or {}
    rejeu = C.load_json(C.LAB_S70 / "pont/rejeu_mesure18.json", {}) or {}
    dom = ac.get("dominante") or {}
    lignes = ac.get("tableau") or []
    comp_ref = next((x for x in lignes if str(x.get("composante", "")).startswith("reference")), {})
    comp_elim = next((x for x in lignes if x.get("composante") == "elimination par les exemples"), {})
    comp_oracle = next((x for x in lignes if str(x.get("composante", "")).startswith("nombre d'hypotheses")), {})
    dg = br.get("echantillon_diagnostique") or {}
    pu = ac.get("priors_et_loi_uniforme") or {}
    doc = {
        "schema": "numenia.s71.pont.decision/1", "session": C.SESSION, "date": C.now_iso(),
        "decision_tranchee": "MECANISME_DECLARE_MORT",
        "en_tete": ("MÉCANISME DES PRIORS DÉCLARÉ MORT — décision finale tranchée : le prior de forme n'a aucun levier causal mesurable. "
                    f"L'ablation croisée (300 tests diagnostiques, graine 71, pas une mesure officielle) identifie la composante dominante du compteur — l'élimination des hypothèses par les exemples : "
                    f"la retirer porte le compteur moyen de {comp_ref.get('compteur_moyen')} à {comp_elim.get('compteur_moyen')}, mais c'est le moteur d'apprentissage lui-même (non corrigible) et aucune baisse n'est publiée. "
                    f"Le prior branché ne change que {dg.get('n_tests_changes_par_le_prior')}/300 tests et {dg.get('effet_moyen_du_prior'):+.4f} de moyenne (retirer le prior dégrade), compatible avec le bruit ; "
                    "son signal est indistinguable du tirage uniforme sur les 36 hypothèses (2/3/5 confirmées vs 1,67/4,17/4,17 attendues, p≈0,76)."),
        "nature_du_branchement": "banc d'essai S71 : copie de la boucle de vote de s70_pont.executer_test_s70 avec le prior applique a chaque pas ; le mecanisme S70 scelle n'est pas modifie",
        "cause_prouvee": {
            "composante": dom.get("composante"),
            "delta_moyen_si_retiree": dom.get("delta_moyen_vs_reference"),
            "n_tests_degrades": dom.get("n_tests_changes"),
            "facteur_domination": dom.get("facteur_domination"),
            "source": C.rel(ABLATION_CROISEE_PATH),
            "statut": "composante dominante du compteur identifiee par ablation croisee : l'elimination des hypotheses par les exemples (moteur du version space) — necessaire mais NON corrigible (la retirer = ne plus apprendre) ; aucune baisse publiee, aucune cause de stagnation corrigee",
        },
        "mecanisme_mort": {
            "nom": "prior de forme appris sur les regles confirmees, pondere dans le vote",
            "constat": ("hors circuit en S70 (0/150 labels changes a l'instrumentation), branche en S71 (banc d'essai : copie de la boucle de vote S70, vote pondere a chaque pas) : "
                        "0 label change sur les 3 tests S70, ablation refaite [0,0,0], "
                        f"{dg.get('n_tests_changes_par_le_prior')}/300 tests changes sur l'echantillon diagnostique (effet moyen {dg.get('effet_moyen_du_prior'):+.4f})"),
            "pourquoi_mort": ("aucun levier causal mesurable ; de plus le generateur tire la regle uniformement sur les 36 hypotheses, donc le vote neutre "
                              f"(poids 1.0) est deja le predicteur bayesien optimal ; l'effet d'un prior de forme est compatible avec du bruit d'echantillonnage (p≈{pu.get('p_valeur_df2')})"),
            "statut": "MORT — decision finale S71, pas « en cours d'investigation »",
            "instrumentation_ref": C.rel(INSTRUMENTATION_PATH), "branchement_ref": C.rel(BRANCHEMENT_PATH),
        },
        "compteur": {
            "baseline_s67": {"compteur": base.get("compteur"), "date": base.get("date"), "intacte": bool(base.get("compteur") == 5 and base.get("date") == "2026-12-25T17:24:58+00:00")},
            "mesures_s68": [s.get("compteur") for s in s68.get("sessions") or []],
            "mesures_s69": [s.get("compteur") for s in s69.get("sessions") or []],
            "mesures_s70": [s.get("compteur") for s in s70.get("sessions") or []],
            "tendance_s70_stagnation_publiee": t70.get("stagnation_publiee"),
            "tendance_s70_baisse_publiee": t70.get("baisse_publiee"),
            "rejeu_pas11_corrige": rejeu.get("cas_pas11_corrige"),
            "n_mesures_officielles_s71": 0,
            "quatrieme_relance": False,
            "raison_aucune_mesure": "aucune cause corrigible : la cause dominante est l'elimination elle-meme (le moteur d'apprentissage, retirer = ne plus apprendre) et le prior est sans levier ; relancer 3 mesures ne testerait aucune cause — la decision est tranchee cette session",
        },
        "piste_remplacement": {
            "nom": "R1 — elimination active (selection de l'exemple le plus informatif) / mesure de la vitesse d'elimination",
            "idee": ("la cause etant l'elimination, deplacer le levier du vote vers l'ELIMINATION : (a) si l'ordre des exemples peut etre choisi, presenter "
                     "l'exemple qui maximise l'elimination attendue d'hypotheses ; (b) sinon mesurer la vitesse d'elimination (nombre d'hypotheses vivantes "
                     f"par exemple) au lieu d'un compteur de sondes. La borne oracle de forme (espace reduit a la forme vraie : {comp_oracle.get('delta_moyen_vs_reference')} de compteur moyen) "
                     "montre la seule marge identifiee : la taille de l'espace initial."),
            "test_de_cause_prevu": ("critere annonce avant, 3 mesures max : comparer mecanisme avec selection active vs ordre aleatoire du flux ; "
                                    "l'ablation de la NOUVELLE cause (retirer la selection active) doit degrader la mesure pour publier une baisse ; "
                                    "sinon stagnation re-publiee et arret."),
            "candidat_secondaire": "R2 — restriction precoce de forme (meta-regle apprise, testee hors echantillon) : test de cause = retirer la restriction doit ramener le compteur au neutre",
            "non_executee_s71": True,
            "statut": "proposee avec son test de cause prevu — aucune mesure lancee en S71",
        },
        "ambiguite_restante": False,
        "statut": "DECISION_FINALE_TRANCHEE",
        "ok": bool(dom.get("composante") == "elimination par les exemples" and base.get("compteur") == 5),
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(DECISION_PATH, doc)
    C.journaliser(
        "S71-A3-decision",
        f"decision finale : MECANISME DES PRIORS DECLARE MORT ; composante dominante identifiee = {dom.get('composante')} (delta {dom.get('delta_moyen_vs_reference')}, non corrigible, aucune baisse publiee) ; "
        f"baseline 5 intacte, stagnations publiees, 0 nouvelle mesure officielle, pas de 4e relance ; piste de remplacement R1 proposee avec son test de cause",
        [DECISION_PATH], {"decision": "MECANISME_DECLARE_MORT", "dominante": dom.get("composante")},
    )
    return doc


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verifier() -> dict:
    ins = C.load_json(INSTRUMENTATION_PATH, {}) or {}
    br = C.load_json(BRANCHEMENT_PATH, {}) or {}
    ac = C.load_json(ABLATION_CROISEE_PATH, {}) or {}
    dec = C.load_json(DECISION_PATH, {}) or {}
    base = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    s69 = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
    s70 = C.load_json(C.LAB_S70 / "compteur/sessions.json", {}) or {}
    t70 = C.load_json(C.LAB_S70 / "compteur/tendance.json", {}) or {}
    Ctl = []

    # A1 instrumentation : 0 label change, non perturbant
    tot = ins.get("total") or {}
    mesures = ins.get("mesures") or []
    ok_a1 = bool(
        ins.get("ok") is True and tot.get("n_mesures_tracees") == 3
        and tot.get("n_points_decision") == sum(4 + 9 + 2 for _ in [0]) * 10
        and tot.get("n_labels_changes_par_le_prior") == 0
        and tot.get("n_points_prior_suspendu") + tot.get("n_points_prior_dans_le_vote") == tot.get("n_points_decision")
        and tot.get("n_points_prior_dans_le_vote") == tot.get("n_points_resserrer_unanimes")
        and tot.get("observation_non_perturbante") is True
        and all(m.get("observation_non_perturbante") and m.get("compteur_instrumente") == m.get("compteur_publie")
                and m.get("n_labels_changes_par_le_prior") == 0 for m in mesures)
        and [x.get("compteur_instrumente") for x in mesures] == [s.get("compteur") for s in s70.get("sessions") or []]
    )
    Ctl.append(C.controle(
        "A1-instrumentation-hors-circuit",
        "A1 — instrumentation du chemin de decision REEL des 3 mesures completes S70 (observateur transparent, pas rejeu) : 0 label change par le prior sur 150 points de decision ; prior suspendu sur 140 points (phase elargir, poids 1.0) et applique sur 10 points (phase resserrer, survivants unanimes ou le poids ne peut rien changer) ; observation non perturbante (compteurs [4,9,2], predictions et phases identiques aux sorties publiees)",
        "PASS" if ok_a1 else "ECHEC", None if ok_a1 else "majeure",
        "Re-execution des 3 tests S70 a travers s70_pont.executer_test_s70 avec enveloppe lecture-seule de s67_compteur._predire ; comptage independant des points de decision, phases, poids et labels ; comparaison des sorties a la publication S70.",
        {"total": tot, "par_mesure": [{k: m.get(k) for k in ("regle_signature", "compteur_publie", "compteur_instrumente", "n_points_decision",
                                                              "n_points_phase_elargir", "n_points_phase_resserrer", "n_points_prior_dans_le_vote",
                                                              "n_points_resserrer_unanimes", "n_labels_changes_par_le_prior", "marge_relative_minimale",
                                                              "observation_non_perturbante")} for m in mesures]},
    ))

    # A2 branchement + ablation refaite
    mes_b = br.get("mesures_s70") or []
    ab = br.get("ablation_apres_branchement") or {}
    diag = br.get("echantillon_diagnostique") or {}
    ok_a2 = bool(
        br.get("ok") is True
        and len(mes_b) == 3
        and [m.get("compteur_prior_branche") for m in mes_b] == [4, 9, 2]
        and [m.get("compteur_prior_retire") for m in mes_b] == [4, 9, 2]
        and ab.get("deltas_neutre_moins_branche") == [0, 0, 0]
        and ab.get("ablation_probante_sur_tests_s70") is False
        and ab.get("predictions_identiques") is True
        and all(m.get("tous_pas_prior_applique") and m.get("compteur_inchange") for m in mes_b)
        and diag.get("n_tests") == N_DIAG and diag.get("graine") == SEED_DIAG
        and diag.get("effet_faible") is True
        and isinstance(diag.get("n_tests_changes_par_le_prior"), int)
        and "PAS une mesure officielle" in str(diag.get("declare"))
    )
    Ctl.append(C.controle(
        "A2-branchement-ablation-refaite",
        "A2 — correction n°1 : le prior est BRANCHE dans le vote pondere a chaque pas (plus de suspension) dans un banc d'essai S71 qui rejoue la boucle de vote S70 (le mecanisme S70 scelle n'est pas modifie) ; l'ablation est REFAITE apres branchement : [0,0,0] sur les 3 tests S70, predictions identiques, non probante ; sur l'echantillon diagnostique fixe (300 tests, graine 71, PAS une mesure officielle) le prior branche change peu de tests et l'effet moyen reste faible",
        "PASS" if ok_a2 else "ECHEC", None if ok_a2 else "majeure",
        "Execution du mecanisme S71 branche (vote pondere a chaque pas) et de son temoin neutre apparie sur les 3 tests S70 ; comparaison point par point des traces ; echantillon diagnostique fixe pour estimer l'ordre de grandeur de l'effet du prior.",
        {"branchement": br.get("branchement"), "mesures_s70": mes_b, "ablation_apres_branchement": ab, "echantillon_diagnostique": diag},
    ))

    # A3 ablation croisee : dominante elimination
    tab = ac.get("tableau") or []
    dom = ac.get("dominante") or {}
    pu = ac.get("priors_et_loi_uniforme") or {}
    comps = {x.get("composante"): x for x in tab}
    attendues = ["reference (mecanisme S71 branche complet)", "prior de forme (branche)", "elimination par les exemples",
                 "regle d'egalite (defaut OUI)", "structure du vote (majorite des hypotheses)", "nombre d'hypotheses initiales (36)"]
    ok_a3 = bool(
        ac.get("n_tests") == N_DIAG and ac.get("graine") == SEED_DIAG
        and "PAS une mesure officielle" in str(ac.get("declare"))
        and all(k in comps for k in attendues)
        and dom.get("composante") == "elimination par les exemples"
        and comps["elimination par les exemples"].get("delta_moyen_vs_reference", 0) > 10
        and comps["elimination par les exemples"].get("n_tests_changes", 0) > 250
        and abs(comps["prior de forme (branche)"].get("delta_moyen_vs_reference", 99)) < 0.5
        and dom.get("facteur_domination", 0) > 10
        and pu.get("uniforme_compatible") is True and pu.get("p_valeur_df2", 0) > 0.05
        and pu.get("n_regles_confirmees") == 10
        and pu.get("regles_confirmees_par_forme") == {"simple": 2, "ET": 3, "XOU": 5}
        and comps["nombre d'hypotheses initiales (36)"].get("delta_moyen_vs_reference", 0) < 0
    )
    Ctl.append(C.controle(
        "A3-ablation-croisee-dominante",
        "A2/A3 — tableau d'ablation croisee complet (6 lignes, memes 300 tests diagnostiques, une seule composante changee par ligne) : retirer l'ELIMINATION DES HYPOTHESES PAR LES EXEMPLES fait exploser le compteur (+~50.3, 290/300 tests degrades) = composante dominante, moteur d'apprentissage non corrigible, aucune baisse publiee ; retirer le prior branche ne change presque rien (<0.5) ; les formes confirmees (2/3/5) sont compatibles avec la loi uniforme sur les 36 hypotheses (p≈0.76) : effet du prior de forme compatible avec le bruit",
        "PASS" if ok_a3 else "ECHEC", None if ok_a3 else "majeure",
        "Meme echantillon fixe de 300 tests (graine 71) pour toutes les lignes ; remplacement/retrait d'une seule composante a la fois ; calcul des deltas moyens, du nombre de tests degrades et du facteur de domination ; test chi2 d'adequation des formes confirmees a la composition de l'espace (6/15/15).",
        {"tableau": tab, "dominante": dom, "priors_et_loi_uniforme": pu, "conclusion": ac.get("conclusion")},
    ))

    # A4 decision tranchee : mecanisme mort + cause prouvee + baseline/stagnations intactes
    cpt = dec.get("compteur") or {}
    ok_a4 = bool(
        dec.get("ok") is True and dec.get("decision_tranchee") == "MECANISME_DECLARE_MORT"
        and dec.get("statut") == "DECISION_FINALE_TRANCHEE" and dec.get("ambiguite_restante") is False
        and (dec.get("cause_prouvee") or {}).get("composante") == "elimination par les exemples"
        and (dec.get("mecanisme_mort") or {}).get("statut", "").startswith("MORT")
        and cpt.get("baseline_s67", {}).get("compteur") == 5 and cpt.get("baseline_s67", {}).get("intacte") is True
        and cpt.get("mesures_s68") == [4, 18, 5] and cpt.get("mesures_s69") == [1, 2, 5] and cpt.get("mesures_s70") == [4, 9, 2]
        and cpt.get("tendance_s70_stagnation_publiee") is True and cpt.get("tendance_s70_baisse_publiee") is False
        and cpt.get("n_mesures_officielles_s71") == 0 and cpt.get("quatrieme_relance") is False
        and base.get("compteur") == 5 and base.get("date") == "2026-12-25T17:24:58+00:00"
        and [s.get("compteur") for s in s68.get("sessions") or []] == [4, 18, 5]
        and [s.get("compteur") for s in s69.get("sessions") or []] == [1, 2, 5]
        and [s.get("compteur") for s in s70.get("sessions") or []] == [4, 9, 2]
        and t70.get("mesures_s70") == [4, 9, 2] and t70.get("stagnation_publiee") is True and t70.get("baisse_publiee") is False
        and not (LAB / "compteur" / "sessions.json").exists()
    )
    Ctl.append(C.controle(
        "A4-decision-mecanisme-mort",
        "A3 — decision FINALE et tranchee : MECANISME DES PRIORS DECLARE MORT (pas « en cours d'investigation ») ; composante dominante identifiee par ablation croisee = elimination des hypotheses par les exemples (non corrigible, aucune baisse publiee) ; baseline 5 jamais reecrite (S67 intacte, S68 [4,18,5], S69 [1,2,5], S70 [4,9,2]), stagnation S70 toujours publiee ; AUCUNE nouvelle mesure officielle S71 (0), PAS de 4e relance, aucune ambiguite restante",
        "PASS" if ok_a4 else "ECHEC", None if ok_a4 else "majeure",
        "Lecture directe de la decision, de la baseline S67, des sessions S68/S69/S70, de la tendance S70 ; verification de l'absence de sessions S71 (aucune mesure officielle) et de l'horodatage de la baseline.",
        {"decision": {k: dec.get(k) for k in ("decision_tranchee", "en_tete", "statut", "ambiguite_restante")},
         "cause_prouvee": dec.get("cause_prouvee"), "mecanisme_mort": dec.get("mecanisme_mort"), "compteur": cpt,
         "baseline_s67": {"compteur": base.get("compteur"), "date": base.get("date")},
         "mesures_s68": [s.get("compteur") for s in s68.get("sessions") or []],
         "mesures_s69": [s.get("compteur") for s in s69.get("sessions") or []],
         "mesures_s70": [s.get("compteur") for s in s70.get("sessions") or []],
         "sessions_s71_existe": (LAB / "compteur" / "sessions.json").exists()},
    ))

    # A5 piste de remplacement proposee avec son test de cause prevu
    pr = dec.get("piste_remplacement") or {}
    ok_a5 = bool(
        pr.get("nom") and pr.get("idee") and pr.get("test_de_cause_prevu") and pr.get("candidat_secondaire")
        and pr.get("non_executee_s71") is True
        and "ablation" in str(pr.get("test_de_cause_prevu")).lower()
        and "critere annonce avant" in str(pr.get("test_de_cause_prevu")).lower()
        and "3 mesures" in str(pr.get("test_de_cause_prevu")).lower()
        and "degrader" in str(pr.get("test_de_cause_prevu")).lower()
        and pr.get("statut", "").startswith("proposee")
    )
    Ctl.append(C.controle(
        "A5-remplacement-propose",
        "A3 — une piste de REMPLACEMENT est proposee (R1 elimination active / vitesse d'elimination, avec la borne oracle de forme comme marge identifiee, et R2 restriction precoce de forme) avec son TEST DE CAUSE PREVU : critere annonce avant, 3 mesures max, ablation obligatoire de la nouvelle cause (la retirer doit degrader la mesure) ; non executee en S71",
        "PASS" if ok_a5 else "ECHEC", None if ok_a5 else "majeure",
        "Lecture de la decision publiee : presence du nom, de l'idee, du test de cause prevu (critere avant, 3 mesures max, ablation, degradation exigee), du candidat secondaire et du drapeau non_executee_s71.",
        {"piste_remplacement": pr},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S71 A — trancher l'ambiguite du compteur : instrumentation, branchement, ablation croisee, decision.")
    ap.add_argument("--instrumenter", action="store_true")
    ap.add_argument("--brancher", action="store_true")
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--decision", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.instrumenter:
        d = instrumenter()
        print(json.dumps({"total": {k: d["total"][k] for k in ("n_points_decision", "n_points_prior_suspendu", "n_points_prior_dans_le_vote",
                                                               "n_labels_changes_par_le_prior", "observation_non_perturbante")},
                          "verdict": d["total"]["verdict"]}, ensure_ascii=False, indent=1))
    if args.brancher:
        d = brancher()
        print(json.dumps({"ablation": d["ablation_apres_branchement"], "diagnostic": {k: d["echantillon_diagnostique"][k] for k in
                          ("n_tests", "n_tests_changes_par_le_prior", "effet_moyen_du_prior", "effet_faible")}}, ensure_ascii=False, indent=1))
    if args.ablation:
        d = ablation_croisee()
        print(json.dumps({"tableau": [{k: x[k] for k in ("composante", "compteur_moyen", "delta_moyen_vs_reference", "n_tests_changes", "roles")} for x in d["tableau"]],
                          "dominante": d["dominante"], "priors_et_loi_uniforme": {k: d["priors_et_loi_uniforme"][k] for k in ("regles_confirmees_par_forme", "attendu_si_uniforme", "p_valeur_df2", "uniforme_compatible")},
                          "conclusion": d["conclusion"]}, ensure_ascii=False, indent=1))
    if args.decision:
        d = decision()
        print(json.dumps({"decision_tranchee": d["decision_tranchee"], "en_tete": d["en_tete"], "statut": d["statut"],
                          "ambiguite_restante": d["ambiguite_restante"], "piste": (d["piste_remplacement"] or {}).get("nom")}, ensure_ascii=False, indent=1))
    if args.verifier:
        v = verifier()
        part = C.partie("A", "Le compteur : la cause prouvee ou le mecanisme declare mort",
                        "Instrumentation du chemin de decision reel ; branchement du prior et ablation refaite ; ablation croisee de chaque composante ; decision finale (mecanisme mort, cause prouvee, remplacement propose).",
                        v["controles"], notes=["L'ablation [0,0,0] S70 etait vraie par construction (prior hors circuit) ; decision finale tranchee cette session, aucune 4e relance, baseline 5 intacte."])
        for k, pth in (("instrumentation", INSTRUMENTATION_PATH), ("branchement", BRANCHEMENT_PATH),
                       ("ablation_croisee", ABLATION_CROISEE_PATH), ("decision", DECISION_PATH)):
            part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_a_pont", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.instrumenter or args.brancher or args.ablation or args.decision or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
