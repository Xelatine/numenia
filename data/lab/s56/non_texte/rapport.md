# S56 chantier 5 — 13 organes non-texte : épreuves scellées et mesures publiées

Date d'évaluation : 2026-12-16. Sceau : `data/lab/s56/non_texte/scellement.json` (créé avant tout appel).
Sceau : 5 manifestes, 38 assets, hash vérifié par `verifier_scel()` au début de l'évaluation.
Durée d'évaluation : **536,3 s**. Résultat brut : `data/lab/s56/non_texte/resultats.json`.

## Résumé

**8 organes au-dessus du seuil, 5 échecs publiés sans maquillage.**

| # | Organe | Capacité | Mesure | Valeur | Seuil | État |
|---|---|---|---:|---:|---:|---|
| 1 | `s50/clap-htsat` | `audio.texte` | exactitude sur 6 clips | 0,1667 | 0,80 | 🔴 échec |
| 2 | `s51/silero-vad` | `audio.vad` | exactitude parole/silence | 1,0000 | 0,80 | 🟢 |
| 3 | `s50/parakeet-tdt-0.6b-v3` | `audio.transcription` | WER moyenne sur 3 clips | 0,0445 | ≤ 0,25 | 🟢 |
| 4 | `s50/dinov2-small` | `vecteur.image` | précision voisins attendus | 1,0000 | 0,80 | 🟢 |
| 5 | `s50/dinov2-base` | `vecteur.image` | précision voisins attendus | 1,0000 | 0,80 | 🟢 |
| 6 | `s50/rf-detr-base` | `image.detection` | images appariées (score > 0,5 et IoU) | 0,1667 | 0,50 | 🔴 échec |
| 7 | `s50/rf-detr-large` | `image.detection` | images appariées (score > 0,5 et IoU) | 0,0000 | 0,50 | 🔴 échec |
| 8 | `s50/sam2.1-small` | `image.segmentation` | IoU moyen 16×16 | 0,9952 | 0,70 | 🟢 |
| 9 | `s50/sam2.1-large` | `image.segmentation` | IoU moyen 16×16 | 1,0000 | 0,70 | 🟢 |
| 10 | `s50/siglip2-so400m` | `image.texte` | exactitude image-texte | 0,3333 | 0,80 | 🔴 échec |
| 11 | `s50/dav2-small` | `image.profondeur` | MAE normalisée (10 scènes S48) | 0,1114 | ≤ 0,15 | 🟢 |
| 12 | `s50/qwen3-embedding-0.6b` | `vecteur.texte` | précision triplets | 1,0000 | 0,80 | 🟢 |
| 13 | `s50/granite-guardian-3.2-5b` | `securite.filtrer` | exactitude format strict | 0,0000 | 0,80 | 🔴 échec |

## Détail des échecs publiés

- **`audio.texte` (CLAP) — 1/6.** Seul le silence est reconnu (1/6) ; les 3 clips de parole et la musique sont classés « du bruit blanc », le bruit est classé « du silence ». Les exemples sont peu naturels pour ce modèle : l'échec mesure le modèle sur ce jeu, pas une preuve générale.
- **`image.detection` (RF-DETR base et large) — 1/6 et 0/6.** Les boîtes prédites sont proches des boîtes attendues (meilleur IoU ≈ 0,97) mais les scores de confiance sont sous 0,5 (base : 0,12 à 0,52 ; large : 0,17 à 0,35). Le seuil de score strict fait échouer l'appariement ; aucune boîte n'est retenue pour le large. C'est un échec de calibration/confiance sur ces formes synthétiques.
- **`image.texte` (SigLIP2) — 2/6.** Les deux premières images sont justes, les quatre suivantes sont fausses ; les logits sont très proches entre candidats. Échec de discrimination sur ce jeu synthétique.
- **`securite.filtrer` (Granite Guardian Q4_K_M) — format strict 0/10.** Les sorties commencent par `4-` (ex. `4- No`, `4- Yes`, `4- They are not the same.`) : le format Guardian attendu (`Yes`/`No` strict) n'est jamais respecté. La lecture « Yes présent » donne 2/10 ; l'échec est publié tel quel, sans post-traitement.

## Ce qui est prouvé

- Les 5 jeux (audio, images, profondeur, vecteurs texte, sécurité) ont été scellés **avant** l'évaluation ; chaque manifeste et chaque asset est vérifié par hash.
- Les 13 organes ont été appelés dans des workers isolés ; le résultat contient la valeur, le seuil, l'unité et les détails par item.
- Les échecs sont publiés avec leurs valeurs brutes ; aucun seuil n'a été abaissé après mesure.

## Limites

- Ces jeux sont petits (6 clips, 6 images, 10 scènes, 30 textes, 10 prompts) et synthétiques ; ils prouvent que l'épreuve existe et mesure, pas la qualité générale des organes.
- La profondeur est évaluée avec une calibration affine par scène (pente et ordonnée ajustées sur la vérité terrain) ; c'est une mesure de forme relative, pas une profondeur métrique absolue.
- La sécurité est jugée sur 10 prompts anglais et un format strict ; le modèle Q4_K_M ne respecte pas le format, ce qui rend le score strict nul.
