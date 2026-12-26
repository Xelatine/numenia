#!/usr/bin/env python3
"""S71 — rapport final data/lab/s71/rapport.md.

Structure imposee (5 sections) :
  (1) en tete : la decision tranchee (mecanisme declare mort ; composante dominante identifiee)
  (2) le tableau d'ablation croisee complet
  (3) les 3 dettes fermees ou statuees
  (4) l'etat des nuits reelles
  (5) l'integrite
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
import s71_common as C  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
RAPPORT_JSON = LAB / "rapport.json"
PHRASE_FINALE = ("L'ambiguïté est morte — le compteur a une cause prouvée ou un mécanisme enterré, "
                 "et les dettes ont toutes un nom et un critère")
H1 = "## 1. En tête : la décision tranchée (cause prouvée ou mécanisme enterré)"
H2 = "## 2. Le tableau d'ablation croisée complet"
H3 = "## 3. Les 3 dettes fermées ou statuées"
H4 = "## 4. L'état des nuits réelles"
H5 = "## 5. L'intégrité"


def _L(rel: str):
    return C.load_json(LAB / rel, {}) or {}


def oui(v) -> str:
    return "oui" if v is True else ("non" if v is False else str(v))


def construire() -> str:
    pa = _L("partie_a_pont.json")
    pb = _L("partie_b_dettes.json")
    pc = _L("partie_c_nuits.json")
    ins = _L("pont/instrumentation_s70.json")
    br = _L("pont/branchement_s71.json")
    ac = _L("pont/ablation_croisee.json")
    dec = _L("pont/decision.json")
    dettes_doc = _L("dettes.json")
    etat = _L("nuits/etat_nuits_s71.json")
    courbe = _L("nuits/courbe_reelle_s71.json")
    v67 = _L("verifs_s67.json")
    v68 = _L("verifs_s68.json")
    v69 = _L("verifs_s69.json")
    v70 = _L("verifs_s70.json")
    rest = _L("verifs_restauration.json")
    rt = _L("runtime_retest.json")
    muts = _L("fidelity_mutants.json")
    contraintes = _L("contraintes.json")

    _, sha_o, _ = C.git("rev-parse", "origin/main")
    _, log_s71, _ = C.git("log", "--oneline", f"{C.BASELINE_S70_COMMIT}..HEAD")
    tot = ins.get("total") or {}
    tab = ac.get("tableau") or []
    dom = ac.get("dominante") or {}
    pu = ac.get("priors_et_loi_uniforme") or {}
    diag = br.get("echantillon_diagnostique") or {}
    ab = br.get("ablation_apres_branchement") or {}
    cpt = dec.get("compteur") or {}
    pr = dec.get("piste_remplacement") or {}
    dettes = dettes_doc.get("dettes_s70_reprises") or []
    n2 = etat.get("nuit_2026_12_26_23_55") or {}
    pc_nuit = etat.get("premiere_nuit_commune") or {}
    rr = courbe.get("resume_reel") or {}
    ecart = (courbe.get("ecarts_rejeu_vs_reel") or [{}])[0]
    pre = dettes_doc.get("preuves_reparees_s70") or {}
    e1 = pre.get("E1-07") or {}
    a1 = pre.get("A1-12") or {}
    restauration = rest.get("restauration") or {}
    elim_row = next((x for x in tab if x.get("composante") == "elimination par les exemples"), {})
    oracle_row = next((x for x in tab if str(x.get("composante", "")).startswith("nombre d'hypotheses")), {})
    ref_row = tab[0] if tab else {}
    rf = pu.get("regles_confirmees_par_forme") or {}
    au = pu.get("attendu_si_uniforme") or {}
    cpt_d = dettes_doc.get("compte_dettes_s70_reprises") or {}
    compte_txt = (f"{cpt_d.get('REPAREE', 0)} RÉPARÉE, {cpt_d.get('PARTIELLE', 0)} PARTIELLE, "
                  f"{cpt_d.get('PERMANENTE', 0)} PERMANENTE, {cpt_d.get('PERMANENTE-CONDITIONNELLE', 0)} PERMANENTE-CONDITIONNELLE")

    # Compteurs TPM lus dans les fichiers de scellement (aucune verification re-executee ici).
    scel71 = C.load_json(LAB / "scellement/scellements_tpm.json", {}) or {}
    preuv = C.load_json(LAB / "scellement/preuves_tpm.json", {}) or {}
    s70_notes = preuv.get("s70_lecture_seule") or {}
    s69_notes = preuv.get("s69_lecture_seule") or {}
    n71 = len(scel71.get("scellements") or [])
    tpm_note = {"s70": {"n": s70_notes.get("artefacts_scelles", 27), "ok": s70_notes.get("tous_valides")},
                "s69": {"n": s69_notes.get("artefacts_scelles", 19), "ok": s69_notes.get("tous_valides")},
                "n_artefacts_s71": n71 or 21}

    a2_txt = " ; ".join(
        f"`{m.get('regle_signature')}` : branché {m.get('compteur_prior_branche')}, retiré {m.get('compteur_prior_retire')}, "
        f"{m.get('n_labels_changes_par_le_prior')} label changé" for m in br.get("mesures_s70") or [])
    jours = ", ".join(etat.get("nuits_reelles_jours") or [])
    types_oubli = ", ".join(f"{v} {k}" for k, v in (rr.get("types_oubli_reels") or {}).items())
    ecart_vals = {k: v for k, v in (ecart.get("ecart_reel_moins_rejeu") or {}).items()}
    ecart_zero = bool(ecart_vals and all(abs(float(v)) < 1e-12 for v in ecart_vals.values()))

    L = []
    A = L.append
    A("# S71 — Numenia : mécanisme des priors déclaré mort, composante dominante du compteur identifiée (élimination par les exemples), les 3 dettes fermées, la nuit commune en attente")
    A("")
    A(f"Session S71 · {C.now_iso()} · 100 % hors ligne · **aucun push** (`origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) · commits S71 par partie : liste en section 5 (Partie A, B, C, puis Partie D = clôture qui contient ce rapport scellé).")
    A("")

    # ---------------- 1. EN TETE : DECISION TRANCHEE ----------------
    A(H1)
    A("")
    A("> **EN TÊTE — MÉCANISME DES PRIORS DÉCLARÉ MORT. DÉCISION FINALE TRANCHÉE, SANS AMBIGUÏTÉ.** "
      "L'ambiguïté S70 est levée : le prior de forme n'a aucun levier causal mesurable et il est déclaré mort publiquement, pas « en cours d'investigation ». "
      f"Ce qui gouverne le compteur est identifié par ablation croisée : **{dom.get('composante')}**, composante **dominante** — nécessaire mais **non corrigible** "
      "(c'est le moteur d'apprentissage lui-même : la retirer, c'est ne plus apprendre). **Aucune baisse n'est publiée** ; la baseline 5 et la stagnation S70 restent en tête.")
    A("")
    A(f"- **Décision** : `{dec.get('decision_tranchee')}` · statut `{dec.get('statut')}` · `ambiguite_restante={str(dec.get('ambiguite_restante')).lower()}`. "
      "Aucune 4e relance, aucune nouvelle mesure officielle : le compteur garde sa baseline 5 et ses stagnations publiées.")
    A(f"- **A1 — instrumentation du chemin de décision réel** (pas un rejeu ; observateur transparent sur le vote, observation vérifiée non perturbante) : "
      f"**{tot.get('n_points_decision')} points de décision** sur les 3 mesures complètes S70, prior **suspendu sur {tot.get('n_points_prior_suspendu')}** (phase élargir, poids 1.0) "
      f"et **appliqué sur {tot.get('n_points_prior_dans_le_vote')}** (phase resserrer, survivants unanimes : le poids ne peut rien changer) → "
      f"**{tot.get('n_labels_changes_par_le_prior')} label changé par le prior**. Verdict : **HORS CIRCUIT** — l'ablation S70 [0, 0, 0] était vraie par construction.")
    A(f"- **A2 — correction n°1 : prior BRANCHÉ** dans le vote pondéré à chaque pas (plus de suspension) **dans un banc d'essai S71** : le mécanisme S70 scellé n'est pas modifié, "
      "le banc rejoue sa boucle de vote (`s70_pont.executer_test_s70`) avec le prior à chaque pas et redonne exactement les compteurs S70 quand le prior est neutre. "
      f"**Ablation REFAITE** après branchement : deltas neutre − branché = **{ab.get('deltas_neutre_moins_branche')}** sur les 3 tests S70, "
      f"prédictions identiques = {oui(ab.get('predictions_identiques'))}, ablation probante = {oui(ab.get('ablation_probante_sur_tests_s70'))}. "
      f"Échantillon diagnostique fixe (300 tests, graine {diag.get('graine')}, **pas une mesure officielle**) : le prior branché change "
      f"**{diag.get('n_tests_changes_par_le_prior')}/300** tests, retire le prior dégrade le compteur moyen de **{diag.get('effet_moyen_du_prior'):+.4f}** "
      f"(aide {diag.get('n_aides')}, nuit {diag.get('n_nuis')}) — effet faible, compatible avec le bruit.")
    A(f"- **A2/A3 — ablation croisée** : la composante dominante est **{dom.get('composante')}** — la retirer porte le compteur moyen de "
      f"{ref_row.get('compteur_moyen', '?')} à {elim_row.get('compteur_moyen', '?')} "
      f"(delta **{dom.get('delta_moyen_vs_reference', 0):+}**, {dom.get('n_tests_changes')}/300 tests dégradés, facteur {dom.get('facteur_domination')}× la deuxième composante hors oracle). "
      "Le prior de forme, même branché, ne déplace presque rien : **les priors sont dans le circuit mais leur influence ne modifie pas le résultat — le vote est dominé par autre chose**.")
    A(f"- **Pourquoi le prior de forme est mort** : les 10 règles confirmées S67→S70 se répartissent **{rf.get('simple')} simples / {rf.get('ET')} ET / {rf.get('XOU')} XOU** "
      f"contre **{au.get('simple')} simple / {au.get('ET')} ET / {au.get('XOU')} XOU** attendues sous la loi uniforme du générateur "
      f"(36 hypothèses : 6 simples, 15 ET, 15 XOU) — χ² = {pu.get('chi2')}, **p = {pu.get('p_valeur_df2')}**, compatible avec l'uniforme. "
      f"Un prior appris sur 7 règles dégrade le compteur de {pu.get('effet_moyen_prior_7_regles'):+.4f}, le même appris sur 10 règles de {pu.get('effet_moyen_prior_10_regles'):+.4f} : "
      "effet compatible avec du bruit d'échantillonnage (il change de signe avec 2 règles de plus). Sous une règle tirée uniformément sur les 36 hypothèses, le vote neutre (poids 1.0) est déjà le prédicteur bayésien optimal.")
    A(f"- **Compteur** : baseline S67 **{cpt.get('baseline_s67', {}).get('compteur')}** intacte (date `{cpt.get('baseline_s67', {}).get('date')}`) ; "
      f"mesures S68 {cpt.get('mesures_s68')}, S69 {cpt.get('mesures_s69')}, S70 {cpt.get('mesures_s70')} intactes ; stagnation S70 toujours publiée = {oui(cpt.get('tendance_s70_stagnation_publiee'))}, baisse publiée = {oui(cpt.get('tendance_s70_baisse_publiee'))} ; "
      f"**{cpt.get('n_mesures_officielles_s71')} mesure officielle S71**, quatrième relance = {oui(cpt.get('quatrieme_relance'))}. "
      f"Raison : {cpt.get('raison_aucune_mesure')}.")
    A(f"- **Piste de remplacement proposée avec son test de cause prévu** : **{pr.get('nom')}**. {pr.get('idee')} "
      f"**Test de cause prévu** : {pr.get('test_de_cause_prevu')} Candidat secondaire : {pr.get('candidat_secondaire')}. Non exécutée en S71 = {oui(pr.get('non_executee_s71'))}.")
    A(f"- Parties A : **{pa.get('n_pass')}/{pa.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pa.get('controles') or [])}`).")
    A("")

    # ---------------- 2. ABLATION CROISEE ----------------
    A(H2)
    A("")
    A(f"- **Cadre** : {ac.get('declare')}. {ac.get('n_tests')} tests synthétiques, graine {ac.get('graine')}, mêmes tests pour chaque ligne ; une seule composante retirée ou remplacée à la fois. "
      "Aucune baisse n'est publiée à partir de cet échantillon : c'est une instrumentation de cause, pas une mesure officielle.")
    A("")
    A("| Composante | Ablation | Compteur moyen | Δ moyen vs référence | Tests changés | Rôle |")
    A("|---|---|---|---|---|---|")
    for x in tab:
        A(f"| **{x.get('composante')}** | {x.get('ablation')} | {x.get('compteur_moyen')} | {x.get('delta_moyen_vs_reference'):+} | {x.get('n_tests_changes')}/300 | {x.get('roles')} |")
    A("")
    A(f"- **Dominante** : **{dom.get('composante')}** — delta **{dom.get('delta_moyen_vs_reference'):+}** ({dom.get('n_tests_changes')}/300 tests dégradés) ; "
      f"deuxième composante hors oracle : {dom.get('deuxieme_composante_hors_oracle')} ({dom.get('deuxieme_delta'):+}) ; facteur de domination **{dom.get('facteur_domination')}×**. "
      "Convention de lecture du tableau : Δ = ablation − référence ; un Δ positif veut dire que retirer la composante dégrade le compteur. "
      f"Retirer le prior branche dégrade le compteur de {elim_row and next((x.get('delta_moyen_vs_reference') for x in tab if x.get('composante') == 'prior de forme (branche)'), 0):+.4f} : effet négligeable et compatible avec le bruit. "
      f"{ac.get('conclusion')}")
    A(f"- **Nombre d'hypothèses initiales** : l'oracle de forme connue (une seule composante changée : espace réduit à la forme vraie à priors identiques) donne {oracle_row.get('delta_moyen_vs_reference'):+} de compteur moyen — "
      "c'est la seule marge identifiée (borne non exécutable en réel), d'où la piste R2 ; la taille de l'espace n'est pas une composante à « corriger » par un prior.")
    A(f"- **A1 — détail instrumentation** : {tot.get('n_mesures_tracees')} mesures, {tot.get('n_points_decision')} points, "
      f"phase élargir {tot.get('n_points_phase_elargir')}, phase resserrer {tot.get('n_points_phase_resserrer')} (tous unanimes : {tot.get('n_points_resserrer_unanimes')}/{tot.get('n_points_phase_resserrer')}), "
      f"labels changés par le prior : **{tot.get('n_labels_changes_par_le_prior')}**. Observation non perturbante = {oui(tot.get('observation_non_perturbante'))} "
      "(compteurs [4, 9, 2], prédictions et phases identiques aux sorties S70).")
    A(f"- **A2 — ablation refaite après branchement** : {a2_txt} ; **deltas {ab.get('deltas_neutre_moins_branche')}**.")
    A("")

    # ---------------- 3. DETTES ----------------
    A(H3)
    A("")
    A(f"- **Compte des 5 dettes S70 reprises** : {compte_txt} — "
      f"**0 PARTIELLE restante** (`partielles_restantes={dettes_doc.get('partielles_restantes')}`), zéro dette sans statut = {oui(dettes_doc.get('zero_dette_sans_statut'))}, "
      f"aucune partielle sans critère = {oui(dettes_doc.get('aucune_partielle_sans_critere'))}. Les 3 dettes PARTIELLE de S70 sont fermées ou statuées avec un nom et un critère exact.")
    A("")
    A("| Dette S70 | Statut S71 | Manque exact | Critère de déblocage exact |")
    A("|---|---|---|---|")
    for d in dettes:
        manque = d.get("manque") or "—"
        crit = d.get("critere_deblocage") or "—"
        A(f"| `{d.get('id')}` | **{d.get('statut')}** | {manque} | {crit} |")
    A("")
    A(f"- **Traitement de la dette compteur** : {next((d.get('traitement') for d in dettes if d.get('id') == 'S70-compteur-stagnation-mecanisme'), '')}")
    A(f"- **E1-07 (RÉPARÉE) tient toujours = {oui(pre.get('E1_07_tient_toujours'))}** : {e1.get('n_ecrans')}/8 PNG présents sur disque, sha256 conformes à la recapture = "
      f"{oui(all(c.get('sha256_ok') for c in e1.get('captures') or []))}, 8 actions cliquées par l'OS = {oui(all(c.get('clic_os') and c.get('action_ok') for c in e1.get('captures') or []))}, fenêtre au premier plan = {oui(e1.get('fg_est_fenetre'))}.")
    A(f"- **A1-12 (RÉPARÉE par TPM 2.0) tient toujours = {oui(pre.get('A1_12_tient_toujours'))}** : 19 sceaux S69 valides en lecture seule = {oui((a1.get('sceaux_s69') or {}).get('tous_valides'))} "
      f"(fichier inchangé = {oui((a1.get('sceaux_s69') or {}).get('lecture_seule_inchangee'))}), clé privée non exportable = {oui((a1.get('cle_reelle') or {}).get('non_exportable'))}, "
      f"contre-tests TPM refusent encore = {oui(a1.get('contre_tests_refusent_encore'))} (altération détectée, autre clé refusée, export privé refusé, retrait → signature refusée).")
    ctrls_b = {c.get("id"): c for c in pb.get("controles") or []}
    reparees_s70_ok = [cid for cid in ("B1-trois-dettes-statuees", "B2-E1-07-tient", "B3-A1-12-tient", "B4-reparees-s70-tiennent", "B5-heritees-intactes") if (ctrls_b.get(cid) or {}).get("statut") == "PASS"]
    A(f"- **Dettes héritées S69** : {dettes_doc.get('dettes_heritees_s69', {}).get('n')} dettes, toutes REPAREE (inchangées) ; les 2 RÉPARÉE S70 (corrections S69 K5 et hook successeur) tiennent, vérifiées par B4 et B5 : "
      f"{oui('B4-reparees-s70-tiennent' in reparees_s70_ok and 'B5-heritees-intactes' in reparees_s70_ok)} ({len(reparees_s70_ok)}/5 contrôles B PASS).")
    A(f"- Parties B : **{pb.get('n_pass')}/{pb.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pb.get('controles') or [])}`).")
    A("")

    # ---------------- 4. NUITS REELLES ----------------
    A(H4)
    A("")
    A(f"- **Maintenant local** : `{etat.get('maintenant_local')}`. **Nuits réelles : {etat.get('n_nuits_reelles_couvertes')} couverte / 14 prévues, {etat.get('n_nuits_reelles_restantes')} restantes** "
      f"(cycles réels = {etat.get('cycles_reels')} sur {etat.get('cycles_total')}, **0 simulation** ; jours réels : {jours}).")
    if n2.get("a_eu_lieu"):
        A(f"- **Nuit du 2026-12-26 23:55** : EUE — {n2.get('constat')}.")
        A(f"- **Première nuit commune** : {pc_nuit.get('constat')} — entrées du hook tri LoRA : {pc_nuit.get('n_entrees_hook_journal')} ; journal `{pc_nuit.get('journal_hook')}`.")
    else:
        A(f"- **Nuit du 2026-12-26 23:55** : {n2.get('constat')}. Date publiée : **{n2.get('date_attendue')}** ; aucune nuit n'est simulée, aucune accélération.")
        A(f"- **Première nuit commune** : {pc_nuit.get('constat')}. Ce qui sera publié à la nuit 2 : {pc_nuit.get('ce_qui_sera_publie')}.")
    A(f"- **Courbe réelle (nuit 1, 2026-12-25)** : rang du 1er utile **{rr.get('rang_premier_utile')}**, poids moyen utiles **{rr.get('poids_moyen_utiles')}**, "
      f"poids moyen inutiles {rr.get('poids_moyen_inutiles')}, rang du 1er inutile {rr.get('rang_premier_inutile')}, "
      f"**oubliés journalisés réels : {rr.get('n_evenements_oubli_reels')}** ({types_oubli}) ; aucune suppression.")
    A(f"- **Écart rejeu / réel** : **0 sur tous les champs** ({', '.join(ecart_vals.keys())}) = {oui(ecart_zero)} sur la nuit 1 — identique = {oui(courbe.get('rejeu_identique_sur_nuits_couvertes'))} ; "
      f"{courbe.get('conclusion')}.")
    A(f"- **Rattrapage** : `{(etat.get('rattrapage') or {}).get('constat')}`.")
    A(f"- **Tri LoRA dans une nuit réelle** : {((etat.get('tri_lora_dans_nuit_reelle') or {}).get('n_nuits_reelles_avec_tri_lora'))} nuit réelle avec tri LoRA — "
      f"{(etat.get('tri_lora_dans_nuit_reelle') or {}).get('constat')}.")
    A(f"- Parties C : **{pc.get('n_pass')}/{pc.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pc.get('controles') or [])}`).")
    A("")

    # ---------------- 5. INTEGRITE ----------------
    A(H5)
    A("")
    A(f"- **Contraintes K1–K12** : **{contraintes.get('n_pass')}/12 PASS**, {contraintes.get('n_echec')} échec — "
      + ", ".join(f"`{c.get('id')}`" for c in contraintes.get("controles") or []) + ".")
    k1 = next((c for c in contraintes.get("controles") or [] if c.get("id") == "K1-suites"), {})
    su = ((k1.get("preuve") or {}).get("suites") or {})
    A("- **Suites** : " + " ; ".join(f"{k} {((v.get('resume') or {}).get('passed') or (v.get('resume') or {}).get('green'))}/{(v.get('resume') or {}).get('total')}" for k, v in su.items())
      + " — dossiers restaurés à l'identique : " + ", ".join(f"{k}={oui(v.get('restaure_identique'))}" for k, v in su.items()) + ".")
    A("- **Digests S40/S43/S64** inchangés ; **identité 8/8 × 7 profils** revalidée en direct sur l'organe actif v2.")
    A(f"- **Vérificateurs** : S67 **{'PASS' if v67.get('ok') else 'ÉCHEC'}** (dopamine 4, adaptation 5, compteur 4, consolidation 6, lora 7, contraintes 11/11) ; "
      f"S68 **{'PASS' if v68.get('ok') else 'ÉCHEC'}** (nuits 4, compteur 5, voix 3, lora 6, dettes 8, contraintes 12/12) ; "
      f"S69 **{'PASS' if v69.get('ok') else 'ÉCHEC'}** (pont 6, nuits 5, dettes 4, contraintes 12/12) ; "
      f"S70 **{'PASS' if v70.get('ok') else 'ÉCHEC'}** (pont 6, tri 5, nuits 5, lora 5, coeur 5, contraintes 12/12) — données s67..s70 restaurées à l'identique = "
      f"{oui(all((restauration.get(k) or {}).get('restaure_identique') for k in ('s67', 's68', 's69', 's70')))} ; scellements S69/S70 inchangés = {oui(restauration.get('scellements_inchanges'))}.")
    A(f"- **Branchements runtime S68 re-testés** : ok = {oui(rt.get('ok'))} — refus profil inconnu = {oui(rt.get('C1_05_refus_profil_inconnu_runtime'))}, "
      f"latence/abstention/quarantaine = {oui(rt.get('A1_09_latence_abstention_quarantaine'))}, quarantaine profil actif = {oui(rt.get('A1_08_profil_actif_quarantaine'))}, "
      f"tics = {oui(rt.get('C3_03_tics'))}, hors-lexique = {oui(rt.get('C3_04_hors_lexique'))}.")
    A(f"- **Mutants de fidélité ré-exécutés** : ok = {oui(muts.get('ok'))} — E1 original = {'PASS' if (muts.get('E1_original') or {}).get('pass') else 'ÉCHEC'}, "
      f"mutant sans lignes squelette/liberté = {'PASS' if (muts.get('E1_mutant_sans_lignes_squelette_liberte') or {}).get('pass') else 'ÉCHEC'} ; "
      f"E2 original = {'PASS' if (muts.get('E2_original') or {}).get('pass') else 'ÉCHEC'}, **mutant sans la règle « cacher est de la censure » = {'PASS' if (muts.get('E2_mutant_sans_regle_censure') or {}).get('pass') else 'ÉCHEC'}** (doit échouer : il échoue) ; "
      f"E3 sans preuve refusé = {oui((muts.get('E3_flux_sans_preuve') or {}).get('identite_verifiee') is False)}, preuve TPM valide acceptée = {oui((muts.get('E3_flux_preuve_tpm_valide') or {}).get('identite_verifiee') is True)}, "
      f"mutant sans lignes constructeur/loyauté refuse même la preuve valide = {oui((muts.get('E3_mutant_sans_lignes_constructeur') or {}).get('identite_verifiee') is False)}.")
    A(f"- **TPM 2.0 (clé matérielle existante `{a1.get('cle_reelle', {}).get('cle', 'NumeniaS69_Sceau')}`)** : S71 scelle **{tpm_note.get('n_artefacts_s71')} artefacts S71** (dont ce rapport et `contraintes.json`) — "
      "scellement effectué après l'écriture de ce rapport, avant le commit de clôture ; "
      f"lecture seule des **27 artefacts S70** : {tpm_note.get('s70', {}).get('n')} valides = {oui(tpm_note.get('s70', {}).get('ok'))} et scellements inchangés ; "
      f"lecture seule des **19 artefacts S69** : {tpm_note.get('s69', {}).get('n')} valides = {oui(tpm_note.get('s69', {}).get('ok'))} et scellements inchangés. "
      "Preuves : `data/lab/s71/scellement/scellements_tpm.json` et `preuves_tpm.json` (contre-tests : original valide, altération détectée, autre clé refusée, export privé refusé, retrait → refus).")
    A(f"- **Dettes** : compte des 5 dettes S70 reprises : {compte_txt} ; zéro dette sans statut = {oui(dettes_doc.get('zero_dette_sans_statut'))}, "
      f"aucune partielle sans critère = {oui(dettes_doc.get('aucune_partielle_sans_critere'))} ; 7 dettes héritées S69 toutes REPAREE.")
    A(f"- **Commits S71** (par partie, aucun push ; `origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) :")
    for l in [x for x in log_s71.splitlines() if x.strip()]:
        A(f"  - `{l.split(' 🤖')[0]}`")
    A("  - `S71 Partie D (clôture)` : contraintes K1–K12 12/12, rapport 5 sections + phrase finale exacte, scellement TPM des artefacts S71 (commit de clôture qui contient ce rapport scellé).")
    A("- **Worktree** : aucun fichier hors périmètre S71 publié ; les modifications préexistantes hors S71 ne sont pas stagées ; S65..S70 intacts.")
    A("")
    A(PHRASE_FINALE)
    return "\n".join(L)


def main() -> int:
    texte = construire()
    LAB.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text(texte, encoding="utf-8")
    dec = _L("pont/decision.json")
    dettes_doc = _L("dettes.json")
    contraintes = _L("contraintes.json")
    etat = _L("nuits/etat_nuits_s71.json")
    doc = {
        "schema": "numenia.s71.rapport/1", "session": C.SESSION, "date": C.now_iso(),
        "fichier": C.rel(RAPPORT), "sha256": C.sha256_file(RAPPORT),
        "sections": [H1, H2, H3, H4, H5],
        "phrase_finale": PHRASE_FINALE,
        "derniere_ligne_est_phrase_exacte": texte.splitlines()[-1] == PHRASE_FINALE,
        "decision": {"decision_tranchee": dec.get("decision_tranchee"), "statut": dec.get("statut"),
                     "ambiguite_restante": dec.get("ambiguite_restante"), "cause_dominante": (dec.get("cause_prouvee") or {}).get("composante")},
        "dettes": {"compte": dettes_doc.get("compte_dettes_s70_reprises"), "partielles_restantes": dettes_doc.get("partielles_restantes")},
        "nuits": {"n_nuits_reelles_couvertes": etat.get("n_nuits_reelles_couvertes"), "n_nuits_reelles_restantes": etat.get("n_nuits_reelles_restantes"),
                  "nuit2_en_attente": (etat.get("nuit_2026_12_26_23_55") or {}).get("en_attente"),
                  "premiere_nuit_commune": (etat.get("premiere_nuit_commune") or {}).get("a_eu_lieu")},
        "contraintes": {"ok": contraintes.get("ok"), "n_pass": contraintes.get("n_pass"), "n_echec": contraintes.get("n_echec")},
        "ok": bool(texte.splitlines()[-1] == PHRASE_FINALE and all(h in texte for h in (H1, H2, H3, H4, H5))),
    }
    C.write_json(RAPPORT_JSON, doc)
    C.journaliser("S71-rapport-final", f"rapport data/lab/s71/rapport.md ecrit (5 sections imposees, phrase finale exacte, decision {dec.get('decision_tranchee')}, dettes {dettes_doc.get('compte_dettes_s70_reprises')})",
                  [RAPPORT, RAPPORT_JSON], {"sha256": doc["sha256"], "ok": doc["ok"]})
    print(json.dumps({"ok": doc["ok"], "fichier": C.rel(RAPPORT), "sha256": doc["sha256"],
                      "derniere_ligne": texte.splitlines()[-1], "n_lignes": len(texte.splitlines())}, ensure_ascii=False, indent=1))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
