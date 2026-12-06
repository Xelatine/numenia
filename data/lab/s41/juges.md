# Numenia S41 — juges du banc d'essai, posés avant mesure

Date de pose : 2026-12-06T20:30:00Z, avant tout épisode d'évaluation du banc.

**Note de méthode, ajoutée le 2026-12-06T20:40:00Z, avant la mesure officielle.**
Les graines 91000–91007 (T41-A) et 93000–93003 (T41-B) ont servi pendant la
correction de deux défauts du corps : le faisceau de rayons ne voyait pas un
objet frontal, et le spawn en pente plaçait le centre de masse derrière les
talons. Le corps et la politique ont changé après ces lectures : ces graines
sont donc des graines de **développement**, pas de mesure. La mesure officielle
utilise des graines neuves, gelées avant le run final : **97000–97007** pour
T41-A et **97100–97103** pour T41-B. Les graines de surveillance 94000–94003
restent celles de la sélection d'adaptation.
Les budgets (épisodes, secondes, seuils de référence) sont dans `budget.json`.
Ce fichier ajoute les règles de réussite qui ne sont pas un simple nombre.

## Règle commune

Un épisode dure 4,0 s simulées (240 pas de contrôle à 60 Hz, physique 240 Hz).
Il est réussi si le torse a avancé d'au moins **1,0 m** (`distance`) **et** si
le robot n'est pas tombé (`fallen=false`). Une chute termine l'épisode : la
distance acquise avant la chute n'est jamais comptée comme une réussite.

Chaque épisode est publié avec sa graine. Aucun agrégat ne remplace les lignes.

## T41-A — marche sur sol plat (référence)

- Graines d'évaluation officielles : 97000–97007 (8 épisodes, disjointes de
  l'entraînement et de la validation).
- Juge : **au moins 6 épisodes sur 8** réussis selon la règle commune.
- Seuil de référence : 1,0 m sans chute ; moyenne et médiane publiées.

## T41-B — réadaptation au sol penché 8° (le cœur de l'adaptation)

- Terrain : pente constante de 8,021° (0,14 rad), même corps, même politique de départ.
- Mesure zéro-shot : 4 graines officielles (97100–97103), publiées.
- Réadaptation : ARS local, 500 épisodes maximum, bruit 0,02, pas 0,01,
  graines d'entraînement 52000+, **sélection sur graines de surveillance
  94000–94003** (jamais les graines de mesure).
- Juge de réadaptation : au moins **3 épisodes sur 4** réussis au point de
  surveillance ; `episodes_to_recover` = nombre d'épisodes d'entraînement
  cumulés au premier point qui passe. Si aucun point ne passe en 500 épisodes,
  le résultat est **échec**, pas une omission.
- Mesure finale : graines 97100–97103, publiées séparément du point de surveillance.

## T41-C — transfert, compétence jamais entraînée

- Degré de 7 cm à x = 1,4 m (largeur 0,35 m), 6 graines (95000–95005).
  Juge : franchir x ≥ 1,9 m **sans chute** sur au moins 1 épisode sur 6.
- Caisse de 2 kg (0,35 m) à x = 1,6 m, 6 graines (95100–95105).
  Juge : déplacer la caisse d'au moins **0,15 m** sur au moins 1 épisode sur 6.
- Aucun entraînement sur ces terrains. Un 0/6 est publié comme un échec de
  transfert, pas comme une erreur de mesure.

## T41-D — mémoire motrice

- Rechargement strict (`load_state_dict(strict=True)`) du fichier de branche.
- Juge : hash des paramètres **et** hash de l'état complet identiques avant/après ;
  les 8 distances par graine identiques au bit près ; l'étiquette loi 9 de la
  compétence toujours présente et valide sur 100 % des paramètres.

## T41-E — objet en mouvement (perception du changement)

- Balle de 0,15 m à y = 1,35 m, de x = 5,0 m vers la gauche à 1,1 m/s,
  traversant le champ des 8 rayons. Deux graines (96000, 96001).
- Entrée dans le champ : premier pas où la **surface** de la balle (centre − rayon)
  entre dans la portée de 4,0 m depuis la tête. (La première mesure utilisait le
  centre, ce qui produisait une latence négative : la balle était vue par son
  bord avant que son centre ne franchisse 4,0 m. Correction de définition
  publiée, la physique et le juge de détection ne changent pas.)
- Juge de détection : au moins un rayon touche la balle sur au moins 1 épisode
  sur 2 ; la latence (détection − entrée) est publiée en millisecondes.
- Juge de réaction : écart moyen des actions |Δa| entre l'épisode avec balle et
  l'épisode sans balle, mêmes graines, **> 0,01** ; l'écart de distance est
  publié même s'il est nul.

## Planchers S40

Après le banc : restitution 8/8, holdout scellé 6/8 avec hash de matière courant.
Un plancher qui baisse arrête la session et se publie.
