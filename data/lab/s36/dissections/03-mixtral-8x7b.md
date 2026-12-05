# 03 — Mixtral 8x7B

**Famille :** transformeur décodeur seul, **mélange d'experts sparse** (MoE).
**Taille :** 46,57 Md de paramètres au total, **12,75 Md actifs** par token (calculés depuis `config.json` : 32 couches, 4 096, 32 têtes, 8 têtes K/V, 8 experts, top-2, FFN 14 336, vocab 32 000). Le nom « 8x7B » ne signifie pas 56 Md : chaque expert n'est pas un modèle de 7 Md ; le total publié par Mistral est 46,7 Md, les 12,9 Md actifs sont cohérents avec le calcul.
**Licence vérifiée :** **Apache-2.0** — dépôt `mistralai/mistral-inference`, commit `9eaeb91c17450e09021b6065a1d5cc69876507c8`, fichier `LICENSE` (11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`), lu le 2026-12-05. Poids HF `mistralai/Mixtral-8x7B-v0.1@fc7ac946`, licence déclarée `apache-2.0`. Usage commercial, modification et redistribution autorisés ; notice et grant de brevet. **Le dépôt de code est archivé** (lecture seule) — écart nommé, sans effet sur la licence.
**Mécanismes spéciaux :** routeur top-2 sur 8 experts par couche, experts SwiGLU, GQA, RoPE, cache KV.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** `mistralai/mistral-inference@9eaeb91` — `src/mistral_inference/moe.py`, `transformer.py`, `transformer_layers.py`, `cache.py`, `generate.py`, `rope.py`, `README.md`, `LICENSE`. Poids HF `mistralai/Mixtral-8x7B-v0.1@fc7ac946` : `config.json`, `tokenizer_config.json`, `README.md` ; aucun poids téléchargé.

## A1 — Entrée : le tokeniseur

- **Comment :** SentencePiece de type Llama (`tokenizer_class: LlamaTokenizer`), avec BOS/EOS/UNK/PAD et un vocabulaire de 32 000 jetons (`tokenizer_config.json`, `config.json`).
- **Taille :** 32 000 jetons ; embedding 32 000 × 4 096.
- **Entraîné sur quoi :** corpus multilingue de Mistral ; la composition n'est pas publiée dans la carte — approximation nommée.
- **Contexte :** 32 768 jetons (`max_position_embeddings`), fenêtre glissante `null` dans cette version.

## A2 — Sens : les embeddings

- **Dimensions :** 4 096 ; embeddings **non liés** (`tie_word_embeddings: false`) : la projection de sortie est une matrice distincte.
- **Similarité :** produit scalaire contextualisé ; RoPE applique une rotation aux Q/K (`src/mistral_inference/rope.py`), donc la position est relative et le sens dépend du voisinage.
- **Comment le sens s'y forme :** prédiction du jeton suivant ; les experts se spécialisent statistiquement, mais aucune étiquette sémantique n'est attachée à un expert.
- **Poids liés :** non.

## A3 — Connexions : le mécanisme

- **Mécanisme :** attention causale GQA (32 têtes Q, 8 têtes K/V, tête de 128) **plus** un MoE dans le bloc FFN.
- **Routage :** `MoeLayer.forward` (`src/mistral_inference/moe.py`) calcule `gate_logits = gate(x)`, prend les **2 plus grands** (`torch.topk`), normalise leurs poids par softmax, puis additionne la sortie des experts sélectionnés, pondérée. Les 6 autres experts ne sont pas exécutés pour ce token.
- **Bloc :** RMSNorm → attention → résidu → RMSNorm → MoE → résidu. Chaque expert est un SwiGLU (`w2(silu(w1(x)) * w3(x))`).
- **Comment les connexions se forment à chaque entrée :** deux niveaux : l'attention choisit les tokens, le routeur choisit les experts. Le choix du routeur est recalculé à chaque token et à chaque couche ; les poids sont gelés.
- **Coût :** 46,57 Md de paramètres stockés, 12,75 Md actifs par token ; l'attention reste O(n²) sur 32 k.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir est réparti dans les 8 experts et l'attention ; il n'y a pas de base externe.
- **Mémoire fraîche :** cache KV par couche (`cache.py`), éphémère ; 32 k de contexte.
- **Traitement du neuf :** le texte nouveau est lu par l'attention ; le routeur peut l'envoyer vers des experts différents, mais **aucun poids ne change**. Les experts ne sont pas une mémoire épisodique : ce sont des capacités.
- **Oubli :** à la fin de la fenêtre de 32 k, le début sort du contexte.

## A5 — Entraînement : les phases

- **Pré-entraînement :** données non publiées ; modèle de base `v0.1`, sans alignement instruct dans cette version.
- **Affinage :** possible (LoRA est présent dans le code, `lora.py`), mais hors ligne.
- **Plasticité :** nulle à l'inférence ; les poids sont gelés.
- **État du dépôt :** archivé ; le code reste lisible, mais ne reçoit plus de mises à jour.

## A6 — Génération : l'inférence

- **Prédiction séquentielle :** oui, autoregressive ; `generate.py` échantillonne avec température et top-p, met à jour le cache KV.
- **Sortie :** distribution sur 32 000 jetons ; le routeur est exécuté à chaque pas.
- **Contexte :** 32 k ; le coût mémoire du cache KV est celui de 8 têtes K/V, pas de 32.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les poids du routeur (quels experts, avec quel poids), les cartes d'attention, les logits. On peut dire **quel expert** a contribué.
- **Ce qui manque :** aucun expert n'est étiqueté sémantiquement ; le routeur ne donne pas une raison, seulement un choix. Aucune origine (monde, règle, session, verdict) n'est attachée au token ; aucun compteur par tâche.
- **Loi 9 :** non satisfaite. Le routage est une porte de plus, pas une provenance.
- **Verdict :** Mixtral **disqualifiée comme cerveau entier** par A7. Le routage top-2 reste un candidat de capacité, pas de traçabilité.

## Ce que Numenia peut en apprendre

- La capacité sparse : augmenter le nombre de paramètres sans payer le coût actif de tous.
- Le routeur top-2 : un mécanisme simple, lisible dans ses poids, mais non sémantique.
- Le couple GQA + MoE : deux économies différentes (mémoire de cache, calcul par token).

## Ce qu'elle ne peut pas porter

- Les origines : le routeur ne trace pas la source d'un fait.
- La mémoire durable : les experts sont des poids, pas des épisodes.
- L'échelle locale : 46,57 Md de paramètres, plusieurs GPU.
- La transparence : données d'entraînement non publiées.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidat : routage top-2 (test de capacité, pas de provenance). Mixtral est **classée 5e** en A3 (trop lourde pour la machine du projet) et **5e** en A1 (vocab 32 k, corpus non publié).
