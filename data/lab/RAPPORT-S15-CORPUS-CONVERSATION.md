# S15 — LE CORPUS CONVERSATIONNEL

**Donner à Numenia un matériau qui contient des questions et leurs réponses.**

S14 avait prouvé le traducteur (barrière de matériau, chirurgie, injection
gagnante, courbe f(V,R)) et laissé une seule question ouverte : *le mur des
152 000 est tombé, il ne manque que le savoir à transmettre*. S15 fabrique ce
savoir, le juge AVANT dépense, puis le donne à un receveur de 64 nœuds.

Ce que la session a établi, en une phrase : **le savoir conversationnel passe
(53,7 % des paires, H 1,33), mais seulement si l'on cesse de choisir le cerveau
publié sur des questions dont la réponse ne se déduit pas** — avec le critère
d'arrêt du protocole S8, le même cerveau tombe à 19,5 % et H 4,45.

---

## 1. Le matériau (C1) — trois couches, une seule réponse par question

Le corpus est un ensemble de **conversations** (13 familles), chacune une suite
de tours `question ? réponse`. Une question n'a qu'une réponse dans tout le
matériau : ce n'est pas une statistique, c'est une table.

| Couche | Échanges | Ce qu'elle teste | Exemple |
|---|---|---|---|
| `salutation` | 6 | la formule et ce qu'elle appelle | `bonjour ?` → `bonjour ça va bien.` |
| `logique` | 15 | la paire Q→R de S14, en conversation | `trois pomme. une part. combien ?` → `deux` |
| `enchaine` | 20 | la mémoire du tour précédent | `où est le chat ?` → `sous la table.` puis `et il dort où ?` → `sous la table.` |

Deux sous-familles portent le même gabarit avec des réponses différentes —
`le père part quand ?` → `demain.`, `la mère part quand ?` → `maintenant.`,
`le chat part quand ?` → `jamais.`, `la fille part quand ?` → `hier.` — et les
quatre questions finissent par les **mêmes deux tokens** (`quand ?`). Aucun
comptage de bigrammes ne peut les séparer : il faut lire le sujet, cinq tokens
en arrière, dans la fenêtre de 8.

**Vocabulaire : 316 mots.** Les 312 de `data/lab/vocab.json`, plus les quatre que
la mission nomme et que le vocabulaire n'avait pas — `bonjour`, `salut`, `ça`,
`va`. Ce n'est pas un palier de scalabilité (S14 a mesuré que v1000/v5000
n'apportaient rien au-delà des ancrages uniques) : c'est le matériau lexical
minimum de la couche salutation. `vocab.json` n'est **pas** modifié ; le
vocabulaire S15 vit dans `data/lab/s15/vocab_v316.json`.

Chiffres du corpus (`data/lab/s15/materiau_v316.json`) :

| Mesure | Valeur |
|---|---|
| familles / échanges / paires | 13 / 41 / 41 (27 train, 14 val) |
| fenêtres de 8 tokens | 177 |
| classes actives | 60 / 316 |
| contextes uniques | 80,6 % |
| entropie du professeur | 0,218 nat |
| longueur max d'une question | 7 tokens (la fenêtre peut la porter) |

Les 60 classes actives sur 316 sont un fait, pas un défaut caché : une
conversation de 41 tours n'emploie pas 300 mots. Les 256 autres symboles restent
muets, et le plafond de hasard reste `ln(316) = 5,76`.

---

## 2. La barrière juge le matériau AVANT toute dépense (C2, C3)

`python scripts/lab/s15_corpus.py` construit, mesure, puis **refuse ou accepte**.

### 2.1 Le critère neuf : une seule réponse légitime

`verdict_questions` compte, pour chaque chaîne de question, l'ensemble des
réponses attestées dans le matériau :

```
41 questions distinctes, 41 paires
ambiguës : aucune
réponses vides : aucune
questions plus longues que 7 tokens : aucune
-> une_seule_reponse = 1,0
```

Une question qui aurait deux réponses aurait arrêté la chaîne avec `SystemExit`
(le corpus refusé ne va pas au traducteur). C'est la porte que S14 n'avait pas.

### 2.2 Les quatre portes du professeur (S10/S14)

| Porte | Mesure | Seuil | Verdict |
|---|---|---|---|
| masse couverte | 1,000 | ≥ 0,90 | passe |
| entropie du professeur | 0,229 | ≤ 1,00 | passe |
| cross-entropy du vrai token | 0,206 | ≤ 0,35 | passe |
| couverture des fenêtres | 1,000 | = 1,00 | passe |

### 2.3 Les plafonds, connus AVANT le premier pas (C3)

| Plafond | Valeur | Ce qu'il dit |
|---|---|---|
| `plafond_question` | **1,000** | la réponse est déterminée par la question entière |
| `plafond_fenetre` | **1,000** | elle l'est encore avec les 7 tokens que la fenêtre porte |
| `plafond_bigramme` | **0,342** | un comptage de deux mots n'atteindrait que 34,2 % |

Autrement dit : **65,8 % des questions du corpus ne sont pas solvables par la
voie rapide**. C'est le chiffre qui donne un sens à F1 (le poids des règles), et
il est écrit avant d'avoir payé un seul pas d'entraînement.

---

## 3. Le protocole (T2)

Inchangé depuis S8 : **64 nœuds, 600 arêtes, 600 pas**, `alpha=1 beta=1 gamma=0`,
projecteur aléatoire, distillation depuis le fichier de réponses (loi L1 : les
probabilités du professeur restent brutes).

Une seule chose est ajoutée, et c'est exactement la condition `c` de S14 qui
avait gagné (52,30 % contre 47,06 %) : **l'injection des règles de conversation
AVANT la vie** — 62 règles câblées (nœud détecteur + arêtes + ligne de sortie
résolue par moindres carrés), puis les 600 pas.

### 3.1 D1 — le pas d'arrêt : le vrai piège de ce matériau

Le protocole S8 publie le cerveau du **meilleur pas de validation**. En S14
c'était le bon critère : les familles tenues à part portaient la même règle
générale (un antécédent de deux tokens), donc la validation mesurait la
généralisation.

En S15, une famille tenue à part contient des **questions jamais posées**, dont
la réponse ne se déduit d'aucune règle : la perte de validation est dominée par
une erreur irréductible. Le « meilleur pas » y est choisi par le bruit — et il
tombe au pas **200 sur 600**.

Mesure (semence 1, tout le reste identique) :

| Arrêt | Pas publié | top-1 paires | train | H |
|---|---|---|---|---|
| validation (protocole S8) | 200 | 19,5 % | 22,2 % | 4,45 |
| **aucun (600 pas)** | 600 | **53,7 %** | **66,7 %** | **1,33** |

**+34,2 points** pour la même dépense, en changeant une seule chose : qui choisit
le cerveau publié. C'est la découverte méthodologique de la session, et elle est
publiée avec les deux chiffres — jamais un seul.

---

## 4. Résultats (T3) — le savoir passe

Semences 1, 2, 3 ; condition `c` (injection + vie), 600 pas, arrêt `aucun`.

### 4.1 Les trois semences — condition (c), 600 pas, arrêt `aucun`

Mesure sur les **41 paires** du corpus (`top1` = première réponse, `exact` =
réponse complète en glouton, `H` = entropie du premier pas).

| Semence | corpus | train (27 q) | tenues à part (14 q) | exact | H |
|---|---|---|---|---|---|
| 1 | 53,7 % | 66,7 % | 28,6 % | 36,6 % | 1,33 |
| 2 | 51,2 % | 66,7 % | 21,4 % | 39,0 % | 1,66 |
| 3 | 48,8 % | 63,0 % | 25,0 % | 34,1 % | 1,95 |
| **moyenne** | **51,2 % ± 2,5** | **65,5 % ± 2,1** | **25,0 % ± 3,6** | **36,6 % ± 2,5** | **1,65 ± 0,31** |

### 4.2 Par couche (moyenne des trois semences)

| Couche | top-1 | Ce qu'elle dit |
|---|---|---|
| `salutation` (6 paires) | **83,3 %** | une formule apprise est disponible et sûre (H 0,88 semence 1) |
| `enchaine` (20 paires) | **56,7 %** | lire le tour précédent marche une fois sur deux |
| `logique` (15 paires) | **40,0 %** | le nombre à cinq tokens en arrière reste le point dur |

### 4.3 Les critères de sortie, sans arrondi

| Critère de la mission | Mesure | Verdict |
|---|---|---|
| top-1 paires ≥ 60 % (vs 47,1 % en S14) | **51,2 % ± 2,5** | **non atteint** (−8,8 pts) |
| H sur les réponses ≤ 2,0 | **1,65 ± 0,31** | atteint (une semence à 1,95, au bord) |
| « catégorie a » (questions du corpus) > 50 % | **65,5 %** en train | atteint |

**Ce que ça veut dire, sans embellir.** Le savoir conversationnel **passe** :
H tombe de 4,45 (arrêt S8) à 1,65, la salutation atteint 83 %, et le cerveau
répond sûr sur deux tiers des questions qu'il a vues. Il **ne passe pas** le
seuil de 60 % sur l'ensemble : ce qui résiste est exactement ce que la mission
voulait rendre utile — la mémoire du nombre ou du sujet à cinq tokens.

**Ce qui manque à la comparaison.** Le bras « distillation seule » (a) n'a pas
été refait au réglage sans arrêt : au réglage S8 il vaut 11,6 % contre 14,0 %
pour (c), soit **+2,4 points pour l'injection** (même sens que les +5,2 de S14).
Le dire est plus utile que de laisser croire à une mesure qui n'existe pas.

**Note de métadonnée.** `arret_seed1.json` porte `best_step: 200` pour le bras
sans arrêt : le champ a été écrit avant la normalisation du pas (le cerveau
publié est bien celui du 600e pas, `restore_best=False`). Les semences 2 et 3
portent 600.

---

## 5. K1 — le curriculum cyclique

La question de la mission : *réviser* (repasser les trois domaines en boucle)
répare-t-il le spécialiste que S14 avait mesuré (grammaire → logique = +11,9 sur
la cible, −18,2 au global) ?

**Protocole.** Même budget de 600 pas, même cerveau, même semence ; seule la
forme du programme change. Le tirage est restreint au type actif, et il n'y a
pas d'injection ici : on isole la forme du programme.

* **linéaire** : 3 blocs de 200 pas — `salutation` → `enchaine` → `logique`.
* **cyclique** : 6 blocs de 100 pas — `salutation` → `enchaine` → `logique` →
  `salutation` → `enchaine` → `logique` (on repasse).

| Semence | linéaire (global / logique) | cyclique (global / logique) |
|---|---|---|
| 1 | 17,1 % / 46,7 % | 17,1 % / 46,7 % |
| 2 | 17,1 % / 46,7 % | 14,6 % / 40,0 % |
| 3 | 17,1 % / 46,7 % | 17,1 % / 46,7 % |
| **moyenne** | **17,1 % ± 0,0 / 46,7 %** | **16,3 % ± 1,4 / 44,4 %** |

**Le détail qui tranche** (identique sur les six cerveaux) :

| Couche | linéaire | cyclique |
|---|---|---|
| `salutation` | **0,0 %** | **0,0 %** |
| `enchaine` | **0,0 %** | **0,0 %** |
| `logique` | 46,7 % | 44,4 % |

**Verdict : le cycle ne répare pas le spécialiste — il ne le change pas.**
Les deux programmes finissent spécialistes de la logique, avec **zéro** sur les
deux autres couches : le dernier domaine **écrase** les précédents, et repasser
ne les ressuscite pas. Le critère de la mission (global ≥ 40 % **et** logique
≥ 80 %) n'est atteint ni par l'un ni par l'autre. Le cyclique est même
légèrement plus incertain (H 1,53 ± 0,14 contre 1,01 ± 0,11) : réviser sans
revoir le début ne rend pas plus sûr, ça rend plus hésitant.

Cette couche à 46,7 % **exactement** sur les six cerveaux n'est pas un hasard :
ce sont les questions de logique à contexte court (`deux et deux ?`), celles
dont la réponse tient dans deux tokens. Les questions à cinq tokens de mémoire
(`trois pomme. une part. combien ?`) ne passent jamais par le programme
restreint. Le curriculum ne fabrique pas de mémoire : il sélectionne ce qui
tenait déjà debout.

Et le niveau absolu le dit aussi : 17,1 % pour un programme restreint contre
**51,2 %** pour le même matériau avec injection et tirage complet. La forme du
programme n'est pas le levier de ce matériau.

---

## 6. F1 — le poids des règles

La taxonomie S14 désignait la coupable : six règles écrasées par la voie
rapide (bigramme). Variable testée : les exemples qui portent des règles
(paires Q→R) sont présentés avec un poids supérieur aux bigrammes libres
pendant la vie.

**Résultat.** La variable a mordu — les deux bras ne sont plus identiques —
mais elle n'a pas gagné.

| Semence | sans (top-1, H) | poids (top-1, H) | canal_rapide (sans → poids) |
|---|---|---|---|
| 1 | 53,7 %, H 1,33 | 48,8 %, H 1,83 | 8 → 14 |
| 2 | 51,2 %, H 1,66 | 51,2 %, H 1,63 | 8 → 0 |
| 3 | 48,8 %, H 1,95 | 51,2 %, H 1,41 | 8 → 14 |
| **moyenne** | **51,2 % ± 2,0, H 1,65** | **50,4 % ± 1,2, H 1,62** | 8 → 9,3 |

**Les six types d'écrasement, avant et après (sommes sur les 3 semences) :**

| Type | sans | poids | mouvement |
|---|---|---|---|
| `conflit_arete` | 17 | 18 | = |
| `autre` | 12 | 14 | = |
| `saturation_noeud` | 9 | 10 | = |
| `regle_absente` | 10 | **2** | **−8** (supprimé par le poids) |
| `canal_rapide` | 24 | **28** | **+4** (aggravé par le poids) |

**Verdict : F1 consigné comme négatif.** Le poids supprime `regle_absente`
(moins de règles oubliées) mais en crée `canal_rapide` (plus de réflexes
bigrammatiques écraseurs) — les deux modes d'échec **se compensent**, le
nombre total reste ~10 et le top-1 ne bouge pas. Le « système 2 » par
rééquilibrage des exemples n'existe pas à cette échelle : la règle ne gagne pas
l'arbitrage, elle change le lieu de la défaite.

**Cause structurelle.** Le matériau n'a presque pas de bigrammes libres : 95
fenêtres sur 103 portent déjà une règle (la question est dans la fenêtre). Le
poids a donc peu de chose à déplacer : il amplifie ce qui est déjà dominant,
et le canal rapide, qui lit le dernier token, profite de l'amplification autant
que la règle. Le levier n'est pas dans l'échantillonnage ; il serait dans la
**capacité** (plus de nœuds, ou un terme qui punit la voie rapide
indépendamment du comptage).

---

## 7. Le test final dans le chat (T4)

Le savoir ne compte que s'il sort par la bouche. Le chat S11/S14 sert toujours
le traduit de Qwen (`trad_Q64`) ; S15 y ajoute un interlocuteur, `trad_S15`.

**Ce qui a été câblé** (aucune ligne de `mycelia/brain.py`) :

* un tag `trad_S15` dans `chat_vivant.py` (fichier `data/lab/s15/chat_s15_seedN.pt`) ;
* le vocabulaire de 316 mots **du tag**, et non celui du banc : donner 312
  symboles à un cerveau qui en a 316 décalerait toutes ses lectures ;
* le « ? » ajouté au message : le corpus est une suite de questions, un message
  sans ponctuation est une question (`s15_corpus.CorpusS15.encode`) ;
* l'arrêt à la ponctuation (`chat_vivant.ARRET_PAR_TAG`) : un interlocuteur S15
  répond par une phrase finie, il ne continue pas un texte ;
* **l'entropie du premier pas** (`entropie_premier`), affichée sous la bulle :
  c'est la certitude au moment de choisir sa réponse, pas la moyenne d'un
  bavardage ;
* une option dans la page (`chat_site.py`) et le tag dans `CHAT_TAGS` (webchat).

**Résultat mesuré** (HTTP, `POST /api/lab/s8/dialogue`, température 0) :

| Question | `trad_Q64` | `trad_S15` | Attendu | H |
|---|---|---|---|---|
| `bonjour` | je ne tombe pas le femme… (2,84) | le chat est calme. (3,84) | bonjour ça va bien. | ✗ |
| `salut` | je ne tombe pas le femme… (2,56) | **salut comment va le chat.** (0,43) | idem | ✓ |
| `deux pomme. une part. combien ?` | je ne tombe pas… (2,49) | deux (2,27) | une | ✗ |
| `trois pomme. une part. combien ?` | je ne tombe pas… (2,50) | **deux** (2,11) | deux | ✓ |
| `où est le chat ?` | je ne tombe pas… (2,50) | **sous la table.** (0,45) | sous la table. | ✓ |
| `et il dort où ?` (après la réponse précédente) | je ne tombe pas… (2,52) | **sous la table.** (0,31) | sous la table. | ✓ |

**Deux échecs, nommés et diagnostiqués.**

1. `bonjour` échoue sur les **trois** semences (H 3,7–4,1). La réponse du corpus
   commence par le mot de la question (`bonjour ?` → `bonjour ça va bien.`) : il
   faut recopier le token qu'on vient de lire, et ce n'est pas appris — alors que
   `salut` (qui ne se recopie pas) est sûr à 0,95 sur le premier token. La
   recopie en contexte est un échec précis, pas un bavardage.
2. `deux pomme…` est faux sur les semences 1 et 3 (« deux », « cinq » pour
   « une ») et juste sur la 2 : c'est la couche logique à 40 %, celle qui exige
   de lire le nombre cinq tokens en arrière.

**Ce qui est vérifié.** La page `/chat-numenia` répond 200 ; le dialogue
`trad_S15` répond sur les trois semences ; les réponses de conversation
s'arrêtent seules à la ponctuation ; H est affiché sous la bulle. Ce qui n'est
pas vérifié : aucun clic dans la page (aucune capture), la démonstration passe
par l'API et par le rendu texte du chat.

---

## 8. Ce que S15 a établi, et ce qu'elle n'a pas établi

### 8.1 Ce que S15 établit

1. **Une barrière pour les matériaux de type Q→R.** Le critère neuf — chaque
   question a exactement une réponse — est mesurable en quelques secondes, et
   publie trois plafonds (question 1,000, fenêtre 1,000, bigramme 0,342) avant
   toute dépense. Un corpus qui aurait deux réponses pour une question ne va pas
   au traducteur : c'est une porte, pas un commentaire.
2. **Le pas d'arrêt domine tout le reste.** +34,2 points et H de 4,45 à 1,33
   pour la même dépense (loi 6). Sur un savoir de mémoire, la validation par
   questions tenues à part n'est pas une mesure de généralisation.
3. **Le savoir passe partiellement.** 51,2 % ± 2,5 sur les 41 paires, 65,5 % en
   train, 83,3 % sur les salutations, 56,7 % sur l'enchaîné, H 1,65. Le cerveau
   devient **sûr quand il sait** (H 0,31–0,45 sur les bonnes réponses) — c'était
   le signal clé de la mission.
4. **Le cycle ne répare pas le spécialiste.** Les deux programmes finissent à
   0 % sur les salutations et 0 % sur l'enchaîné, 46,7 % sur la logique :
   repasser ne ressuscite pas un domaine écrasé.
5. **Le poids des règles n'a presque rien à peser** : 95 fenêtres sur 103 portent
   déjà une règle. La variable a mordu (les deux bras ne sont plus identiques),
   et elle a nui (voir §6).

### 8.2 Ce que S15 n'établit pas

* **Le seuil de 60 % n'est pas atteint** : 51,2 % ± 2,5, soit −8,8 points. Les
  questions à mémoire de cinq tokens (`N pomme. une part. combien ?`) restent
  sous 50 % ; la couche logique plafonne à 40 %.
* **La généralisation reste faible** : 25,0 % sur les 14 questions tenues à part.
  Une question jamais posée ne se déduit pas — le matériau ne le permet pas.
* **La recopie en contexte n'est pas apprise** (`bonjour`), sur aucune semence.
* **La comparaison (a) distillation seule n'existe pas au réglage sans arrêt** :
  elle existe au réglage S8 (11,6 % contre 14,0 %, +2,4 pour l'injection).
* **Le corpus est synthétique** : 41 questions, 60 symboles actifs sur 316, un
  professeur qui ne parle que de nos mots. Il dit ce que le cerveau fait d'un
  savoir net, pas ce qu'il fera d'un dialogue réel.
* **Le dispositif d'exécution** : GPU partagé indisponible (OOM CUDA à 8 Go sous
  27 contextes), tous les runs S15 ont tourné **sur CPU** (`CUDA_VISIBLE_DEVICES=`
  vide). Les comparaisons internes à S15 sont à device constant ; la comparaison
  avec les 47,1 % de S14 (GPU) porte sur la mesure, pas sur le matériel.

### 8.3 Ce que la session laisse comme prochaine question

Le mur n'est plus le vocabulaire (S14), ni le corpus (S15) : c'est la **portée de
la mémoire utile**. Mesure directe : le même cerveau, la même mesure, à la
dernière position d'une fenêtre — S14 (dépendance de 2 tokens) **60,6 %**,
S15 (dépendance de 5 à 6 tokens) **51,2 %** et la logique à 40 %. La prochaine
session ne doit pas ajouter de règles : elle doit faire porter une dépendance de
cinq tokens par 64 nœuds, ou dire pourquoi c'est impossible.

### 8.4 Vérifications

* **py_compile** : `s15_corpus.py`, `s15_vie.py`, `chat_vivant.py`, `webchat.py`,
  `chat_site.py` — compilation réussie.
* **test_chain** : 12/12 (lancé sur CPU, une instance à la fois — le GPU partagé
  OOM à 8 Go).
* **génome** : `md5sum data/genome.pt` = `ffa53e100c1d4f642a0290517d99f856` (intact).
* **`mycelia/brain.py`** : non touché (grep : 0 modification).
* **`strict=False`** : 0 usage réel (deux mentions en commentaire qui citent
  l'interdiction).
* **pas de `pip`** : 0.
* **identifiants `mycelia_*`** : immuables (aucun renommage).
* **témoin B / seed 1** : présent et utilisé comme référence dans les trois
  chantiers ; les trois semences sont publiées (jamais une seule).
* **barrière avant tout entraînement** : `barriere_professeur` appelée sur le
  corpus avant la première passe d'entraînement ; plafonds publiés avant la
  dépense.
* **serveur chat** : `/chat-numenia` = 200 ; dialogue `trad_S15` répond sur les
  trois semences ; H affiché sous la bulle.
* **une variable à la fois** : respecté (arrêt pour K1, curriculum pour K1,
  poids pour F1 ; pas de combinaison).
