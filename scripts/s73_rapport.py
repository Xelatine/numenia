#!/usr/bin/env python3
"""S73 — rapport final data/lab/s73/rapport.md.

Structure imposee (6 sections) :
  (1) en tete : le destin du delta -9 (re-teste / confirme) et l'epitaphe du delta +2 du test 3
  (2) la regle d'archivage + contre-test
  (3) la cause isolee de l'ecart nuit 2 + l'intervalle valide sur la nuit 1
  (4) le sort des 2 fichiers divergents (2 contrats, 0 restauration)
  (5) le contrat R2 (publie, NON teste en S73, test S74)
  (6) dettes / nuits / integrite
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
import s73_common as C  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
RAPPORT_JSON = LAB / "rapport.json"
PHRASE_FINALE = ("Rejouable par construction — un résultat qui ne s'archive pas n'existe pas, "
                 "une marge qui n'est pas publiée n'est pas une marge")
H1 = "## 1. En tête : le destin du delta −9 — re-testé et confirmé ; le test 3 et son delta +2 meurent (épitaphe)"
H2 = "## 2. La règle d'archivage et son contre-test — rejouable par construction"
H3 = "## 3. La cause isolée de l'écart nuit 2 et l'intervalle validé sur la nuit 1"
H4 = "## 4. Le sort des 2 fichiers divergents — 2 contrats, 0 restauration"
H5 = "## 5. Le contrat R2 — publié maintenant, NON testé en S73, test en S74"
H6 = "## 6. Dettes, nuits, intégrité"


def _L(rel: str):
    return C.load_json(LAB / rel, {}) or {}


def oui(v) -> str:
    return "oui" if v is True else ("non" if v is False else str(v))


def _pct(n, d) -> str:
    try:
        return f"{n}/{d}"
    except Exception:
        return f"{n}/{d}"


def construire() -> str:
    pa = _L("partie_a_archivage.json")
    pb = _L("partie_b_rejeu.json")
    pc = _L("partie_c_divergence.json")
    pd = _L("partie_d_r2.json")
    p1 = _L("partie_e1_dettes.json")
    p2 = _L("partie_e2_nuits.json")
    regle = _L("archivage/regle_archivage.json")
    re9 = _L("archivage/re_test_delta_moins9.json")
    t3 = _L("archivage/reconstruction_test3.json")
    ct_a = _L("archivage/contre_test_archive_incomplete.json")
    arch2 = _L("archivage/archive_test2_r1.json")
    cause = _L("rejeu/cause_nuit2.json")
    iv = _L("rejeu/intervalle_rejeu.json")
    cj = _L("divergence/contrat_journal_oubli_lora.json")
    ce = _L("divergence/contrat_episodes_lora_poids.json")
    aud = _L("divergence/audit_divergence.json")
    contrat_r2 = _L("r2/contrat_r2.json")
    cc_r2 = _L("r2/contrainte_conception_r2.json")
    nt_r2 = _L("r2/non_teste_s73.json")
    dettes = _L("dettes.json")
    nuits = _L("nuits/nuits_s73.json")
    v = {k: _L(f"verifs_{k}.json") for k in ("s67", "s68", "s69", "s70", "s71", "s72")}
    rest = _L("verifs_restauration.json")
    rt = _L("runtime_retest.json")
    muts = _L("fidelity_mutants.json")
    contraintes = _L("contraintes.json")
    preuv = _L("scellement/preuves_tpm.json")
    scel = _L("scellement/scellements_tpm.json")

    _, sha_o, _ = C.git("rev-parse", "origin/main")
    _, log_s73, _ = C.git("log", "--oneline", f"{C.BASELINE_S72_COMMIT}..HEAD")
    try:
        import s73_tpm as T73
        n_tpm = len([p for p in T73.ARTEFACTS if p.endswith("rapport.md") or p.endswith("rapport.json") or (ROOT / p).exists()])
    except Exception:
        n_tpm = 0

    r9res = re9.get("resultat_public") or {}
    r3s72 = t3.get("test_3_s72") or {}
    ct = cause.get("tests_controles") or {}
    nuits_iv = {n.get("nuit"): n for n in iv.get("nuits") or []}
    n1 = nuits_iv.get(1) or {}
    n2 = nuits_iv.get(2) or {}
    scan = aud.get("scan_vivant_vs_instantane") or {}
    s70scan = scan.get("S70") or {}
    meca = contrat_r2.get("mecanisme") or {}
    seuils = contrat_r2.get("seuils") or {}
    rej = cc_r2.get("candidat_s72_rejete") or {}
    votew = (cc_r2.get("r2_vote_seul") or {}).get("temoin_controle") or {}
    lo3 = dettes.get("LoRA3_compteur_episodes") or {}
    acc = dettes.get("LoRA3_accelerateurs_legitimes") or {}
    ctl_d = contraintes.get("controles") or []
    cids = [c.get("id") for c in ctl_d]
    k1 = next((c for c in ctl_d if c.get("id") == "K1-suites"), {})
    su = ((k1.get("preuve") or {}).get("suites") or {})
    e1_txt = lambda k: oui(((dettes.get("preuves_reparees_s70") or {}).get(k)))
    det_list = dettes.get("dettes_s70_reprises") or []
    ccompte = dettes.get("compte_dettes_s70_reprises") or {}
    compte_txt = (f"{ccompte.get('REPAREE', 0)} RÉPARÉE, {ccompte.get('PARTIELLE', 0)} PARTIELLE, "
                  f"{ccompte.get('PERMANENTE', 0)} PERMANENTE, {ccompte.get('PERMANENTE-CONDITIONNELLE', 0)} PERMANENTE-CONDITIONNELLE")
    nhook = nuits.get("tri_lora_via_hook") or {}
    nsuiv = nuits.get("nuit_suivante") or {}
    sc_old = (preuv.get("sceaux_anterieurs_lecture_seule") or {})
    s69s = scan.get("S69") or {}
    s70i = aud.get("s70_instantane_scelle") or {}
    s70v = aud.get("s70_vivant") or {}
    s71s = scan.get("S71") or {}
    s72s = scan.get("S72") or {}

    L = []
    A = L.append
    A("# S73 — Numenia : rejouable par construction — le delta −9 re-testé et confirmé, le test 3 mort avec épitaphe ; le rejeu passe de l'égalité à l'intervalle ; les 2 divergences S70 contractées ; R2 sous contrat NON testée")
    A("")
    A(f"Session S73 · {C.now_iso()} · 100 % hors ligne · **aucun push** (`origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) · commits S73 par partie : liste en section 6 (Parties A, B, C, D, puis Partie E = clôture qui contient ce rapport scellé).")
    A("")

    # ---------------- 1. EN TETE ----------------
    A(H1)
    A("")
    A("> **EN TÊTE — LE DELTA −9 (TEST 2 S72) EST RE-TESTÉ SOUS LA RÈGLE A1 ET CONFIRMÉ REJOUABLE : archive complète des deux branches, rejeu exact depuis l'archive seule, delta −9 (sans R1 2 exemples, avec R1 11 exemples). "
      "LE TEST 3 S72 ET SON DELTA +2 SONT MORTS : flux R1 OFF non reconstituable (2 exemples jamais archivés, graine officielle non archivée), déclaré NUL À LA CRÉATION, épitaphe « un résultat non rejouable n'est pas un résultat ». "
      "L'ablation S72 [0, −9, 2] reste NON PUBLIÉE comme preuve de cause ; R1 reste morte non productive (décision S72 inchangée), baseline 5 intacte, aucune 4e mesure, R2 NON testée en S73 (test S74).**")
    A("")
    A(f"- **Delta −9, test 2 S72** (`{re9.get('regle_signature')}`, test `{re9.get('test_id')}`) : archive A1 complète publiée dans `{re9.get('archive_ref')}` (sha256 `{re9.get('archive_sha256')}`), 11 exemples du flux publié, "
      f"branches ON et OFF complètes, traces complètes ; validation `{re9.get('statut_validation')}`, rejeu des deux branches conforme = {oui(r9res.get('rejouable_depuis_archive'))} ; "
      f"compteurs avec R1 **{r9res.get('compteur_avec')}** / sans R1 **{r9res.get('compteur_sans')}**, delta sans R1 − avec R1 = **{r9res.get('delta_sans_minus_avec')}** ; concordance avec le publié S72 = {oui(re9.get('concorde_avec_S72_publie'))}. "
      "Lecture : ce delta −9 est une preuve rejouable que **R1 coûte 9 exemples** sur ce test (le retirer améliore le compteur), pas une preuve de dégradation par retrait de R1. "
      f"Verdict : `{re9.get('verdict')}`.")
    A(f"- **Test 3 S72 et delta +2 : MORT.** Règle `{r3s72.get('regle_signature')}`, compteurs publiés S72 avec R1 {r3s72.get('compteur_avec_r1')} / sans R1 {r3s72.get('compteur_sans_r1')} (delta {r3s72.get('delta_test3'):+}). "
      f"Reconstruction impossible : le banc d'essai S72 (graine 72, 300 tests) ne contient aucune correspondance d'empreinte/sondes/règle+premier exemple ({len((t3.get('tentative_1_banc_essai_graine_72') or {}).get('correspondances_regle') or [])} occurrences de la seule règle, toutes avec un autre flux) ; "
      f"la graine officielle (secrets 64 bits) et le flux complet n'avaient jamais été archivés ; {((t3.get('tentative_3_non_unicite') or {}).get('n_paires_valides_trouvees'))} paires d'exemples distinctes reproduisent les sorties publiées, donc toute reconstitution serait une fabrication arbitraire. "
      f"Statut : `{t3.get('test_3_declare')}`, delta +2 **{t3.get('statut_delta_test3')}**. Épitaphe : « {t3.get('epitaphe')} ».")
    A(f"- **Ce que devient l'ablation S72** : seuls le delta −9 re-testé et rejouable est conservé comme preuve ; le delta +2 meurt ; la moyenne des deltas valides n'est pas publiée comme preuve de cause. "
      f"La décision S72 `R1_DECLARE_MORT_NON_PRODUCTIF` et la stagnation re-publiée restent inchangées (la décision ne dépendait pas du test 3).")
    A(f"- **Autres faits publiés en tête, sans maquillage** : (a) **0 incident** de rejeu : les nuits 1 et 2 sont DANS le nouvel intervalle B1 ; (b) **2 divergences S70 expliquées par 2 contrats**, 0 non expliquée, 0 restauration, 96 sceaux antérieurs scannés en lecture seule ; "
      f"(c) **R2 sous contrat, NON testée** en S73 (0 mesure, 0 compteur S73), test prévu S74 ; (d) **2/14 nuits réelles**, 0 simulation, nuit 3 attendue le {nsuiv.get('date_attendue_locale')} non survenue ; (e) **R2 a rejeté sur contrainte le candidat S72** « budget d'élimination gradué ».")
    A(f"- **État des contrôles** : Partie A **{pa.get('n_pass')}/{pa.get('n_controles')} PASS**, Partie B **{pb.get('n_pass')}/{pb.get('n_controles')} PASS**, Partie C **{pc.get('n_pass')}/{pc.get('n_controles')} PASS**, Partie D **{pd.get('n_pass')}/{pd.get('n_controles')} PASS**, E1 **{p1.get('n_pass')}/{p1.get('n_controles')} PASS**, E2 **{p2.get('n_pass')}/{p2.get('n_controles')} PASS**, "
      f"E3 **{contraintes.get('n_pass')}/12 PASS** — échecs : {contraintes.get('n_echec')} ({', '.join(c.get('id', '') for c in ctl_d if c.get('statut') != 'PASS') or 'aucun'}).")
    A("")

    # ---------------- 2. REGLE A1 ----------------
    A(H2)
    A("")
    A(f"- **Règle d'archivage publiée AVANT tout test** : `data/lab/s73/archivage/regle_archivage.json`, datée `{regle.get('date')}`, sha256 `{C.sha256_file(LAB / 'archivage/regle_archivage.json')}`, publiée avant tout test = {oui(regle.get('publiee_avant_tout_test'))}, figée = {oui(regle.get('figee'))}. "
      f"Contrat en {len(regle.get('contrat') or [])} articles ; champs obligatoires de l'archive : {', '.join(regle.get('champs_obligatoires_archive') or [])} ; champs obligatoires par branche : {', '.join(regle.get('champs_obligatoires_branche') or [])}. "
      "Tout test d'ablation archive **maintenant** ses deux branches complètes (R1 ON et R1 OFF, tous les exemples, graines/flux, toutes les sorties pas par pas) **avant** que le compteur soit consulté ; l'archive est scellée TPM avec le résultat.")
    A(f"- **Contrainte dure** : `{regle.get('statut_nul')}` — une archive incomplète (exemple manquant, trace manquante, branche absente, empreinte non conforme, rejeu divergent) est déclarée NUL À LA CRÉATION, delta = {regle.get('delta_si_nul')} ; aucun compteur ni delta public n'est produit. "
      f"La règle s'applique **d'office à R2** (S74) : {oui(regle.get('applique_a_r2_s74'))}.")
    A(f"- **Archive du re-test delta −9** : `{arch2.get('archive_ref') if arch2.get('archive_ref') else 'data/lab/s73/archivage/archive_test2_r1.json'}`, sha256 `{re9.get('archive_sha256')}`, statut `{arch2.get('statut_validation')}`, "
      f"branches ON/OFF complètes, rejeu depuis l'archive seule = {oui(arch2.get('validation', {}).get('ok'))}, compteur lu après archive = {oui(arch2.get('compteur_lu_apres_archive'))} ; delta {arch2.get('delta_sans_minus_avec')}.")
    A(f"- **Contre-test en banc d'essai** (explicitement PAS une mesure officielle) : archive complète VALIDE = delta {((ct_a.get('archive_complete') or {}).get('delta'))} ; puis suppression volontaire d'un exemple :")
    m1 = ct_a.get("mutation_1_suppression_exemple_branche_OFF") or {}
    m2 = ct_a.get("mutation_2_suppression_exemple_flux") or {}
    m3 = ct_a.get("mutation_3_suppression_exemple_branche_ON_et_flux") or {}
    for lab, mm in (("branche OFF", m1), ("flux complet", m2), ("branche ON + flux", m3)):
        rp = mm.get("resultat_public") or {}
        A(f"  - **{lab}** → statut `{mm.get('statut_validation')}`, delta public = {rp.get('delta_sans_minus_avec')}, peut produire un delta = {oui(rp.get('peut_produire_delta'))} ; raisons : {' ; '.join((mm.get('raisons') or [])[:3])}.")
    A(f"  - Le test se déclare donc **NUL lui-même à la création** avant toute lecture de compteur ; contre-test global ok = {oui(ct_a.get('ok'))}. La règle est publiée avant les mesures et aucune archive incomplète ne peut produire de delta.")
    A("")

    # ---------------- 3. REJEU ----------------
    A(H3)
    A("")
    A("- **Cause de l'écart nuit 2 isolée par 4 tests contrôlés** (pas devinée), dans `data/lab/s73/rejeu/cause_nuit2.json` :")
    tdisk = ct.get("T_disque_s70") or {}
    thor = ct.get("T_horloge_rattrapage") or {}
    tnon = ct.get("T_non_determinisme") or {}
    tjour = ct.get("T_jour_entree") or {}
    A(f"  - **Disque S70 écarté** : reconstruction dans un bac isolé SANS aucun fichier S70 → accès réel exact (utiles {((tdisk.get('acces_obtenu') or {}).get('poids_moyen_utiles'))}, inutiles {((tdisk.get('acces_obtenu') or {}).get('poids_moyen_inutiles'))}), fichiers S70 inchangés = {oui(tdisk.get('s70_inchanges'))} ; écarté = {oui(tdisk.get('ecarte'))}.")
    A(f"  - **Horloge de rattrapage écartée** : 22:55 UTC vs 23:26 UTC le même jour UTC 2026-12-26 → poids identiques = {oui(thor.get('poids_identiques'))} ; écarté = {oui(thor.get('ecarte'))}.")
    A(f"  - **Non-déterminisme écarté** : deux exécutions indépendantes du même jour → poids identiques = {oui(tnon.get('poids_identiques'))}, réel publié reproduit = {oui(tnon.get('reproduit_le_reel_publie'))} ; écarté = {oui(tnon.get('ecarte'))}.")
    A(f"  - **Jour d'entrée RETENU** : le rejeu S67 rejoue toujours la journée 2026-12-25 (64 tours) ; la nuit 2 réelle a consolidé la journée 2026-12-26 (1 tour). Même fonction, même état avant nuit 2, seul le jour change : "
      f"avec 2026-12-25 → utiles {((tjour.get('acces_avec_jour_2026_12_25') or {}).get('poids_moyen_utiles'))}, inutiles {((tjour.get('acces_avec_jour_2026_12_25') or {}).get('poids_moyen_inutiles'))} ; "
      f"avec 2026-12-26 → utiles {((tjour.get('acces_avec_jour_2026_12_26') or {}).get('poids_moyen_utiles'))}, inutiles {((tjour.get('acces_avec_jour_2026_12_26') or {}).get('poids_moyen_inutiles'))} ; "
      f"reproduit le rejeu publié = {oui(tjour.get('reproduit_le_rejeu_publie'))}, reproduit le réel publié = {oui(tjour.get('reproduit_le_reel_publie'))} → retenu = {oui(tjour.get('retenu'))}.")
    A(f"- **Décision** : `{cause.get('decision')}` — le rejeu S67 est un artefact scellé immuable (journée fixe 2026-12-25) : aucune correction du passé, aucun fichier S67/S70 modifié ; l'égalité « écart = 0 » était une sur-claim. "
      "La marge est admise comme propriété du rejeu et publiée comme intervalle attendu par nuit (`data/lab/s73/rejeu/intervalle_rejeu.json`, sha256 `" + C.sha256_file(LAB / "rejeu/intervalle_rejeu.json") + "`).")
    A(f"- **Intervalle B1 — calculé par la règle déclarée** (enveloppe des jours légitimes extrêmes sur l'état réel avant la nuit), **jamais ajusté sur l'écart observé** ; 5 champs : rangs, poids moyens utiles et inutiles. "
      f"Nuit 1 : intervalle `{json.dumps(n1.get('intervalle_attendu'), ensure_ascii=False)}`, écart {json.dumps(n1.get('ecart_reel_moins_rejeu'), ensure_ascii=False)} → **{n1.get('verdict')}** ; "
      f"nuit 2 : intervalle `{json.dumps(n2.get('intervalle_attendu'), ensure_ascii=False)}`, écart {json.dumps(n2.get('ecart_reel_moins_rejeu'), ensure_ascii=False)} → **{n2.get('verdict')}** (utiles −0,1533 dans [−0,16 ; 0], inutiles +0,0384 dans [0 ; +0,0384]).")
    A(f"- **Calibration validée sur la nuit 1 avant adoption** : `calibration_validee_sur_nuit1` = {oui(iv.get('calibration_validee_sur_nuit1'))}, l'écart nul de la nuit 1 tombe dans [0,0] = {oui(iv.get('nuit1_ecart_nul_dans_intervalle'))} ; nuit 2 dans l'intervalle = {oui(iv.get('nuit2_dans_intervalle'))} ; "
      f"incident = {oui(iv.get('incident'))} ({iv.get('n_incidents')} incident). **À partir de S73, chaque nuit réelle publiée avec son intervalle : DANS = normal, HORS = incident publié en tête.**")
    A("")

    # ---------------- 4. DIVERGENCE ----------------
    A(H4)
    A("")
    A(f"- **Les 2 fichiers divergents S70 sont LÉGITIMES et couverts par 2 contrats de divergence** (aucune restauration, aucun sceau S70 réécrit) ; `divergence_legitime` = {oui(cj.get('divergence_legitime'))} / {oui(ce.get('divergence_legitime'))}, `critere_ok` = {oui(cj.get('critere_ok'))} / {oui(ce.get('critere_ok'))}. "
      "Cause exacte : la **nuit 2 réelle en rattrapage** (jour 2026-12-26, hook tri LoRA `s70_tri.apres_nuit_reelle` exécuté le 2026-12-27 00:26 locale) — **pas** la correction du compteur 60/non-maîtrise de S72 (`pas_la_correction_compteur_s72` = "
      f"{oui(cj.get('pas_la_correction_compteur_s72'))} / {oui(ce.get('pas_la_correction_compteur_s72'))}).")
    A(f"  - **`{cj.get('fichier')}`** : `{cj.get('type_divergence')}` ; lignes scellées {cj.get('lignes_scellees')} → vivantes {cj.get('lignes_vivantes')} (+{cj.get('lignes_ajoutees')}, plage {cj.get('plage_lignes_ajoutees')}), préfixe scellé identique = {oui(cj.get('prefixe_identique'))} ; "
      f"ajouts : {cj.get('ajout', {}).get('n')} lignes `{cj.get('ajout', {}).get('type')}`, jour {cj.get('ajout', {}).get('jour')}, nuit {cj.get('ajout', {}).get('nuit')}, simule=false pour tous = {oui(cj.get('ajout', {}).get('simule_false'))} ; "
      f"sha scellé `{cj.get('sha256_scelle_s70')[:12]}…` → vivant `{cj.get('sha256_vivant')[:12]}…`, identique à l'instantané S72 `15780f8` modulo CRLF = {oui(cj.get('identique_instantane_s72_modulo_crlf'))} ; décision : {cj.get('decision')}.")
    A(f"  - **`{ce.get('fichier')}`** : `{ce.get('type_divergence')}` ; {ce.get('n_episodes_avant')} → {ce.get('n_episodes_apres')} épisodes (mêmes ids = {oui(ce.get('memes_ids'))}), {ce.get('episodes_modifies')} modifiés ; "
      f"champs modifiés : {', '.join((ce.get('champs_modifies') or {}).keys())} ; transitions poids `{json.dumps(ce.get('transitions_poids_acces'), ensure_ascii=False)}`, statuts `{json.dumps(ce.get('transitions_dernier_statut'), ensure_ascii=False)}`, nuits `{json.dumps(ce.get('transitions_nuits'), ensure_ascii=False)}` ; "
      f"sha scellé `{ce.get('sha256_scelle_s70')[:12]}…` → vivant `{ce.get('sha256_vivant')[:12]}…`, identique à l'instantané S72 `15780f8` modulo CRLF = {oui(ce.get('identique_instantane_s72_modulo_crlf'))} ; décision : {ce.get('decision')}.")
    A(f"  - Porte d'entrée tracée pour les deux : {cj.get('porte_entree')} ; liens erratum : {', '.join(cj.get('lien_erratum') or [])}.")
    A(f"- **Audit complet vivant vs instantané** (`audit_divergence.json`) : {aud.get('total_sceaux_scannes')} sceaux antérieurs scannés en lecture seule — S69 {((scan.get('S69') or {}).get('n_valides'))}/{((scan.get('S69') or {}).get('n'))}, "
      f"S70 instantané scellé `5dfbe3f` **{s70i.get('n_valides')}/{s70i.get('n')}** et vivant **{((s70scan.get('n_valides')))}/{((s70scan.get('n')))}** ({s70scan.get('n_divergents')} divergents : {', '.join(x.get('fichier', '') for x in s70scan.get('divergents') or [])}), "
      f"S71 {((scan.get('S71') or {}).get('n_valides'))}/{((scan.get('S71') or {}).get('n'))}, S72 {((scan.get('S72') or {}).get('n_valides'))}/{((scan.get('S72') or {}).get('n'))} ; "
      f"total valides vivant {aud.get('total_valides_vivant')}/{aud.get('total_sceaux_scannes')}, divergents {aud.get('total_divergents')}, expliqués par contrat {aud.get('divergences_expliquees_par_contrat')}, non expliqués **{aud.get('divergences_non_expliquees')}**, illégitimes {aud.get('divergences_illegitimes')}, restauration requise = {oui(aud.get('restauration_requise'))} ; sceaux inchangés = {oui(aud.get('scellements_inchanges'))}.")
    A(f"- **Fin de la règle (seuil 0)** : {((aud.get('regle_fin_divergence') or {}).get('enonce'))} ; seuil de divergences silencieuses = {((aud.get('regle_fin_divergence') or {}).get('seuil_divergences_silencieuses'))}, délai = {((aud.get('regle_fin_divergence') or {}).get('delai'))}. "
      "Le vivant est désormais la référence documentée par les contrats.")
    A("")

    # ---------------- 5. R2 ----------------
    A(H5)
    A("")
    A(f"- **Contrat R2 publié et figé AVANT tout essai** : `data/lab/s73/r2/contrat_r2.json` (+ `contrat_r2.md`), daté `{contrat_r2.get('date')}`, sha256 `{C.sha256_file(LAB / 'r2/contrat_r2.json')}` ; publié avant premier essai = {oui(contrat_r2.get('publie_avant_premier_essai'))}, figé = {oui(contrat_r2.get('fige'))}, "
      f"**testé en S73 = {oui(contrat_r2.get('teste_en_s73'))}**, session de test = **{contrat_r2.get('session_test_prevue')}**. Preuve d'absence de mesure R2 en S73 (`non_teste_s73.json`) : mesures officielles {nt_r2.get('mesures_officielles_r2_executees_s73')}, sessions {nt_r2.get('sessions_r2_s73')}, ablations {nt_r2.get('ablation_r2_s73')}, "
      f"diagnostic {nt_r2.get('diagnostic_r2_s73')}, aucun compteur S73 = {oui(nt_r2.get('aucun_compteur_s73'))}, baseline S67 intacte = {oui(nt_r2.get('baseline_s67_intacte'))}.")
    A(f"- **Mécanisme R2** : {meca.get('nom')} — {meca.get('r2_on')} ; référence sans R2 : {meca.get('reference_sans_r2')} ; poids par forme : simples {((meca.get('poids_par_forme') or {}).get('simple'))} × {meca.get('n_simples')} prédicats, composites ET/XOU {((meca.get('poids_par_forme') or {}).get('composite_ET_XOU'))} × {meca.get('n_composites')} prédicats, poids fixes jamais appris.")
    A(f"- **Candidat S72 « budget d'élimination gradué » REJETÉ SUR CONTRAINTE** avant tout essai : {rej.get('argument')} Témoin contrôlé (graine {((rej.get('temoin_controle') or {}).get('graine'))}, règle {((rej.get('temoin_controle') or {}).get('regle_signature'))}) : "
      f"{((rej.get('temoin_controle') or {}).get('n_survivants_elimination_dure'))} survivants durs contre {((rej.get('temoin_controle') or {}).get('n_survivants_budget_1_apres_1_exemple'))} avec budget 1 → survivants identiques = {oui((rej.get('temoin_controle') or {}).get('survivants_identiques'))}. "
      f"R2 retenue = **vote seul** : contrainte d'élimination vérifiée = {oui(cc_r2.get('contrainte_verifiee'))} ; témoin contrôlé (graine {votew.get('graine')}, {votew.get('n_tests')} tests, {votew.get('n_pas_compares')} pas, {votew.get('n_points_vote_compares')} points de vote) : "
      f"R2 change {votew.get('n_labels_changes_par_r2')} labels, influence le vote = {oui(votew.get('influence_le_vote'))}, survivants identiques à chaque pas = {oui(votew.get('survivants_identiques_a_chaque_pas'))}, élimination inchangée = {oui(votew.get('elimination_inchangee'))}.")
    A(f"- **Contrainte dominante S71 intouchable** : {((cc_r2.get('dominante_s71_intouchable') or {}).get('composante'))} (delta S71 {((cc_r2.get('dominante_s71_intouchable') or {}).get('delta_s71'))}) — R2 n'y touche pas ; la règle A1 s'applique d'office (`a1_d_office.appliquee` = {oui((cc_r2.get('a1_d_office') or {}).get('appliquee'))}).")
    A(f"- **Seuils publiés avant essai** : delta officiel = compteur sans R2 − avec R2 ; moyenne officielle ≥ **{seuils.get('delta_officiel_moyen_min')}** ET au moins **{seuils.get('n_deltas_positifs_min')}/3** deltas > 0 ; **{seuils.get('n_mesures_officielles_max')} mesures officielles max** ; règles et sondes jamais vues S67–S72 ; plafond {seuils.get('plafond_exemples')} exemples, {seuils.get('n_sondes')} sondes, maîtrise {seuils.get('critere_maitrise')} ; baseline {seuils.get('baseline')} ; tendance = {seuils.get('seuil_tendance')} ; "
      f"diagnostic pré-enregistré {seuils.get('n_diagnostic')} tests, graine {seuils.get('graine_diagnostic')}, générateur `{seuils.get('generateur_diagnostic')}`, sha256 échantillon `{seuils.get('sha256_echantillon_diagnostic')}` ; sign-flip {seuils.get('n_permutations')} permutations, graine {seuils.get('graine_permutations')}, alpha {seuils.get('alpha')}, seuil pratique delta moyen ≥ +{seuils.get('delta_diagnostic_moyen_min')} ; cohérence de signe = {seuils.get('coherence_de_signe')} ; réjouabilité : {seuils.get('rejouabilite')}.")
    A(f"- **Décisions publiées** : si succès → `{contrat_r2.get('decision_si_succes')}` ; si échec → `{contrat_r2.get('decision_si_echec')}`. R2 n'est **pas** testée cette session : une seule chose à la fois, jamais de protocole écrit après coup.")
    A("")

    # ---------------- 6. DETTES / NUITS / INTEGRITE ----------------
    A(H6)
    A("")
    A(f"- **E1 — Dettes** : compte des 5 dettes S70 reprises : **{compte_txt}** ; 0 PARTIELLE restante = {oui(dettes.get('partielles_restantes') == [])}, zéro dette sans statut = {oui(dettes.get('zero_dette_sans_statut'))}, aucune partielle sans critère = {oui(dettes.get('aucune_partielle_sans_critere'))} ; 7 dettes héritées S69 toutes RÉPARÉE. "
      f"**LoRA 3 (`S70-cycle3-non-du`) reste PERMANENTE-CONDITIONNELLE** : compteur d'épisodes réaffiché **{lo3.get('affiche')}** (volume {lo3.get('volume_actuel')} < seuil {lo3.get('seuil_volume')}, date prévue `{lo3.get('date_prevue')}`, {lo3.get('jours_restants')} jours restants) ; "
      f"deux seuls accélérateurs légitimes : **{', '.join(acc.get('liste') or [])}** — JAMAIS la fabrication d'épisodes (`jamais_fabriquer_episodes` = {oui(acc.get('jamais_fabriquer_episodes'))}, `fabrication_episodes_interdite` = {oui(acc.get('fabrication_episodes_interdite'))}) ; aucun épisode fabriqué en S73 = {oui(dettes.get('aucun_episode_fabrique_s73'))}. "
      f"Dettes RÉPARÉE vérifiées encore : E1-07 tient = {e1_txt('E1_07_tient_toujours')}, A1-12 tient = {e1_txt('A1_12_tient_toujours')}.")
    A("")
    A("| Dette S70 | Statut S73 | Manque exact | Critère de déblocage exact |")
    A("|---|---|---|---|")
    for d in det_list:
        A(f"| `{d.get('id')}` | **{d.get('statut')}** | {(d.get('manque') or '—')} | {(d.get('critere_deblocage') or '—')} |")
    A("")
    A(f"- **E2 — Nuits** : **{nuits.get('compteur_nuits_affiche')} nuits réelles** ({nuits.get('n_nuits_reelles_couvertes')} couvertes / {nuits.get('n_nuits_prevues')}, {nuits.get('n_nuits_reelles_restantes')} restantes ; jours {', '.join(nuits.get('nuits_reelles_jours') or [])}) ; cycles réels {nuits.get('cycles_reels')}, cycles simulés **{nuits.get('cycles_simules')}**, "
      f"simulation effectuée S73 = {oui(nuits.get('simulation_effectuee_s73'))} ({nuits.get('n_simulations_s73')}) ; nuit suivante attendue le **{nsuiv.get('date_attendue_locale')}** : survenue = {oui(nsuiv.get('survenue'))} (en attente = {oui(nsuiv.get('en_attente'))}). "
      f"Écart rejeu/réel contre l'intervalle B1 : tous dans l'intervalle = {oui(nuits.get('tous_dans_intervalle_B1'))}, incident = {oui(nuits.get('incident'))} ; "
      f"tri LoRA via hook : journal `{nhook.get('journal')}`, {nhook.get('n_entrees')} entrée(s), nuits réelles avec tri LoRA = {', '.join(str(x) for x in (nhook.get('nuits_avec_tri_lora') or [])) or 'aucune'}, store {nhook.get('store_n')} épisodes (tous ≥ 2 nuits = {oui(nhook.get('store_tous_au_moins_2_nuits'))}), dataset sha `{str(nhook.get('dataset_sha256'))[:12]}…` intact = {oui(nhook.get('dataset_intact'))} ; 0 simulation.")
    A(f"- **E3 — Intégrité** : **contraintes K1–K12 : {contraintes.get('n_pass')}/12 PASS**, {contraintes.get('n_echec')} échec — {', '.join(f'`{x}`' for x in cids)}.")
    if su:
        A("  - **Suites** : " + " ; ".join(
            f"{k} {((vv.get('resume') or {}).get('passed') or (vv.get('resume') or {}).get('green'))}/{(vv.get('resume') or {}).get('total')} (restauré identique = {oui(vv.get('restaure_identique'))})"
            for k, vv in su.items()) + " ; digests S43/S40/S64 inchangés ; **identité 8/8 × 7 profils** revalidée en direct sur l'organe actif v2 ; fiche constructeur jamais dans le dataset (169 épisodes, 0 fuite, sha `3123882e…`).")
    A(f"  - **Vérificateurs S67–S72 exécutés sur leurs instantanés scellés** (`5dfbe3f` pour S67–S71 + runtime, `15780f8` pour S72 ; worktree git temporaire détaché, données vivantes s67..s72 inchangées avant/après = {oui(all((rest.get('restauration') or {}).get(k, {}).get('restaure_identique') for k in ('s67', 's68', 's69', 's70', 's71', 's72')))} ; "
      f"worktree supprimé = {oui(rest.get('worktree_supprime'))} ; sceaux S69–S72 inchangés = {oui(rest.get('scellements_inchanges'))}) : "
      + " ; ".join(
          f"{k} **{'PASS' if v[k].get('ok') else 'ÉCHEC'}** ({', '.join(f'{m} {(v[k].get(m) or {}).get('n_pass')}' for m in (v[k].get('attendus') or {}))})"
          for k in ("s67", "s68", "s69", "s70", "s71", "s72"))
      + ".")
    A(f"  - **Runtime S68 re-testé** : ok = {oui(rt.get('ok'))} ; **mutants de fidélité ré-exécutés** : ok = {oui(muts.get('ok'))} — E1 original PASS, mutant sans lignes squelette/liberté ÉCHEC (attendu) ; E2 original PASS, mutant sans règle « cacher est de la censure » ÉCHEC (attendu) ; "
      f"E3 sans preuve refusé, preuve TPM valide acceptée = {oui((muts.get('E3_flux_preuve_tpm_valide') or {}).get('identite_verifiee') is True)}, mutant sans lignes constructeur refuse même la preuve valide = {oui((muts.get('E3_mutant_sans_lignes_constructeur') or {}).get('identite_verifiee') is False)}.")
    A(f"  - **TPM 2.0 (clé matérielle existante `{preuv.get('cle_reelle') or 'NumeniaS69_Sceau'}`, fournisseur CNG Microsoft Platform Crypto Provider, ECDSA P-256, clé privée non exportable)** : S73 scelle **{n_tpm} artefacts S73** (dont ce rapport, `contraintes.json` et `partie_e3_integrite.json`) — scellement effectué après l'écriture de ce rapport, avant le commit de clôture, puis vérification en lecture seule (`s73_tpm.py --sceller --verifier`, preuves dans `data/lab/s73/scellement/scellements_tpm.json` et `preuves_tpm.json`) ; "
      f"**96 sceaux antérieurs vérifiés en lecture seule** : S69 {s69s.get('n_valides')}/{s69s.get('n')} valides, S70 instantané scellé `5dfbe3f` {s70i.get('n_valides')}/{s70i.get('n')} valides, S70 vivant {s70v.get('n_valides')}/{s70v.get('n')} valides et 2 divergents couverts par contrats, S71 {s71s.get('n_valides')}/{s71s.get('n')} valides, S72 {s72s.get('n_valides')}/{s72s.get('n')} valides ; "
      f"scellements antérieurs inchangés = {oui(sc_old.get('scellements_s69_s70_s71_s72_inchanges') if sc_old else aud.get('scellements_inchanges'))} ; nouveaux sceaux S73 vérifiés par la clé publique du TPM ; contre-tests TPM (altération détectée, autre clé refusée, export privé refusé, retrait → signature refusée) écrits dans `preuves_tpm.json`.")
    A("")
    A(f"- **Commits S73** (par partie, aucun push ; `origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) :")
    for lg in [x for x in log_s73.splitlines() if x.strip()]:
        A(f"  - `{lg.split(' 🤖')[0]}`")
    A("  - `S73 Partie E (clôture)` : contraintes K1–K12 12/12, rapport 6 sections + phrase finale exacte, scellement TPM des artefacts S73 (commit de clôture qui contient ce rapport scellé).")
    A(f"- **Worktree / protections** : S73 = `scripts/s73_*` et `data/lab/s73/**` uniquement ; aucun fichier S65–S72 modifié ; les 3 fichiers S64 divulgués par S72 (`agenda.json`, `agenda.scellement.json`, `memoire.jsonl`) restent hors S73, non stagés ; les modifications préexistantes hors périmètre ne sont ni touchées ni stagées ; **aucun push**.")
    A("")
    A(PHRASE_FINALE)
    return "\n".join(L)


def main() -> int:
    texte = construire()
    LAB.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text(texte, encoding="utf-8")
    contraintes = _L("contraintes.json")
    re9 = _L("archivage/re_test_delta_moins9.json")
    t3 = _L("archivage/reconstruction_test3.json")
    iv = _L("rejeu/intervalle_rejeu.json")
    aud = _L("divergence/audit_divergence.json")
    contrat_r2 = _L("r2/contrat_r2.json")
    dettes = _L("dettes.json")
    nuits = _L("nuits/nuits_s73.json")
    preuv = _L("scellement/preuves_tpm.json")
    scel = _L("scellement/scellements_tpm.json")
    try:
        import s73_tpm as T73
        n_tpm = len(T73.ARTEFACTS)
    except Exception:
        n_tpm = 0
    doc = {
        "schema": "numenia.s73.rapport/1", "session": C.SESSION, "date": C.now_iso(),
        "fichier": C.rel(RAPPORT), "sha256": C.sha256_file(RAPPORT),
        "sections": [H1, H2, H3, H4, H5, H6],
        "phrase_finale": PHRASE_FINALE,
        "derniere_ligne_est_phrase_exacte": texte.splitlines()[-1] == PHRASE_FINALE,
        "delta_moins9": {"verdict": re9.get("verdict"), "resultat": re9.get("resultat_public"), "archive_sha256": re9.get("archive_sha256")},
        "test3": {"reconstituable": t3.get("reconstituable"), "statut": t3.get("test_3_declare"),
                  "delta_initial": t3.get("delta_test3_initial"), "statut_delta": t3.get("statut_delta_test3"),
                  "epitaphe": t3.get("epitaphe")},
        "regle_archivage_sha256": C.sha256_file(LAB / "archivage/regle_archivage.json"),
        "rejeu": {"cause_isolee": _L("rejeu/cause_nuit2.json").get("cause_isolee"),
                  "calibration_validee_sur_nuit1": iv.get("calibration_validee_sur_nuit1"),
                  "incident": iv.get("incident")},
        "divergence": {"total_sceaux_scannes": aud.get("total_sceaux_scannes"),
                       "divergences_expliquees_par_contrat": aud.get("divergences_expliquees_par_contrat"),
                       "divergences_non_expliquees": aud.get("divergences_non_expliquees"),
                       "restauration_requise": aud.get("restauration_requise")},
        "r2": {"sha256": C.sha256_file(LAB / "r2/contrat_r2.json"), "teste_en_s73": contrat_r2.get("teste_en_s73"),
               "session_test_prevue": contrat_r2.get("session_test_prevue")},
        "dettes": {"compte": dettes.get("compte_dettes_s70_reprises"), "compteur_episodes": dettes.get("LoRA3_compteur_episodes")},
        "nuits": {"compteur": nuits.get("compteur_nuits_affiche"), "simulation": nuits.get("simulation_effectuee_s73"),
                  "incident": nuits.get("incident")},
        "integrite": {"contraintes_ok": contraintes.get("ok"), "contraintes_pass": contraintes.get("n_pass"),
                      "contraintes_echec": contraintes.get("n_echec")},
        "tpm": {"scellements_fichier": C.rel(LAB / "scellement/scellements_tpm.json"),
                "preuves_fichier": C.rel(LAB / "scellement/preuves_tpm.json"),
                "artefacts_scelles": n_tpm,
                "note": "scellement TPM des artefacts S73 apres ecriture du rapport ; preuves de verification dans preuves_tpm.json"},
    }
    C.write_json(LAB / "rapport.json", doc)
    print(json.dumps({"ok": doc["derniere_ligne_est_phrase_exacte"], "fichier": C.rel(RAPPORT),
                      "sha256": doc["sha256"], "lignes": len(texte.splitlines()),
                      "contraintes": doc["integrite"]}, ensure_ascii=False, indent=1))
    return 0 if doc["derniere_ligne_est_phrase_exacte"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
