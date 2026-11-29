# COMPTOIR S25 — LE NOUVEAU MAÎTRE

| | valeur |
|---|---|
| entités du monde | **30** (S23 : 22) |
| paires du corpus | **408** (S23 : 298) |
| vocabulaire | **v354** (+35 mots sur v319, anciens fichiers intacts) |
| questions à deux faits | **59** |
| barrière : appels publiés / consommés | **2088 / 2042** |
| tokens générés par le maître | **10595** en 2722.7 s |
| oracle gelé | `data/lab/s25/oracle-s25.json` · sha256 `4f7db5595d195ea437a275e3` |

## L'embauche, candidat par candidat

| candidat | exact au monde | inventions hors savoir | refus honnêtes | raisonnement | verdict |
|---|---|---|---|---|---|
| **C1** (Qwen2.5-7B-Instruct) | **289/298** (97.0 %) | **0/100** | 100.0 % | **82.0 %** | embauché |
| **C2** (Llama-3.1-8B-Instruct) | **298/298** (100.0 %) | **14/100** | 86.0 % | **76.0 %** | non retenu |

**Élu : Qwen2.5-7B-Instruct** — embauche : les trois criteres passent.

## L'identité : deux lignes, deux maîtres, jamais une seule

| compteur | maître | chiffre |
|---|---|---|
| DOUBLE/Qwen-0.5 (S24) | Qwen2.5-0.5B-Instruct | **298/298** (100.0 %) |
| DOUBLE/PROF (S25) | Qwen2.5-7B-Instruct | **473/473** (100.0 %) |

La cartographie du nouvel oracle : **473/473** réponses rejouées identiques (le cartographe reproduit l'oracle).

## Le gain : les mêmes questions aux deux doubles

| axe | ANCIEN (Qwen-0.5) | NOUVEAU (PROF) | gain |
|---|---|---|---|
| exact au monde (298 questions) | 273/298 (91.6 %) | 290/298 (97.3 %) | **+5.71 pt** |
| inventions (100 pièges) | 0 | 0 | **+0** |
| refus honnêtes (100 pièges) | 75 | 99 | **+24** |
| silences (100 pièges) | 25 | 1 | -24 |
| raisonnement (50 questions) | 0/50 (0.0 %) | 47/50 (94.0 %) | **+94.0 pt** |
| étendue (faits du monde, 150) | 75 | 149 | **+74** |

**gain mesuré.**

## Les tâches (loi 7) — chaque chiffre porte la sienne

| bloc | tâche |
|---|---|
| `continuation` | continuation (S22, decisions argmax + logits) |
| `conversation` | conversation (question -> reponse, paires tenues a part) |
| `temoin_B_seed1` | temoin B/seed1, cerveau de meme taille sans la tache |
| `identite` | identite stricte (double, copie de l'oracle, 298 questions) |
| `vivant` | derive du vivant contre le point zero (tete seule, 298 questions) |
| `identite_s25` | identite stricte (double S25, copie de PROF, N questions gelees) |
| `examen_prof` | examen d'embauche (exact au monde, 298 questions du corpus) |
| `oracle_prof` | professeur elu (accord avec le monde, paires du corpus S25) |
| `gain_s25` | comparaison ANCIEN / NOUVEAU sur les memes questions |
| `carte_s25` | relecture de l'oracle S25 par le relais (memes reponses, mot a mot) |
| `gain_s25_detail` | comparaison ANCIEN / NOUVEAU, detail question par question |

> Le compteur de continuation (S22) et celui de conversation (S23) restent au
> comptoir S23 : aucun n'est retiré, aucun n'est remplacé (loi 9).
