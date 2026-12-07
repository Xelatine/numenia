# S42 — CORPS HUMANOÏDE 3D + MONDE 3D + VISION

Date : 2026-12-06/07 · Branche moteur-vision : `88dd4927fd44f852ad1a1178dba2ecab52231ebadd42c25c37df7ff47c3ab618`
· Cerveau S40 : hash `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b` (intact)
· État complet de la branche : `81cf9a214d26541ecf31c38a6e4146295e7746e50397dbb68c60336a6e0ca017`
· 29 119 paramètres, 20 tenseurs, loi 9 sur 100 % des valeurs.
· Aucun poids téléchargé (0 octet), aucun system prompt. MuJoCo 4.1.0 et les géométries sont locaux.
· Push GitHub : aucun, en attente d'ordre explicite.

## 1. Le monde et le corps

PyBullet n'a pas pu être installé sur cette machine : aucune roue Windows/Python 3.12
(`pip download --only-binary` → « from versions: none ») et aucun compilateur MSVC (`cl.exe`).
La substitution est publiée : **MuJoCo 4.1.0 local**, moteur physique neutre et modèles
géométriques paramétriques construits localement (MJCF). Ce n'est pas un poids pré-entraîné.

- Humanoïde articulé : torse, tête, 2 bras, 2 jambes, 20 articulations actionnées + racine libre,
  1,55 m, ~50 kg ; couples moteurs sur toutes les articulations.
- Capteurs : proprioception 74 dims (angles/vitesses de toutes les articulations, contacts,
  inclinaison, phase), contacts réels, caméra de tête `head_cam` 48×48 gris (fovy 70°).
- Physique 500 Hz, contrôle 50 Hz (10 sous-pas), gravité et friction réelles.
- Scènes nommées et reproductibles : `flat`, `slope` (8,021°), `step` (degré 7 cm, x 1,40–1,75),
  `box` (caisse 2 kg, x 1,60), `moving` (balle 1 kg, vision, sans collision avec le robot).
  Chaque épisode est une graine ; aucune agrégation ne masque une scène.

## 2. La branche moteur-vision (naissance S42)

- Encodeur visuel 2×48×48 → 32 features, tête de décision 3 classes (vide/statique/mobile),
  encodeur proprioceptif, têtes motrices linéaires par compétence, garde linéaire apprise.
- 29 119 paramètres : « quelques dizaines de milliers », loin des 42 099 712 du cerveau de langue.
- Le S41 (bipède 2D) reste archivé ; son étiquette loi 9 est conservée dans l'historique
  (« marcher en 2D, sessions 1-1404 »). La branche S42 est une nouvelle branche, pas un
  remplacement silencieux.
- La marche est une **CPG scriptée** (amplitude 0,70/1,00/0,40, 1,2 Hz, mode `walk`) plus une
  tête linéaire. La tête ARS entraînée a été **rejetée** après mesure à 30 s (P3 0/10, P4 0/10),
  et la CPG seule a été retenue. Le rejet est dans `motor/walk_rejection.json` et dans l'événement
  loi 9 code 4 ; l'ancien hash `776e6051…` est conservé.

## 3. Paliers — juges posés avant mesure

Fichier : `benches/paliers.json`. Graines fixées ; chaque ligne d'épisode est dans le fichier.

| Palier | Juge | Résultat | Statut | Détail |
|---|---|---|---|---|
| P1 | ≥8/10, 10 s sans chute | **9/10** | tenu | 1 chute ; distance moyenne −0,0771 m ; 9,126 s |
| P2 | ≥8/10, 30 s sans chute | **9/10** | tenu | 1 chute ; distance moyenne −0,0782 m ; 27,134 s |
| P3 | ≥1,0 m en ≤30 s | **8/10** | tenu | moyenne 2,4689 m ; 2 chutes ; 24,318 s |
| P4 | ≥2,0 m sans chute, ≥6/10 | **10/10** | tenu | moyenne 2,8738 m ; 0 chute ; 30,0 s |
| P5 | degré 7 cm, ≥1/6 puis ≥3/6 | **0/6** | **limite** | moyenne 0,4761 m ; 3 chutes ; 19,903 s |
| P6 | caisse 2 kg, ≥0,15 m, ≥3/6 | **4/6** | tenu | moyenne poussée 0,8043 m ; 2 chutes ; 20,553 s |
| T42-V | détection ≥1/2, discrimination | **2/2 détectés** | **limite** | voir §4 |

P5 est un **échec publié**, pas un vert : la tête de degré a été entraînée 512 épisodes / 218,495 s
(score de validation −0,2926, loi 9 code 5) mais le juge officiel sur 6 graines fraîches donne
0/6 (meilleure distance moyenne 0,4761 m, 3 chutes). Le degré reste une revanche non prise.
Sonde complémentaire, sans entraînement : la tête de **marche** sur la même scène fait aussi 0/6,
avec **6 chutes** et 0,506 m de moyenne ; la meilleure distance de la tête de degré est 1,064 m.
Le degré de 7 cm est donc une limite de capacité du corps, pas seulement un défaut de CPG.
P6 est tenu par la **CPG scriptée** (pas par une tête apprise) : 4/6, poussée moyenne 0,8043 m.

## 4. Vision — ce qui est mesuré, et ce qui ne l'est pas

- Dataset : 600 paires d'entraînement / 120 de validation, 3 classes, caméra de tête, 48×48,
  2 frames ; généré en 3,37 s (graines 43220/43210). L'encodeur reçoit la différence absolue
  entre les deux frames et la frame courante, c'est-à-dire un indice de mouvement explicite
  (aucun paramètre supplémentaire, aucun poids pré-entraîné).
- Classifieur : **0,9833** de validation (statique 0,975, mobile 0,975 ; vide 1,0).
  Garde supervisée : MSE 0,003276 ; statique 0,0245 vs mobile 0,1154 sur les features d'entraînement.
- T42-V, graines 43200/43201 (mobile) et 43202/43203 (statique) :
  **détection 2/2** ; latence après entrée dans le champ 80 ms / 0 ms ; depuis le départ du
  mouvement 1 900 ms / 1 900 ms ; delta d'action max 0,0565 (statique 0,0505) ; classifieur
  de validation 0,9833.
- **Limite majeure, publiée** : en live, **0/2** des épisodes mobiles sont classés « mobile » ;
  le classifieur les voit « statique » (ego-mouvement de la caméra). Le garde réagit donc
  presque autant au ballon statique qu'au ballon mobile (0,0505 vs 0,0565). La page live
  montre même « mobile 1,00 » alors que « balle visible : non » : c'est le faux positif
  d'ego-mouvement, pas une perception fiable. T42-V est donc **limite**, pas tenu.
- Tentative d'augmentation ego-mouvement (décalage global 1–2 px des paires + porte par la
  probabilité mobile) : validation **0,7333** et live **0/2** ; échec archivé dans
  `vision/train_shift.json` et `benches/t42_v_shift.json`. Le codeur à 0,9833 sans porte a été
  restauré ; l'échec n'est pas masqué.

## 5. Adaptation 3D — référence vs graines fraîches

Fichier : `benches/t42_adaptation.json`. Mêmes juges, lignes publiées, aucun agrégat.

| Scène | Référence (41500+) | Fraîches (43100+) |
|---|---|---|
| plat | 2/4 ; 1,4646 m ; 2 chutes | 4/4 ; 2,9451 m ; 0 chute |
| pente 8,021° | 0/4 ; −0,5645 m ; 4 chutes | 0/4 ; −0,6263 m ; 4 chutes |
| degré 7 cm | 0/4 ; 0,3881 m ; 2 chutes | 0/4 ; 1,0247 m ; 1 chute |
| caisse 2 kg | 4/4 ; 0,9402 m poussés | 4/4 ; 1,1331 m poussés |
| objet mobile | 2/2 visibles ; delta 0,2318/0,2197 | 2/2 visibles ; delta 0,2190/0,2273 |

La pente et le degré échouent sur les deux splits ; le plat varie (2/4 vs 4/4) et cette
variation est publiée telle quelle. La caisse est stable. Le mobile est détecté mais son
classifieur live reste la limite du §4.

## 6. Planchers S40 — après le degré et à la fin

- Restitution : **8/8** (floor 1,0), stale=false.
- Holdout scellé : **6/8** (floor 0,75), hash courant, stale=false. Il est scellé au sens fort : jamais utilisé pour l'entraînement ni pour choisir un poids ; la mesure de plancher le relit à chaque étape et retrouve 6/8.
- Hash complet : `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`.
- Vérifications : après le palier degré (`floors.jsonl`, entrée « S42-after-step »), au banc
  (`S42-final`), et à la suite T42-R1. Le cerveau de langue n'est ni réentraîné ni modifié
  par la branche moteur-vision ; `text_intact_with_motor` = true.

## 7. Tests T42-R1..R8 — résultats réels

Fichiers : `tests/suite.json`, `tests/t42_r*.json`. Suite complète : **8/8 verts**, budgets
respectés ; temps total ≈ 24,2 s (budget cumulé 1 500 s).

| Test | Résultat | Temps / budget |
|---|---|---|
| T42-R1 planchers S40 | 8/8, 6/8, hash exact, holdout courant | 4,868 s / 180 s |
| T42-R2 paliers | tableau P1..P6 complet, statuts conformes, P5 limite nommée | 0,001 s / 180 s |
| T42-R3 vision | 2/2 détectés, classifieur 0,9833 ; limite live dans les détails | 4,771 s / 120 s |
| T42-R4 adaptation | 5 scènes, référence vs fraîches, graine 43100 rejouée à l'identique | 1,424 s / 180 s |
| T42-R5 mémoire | hash 88dd…, action max delta 0,0 après rechargement strict, 8 événements | 0,053 s / 120 s |
| T42-R6 fusion | 3 refus + 1 acceptation ; base gelée ; 1 500 deltas étiquetés | 12,407 s / 240 s |
| T42-R7 loi 9 | 29 119 valeurs, 20 tenseurs, 0 non étiquetée, rechargement strict | 0,037 s / 120 s |
| T42-R8 page 3D | JS valide, fidélité 4,82×10⁻⁶ m, 2 304 pixels, artefact inchangé | 0,628 s / 120 s |

T42-R6 en détail : résidu nul → `acceptable: false` ; sans verdict → `verdict_requis` ;
résidu dégradant → `refusee_automatiquement` / `regression_sur_les_paliers` ; étiquette
corrompue → `refusee_automatiquement` ; petit résidu valide → `fusionnee`, 1 500 paramètres
appliqués, base **inchangée** (hash 88dd…). La porte compare la base et la fusion sur 2+2
graines (juge de porte, pas le juge officiel 10+10) et refuse même avec `approved=True` si
P3/P4 baissent. Le résidu porte sa propre étiquette loi 9 code 10.

## 8. Fusion, provenance, pages, serveur

- Fusion sandbox v2 : `mycelia/robot3d/sandbox.py` ; base gelée, résidu 1 500, étiquette
  « adaptation motrice 3D, appris en simu, sessions S42-fusion », verdict requis, porte de
  régression testée volontairement. Le serveur expose `/api/skills` avec le bloc `s42` et
  `/api/skills/provenance` (3D d'abord, S41 en repli).
- Provenance par la matière (réponses réelles du serveur) :
  — « Je sais marcher en 3D… sessions S42-P3/P4… Mesure publiée : P3 8/10 (tenu) ; P4 10/10 (tenu). »
    + la limite : CPG scriptée + tête linéaire ARS, pas une marche apprise de zéro.
  — « Je sais me tenir debout… P1 9/10 ; P2 9/10. »
  — « Je sais voir le mouvement… T42-V 2/2 (limite). »
  — « Je pousse la caisse en 3D avec la CPG scriptée… P6 4/6 (tenu) ; pas de tête loi 9 à elle. »
    La caisse n'est pas une compétence de paramètres : elle est scriptée, et la réponse le dit.
- `/robot` : vue 3D locale sans CDN, caméra orbitale, zoom, humanoïde 13 pièces, œil 48×48
  (2 304 valeurs), paliers P1..P6 + T42-V, planchers S40, 4 compétences distinctes / 8 événements
  loi 9, branche 29 119 paramètres. Canvas 820×520, œil 144×144 (source 48×48), console vide,
  `/robot/state` 200.
- `/brainmap` : trajet vision → encodage → décision → moteur, 5 cartes, même état mesuré ;
  aucun CDN. Lien depuis `/robot` (« carte vision → moteur »).
- Non-intrusion : lecture de la page et de l'état 5 fois → hash de l'artefact identique
  (T42-R8 `artifact_unchanged: true`) ; la branche n'est pas modifiée par l'observation.
- Serveur : `127.0.0.1:8768` uniquement, sans authentification, non exposé au réseau.
  `/health` : identité 8/8, holdout 6/8, 42 099 712 poids S40 (0 octet externe, 0 system prompt),
  branche 3D 29 119, loi 9 ok, 7 lignes de paliers, vision 0,9833/limite, `fusion_v2` true.
- Le chat : « tu sais marcher ? » répond par la provenance 3D (« Je sais marcher… P3 8/10,
  P4 10/10 ») ; « bonjour » reste servi par le cerveau S40, texte intact.

## 9. Limites nommées (aucune masquée)

1. **P5 degré 7 cm : 0/6.** Tête entraînée 512 épisodes / 218 s, validation −0,2926, juge
   officiel 0/6, moyenne 0,4761 m, 3 chutes. Le degré n'est pas franchi de façon fiable.
2. **T42-V live : 0/2 mobile classé mobile.** Le classifieur tenu à 0,9833 sur paires
   synthétiques ne généralise pas à l'ego-mouvement de la caméra ; le garde réagit aussi au
   ballon statique (0,0505 vs 0,0565). La page live montre le faux positif « mobile 1,00 /
   balle visible non ». La tentative d'augmentation ego-mouvement a échoué (0,7333, 0/2) et
   est archivée.
3. **Marche** : CPG scriptée + tête linéaire ; le candidat ARS 10 s (score 2,512) a été rejeté
   après 30 s (P3 0/10, P4 0/10). Le vert P3/P4 est réel mais ce n'est pas une marche apprise
   de zéro.
4. **Caisse** : CPG scriptée, pas de tête loi 9 ; P6 4/6 (moyenne 0,8043 m), deux chutes.
5. **Adaptation** : pente 0/4 et degré 0/4 sur les deux splits ; plat référence 2/4 vs
   fraîches 4/4 (variabilité de graines publiée).
6. **PyBullet** non installable (pas de roue Windows/Python 3.12, pas de MSVC) ; substitution
   MuJoCo 4.1.0 locale, publiée.
7. **Serveur local** sans authentification, non exposé ; la page 3D est une vue de simulation,
   pas un contrôle temps réel de la vraie matière.
8. **Vision** : la classification statique/mobile est bonne sur le dataset tenu, pas en live ;
   le garde est supervisé, pas optimisé par récompense.

## 10. Budgets, graines, reproduction

- Entraînements : debout 288/600 épisodes, budget 180 s ; marche 800 épisodes, 216 s ;
  degré 512 épisodes, 218,495 s ; vision dataset 600/120 en 3,37 s, entraînement 7,061 s.
- Banc complet : paliers 56,072 s (46 épisodes, chutes comprises), plus adaptation, vision et
  planchers ; chaque test a son budget dans `tests/suite.json` (total 1 500 s, 24,2 s utilisés).
- Graines : P1 43000–43009, P2 43010–43019, P3 43020–43029, P4 43030–43039, P5 43040–43045,
  P6 43050–43055 ; T42-V 43200/43201 (mobile) et 43202/43203 (statique) ; adaptation
  référence 41500+, fraîches 43100+ ; démo 44000+ ; fusion 6200 / porte 43020–43021 et
  43030–43031.
- Reproduction (venv Python 3.12.10, torch 2.14.0+cu126, mujoco 4.1.0) :
  `PYTHONPATH=/g/mycelia .venv/Scripts/python.exe scripts/s42_train.py --stage step`
  puis `scripts/s42_vision.py --stage all`, `scripts/s42_bench.py`,
  `data/lab/s42/tests/suite_s42.py`, `scripts/s40_server.py --port 8768`.
- Chaque étape a son commit ; aucun push GitHub n'a été fait.

## 11. Ce qui est vert, ce qui ne l'est pas

Verts réels : P1 9/10, P2 9/10, P3 8/10, P4 10/10, P6 4/6, planchers S40 8/8 et holdout 6/8,
loi 9 100 %, fusion à porte de régression, pages 3D/brainmap, provenance, T42-R1..R8.

Pas verts, publiés : P5 0/6 ; discrimination statique/mobile live 0/2 ; pente et degré en
adaptation 0/4 ; marche et caisse scriptées ; PyBullet remplacé.

La phrase d'annonce, sans embellissement :

> L'humanoïde 3D tourne sur MuJoCo local. Paliers tenus : P1 9/10, P2 9/10, P3 8/10,
> P4 10/10, P6 4/6. Limites : P5 degré 7 cm 0/6 ; vision T42-V détecte 2/2 mais ne
> discrimine pas statique/mobile en live (0/2) ; pente et degré d'adaptation 0/4.
> Le cerveau S40 reste intact : 8/8, holdout scellé 6/8, hash c909….
