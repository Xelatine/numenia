# S48 — Acte fondateur : « 0 poids NON DÉCLARÉ »

Date : 12 décembre 2026.
Session : S48.
Portée : constitution du projet Numenia, avant toute greffe d'organe.
Aucun poids, aucun modèle, aucun téléchargement n'entre dans cette étape.

## 1. Décision

L'ancienne formulation était :

> « 0 octet de poids d'IA téléchargé »

Elle est remplacée par :

> **0 poids NON DÉCLARÉ.**

La formulation ancienne est conservée dans l'histoire du projet
(`mycelia/verdicts_s40.md`, `mycelia/body/body.html`). Elle n'est pas effacée :
elle est datée et remplacée. Le changement ne légalise pas un poids caché ; il
rend le poids visible, mesurable et révocable.

## 2. Les trois portes de tout poids téléchargé

Un poids téléchargé n'entre que s'il passe les trois portes. Une porte manquante
est un refus, pas une exception.

### 2.1 DÉCLARÉ

Le manifeste de l'organe porte, avant chargement :

| Champ | Exigence |
|---|---|
| nom | nom lisible de l'organe |
| version | version ou révision immuable de la source |
| source | URL du dépôt et révision (commit) |
| hash | SHA-256 du fichier de poids, recalculé après téléchargement |
| taille | octets du fichier, et total de l'installation |
| licence | identifiant SPDX et lien de licence |
| loi 9 | étiquette `organe-[nom]-[version]`, code d'origine des poids |
| usage | sensor ou enseignant ; jamais cerveau, jamais décideur |

Le manifeste est un fichier versionné. Le fichier de poids n'est pas versionné ;
son hash et sa taille le rendent reproductible.

### 2.2 ISOLÉ

L'organe vit dans une zone séparée, hors du cœur S40 et hors de la matière
motrice. Il reçoit des entrées nommées et typées. Il rend des sorties typées.
Il n'écrit jamais un moteur, jamais un poids du cœur, jamais une cible.

La barrière est une interface, pas une promesse :

- aucun import de `mycelia.core` ni du checkpoint S40 dans le code de l'organe ;
- aucune écriture dans `data/lab/s40` ;
- les sorties sont validées par un schéma fermé ;
- un test de barrière vérifie le code, les imports et le hash du cœur.

### 2.3 ABLATABLE

Brouiller l'organe doit dégrader sa fonction de façon mesurable. Si la fonction
ne bouge pas, l'organe n'est pas une entrée : c'est un décor. L'ablation est
publiée avec la mesure avant/après, pas avec une intention.

## 3. Le cœur identitaire S40 reste né et verrouillé

Le cœur S40 n'est pas un poids téléchargé. Il est **né localement**, entraîné de
zéro, et **verrouillé** :

- hash de matière : `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b` ;
- restitution de référence : **8/8** ;
- holdout scellé : **6/8**, sceau `460f694603e78c39bddb2c01d305df8c71a1f59ca861b135104cfaa9932e8f16` ;
- jamais écrasé, jamais fusionné avec un organe, jamais utilisé comme espace
  d'écriture d'un organe.

**Test de dilution identitaire obligatoire pour toujours.** Après chaque greffe,
le cœur doit rendre **8/8** sur la référence, garder le holdout scellé et le même
hash. Un seul point perdu arrête la greffe. Ce test n'est pas une option de
session : il est une condition de la constitution.

## 4. Ratification

La ratification est l'**ordre de mission S48** donné par le commanditaire le
12 décembre 2026. Cet ordre demande explicitement l'acte fondateur, la greffe
d'un premier organe, la distillation et les tests. Sans cet ordre, la règle
aurait été : **STOP, ne rien télécharger.**

La ratification porte sur cette constitution, pas sur un organe précis. Chaque
organe garde son manifeste et ses tests. Une greffe sans les trois portes est
nulle, même si la session est ratifiée.

## 5. Ce que la constitution interdit

1. Télécharger un poids sans manifeste complet.
2. Appeler un organe un « cerveau » ou lui donner la décision.
3. Laisser un organe écrire dans le cœur, dans la matière ou dans un moteur.
4. Fusionner les poids de l'organe avec ceux de Numenia.
5. Remplacer le test 8/8 par un accord approximatif.
6. Cacher un échec d'ablation, de licence ou de hash.
7. Retirer l'ancienne formulation de l'histoire pour faire croire qu'elle n'a
   jamais existé.

## 6. Preuve de cette étape

- Aucun fichier de poids n'a été téléchargé.
- Aucun code d'organe n'a été chargé.
- `test_s46b.py` reste la référence de non-régression : identité 8/8, holdout
  6/8, loi 9 788/788, purge 10/10.
- Le texte de la page `/body` et de `/library` est aligné sur « 0 poids d'IA
  non déclaré ».
