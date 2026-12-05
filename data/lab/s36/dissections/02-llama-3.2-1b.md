# 02 — Llama 3.2 1B

**Famille :** transformeur décodeur seul, dense, moderne.
**Taille :** 1,23 Md de paramètres (carte Meta) ; contexte 128 k ; GQA ; embeddings partagés ; 9 T jetons au plus ; coupure de connaissance décembre 2023.
**Licence vérifiée :** **Llama 3.2 Community License** — dépôt `meta-llama/llama-models`, commit `0e0b8c519242d5833d8c11bffc1232b77ad7f301`, fichier `models/llama3_2/LICENSE` (7 669 octets, sha256 `8cc15535a8a34b41888f644b339a1a9eb428af793a4f5e24df58a3e5b1487d74`), lu le 2026-12-05. Le `LICENSE` à la racine du dépôt n'est qu'un pointeur de 78 octets ; c'est le fichier du modèle qui fait foi. Usage commercial, modification et redistribution autorisés **sous conditions** : notice d'attribution, « Built with Llama », nom du modèle dérivé commençant par « Llama », politique d'usage acceptable, et licence Meta au-delà de 700 M d'utilisateurs actifs mensuels. Ce n'est pas une licence OSI ; elle est acceptée au titre de C1 (poids ouverts communautaires, termes vérifiés).
**Mécanismes spéciaux :** RoPE, GQA, SwiGLU, RMSNorm, embeddings partagés, distillation des logits de Llama 3.1 8B/70B, SFT + rejet d'échantillons + DPO.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** `meta-llama/llama-models@0e0b8c5` — `models/llama3_2/LICENSE`, `MODEL_CARD.md`, `USE_POLICY.md`, `models/llama3/model.py`, `tokenizer.py`, `args.py`. Poids HF `meta-llama/Llama-3.2-1B@4e20de3` : carte et métadonnées seules (dépôt sous accès manuel ; `config.json` non téléchargé). Aucun poids téléchargé.

## A1 — Entrée : le tokeniseur

- **Comment :** BPE de type `tiktoken`, avec un motif de découpage multilingue (`pat_str` dans `models/llama3/tokenizer.py`) et des jetons spéciaux réservés (`<|begin_of_text|>`, `<|end_of_text|>`, `<|start_header_id|>`, `<|eot_id|>`, etc.).
- **Taille :** environ 128 000 jetons (la carte dit « 128k » ; le nombre exact dépend du fichier `tokenizer.model`, non téléchargé). 256 jetons spéciaux réservés sont ajoutés aux merges de base.
- **Entraîné sur quoi :** corpus multilingue public (carte : « a new mix of publicly available online data ») ; la composition exacte du corpus du tokeniseur n'est pas publiée — approximation nommée.
- **Contexte :** 128 000 jetons (carte), soit 128 × celui de GPT-2.

## A2 — Sens : les embeddings

- **Dimensions :** 2 048 pour la version 1B (valeur de la configuration 1B ; le `config.json` officiel est sous accès manuel et n'a pas été lu — approximation nommée).
- **Similarité :** produit scalaire dans un espace de 2 048 dimensions, mais la position n'est plus une table apprise : RoPE applique une rotation aux Q/K en fonction de la position relative. Le sens est contextuel ; deux occurrences du même token à des positions différentes ne sont pas identiques.
- **Comment le sens s'y forme :** prédiction du jeton suivant sur jusqu'à 9 T jetons, avec distillation des logits de modèles plus grands (3.1 8B/70B) pendant le pré-entraînement.
- **Poids liés :** la carte indique « Shared Embeddings: Yes » : l'embedding d'entrée et la projection de sortie partagent leurs poids.

## A3 — Connexions : le mécanisme

- **Mécanisme :** attention causale multi-têtes avec **GQA** (Grouped-Query Attention). `Attention` projette Q en `n_heads × head_dim`, K et V en `n_kv_heads × head_dim`, répète K/V (`repeat_kv`) pour aligner les têtes, applique RoPE, puis le produit scalaire masqué.
- **Profondeur :** 16 couches pour la version 1B (valeur de la configuration 1B ; non relue au dépôt — approximation nommée), 32 têtes, 8 têtes K/V (GQA), dimension de tête 64.
- **Bloc :** RMSNorm avant attention, RMSNorm avant FFN, SwiGLU (`w2(silu(w1(x)) * w3(x))`), résidu.
- **Comment les connexions se forment à chaque entrée :** par les poids d'attention, recalculés à chaque token ; GQA réduit le cache KV d'un facteur 4 (32 têtes Q pour 8 têtes K/V). Aucune récurrence, aucun routage sparse.
- **Coût :** O(n²) sur 128 k jetons ; le cache KV est plus petit que celui d'une attention multi-têtes complète.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir est dans les 1,23 Md de paramètres ; pas de base externe, pas d'index, pas de mémoire épisodique.
- **Mémoire fraîche :** cache KV de GQA, par couche, pour la génération. Il est éphémère et ne survit pas à la session.
- **Traitement du neuf :** le contexte (jusqu'à 128 k) est lu par l'attention ; aucun poids ne change. Un fait nouveau est disponible dans la fenêtre, pas appris.
- **Oubli :** la fenêtre de 128 k est la limite ; au-delà, le début sort du contexte (ou est tronqué selon l'implémentation).

## A5 — Entraînement : les phases

- **Pré-entraînement :** jusqu'à 9 T jetons de données publiques ; distillation des logits de Llama 3.1 8B/70B sur les tokens ; 370 k GPU-heures H100 pour le 1B (carte).
- **Post-entraînement :** plusieurs tours de SFT, rejet d'échantillons (RS) et DPO ; les modèles « instruct » sont alignés pour le dialogue multilingue.
- **Plasticité :** nulle à l'inférence. Les variantes QAT/LoRA montrent qu'un affinage hors ligne est possible ; ce n'est pas une plasticité en ligne.
- **Reproductibilité :** la recette est décrite, les données ne sont pas redistribuées ; les poids sont ouverts sous licence communautaire.

## A6 — Génération : l'inférence

- **Prédiction séquentielle :** oui, autoregressive. Le modèle produit un jeton, met à jour le cache KV, recommence.
- **Contrôle :** format de chat avec jetons spéciaux (`<|start_header_id|>`, `<|eot_id|>`), jetons d'arrêt, température/top-p ; la génération est laissée à l'appelant (`models/llama3/generation.py`, non détaillé ici).
- **Sortie :** une distribution sur le vocabulaire à chaque pas ; le texte est échantillonné.
- **Contexte :** 128 k, ce qui permet des documents longs, mais augmente le coût d'attention.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les logits et les cartes d'attention par couche/tête. On peut inspecter quels tokens ont pesé.
- **Ce qui manque :** aucune origine dans la matière ; le format de chat est un texte externe, pas un champ de provenance. Aucun compteur par tâche (loi 9).
- **Loi 9 :** non satisfaite. Le modèle ne distingue pas un fait du monde, une règle de session et une décision ; tout est mélangé dans les mêmes poids.
- **Verdict :** Llama 3.2 **disqualifiée comme cerveau entier** par A7. Son bloc moderne (RoPE/GQA/SwiGLU/RMSNorm) et sa recette d'alignement restent des candidats.

## Ce que Numenia peut en apprendre

- Le bloc transformer moderne : RoPE, GQA, SwiGLU, RMSNorm, pré-normalisation.
- La distillation : un petit modèle peut apprendre les logits d'un grand, pas seulement ses tokens.
- La recette d'alignement : SFT → rejet d'échantillons → DPO.
- Le contexte long : 128 k, avec le coût que cela impose.

## Ce qu'elle ne peut pas porter

- Les origines : aucun vecteur d'origine, aucun compteur par tâche.
- La mémoire durable : le cache KV est éphémère, les poids sont gelés.
- La liberté de licence : conditions Meta (700 M MAU, nom, notice, usage acceptable).
- La transparence des données : corpus non redistribué.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidats : RoPE, GQA, SwiGLU, RMSNorm, distillation. Llama 3.2 est **classée 1re** en A1 (tokeniseur 128 k multilingue), **2e** en A2 (embeddings liés, RoPE) ; elle est l'une des huit représentantes de l'attention dense, **classée 1re** en A3 (bloc moderne complet, mais 1,23 Md et licence conditionnelle), et **3e** en A6 (format Instruct + jetons d'arrêt).
