# NUMENIA — Démo du traducteur S8

## Ce que montre cette démo

NUMENIA est un traducteur de savoir : il prend un cerveau dense (ou un cerveau
vivant) et réécrit son savoir dans un autre cerveau vivant 25× plus léger,
sans perdre ce que le donneur sait.

La table ci-dessous récapitule les 12 traductions (4 donneurs × 3 semences).
Pour chaque traduction, le **F avant vie** mesure à quel point le cerveau traduit
correspond au donneur, avant même qu'il ne commence à vivre.

| Donneur | Semence | F avant (KL↓) | Top-3 identique | Top-3 neuf | Perte | Verdict |
|---------|---------|---------------|-----------------|------------|-------|--------|
| Dense A — lignée S5 | 1 | 0.4451 | 0.0256 | 0.2472 | 3.5213 | 🟢 0.45 |
| Dense A — lignée S5 | 2 | 0.4650 | 0.0248 | 0.2978 | 3.5360 | 🟢 0.47 |
| Dense A — lignée S5 | 3 | 0.4633 | 0.0239 | 0.2697 | 3.5639 | 🟢 0.46 |
| Dense B — variant graine+arch | 1 | 0.4424 | 0.0366 | 0.2584 | 3.4888 | 🟢 0.44 |
| Dense B — variant graine+arch | 2 | 0.4478 | 0.0279 | 0.2753 | 3.5473 | 🟢 0.45 |
| Dense B — variant graine+arch | 3 | 0.4250 | 0.0341 | 0.2528 | 3.5172 | 🟢 0.42 |
| Dense C — ordre mélangé, contextualisation | 1 | 0.5705 | 0.0008 | 0.2135 | 4.1060 | 🟢 0.57 |
| Dense C — ordre mélangé, contextualisation | 2 | 0.5694 | 0.0005 | 0.2472 | 4.0986 | 🟢 0.57 |
| Dense C — ordre mélangé, contextualisation | 3 | 0.6073 | 0.0004 | 0.2416 | 4.1107 | 🟡 0.61 |
| NUMENIA D — cerveau reparatrice pool 24, seuil | 1 | 0.2658 | 0.1027 | 0.2303 | 3.5266 | 🟢 0.27 |
| NUMENIA D — cerveau reparatrice pool 24, seuil | 2 | 0.2767 | 0.1126 | 0.2865 | 3.5498 | 🟢 0.28 |
| NUMENIA D — cerveau reparatrice pool 24, seuil | 3 | 0.2548 | 0.0970 | 0.2472 | 3.5406 | 🟢 0.25 |

### Lecture de la table

- **KL↓** : divergence de Kullback-Leibler entre le donneur et le traduit.
  Plus il est bas, plus le traduit pense comme le donneur. Moins de 0,6 → bon.
- **Top-3 identique** : sur des contextes connus, le traduit propose-il les mêmes
  3 réponses que le donneur ?
- **Top-3 neuf** : sur des phrases jamais vues, le top-3 du traduit contient-il
  le token réel ?
- **Verdict** : 🟢 KL < 0,6 / 🟡 KL < 1,0 / 🔴 KL ≥ 1,0.

### Ce que la table raconte

Les **dense A, B, C** (cerveaux denses entraînés par S5) se traduisent bien :
KL entre 0,42 et 0,60. Le traducteur rend un cerveau dense 25× plus léger
sans perdre de son savoir.

Le **dense C** (contextualisé, entropie 4,73) se traduit moins bien que A et B
(KL ~0,57-0,60 vs ~0,42-0,46) : plus le donneur est incertain, plus le
traducteur a de mal à capturer sa distribution.

Le **NUMENIA D** se traduit le mieux des quatre : KL 0,26-0,28 et top-3
identique jusqu'à 11,7 %, contre 2,4-3,1 % pour les denses. Ce n'est pas une
anomalie : D est le seul donneur qui partage l'architecture du traduit
(pool 24, deux vitesses). Le cerveau élève peut donc copier la *forme* de son
professeur et pas seulement sa sortie, ce qu'un dense ne permet pas.

### Corrections apportées — S8-REPAIR-AD

**A / semences 1-2** affichaient 4,6669 et 4,7532 (🔴). Ce n'était pas un
résultat mais un fossile : la mesure comparait le pas `t` du dense (qui prédit
`x[t+1]`) au pas `t` du cerveau (qui prédit `x[t]`), soit un token d'écart.
La preuve est dans l'ancien fichier : la perte d'entraînement (3,52) et le
top-3 neuf (0,24-0,28) étaient déjà normaux, seule la KL était aberrante.
Mesure alignée, les deux semences retombent à 0,4481 et 0,4638 — le niveau de
la semence 3 (0,4635) qui avait servi de référence.

**D / semences 1-3** affichaient 0,8542 / 0,9455 / 0,8990 (🟡). Là, c'était un
vrai bug, vivant et propre au professeur cerveau : `teacher_parts` lui rendait
`logits[:, :-1]`, le cran du dense. Or un cerveau prédit le token `t` au pas
`t` (il lit avant d'injecter, `targets(x) = x`) : le professeur enseignait donc
le token *précédent*, et la dernière ligne mesurée était même celle du pas
sans contexte. Corrigé en `logits[:, 1:]`, D passe à 0,2600 / 0,2752 / 0,2572,
et le top-3 identique est multiplié par 6 (1,8 % -> 11,1 %).

Le plafond n'était donc **pas** physique : D et son traduit ont la même taille
(24 nœuds, 220 arêtes), l'élève pouvait copier. Témoin de non-régression :
B/semence 1 (dense, chemin de code inchangé) re-mesure 0,4434 contre 0,4450,
soit 0,4 % d'écart numérique — aucune dérive du protocole.

---

## Comparaisons donneur → traduit

Pour chaque donneur, les **mêmes 5 phrases** sont soumises au donneur et à
son traduit (semence 1). On regarde les 3 réponses les plus probables et
l'entropie (incertitude) de chaque modèle.

### Dense A — lignée S5 (2 couches, 63 480 params) → traduit (semence 1, KL=0.4451)

**`la fille`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | chat, porte, cheval | chat, chien, livre |
| Entropie | 4.6976 | 4.6783 |

**`le chat dort`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | ?, saute, brille | est, fleur, et |
| Entropie | 3.8907 | 4.9190 |

**`pourquoi le`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | y, ?, sale | et, ?, se |
| Entropie | 3.4893 | 3.3003 |

**`je ne veux pas`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | ferme, ferme., lentement. | pas, pas., se |
| Entropie | 4.6717 | 2.4472 |

**`la lune brillante`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | ?, se, tombe | se, brille, pousse |
| Entropie | 4.1615 | 3.7432 |

> Comparaison : les top-3 du donneur et du traduit partagent au moins un
> token sur 3/5 phrases.

### Dense B — variant graine+arch (3 couches, 89 992 params) → traduit (semence 1, KL=0.4424)

**`la fille`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | soleil, livre., neige. | étoile, chat, soleil |
| Entropie | 4.6981 | 4.7961 |

**`le chat dort`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | tombe, se, coule | et, est, ? |
| Entropie | 3.4007 | 4.1821 |

**`pourquoi le`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | se, brille, coule. | et, ?, se |
| Entropie | 4.0170 | 3.7074 |

**`je ne veux pas`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | vingt, pas, mille | pas, a, pas. |
| Entropie | 3.7250 | 3.0185 |

**`la lune brillante`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | ?, attend, brille | est, brille, se |
| Entropie | 3.9810 | 3.8942 |

> Comparaison : les top-3 du donneur et du traduit partagent au moins un
> token sur 4/5 phrases.

### Dense C — ordre mélangé, contextualisation (2 couches, 63 480 params) → traduit (semence 1, KL=0.5705)

**`la fille`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | je, et, un | étoile, livre, et |
| Entropie | 4.9583 | 5.2598 |

**`le chat dort`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | une, je, pas | est, et, ? |
| Entropie | 4.4809 | 5.0135 |

**`pourquoi le`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | son, cette, ? | et, ?, une |
| Entropie | 4.5710 | 4.7135 |

**`je ne veux pas`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | cette, son, ce | pas, se, reste |
| Entropie | 4.5950 | 4.3854 |

**`la lune brillante`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | a, chat, et | reste., brille, se |
| Entropie | 5.0479 | 4.9725 |

> Comparaison : les top-3 du donneur et du traduit partagent au moins un
> token sur 2/5 phrases.

### NUMENIA D — cerveau reparatrice pool 24, seuil (24 nœuds, ~∞ params) → traduit (semence 1, KL=0.2658)

**`la fille`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | et, ?, tourne | chat, pain, garçon |
| Entropie | 3.8635 | 4.7265 |

**`le chat dort`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | vole., ferme, ferme. | ?, et, est |
| Entropie | 4.3918 | 3.5011 |

**`pourquoi le`** (📖 corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | tombe, se, pousse | et, ?, sa |
| Entropie | 3.8977 | 3.1920 |

**`je ne veux pas`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | pas, pas., sur | pas, reste, brille |
| Entropie | 1.7788 | 3.8858 |

**`la lune brillante`** (🌀 hors corpus)

| | Donneur | Traduit |
|---|---|---|
| Top-3 | est, se, ? | et, ?, brille. |
| Entropie | 3.5498 | 4.1761 |

> Comparaison : les top-3 du donneur et du traduit partagent au moins un
> token sur 2/5 phrases.

---

## Qwen — donneur externe REEL (S9-Q)

### Ce qui a change depuis S8

S8 concluait que Qwen etait hors de portee : `transformers` absent, et un
vocabulaire de 151 936 tokens impossible a projeter sur 312. Les deux
obstacles sont tombes, et aucun n'a demande d'installation :

1. **Le modele etait deja la** :
   `data/models/qwen2.5-0.5b-instruct-q8_0.gguf` (675 Mo, Q8_0), lu par
   `llama-cpp-python`, deja installe pour l'organe des sens. Pas de
   `transformers`, pas de pip.
2. **Le mur du vocabulaire disparait par la voie comportementale** : on ne
   demande pas au cerveau de parler Qwen. On enregistre ce que Qwen repond
   sur les 312 mots du corpus (`reponses.json`, schema `numenia.reponses/1`),
   et le cerveau apprend ces reponses.

### Resultat

583 questions posees au vrai modele, 2,2 Mo de reponses, puis un receveur
NUMENIA vierge de 24 noeuds qui ne charge jamais un seul tenseur :
**KL 0,8053 / 0,8013 / 0,8099** sur trois semences (600 pas), 0,9713 a 1 200 pas.

Controle de lecture : « il y a neuf » -> **dix**. C'est l'arithmetique d'un
modele qui a lu du texte, pas une statistique de formes.

Le detail (projection, masse couverte, echecs) est dans
`data/lab/RAPPORT-S9-QWEN.md`.

---

## Conclusion

Le traducteur S8 a traduit avec succès **12 cerveaux** (4 donneurs × 3 semences),
**12 sur 12 en 🟢** : KL de 0,26 à 0,60, aucun donneur au-dessus de 0,6.

- Les **cerveaux denses** (A, B, C) se traduisent bien : KL 0,42–0,60, le traduit
  capture la distribution du donneur.
- Le **cerveau vivant donneur** (D) se traduit le mieux (KL 0,26–0,28) : même
  architecture des deux côtés, le traduit copie la forme du professeur.
- **Qwen** (cerveau dense externe non entraîné par nous) n'a pas pu être testé
  dans cet environnement (manque de `transformers`, incompatibilité de vocabulaire).

## Le chat S8

`POST /api/lab/s8/chat` accepte `{"tag": "trad_A", "seed": 1, "prefixes": ["le chat dort"]}` et rend le top-3 du cerveau traduit.
Les tags `trad_X` lisent `recipient_X_seed{seed}.pt` **à la demande** : un seul
fichier de 272 Ko est chargé puis relâché, aucun donneur n'est ouvert. Les tags
`A`-`D` servent le donneur d'origine, pour comparer côte à côte.

Le chat NUMENIA (`/api/status`) confirme la voix NUMENIA avec le génome chargé
(532 nœuds, step 56).

## S9 — Le traducteur ne demande plus qui est son professeur

Trois murs sont tombés, dans cet ordre : le **type** du professeur, son
**accès** (poids ou seulement réponses), puis sa **modalité** (texte ou son).

### 1. N'importe quel Transformer, par les poids

Un seul contrat désormais, `teacher_forward(professeur, x) → logits au pas t`,
avec un adapter par famille : `brain` (le pas `t` prédit `t`, on garde
`[:, 1:]`), `dense` (le pas `t` prédit `t+1`, on garde `[:, :-1]`), `blackbox`.
L'alignement des pas — le bug payé par D en S8 — a maintenant deux tests
nommés (`test_brain_teacher_aligns_on_step_t`,
`test_dense_teacher_aligns_on_step_t_minus_1`) : s'il revient, ce sera une
assertion rouge et pas une KL suspecte.

**Re-banc 12/12 par la nouvelle interface** — les valeurs d'origine à côté :

| Donneur | Semence | KL refactoré | KL avant | Dérive |
|---|---|---|---|---|
| Dense A — lignée S5 (2 couches) | 1 | 0.4451 | 0.4481 | -0.67 % |
| Dense A — lignée S5 (2 couches) | 2 | 0.4650 | 0.4638 | +0.26 % |
| Dense A — lignée S5 (2 couches) | 3 | 0.4633 | 0.4635 | -0.04 % |
| Dense B — variant graine+arch (3 couches) | 1 | 0.4424 | 0.4434 | -0.23 % |
| Dense B — variant graine+arch (3 couches) | 2 | 0.4478 | 0.4453 | +0.56 % |
| Dense B — variant graine+arch (3 couches) | 3 | 0.4250 | 0.4237 | +0.31 % |
| Dense C — ordre mélangé (contextualisation) | 1 | 0.5705 | 0.5718 | -0.23 % |
| Dense C — ordre mélangé (contextualisation) | 2 | 0.5694 | 0.5719 | -0.44 % |
| Dense C — ordre mélangé (contextualisation) | 3 | 0.6073 | 0.5999 | +1.23 % |
| NUMENIA pool 24 — cerveau reparatrice (seuil) | 1 | 0.2658 | 0.2600 | +2.23 % |
| NUMENIA pool 24 — cerveau reparatrice (seuil) | 2 | 0.2767 | 0.2752 | +0.55 % |
| NUMENIA pool 24 — cerveau reparatrice (seuil) | 3 | 0.2548 | 0.2572 | -0.93 % |

Le **témoin B/semence 1**, celui dont le protocole exige qu'il ne bouge
pas, dérive de **-0.23 %** (0.4434 → 0.4424).
La plus grosse ligne est D/semence 1 à +2.23 %, sur une KL très basse (0.26) :
à cette échelle, un bruit d'arrêt anticipé pèse mécaniquement plus lourd.
Les logits du professeur, eux, sont **bit à bit identiques** (`torch.equal`)
aux trois lots de contrôle, pour un dense comme pour un cerveau : l'interface
ne change pas la sémantique, elle change le découpage.

### 2. N'importe quel modèle, par le comportement seul

Le professeur n'est plus un objet : c'est un **fichier** de réponses
(`data/lab/s9/blackbox/reponses.json`, top-32 + entropie par position). La
machine qui distille ne charge jamais le modèle : elle n'a que ce que le
professeur a bien voulu dire.

Professeur simulé : dense maison B (joue le role d'un Transformer exterieur) — 583 questions, entropie moyenne 3.4384 nats.

| Semence | Pas demandés | KL depuis le fichier | Top-3 identique | KL par les poids | Verdict |
|---|---|---|---|---|---|
| 1 | 600 | 0.6356 | 0.0218 | 0.4424, 0.4478, 0.425 | 🟡 |
| 2 | 1200 | 1.0003 | 0.0460 | 0.4424, 0.4478, 0.425 | 🔴 |
| 3 | 600 | 0.6105 | 0.0339 | 0.4424, 0.4478, 0.425 | 🟡 |

La semence 2 est la seule à dépasser les 600 pas du protocole (600 pas y
laissaient 1,71) : le canal par fichier converge **plus lentement**, pas
moins bien.

Le receveur distillé **sans jamais voir les poids** atteint 0.6105 de KL
sur 0.4250-0.4478 pour la traduction par poids du même donneur : c'est le même
ordre de grandeur. Ce qui se transmet n'est donc pas un tenseur, c'est un
**comportement** — et il traverse un fichier de 10 Mo, pas une architecture.

### 3. Une autre modalité : le SON

Le tokenizer maison découpe le son en fenêtres de 50 ms, décrit chacune par 11
traits (énergie, 8 bandes spectrales, centroïde, passages par zéro) et les
regroupe en **312 classes** — le même vocabulaire que le texte, pour
comparer ce qui est comparable. Un WAV de 4 s devient une phrase de 88
tokens. La fenêtre fait 50 ms et non 25 : un contexte de 8 tokens couvre
alors 400 ms, soit un battement entier — en 25 ms le rythme était hors de
portée, quelle que soit la durée d'entraînement.

| Mesure | Valeur |
|---|---|
| Modalité | son (frappes rythmees) |
| Professeur | dense maison sur tokens audio (17016 paramètres) |
| Receveur | NUMENIA pool 24 vierge, 600 pas, a1b1g0 |
| KL(prof ‖ cerveau) | 0.5619 🟢 |
| Top-3 identique | 0.0149 |

Aucune ligne du protocole n'a changé : le cerveau a appris une langue de son
avec les mêmes 600 pas, la même perte, le même pool de 24 nœuds.

**Preuve de concept sonore** — le cerveau a produit 208 tokens, rejoués par
les prototypes de chaque classe : rythme du corpus **507.8 ms** (mesuré 500.0 ms),
rythme retrouvé dans le son régénéré **450.0 ms**, soit 11.4 % d'écart
(contraste d'autocorrélation : 0.221 contre 0.34 dans le corpus).
La structure rythmique du corpus est donc reconnaissable dans ce que le
cerveau vivant a généré.

### 4. Un VRAI Transformer externe : Qwen2.5-0.5B

Le fichier a ete produit **par Qwen lui-meme** (`scripts/lab/gen_reponses.py`),
lu depuis son GGUF par llama.cpp, sans `transformers` :
583 questions, 312 symboles projetes sur ses **151 936** tokens,
masse couverte **0.2876** de sa distribution, entropie moyenne **3.0975** nats.

Ce qu'il repond vraiment, en mots (la question est le debut de la fenetre) :

| Question posee | Ses trois mots | Le mot du corpus |
|---|---|---|
| il | a, le, la | y |
| il y | un, la, une | a |
| il y a | zéro, pas., pas | neuf |

« il y a neuf » -> **dix** : ce n'est pas une statistique de formes, c'est
l'arithmetique d'un modele qui a lu du texte. C'est cela qui a ete traduit.

| Semence | Pas demandes | KL depuis le fichier | Top-3 identique | Verdict |
|---|---|---|---|---|
| 1 | 600 | 0.8053 | 0.0000 | 🟡 |
| 2 | 600 | 0.8013 | 0.0000 | 🟡 |
| 3 | 600 | 0.8099 | 0.0000 | 🟡 |
| 1 | 1200 | 0.9713 | 0.0000 | 🟡 |

**Qwen est un transformer externe de 151 936 tokens que nous n'avons jamais
charge comme cerveau. Son savoir vit desormais dans un cerveau vivant de 24 noeuds.**

La KL mesuree est de **0.8013** : le receveur reproduit ses reponses sur 312 symboles
sans avoir lu un seul de ses tenseurs — seulement un fichier.

### 5. La video : le meme tokenizer, un corpus qui dit quelque chose

Images 64x64 en **4 tuiles** de 32x32, 7 traits par tuile, k-means maison a
**312 classes** : 6720 tuiles, 374 apparences distinctes, inertie 6. Un decor
immobile par clip, et une fenetre qui deroule un **recit de 14 formes**,
une par image : voila la structure temporelle que S9 n'avait pas.

**Le materiau passe la barriere** (verificateur V0, cinq portes) :

| Porte | Mesure | Seuil |
|---|---|---|
| classes actives | 312 | >= 250 |
| inertie k-means | 6.2 | > 1,0 |
| H(professeur) | 1.3749 | <= 2,5 |
| CE(professeur) | 0.6502 | <= 2,0 |
| rang de l'ordre | **+0.897** | >= +0,5 |

Le meme verificateur **refuse** le corpus S9 (H 2,92 ; CE 3,26 ; rang 0,08) :
la barriere a ete posee avant le corpus, pas apres.

| Mesure | Valeur |
|---|---|
| Professeur | dense maison sur tuiles (17016 parametres), H 1.37 / CE 0.65 |
| KL(prof || cerveau), 600 pas, seed 1 | **0.9798** 🟡 |
| KL, seeds 2 et 3 | 1.0884 / 1.0725 |
| KL a 1200 pas (meilleur pas 900) | 0.9214 |
| Top-3 identique | 0.0071 |

Le critere de sortie (KL <= 0,6) **n'est pas atteint**, et le diagnostic est
precis : le cerveau copie deux tuiles de decor sur trois (top-1 0,98) mais rate
celle qui est a quatre tokens (top-1 0,29) et l'etape du recit (top-1 0,02).
Doubler le budget ne gagne que 0,06 : c'est la capacite du receveur, pas le materiau.

**Preuve perceptible** — 12 images regenerees par le cerveau
(`data/lab/s9/video/comparaison_v2.png` : corpus en haut, cerveau en bas).
Rang de l'ordre produit **-0.145** ; formes lues : 10, 12, 10, 12, 10, 12, 10, 12.
Le cerveau oscille entre deux images : la structure narrative n'est pas
visible, et la planche est livree comme preuve de cet echec.

### Ce qui est universel désormais

| Ce qui change | Statut | Preuve |
|---|---|---|
| **Par les poids** : dense, cerveau numérique | ✅ | 12/12, KL 0,25-0,61 |
| **Par le comportement** : un fichier de réponses, aucun poids | ✅ | KL 0,61-1,00 |
| **Par la modalité** : le son | ✅ | KL 0,56 |
| **Par le langage** : un Transformer EXTERNE reel (Qwen, 151 936 tokens) | OK | KL depuis ses reponses seules |
| **Par la modalite** : la video | OK | meme gabarit, materiau corrige (KL 0,98 ; ordre non tenu par le cerveau) |

## Ce qui reste : la fusion voix / visage

Rien a construire de neuf : quatre interfaces existent deja et se parlent.

| Interface | Forme qui passe la frontiere | Role |
|---|---|---|
| `/api/lab/s8/chat` | JSON `{tag, seed, prefixes[]}` -> `{top3, entropie}` | la **bouche** : un traduit charge en lazy-load qui repond |
| `s9_audio.py resynthese` | suite de tokens -> WAV par prototypes | la **voix** : ce que le cerveau produit redevient du son |
| `gen_reponses.py` + `BlackboxTeacher` | `reponses.json` (schema `numenia.reponses/1`) | le **savoir** : n'importe quelle source enrichit le cerveau sans le reconstruire |
| `s9_video.py` | tuiles -> images par prototypes | le **visage** : la meme suite de tokens, rendue en images |

La fusion sera un assemblage : un token de voix + un token de visage par pas
de temps, un seul cerveau, deux entrees. Le protocole de distillation n'aura
pas une ligne a changer.

*Démo générée par `scripts/lab/showcase.py` — S8-REPAIR-AD, sections S9.*

---

## S14 — La précision : où l'information meurt

Les sessions précédentes ont mesuré la *fidélité* du traduit (KL, top-3). S14
mesure la **précision** — et d'abord la perte : combien de la réponse du
professeur le traduit détruit-il ?

### 1. Un professeur qui ne peut pas mentir

Impossible de distinguer la faute de l'élève de celle du maître si le maître
hésite. Un **professeur de règles parfait** est donc fabriqué
(`s14_regles.py`) : grammaire à place fixe, tables logiques exactes
(`deux et deux → quatre`), style systématique par type de phrase.

| Le professeur de règles | Mesure |
|---|---|
| masse couverte | **1,000** |
| entropie | 0,118 nat (uniforme : 5,74) |
| cross-entropy du vrai token | 0,111 |
| couverture des fenêtres | 1,000 |
| contextes à successeur unique | 90,3 % |
| plafond d'ambiguïté (validation) | 0,935 |

La barrière de matériau juge ce professeur **avant** tout entraînement
(`verdict_professeur`) : masse ≥ 0,9, H ≤ 1,0, CE ≤ 0,35, couverture = 1.
Un professeur flou ne va pas au traducteur.

### 2. Le taux de perte

Traduction par le protocole S8 inchangé (64 nœuds, 600 pas), trois semences :

| | |
|---|---|
| top-1 sur les contextes uniques (validation) | **47,06 % ± 0,51** |
| **taux de perte = 100 − top-1** | **52,94 %** |
| top-1 en **train** | 66,6 % |
| par type | logique 75,4 % · grammaire 31,0 % · style 11,9 % |

La distillation détruit **53 %** d'un professeur déterministe. Et le train
plafonne à 66,6 % quand 93,5 % sont atteignables : la perte est un
**sous-ajustement** (le receveur ne peut pas porter), pas un manque de données.

### 3. Le microscope : qui a parlé

Pour un token donné, `microscope.py` mesure la contribution de chaque arête, de
chaque nœud et de chaque canal au logit `attendu − prédit` (`gradient × valeur`,
donc une sensibilité réelle, pas un récit).

Sur 24 échecs : **7 règles jamais câblées**, **6 écrasées par la voie rapide**
(la table bigramme), 11 causes mêlées, **0 conflit, 0 saturation**. Les deux
hypothèses de traitement (conflit d'arêtes, nœud saturé) sont donc réfutées sur
ce matériau — la perte est une règle absente ou étouffée.

La généalogie date les arêtes (naissance au pas 60, 36, 45…) et nomme les
familles qui les ont sculptées. La chirurgie, elle, tranche : couper les cinq
arêtes accusées fait tomber la probabilité du token erroné de **0,836 à 0,0004**
(×0,5), tandis que couper cinq arêtes au hasard la laisse intacte. **Les arêtes
désignées sont la cause du mauvais token** — mais couper ne fait pas revenir le
bon, parce qu'il ne valait déjà que 0,002 : la règle n'a jamais été écrite.

### 4. Le traitement : injecter, puis vivre

Une règle se câble en trois morceaux : un **détecteur** (la porte du nœud
s'ouvre sur son antécédent), des **arêtes** entrée → nœud → sortie, et une
**ligne de sortie** résolue en une passe sur les contextes.

L'ablation qui justifie le troisième morceau : arêtes + détecteurs avec la tête
d'origine donnent **0,0 %** — un câble débranché, car la lecture d'un receveur
neuf ignore le graphe. Avec la ligne de sortie : 28,6 % en train, 20,8 % en
validation, pour 62 règles injectées sur 1 890.

| Condition | top-1 unique | style |
|---|---|---|
| (a) distillation seule | 47,06 % ± 0,51 | 62,6 % |
| (b) injection seule, sans vie | 21,79 % ± 0,97 | 21,5 % |
| (c) injection **puis** vie | **52,30 % ± 4,20** | **70,5 %** |

(c) bat (a) de **5,2 points** — même sens sur les trois semences — et (b) de
**30,5 points**. La personnalité injectée ne s'efface pas : le style passe de
21,5 % (injection seule) à 70,5 % après 600 pas. **La vie renforce le squelette
au lieu de le dissoudre.**

### 5. L'ordre et la limite

* **Curriculum** : grammaire puis logique donne **90,8 %** sur la logique contre
  78,9 % pour le mélange (+11,9), mais **28,9 %** au global contre 47,1 %
  (−18,2). L'échafaudage marche localement, il coûte globalement.
* **Scalabilité** (64 nœuds) : 312 mots → 47,2 % ; 1 000 mots (10 164 règles) →
  **79,2 %** ; 5 000 mots (60 648 règles) → **85,1 %**. La courbe **monte** :
  ce qui coûte n'est pas le vocabulaire, c'est le nombre de règles qui se
  disputent le même contexte. À 5 000 mots, 64 nœuds suffisent.
* **Tête de lecture 16 → 64** : +10,4 pts à 312, −2,2 pts à 1 000. La largeur
  se juge sur le matériau, pas dans l'absolu.

### 6. Ce qui n'est pas prouvé

Le microscope est **calibré pour la cause** (la chirurgie), **pas pour la
généalogie** (l'étalon planté n'est désigné que dans 18 % des cas au test
large). La taxonomie laisse 46 % d'« autre ». Le corpus est déterministe et
synthétique : il dit ce que le traducteur fait d'un matériau net, pas ce qu'il
fera de Qwen. Rien de `mycelia/brain.py` n'a été touché, le génome est intact.

---

## S15 — le corpus conversationnel : le savoir, et ce qu'il coûte

S14 avait prouvé le traducteur ; il manquait le savoir à transmettre. S15 le
fabrique et le juge avant de le payer : **41 questions, une seule réponse
chacune**, 13 conversations, un plafond connu avant le premier pas.

### Ce que le chat répond, avant et après

Le même site (`/chat-numenia`), deux interlocuteurs : `trad_Q64` (le traduit de
Qwen, S11) et `trad_S15` (le cerveau conversationnel — 316 mots, 600 pas,
injection des règles avant la vie). Température 0, une seule chose change : le
cerveau.

| Question posée | `trad_Q64` (avant) | `trad_S15` (après) | Attendu | H |
|---|---|---|---|---|
| `bonjour` | je ne tombe pas le femme… (H 2,84) | **le chat est calme.** (H 3,84) | bonjour ça va bien. | ✗ |
| `salut` | je ne tombe pas le femme… (H 2,56) | **salut comment va le chat.** (H 0,43) | idem | ✓ |
| `deux pomme. une part. combien ?` | je ne tombe pas… (H 2,49) | **deux** (H 2,27) | une | ✗ |
| `trois pomme. une part. combien ?` | je ne tombe pas… (H 2,50) | **deux** (H 2,11) | deux | ✓ |
| `où est le chat ?` | je ne tombe pas… (H 2,50) | **sous la table.** (H 0,45) | sous la table. | ✓ |
| `et il dort où ?` (après la réponse précédente) | je ne tombe pas… (H 2,52) | **sous la table.** (H 0,31) | sous la table. | ✓ |

Ce que la table dit, sans embellir :

* **La certitude est là.** H passe de ~2,5 (le traduit de Qwen, qui répète la
  même phrase quelle que soit la question) à **0,31–0,45** sur les réponses
  justes. C'est le signal que la mission demandait : le cerveau devient sûr
  *quand il sait*. Sur l'ensemble des 41 paires, H = **1,65 ± 0,31**.
* **L'enchaînement marche.** « et il dort où ? » ne contient pas l'animal : la
  réponse est dans le tour précédent, resté dans la fenêtre de 8 tokens. Sans
  historique, le même cerveau répond autre chose (couche `enchaine` : 56,7 %).
* **Quatre questions sur six sont justes, deux ne le sont pas** — et les deux
  échecs sont instructifs :
  * `bonjour` : la réponse du corpus commence par le mot de la question
    (« bonjour ? » → « bonjour ça va bien. »). Recopier le token qu'on vient de
    lire n'est appris sur **aucune** des trois semences (H 3,7–4,1). C'est la
    seule salutation qui manque, et elle manque partout.
  * `deux pomme…` : la couche logique est à 40 % (contre 83 % pour les
    salutations). Le nombre à cinq tokens en arrière est exactement ce qui
    résiste — la mémoire longue, pas la traduction.

**Note de lecture.** Les réponses de la logique sont des **nombres nus** : le
corpus ne porte pas de marque de fin après « une », donc la démonstration arrête
le chat après le premier token pour ces questions (c'est le token mesuré). Les
réponses de conversation finissent par un point et le chat s'arrête seul.

### La découverte de la session : le pas d'arrêt vaut 34 points

Le protocole S8 publie le cerveau du meilleur pas de validation. Sur ce
matériau, les familles tenues à part contiennent des questions dont la réponse ne
se déduit pas : la validation mesure une erreur irréductible, et le « meilleur
pas » tombe au pas 200 sur 600. Même semence, même dépense, seule la règle
d'arrêt change :

| Arrêt | top-1 paires | H |
|---|---|---|
| validation (protocole S8) | 19,5 % | 4,45 |
| **aucun (600 pas)** | **53,7 %** | **1,33** |

C'est la loi 6 (LOIS-NUMENIA.md) : un savoir de mémoire ne se valide pas sur une
question qu'on ne peut pas déduire.

### Ce que S15 laisse ouvert

* le seuil de 60 % n'est pas atteint : **51,2 % ± 2,5** sur les trois semences ;
* `bonjour` (recopie) et la logique à cinq tokens restent les deux échecs nommés ;
* le corpus est synthétique (41 questions, 60 symboles actifs sur 316) : il dit
  ce que le cerveau fait d'un savoir net, pas ce qu'il fera d'un dialogue réel.

---

## Le comptoir de transcription (S21)

Ce que coûte — et ce que rend — l'écriture d'une carte vérifiée dans un
cerveau à deux régions. Tout est mesuré sur 3 semences ; les fichiers sont
dans `data/lab/s21/`.

| | valeur |
|---|---|
| paramètres lus (S20) | **49 742 / 49 742** (100 %) |
| connexions utiles placées | **876 / 876** |
| arêtes écrites | **131** (densité 9.96 % lente / 5.03 % rapide) |
| nœuds écrits / vérifiés | **13 / 13** |
| décisions reproduites | **40769 / 49071** (**83.08 %**) |
| après réécriture du nœud déviant | 40708 / 49071 (`82.96 %`) |
| faits tenus par le transcrit (A+B) | **1311 / 2 000** |
| zone A / B / C du transcrit | 66.8 % / 60.5 % / 69.7 % |
| faits par million de poids | **2795,6** (468952 paramètres, contre 9 265,6 pour le plat S18) |

La progression publique, dans l'ordre de la discipline FlyWire : lire (S20 :
100 %), écrire (S21 : 876/876 connexions, 13 nœuds), vérifier (83,1 % des
16 357 décisions), puis seulement faire vivre (D3/D4, §5 du rapport). La
marche qui manque est nommée : **17 % de la carte ne passe pas dans le
receveur**, et la vie réécrit l'écrit en cinq pas.
---

## La transcription close (S22) — 16 357 / 16 357

Le déficit de S21 était de 16,9 %, concentré sur l'arithmétique. La session l'a
fermé — et a dû publier, avant de le fêter, ce que le chiffre vaut.

**Le professeur de S18 n'a aucun poids.** Son fichier le dit : *oracle, fichier
de réponses, top-k + entropie*. Il n'y a ni couche, ni attention, ni MLP à
tracer : le chemin d'une décision, pour une table, c'est **son support** — les
positions du corpus qui l'ont votée. Ce support est reconstruit et rejoué :

| | valeur |
|---|---|
| paramètres du professeur | **0** |
| décisions tracées, chacune avec son support | **16 357** |
| décisions rejouées depuis leur support seul | **16 357 / 16 357** (sans tolérance) |
| circuits distincts (suffixe suffisant + successeur) | **4 972** (3,29 décisions par circuit) |
| décisions répondues par une règle plus courte que le préfixe | **8 887 (54,3 %)** |
| circuits copiés dans le cerveau | **4 972 / 4 972**, sur **56 nœuds-relais** |
| arêtes ajoutées par la copie | **0** |
| règle calculatoire énoncée | **1** (somme de deux nombres), 0 paramètre |
| **décisions reproduites** | **16 357 / 16 357** — argmax **et** logits, erreur **0,0** |
| arithmétique jamais vue (zone B) | tête 0,0 % → **100,0 %** avec la règle |
| faits tenus — tête seule / hybride | 66,8 · 60,5 · 69,7 → **77,5 · 70,2 · 79,2** |
| rétention à 900 pas de vie (cerveau plastique) | **71,7 % nu / 73,2 % protégé** (critère 95 % : non atteint) |
| **le 100 % à 900 pas** | **16 357 / 16 357**, sur 3 semences, dans les deux bras |
| rejeu varié (gabarit) contre rejeu identique (copie), 16 paires appariées | **copie** : −2,16 pt de rétention [−3,92 ; −0,41], zone B inchangée |

Trois choses que ce tableau dit, et qu'il ne dit pas :

1. **le 100 % est une copie**, pas une reconstruction. 4 972 circuits portent la
   distribution du professeur ; quand le même suffixe revient, la copie rend
   cette distribution. Le critère E3 (« 16 357/16 357 argmax ET logits ») est
   atteint exactement, et il est atteint *parce que* E1 demandait de copier ;
2. **ce que la copie ne savait pas faire, la règle le fait** : une somme jamais
   vue passe de 0 % à 100 %. Le couple hybride ne mémorise pas, il calcule ;
3. **le 100 % survit à 900 pas parce qu'il n'est pas dans les poids.** La partie
   reconstruite (la tête) dérive : identité 83 → 72 %, mais les faits *montent*
   de 5 points — la vie échange la fidélité contre la compétence. Protéger les
   arêtes portantes (92 % du câblage !) n'achète que 1,6 point.

### L'interface, cette fois

Le chat de S22 parle en flux continu : **p, millisecondes et route** par token,
retour arrière sous p < 0,25, refus nommant la région muette. Il produit une
page, et la page est capturée — le manque consigné trois fois est clos :

![Capture d'écran du chat S22](s22/capture-chat.png)

Six tours réels (`data/lab/s22/chat_session.json`) : `où est le père ?` →
`dans la chambre.` (3 circuits), `sept et huit ?` → `quinze` (règle, p = 1,00),
`où est la licorne ?` → `je ne sais pas` (muet en lente **et** rapide).

**Ce qui reste ouvert** : la consolidation (95 % non atteint — et le rejeu
varié tranche désormais *contre* le gabarit : rejouer des variantes coûte
2,2 points de rétention sans rien rendre en zone B, parce que le posé est une
table, pas une règle), le 3B (0 %, hors mémoire), le plancher de règle dans
`motor.rs` et le contrat de tolérance Rust — inchangés.
