# 09 — Transformer-XL

**Famille :** transformeur décodeur avec **récurrence de segment** (mémoire de contexte).
**Taille :** 148,1 M (calculés depuis la configuration : vocabulaire WT103 de 267 735, 16 couches, 410, 10 têtes, tête de 41, FFN 2 100) ; `tgt_len` 150, `mem_len` 150 dans le script WT103 de base.
**Licence vérifiée :** **Apache-2.0** — dépôt `kimiyoung/transformer-xl`, commit `44781ed21dbaec88b280f74d9ae2877f52b492a5`, fichier `LICENSE` (11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`), lu le 2026-12-05. Usage commercial, modification et redistribution autorisés ; notice et grant de brevet.
**Mécanismes spéciaux :** attention relative, récurrence de segment (cache d'états cachés), softmax adaptatif, embeddings adaptatifs.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** `kimiyoung/transformer-xl@44781ed` — `pytorch/mem_transformer.py`, `pytorch/train.py`, `pytorch/run_wt103_base.sh`, `pytorch/utils/vocabulary.py`, `pytorch/README.md`, `README.md`, `LICENSE`. Aucun poids téléchargé. Le vocabulaire WT103 exact n'est pas dans le dépôt (le script `getdata.sh` le construit) : la valeur 267 735 est celle de la reproduction publique `transfo-xl-wt103`, utilisée pour le calcul de taille — approximation nommée.

## A1 — Entrée : le tokeniseur

- **Comment :** tokenisation **au niveau du mot**, pas de sous-mot. Le vocabulaire est construit sur WikiText-103 (`pytorch/utils/vocabulary.py`, `train.py` : `args.n_token = ntokens`).
- **Taille :** 267 735 dans la reproduction publique ; le dépôt officiel ne publie pas le fichier de vocabulaire, il le construit depuis le corpus — approximation nommée.
- **Entraîné sur quoi :** WikiText-103 (et d'autres jeux dans les scripts : enwik8, text8, lm1b).
- **Contexte :** segments de 150 tokens, mémoire de 150 tokens ; la longueur effective dépend du nombre de segments lus.

## A2 — Sens : les embeddings

- **Dimensions :** 410 ; embeddings **adaptatifs** (`AdaptiveEmbedding`, `div_val`), avec projection de sortie liée (`tie_weight`).
- **Similarité :** pas de positions absolues ; l'attention relative encode la distance entre tokens (`RelPartialLearnableMultiHeadAttn`). Le sens dépend du contexte courant **et** de la mémoire des segments précédents.
- **Comment le sens s'y forme :** prédiction du jeton suivant sur WikiText-103, avec un contexte étendu par récurrence.
- **Poids liés :** oui, la sortie réutilise les embeddings (avec softmax adaptatif).

## A3 — Connexions : le mécanisme

- **Mécanisme :** attention causale multi-têtes avec **positions relatives**. `RelPartialLearnableMultiHeadAttn` calcule `AC` (contenu-contenu) + `BD` (contenu-position) + biais globaux (`r_w_bias`, `r_r_bias`), puis `_rel_shift` pour aligner les positions.
- **Récurrence de segment :** à chaque segment, le modèle met en cache les états cachés des couches (`new_mems`) et les utilise comme mémoire pour le segment suivant (`mems`). `_update_mems` conserve les `mem_len` derniers états, **détachés** (pas de gradient à travers la mémoire).
- **Profondeur :** 16 couches, 10 têtes, tête de 41 ; FFN 2 100 ; résidu et LayerNorm.
- **Comment les connexions se forment à chaque entrée :** chaque token attend au segment courant et à la mémoire des segments précédents ; le graphe s'étend au-delà de la fenêtre locale sans recalculer tout le passé.
- **Coût :** O((tgt_len + mem_len)²) par segment, pas O(n²) sur tout le document.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir est dans les paramètres ; la mémoire de segment est une mémoire de travail.
- **Mémoire fraîche :** cache d'états cachés par couche, `mem_len` tokens, détaché ; pas de base externe.
- **Traitement du neuf :** le segment nouveau est traité avec la mémoire du précédent ; **aucun poids ne change**.
- **Oubli :** la mémoire est bornée à `mem_len` ; au-delà, les états les plus anciens sortent.

## A5 — Entraînement : les phases

- **Pré-entraînement :** prédiction du jeton suivant sur WikiText-103 (ou enwik8/text8/lm1b selon le script) ; objectif standard.
- **Affinage :** possible, mais le dépôt est centré sur le pré-entraînement et l'évaluation.
- **Plasticité :** nulle à l'inférence ; la mémoire change, les poids non.
- **Reproductibilité :** code ouvert, données publiques (WikiText-103) ; les scripts fournissent les hyperparamètres.

## A6 — Génération : l'inférence

- **Prédiction séquentielle :** oui, autoregressive, segment par segment ; la mémoire est passée au segment suivant.
- **Décodage :** échantillonnage (température/top-k) dans le code d'évaluation ; softmax adaptatif pour le calcul des logits.
- **Sortie :** distribution sur le vocabulaire WT103 à chaque pas.
- **Contexte :** la mémoire permet de dépasser 150 tokens sans recalculer tout le document, mais elle reste bornée.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les cartes d'attention sur le segment courant et la mémoire ; on peut voir **quels états mémorisés** ont pesé.
- **Ce qui manque :** la mémoire est un état caché, pas une origine ; aucun compteur par tâche ; aucune distinction monde/règle/session.
- **Loi 9 :** non satisfaite. La mémoire est un vecteur, pas un registre d'origines.
- **Verdict :** Transformer-XL **disqualifié comme cerveau entier** par A7. La récurrence de segment reste un candidat de mémoire bornée.

## Ce que Numenia peut en apprendre

- La mémoire de segment : étendre le contexte sans recalculer tout le passé.
- Les positions relatives : encoder la distance plutôt que la position absolue.
- Le softmax adaptatif : un coût de sortie réduit pour un grand vocabulaire.

## Ce qu'il ne peut pas porter

- Les origines : la mémoire est un état, pas une provenance.
- Le sous-mot : tokenisation au mot, vocabulaire énorme, mots inconnus.
- La modernité : 2018, pas de RoPE/GQA/SwiGLU.
- La mémoire durable : `mem_len` est borné et détaché.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidat : récurrence de segment (test de mémoire bornée). Transformer-XL est **classé 2e** en A3 (mémoire de segment, mais ancien) et **2e** en A4 (mémoire bornée, mais pas de recall exact).
