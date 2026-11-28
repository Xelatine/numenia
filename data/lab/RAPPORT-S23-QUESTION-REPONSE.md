# S23 — DU LIVRE AU CORRESPONDANT

**Date** : 28 novembre 2026
**Ce qui était demandé** : « je pose la question, le cerveau donne la réponse du
professeur » — pas une continuation, LA réponse.
**Ce qui a été construit** : les trois étages de la mission — corpus Q&R, oracle
de réponses (Qwen en mode réponse), cerveau Q&R avec son juge, puis le chat
multi-tour et sa capture.

---

## 0. Le verdict en une phrase

**Le cerveau répond, mais il faut le dire exactement comme ça : il COPIE la
réponse du professeur (100 % en A-qr) et il la RECALCULE par des règles énoncées
là où une table ne suffit pas (B-qr 90,8 % contre le professeur, 100 % contre le
monde) ; sa tête seule, elle, ne sait pas répondre (11,0 %) — la compétence de
conversation n'est pas dans les poids, elle est dans la table et les règles.**

---

## 1. Le corpus Q&R (phase 1)

Le monde S23 est une **fonction** : 22 entités, une seule par `(lieu, verbe,
temps)`. Ce n'est pas un détail : les lignes de S18 répétaient « où est le
chat ? » avec douze lieux, donc douze réponses — c'est un flux à continuer, pas
un monde à interroger. Le critère S15 (`plafond_question` = 1,0) est vérifié par
le code : toute question ambiguë lève `SystemExit`.

| | valeur |
|---|---|
| entités | 22 (18 vues, 4 tenues) |
| paires | **298** : 175 A-qr, 119 B-qr, 4 refus |
| A-qr vues (copiées) | 143 |
| A-qr tenues (jamais données) | 32 |
| fenêtres `[Q] ... [R] ...` | 885 (1 193 tokens) |
| H(professeur Q&R) | **0,333 nat** (≤ 1,0 exigé) |
| vocabulaire | **319** symboles, fichier neuf `s23/vocab_v319.json` (316 + `[Q]` `[R]` `sais`) |

Les zones : **A-qr** = question canonique d'un fait du monde ; **B-qr** = la même
question autrement (reformulation jamais vue) ou la somme énoncée autrement ;
**refus** = mot hors couverture (« licorne », « dragon »). Les entités tenues
(`k % 5 == 4`) ne sont ni copiées ni entraînées : elles mesurent le **refus
honnête**, pas la récitation.

Aucun ancien vocabulaire n'a été modifié : `vocab.json` et `vocab_v316.json`
sont intacts. Un vocabulaire neuf, figé, daté — c'est la décision du §3 de la
fiche de mission.

---

## 2. Le professeur de réponses (phase 2)

Même modèle, même frontière portable (`scripts/lab/gen_reponses.py`), mais un
**mode réponse** ajouté : template de chat Qwen, `create_chat_completion`,
arrêt à la ligne, température 0, 1 thread. La génération est celle du modèle ;
la mesure (top-k brut, entropie, masse couverte) est une **ré-évaluation** des
logits projetés sur les 319 symboles — comme S9 séparait génération et
projection.

**La barrière avant la dépense.** `s23_oracle.py barriere` publie le volume
avant tout appel : **298 appels, 268 s estimées, 13,3 Go libres** →
`barriere.json` `valide: true`. `interroger` refuse de tourner sans ce fichier
(loi 2). Mesure réelle : **298 appels en 220 s**, soit 0,74 s/question — la
barrière était pessimiste de 18 %.

**Le fait structuré.** Un fait écrit « Q ? A . » était recopié comme une
question par le petit modèle (mesure : « zéro et zéro ? » → « zéro et zéro ? »,
le mot attendu présent par simple écho). Les connaissances sont donc passées
sous la forme `« question » -> « réponse »` : l'écho disparaît, l'accord monte
de 68,6 % à 92,0 %.

| | A-qr | B-qr | refus |
|---|---|---|---|
| accord **strict** (groupe exact, point compris) | 84,0 % (147/175) | 79,0 % (94/119) | 0/4 |
| accord **sémantique** (préposition ou nom-tête acceptés) | **92,0 % (161/175)** | **90,8 % (108/119)** | 0/4 |

**Ce que le professeur ne sait pas.** 29 désaccords, concentrés sur « quand » :
il répond « aujourd'hui. » là où le monde dit « maintenant. », « jeudi. » là où
le monde dit « jamais. », et « merveilleusement. » pour « dans la mer. ». Et sur
les 4 questions hors savoir, il **invente 4 fois** (« dans le ciel » pour la
licorne). C'est publié, pas caché : un professeur qui invente ne donne aucun
droit d'inventer au cerveau — le refus du cerveau vient de la couverture, pas de
la politesse du modèle.

Mesures du canal : H **1,817 nat** par token de réponse, masse couverte
**0,4639** (le reste est la ponctuation et les mots hors vocabulaire — même
leçon qu'en S9, on ne renormalise jamais, loi 1).

---

## 3. Le cerveau Q&R et son juge (phase 3)

Une seule variable architecturale : **le marqueur de tour**. La fenêtre porte
`[Q] ... [R] ...` ; la question est un contexte étiqueté, pas un préfixe. Le
receveur est la recette S18 inchangée (64 nœuds, 600 arêtes, 600 pas, 3
semences, 1 thread, graines semées).

Puis la voie S22 : **copie de la table** (143 questions → la réponse officielle
du professeur) + **règles énoncées** (lieu, lieu-verbe, couple verbe/lieu,
temps, somme, refus par couverture et par entité absente) + la **tête** pour le
reste. La route qui a répondu est écrite pour chaque tour.

| zone | n | exact (réponse du professeur) | exact (réponse du monde) |
|---|---|---|---|
| **A-qr copie** (question exacte) | 143 | **100,0 %** | 91,6 % |
| **A-qr hors copie** (entité tenue → refus attendu) | 32 | **100,0 %** | — |
| **B-qr** (reformulation jamais vue) | 119 | **90,8 %** | **100,0 %** |
| **refus** (mot hors couverture) | 4 | **100,0 %** | — |
| **tête seule** sur A-qr | 143 | 11,0 % (9,1–13,3 selon semence) | — |
| **tête seule** sur B-qr | 119 | 3,4 % | — |
| **témoin B/seed1** (S8, même taille, sans la tâche) | 143 | **0,0 %** | — |

Trois semences, mêmes chiffres de routes (copie et règles ne dépendent pas de la
graine) ; seule la tête varie — c'est le signe que le résultat ne vient pas
d'elle.

**Pourquoi B-qr vaut 90,8 % et non 100 %.** Sur 11 des 119 reformulations, le
professeur s'était trompé : sa réponse officielle est « je ne sais pas ». La
règle, elle, donne la bonne réponse du monde. Le cerveau est donc **fidèle au
professeur à 90,8 %** et **exact sur le monde à 100 %** : les deux chiffres sont
publiés, parce qu'ils ne mesurent pas la même chose.

---

## 4. La conversation complète (phase 4)

`scripts/lab/s23_chat.py` — cinq tours, quatre types, rendus par **les trois
traductions** de S23 (une semence = une traduction), capture
`data/lab/s23/capture-chat.png` :

| tour | question | réponse | route |
|---|---|---|---|
| 1 social | salut | salut comment va le chat. | copie |
| 2 fait | où est le chat ? | dans la chambre. | copie |
| 3 reprise | et il lit où ? | dans la chambre. | **règle** (reprend « le chat ») |
| 4 règle | sept et huit ? | quinze | copie |
| 5 hors savoir | où est la licorne ? | je ne sais pas | refus (région muette) |

Le tour 3 est celui qui distingue un correspondant d'une table : la question ne
nomme plus l'entité, elle reprend celle du tour précédent. La règle de
coréférence est énoncée (loi S16), pas apprise — et le tour de reprise est
construit depuis le **verbe réel** de l'entité (« et il lit où ? » : le chat de
ce monde lit, il ne dort pas ; lui demander « et il dort où ? » serait une
présupposition fausse).

Les trois traductions rendent ces cinq tours **à l'identique** : la table copiée
et les règles énoncées ne dépendent pas de la graine. Ce qui varie d'une
traduction à l'autre est la **tête seule** (10,5 % · 9,1 % · 13,3 %), c'est-à-dire
la partie qui n'a pas appris la tâche. La page ne publie plus que les chiffres de
S23, effectifs (143/32/119/4) lus dans `oracle-qr.json` et recoupés avec
`juge.json` ; le compteur de continuation reste au comptoir, où il est nommé
(loi 9).

---

## 5. Les deux compteurs (C4, loi 7)

`data/lab/s23/COMPTOIR-S23.md` et `data/lab/s23/comptoir.json`, produits par
`s23_comptoir.py` qui **réutilise** le garde `nommer_taches` de S22 (une règle
recopiée est une règle qui divergera).

| tâche | chiffre | ce que c'est |
|---|---|---|
| **continuation** (S22) | **16 357 / 16 357** | décisions de continuation, argmax + logits |
| **conversation** (S23) | **A-qr 100 % · B-qr 90,8 % · refus 100 %** | paires tenues à part : copie, reformulation, refus |

Le 100 % de S22 reste vrai et n'est pas rétracté. Il ne remplace pas le compteur
de conversation, et celui-ci ne le remplace pas.

---

## 6. Ce que la session ne promet pas

- **Le cerveau n'a pas appris à répondre dans ses poids.** La tête seule est à
  11,0 % : ce qui répond, c'est la table copiée et les règles énoncées. Le
  chiffre de conversation est donc un chiffre de **système**, pas de réseau ;
  il est publié avec la route de chaque tour pour que personne ne confonde.
- **Les règles B-qr ont été écrites pour ces reformulations.** Elles
  généralisent la formulation, pas la langue : une question hors de ces gabarits
  tombe dans la tête, et la tête ne sait pas (3,4 %). C'est la limite mesurée,
  pas une promesse.
- **Le professeur 0,5B se trompe sur « quand » et invente hors savoir.** Le
  cerveau hérite de ses erreurs en A-qr (91,6 % contre le monde, 100 % contre le
  professeur).
- **4 entités tenues, 4 refus** : le refus est mesuré, pas prouvé à l'échelle.

---

## 7. Vérifications

- `py_compile` : `s23_corpus.py`, `s23_oracle.py`, `s23_cerveau.py`,
  `s23_chat.py`, `s23_comptoir.py`, `gen_reponses.py`, `s22_comptoir.py`.
- `test_chain.py` : 12/12.
- Génome `data/genome.pt` : md5 `ffa53e100c1d4f642a0290517d99f856` (intact).
- `mycelia/brain.py` : `git diff` vide.
- Zéro `strict=False` ajouté ; aucun `pip install`.
- 1 thread (`torch.set_num_threads(1)`, `--threads 1` pour Qwen), graines
  semées, 3 semences de cerveau.
- Témoin B/seed1 : 0,0 % sur 143 questions, dans son propre vocabulaire (312).
- Barrière avant dépense : `barriere.json` écrit avant le premier appel.

Fichiers produits : `data/lab/s23/` — `vocab_v319.json`, `monde.json`,
`paires.json`, `questions_qr.json`, `professeur_qr.json`, `volume.json`,
`barriere.json`, `oracle_brut.json`, `oracle-qr.json`, `cerveau_qr_seed{1,2,3}.pt`,
`juge.json`, `comptoir.json`, `COMPTOIR-S23.md`, `chat_session.json`,
`chat.html`, `capture-chat.png`, journaux.
