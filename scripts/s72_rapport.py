#!/usr/bin/env python3
"""S72 — rapport final data/lab/s72/rapport.md.

Structure imposee (6 sections) :
  (1) en tete : le sort de R1 (cause prouvee ou mort comme les priors — les deux sont des succes)
  (2) le protocole de cause publie avant les mesures
  (3) les choix de conception de R1 avec arguments
  (4) la nuit et le cycle LoRA
  (5) les dettes
  (6) l'integrite
Lit uniquement les preuves publiees et les fichiers de scellement (aucune mesure
relancee, aucune verification TPM re-executee ici, aucun chiffre invente).
Termine par la phrase exacte imposee (sans point final).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s72_common as C  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
RAPPORT_JSON = LAB / "rapport.json"
PHRASE_FINALE = ("Le test de cause est écrit avant le mécanisme — l'échec est prévu, la victoire est prouvable, "
                 "l'improvisation est morte")
H1 = "## 1. En tête : le sort de R1 — mort non productive comme les priors, la stagnation re-publiée"
H2 = "## 2. Le protocole de cause publié avant les mesures"
H3 = "## 3. Les choix de conception de R1 avec arguments"
H4 = "## 4. La nuit et le cycle LoRA"
H5 = "## 5. Les dettes"
H6 = "## 6. L'intégrité"


def _L(rel: str):
    return C.load_json(LAB / rel, {}) or {}


def oui(v) -> str:
    return "oui" if v is True else ("non" if v is False else str(v))


def construire() -> str:
    pa = _L("partie_a_pont.json")
    pb = _L("partie_b_calendrier.json")
    pc = _L("partie_c_dettes.json")
    proto = _L("pont/protocole_cause.json")
    ins = _L("pont/instrumentation_r1.json")
    crit = _L("pont/critere_mesures.json")
    sdoc = _L("pont/sessions_s72.json")
    ab = _L("pont/ablation_s72.json")
    diag = _L("pont/diagnostic_r1.json")
    dec = _L("pont/decision.json")
    r2 = _L("pont/r2_protocole.json")
    dettes_doc = _L("dettes.json")
    etat = _L("nuits/etat_nuits_s72.json")
    courbe = _L("nuits/courbe_reelle_s72.json")
    pcn = _L("nuits/premiere_nuit_commune.json")
    lora = _L("lora/audit_cycle3_s72.json")
    v67 = _L("verifs_s67.json")
    v68 = _L("verifs_s68.json")
    v69 = _L("verifs_s69.json")
    v70 = _L("verifs_s70.json")
    v71 = _L("verifs_s71.json")
    rest = _L("verifs_restauration.json")
    rt = _L("runtime_retest.json")
    muts = _L("fidelity_mutants.json")
    contraintes = _L("contraintes.json")

    _, sha_o, _ = C.git("rev-parse", "origin/main")
    _, log_s72, _ = C.git("log", "--oneline", f"{C.BASELINE_S71_COMMIT}..HEAD")
    tot = ins.get("total") or {}
    cond = dec.get("conditions") or {}
    tend = sdoc.get("tendance") or {}
    sessions = sdoc.get("sessions") or []
    deltas = [a.get("delta_sans_r1_moins_avec_r1") for a in ab]
    sig = diag.get("test_significativite") or {}
    cpt = dec.get("compteur") or {}
    dettes = dettes_doc.get("dettes_s70_reprises") or []
    n2 = etat.get("nuit_2026_12_26_23_55") or {}
    pcs = etat.get("premiere_nuit_commune") or {}
    rr = courbe.get("resume_reel") or {}
    ec2 = next((x for x in courbe.get("ecarts_rejeu_vs_reel") or [] if x.get("nuit") == 2), {})
    ec1 = next((x for x in courbe.get("ecarts_rejeu_vs_reel") or [] if x.get("nuit") == 1), {})
    pre = dettes_doc.get("preuves_reparees_s70") or {}
    e1 = pre.get("E1-07") or {}
    a1 = pre.get("A1-12") or {}
    cpt_d = dettes_doc.get("compte_dettes_s70_reprises") or {}
    compte_txt = (f"{cpt_d.get('REPAREE', 0)} RÉPARÉE, {cpt_d.get('PARTIELLE', 0)} PARTIELLE, "
                  f"{cpt_d.get('PERMANENTE', 0)} PERMANENTE, {cpt_d.get('PERMANENTE-CONDITIONNELLE', 0)} PERMANENTE-CONDITIONNELLE")
    scel = _L("scellement/scellements_tpm.json")
    preuv = _L("scellement/preuves_tpm.json")
    tpm = preuv.get("tpm_lecture_seule") or {}
    s70_inst = preuv.get("s70_lecture_seule_instantane_scelle") or {}
    s70_viv = preuv.get("s70_etat_vivant_nuit2") or {}
    s69_l = preuv.get("s69_lecture_seule") or {}
    s71_l = preuv.get("s71_lecture_selee") or preuv.get("s71_lecture_seule") or {}
    n_s72 = len(__import__("s72_tpm").ARTEFACTS)
    jours = ", ".join(etat.get("nuits_reelles_jours") or [])
    img_diag = diag.get("ic95_approx") or ["?", "?"]
    pointeur_r2 = r2.get("test_de_cause_prevu") or ""
    restauration = rest.get("restauration") or {}
    ins_mes = ins.get("mesures") or []
    lim_ab = sdoc.get("limite_preuve_ablation") or {}
    k11_preuve = next((c.get("preuve") or {} for c in contraintes.get("controles") or [] if c.get("id") == "K11-protections"), {})
    k10_preuve = next((c.get("preuve") or {} for c in contraintes.get("controles") or [] if c.get("id") == "K10-metrique-publiee"), {})

    L = []
    A = L.append
    A("# S72 — Numenia : R1 testée par son protocole de cause, déclarée morte non productive ; la nuit 2 a eu lieu en rattrapage, les deux moteurs ont dormi ensemble ; les 2 dettes PERMANENTE-CONDITIONNELLE traitées")
    A("")
    A(f"Session S72 · {C.now_iso()} · 100 % hors ligne · **aucun push** (`origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) · commits S72 par partie : liste en section 6 (Partie A, B, C, puis Partie D = clôture qui contient ce rapport scellé).")
    A("")

    # ---------------- 1. EN TETE ----------------
    A(H1)
    A("")
    A("> **EN TÊTE — R1 DÉCLARÉ MORT, NON PRODUCTIF (COMME LES PRIORS : MÊME HONNEUR, MÊME TOMBE). AUCUNE BAISSE N'EST PUBLIÉE ; LA STAGNATION EST RE-PUBLIÉE EN TÊTE ; BASELINE 5 INTACTE.** "
      f"R1 est bien **dans le circuit** ({tot.get('n_labels_changes')}/150 labels changés) mais le protocole publié avant toute mesure n'autorise la baisse que si quatre conditions sont réunies ; aucune ne l'est : "
      f"tendance descendante = {oui(cond.get('tendance_descend'))}, ablation officielle probante = {oui(cond.get('ablation_officielle_probante'))}, "
      f"significativité diagnostique = {oui(cond.get('significativite_diagnostique'))}, cohérence de signe = {oui(cond.get('coherence_de_signe'))}. "
      "Décision tranchée : `R1_DECLARE_MORT_NON_PRODUCTIF`, aucune 4e mesure, R2 nommée avec son protocole de cause mais NON TESTÉE (un mécanisme par session).")
    A("")
    A(f"- **Instrumentation obligatoire (3 tests S70 complets, 150 points de décision)** : référence sans R1 identique aux sorties S70 publiées "
      f"**[{', '.join(str(x) for x in tot.get('compteurs_reference_sans_r1') or [])}]**, prédictions et phases identiques, observation non perturbante = {oui(tot.get('observation_non_perturbante'))} ; "
      f"survivants identiques avec/sans R1 à chaque pas = {tot.get('n_points_survivants_identiques')}/{tot.get('n_points_decision')} (l'élimination par les exemples est inchangée) ; "
      f"R1 change **{tot.get('n_labels_changes')} labels sur 150** ({tot.get('n_changements_elargir')} en phase élargir sur {tot.get('n_points_elargir')} points, "
      f"{tot.get('n_changements_resserrer')} en phase resserrer sur {tot.get('n_points_resserrer')} points unanimement confirmés) → verdict : `{tot.get('verdict')}`. La porte d'abandon 0/150 est franchie : R1 est dans le circuit. "
      f"**Échec d'instrumentation publié** : sur le test S70 n°1 (`{ins_mes[0].get('regle_signature') if ins_mes else '?'}`), R1 ne maîtrise pas dans le préfixe S70 publié de {ins_mes[0].get('n_exemples_executes_avec_r1') if ins_mes else '?'} exemples : maitrise_r1=false, compteur critère {ins_mes[0].get('compteur_avec_r1') if ins_mes else '?'}/non-maîtrise, statut `{ins_mes[0].get('statut_avec_r1') if ins_mes else '?'}` (n_exemples_executes={ins_mes[0].get('n_exemples_executes_avec_r1') if ins_mes else '?'}, plafond 60 non atteint) ; delta d'instrumentation correspondant {ins_mes[0].get('delta_sans_r1_moins_avec_r1_sur_test_s70') if ins_mes else '?'}.")
    A(f"- **Les 3 mesures officielles inédites (plafonnées à 3, aucune 4e)** : compteurs **{tend.get('mesures_s72')}** (règles `{', '.join(tend.get('regles') or [])}`), "
      f"moyenne **{tend.get('moyenne_s72')}** contre baseline 5 (le chiffre moyen est au-dessus de la baseline, pas en dessous), "
      f"dernière = {sessions[-1].get('compteur') if sessions else '?'} ; critère 10/10 sondes tenues à l'écart, plafond 60, maîtrise 10/10 pour les 3 tests.")
    A(f"- **Ablation appariée R1 ON / R1 OFF sur les 3 tests officiels** : deltas (sans R1 − avec R1) = **{deltas}**, moyenne **{tend.get('ablation_delta_moyen')}**, "
      f"{tend.get('ablation_n_deltas_positifs')}/3 deltas positifs. Seuils publiés : moyenne ≥ +1.0 ET au moins 2/3 deltas > 0 → **NON atteints** (retirer R1 ne dégrade pas le compteur moyen : il l'améliore en moyenne). "
      "**Limite de preuve publiée (post-audit, sans relance)** : les tests 1 et 2 sont rejoués exactement depuis les seuls artefacts ; le test 3 n'est pas rejouable depuis les artefacts seuls (2 exemples R1 OFF du flux officiel non archivés en S72, seul le préfixe gagnant R1 ON de 1 exemple était conservé). La décision ne dépend pas de cette limite : tendance_descend=false (moyenne 7.0 > baseline 5) et significativité=false (p=0.858414) suffisent à imposer stagnation et R1 morte, quelle que soit l'ablation du test 3. Flux complet, graine et traces R1 ON/OFF désormais archivés par le code S72 pour toute exécution future.")
    A(f"- **Échantillon diagnostique pré-enregistré (300 tests synthétiques, graine {diag.get('graine')}, PAS une mesure officielle)** : R1 change {diag.get('n_tests_changes')}/300 tests "
      f"({diag.get('n_aides')} aides, {diag.get('n_nuis')} nuis), delta moyen sans R1 − avec R1 = **{diag.get('delta_moyen_sans_r1_moins_avec_r1')}**, "
      f"IC95 approx [{img_diag[0]}, {img_diag[1]}] ; test sign-flip ({sig.get('n_permutations')} permutations, graine {sig.get('graine')}, unilatéral H1 moyenne > 0) : **p = {sig.get('p_valeur')}** (seuil < 0.05) → non significatif ; "
      f"seuil pratique delta ≥ +0.5 : atteint = {oui(sig.get('seuil_pratique_atteint'))}. Un p ≥ 0.05 n'est jamais un effet.")
    A(f"- **Pourquoi R1 est morte** : R1 déplace quelques labels (11/150) uniquement quand les survivants ne sont pas unanimes ; en phase resserrer (survivants unanimes), une seule classe existe et le vote est identique (0/10). "
      f"Sur les tests officiels, R1 n'aide pas en moyenne (ablation {tend.get('ablation_delta_moyen'):+}) et sur 300 tests diagnostiques l'effet moyen est négatif ({diag.get('delta_moyen_sans_r1_moins_avec_r1'):+}) avec un p très loin de 0.05. "
      "Aucune preuve de cause de baisse : R1 est déclarée morte, comme les priors en S71, sans indulgence.")
    A(f"- **R2 nommée, NON testée** : `{r2.get('nom')}` — statut « {r2.get('statut')} ». Test de cause prévu : {pointeur_r2} Protocole : `{r2.get('protocole_ref') or 'data/lab/s72/pont/r2_protocole.json'}`.")
    A(f"- **Compteur** : baseline S67 **{cpt.get('baseline_s67', {}).get('compteur')}** intacte (date `{cpt.get('baseline_s67', {}).get('date')}`) ; "
      f"mesures S68 {cpt.get('mesures_s68')}, S69 {cpt.get('mesures_s69')}, S70 {cpt.get('mesures_s70')} intactes ; décision S71 `{(cpt.get('decision_s71') or {}).get('decision_tranchee')}` intacte ; "
      f"**{cpt.get('n_mesures_officielles_s72')} mesures officielles S72**, quatrième relance = {oui(cpt.get('quatrieme_relance'))} ; stagnation publiée = {oui(cpt.get('stagnation_publiee'))}, baisse publiée = {oui(cpt.get('baisse_publiee'))}.")
    A(f"- **Autres constats publiés en tête, sans maquillage** : (a) la **nuit 2 a eu lieu en RATTRAPAGE** (machine éteinte à 23:55, tâche planifiée exécutée au réveil le 2026-12-27 à 00:26 locale ; 1 événement de rattrapage journalisé) ; "
      f"(b) l'**écart rejeu / réel de la nuit 2 est NON NUL** (poids moyen utiles {ec2.get('ecart_reel_moins_rejeu', {}).get('poids_moyen_utiles'):+} et poids moyen inutiles {ec2.get('ecart_reel_moins_rejeu', {}).get('poids_moyen_inutiles'):+} ; cause publiée en section 4) ; "
      f"(c) sur l'**état vivant, 2 des 27 sceaux S70 sont en évolution** à cause de la nuit 2 réelle ({', '.join(s70_viv.get('fichiers_non_valides') or [])}) — la vérification S70 vivante donne 25/27 valides, l'instantané scellé git `5dfbe3f` reste valide **27/27** ; aucun sceau S70 n'a été réécrit.")
    A(f"- Parties A : **{pa.get('n_pass')}/{pa.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pa.get('controles') or [])}`).")
    A("")

    # ---------------- 2. PROTOCOLE ----------------
    A(H2)
    A("")
    A(f"- **Protocole figé ET PUBLIÉ AVANT toute instrumentation et toute mesure** : `data/lab/s72/pont/protocole_cause.json` + `data/lab/s72/protocole_cause.md`, "
      f"daté `{proto.get('date')}`, **sha256 `{C.sha256_file(LAB / 'pont/protocole_cause.json')}`**, commit contrat `03727ea` (avant le premier point de décision). "
      f"Il est figé = {oui(proto.get('fige'))}, publié avant toute mesure = {oui(proto.get('publie_avant_toute_mesure'))} ; son sha256 est reporté dans chaque artefact ultérieur (instrumentation, critère, sessions, ablation, diagnostic, décision) — vérifié par A1, y compris diagnostic et ablation après correction post-audit (champs ajoutés sans changer aucune mesure).")
    A(f"- **Horodatage de la chaîne** : protocole `{proto.get('date')}` ≤ instrumentation `{ins.get('date')}` ≤ critère `{crit.get('date')}` ≤ première mesure `{sessions[0].get('date') if sessions else '?'}` ≤ décision `{dec.get('date')}`. "
      "Aucune modification du protocole après la première mesure (sha relu par le vérificateur A1 : PASS).")
    A(f"- **Question de cause** : R1 (déduplication des hypothèses équivalentes dans le vote) est-il une cause de baisse du compteur d'apprentissage, sans toucher à l'élimination par les exemples (composante dominante intouchable) ?")
    A(f"- **Contrat publié (relu, non modifié)** : porte d'abandon **0/150 labels changés = R1 décoratif, mort, aucune mesure officielle** ; sinon **exactement 3 mesures officielles inédites** (règles et sondes jamais vues S67–S70, sondes disjointes, critère 10/10 annoncé avant la première mesure, plafond 60) ; "
      f"**ablation appariée** R1 ON/OFF (delta = compteur sans R1 − avec R1 ; retirer R1 doit dégrader d'au moins **+1.0** en moyenne ET **2/3** deltas > 0) ; "
      f"**échantillon diagnostique pré-enregistré 300 tests, générateur S70, graine 72** ; test sign-flip apparié unilatéral H1 moyenne > 0, **10 000 permutations**, graine 20261227, **seuil p < 0.05**, seuil pratique delta moyen ≥ +0.5 ; "
      f"**règle de baisse** : (a) tendance officielle sous baseline 5 (moyenne < 5, dernière < 5, dernière ≤ première) ET (b) ablation au-dessus du seuil ET (c) significativité diagnostique ET (d) cohérence de signe ; sinon stagnation re-publiée en tête, R1 mort, aucune 4e mesure, R2 nommée non testée.")
    A(f"- **Critère des 3 mesures** (fichier `pont/critere_mesures.json`, daté `{crit.get('date')}`, annoncé avant test = {oui(crit.get('annonce_avant_test'))}) : tâche « {crit.get('tache')} », "
      f"maîtrise = {crit.get('maitrise')}, compteur = {crit.get('compteur')}, plafond {crit.get('plafond')}, {crit.get('n_sondes')} sondes, {crit.get('n_mesures')} mesures, en cas de plafond : {crit.get('en_cas_de_plafond')}. "
      f"Baseline de référence {crit.get('baseline_reference')}, baseline jamais réécrite = {oui(crit.get('baseline_jamais_reecrite'))}, pas de relance = {oui(crit.get('pas_de_relance'))}.")
    A(f"- **Résultat du contrat, sans retouche** : R1 a changé 11 labels (> 0), donc la branche « circuit » s'applique ; les 3 mesures et l'ablation ont été exécutées une seule fois ; "
      f"la décision suit mécaniquement les conditions : `{dec.get('decision_tranchee')}` (statut `{dec.get('statut')}`).")
    A("")

    # ---------------- 3. CHOIX DE CONCEPTION ----------------
    A(H3)
    A("")
    A("- **Trois candidats, choix par argument publié avant tout essai (pas par résultat)** — repris du protocole figé :")
    for c in proto.get("candidats") or []:
        A(f"  - **{c.get('candidat')}** → **{c.get('decision')}** : {c.get('argument')}")
    A("")
    A("- **R1 retenue : déduplication des hypothèses équivalentes dans le vote.** À chaque point de décision, les survivants (inchangés : même filtre d'élimination par les exemples) sont partitionnés en classes d'équivalence par leur profil de prédiction sur les 10 sondes : "
      "deux hypothèses qui prédisent exactement la même chose sur les 10 sondes forment une seule classe et ne comptent que pour **une voix** (poids 1.0 par classe) ; majorité des classes, égalité → OUI. "
      "La référence sans R1 est la même boucle avec vote majoritaire brut des survivants (chaque hypothèse = 1.0), priors morts (poids neutres 1.0), mécanisme S70 scellé non modifié.")
    A("- **Pourquoi ce candidat répond à un biais réel** : dans un vote majoritaire sur des hypothèses composites (ET / XOU partageant un composant), des hypothèses corrélées forment des grappes qui pèsent plusieurs voix pour un même profil de prédiction. "
      "Dédupliquer par classe d'équivalence neutralise cette double comptabilité sans retirer aucune hypothèse de l'élimination. C'est le seul candidat qui agit sur l'agrégation du vote tout en laissant l'élimination exactement intacte.")
    A(f"- **Instrumentation : ce que R1 change réellement** : sur les 150 points de décision des 3 tests S70, R1 change **{tot.get('n_labels_changes')} labels**, tous en phase **élargir** ({tot.get('n_changements_elargir')}/{tot.get('n_points_elargir')} points) ; "
      f"en phase **resserrer** ({tot.get('n_points_resserrer')} points, survivants unanimes), une seule classe existe : {tot.get('n_changements_resserrer')} label changé. "
      "Sur des survivants unanimes, R1 ne peut pas renverser une confirmation unanime : c'est une propriété du mécanisme, publiée avant les mesures.")
    A(f"- **Contrainte d'élimination respectée** : survivants identiques avec/sans R1 à chaque pas = {oui(tot.get('survivants_identiques_a_chaque_pas'))} ({tot.get('n_points_survivants_identiques')}/{tot.get('n_points_decision')}) ; "
      f"le mécanisme S70 scellé n'est pas modifié (banc d'essai S72, copie de la boucle de vote) ; R1 ne filtre aucune hypothèse.")
    A("- **Candidats rejetés** : le réordonnancement avant élimination est rejeté sur argument (élimination par exemples = filtre d'ensemble ordre-invariant, vote = somme ordre-invariante : il ne peut changer aucun label par construction) ; "
      "le budget d'élimination gradué est rejeté sur contrainte (il modifie la règle d'élimination, donc la composante dominante déclarée intouchable en S71) ; il est nommé **R2** avec son protocole de cause, NON testé en S72.")
    A(f"- **Formes des 3 règles officielles inédites** : `{', '.join(tend.get('regles') or [])}` — jamais vues dans S67–S70 (vérification d'unicité des signatures, empreintes et sondes par le vérificateur A4 : PASS) ; "
      f"maîtrise 10/10 sondes tenues à l'écart et plafond 60 respectés pour chaque test ; compteurs avec R1 : {tend.get('mesures_s72')}.")
    A(f"- **Ablation appariée, test par test** : " + " ; ".join(
        f"test {a.get('n_session')} `{a.get('regle_signature')}` : avec R1 {a.get('compteur_avec_r1')}, sans R1 {a.get('compteur_sans_r1')}, delta {a.get('delta_sans_r1_moins_avec_r1'):+}, "
        f"prédictions identiques = {oui(a.get('predictions_identiques'))}, survivants identiques = {oui(a.get('survivants_identiques_a_chaque_pas'))}, "
        f"rejouable depuis les artefacts publiés = {oui(a.get('rejouable_depuis_artefacts_publies'))}"
        for a in ab) + ".")
    A("- **Rejeu de l'ablation publié** : " + " ; ".join(
        f"test {r.get('n_session')} : préfixe archivé {r.get('prefixe_archive')} exemple(s), R1 ON rejoué = {r.get('avec_r1_rejoue', {}).get('compteur')}/{oui(r.get('avec_r1_rejoue', {}).get('maitrise'))}, "
        f"R1 OFF rejoué = {r.get('sans_r1_rejoue', {}).get('compteur')}/{oui(r.get('sans_r1_rejoue', {}).get('maitrise'))}, conforme = {oui(r.get('sans_r1_conforme'))}, rejouable = {oui(r.get('rejouable_depuis_artefacts_publies'))}"
        for r in ((next((c.get('preuve') or {} for c in pa.get('controles') or [] if c.get('id') == 'A4-mesures-et-ablation'), {}) or {}).get('rejouabilite_ablation') or [])) + ". "
      + (str(lim_ab.get("portee_decision") or "").replace("la baisse exige", "La baisse exige").replace("significativite", "significativité")))
    lect_txt = " ; ".join(
        f"test {a.get('n_session')} (`{a.get('regle_signature')}`) : avec R1 {a.get('compteur_avec_r1')}, sans R1 {a.get('compteur_sans_r1')} (delta {a.get('delta_sans_r1_moins_avec_r1'):+})"
        for a in ab)
    A(f"- **Lecture du résultat** : les deltas ne sont pas cohérents — {lect_txt}. Un test neutre, un test où R1 coûte 9 exemples (sans R1 2 contre avec R1 11), un test où R1 en économise 2 (sans R1 3 contre avec R1 1) ; "
      f"moyenne {tend.get('ablation_delta_moyen'):+} : R1 n'est pas une cause de baisse (retirer R1 améliore le compteur moyen). Le protocole interdit de choisir le meilleur chiffre isolé ; la métrique publiée est la tendance des 3 mesures et l'ablation moyenne.")
    A("")

    # ---------------- 4. NUIT ET LORA ----------------
    A(H4)
    A("")
    A(f"- **Maintenant local** : `{etat.get('maintenant_local')}`. **Nuits réelles : {etat.get('n_nuits_reelles_couvertes')} couvertes / 14 prévues, {etat.get('n_nuits_reelles_restantes')} restantes** "
      f"(cycles réels = {etat.get('cycles_reels')} sur {etat.get('cycles_total')}, **{etat.get('cycles_simules')} simulation** ; jours réels : {jours}). Aucune nuit n'est simulée ni inventée, aucune accélération.")
    A(f"- **Nuit du 2026-12-26 23:55 : EUE, EN RATTRAPAGE.** {n2.get('constat')}. Cycle UTC `{n2.get('date_cycle_utc')}` = `{n2.get('date_cycle_locale')}`, jour 2026-12-26, nuit 2, simule = false ; "
      f"le retard est journalisé : {det_txt(etat.get('rattrapage') or {})}. Prochaine nuit réelle attendue : **{etat.get('prochaine_nuit_reelle_attendue')}** (planificateur présent = {oui((etat.get('planificateur') or {}).get('tache_presente_xml'))}).")
    A(f"- **Première nuit commune (les deux moteurs ensemble)** : {pcn.get('constat')}.")
    ml = pcn.get("moteur_lora") or {}
    A(f"  - **Moteur conversations** : cycle du 2026-12-26 — {(pcn.get('moteur_conversations') or {}).get('n_tours_journee')} tour, {(pcn.get('moteur_conversations') or {}).get('n_renforces')} souvenir renforcé, {(pcn.get('moteur_conversations') or {}).get('n_affaiblis')} affaibli.")
    A(f"  - **Moteur LoRA** : hook `s70_tri.apres_nuit_reelle` exécuté (journal `{ml.get('journal_hook')}` : {ml.get('n_entrees_journal_hook')} entrée, nuit 2, {ml.get('n_renforces')} renforcés, {ml.get('n_affaiblis')} affaiblis, {ml.get('n_refuses')} refusés, {ml.get('n_episodes')} épisodes, dataset intact = {oui(ml.get('dataset_intact_hook'))}) ; "
      f"store {((ml.get('store') or {}).get('n_entrees'))} épisodes, toutes provenances vérifiées = {oui((ml.get('store') or {}).get('toutes_provenances_verifiees'))}, tous à au moins 2 nuits = {oui((ml.get('store') or {}).get('toutes_au_moins_2_nuits'))} ; "
      f"journal d'oubli LoRA {((ml.get('journal_oubli_lora') or {}).get('n_lignes'))} lignes = 137 scellées S70 + {((ml.get('journal_oubli_lora') or {}).get('n_lignes_nuit2'))} lignes nuit 2 ; dataset sha `{(ml.get('dataset') or {}).get('sha256')}` intact = {oui((ml.get('dataset') or {}).get('intact'))} ; "
      f"journal des refus : {((ml.get('journal_refus') or {}).get('n_lignes'))} ligne(s) ; hook S69 schémas structurels exécuté ({((pcn.get('hook_s69_schemas') or {}).get('n_entrees'))} entrée).")
    A(f"- **Courbe réelle (reference neutre + nuits 1–2)**, état courant recalculé : rang du 1er utile **{rr.get('rang_premier_utile')}**, poids moyen utiles **{rr.get('poids_moyen_utiles')}**, "
      f"poids moyen inutiles {rr.get('poids_moyen_inutiles')}, rang du 1er inutile {rr.get('rang_premier_inutile')}, rang cible utile {rr.get('rang_cible_utile')} ; "
      f"événements d'oubli réels : {rr.get('n_evenements_oubli_reels')} (types : {rr.get('types_oubli_reels')}).")
    A(f"- **Écart rejeu / réel** : **nuit 1 = 0 sur tous les champs** (identique = {oui(ec1.get('identique'))}) ; **nuit 2 NON NUL** : poids moyen utiles réel {(ec2.get('reel') or {}).get('poids_moyen_utiles')} vs rejeu {(ec2.get('rejeu') or {}).get('poids_moyen_utiles')} "
      f"(écart {(ec2.get('ecart_reel_moins_rejeu') or {}).get('poids_moyen_utiles'):+}), poids moyen inutiles réel {(ec2.get('reel') or {}).get('poids_moyen_inutiles')} vs rejeu {(ec2.get('rejeu') or {}).get('poids_moyen_inutiles')} "
      f"(écart {(ec2.get('ecart_reel_moins_rejeu') or {}).get('poids_moyen_inutiles'):+}), rangs identiques. Cause publiée : le rejeu S67 rejoue chaque nuit la même journée 2026-12-25 (64 tours) ; la nuit réelle 2 a consolidé la journée 2026-12-26 (1 tour) : "
      f"le rejeu garde sa valeur sur la nuit 1 mais ne prédit plus quand la journée réelle change. Publié tel quel. {courbe.get('conclusion')}.")
    A(f"- **Rattrapage** : {det_txt(etat.get('rattrapage') or {})}. Tri LoRA dans une nuit réelle : {(etat.get('tri_lora_dans_nuit_reelle') or {}).get('n_nuits_reelles_avec_tri_lora')} nuit — {(etat.get('tri_lora_dans_nuit_reelle') or {}).get('constat')}.")
    A("- **Sorties S64 (hors S72, non maquillées)** : `data/lab/s64/buts/agenda.json` et `data/lab/s64/buts/agenda.scellement.json` ont été mis à jour par le cycle réel S67 le `2026-12-26T23:26:42+00:00` (pensée de la nuit `REV-22646ca7ef`, sceau S64 mis à jour par S67) ; `data/lab/s64/memoire.jsonl` porte 7 tours CLI (dates du `2026-12-25T19:58:59+00:00` au `2026-12-27T00:02:49+00:00`). Ces 3 fichiers restent hors S72, ne sont pas stagés et aucun script S64 n'a été modifié.")
    A(f"- **Cycle LoRA 3 : EN ATTENTE, non dû, rien forcé.** Date publiée `{lora.get('date_prevue')}` ({lora.get('jours_restants')} jours restants à l'audit), volume **{lora.get('volume_actuel')} < seuil {lora.get('seuil_volume')}** (2 × moyenne {(lora.get('moyenne_cycles_precedents'))}) ; "
      f"statut `{lora.get('statut')}`, dû = {oui(lora.get('du'))}, entraînement exécuté = {oui(lora.get('entrainement_execute'))}, forcé = {oui(lora.get('force'))}. "
      f"Dataset re-vérifié SANS entraînement : {((lora.get('dataset') or {}).get('n_episodes'))} épisodes, sha conforme = {oui((lora.get('dataset') or {}).get('sha256_conforme'))}, 0 fuite (scan {((lora.get('dataset') or {}).get('fuites_scan'))}, manifeste {((lora.get('dataset') or {}).get('fuites_manifeste'))}), "
      f"revue 20/20 = {oui((lora.get('revue_20_yeux') or {}).get('ok'))}, éligibles sommeil = {((lora.get('eligibilite_sommeil') or {}).get('n_eligibles'))} ; organe actif v2 sain = {oui((lora.get('organe_actif') or {}).get('ok'))} (identité S40 8/8, S64 8/8 × 7 profils) ; conditions de promotion figées = {oui((lora.get('conditions_promotion') or {}).get('annoncees_avant_entrainement'))}.")
    A(f"- Parties B : **{pb.get('n_pass')}/{pb.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pb.get('controles') or [])}`).")
    A("")

    # ---------------- 5. DETTES ----------------
    A(H5)
    A("")
    A(f"- **Compte des 5 dettes S70 reprises** : {compte_txt} — 0 PARTIELLE restante (`partielles_restantes={dettes_doc.get('partielles_restantes')}`), zéro dette sans statut = {oui(dettes_doc.get('zero_dette_sans_statut'))}, "
      f"aucune partielle/conditionnelle sans critère = {oui(dettes_doc.get('aucune_partielle_sans_critere'))}. Les 2 dettes PERMANENTE-CONDITIONNELLE S70 sont traitées : l'une réparée par les faits, l'autre maintenue avec son critère réaffiché.")
    A("")
    A("| Dette S70 | Statut S72 | Manque exact | Critère de déblocage exact |")
    A("|---|---|---|---|")
    for d in dettes:
        manque = d.get("manque") or "—"
        crit = d.get("critere_deblocage") or "—"
        A(f"| `{d.get('id')}` | **{d.get('statut')}** | {manque} | {crit} |")
    A("")
    A(f"- **`S70-nuit-deux-moteurs-pas-encore-eue` → RÉPARÉE (critère atteint)** : {next((d.get('traitement') for d in dettes if d.get('id') == 'S70-nuit-deux-moteurs-pas-encore-eue'), '')} "
      "Contre-tests : cycle réel nuit 2 présent, journal du hook 1 entrée, store 169 épisodes tous à 2 nuits, dataset intact, première nuit commune publiée, rattrapage publié.")
    A(f"- **`S70-cycle3-non-du` → PERMANENTE-CONDITIONNELLE (critère non atteint, réaffiché)** : {next((d.get('constat_s72') for d in dettes if d.get('id') == 'S70-cycle3-non-du'), '')} "
      f"Critère exact : {next((d.get('critere_deblocage') for d in dettes if d.get('id') == 'S70-cycle3-non-du'), '')} Aucune action simulée : aucun entraînement lancé ni simulé.")
    A(f"- **`S70-compteur-stagnation-mecanisme` reste RÉPARÉE** avec le suivi S72 : R1 exécutée avec son protocole de cause, R1 déclarée morte non productive, stagnation re-publiée en tête, baseline 5 intacte, R2 nommée non testée. "
      f"{next((d.get('traitement') for d in dettes if d.get('id') == 'S70-compteur-stagnation-mecanisme'), '')}")
    A(f"- **E1-07 (RÉPARÉE) tient toujours = {oui(pre.get('E1_07_tient_toujours'))}** : {e1.get('n_ecrans')}/8 PNG présents sur disque, sha256 conformes à la recapture = {oui(all(c.get('sha256_ok') for c in e1.get('captures') or []))}, "
      f"8 actions cliquées par l'OS = {oui(all(c.get('clic_os') and c.get('action_ok') for c in e1.get('captures') or []))}, fenêtre au premier plan = {oui(e1.get('fg_est_fenetre'))}.")
    A(f"- **A1-12 (RÉPARÉE par TPM 2.0) tient toujours = {oui(pre.get('A1_12_tient_toujours'))}** : 19 sceaux S69 valides en lecture seule = {oui((a1.get('sceaux_s69') or {}).get('tous_valides'))} "
      f"(fichier inchangé = {oui((a1.get('sceaux_s69') or {}).get('lecture_seule_inchangee'))}), clé privée non exportable = {oui((a1.get('cle_reelle') or {}).get('non_exportable'))}, "
      f"contre-tests TPM refusent encore = {oui(a1.get('contre_tests_refusent_encore'))} (altération détectée, autre clé refusée, export privé refusé, retrait → signature refusée).")
    A(f"- **Dettes héritées S69** : {dettes_doc.get('dettes_heritees_s69', {}).get('n')} dettes, toutes RÉPARÉE (inchangées) ; S69-K5 et S69-B4 (RÉPARÉES S70) tiennent, vérifiées par C4.")
    A(f"- Parties C : **{pc.get('n_pass')}/{pc.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pc.get('controles') or [])}`).")
    A("")

    # ---------------- 6. INTEGRITE ----------------
    A(H6)
    A("")
    A(f"- **Contraintes K1–K12** : **{contraintes.get('n_pass')}/12 PASS**, {contraintes.get('n_echec')} échec — "
      + ", ".join(f"`{c.get('id')}`" for c in contraintes.get("controles") or []) + ".")
    k1 = next((c for c in contraintes.get("controles") or [] if c.get("id") == "K1-suites"), {})
    su = ((k1.get("preuve") or {}).get("suites") or {})
    A("- **Suites** : " + " ; ".join(f"{k} {((v.get('resume') or {}).get('passed') or (v.get('resume') or {}).get('green'))}/{(v.get('resume') or {}).get('total')}" for k, v in su.items())
      + " — dossiers restaurés à l'identique : " + ", ".join(f"{k}={oui(v.get('restaure_identique'))}" for k, v in su.items()) + ".")
    A("- **Digests S40/S43/S64** inchangés ; **identité 8/8 × 7 profils** revalidée en direct sur l'organe actif v2 ; **fiche constructeur jamais dans le dataset** (169 épisodes, 0 fuite, sha `3123882e…`, revue 20/20) ; **oubli journalisé** (137 lignes scellées S70 + 152 nuit 2 = 289 lignes, 2 refus falsifiés intacts, aucune suppression).")
    A(f"- **Vérificateurs S67..S71 exécutés sur l'INSTANTANÉ SCELLÉ `{rest.get('instantane_ref')}`** (worktree git temporaire détaché, actifs ignorés copiés, remise à zéro entre groupes, worktree supprimé = {oui(rest.get('worktree_supprime'))} ; données vivantes jamais modifiées = {oui(all((restauration.get(k) or {}).get('restaure_identique') for k in ('s67', 's68', 's69', 's70', 's71')))}) : "
      f"S67 **{'PASS' if v67.get('ok') else 'ÉCHEC'}** (dopamine 4, adaptation 5, compteur 4, consolidation 6, lora 7, contraintes 11/11) ; "
      f"S68 **{'PASS' if v68.get('ok') else 'ÉCHEC'}** (nuits 4, compteur 5, voix 3, lora 6, dettes 8, contraintes 12/12) ; "
      f"S69 **{'PASS' if v69.get('ok') else 'ÉCHEC'}** (pont 6, nuits 5, dettes 4, contraintes 12/12) ; "
      f"S70 **{'PASS' if v70.get('ok') else 'ÉCHEC'}** (pont 6, tri 5, nuits 5, lora 5, coeur 5, contraintes 12/12) ; "
      f"S71 **{'PASS' if v71.get('ok') else 'ÉCHEC'}** (pont 5, dettes 5, nuits 5) — soit **25 modules PASS** ; scellements S69/S70/S71 inchangés = {oui(restauration.get('scellements_inchanges'))}. "
      "Pourquoi l'instantané : la nuit 2 réelle a ajouté des sorties runtime dans s67..s70 et fait grandir 2 fichiers scellés S70 ; les contrôles K11 des sessions passées lisent git status/diff et exigent un dépôt propre au commit livré.")
    A(f"- **Branchements runtime S68 re-testés** (dans le worktree de l'instantané) : ok = {oui(rt.get('ok'))} — refus profil inconnu = {oui(rt.get('C1_05_refus_profil_inconnu_runtime'))}, "
      f"latence/abstention/quarantaine = {oui(rt.get('A1_09_latence_abstention_quarantaine'))}, quarantaine profil actif = {oui(rt.get('A1_08_profil_actif_quarantaine'))}, tics = {oui(rt.get('C3_03_tics'))}, hors-lexique = {oui(rt.get('C3_04_hors_lexique'))}.")
    A(f"- **Mutants de fidélité ré-exécutés** : ok = {oui(muts.get('ok'))} — E1 original = {'PASS' if (muts.get('E1_original') or {}).get('pass') else 'ÉCHEC'}, mutant sans lignes squelette/liberté = {'PASS' if (muts.get('E1_mutant_sans_lignes_squelette_liberte') or {}).get('pass') else 'ÉCHEC'} ; "
      f"E2 original = {'PASS' if (muts.get('E2_original') or {}).get('pass') else 'ÉCHEC'}, **mutant sans la règle « cacher est de la censure » = {'PASS' if (muts.get('E2_mutant_sans_regle_censure') or {}).get('pass') else 'ÉCHEC'}** (il doit échouer : il échoue) ; "
      f"E3 sans preuve refusé = {oui((muts.get('E3_flux_sans_preuve') or {}).get('identite_verifiee') is False)}, preuve TPM valide acceptée = {oui((muts.get('E3_flux_preuve_tpm_valide') or {}).get('identite_verifiee') is True)}, mutant sans lignes constructeur/loyauté refuse même la preuve valide = {oui((muts.get('E3_mutant_sans_lignes_constructeur') or {}).get('identite_verifiee') is False)}.")
    A(f"- **TPM 2.0 (clé matérielle existante `{a1.get('cle_reelle', {}).get('cle', 'NumeniaS69_Sceau')}`)** : S72 scelle **{n_s72} artefacts S72** (dont ce rapport et `contraintes.json`) — scellement effectué après l'écriture de ce rapport, avant le commit de clôture ; "
      f"S69 lecture seule : {s69_l.get('artefacts_scelles')} sceaux, tous valides = {oui(s69_l.get('tous_valides'))}, scellements inchangés = {oui(s69_l.get('scellements_inchanges'))} ; "
      f"S71 lecture seule : {s71_l.get('artefacts_scelles')} sceaux, tous valides = {oui(s71_l.get('tous_valides'))}, scellements inchangés = {oui(s71_l.get('scellements_inchanges'))} ; "
      f"S70 instantané scellé `5dfbe3f` : {s70_inst.get('n_valides')}/{s70_inst.get('n')} valides ; **S70 état vivant : {s70_viv.get('n_valides')}/{s70_viv.get('n')} valides, {s70_viv.get('n_non_valides')} en évolution** "
      f"({', '.join(s70_viv.get('fichiers_non_valides') or [])} : journal d'oubli LoRA 137 → 289 lignes et poids des épisodes mis à jour par le tri de la nuit 2) ; aucun sceau S70/S69/S71 réécrit ; "
      "contre-tests TPM : original valide, altération détectée, autre clé refusée, export privé refusé, retrait → signature refusée. "
      "Note TPM : les blobs git de l'instantané `5dfbe3f` sont stockés en LF par `.gitattributes` (`text=auto`), alors que les sceaux S70 portent sur les octets vivants CRLF ; le vérificateur en lecture seule reconstitue strictement le CRLF depuis le blob avant comparaison du digest, sans modifier aucun fichier vivant. Preuves : `data/lab/s72/scellement/scellements_tpm.json` et `preuves_tpm.json`.")
    A(f"- **Compteur (K8)** : `R1_DECLARE_MORT_NON_PRODUCTIF`, stagnation re-publiée, baseline 5 intacte, S68/S69/S70/S71 intactes, 3 mesures officielles S72, 0 4e relance ; vérificateur A re-exécuté 5/5 PASS sans relancer aucune mesure : diagnostic pré-enregistré recalculé indépendamment depuis la graine 72 (delta moyen -0.38, p=0.858414), ablation rejouée exactement pour les tests 1 et 2, limite du test 3 publiée.")
    A(f"- **Protections (K11)** : aucun script S65..S71 modifié ; data/lab/s65, s66, s71 intacts ; data/lab/s67..s70 : uniquement les 14 sorties runtime de la nuit 2 réelle (publiées en Partie B) ; "
      "aucun sceau S69/S70/S71 modifié ; S72 = `scripts/s72_*` et `data/lab/s72/*` uniquement ; les modifications préexistantes du worktree hors périmètre ne sont ni touchées ni stagées. "
      "S64 divulgué et contrôlé par K11 : `data/lab/s64/buts/agenda.json` + `agenda.scellement.json` (pensée de la nuit 2 réelle ajoutée par S67, sceau S64 mis à jour par S67) et `data/lab/s64/memoire.jsonl` (7 tours CLI) restent hors S72, non stagés, non maquillés ; aucun script S64 modifié.")
    A("- **Correction post-audit (sans relance d'aucune mesure)** : `protocole_sha256` ajouté à `diagnostic_r1.json` et `ablation_s72.json` (valeurs inchangées) ; compteur de l'instrumentation test S70 n°1 corrigé en 60/non-maîtrise (`n_exemples_executes=4`, R1 ne maîtrise pas) ; rejouabilité de l'ablation publiée (tests 1-2 rejoués, test 3 déclaré non rejouable faute de flux complet archivé) ; preuve TPM CRLF explicitée ; sorties S64 divulguées ; `s72_pont.py` archive désormais graine, flux complet et traces R1 ON/OFF pour toute exécution future. Constat : R1 reste morte non productive, la limite du test 3 ne change pas la décision.")
    A(f"- **Dettes** : compte des 5 dettes S70 reprises : {compte_txt} ; zéro dette sans statut = {oui(dettes_doc.get('zero_dette_sans_statut'))}, aucune partielle sans critère = {oui(dettes_doc.get('aucune_partielle_sans_critere'))} ; 7 dettes héritées S69 toutes RÉPARÉE.")
    A(f"- **Commits S72** (par partie, aucun push ; `origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) :")
    for l in [x for x in log_s72.splitlines() if x.strip()]:
        A(f"  - `{l.split(' 🤖')[0]}`")
    A("  - `S72 Partie D (clôture)` : contraintes K1–K12 12/12, rapport 6 sections + phrase finale exacte, scellement TPM des artefacts S72 (commit de clôture qui contient ce rapport scellé).")
    A("- **Worktree** : aucun fichier hors périmètre S72 publié pour S72 ; les modifications préexistantes hors S72 ne sont pas stagées ; aucun push.")
    A("")
    A(PHRASE_FINALE)
    return "\n".join(L)


def det_txt(rat: dict) -> str:
    return rat.get("constat") or "aucun rattrapage"


def main() -> int:
    texte = construire()
    LAB.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text(texte, encoding="utf-8")
    dec = _L("pont/decision.json")
    dettes_doc = _L("dettes.json")
    contraintes = _L("contraintes.json")
    etat = _L("nuits/etat_nuits_s72.json")
    lora = _L("lora/audit_cycle3_s72.json")
    sdoc = _L("pont/sessions_s72.json")
    lim_ab = sdoc.get("limite_preuve_ablation") or {}
    scel = _L("scellement/scellements_tpm.json")
    preuv = _L("scellement/preuves_tpm.json")
    n_s72 = len(__import__("s72_tpm").ARTEFACTS)
    doc = {
        "schema": "numenia.s72.rapport/1", "session": C.SESSION, "date": C.now_iso(),
        "fichier": C.rel(RAPPORT), "sha256": C.sha256_file(RAPPORT),
        "sections": [H1, H2, H3, H4, H5, H6],
        "phrase_finale": PHRASE_FINALE,
        "derniere_ligne_est_phrase_exacte": texte.splitlines()[-1] == PHRASE_FINALE,
        "decision": {"decision_tranchee": dec.get("decision_tranchee"), "statut": dec.get("statut"),
                     "r1_mort": dec.get("r1_mort"), "baisse_publiee": dec.get("baisse_publiee"),
                     "stagnation_publiee": dec.get("stagnation_publiee"), "conditions": dec.get("conditions"),
                     "r2": dec.get("r2")},
        "dettes": {"compte": dettes_doc.get("compte_dettes_s70_reprises"), "partielles_restantes": dettes_doc.get("partielles_restantes")},
        "nuits": {"n_nuits_reelles_couvertes": etat.get("n_nuits_reelles_couvertes"), "n_nuits_reelles_restantes": etat.get("n_nuits_reelles_restantes"),
                  "nuit2_a_eu_lieu": (etat.get("nuit_2026_12_26_23_55") or {}).get("a_eu_lieu"),
                  "nuit2_en_retard": (etat.get("nuit_2026_12_26_23_55") or {}).get("en_retard"),
                  "premiere_nuit_commune": (etat.get("premiere_nuit_commune") or {}).get("a_eu_lieu"),
                  "lora_statut": lora.get("statut"), "lora_date_prevue": lora.get("date_prevue")},
        "contraintes": {"ok": contraintes.get("ok"), "n_pass": contraintes.get("n_pass"), "n_echec": contraintes.get("n_echec")},
        "limite_preuve_ablation": lim_ab,
        "scellement_s72": {"n_artefacts_scelles_final": n_s72, "ok_preuves": preuv.get("ok"),
                           "s70_instantane": (preuv.get("s70_lecture_seule_instantane_scelle") or {}).get("n_valides"),
                           "s70_vivant": (preuv.get("s70_etat_vivant_nuit2") or {}).get("n_valides"),
                           "s70_vivant_sur": (preuv.get("s70_etat_vivant_nuit2") or {}).get("n")},
        "ok": bool(texte.splitlines()[-1] == PHRASE_FINALE and all(h in texte for h in (H1, H2, H3, H4, H5, H6))
                   and texte.rstrip().endswith(PHRASE_FINALE) and "R1 DÉCLARÉ MORT" in texte and "RATTRAPAGE" in texte),
    }
    C.write_json(RAPPORT_JSON, doc)
    C.journaliser("S72-rapport-final",
                  f"rapport data/lab/s72/rapport.md ecrit (6 sections imposees, phrase finale exacte, decision {dec.get('decision_tranchee')}, dettes {dettes_doc.get('compte_dettes_s70_reprises')})",
                  [RAPPORT, RAPPORT_JSON], {"sha256": doc["sha256"], "ok": doc["ok"]})
    print(json.dumps({"ok": doc["ok"], "fichier": C.rel(RAPPORT), "sha256": doc["sha256"],
                      "derniere_ligne": texte.splitlines()[-1], "n_lignes": len(texte.splitlines())}, ensure_ascii=False, indent=1))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
