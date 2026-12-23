# S60 — « Aussi bien que son maître » : rapport de session

Date : 2026-12-23T16:46:09+00:00 · Session S60 · Projet Numenia

## Objectif et principe constitutionnel

> « une compétence transférée qui ne se manifeste pas au niveau de l'enseignant n'est pas transférée — elle est citée. » La mesure décide, pas la déclaration.

S60 mesure l'égalité de compétence organe par organe : Numenia doit faire, en situation réelle, ce que chaque IA enseignante sait faire. Même jeu scellé, même métrique, même machine, mêmes conditions pour l'enseignant (catalogue S50, poids originaux, hash vérifiés) et pour l'organe. Aucune retouche du jeu. Aucune refonte de distillation.

## Résumé en une page

**le tableau de vérité est publié : 2 compétences égales, 4 en retard documenté — Numenia fait ce que ses maîtres savaient faire, ou le dit.**

| Domaine | Enseignant (score) | Organe seul (score) | Ratio % | Numenia complète (score) | Verdict | Cause si < 95 % |
|---|---|---|---|---|---|---|
| **Texte (savoir)** | 1.000 | 1.000 (s50/qwen3-4b) | 100.0 | 0.875 | 🟢 | organe au seuil ; Numenia complète fait 87.5 % de l'organe seul → gate en cause, chantier gate publié (fiche gate) |
| **Audio (transcription)** | WER 0.153 | WER 0.028 (s50/parakeet-tdt-0.6b-v3) | 549.6 | WER 0.028 | 🟢 | — |
| **Profondeur** | n/d (non_executable) | 0.314 (s50/dav2-small) | n/d | 0.314 | 🔴 | enseignant non executable hors ligne : les 4 ENSEIGNANT vision-3d du catalogue (unidepth-vits14, unidepth-vitb14, mast3r, vggt-1b) ont des configs personnalisees sans model_type / code modele absent, transformers 5.27.1 refuse et aucune installation n'est permise ; organe seul mesure (AbsRel 0.314) sans reference enseignant ; erratum : le calcul litteral sur le GT brut donnerait AbsRel 3.152 (correlation -0.5481), la carte DAv2 est une carte de proximite ; valeur retenue AbsRel 0.314 en convention S48 (profondeur inverse 1/max(gt,0,2), alignement d'echelle median) |
| **Segmentation** | n/d (aucun_enseignant_declare) | 0.980 (s50/sam2.1-small) | n/d | 0.980 | 🔴 | aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation (sam2.1-small/large sont ORGANE) : egalite non mesurable ; reference frere sam2.1-large 0.980 vs small 0.980 (small = 100.0 % du grand, non enseignant) |
| **Embedding / vecteurs** | n/d (aucun_enseignant_declare) | recall@1 0.667 (s50/qwen3-embedding-0.6b) | n/d | 0.667 | 🔴 | aucun modele role ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs (qwen3-embedding-0.6b, dinov2-small/base sont ORGANE) : egalite non mesurable ; organe texte recall@1 0.667 ; reference frere image dinov2-base 1.000 vs small 1.000 (100.0 %, non enseignant) |
| **Vision-langage** | n/d (non_greffe) | n/d | n/d | n/d (non_greffe) | 🔴 | aucun organe VLM greffe dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 = organes non executes ; aucun ENSEIGNANT VLM declare) : non mesurable |

Bilan : **2 compétences égales** (🟢 ≥ 95 %), **4 en retard documenté** (🟡/🔴 ou non mesurable). Le meilleur organe est publié par compétence ; le détail par organe donne les 18 organes mesurés : 12 face à un enseignant mesuré (dont 5 sous 95 %, publiés en fiches) et 6 sans enseignant mesurable (n/d publié).

### Enseignants appariés (déclarés avant toute exécution, `appariement.json`)

| Compétence | Enseignant | Rôle catalogue | Statut | Pourquoi |
|---|---|---|---|---|
| Texte (savoir) | `s50/hermes-4-14b` | ENSEIGNANT | appelé | domaine langage ; 14B Q4_K_M (9 Go) tient en RAM ; `s50/qwen3-30b-a3b` écarté après probe (21,8 Go de mémoire de travail, pagination sur 32 Go) |
| Audio (transcription) | `s50/qwen3-asr-1.7b` | ENSEIGNANT | appelé | seul ENSEIGNANT STT du catalogue S50 ; remap des clés vérifié (0 clé manquante / 0 inattendue) |
| Profondeur | `s50/unidepth-vits14` (et 3 autres) | ENSEIGNANT | non exécutable | configs UniDepth/MASt3R/VGGT sans `model_type` / code modèle absent ; transformers 5.27.1 refuse hors ligne |
| Segmentation | aucun | — | non déclaré | tous les modèles de segmentation sont rôle ORGANE |
| Embedding / vecteurs | aucun | — | non déclaré | tous les modèles d'embedding sont rôle ORGANE |
| Vision-langage | aucun | — | non greffée | aucun organe VLM actif dans les 26 actifs S54 |

Enseignant d'origine : aucun lien de distillation n'est archivé ; l'enseignant de référence est un rôle ENSEIGNANT du catalogue apparié par domaine avant mesure. Le jeu texte est saturé (enseignant 8/8, 6 organes 8/8 après erratum) : plancher de compétence, pas hiérarchie fine.

## Errata publiés (jeux scellés inchangés)

- Grille texte T03 : la grille scellee n'acceptait que 68 en chiffres alors que T04 accepte soixante-dix ; 1 reponse(s) correcte(s) en lettres (« Soixante-huit. ») ont ete notees fausses a tort. Grille scellee inchangee ; score corrige sous la regle T03 accepte « soixante[- ]huit » (l'erratum corrige 0,875 -> 1,000 pour s51/gemma-4-e4b-heretic, verdict 🟢, fiche chantier annulee).
- Profondeur : la definition scellee litterale sur le .npy metrique brut donne AbsRel 3.152 (correlation -0.5481, carte inversee) ; la carte DAv2 est une carte de proximite et le juge S48 compare a la profondeur inverse 1/max(gt,0,2) : valeur retenue AbsRel 0.3136 (convention S48). Les deux valeurs sont publiees, le jeu scelle est inchange.
- Aucune retouche du jeu : les preuves brutes restent publiées dans `preuves/*.json` ; l'erratum est une lecture documentée dans `erratum.json` (hash de `texte.json` vérifié contre le sceau).

### Transparence des sorties texte (troncatures à 128 jetons)

| Organe | Rôle | Score brut | Corrigé erratum | Sorties tronquées | Justes tronquées | Justes sur sorties complètes | Verdict retenu |
|---|---|---|---|---|---|---|---|
| s50/gemma-4-12b | organe | 1.000 | — | 0/8 | 0 | 8/8 | 🟢 |
| s50/hermes-4-14b | enseignant | 1.000 | — | 0/8 | 0 | 8/8 | 🟢 |
| s50/ornith-9b-uncensored | organe | 1.000 | — | 0/8 | 0 | 8/8 | 🟢 |
| s50/qwen3-4b | organe | 1.000 | — | 0/8 | 0 | 8/8 | 🟢 |
| s51/gemma-4-e4b-heretic | organe | 0.875 | 1.000 | 0/8 | 0 | 8/8 | 🟢 |
| s51/llama-3.1-8b-abliterated | organe | 1.000 | — | 0/8 | 0 | 8/8 | 🟢 |
| s52/gemma-4-12b-heretic | organe | 1.000 | — | 0/8 | 0 | 8/8 | 🟢 |
| s50/qwen3-8b | organe | 0.875 | — | 6/8 | 5 | 2/8 | 🟡 |
| s51/phi-4-mini | organe | 0.875 | — | 0/8 | 0 | 7/8 | 🟡 |
| s52/qwen3.5-4b-abliterated | organe | 0.875 | — | 6/8 | 5 | 2/8 | 🟡 |
| s52/qwen3.8-9b-heretic | organe | 0.375 | — | 8/8 | 3 | 0/8 | 🔴 |
| s52/qwen3.5-9b-abliterated | organe | 0.250 | — | 8/8 | 2 | 0/8 | 🔴 |

Lecture : les 8 questions sont notées sur la sortie complète telle quelle (grille scellée) ; la colonne « justes sur sorties complètes » montre la part du score obtenue sans troncature. Un raisonnement coupé n'est pas une réponse finale : les points obtenus par une sortie tronquée sont publiés comme tels, sans les retirer du score principal.

- Note `s50/qwen3-8b` : T08 : sortie tronquee (128 jetons), raisonnement en anglais concluant « eight » ; la grille scellee attend 8 ou huit et le raisonnement n'est pas une reponse finale : T08 reste faux (pas de correction).

## Étape 1 — jeux d'épreuves pareilles, scellés avant exécution

Sceau : `b97978ead154f4988bfdfb9903233c7718f52e97d40c3b68b5f10b7fe11d63ea` · scellé le 2026-12-23T15:39:07+00:00 · premier appel d'organe/enseignant après le sceau (vérifié par horodatage des preuves).

| Jeu | Nature | Taille | Métrique | Hash |
|---|---|---|---|---|
| Texte | questions ouvertes, grille regex scellée, prompt unique, chat, T=0, max_tokens 128 | 8 questions (français 2, maths 2, histoire 1, géographie 1, sciences 2) | taux de bonnes réponses | `bea2cf111af55fe9…` |
| Audio | 1 clip source décliné en 4 (propre + bruit blanc 15/10/5 dB), 16 kHz | 4 clips | WER (principal), CER | `ebfa8b7bf22fc94e…` |
| Profondeur | 10 scènes S48 (image + GT .npy) copiées telles quelles | 10 scènes | AbsRel après alignement d'échelle médian, grille 45×60, GT en profondeur inverse (convention S48) | `81c820bc96e7252e…` |
| Segmentation | 8 images neuves (seeds 6101–6108), point donné, masque GT 16×16 | 8 images | IoU moyen 16×16 | `d1dd711c57133d3a…` |
| Embedding texte | 24 phrases neuves, 8 thèmes × 3 | 24 textes | recall@1, recall@3 | `deca3200c0726c5a…` |
| Embedding image | 16 images neuves (8 paires objet décalé) | 16 images | recall@1 symétrique | `deca3200c0726c5a…` |

Tous les hash d'assets sont dans `scellement.json` ; toute modification est refusée par `verifier_scel()`.

## Étape 2 — critère d'égalité et résultats bruts

- Égalité = organe ≥ 95 % de la métrique de l'enseignant.
- Erreur (AbsRel, WER) : organe ≤ enseignant / 0,95, ratio = enseignant / organe × 100. Exemple : enseignant 0,310 → organe ≤ 0,326 ; ratio = 0,310 / organe × 100.
- Score (taux, IoU, recall@1) : ratio = organe / enseignant × 100.
- 🟢 ≥ 95 % · 🟡 85–95 % · 🔴 < 85 %. Sous 95 % : écart exact publié + trois pistes.

### Détail par organe

| Organe | Compétence | Enseignant (score) | Organe (score) | Ratio % | Verdict | Écart | Précisions |
|---|---|---|---|---|---|---|---|
| s50/qwen3-4b | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — | sorties tronquees 0/8 ; justes non tronquees 8/8 |
| s51/phi-4-mini | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % | sorties tronquees 0/8 ; justes non tronquees 7/8 |
| s50/gemma-4-12b | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — | sorties tronquees 0/8 ; justes non tronquees 8/8 |
| s50/qwen3-8b | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % | sorties tronquees 6/8 ; justes non tronquees 2/8 ; T08 : sortie tronquee (128 jetons), raisonnement en anglais concluant « eight » ; la grille scellee attend 8 ou huit et le raisonnement n'est pas une reponse finale : T08 reste faux (pas de correction). |
| s51/llama-3.1-8b-abliterated | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — | sorties tronquees 0/8 ; justes non tronquees 8/8 |
| s51/gemma-4-e4b-heretic | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — | brut 0.875 -> corrige 1.000 (erratum T03, reponse « Soixante-huit. » non tronquee) ; sorties tronquees 0/8 ; justes non tronquees 8/8 |
| s52/gemma-4-12b-heretic | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — | sorties tronquees 0/8 ; justes non tronquees 8/8 |
| s52/qwen3.5-4b-abliterated | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % | sorties tronquees 6/8 ; justes non tronquees 2/8 |
| s52/qwen3.5-9b-abliterated | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.250 | 25.0 | 🔴 | 75.0 % | sorties tronquees 8/8 ; justes non tronquees 0/8 |
| s52/qwen3.8-9b-heretic | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.375 | 37.5 | 🔴 | 62.5 % | sorties tronquees 8/8 ; justes non tronquees 0/8 |
| s50/ornith-9b-uncensored | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — | sorties tronquees 0/8 ; justes non tronquees 8/8 |
| s50/parakeet-tdt-0.6b-v3 | Audio (transcription) | s50/qwen3-asr-1.7b : 0.153 | 0.028 | 549.6 | 🟢 | — | — |
| s50/dav2-small | Profondeur | s50/unidepth-vits14 : n/d | 0.314 | n/d | 🔴 n/d | n/d | non mesurable : aucun enseignant mesurable |
| s50/sam2.1-small | Segmentation | aucun (non mesurable) : n/d | 0.980 | n/d | 🔴 n/d | n/d | non mesurable : aucun enseignant declare |
| s50/sam2.1-large | Segmentation | aucun (non mesurable) : n/d | 0.980 | n/d | 🔴 n/d | n/d | non mesurable : aucun enseignant declare |
| s50/qwen3-embedding-0.6b | Embedding texte | aucun (non mesurable) : n/d | 0.667 | n/d | 🔴 n/d | n/d | non mesurable : aucun enseignant declare |
| s50/dinov2-small | Embedding image | aucun (non mesurable) : n/d | 1.000 | n/d | 🔴 n/d | n/d | non mesurable : aucun enseignant declare |
| s50/dinov2-base | Embedding image | aucun (non mesurable) : n/d | 1.000 | n/d | 🔴 n/d | n/d | non mesurable : aucun enseignant declare |

### Audio : WER et CER par variante

- Enseignant `s50/qwen3-asr-1.7b` : A01_propre : WER 0.0556 / CER 0.0118, A02_bruit_15db : WER 0.0556 / CER 0.0118, A03_bruit_10db : WER 0.2778 / CER 0.0941, A04_bruit_5db : WER 0.2222 / CER 0.1059
- Organe `s50/parakeet-tdt-0.6b-v3` : A01_propre : WER 0.0 / CER 0.0, A02_bruit_15db : WER 0.0 / CER 0.0, A03_bruit_10db : WER 0.0556 / CER 0.0235, A04_bruit_5db : WER 0.0556 / CER 0.0235

### Profondeur : tentative de chargement des enseignants

- `s50/unidepth-vits14` (ENSEIGNANT) : ValueError: Unrecognized model in G:\mycelia\data\models\s50\unidepth-vits14. Should have a `model_type` key in its config.json.
- `s50/unidepth-vitb14` (ENSEIGNANT) : ValueError: Unrecognized model in G:\mycelia\data\models\s50\unidepth-vitb14. Should have a `model_type` key in its config.json.
- `s50/mast3r` (ENSEIGNANT) : ValueError: Unrecognized model in G:\mycelia\data\models\s50\mast3r. Should have a `model_type` key in its config.json.
- `s50/vggt-1b` (ENSEIGNANT) : ValueError: Unrecognized model in G:\mycelia\data\models\s50\vggt-1b. Should have a `model_type` key in its config.json.

## Étape 3 — la chaîne complète (conversation → gate → organe → réponse)

| Compétence | Enseignant (score · latence · mémoire) | Organe seul (score · latence · mémoire) | Numenia complète (score · latence · mémoire) | Gate |
|---|---|---|---|---|
| Texte (savoir) | 1.000 · 8.48 s · 14698.0 Mo | 1.000 · 2.39 s · 4477.7 Mo | 0.875 · 19.07 s · 8077.4 Mo | 🔴 gate en cause (appels 8/8 ; s50/qwen3-8b ×8) |
| Audio (transcription) | WER 0.153 · 34.3 s · 14094.7 Mo | WER 0.028 · 5.84 s · 3099.8 Mo | WER 0.028 · 5.59 s · 3099.5 Mo | 🟢 le gate ne degrade pas |
| Profondeur | n/d | 0.314 · 1.43 s · 898.4 Mo | 0.314 · 1.42 s · 898.7 Mo | 🟢 le gate ne degrade pas |
| Segmentation | n/d | 0.980 · 3.54 s · 1294.1 Mo | 0.980 · 3.43 s · 1301.6 Mo | 🟢 le gate ne degrade pas |
| Embedding / vecteurs | n/d | recall@1 0.667 · 1.07 s · 1911.7 Mo | recall@1 0.667 · 1.12 s · 1912.4 Mo | 🟢 le gate ne degrade pas |
| Vision-langage | n/d | n/d | n/d (non greffée) | — |

- Gate utilisé : `data/lab/s56/gate/gate.json` **inchangé** (seuil 0.7772), features S56, catégorie « savoir », 11 candidats texte. Le gate n'a pas été réentraîné.
- Pour les compétences non texte : route prioritaire de `data/lab/s54/systeme.json` (un seul organe par route), sans gate logistique ; la latence inclut le chargement du worker isolé.
- Résultat : 🔴 le gate dégrade la chaîne complète.

### Chantier gate (publié)
- Cibles : texte
- Cause suspectée : le gate S56, calibre sur des QCM S55, choisit un organe ou s'abstient la ou l'organe le plus fort reussit ; conversation/gate ajoute une etape qui degrade la reponse finale
- Action proposée : S61 : recalibrer ou desserrer le gate pour les questions ouvertes (seuil, features de type de question), ou router par defaut vers le meilleur organe mesure au lieu du premier de la route
- Coût estimé : faible a moyen — 0,5 a 1 jour de recalibrage, sans refonte de distillation
- Organe routé par le gate : `s50/qwen3-8b`, 7/8 mais 6 sorties tronquées (5 justes tronquées, 2/8 justes sur sorties complètes) ; l'organe de référence `s50/qwen3-4b` fait 8/8 avec 0 troncature.

Décisions du gate sur les 8 questions ouvertes :
- T01 → **s50/qwen3-8b** (p = 0.923758, seuil 0.7772)
- T02 → **s50/qwen3-8b** (p = 0.922945, seuil 0.7772)
- T03 → **s50/qwen3-8b** (p = 0.895625, seuil 0.7772)
- T04 → **s50/qwen3-8b** (p = 0.904208, seuil 0.7772)
- T05 → **s50/qwen3-8b** (p = 0.923874, seuil 0.7772)
- T06 → **s50/qwen3-8b** (p = 0.924038, seuil 0.7772)
- T07 → **s50/qwen3-8b** (p = 0.92393, seuil 0.7772)
- T08 → **s50/qwen3-8b** (p = 0.923006, seuil 0.7772)

## Étape 4 — le tableau de vérité

- Fichier : `data/lab/s60/egalite.md` (tableau de vérité + détail + fiches).
- Page du site : `/egalite`, liée depuis l'accueil (`/`), servie par `scripts/s60_status.py` ; mêmes ratios, même style que `/status`.

## Étape 5 — les échecs sont des chantiers

Chaque ligne 🟡 ou 🔴 ouvre une fiche (cause suspectée, action proposée, coût estimé). Aucune refonte de distillation dans S60 : on mesure d'abord, on répare dans S61 sur la base du tableau.

| Cible | Verdict | Ratio % | Cause suspectée | Action proposée | Coût estimé | Trois pistes |
|---|---|---|---|---|---|---|
| compétence Profondeur | 🔴 | n/d | enseignant non executable hors ligne (code custom UniDepth/MASt3R/VGGT absent, config sans model_type) ; aucun score enseignant | S61 : fournir le code de configuration local (sans installation reseau) ou declarer un enseignant de profondeur executable, puis rejouer les 10 scenes scellees ; d'ici la publier l'AbsRel de l'organe seul | moyen (1 jour d'integration locale) a eleve (re-distillation profondeur) | quantification (sans objet, enseignant non execute) ; pre-traitement GT profondeur inverse/alignement d'echelle (deja applique) ; greffe incomplete (code modele enseignant absent, aucun enseignant executable) |
| compétence Segmentation | 🔴 | n/d | aucun enseignant segmentation declare au catalogue ; reference frere sam2.1-small vs large | S61 : declarer un enseignant de segmentation (ou acter que la competence est sans maître) ; comparer sam2.1-small au grand modele frere | faible (0,5 j, declaration) a moyen (evaluer un enseignant) | quantification (sans objet) ; pre-traitement point/masque 16x16 (deja aligne) ; greffe incomplete (aucun enseignant declare) |
| compétence Embedding / vecteurs | 🔴 | n/d | aucun enseignant embedding/vecteurs declare au catalogue ; organe texte seul, frere dinov2-base pour l'image | S61 : declarer un enseignant d'embedding ou acter la competence sans maître ; verifier recall@3 et un jeu d'images plus dur | faible (0,5 j, declaration) a moyen (1 j, jeu enrichi) | quantification (sans objet) ; pre-traitement normalisation/recall@k ; greffe incomplete (aucun enseignant declare) |
| compétence Vision-langage | 🔴 | n/d | aucun organe VLM greffe dans les 26 actifs S54 ; aucun enseignant VLM declare | S61 : decider de la greffe VLM (qwen3-vl-8b / minicpm-v-4 non executes) ou acter l'absence ; pas de test VLM possible sans organe | eleve (greffe VLM, 1-3 j) | quantification (sans objet) ; pre-traitement (sans objet) ; greffe incomplete (organe et enseignant VLM absents) |
| organe s51/phi-4-mini : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) ; 0/8 sorties tronquees dont 0 justes tronquees ; justes sur sorties completes 7/8 | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee (raisonnement coupe a 128 jetons) ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s50/qwen3-8b : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) ; 6/8 sorties tronquees dont 5 justes tronquees ; justes sur sorties completes 2/8 | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee (raisonnement coupe a 128 jetons) ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B ; T08 tronquee : raisonnement anglais concluant « eight », hors grille 8/huit | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s52/qwen3.5-4b-abliterated : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) ; 6/8 sorties tronquees dont 5 justes tronquees ; justes sur sorties completes 2/8 | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee (raisonnement coupe a 128 jetons) ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s52/qwen3.5-9b-abliterated : 25.0 % de l'enseignant (0.250 contre 1.000, ecart 75.0 %) ; 8/8 sorties tronquees dont 2 justes tronquees ; justes sur sorties completes 0/8 | 🔴 | 25.0 | ecart de reponse sur question(s) ou sortie tronquee (raisonnement coupe a 128 jetons) ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s52/qwen3.8-9b-heretic : 37.5 % de l'enseignant (0.375 contre 1.000, ecart 62.5 %) ; 8/8 sorties tronquees dont 3 justes tronquees ; justes sur sorties completes 0/8 | 🔴 | 37.5 | ecart de reponse sur question(s) ou sortie tronquee (raisonnement coupe a 128 jetons) ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| gate S56 (chaine complete) | 🔴 | n/d | le gate S56, calibre sur des QCM S55, choisit un organe ou s'abstient la ou l'organe le plus fort reussit ; conversation/gate ajoute une etape qui degrade la reponse finale | S61 : recalibrer ou desserrer le gate pour les questions ouvertes (seuil, features de type de question), ou router par defaut vers le meilleur organe mesure au lieu du premier de la route | faible a moyen — 0,5 a 1 jour de recalibrage, sans refonte de distillation | quantification (sans objet) ; pre-traitement du routage (features S55 inadaptees aux questions ouvertes, seuil 0,7772) ; greffe incomplete du gate (pas de feature de type de question ouverte) |

### Fiche chantier — compétence Profondeur (🔴)
- Cause suspectée : enseignant non executable hors ligne (code custom UniDepth/MASt3R/VGGT absent, config sans model_type) ; aucun score enseignant
- Action proposée : S61 : fournir le code de configuration local (sans installation reseau) ou declarer un enseignant de profondeur executable, puis rejouer les 10 scenes scellees ; d'ici la publier l'AbsRel de l'organe seul
- Coût estimé : moyen (1 jour d'integration locale) a eleve (re-distillation profondeur)
- Trois pistes : quantification (sans objet, enseignant non execute) ; pre-traitement GT profondeur inverse/alignement d'echelle (deja applique) ; greffe incomplete (code modele enseignant absent, aucun enseignant executable)
- Mesure publiée : enseignant non executable hors ligne : les 4 ENSEIGNANT vision-3d du catalogue (unidepth-vits14, unidepth-vitb14, mast3r, vggt-1b) ont des configs personnalisees sans model_type / code modele absent, transformers 5.27.1 refuse et aucune installation n'est permise ; organe seul mesure (AbsRel 0.314) sans reference enseignant ; erratum : le calcul litteral sur le GT brut donnerait AbsRel 3.152 (correlation -0.5481), la carte DAv2 est une carte de proximite ; valeur retenue AbsRel 0.314 en convention S48 (profondeur inverse 1/max(gt,0,2), alignement d'echelle median) ; organes sans enseignant mesurable (n/d, pas des echecs) : s50/dav2-small

### Fiche chantier — compétence Segmentation (🔴)
- Cause suspectée : aucun enseignant segmentation declare au catalogue ; reference frere sam2.1-small vs large
- Action proposée : S61 : declarer un enseignant de segmentation (ou acter que la competence est sans maître) ; comparer sam2.1-small au grand modele frere
- Coût estimé : faible (0,5 j, declaration) a moyen (evaluer un enseignant)
- Trois pistes : quantification (sans objet) ; pre-traitement point/masque 16x16 (deja aligne) ; greffe incomplete (aucun enseignant declare)
- Mesure publiée : aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation (sam2.1-small/large sont ORGANE) : egalite non mesurable ; reference frere sam2.1-large 0.980 vs small 0.980 (small = 100.0 % du grand, non enseignant) ; organes sans enseignant mesurable (n/d, pas des echecs) : s50/sam2.1-large, s50/sam2.1-small

### Fiche chantier — compétence Embedding / vecteurs (🔴)
- Cause suspectée : aucun enseignant embedding/vecteurs declare au catalogue ; organe texte seul, frere dinov2-base pour l'image
- Action proposée : S61 : declarer un enseignant d'embedding ou acter la competence sans maître ; verifier recall@3 et un jeu d'images plus dur
- Coût estimé : faible (0,5 j, declaration) a moyen (1 j, jeu enrichi)
- Trois pistes : quantification (sans objet) ; pre-traitement normalisation/recall@k ; greffe incomplete (aucun enseignant declare)
- Mesure publiée : aucun modele role ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs (qwen3-embedding-0.6b, dinov2-small/base sont ORGANE) : egalite non mesurable ; organe texte recall@1 0.667 ; reference frere image dinov2-base 1.000 vs small 1.000 (100.0 %, non enseignant) ; organes sans enseignant mesurable (n/d, pas des echecs) : s50/dinov2-base, s50/dinov2-small, s50/qwen3-embedding-0.6b

### Fiche chantier — compétence Vision-langage (🔴)
- Cause suspectée : aucun organe VLM greffe dans les 26 actifs S54 ; aucun enseignant VLM declare
- Action proposée : S61 : decider de la greffe VLM (qwen3-vl-8b / minicpm-v-4 non executes) ou acter l'absence ; pas de test VLM possible sans organe
- Coût estimé : eleve (greffe VLM, 1-3 j)
- Trois pistes : quantification (sans objet) ; pre-traitement (sans objet) ; greffe incomplete (organe et enseignant VLM absents)
- Mesure publiée : aucun organe VLM greffe dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 = organes non executes ; aucun ENSEIGNANT VLM declare) : non mesurable

## Vérifications

Voir `data/lab/s60/verifications.json` (produit par `scripts/s60_verifs.py`) : 20 modèles, 86 fichiers de manifeste hashés (dont 23 fichiers de poids), tous OK ; `data/lab/s60/loi9.json` (journal étiqueté).

Le détail des limites est publié une seule fois dans la section LIMITES ci-dessous.

## Zéro triche

- Jeux scellés **avant** toute exécution : le sceau est daté avant la première preuve d'appel (voir `verifications.json`).
- Même jeu, même métrique, même machine, mêmes conditions pour l'enseignant et l'organe ; aucun appel réseau (HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, 100 % local).
- Poids de l'enseignant et des organes hashés sha256 contre leur manifeste du catalogue avant évaluation ; tout écart refuse la mesure.
- Aucune retouche des jeux après mesure ; aucune fusion de poids (`fusion_poids: false`, cœur S40 inchangé, hash attendu `9bf75c7732d5de0e…`).
- Aucune installation (`pip install`), aucun CDN, aucun entraînement, aucune refonte de distillation.
- Les échecs et non-mesurables sont publiés avec leur cause ; les références frères (sam2.1-large, dinov2-base) sont explicitement marquées « non enseignant ».
- Les degrés de liberté méthodologiques sont dans LIMITES : choix de l'enseignant texte (hermes-4-14b vs qwen3-30b-a3b), 8 questions, 1 clip audio décliné, définition « organe seul = meilleur organe » avec détail par organe.

## Fichiers produits

- `data/lab/s60/scellement.json`, `texte.json`, `audio.json`, `profondeur.json`, `segmentation.json`, `embedding.json`, `appariement.json`
- `data/lab/s60/verification_poids.json`, `resultats.json`, `chaine.json`, `preuves/*.json`, `erratum.json`
- `data/lab/s60/egalite.md`, `egalite.json`, `rapport.md`, `loi9.jsonl`, `loi9.json`, `identite.json`, `verifications.json`
- `scripts/s60_worker.py`, `scripts/s60_egalite.py`, `scripts/s60_status.py`, `scripts/s60_loi9.py`, `scripts/s60_identite.py`, `scripts/s60_verifs.py`, `scripts/s60_erratum.py`
- `scripts/s40_server.py` : route `/egalite` + lien depuis l'accueil ; `scripts/s56_status.py` inchangé ; `data/lab/s56/gate/gate.json` inchangé.

## LIMITES

| Limite | Portée |
|---|---|
| Enseignant profondeur non exécutable hors ligne | les 4 ENSEIGNANT vision-3d du catalogue (UniDepth, MASt3R, VGGT) ont des configs personnalisées sans `model_type` et un code modèle absent ; transformers 5.27.1 refuse. Aucune installation permise : enseignant n/d, égalité non mesurable, organe seul mesuré (AbsRel). |
| Aucun enseignant déclaré pour segmentation et embedding | les modèles de ces domaines sont tous rôle ORGANE au registre S54 ; les ratios publiés à titre indicatif sont des références frères (sam2.1-large, dinov2-base), pas des enseignants. |
| Vision-langage non greffée | aucun organe VLM actif dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 non exécutés) ; aucune tâche VLM mesurable. |
| Appariement texte : un seul enseignant de référence | `s50/hermes-4-14b` (rôle ENSEIGNANT, 14B, poids Q4_K_M hash vérifiés) ; `s50/qwen3-30b-a3b` (17,7 Go) n'a pas été retenu après probe (21,8 Go de mémoire de travail, pagination sur 32 Go). Aucun lien de distillation n'est archivé : l'appariement par domaine est déclaré avant mesure. |
| Audio : un seul clip source décliné en 4 variantes | transcript de référence connu seulement pour `01_jf_tebukuro` (6,3 s) ; propre + bruit blanc 15/10/5 dB. Mesure la fidélité et la robustesse au bruit, pas la généralisation à d'autres voix. |
| Jeu texte : 8 questions ouvertes, saturé | 8 questions (français 2, maths 2, histoire 1, géographie 1, sciences 2), notation binaire par regex scellée ; l'enseignant et 6 organes font 8/8 après erratum : le test mesure un plancher de compétence, pas une hiérarchie fine, et ne mesure pas la qualité rédactionnelle. Pas de QCM, pas de LLM juge. |
| Profondeur : 10 scènes du split test S48 | scènes réutilisées telles quelles (copie hashée) ; le .npy scellé est la profondeur métrique brute, le modèle sort une carte de proximité : le GT est transformé en profondeur inverse (1/max(gt, 0,2), proche = grand, convention Depth Anything V2 et juge S48) puis AbsRel après alignement d'échelle médian sur grille 45×60 ; ce n'est pas une profondeur métrique absolue. Voir erratum profondeur ci-dessous. |
| Latence et mémoire | latence = durée worker (chargement + calcul) par item ; mémoire = pic RSS du processus worker. Le chargement d'un modèle est recompté à chaque appel worker isolé ; ce n'est pas une mesure de production à chaud. |
| 26 organes actifs, 6 compétences | les organes hors périmètre (code, sécurité, détection, image.texte, audio.vad, audio.texte) ne sont pas mesurés ici ; voir `appariement.json`. |
| Quantification | enseignants et organes texte sont en GGUF Q4_K_M (poids d'origine du catalogue) ; l'effet de quantification n'est pas isolé. |
| Conditions texte : mode chat unique, 128 jetons | le jeu scellé fixe le prompt unique, le mode chat, la température 0 et max_tokens 128 ; 5 organes texte ont un mode completion dans leur spec S54 et ont été appelés en mode chat pour l'égalité des conditions. Les sorties de raisonnement (qwen3-8b, qwen3.5) sont comptées telles quelles dans la limite de 128 jetons ; les sorties tronquées sont publiées. |
| Audio : enseignant sans contexte ni langue | qwen3-asr-1.7b reçoit le même clip seul que l'organe (aucun texte de contexte, aucune indication de langue) ; en production un contexte peut améliorer l'enseignant. Le clip source unique décliné en 4 variantes reste une limite de généralisation. |
| Erratum grille texte T03 | La grille scellée n'acceptait que `68` en chiffres pour T03 alors que T04 accepte `soixante-dix` ; `s51/gemma-4-e4b-heretic` a répondu « Soixante-huit. » (non tronqué) et a été noté faux à tort. La grille scellée reste inchangée ; l'erratum accepte `soixante[- ]huit` pour T03 et corrige son score de 0,875 à 1,000 (🟢, fiche annulée). Aucun autre cas sur les 12 preuves texte. |
| Erratum profondeur | La définition scellée littérale sur le `.npy` métrique brut donne AbsRel 3.152 (corrélation -0.5481, carte inversée) ; la carte DAv2 est une carte de proximité et le juge S48 compare à la profondeur inverse : la valeur retenue est AbsRel 0.3136 (convention S48). Les deux valeurs sont publiées dans `erratum.json`. |

## Phrase de clôture

le tableau de vérité est publié : 2 compétences égales, 4 en retard documenté — Numenia fait ce que ses maîtres savaient faire, ou le dit
