# S60 — Tableau de vérité : Numenia fait-elle ce que ses maîtres savaient faire ?

> « une compétence transférée qui ne se manifeste pas au niveau de l'enseignant n'est pas transférée — elle est citée. »

Scellé le 2026-12-23T15:39:07+00:00 · évalué le 2026-12-23T16:14:33+00:00 · chaîne complète le 2026-12-23T16:19:37+00:00 · 100 % hors ligne · même machine, mêmes conditions pour l'enseignant et l'élève.
Sceau : `b97978ead154f4988bfdfb9903233c7718f52e97d40c3b68b5f10b7fe11d63ea`.

## Définition de l'égalité (scellée avant mesure)

- L'organe atteint **≥ 95 %** de la métrique de son enseignant.
- Métrique de score (taux, IoU, recall@1) : ratio = organe / enseignant × 100. Métrique d'erreur (AbsRel, WER) : organe ≤ enseignant / 0,95 ; ratio = enseignant / organe × 100.
- Verdict : 🟢 ≥ 95 % · 🟡 85–95 % · 🔴 < 85 %.
- Sous 95 %, l'écart exact est publié, avec trois pistes (quantification, pré-traitement, greffe incomplète) dans les fiches chantier.
- Aucune retouche du jeu : l'enseignant et l'élève passent le même test scellé, quelle que soit l'issue.
- La colonne « Organe seul (score) » retient le **meilleur organe mesuré** pour la compétence ; le détail par organe donne tous les ratios, y compris l'organe par défaut de la route S54.
- Pour le texte, les 11 organes et l'enseignant reçoivent le même prompt unique en mode chat, température 0, max_tokens 128 (le jeu scellé le fixe) ; les sorties de raisonnement sont comptées telles quelles.

## Tableau de vérité — une ligne par compétence

| Domaine | Enseignant (score) | Organe seul (score) | Ratio % | Numenia complète (score) | Verdict | Cause si < 95 % |
|---|---|---|---|---|---|---|
| **Texte (savoir)** | 1.000 | 1.000 (s50/qwen3-4b) | 100.0 | 0.875 | 🟢 | — |
| **Audio (transcription)** | WER 0.153 | WER 0.028 (s50/parakeet-tdt-0.6b-v3) | 549.6 | WER 0.028 | 🟢 | — |
| **Profondeur** | n/d (non_executable) | 0.314 (s50/dav2-small) | n/d | 0.314 | 🔴 | enseignant non executable hors ligne : les 4 ENSEIGNANT vision-3d du catalogue (unidepth-vits14, unidepth-vitb14, mast3r, vggt-1b) ont des configs personnalisees sans model_type / code modele absent, transformers 5.27.1 refuse et aucune installation n'est permise ; organe seul mesure (AbsRel 0.314) sans reference enseignant |
| **Segmentation** | n/d (aucun_enseignant_declare) | 0.980 (s50/sam2.1-small) | n/d | 0.980 | 🔴 | aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation (sam2.1-small/large sont ORGANE) : egalite non mesurable ; reference frere sam2.1-large 0.980 vs small 0.980 (small = 100.0 % du grand, non enseignant) |
| **Embedding / vecteurs** | n/d (aucun_enseignant_declare) | recall@1 0.667 (s50/qwen3-embedding-0.6b) | n/d | 0.667 | 🔴 | aucun modele role ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs (qwen3-embedding-0.6b, dinov2-small/base sont ORGANE) : egalite non mesurable ; organe texte recall@1 0.667 ; reference frere image dinov2-base 1.000 vs small 1.000 (100.0 %, non enseignant) |
| **Vision-langage** | n/d (non_greffe) | n/d | n/d | n/d (non_greffe) | 🔴 | aucun organe VLM greffe dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 = organes non executes ; aucun ENSEIGNANT VLM declare) : non mesurable |

**Bilan : 2 compétences égales sur 6, 4 en retard documenté.**

## Détail par organe (11 organes texte + audio + profondeur + segmentation + embedding)

| Organe | Compétence | Enseignant (score) | Organe (score) | Ratio % | Verdict | Écart |
|---|---|---|---|---|---|---|
| s50/qwen3-4b | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — |
| s51/phi-4-mini | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % |
| s50/gemma-4-12b | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — |
| s50/qwen3-8b | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % |
| s51/llama-3.1-8b-abliterated | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — |
| s51/gemma-4-e4b-heretic | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % |
| s52/gemma-4-12b-heretic | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — |
| s52/qwen3.5-4b-abliterated | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.875 | 87.5 | 🟡 | 12.5 % |
| s52/qwen3.5-9b-abliterated | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.250 | 25.0 | 🔴 | 75.0 % |
| s52/qwen3.8-9b-heretic | Texte (savoir) | s50/hermes-4-14b : 1.000 | 0.375 | 37.5 | 🔴 | 62.5 % |
| s50/ornith-9b-uncensored | Texte (savoir) | s50/hermes-4-14b : 1.000 | 1.000 | 100.0 | 🟢 | — |
| s50/parakeet-tdt-0.6b-v3 | Audio (transcription) | s50/qwen3-asr-1.7b : 0.153 | 0.028 | 549.6 | 🟢 | — |
| s50/dav2-small | Profondeur | s50/unidepth-vits14 : n/d | 0.314 | n/d | 🔴 | n/d |
| s50/sam2.1-small | Segmentation | aucun (non mesurable) : n/d | 0.980 | n/d | 🔴 | n/d |
| s50/sam2.1-large | Segmentation | aucun (non mesurable) : n/d | 0.980 | n/d | 🔴 | n/d |
| s50/qwen3-embedding-0.6b | Embedding texte | aucun (non mesurable) : n/d | 0.667 | n/d | 🔴 | n/d |
| s50/dinov2-small | Embedding image | aucun (non mesurable) : n/d | 1.000 | n/d | 🔴 | n/d |
| s50/dinov2-base | Embedding image | aucun (non mesurable) : n/d | 1.000 | n/d | 🔴 | n/d |

## Étape 3 — la chaîne complète : conversation → gate → organe → réponse

| Compétence | Enseignant (score · latence · mémoire) | Organe seul (score · latence · mémoire) | Numenia complète (score · latence · mémoire) | Gate |
|---|---|---|---|---|
| Texte (savoir) | 1.000 · 8.48 s · 14698.0 Mo | 1.000 · 2.39 s · 4477.7 Mo | 0.875 · 19.07 s · 8077.4 Mo | 🔴 gate en cause (appels 8/8 ; s50/qwen3-8b ×8) |
| Audio (transcription) | WER 0.153 · 34.3 s · 14094.7 Mo | WER 0.028 · 5.84 s · 3099.8 Mo | WER 0.028 · 5.59 s · 3099.5 Mo | 🟢 le gate ne degrade pas |
| Profondeur | n/d | 0.314 · 1.43 s · 898.4 Mo | 0.314 · 1.42 s · 898.7 Mo | 🟢 le gate ne degrade pas |
| Segmentation | n/d | 0.980 · 3.54 s · 1294.1 Mo | 0.980 · 3.43 s · 1301.6 Mo | 🟢 le gate ne degrade pas |
| Embedding / vecteurs | n/d | recall@1 0.667 · 1.07 s · 1911.7 Mo | recall@1 0.667 · 1.12 s · 1912.4 Mo | 🟢 le gate ne degrade pas |
| Vision-langage | n/d | n/d | n/d (non greffée) | — |

### Verdict du gate

🔴 **Le gate dégrade la chaîne complète** sur : texte. Chantier gate publié ci-dessous.

Décisions du gate S56 (inchangé) sur les 8 questions ouvertes :
- T01 → s50/qwen3-8b (p = 0.923758, seuil 0.7772)
- T02 → s50/qwen3-8b (p = 0.922945, seuil 0.7772)
- T03 → s50/qwen3-8b (p = 0.895625, seuil 0.7772)
- T04 → s50/qwen3-8b (p = 0.904208, seuil 0.7772)
- T05 → s50/qwen3-8b (p = 0.923874, seuil 0.7772)
- T06 → s50/qwen3-8b (p = 0.924038, seuil 0.7772)
- T07 → s50/qwen3-8b (p = 0.92393, seuil 0.7772)
- T08 → s50/qwen3-8b (p = 0.923006, seuil 0.7772)

## Étape 5 — les échecs sont des chantiers

| Cible | Verdict | Ratio % | Cause suspectée | Action proposée | Coût estimé | Trois pistes |
|---|---|---|---|---|---|---|
| compétence Profondeur | 🔴 | n/d | enseignant non executable hors ligne (code custom UniDepth/MASt3R/VGGT absent, config sans model_type) ; aucun score enseignant | S61 : fournir le code de configuration local (sans installation reseau) ou declarer un enseignant de profondeur executable, puis rejouer les 10 scenes scellees ; d'ici la publier l'AbsRel de l'organe seul | moyen (1 jour d'integration locale) a eleve (re-distillation profondeur) | quantification (sans objet, enseignant non execute) ; pre-traitement GT profondeur inverse/alignement d'echelle (deja applique) ; greffe incomplete (code modele enseignant absent, aucun enseignant executable) |
| compétence Segmentation | 🔴 | n/d | aucun enseignant segmentation declare au catalogue ; reference frere sam2.1-small vs large | S61 : declarer un enseignant de segmentation (ou acter que la competence est sans maître) ; comparer sam2.1-small au grand modele frere | faible (0,5 j, declaration) a moyen (evaluer un enseignant) | quantification (sans objet) ; pre-traitement point/masque 16x16 (deja aligne) ; greffe incomplete (aucun enseignant declare) |
| compétence Embedding / vecteurs | 🔴 | n/d | aucun enseignant embedding/vecteurs declare au catalogue ; organe texte seul, frere dinov2-base pour l'image | S61 : declarer un enseignant d'embedding ou acter la competence sans maître ; verifier recall@3 et un jeu d'images plus dur | faible (0,5 j, declaration) a moyen (1 j, jeu enrichi) | quantification (sans objet) ; pre-traitement normalisation/recall@k ; greffe incomplete (aucun enseignant declare) |
| compétence Vision-langage | 🔴 | n/d | aucun organe VLM greffe dans les 26 actifs S54 ; aucun enseignant VLM declare | S61 : decider de la greffe VLM (qwen3-vl-8b / minicpm-v-4 non executes) ou acter l'absence ; pas de test VLM possible sans organe | eleve (greffe VLM, 1-3 j) | quantification (sans objet) ; pre-traitement (sans objet) ; greffe incomplete (organe et enseignant VLM absents) |
| organe s51/phi-4-mini : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s50/qwen3-8b : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s51/gemma-4-e4b-heretic : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s52/qwen3.5-4b-abliterated : 87.5 % de l'enseignant (0.875 contre 1.000, ecart 12.5 %) | 🟡 | 87.5 | ecart de reponse sur question(s) ou sortie tronquee ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s52/qwen3.5-9b-abliterated : 25.0 % de l'enseignant (0.250 contre 1.000, ecart 75.0 %) | 🔴 | 25.0 | ecart de reponse sur question(s) ou sortie tronquee ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| organe s52/qwen3.8-9b-heretic : 37.5 % de l'enseignant (0.375 contre 1.000, ecart 62.5 %) | 🔴 | 37.5 | ecart de reponse sur question(s) ou sortie tronquee ; poids Q4_K_M ; ecart de taille avec l'enseignant 14B | S61 : verifier le prompt et les sorties tronquees, comparer un poids moins quantifie, puis distillation ciblee | faible (0,5 j, prompt/quantification) a moyen (2-3 j, distillation ciblee) | quantification Q4_K_M (tester Q5/Q6) ; pre-traitement prompt unique, max_tokens 128 (raisonnement coupe) ; greffe incomplete (4-9B contre 14B, distillation ciblee) |
| gate S56 (chaine complete) | 🔴 | n/d | le gate S56, calibre sur des QCM S55, choisit un organe ou s'abstient la ou l'organe le plus fort reussit ; conversation/gate ajoute une etape qui degrade la reponse finale | S61 : recalibrer ou desserrer le gate pour les questions ouvertes (seuil, features de type de question), ou router par defaut vers le meilleur organe mesure au lieu du premier de la route | faible a moyen — 0,5 a 1 jour de recalibrage, sans refonte de distillation | quantification (sans objet) ; pre-traitement du routage (features S55 inadaptees aux questions ouvertes, seuil 0,7772) ; greffe incomplete du gate (pas de feature de type de question ouverte) |

### Fiche chantier — compétence Profondeur (🔴, ratio n/d)
- Cause suspectée : enseignant non executable hors ligne (code custom UniDepth/MASt3R/VGGT absent, config sans model_type) ; aucun score enseignant
- Action proposée : S61 : fournir le code de configuration local (sans installation reseau) ou declarer un enseignant de profondeur executable, puis rejouer les 10 scenes scellees ; d'ici la publier l'AbsRel de l'organe seul
- Coût estimé : moyen (1 jour d'integration locale) a eleve (re-distillation profondeur)
- Trois pistes : quantification (sans objet, enseignant non execute) ; pre-traitement GT profondeur inverse/alignement d'echelle (deja applique) ; greffe incomplete (code modele enseignant absent, aucun enseignant executable)
- Mesure publiée : enseignant non executable hors ligne : les 4 ENSEIGNANT vision-3d du catalogue (unidepth-vits14, unidepth-vitb14, mast3r, vggt-1b) ont des configs personnalisees sans model_type / code modele absent, transformers 5.27.1 refuse et aucune installation n'est permise ; organe seul mesure (AbsRel 0.314) sans reference enseignant

### Fiche chantier — compétence Segmentation (🔴, ratio n/d)
- Cause suspectée : aucun enseignant segmentation declare au catalogue ; reference frere sam2.1-small vs large
- Action proposée : S61 : declarer un enseignant de segmentation (ou acter que la competence est sans maître) ; comparer sam2.1-small au grand modele frere
- Coût estimé : faible (0,5 j, declaration) a moyen (evaluer un enseignant)
- Trois pistes : quantification (sans objet) ; pre-traitement point/masque 16x16 (deja aligne) ; greffe incomplete (aucun enseignant declare)
- Mesure publiée : aucun modele role ENSEIGNANT du catalogue n'a le domaine vision/segmentation (sam2.1-small/large sont ORGANE) : egalite non mesurable ; reference frere sam2.1-large 0.980 vs small 0.980 (small = 100.0 % du grand, non enseignant)

### Fiche chantier — compétence Embedding / vecteurs (🔴, ratio n/d)
- Cause suspectée : aucun enseignant embedding/vecteurs declare au catalogue ; organe texte seul, frere dinov2-base pour l'image
- Action proposée : S61 : declarer un enseignant d'embedding ou acter la competence sans maître ; verifier recall@3 et un jeu d'images plus dur
- Coût estimé : faible (0,5 j, declaration) a moyen (1 j, jeu enrichi)
- Trois pistes : quantification (sans objet) ; pre-traitement normalisation/recall@k ; greffe incomplete (aucun enseignant declare)
- Mesure publiée : aucun modele role ENSEIGNANT du catalogue n'a le domaine memoire/vecteurs (qwen3-embedding-0.6b, dinov2-small/base sont ORGANE) : egalite non mesurable ; organe texte recall@1 0.667 ; reference frere image dinov2-base 1.000 vs small 1.000 (100.0 %, non enseignant)

### Fiche chantier — compétence Vision-langage (🔴, ratio n/d)
- Cause suspectée : aucun organe VLM greffe dans les 26 actifs S54 ; aucun enseignant VLM declare
- Action proposée : S61 : decider de la greffe VLM (qwen3-vl-8b / minicpm-v-4 non executes) ou acter l'absence ; pas de test VLM possible sans organe
- Coût estimé : eleve (greffe VLM, 1-3 j)
- Trois pistes : quantification (sans objet) ; pre-traitement (sans objet) ; greffe incomplete (organe et enseignant VLM absents)
- Mesure publiée : aucun organe VLM greffe dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 = organes non executes ; aucun ENSEIGNANT VLM declare) : non mesurable

Toutes les fiches (11 : compétences, organes sous 95 % face à un enseignant mesuré, gate) sont dans le tableau ci-dessus ; les fiches compétence détaillées suivent.

## Limites publiées

| Limite | Portée |
|---|---|
| Enseignant profondeur non exécutable hors ligne | les 4 ENSEIGNANT vision-3d du catalogue (UniDepth, MASt3R, VGGT) ont des configs personnalisées sans `model_type` et un code modèle absent ; transformers 5.27.1 refuse. Aucune installation permise : enseignant n/d, égalité non mesurable, organe seul mesuré (AbsRel). |
| Aucun enseignant déclaré pour segmentation et embedding | les modèles de ces domaines sont tous rôle ORGANE au registre S54 ; les ratios publiés à titre indicatif sont des références frères (sam2.1-large, dinov2-base), pas des enseignants. |
| Vision-langage non greffée | aucun organe VLM actif dans les 26 actifs S54 (minicpm-v-4, qwen3-vl-8b, minicpm-v-2.6 non exécutés) ; aucune tâche VLM mesurable. |
| Appariement texte : un seul enseignant de référence | `s50/hermes-4-14b` (rôle ENSEIGNANT, 14B, poids Q4_K_M hash vérifiés) ; `s50/qwen3-30b-a3b` (17,7 Go) n'a pas été retenu après probe (21,8 Go de mémoire de travail, pagination sur 32 Go). Aucun lien de distillation n'est archivé : l'appariement par domaine est déclaré avant mesure. |
| Audio : un seul clip source décliné en 4 variantes | transcript de référence connu seulement pour `01_jf_tebukuro` (6,3 s) ; propre + bruit blanc 15/10/5 dB. Mesure la fidélité et la robustesse au bruit, pas la généralisation à d'autres voix. |
| Jeu texte : 8 questions ouvertes | 8 questions (français 2, maths 2, histoire 1, géographie 1, sciences 2), notation binaire par regex scellée ; petit nombre, ne mesure pas la qualité rédactionnelle. Pas de QCM, pas de LLM juge. |
| Profondeur : 10 scènes du split test S48 | scènes réutilisées telles quelles (copie hashée) ; le .npy scellé est la profondeur métrique brute, le modèle sort une carte de proximité : le GT est transformé en profondeur inverse (1/max(gt, 0,2), proche = grand, convention Depth Anything V2 et juge S48) puis AbsRel après alignement d'échelle médian sur grille 45×60 ; ce n'est pas une profondeur métrique absolue. |
| Latence et mémoire | latence = durée worker (chargement + calcul) par item ; mémoire = pic RSS du processus worker. Le chargement d'un modèle est recompté à chaque appel worker isolé ; ce n'est pas une mesure de production à chaud. |
| 26 organes actifs, 6 compétences | les organes hors périmètre (code, sécurité, détection, image.texte, audio.vad, audio.texte) ne sont pas mesurés ici ; voir `appariement.json`. |
| Quantification | enseignants et organes texte sont en GGUF Q4_K_M (poids d'origine du catalogue) ; l'effet de quantification n'est pas isolé. |
| Conditions texte : mode chat unique, 128 jetons | le jeu scellé fixe le prompt unique, le mode chat, la température 0 et max_tokens 128 ; 5 organes texte ont un mode completion dans leur spec S54 et ont été appelés en mode chat pour l'égalité des conditions. Les sorties de raisonnement (qwen3-8b, qwen3.5) sont comptées telles quelles dans la limite de 128 jetons ; les sorties tronquées sont publiées. |
| Audio : enseignant sans contexte ni langue | qwen3-asr-1.7b reçoit le même clip seul que l'organe (aucun texte de contexte, aucune indication de langue) ; en production un contexte peut améliorer l'enseignant. Le clip source unique décliné en 4 variantes reste une limite de généralisation. |

## Preuves et reproductibilité

- Jeux scellés : `data/lab/s60/scellement.json` (hash de chaque jeu et de chaque asset).
- Appariement : `data/lab/s60/appariement.json` (enseignants, organes, poids attendus, hors périmètre).
- Poids : `data/lab/s60/verification_poids.json` (sha256 de chaque fichier de manifeste, refus si écart).
- Résultats : `data/lab/s60/resultats.json` ; preuves par appel : `data/lab/s60/preuves/*.json`.
- Chaîne complète : `data/lab/s60/chaine.json`.
- Rapport complet : `data/lab/s60/rapport.md`.

## Phrase de clôture

le tableau de vérité est publié : 2 compétences égales, 4 en retard documenté — Numenia fait ce que ses maîtres savaient faire, ou le dit
