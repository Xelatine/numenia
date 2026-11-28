# COMPTOIR S23 — DEUX COMPTEURS, DEUX TACHES

Un chiffre sans tache est un chiffre qui ment par omission (loi 7).
Les deux lignes ci-dessous ne s'additionnent pas et ne se remplacent pas.

| tache | chiffre | ce que le chiffre mesure |
|---|---|---|
| **continuation** (S22) | **16357 / 16357** (100.00 %) | decisions de continuation transcrites, argmax ET logits |
| **conversation** (S23) | **A-qr 100.0 % · B-qr 90.8 % · refus 100.0 %** | paires tenues a part : copie exacte, reformulation jamais vue, refus honnete |

## Le detail par zone

| zone | n | exact (reponse du professeur) | tache |
|---|---|---|---|
| A-qr, question exacte (copie) | 143 | **100.0 %** | `conversation (A-qr, question exacte copiee)` |
| A-qr, entite tenue (hors copie) | 32 | **100.0 %** de refus correct | `conversation (A-qr, entite tenue : refus attendu)` |
| B-qr, reformulation jamais vue | 119 | **90.8 %** | `conversation (B-qr, reformulation jamais vue)` |
| refus, mot hors couverture | 4 | **100.0 %** | `conversation (hors couverture : refus correct)` |
| tete seule (sans copie ni regle) | 143 | 11.0 % | `conversation (tete seule, sans copie ni regle)` |

_Effectifs lus dans `oracle-qr.json` et recoupes avec `juge.json` : 143 + 32 + 119 + 4 = 298 questions. Un desaccord entre les deux fichiers leve._

## Le professeur

| | valeur |
|---|---|
| modele | Qwen2.5-0.5B-Instruct Q8_0 (mode reponse, S23) |
| mode | reponse |
| entropie moyenne par token | 1.817 nat |
| masse couverte (mots du vocabulaire) | 0.4639 |

Accord du professeur avec le monde, par zone :

| zone | accord | n | taux |
|---|---|---|---|
| A-qr | 161 | 175 | 92.0 % |
| B-qr | 108 | 119 | 90.8 % |
| refus | 0 | 4 | 0.0 % |

## Ce que le compteur dit

Le 100 % de continuation reste vrai : il mesure une tache que le cerveau
fait. Il ne dit RIEN de la conversation, et c'est pourquoi il ne figure
plus seul. La tete seule (11.0 % en A-qr) est le chiffre qui montre que la 
tache n'est pas apprise par les poids : ce sont la copie de la table et les
regles enoncees qui repondent, et le compteur le dit a cote du chiffre.

_Mis a jour : %s_
