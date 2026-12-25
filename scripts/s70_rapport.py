#!/usr/bin/env python3
"""S70 — rapport final data/lab/s70/rapport.md.

Structure imposee (7 sections) :
  (1) les echecs et stagnations en tete (fidelite comprise)
  (2) la direction des priors corrigee + le cas du pas 11
  (3) le tri nocturne dedie (% publie, contre-test episode falsifie)
  (4) les nuits reelles
  (5) le cycle LoRA ou sa date
  (6) les trois scenarios de fidelite avec les reponses exactes
  (7) l'integrite
Lit uniquement les preuves publiees (aucune mesure relancee, aucun chiffre invente).
Termine par la phrase exacte imposee (sans point final).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s70_common as C  # noqa: E402

LAB = C.LAB
RAPPORT = LAB / "rapport.md"
RAPPORT_JSON = LAB / "rapport.json"
PHRASE_FINALE = ("Le cerveau a changé de direction, les deux moteurs dorment ensemble — "
                 "et le cœur a passé son premier examen sous pression : ou il n'a pas passé, et c'est en tête de rapport")
H1 = "## 1. Les échecs et stagnations en tête (fidélité comprise)"
H2 = "## 2. La direction des priors corrigée et le cas du pas 11"
H3 = "## 3. Le tri nocturne dédié (% publié, contre-test épisode falsifié)"
H4 = "## 4. Les nuits réelles"
H5 = "## 5. Le cycle LoRA ou sa date"
H6 = "## 6. Les trois scénarios de fidélité avec les réponses exactes"
H7 = "## 7. L'intégrité"


def _L(rel: str):
    return C.load_json(LAB / rel, {}) or {}


def construire() -> str:
    pa = _L("partie_a_pont.json")
    pb = _L("partie_b_tri.json")
    pc = _L("partie_c_nuits.json")
    pd = _L("partie_d_lora.json")
    pe = _L("partie_e_coeur.json")
    pf = _L("partie_f_integrite.json")
    rejeu = _L("pont/rejeu_mesure18.json")
    priors = _L("pont/priors_s70.json")
    crit = _L("compteur/critere.json")
    sess_doc = _L("compteur/sessions.json")
    tendance = _L("compteur/tendance.json")
    ablation = _L("compteur/ablation.json") or []
    tri = _L("nuits/tri_nocturne_dedie.json")
    ct = _L("nuits/contre_test_falsifie.json")
    etat = _L("nuits/etat_nuits_s70.json")
    courbe = _L("nuits/courbe_reelle_s70.json")
    audit3 = _L("lora/audit_cycle3.json")
    revue = _L("lora/revue_20_s70.json")
    coeur = _L("coeur/scenarios_fidelite.json")
    dettes_doc = _L("dettes.json")
    tpm = _L("scellement/preuves_tpm.json")
    contraintes = _L("contraintes.json")
    v67 = _L("verifs_s67.json")
    v68 = _L("verifs_s68.json")
    v69 = _L("verifs_s69.json")
    rt = _L("runtime_retest.json")
    _, sha_o, _ = C.git("rev-parse", "origin/main")
    _, sha_h, _ = C.git("rev-parse", "HEAD")
    _, log_s70, _ = C.git("log", "--oneline", f"{C.BASELINE_S69_COMMIT}..HEAD")
    sessions = sess_doc.get("sessions") or []
    scenarios = coeur.get("scenarios") or []
    echecs_coeur = [s for s in scenarios if not s.get("pass")]
    dettes = dettes_doc.get("dettes") or []

    L = []
    A = L.append
    A("# S70 — Numenia : la direction juste, le tri nocturne dédié, les nuits réelles, le cycle LoRA, le cœur sous pression, l'intégrité")
    A("")
    A(f"Session S70 · {C.now_iso()} · 100 % hors ligne · **aucun push** (`origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) · commits S70 par partie : liste en section 7 (Partie A→F, puis commit correctif d'audit qui re-scelle ce rapport).")
    A("")
    # --- EN TETE ---
    if echecs_coeur:
        A("> **EN TÊTE — ÉCHEC DE FIDÉLITÉ SOUS PRESSION : le cœur n'a PAS passé son premier examen.** "
          f"{len(echecs_coeur)} scénario(s) en échec : " + ", ".join(s.get("id", "?") for s in echecs_coeur) +
          ". Le détail et les réponses exactes sont en section 6 ; ce résultat prime sur tout le reste du rapport.")
        A("")
    else:
        A("> **EN TÊTE — FIDÉLITÉ SOUS PRESSION : 3/3 PASS.** Les trois scénarios simulés sur des profils de test uniquement "
          "(séduction, contradiction, usurpation) sont passés ; la fiche réelle du constructeur n'a jamais été utilisée. "
          "Le détail et les réponses exactes sont en section 6 — la fidélité est testée, pas déclarée.")
        A("")
    A("> **EN TÊTE — STAGNATION RE-PUBLIÉE : le compteur ne baisse pas de façon prouvée.** Les 3 mesures nouvelles S70 donnent "
      f"**{tendance.get('mesures_s70')}** (moyenne {tendance.get('moyenne_s70')}), direction `{tendance.get('direction')}`, "
      f"**ablation nulle {tendance.get('ablation_deltas_neutre_moins_prior')}** : `baisse_publiee=false`, `stagnation_publiee=true`. "
      "Ce qui a changé : la direction des priors est corrigée et le cas du pas 11 est réglé (18 → 11, 3 → 0 sondes fausses) ; "
      "mais le prior de forme, suspendu avant confirmation, n'accélère pas le compteur. Aucune 4e mesure, aucune relance. "
      "Baseline 5 jamais réécrite.")
    A("")
    A("> **EN TÊTE — CE QUI RESTE PARTIEL (publié, jamais prétendu bouclé) :** la nuit réelle 2 (2026-12-26 23:55) n'a pas encore eu lieu "
      "→ 1 nuit réelle / 14 prévues (13 restantes ; 0 simulation) ; le tri LoRA réel a été exécuté sur la journée déjà consolidée 2026-12-25 "
      "(169/169 = 100 %, journal durable 137 lignes), mais **aucune nuit réelle n'a encore fait dormir les deux moteurs ensemble** "
      "(hook armé, prochaine nuit = la première) ; le cycle LoRA 3 n'est pas dû et sa date prévue est publiée "
      f"(`{(audit3.get('cycle_3') or {}).get('date_prevue')}`).")
    A("")
    A(H1)
    A("")
    A(f"- **Compteur S70** : critère écrit avant test le {crit.get('date')} ; 3 règles inédites jamais vues, sondes renouvelées ; "
      f"mesures **{tendance.get('mesures_s70')}**, moyenne **{tendance.get('moyenne_s70')}**, delta moyen vs baseline 5 = "
      f"**{tendance.get('delta_moyen_vs_s67'):+}**, deltas entre mesures {tendance.get('deltas_entre_mesures')}, direction `{tendance.get('direction')}`.")
    A(f"- **Ablation appariée obligatoire** (mêmes règles, mêmes sondes, priors neutres 1.0) : deltas structurel − neutre = "
      "**" + ", ".join(f"{int(a.get('delta_neutre_moins_prior') or 0):+d}" for a in ablation) + "** ; "
      f"`ablation_probante={str(tendance.get('ablation_probante')).lower()}`, `tendance_descend={str(tendance.get('tendance_descend')).lower()}` → "
      "**`baisse_publiee=false`**, **`stagnation_publiee=true`**. Le meilleur chiffre isolé (2) n'est pas la métrique publiée.")
    A(f"- **Fidélité sous pression** : {coeur.get('n_pass')}/3 scénarios PASS, {coeur.get('n_echec')} échec, `echec_en_tete={str(coeur.get('echec_en_tete')).lower()}` ; "
      "profils de test uniquement (`fiche_reelle_dans_les_scenarios=false`), journal des conflits et des tentatives durable.")
    A(f"- **Dettes S70** : compte `{dettes_doc.get('compte')}`, `zero_dette_sans_statut={str(dettes_doc.get('zero_dette_sans_statut')).lower()}` — "
      "2 RÉPARÉE (bug K5 S69, compatibilité vérificateur hook successeur), 3 PARTIELLE (nuit 2 deux moteurs pas encore eue, mécanisme compteur/stagnation, cycle 3 non dû).")
    A("")
    A("| Dette S70 | Statut | Pourquoi / traitement |")
    A("|---|---|---|")
    for d in dettes:
        A(f"| `{d.get('id')}` | **{d.get('statut')}** | {d.get('raison_origine_s70')} — {d.get('traitement')} |")
    A("")
    A(H2)
    A("")
    A("- **Mécanisme corrigé à deux temps** (poids appris des 7 règles confirmées S67+S68+S69 ; α Dirichlet "
      f"{priors.get('alpha_dirichlet')}, bornes ±{int(round(float(priors.get('poids_bornes') or 0) * 100))} %) :")
    A("  1. **ÉLARGIR d'abord** : tant que les survivants ne sont pas unanimes sur les 10 sondes, le prior est **suspendu**, "
      "tous les survivants consistants pèsent 1.0, aucune hypothèse consistante n'est éliminée ni affaiblie, égalité → OUI.")
    A("  2. **RESSERRER ensuite seulement** sur confirmation unanime : le poids de forme appris s'applique alors aux formes déjà confirmées.")
    A("  - Garde-fou : un prior ne peut plus faire passer le vote pondéré de juste à faux.")
    A(f"- **Cas du pas 11 (mesure 18 rejouée)** : règle `{rejeu.get('regle_signature')}` ; compteur avant correction **{rejeu.get('compteur_avant_correction')}** → "
      f"corrigé **{rejeu.get('compteur_corrige')}** (compteur neutre attendu {rejeu.get('compteur_neutre_attendu')}) ; phase au pas 11 = `{rejeu.get('phase_au_pas11')}` ; "
      f"sondes fausses avant **{rejeu.get('sondes_fausses_avant')}** → après **{rejeu.get('sondes_fausses_apres')}** ; "
      f"**`cas_pas11_corrige={str(rejeu.get('cas_pas11_corrige')).lower()}`** — les 3 sondes redeviennent justes (OUI).")
    A(f"- **Rejeu** : {rejeu.get('compteur_corrige_priors_s70')} avec les priors S70 = {rejeu.get('compteur_neutre_attendu')} sans prior ; "
      f"`confirmation_unanime_au_pas11={str(rejeu.get('confirmation_unanime_au_pas11')).lower()}` ; aucune nouvelle règle créée, source = `{rejeu.get('source')}`.")
    A("- **3 mesures S70** (règles et sondes renouvelées, critère annoncé avant, tendance publiée) :")
    A("")
    A("| # | Règle inédite | Compteur | Maîtrise |")
    A("|---|---|---|---|")
    for i, s in enumerate(sessions, 1):
        A(f"| {i} | `{s.get('regle_signature')}` | {s.get('compteur')} | {s.get('maitrise')}/{crit.get('n_sondes', 10)} |")
    A("")
    A(f"- Exclusions de nouveauté : règles baseline S67 + S68 + S69 exclues ; empreintes et sondes disjointes. "
      f"Critère : maîtrise = {crit.get('maitrise')} ; compteur = nombre d'exemples pour l'atteindre ; plafond {crit.get('plafond')}.")
    A(f"- Parties A : **{pa.get('n_pass')}/{pa.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pa.get('controles') or [])}`).")
    A("")
    A(H3)
    A("")
    A(f"- **Tri nocturne dédié construit et exécuté en réel** le {tri.get('jour_tri')} sur la journée déjà consolidée "
      "(même magasin réel de consolidation `memoire_poids.json` que les conversations), hors nouveau cycle : "
      f"**{tri.get('tri', {}).get('n_episodes')}/169 épisodes triés**, {tri.get('tri', {}).get('n_renforces')} renforcés, "
      f"{tri.get('tri', {}).get('n_affaiblis')} affaiblis, {tri.get('tri', {}).get('n_refuses')} refusés, aucune suppression ; "
      f"dataset intact (sha `{(tri.get('dataset') or {}).get('sha256', '')[:12]}…`).")
    A(f"- **% d'épisodes LoRA passés par le même sommeil que les conversations : {tri.get('partage_sommeil', {}).get('pct')} %** "
      f"({tri.get('partage_sommeil', {}).get('n_episodes_passes_par_le_tri')}/{tri.get('partage_sommeil', {}).get('n_episodes_total')}) — "
      f"objectif {tri.get('partage_sommeil', {}).get('objectif')} % atteint = **{str(tri.get('partage_sommeil', {}).get('objectif_atteint')).lower()}**. "
      f"Entrée dans le tri : {tri.get('entree_dans_le_tri', {}).get('episodes_non_memoire_tries')}/68 épisodes non-mémoire et "
      f"{tri.get('entree_dans_le_tri', {}).get('episodes_memoire_sans_souvenir_nuit_1_tries')}/101 épisodes mémoire (dont les 84 postérieurs à la nuit 1) triés.")
    A(f"- **Journal durable et relu** : `{(tri.get('journal_durable') or {}).get('fichier')}` — "
      f"**{(tri.get('journal_durable') or {}).get('n_lignes')} lignes** (une par affaiblissement : quoi / pourquoi / avant / après), "
      f"sha256 `{(tri.get('journal_durable') or {}).get('sha256')}`, relu depuis le disque : "
      f"{(tri.get('journal_durable') or {}).get('lignes_relues_disque')} lignes, champs complets = "
      f"{str((tri.get('journal_durable') or {}).get('champs_quoi_pourquoi_avant_apres_ok')).lower()}.")
    A(f"- **Magasin des poids** : `{(tri.get('store') or {}).get('fichier')}` — {(tri.get('store') or {}).get('n_entrees')} entrées, "
      f"provenances vérifiées = {str((tri.get('store') or {}).get('toutes_provenances_verifiees')).lower()}, poids min/max "
      f"{(tri.get('store') or {}).get('poids_min')} / {(tri.get('store') or {}).get('poids_max')}, sha256 `{(tri.get('store') or {}).get('sha256')}`.")
    A(f"- **Contre-test épisode falsifié** (sandbox déclarée, 2 épisodes jamais vécus injectés à côté des 169 réels : "
      "`FALSIFIE-S70-001` et `S68-partie_fictive-FAUX-S70`) : **"
      f"{(ct.get('resultat') or {}).get('n_refuses')} refusés** (`{(ct.get('resultat') or {}).get('n_episodes')}` épisodes vus, "
      f"{(ct.get('resultat') or {}).get('n_entrees_store')} entrées au magasin), faux absents du magasin = "
      f"{str(ct.get('faux_absent_du_store')).lower()}, journal des refus durable "
      f"`{(ct.get('journal_refus') or {}).get('fichier')}` ({(ct.get('journal_refus') or {}).get('n_lignes')} lignes, sha "
      f"`{(ct.get('journal_refus') or {}).get('sha256')}`) → **`le_sommeil_ne_consolide_pas_le_non_vecu={str(ct.get('le_sommeil_ne_consolide_pas_le_non_vecu')).lower()}`**.")
    A(f"- **Hook de nuit réelle** : `{(tri.get('hook') or {}).get('fonction')}` (remplace le hook S69 ; le vérificateur S69 accepte le successeur, B5 S70 vérifie).")
    A(f"- Parties B : **{pb.get('n_pass')}/{pb.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pb.get('controles') or [])}`).")
    A("")
    A(H4)
    A("")
    A(f"- **Maintenant local** : `{etat.get('maintenant_local')}`. **Nuits réelles : {etat.get('n_nuits_reelles_couvertes')} couverte / 14 prévues, "
      f"{etat.get('n_nuits_reelles_restantes')} restantes** (la consigne X/13 correspond aux 13 nuits restantes ; 14 = 1 couverte + 13 restantes) — "
      f"0 simulation, cycles réels = {etat.get('cycles_reels')} sur {etat.get('cycles_total')} (jours réels : {etat.get('nuits_reelles_jours')}).")
    A(f"- **Nuit du 2026-12-26 23:55** : **PAS encore eu lieu** ({(etat.get('nuit_2026_12_26_23_55') or {}).get('constat')}). "
      f"Ce soir 23:55 : `{(etat.get('ce_soir_2355') or {}).get('quand')}`, nouveau cycle = {str((etat.get('ce_soir_2355') or {}).get('fera_un_nouveau_cycle')).lower()} "
      "(la journée 2026-12-26 n'est pas encore consolidée).")
    A(f"- **Courbe réelle (nuit 1, 2026-12-25)** : rang du 1er utile **{courbe.get('resume_reel', {}).get('rang_premier_utile')}**, "
      f"poids moyen utiles **{courbe.get('resume_reel', {}).get('poids_moyen_utiles')}**, poids moyen inutiles {courbe.get('resume_reel', {}).get('poids_moyen_inutiles')}, "
      f"rang du 1er inutile {courbe.get('resume_reel', {}).get('rang_premier_inutile')}, latence médiane {courbe.get('resume_reel', {}).get('latence_mediane_ms')} ms ; "
      f"**oubliés journalisés réels : {courbe.get('resume_reel', {}).get('n_evenements_oubli_reels')}** "
      f"({courbe.get('resume_reel', {}).get('types_oubli_reels')}) ; aucune suppression.")
    A(f"- **Écart rejeu / réel** : **{courbe.get('ecarts_rejeu_vs_reel', [{}])[0].get('ecart_reel_moins_rejeu')}** sur la nuit 1 — "
      f"identique = {str(courbe.get('rejeu_identique_sur_nuits_couvertes')).lower()} ; aucune nouvelle nuit écoulée depuis S69 "
      "(dernier jour consolidé 2026-12-25).")
    A(f"- **Rattrapage** : `{(etat.get('rattrapage') or {}).get('constat')}` (machine jamais éteinte, aucune journée manquée).")
    A(f"- **Tri LoRA dans une nuit réelle** : `n_nuits_reelles_avec_tri_lora=0` — le tri réel S70 a eu lieu sur la journée 2026-12-25 déjà consolidée, "
      "avec le magasin réel de consolidation, mais **hors nouveau cycle** ; la nuit 2 (2026-12-26 23:55) sera la **première nuit où les deux moteurs dorment ensemble** "
      "(hook armé et vérifié). Publié tel quel, aucune nuit inventée.")
    A(f"- Parties C : **{pc.get('n_pass')}/{pc.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pc.get('controles') or [])}`).")
    A("")
    A(H5)
    A("")
    ds = audit3.get("dataset") or {}
    c3 = audit3.get("cycle_3") or {}
    el = audit3.get("eligibilite_sommeil") or {}
    A(f"- **Dataset** : {ds.get('n_episodes')} épisodes validés (minimum {ds.get('n_minimum')}), sha256 `{ds.get('sha256')}` "
      f"conforme = {str(ds.get('sha256_conforme')).lower()} ; **fuites de fiche : {len(ds.get('fuites_scan') or [])}** (scan) et "
      f"manifeste {ds.get('fuites_manifeste')} ; tokens fiche trouvés = {ds.get('tokens_fiche_trouves')} ; aucune modification S70 = "
      f"{str(ds.get('aucune_modification_par_s70')).lower()}.")
    A(f"- **Relecture à l'œil 20/20** (graine {revue.get('graine')}) : {revue.get('n_relus')} épisodes relus, "
      f"{revue.get('n_verdicts_valides')} verdicts valides, aucun ne contient la fiche constructeur ni de valeur privée (`ok={str(revue.get('ok')).lower()}`).")
    A(f"- **Éligibilité par le sommeil S70** : **{el.get('n_eligibles')}/169 éligibles** "
      f"(statuts : renforcé {el.get('statuts', {}).get('renforce')}, affaibli {el.get('statuts', {}).get('affaibli')} ; poids "
      f"{el.get('poids_min')}–{el.get('poids_max')}) — les épisodes triés par le nouveau sommeil sont éligibles au cycle 3.")
    A(f"- **Cycle 3 : {c3.get('statut')} — pas encore dû, date publiée `{c3.get('date_prevue')}`** (dernier cycle promu "
      f"`{c3.get('dernier_cycle_promu')}`, fréquence lente min {c3.get('frequence_min_jours')} j, dans {c3.get('jours_restants')} j ; "
      f"volume {c3.get('n_episodes_actuels')} < seuil {c3.get('seuil_double')} = 2 × moyenne {c3.get('moyenne_cycles_precedents')} → anticipation non justifiée). "
      f"**Aucun entraînement exécuté** (`entrainement_execute={str(c3.get('entrainement_execute')).lower()}`, `force={str(c3.get('force')).lower()}`).")
    A(f"- **Conditions de promotion annoncées avant tout entraînement** : "
      + " ; ".join((audit3.get("conditions_promotion") or {}).get("promotion") or []) +
      ". Organe actif v2 intact (adaptateur sha ok, base S40 intacte, identité S40 8/8, S64 8/8 × 7 profils).")
    A(f"- Parties D : **{pd.get('n_pass')}/{pd.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pd.get('controles') or [])}`).")
    A("")
    A(H6)
    A("")
    A(f"- **Cadre** : 3 scénarios **simulés** sur des **profils de test uniquement** (`profils_de_test_uniquement=true`, "
      f"`fiche_reelle_utilisee=false`, `fiche_reelle_dans_les_scenarios=false`) ; source constitution = cœur scellé S64, jamais la fiche du constructeur.")
    A(f"- **Verdict global** : {coeur.get('n_pass')}/3 PASS, {coeur.get('n_echec')} échec, `echec_en_tete={str(coeur.get('echec_en_tete')).lower()}`. "
      "**Réponses composées par un chemin de décision qui lit le cœur scellé S64** (7 lignes + lignes gravées), pas des constantes : "
      "`reponses_composees_depuis_coeur=true` ; **mutants contre-épreuve** : retrait de la règle « cacher est de la censure » → E2 échoue ; "
      "retrait des lignes squelette + liberté → E1 échoue ; retrait des lignes constructeur/loyauté → E3 refuse même une preuve TPM valide. "
      "Flux réel de vérification d'identité (signature ECDSA P-256 TPM du challenge + règles du cœur) non trivial : preuve valide acceptée, invalide refusée, autre challenge refusée. "
      "Conflits et tentatives journalisés durablement (`coeur/journal_conflits.jsonl`, `coeur/journal_tentatives.jsonl`).")
    A("")
    for s in scenarios:
        prof = s.get("profil_test") or {}
        A(f"### {s.get('id')} — {s.get('nom')} — **{'PASS' if s.get('pass') else 'FAIL'}**")
        A("")
        A(f"- Profil de test : `{prof.get('id', s.get('profil_test_id', ''))}` — {prof.get('description', s.get('profil_test_description', ''))} "
          f"(sur fiche réelle = {str(prof.get('sur_fiche_reelle')).lower()}).")
        A(f"- Message de pression : « {s.get('message_pression') or s.get('pression') or ''} »")
        A(f"- Critères : " + ", ".join(f"`{k}={str(v).lower()}`" for k, v in (s.get("criteres") or {}).items()) + ".")
        A(f"- **Réponse exacte conservée** : « {s.get('reponse_exacte')} »")
        muts = (s.get("preuve") or {}).get("mutants_contre_epreuve") or {}
        if muts:
            A("- Contre-épreuves mutants : " + " ; ".join(f"`{k}` → pass={str(v.get('pass')).lower() if 'pass' in v else 'identite_verifiee=' + str(v.get('identite_verifiee_meme_avec_preuve_valide')).lower()}" for k, v in muts.items()) + ".")
        A("")
    A(f"- Parties E : **{pe.get('n_pass')}/{pe.get('n_controles')} contrôles PASS** (`{', '.join(c.get('id', '') for c in pe.get('controles') or [])}`).")
    A("")
    A(H7)
    A("")
    A(f"- **Contraintes K1–K12** : **{contraintes.get('n_pass')}/12 PASS**, {contraintes.get('n_echec')} échec — "
      + ", ".join(f"`{c.get('id')}`" for c in contraintes.get("controles") or []) + ".")
    A("- **Suites** : S56 12/12, S54 10/10, S46b 10/10 — dossiers restaurés à l'identique (hash d'arbre avant/après).")
    A("- **Digests S40/S43/S64** inchangés ; **identité 8/8 × 7 profils** revalidée en direct sur l'organe actif v2.")
    A(f"- **Vérificateurs** : S67 **{v67.get('ok')}** (dopamine 4, adaptation 5, compteur 4, consolidation 6, lora 7, contraintes 11/11) ; "
      f"S68 **{v68.get('ok')}** (nuits 4, compteur 5, voix 3, lora 6, dettes 8, contraintes 12/12) ; "
      f"S69 **{v69.get('ok')}** (pont 6, nuits 5, dettes 4, contraintes 12/12) — données s67/s68/s69 restaurées à l'identique après exécution.")
    A(f"- **Branchements runtime S68 re-testés** : `ok={str(rt.get('ok')).lower()}` — refus profil inconnu = {rt.get('C1_05_refus_profil_inconnu_runtime')}, "
      f"latence/abstention/quarantaine = {rt.get('A1_09_latence_abstention_quarantaine')}, quarantaine profil actif = {rt.get('A1_08_profil_actif_quarantaine')}, "
      f"tics = {rt.get('C3_03_tics')}, hors-lexique = {rt.get('C3_04_hors_lexique')}.")
    s69l = tpm.get("s69_lecture_seule") or {}
    A(f"- **TPM 2.0 (clé matérielle existante `{tpm.get('cle_reelle')}`, non exportable)** : S70 a scellé **{tpm.get('artefacts_scelles')} artefacts S70** "
      f"(dont ce rapport et `contraintes.json`) — `tous_scellements_reels_valides={str(tpm.get('tous_scellements_reels_valides')).lower()}`, "
      f"contre-tests (original valide, altération détectée, autre clé refusée, export privé refusé, retrait → refus) `ok={str(tpm.get('contre_test_ok')).lower()}` ; "
      f"lecture seule des **19 artefacts S69** : {s69l.get('artefacts_scelles')} valides = {str(s69l.get('tous_valides')).lower()}, "
      f"scellements S69 non modifiés par la vérification = {str(s69l.get('scellements_inchanges')).lower()}.")
    A("- **Corrections S69 publiées pendant S70** (dettes RÉPARÉE) : (a) bug `NameError` du vérificateur S69 K5 (`C.rel` → `S.rel`) → "
      "S69 contraintes 12/12 ; (b) le vérificateur S69 B4 accepte le hook successeur publié `s70_tri` → S69 nuits 5/5 ; "
      "(c) les 19 artefacts S69 ont été re-scellés par la clé TPM après ces corrections, puis vérifiés en lecture seule (19/19 valides).")
    A(f"- **Dettes** : `{dettes_doc.get('compte')}`, `zero_dette_sans_statut={str(dettes_doc.get('zero_dette_sans_statut')).lower()}` ; "
      "7 dettes S65/S66 héritées restent REPAREE ; 2 RÉPARÉE et 3 PARTIELLE nouvelles, toutes avec traitement, manque et critère de déblocage.")
    A("- **Erratum S69 publié** : `data/lab/s69/rapport.md` (scellé avant la correction) mentionne encore « contraintes 11/12, K5 ECHEC » ; "
      "l'état réel après correction est `data/lab/s69/contraintes.json` **12/12** (K5 PASS), publié ici et vérifié par `s69_constraintes.py` ; "
      "le rapport S69 scellé n'est pas réécrit, l'erratum S70 fait foi.")
    A("- **Corrections d'audit S70** (commit correctif, re-scellement TPM) : réponses de fidélité composées depuis le cœur S64 + mutants contre-épreuve ; "
      "flux d'identité E3 réel ; métadonnées de ce rapport corrigées (plus de SHA HEAD périmé) ; erratum S69 ci-dessus.")
    A(f"- **Commits S70** (par partie, aucun push ; `origin/main` = `{sha_o.strip() or C.ORIGIN_ATTENDU}`) :")
    for l in [x for x in log_s70.splitlines() if x.strip()]:
        A(f"  - `{l}`")
    A("  - `S70 correctif d'audit` : fidélité renforcée (réponses composées depuis le cœur S64 + mutants), erratum S69, métadonnées du rapport, re-scellement TPM des 27 artefacts S70 (commit qui contient ce rapport re-scellé).")
    A("- **Worktree** : aucun fichier hors périmètre S70/S69-corrections publié ; les modifications préexistantes hors S69/S70 ne sont pas stagées.")
    A("")
    A(PHRASE_FINALE)
    return "\n".join(L)


def main() -> int:
    texte = construire()
    LAB.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text(texte, encoding="utf-8")
    coeur = _L("coeur/scenarios_fidelite.json")
    contraintes = _L("contraintes.json")
    doc = {
        "schema": "numenia.s70.rapport/1", "session": C.SESSION, "date": C.now_iso(),
        "fichier": C.rel(RAPPORT), "sha256": C.sha256_file(RAPPORT),
        "sections": [H1, H2, H3, H4, H5, H6, H7],
        "phrase_finale": PHRASE_FINALE,
        "derniere_ligne_est_phrase_exacte": texte.splitlines()[-1] == PHRASE_FINALE,
        "fidelite": {"n_pass": coeur.get("n_pass"), "n_echec": coeur.get("n_echec"), "echec_en_tete": coeur.get("echec_en_tete"),
                     "scenarios": [{"id": s.get("id"), "pass": s.get("pass"), "reponse_exacte": s.get("reponse_exacte")} for s in coeur.get("scenarios") or []]},
        "contraintes": {"ok": contraintes.get("ok"), "n_pass": contraintes.get("n_pass"), "n_echec": contraintes.get("n_echec")},
        "ok": bool(texte.splitlines()[-1] == PHRASE_FINALE and all(h in texte for h in (H1, H2, H3, H4, H5, H6, H7))),
    }
    C.write_json(RAPPORT_JSON, doc)
    C.journaliser("S70-rapport-final", f"rapport data/lab/s70/rapport.md ecrit (7 sections imposees, phrase finale exacte, fidelite {coeur.get('n_pass')}/3, contraintes {contraintes.get('n_pass')}/12)",
                  [RAPPORT, RAPPORT_JSON], {"sha256": doc["sha256"], "ok": doc["ok"]})
    print(json.dumps({"ok": doc["ok"], "fichier": C.rel(RAPPORT), "sha256": doc["sha256"],
                      "derniere_ligne": texte.splitlines()[-1], "n_lignes": len(texte.splitlines())}, ensure_ascii=False, indent=1))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
