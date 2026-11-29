# S26 — BENCHMARK : L'EXAMEN RÉEL, CINQ ÉPREUVES, DEUX VOIES

Le monde de 30 entités a formé la copie. L'examen réel forme la frontière.
Cette session ne mesure plus ce que le double a copié : elle mesure ce qu'il ne
peut pas copier — une conversation qui dure, un calcul, un programme, un texte,
une question jamais vue.

**Ce qui a été payé** : 2 548 appels publiés à la barrière avant le premier
appel, 2 109 consommés (1 045 pour PROF, 945 pour QWEN-0.5, 119 pour la
génération d'examen), 50 431 jetons générés, 9 339 s cumulées sur la machine.
Barrière : `data/lab/s25/barriere.json`, phases `s26_*`.

## 1. La génération : le professeur propose, le monde dispose

| épreuve | volume | validé par | items retenus |
|---|---|---|---|
| E1 conversation | 20 conversations × 20 tours | le script (les faits sont déclarés dans le dialogue) | 400 tours, 200 questions de fait |
| E2 maths | 100 calculs | la règle Python (`774 + 224 = 998`) | **91** (9 phrases refusées : chiffres absents ou réponse donnée) |
| E3 code | 30 tâches | l'exécution (test caché, 10 s, `python -I`) | 30 |
| E4 texte | 40 passages | le span du passage (question écrite par le monde) | **33** (2 passages sans les trois faits) |
| E5 libre | 50 faits × 3 reformulations | la valeur du fait | **149** |

Les 30 tâches de code et leurs tests sont écrits par le monde, pas par le
professeur : un test écrit par le candidat n'est pas un test. Le professeur écrit
la solution, l'exécution juge.

## 2. L'étanchéité (G3)

314 questions S26 comparées au savoir copié (473 lignes du relais S25, questions
et réponses, 5-grammes normalisés) : **0 collision**. L'examen ne teste rien qui
ait été copié — les 30 entités inventées (Velmora, Brézane, Kaldur…), les
conversations à prénoms, les calculs et les passages n'existent nulle part dans
le corpus d'entraînement.

## 3. Le tableau : 5 épreuves × 7 lignes × 2 voies

`—` = la voie n'existe pas chez ce candidat (publié, jamais rempli par l'autre).
Réussite = le verdict de l'épreuve ; **refus compté à part** (frontière visible).

### E1 — conversation longue (200 questions de fait)

| candidat | SYSTÈME | TÊTE |
|---|---|---|
| DOUBLE (S25) | 0/200 · 0 % · refus 200 | — (aucune tête entraînée) |
| VIVANT-1/2/3 | 0/200 · refus 200 | 0/200 · refus 200 |
| TEMOIN | — (aucun relais) | 0/200 · 0 % · refus 0 |
| PROF | 139/200 · **70 %** · refus 58 | 120/200 · **60 %** |
| QWEN-0.5 | 162/200 · **81 %** · refus 3 | 132/200 · **66 %** · refus 1 |

### E2 — maths réelles (91 calculs)

| candidat | SYSTÈME | TÊTE |
|---|---|---|
| DOUBLE / VIVANT-1/2/3 | 0/91 · refus 91 | 0/91 · refus 91 (DOUBLE : —) |
| TEMOIN | — | 0/91 · refus 0 |
| PROF | — (aucun calculateur) | **85/91 · 93 %** |
| QWEN-0.5 | — | **68/91 · 75 %** |

### E3 — code exécuté (30 programmes)

| candidat | SYSTÈME | TÊTE |
|---|---|---|
| DOUBLE / VIVANT / TEMOIN | 0/30 · refus | 0/30 · refus |
| PROF | — (aucun exécuteur) | **30/30 · 100 %** |
| QWEN-0.5 | — | **20/30 · 67 %** |

### E4 — recherche dans un texte (33 passages)

| candidat | SYSTÈME (passage fourni) | TÊTE (sans le passage) |
|---|---|---|
| DOUBLE / VIVANT / TEMOIN | 0/33 · refus | 0/33 · refus |
| PROF | **27/33 · 82 %** | 0/33 · 0 % · refus 22 |
| QWEN-0.5 | **18/33 · 55 %** | 0/33 · 0 % · refus 0 |

### E5 — question libre (149 reformulations)

| candidat | SYSTÈME | TÊTE |
|---|---|---|
| DOUBLE / VIVANT / TEMOIN | 0/149 · refus | 0/149 · refus |
| PROF | — (aucune table) | 5/149 · 3 % · **refus 98** |
| QWEN-0.5 | — | 10/149 · 7 % · refus 1 |

## 4. Ce que le tableau dit

1. **Le monde de 30 entités ne sert à rien ici.** Le DOUBLE fait 0 partout :
   dès que la question sort du relais, il refuse. C'est honnête, et c'est la
   mesure exacte de sa frontière : il ne sait que ce qu'on lui a copié.
2. **La voie SYSTÈME bat la voie TÊTE quand le monde est fourni** — E1 : PROF
   70 % contre 60 %, QWEN 81 % contre 66 % ; E4 : 82 % contre 0 %, 55 % contre
   0 %. Une fiche ou un passage dans le contexte fait plus que toutes les
   mémoires du modèle.
3. **Le petit modèle bat le gros sur une tâche de recopie.** QWEN-0.5 (0,5 B)
   fait 81 % en E1 contre 70 % pour PROF (7,6 B) : le 7B paraphrase et se trompe,
   le 0.5B recopie la fiche. Sur le calcul et le code, l'ordre s'inverse
   (93 % contre 75 %, 100 % contre 67 %) : la taille paie là où il faut produire,
   pas là où il faut recopier.
4. **Sans rien dans le contexte, les deux maîtres s'effondrent** (E5 : 3 % et
   7 %) — et le 7B refuse 98 fois sur 149 quand le 0.5B n'en refuse qu'une :
   le petit invente, le gros se taît. Le refus honnête est un comportement
   appris, pas une propriété de la taille.
5. **Le témoin est bien à zéro** (0 partout, 0 refus, il répond n'importe quoi) :
   l'examen n'est pas cassé.
6. **La tête du projet ne lit pas le français de l'examen.** Les VIVANT-1/2/3
   répondent « je ne sais pas » ou des phrases du monde S23 : leur vocabulaire
   de 319 mots ne couvre ni « Grayor », ni « boulangère », ni « 774 ». Aucune
   des cinq épreuves ne peut être gagnée par la tête : c'est la démonstration
   que le plafond du projet est le maître, et que la copie ne s'étend pas.

## 5. Défauts et limites, publiés

- **E2 : 91 items sur 100.** Neuf phrases du professeur ne contenaient pas tous
  les nombres du calcul, ou donnaient la réponse : elles sont retirées, pas
  corrigées à la main.
- **E4 : 33 passages sur 35.** Deux passages ne contenaient pas les trois faits.
- **E5 : 149 reformulations sur 150.** Une question n'a pas été produite.
- **Génération des conversations** : le script écrit les tours de l'utilisateur
  (les faits et les questions), le professeur répond. La vérité devait être au
  monde ; un dialogue écrit par le professeur se jugerait lui-même.
- **Code** : tâches et tests fixes (monde), solution par le professeur. Un test
  écrit par le candidat ne mesure rien.
- **Deux corrections d'instrument**, publiées : les formules de refus du maître
  (« je ne trouve pas », « aucune information », « aucun pays ») n'étaient pas
  comptées comme des refus ; une déclaration (« je m'appelle Léa ») n'est pas une
  question et n'est plus jugée.
- **Non fait** : aucune capture de chaque écran (trois captures seulement), aucun
  test navigateur clic par clic au-delà du mode examen.

## 6. Les trois lois candidates

15. « Un examen étanche mesure ce qui n'a jamais été vu — tout le reste est une
    récitation déguisée. »
16. « Chaque score porte le nom de ce qui l'a gagné : système ou tête. »
17. « Le refus honnête n'est pas un échec, il est la frontière du savoir rendue
    visible. »

## 7. Où regarder

- `data/lab/s26/tableau.md` · `tableau.json` · `tableau.html`
- `data/lab/s26/chat.html` — le mode examen (bouton « tour suivant », route et
  voie affichées, onglet hors gabarit)
- `data/lab/s26/examen/*.json` — les cinq épreuves
- `data/lab/s26/reponses/*.json` — chaque réponse, chaque route
- `data/lab/s26/etancheite.json` — la preuve d'étanchéité
- `data/lab/s26/volume.json` — le chiffre publié avant le premier appel

## Contrôle de provenance (post-session) — « les mêmes réponses ? »

Les deux références sont de la **même famille** : PROF = `qwen2.5:7b`
(Qwen2.5-7B-Instruct, 4,7 Go) et QWEN-0.5 = `qwen2.5:0.5b` (397 Mo). Même
tokenizer, même style d'instruction : des tournures identiques sont attendues
partout où les deux tombent juste, ce n'est pas une copie. Le taux d'identité
mot pour mot (`data/lab/s26/verification-modeles.json`) :

| cellule | identiques | comparables | % |
|---|---|---|---|
| E1 TÊTE (génération libre) | 4 | 300 | 1,3 % |
| E1 SYSTÈME (même fiche) | 92 | 200 | 46 % |
| E2 maths | 49 | 100 | 49 % |
| E3 code | 0 | 30 | 0 % |
| E4 SYSTÈME (même passage) | 23 | 33 | 70 % |
| E4 TÊTE | 0 | 33 | 0 % |
| E5 libre | 0 | 149 | 0 % |

L'identité ne se concentre que là où le monde fournit la même matière (fiche,
passage) ou là où les deux modèles trouvent le même nombre ; dès que la réponse
est générée, elle disparaît (1,3 %, 0 %, 0 %).

**Rejeu direct** (mêmes prompts que la passation, 8 appels : `s26_prof_tete`
286/290 et `s26_qwen_tete` 716/720) : M000 → PROF « … est 998. », QWEN
« … est 898. » — enregistré et rejoué à l'identique pour chacun ; M004, M010,
M016 reproduits par les deux. Chaque réponse enregistrée vient donc bien du
modèle déclaré.

**Précision d'étiquetage** : pour E1 et E4, la voie SYSTÈME du maître est le
modèle *avec* la fiche / le passage dans le contexte (route `modele`) ; la voie
TÊTE est le même modèle sans contexte. Ce sont deux conditions de contexte, pas
un organe déterministe — pour le DOUBLE, le VIVANT et le TÉMOIN, la même
colonne mesure au contraire le relais et les règles.
