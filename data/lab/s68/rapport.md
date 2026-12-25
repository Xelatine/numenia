# S68 — Numenia : la consolidation réelle, des vraies nuits, la baisse du compteur, le LoRA approfondi, le rattrapage des dettes

Session S68 · 2026-12-25T20:02:22+00:00 · 100 % hors ligne · aucun push (`origin/main` = `d53b8bda7a518478308990f09c2109779ebaaa6e`, HEAD local `e28fb08`).

## 1. Échecs et stagnations publiés en premier

### 1.1 Le compteur STAGNE — échec publié, pas maquillé

- **Baseline S67 : 5 exemples.** Les 3 mesures S68 avec priors d'expérience donnent **[4, 18, 5]**, moyenne **9.0** contre 5 en S67 (delta **+4.0**).
- **Direction publiée : `mixte` — baisse publiée : false — stagnation publiée : true.** Le meilleur chiffre isolé (4) n'est pas la métrique : la tendance sur 3 mesures est publiée telle quelle.
- **Cause mesurée par ablation** (mêmes règles, mêmes sondes tenues à l'écart, priors neutres au lieu des priors d'expérience) : deltas expérience − neutre = **+0 (paire_XOU_finit_voyelle), +7 (voyelles_ge_3), +0 (commence_voyelle)**. Les priors d'expérience n'ont pas fait baisser le compteur (0 sur deux règles, +7 sur une) : l'hypothèse « dormir avant un test aide via les priors de consolidation » **n'est pas soutenue** par ces mesures.
- **Analyse honnête** : une seule vraie nuit de consolidation a été vécue ; les priors sont dérivés de la prévalence lexicale du corpus consolidé, pas d'une structure de règles ; la dopamine a renforcé des ingrédients du compteur (`COMPTEUR|*`) sans transfert démontré vers des règles inédites. Aucune mesure n'a été relancée pour améliorer le chiffre ; les sondes sont renouvelées à chaque mesure et tenues à l'écart (10/10 sondes inédites, critère écrit avant test le 2026-12-25T19:17:51+00:00).
- **Statut** : compteur stagnant = **échec publié**. La courbe n'a pas baissé.

### 1.2 Autres limites et échecs publiés

- **Nuits réelles** : **1 couverte / 13 restantes**. Un cycle de sommeil ne se raccourcit pas par décret ; les nuits restantes seront consolidées au fil des jours réels par la tâche planifiée.
- **E1-07 — recapture des 8 anciens écrans : PARTIELLE, échec de méthode publié.** Le script réel `scripts/s68_ecrans.py` (mêmes clics OS que S66) a été exécuté : **le poste était verrouillé par Windows** (écran de verrouillage au premier plan, `GetForegroundWindow` = « Écran de verrouillage par défaut de Windows ») ; Windows a refusé le premier plan (`fg_est_fenetre=false`, 4 tentatives), donc **aucun clic OS n'a été envoyé et aucune capture n'a été produite** ; les originaux sont restés intacts. Ce qui manque : les 8 captures PNG et les clics OS réels ; critère de déblocage : relancer `scripts/s68_ecrans.py` sur un poste déverrouillé (script prêt, sandbox et vérifications incluses).
- **A1-12 : PARTIELLE.** Le HMAC-SHA256 local détecte l'altération et refuse une mauvaise clé, mais la clé locale est stockée à côté des scellements : un acteur local qui la lit peut resceler. Manque : clé matérielle (TPM/Keystore) ou ancre externe ; critère de déblocage publié.
- **C3-04 : voix déclarée à gabarits publiés.** Le repli silencieux sur le gabarit identité est réparé (réponse honnête « pas de gabarit »), mais Numenia n'utilise pas de décodeur de langage libre : la voix reste à gabarits, désormais dit explicitement.

## 2. Les vraies nuits : couvertes vs restantes, rejeu vs réel

- **Planificateur local** : tâche planifiée Windows `NumeniaConsolidation_S68` à **23:55 locale**, commande `numenia.py consolide --planifie`, chaque nuit sur la journée locale réellement écoulée. Vérifiée par interrogation directe de `schtasks` (tâche présente : True, commande Numenia consolide : True).
- **Rattrapage au réveil** : testé en sandbox (cycles 20→23/12) : les jours manqués 21 et 22 sont consolidés **en retard** et journalisés « consolidation en retard », le jour 23 est normal (`retards=[true, true, false]`).
- **Couvertes : 1 nuit réelle** (nuit 1, jour 2026-12-25) — **restantes : 13** (non simulées ; COURBE REELLE : seuls les cycles simule=False du magasin reel sont comptes. Les nuits restantes ne sont PAS simulees : elles seront consolidees par le planificateur au fil des jours reellement vecus. Le rejeu S67 reste publie separement comme simulation declaree.).

| Nuit | Source | Rang 1er utile | Rang cible utile | Poids moyen utiles | Poids moyen inutiles | Rang 1er inutile | Oublis journalisés |
|---|---|---|---|---|---|---|---|
| 0 | référence neutre | 1.8889 | 4.3333 | 1.00 | 1.00 | 1.0 | — |
| 1 | réelle (simule=False) | 1.0000 | 2.7778 | 1.16 | 0.96 | 9.0 | 4 |

- **Écart rejeu vs réel** : au point 1, écart = **0 partout** (`ecart_reel_moins_rejeu` = {"rang_premier_utile": 0.0, "poids_moyen_utiles": 0.0, "poids_moyen_inutiles": 0.0, "rang_premier_inutile": 0.0, "rang_cible_utile": 0.0}) ; le rejeu S67 s'avère identique au réel sur la seule nuit réellement vécue — preuve partielle, les 13 nuits restantes trancheront. Oublis réels sur la nuit 1 : 4 événements (contre 74 pour les 14 nuits du rejeu).
- **Contre-test nuit perturbée** (déclaré sandbox, pas une nuit réelle) : injection 6 tours repetes sur 'Quelle est ta couleur préférée ?' (pattern repete) + 10 tours synthetiques 'Question-cycle anormale' + 6 echecs de jeu. Réaction normale → renforcés 18, affaiblis 4, oublis 4, règles nouvelles 6 ; réaction perturbée → renforcés 19, affaiblis 14, oublis 14, règles nouvelles 7 ; différence : +10 affaiblis, +10 oublis, +1 règle, +6 échecs. La consolidation réagit différemment et le réagit est journalisé.

## 3. La courbe du compteur (tendance sur 3 mesures)

- **Critère annoncé avant test** (écrit le 2026-12-25T19:17:51+00:00, avant la première session) : classer des mots inédits OUI/NON selon une règle jamais vue, maîtrise = 10/10 predictions correctes sur 10 sondes tenues a l'ecart (jamais montrees comme exemples), vote majoritaire des hypotheses du version space encore consistantes, evalue apres chaque exemple, plafond 60, compteur = nombre d'exemples nécessaires pour atteindre la maîtrise.
- **Priors d'expérience (limite S67 corrigée)** : plus de priors neutres (`neutre=false`), base = {"paire": 0.9718, "longueur_ge_6": 0.7754, "commence_voyelle": 0.8399, "finit_voyelle": 1.2007, "lettre_doublee": 0.8405, "voyelles_ge_3": 0.7574} — prévalence lexicale issue du corpus consolidé, injectée comme poids `COMPTEUR|<base>` dans l'état dopamine, aucune sonde utilisée (`aucune_sonde_utilisee=true`).

| Mesure | Règle inédite | Compteur | Maîtrise | Sondes tenues à l'écart |
|---|---|---|---|---|
| 1 | `paire_XOU_finit_voyelle` — paire XOU finit_voyelle | **4** | True (10/10) | 10 inédites, jamais montrées |
| 2 | `voyelles_ge_3` — voyelles_ge_3 | **18** | True (10/10) | 10 inédites, jamais montrées |
| 3 | `commence_voyelle` — commence_voyelle | **5** | True (10/10) | 10 inédites, jamais montrées |

- **Tendance publiée** : mesures [4, 18, 5], moyenne 9.0, delta moyen vs baseline S67 (5) = +4.0, deltas entre mesures [14, -13], direction `mixte`, **baisse_publiee=false**, **stagnation_publiee=true**.
- **Contre-test d'ablation** : `paire_XOU_finit_voyelle` : expérience 4 vs neutre 4 (delta +0) ; `voyelles_ge_3` : expérience 18 vs neutre 11 (delta +7) ; `commence_voyelle` : expérience 5 vs neutre 5 (delta +0). La baisse ne vient donc ni du hasard ni d'un apprentissage des sondes ; elle ne vient pas non plus du mécanisme des priors sur ces 3 règles — publié.
- **Décision** : aucune 4e mesure, aucun réglage pour faire baisser le chiffre. La stagnation est le résultat publié.

## 4. Les cycles LoRA et la voix branchée sur l'adaptateur

### 4.1 Dataset du 2e cycle (169 épisodes, 0 fuite)

- **198 bruts → 169 épisodes valides**, 29 rejetés ({"terme_prive": 16, "doublon": 12, "question_fiche": 1}) ; sources {"S66_controle_PASS": 33, "S68_controle_PASS": 9, "journal_loi9_lab": 26, "memoire_S64_tour_original": 101} ; sha256 `3123882e7833f6a8ffb5973ba30de07298b6ce8946377fb87488c4c93b83864f`.
- 84 conversations réelles (`numenia talk`, 12 thèmes × 7) ont nourri la mémoire S64 (76 → 160 tours, originaux intacts) ; dataset S68 = 73 → **169 épisodes** (> 73 du cycle 1).
- **0 fuite de fiche** : filtre strict sur chaque ligne + manifeste `fuites_fiche=0` + **revue à l'œil de 20 épisodes tirés au sort** (graine 68) : 20/20 verdicts valides, 0 fuite, sha vérifié.
- **Anticipation justifiée** : précédent = 73 épisodes, moyenne = 73, seuil 2× = 146 ; volume 169 ≥ 146, justification publiée ; prochain cycle normal autorisé le 2027-01-01T19:29:37+00:00.

### 4.2 Cycle 2 promu (promotion conditionnée, rollback gardé)

- Cycle `LC68-20261225T192937-dcc6` — statut **promu** : 24 pas, lr 5e-5, rang LoRA 8, batch 4, base S40 gelée.
- **Loss : 6.207041 → 6.124736** (non dégradée, en baisse) ; durée 0.8 s, VRAM pic 319.27 Mo.
- **Vérifications avant promotion** : identité S40 **8/8**, identité S64 **{'calme': 8, 'recompense': 8, 'urgence': 8, 'nouveaute': 8, 'lien': 8, 'fatigue': 8, 'erreur': 8}** (8/8 × 7 profils), suite S56 **12/12**, base fichier inchangée (True).
- **Ancien adaptateur archivé** : `archives/archive_LC68-20261225T192937-dcc6_adaptateur_LC-20261225T173205-7ada.pt` ; nouvel actif `adaptateurs/adaptateur_LC68-20261225T192937-dcc6.pt` (version 2). **Rollback gardé** : contre-test sandbox `C2-rollback-garde` PASS (dégradation → rejet automatique, actif inchangé).
- *Note d'honnêteté* : le JSON de cycle a été reconstruit depuis l'organe actif et le registre après une faute de frappe dans le message de journal (promotion et sauvegardes déjà faites ; **aucun ré-entraînement**).

### 4.3 La voix branchée sur l'adaptateur (avant / après)

- L'adaptateur actif note chaque épisode (perte réelle adapté vs base) et l'épisode le mieux appris devient le contenu raconté ; le style S64 reste scellé.
- **Avant** (adaptateur v1, dataset 73) : épisode `S66-partie_6_dettes-R10-dettes` (gain de perte 0.027863) → « Je suis Numenia, construite. La semaine dernière, j'ai appris : Controle S66 R10-dettes : R10 — les 10 dettes S65 sont passées en revue : réparées avec…. Je le dis simplement. »
- **Après** (adaptateur v2, dataset 169) : épisode `S68-partie_b_compteur-B-nouveaute` (gain de perte 0.176908) → « Je suis Numenia, construite. La semaine dernière, j'ai appris : Controle S68 B-nouveaute : 3 mesures avec 3 regles differentes jamais vues, sondes renouvelees a chaque mesure…. Je le dis simplement. »
- **Contre-tests** : épisode changé=true, réponse changée=true, mieux après=true, style non dérivé=true ; **suite voix 10/10 sur génériques frais** (`10/10`, style_inchange=true) + suite S64 10/10 ; profil scellé OK.
- **Question vécue « Qu'as-tu appris la semaine dernière ? »** : avant « Je suis Numenia, construite. La semaine dernière, j'ai appris : Controle S66 R10-dettes : R10 — les 10 dettes S65 sont passées en revue : réparées avec…. Je le dis simplement. » / après « Je suis Numenia, construite. La semaine dernière, j'ai appris : Controle S68 B-nouveaute : 3 mesures avec 3 regles differentes jamais vues, sondes renouvelees a chaque mesure…. Je le dis simplement. ». La réponse après cite un épisode du dataset S68 (le contenu appris change avec l'adaptateur), sans dérive de style.
- **Tics C3-03 réalisés** : « vraiment », « pas encore », « je le vois » apparaissent dans la voix S68 (0 occurrence dans la voix S64).

## 5. Le bilan des dettes S65/S66 : zéro dette sans statut

**7 dettes, 0 sans statut** — compte : **5 RÉPARÉE**, **2 PARTIELLE**, **0 PERMANENTE** (`zero_dette_sans_statut=true`).

| Dette | Statut | Ce qui est fait / ce qui manque |
|---|---|---|
| A1-08 | **REPAREE** | registre de quarantaine S67 repris ; regle runtime dans s64_chimie.autoriser_organe qui lit le PROFIL CHIMIQUE ACTIF reel (etat_actif) : organe en quarantaine refuse quel que soit le profil actif (teste avec etat actif urgence) ; sandbox : cycle LoRA refuse avant tout entrainement, aucun candidat cree, profil actif intact |
| A1-09 | **REPAREE** | regles runtime dans s64_chimie : latence gated declaree avant mesure (60 + 180*(1-urgence) + 120*(1-energie) ms) appliquee par s68_voix.repondre et mesuree autour de la voix reelle ; abstention d'action par seuils d'axes appliquee par s64_constructeur.preparer_tour (talk/app/API) sur le profil chimique actif reel ; articulation avec la quarantaine d'organe via autoriser_organe |
| A1-12 | **PARTIELLE** | HMAC-SHA256 local en sidecar S68 sur les artefacts de session (cle locale de laboratoire, empreinte publiee) ; controle de tous les scellements reels ; contre-test d'alteration detectee et de mauvaise cle refusee **Manque** : la cle HMAC est stockee a cote des scellements : un acteur local qui peut lire le fichier peut resceler ; pas de cle materielle (TPM/Keystore) ni d'ancre de temps externe (100 % hors ligne) **Critère de déblocage** : disponibilite d'un stockage de cle materiel (TPM/Windows Credential Guard) ou d'une signature asynchrone externe ; alors re-sceller avec cle non exportable et re-tester l'alteration |
| C1-05 | **REPAREE** | s64_identite.profil_par_etat, s64_voix._etat_voix et s68_voix.repondre refusent explicitement un nom inconnu (ValueError) ; la surface reelle numenia talk sort en code 2 avec REFUS EXPLICITE (aucun repli calme) ; un profil personnalise par axes (s64_chimie.profil_personnalise) est accepte et son etat/clause sont calcules depuis les axes, jamais du nom (verifie en runtime sur la voix) ; composition S66 R4 conservee |
| C3-03 | **REPAREE** | les 3 tics declares sont realises dans la voix S68 branchee (creation : « Je le vois vraiment » ; pas encore : « Pas encore tout faire » / « je ne sais pas encore tout faire » ; vraiment present dans les reponses creation) ; bornes de style respectees, suite frais 10/10 + suite S64 10/10 |
| C3-04 | **REPAREE** | declaration explicite publiee de la voix comme GABARITS PUBLIES (sans decodeur neuronal libre) ; une question hors lexique ne retombe plus sur l'identite : reponse honnete « pas de gabarit » dans les 7 etats, dans les bornes ; l'adaptateur LoRA choisit le contenu appris (episode), pas la syntaxe |
| E1-07 | **PARTIELLE** | tentative de recapture reelle des 8 anciens ecrans (ORGANES, OBJECTIFS, FUSION, JOURNAL, API, PARLER, MOUVEMENTS, CONSTRUCTEUR) via scripts/s68_ecrans.py (fenetre Tk 1360x860, activation premier plan puis clics souris OS SetCursorPos/mouse_event, actions en sandbox, audio coupe, journal suspendu, originaux verifies sha256) ; ECHEC DE METHODE : le poste etait verrouille par Windows (ecran de verrouillage au premier plan), les 4 tentatives de premier plan ont ete refusees (fg_est_fenetre=false), aucun clic OS n'a ete envoye et aucune capture n'a ete produite ; originaux intacts **Manque** : 8 captures PNG et clics OS reels non realises : poste verrouille par Windows (fg_est_fenetre=false, 0 ecran traite, 0 capture) ; script pret avec sandbox et verifications **Critère de déblocage** : relancer scripts/s68_ecrans.py sur un poste deverrouille (ecran Windows deverrouille, fenetre Tk au premier plan) |

- **Contre-tests indépendants, runtime compris** : A1-09 latence mesurée autour de la voix réelle `s68_voix.repondre` (urgence 107.0 ms (cible 96.0), calme 292.3 ms (cible 282.0), fatigue 334.1 ms (cible 324.0)) et abstention runtime via `s64_constructeur.preparer_tour` (talk/app/API) sur profil chimique actif urgence (aucune question personnelle) + table d'abstention par axes + quarantaine ; A1-08 `s64_chimie.autoriser_organe` lit le profil chimique actif réel (`etat_actif.json` : urgence) et refuse l'organe en quarantaine, sandbox cycle LoRA refusé avant entraînement, aucun candidat, profil intact ; C1-05 3 noms inconnus refusés (`ValueError`) dans `profil_par_etat`, `s64_voix` et `s68_voix`, **CLI `numenia talk --etat profil_bidon` code retour 2 + REFUS EXPLICITE sans repli calme**, profil par axes (urgence avec nom « calme » → état `stress`) aussi en runtime, composition préservée ; A1-12 HMAC altéré détecté, mauvaise clé refusée, rescellement possible avec la clé locale publié ; C3-03 tics dans la voix S68, absents avant ; C3-04 hors lexique honnête dans les 7 états, dans les bornes ; E1-07 script prêt, bloqué par l'écran de verrouillage Windows (0 clic OS reçu, 0 capture, originaux intacts).

## Contraintes dures et vérifications

- **Contraintes S68 : 12/12 PASS, 0 ÉCHEC** — K1-suites=PASS, K2-digests=PASS, K3-hors-ligne=PASS, K4-fiche-jamais-dataset=PASS, K5-oubli-journalise=PASS, K6-rollback-garde=PASS, K7-identite-8-8=PASS, K8-compteur-publie=PASS, K9-pas-de-push-commits=PASS, K10-metrique-publiee=PASS, K11-s65-s66-geles-s67-scripts=PASS, K12-verifs-s67=PASS.
- **Vérificateurs S67 restent PASS** : dopamine 4 PASS, adaptation 5 PASS, compteur 4 PASS, consolidation 6 PASS, lora 7 PASS, contraintes 11 PASS.
- **Suites de base** : S56 12/12, S54 10/10, S46b 10/10 (dossiers restaurés à l'identique) ; **digests S40/S43/S64 inchangés** ; **identité S40 8/8 + S64 8/8 × 7 profils** vérifiée en direct sur l'organe actif v2 ; **aucun push**.
- **Dettes vérifiées par `scripts/s68_dettes.py --verifier`** : D-dettes-statut PASS, A1-09/A1-08/C1-05/A1-12/C3-03/C3-04 PASS ; **D-E1-07 ÉCHEC publié** (écran verrouillé, aucun clic OS ; statut PARTIELLE).

## Commits S68 (aucun push)

- `e28fb08 S68 cloture : contraintes K1-K12 12/12 PASS, verificateurs S67 restent PASS, rapport final data/lab/s68/rapport.md (stagnation en tete, 1/14 nuits reelles, tendance compteur [4,18,5], LoRA cycle 2 + voix branchee, 7 dettes avec statut)`
- `5f4b61a S68 Partie D : dettes S65/S66 — A1-08, A1-09, C1-05, C3-03, C3-04 reparees avec contre-tests ; A1-12 HMAC local PARTIELLE ; E1-07 recapture 8 ecrans tentee mais poste verrouille (PARTIELLE publiee, aucun clic OS recu)`
- `f936061 S68 Partie C : LoRA approfondi — voix branchee sur l'adaptateur (episode appris par perte reelle, suite 10/10 generiques frais), dataset 169 episodes relu a l'oeil, cycle 2 promu avec anticipation justifiee, ancien adaptateur archive`
- `d0a02bc S68 correctif Partie A : planificateur a 23:55 locale sur la journee locale vecue, rattrapage au reveil teste`
- `d62ad7c S68 Partie B : compteur — priors d'experience (consolidation + dopamine), 3 mesures inedites, tendance et ablation ; stagnation publiee`
- `c61002d S68 Partie A : nuits reelles — planificateur local, rattrapage journalise, courbe reelle vs rejeu, contre-test journee perturbee`
- Commit de clôture : contraintes + ce rapport.

---

Le rejeu est fini — les nuits sont réelles, la courbe est vivante, et chaque dette a désormais un statut sans ambiguïté
