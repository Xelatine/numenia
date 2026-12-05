# 10 — Lucie-7B

**Famille :** transformeur décodeur seul, architecture Llama 3.1, modèle **francophone**.
**Taille :** 6 706 958 336 paramètres (carte) ; 32 couches, 4 096, 32 têtes, 8 têtes K/V (GQA), FFN 12 288, vocabulaire 65 024, contexte 32 000.
**Licence vérifiée :** **deux licences distinctes**, à ne pas confondre.
- **Poids : Apache-2.0** — HF `OpenLLM-France/Lucie-7B@8d8e8324`, fichier `LICENSE.md` (12 623 octets, sha256 `4b07cb7bcf39c9f379866e25b0e3f6738a683511bd639a83b65969cf80b48925`), lu le 2026-12-05. Usage commercial, modification et redistribution autorisés.
- **Code d'entraînement : GPL-3.0** — dépôt `OpenLLM-France/Lucie-Training`, commit `2335d56217f98b2bd4a4914c6c19521c02e72dac`, fichier `LICENSE` (35 149 octets, sha256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`), lu le 2026-12-05. Copyleft : toute réutilisation du **code** contamine le dérivé ; les **mécanismes** (idées) ne sont pas couverts par le droit d'auteur, et la loi candidate S36 s'applique : on ne copie pas, on retranscrit.

**Mécanismes spéciaux :** architecture Llama 3.1 (RoPE, GQA, SwiGLU, RMSNorm), tokeniseur 65 k français/anglais/code, extension de contexte 4 k → 32 k, phase d'annealing.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** HF `OpenLLM-France/Lucie-7B@8d8e8324` — `config.json`, `tokenizer_config.json`, `README.md`, `LICENSE.md`. `OpenLLM-France/Lucie-Training@2335d56` — `README.md`, `assets/hugging_face/README_model.md`, `LICENSE`. Aucun poids téléchargé.

## A1 — Entrée : le tokeniseur

- **Comment :** `LlamaTokenizer` (SentencePiece), 65 024 jetons, avec BOS/EOS/UNK/PAD ; le tokeniseur est entraîné pour le français, l'anglais et le code.
- **Taille :** 65 024 ; embedding 65 024 × 4 096.
- **Entraîné sur quoi :** corpus multilingue de 3,13 T jetons, dont 32,4 % de français, 33,2 % d'anglais, le reste en code et autres langues (carte).
- **Contexte :** 32 000 jetons ; extension de 4 096 à 32 000 en fin d'entraînement.

## A2 — Sens : les embeddings

- **Dimensions :** 4 096 ; embeddings **non liés** (`tie_word_embeddings: false`) ; RoPE avec `rope_theta` 20 000 000.
- **Similarité :** produit scalaire contextualisé ; RoPE encode la position relative, avec une fréquence de base élevée pour tenir 32 k.
- **Comment le sens s'y forme :** prédiction du jeton suivant sur 3,1 T jetons, puis extension de contexte et annealing sur des données de haute qualité.
- **Poids liés :** non.

## A3 — Connexions : le mécanisme

- **Mécanisme :** attention causale GQA (32 têtes Q, 8 têtes K/V), RoPE, SwiGLU, RMSNorm, résidu ; même architecture que Llama 3.1 (carte).
- **Profondeur :** 32 couches, 4 096, FFN 12 288.
- **Comment les connexions se forment à chaque entrée :** par les poids d'attention recalculés à chaque token ; les poids du réseau sont gelés. Pas de MoE, pas de récurrence.
- **Coût :** O(n²) sur 32 k ; 6,7 Md de paramètres, plusieurs GPU pour l'inférence confortable.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir est dans les 6,7 Md de paramètres ; pas de base externe.
- **Mémoire fraîche :** cache KV de GQA, éphémère ; 32 k de contexte.
- **Traitement du neuf :** le texte nouveau est lu par l'attention ; aucun poids ne change.
- **Oubli :** à la fin de la fenêtre de 32 k, le début sort du contexte.

## A5 — Entraînement : les phases

- **Phase 1 — pré-entraînement principal :** 3,1 T jetons, contexte 4 096.
- **Phase 2 — extension de contexte :** 5 B jetons, contexte 32 000.
- **Phase 3 — annealing :** 5 B jetons de données de haute qualité, mélange de neuf et de déjà-vu.
- **Plasticité :** nulle à l'inférence ; un affinage hors ligne est possible.
- **Reproductibilité :** poids Apache-2.0, code GPL-3.0, journaux et courbes publiés ; les données ne sont pas toutes redistribuées.

## A6 — Génération : l'inférence

- **Prédiction séquentielle :** oui, autoregressive ; `transformers.generate` avec cache KV, température/top-p.
- **Sortie :** distribution sur 65 024 jetons à chaque pas.
- **Contexte :** 32 k ; le cache KV de GQA est plus petit qu'une attention multi-têtes complète.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les logits et les cartes d'attention par couche/tête.
- **Ce qui manque :** aucune origine dans la matière ; aucun compteur par tâche ; le format de chat est externe.
- **Loi 9 :** non satisfaite. Le modèle ne distingue pas le monde, la règle et la session.
- **Verdict :** Lucie **disqualifiée comme cerveau entier** par A7. Son tokeniseur français et sa recette d'extension de contexte restent des candidats.

## Ce que Numenia peut en apprendre

- Un tokeniseur français large (65 k), avec du code et de l'anglais.
- L'extension de contexte : 4 k → 32 k sans réentraîner depuis zéro.
- L'annealing : une phase finale sur des données de haute qualité.
- La publication des journaux : une traçabilité d'entraînement, pas de réponse.

## Ce qu'elle ne peut pas porter

- Les origines : aucune provenance dans la matière.
- La mémoire durable : cache KV éphémère.
- La légèreté : 6,7 Md, plusieurs GPU.
- La licence unique : poids Apache, code GPL — il faut distinguer les deux.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidats : tokeniseur français 65 k, extension de contexte, annealing. Lucie est **classée 2e** en A1 (français/code, 65 k) et **3e** en A5 (phases documentées, mais code GPL).
