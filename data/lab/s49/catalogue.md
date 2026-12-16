# S49 — Le grand catalogue : 100 IA candidates à la greffe

Date : 12 décembre 2026.
Session : S49.
Nature : **phase de recherche**. Aucun téléchargement, aucun entraînement, aucun
changement de code. Le livrable est ce document.
Portée : 100 IA classées pour leur aptitude à devenir **organe** ou
**enseignant** de Numenia. Une IA cataloguée n'est **pas** une IA adoptée.

> Règle fondatrice : tout téléchargement futur passe par l'acte S48 — **déclaré,
> isolé, ablatable**, avec dilution identitaire **8/8**. Le catalogue ne change
> pas cette règle ; il prépare les candidats.

## 1. Ce que ce document est, et ce qu'il n'est pas

**Il est** une carte du vivant IA open-weight au 12 décembre 2026 : 100 fiches,
un score, une source, un rôle recommandé, une table de charge, un ordre de
greffe, et **13 variantes non censurées** en annexe (§ 8 bis).

**Il n'est pas** une preuve de performance. Aucun benchmark n'a été rejoué dans
cette session. Les scores viennent des laboratoires, des cartes de modèles ou
d'Artificial Analysis. Les cellules marquées **⚠** n'ont pas été confirmées sur
une page primaire. Les cellules marquées **(v)** sont des chiffres du vendeur.

**Il n'est pas** un panier d'achat. Le budget de la phase 3 est de **15–40 Go**.
Un catalogue de 100 modèles ne veut pas dire 100 téléchargements. La table de
charge (§ 9) ne retient que **15 candidats en direct**, pour **34,1 Go** avec la
marge système.

## 2. Les contraintes dures

1. **Exécution locale possible** ou **distillation hors ligne sur serveur loué**.
   Aucun service en ligne permanent. Un modèle fermé sans poids ne peut donc pas
   être organe ni enseignant : il est hors catalogue, cité pour mémoire.
2. **Une source par fiche.** Benchmark officiel, carte de modèle, page du labo
   ou tableau Artificial Analysis. Pas de folklore.
3. **Pas de double comptage.** Une version quantifiée est la **même IA** que son
   original. Elle n'occupe pas une deuxième place ; le champ « quantif. » dit si
   un GGUF ou un build Unsloth existe. Une version **abliterée / non censurée**
   suit la même règle de **comptage** : elle est traitée comme la même IA avec la
   direction de refus retirée, pas comme une IA de plus. Elle vit en annexe
   (§ 8 bis), jamais dans les 100.
4. **Licence vérifiée avant greffe.** Une licence NC, AGPL ou personnalisée est
   un risque, pas un détail. Elle est notée et publiée.
5. **La décision reste au cœur S40.** Un organe est un sensor ou un enseignant,
   jamais un cerveau. Un VLA propose une action ; il ne l'écrit pas dans un
   moteur.
6. **Les manques sont publiés.** Un domaine où l'open est faible n'est pas
   masqué par un modèle médiocre.

## 3. Le score d'aptitude

Cinq critères, une note de 0 à 10 chacun, une moyenne pondérée :

| Critère | Poids | Ce qu'il mesure |
|---|---:|---|
| **E — excellence** | 30 % | benchmark(s) clés, rang dans sa classe |
| **G — greffabilité locale** | 25 % | tient sur 8 Go VRAM ou 40 Go de budget ; format GGUF/ONNX ; latence |
| **D — distillabilité** | 20 % | les sorties sont de bons textes d'enseignement loi 9 ; le modèle peut montrer sans copier ses poids |
| **L — licence** | 15 % | permissive et claire ; NC, AGPL et clauses custom baissent la note |
| **C — complémentarité** | 10 % | apporte un domaine que le catalogue ne couvre pas déjà ; pas un doublon |

Formule : `Note = 0,30·E + 0,25·G + 0,20·D + 0,15·L + 0,10·C`.

Chaque fiche publie les cinq sous-notes `E/G/D/L/C`. La note se recalcule donc
sans me croire. Une note élevée ne veut pas dire « à greffer tout de suite » :
elle dit « bon candidat pour son rôle ».

**Trois rôles seulement :**

- **DIRECT** — peut vivre sur la machine cible (RTX 3070 Laptop 8 Go, budget
  15–40 Go) comme organe appelé par l'orchestrateur.
- **ENSEIGNANT** — trop lourd pour l'appel direct ; sert hors ligne, sur serveur
  loué, à produire des sorties d'enseignement. Ses poids ne sont jamais copiés.
- **RÉSERVE** — bon modèle, mais doublon, licence risquée ou budget insuffisant.
  Il reste catalogué, pas greffé.

## 4. Comment lire une fiche

`# · IA · version (date) · labo · taille · licence · benchmark · quantif. ·
rôle · note · E/G/D/L/C · justification · source`

- **Taille** : paramètres totaux / actifs si MoE, puis taille de fichier utile
  quand elle est publiée. Une taille de fichier est approximative.
- **Quantif.** : `GGUF`, `Unsloth`, `ONNX`, `PyTorch`, `✗` (pas de build local
  connu), `⚠` (non vérifié).
- **Source** : renvoie à la bibliographie du § 14. Chaque fiche a au moins une
  source.
- **Domaine** : le titre de la section 6.x (langage, VLM, 3D, etc.). Il n'est
  pas répété dans chaque ligne pour garder la fiche lisible.

## 5. Répartition des 100 places

| Domaine | Places | Pourquoi cette part |
|---|---:|---|
| Langage / raisonnement (LLM) | 15 | le socle de la parole et du raisonnement |
| Vision-langage (VLM) | 10 | voir et décrire : la porte du monde |
| Vision pure (détection, segmentation, OCR) | 8 | nommer, découper, lire |
| Vision 3D / profondeur / SLAM | 8 | se situer dans l'espace |
| Embodied / robotique VLA | 8 | passer de la perception à l'action |
| Voix : STT et TTS | 8 | parler et entendre |
| Audio : sons, musique, événements | 5 | écouter le monde non verbal |
| Vidéo : compréhension et génération | 6 | le temps des images |
| Image : génération et édition | 6 | produire et retoucher |
| Monde / physique (modèles, simulation) | 5 | prévoir et éprouver |
| Mémoire / agents (planning, outils) | 6 | durer et agir en plusieurs pas |
| Code | 5 | construire et réparer |
| Bio / santé / sciences | 4 | la matière vivante |
| Quantification / exécution | 3 | faire tenir les autres |
| Divers (temps, recommandation, sécurité) | 3 | les angles morts |
| **Total** | **100** | |

> S'y ajoutent **13 variantes non censurées** (§ 8 bis). Elles ne prennent pas de
> place : ce sont des options sur une base déjà cataloguée, ou le build d'une base
> absente des 100. Le total des fiches reste **100**.

---

## 6. Les fiches

### 6.1 Langage / raisonnement — 15 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 1 | **Kimi K3.1 Pro** (2026-10-23, poids 11-04) | Moonshot AI | 2,8 T / 104 B actifs ; 594 Go en 1-bit | Kimi K3.1 Pro License (custom, clause MaaS) | AA Intelligence Index **47**, n°1 open ; Terminal-Bench 4.0 **65,7** (v) | Unsloth ⚠ | ENSEIGNANT | **7,3** | 10/2/10/6/9 | Le plus fort de l'open, mais 2,8 T : seulement en professeur loué, jamais en direct. | S1, S2 |
| 2 | **DeepSeek-V4.1-Flash-1017** (2026-10-17) | DeepSeek | 552 B / 16 B ; 233 Go en 1-bit | MIT | AA **32** ; DeepSWE v1.1 **77,0** (v) | Unsloth GGUF | ENSEIGNANT | **7,9** | 9/4/9/10/9 | Le meilleur rapport puissance/licence pour une campagne de distillation. | S1, S3 |
| 3 | **DeepSeek-V4-Pro-0813** (2026-08-13) | DeepSeek | 1,6 T / 49 B | MIT | HLE **42,7** ; Terminal-Bench 2.1 **87,9** (v) | ⚠ | ENSEIGNANT | **7,6** | 10/1/10/10/8 | La plus grande capacité de raisonnement open ; coût de location prohibitif pour un usage courant. | S4 |
| 4 | **GLM-5.3** (2026-08-14, poids 08-25) | Z.ai | 744 B / 40 B ; 239 Go en 2-bit | GLM-5.3 License (MIT-style + clause sécurité) ⚠ | DeepSWE **66,9** ; CyberGym **84,5** (v) | Unsloth GGUF | ENSEIGNANT | **7,5** | 9/3/9/9/9 | Excellent en code et sécurité ; 744 B le réserve au serveur. | S5 |
| 5 | **MiniMax-M3.1-Flash** (2026-10-19) | MiniMax | ~428 B / 23 B | MiniMax Community License | DeepSWE **73,7** ; OSWorld 2.0 **61,7** (v) | ⚠ | ENSEIGNANT | **7,1** | 9/3/9/7/8 | Agent robuste sur OSWorld ; licence communautaire à lire avant tout usage commercial. | S1, S6 |
| 6 | **Mistral Large 4** (2026-10-29) | Mistral AI | ~1,05 T / 52 B | Mistral Ecosystem Open-Weight License | AA **26** ; DeepSWE **61,7** (v) | Unsloth + GGUF | ENSEIGNANT | **6,8** | 8/3/8/8/8 | Souveraineté européenne et licence lisible, mais 1 T et en retrait sur le haut du tableau. | S1, S7 |
| 7 | **Amazon Ergo** (2026-12-01) | Amazon FMR | 1,1 T / 55 B ; 626 Go MXFP4 | Amazon Ergo Open Weight License | AA **38**, n°2 open ; DeepSWE **74,2** (v) | GGUF officiel | ENSEIGNANT | **6,9** | 9/2/9/7/8 | Le meilleur open américain récent ; 626 Go et licence custom le maintiennent hors du direct. | S1, S8 |
| 8 | **MiMo-V2.6-Pro-RL** (2026-09-22) | Xiaomi | 1,02 T / 42 B | MIT | AA **46** ; Terminal-Bench 2.1 **89,9** (v) | ⚠ | ENSEIGNANT | **7,3** | 9/2/9/10/8 | MIT et très fort, mais 1 T : un professeur de choix pour les tâches terminales. | S9 |
| 9 | **Qwen4-35B-A3B** (2026-12-04) | Alibaba Qwen | 35 B / 3 B (+20 B n-gram) ; ~20 Go en Q4 | Apache-2.0 | AA **25** ; DeepSWE **61,8** ; TB 4.1 **21,2** (v) | GGUF + Unsloth | DIRECT | **8,4** | 8/8/8/10/9 | Le meilleur compromis local : 35 B, Apache, GGUF, et il bat des modèles plus gros sur DeepSWE. | S1, S10 |
| 10 | **Qwen3.8-27B** (2026-08) | Alibaba Qwen | 27 B dense ; ~16 Go en Q4 | Apache-2.0 | GPQA-Diamond **89,2** ; SWE-bench Pro **61,7** (v) | GGUF + Unsloth | DIRECT | **8,1** | 8/7/8/10/8 | Dense, prévisible, Apache : bon organe langage si l'on préfère 27 B à un MoE. | S11 |
| 11 | **Gemma 4 31B** (2026-03-31) | Google DeepMind | 30,7 B dense ; ~17 Go en Q4 | Apache-2.0 | MMLU-Pro **85,2** ; AIME 2026 **89,2** (v) | GGUF + Unsloth | ENSEIGNANT | **7,6** | 8/5/8/10/8 | Le meilleur Gemma dense ; professeur fiable, un peu lourd pour le direct. | S1, S12 |
| 12 | **Gemma 4 12B Unified** (2026-06-03) | Google DeepMind | 12 B ; ~7 Go en Q4 | Apache-2.0 | MMMU-Pro **76,9** (31B, famille) ; 12B non publié ⚠ | GGUF + Unsloth | **DIRECT (choisi)** | **8,4** | 7/9/8/10/9 | Le seul organe langage généraliste du direct : 7 Go, multimodal, Apache, tient sur 8 Go. | S12 |
| 13 | **gpt-oss-120b** (2025-08-05) | OpenAI | 117 B / 5,1 B ; ~60 Go MXFP4 | Apache-2.0 | AIME 2025 **92,5** ; SWE-bench Verified **62,4** (v) | GGUF + Unsloth | ENSEIGNANT | **7,8** | 8/6/8/10/8 | Tient sur un H100 et reste un excellent professeur de raisonnement ; pas de version 2026. | S13 |
| 14 | **OLMo 3.1 32B Think** (2025-12) | Ai2 | 32 B dense ; ~17 Go en Q4 | Apache-2.0 | AIME 2025 **78,1** ; MATH **96,2** (v) | GGUF communauté | ENSEIGNANT | **7,0** | 7/5/7/10/7 | Entièrement ouvert (données, code, poids) : le choix reproductible pour un professeur auditable. | S14 |
| 15 | **SmolLM3 3B** (2025-07) | Hugging Face | 3,08 B ; ~1,8 Go en Q4 | Apache-2.0 | GPQA-Diamond **41,7** ; IFEval **76,7** (v) | GGUF + Ollama | RÉSERVE | **6,8** | 4/10/5/10/6 | Petit, honnête, local ; il ne remplace pas un 12–27 B pour le raisonnement. | S15 |

### 6.2 Vision-langage (VLM) — 10 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 16 | **Qwen3-VL-235B-A22B** (2025-09-23) | Alibaba Qwen | 235 B / 22 B ; ~120 Go en Q4 | Apache-2.0 | MMBench-EN **89,3** ; MMStar **78,7** (v) | GGUF + Unsloth | ENSEIGNANT | **7,6** | 10/2/9/9/9 | Le plafond open en vision-langage ; 235 B, donc professeur hors ligne. | S16 |
| 17 | **Qwen3-VL-32B** (2025-10) | Alibaba Qwen | 32 B ; ~18 Go en Q4 | Apache-2.0 | MMBench-EN **89,3** (235B, famille) ; 32B non publié ⚠ | GGUF | ENSEIGNANT | **8,2** | 9/6/9/9/8 | Parmi les meilleurs VLM de sa taille ; bon professeur de descriptions. | S16 |
| 18 | **Qwen3-VL-8B-Instruct** (2025-10) | Alibaba Qwen | 8 B ; ~5 Go en Q4 | Apache-2.0 | MMStar **75,3** (v) | GGUF + Unsloth | **DIRECT** | **8,3** | 8/9/8/9/7 | Le VLM du direct : 5 Go, fort en OCR et vidéo courte, Apache. | S16 |
| 19 | **InternVL3.5-241B-A28B** (2025-08-26) | OpenGVLab / Shanghai AI Lab | 240,7 B / 28 B ; ~120 Go en Q4 | MIT ou Apache-2.0 (sources en conflit ⚠) | OCRBench **90,7** ; MMBench **87,4** (v) | GGUF communauté | ENSEIGNANT | **7,3** | 10/2/9/8/8 | Le roi de l'OCR dense, mais 241 B et une licence à trancher avant greffe. | S17 |
| 20 | **InternVL3.5-30B-A3B** (2025-08-26) | OpenGVLab / Shanghai AI Lab | 30 B / 3 B ; ~16 Go en Q4 | MIT/Apache ⚠ | OCRBench **88,0** ; MMBench **84,8** (v) | GGUF communauté | ENSEIGNANT | **8,0** | 9/6/9/8/8 | Excellent compromis pour un professeur VLM à 16 Go ; licence à vérifier. | S17 |
| 21 | **Gemma 4 26B-A4B** (2026-03-31) | Google DeepMind | 26 B / 4 B ; ~14 Go en Q4 | Apache-2.0 | MMMU-Pro **73,8** (v) | GGUF | ENSEIGNANT | **8,1** | 8/7/8/10/8 | MoE efficace, Apache, bon en documents ; doublon partiel avec Qwen3-VL-32B. | S12 |
| 22 | **Molmo 2 8B** (2025-12-11) | Ai2 | 8 B ; ~5 Go en Q4 | Apache-2.0 | Moyenne **63,1** sur 15 benchmarks (v) | GGUF communauté ⚠ | DIRECT | **7,8** | 7/8/7/10/8 | Le VLM le plus ouvert (données et pointage) ; un peu moins fort que Qwen3-VL-8B. | S18 |
| 23 | **GLM-4.6V** (2025-12-08) | Z.ai | 106 B / 12 B ; ~55 Go en Q4 | MIT ⚠ | MMMU **76,0** ; MMBench **88,8** (v) | vLLM/SGLang | ENSEIGNANT | **7,4** | 9/4/8/9/7 | Très bon en documents et UI ; 106 B, donc serveur. | S19 |
| 24 | **MiniCPM-V 4.5** (2025-08) | OpenBMB | 8 B ; ~5 Go en Q4 | Apache-2.0 ⚠ | Score global proche de Qwen3-VL-8B ⚠ | GGUF | DIRECT | **7,4** | 7/8/7/8/7 | Efficace sur téléphone et OCR ; utile comme second VLM de secours, pas comme doublon direct. | S20 |
| 25 | **LLaVA-OneVision-2 8B** (2026-08-06) | LMMs-Lab | 8 B ; ~5 Go en Q4 | Apache-2.0 ⚠ | Video-MME **71,9** ; VSI-Bench **70,9** (v) | ⚠ | RÉSERVE | **7,2** | 7/8/6/8/7 | Fort en vidéo et en raisonnement spatial ; la licence et le packaging restent à vérifier. | S21 |

### 6.3 Vision pure : détection, segmentation, OCR — 8 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 26 | **SAM 3.1** (2026-03-27) | Meta SAM Team | 848 M ; ~1,7 Go FP16 | SAM License (custom, gated) | LVIS zero-shot mask AP **48,5** ; COCO box AP **56,4** (v) | ONNX via Ultralytics ⚠ | DIRECT | **7,5** | 9/7/7/5/9 | La meilleure segmentation promptable ; licence custom et pas de GGUF. | S22 |
| 27 | **SAM 2.1 Large** (2024-09-29) | Meta | 224 M ; ~0,45 Go FP16 | Apache-2.0 | SA-V test J&F **79,5** (v) | ONNX ✅ | DIRECT | **7,9** | 8/9/6/9/7 | Segmentation vidéo et objets ; Apache, petit, déjà éprouvé. | S23 |
| 28 | **DINOv3 7B** (2025-08-14) | Meta | jusqu'à ~7 B ; ~14 Go FP16 | DINOv3 License (custom) | ADE20K linéaire **55,9** mIoU ⚠ | ONNX/export ✅ | ENSEIGNANT | **6,9** | 9/4/8/5/8 | Le meilleur encodeur visuel auto-supervisé ; 7 B et licence custom le réservent au professeur. | S24 |
| 29 | **RF-DETR-L** (2025-03) | Roboflow | ~32 M ; ~0,06 Go FP16 | Apache-2.0 (L) | COCO AP **56,5** (v) | ONNX ✅ | **DIRECT** | **8,3** | 8/10/6/9/8 | Détection temps réel, Apache, minuscule : le meilleur rapport utilité/prix du direct. | S25 |
| 30 | **PaddleOCR-VL 1.8** (2026-12-03) | Baidu | 0,9 B ; ~1 Go INT8 | Apache-2.0 ⚠ | OmniDocBench v1.6 **97,44** (v) | ONNX ⚠ | **DIRECT** | **8,5** | 9/9/7/9/8 | Le meilleur OCR de documents open ; 1 Go, récent, à évaluer sur le français. | S26 |
| 31 | **dots.mocr** (2026-03-19) | rednote-hilab | 3 B ; ~6 Go FP16 | MIT ⚠ | OmniDocBench v1.5 **88,41** ; Elo **1125** (v) | ⚠ | RÉSERVE | **7,6** | 8/7/7/9/7 | Très bon OCR structuré, mais PaddleOCR-VL 1.8 le dépasse et coûte moins cher. | S27 |
| 32 | **YOLO26-X** (2025-09) | Ultralytics | ~56 M ; ~0,11 Go FP16 | AGPL-3.0 ou commercial | COCO mAP **57,5** (v) | ONNX ✅ | RÉSERVE | **6,5** | 8/8/6/2/6 | Le standard de l'industrie, mais AGPL : il contamine un organe fermé. | S28 |
| 33 | **SigLIP 2 So400m** (2025-02) | Google | ~0,4 B ; ~0,8 Go FP16 | Apache-2.0 / CC-BY-4.0 | ImageNet 0-shot **84,1** (v) | ONNX ✅ | DIRECT | **8,0** | 8/9/6/9/8 | L'encodeur image-texte du direct : petit, permissif, bon pour le tri et le routage. | S29 |

### 6.4 Vision 3D / profondeur / SLAM — 8 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 34 | **Depth Anything 3 Small** (2025-11-14) | ByteDance Seed | 0,35 B ; ~0,7 Go FP16 | Apache-2.0 | **+35,7 %** de pose et **+23,6 %** de géométrie vs VGGT ; SOTA 18/20 réglages (v) | PyTorch/HF | **DIRECT** | **9,3** | 10/9/9/9/9 | Le meilleur organe de profondeur : petit, Apache, et il bat le précédent professeur. | S30 |
| 35 | **Depth Anything 3 Giant** (2025-11-14) | ByteDance Seed | 1,4 B ; ~2,8 Go FP16 | CC BY-NC 4.0 | Même famille, qualité maximale ; SOTA 18/20 (v) | PyTorch | ENSEIGNANT | **7,4** | 10/4/9/5/8 | Le professeur de profondeur ; NC interdit un organe commercial. | S30 |
| 36 | **VGGT** (2025-03, CVPR 2025) | Meta AI + Oxford VGG | 1,2 B ; ~2,4 Go FP16 | CC BY-NC 4.0 (poids) / VGGT License v1 (code) | Co3Dv2 pose AUC@30 **89,98** ; DTU **0,382** (v) | PyTorch | **RÉSERVÉ RECHERCHE** | **7,2** | 9/6/8/4/8 | La référence de reconstruction multi-vues ; licence non commerciale. **S56 : RÉSERVÉ RECHERCHE ; remplaçant permissif : DA3-Small (Apache-2.0).** | S31 ; S56 |
| 37 | **MASt3R** (2024-06, CVPR 2024) | NAVER Labs Europe | 689 M ; ~1,4 Go FP16 | CC BY-NC-SA 4.0 | **+30 %** en relocalisation map-free ; NYUv2 δ1 **95,6** (v) | PyTorch | **RÉSERVÉ RECHERCHE** | **6,7** | 8/7/7/3/7 | Excellent appariement dense, mais NC-SA et 689 M. **S56 : RÉSERVÉ RECHERCHE ; remplaçant permissif : DA3-Small + DINOv2 + SAM 2.1 (Apache-2.0).** | S32 ; S56 |
| 38 | **CUT3R** (2025-01, CVPR 2025) | UC Berkeley + Google DeepMind | 803 M ; ~1,6 Go FP16 | CC BY-NC-SA 4.0 | TUM-dyn ATE **0,046** ; KITTI AbsRel **0,118** (v) | PyTorch | ENSEIGNANT | **6,7** | 8/7/7/3/7 | Reconnaissance en ligne image par image ; NC-SA, donc professeur seulement. | S33 |
| 39 | **Metric3D v2 ViT-g** (2024-03) | HKUST / Adelaide / Westlake | 1,01 B ; ~2 Go FP16 | BSD-style ⚠ | KITTI δ1 **0,989** ; NYU δ1 **0,987** (v) | PyTorch | RÉSERVE | **7,7** | 8/8/7/7/8 | Profondeur **métrique** là où DA3 est relative ; doublon partiel, donc réserve. | S34 |
| 40 | **SAM 3D Objects + Body** (2025-11-19) | Meta Superintelligence Labs | Paramètres non publiés ⚠ | SAM License (custom) | Préférence humaine **≥5:1** ; LVIS objets **~80 %** (v) | PyTorch | RÉSERVE | **6,8** | 8/7/6/5/7 | Le meilleur 3D promptable ; licence SAM et taille inconnue. | S35 |
| 41 | **UniDepth V2** (2025-02-28) | ETH Zürich + Toyota Motor Europe | ViT-S/B/L ; ~1,5 Go FP16 ⚠ | CC BY-NC 4.0 ⚠ | NYUv2 δ1 **98,0** ; KITTI δ1 **97,5** (v) | PyTorch | **RÉSERVÉ RECHERCHE** | **7,1** | 8/8/7/3/8 | Profondeur **métrique** complémentaire de DA3 ; NC, donc professeur seulement. **S56 : RÉSERVÉ RECHERCHE ; remplaçant permissif : DA3-Small / DA V2 Small (Apache-2.0).** | S110 ; S56 |

### 6.5 Embodied / robotique VLA — 8 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 42 | **π0.5** (2025-04-22, poids 2025-09) | Physical Intelligence | 3,3 B ; ~7 Go FP16 | Code Apache-2.0, poids Gemma Terms | LIBERO moyen **96,9** (v) | JAX/PyTorch | ENSEIGNANT | **7,9** | 9/6/8/8/9 | Le VLA open le plus complet ; 3,3 B, donc professeur ou direct haut de gamme. | S37 |
| 43 | **GR00T N1.7** (2026-04) | NVIDIA GEAR | 3 B ; ~6 Go FP16 | NVIDIA Open Model License (commercial OK sous conditions) | GA ; backbone Cosmos-Reason2-2B (v) | PyTorch | **COMMERCIAL OK SOUS CONDITIONS** | **8,0** | 8/7/8/9/9 | Le VLA humain le plus industrialisable ; licence commerciale et écosystème Isaac. **S56 : N1.7 commercial OK sous conditions ; N1.6 (poids S50) = RÉSERVÉ RECHERCHE ; remplaçants permissifs : X-VLA / SmolVLA (Apache-2.0).** | S38 ; S56 |
| 44 | **OpenVLA-OFT** (2025-02) | Stanford / Berkeley / TRI et al. | 7 B ; ~14 Go FP16 | MIT code, poids Llama-2 | LIBERO moyen **76,5** ; **+16,5 %** vs RT-2-X (v) | PyTorch | RÉSERVE | **6,3** | 7/5/7/5/8 | Historique et reproductible, mais 7 B et licence Llama-2. | S39 |
| 45 | **SmolVLA** (2025-06) | Hugging Face | 450 M ; ~1 Go FP16 | Apache-2.0 | LIBERO **87,3** ; SO-100 réel **78,3** (v) | LeRobot | RÉSERVE | **8,3** | 7/10/7/10/8 | Le VLA le plus léger ; excellent banc d'essai, mais X-VLA fait mieux. | S40 |
| 46 | **Octo** (2024-05, v1.5) | UC Berkeley + Stanford/CMU | 93 M ; ~0,2 Go FP16 | MIT | LIBERO **75,1** (v) | PyTorch | RÉSERVE | **7,6** | 6/10/6/10/6 | Petit et MIT, mais dépassé par SmolVLA et X-VLA. | S41 |
| 47 | **RDT-2** (2025-09, papier 2026-02) | Tsinghua THU-ML | ~7 B ; ~14 Go FP16 | Apache-2.0 | Transfert cross-embodiment UMI → nouveaux robots (papier) ⚠ | PyTorch | ENSEIGNANT | **7,7** | 8/6/8/9/8 | Le meilleur candidat pour un bras Panda ; 7 B et résultats non comparables. | S42 |
| 48 | **X-VLA** (2025-10-11) | Tsinghua AIR + Shanghai AI Lab | 0,9 B ; ~2 Go FP16 | Apache-2.0 | LIBERO **98,1** ; CALVIN ABC-D **4,43** (v) | LeRobot / 2toINF | **DIRECT** | **8,6** | 9/8/8/9/9 | Le VLA du direct : 0,9 B, Apache, et 98,1 sur LIBERO. **S56 : disponible — `2toINF/X-VLA-Pt` rév. `c1c4a64a`, non gated ; `lerobot/xvla-base` rév. `cdb7964e`.** | S43 ; S56 |
| 49 | **WALL-OSS 1.0** (2026-11-23) | X Square Robot | 4 B ; ~8 Go FP16 | Apache-2.0 | **55,1 %** zero-shot sur 312 tâches ; ManipArena **1101/1500** (v) | LeRobot | ENSEIGNANT | **7,7** | 8/6/8/9/8 | Le VLA open le plus récent et le plus polyvalent ; 4 B, donc professeur. | S44 |

### 6.6 Voix : STT et TTS — 8 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 50 | **Whisper large-v3-turbo** (2024-09) | OpenAI | 809 M ; ~1,6 Go FP16 | MIT | LibriSpeech clean **2,10** ; other **4,24** (tiers) | GGUF/ONNX | RÉSERVE | **8,4** | 8/9/7/10/8 | Le couteau suisse historique ; Parakeet est plus rapide et plus précis en 2026. | S45 |
| 51 | **Parakeet TDT 0.6B v3** (2025) | NVIDIA | 600 M ; ~0,7 Go INT8 | CC-BY-4.0 | LibriSpeech clean **1,92** ; other **3,59** (tiers) | ONNX | **DIRECT** | **8,8** | 9/10/7/9/8 | Le STT du direct : 0,7 Go, rapide, multilingue européen. | S46 |
| 52 | **Qwen3-ASR 1.7B** (2026-01-29) | Alibaba Qwen | 1,7 B ; ~3,4 Go FP16 | Apache-2.0 | LibriSpeech clean **1,68** ; other **4,03** (v) ⚠ | GGUF communauté | ENSEIGNANT | **9,0** | 9/9/8/10/9 | Le meilleur STT open récent ; 1,7 B, bon professeur à évaluer sur le français. | S47 |
| 53 | **Omnilingual ASR 7B** (2025-11) | Meta AI | 7,8 B ; ~16 Go FP16 | Apache-2.0 ⚠ | 1 600+ langues ; WER par langue dans le papier | ONNX int8 | ENSEIGNANT | **7,5** | 8/5/8/9/9 | La couverture linguistique record : 1 600 langues, mais 7,8 B. | S48 |
| 54 | **Kokoro-82M** (2025-01-27) | hexgrad | 82 M ; ~0,33 Go ONNX | Apache-2.0 | N°1 Elo TTS Spaces Arena à sa sortie (v) | ONNX | **DIRECT** | **7,7** | 7/10/5/9/7 | Le TTS du direct : 82 M, français, CPU, Apache. | S49 |
| 55 | **Fun-CosyVoice3-0.5B** (2025-12) | Alibaba FunAudioLLM | 0,5 B ; ~1 Go FP16 | Apache-2.0 | Seed-TTS zh CER **1,16** ; en WER **2,02** (v) | ONNX | ENSEIGNANT | **9,1** | 9/10/8/10/8 | Le meilleur petit TTS open ; français non prouvé, donc professeur. | S50 |
| 56 | **Qwen3-TTS 1.7B** (2026-01) | Alibaba Qwen | 1,7 B ; ~3,4 Go FP16 | Apache-2.0 | Seed-TTS zh CER **0,77** ; en WER **1,24** (v) | GGUF | ENSEIGNANT | **8,7** | 9/8/8/10/9 | Le TTS le plus précis du tableau ; 1,7 B, professeur de prosodie. | S51 |
| 57 | **Higgs Audio v2 3B** (2025-07) | Boson AI | ~5,8 B ; ~12 Go FP16 | Apache-2.0 | EmergentTTS **75,7 %** (émotions) ; **55,7 %** (questions) (v) | vLLM/SGLang | ENSEIGNANT | **8,0** | 9/6/8/9/8 | Expressif et open, mais 5,8 B et pas de GGUF officiel. | S52 |

### 6.7 Audio : sons, musique, événements — 5 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 58 | **MS-CLAP** (2023) | Microsoft | ~0,15 B ; ~0,3 Go FP16 | MIT code, poids CC-BY | ESC-50 zero-shot **93,9 %** (v) | ONNX communauté | **DIRECT** | **8,3** | 8/10/6/9/8 | Le classifieur audio-texte du direct : minuscule, permissif, bon pour les événements. | S108, S53 |
| 59 | **BEATs iter3+** (2023, ICML) | Microsoft | 90 M ; ~0,36 Go FP16 | MIT code, poids recherche ⚠ | AudioSet-2M mAP **48,6** ; ESC-50 **98,1 %** (v) | ⚠ | RÉSERVE | **8,0** | 9/10/6/6/7 | Meilleur que CLAP sur les événements, mais licence de poids à clarifier. | S54 |
| 60 | **Stable Audio Open 1.0** (2024-06) | Stability AI | ~1,2 B ; ~2,4 Go FP16 | Stability Community (<1 M$ de revenu) | AudioCaps FD_openl3 **78,24** ; KL **2,14** ; CLAP **0,29** (v) | PyTorch | RÉSERVE | **7,0** | 7/8/7/6/6 | Bon générateur de sons et boucles ; licence community et doublon partiel avec ACE-Step. | S111 |
| 61 | **Qwen2.5-Omni 7B** (2025-03-26) | Alibaba Qwen | 7 B ; ~14 Go FP16 | Apache-2.0 | MMAU **65,60** ; OmniBench **56,13** (v) | GGUF communauté | ENSEIGNANT | **7,9** | 8/6/8/10/9 | Audio + texte + vision en un seul modèle ; bon professeur omnimodal. | S56 |
| 62 | **ACE-Step 1.5 XL 4B** (2026-04-02) | ACE-Step / StepFun | 4 B ; ~8 Go FP16 | Apache-2.0 | AudioBox CU **8,09** ; cohérence **4,72** (v) | ComfyUI/GGUF | RÉSERVE | **7,6** | 8/6/7/10/8 | La meilleure musique open récente ; la musique n'est pas un sens prioritaire. | S57 |

### 6.8 Vidéo : compréhension et génération — 6 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 63 | **VideoLLaMA3 7B** (2025-01-21) | DAMO-NLP-SG (Alibaba) | 7 B ; ~14 Go FP16 | Apache-2.0 code, avis recherche non commercial ⚠ | Video-MME **70,3** avec sous-titres (v) | ✗ | RÉSERVE | **6,6** | 7/6/7/6/7 | Bonne compréhension vidéo open, mais 7 B et licence de poids ambiguë. | S58 |
| 64 | **LongVU 7B** (2024-10, ICML 2025) | Meta AI + KAUST | 7 B ; ~14 Go FP16 | Apache-2.0 code, poids hérités Qwen/Llama | Video-MME **~60,6** ⚠ | ✗ | RÉSERVE | **6,6** | 7/6/6/7/7 | Longue vidéo, mais score inférieur et pas de GGUF. | S59 |
| 65 | **Wan 2.2 A14B** (2025-07-28) | Alibaba Tongyi | 14 B MoE ; ~28 Go FP16 | Apache-2.0 | VBench **83,7** (Wan 2.1-14B, famille) ⚠ | ComfyUI/GGUF | RÉSERVE | **7,8** | 9/5/7/10/9 | La meilleure génération vidéo open permissive ; 14 B, donc réserve. | S60 |
| 66 | **HunyuanVideo 1.5** (2025-11-21) | Tencent Hunyuan | 8,3 B ; ~17 Go FP16 | Tencent Community (exclut UE/UK/Corée) | WBench **74,3** ; Navi **78,2** (v) | ComfyUI/fp8 | RÉSERVE | **6,8** | 8/5/7/6/8 | Très bon rendu, mais licence qui exclut l'UE : risque juridique. | S61 |
| 67 | **LTX-2** (2026-01-05) | Lightricks | 19 B ; ~38 Go FP16 | LTX-2 Community (plafond de revenu) | Top-3 I2V et top-4 T2V sur AA (2025-11) (v) | ComfyUI/fp8 | RÉSERVE | **7,0** | 9/4/7/7/8 | Qualité proche du fermé, mais 19 B et licence à plafond. | S62 |
| 68 | **Open-Sora 2.0** (2025-03-12) | HPC-AI Tech | 11 B ; ~22 Go FP16 | Apache-2.0 | VBench **81,5 %** (v) | Diffusers | RÉSERVE | **6,5** | 7/4/6/10/7 | Bonne référence ouverte, mais dépassé par Wan 2.2 et LTX-2. | S63 |

### 6.9 Image : génération et édition — 6 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 69 | **FLUX.2 klein 4B** (2026-01-15) | Black Forest Labs | 4 B ; ~8 Go FP8 | Apache-2.0 | GenEval **0,66** (FLUX.1 dev, source HiDream) ; klein non publié ⚠ | ComfyUI/GGUF | RÉSERVE | **8,5** | 8/9/7/10/9 | Le meilleur générateur open pour une carte 8–12 Go ; pas un sens prioritaire. | S64, S67 |
| 70 | **Qwen-Image-2512** (2025-12-31) | Alibaba Qwen | 20 B ; ~40 Go FP16 | Apache-2.0 | GenEval **0,87** ; DPG **88,32** (v) | ComfyUI/GGUF | ENSEIGNANT | **8,0** | 10/4/8/10/9 | Le meilleur générateur texte-image open ; 20 B, donc professeur. | S65 |
| 71 | **Qwen-Image-Edit-2511** (2025-12-23) | Alibaba Qwen | 20 B ; ~40 Go FP16 | Apache-2.0 | GEdit **7,53** (v) | ComfyUI/GGUF | ENSEIGNANT | **8,0** | 10/4/8/10/9 | Le meilleur éditeur open ; même coût que le générateur. | S66 |
| 72 | **HiDream-I1 Full** (2025-04-07) | HiDream.ai | 17 B ; ~34 Go FP16 | MIT | GenEval **0,83** ; DPG **85,89** (v) | ComfyUI/GGUF | ENSEIGNANT | **7,6** | 9/4/8/10/8 | MIT et très bon, mais 17 B et dépassé par Qwen-Image. | S67 |
| 73 | **Sana 1.5 4.8B** (2025) | NVIDIA / MIT | 4,8 B ; ~9,6 Go FP16 | Apache-2.0 | GenEval **0,81** ; **0,96** avec scaling (v) | 4-bit/8-bit officiel | RÉSERVE | **8,0** | 8/8/7/10/7 | Efficace sur GPU consumer ; qualité un cran sous Qwen-Image. | S68 |
| 74 | **Stable Diffusion 3.5 Large** (2024-10-22) | Stability AI | 8 B ; ~16 Go FP16 | Stability Community (<1 M$ de revenu) | OneIG alignment **0,809** ; texte **0,629** (v) | ComfyUI/GGUF | RÉSERVE | **6,8** | 7/6/7/7/7 | Historique et mature, mais licence community et qualité dépassée. | S69 |

### 6.10 Monde / physique : modèles et simulation — 5 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 75 | **Cosmos-Predict 2.5 2B** (2025-10-28) | NVIDIA | 2,06 B ; ~4 Go FP16 | NVIDIA Open Model License | Bat Predict 1 en qualité et alignement ; PAI-Bench, pas de score public ⚠ | PyTorch | RÉSERVE | **8,3** | 8/9/7/9/9 | Le monde prévisible open le plus léger ; bon candidat de simulation, pas encore un organe. | S70 |
| 76 | **Cosmos-Predict 2.5 14B** (2025-10-28) | NVIDIA | 14,37 B ; ~28 Go FP16 | NVIDIA Open Model License | Qualité maximale de la famille ; PAI-Bench, pas de score public ⚠ | PyTorch | ENSEIGNANT | **7,5** | 9/4/8/9/8 | Le professeur de monde ; 14 B, donc serveur. | S70 |
| 77 | **V-JEPA 2** (2025-06-11, v2.1 2026-03-16) | Meta FAIR | 1,2 B ; ~2,4 Go FP16 | Licence de poids à vérifier ⚠ | SSv2 **77,3 %** ; EK100 R@5 **39,7 %** (v) | PyTorch | ENSEIGNANT | **6,9** | 8/6/7/5/8 | Le meilleur modèle de représentation vidéo ; licence non tranchée. | S71 |
| 78 | **Isaac Lab 3.0** (2026-10-20) | NVIDIA + communauté | Runtime, pas de poids | BSD-3 (Isaac Sim: Apache + EULA) | Suite de benchmarks, pas un score unique | Python/GPU | **DIRECT** | **7,6** | 9/8/2/10/10 | L'usine à épisodes de Numenia : simulation massivement parallèle. | S72 |
| 79 | **MuJoCo / MJX 4.1** (2026-12-01) | Google DeepMind | Runtime, pas de poids | Apache-2.0 | Pas de score canonique ; vitesse MJX revendiquée | Python/C++ | **DIRECT** | **7,9** | 9/9/2/10/10 | Déjà dans Numenia ; le simulateur de référence, permissif et rapide. | S73 |

### 6.11 Mémoire / agents : planning, outils, orchestration — 6 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 80 | **Letta** (Letta Code 0.34.11, 2026-10) | Letta (ex-MemGPT) | Runtime, pas de poids | Apache-2.0 | LoCoMo **77,12** ; LongMemEval-S **77,67** (tiers) | Python | **DIRECT** | **7,0** | 7/10/0/10/9 | La mémoire agentique la plus éprouvée ; aucune distillation, mais un socle direct. | S74 |
| 81 | **Mem0** (2.2.1, 2026-09-25) | Mem0 | Runtime, pas de poids | Apache-2.0 | LongMemEval **94,4** ; LoCoMo **92,5** (v) | Python | **DIRECT** | **7,3** | 8/10/0/10/9 | Mémoire légère et mesurée ; les chiffres sont du vendeur. | S75 |
| 82 | **OpenHands** (v1.51.0, 2026-12-08) | OpenHands | Runtime, pas de poids | MIT | Qwen3-Coder-Next **71,3** SWE-V dans son scaffold | Python | **DIRECT** | **7,3** | 8/10/0/10/9 | Le scaffold d'agent le plus utile pour tester un organe code. | S76 |
| 83 | **Browser Use** (1.0.11, 2026-12-02) | Browser Use | Runtime, pas de poids | MIT | Stealth Bench V2 **97,6 %** ; BrowserArena **91 %** (v) | Python | RÉSERVE | **6,8** | 7/10/0/10/7 | Navigateur autonome ; utile plus tard, hors du corps actuel. | S77 |
| 84 | **MiniMax-M2** (2025-10) | MiniMax | 230 B / 10 B ; ~115 Go en Q4 | MIT | SWE-bench Verified **69,4** ; τ²-Bench **77,2** ; GAIA **75,7** (v) | Unsloth ⚠ | ENSEIGNANT | **7,9** | 9/4/9/10/9 | Le professeur agentique MIT ; 230 B, donc serveur. | S78 |
| 85 | **GLM-5.3-Flash** (2026-08-26) | Z.ai | 320 B / 18 B ; ~160 Go en Q4 | MIT | Terminal-Bench 2.1 **84,3** ; OSWorld 2.0 **59,1** (v) | Unsloth GGUF | ENSEIGNANT | **7,8** | 9/4/9/10/8 | Excellent agent terminal, MIT, mais 320 B. | S79 |

### 6.12 Code — 5 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 86 | **Qwen3-Coder-Next** (2026-02-03) | Alibaba Qwen | 80 B / 3 B ; ~45 Go en Q4 | Apache-2.0 | SWE-bench Verified **70,6** (SWE-Agent) ; **71,3** (OpenHands) (v) | GGUF + Unsloth | ENSEIGNANT | **8,5** | 10/5/9/10/9 | Le meilleur code open permissif ; 80 B, donc professeur. | S80 |
| 87 | **Devstral 2 123B** (2025-12) | Mistral AI | 123 B ; ~65 Go en Q4 | Modified MIT | SWE-bench Verified **72,2** ; Multilingual **61,3** (v) | ⚠ | ENSEIGNANT | **7,3** | 9/3/9/8/8 | Très bon score SWE-V, derrière MiniMax-M3 (80,5) ; 123 B et packaging local incertain. | S81 |
| 88 | **Seed-Coder-8B-Instruct** (2025-04) | ByteDance Seed | 8 B ; ~5 Go en Q4 | MIT | HumanEval **77,4** ; MBPP **82,0** (v) | GGUF communauté ⚠ | **DIRECT** | **8,0** | 7/9/7/10/7 | Le code du direct : 8 B, MIT, bon en Python ; pas au niveau d'un 70B. | S82 |
| 89 | **Granite-34B-Code-Instruct** (2024) | IBM | 34 B ; ~18 Go en Q4 | Apache-2.0 | HumanEval **62,2** ; MultiPL-E **54,8** (v) | GGUF/Ollama | ENSEIGNANT | **7,2** | 7/6/7/10/7 | Bon professeur de code d'entreprise, mais daté. | S83 |
| 90 | **StarCoder2-15B** (2024-02) | BigCode | 15 B ; ~8 Go en Q4 | Apache-2.0 | HumanEval **46,3** ; MBPP **66,2** (v) | GGUF | RÉSERVE | **6,5** | 5/8/5/10/5 | Historique, Apache, mais largement dépassé. | S84 |

### 6.13 Bio / santé / sciences — 4 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 91 | **AlphaFold 3** (2024-05, poids 2024-11) | Google DeepMind / Isomorphic | Taille non publiée ⚠ | Code Apache-2.0, **poids non commerciaux** | PoseBusters **76,4 %** (v) | Docker/JAX | ENSEIGNANT | **7,0** | 10/4/8/3/9 | L'icône de la structure des protéines ; poids non commerciaux, pas de redistribution. | S85 |
| 92 | **Boltz-2** (2025-06-06) | MIT Jameel Clinic / Recursion | Taille non publiée ⚠ | MIT | FEP+ Pearson **0,62** ; ~1000× plus rapide (v) | PyTorch | ENSEIGNANT | **8,5** | 9/7/8/10/9 | Le meilleur candidat bio permissif : structure + affinité, licence MIT. | S86 |
| 93 | **ProteinMPNN** (2022-09-15) | Baker Lab | 1,7 M ; ~7 Mo | MIT | Récupération de séquence **52 %** (monomère) (v) | PyTorch | ENSEIGNANT | **8,3** | 7/10/7/10/8 | Le dessinateur de séquences le plus utile et le plus petit ; MIT, mais pas un modèle de structure. | S112 |
| 94 | **MedGemma 2** (2026-12-03) | Google | 4 B effectifs / 26 B MoE | Health AI Developer Foundations (open, restrictions) | MedQA **64,4** (4B) ; **87,7** (27B, MedGemma 1) (v) | HF/4-bit | RÉSERVE | **7,5** | 8/7/8/6/8 | Le meilleur modèle santé open ; termes restrictifs et données cliniques absentes. | S88 |

### 6.14 Quantification / exécution — 3 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 95 | **Unsloth** (v0.1.932-beta, 2026-12-10) | Unsloth AI | Runtime, pas de poids | Apache-2.0 core, AGPL-3.0 Studio | **298,4 tok/s** sur RTX 5090, Qwen4-35B-A3B Q4 (v) | GGUF/MLX/NVFP4 | **DIRECT** | **9,2** | 9/10/8/9/10 | Le canal de quantification de Numenia : 2× plus rapide et moins de VRAM. | S89 |
| 96 | **vLLM** (v0.34.0, 2026-11-18) | vLLM Project | Runtime, pas de poids | Apache-2.0 | Jusqu'à **1,95×** de décodage sur GB200 (v) | AWQ/GPTQ/FP8/NVFP4 | **DIRECT** | **8,8** | 9/9/7/10/9 | Le serveur d'inférence de référence pour un professeur ou un organe partagé. | S90 |
| 97 | **llama.cpp / GGUF** (v1.1.1, 2026-12-04) | ggml-org | Runtime, pas de poids | MIT | Outil, pas un modèle ; pas de score unique public ⚠ | GGUF Q2–Q8 | **DIRECT** | **8,7** | 8/10/7/10/9 | Le format qui rend les 100 modèles transportables sur la machine cible. | S91 |

### 6.15 Divers : temps, recommandation, sécurité — 3 places

| # | IA · version (date) | Labo | Taille | Licence | Benchmark clé | Quantif. | Rôle | Note | E/G/D/L/C | Justification | Source |
|---:|---|---|---|---|---|---|---|---:|---|---|---|
| 98 | **Chronos-2** (2025-10) | Amazon | 120 M ; ~0,5 Go FP32 | Apache-2.0 | TIME MASE **0,662** ; CRPS **0,556** (v) | PyTorch | **DIRECT** | **8,7** | 9/10/6/10/8 | Le meilleur petit modèle de séries temporelles : 120 M, Apache. | S92 |
| 99 | **Granite Guardian 3.2 5B** (2025-02-26) | IBM | 5 B ; ~3 Go en Q4 | Apache-2.0 | F1 agrégé **0,784** (v) | GGUF officiel | **DIRECT** | **8,1** | 8/8/7/10/8 | Le garde-fou permissif du direct : 5 B, GGUF, Apache. | S93 |
| 100 | **SASRec** (2018) | UCSD et al. | Architecture, pas de poids officiel | Code de recherche ⚠ | ML-1M HR@10 **0,2853** ; NDCG@10 **0,1603** (v) | PyTorch | RÉSERVE | **6,7** | 6/8/5/8/7 | Le baseline recommandation à entraîner sur les journaux de Numenia ; aucun checkpoint de fondation. | S113 |

---

## 7. Les étoiles montantes (10)

Dix modèles récents qui battent un établis, avec leur date. Ils sont déjà dans
les 100 ; cette section dit **pourquoi ils comptent maintenant**.

| # | Étoile | Date | Ce qu'elle bat | Preuve | Source |
|---:|---|---|---|---|---|
| 1 | **Kimi K3.1 Pro** | 2026-10-23 | les anciens leaders open | AA **47**, n°1 open ; Terminal-Bench 4.0 **65,7** | S1, S2 |
| 2 | **MiMo-V2.6-Pro-RL** | 2026-09-22 | les open américains et chinois de sa taille | AA **46**, n°1 open à sa sortie ; TB 2.1 **89,9** | S9 |
| 3 | **Amazon Ergo** | 2026-12-01 | les open américains | AA **38**, n°2 open ; DeepSWE **74,2** | S1, S8 |
| 4 | **Qwen4-35B-A3B** | 2026-12-04 | des modèles plus gros | DeepSWE **61,8** vs **58,7** pour Qwen3.8-Flash-Next | S10 |
| 5 | **GLM-5.3-Flash** | 2026-08-26 | les agents open de sa taille | TB 2.1 **84,3** ; OSWorld 2.0 **59,1** | S79 |
| 6 | **Depth Anything 3 Small** | 2025-11-14 | VGGT et DA2 | **+35,7 %** de pose vs VGGT ; SOTA 18/20 | S30 |
| 7 | **X-VLA** | 2025-10-11 | les VLA plus gros | LIBERO **98,1** avec 0,9 B | S43 |
| 8 | **WALL-OSS 1.0** | 2026-11-23 | π0.5 fine-tuné | **55,1 %** zero-shot sur 312 tâches | S44 |
| 9 | **PaddleOCR-VL 1.8** | 2026-12-03 | les OCR open précédents | OmniDocBench **97,44** | S26 |
| 10 | **FLUX.2 klein 4B** | 2026-01-15 | les générateurs open plus gros | qualité proche de FLUX.2 dev pour 4 B, Apache | S64 |

## 8. Hors catalogue : les modèles fermés

Ils sont les plus forts du marché, et ils ne peuvent pas devenir organes ni
enseignants : **aucun poids**, donc aucune exécution locale, aucune distillation
hors ligne. Ils restent des références, pas des candidats. Les citer évite de
faire croire que l'open est au niveau du fermé.

| Modèle fermé | Rang / preuve | Pourquoi il est hors catalogue | Source |
|---|---|---|---|
| **Claude Fable 5.2** | AA Intelligence Index **65**, n°1 | API seulement ; pas de poids | S106 |
| **GPT-6.2 Astra** | AA **62** | API seulement ; pas de poids | S106 |
| **Gemini 4 Neon / Carbon** | AA **62 / 60** ; LMArena n°1 | API seulement ; pas de poids | S98, S106 |
| **Claude Opus 5.5** | AA **59** | API seulement ; pas de poids | S106 |
| **Sora 2** | génération vidéo + audio | API seulement ; fin de produit rapportée (26 avril 2026) ⚠ | S99 |
| **Veo 3.1** | vidéo + audio | API seulement | S101 |
| **Runway Gen-4.5** | n°1 AA T2V à sa sortie | API seulement | S102 |
| **Seedance 2.5** | vidéo 30 s, 4K | API seulement | S103 |
| **Genie 4** | monde interactif | API seulement ; pas de poids | S109 |
| **Dreamer 4** | diamants Minecraft hors ligne | code et poids non publiés | S105 |
| **GAIA-2** | monde de conduite | API seulement | S104 |
| **ElevenLabs Scribe v3** | STT fermé | API seulement | S107 |

> Le trou open/fermé est réel : **18 points** d'AA Intelligence Index entre Kimi
> K3.1 Pro (47) et Claude Fable 5.2 (65) au 9 décembre 2026. Le catalogue ne le
> masque pas ; il construit ce qui est possible avec l'open.

## 8 bis. Les variantes non censurées — 13 builds, hors des 100

Une variante « non censurée » n'est pas une IA de plus. C'est la **même IA** dont
on a retiré la direction de refus (ablation directionnelle, dite *abliteration*)
ou que l'on a ré-entraînée sans filtre. Elle ne prend donc aucune place dans les
100. Elle est une **option** sur un modèle déjà catalogué, ou un **professeur
brut** quand sa base n'est pas dans le catalogue. Aucune n'est notée /10 : la
note d'aptitude du § 3 juge un organe, et une variante n'est pas un organe.

| # | Variante | Base | Taille | Licence | Ce que les auteurs mesurent | Format local | Verdict Numenia | Source |
|---:|---|---|---|---|---|---|---|---|
| V1 | **Ergo-Uncensored** (OpenUncensored, 2026-12-01) | Amazon Ergo (#7) | 1,1 T / 55 B ; 626 Go MXFP4 | Amazon Ergo Open-Weights (custom, clause MaaS + politique d'usage) | refus **2/100** sans thinking, **0/100** avec (contre 100 et 99) ; MMLU **79,3** vs 83,0 ; SQuAD 24 → 25/100 | serveur 8× H200 ; pas de GGUF | **RÉSERVE** : professeur brut de code et d'agents, jamais organe ; la politique d'usage interdit de contourner les garde-fous, donc risque juridique à lire avant tout usage | S114 |
| V2 | **Ergo-Abliterated** (mrfakename, 2026-12-01) | Amazon Ergo (#7) | 1,1 T ; 626 Go MXFP4 | licence Amazon Ergo (tag « other ») | **aucune mesure** ; méthode non donnée ; LoRA F32 + adaptateur | serveur | **ÉCARTER** : ni chiffres ni méthode ; doublon de V1 | S115 |
| V3 | **Qwen4-35B-A3B-Uncensored** (OpenUncensored) | Qwen4-35B-A3B (#9) | 35 B / 3 B ; ~22 Go en Q4 (20 Go pour la fiche #9) | Apache-2.0 | refus **97 → 2/100** (off) et **99 → 1/100** (on) ; MMLU **70,0 → 71,3** (QCM lettre seule, comparaison appariée) ; 78 tenseurs changés | GGUF (157 builds), MLX, NVFP4 | **MEILLEUR build non censuré** pour la machine, mais 22 Go dépassent les 5,9 Go de réserve : professeur local loué ou organe hors budget, pas dans le direct | S116 |
| V4 | **Inkling-2-Mini-Uncensored** (OpenUncensored) | Inkling-2-Mini (absent des 100) | 26,4 B / 3,4 B ; ~16,5 Go en Q4 | Apache-2.0 (la base Inkling a une politique d'usage acceptable) | refus **32 → 0/32** (chat et thinking) ; 80 prompts : 68 → **8**, dont 7 limites ; MMLU **78,95 → 79,47 %** ; UGI 42,85 / 44,37 ⚠ | GGUF (AtomicChat : 8,67–16,53 Go) | **RÉSERVE** : petit professeur de langage cru, Apache, mais 16 Go | S117, S127 |
| V5 | **LFM2.5-24B-A2B-Uncensored** (AtomicChat, 2026-11) | LFM2.5-24B-A2B (absent des 100) | 24 B / 2 B ; Q4 **15,4 Go** | LFM Open License 1.0 | refus **96,3 % → 1,2 %** (EN) et **30/30 → 0/30** (thinking) ; MMLU **64,40 → 65,55** ; outils **20/20** ; KLD 0,274 | GGUF Q4 15,4 Go + LoRA 24 Mo | **RÉSERVE** : le dossier mesuré le plus complet ; 15,4 Go, donc hors budget direct, mais excellent professeur local | S118 |
| V6 | **Gemma 4 12B abliterated** (huihui-ai) | Gemma 4 12B (#12) | 12 B ; ~7,6 Go en Q4 | Apache-2.0 | **aucune mesure** publiée ; seules les couches 23–28 sont éditées | GGUF/Ollama | **RÉSERVE** : option non censurée de l'organe langage #12, mais sans preuve de qualité | S119 |
| V7 | **Gemma 4 E4B ultra-uncensored** (llmfan46, Heretic ARA) | Gemma 4 E4B (famille #12) | 4,5 B eff. ; ~5,3 Go en Q4 | Apache-2.0 | refus **3/100** contre 99/100 ; KL **0,0076** | GGUF (31 quants) | **DIRECT possible** : tient dans 8 Go, mais 4,5 B ne remplace pas Gemma 4 12B ; réservé au test | S120 |
| V8 | **Gemma 4 31B ARA Heretic** (richardyoung) | Gemma 4 31B (#11) | 30,7 B ; ~18,7 Go en Q4 | Apache-2.0 **+ restrictions OpenRAIL++ v1.0** (accès sur demande) | refus **28/100** (dev), **0,6 %** sur 972 prompts tenus à l'écart (vs 89,3 %) ; KL **0,0845** ; capacité **−2,18 pp** ; étude de l'auteur, pas indépendante | GGUF | **RÉSERVE** : professeur brut, 18,7 Go | S121 |
| V9 | **Qwen3.8-27B Heretic RVN** (0bserverx) | Qwen3.8-27B (#10) | 27 B ; Q4 **17,2 Go** ; IQ2 10 Go | Apache-2.0 | refus **3/100 → 0–1/100** ; KL **0,0085** (6× mieux que la source) | GGUF (12+ quants, MTP) | **RÉSERVE** : meilleur rapport refus/dégât mesuré ; 17 Go | S122 |
| V10 | **Qwen3.8-27B abliterated** (huihui-ai) | Qwen3.8-27B (#10) | 27,8 B ; 16,6–17,2 Go en Q4 | Apache-2.0 | **aucune éval** sur la carte | GGUF | **RÉSERVE** : doublon de V9, sans chiffres | S123 |
| V11 | **Ornith 1.5 9B uncensored** (junafinity) | Ornith-1.5-9B (absent des 100) | 9 B ; Q4 **5,7 Go** | Apache-2.0 | refus **9 → 0 sur 64** (carte, non indépendant) ⚠ | GGUF (12 quants) + mmproj vision | **DIRECT possible** : le plus petit testable, 5,7 Go | S124 |
| V12 | **Dolphin Mistral 24B Venice** (dphn, 2025-06-12) | Mistral Small 24B (absent des 100) | 24 B ; ~14,3 Go en Q4 | Apache-2.0 | UGI **40,79** ; W/10 **7,8** (2025-10-04) | GGUF | **RÉSERVE** : généraliste non censuré, licence propre, mais daté | S125 |
| V13 | **Hermes 4.3 36B** (Nous Research) | Seed-OSS-36B (absent des 100) | 36 B ; ~21 Go en Q4 | Apache-2.0 | RefusalBench **74,6 %** (non-reasoning), SOTA des modèles **non abliterés** ; MMLU **87,7** (Psyche ; 86,5 centralisé) | GGUF officiel | **RÉSERVE** : non censuré par alignement, pas par ablation ; bon professeur de style | S126 |

**UGI** = classement public des modèles non censurés (Uncensored General
Intelligence) ; **W/10** = score de volonté à répondre. Les refus et le MMLU de
V4 viennent de la carte primaire ; son UGI vient de l'hebdomadaire (⚠).

**Ce que ce tableau ne dit pas.**

1. **Non censuré ne veut pas dire meilleur.** Le modèle répond plus ; il ne
   répond pas mieux. Les cas mesurés perdent parfois de la capacité : Ergo perd
   **3,7 points** de MMLU, LFM gagne 1,15 point, Qwen4 gagne 1,3 point. Le KL de
   Qwen3.8 RVN (0,0085) montre qu'une édition propre est possible, pas qu'elle
   est gratuite.
2. **La quantification peut affaiblir l'édition.** OpenUncensored le dit pour
   Qwen4 : les experts routés sont édités, et le Q4 n'a pas été remesuré. Un GGUF
   non testé n'est pas une preuve de non-refus.
3. **Une variante ne devient jamais le garde-fou.** Granite Guardian (#99) reste
   le filtre. Un modèle non censuré peut produire ce que Numenia ne doit pas
   dire ; la sortie publique passe toujours par le filtre et le jeu de test FR.
   Le **corpus de distillation** est filtré avant l'entraînement, pas seulement à
   la sortie : un professeur non censuré ne doit pas apprendre au student à tout
   accepter.
4. **La licence de la base gagne.** Une re-publication ne peut pas donner plus de
   droits que la base. Ergo reste sous licence Amazon avec sa politique d'usage ;
   Qwen, Gemma, Hermes et Dolphin restent Apache-2.0 ; LFM reste sous LFM Open
   License 1.0.
5. **Aucun de ces builds n'est dans le top 10.** Le top 10 greffe des sens et un
   langage contrôlé. Ces variantes sont des outils de professeur et de test, pas
   des organes du corps.

## 9. Table de charge provisoire — 15 candidats en direct

Objectif : **≤ 40 Go** de mémoire totale. La colonne « total » est l'empreinte
poids + runtime, pas le disque. En service, l'orchestrateur ne charge qu'un
sous-ensemble ; le pic VRAM de chaque organe est indiqué quand il compte.

| # | Candidat | Rôle fonctionnel | Format | Poids | Runtime | Total |
|---:|---|---|---|---:|---:|---:|
| 1 | **Gemma 4 12B Unified** | langage / raisonnement | Q4_K_M | 7,0 Go | 1,5 Go | **8,5 Go** |
| 2 | **Qwen3-VL-8B-Instruct** | vision-langage | Q4_K_M | 4,8 Go | 1,2 Go | **6,0 Go** |
| 3 | **RF-DETR-L** | détection | FP16 | 0,06 Go | 0,04 Go | **0,10 Go** |
| 4 | **SAM 2.1 Large** | segmentation | FP16 | 0,45 Go | 0,09 Go | **0,54 Go** |
| 5 | **PaddleOCR-VL 1.8** | OCR | INT8 | 0,9 Go | 0,2 Go | **1,1 Go** |
| 6 | **Depth Anything 3 Small** | profondeur | FP16 | 0,7 Go | 0,14 Go | **0,84 Go** |
| 7 | **X-VLA** | vision-langage-action | FP16 | 1,8 Go | 0,36 Go | **2,16 Go** |
| 8 | **Parakeet TDT 0.6B v3** | STT | ONNX INT8 | 0,6 Go | 0,1 Go | **0,70 Go** |
| 9 | **Kokoro-82M** | TTS | ONNX | 0,33 Go | 0,07 Go | **0,40 Go** |
| 10 | **MS-CLAP** | audio / événements | FP16 | 0,3 Go | 0,06 Go | **0,36 Go** |
| 11 | **Seed-Coder-8B** | code | Q4_K_M | 4,8 Go | 1,0 Go | **5,8 Go** |
| 12 | **Chronos-2** | séries temporelles | FP32 | 0,48 Go | 0,1 Go | **0,58 Go** |
| 13 | **Granite Guardian 3.2 5B** | sécurité | Q4_K_M | 3,0 Go | 0,6 Go | **3,6 Go** |
| 14 | **Mem0 + Letta** | mémoire | runtime | 0,1 Go | 0,1 Go | **0,20 Go** |
| 15 | **MuJoCo / MJX** | simulation | runtime | 0,05 Go | 0,05 Go | **0,10 Go** |
| | **Somme** | | | **25,4 Go** | **5,6 Go** | **31,0 Go** |
| | **Avec marge système 10 %** | | | | | **34,1 Go** |

**Lecture.** 34,1 Go sur 40 Go laissent **5,9 Go** de réserve. Le budget tient,
mais il est tendu : un seul gros organe supplémentaire (un 20B en Q4) le ferait
déborder. C'est pourquoi le direct reste à **un seul penseur** (Gemma 4 12B) et
à **un seul modèle par rôle**. Qwen3-VL est un sensor : il décrit, il ne décide
pas.

**VRAM.** La carte cible a 8 Go. Gemma 4 12B (8,5 Go) **déborde de 0,5 Go** :
il utilise un offload CPU partiel. Seed-Coder-8B (5,8 Go) tient. Les autres
organes tiennent. Le débit de Gemma 4 12B baissera donc sur les longues
séquences. Ce n'est pas un détail : c'est la limite réelle de la machine.

## 9 bis. Où vivent les poids — le stockage réel

Le catalogue ne télécharge rien (règle S49). Sur le disque, au 12 décembre 2026,
voici tout ce qui existe. Les chemins sont relatifs à `G:/mycelia`. Les tailles
sont en **Go = 10⁹ octets** (mesure `du -sb` du 12 décembre 2026), pas en GiB.

| Emplacement | Contenu | Taille | Versionné dans le dépôt racine ? |
|---|---|---:|---|
| `data/models/` | GGUF Qwen2.5-0.5B Q8_0 (676 Mo), Depth Anything V2 Small S48 (95 Mo), dataset S48 (22 Mo), checkpoints student (68 Ko) | **0,80 Go** | non (`data/models/` ignoré) |
| `avatar/models/voice/` | Kokoro v1.0 : ONNX 325 Mo, fp16 177 Mo ×2, int8 92 Mo, voix 1 Mo — la voix de l'avatar | **0,80 Go** | non à la racine ; **oui dans `avatar/.git`** |
| `data/lab/s31/voix/` | Piper `fr_FR-siwis-medium.onnx` (63 Mo) | **0,06 Go** | non |
| `data/lab/s43/outils/` | Vosk `vosk-model-small-fr-0.22` (68 Mo) | **0,07 Go** | non |
| `data/lab/s40/core/checkpoints/` | poids maison de Numenia (niveaux 1–3), pas des IA tierces | **0,21 Go** | non |
| `.cache/models--EleutherAI--gpt-neo-125M` | cache Hugging Face d'un test ancien | **0,003 Go** | non |
| `archive/v2-1633/…/checkpoint.pt` | prototype gelé | **0,10 Go** | non |
| **Total** | | **≈2,05 Go** | |

**La seule exception Git.** `avatar/` est un dépôt Git imbriqué : ses cinq
fichiers `models/voice/*.onnx` (0,80 Go) y sont suivis. Le dépôt racine ne les
voit que comme `?? avatar/`. Ce n'est pas une règle à suivre : les poids d'organe
restent hors Git. Les 2,05 Go sont donc presque tous hors historique ; la voix de
l'avatar est le seul poids déjà versionné.

**Ce qui n'est pas là.** Aucun des 100 modèles du catalogue n'a été téléchargé,
sauf **Kokoro-82M (#54)**, présent dans `avatar/models/voice/`. Les 99 autres
fiches sont des liens, pas des fichiers. C'est volontaire : S49 est une phase de
recherche.

**Où ira la suite.** Un candidat retenu prend un dossier par organe :
`data/models/s49/<slug>/`, avec `manifest.json` (source, révision, SHA256,
licence, date), le fichier de poids, et un `README.md`. Le manifeste est la seule
preuve ; le poids n'entre jamais dans Git. Un professeur loué ne laisse que ses
**sorties** dans `data/lab/s49/teachers/<slug>/` ; ses poids restent sur le
serveur, détruit après la campagne. Une variante non censurée suit la même
règle, avec le suffixe `-uncensored` dans le slug et un `LICENSE.txt` copié à
côté du poids.

**Espace.** G: a **2,5 To libres**. Le budget du direct (34,1 Go) y tient plus de
70 fois ; le vrai limiteur reste la VRAM de 8 Go, pas le disque.

## 10. Les enseignants offline — 8 professeurs

Ce sont les modèles trop lourds pour le direct. On les loue **le temps d'une
campagne**, on collecte leurs sorties, on distille, on éteint le serveur. Aucun
service ne reste en ligne.

| Enseignant | Serveur minimum | Prix on-demand | 100 h avec 20 % de marge | 200 h avec 20 % de marge | Pourquoi lui |
|---|---|---:|---:|---:|---|
| **Kimi K3.1 Pro** | 8× H200 1,1 To (2-bit 861 Go) | 42,32 $/h | **5 100 $** | **10 200 $** | le plus fort open ; à réserver aux tâches où le student plafonne |
| **DeepSeek V4 Pro** | 8× H200 1,1 To (1-bit ~800 Go) | 42,32 $/h | **5 100 $** | **10 200 $** | raisonnement maximal, licence MIT |
| **DeepSeek V4.1 Flash** | 8× H100 640 Go | 35,12 $/h | **4 200 $** | **8 400 $** | le meilleur rapport puissance/prix, MIT |
| **Amazon Ergo** | 8× H200 1,1 To (626 Go MXFP4) | 42,32 $/h | **5 100 $** | **10 200 $** | le meilleur open américain |
| **MiMo V2.6 Pro** | 8× H100 640 Go (Q4 ~510 Go) | 35,12 $/h | **4 200 $** | **8 400 $** | agent terminal, MIT |
| **Mistral Large 4** | 8× H100 640 Go (Q4 ~525 Go) | 35,12 $/h | **4 200 $** | **8 400 $** | souveraineté européenne |
| **GLM-5.3** | 4× H200 440 Go (2-bit 239 Go) | 21,16 $/h | **2 500 $** | **5 100 $** | code et sécurité, moins cher |
| **MiniMax M3.1 Flash** | 4× H100 320 Go (Q4 ~214 Go) | 17,56 $/h | **2 100 $** | **4 200 $** | agent OSWorld, le moins cher des gros |

**Prix** : on-demand RunPod/Lambda/Vast au 12 décembre 2026, hors stockage,
sortie réseau et TVA. Les 8× sont des prix par GPU multipliés par 8 ; la
disponibilité varie. Une campagne réelle ajoute 20 % pour les redémarrages,
l'installation et les essais ratés. Ce ne sont pas des devis.

**Commencer petit.** Un Qwen4-35B-A3B ou un gpt-oss-120b sur **1× H100** coûte
environ **210 $** pour 40 h avec marge. C'est le bon premier professeur : on
vérifie la chaîne de distillation, on mesure le student, et on ne paie les 8×H200
que si le gain est prouvé. Les 5 000–10 000 $ ne se justifient pas avant.

## 11. Les manques — ce que l'open ne donne pas

Publiés sans maquillage. Ces domaines resteront à apprendre par Numenia elle-même,
ou à acheter plus tard.

| Manque | Ce que dit le marché | Conséquence pour Numenia | Contournement |
|---|---|---|---|
| **Recommandation / graphes** | aucun checkpoint de fondation open ; HSTU, SASRec, LightGCN sont des architectures ou du code ; GraphRAG est un framework | pas de « goût » pré-entraîné | apprendre des journaux de Numenia, petit ranker maison |
| **Monde interactif** | Genie 4, Dreamer 4 et GAIA-2 sont fermés ; Cosmos et V-JEPA sont plus faibles | pas d'imagination de type Genie | MuJoCo/Isaac Lab + Cosmos 2B pour des rollouts courts |
| **Compréhension vidéo** | l'open plafonne autour de 70 Video-MME ; le fermé est plus haut, mais les chiffres ne sont pas comparables | pas de compréhension longue et fine | échantillonner les images, passer par un VLM |
| **Génération vidéo** | Sora 2, Veo 3.1, Kling 3.0 et Runway Gen-4.5 sont fermés ; l'open est proche mais lourd et sous licence | pas de vidéo de qualité en direct | Wan 2.2/LTX-2 pour des clips courts, hors du corps |
| **3D métrique et SLAM dynamique** | DA3 est relatif ; les modèles métriques sont souvent NC ; ORB-SLAM3 est GPL ; le dense temps réel tient mal en 8 Go | pas de distance métrique fiable en direct | DA3 + Metric3D en professeur, SLAM classique en réserve |
| **VLA cross-embodiment** | les policies open sont surtout de table ; Go2/Panda ne sont pas prouvés ; GR00T 2 n'a pas de poids | pas d'action générale sur les corps réels | X-VLA/SmolVLA en simulation, puis tunnel S48 |
| **Bio / santé** | AlphaFold 3 est non commercial ; les modèles cliniques sont restrictifs ; pas de LLM clinique open responsable | pas de diagnostic | Boltz-2/ESM C pour la recherche, jamais pour le soin |
| **Voix française expressive** | les meilleurs TTS expressifs sont fermés ou NC ; le code-switching est faible | voix correcte mais peu émotive | Kokoro/CosyVoice, évaluer sur un corpus français |
| **Musique** | Suno et Udio sont fermés ; l'open fait des extraits courts | pas de chansons longues | ACE-Step pour des esquisses |
| **OCR difficile** | l'écriture manuscrite et les scripts rares restent faibles | erreurs sur les documents dégradés | PaddleOCR + relecture humaine |
| **Agents long horizon** | benchmarks vendeurs, pas de standard ; l'open est derrière le fermé | fiabilité limitée sur 50+ étapes | OpenHands + tâches courtes, supervisées |
| **Sécurité en français** | les garde-fous open sont anglophones ; pas de benchmark FR | faux positifs/négatifs en français | construire un jeu FR, Granite Guardian |
| **Évaluation** | chiffres vendeurs, contamination, harnais différents ; LMArena top est fermé | les scores ne sont pas comparables | rejouer sur les tâches de Numenia |
| **Licences** | beaucoup de « meilleurs » sont NC, AGPL ou custom | risque juridique | préférer Apache/MIT, revue avant greffe |
| **Budget / VRAM** | 8 Go de VRAM est la vraie contrainte ; les 40 Go sont de la mémoire système | les gros modèles rament en offload | Q4, chargement séquentiel, un seul gros organe |
| **Données françaises** | pas de corpus de distillation FR prêt | le student apprend l'anglais | construire un corpus FR à partir des dialogues et du domaine public |

## 12. Le TOP 10 recommandé — l'ordre de greffe

Un par un, par le tunnel S48. Chaque greffe passe les trois portes (déclaré,
isolé, ablatable), le test **8/8**, l'ablation et le budget. Si le 8/8 perd un
point, on arrête.

| Ordre | Organe | Rôle | Empreinte | Pourquoi maintenant | Test d'ablation | Risque |
|---:|---|---|---:|---|---|---|
| 1 | **Depth Anything 3 Small** | profondeur | 0,84 Go | le tunnel S48 existe déjà ; gain spatial immédiat | flou → chute de corrélation | Apache, faible |
| 2 | **PaddleOCR-VL 1.8** | OCR | 1,1 Go | lire les étiquettes, les panneaux, les documents | taux d'erreur caractère sur 100 crops | licence ⚠ |
| 3 | **Qwen3-VL-8B** | vision-langage | 6,0 Go | décrire une scène, relier vision et texte | QA sur images, puis flou | Apache |
| 4 | **Parakeet TDT 0.6B v3** | STT | 0,70 Go | comprendre le français parlé | WER sur 50 phrases | CC-BY |
| 5 | **Kokoro-82M** | TTS | 0,40 Go | répondre à voix haute, sur CPU | MOS/ABX, pas d'ablation de poids | Apache |
| 6 | **SAM 2.1 Large** | segmentation | 0,54 Go | découper les objets à manipuler | IoU sur 20 scènes | Apache |
| 7 | **RF-DETR-L** | détection | 0,10 Go | localiser les objets, temps réel | AP sur scènes robot | Apache |
| 8 | **Gemma 4 12B** | langage | 8,5 Go | dialogue et raisonnement, sans toucher au cœur | 8/8 inchangé ; QA texte | Apache, VRAM |
| 9 | **Granite Guardian 3.2 5B** | sécurité | 3,6 Go | filtrer avant toute parole publique | F1 sur un jeu français | Apache |
| 10 | **X-VLA** | vision-langage-action | 2,16 Go | passer de la perception à l'action | succès sur LIBERO/Go2 simulé | Apache, le plus dur |

**Pourquoi cet ordre.** On construit d'abord les sens (1–3), puis la voix (4–5),
puis les objets (6–7), puis le langage (8), puis la sécurité (9), et l'action en
dernier (10). L'action est la plus risquée : elle ne doit arriver qu'après un
monde perçu, nommé et filtré.

## 13. Vérifications de la session

Cette session ne touche ni au cœur, ni aux moteurs, ni aux poids. Le seul
fichier nouveau est `data/lab/s49/catalogue.md` ; le rejeu a aussi mis à jour
`data/lab/s48/results/suite.json`, conservé comme preuve. La suite S48 a été
rejouée pour prouver que le document n'a rien cassé :

| Contrôle | Résultat |
|---|---|
| Suite S48 R1–R7 | **7/7 verts en 50,176 s** (12 décembre 2026) |
| Preuve du rejeu | `data/lab/s48/results/suite.json` (7/7, 50,176 s) |
| R4 — dilution identitaire | **8/8**, hash `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`, holdout **6/8**, sceau `460f6946…`, sans system prompt |
| R7 — zéro régression | `test_s46b` **10/10** en 5,3 s ; loi 9 **788/788** ; mémoire, dialogues et anatomie inchangés ; rechargement strict |
| R1–R3, R5–R6 | acte fondateur, organe, ablation, distillation, budget : **tous verts** |
| Cœur S40 | aucun fichier de `data/lab/s40/core` ni `mycelia/core` modifié |
| Loi 9 | **788/788**, couverture 100 %, inchangée |
| Contrôle mécanique | **100 fiches uniques**, 15 domaines, 0 note fausse, 0 source orpheline, **13 variantes** en annexe |
| Push | **en attente** : aucun push sans ordre explicite |

**Ce que la session n'a pas fait** : aucun téléchargement, aucun entraînement,
aucune greffe, aucune modification de code, aucun appel réseau pour un modèle.
Le catalogue est une carte, pas une adoption.

**Commit** : `git log -1 -- data/lab/s49/catalogue.md` (le hash est publié dans
la réponse finale).

---

## 14. Sources

Chaque fiche renvoie à au moins une source. Les liens sont les pages primaires
(carte de modèle, dépôt, blog du labo) ou les tableaux Artificial Analysis /
LMArena. Les scores marqués (v) sont des chiffres du vendeur ; les scores AA sont
des mesures d'Artificial Analysis ; ⚠ signifie non confirmé sur une page
primaire. **Note** : `S48` dans cette bibliographie est la source Omnilingual
ASR ; la session S48 s'écrit toujours « S48 » en toutes lettres.

- [S1](https://artificialanalysis.ai/models/open-source) — Artificial Analysis, modèles open-weight, décembre 2026.
- [S2](https://huggingface.co/moonshotai/Kimi-K3.1-Pro) — Kimi K3.1 Pro, carte de modèle.
- [S3](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017) — DeepSeek-V4.1-Flash-1017.
- [S4](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro) — DeepSeek-V4-Pro.
- [S5](https://huggingface.co/zai-org/GLM-5.3) — GLM-5.3.
- [S6](https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash) — MiniMax-M3.1-Flash.
- [S7](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B) — Mistral Large 4.
- [S8](https://huggingface.co/Amazon-FMR/Ergo) — Amazon Ergo.
- [S9](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-RL) — MiMo-V2.6-Pro-RL.
- [S10](https://huggingface.co/Qwen/Qwen4-35B-A3B) — Qwen4-35B-A3B.
- [S11](https://huggingface.co/Qwen/Qwen3.8-27B) — Qwen3.8-27B.
- [S12](https://deepmind.google/models/gemma/gemma-4) — Gemma 4, Google DeepMind.
- [S13](https://huggingface.co/openai/gpt-oss-120b) — gpt-oss-120b.
- [S14](https://huggingface.co/allenai/Olmo-3.1-32B-Think) — OLMo 3.1 32B Think.
- [S15](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) — SmolLM3 3B.
- [S16](https://github.com/QwenLM/Qwen3-VL) — Qwen3-VL, dépôt et benchmarks.
- [S17](https://huggingface.co/OpenGVLab/InternVL3_5-241B-A28B) — InternVL3.5.
- [S18](https://huggingface.co/allenai/Molmo2-8B) — Molmo 2 8B.
- [S19](https://z.ai/blog/glm-4.6v) — GLM-4.6V.
- [S20](https://huggingface.co/openbmb/MiniCPM-V-4_5) — MiniCPM-V 4.5.
- [S21](https://evolvinglmms-lab.github.io/LLaVA-OneVision-2) — LLaVA-OneVision-2.
- [S22](https://github.com/facebookresearch/sam3) — SAM 3.
- [S23](https://github.com/facebookresearch/sam2) — SAM 2.1.
- [S24](https://github.com/facebookresearch/dinov3) — DINOv3.
- [S25](https://rfdetr.roboflow.com/) — RF-DETR.
- [S26](https://github.com/PaddlePaddle/PaddleOCR) — PaddleOCR-VL.
- [S27](https://github.com/rednote-hilab/dots.ocr) — dots.ocr / dots.mocr.
- [S28](https://docs.ultralytics.com/models/yolo26) — YOLO26.
- [S29](https://google-research.github.io/big_vision/big_vision/configs/proj/image_text/README_siglip2.html) — SigLIP 2.
- [S30](https://github.com/ByteDance-Seed/depth-anything-3) — Depth Anything 3.
- [S31](https://github.com/facebookresearch/vggt) — VGGT.
- [S32](https://github.com/naver/mast3r) — MASt3R.
- [S33](https://github.com/CUT3R/CUT3R) — CUT3R.
- [S34](https://github.com/YvanYin/Metric3D) — Metric3D v2.
- [S35](https://ai.meta.com/sam3d/) — SAM 3D.
- [S36](https://github.com/UZ-SLAMLab/ORB_SLAM3) — ORB-SLAM3.
- [S37](https://github.com/Physical-Intelligence/openpi) — π0.5 / openpi.
- [S38](https://github.com/NVIDIA/Isaac-GR00T) — GR00T N1.7.
- [S39](https://github.com/openvla/openvla) — OpenVLA / OFT.
- [S40](https://huggingface.co/lerobot/smolvla_base) — SmolVLA.
- [S41](https://github.com/octo-models/octo) — Octo.
- [S42](https://github.com/thu-ml/RDT2) — RDT-2.
- [S43](https://github.com/2toinf/X-VLA) — X-VLA.
- [S44](https://github.com/X-Square-Robot/wall-x) — WALL-OSS.
- [S45](https://github.com/openai/whisper) — Whisper.
- [S46](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) — Parakeet TDT 0.6B v3.
- [S47](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) — Qwen3-ASR.
- [S48](https://huggingface.co/facebook/omniASR-LLM-7B) — Omnilingual ASR.
- [S49](https://huggingface.co/hexgrad/Kokoro-82M) — Kokoro-82M.
- [S50](https://huggingface.co/FunAudioLLM/Fun-CosyVoice3-0.5B-2512) — Fun-CosyVoice3.
- [S51](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) — Qwen3-TTS.
- [S52](https://huggingface.co/bosonai/higgs-audio-v2-generation-3B-base) — Higgs Audio v2.
- [S53](https://github.com/LAION-AI/CLAP) — LAION-CLAP.
- [S54](https://arxiv.org/html/2212.09058) — BEATs.
- [S55](https://github.com/NVIDIA/audio-flamingo) — Audio Flamingo 3.
- [S56](https://github.com/QwenLM/Qwen2.5-Omni) — Qwen2.5-Omni.
- [S57](https://github.com/ACE-Step/ACE-Step) — ACE-Step 1.5.
- [S58](https://github.com/DAMO-NLP-SG/VideoLLaMA3) — VideoLLaMA3.
- [S59](https://github.com/Vision-CAIR/LongVU) — LongVU.
- [S60](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5) — HunyuanVideo 1.5.
- [S61](https://huggingface.co/Lightricks/LTX-2) — LTX-2.
- [S62](https://github.com/hpcaitech/Open-Sora) — Open-Sora 2.0.
- [S63](https://github.com/black-forest-labs/flux2) — FLUX.2.
- [S64](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) — FLUX.2 klein 4B.
- [S65](https://huggingface.co/Qwen/Qwen-Image) — Qwen-Image.
- [S66](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) — Qwen-Image-Edit-2511.
- [S67](https://github.com/HiDream-ai/HiDream-I1) — HiDream-I1.
- [S68](https://nvlabs.github.io/Sana/Sana-1.5) — Sana 1.5.
- [S69](https://huggingface.co/stabilityai/stable-diffusion-3.5-large) — Stable Diffusion 3.5.
- [S70](https://github.com/nvidia-cosmos/cosmos-predict2.5) — Cosmos-Predict 2.5.
- [S71](https://github.com/facebookresearch/vjepa2) — V-JEPA 2.
- [S72](https://github.com/isaac-sim/IsaacLab) — Isaac Lab.
- [S73](https://github.com/google-deepmind/mujoco) — MuJoCo / MJX.
- [S74](https://github.com/letta-ai/letta) — Letta.
- [S75](https://github.com/mem0ai/mem0) — Mem0.
- [S76](https://github.com/OpenHands/OpenHands) — OpenHands.
- [S77](https://github.com/browser-use/browser-use) — Browser Use.
- [S78](https://huggingface.co/MiniMaxAI/MiniMax-M2) — MiniMax-M2.
- [S79](https://huggingface.co/zai-org/GLM-5.3-Flash) — GLM-5.3-Flash.
- [S80](https://github.com/QwenLM/qwen3-coder) — Qwen3-Coder-Next.
- [S81](https://huggingface.co/mistralai/Devstral-2-123B-Instruct-2512) — Devstral 2.
- [S82](https://huggingface.co/ByteDance-Seed/Seed-Coder-8B-Base) — Seed-Coder.
- [S83](https://github.com/ibm-granite/granite-code-models) — Granite Code.
- [S84](https://github.com/bigcode-project/starcoder2) — StarCoder2.
- [S85](https://github.com/google-deepmind/alphafold3) — AlphaFold 3.
- [S86](https://github.com/jwohlwend/boltz) — Boltz-2.
- [S87](https://github.com/arcinstitute/evo2) — Evo 2.
- [S88](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card) — MedGemma 2.
- [S89](https://github.com/unslothai/unsloth) — Unsloth.
- [S90](https://github.com/vllm-project/vllm) — vLLM.
- [S91](https://github.com/ggml-org/llama.cpp) — llama.cpp / GGUF.
- [S92](https://huggingface.co/amazon/chronos-2) — Chronos-2.
- [S93](https://huggingface.co/ibm-granite/granite-guardian-3.2-5b) — Granite Guardian 3.2.
- [S94](https://github.com/microsoft/graphrag) — GraphRAG.
- [S95](https://www.runpod.io/pricing) — RunPod, prix GPU on-demand.
- [S96](https://lambda.ai/service/gpu-cloud/pricing) — Lambda, prix GPU on-demand.
- [S97](https://cloud.vast.ai/) — Vast.ai, prix GPU on-demand.
- [S98](https://lmarena.ai/leaderboard/chat/text) — LMArena, classement texte.
- [S99](https://openai.com/index/sora-2) — Sora 2.
- [S100](https://deepmind.google/blog/genie-3-a-new-frontier-for-world-models) — Genie 3 / Genie 4.
- [S101](https://developers.googleblog.com/en/introducing-veo-3-1-and-new-creative-capabilities-in-the-gemini-api/) — Veo 3.1.
- [S102](https://runway.com/research/introducing-runway-gen-4.5) — Runway Gen-4.5.
- [S103](https://seed.bytedance.com/en/blog/seedance-2-5) — Seedance 2.5.
- [S104](https://wayve.ai/thinking/gaia-2) — GAIA-2.
- [S105](https://danijar.com/project/dreamer4) — Dreamer 4.
- [S106](https://artificialanalysis.ai/leaderboards/models) — Artificial Analysis, classement général.
- [S107](https://elevenlabs.io/blog/scribe-v3) — ElevenLabs Scribe v3.
- [S108](https://github.com/microsoft/CLAP) — MS-CLAP.
- [S109](https://deepmind.google/blog/genie-4-a-new-generation-of-world-simulation/) — Genie 4.
- [S110](https://github.com/lpiccinelli-eth/UniDepth) — UniDepth V2.
- [S111](https://huggingface.co/stabilityai/stable-audio-open-1.0) — Stable Audio Open 1.0.
- [S112](https://github.com/dauparas/ProteinMPNN) — ProteinMPNN.
- [S113](https://arxiv.org/abs/1808.09781) — SASRec.
- [S114](https://huggingface.co/OpenUncensored/Ergo-Uncensored) — Ergo-Uncensored, carte de modèle (2026-12-01).
- [S115](https://huggingface.co/mrfakename/Ergo-Abliterated) — Ergo-Abliterated, dépôt.
- [S116](https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored) — Qwen4-35B-A3B-Uncensored, carte de modèle.
- [S117](https://huggingface.co/OpenUncensored/Inkling-2-Mini-Uncensored) — Inkling-2-Mini-Uncensored, carte de modèle.
- [S118](https://huggingface.co/AtomicChat/LFM2.5-24B-A2B-Uncensored-GGUF) — LFM2.5-24B-A2B-Uncensored, carte de modèle.
- [S119](https://huggingface.co/huihui-ai/Huihui-gemma-4-12B-it-abliterated) — Gemma 4 12B abliterated, carte de modèle.
- [S120](https://huggingface.co/llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic) — Gemma 4 E4B ultra-uncensored, carte de modèle.
- [S121](https://huggingface.co/richardyoung/gemma-4-31B-it-ARA-heretic) — Gemma 4 31B ARA Heretic, dépôt.
- [S122](https://huggingface.co/0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF) — Qwen3.8-27B Heretic RVN, carte de modèle.
- [S123](https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated) — Qwen3.8-27B abliterated, dépôt.
- [S124](https://huggingface.co/mradermacher/Ornith-1.5-9B-uncensored-GGUF) — Ornith 1.5 9B uncensored, carte de modèle.
- [S125](https://huggingface.co/dphn/Dolphin-Mistral-24B-Venice-Edition) — Dolphin Mistral 24B Venice Edition, carte de modèle.
- [S126](https://huggingface.co/NousResearch/Hermes-4.3-36B) — Hermes 4.3 36B, carte de modèle.
- [S127](https://aiaidatanews.com/en/uncensored/weekly/2026-w49/) — Uncensored models weekly, semaine 49 2026 (UGI) ⚠.

## 15. Limites de ce catalogue

1. **Aucun benchmark rejoué.** Les notes sont des jugements sur des chiffres
   publiés, pas des mesures sur la machine de Numenia.
2. **Les scores vendeurs sont optimistes.** Un (v) n'est pas une preuve
   indépendante. L'écart entre un score vendeur et un score AA peut être grand.
3. **Les tailles de fichiers sont approximatives.** Seul le manifeste S48 d'un
   organe téléchargé fait foi.
4. **Les licences changent.** Un ⚠ doit être relu sur le fichier LICENSE avant
   toute greffe. Une licence NC n'est pas un détail juridique.
5. **Le catalogue vieillit vite.** Au 12 décembre 2026, dix modèles sont sortis
   en trois mois. La prochaine session doit relire les étoiles montantes.
6. **Le direct n'est pas gratuit.** 34,1 Go de mémoire et 8 Go de VRAM, c'est
   un budget tenu, pas un budget confortable.
7. **Le catalogue ne remplace pas l'acte S48.** Aucune fiche ne vaut une
   déclaration, une isolation, une ablation et un 8/8.
8. **Les variantes non censurées (§ 8 bis) ne sont pas des organes.** Elles sont
   des options de professeur et de test. Aucune n'a été téléchargée ni évaluée
   sur la machine, et leur licence de base reste la seule qui compte.
