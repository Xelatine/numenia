#!/usr/bin/env python3
"""S72 Partie A — R1 : LE TEST DE CAUSE AVANT LE MECANISME.

  A1 — PROTOCOLE FIGE AVANT TOUT : definition de R1, de l'ablation, du delta qui
       degrade la mesure, du seuil de significativite (p < 0.05, jamais p=0.75),
       de la regle de baisse ; publie (protocole_cause.json + .md) avant la
       premiere instrumentation et avant la premiere mesure.
  A2 — CHOIX DE R1 PAR ARGUMENT PUBLIE (pas par resultat) parmi 3 candidats :
       - reordonnancement de l'espace avant elimination : REJETE (ordre-invariant) ;
       - budget d'elimination gradue : REJETE (touche l'elimination, intouchable) ;
       - deduplication d'hypotheses equivalentes dans le vote : RETENU (meme
         elimination, seule l'agregation du vote change : une classe d'equivalence
         sur les 10 sondes = une voix).
       Banc d'essai S72 : copie de la boucle S70 scellee avec priors MORTS (poids
       neutres 1.0), R1 branchee ou retiree ; le mecanisme S70 n'est pas modifie.
  A3 — INSTRUMENTATION OBLIGATOIRE sur les 3 tests S70 complets (150 points de
       decision) : non-perturbation (R1 retiree redonne [4,9,2], predictions,
       phases) ; 0/150 labels changes => R1 DECORATIF, declare mort, AUCUNE mesure
       officielle.  Si R1 est dans le circuit : 3 mesures officielles inedites,
       critere annonce avant, ablation appariee, echantillon diagnostique
       pre-enregistre (300 tests, graine 72) pour le test de significativite.
       Baisse publiee seulement si tendance sous baseline 5 ET seuil d'ablation
       officiel atteint ET significativite diagnostique ET coherence de signe ;
       sinon stagnation republiee en tete, R1 declare mort comme les priors, et
       une seule piste R2 (budget d'elimination gradue) est nommee avec son
       protocole de cause, NON testee cette session.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import secrets
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402
import s67_compteur as CPT  # noqa: E402
import s70_pont as P70  # noqa: E402

LAB = C.LAB
PONT = LAB / "pont"
PROTOCOLE_PATH = PONT / "protocole_cause.json"
PROTOCOLE_MD = LAB / "protocole_cause.md"
INSTRUMENTATION_PATH = PONT / "instrumentation_r1.json"
CRITERE_PATH = PONT / "critere_mesures.json"
SESSIONS_PATH = PONT / "sessions_s72.json"
ABLATION_PATH = PONT / "ablation_s72.json"
DIAGNOSTIC_PATH = PONT / "diagnostic_r1.json"
DECISION_PATH = PONT / "decision.json"
R2_PATH = PONT / "r2_protocole.json"
SESSIONS_S70_PATH = C.LAB_S70 / "compteur/sessions.json"

N_MESURES = 3
BASELINE = 5
N_SONDES = 10
MAX_EXEMPLES = 60
N_DIAG = 300
SEED_DIAG = 72
N_PERM = 10000
SEED_PERM = 20261227
ALPHA = 0.05
SEUIL_DELTA_OFFICIEL = 1.0
N_DELTAS_POSITIFS_MIN = 2
SEUIL_DELTA_DIAG = 0.5

CANDIDATS = [
    {
        "candidat": "A — reordonnancement de l'espace d'hypotheses AVANT elimination",
        "decision": "rejete",
        "argument": ("L'elimination par les exemples est un filtre d'ensemble (ordre-invariant) et le vote majoritaire est une somme de poids "
                     "sur les survivants (ordre-invariant), avec egalite tranchee par une regle fixe (OUI). Reordonner l'espace avant "
                     "l'elimination ne peut donc changer aucun label : le candidat echoue par construction a la contrainte « influencer le vote ». "
                     "Rejete sur argument, sans essai."),
    },
    {
        "candidat": "B — budget d'elimination gradue",
        "decision": "rejete",
        "argument": ("Un budget d'elimination modifie la regle d'elimination elle-meme (les survivants ne sont plus ceux du filtre par les "
                     "exemples) : il touche la composante dominante declaree intouchable (S71 : elimination par les exemples, delta +50.3033). "
                     "Rejete sur contrainte, sans essai ; reporte comme piste R2 non testee en S72."),
    },
    {
        "candidat": "C — deduplication d'hypotheses equivalentes dans le vote (classe d'equivalence sur les sondes)",
        "decision": "retenu",
        "argument": ("L'elimination reste exactement inchangee (meme filtre, meme ensemble de survivants a chaque pas, verifie par trace). "
                     "Seule l'agregation du vote change : deux survivants equivalents sur les 10 sondes (meme profil de prediction sur toutes "
                     "les sondes) comptent pour une seule voix au lieu de compter chacun. Repond a un biais structurel reel du vote majoritaire : "
                     "les hypotheses composites correlees (ET/XOU partageant un composant) forment des grappes qui pesent plusieurs voix pour un "
                     "meme profil. Sur des survivants unanimes (phase resserrer), une seule classe existe : le vote est identique — R1 ne peut "
                     "pas renverser une confirmation unanime."),
    },
]

CONTRAT = [
    "1. Ce protocole est fige AVANT toute instrumentation et toute mesure ; son sha256 est reporte dans chaque artefact ulterieur ; toute modification posterieure est un echec publie.",
    "2. Instrumentation obligatoire : rejeu des 3 tests complets S70 (150 points de decision) dans le banc d'essai S72 avec priors morts (poids neutres 1.0). Verification de non-perturbation : R1 retiree (reference) redonne exactement les sorties S70 publiees (compteurs [4,9,2], predictions finales, phases).",
    "3. Porte d'abandon : si R1 ne change AUCUN des 150 labels de decision (0/150), R1 est DECORATIF, declare mort comme les priors, abandonne SANS aucune mesure officielle ; une seule piste R2 est nommee avec son protocole de cause, non testee.",
    "4. Si R1 change au moins 1 label sur 150 : exactement 3 mesures officielles (pas de 4e, pas de relance), regles jamais vues (exclues : baseline S67 + S68 + S69 + S70), sondes renouvelees et disjointes (entre mesures, des exemples et de toutes les sondes S67-S70), critere annonce et ecrit AVANT la premiere mesure : maitrise 10/10 sondes tenues a l'ecart, plafond 60, compteur = exemples necessaires.",
    "5. Ablation appariee sur les 3 tests officiels : R1 ON vs R1 OFF (vote majoritaire brut). Delta par test d_i = compteur_sans_R1 - compteur_avec_R1 (>0 : retirer R1 degrade). Les survivants et l'elimination sont identiques : seule la composante R1 change.",
    "6. Seuil de degradation publie (ablation officielle) : retirer R1 doit degrader le compteur moyen officiel d'au moins +1.0 exemple ET au moins 2 des 3 deltas d_i doivent etre > 0. En dessous : effet negligeable, aucune baisse.",
    "7. Seuil de significativite publie : echantillon diagnostique pre-enregistre de 300 tests synthetiques (generateur S70, graine 72, tirage independant ; PAS une mesure officielle), paires R1 ON / R1 OFF. Test de permutation sign-flip sur la moyenne des deltas apparies (H0 : moyenne = 0 ; H1 : moyenne > 0), 10 000 permutations, graine 20261227 ; seuil p < 0.05. Un p >= 0.05 n'est JAMAIS accepte comme effet (rappel : p = 0.75 n'est pas un effet). Seuil pratique complementaire : delta moyen diagnostique >= +0.5 exemple.",
    "8. Regle de baisse publiee : baisse publiee SEULEMENT si (a) tendance officielle descendante : moyenne des 3 mesures avec R1 < baseline 5 ET derniere < 5 ET derniere <= premiere ; ET (b) ablation officielle au-dessus du seuil (6) ; ET (c) significativite diagnostique (7 : p < 0.05 et delta moyen >= +0.5) ; ET (d) coherence de signe : delta moyen officiel > 0 et delta moyen diagnostique > 0.",
    "9. Sinon : stagnation re-publiee EN TETE, R1 declare mort comme les priors (meme honneur, meme tombe), aucune 4e mesure ; une seule piste R2 peut etre nommee avec son protocole de cause, mais PAS testee cette session (un mecanisme par session).",
    "10. La baseline 5 n'est jamais reecrite ; les mesures S68 [4,18,5], S69 [1,2,5], S70 [4,9,2] restent intactes ; 0 simulation.",
]

SEUILS = {
    "delta_officiel_moyen_min": SEUIL_DELTA_OFFICIEL,
    "n_deltas_positifs_min": N_DELTAS_POSITIFS_MIN,
    "delta_diagnostic_moyen_min": SEUIL_DELTA_DIAG,
    "alpha": ALPHA,
    "n_permutations": N_PERM,
    "graine_permutations": SEED_PERM,
    "n_diagnostic": N_DIAG,
    "graine_diagnostic": SEED_DIAG,
    "n_mesures_officielles_max": N_MESURES,
    "baseline": BASELINE,
    "plafond": MAX_EXEMPLES,
    "n_sondes": N_SONDES,
}


# ---------------------------------------------------------------------------#
# Outils
# ---------------------------------------------------------------------------#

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


def sondes_anterieures() -> set[str]:
    """Toutes les sondes deja vues S67, S68, S69, S70 (jamais reutilisees)."""
    vues: set[str] = set()
    b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    vues |= set(b.get("sondes") or [])
    for lab in (C.LAB_S68, C.LAB_S69, C.LAB_S70):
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
    for lab in (C.LAB_S68, C.LAB_S69, C.LAB_S70):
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


# ---------------------------------------------------------------------------#
# Banc d'essai S72 : boucle S70 scellee, priors MORTS (neutres 1.0), R1 ON/OFF
# ---------------------------------------------------------------------------#

def _votes_et_unites(survivants: list[dict], sondes: list[str], r1: bool) -> tuple[list[tuple[int, int]], int]:
    if r1:
        profils = []
        seen = set()
        for h in survivants:
            pr = tuple(CPT._pred(h, p) for p in sondes)
            if pr not in seen:
                seen.add(pr)
                profils.append(pr)
        n_unites = len(profils)
        votes = []
        for j in range(len(sondes)):
            oui = sum(1 for pr in profils if pr[j] == "OUI")
            votes.append((oui, n_unites - oui))
        return votes, n_unites
    votes = []
    for p in sondes:
        oui = sum(1 for h in survivants if CPT._pred(h, p) == "OUI")
        votes.append((oui, len(survivants) - oui))
    return votes, len(survivants)


def executer_test_s72(test: dict, r1: bool = False, tracer: bool = False) -> dict:
    """Boucle S70 (ELARGIR/RESSERRER) avec priors morts : elimination inchangee, vote R1 ON/OFF."""
    regle = test["regle"]
    sondes = list(test["sondes"])
    survivants = CPT.espace_hypotheses()
    exemples_vus = []
    predictions_finales = []
    maitrise = False
    accord_final = 0.0
    trace: list[dict] = []
    n = 0
    maxn = min(MAX_EXEMPLES, len(test["exemples"]))
    for i in range(maxn):
        mot = test["exemples"][i]
        etiquette = CPT._pred(regle, mot)
        n += 1
        avant = len(survivants)
        # ELIMINATION PAR LES EXEMPLES : identique avec ou sans R1 (R1 ne filtre rien).
        survivants = [h for h in survivants if CPT._pred(h, mot) == etiquette]
        phase = "resserrer" if P70._unanime(survivants, sondes) else "elargir"
        votes, unites = _votes_et_unites(survivants, sondes, r1)
        preds = []
        accords = []
        corrects = 0
        for j, p in enumerate(sondes):
            oui, non = votes[j]
            tot = oui + non
            pred = "OUI" if oui >= non else "NON"
            accord = round((oui if pred == "OUI" else non) / tot, 4) if tot else 0.0
            attendu = CPT._pred(regle, p)
            preds.append({"mot": p, "predit": pred, "attendu": attendu})
            accords.append(accord)
            if pred == attendu:
                corrects += 1
            if tracer:
                trace.append({
                    "pas": n, "probe": j, "phase": phase, "predit": pred, "attendu": attendu,
                    "n_survivants": len(survivants), "n_unites_vote": unites,
                    "poids_oui": oui, "poids_non": non,
                })
        exemples_vus.append({
            "n": n, "mot": mot, "etiquette": etiquette, "hypotheses_avant": avant,
            "hypotheses_apres": len(survivants), "phase": phase,
            "confirmation_unanime": phase == "resserrer",
            "sondes_correctes": corrects, "accord_min": round(min(accords), 4) if accords else 0.0,
        })
        if corrects == N_SONDES:
            maitrise = True
            predictions_finales = preds
            accord_final = round(min(accords), 4) if accords else 0.0
            break
    if not predictions_finales:
        votes, unites = _votes_et_unites(survivants, sondes, r1)
        accs = []
        for j, p in enumerate(sondes):
            oui, non = votes[j]
            tot = oui + non
            pred = "OUI" if oui >= non else "NON"
            acc = round((oui if pred == "OUI" else non) / tot, 4) if tot else 0.0
            predictions_finales.append({"mot": p, "predit": pred, "attendu": CPT._pred(regle, p)})
            accs.append(acc)
        accord_final = round(min(accs), 4) if accs else 0.0
    plafond_atteint = n >= MAX_EXEMPLES
    if maitrise:
        compteur = n
        statut = "maitrise"
    else:
        compteur = MAX_EXEMPLES
        statut = "non_maitrise_plafond" if plafond_atteint else "non_maitrise_exemples_epuises"
    out = {
        "compteur": compteur, "maitrise": maitrise, "statut": statut,
        "n_exemples": n, "n_exemples_disponibles": len(test["exemples"]), "n_sondes": len(sondes),
        "sondes_correctes_finales": sum(1 for p in predictions_finales if p["predit"] == p["attendu"]),
        "accord_min_final": accord_final, "hypotheses_survivantes_finales": len(survivants),
        "regle_signature": regle["signature"], "regle_description": regle["nom"],
        "empreinte_test": test.get("empreinte"), "sondes": sondes,
        "predictions_finales": predictions_finales, "exemples": exemples_vus,
        "n_pas_phase_elargir": sum(1 for e in exemples_vus if e["phase"] == "elargir"),
        "n_pas_phase_resserrer": sum(1 for e in exemples_vus if e["phase"] == "resserrer"),
        "mecanisme_vote": ("R1 : vote par classe d'equivalence sur les sondes (une classe = un profil de prediction unique)"
                           if r1 else "reference : vote majoritaire brut des survivants (chaque hypothese 1.0), egalite -> OUI"),
        "elimination_inchangee": True,
        "priors": "morts (poids neutres 1.0) : le mecanisme des priors S71 reste scelle et enterre",
    }
    if tracer:
        out["trace_points"] = trace
    return out


# ---------------------------------------------------------------------------#
# A1 — protocole fige avant tout
# ---------------------------------------------------------------------------#

def _md_protocole(doc: dict, sha: str) -> str:
    L = []
    A = L.append
    A("# Protocole de cause S72 — publié AVANT toute instrumentation et toute mesure (contrat)")
    A("")
    A(f"Session S72 · figé le `{doc.get('date')}` · sha256 du protocole JSON figé : `{sha}`")
    A("")
    A(f"**Question de cause** : {doc.get('question_de_cause')}")
    A("")
    A("## Mécanisme testé")
    A("")
    mt = doc.get("mecanisme_test") or {}
    A(f"- **Nom** : {mt.get('nom')}")
    A(f"- **Référence sans R1 (ablation)** : {mt.get('reference_sans_r1')}")
    A(f"- **R1 ON** : {mt.get('r1_on')}")
    A(f"- **Contrainte** : {mt.get('contrainte')}")
    A("")
    A("## Choix de conception (par argument publié, pas par résultat)")
    A("")
    for c in doc.get("candidats") or []:
        A(f"- **{c.get('candidat')}** → **{c.get('decision')}** : {c.get('argument')}")
    A("")
    A("## Contrat (figé, non modifiable après mesures)")
    A("")
    for x in doc.get("contrat") or []:
        A(f"- {x}")
    A("")
    A("## Seuils publiés")
    A("")
    for k, v in (doc.get("seuils") or {}).items():
        A(f"- `{k}` = `{v}`")
    A("")
    A(f"**Décision si échec** : `{doc.get('decision_si_echec')}` · **si succès** : `{doc.get('decision_si_succes')}`")
    A("")
    return "\n".join(L)


def protocole() -> dict:
    if PROTOCOLE_PATH.exists():
        d = C.load_json(PROTOCOLE_PATH, {}) or {}
        return {"ok": True, "deja_fige": True, "date": d.get("date"), "sha256": C.sha256_file(PROTOCOLE_PATH)}
    doc = {
        "schema": "numenia.s72.pont.protocole/1", "session": C.SESSION, "date": C.now_iso(),
        "titre": "Protocole de cause S72 — R1 (deduplication des hypotheses equivalentes dans le vote)",
        "publie_avant_toute_mesure": True, "fige": True,
        "question_de_cause": ("R1 (deduplication par classe d'equivalence dans le vote) est-il une cause de baisse du compteur "
                              "d'apprentissage, sans toucher a l'elimination par les exemples (composante dominante intouchable) ?"),
        "mecanisme_test": {
            "nom": "R1 — deduplication des hypotheses equivalentes dans le vote",
            "reference_sans_r1": ("mecanisme S70 scelle, priors morts (poids neutres 1.0), vote majoritaire brut des survivants "
                                  "(chaque hypothese pese 1.0, egalite -> OUI)"),
            "r1_on": ("meme boucle, meme elimination (filtre par les exemples inchange) ; a chaque point de decision les survivants "
                      "sont partitionnes en classes d'equivalence par leur profil de prediction sur les 10 sondes (identiques sur "
                      "les 10 sondes) ; chaque classe pese 1.0 ; majorite des classes, egalite -> OUI"),
            "contrainte": "R1 ne filtre aucune hypothese ; les survivants sont identiques avec et sans R1 a chaque pas (verifie par trace)",
        },
        "candidats": CANDIDATS,
        "contrat": CONTRAT,
        "seuils": SEUILS,
        "decision_si_echec": "R1_DECLARE_MORT",
        "decision_si_succes": "R1_CAUSE_PROUVEE_BAISSE_PUBLIEE",
        "r2_si_echec": "une seule piste R2 nommee avec son protocole de cause, non testee en S72",
        "baseline_jamais_reecrite": True,
        "n_sondes": N_SONDES, "plafond": MAX_EXEMPLES, "baseline": BASELINE,
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(PROTOCOLE_PATH, doc)
    sha = C.sha256_file(PROTOCOLE_PATH)
    PROTOCOLE_MD.write_text(_md_protocole(doc, sha), encoding="utf-8")
    C.journaliser(
        "S72-A1-protocole",
        f"protocole de cause R1 FIGE AVANT TOUTE MESURE (sha256 {sha[:16]}...) : R1 = deduplication par classe d'equivalence sur les sondes ; "
        f"ablation = retirer R1 (vote majoritaire brut) ; seuils publies : delta officiel moyen >= +{SEUIL_DELTA_OFFICIEL} et >= {N_DELTAS_POSITIFS_MIN}/3 "
        f"deltas > 0, significativite sign-flip p < {ALPHA} sur 300 tests diagnostiques graine {SEED_DIAG} ({N_PERM} permutations), "
        f"tendance sous baseline {BASELINE} ; porte d'abandon 0/150 labels = decoratif",
        [PROTOCOLE_PATH, PROTOCOLE_MD], {"sha256": sha, "seuils": SEUILS},
    )
    return {"ok": True, "deja_fige": False, "date": doc["date"], "sha256": sha}


# ---------------------------------------------------------------------------#
# A3 — instrumentation obligatoire (150 points) + porte d'abandon
# ---------------------------------------------------------------------------#

def instrumenter() -> dict:
    proto = C.load_json(PROTOCOLE_PATH, {}) or {}
    if not proto:
        raise RuntimeError("protocole absent : ecrire et figer le protocole AVANT l'instrumentation")
    proto_sha = C.sha256_file(PROTOCOLE_PATH)
    mesures = []
    n_non_maitrises_r1 = 0
    total = {
        "n_points_decision": 0, "n_labels_changes": 0,
        "n_points_elargir": 0, "n_points_resserrer": 0,
        "n_changements_elargir": 0, "n_changements_resserrer": 0,
        "n_points_survivants_identiques": 0,
    }
    non_perturbant = True
    survivants_identiques = True
    compteurs_ref = []
    for t in _tests_s70():
        ref = executer_test_s72(t, r1=False, tracer=True)
        r1 = executer_test_s72(t, r1=True, tracer=True)
        pub = t["session"]
        pred_ref = [(p["mot"], p["predit"], p["attendu"]) for p in ref["predictions_finales"]]
        pred_pub = [(p["mot"], p["predit"], p["attendu"]) for p in pub.get("predictions_finales") or []]
        phases_ref = [e["phase"] for e in ref["exemples"]]
        phases_pub = [e.get("phase") for e in pub.get("exemples") or []]
        ident = bool(ref["compteur"] == t["compteur_publie"] and pred_ref == pred_pub and phases_ref == phases_pub)
        non_perturbant = non_perturbant and ident
        compteurs_ref.append(ref["compteur"])
        if len(r1["trace_points"]) != len(ref["trace_points"]):
            raise RuntimeError("traces de longueur differente entre reference et R1")
        changements = []
        surv_ok = True
        for a, b in zip(ref["trace_points"], r1["trace_points"]):
            if a["n_survivants"] != b["n_survivants"] or a["pas"] != b["pas"] or a["probe"] != b["probe"]:
                surv_ok = False
            if a["predit"] != b["predit"]:
                changements.append({
                    "pas": a["pas"], "probe": a["probe"], "phase": a["phase"],
                    "attendu": a["attendu"], "predit_sans_r1": a["predit"], "predit_avec_r1": b["predit"],
                })
        survivants_identiques = survivants_identiques and surv_ok
        n_pts = len(ref["trace_points"])
        n_el = sum(1 for x in ref["trace_points"] if x["phase"] == "elargir")
        n_re = n_pts - n_el
        ch_el = sum(1 for x in changements if x["phase"] == "elargir")
        ch_re = len(changements) - ch_el
        if not r1["maitrise"]:
            n_non_maitrises_r1 += 1
        mesures.append({
            "n_session": t["n_session"], "regle_signature": t["regle"]["signature"],
            "compteur_publie_s70": t["compteur_publie"], "compteur_reference_sans_r1": ref["compteur"],
            "compteur_avec_r1": r1["compteur"],
            "delta_sans_r1_moins_avec_r1_sur_test_s70": int(ref["compteur"]) - int(r1["compteur"]),
            "maitrise_reference": ref["maitrise"], "maitrise_r1": r1["maitrise"],
            "n_exemples_executes_avec_r1": r1["n_exemples"], "statut_avec_r1": r1["statut"],
            "predictions_ref_identiques_s70": pred_ref == pred_pub,
            "phases_ref_identiques_s70": phases_ref == phases_pub,
            "observation_non_perturbante": ident,
            "n_pas": len(ref["exemples"]), "n_points_decision": n_pts,
            "n_points_phase_elargir": n_el, "n_points_phase_resserrer": n_re,
            "n_labels_changes": len(changements), "n_changements_elargir": ch_el,
            "n_changements_resserrer": ch_re,
            "survivants_identiques_a_chaque_pas": surv_ok,
            "n_survivants_moyen_sans_r1": round(sum(x["n_survivants"] for x in ref["trace_points"]) / max(1, n_pts), 4),
            "n_unites_vote_moyen_avec_r1": round(sum(x["n_unites_vote"] for x in r1["trace_points"]) / max(1, n_pts), 4),
            "trace_changements": changements[:80],
        })
        total["n_points_decision"] += n_pts
        total["n_labels_changes"] += len(changements)
        total["n_points_elargir"] += n_el
        total["n_points_resserrer"] += n_re
        total["n_changements_elargir"] += ch_el
        total["n_changements_resserrer"] += ch_re
        total["n_points_survivants_identiques"] += n_pts if surv_ok else 0
    total["n_mesures_tracees"] = len(mesures)
    total["n_tests_s70_non_maitrises_avec_r1"] = n_non_maitrises_r1
    total["compteurs_reference_sans_r1"] = compteurs_ref
    total["observation_non_perturbante"] = bool(non_perturbant)
    total["survivants_identiques_a_chaque_pas"] = bool(survivants_identiques)
    total["verdict"] = ("HORS CIRCUIT — DECORATIF (0/150 labels changes)" if total["n_labels_changes"] == 0
                        else f"DANS LE CIRCUIT ({total['n_labels_changes']}/{total['n_points_decision']} labels changes)")
    ok = bool(non_perturbant and survivants_identiques and total["n_points_decision"] == 150 and compteurs_ref == [4, 9, 2])
    doc = {
        "schema": "numenia.s72.pont.instrumentation/1", "session": C.SESSION, "date": C.now_iso(),
        "protocole_sha256": proto_sha, "protocole_date": proto.get("date"),
        "titre": "A3 — instrumentation R1 : 3 tests complets S70 rejoues dans le banc S72 (priors morts), 150 points de decision",
        "methode": ("les 3 tests S70 complets sont rejoues dans le banc d'essai S72 (copie de la boucle S70 scellee, priors morts poids 1.0) "
                    "avec R1 retiree (reference) puis R1 activee ; a chaque point de decision (pas x sonde) on compare le label, la phase, "
                    "le nombre de survivants (identique : R1 ne filtre rien) et le nombre d'unites de vote (hypotheses vs classes) ; "
                    "non-perturbation : la reference redonne les sorties S70 publiees [4, 9, 2], predictions finales et phases identiques."),
        "total": total, "mesures": mesures, "ok": ok,
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(INSTRUMENTATION_PATH, doc)
    C.journaliser(
        "S72-A3-instrumentation",
        f"instrumentation R1 sur les 3 tests S70 (150 points) : reference sans R1 = {compteurs_ref} identique S70={non_perturbant}, "
        f"survivants identiques a chaque pas={survivants_identiques}, labels changes par R1 = {total['n_labels_changes']}/{total['n_points_decision']} "
        f"(elargir {total['n_changements_elargir']}/{total['n_points_elargir']}, resserrer {total['n_changements_resserrer']}/{total['n_points_resserrer']}) "
        f"-> {total['verdict']}",
        [INSTRUMENTATION_PATH], {"n_labels_changes": total["n_labels_changes"], "verdict": total["verdict"], "compteurs_ref": compteurs_ref},
    )
    return doc


# ---------------------------------------------------------------------------#
# R2 (nommee seulement si R1 meurt, jamais testee en S72)
# ---------------------------------------------------------------------------#

def _ecrire_r2(proto_sha: str, raison: str) -> dict:
    doc = {
        "schema": "numenia.s72.pont.r2_protocole/1", "session": C.SESSION, "date": C.now_iso(),
        "nom": "R2 — budget d'elimination gradue",
        "statut": "NOMMEE avec son protocole de cause — NON TESTEE en S72 (un mecanisme par session)",
        "non_executee_s72": True,
        "raison_nomination": raison,
        "idee": ("une hypothese contradictoire n'est pas eliminee au premier exemple : elle consomme un budget d'erreurs pre-declare "
                 "(budget 1) et n'est eliminee qu'apres epuisement ; le vote utilise les hypotheses encore en vie (budget restant)."),
        "test_de_cause_prevu": {
            "question": "le budget d'elimination gradue est-il une cause de baisse du compteur ?",
            "ablation": "retirer le budget gradue (budget 0 = elimination dure actuelle) sur les memes tests apparies",
            "mesures": "exactement 3 mesures officielles inedites (regles/sondes jamais vues, critere annonce avant : 10/10 sondes tenues a l'ecart, plafond 60)",
            "seuil_degradation": "retirer le budget gradue doit degrader le compteur moyen officiel d'au moins +1.0 exemple et au moins 2/3 deltas > 0",
            "significativite": "test sign-flip apparie p < 0.05 sur echantillon diagnostique pre-enregistre de 300 tests (graine 73, PAS une mesure officielle) ; un p >= 0.05 n'est jamais un effet",
            "baisse_publiee": "tendance officielle sous baseline 5 ET ablation au-dessus du seuil ET significativite ET coherence de signe",
            "sinon": "stagnation republiee en tete, R2 declare mort comme les priors, arret",
        },
        "protocole_s72_sha256": proto_sha,
        "ok": True,
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(R2_PATH, doc)
    return doc


# ---------------------------------------------------------------------------#
# A3/A4 — issue : decoration (0/150) ou 3 mesures officielles + ablation
# ---------------------------------------------------------------------------#

def _compteur_reference_docs() -> dict:
    b67 = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
    s68 = C.load_json(C.LAB_S68 / "compteur/sessions.json", {}) or {}
    s69 = C.load_json(C.LAB_S69 / "compteur/sessions.json", {}) or {}
    s70 = C.load_json(C.LAB_S70 / "compteur/sessions.json", {}) or {}
    t70 = C.load_json(C.LAB_S70 / "compteur/tendance.json", {}) or {}
    dec71 = C.load_json(C.LAB_S71 / "pont/decision.json", {}) or {}
    return {
        "baseline_s67": {"compteur": b67.get("compteur"), "date": b67.get("date"),
                         "intacte": bool(b67.get("compteur") == BASELINE and b67.get("date") == "2026-12-25T17:24:58+00:00")},
        "mesures_s68": [s.get("compteur") for s in s68.get("sessions") or []],
        "mesures_s69": [s.get("compteur") for s in s69.get("sessions") or []],
        "mesures_s70": [s.get("compteur") for s in s70.get("sessions") or []],
        "tendance_s70_stagnation_publiee": t70.get("stagnation_publiee"),
        "tendance_s70_baisse_publiee": t70.get("baisse_publiee"),
        "decision_s71": {"decision_tranchee": dec71.get("decision_tranchee"), "statut": dec71.get("statut"),
                         "n_mesures_officielles_s71": (dec71.get("compteur") or {}).get("n_mesures_officielles_s71")},
    }


def decision_decorative(inst: dict, proto_sha: str) -> dict:
    tot = inst.get("total") or {}
    ref = _compteur_reference_docs()
    r2 = _ecrire_r2(proto_sha, "R1 declare mort decoratif (0/150 labels changes) : la piste suivante nommee est le budget d'elimination gradue")
    doc = {
        "schema": "numenia.s72.pont.decision/1", "session": C.SESSION, "date": C.now_iso(),
        "protocole_sha256": proto_sha,
        "decision_tranchee": "R1_DECLARE_MORT_DECORATIF",
        "statut": "DECISION_FINALE_TRANCHEE",
        "en_tete": ("R1 DÉCLARÉ MORT — DÉCORATIF : 0/150 labels changés. La déduplication des hypothèses équivalentes dans le vote "
                    "n'a aucun levier causal mesurable ; comme les priors S71, elle reçoit le même honneur et la même tombe. "
                    "Aucune mesure officielle n'est lancée. La baseline 5 et la stagnation S70 sont re-publiées en tête."),
        "r1_en_circuit": False, "r1_mort": True,
        "mort": {
            "nom": "R1 — deduplication d'hypotheses equivalentes dans le vote (classe d'equivalence sur les sondes)",
            "constat": (f"0/{tot.get('n_points_decision')} labels changes sur les 3 tests complets S70 (150 points) ; "
                        f"observation non perturbante={tot.get('observation_non_perturbante')} (compteurs {tot.get('compteurs_reference_sans_r1')} "
                        "identiques S70) ; survivants identiques a chaque pas : l'elimination par les exemples n'est pas touchee"),
            "pourquoi_mort": ("R1 est decoratif : elle ne modifie aucun label de decision sur le chemin reel de mesure. "
                              "Une composante qui ne change rien ne peut pas etre une cause de baisse."),
            "statut": "MORT — decision finale S72, pas « en cours d'investigation » ; meme tombe que les priors S71",
            "instrumentation_ref": "data/lab/s72/pont/instrumentation_r1.json",
        },
        "instrumentation": {"n_points_decision": tot.get("n_points_decision"), "n_labels_changes": tot.get("n_labels_changes"),
                            "verdict": tot.get("verdict"), "observation_non_perturbante": tot.get("observation_non_perturbante"),
                            "survivants_identiques_a_chaque_pas": tot.get("survivants_identiques_a_chaque_pas")},
        "compteur": {
            **ref,
            "n_mesures_officielles_s72": 0,
            "quatrieme_relance": False,
            "stagnation_publiee": True, "baisse_publiee": False,
            "raison_aucune_mesure": ("R1 est decoratif (0/150 labels changes) : la porte d'abandon du protocole A1 s'applique — "
                                     "abandon sans aucune mesure officielle"),
        },
        "r2": {"nom": r2.get("nom"), "non_executee_s72": True, "statut": r2.get("statut"),
               "protocole_ref": "data/lab/s72/pont/r2_protocole.json"},
        "baisse_publiee": False, "stagnation_publiee": True,
        "ok": True,
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(DECISION_PATH, doc)
    C.journaliser(
        "S72-A3-decision-decoratif",
        f"DECISION FINALE S72 : R1 DECLARE MORT DECORATIF (0/150 labels changes) ; 0 mesure officielle ; stagnation S70 re-publiee en tete, "
        f"baseline 5 intacte ; R2 (budget d'elimination gradue) nommee avec son protocole de cause, NON testee",
        [DECISION_PATH, R2_PATH], {"decision": doc["decision_tranchee"], "n_mesures_officielles_s72": 0},
    )
    return doc


def _annoncer_critere(proto: dict, proto_sha: str) -> dict:
    crit = {
        "schema": "numenia.s72.compteur.critere/1", "session": C.SESSION, "date": C.now_iso(),
        "annonce_avant_test": True, "protocole_sha256": proto_sha,
        "tache": CPT.CRITERE["tache"], "maitrise": CPT.CRITERE["maitrise"], "compteur": CPT.CRITERE["compteur"],
        "plafond": MAX_EXEMPLES, "n_sondes": N_SONDES, "en_cas_de_plafond": CPT.CRITERE["en_cas_de_plafond"],
        "n_mesures": N_MESURES,
        "nouveaute": ("3 regles differentes JAMAIS vues (exclues : baseline S67 + 3 regles S68 + 3 regles S69 + 3 regles S70), "
                      "empreintes inedites ; sondes renouvelees (disjointes entre mesures, disjointes des exemples et de toutes les sondes S67-S70)"),
        "mecanisme": ("R1 ON : vote par classe d'equivalence sur les 10 sondes apres elimination inchangee (chaque classe = 1.0, egalite -> OUI) ; "
                      "ablation R1 OFF : vote majoritaire brut des survivants (chaque hypothese = 1.0) ; priors morts dans les deux cas"),
        "ablation": "meme test rejoue avec R1 RETIREE (vote majoritaire brut) ; obligatoire pour toute baisse revendiquee",
        "seuils_publies": proto.get("seuils"),
        "criteres_de_decision": {
            "tendance_descend": "moyenne des 3 mesures avec R1 < baseline 5 ET derniere < 5 ET derniere <= premiere",
            "ablation_officielle_probante": "delta moyen (sans R1 - avec R1) >= +1.0 exemple ET au moins 2/3 deltas > 0",
            "significativite_diagnostique": "echantillon pre-enregistre 300 tests graine 72 : sign-flip p < 0.05 ET delta moyen >= +0.5",
            "coherence_de_signe": "delta moyen officiel > 0 ET delta moyen diagnostique > 0",
            "baisse_publiee": "tendance_descend ET ablation_officielle_probante ET significativite_diagnostique ET coherence_de_signe",
            "sinon": "stagnation re-publiee EN TETE, R1 declare mort comme les priors, R2 nommee non testee, aucune 4e mesure",
        },
        "baseline_reference": BASELINE, "baseline_jamais_reecrite": True,
        "pas_de_relance": "sessions_s72.json deja ecrit => refus de relancer (exactement 3 mesures officielles)",
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(CRITERE_PATH, crit)
    return crit


def _diagnostic(proto: dict, ecrire: bool = True) -> dict:
    s = proto.get("seuils") or {}
    n_diag = int(s.get("n_diagnostic", N_DIAG))
    seed = int(s.get("graine_diagnostic", SEED_DIAG))
    n_perm = int(s.get("n_permutations", N_PERM))
    seed_perm = int(s.get("graine_permutations", SEED_PERM))
    rng = random.Random(seed)
    tests = [P70.generer_test_s70(rng, set(), set(), set()) for _ in range(n_diag)]
    avec, sans = [], []
    for t in tests:
        avec.append(int(executer_test_s72(t, r1=True)["compteur"]))
        sans.append(int(executer_test_s72(t, r1=False)["compteur"]))
    deltas = [a - b for a, b in zip(sans, avec)]  # >0 : retirer R1 degrade
    n = len(deltas)
    mean = sum(deltas) / n if n else 0.0
    obs = sum(deltas)
    rngp = random.Random(seed_perm)
    ge = 0
    for _ in range(n_perm):
        tot = 0
        for d in deltas:
            if rngp.random() < 0.5:
                tot += d
            else:
                tot -= d
        if tot >= obs:
            ge += 1
    p = (ge + 1) / (n_perm + 1)
    sd = statistics.pstdev(deltas) if n > 1 else 0.0
    demi = 1.96 * sd / math.sqrt(n) if n else 0.0
    doc = {
        "schema": "numenia.s72.pont.diagnostic/1", "session": C.SESSION, "date": C.now_iso(),
        "protocole_sha256": C.sha256_file(PROTOCOLE_PATH),
        "declare": (f"INSTRUMENTATION DIAGNOSTIQUE PRE-ENREGISTREE — {n_diag} tests synthetiques, generateur S70, graine {seed} ; "
                    "PAS une mesure officielle ; sert uniquement au test de significativite du protocole (seuil 7) ; "
                    "aucune baisse n'est publiee a partir de cet echantillon"),
        "n_tests": n, "graine": seed,
        "compteur_moyen_avec_r1": round(sum(avec) / n, 4) if n else None,
        "compteur_moyen_sans_r1": round(sum(sans) / n, 4) if n else None,
        "delta_moyen_sans_r1_moins_avec_r1": round(mean, 4),
        "delta_somme": obs,
        "ecart_type_deltas": round(sd, 4),
        "ic95_approx": [round(mean - demi, 4), round(mean + demi, 4)],
        "n_tests_changes": sum(1 for d in deltas if d != 0),
        "n_aides": sum(1 for d in deltas if d > 0),
        "n_nuis": sum(1 for d in deltas if d < 0),
        "test_significativite": {
            "nom": "permutation sign-flip appariee, unilaterale H1 : moyenne des deltas > 0",
            "n_permutations": n_perm, "graine": seed_perm, "p_valeur": round(p, 6),
            "alpha": ALPHA, "significatif": bool(p < ALPHA),
            "seuil_pratique": SEUIL_DELTA_DIAG, "seuil_pratique_atteint": bool(mean >= SEUIL_DELTA_DIAG),
        },
        "ok": bool(n == n_diag),
    }
    if ecrire:
        PONT.mkdir(parents=True, exist_ok=True)
        C.write_json(DIAGNOSTIC_PATH, doc)
    return doc


def _tendance_s72(sessions: list[dict], ablation: list[dict], diag: dict, proto: dict) -> dict:
    s = proto.get("seuils") or {}
    vals = [int(x["compteur"]) for x in sessions]
    moy = round(sum(vals) / len(vals), 4) if vals else None
    deltas = [int(a["delta_sans_r1_moins_avec_r1"]) for a in ablation]
    moy_d = round(sum(deltas) / len(deltas), 4) if deltas else None
    n_pos = sum(1 for d in deltas if d > 0)
    seuil_off = float(s.get("delta_officiel_moyen_min", SEUIL_DELTA_OFFICIEL))
    n_pos_min = int(s.get("n_deltas_positifs_min", N_DELTAS_POSITIFS_MIN))
    seuil_diag = float(s.get("delta_diagnostic_moyen_min", SEUIL_DELTA_DIAG))
    alpha = float(s.get("alpha", ALPHA))
    diag_moy = float(diag.get("delta_moyen_sans_r1_moins_avec_r1", 0.0))
    diag_p = float((diag.get("test_significativite") or {}).get("p_valeur", 1.0))
    tendance_descend = bool(moy is not None and moy < BASELINE and vals[-1] < BASELINE and vals[-1] <= vals[0])
    ablation_probante = bool(moy_d is not None and moy_d >= seuil_off and n_pos >= n_pos_min)
    diag_significatif = bool(diag_p < alpha and diag_moy >= seuil_diag)
    coherence = bool(moy_d is not None and moy_d > 0 and diag_moy > 0)
    baisse = bool(tendance_descend and ablation_probante and diag_significatif and coherence)
    raisons = []
    if not tendance_descend:
        raisons.append(f"tendance {vals} (moyenne {moy}) non strictement sous la baseline {BASELINE} avec derniere < 5 et derniere <= premiere")
    if not ablation_probante:
        raisons.append(f"ablation officielle sous le seuil : delta moyen {moy_d} (seuil +{seuil_off}) avec {n_pos}/3 deltas > 0 (minimum {n_pos_min})")
    if not diag_significatif:
        raisons.append(f"significativite diagnostique non atteinte : p={diag_p} (seuil < {alpha}) et delta moyen diagnostique {diag_moy} (seuil +{seuil_diag})")
    if not coherence:
        raisons.append("coherence de signe non atteinte entre officiel et diagnostic")
    if baisse:
        message = (f"BAISSE PUBLIEE : tendance {vals} (moyenne {moy} < baseline {BASELINE}, derniere <= premiere) ; ablation officielle "
                   f"delta moyen {moy_d:+.4f} (seuil +{seuil_off}, {n_pos}/3 deltas > 0) ; significativite diagnostique p={diag_p} < {alpha} "
                   f"(delta moyen {diag_moy:+.4f}) : R1 est une cause prouvee de baisse.")
    else:
        message = ("STAGNATION REPUBLIEE EN TETE : " + " ; ".join(raisons) +
                   " — R1 est declare mort comme les priors (meme honneur, meme tombe) ; aucune 4e mesure, aucune relance ; "
                   "piste R2 nommee avec son protocole de cause, non testee cette session.")
    return {
        "schema": "numenia.s72.compteur.tendance/1", "session": C.SESSION, "date": C.now_iso(),
        "baseline_s67": BASELINE, "mesures_s72": vals, "moyenne_s72": moy,
        "delta_moyen_vs_baseline": round(moy - BASELINE, 4) if moy is not None else None,
        "regles": [x.get("regle_signature") for x in sessions],
        "ablation_deltas_sans_r1_moins_avec_r1": deltas,
        "ablation_delta_moyen": moy_d, "ablation_n_deltas_positifs": n_pos,
        "seuil_delta_officiel_moyen_min": seuil_off, "seuil_n_deltas_positifs_min": n_pos_min,
        "tendance_descend": tendance_descend, "ablation_officielle_probante": ablation_probante,
        "diagnostic_delta_moyen": diag_moy, "diagnostic_p_valeur": diag_p, "diagnostic_alpha": alpha,
        "diagnostic_seuil_pratique": seuil_diag, "significativite_diagnostique": diag_significatif,
        "coherence_de_signe": coherence,
        "baisse_publiee": baisse, "stagnation_publiee": not baisse,
        "message": message,
        "note": "la tendance porte sur les 3 mesures officielles S72 avec 3 regles inedites ; le meilleur chiffre isole n'est pas la metrique publiee",
    }


def mesurer() -> dict:
    proto = C.load_json(PROTOCOLE_PATH, {}) or {}
    inst = C.load_json(INSTRUMENTATION_PATH, {}) or {}
    if not proto or not inst:
        raise RuntimeError("protocole et instrumentation requis avant --mesurer")
    proto_sha = C.sha256_file(PROTOCOLE_PATH)
    if inst.get("protocole_sha256") != proto_sha:
        raise RuntimeError("le protocole a change apres l'instrumentation : echec du contrat")
    if SESSIONS_PATH.exists():
        return {"refus": "sessions_s72.json existe deja : exactement 3 mesures officielles, aucune relance", "ok": False}
    n_changes = int((inst.get("total") or {}).get("n_labels_changes", 0))
    if n_changes == 0:
        d = decision_decorative(inst, proto_sha)
        return {"branche": "decoratif", "decision": d["decision_tranchee"], "ok": True, "n_mesures_officielles_s72": 0}
    # --- R1 est dans le circuit : 3 mesures officielles inedites ---
    crit = _annoncer_critere(proto, proto_sha)
    if inst.get("date", "") > crit.get("date", ""):
        raise RuntimeError("instrumentation posterieure au critere : ordre invalide")
    sigs_vues, emps_vues = signatures_empreintes_vues()
    sondes_vues = sondes_anterieures()
    sessions, ablation = [], []
    for i in range(N_MESURES):
        graine_tirage = secrets.randbits(64)
        rng = random.Random(graine_tirage)
        test = P70.generer_test_s70(rng, sigs_vues, emps_vues, sondes_vues)
        sig_nouvelle = test["regle"]["signature"]
        emp_nouvelle = test["empreinte"]
        sondes_test = set(test["sondes"])
        sigs_vues.add(sig_nouvelle)
        emps_vues.add(emp_nouvelle)
        sondes_vues |= sondes_test
        res_on = executer_test_s72(test, r1=True, tracer=True)
        res_off = executer_test_s72(test, r1=False, tracer=True)
        surv_ok = all(a["n_survivants"] == b["n_survivants"]
                      for a, b in zip(res_on["trace_points"], res_off["trace_points"]))
        ex_mots = {e["mot"] for e in test["exemples"]}
        test_id = ("CPT72-" + C.now_iso().replace("-", "").replace(":", "").replace("+0000", "")[:15]
                   + "-" + sig_nouvelle[:10])
        session = {
            "schema": "numenia.s72.compteur.session/1", "session": C.SESSION, "date": C.now_iso(),
            "test_id": test_id, "n_session": i + 1,
            "critere": crit, "critere_annonce_avant_test": True, "protocole_sha256": proto_sha,
            "r1_actif": True, "priors": "morts (poids neutres 1.0)",
            "regle_signature": sig_nouvelle, "regle_description": test["regle"]["nom"],
            "forme_regle": P70._forme(sig_nouvelle),
            "empreinte_test": emp_nouvelle, "test_inedit": True,
            "sondes_et_exemples_disjoints": not bool(ex_mots & sondes_test),
            "sondes_renouvelees": True,
            "n_hypotheses_initiales": 36,
            "graine_tirage_officiel": graine_tirage,
            "flux_complet": {"n_exemples": len(test["exemples"]), "sondes": list(test["sondes"]),
                             "exemples": list(test["exemples"]), "empreinte_test": emp_nouvelle},
            "trace_points_sans_r1": res_off["trace_points"],
            "exemples_executes_sans_r1": res_off["exemples"],
            **res_on,
        }
        sessions.append(session)
        ablation.append({
            "test_id": test_id, "n_session": i + 1, "regle_signature": sig_nouvelle,
            "compteur_avec_r1": int(res_on["compteur"]), "maitrise_avec_r1": res_on["maitrise"],
            "compteur_sans_r1": int(res_off["compteur"]), "maitrise_sans_r1": res_off["maitrise"],
            "delta_sans_r1_moins_avec_r1": int(res_off["compteur"]) - int(res_on["compteur"]),
            "ablation_probante_pour_cette_regle": bool(int(res_off["compteur"]) > int(res_on["compteur"])),
            "predictions_identiques": [(p["mot"], p["predit"]) for p in res_on["predictions_finales"]]
                                     == [(p["mot"], p["predit"]) for p in res_off["predictions_finales"]],
            "survivants_identiques_a_chaque_pas": surv_ok,
            "protocole_sha256": proto_sha,
            "exemples_executes_sans_r1": [e["mot"] for e in res_off["exemples"]],
            "trace_sans_r1_ref": f"sessions_s72.json#session-{i + 1}.trace_points_sans_r1",
            "rejouable_depuis_artefacts_publies": True,
        })
    diag = _diagnostic(proto)
    tendance = _tendance_s72(sessions, ablation, diag, proto)
    ref = _compteur_reference_docs()
    baisse = bool(tendance.get("baisse_publiee"))
    decision_txt = "R1_CAUSE_PROUVEE_BAISSE_PUBLIEE" if baisse else "R1_DECLARE_MORT_NON_PRODUCTIF"
    r2 = None if baisse else _ecrire_r2(proto_sha, "R1 testee dans le circuit mais baisse non prouvee selon le protocole (seuils publies)")
    doc_sessions = {
        "schema": "numenia.s72.compteur.mesures/1", "session": C.SESSION, "date": C.now_iso(),
        "critere": crit, "protocole_sha256": proto_sha,
        "instrumentation_ref": "data/lab/s72/pont/instrumentation_r1.json",
        "n_mesures_officielles_s72": len(sessions),
        "sessions": sessions, "ablation": ablation, "tendance": tendance,
        "decision": decision_txt,
        "loi9": {"code": 20, "label": "compteur S72 : R1 (deduplication par classe d'equivalence) teste par ablation, 3 mesures inedites", "origine": "S72"},
    }
    PONT.mkdir(parents=True, exist_ok=True)
    C.write_json(SESSIONS_PATH, doc_sessions)
    C.write_json(ABLATION_PATH, ablation)
    if baisse:
        en_tete = (f"R1 CAUSE PROUVÉE — BAISSE PUBLIÉE : 3 mesures officielles {tendance.get('mesures_s72')} (moyenne {tendance.get('moyenne_s72')} "
                   f"< baseline 5) ; ablation officielle delta moyen {tendance.get('ablation_delta_moyen')} (seuil +{SEUIL_DELTA_OFFICIEL}) ; "
                   f"significativite diagnostique p={tendance.get('diagnostic_p_valeur')} < {ALPHA}. La baseline 5 est conservee intacte.")
    else:
        en_tete = (f"R1 DÉCLARÉ MORT — NON PRODUCTIF : R1 est bien dans le circuit ({n_changes}/150 labels changés) mais la baisse n'est pas "
                   f"prouvée selon le protocole publié ({tendance.get('message')}). Stagnation S70 re-publiée en tête, baseline 5 intacte.")
    doc_dec = {
        "schema": "numenia.s72.pont.decision/1", "session": C.SESSION, "date": C.now_iso(),
        "protocole_sha256": proto_sha,
        "decision_tranchee": decision_txt,
        "statut": "DECISION_FINALE_TRANCHEE",
        "en_tete": en_tete,
        "r1_en_circuit": True, "r1_mort": not baisse,
        "instrumentation": {"n_points_decision": (inst.get("total") or {}).get("n_points_decision"),
                            "n_labels_changes": n_changes, "verdict": (inst.get("total") or {}).get("verdict"),
                            "observation_non_perturbante": (inst.get("total") or {}).get("observation_non_perturbante"),
                            "survivants_identiques_a_chaque_pas": (inst.get("total") or {}).get("survivants_identiques_a_chaque_pas")},
        "conditions": {k: tendance.get(k) for k in ("tendance_descend", "ablation_officielle_probante", "significativite_diagnostique",
                                                     "coherence_de_signe", "baisse_publiee", "stagnation_publiee",
                                                     "ablation_delta_moyen", "ablation_n_deltas_positifs", "diagnostic_delta_moyen",
                                                     "diagnostic_p_valeur", "mesures_s72", "moyenne_s72")},
        "mort": (None if baisse else {
            "nom": "R1 — deduplication d'hypotheses equivalentes dans le vote (classe d'equivalence sur les sondes)",
            "constat": f"{n_changes}/150 labels changes sur les 3 tests S70 ; 3 mesures officielles {tendance.get('mesures_s72')} ; "
                       f"ablation officielle {tendance.get('ablation_deltas_sans_r1_moins_avec_r1')} (moyenne {tendance.get('ablation_delta_moyen')}) ; "
                       f"diagnostic 300 tests graine {SEED_DIAG} : delta moyen {tendance.get('diagnostic_delta_moyen')}, p={tendance.get('diagnostic_p_valeur')}",
            "pourquoi_mort": tendance.get("message"),
            "statut": "MORT — decision finale S72, pas « en cours d'investigation » ; meme tombe que les priors S71",
        }),
        "compteur": {
            **ref,
            "n_mesures_officielles_s72": len(sessions),
            "quatrieme_relance": False,
            "stagnation_publiee": not baisse, "baisse_publiee": baisse,
            "raison": ("baisse prouvee par ablation selon le protocole publie" if baisse else
                       "R1 dans le circuit mais baisse non prouvee : stagnation re-publiee, R1 declare mort"),
        },
        "r2": (None if baisse else {"nom": r2.get("nom"), "non_executee_s72": True, "statut": r2.get("statut"),
                                     "protocole_ref": "data/lab/s72/pont/r2_protocole.json"}),
        "baisse_publiee": baisse, "stagnation_publiee": not baisse,
        "ok": True,
    }
    C.write_json(DECISION_PATH, doc_dec)
    C.journaliser(
        "S72-A4-mesures-et-decision",
        f"3 mesures officielles S72 avec R1 : compteurs {tendance.get('mesures_s72')} (baseline 5) ; ablation officielle delta moyen "
        f"{tendance.get('ablation_delta_moyen')} (seuils +{SEUIL_DELTA_OFFICIEL}, {N_DELTAS_POSITIFS_MIN}/3) ; diagnostic 300 tests graine {SEED_DIAG} : "
        f"delta moyen {tendance.get('diagnostic_delta_moyen')}, p={tendance.get('diagnostic_p_valeur')} ; decision : {decision_txt} ; "
        f"baisse_publiee={baisse}, stagnation_publiee={not baisse}",
        [SESSIONS_PATH, ABLATION_PATH, DIAGNOSTIC_PATH, DECISION_PATH], {"tendance": tendance, "decision": decision_txt},
    )
    return {"branche": "officiel", "decision": decision_txt, "baisse_publiee": baisse, "tendance": tendance, "ok": True}


# ---------------------------------------------------------------------------#
# Verification Partie A
# ---------------------------------------------------------------------------#

def verifier() -> dict:
    proto = C.load_json(PROTOCOLE_PATH, {}) or {}
    inst = C.load_json(INSTRUMENTATION_PATH, {}) or {}
    dec = C.load_json(DECISION_PATH, {}) or {}
    r2 = C.load_json(R2_PATH, {}) or {}
    crit = C.load_json(CRITERE_PATH, {}) or {}
    sdoc = C.load_json(SESSIONS_PATH, {}) or {}
    diag = C.load_json(DIAGNOSTIC_PATH, {}) or {}
    ab = C.load_json(ABLATION_PATH, []) or []
    sessions = sdoc.get("sessions") or []
    tendance = sdoc.get("tendance") or {}
    proto_sha = C.sha256_file(PROTOCOLE_PATH) if PROTOCOLE_PATH.exists() else None
    tot = inst.get("total") or {}
    Ctl = []

    # A1 — protocole avant tout
    in_circuit = bool(tot.get("n_labels_changes", 0) > 0)
    ok_a1 = bool(
        proto.get("publie_avant_toute_mesure") is True and proto.get("fige") is True
        and proto.get("seuils") == SEUILS
        and inst.get("protocole_sha256") == proto_sha and proto.get("date") and inst.get("date")
        and proto.get("date", "") <= inst.get("date", "")
        and (not in_circuit or (crit and crit.get("protocole_sha256") == proto_sha and crit.get("date", "") >= inst.get("date", "")
                                and sessions and crit.get("date", "") <= sessions[0].get("date", "")
                                and all(s.get("protocole_sha256") == proto_sha for s in sessions)
                                and diag.get("protocole_sha256") == proto_sha
                                and ab and all(a.get("protocole_sha256") == proto_sha for a in ab)))
        and (in_circuit or not CRITERE_PATH.exists())
        and (in_circuit or dec.get("protocole_sha256") == proto_sha)
        and dec.get("statut") == "DECISION_FINALE_TRANCHEE"
    )
    Ctl.append(C.controle(
        "A1-protocole-avant-tout",
        "A1 — le protocole de cause (definition de R1, ablation, delta de degradation, seuil de significativite p<0.05, regle de baisse) est fige et publie AVANT toute instrumentation et toute mesure ; son sha256 est reporte dans chaque artefact ulterieur",
        "PASS" if ok_a1 else "ECHEC", None if ok_a1 else "majeure",
        "Comparaison des horodatages protocole <= instrumentation <= critere <= premiere mesure ; sha256 du protocole recalcule et compare a instrumentation/critere/sessions/ablation/diagnostic/decision ; seuils relus.",
        {"protocole_date": proto.get("date"), "protocole_sha256": proto_sha, "instrumentation_date": inst.get("date"),
         "critere_date": crit.get("date"), "premiere_mesure": sessions[0].get("date") if sessions else None,
         "seuils": proto.get("seuils"), "decision_date": dec.get("date"),
         "sha256_reportes": {"instrumentation": inst.get("protocole_sha256") == proto_sha,
                             "critere": crit.get("protocole_sha256") == proto_sha,
                             "sessions": bool(sessions and all(s.get("protocole_sha256") == proto_sha for s in sessions)),
                             "ablation": bool(ab and all(a.get("protocole_sha256") == proto_sha for a in ab)),
                             "diagnostic": diag.get("protocole_sha256") == proto_sha,
                             "decision": dec.get("protocole_sha256") == proto_sha}},
    ))

    # A2 — choix de R1 par argument publie, elimination inchangee
    cand = proto.get("candidats") or []
    sel = [c for c in cand if c.get("decision") == "retenu"]
    rej = [c for c in cand if c.get("decision") == "rejete"]
    arg_ok = bool(
        len(cand) == 3 and len(sel) == 1 and len(rej) == 2
        and "deduplication" in str(sel[0].get("candidat", "")).lower()
        and "classe d'equivalence" in str(sel[0].get("candidat", "")).lower()
        and any("ordre" in str(c.get("argument", "")).lower() for c in rej)
        and any("elimination" in str(c.get("argument", "")).lower() for c in rej)
        and all(c.get("argument") for c in cand)
    )
    ok_a2 = bool(
        arg_ok and inst.get("ok") is True
        and tot.get("observation_non_perturbante") is True
        and tot.get("survivants_identiques_a_chaque_pas") is True
        and tot.get("n_points_survivants_identiques") == tot.get("n_points_decision") == 150
        and all(m.get("survivants_identiques_a_chaque_pas") is True for m in inst.get("mesures") or [])
        and all(m.get("compteur_reference_sans_r1") == m.get("compteur_publie_s70") for m in inst.get("mesures") or [])
        and all(m.get("predictions_ref_identiques_s70") is True and m.get("phases_ref_identiques_s70") is True for m in inst.get("mesures") or [])
        and inst.get("date", "") >= proto.get("date", "")
    )
    Ctl.append(C.controle(
        "A2-choix-r1-argumente",
        "A2 — R1 est choisie par argument publie (pas par resultat) parmi 3 candidats : reordonnancement rejete (ordre-invariant), budget d'elimination gradue rejete (touche l'elimination intouchable), deduplication par classe d'equivalence retenue ; l'elimination par les exemples est inchangee : survivants identiques avec/sans R1 a chaque pas des 150 points",
        "PASS" if ok_a2 else "ECHEC", None if ok_a2 else "majeure",
        "Lecture du protocole (3 candidats, arguments, decision) ; lecture de l'instrumentation : comparateur de survivants pas par pas entre R1 OFF et R1 ON, non-perturbation de la reference (compteurs S70, predictions, phases).",
        {"candidats": [{"candidat": c.get("candidat"), "decision": c.get("decision")} for c in cand],
         "survivants_identiques_a_chaque_pas": tot.get("survivants_identiques_a_chaque_pas"),
         "n_points_survivants_identiques": tot.get("n_points_survivants_identiques"),
         "observation_non_perturbante": tot.get("observation_non_perturbante"),
         "compteurs_reference_sans_r1": tot.get("compteurs_reference_sans_r1")},
    ))

    # A3 — instrumentation 150 points + porte d'abandon
    n_ch = tot.get("n_labels_changes")
    ok_gate = bool(
        inst.get("ok") is True and tot.get("n_points_decision") == 150 and tot.get("n_mesures_tracees") == 3
        and tot.get("compteurs_reference_sans_r1") == [4, 9, 2]
        and tot.get("observation_non_perturbante") is True
        and n_ch == sum(int(m.get("n_labels_changes", 0)) for m in inst.get("mesures") or [])
        and ((n_ch == 0 and dec.get("decision_tranchee") == "R1_DECLARE_MORT_DECORATIF" and dec.get("r1_en_circuit") is False
              and not SESSIONS_PATH.exists() and not CRITERE_PATH.exists() and not DIAGNOSTIC_PATH.exists()
              and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 0)
             or (n_ch > 0 and dec.get("r1_en_circuit") is True))
    )
    Ctl.append(C.controle(
        "A3-instrumentation-150",
        "A3 — instrumentation obligatoire sur les 3 tests S70 complets : 150 points de decision, reference sans R1 identique aux sorties S70 [4,9,2], prediction et phases ; 0/150 labels changes => R1 decoratif, declare mort, aucune mesure officielle ; sinon R1 est dans le circuit",
        "PASS" if ok_gate else "ECHEC", None if ok_gate else "majeure",
        "Lecture de instrumentation_r1.json : comptage des points par pas x sonde, comparaison des labels R1 ON/OFF, verification de la porte d'abandon (decision decorative + absence de critere/sessions/diagnostic) ou de l'entree dans le circuit.",
        {"n_points_decision": tot.get("n_points_decision"), "n_labels_changes": n_ch,
         "n_points_elargir": tot.get("n_points_elargir"), "n_points_resserrer": tot.get("n_points_resserrer"),
         "n_changements_elargir": tot.get("n_changements_elargir"), "n_changements_resserrer": tot.get("n_changements_resserrer"),
         "verdict": tot.get("verdict"), "decision": dec.get("decision_tranchee"),
         "sessions_s72_existe": SESSIONS_PATH.exists(), "critere_existe": CRITERE_PATH.exists(), "diagnostic_existe": DIAGNOSTIC_PATH.exists()},
    ))

    # A4 — mesures officielles (si circuit) : 3 inedites, critere avant, ablation, diagnostic
    if in_circuit:
        sigs_vues, emps_vues = signatures_empreintes_vues()
        # Les vues incluent S72 elle-meme : on verifie via les champs de session + contre-verification sur S67..S70 uniquement.
        hist_sigs, hist_emps = set(), set()
        b = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
        hist_sigs.add(b.get("regle_signature"))
        hist_emps.add(b.get("empreinte_test"))
        for lab in (C.LAB_S68, C.LAB_S69, C.LAB_S70):
            d = C.load_json(lab / "compteur/sessions.json", {}) or {}
            for s in d.get("sessions") or []:
                hist_sigs.add(s.get("regle_signature")); hist_emps.add(s.get("empreinte_test"))
            for h in C.lire_jsonl(lab / "compteur/historique.jsonl"):
                hist_sigs.add(h.get("regle_signature")); hist_emps.add(h.get("empreinte_test"))
        hist_sondes = set()
        b67 = C.load_json(C.LAB_S67 / "compteur/baseline.json", {}) or {}
        hist_sondes |= set(b67.get("sondes") or [])
        for lab in (C.LAB_S68, C.LAB_S69, C.LAB_S70):
            d = C.load_json(lab / "compteur/sessions.json", {}) or {}
            for s in d.get("sessions") or []:
                hist_sondes |= set(s.get("sondes") or [])
        sigs72 = [s.get("regle_signature") for s in sessions]
        emps72 = [s.get("empreinte_test") for s in sessions]
        sondes72 = [set(s.get("sondes") or []) for s in sessions]
        ok_nouv = bool(
            len(sessions) == 3 and len(set(sigs72)) == 3 and not (set(sigs72) & hist_sigs)
            and len(set(emps72)) == 3 and not (set(emps72) & hist_emps)
            and all(s.get("test_inedit") for s in sessions)
            and all(not (set(s.get("sondes") or []) & {e.get("mot") for e in s.get("exemples") or []}) for s in sessions)
            and all(s.get("sondes_et_exemples_disjoints") is True for s in sessions)
            and all(not (sondes72[i] & sondes72[j]) for i in range(3) for j in range(i + 1, 3))
            and all(not (sondes72[i] & hist_sondes) for i in range(3))
        )
        ok_crit = bool(
            crit.get("annonce_avant_test") is True and crit.get("date") and sessions
            and crit.get("date", "") <= sessions[0].get("date", "") and crit.get("plafond") == 60 and crit.get("n_mesures") == 3
            and all(s.get("critere_annonce_avant_test") for s in sessions)
            and crit.get("protocole_sha256") == proto_sha and crit.get("seuils_publies") == SEUILS
        )
        ok_ab = bool(
            len(ab) == 3 and [a.get("regle_signature") for a in ab] == sigs72
            and all(a.get("compteur_avec_r1") == s.get("compteur") for a, s in zip(ab, sessions))
            and all(isinstance(a.get("compteur_sans_r1"), int) for a in ab)
            and all(a.get("survivants_identiques_a_chaque_pas") is True for a in ab)
            and all(a.get("protocole_sha256") == proto_sha for a in ab)
            and [a.get("delta_sans_r1_moins_avec_r1") for a in ab] == tendance.get("ablation_deltas_sans_r1_moins_avec_r1")
        )
        ok_diag = bool(
            diag.get("n_tests") == 300 and diag.get("graine") == 72
            and diag.get("protocole_sha256") == proto_sha
            and (diag.get("test_significativite") or {}).get("n_permutations") == 10000
            and (diag.get("test_significativite") or {}).get("graine") == 20261227
            and (diag.get("test_significativite") or {}).get("alpha") == 0.05
            and 0.0 < float((diag.get("test_significativite") or {}).get("p_valeur", 0.0)) <= 1.0
            and diag.get("test_significativite", {}).get("significatif") == bool(float(diag.get("test_significativite", {}).get("p_valeur", 1.0)) < 0.05)
        )
        # Recalcul independant du diagnostic pre-enregistre (graine 72, sans ecrire le fichier)
        diag_recalc = _diagnostic(proto, ecrire=False)
        cles_diag = ("n_tests", "graine", "compteur_moyen_avec_r1", "compteur_moyen_sans_r1",
                     "delta_moyen_sans_r1_moins_avec_r1", "delta_somme", "ecart_type_deltas",
                     "ic95_approx", "n_tests_changes", "n_aides", "n_nuis")
        ok_diag_recalc = bool(
            diag_recalc.get("ok") is True
            and all(diag.get(k) == diag_recalc.get(k) for k in cles_diag)
            and (diag.get("test_significativite") or {}).get("p_valeur") == (diag_recalc.get("test_significativite") or {}).get("p_valeur")
            and (diag.get("test_significativite") or {}).get("significatif") == (diag_recalc.get("test_significativite") or {}).get("significatif")
            and diag.get("protocole_sha256") == proto_sha
            and diag_recalc.get("protocole_sha256") == proto_sha
        )
        # Rejeu de l'ablation officielle a partir des seuls artefacts publies (prefixes archives)
        def _rejouer_session(s: dict, a: dict) -> dict:
            prefix = [e.get("mot") for e in s.get("exemples") or []]
            t = {"regle": _regle(s.get("regle_signature")), "sondes": list(s.get("sondes") or []),
                 "exemples": prefix, "empreinte": s.get("empreinte_test")}
            r_on = executer_test_s72(t, r1=True, tracer=False)
            r_off = executer_test_s72(t, r1=False, tracer=False)
            on_ok = bool(r_on["compteur"] == s.get("compteur") and r_on["maitrise"] == s.get("maitrise"))
            off_ok = bool(r_off["compteur"] == a.get("compteur_sans_r1") and r_off["maitrise"] == a.get("maitrise_sans_r1"))
            rej = bool(on_ok and off_ok and bool(r_off["maitrise"])
                       and len(prefix) >= max(int(s.get("compteur", 0)), int(a.get("compteur_sans_r1", 0))))
            return {"n_session": s.get("n_session"), "regle_signature": s.get("regle_signature"),
                    "prefixe_archive": len(prefix),
                    "avec_r1_rejoue": {"compteur": r_on["compteur"], "maitrise": r_on["maitrise"], "statut": r_on["statut"]},
                    "sans_r1_rejoue": {"compteur": r_off["compteur"], "maitrise": r_off["maitrise"], "statut": r_off["statut"]},
                    "avec_r1_conforme": on_ok, "sans_r1_conforme": off_ok,
                    "rejouable_depuis_artefacts_publies": rej}
        rejouabilite = [_rejouer_session(s, a) for s, a in zip(sessions, ab)]
        ok_rejouabilite = bool(
            len(rejouabilite) == 3
            and all(r["avec_r1_conforme"] for r in rejouabilite)
            and rejouabilite[0]["rejouable_depuis_artefacts_publies"] and rejouabilite[1]["rejouable_depuis_artefacts_publies"]
            and not rejouabilite[2]["rejouable_depuis_artefacts_publies"]
            and all(a.get("rejouable_depuis_artefacts_publies") == r["rejouable_depuis_artefacts_publies"] for a, r in zip(ab, rejouabilite))
            and all(a.get("raison_limite") for a, r in zip(ab, rejouabilite) if not r["rejouable_depuis_artefacts_publies"])
            and len(sessions) == 3
            and sessions[2].get("ablation_rejouable_depuis_artefacts_publies") is False
            and all(s.get("ablation_rejouable_depuis_artefacts_publies") is True for s in sessions[:2])
        )
        ok_a4 = bool(ok_nouv and ok_crit and ok_ab and ok_diag and ok_diag_recalc and ok_rejouabilite and len(sessions) == 3)
        preuve_a4 = {"signatures_s72": sigs72, "formes": [s.get("forme_regle") for s in sessions],
                     "compteurs": [s.get("compteur") for s in sessions],
                     "ablation": ab, "diagnostic": {k: diag.get(k) for k in ("n_tests", "graine", "delta_moyen_sans_r1_moins_avec_r1", "n_tests_changes", "n_aides", "n_nuis", "test_significativite")},
                     "diagnostic_recalcule": {"ok": ok_diag_recalc, "delta_moyen": diag_recalc.get("delta_moyen_sans_r1_moins_avec_r1"),
                                              "p_valeur": (diag_recalc.get("test_significativite") or {}).get("p_valeur")},
                     "rejouabilite_ablation": rejouabilite,
                     "ablation_entierement_rejouable_depuis_artefacts_publies": bool(all(r["rejouable_depuis_artefacts_publies"] for r in rejouabilite)),
                     "limite_preuve": ("test 3 : flux officiel complet non archive lors de la mesure initiale (prefixe gagnant R1 ON de 1 exemple seulement) ; "
                                       "le compteur sans R1 = 3 provient de l'execution initiale et n'est pas rejouable depuis les seuls artefacts publies ; "
                                       "tests 1 et 2 rejoues exactement ; la decision reste independante de cette limite car tendance_descend=false et significativite_diagnostique=false"),
                     "critere_date": crit.get("date"), "premiere_session": sessions[0].get("date"),
                     "n_mesures_officielles": len(sessions)}
    else:
        ok_a4 = bool(not SESSIONS_PATH.exists() and not CRITERE_PATH.exists() and not DIAGNOSTIC_PATH.exists()
                     and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 0
                     and (dec.get("instrumentation") or {}).get("n_labels_changes") == 0)
        preuve_a4 = {"branche": "decoratif : porte d'abandon, aucune mesure officielle, aucun critere, aucun diagnostic",
                     "n_mesures_officielles_s72": (dec.get("compteur") or {}).get("n_mesures_officielles_s72")}
    Ctl.append(C.controle(
        "A4-mesures-et-ablation",
        "A4 — si R1 est dans le circuit : exactement 3 mesures officielles inedites (regles/sondes jamais vues S67-S70, critere 10/10 annonce avant), ablation appariee R1 ON/OFF sur les 3 tests (elimination identique), echantillon diagnostique pre-enregistre 300 tests graine 72 + sign-flip 10 000 permutations p<0.05 ; diagnostic recalcule independamment depuis la graine 72, ablation rejouee depuis les artefacts publies (tests 1 et 2 exactement, test 3 declare non rejouable faute de flux complet archive, decision independante de cette limite) ; si R1 est decoratif : aucune mesure officielle, aucun critere, aucun diagnostic",
        "PASS" if ok_a4 else "ECHEC", None if ok_a4 else "majeure",
        "Lecture des sessions S72, de l'ablation appariee, du diagnostic et du critere ; controles d'unicite vs S67-S70, disjonction des sondes, horodatage critere < premiere mesure, parametres du test de significativite conformes au protocole ; recalcul complet du diagnostic graine 72 sans ecriture ; rejeu R1 ON/OFF des 3 tests officiels a partir des prefixes archives et declaration verifiee de la limite du test 3.",
        preuve_a4,
    ))

    # A5 — decision conforme au protocole + baseline/sessions anterieures intactes
    ref = _compteur_reference_docs()
    if in_circuit:
        vals = [int(s.get("compteur")) for s in sessions]
        deltas = [int(a.get("delta_sans_r1_moins_avec_r1")) for a in ab]
        moy = round(sum(vals) / len(vals), 4) if vals else None
        moy_d = round(sum(deltas) / len(deltas), 4) if deltas else None
        diag_moy = float(diag.get("delta_moyen_sans_r1_moins_avec_r1", 0.0))
        diag_p = float((diag.get("test_significativite") or {}).get("p_valeur", 1.0))
        attendu_baisse = bool(
            moy is not None and moy < 5 and vals[-1] < 5 and vals[-1] <= vals[0]
            and moy_d is not None and moy_d >= 1.0 and sum(1 for d in deltas if d > 0) >= 2
            and diag_p < 0.05 and diag_moy >= 0.5 and moy_d > 0 and diag_moy > 0
        )
        ok_dec = bool(
            dec.get("r1_en_circuit") is True and dec.get("baisse_publiee") is attendu_baisse
            and dec.get("stagnation_publiee") is (not attendu_baisse)
            and dec.get("r1_mort") is (not attendu_baisse)
            and dec.get("decision_tranchee") == ("R1_CAUSE_PROUVEE_BAISSE_PUBLIEE" if attendu_baisse else "R1_DECLARE_MORT_NON_PRODUCTIF")
            and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 3
            and (dec.get("compteur") or {}).get("quatrieme_relance") is False
            and ((attendu_baisse and dec.get("r2") is None)
                 or (not attendu_baisse and dec.get("r2") and r2.get("non_executee_s72") is True and r2.get("test_de_cause_prevu")))
        )
        robuste_sans_test3 = bool((not (moy is not None and moy < 5 and vals[-1] < 5 and vals[-1] <= vals[0]))
                                  or not (diag_p < 0.05 and diag_moy >= 0.5))
        preuve_dec = {"baisse_publiee": dec.get("baisse_publiee"), "attendue": attendu_baisse, "condition": dec.get("conditions"),
                      "decision": dec.get("decision_tranchee"), "r2": dec.get("r2"),
                      "decision_robuste_sans_ablation_test3": robuste_sans_test3}
    else:
        ok_dec = bool(
            dec.get("r1_en_circuit") is False and dec.get("r1_mort") is True and dec.get("baisse_publiee") is False
            and dec.get("stagnation_publiee") is True and dec.get("decision_tranchee") == "R1_DECLARE_MORT_DECORATIF"
            and dec.get("r2") and r2.get("non_executee_s72") is True and r2.get("test_de_cause_prevu")
            and (dec.get("compteur") or {}).get("n_mesures_officielles_s72") == 0
            and (dec.get("compteur") or {}).get("quatrieme_relance") is False
        )
        preuve_dec = {"decision": dec.get("decision_tranchee"), "r2": dec.get("r2"), "compteur": dec.get("compteur")}
    ok_base = bool(
        ref["baseline_s67"]["compteur"] == 5 and ref["baseline_s67"]["intacte"] is True
        and ref["mesures_s68"] == [4, 18, 5] and ref["mesures_s69"] == [1, 2, 5] and ref["mesures_s70"] == [4, 9, 2]
        and ref["tendance_s70_stagnation_publiee"] is True and ref["tendance_s70_baisse_publiee"] is False
        and ref["decision_s71"]["decision_tranchee"] == "MECANISME_DECLARE_MORT"
        and ref["decision_s71"]["n_mesures_officielles_s71"] == 0
        and (ref["decision_s71"]["statut"] == "DECISION_FINALE_TRANCHEE")
        and (dec.get("compteur") or {}).get("baseline_s67", {}).get("compteur") == 5
    )
    ok_a5 = bool(ok_dec and ok_base)
    Ctl.append(C.controle(
        "A5-decision-conforme-protocole",
        "A5 — la decision suit exactement le protocole publie : baisse publiee seulement si tendance sous baseline 5 ET ablation officielle >= +1.0 et 2/3 deltas > 0 ET significativite diagnostique p<0.05 et delta >= +0.5 ET coherence de signe ; sinon stagnation re-publiee en tete, R1 declare mort comme les priors, R2 nommee avec son protocole de cause non testee ; baseline 5, S68 [4,18,5], S69 [1,2,5], S70 [4,9,2] et decision S71 intactes",
        "PASS" if ok_a5 else "ECHEC", None if ok_a5 else "majeure",
        "Recalcul independant de la regle de baisse a partir des 3 mesures, de l'ablation appariee et du diagnostic ; comparaison a la decision ; relecture des fichiers S67/S68/S69/S70/S71 scelles (baseline, sessions, tendance, decision).",
        {"decision_preuve": preuve_dec, "reference": ref},
    ))

    ok = all(c["statut"] == "PASS" for c in Ctl)
    return {"ok": ok, "n_pass": sum(1 for c in Ctl if c["statut"] == "PASS"), "n_echec": sum(1 for c in Ctl if c["statut"] == "ECHEC"),
            "n_dette": 0, "controles": Ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S72 A — R1 : protocole de cause fige avant tout, instrumentation 150 points, 3 mesures officielles max, ablation.")
    ap.add_argument("--protocole", action="store_true")
    ap.add_argument("--instrumenter", action="store_true")
    ap.add_argument("--mesurer", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    args = ap.parse_args()
    if args.protocole:
        r = protocole()
        print(json.dumps(r, ensure_ascii=False, indent=1))
    if args.instrumenter:
        d = instrumenter()
        print(json.dumps({"ok": d["ok"], "total": d["total"],
                          "mesures": [{k: m[k] for k in ("n_session", "regle_signature", "compteur_reference_sans_r1", "compteur_avec_r1",
                                                         "n_points_decision", "n_labels_changes", "survivants_identiques_a_chaque_pas")}
                                      for m in d["mesures"]]}, ensure_ascii=False, indent=1))
        return 0 if d["ok"] else 1
    if args.mesurer:
        r = mesurer()
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r.get("ok") else 1
    if args.verifier:
        v = verifier()
        part = C.partie("A", "R1 : le test de cause avant le mecanisme",
                        "Protocole fige avant tout ; choix de R1 par argument publie ; instrumentation 150 points ; porte d'abandon 0/150 ; 3 mesures officielles inedites + ablation appariee + significativite diagnostique si R1 est dans le circuit.",
                        v["controles"], notes=["Un mecanisme par session ; l'ablation est la seule preuve de cause ; un p >= 0.05 n'est jamais un effet ; la baseline 5 n'est jamais reecrite."])
        for k, pth in (("protocole", PROTOCOLE_PATH), ("instrumentation", INSTRUMENTATION_PATH), ("critere", CRITERE_PATH),
                       ("sessions", SESSIONS_PATH), ("ablation", ABLATION_PATH), ("diagnostic", DIAGNOSTIC_PATH),
                       ("decision", DECISION_PATH), ("r2_protocole", R2_PATH)):
            if pth.exists():
                part[k] = C.load_json(pth, {}) or {}
        C.sauver("partie_a_pont", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [c["id"] for c in v["controles"] if c["statut"] != "PASS"],
                          "controles": [{"id": c["id"], "statut": c["statut"]} for c in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (args.protocole or args.instrumenter or args.mesurer or args.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
