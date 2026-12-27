#!/usr/bin/env python3
"""S73 Partie D — R2 SOUS CONTRAT (une seule chose a la fois) : ecrit et publie, PAS teste en S73.

D1 — R2 nommee en S72 mais NON testee cette session :
  * le candidat nomme S72 « budget d'elimination gradue » touche l'elimination par
    les exemples (composante dominante S71 : elimination, delta +50.3033,
    intouchable) -> REJETE SUR CONTRAINTE (temoin controle : les survivants
    different de l'elimination dure des le premier exemple) ;
  * R2 SOUS CONTRAT = « ponderation par parcimonie syntaxique dans le vote » :
    poids fixe 1.0 pour les 6 predicats simples, 0.5 pour les 30 composites
    ET/XOU (2 composants), vote majoritaire pondere des survivants par sonde,
    egalite -> OUI.  L'elimination par les exemples n'est PAS touchee : les
    survivants sont identiques avec et sans R2 a chaque pas (temoin controle).
  * contrat publie AVANT le premier essai : quid est retire (la ponderation ;
    ablation = tous poids 1.0, elimination identique), delta = sans R2 - avec R2,
    seuils officiels (moyenne >= +1.0 et >= 2/3 deltas > 0, 3 mesures max,
    regles/sondes jamais vues S67-S72), diagnostic pre-enregistre 300 tests
    generateur S70 graine 73 (sha echantillon 8070c8b2...), sign-flip 10 000
    permutations graine 20261228, alpha 0.05, seuil pratique >= +0.5, tendance
    sous baseline 5, coherence de signe ; rejouabilite garantie par la regle A1
    (archive complete des 2 branches AVANT compteur, incomplete = NUL a la
    creation, scellee TPM) ; A1 s'applique a R2 d'office.
  * la session de test de R2 sera S74 — jamais deux mecanismes, jamais de
    protocole ecrit apres coup.  Aucune mesure R2 executee en S73.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s73_common as C  # noqa: E402
import s67_compteur as CPT  # noqa: E402
import s70_pont as P70  # noqa: E402
import s72_pont as P72  # noqa: E402

LAB = C.LAB
DIR = LAB / "r2"
CONTRAT_PATH = DIR / "contrat_r2.json"
CONTRAT_MD = DIR / "contrat_r2.md"
CONTRAINTE_PATH = DIR / "contrainte_conception_r2.json"
NON_TESTE_PATH = DIR / "non_teste_s73.json"
PARTIE_PATH = LAB / "partie_d_r2.json"

REGLE_A1 = LAB / "archivage/regle_archivage.json"
S72_R2_PROTOCOLE = C.LAB_S72 / "pont/r2_protocole.json"
S72_SCELLEMENT = C.LAB_S72 / "scellement/scellements_tpm.json"

GRAINE_DIAG = 73
N_DIAG = 300
SHA_ECHANTILLON_DIAG = "8070c8b2091606a3cd21d76b22fc8768f5a2f8791a6dfb9dce923366fb5f4c19"
N_PERM = 10000
GRAINE_PERM = 20261228
ALPHA = 0.05
SEUIL_DELTA_OFFICIEL = 1.0
N_DELTAS_POSITIFS_MIN = 2
SEUIL_DELTA_DIAG = 0.5
N_MESURES_MAX = 3
MAX_EXEMPLES = 60
N_SONDES = 10
BASELINE = 5


def _est_composite(sig: str) -> bool:
    return "_ET_" in sig or "_XOU_" in sig


def _poids_r2(sig: str, r2: bool) -> float:
    if not r2:
        return 1.0
    return 0.5 if _est_composite(sig) else 1.0


def _vote_r2(survivants: list[dict], mot: str, r2: bool) -> tuple[str, float, float, float]:
    p_oui, p_non = 0.0, 0.0
    for h in survivants:
        w = _poids_r2(str(h.get("signature")), r2)
        if CPT._pred(h, mot) == "OUI":
            p_oui += w
        else:
            p_non += w
    pred = "OUI" if p_oui >= p_non else "NON"
    tot = p_oui + p_non
    accord = round(max(p_oui, p_non) / tot, 4) if tot else 0.0
    return pred, accord, round(p_oui, 4), round(p_non, 4)


def _sha_survivants(survivants: list[dict]) -> str:
    return C.sha256_objet(sorted(str(h.get("signature")) for h in survivants))


def executer_test_r2(test: dict, r2: bool, tracer: bool = False) -> dict:
    """Meme boucle S70/S72 (priors morts), elimination INCHANGEE ; seul le vote change."""
    regle = test["regle"]
    sondes = list(test["sondes"])
    survivants = CPT.espace_hypotheses()
    n = 0
    maitrise = False
    trace_pas = []
    labels = []
    maxn = min(MAX_EXEMPLES, len(test["exemples"]))
    for i in range(maxn):
        mot = test["exemples"][i]
        etiquette = CPT._pred(regle, mot)
        n += 1
        # ELIMINATION PAR LES EXEMPLES : identique avec ou sans R2 (R2 ne filtre rien).
        survivants = [h for h in survivants if CPT._pred(h, mot) == etiquette]
        phase = "resserrer" if P70._unanime(survivants, sondes) else "elargir"
        corrects = 0
        for p in sondes:
            pred, accord, p_oui, p_non = _vote_r2(survivants, p, r2)
            attendu = CPT._pred(regle, p)
            labels.append({"pas": n, "probe": p, "predit": pred, "attendu": attendu, "poids_oui": p_oui, "poids_non": p_non})
            if pred == attendu:
                corrects += 1
        trace_pas.append({"pas": n, "n_survivants": len(survivants), "sha_survivants": _sha_survivants(survivants),
                          "phase": phase, "sondes_correctes": corrects})
        if corrects == N_SONDES:
            maitrise = True
            break
    compteur = n if maitrise else MAX_EXEMPLES
    out = {"compteur": compteur, "maitrise": maitrise, "n_exemples": n, "trace_pas": trace_pas,
           "n_labels": len(labels), "n_sondes_correctes_finales": trace_pas[-1]["sondes_correctes"] if trace_pas else 0}
    if tracer:
        out["labels"] = labels
    return out


def _temoin_elimination_budget() -> dict:
    """Temoin controle : le candidat S72 « budget d'elimination gradue » change les survivants."""
    rng = random.Random(7302)
    test = P70.generer_test_s70(rng, set(), set(), set())
    mot = test["exemples"][0]
    etiquette = CPT._pred(test["regle"], mot)
    H = CPT.espace_hypotheses()
    durs = [h["signature"] for h in H if CPT._pred(h, mot) == etiquette]
    # budget 1 : une hypothese contradictoire n'est pas eliminee au premier exemple ; elle consomme son budget.
    budget = []
    for h in H:
        if CPT._pred(h, mot) == etiquette:
            budget.append({"signature": h["signature"], "budget_restant": 1})
        else:
            budget.append({"signature": h["signature"], "budget_restant": 0})
    survivants_budget = [b["signature"] for b in budget if b["budget_restant"] >= 0]
    return {
        "candidat_s72": "budget d'elimination gradue",
        "decision": "REJETE_SUR_CONTRAINTE",
        "argument": ("un budget d'erreurs pre-declare modifie la regle d'elimination par les exemples : une hypothese contradictoire survit au premier exemple "
                     "et n'est eliminee qu'apres epuisement.  Les survivants ne sont plus ceux du filtre par les exemples -> touche la composante dominante S71 "
                     "(elimination par les exemples, delta +50.3033, intouchable). Rejete sur contrainte, sans essai."),
        "temoin_controle": {
            "graine": 7302, "regle_signature": test["regle"]["signature"], "exemple_0": mot, "etiquette": etiquette,
            "n_hypotheses": len(H),
            "n_survivants_elimination_dure": len(durs),
            "n_survivants_budget_1_apres_1_exemple": len(survivants_budget),
            "survivants_identiques": bool(set(durs) == set(survivants_budget)),
            "hypotheses_gardees_par_le_budget_contre_l_elimination_dure": sorted(set(survivants_budget) - set(durs)),
            "touche_l_elimination": True,
        },
        "ok": bool(set(durs) != set(survivants_budget)),
    }


def _temoin_r2_vote_seul() -> dict:
    """Temoin controle : R2 change le vote (labels) SANS changer les survivants a chaque pas."""
    rng = random.Random(7399)
    tests = [P70.generer_test_s70(rng, set(), set(), set()) for _ in range(20)]
    n_pts = 0
    n_changes = 0
    elim_identique = True
    exemples_identiques = True
    n_pas_compares = 0
    for t in tests:
        off = executer_test_r2(t, r2=False, tracer=True)
        on = executer_test_r2(t, r2=True, tracer=True)
        ta, tb = off["trace_pas"], on["trace_pas"]
        n_cmp = min(len(ta), len(tb))
        for a, b in zip(ta[:n_cmp], tb[:n_cmp]):
            n_pas_compares += 1
            if a["n_survivants"] != b["n_survivants"] or a["sha_survivants"] != b["sha_survivants"]:
                elim_identique = False
        # l'elimination ne depend pas du vote : comparer aussi la sequence d'elimination pure jusqu'au meme horizon
        H = CPT.espace_hypotheses()
        s = H
        for i in range(n_cmp):
            mot = t["exemples"][i]
            et = CPT._pred(t["regle"], mot)
            s = [h for h in s if CPT._pred(h, mot) == et]
            if _sha_survivants(s) != ta[i]["sha_survivants"]:
                elim_identique = False
        la = {(x["pas"], x["probe"]): x["predit"] for x in off["labels"]}
        lb = {(x["pas"], x["probe"]): x["predit"] for x in on["labels"]}
        for k in set(la) & set(lb):
            n_pts += 1
            if la[k] != lb[k]:
                n_changes += 1
    return {
        "mecanisme": "R2 — ponderation par parcimonie syntaxique dans le vote",
        "reference_sans_r2": "priors morts (poids neutres 1.0), vote majoritaire brut des survivants (chaque hypothese pese 1.0), egalite -> OUI",
        "r2_on": ("meme boucle, meme elimination (filtre par les exemples inchange) ; au vote, chaque predicat simple (6) pese 1.0 et chaque composite ET/XOU (30) pese 0.5 ; "
                  "majorite ponderee par sonde, egalite -> OUI"),
        "poids": {"simple": 1.0, "composite_ET_XOU": 0.5, "n_simples": 6, "n_composites": 30},
        "temoin_controle": {
            "graine": 7399, "n_tests": len(tests), "n_pas_compares": n_pas_compares,
            "n_points_vote_compares": n_pts, "n_labels_changes_par_r2": n_changes,
            "influence_le_vote": bool(n_changes > 0),
            "survivants_identiques_a_chaque_pas": bool(elim_identique),
            "elimination_inchangee": bool(elim_identique),
            "source_meme_instruction_elimination": "survivants = [h for h in survivants if CPT._pred(h, mot) == etiquette] (identique dans les 2 branches)",
        },
        "ok": bool(n_changes > 0 and elim_identique and n_pts > 0),
    }


def _sha_echantillon_diag() -> str:
    rng = random.Random(GRAINE_DIAG)
    tests = [P70.generer_test_s70(rng, set(), set(), set()) for _ in range(N_DIAG)]
    legers = [{"regle": t["regle"]["signature"], "sondes": t["sondes"], "exemples": t["exemples"][:MAX_EXEMPLES],
               "empreinte": t["empreinte"]} for t in tests]
    return C.sha256_objet(legers)


def _md_contrat(doc: dict) -> str:
    L = []
    A = L.append
    A("# Contrat R2 — pondération par parcimonie syntaxique dans le vote")
    A("")
    A(f"Session S73 · publié/fiché le `{doc.get('date')}` · statut : **{doc.get('statut')}**")
    A("")
    A(f"**Question de cause (S74)** : {doc.get('question_de_cause')}")
    A("")
    A("## Mécanisme (contrat figé avant le premier essai)")
    A("")
    mt = doc.get("mecanisme") or {}
    A(f"- **Nom** : {mt.get('nom')}")
    A(f"- **Référence sans R2 (ablation)** : {mt.get('reference_sans_r2')}")
    A(f"- **R2 ON** : {mt.get('r2_on')}")
    A(f"- **Contrainte de conception** : {mt.get('contrainte')}")
    A("")
    A("## Ce qui est retiré et ce qui est mesuré")
    A("")
    ab = doc.get("ablation") or {}
    A(f"- **Quid est retiré** : {ab.get('quid_est_retire')}")
    A(f"- **Delta** : {ab.get('delta')}")
    A(f"- **Appariement** : {ab.get('appariement')}")
    A("")
    A("## Rejouabilité garantie par la règle A1 (d'office)")
    A("")
    a1 = doc.get("rejouabilite_A1") or {}
    A(f"- Règle : {a1.get('regle')} · sha256 `{a1.get('regle_sha256')}`")
    A(f"- Archive : {a1.get('archive')}")
    A(f"- Contrôle : {a1.get('controle')}")
    A(f"- Scellement : {a1.get('scellement')}")
    A("")
    A("## Seuils publiés (avant toute mesure)")
    A("")
    for k, v in (doc.get("seuils") or {}).items():
        A(f"- `{k}` = `{v}`")
    A("")
    A(f"**Décision si échec** : `{doc.get('decision_si_echec')}` · **si succès** : `{doc.get('decision_si_succes')}`")
    A("")
    return "\n".join(L)


def contrat_r2() -> dict:
    seuils = {
        "delta_officiel_moyen_min": SEUIL_DELTA_OFFICIEL,
        "n_deltas_positifs_min": N_DELTAS_POSITIFS_MIN,
        "n_mesures_officielles_max": N_MESURES_MAX,
        "delta": "sans R2 - avec R2 (>0 : retirer R2 degrade)",
        "regles_et_sondes_officielles": "jamais vues S67-S72",
        "plafond_exemples": MAX_EXEMPLES,
        "n_sondes": N_SONDES,
        "critere_maitrise": "10/10 sondes tenues a l'ecart, annonce avant",
        "baseline": BASELINE,
        "seuil_tendance": "moyenne officielle < 5 et derniere < 5 et derniere <= premiere",
        "n_diagnostic": N_DIAG,
        "graine_diagnostic": GRAINE_DIAG,
        "generateur_diagnostic": "s70_pont.generer_test_s70 (diagnostic non officiel)",
        "sha256_echantillon_diagnostic": SHA_ECHANTILLON_DIAG,
        "n_permutations": N_PERM,
        "graine_permutations": GRAINE_PERM,
        "alpha": ALPHA,
        "delta_diagnostic_moyen_min": SEUIL_DELTA_DIAG,
        "coherence_de_signe": "signe du delta officiel moyen = signe du delta diagnostique moyen",
        "rejouabilite": "regle A1 d'office : archive complete des 2 branches avant compteur ; incomplete = NUL a la creation ; scellee TPM",
    }
    doc = {
        "schema": "numenia.s73.r2.contrat/1", "session": C.SESSION, "date": C.now_iso(),
        "titre": "Contrat R2 — ponderation par parcimonie syntaxique dans le vote",
        "statut": "PUBLIE_ET_FIGE_AVANT_TOUT_ESSAI — NON TESTE EN S73 ; test prevu en S74",
        "publie_avant_premier_essai": True, "fige": True,
        "teste_en_s73": False, "session_test_prevue": "S74",
        "question_de_cause": ("R2 (ponderation par parcimonie syntaxique dans le vote : simples 1.0, composites ET/XOU 0.5) est-il une cause de baisse du compteur "
                              "d'apprentissage, sans toucher a l'elimination par les exemples (composante dominante S71 intouchable) et sans defaut d'archivage possible (A1 d'office) ?"),
        "mecanisme": {
            "nom": "R2 — ponderation par parcimonie syntaxique dans le vote",
            "reference_sans_r2": "mécanisme S70/S72 scellé, priors morts (poids neutres 1.0), vote majoritaire brut des survivants (chaque hypothèse pèse 1.0), égalité -> OUI",
            "r2_on": ("même boucle, même élimination (filtre par les exemples inchangé) ; au vote, les 6 prédicats simples pèsent 1.0 et les 30 composites ET/XOU "
                      "pèsent 0.5 ; vote majoritaire pondéré des survivants par sonde, égalité -> OUI ; poids fixés avant test, jamais appris"),
            "contrainte": "R2 ne filtre aucune hypothèse : les survivants sont identiques avec et sans R2 à chaque pas (vérifié par trace) ; l'élimination par les exemples n'est pas touchée",
            "poids_par_forme": {"simple": 1.0, "composite_ET_XOU": 0.5},
            "n_simples": 6, "n_composites": 30,
        },
        "ablation": {
            "quid_est_retire": "la pondération par parcimonie syntaxique est retirée : tous les survivants pèsent 1.0 (vote majoritaire brut) ; l'élimination par les exemples reste identique dans les deux branches",
            "delta": "compteur_sans_R2 - compteur_avec_R2 (>0 : retirer R2 dégrade le compteur, R2 aide)",
            "appariement": "mêmes tests appariés, mêmes exemples, mêmes sondes, même plafond 60, élimination identique ; seul le poids du vote change",
        },
        "rejouabilite_A1": {
            "regle": "règle d'archivage A1 S73 — archive avant mesure, test NUL à la création si archive incomplète",
            "regle_fichier": C.rel(REGLE_A1),
            "regle_sha256": C.sha256_file(REGLE_A1),
            "appliquee_d_office": True,
            "archive": "chaque test d'ablation R2 archive AVANT que le compteur soit consulté ses 2 branches COMPLÈTES (R2 ON et R2 OFF : tous les exemples, toutes les graines, toutes les sorties, traces de décision, empreinte du flux)",
            "controle": "contre-test A1 : suppression volontaire d'un exemple dans un banc d'essai -> le test se déclare NUL À LA CRÉATION lui-même, aucun delta",
            "scellement": "archive scellée TPM avec le résultat (clé matérielle NumeniaS69_Sceau, lecture seule des sceaux antérieurs)",
        },
        "seuils": seuils,
        "echantillon_diagnostic": {
            "n": N_DIAG, "graine": GRAINE_DIAG, "generateur": "s70_pont.generer_test_s70",
            "interdits": "ensembles vides (convention S72 : échantillon synthétique pré-enregistré, PAS une mesure officielle)",
            "sha256": SHA_ECHANTILLON_DIAG,
            "hash_format": "sha256_objet(liste de 300 {regle: signature, sondes, exemples[:60], empreinte})",
            "recalcule_depuis_graine_73": True,
        },
        "decision_si_echec": "R2_DECLARE_MORT (stagnation re-publiee en tete, aucune 4e mesure, aucune relance)",
        "decision_si_succes": "R2_CAUSE_PROUVEE_BAISSE_PUBLIEE",
        "regles_du_jeu": [
            "1. Ce contrat est figé AVANT le premier essai ; son sha256 est reporté dans chaque artefact S74 ; toute modification postérieure est un échec publié.",
            "2. Un seul mécanisme testé en S74 : R2 ; aucun autre mécanisme dans la même session.",
            "3. Exactement 3 mesures officielles inédites maximum (règles et sondes jamais vues S67-S72), critère 10/10 sondes annoncé avant, plafond 60.",
            "4. Ablation appariée R2 ON / R2 OFF sur les 3 tests officiels ; delta = sans R2 - avec R2 ; seuils : moyenne >= +1.0 et au moins 2/3 deltas > 0.",
            "5. Diagnostic pré-enregistré 300 tests générateur S70 graine 73 (sha256 8070c8b2...) : sign-flip apparié 10 000 permutations graine 20261228, alpha 0.05, seuil pratique delta moyen >= +0.5 ; p >= 0.05 n'est jamais un effet.",
            "6. Baisse publiée seulement si : tendance officielle sous baseline 5 ET ablation au-dessus du seuil ET significativité ET cohérence de signe ; sinon stagnation re-publiée en tête et R2 déclaré mort.",
            "7. Règle A1 d'office : archive complète des 2 branches AVANT compteur ; archive incomplète -> test NUL À LA CRÉATION ; archive scellée TPM avec le résultat.",
            "8. Aucune mesure R2 en S73 ; aucune mesure officielle hors S74 ; baseline 5 jamais réécrite.",
        ],
        "r2_nommee_s72_et_rejetee": "le candidat S72 « budget d'élimination gradué » touche l'élimination -> rejeté sur contrainte (voir contrainte_conception_r2.json) ; R2 sous contrat est le vote-seul par parcimonie",
        "non_teste_s73": True,
    }
    DIR.mkdir(parents=True, exist_ok=True)
    C.write_json(CONTRAT_PATH, doc)
    CONTRAT_MD.write_text(_md_contrat(doc), encoding="utf-8")
    doc["_sha256"] = C.sha256_file(CONTRAT_PATH)
    return doc


def contrainte_conception() -> dict:
    budget = _temoin_elimination_budget()
    r2 = _temoin_r2_vote_seul()
    sha_diag = _sha_echantillon_diag()
    doc = {
        "schema": "numenia.s73.r2.contrainte/1", "session": C.SESSION, "date": C.now_iso(),
        "objet": "vérifier la contrainte de conception de R2 : influencer le vote SANS toucher l'élimination par les exemples (dominante S71 intouchable) et SANS défaut d'archivage possible (A1 d'office)",
        "candidat_s72_rejete": budget,
        "r2_vote_seul": r2,
        "dominante_s71_intouchable": {"composante": "élimination par les exemples", "delta_s71": 50.3033,
                                        "raison": "cause dominante S71, jamais touchée par R2"},
        "contrainte_verifiee": bool(budget.get("ok") and r2.get("ok")),
        "a1_d_office": {"regle_sha256": C.sha256_file(REGLE_A1), "appliquee": True},
        "sha256_echantillon_diagnostic_recalcule": sha_diag,
        "sha256_echantillon_diagnostic_attendu": SHA_ECHANTILLON_DIAG,
        "echantillon_diagnostic_conforme": bool(sha_diag == SHA_ECHANTILLON_DIAG),
        "ok": bool(budget.get("ok") and r2.get("ok") and sha_diag == SHA_ECHANTILLON_DIAG),
    }
    C.write_json(CONTRAINTE_PATH, doc)
    return doc


def non_teste_s73(contrat: dict) -> dict:
    r2_files = sorted(C.rel(p) for p in DIR.rglob("*") if p.is_file())
    mesures_r2 = [p for p in r2_files if any(x in p.lower() for x in ("sessions_r2", "ablation_r2", "diagnostic_r2", "mesures_r2", "resultat_r2"))]
    compteur_s73 = list((LAB / "compteur").glob("*")) if (LAB / "compteur").exists() else []
    s72_proto_ok = False
    s72_sha = None
    try:
        s72_doc = C.load_json(S72_SCELLEMENT, {}) or {}
        ent = next((e for e in s72_doc.get("scellements") or [] if e.get("fichier") == "data/lab/s72/pont/r2_protocole.json"), None)
        s72_sha = C.sha256_file(S72_R2_PROTOCOLE)
        s72_proto_ok = bool(ent and ent.get("sha256") == s72_sha)
    except Exception:
        s72_proto_ok = False
    doc = {
        "schema": "numenia.s73.r2.non_teste/1", "session": C.SESSION, "date": C.now_iso(),
        "objet": "preuve que R2 n'est PAS testée en S73 : contrat publié seulement, 0 mesure officielle R2, 0 session R2, test en S74",
        "teste_en_s73": False, "session_test_prevue": "S74",
        "mesures_officielles_r2_executees_s73": 0,
        "sessions_r2_s73": 0, "ablation_r2_s73": 0, "diagnostic_r2_s73": 0,
        "fichiers_r2_s73": r2_files,
        "fichiers_mesures_r2_detectes": mesures_r2,
        "fichiers_compteur_s73": [C.rel(p) for p in compteur_s73],
        "aucun_compteur_s73": len(compteur_s73) == 0,
        "baseline_s67_intacte": C.load_json(C.LAB_S67 / "compteur/baseline.json", {}).get("compteur") == BASELINE,
        "contrat_r2_publie": C.rel(CONTRAT_PATH), "contrat_r2_sha256": C.sha256_file(CONTRAT_PATH),
        "s72_r2_protocole_intact": s72_proto_ok, "s72_r2_protocole_sha256": s72_sha,
        "r2_nommee_s72_non_testee_s72": C.load_json(S72_R2_PROTOCOLE, {}).get("non_executee_s72") is True,
        "ok": bool(not mesures_r2 and len(compteur_s73) == 0 and s72_proto_ok
                   and contrat.get("teste_en_s73") is False and contrat.get("session_test_prevue") == "S74"),
    }
    C.write_json(NON_TESTE_PATH, doc)
    return doc


def construire() -> dict:
    c = contrat_r2()
    cc = contrainte_conception()
    nt = non_teste_s73(c)
    C.journaliser("S73-D-r2-sous-contrat",
                  "R2 sous contrat publié avant tout essai (NON testée S73, test S74) : candidat S72 « budget d'élimination gradué » rejeté sur contrainte (témoin : survivants différents dès le 1er exemple -> touche l'élimination dominante S71) ; R2 = pondération par parcimonie syntaxique dans le vote (simples 1.0, composites ET/XOU 0.5) : témoin contrôle 20 tests graine 7399, labels changés et survivants identiques à chaque pas ; seuils officiels moyenne >= +1.0 et >= 2/3 deltas > 0, 3 mesures max, diagnostic pré-enregistré 300 tests graine 73 (sha 8070c8b2...) sign-flip 10 000 permutations graine 20261228 alpha 0.05, A1 d'office ; 0 mesure R2 en S73",
                  [CONTRAT_PATH, CONTRAT_MD, CONTRAINTE_PATH, NON_TESTE_PATH],
                  {"teste_en_s73": False, "contrainte_ok": cc.get("ok"), "ok": nt.get("ok"),
                   "contrat_sha256": C.sha256_file(CONTRAT_PATH)})
    return {"contrat": c, "contrainte": cc, "non_teste": nt}


def verifier() -> dict:
    c = C.load_json(CONTRAT_PATH, {}) or {}
    cc = C.load_json(CONTRAINTE_PATH, {}) or {}
    nt = C.load_json(NON_TESTE_PATH, {}) or {}
    ctl = []
    s = c.get("seuils") or {}
    ab = c.get("ablation") or {}
    a1 = c.get("rejouabilite_A1") or {}
    ec = c.get("echantillon_diagnostic") or {}
    sha_contrat = C.sha256_file(CONTRAT_PATH)
    ok_d1 = bool(
        c.get("publie_avant_premier_essai") is True and c.get("fige") is True
        and c.get("teste_en_s73") is False and c.get("session_test_prevue") == "S74"
        and "parcimonie syntaxique" in str((c.get("mecanisme") or {}).get("nom"))
        and "retir" in str(ab.get("quid_est_retire", "")).lower()
        and "1.0" in str((c.get("mecanisme") or {}).get("r2_on")) and "0.5" in str((c.get("mecanisme") or {}).get("r2_on"))
        and s.get("delta_officiel_moyen_min") == 1.0 and s.get("n_deltas_positifs_min") == 2
        and s.get("n_mesures_officielles_max") == 3 and s.get("n_diagnostic") == 300 and s.get("graine_diagnostic") == 73
        and s.get("sha256_echantillon_diagnostic") == SHA_ECHANTILLON_DIAG
        and s.get("n_permutations") == 10000 and s.get("graine_permutations") == 20261228
        and s.get("alpha") == 0.05 and s.get("delta_diagnostic_moyen_min") == 0.5
        and ec.get("sha256") == SHA_ECHANTILLON_DIAG and ec.get("n") == 300 and ec.get("graine") == 73
        and a1.get("appliquee_d_office") is True and a1.get("regle_sha256") == C.sha256_file(REGLE_A1)
        and "NUL À LA CRÉATION" in str(a1.get("archive", "")) + str(a1.get("controle", ""))
        and "TPM" in str(a1.get("scellement", ""))
        and len(c.get("regles_du_jeu") or []) >= 8
        and CONTRAT_MD.exists() and C.sha256_file(CONTRAT_MD) != ""
    )
    ctl.append(C.controle(
        "D1-contrat-r2-publie-avant-essai",
        "D1 — contrat R2 publiable et figé AVANT le premier essai : R2 = pondération par parcimonie syntaxique dans le vote (simples 1.0, composites ET/XOU 0.5) ; quid est retiré = la pondération (ablation tous poids 1.0, élimination identique) ; delta = sans R2 - avec R2 ; seuils : moyenne >= +1.0 et >= 2/3 deltas > 0, 3 mesures max, règles/sondes jamais vues S67-S72 ; diagnostic pré-enregistré 300 tests graine 73 (sha échantillon 8070c8b2...), sign-flip 10 000 permutations graine 20261228, alpha 0.05, seuil pratique >= +0.5 ; rejouabilité garantie par A1 d'office (archive complète des 2 branches avant compteur, NUL à la création, scellement TPM) ; test prévu S74 uniquement",
        "PASS" if ok_d1 else "ECHEC", None if ok_d1 else "majeure",
        "Lecture du contrat JSON et de sa version Markdown, contrôle des seuils, du mécanisme, de l'ablation, de l'échantillon diagnostique et du renvoi à la règle A1 (sha256 recalé sur le fichier réel).",
        {"contrat_sha256": sha_contrat, "statut": c.get("statut"), "teste_en_s73": c.get("teste_en_s73"),
         "session_test_prevue": c.get("session_test_prevue"), "ablation": ab, "seuils": s,
         "echantillon_diagnostic": ec, "rejouabilite_A1": a1},
    ))
    bt = (cc.get("candidat_s72_rejete") or {}).get("temoin_controle") or {}
    rt = (cc.get("r2_vote_seul") or {}).get("temoin_controle") or {}
    ok_d2 = bool(
        cc.get("ok") is True and cc.get("contrainte_verifiee") is True
        and (cc.get("candidat_s72_rejete") or {}).get("decision") == "REJETE_SUR_CONTRAINTE"
        and (cc.get("candidat_s72_rejete") or {}).get("ok") is True
        and bt.get("touche_l_elimination") is True and bt.get("survivants_identiques") is False
        and int(bt.get("n_survivants_budget_1_apres_1_exemple") or 0) > int(bt.get("n_survivants_elimination_dure") or 0)
        and (cc.get("r2_vote_seul") or {}).get("ok") is True
        and rt.get("influence_le_vote") is True and rt.get("survivants_identiques_a_chaque_pas") is True
        and rt.get("elimination_inchangee") is True and int(rt.get("n_labels_changes_par_r2") or 0) > 0
        and cc.get("sha256_echantillon_diagnostic_recalcule") == SHA_ECHANTILLON_DIAG
        and cc.get("echantillon_diagnostic_conforme") is True
        and (cc.get("a1_d_office") or {}).get("appliquee") is True
        and (cc.get("a1_d_office") or {}).get("regle_sha256") == C.sha256_file(REGLE_A1)
        and (cc.get("dominante_s71_intouchable") or {}).get("delta_s71") == 50.3033
    )
    ctl.append(C.controle(
        "D2-contrainte-conception-vote-seul",
        "D2 — contrainte de conception vérifiée par témoins contrôlés : le candidat S72 « budget d'élimination gradué » touche l'élimination (survivants différents de l'élimination dure dès le 1er exemple) -> REJETÉ sur contrainte (dominante S71 intouchable, delta +50.3033) ; R2 vote-seul par parcimonie change le vote (labels changés sur 20 tests graine 7399) avec survivants strictement identiques à chaque pas (élimination inchangée) ; A1 d'office ; échantillon diagnostique graine 73 recalculé = sha 8070c8b2...",
        "PASS" if ok_d2 else "ECHEC", None if ok_d2 else "majeure",
        "Exécution de deux témoins contrôlés : simulation budget 1 vs élimination dure sur un test généré (graine 7302) ; moteur R2 ON/OFF sur 20 tests générés (graine 7399) comparant hash des survivants à chaque pas et labels votés ; recalcul de l'échantillon diagnostique 300 tests graine 73 par sha256_objet.",
        {"candidat_s72_rejete": cc.get("candidat_s72_rejete"), "r2_vote_seul": cc.get("r2_vote_seul"),
         "sha256_echantillon_diagnostic_recalcule": cc.get("sha256_echantillon_diagnostic_recalcule"),
         "a1_d_office": cc.get("a1_d_office"), "contrainte_verifiee": cc.get("contrainte_verifiee")},
    ))
    ok_d3 = bool(
        nt.get("ok") is True and nt.get("teste_en_s73") is False and nt.get("session_test_prevue") == "S74"
        and nt.get("mesures_officielles_r2_executees_s73") == 0 and nt.get("sessions_r2_s73") == 0
        and nt.get("ablation_r2_s73") == 0 and nt.get("diagnostic_r2_s73") == 0
        and nt.get("fichiers_mesures_r2_detectes") == [] and nt.get("aucun_compteur_s73") is True
        and nt.get("fichiers_compteur_s73") == [] and nt.get("baseline_s67_intacte") is True
        and nt.get("s72_r2_protocole_intact") is True and nt.get("r2_nommee_s72_non_testee_s72") is True
        and nt.get("contrat_r2_sha256") == sha_contrat
    )
    ctl.append(C.controle(
        "D3-r2-non-testee-s73",
        "D3 — R2 n'est PAS testée en S73 : 0 mesure officielle R2, 0 session, 0 ablation, 0 diagnostic, aucun compteur S73, baseline 5 intacte, protocole S72 « non exécutée » intact (sha scellé), contrat publié seul ; test en S74, un seul mécanisme à la fois",
        "PASS" if ok_d3 else "ECHEC", None if ok_d3 else "majeure",
        "Inventaire des fichiers data/lab/s73/r2 et data/lab/s73/compteur (aucun fichier de mesure/session/ablation/diagnostic R2), lecture de la baseline S67, contrôle du sha256 du protocole S72 contre son sceau TPM S72.",
        {"teste_en_s73": nt.get("teste_en_s73"), "session_test_prevue": nt.get("session_test_prevue"),
         "mesures_officielles": nt.get("mesures_officielles_r2_executees_s73"),
         "fichiers_r2_s73": nt.get("fichiers_r2_s73"), "fichiers_mesures_r2": nt.get("fichiers_mesures_r2_detectes"),
         "fichiers_compteur_s73": nt.get("fichiers_compteur_s73"), "baseline_s67_intacte": nt.get("baseline_s67_intacte"),
         "s72_r2_protocole_intact": nt.get("s72_r2_protocole_intact"), "contrat_r2_sha256": sha_contrat,
         "s72_r2_protocole_sha256": nt.get("s72_r2_protocole_sha256")},
    ))
    ok = all(x["statut"] == "PASS" for x in ctl)
    return {"ok": ok, "n_pass": sum(1 for x in ctl if x["statut"] == "PASS"), "n_echec": sum(1 for x in ctl if x["statut"] == "ECHEC"),
            "n_dette": 0, "controles": ctl}


def main() -> int:
    ap = argparse.ArgumentParser(description="S73 D — R2 sous contrat (écrit et publié, non testé en S73).")
    ap.add_argument("--construire", action="store_true")
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args()
    if a.construire:
        r = construire()
        print(json.dumps({"contrat_sha256": r["contrat"].get("_sha256"), "teste_en_s73": False,
                          "budget_rejete": (r["contrainte"].get("candidat_s72_rejete") or {}).get("ok"),
                          "r2_vote_seul": (r["contrainte"].get("r2_vote_seul") or {}).get("ok"),
                          "n_labels_changes": ((r["contrainte"].get("r2_vote_seul") or {}).get("temoin_controle") or {}).get("n_labels_changes_par_r2"),
                          "contrat_ok": r["non_teste"].get("ok")}, ensure_ascii=False, indent=1))
        return 0 if (r["contrainte"].get("ok") and r["non_teste"].get("ok")) else 1
    if a.verifier:
        v = verifier()
        part = C.partie("D", "R2 sous contrat : contrat publié avant le premier essai, contrainte de conception vérifiée, NON testée en S73",
                        "Contrat R2 (pondération par parcimonie syntaxique dans le vote) figé avant essai, rejet argumenté du candidat S72 budget d'élimination, témoins contrôlés vote-seul/élimination inchangée, échantillon diagnostique pré-enregistré, preuve d'absence de mesure R2 en S73.",
                        v["controles"], notes=["R2 est écrite et publiée maintenant, testée en S74 uniquement (un seul mécanisme par session) ; la règle A1 s'applique d'office ; aucune mesure R2 exécutée en S73."])
        C.sauver("partie_d_r2", part)
        print(json.dumps({"ok": v["ok"], "n_pass": v["n_pass"], "n_echec": v["n_echec"],
                          "echecs": [x["id"] for x in v["controles"] if x["statut"] != "PASS"],
                          "controles": [{"id": x["id"], "statut": x["statut"]} for x in v["controles"]]}, ensure_ascii=False, indent=1))
        return 0 if v["ok"] else 1
    if not (a.construire or a.verifier):
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
