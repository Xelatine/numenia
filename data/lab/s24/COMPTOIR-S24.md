# COMPTOIR S24 — L'IDENTITE, LA DERIVE, LE RETOUR

Un chiffre sans tache est un chiffre qui ment par omission (loi 7).

| tache | chiffre | ce que le chiffre mesure |
|---|---|---|
| **identite** (S24) | **298 / 298** (100.0 %) | reponses du double identiques mot-a-mot a l'oracle, binaire par question |
| **derive** (S24) | **pas 0 : 6.6 % id. · pas 100 : 10.2 % id. · pas 300 : 14.9 % id. · pas 600 : 21.4 % id. · pas 900 : 22.3 % id.** | la tete du vivant contre le point zero, trois chiffres par pas |
| **rollback** (S24) | **bit-exact** | retour au point zero, empreinte des 298 reponses |

## Le double et son point zero

| | valeur |
|---|---|
| questions copiees | 298 |
| reponses distinctes | 59 |
| reponses du maitre qui s'ecartent du monde (copiees telles quelles) | 29 |
| empreinte du point zero | `dce8d88402371d1920b3284f6c6bfa7b92ab267bd4b65b3b16ec612097625203` |
| routes du juge | copie 298 |
| verdict | **livre** |

Par zone :

| zone | identiques | n | taux |
|---|---|---|---|
| A-qr/tenue | 32 | 32 | 100.0 % |
| A-qr/vue | 143 | 143 | 100.0 % |
| B-qr/vue | 119 | 119 | 100.0 % |
| refus/refus | 4 | 4 | 100.0 % |

## La courbe de derive (V2)

Trois chiffres par pas, sur les 298 questions et 3 semences : **identique** (la tete redit le point zero), **change et exact au monde** (le maitre s'etait trompe, la vie repare), **change et faux**. La derniere colonne donne les corrections du maitre par semence, puis leur somme sur 75 occasions (25 erreurs x 3 semences).

| pas de vie | identique | change et exact au monde | change et faux | maitre corrige (s1 · s2 · s3) |
|---|---|---|---|---|
| 0 | 6.6 % (59) | 0.0 % (0) | 93.4 % (835) | 0 / 75 (0 · 0 · 0) |
| 100 | 10.2 % (91) | 0.0 % (0) | 89.8 % (803) | 0 / 75 (0 · 0 · 0) |
| 300 | 14.9 % (133) | 0.4 % (4) | 84.7 % (757) | 4 / 75 (2 · 1 · 1) |
| 600 | 21.4 % (191) | 0.9 % (8) | 77.7 % (695) | 8 / 75 (4 · 1 · 3) |
| 900 | 22.3 % (199) | 1.6 % (14) | 76.2 % (681) | 14 / 75 (6 · 4 · 4) |

Le **double complet** (copie en tete) ne derive pas : il redit le point zero a chaque pas. La courbe ci-dessus est celle du seul organe qui vit, la tete ; la copie est gelee.

## Le retour au point zero (V4)

| semence | empreinte des 298 reponses apres retour | bit-exact |
|---|---|---|
| 1 | `24ea8828d3e2b89b` | oui |
| 2 | `0b5af0321020a0cc` | oui |
| 3 | `4df285eaddcf0d84` | oui |

## Ce que ce comptoir ne remplace pas (loi 9)

| compteur | chiffre | tache |
|---|---|---|
| continuation (S22) | 16357 / 16357 | continuation (S22, decisions argmax + logits) |
| conversation (S23) | A-qr 100.0 % · B-qr 90.8 % · refus 100.0 % | conversation (question -> reponse, paires tenues a part) |
| identite (S24) | 298 / 298 | identite stricte mot-a-mot |

_Effectifs et empreintes lus dans `juge_point_zero.json` et `derive.json` ; aucun chiffre n'est ecrit a la main dans ce fichier._
