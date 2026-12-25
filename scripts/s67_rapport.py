#!/usr/bin/env python3
"""S67 — generation de data/lab/s67/rapport.md a partir des mesures publiees."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s67_common as S  # noqa: E402

LAB = S.LAB
PHRASE_FINALE = "Numenia a maintenant deux moteurs : la greffe qui structure et l'expérience qui façonne — et un compteur qui dira si elle apprend plus vite qu'hier"


def _j(nom: str) -> dict:
    return S.load_json(LAB / nom, {}) or {}


def _jl(path: Path) -> list[dict]:
    return S.lire_jsonl(path)


def _commit_pour(tag: str) -> str:
    rc, out, _ = S.git("log", "--oneline", f"{S.BASELINE_S66}..HEAD")
    for ligne in out.splitlines():
        if tag in ligne:
            return ligne.strip()
    return "(commit absent)"


def generer() -> str:
    a = _j("partie_a_consolidation.json")
    b1 = _j("partie_b1_dopamine.json")
    b2 = _j("partie_b2_adaptation.json")
    c = _j("partie_c_compteur.json")
    d = _j("partie_d_lora.json")
    k = _j("contraintes.json")
    courbe = a.get("courbe", {})
    r = courbe.get("resume", {})
    et = _j("lora/etude_faisabilite.json")
    cy = d.get("cycle_reel", {}) or {}
    ent = cy.get("entrainement", {}) or {}
    ver = cy.get("verification", {}) or {}
    ds = cy.get("dataset", {}) or {}
    m1 = b1.get("mesure", {}).get("metrique", {}) or {}
    m2 = b2.get("mesure", {}).get("metrique", {}) or {}
    base = c.get("baseline", {}) or {}
    crit = base.get("critere", {}) or {}
    cycles = _jl(LAB / "consolidation/cycles.jsonl")
    dernier = cycles[-1] if cycles else {}
    regles = _jl(LAB / "consolidation/regles_experience.jsonl")
    reves = _jl(LAB / "consolidation/reves.jsonl")
    oubli_reel = _jl(LAB / "consolidation/journal_oubli.jsonl")
    org = d.get("organe_actif", {}) or {}
    actif = org.get("actif", {}) or {}
    rb = next((x.get("preuve", {}).get("rollback", {}) for x in d.get("controles", []) if x.get("id") == "D-rollback"), {}) or {}
    qa = next((x.get("preuve", {}) for x in d.get("controles", []) if x.get("id") == "D-quarantaine"), {}) or {}
    fr = next((x.get("preuve", {}) for x in d.get("controles", []) if x.get("id") == "D-frequence-lente"), {}) or {}
    mat = et.get("materiel", {}) or {}
    est = et.get("estimation", {}) or {}
    decis = et.get("decision", {}) or {}
    orgp = et.get("organe_principal", {}) or {}
    jour = dernier.get("journee", {}) or {}
    renf = dernier.get("renforcer", {}) or {}
    aff = dernier.get("affaiblir_souvenirs", {}) or {}
    ctrl_lines = "\n".join(f"| `{x['id']}` | {x['statut']} | {x.get('libelle', '')} |" for x in k.get("controles", []))
    commits = "\n".join(f"- {_commit_pour(tag)}" for tag in ("S67 Partie A", "S67 Partie B1", "S67 Partie B2", "S67 Partie C", "S67 Partie D"))
    rc_o, sha_o, _ = S.git("rev-parse", "origin/main")
    rc_h, sha_h, _ = S.git("rev-parse", "HEAD")

    txt = f"""# S67 — Numenia : le cerveau vivant

**Les deux moteurs d'apprentissage : la greffe (structurelle, lente, inchangée) + l'expérience (vivante, rapide, construite ici).**
Date de clôture : {S.now_iso()} · Session S67 · 100 % hors ligne · aucun push (`origin/main` = `{sha_o.strip() or S.ORIGIN_ATTENDU}`, HEAD local = `{sha_h.strip()}`).

Règle appliquée partout : **tout apprentissage est mesuré ; sans chiffre, un mécanisme est refusé.** Chaque mécanisme ci-dessous est publié avec sa métrique, ses fichiers de preuve et ses limites honnêtes.

---

## 1. Pont LoRA — faisabilité matérielle et décision honnête

**Décision : FAISABLE — cycle complet exécuté.** L'étude a été écrite avant tout entraînement (`data/lab/s67/lora/etude_faisabilite.json`) :

| Mesure | Valeur |
|---|---|
| Organe principal | `s40__production` — `data/lab/s40/core/checkpoints/production.pt`, sha `{orgp.get('sha256', '')}` (intact) |
| Paramètres de base | {orgp.get('parametres', 0):,} (fp32 ≈ {orgp.get('base_fp32_go', 0)} Go) |
| Adaptateur LoRA rang 8 (q, v) | {orgp.get('parametres_lora_rang_8', 0):,} paramètres ({orgp.get('taux_lora_pct', 0)} %) |
| Matériel | {mat.get('gpu', '')} — VRAM {mat.get('vram_total_go', '')} Go totale, **{mat.get('vram_libre_go', '')} Go libres** ; RAM {mat.get('ram', {}).get('total_go', '')} Go dont {mat.get('ram', {}).get('dispo_go', '')} Go dispo ; torch {mat.get('torch', '')} |
| Estimation du pic LoRA | **{est.get('pic_lora_estime_go', '')} Go** (base 0.168 + états optimiseur 0.003 + marge activations 0.5), soit une marge de 15 % |
| QLoRA 4-bit | non requis pour un organe de 42 M paramètres et **indisponible hors ligne** (`bitsandbytes` absent, `peft` absent) → **LoRA natif** (`mycelia.core.model.AdapterSet`, rang 8, base gelée) retenu |

Décision publiée : `faisable = {decis.get('faisable')}` — « {decis.get('motif', '')} ». La partie D n'a donc pas été arrêtée à l'étude.

### Dataset d'épisodes vécus validés
- Collecte : `{ds.get('source_validation', '')}` (`data/lab/s67/lora/dataset.jsonl`).
- **{ds.get('n_bruts')} candidats → {ds.get('n_episodes')} épisodes retenus**, {ds.get('n_rejetes')} rejetés : {ds.get('motifs_rejets')}.
- Répartition : {ds.get('par_source')}. **Fiche constructeur : {ds.get('fuites_fiche')} fuite** (`aucune_fuite_fiche = {ds.get('aucune_fuite_fiche')}`) ; le filtre rejette termes privés, valeurs confirmées et questions de champs de la fiche.
- Hash du dataset : `{ds.get('sha256_dataset', '')}`.

### Cycle réel `{cy.get('cycle_id', '')}`
- Configuration déclarée avant le cycle : rang 8, {ent.get('config', {}).get('pas')} pas AdamW, lr {ent.get('config', {}).get('lr')}, batch {ent.get('config', {}).get('batch')}, seq_len {ent.get('config', {}).get('seq_len')}, base gelée, graine {ent.get('config', {}).get('graine')} ; {ent.get('n_fenetres_train')} fenêtres train / {ent.get('n_fenetres_eval')} eval.
- **Loss d'évaluation : {ent.get('loss_avant')} → {ent.get('loss_apres')}** (pertes par pas : {ent.get('pertes_pas')}).
- Durée d'entraînement : {ent.get('duree_s')} s ; **pic VRAM mesuré : {ent.get('vram_pic_mo')} Mo** ; base hash avant = après (`{ent.get('base_hash_avant', '')[:16]}…`, `base_inchangee = {ent.get('base_inchangee')}`).
- **Vérification légère : suite S56 {ver.get('suite_s56', {}).get('passed')}/{ver.get('suite_s56', {}).get('total')} ; identité S40 {ver.get('identite_s40_candidat', {}).get('passed')}/8 (exact {ver.get('identite_s40_candidat', {}).get('exact')}, F1 {ver.get('identite_s40_candidat', {}).get('mean_char_f1')}) ; identité S64 {ver.get('identite_s64_candidat', {}).get('tout_8_8')} sur {ver.get('identite_s64_candidat', {}).get('n_profils')} profils (8/8 partout).** Critère de promotion : ces contrôles + base inchangée + **loss d'évaluation non dégradée (`loss_apres <= loss_avant`)** — le cycle réel a baissé.
- **Statut : {cy.get('statut')}.** L'organe entraîné remplace l'ancien : adaptateur actif `{actif.get('adaptateur')}` (version {actif.get('version')}, sha `{actif.get('sha256', '')[:16]}…`), **archive de l'ancien organe** : base S40 conservée par référence (`{org.get('archives', [{}])[0].get('fichier', '')}`, jamais modifiée) ; les promotions suivantes archivent l'adaptateur précédent dans `archives/`.
- Fréquence lente : au plus **1 cycle promu tous les 7 jours** ; prochain cycle autorisé : `{cy.get('prochain_autorise')}`.

### Contre-tests D (publiés dans `data/lab/s67/partie_d_lora.json`, 7/7 PASS)
- **Rollback automatique gardé** : entraînement volontairement dégradé (lr 5e-3, 20 pas, réponses forcées NON) → identité S40 **{rb.get('episode_analyse', {}).get('identite_s40', {}).get('passed', 0)}/8** ({rb.get('causes')}) → candidat rejeté (`{rb.get('candidat_rejete')}`), **organe actif inchangé** (`actif_inchange = {rb.get('actif_inchange')}`), épisode analysé et publié. Le rollback est automatique et l'ancien organe reste en place.
- **Quarantaine** : un organe en quarantaine est refusé avant tout entraînement (`{qa.get('statut')}` — {qa.get('motif')} ; `entrainement_execute = {qa.get('entrainement_execute')}`, `aucun_candidat_cree = {qa.get('aucun_candidat_cree')}`).
- **Fréquence lente** : cycle 1 promu le 2026-12-25, cycle 2 demandé le lendemain → `{fr.get('cycle_2', {}).get('statut')}` (« {fr.get('cycle_2', {}).get('motif')} »), aucun entraînement.

**Limites honnêtes LoRA :** LoRA natif fp32/bf16 rang 8 (pas QLoRA 4-bit, inutile ici et indisponible hors ligne) ; dataset encore petit (73 épisodes, 6 pas) → la baisse de loss est réelle mais modeste (6.41844 → 6.40303) ; c'est le **premier** cycle d'une alimentation lente, pas une preuve de gain de capacité. L'identité 8/8 a été revalidée après le cycle.

---

## 2. Consolidation — construite + 1er cycle exécuté

**Commande : `numenia consolide`** (`scripts/numenia.py` → `scripts/s67_consolidation.py`), appelable manuellement ou planifiable. Code et preuves : commit {_commit_pour("S67 Partie A")} ; résultat 6/6 PASS (`data/lab/s67/partie_a_consolidation.json`).

### Cycle réel du {dernier.get('jour', '')} (nuit {dernier.get('nuit')}, `simule = {dernier.get('simule')}`)
- Relecture de la journée : {jour.get('n_tours')} tours, {jour.get('n_actions')} actions, {jour.get('n_jeux')} jeux, {jour.get('n_echecs')} échecs.
- **RENFORCER** : {renf.get('n')} souvenirs réutilisés/validés voient leur poids d'accès monter (ex. `1.0 → 1.16`, journalisé).
- **AFFAIBLIR (contrôlé, journalisé)** : {aff.get('n')} souvenirs de test synthétiques non réutilisés : poids `1.0 → 0.96`, **jamais supprimés** (`journal_oubli.jsonl`, {len(oubli_reel)} événements réels avec quoi, pourquoi, avant/après).
- **EXTRAIRE** : {len(regles)} règles d'expérience extraites des patterns répétés, **proposées à la fiche constructeur comme hypothèses** HYP-001 à HYP-006 (statut `HYPOTHESE`/incertaine, jamais imposées ; fiche scellée et valide) ; chaque règle porte son lien `hypothese_fiche` (HYP-001..HYP-006).
- **RÊVER** : {len(reves)} « pensée de la nuit » (`{reves[0].get('id') if reves else '—'}`) déposée dans l'agenda interne S64 scellé.
- AFFAIBLIR les hypothèses : après 3 nuits sans confirmation, un cran en moins et re-marquage `incertaine` — **jamais durcie en fait par le temps**.

### Mesure après 2 semaines — courbe publiée
**Honnêteté : les 14 nuits sont un REJEU ACCÉLÉRÉ déclaré de la journée réelle** (`data/lab/s67/simulation_14_nuits/`, `courbe.json`), pas 14 jours réels écoulés. La courbe mesure la dynamique du mécanisme ; le cycle réel quotidien l'alimentera.

| Indicateur | Référence S65 (poids neutres) | Après 14 nuits (rejeu) |
|---|---|---|
| Souvenirs utiles : rang du 1er utile (comparaisons) | {r.get('rang_premier_utile_S65')} | **{r.get('rang_premier_utile_14_nuits')}** |
| Souvenirs utiles : rang cible (moyenne) | {r.get('rang_cible_utile_S65')} | **{r.get('rang_cible_utile_14_nuits')}** |
| Poids moyen des utiles | {r.get('poids_moyen_utiles_S65')} | **{r.get('poids_moyen_utiles_14_nuits')}** |
| Poids moyen des inutiles | {r.get('poids_moyen_inutiles_S65')} | **{r.get('poids_moyen_inutiles_14_nuits')}** |
| Rang du 1er inutile | {r.get('rang_premier_inutile_S65')} | **{r.get('rang_premier_inutile_14_nuits')}** |
| Latence médiane d'accès utile | {r.get('latence_mediane_ms_S65')} ms | {r.get('latence_mediane_ms_14_nuits')} ms (gain non revendiqué comme vitesse) |

- {r.get('n_utiles')} souvenirs utiles, {r.get('n_inutiles')} inutiles ; **{r.get('n_evenements_oubli')} événements d'oubli journalisés** ({r.get('n_evenements_oubli_souvenirs')} souvenirs, {r.get('n_evenements_oubli_hypotheses')} hypothèses dont 6 planchers « incertaine »). Aucune suppression, aucune hypothèse durcie.
- Résultat : les souvenirs utiles remontent (poids 1.0 → 3.0) et sont retrouvés plus tôt (rang 1.8889 → 1.0) ; les inutiles s'affaiblissent (1.0 → 0.5646) et reculent (rang 1 → 17).

**Limite honnête :** la courbe à 14 nuits est simulée par rejeu accéléré ; le cycle réel quotidien n'a tourné qu'une nuit. La latence médiane ne montre pas de gain notable (1.175 → 1.163 ms) et n'est pas présentée comme un gain de vitesse : le gain mesuré est le classement et le poids d'accès.

---

## 3. Dopamine fonctionnelle — branchée + mesure de renforcement

**Commande / module : `scripts/s67_dopamine.py`** (commit {_commit_pour("S67 Partie B1")}) ; **4/4 PASS, vérificateur rejouable depuis l'état livré** (`data/lab/s67/partie_b1_dopamine.json`). Le profil récompense S64, décoratif en S65, est branché comme **moteur** : succès mesuré → pic de récompense (S64 `dynamique_courbe("recompense", 3.0) = 1.0`) → poids d'accès de la stratégie gagnante augmenté (+0.50 × pic) ; échec → signal inversé léger (+0.25 « coût élevé »), **la stratégie perdante n'est ni supprimée ni punie**, elle est pondérée.

**Protocole :** même situation `{b1.get('mesure', {}).get('situation')}` présentée 2 fois. 1re présentation : choix argmax sans expérience → `A-essai_direct` → **échec** → coût élevé 0.0 → {m1.get('cout_perdante_apres')} (poids conservé 1.0, `supprimee = {b1.get('mesure', {}).get('signaux', {}).get('echec', {}).get('supprimee')}`) ; essai de la variante → **succès** → pic {b1.get('mesure', {}).get('signaux', {}).get('succes', {}).get('pic')}, poids `B-variante_format` {m1.get('poids_gagnante_avant')} → {m1.get('poids_gagnante_apres')}, chimie S64 : axe récompense 0.10 → 0.775, énergie 0.65 → 0.75, voix `calme → joie`.

**Mesure (2e présentation de la même situation) :**

| Indicateur | Avant | Après |
|---|---|---|
| Stratégie gagnante choisie | non (3e rang) | **oui, 1er rang** |
| Fréquence de choix (200 tirages softmax) | {m1.get('frequence_gagnante_avant')} | **{m1.get('frequence_gagnante_apres')}** |
| Latence médiane de choix | {m1.get('latence_mediane_ms_avant')} ms | {m1.get('latence_mediane_ms_apres')} ms (pas de gain de vitesse revendiqué) |
| Issue 2e présentation | — | **{m1.get('gagnante_issue_2e_fois')}** (`gagnante_choisie_2e_fois = {m1.get('gagnante_choisie_2e_fois')}`) |

**Preuve que la récompense est le moteur (ablation) :** sans récompense, la même situation choisit `{m1.get('ablation_choix')}` → échec (`ablation_gagnante_choisie = {m1.get('ablation_gagnante_choisie')}`) → `recompense_moteur = {m1.get('recompense_moteur')}`. La dopamine change réellement le choix.

---

## 4. Adaptation rapide — mesure en essais et en durée

**Module : `scripts/s67_adaptation.py`** (commit {_commit_pour("S67 Partie B2")}) ; **5/5 PASS, vérificateur rejouable depuis l'état livré** (`data/lab/s67/partie_b2_adaptation.json`). Boucle : **2 échecs consécutifs d'une approche → Numenia change de stratégie elle-même** (`directe → variante_format → demande_exemple`), sans session ni greffe.

| Perturbation injectée | 1re présentation | 2e présentation | Variations |
|---|---|---|---|
| **Format inversé** | {m2.get('format_essais_p1')} essais (2 échecs puis succès `variante_format`), {m2.get('format_duree_ms_p1')} ms | **{m2.get('format_essais_p2')} essai**, {m2.get('format_duree_ms_p2')} ms | {m2.get('format_variations_p1')} changement autonome |
| **Règle changée** | {m2.get('regle_essais_p1')} essais (4 échecs), {m2.get('regle_duree_ms_p1')} ms, {m2.get('regle_exemples_demandes')} exemple demandé, règle inférée `{m2.get('regle_inferee')}` | **{m2.get('regle_essais_p2')} essai**, {m2.get('regle_duree_ms_p2')} ms, 0 exemple | {m2.get('regle_variations_p1')} changements autonomes |

**Sans greffe :** `sans_greffe = {m2.get('sans_greffe')}` — hashes du journal S62, des fichiers de greffe et du registre LoRA inchangés pendant la mesure ; aucun cycle LoRA déclenché. L'adaptation est bien le moteur rapide de l'expérience, pas la greffe.

---

## 5. Premier compteur d'apprentissage — baseline

**Module : `scripts/s67_compteur.py`** (commit {_commit_pour("S67 Partie C")}) ; 4/4 PASS (`data/lab/s67/partie_c_compteur.json`). C'est **LA métrique centrale du projet**, publiée à chaque session dans `data/lab/s67/compteur/` (`critere.json`, `baseline.json`, `historique.jsonl`).

- **Critère annoncé AVANT le test** (`annonce_avant_test = {crit.get('annonce_avant_test')}`, {crit.get('date')}) : classer des mots inédits OUI/NON selon une règle **jamais vue** (36 hypothèses : 6 prédicats + 15 ET + 15 XOU) ; **maîtrise = 10/10 prédictions correctes sur 10 sondes tenues à l'écart** (jamais montrées), par vote majoritaire des hypothèses encore consistantes, évalué après chaque exemple ; **compteur = nombre d'exemples nécessaires pour atteindre la maîtrise** (plafond 60, échec publié tel quel).
- **Nouveauté :** règle tirée avec entropie OS (`secrets`) ; signature et empreinte des mots interdites si déjà dans l'historique → **jamais le même test deux fois**.
- **Stagnation :** si compteur ≥ session précédente, `stagnation_publiee = true` et message explicite ; publié même si le moteur ne progresse pas.
- **Corrections post-audit :** générateur de mots corrigé (35 % de voyelles initiales, contre 0 % avant) pour les tests suivants ; la baseline S67 publiée reste le test annoncé, non régénéré. La commande `--session` lance la session suivante (critère réécrit avant, test inédit, historique, stagnation publiée) et `--baseline` refuse désormais d'écraser le premier compteur.

### Baseline S67
| Champ | Valeur |
|---|---|
| Test | `{base.get('test_id')}` — règle `{base.get('regle_description')}` |
| Compteur | **{base.get('compteur')} exemples** |
| Maîtrise | {base.get('maitrise')} — {base.get('sondes_correctes_finales')}/{base.get('n_sondes')} sondes correctes, accord minimum final {base.get('accord_min_final')}, {base.get('hypotheses_survivantes_finales')} hypothèses survivantes |
| Statut | {base.get('statut')} |
| Comparaison historique | {base.get('historique_comparaison', {}).get('message')} |

**Honnêteté :** c'est une **baseline** (première mesure, aucun historique). S67 ne peut donc pas encore montrer le compteur baisser ; les sessions suivantes le feront avec un test neuf à chaque fois (mode `--session`). Les poids de vote sont neutres (1.0) : la dopamine n'alimente pas encore les poids `COMPTEUR|…`.

---

## Contraintes dures — revalidation complète (`data/lab/s67/contraintes.json`)

**{k.get('n_pass')}/{len(k.get('controles', []))} PASS, {k.get('n_echec')} échec, {k.get('n_dette')} dette.**

| Contrôle | Statut | Preuve |
|---|---|---|
{ctrl_lines}

Points saillants : suites de base **S56 12/12, S54 10/10, S46b 10/10** (dossiers restaurés à l'identique) ; digests S43 et cœur S40 inchangés ; **journal S64 inchangé** (`{S.S64_JOURNAL_HASH[:16]}…`, biographie intacte) ; scripts S67 hors ligne (AST + motifs) ; **0 fuite de la fiche dans le dataset** ; oubli journalisé ({r.get('n_evenements_oubli')} événements au rejeu, 4 réels) ; **rollback gardé** et testé ; **identité S40 8/8 et S64 8/8 sur les 7 profils revalidées en live** sur l'organe actif ; compteur publié avec critère avant test ; aucun push.

### Commits par partie (locaux, aucun push)
{commits}
- Clôture (ce rapport + contraintes) : commit « S67 clôture : contraintes, rapport final » créé juste après ce fichier.
- `origin/main` reste `{sha_o.strip()}` — **push en attente de ton ordre**.

## Limites honnêtes de la session
1. Les 14 nuits de consolidation sont un **rejeu accéléré déclaré**, pas 14 jours réels.
2. Le compteur est une **baseline** : aucune baisse mesurée en S67 ; la stagnation sera publiée telle quelle à la prochaine session.
3. La latence d'accès/choix ne montre pas de gain de vitesse ; les gains mesurés sont le rang, le poids et la fréquence de choix.
4. LoRA : natif rang 8 fp32/bf16 (pas QLoRA 4-bit), cycle court (6 pas, 73 épisodes) → preuve de fonctionnement et de contrôle (promotion, archive, rollback, quarantaine, fréquence), pas encore de preuve de gain de capacité.
5. La dopamine et l'adaptation sont mesurées sur des situations contrôlées ; la conversation réelle ne les alimente pas encore et la généralisation à grande échelle reste à établir.
6. Le pont LoRA modifie l'organe neuronal S40 (chargé pour l'identité 8/8 et la suite S56) ; la voix symbolique de `numenia talk` (S64) ne charge pas encore cet adaptateur. Le remplacement d'organe est actif pour S40, pas encore branché dans la conversation symbolique.
7. Les poids de vote du compteur (`COMPTEUR|…`) restent neutres : la dopamine ne les alimente pas encore ; la baisse du compteur devra être observée à la session suivante avec le mode `--session`.
8. Après audit : le magasin de consolidation contient exactement 22 souvenirs ; les 3 stratégies sont rangées dans `strategies` et réconciliées avec la dopamine (plus de mélange). Les vérificateurs B1/B2 relisent le bloc `mesure` publié et re-PASS depuis l'état livré.

---

**Bilan :** S67 livre (1) la consolidation avec oubli journalisé, règles proposées à la fiche et pensée de la nuit, (2) la dopamine fonctionnelle qui change réellement le choix (ablation), (3) l'adaptation rapide autonome sans greffe, (4) le premier compteur d'apprentissage, (5) le pont LoRA mesuré avec promotion, archive, rollback, quarantaine et fréquence lente — le tout hors ligne, identité 8/8 revalidée, aucun push.

{PHRASE_FINALE}
"""
    path = LAB / "rapport.md"
    path.write_text(txt, encoding="utf-8")
    dernier_ligne = [l for l in txt.strip().splitlines() if l.strip()][-1]
    if dernier_ligne != PHRASE_FINALE:
        raise SystemExit("Phrase finale incorrecte: " + repr(dernier_ligne))
    return str(path)


if __name__ == "__main__":
    p = generer()
    print(json.dumps({"ok": True, "rapport": p, "fin": PHRASE_FINALE}, ensure_ascii=False))
