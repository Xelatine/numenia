# Numenia S42 — juges posés avant la mesure

Date : 2026-12-06. Ces seuils, graines et budgets sont écrits **avant**
l'entraînement et la mesure. Aucune graine officielle n'est utilisée pour
l'entraînement, la validation ou l'affichage.

## Le corps et le monde

- Humanoïde paramétrique local : 20 articulations actionnées + racine libre,
  torse, tête, deux bras, deux jambes. Géométrie, masses, limites de couple et
  caméra sont dans `mycelia/robot3d/humanoid.py`.
- Physique MuJoCo 4.1.0 (moteur neutre, roue locale). PyBullet n'a pas de roue
  Windows/Python 3.12 sur cette machine et aucun compilateur MSVC n'est présent ;
  la substitution est publiée, pas cachée.
- Contrôle 50 Hz, physique 500 Hz (10 sous-pas). Un épisode de 10 s = 500 pas
  de contrôle ; 30 s = 1500 pas.
- Scènes nommées et reproductibles : `flat`, `slope` (8,021°), `step`
  (7 cm, x 1,40–1,75 m), `box` (2 kg, x 1,60 m), `moving` (balle 1 kg,
  gravité compensée, trajectoire fixe).

## Paliers — seuils et graines gelées

| Palier | Scène | Juge | Seuil | Graines | Budget |
|---|---|---|---|---|---|
| P1 | plat | se tenir 10 s | ≥ 8/10 sans chute | 43000–43009 | 10 × 10 s |
| P2 | plat | se tenir 30 s | ≥ 8/10 sans chute | 43010–43019 | 10 × 30 s |
| P3 | plat | se déplacer | ≥ 1,0 m en ≤ 30 s, ≥ 8/10 | 43020–43029 | 10 × 30 s |
| P4 | plat | marche stable | ≥ 2,0 m sans chute, ≥ 6/10 | 43030–43039 | 10 × 30 s |
| P5a | degré 7 cm | franchir | ≥ 1/6, x ≥ 1,9 m, sans chute | 43040–43045 | 6 × 30 s |
| P5b | degré 7 cm | franchir | ≥ 3/6, x ≥ 1,9 m, sans chute | 43040–43045 | 6 × 30 s |
| P6 | caisse 2 kg | pousser | ≥ 0,15 m, ≥ 3/6 | 43050–43055 | 6 × 30 s |

Un palier qui résiste après son budget est publié comme limite ; il n'est pas
renommé « vert ». P6 mesure la poussée maximale avant la fin de l'épisode ; une
chute est publiée à côté, elle n'efface pas la poussée mais elle est visible.

## Vision — T42-V

- Détection d'un objet mobile : 2 épisodes de 4 s, graines 43200–43201, balle
  qui traverse le champ. Juge : détection ≥ 1/2, latence mesurée depuis
  l'entrée dans le champ de la caméra (projection géométrique), `|Δa| > 0,01`.
- Discrimination statique/mobile : 120 paires d'images de validation, graines
  43210+, accuracy ≥ 0,80. Les paires sont rendues par la même caméra, même
  résolution 48×48, deux trames.
- Budget vision : 600 paires d'entraînement, 120 de validation, 120 s.

## Les huit juges de la suite

| Test | Objet | Budget |
|---|---|---|
| T42-R1 | planchers S40 (restitution 8/8, holdout 6/8, hash) après tous les paliers | 180 s |
| T42-R2 | tableau réel P1–P6, limites publiées | 180 s |
| T42-R3 | vision : détection, latences, discrimination supervisée (mobile live jugé par T42-V) | 120 s |
| T42-R4 | adaptation : référence vs graines fraîches sur les 5 scènes | 180 s |
| T42-R5 | mémoire : hash + compétences persistées, rechargement strict | 120 s |
| T42-R6 | fusion : verdict requis, refus automatique 3/3, porte de régression | 240 s |
| T42-R7 | loi 9 : 100 % des paramètres étiquetés (zone + origine), rechargement strict | 120 s |
| T42-R8 | page 3D : rendu fidèle à la simu, non-intrusion par hash | 120 s |

## Graines

- Entraînement : 41000–41499 (debout/marche), 41200–41799 (degré/caisse),
  validation 41500–41599 ; jamais les graines officielles.
- Officielles P1–P6 : 43000–43055, gelées ici.
- Adaptation T42-R4 : 43100–43119.
- Vision : 43200–43219.
- Affichage `/robot` et `/brainmap` : 44000+.
- Les graines S41 (97000+) ne sont pas réutilisées comme graines S42.

## Budgets d'entraînement

| Étape | Épisodes | Temps mural |
|---|---|---|
| P1/P2 debout | 600 | 180 s |
| P3/P4 marche | 800 | 600 s |
| P5 degré | 600 | 600 s |
| P6 caisse | 400 | 400 s |
| Vision | 600 paires | 120 s |

Les journaux `episodes_*.jsonl` écrivent chaque épisode (graine, récompense,
distance, chute, durée). Un dépassement est publié ligne par ligne.

## Identité S40

Le transformeur S40 n'est ni modifié ni réentraîné. Après chaque palier :
restitution 8/8, holdout scellé 6/8, hash `c90959d1…` inchangé. Un plancher qui
baisse arrête la session et se publie comme échec.