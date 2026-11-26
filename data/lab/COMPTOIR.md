# COMPTOIR NUMENIA

Le reve, en chiffres : combien de faits un cerveau tient, combien il en
tient sans les avoir vus, et ce que coute chaque fait. Mis a jour a chaque
session (le compteur avance a chaque commit).

## Le compteur

| | valeur |
|---|---|
| faits tenus / vises | **1344 / 2000** (67.2 %) |
| zone A (vus) | **68.5 %** sur 1600 faits |
| zone B (jamais vus) | **61.9 %** sur 400 faits |
| zone C (mot jamais vu) | **74.9 %** |
| ecart A - B | **6.6 points** |
| faits par million de poids | **9265.6** (145052 parametres, 0.60 Mo) |
| noeuds utilises | **64** |
| noeuds necessaires (projection) | **95** pour 2000 faits |
| tuyau (concordance oracle) | **80.9 %** |

## La carte f(V, R, N)

V = vocabulaire, R = faits/regles vises, N = noeuds. Le chiffre est le
top-1 tenu a 64 noeuds (mesure publiee dans la session indiquee).

| session | V | R | N | tenu |
|---|---|---|---|---|
| S14 (K2) | 312 | 242 lignes | 64 | 47,2 % |
| S14 (K2) | 1000 | 242 lignes | 64 | 79,2 % |
| S14 (K2) | 5000 | 1444 lignes | 64 | 85,1 % |
| S15 | 316 | 41 paires | 64 | 51,2 % |
| S16 (professeur 3B) | 316 | 41 paires | 64 | 17,9 % |
| **S18 (2 000 faits)** | 316 | 2000 faits | 64 | **A 68.5 % / B 61.9 %** |

## Les genres de faits (moyenne 3 semences)

Un fait isole ne dit rien : ce sont les genres qui separent lire et reciter.

| genre | zone A (vus) | zone B (jamais vus) | ecart |
|---|---|---|---|
| relationnel (R) | 72.9 % | 69.7 % | +3.2 |
| temporel (T) | 46.8 % | 45.4 % | +1.4 |
| arithmetique (A) | 42.0 % | 6.2 % | +35.8 |
| verbe jamais vu (C) | - | 74.9 % | - |

| fait de copie (reponse dans le contexte) | zone A | zone B |
|---|---|---|
| la reponse est dans le contexte | 81.9 % | 79.3 % |
| la reponse vient du gabarit | 59.9 % | 51.1 % |

## Ce que le compteur dit

Un cerveau qui tient A et pas B recite ; un cerveau qui tient B a appris
le gabarit. L'ecart A-B est le seul chiffre qui distingue les deux, et
c'est lui qui decide du palier suivant (regle 2 de S18).

Journaux complets : `data/lab/s18/` (tuyau.json, resultats.json, faits.json).

_Mis a jour : 2026-11-26 19:30_
