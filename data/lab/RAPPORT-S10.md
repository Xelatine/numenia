# RAPPORT S10 — VIDÉO STRUCTURÉE, LOIS GRAVÉES, PLAN DE FUSION

**Mission** : refaire la vidéo avec un corpus structuré, graver les lois du
projet, préparer l'assemblage voix/visage sans l'implémenter.

**Verdict en trois lignes.**

1. **Le matériau n'est plus le problème** : le corpus v2 passe les cinq portes
   du vérificateur (H(professeur) 1,37 ; CE 0,65 ; rang de l'ordre **0,897** ;
   312 classes actives ; inertie 6,2) là où S9 était refusé (H 2,92 ; CE 3,26 ;
   rang 0,08).
2. **La machine l'est devenue** : le même protocole S8 (pool 24, 600 pas) passe
   de **KL 1,5138 à 0,9798** — mieux, mais pas ≤ 0,6. Doubler le budget (1200
   pas, meilleur pas 900) ne gagne que 0,06 : le plafond est la capacité du
   receveur, pas l'optimisation.
3. **Les lois sont gravées** : non-renormalisation et vérificateur de matériau
   sont des tests nommés (`test_chain` 12/12) ; la pression mémoire est une
   règle d'environnement ; la constitution est `data/lab/LOIS-NUMENIA.md`.

---

## 1. PHASE 1 — La vidéo : un corpus qui a quelque chose à dire

### 1.1 Le diagnostic d'abord (V0)

Le vérificateur de matériau (`scripts/lab/verificateur_materiau.py`) est écrit
**avant** le nouveau corpus, avec ses cinq seuils, et il sert de barrière :
`distille` l'appelle entre l'entraînement du professeur et la création du
receveur. Un corpus refusé lève `SystemExit`.

| Mesure | S9 (re-mesuré) | v2 | Seuil |
|---|---|---|---|
| classes actives / 312 | 312 | **312** | ≥ 250 |
| inertie k-means | 270,61 | **6,2** | > 1,0 |
| H(professeur) | 2,9161 | **1,3749** | ≤ 2,5 |
| CE(professeur, vrai token) | 3,2624 | **0,6502** | ≤ 2,0 |
| rang de l'ordre (transitions) | 0,081 | **0,897** | ≥ +0,5 |
| **verdict** | **refusé** | **accepté** | |

> *Note de mesure.* Le diagnostic publié en S9 valait H 3,15 / CE 4,68 ; il avait
> été mesuré sur une validation qui **traverse deux clips**. Re-mesuré sur des
> fenêtres alignées (loi 4), S9 vaut 2,92 / 3,26 — reste refusé, et la
> conclusion ne change pas : le corpus ne portait pas d'ordre apprenable.

### 1.2 Ce que le corpus v2 change, point par point

| Échec S9 | Réponse v2 | Effet mesuré |
|---|---|---|
| « 129 classes sur 312, inertie 0 » | 120 décors distincts (motif × période × niveau × luminosité) et, dans chaque tuile de décor, un repère de **taille** variable (une position ne se voit pas dans sept traits de tuile) | 6720 tuiles, **374 apparences distinctes**, 312 classes actives, inertie 6,2 |
| « le bruit tient lieu de variété » | aucun bruit ; la variété vient de paramètres de clip stables, la scène est une fonction déterministe de l'index | le même index redonne exactement les mêmes images ; le professeur atteint CE 0,65 (S9 : 4,24) |
| « la métrique regarde l'objet, pas le décor » | la métrique de sortie est le **rang de l'ordre** des images | rang du matériau **+0,897** (S9 : 0,08) |
| objet de 10 px indiscernable | une **fenêtre** de 32×32 qui affiche une forme pleine (carré de 8 à 21 px, encre 0,95 sur papier 0,10) | l'état est lisible par les sept traits ; deux états ne partagent jamais une classe |
| suite sans règle | un **récit** fixe de 14 formes (permutation arbitraire), parcouru depuis un départ propre à chaque clip | douze transitions à retenir, pas d'arithmétique : le professeur passe de 1,7 nat à **0,43** sur la forme suivante |

Le décor est immobile dans un clip ; la quatrième tuile change à chaque image.
Un contexte de 8 tokens couvre deux images entières : la forme courante et la
précédente sont dans la fenêtre, comme un battement tenait dans 400 ms de son.

### 1.3 Mesure de fidélité — protocole S8 inchangé

Pool 24 vierge, a1b1g0, 600 pas, KL(prof ‖ cerveau) :

| Semence | KL | top-3 identique | Verdict |
|---|---|---|---|
| 1 | **0,9798** | 0,0071 | 🟡 |
| 2 | 1,0884 | 0,0014 | 🔴 |
| 3 | 1,0725 | 0,0114 | 🔴 |
| 1, **1200 pas** | **0,9214** (meilleur pas 900) | 0,0214 | 🟡 |
| *S9, pour mémoire* | *1,5138* | *0,0891* | *🔴* |

Le critère de sortie (KL ≤ 0,6) **n'est pas atteint**. Ce n'est pas un retour au
vérificateur : le matériau est accepté et le professeur le prédit à 0,65 nat.
Le déficit est localisé.

### 1.4 Diagnostic précis du déficit restant

KL par position dans la fenêtre (7 positions prédites), cerveau seed 1 :

| Position | Ce qu'il faut prédire | KL | top-1 |
|---|---|---|---|
| 0 | décor, tuile 1 (copie) | 0,608 | 0,98 |
| 1 | décor, tuile 2 (copie) | 0,569 | 0,95 |
| 2 | forme de la 1re image de la fenêtre | 0,173 | 0,01 |
| 3 | décor, tuile 0, **quatre tokens en arrière** | **2,442** | **0,29** |
| 4 | décor, tuile 1 (copie) | 0,645 | 0,99 |
| 5 | décor, tuile 2 (copie) | 0,573 | 0,97 |
| 6 | **la forme suivante du récit** | **1,848** | **0,02** |

Trois lectures.

* Le cerveau **copie** deux des trois tuiles de décor (positions 4 et 5, top-1
  ≈ 0,98) mais rate la tuile 0, qui se trouve quatre tokens en arrière
  (position 3, top-1 0,29) : son état de 24 nœuds porte deux à trois tokens,
  pas quatre.
* Il **ne franchit pas** l'étape du récit (position 6, top-1 0,02) : la table de
  quatorze transitions est apprise par le professeur (CE 0,43 sur cette
  position) mais pas par le receveur.
* Même quand il a raison, il est **trop plat** : KL 0,6 sur des positions
  copiées correctement à 98 %. Le plancher de KL n'est donc pas 0 même sur le
  facile, avec une tête de 312 classes sur 24 nœuds.

Doubler le budget (1200 pas, meilleur pas 900) ne rend que **0,06** : ce n'est
pas un problème d'optimisation. La position 2 (0,17 de KL, top-1 0,01) est
informatrice pour personne — la forme d'ouverture d'une fenêtre est imprévisible
par construction, cerveau comme professeur : elle dilue la moyenne, elle ne
l'explique pas.

### 1.5 Re-synthèse (V3)

`data/lab/s9/video/comparaison_v2.png` : corpus en haut (14 images), cerveau en
bas (12 images régénérées par prototypes, génération en argmax).

| Mesure | Valeur |
|---|---|
| images régénérées | 12 |
| rang de l'ordre produit | **−0,145** |
| distance moyenne à l'image appariée | 0,08608 |
| formes lues | **10, 12, 10, 12, 10, 12…** (oscillation de période 2) |

La structure narrative **n'est pas visible** : le cerveau produit une
alternance de deux images au lieu du récit. C'est cohérent avec la position 6
(top-1 0,02) : il a appris le décor et deux images, pas la suite. Le PNG est
livré comme preuve de l'échec, pas comme preuve du succès.

### 1.6 Quatre mesures fausses trouvées en chemin (aucune ne venait du cerveau)

Ces quatre défauts sont la matière de la loi 4 ; ils sont corrigés et écrits.

1. **Validation à cheval sur deux clips** (`tokens[cut-9:]`) : CE 5,97 pour une
   perte d'entraînement de 0,84. Le « meilleur état » restauré était un modèle
   quasi non entraîné — le diagnostic accusait le corpus d'un défaut de fenêtre.
2. **Cible de CE décalée d'un pas** (`y[:, 1:]` au lieu de `y[:, :-1]`) :
   CE 6,45 là où la vraie cross-entropy valait 0,68.
3. **Génération glissant d'un token** : la tuile 1 occupe la position 0, le
   modèle est hors distribution ; la suite part au hasard alors que la
   prédiction forcée des mêmes tokens coûte 0,18 nat. Correctif :
   `fenetre_aliginee` (glissement par images entières). La re-synthèse de S9
   avait le même défaut.
4. **Cycle de 12 formes dans un clip de 14 images** : les images 0 et 12 sont
   identiques, l'appariement préfère la première, et le rang tombe à 0,16 pour
   une génération **exacte**. Correctif : un récit de 14 formes, aucune image
   répétée (rang du matériau 0,897).

---

## 2. PHASE 2 — Les lois gravées

`data/lab/LOIS-NUMENIA.md` (constitution) : cinq articles, chacun avec preuve,
code et test.

| Loi | Portée | Gardée par |
|---|---|---|
| 0 | inviolables (pas de pip, génome `ffa53e10…`, `mycelia_*`, zéro `strict=False`, témoin B/seed1) | vérifications de fin de session |
| 1 | **aucune renormalisation du professeur** | `Projection.projeter` (brut + couverture), `BlackboxTeacher` (plancher explicite) ; test **`test_no_renormalization_of_teacher`** |
| 2 | **un corpus entre mesuré, pas parce qu'il existe** | `verificateur_materiau.py::barriere`, appelée par `distille` ; test **`test_material_verifier_gates_corpus`** |
| 3 | **un symptôme d'environnement ne se corrige pas dans le code** | règle opératoire (mémoire, interpréteur), aucun code de secours |
| 4 | **une fenêtre ne traverse jamais deux scènes** | `FluxCorpus`, `fenetre_aliginee`, `RECIT` ; prouvée par le vérificateur |

Le test de la loi 1 vérifie les deux formes légales et échoue sur les trois
dérives mesurées (somme ramenée à 1, couverture oubliée, top-k gonflé). Le test
de la loi 2 vérifie les deux issues : un corpus à grammaire déterministe est
accepté, du hasard est refusé, et `barriere` bloque.

---

## 3. PHASE 3 — Préparer l'assemblage (carte → plan)

`data/lab/PLAN-FUSION.md` décrit la séquence d'allumage **sans rien
implémenter** :

| Étage | Frontière | Test | État |
|---|---|---|---|
| 1. savoir | `data/lab/s8/<tag>.pt` → `/api/lab/s8/chat` | `top3` non vide, quatre donneurs prêts | **existe, tourne** |
| 2. bouche | tokens du corpus (`vocab.json`) | identifiants dans `[0,312)`, KL publiée tenue | **existe** (test nommé à ajouter) |
| 3. voix | `s9/audio/prototypes.npz` → `resynthese.wav` | période 450 ms contre 507,8 attendus (11 %) | **mesuré** (KL 0,56) |
| 4. visage | `s9/video/v2/prototypes.npz` → `comparaison_v2.png` | rang ≥ +0,5 **côté cerveau** | **fonctionne, non validé** (rang −0,145) |

Aucune ligne de `webchat.py` n'a été touchée, aucun endpoint de fusion n'existe :
la fusion appartient au système voix + visage parallèle.

---

## 4. Vérifications

| Vérification | Résultat |
|---|---|
| `py_compile` (fichiers touchés) | OK |
| `test_chain.py` | **12/12** (10 contrats S7 + loi 1 + loi 2), 25,8 s |
| génome de Nyra | `md5` = `ffa53e100c1d4f642a0290517d99f856` (inchangé) |
| `grep` `strict=False` | 0 occurrence exécutable |
| `grep` `pip install` | 0 commande exécutable (les mentions sont documentaires) |
| mémoire avant les gros jobs | 15,7 Go libres / 10,8 Go de commit — aucun symptôme DLL |
| témoin B/seed1 | protocole S8 inchangé, `test_chain` C5 (mesure F) passe ; aucune dérive de code du chemin B |

---

## 5. Limites et suites

**Ce que S10 prouve.** Le matériau était bien le verrou : le même protocole
passe de 1,51 à 0,98 de KL, et le professeur lit le récit à 0,65 nat avec un
rang de 0,90. Les quatre bugs de mesure trouvés en chemin (fenêtre, cible,
glissement, cycle) expliquent une partie des chiffres publiés en S9.

**Ce que S10 ne prouve pas.** Un cerveau de 24 nœuds ne reproduit pas une cible
de 312 classes : il copie deux tuiles sur trois, rate celle qui est à quatre
tokens, et ne franchit pas l'étape du récit. Avec le protocole gelé, la KL
plancher reste autour de 0,9.

**Pistes, dans l'ordre du coût.**

1. **Réduire le vocabulaire effectif** : 120 décors × 3 tuiles imposent 312
   sorties. Trois décors partagés (36 classes de décor + 14 formes) donneraient
   au receveur une chance réelle — mais le vérificateur exige ≥ 250 classes
   actives : c'est la porte à réviser *en connaissance de cause*, pas à
   contourner.
2. **Changer d'unité de prédiction** : deux tuiles par image (contexte = 4
   images) ou images de 28 px, comme prévu de longue date ; cela change le
   protocole, donc re-mesure du témoin B/seed1 obligatoire.
3. **Pool 32** (396 arêtes) pour la modalité vidéo seulement, avec la même
   mesure de plafond que S5.
4. **Le corpus de 2 minutes** de la fusion voix-visage reste à enregistrer :
   c'est la seule pièce du plan qui n'existe pas encore.
