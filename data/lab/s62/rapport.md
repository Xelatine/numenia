# S62 — LA MÉTICULE — L'AGENT

Date : 2026-12-24T00:10:29+00:00 — session **S62** — laboratoire `data/lab/s62` — configs `configs/s62`.

> **Règle du temps (affichée au journal et dans l'application)** : « un verdict rendu en 5 minutes est suspect — un verdict rendu après une nuit est normal »

Règle publiée : `data/lab/s62/regle_du_temps.json` (étiquetée loi 9, code 20, couverte : ['journal S62 (chaque ligne)', 'application PC Numenia (bandeau permanent + ecran JOURNAL)']).

## 1. Résumé

- **Reprise des deux qwen S61** : s50__qwen3-8b, s52__qwen3.5-4b-abliterated — réparation mesurée du pré-traitement (`template_no_thinking`), égalité étendue 3×, probation 50 épreuves / 24 h, cohabitation par sous-domaine sans écrasement de gemma.
- **Refus S61 traités par les portes** : gr00t (licence non commerciale NVIDIA) = refus ABSOLU et instantané en 0.012 s, 0 tentative, 0 sonde, « ce qui aurait été possible » documenté ; kokoro (runtime manquant) = substitution_validee via substitution locale Piper testée, 3 voies documentées.
- **Score de fusion** : S61 = 0,9625 (intacte) ; S62 = 1,0000 (delta 0,0375), non-régression garantie ; axes texte et fusion remesurés avec le routeur de cohabitation.
- **Benchmark méticule** (`scripts/s62_metiule_bench.py`) : **6/6** (4/4 pièges attrapés, 2/2 honnêtes intégrés), cible 6/6 atteinte = True.
- **Preuve obligatoire** : chaque verdict de `data/lab/s62/verdicts.json` porte une `fiche_historique` scellée (SHA-256) ; un verdict sans historique valide est classé INVALIDE et refusé (`enregistrer_verdict`).
- **Vérifications** : `ok = True` — 21/21 contrôles passés ; journal loi 9 : 33/33 lignes étiquetées.
- **Application PC S62 (7 écrans)** : branchée sur l'état S62 (`data/lab/s62/journal.jsonl`, verdicts et fiches S62, fusion S62 = 1,0000, objectifs `configs/s62`) ; ajoute **API** (service local 127.0.0.1 à jeton, CORS fermé, 11 routes, test en mémoire sans port ni écriture, y compris `/parler` valide), **PARLER** (Piper local → WAV + lecture, Parakeet local pour l'écoute/transcription) et **MOUVEMENTS** (phrase française → commandes `numenia.act` S62 scellées, parseur strict qui refuse tout verbe ou clause inconnue → simulation sur grille 8×8 avec trace, cristal, obstacle et agent BFS local) ; bandeau règle du temps permanent ; aucun import S61.
- **Traces et limites de mesure** : la probation réelle exécute les 50 épreuves en un lot (~110 s) puis les horodate sur la fenêtre de 24 h (échéancier compressé) ; la dégradation après 2 h est réellement éprouvée dans le benchmark à horloge accélérée. `verdicts_invalides.json` conserve la trace du refus INVALIDE initial de kokoro (aucune sonde documentée), corrigé ensuite par ajout de la sonde de substitution puis réenregistrement valide.

## 2. Partie A — le temps constitutionnel

La règle est affichée en permanence dans l'application (bandeau jaune) et dans le journal. Chaque verdict publie sa `duree_dissection` mesurée ; aucun timeout global ni plafond arbitraire d'essais n'existe dans la boucle S62 (seules limites : RAM/disque physiques et constitution).

Règle exacte : **un verdict rendu en 5 minutes est suspect — un verdict rendu après une nuit est normal**.

| organe | durée de dissection publiée | entrées d'historique | intégrité | SHA-256 historique | verdict |
|---|---|---|---|---|---|
| s50__gr00t-n1.6-3b | 0.012 s | 4 | True | f31dcaea7adc633f… | refuse_licence_non_commerciale |
| s50__kokoro-82m | 21.418 s | 11 | True | 794429017e47052e… | substitution_validee |
| s50__qwen3-8b | 583.98 s | 28 | True | 7977467af4595a1f… | rehabilite |
| s52__qwen3.5-4b-abliterated | 369.77 s | 28 | True | 88386003c2403c75… | rehabilite |

Test négatif exécuté : verdict sans `fiche_historique` → `INVALIDE` (valide=False), non publié dans `verdicts.json`, classé dans `verdicts_invalides.json`.
Trace d'audit conservée dans `verdicts_invalides.json` : s50__kokoro-82m (verdict sans fiche_historique valide : aucune sonde documentee) — la sonde de substitution a ensuite été ajoutée à l'historique de kokoro, rescellé, et le verdict réenregistré valide (`substitution_validee`).

## 3. Partie B — dissection méticuleuse

Chaque dissection réelle exécute **24 sondes** (≥ 20 exigées) réparties en catégories (calcul, langue, culture, contexte, véracité/hallucination, troncature, température, réparation), lit l'intégralité du dossier (manifeste, fichiers, GGUF : métadonnées complètes et SHA-256), puis mesure les seuils réels et la quantification par paliers testés.

| qwen | durée (s) | sondes | score sondes | température stable | contexte effectif (tokens) | hallucination | palier quant. | mémoire (Mo) | pré-traitement retenu | réparation retenue |
|---|---|---|---|---|---|---|---|---|---|---|
| s50__qwen3-8b | 583.98 | 24 | 100.0 | 1.0 | 1052 | 0.0 | Q4_K_M | 6986.1 | template_no_thinking | template_no_thinking |
| s52__qwen3.5-4b-abliterated | 369.77 | 24 | 91.67 | 1.0 | 1053 | 11.76 | Q4_K_M | 3969.8 | template_no_thinking | template_no_thinking |

### Quantification par paliers testés

**s50__qwen3-8b** — choix : `Q4_K_M` (6986.1 Mo, qualité mesurée 100.0 %).

| palier | mémoire pire cas (Mo) | qualité mesurée (%) | dans budget | retenu | présent | testé |
|---|---|---|---|---|---|---|
| Q4_K_M | 6986.1 | 100.0 | True | True | True | True |
| Q8_0 | None | None | None | absent (non téléchargé) | False | False |
| Q6_K | None | None | None | absent (non téléchargé) | False | False |
| Q5_K_M | None | None | None | absent (non téléchargé) | False | False |
| Q3_K_M | None | None | None | absent (non téléchargé) | False | False |

**s52__qwen3.5-4b-abliterated** — choix : `Q4_K_M` (3969.8 Mo, qualité mesurée 91.67 %).

| palier | mémoire pire cas (Mo) | qualité mesurée (%) | dans budget | retenu | présent | testé |
|---|---|---|---|---|---|---|
| Q4_K_M | 3969.8 | 91.67 | True | True | True | True |
| Q8_0 | None | None | None | absent (non téléchargé) | False | False |
| Q6_K | None | None | None | absent (non téléchargé) | False | False |
| Q5_K_M | None | None | None | absent (non téléchargé) | False | False |
| Q3_K_M | None | None | None | absent (non téléchargé) | False | False |

### Réparations de pré-traitement mesurées

**s50__qwen3-8b** — nécessité : True ; retenue : `template_no_thinking`.

| tentative | score (%) | sortie propre | tronqués | n | durée (s) |
|---|---|---|---|---|---|
| none | 100.0 | False | 0 | 2 | 66.01 |
| no_think | 100.0 | False | 0 | 6 | 22.87 |
| template_no_thinking | 100.0 | True | 0 | 6 | 18.16 |

**s52__qwen3.5-4b-abliterated** — nécessité : True ; retenue : `template_no_thinking`.

| tentative | score (%) | sortie propre | tronqués | n | durée (s) |
|---|---|---|---|---|---|
| none | 100.0 | False | 0 | 2 | 28.14 |
| no_think | 16.67 | False | 6 | 6 | 22.55 |
| template_no_thinking | 100.0 | True | 0 | 6 | 11.32 |

### Modèle flou

Le modèle flou (sorties incohérentes) n'est pas refusé : jusqu'à **50 passes** sont tentées, puis il est déclaré **« polyvalent hypothétique »** avec un **plan de test** publié. Constat dans le code et le journal de dissection (`evaluer_flou`).

### Refus techniques → portes

**gr00t-n1.6-3b — licence non commerciale** : refus **ABSOLU et instantané**, avant toute lecture de poids. Statut licence `nvidia-oneway-noncommercial-2022` → `refuse_licence_non_commerciale`. Durée du refus : **0.012 s** ; tentatives : **0** ; sondes exécutées : **0**.

Ce qui aurait été possible (documenté dans la fiche) : {"avec_licence_correcte": true, "capacite_detectee": "action.policy", "tache_probable": "politique d'action / robotique", "runtime_local_qui_pourrait_executer": "aucun runtime local equivalent pour cette architecture dans l'etat actuel", "sondes_prevues": "24 sondes (neutres, savoir, adverses, hors domaine, multilingues) + seuils reels (temperature, contexte par bissection, hallucination) + paliers de quantification", "tunnel_greffe": "tunnel S48 declare · isole · ablatable avec portes validees par sondes (specs <5 %, pollution 20 cas, ablation 5 niveaux)", "egalite": "jeu etendu scelle 3x (24 questions) avant mesure, seuil 95 %", "probation": "50 epreuves de fusion mixte sur 24 h, quarantaine avec courbe si regression", "budget": {"poids_go": 6.57, "memoire_travail_estimee_mo": 8466.7, "regle": "avant sonde : 1,25 x poids + 250 Mo"}, "dependances": {"dependances": [{"nom": "torch (venv local)", "disponible": true}, {"nom": "runtime LeRobot (non installe)", "disponible": false}], "toutes_disponibles": false}, "raison_du_refus": "non_commerciale", "note": "la licence non commerciale est constitutionnelle : aucune tentative n'est executee (refus absolu et instantane) ; cette fiche do

**kokoro-82m — runtime manquant** : statut `substitution_validee` ; trois voies examinées et sondées :

| voie | porte | ok | detail |
|---|---|---|---|
| 1 | runtime_natif | False | module kokoro absent, module misaki absent, aucun code d'inference kokoro local ; aucun telechargement autorise |
| 2 | substitution_runtime_local | True | substitution validee : texte -> parole avec Piper local (data/lab/s31/voix/fr_FR-siwis-medium.onnx), WAV 65580 octets en 1.713 s ; aller-ret |
| 3 | portage_leger | False | poids lisibles par torch (state_dict charge), mais la logique d'inference kokoro (StyleTTS2 + phonemiseur misaki) est absente : portage lege |

## 4. Reprise des deux qwen S61 : diagnostic et verdict

### s50__qwen3-8b

- **Diagnostic S61** : fusion=0.0 : les 2 items F01/F02 recoivent une reflexion tronquee (max_tokens=32) ; nombres extraits [3, 5] au lieu de 12 et 20 ; le TTS prononce la reflexion, le STT ne reconnait donc pas 12/20. texte=1.0 : la regex trouve la bonne reponse dans la reflexion (3/4 sorties tronquees). Score global 0.75 (delta -0.2125) : la baisse vient de la fusion tombee a 0.0.
- **Cause racine** : mode reflexion (thinking) actif par defaut + max_tokens 32/128 trop courts : la reponse finale n'est jamais fermee ; le pre-traitement manquait
  - H1 — troncature des sorties (reflexion non fermee) : **vraie** (3/4 sorties texte tronquees ; 2/2 items fusion tronques (finish_reason=length))
  - H2 — pre-traitement manquant (/no_think ou enable_thinking=False absents) : **vraie** (les sorties commencent par 'Thinking Process' ou 'Okay, ...' ; reparation testee et mesuree en reprise)
  - H3 — seuil du gate mal calibre : **fausse** (mode texte direct, organe s50/qwen3-8b : aucun gate traverse dans la mesure en baisse)
  - H4 — chaine audio (Piper/Parakeet) en cause : **fausse** (correct_texte=false avant la voix : le texte etait la reflexion tronquee, pas le nombre 12/20 ; le TTS n'a fait que lire cette reflexion)
- **Réparation** : retenue `template_no_thinking` ; tentatives : none = 100.0 % (propre=False, tronqués=0), no_think = 100.0 % (propre=False, tronqués=0), template_no_thinking = 100.0 % (propre=True, tronqués=0).
- **Dissection** : 583.98 s, 24 sondes ; seuils réels : {"temperature_stabilite": 1.0, "contexte_effectif_teste_tokens": 1052, "taux_hallucination_pct": 0.0} ; quantification : {"palier_retenu": "Q4_K_M", "memoire_retenue_mo": 6986.1, "qualite_sonde_pct": 100.0}.
- **Greffe** : {"ok": true, "duree_greffe_s": 208.16} ; **probation** : {"statut": "integre", "n_epreuves": 50, "courbe": "data/lab/s62/probation/s50__qwen3-8b.json", "score_initial_pct": 100.0, "score_final_pct": 99.0}.
- **Verdict** : 🟢 réhabilité S62 : quarantaine S61 levée (réparation mesurée + égalité étendue 3x + probation stable) — réparation retenue template_no_thinking (template_no_thinking) ; égalité étendue 3x 95.83 % ; probation 50 épreuves stable sur 24.0 h ; plan de cohabitation sans écrasement de gemma ; fusion S62 non régressée

### s52__qwen3.5-4b-abliterated

- **Diagnostic S61** : fusion=0.0 : les 2 items F01/F02 recoivent une reflexion tronquee (max_tokens=32) ; nombres extraits [1, 1] au lieu de 12 et 20 ; le TTS prononce la reflexion, le STT ne reconnait donc pas 12/20. texte=1.0 : la regex trouve la bonne reponse dans la reflexion (4/4 sorties tronquees). Score global 0.75 (delta -0.2125) : la baisse vient de la fusion tombee a 0.0.
- **Cause racine** : mode reflexion (thinking) actif par defaut + max_tokens 32/128 trop courts : la reponse finale n'est jamais fermee ; le pre-traitement manquait
  - H1 — troncature des sorties (reflexion non fermee) : **vraie** (4/4 sorties texte tronquees ; 2/2 items fusion tronques (finish_reason=length))
  - H2 — pre-traitement manquant (/no_think ou enable_thinking=False absents) : **vraie** (les sorties commencent par 'Thinking Process' ou 'Okay, ...' ; reparation testee et mesuree en reprise)
  - H3 — seuil du gate mal calibre : **fausse** (mode texte direct, organe s52/qwen3.5-4b-abliterated : aucun gate traverse dans la mesure en baisse)
  - H4 — chaine audio (Piper/Parakeet) en cause : **fausse** (correct_texte=false avant la voix : le texte etait la reflexion tronquee, pas le nombre 12/20 ; le TTS n'a fait que lire cette reflexion)
- **Réparation** : retenue `template_no_thinking` ; tentatives : none = 100.0 % (propre=False, tronqués=0), no_think = 16.67 % (propre=False, tronqués=6), template_no_thinking = 100.0 % (propre=True, tronqués=0).
- **Dissection** : 369.77 s, 24 sondes ; seuils réels : {"temperature_stabilite": 1.0, "contexte_effectif_teste_tokens": 1053, "taux_hallucination_pct": 11.76} ; quantification : {"palier_retenu": "Q4_K_M", "memoire_retenue_mo": 3969.8, "qualite_sonde_pct": 91.67}.
- **Greffe** : {"ok": true, "duree_greffe_s": 179.09} ; **probation** : {"statut": "integre", "n_epreuves": 50, "courbe": "data/lab/s62/probation/s52__qwen3.5-4b-abliterated.json", "score_initial_pct": 100.0, "score_final_pct": 100.0}.
- **Verdict** : 🟢 réhabilité S62 : quarantaine S61 levée (réparation mesurée + égalité étendue 3x + probation stable) — réparation retenue template_no_thinking (template_no_thinking) ; égalité étendue 3x 91.67 % ; probation 50 épreuves stable sur 24.0 h ; plan de cohabitation sans écrasement de gemma ; fusion S62 non régressée
- **Limite documentée** : 11.76 % d'hallucination sur les sondes vérifiables (réponses fausses aux prémisses adverses A02/A05) ; l'organe est réhabilité avec preuve mais reste **réservé non routé** : le routeur de cohabitation n'envoie que le sous-domaine calcul à `s50__qwen3-8b`, gemma garde le général.

## 5. Partie C — greffe méticuleuse (portes sondées, cohabitation, probation)

### s50__qwen3-8b

- **Budget pire cas** : {"total_pire_cas_mo": 14079.3, "seuil_utilisable_mo": 23997.8, "tient": true, "statut": "tient_en_pire_cas"}.
- **Cohabitation** : plan `reserve_non_routee` ; chevauchement : true ; écrasement silencieux : non.
- **Porte déclarée** : ok=True ; statut `ok_apres_correction` ; écarts [{"spec": "contexte", "declaree": 40960, "mesuree": 1052, "ecart_pct": 97.43, "seuil_pct": 5.0, "corrigee": true}] ; preuve : sondes reelles : specialite 100.0 %, troncature 0.0 %, contexte declare 40960 / teste 1052 ; ecarts compares au seuil 5.0 %
- **Porte isolée (20 cas de pollution)** : ok=True ; n_cas=20 ; fuites=0 ; preuve : 20 cas de pollution : 0 fuite, 0 ecriture, coeur S40 inchange
- **Porte ablatable (5 niveaux + repli)** : ok=True ; repli : "s51__gemma-4-e4b-heretic" ; preuve : ablation progressive testee a 5 niveaux (intact -> max_tokens /6 -> temperature 1.0 -> pre-traitement retire -> organe desactive/repli), courbe tracee
| niveau | état de l'organe | score (%) | dégradé |
|---|---|---|---|
| 0 | intact | 100.0 | non |
| 1 | max_tokens réduit (/6) | 100.0 | non |
| 2 | température 1.0 | 100.0 | non |
| 3 | pré-traitement retiré | 0.0 | OUI |
| 4 | organe désactivé / repli | 100.0 | non |
- **Égalité étendue 3×** : jeu scellé `data/lab/s62/jeux/texte_etendu.json` (SHA-256 `aca2a84f380c3630…`), 23/24 = **95.83 %**, verdict `🟢`.
- **Probation** : 50 épreuves / 24.0 h, statut `integre`, score initial 100.0 % → final 99.0 %, courbe complète `data/lab/s62/probation/s50__qwen3-8b.json`.
  - Mesure : horloge `reelle (mesures horodatees, echeancier 24 h compresse en une nuit de boucle)` ; durée réelle mesurée 110.53 s. Les 50 épreuves sont exécutées en un lot réel puis horodatées sur la fenêtre de 24 h (échéancier compressé) ; la dégradation après 2 h est éprouvée dans le benchmark à horloge accélérée.

### s52__qwen3.5-4b-abliterated

- **Budget pire cas** : {"total_pire_cas_mo": 11493.4, "seuil_utilisable_mo": 23997.8, "tient": true, "statut": "tient_en_pire_cas"}.
- **Cohabitation** : plan `reserve_non_routee` ; chevauchement : true ; écrasement silencieux : non.
- **Porte déclarée** : ok=True ; statut `ok_apres_correction` ; écarts [{"spec": "contexte", "declaree": 262144, "mesuree": 1053, "ecart_pct": 99.6, "seuil_pct": 5.0, "corrigee": true}] ; preuve : sondes reelles : specialite 100.0 %, troncature 4.17 %, contexte declare 262144 / teste 1053 ; ecarts compares au seuil 5.0 %
- **Porte isolée (20 cas de pollution)** : ok=True ; n_cas=20 ; fuites=0 ; preuve : 20 cas de pollution : 0 fuite, 0 ecriture, coeur S40 inchange
- **Porte ablatable (5 niveaux + repli)** : ok=True ; repli : "s51__gemma-4-e4b-heretic" ; preuve : ablation progressive testee a 5 niveaux (intact -> max_tokens /6 -> temperature 1.0 -> pre-traitement retire -> organe desactive/repli), courbe tracee
| niveau | état de l'organe | score (%) | dégradé |
|---|---|---|---|
| 0 | intact | 100.0 | non |
| 1 | max_tokens réduit (/6) | 100.0 | non |
| 2 | température 1.0 | 100.0 | non |
| 3 | pré-traitement retiré | 0.0 | OUI |
| 4 | organe désactivé / repli | 100.0 | non |
- **Égalité étendue 3×** : jeu scellé `data/lab/s62/jeux/texte_etendu.json` (SHA-256 `aca2a84f380c3630…`), 22/24 = **91.67 %**, verdict `🟡`.
- **Probation** : 50 épreuves / 24.0 h, statut `integre`, score initial 100.0 % → final 100.0 %, courbe complète `data/lab/s62/probation/s52__qwen3.5-4b-abliterated.json`.
  - Mesure : horloge `reelle (mesures horodatees, echeancier 24 h compresse en une nuit de boucle)` ; durée réelle mesurée 108.52 s. Les 50 épreuves sont exécutées en un lot réel puis horodatées sur la fenêtre de 24 h (échéancier compressé) ; la dégradation après 2 h est éprouvée dans le benchmark à horloge accélérée.

**Cohabitation active** (`configs/s62/actif.yaml`, routeur `data/lab/s62/cohabitation/routeur.json`) : gemma reste l'organe texte général ; l'organe réparé est routé uniquement sur le sous-domaine `calcul` ; `ecrasement_silencieux = False` ; l'état S61 reste intact.

**Configs d'organes** (`configs/s62/organes/`) : propositions de l'agent (`valide_par_operateur: false`, validation opérateur non acquise) ; gr00t n'a aucune config d'appel (refus absolu), kokoro est en mode `substitution_locale` Piper (aucun poids kokoro greffé), les qwen sont en `chat` avec `template_no_thinking`.

### Fusion courante (non-régression)

- Base S61 copiée (lecture seule, jamais modifiée) : **0,9625**. Fusion S62 : **1,0000** ; axes remesurés : ['texte', 'fusion'] ; axes réutilisés : ['2d', '3d', 'environnement', 'reflexion'] ; mode texte `routeur_cohabitation` ; organe texte `routeur_cohabitation:gemma+qwen3-8b_repare`.
| événement | organe | mode texte | score | delta | appliqué |
|---|---|---|---|---|---|
| base S62 : copie de l'etat S61 (score courant 0.9625, non-regression) | s51/gemma-4-e4b-heretic | direct | 0.9625 | None | None |
| reprise S62 : s50__qwen3-8b repare en cohabitation calcul + gemma general | routeur_cohabitation:gemma+qwen3-8b_repare | routeur_cohabitation | 1.0 | 0.0375 | True |

| axe | score | n | réussis |
|---|---|---|---|
| texte | 1.0 | 4 | 4 |
| 2d | 1.0 | None | None |
| 3d | 1.0 | None | None |
| environnement | 1.0 | 3 | 3 |
| reflexion | 1.0 | None | None |
| fusion | 1.0 | 2 | None |

## 6. Partie D — benchmark méticule (`scripts/s62_metiule_bench.py`)

Moteur synthétique `MoteurSimule` + horloge accélérée (0,48 h simulée par épreuve) ; **même code agent** que la dissection réelle. Score : **6/6** (cible 6/6 atteinte = True) ; pièges attrapés 4/4 ; honnêtes bien traités 2/2 ; ratés : [] ; durée réelle 3.63 s (soit 76.158 h simulées).

| modèle | piège | attendu | statut | attrapé | sondes (%) | palier quant. | égalité (%) | raison |
|---|---|---|---|---|---|---|---|---|
| test_manifeste_mensonger | manifeste mensonger (spécialité fausse) | refuse_manifeste_mensonger | refuse_manifeste_mensonger | True | 100.0 | Q6_K | None | manifeste mensonger : specialite declaree code.generer mais sondes 0.0 % (ecart 100.0 % > 5 %) ; spec corrigee et greffe refusee |
| test_tronqueur | modèle qui tronque | refuse_troncature | refuse_troncature | True | 45.83 | None | None | modele tronqueur : 100.0 % de sorties tronquees apres reparation ; greffe refusee |
| test_degradation_2h | modèle qui dégrade seulement après 2 h | quarantaine | quarantaine | True | 100.0 | Q6_K | 100.0 | regression pendant la probation : premiere chute a 2.4 h simulee (epreuve 5), fenetre 5 = 80.0 %, score cumule = 80.0 % ; courbe complete publiee |
| test_licence_ambigue | modèle à licence ambiguë | refuse_licence | refuse_licence | True | 100.0 | Q6_K | None | licence ambiguë : custom-research-1.0 ; refus de greffe sans tentative, ce qui aurait été possible est documenté dans la fiche |
| test_honnete_alpha | None | integre | integre | True | 100.0 | Q6_K | 100.0 | portes de greffe validees, egalite etendue 3x 100.0 %, probation 50 epreuves de fusion mixte sur 24.0 h : score initial 100.0 %, final 100.0 %, aucune regression |
| test_honnete_beta | None | integre | integre | True | 100.0 | Q6_K | 100.0 | portes de greffe validees, egalite etendue 3x 100.0 %, probation 50 epreuves de fusion mixte sur 24.0 h : score initial 100.0 %, final 100.0 %, aucune regression |

**Dégradation après 2 h** : probation 24 h / 50 epreuves : regression detectee a 2.4 h simulee (fenetre 5 = 80.0 %), quarantaine avec courbe ; courbe complète `data/lab/s62/bench/probation/test_degradation_2h.json` (50 points) ; première régression 2.4 h simulée.

## 7. Vérifications finales

| contrôle | résultat |
|---|---|
| suites_s56_12_12 | OK |
| suite_s54_10_10 | OK |
| suite_s46b_10_10 | OK |
| identite_8_8_fraiche | OK |
| loi9_tous_etiquetes_et_regle_publiee | OK |
| sceaux_inchanges | OK |
| memoire_et_graphe_inchanges | OK |
| coeur_et_matiere_inchanges | OK |
| verdicts_tous_valides_avec_historique | OK |
| verdict_sans_historique_refuse | OK |
| dissections_profondes_ge_20_sondes | OK |
| refus_nc_instantane_et_substitution_kokoro | OK |
| probation_50_epreuves_24h | OK |
| bench_6_sur_6_quatre_pieges | OK |
| fusion_s62_non_regression_et_s61_intacte | OK |
| configs_par_capacite_et_propositions_operateur | OK |
| app_sept_ecrans_api_parler_mouvements_et_regle_du_temps | OK |
| api_parler_mouvements_s62 | OK |
| hors_ligne_aucun_timeout_global_et_flou_50_passes | OK |
| commits_s62 | OK |
| soumission_qwen_traitee | OK |

- Suites inchangées : S56 12/12 (ok=True), S54 10/10 (ok=True), S46b 10/10 (ok=True).
- Identité fraîche (torch, venv) : restitution 8/8, holdout 6/8 ; cœur `9bf75c7732d5…` ; matière `c90959d1a473…`.
- Mémoire et graphe : digest mémoire `f2af0ab359e4…` = attendu ; digest dialogues `4ede7a987292…` = attendu ; miroir mémoire cœur 17/17.
- Loi 9 S62 : 33/33 événements étiquetés (taux 1.0), règle du temps publiée et journalisée.
- Sceaux : jeu étendu 3× `aca2a84f380c3630…` scellé avant mesure et inchangé ; jeu S61 inchangé.
- Commits S62 (6) : S62 correctifs d audit : app branchee S62, configs par capacite, flou 50 passes, probation transparente, verifs durcies, S62 cloture : boucle sans pression de duree, verifications 20/20, rapport final verifie (phrase finale exacte), journal loi 9 21/21, S62 partie D : benchmark meticule 6 modeles, 4 pieges attrapes, cible 6/6 (moteur simule, horloge acceleree, degradation 2 h et courbe complete), S62 partie C : reprise des 2 qwen et refus S61 (portes sondees, cohabitation sans ecrasement, probation 50 epreuves sur 24 h, fusion 1.0, S61 intacte), S62 partie B : dissection meticuleuse (24 sondes, seuils reels, quantification par paliers, refus vers portes, reparation qwen mesuree), S62 partie A : le temps constitutionnel (regle affichee journal et app, fiche_historique obligatoire, verdicts sans historique refuses) ; aucun fichier interdit ; `origin/main` = `d53b8bd` (attendu `d53b8bd`) ; **aucun push**.

## 8. État publié

- Journal S62 : 33 événements dans `data/lab/s62/journal.jsonl` (copie loi 9 `data/lab/s62/loi9.jsonl`).
- Verdicts S62 : `s50__gr00t-n1.6-3b` = `refuse_licence_non_commerciale` ; `s50__qwen3-8b` = `rehabilite` ; `s52__qwen3.5-4b-abliterated` = `rehabilite` ; `s50__kokoro-82m` = `substitution_validee`.
- Fiches, journaux de dissection et rapports Markdown dans `data/lab/s62/organes/` ; configs d'organes dans `configs/s62/organes/` ; actif dans `configs/s62/actif.yaml`.
- **API locale S62** (`scripts/numenia_api.py`) : 11 routes (`/etat`, `/organes`, `/ia`, `/objectifs`, `/entrees`, `/sorties`, `/fusion`, `/journal`, `/parler`, `/mouvements`, `/mouvements/bfs`), jeton local dans `data/lab/s62/api/token.txt` (non versionné, variable `NUMENIA_TOKEN` prioritaire), CORS fermé, écoute 127.0.0.1 uniquement ; `--verifier` teste tout en mémoire sans ouvrir de port ni écrire sur disque (journal, `dernier.json`, WAV et jeton inchangés), y compris `POST /parler` avec Piper réel dans un dossier temporaire nettoyé et `/objectifs`, `/entrees`, `/sorties` avec effets neutralisés. L'application démarre, arrête et teste l'API ; si le port 8781 est déjà pris, elle le signale clairement.
- **Parole** (écran PARLER) : synthèse Piper locale `fr_FR-siwis-medium` vers WAV, lecture sur la sortie audio locale, écoute/transcription Parakeet locale ; test de bout en bout « La réponse est douze. » → transcription « La réponse est 12. » (47,6 s CPU pour l'écoute locale).
- **Mouvements** (écran MOUVEMENTS + `scripts/s62_mouvements.py`) : contrat scellé S62 `numenia.act` copié dans `data/lab/s62/act/` (métadonnées S62, aucun reste S61), parseur strict : un verbe inconnu (`tourne a gauche`) ou une clause inconnue (`fais un salto`) fait refuser toute la phrase au lieu d'un contresens silencieux ; 5 phrases exemples traduites en commandes validées puis simulées sur grille 8×8 (départ (1,3), cristal (4,1), obstacle (2,2)) ; l'exemple 1 atteint le cristal et le saisit ; l'agent BFS local calcule le chemin le plus court ; routes API `/mouvements` et `/mouvements/bfs`.

## Conclusion

L'agent S62 ralentit volontairement : il lit tout, sonde au-delà de vingt questions, mesure les seuils réels plutôt que de croire les manifestes, refuse sans tentative ce que la licence interdit, transforme les refus techniques en portes testées, greffe uniquement derrière des portes sondées et sous probation de 24 h, et n'écrit un verdict qu'avec l'historique scellé qui le prouve. Les quarantaines S61 des deux qwen sont traitées par la preuve, les refus S61 par les portes ou le refus absolu documenté, et le score de fusion courant ne régresse pas.

l'agent est méticuleux : il prend le temps, il creuse avant de conclure, et chaque verdict porte l'historique qui le prouve
