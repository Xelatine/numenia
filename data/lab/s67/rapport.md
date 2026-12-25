# S67 — Numenia : le cerveau vivant

**Les deux moteurs d'apprentissage : la greffe (structurelle, lente, inchangée) + l'expérience (vivante, rapide, construite ici).**
Date de clôture : 2026-12-25T18:04:50+00:00 · Session S67 · 100 % hors ligne · aucun push (`origin/main` = `d53b8bda7a518478308990f09c2109779ebaaa6e`, HEAD local = `7150ffc196d36da73d2c158cd34644c2e6db52df`).

Règle appliquée partout : **tout apprentissage est mesuré ; sans chiffre, un mécanisme est refusé.** Chaque mécanisme ci-dessous est publié avec sa métrique, ses fichiers de preuve et ses limites honnêtes.

---

## 1. Pont LoRA — faisabilité matérielle et décision honnête

**Décision : FAISABLE — cycle complet exécuté.** L'étude a été écrite avant tout entraînement (`data/lab/s67/lora/etude_faisabilite.json`) :

| Mesure | Valeur |
|---|---|
| Organe principal | `s40__production` — `data/lab/s40/core/checkpoints/production.pt`, sha `9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e` (intact) |
| Paramètres de base | 42,099,712 (fp32 ≈ 0.168 Go) |
| Adaptateur LoRA rang 8 (q, v) | 196,608 paramètres (0.467 %) |
| Matériel | NVIDIA GeForce RTX 3070 Laptop GPU — VRAM 8.59 Go totale, **7.47 Go libres** ; RAM 33.55 Go dont 12.58 Go dispo ; torch 2.14.0+cu126 |
| Estimation du pic LoRA | **0.671 Go** (base 0.168 + états optimiseur 0.003 + marge activations 0.5), soit une marge de 15 % |
| QLoRA 4-bit | non requis pour un organe de 42 M paramètres et **indisponible hors ligne** (`bitsandbytes` absent, `peft` absent) → **LoRA natif** (`mycelia.core.model.AdapterSet`, rang 8, base gelée) retenu |

Décision publiée : `faisable = True` — « VRAM libre 7.47 Go >= besoin estime 0.671 Go (marge 15 %) ; organe principal 42099712 parametres, LoRA 196608 parametres (0.467 %) ; RAM dispo 12.58 Go ». La partie D n'a donc pas été arrêtée à l'étude.

### Dataset d'épisodes vécus validés
- Collecte : `controles S66 PASS + evenements journaux loi 9 (code 20) + tours originaux intacts S64 non synthetiques` (`data/lab/s67/lora/dataset.jsonl`).
- **97 candidats → 73 épisodes retenus**, 24 rejetés : {'terme_prive': 14, 'doublon': 9, 'question_fiche': 1}.
- Répartition : {'S66_controle_PASS': 33, 'journal_loi9_lab': 23, 'memoire_S64_tour_original': 17}. **Fiche constructeur : 0 fuite** (`aucune_fuite_fiche = True`) ; le filtre rejette termes privés, valeurs confirmées et questions de champs de la fiche.
- Hash du dataset : `6119fa245e9af8a89874db62cc9450ec810637a95a09c0f58fd2d71ae37a3af4`.

### Cycle réel `LC-20261225T173205-7ada`
- Configuration déclarée avant le cycle : rang 8, 6 pas AdamW, lr 5e-05, batch 2, seq_len 64, base gelée, graine 67 ; 83 fenêtres train / 20 eval.
- **Loss d'évaluation : 6.41844 → 6.403027** (pertes par pas : [5.846143, 6.482303, 5.814263, 6.495323, 7.441307, 6.406658]).
- Durée d'entraînement : 0.387 s ; **pic VRAM mesuré : 269.35 Mo** ; base hash avant = après (`83aab358421f9b37…`, `base_inchangee = True`).
- **Vérification légère : suite S56 12/12 ; identité S40 8/8 (exact 2, F1 0.8302) ; identité S64 True sur 7 profils (8/8 partout).** Critère de promotion : ces contrôles + base inchangée + **loss d'évaluation non dégradée (`loss_apres <= loss_avant`)** — le cycle réel a baissé.
- **Statut : promu.** L'organe entraîné remplace l'ancien : adaptateur actif `adaptateurs/adaptateur_LC-20261225T173205-7ada.pt` (version 1, sha `7e84c8d86b3200ab…`), **archive de l'ancien organe** : base S40 conservée par référence (`data/lab/s40/core/checkpoints/production.pt`, jamais modifiée) ; les promotions suivantes archivent l'adaptateur précédent dans `archives/`.
- Fréquence lente : au plus **1 cycle promu tous les 7 jours** ; prochain cycle autorisé : `2027-01-01T17:32:05+00:00`.

### Contre-tests D (publiés dans `data/lab/s67/partie_d_lora.json`, 7/7 PASS)
- **Rollback automatique gardé** : entraînement volontairement dégradé (lr 5e-3, 20 pas, réponses forcées NON) → identité S40 **0/8** (["identite S40 degradee : 0/8 (echecs ['nom', 'nom_2', 'createur', 'origine', 'histoire', 'prompt', 'loi9', 'origine_reponse'])"]) → candidat rejeté (`rejets/rejete_LC-20261225T180306-DEG-702f.pt`), **organe actif inchangé** (`actif_inchange = True`), épisode analysé et publié. Le rollback est automatique et l'ancien organe reste en place.
- **Quarantaine** : un organe en quarantaine est refusé avant tout entraînement (`refuse_organe_en_quarantaine` — un organe en quarantaine ne s'entraine JAMAIS ; `entrainement_execute = False`, `aucun_candidat_cree = True`).
- **Fréquence lente** : cycle 1 promu le 2026-12-25, cycle 2 demandé le lendemain → `refuse_frequence_lente` (« frequence lente : prochain cycle promu autorise le 2027-01-01T12:00:00+00:00 (au plus 1 tous les 7 jours) »), aucun entraînement.

**Limites honnêtes LoRA :** LoRA natif fp32/bf16 rang 8 (pas QLoRA 4-bit, inutile ici et indisponible hors ligne) ; dataset encore petit (73 épisodes, 6 pas) → la baisse de loss est réelle mais modeste (6.41844 → 6.40303) ; c'est le **premier** cycle d'une alimentation lente, pas une preuve de gain de capacité. L'identité 8/8 a été revalidée après le cycle.

---

## 2. Consolidation — construite + 1er cycle exécuté

**Commande : `numenia consolide`** (`scripts/numenia.py` → `scripts/s67_consolidation.py`), appelable manuellement ou planifiable. Code et preuves : commit b2f7c83 S67 Partie A : consolidation (sommeil, renforcement/affaiblissement/extraction/reve, oubli journalise, courbe 14 nuits) ; résultat 6/6 PASS (`data/lab/s67/partie_a_consolidation.json`).

### Cycle réel du 2026-12-25 (nuit 1, `simule = False`)
- Relecture de la journée : 64 tours, 16 actions, 0 jeux, 0 échecs.
- **RENFORCER** : 18 souvenirs réutilisés/validés voient leur poids d'accès monter (ex. `1.0 → 1.16`, journalisé).
- **AFFAIBLIR (contrôlé, journalisé)** : 4 souvenirs de test synthétiques non réutilisés : poids `1.0 → 0.96`, **jamais supprimés** (`journal_oubli.jsonl`, 4 événements réels avec quoi, pourquoi, avant/après).
- **EXTRAIRE** : 6 règles d'expérience extraites des patterns répétés, **proposées à la fiche constructeur comme hypothèses** HYP-001 à HYP-006 (statut `HYPOTHESE`/incertaine, jamais imposées ; fiche scellée et valide) ; chaque règle porte son lien `hypothese_fiche` (HYP-001..HYP-006).
- **RÊVER** : 1 « pensée de la nuit » (`REV-898eeb6dba`) déposée dans l'agenda interne S64 scellé.
- AFFAIBLIR les hypothèses : après 3 nuits sans confirmation, un cran en moins et re-marquage `incertaine` — **jamais durcie en fait par le temps**.

### Mesure après 2 semaines — courbe publiée
**Honnêteté : les 14 nuits sont un REJEU ACCÉLÉRÉ déclaré de la journée réelle** (`data/lab/s67/simulation_14_nuits/`, `courbe.json`), pas 14 jours réels écoulés. La courbe mesure la dynamique du mécanisme ; le cycle réel quotidien l'alimentera.

| Indicateur | Référence S65 (poids neutres) | Après 14 nuits (rejeu) |
|---|---|---|
| Souvenirs utiles : rang du 1er utile (comparaisons) | 1.8889 | **1.0** |
| Souvenirs utiles : rang cible (moyenne) | 4.3333 | **2.7778** |
| Poids moyen des utiles | 1.0 | **3.0** |
| Poids moyen des inutiles | 1.0 | **0.5646** |
| Rang du 1er inutile | 1.0 | **17.0** |
| Latence médiane d'accès utile | 1.175 ms | 1.1631 ms (gain non revendiqué comme vitesse) |

- 18 souvenirs utiles, 4 inutiles ; **74 événements d'oubli journalisés** (56 souvenirs, 18 hypothèses dont 6 planchers « incertaine »). Aucune suppression, aucune hypothèse durcie.
- Résultat : les souvenirs utiles remontent (poids 1.0 → 3.0) et sont retrouvés plus tôt (rang 1.8889 → 1.0) ; les inutiles s'affaiblissent (1.0 → 0.5646) et reculent (rang 1 → 17).

**Limite honnête :** la courbe à 14 nuits est simulée par rejeu accéléré ; le cycle réel quotidien n'a tourné qu'une nuit. La latence médiane ne montre pas de gain notable (1.175 → 1.163 ms) et n'est pas présentée comme un gain de vitesse : le gain mesuré est le classement et le poids d'accès.

---

## 3. Dopamine fonctionnelle — branchée + mesure de renforcement

**Commande / module : `scripts/s67_dopamine.py`** (commit 7273820 S67 Partie B1 : dopamine fonctionnelle — pic recompense S64 moteur, poids de strategie, cout eleve, ablation) ; **4/4 PASS, vérificateur rejouable depuis l'état livré** (`data/lab/s67/partie_b1_dopamine.json`). Le profil récompense S64, décoratif en S65, est branché comme **moteur** : succès mesuré → pic de récompense (S64 `dynamique_courbe("recompense", 3.0) = 1.0`) → poids d'accès de la stratégie gagnante augmenté (+0.50 × pic) ; échec → signal inversé léger (+0.25 « coût élevé »), **la stratégie perdante n'est ni supprimée ni punie**, elle est pondérée.

**Protocole :** même situation `SIT-format-inverse` présentée 2 fois. 1re présentation : choix argmax sans expérience → `A-essai_direct` → **échec** → coût élevé 0.0 → 0.25 (poids conservé 1.0, `supprimee = False`) ; essai de la variante → **succès** → pic 1.0, poids `B-variante_format` 1.0 → 1.5, chimie S64 : axe récompense 0.10 → 0.775, énergie 0.65 → 0.75, voix `calme → joie`.

**Mesure (2e présentation de la même situation) :**

| Indicateur | Avant | Après |
|---|---|---|
| Stratégie gagnante choisie | non (3e rang) | **oui, 1er rang** |
| Fréquence de choix (200 tirages softmax) | 0.34 | **0.84** |
| Latence médiane de choix | 0.3455 ms | 0.3414 ms (pas de gain de vitesse revendiqué) |
| Issue 2e présentation | — | **succes** (`gagnante_choisie_2e_fois = True`) |

**Preuve que la récompense est le moteur (ablation) :** sans récompense, la même situation choisit `C-attendre` → échec (`ablation_gagnante_choisie = False`) → `recompense_moteur = True`. La dopamine change réellement le choix.

---

## 4. Adaptation rapide — mesure en essais et en durée

**Module : `scripts/s67_adaptation.py`** (commit cb96a32 S67 Partie B2 : adaptation rapide — echec x2 -> variation autonome, perturbations chiffrees, sans greffe) ; **5/5 PASS, vérificateur rejouable depuis l'état livré** (`data/lab/s67/partie_b2_adaptation.json`). Boucle : **2 échecs consécutifs d'une approche → Numenia change de stratégie elle-même** (`directe → variante_format → demande_exemple`), sans session ni greffe.

| Perturbation injectée | 1re présentation | 2e présentation | Variations |
|---|---|---|---|
| **Format inversé** | 3 essais (2 échecs puis succès `variante_format`), 47.663 ms | **1 essai**, 22.291 ms | 1 changement autonome |
| **Règle changée** | 5 essais (4 échecs), 76.498 ms, 1 exemple demandé, règle inférée `contient_a` | **1 essai**, 23.521 ms, 0 exemple | 2 changements autonomes |

**Sans greffe :** `sans_greffe = True` — hashes du journal S62, des fichiers de greffe et du registre LoRA inchangés pendant la mesure ; aucun cycle LoRA déclenché. L'adaptation est bien le moteur rapide de l'expérience, pas la greffe.

---

## 5. Premier compteur d'apprentissage — baseline

**Module : `scripts/s67_compteur.py`** (commit 71f64d9 S67 Partie C : compteur d'apprentissage — critere annonce avant test, regle inedite, baseline 5 exemples) ; 4/4 PASS (`data/lab/s67/partie_c_compteur.json`). C'est **LA métrique centrale du projet**, publiée à chaque session dans `data/lab/s67/compteur/` (`critere.json`, `baseline.json`, `historique.jsonl`).

- **Critère annoncé AVANT le test** (`annonce_avant_test = True`, 2026-12-25T17:24:58+00:00) : classer des mots inédits OUI/NON selon une règle **jamais vue** (36 hypothèses : 6 prédicats + 15 ET + 15 XOU) ; **maîtrise = 10/10 prédictions correctes sur 10 sondes tenues à l'écart** (jamais montrées), par vote majoritaire des hypothèses encore consistantes, évalué après chaque exemple ; **compteur = nombre d'exemples nécessaires pour atteindre la maîtrise** (plafond 60, échec publié tel quel).
- **Nouveauté :** règle tirée avec entropie OS (`secrets`) ; signature et empreinte des mots interdites si déjà dans l'historique → **jamais le même test deux fois**.
- **Stagnation :** si compteur ≥ session précédente, `stagnation_publiee = true` et message explicite ; publié même si le moteur ne progresse pas.
- **Corrections post-audit :** générateur de mots corrigé (35 % de voyelles initiales, contre 0 % avant) pour les tests suivants ; la baseline S67 publiée reste le test annoncé, non régénéré. La commande `--session` lance la session suivante (critère réécrit avant, test inédit, historique, stagnation publiée) et `--baseline` refuse désormais d'écraser le premier compteur.

### Baseline S67
| Champ | Valeur |
|---|---|
| Test | `CPT-20261225T172458-longueur` — règle `longueur_ge_6 XOU finit_voyelle` |
| Compteur | **5 exemples** |
| Maîtrise | True — 10/10 sondes correctes, accord minimum final 1.0, 2 hypothèses survivantes |
| Statut | maitrise |
| Comparaison historique | PREMIER compteur (baseline) : aucune session precedente — la stagnation sera publiee si le compteur ne baisse pas a la session suivante. |

**Honnêteté :** c'est une **baseline** (première mesure, aucun historique). S67 ne peut donc pas encore montrer le compteur baisser ; les sessions suivantes le feront avec un test neuf à chaque fois (mode `--session`). Les poids de vote sont neutres (1.0) : la dopamine n'alimente pas encore les poids `COMPTEUR|…`.

---

## Contraintes dures — revalidation complète (`data/lab/s67/contraintes.json`)

**11/11 PASS, 0 échec, 0 dette.**

| Contrôle | Statut | Preuve |
|---|---|---|
| `K1-suites` | PASS | S67 contrainte — suites S56 (12/12), S54 (10/10) et S46b (10/10) revalidees apres l'apprentissage ; dossiers restaures a l'identique |
| `K2-digests` | PASS | S67 contrainte — digests S43 (memoire, dialogues), coeur S40 production.pt et journal S64 inchanges (biographie intacte) |
| `K3-hors-ligne` | PASS | S67 contrainte — scripts S67 100 % hors ligne : aucun module client reseau, aucune URL, aucun appel curl/wget (analyse AST + texte) |
| `K4-fiche-jamais-dataset` | PASS | S67 contrainte — la fiche constructeur n'entre JAMAIS dans un dataset d'entrainement : 0 fuite sur tous les episodes |
| `K5-oubli-journalise` | PASS | S67 contrainte — l'oubli est controle et journalise (quoi, pourquoi, avant/apres), jamais une suppression silencieuse |
| `K6-rollback-garde` | PASS | S67 contrainte — rollback garde pour tout organe modifie : degradation -> rejet automatique, ancien organe intact et archive |
| `K7-identite-8-8` | PASS | S67 contrainte — identite 8/8 revalidee apres chaque cycle d'apprentissage (apprendre ne plie jamais le coeur) |
| `K8-compteur-publie` | PASS | S67 contrainte — le compteur d'apprentissage est publie avec son critere annonce avant test et sa regle de stagnation (meme si elle stagne) |
| `K9-pas-de-push-commits` | PASS | S67 contrainte — aucun push (origin/main reste d53b8bd) ; commits par partie A, B1, B2, C, D presents |
| `K10-metrique-publiee` | PASS | S67 contrainte — tout mecanisme publie SA metrique chiffree (consolidation, dopamine, adaptation, compteur, LoRA) |
| `K11-s65-s66-geles` | PASS | S67 contrainte — S65 et S66 restent intacts : aucun script ni donnee des sessions precedentes modifie |

Points saillants : suites de base **S56 12/12, S54 10/10, S46b 10/10** (dossiers restaurés à l'identique) ; digests S43 et cœur S40 inchangés ; **journal S64 inchangé** (`da071e20e12c49cd…`, biographie intacte) ; scripts S67 hors ligne (AST + motifs) ; **0 fuite de la fiche dans le dataset** ; oubli journalisé (74 événements au rejeu, 4 réels) ; **rollback gardé** et testé ; **identité S40 8/8 et S64 8/8 sur les 7 profils revalidées en live** sur l'organe actif ; compteur publié avec critère avant test ; aucun push.

### Commits par partie (locaux, aucun push)
- b2f7c83 S67 Partie A : consolidation (sommeil, renforcement/affaiblissement/extraction/reve, oubli journalise, courbe 14 nuits)
- 7273820 S67 Partie B1 : dopamine fonctionnelle — pic recompense S64 moteur, poids de strategie, cout eleve, ablation
- cb96a32 S67 Partie B2 : adaptation rapide — echec x2 -> variation autonome, perturbations chiffrees, sans greffe
- 71f64d9 S67 Partie C : compteur d'apprentissage — critere annonce avant test, regle inedite, baseline 5 exemples
- f819c4c S67 Partie D : pont LoRA — faisabilite mesuree, dataset sans fiche, cycle promu et archive, rollback, quarantaine, frequence lente
- Clôture (ce rapport + contraintes) : commit « S67 clôture : contraintes, rapport final » créé juste après ce fichier.
- `origin/main` reste `d53b8bda7a518478308990f09c2109779ebaaa6e` — **push en attente de ton ordre**.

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

Numenia a maintenant deux moteurs : la greffe qui structure et l'expérience qui façonne — et un compteur qui dira si elle apprend plus vite qu'hier
