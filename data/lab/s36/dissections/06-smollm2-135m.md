# 06 — SmolLM2-135M

**Famille :** transformeur décodeur seul, petit, architecture Llama.
**Taille :** 135 M ; 30 couches, 576, 9 têtes, 3 têtes K/V (GQA), FFN 1 536, vocabulaire 49 152, contexte 8 192 (configuration HF), embeddings liés.
**Licence vérifiée :** **Apache-2.0** — dépôt `huggingface/smollm`, commit `438be18dae658a638f3a6976fdf5190bb6d68619`, fichier `LICENSE` (11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`), lu le 2026-12-05. Poids HF `HuggingFaceTB/SmolLM2-135M@93efa2f0`, licence déclarée `apache-2.0`. Usage commercial, modification et redistribution autorisés ; notice et grant de brevet.
**Mécanismes spéciaux :** architecture Llama compacte (RoPE, GQA, SwiGLU, RMSNorm), embeddings liés, données et configurations d'entraînement ouvertes.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** `huggingface/smollm@438be18` — `README.md`, `text/README.md`, `text/pretraining/README.md`, `text/pretraining/smollm2/config_smollm2_135M.yaml`, `text/finetuning/README.md`, `LICENSE`. Poids HF `HuggingFaceTB/SmolLM2-135M@93efa2f0` : `config.json`, `tokenizer_config.json`, `README.md` ; aucun poids téléchargé.

## A1 — Entrée : le tokeniseur

- **Comment :** tokeniseur GPT-2 (`tokenizer_class: GPT2Tokenizer`), BPE au niveau de l'octet, 49 152 jetons ; tokeniseur `HuggingFaceTB/cosmo2-tokenizer` dans la configuration d'entraînement.
- **Taille :** 49 152 ; embedding 576.
- **Entraîné sur quoi :** corpus SmolLM2 (FineWeb-Edu, DCLM, The Stack, jeux filtrés maison) ; 2 T de jetons pour le 135M (carte HF). Le corpus exact du tokeniseur n'est pas détaillé — approximation nommée.
- **Contexte :** 8 192 dans la configuration HF ; la configuration d'entraînement publiée utilise `max_position_embeddings: 2048` (phase initiale). **Écart nommé :** 2 048 à l'entraînement, 8 192 dans le modèle publié (extension ultérieure).

## A2 — Sens : les embeddings

- **Dimensions :** 576 ; embeddings **liés** (`tie_word_embeddings: true`) ; RoPE.
- **Similarité :** produit scalaire contextualisé ; RoPE encode la position relative.
- **Comment le sens s'y forme :** prédiction du jeton suivant sur 2 T de jetons, puis SFT et DPO pour la version instruct.
- **Poids liés :** oui, ce qui économise 49 152 × 576 paramètres de sortie.

## A3 — Connexions : le mécanisme

- **Mécanisme :** attention causale GQA (9 têtes Q, 3 têtes K/V), RoPE, SwiGLU, RMSNorm, résidu.
- **Profondeur :** 30 couches ; 576 de large ; FFN 1 536.
- **Comment les connexions se forment à chaque entrée :** par les poids d'attention recalculés à chaque token ; les poids du réseau sont gelés. Pas de MoE, pas de récurrence.
- **Coût :** O(n²) sur 8 k ; petit modèle, adapté à un ordinateur local.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir est dans les 135 M de paramètres ; pas de base externe.
- **Mémoire fraîche :** cache KV de GQA (3 têtes K/V), éphémère ; 8 k de contexte.
- **Traitement du neuf :** le texte nouveau est lu par l'attention ; aucun poids ne change.
- **Oubli :** à la fin de la fenêtre de 8 k, le début sort du contexte.

## A5 — Entraînement : les phases

- **Pré-entraînement :** 2 T de jetons (FineWeb-Edu, DCLM, The Stack, jeux filtrés) ; configuration `nanotron` publiée.
- **Post-entraînement :** SFT sur SmolTalk/Smol-smoltalk, puis DPO sur UltraFeedback pour la version instruct.
- **Plasticité :** nulle à l'inférence ; un exemple LoRA/TRL est fourni pour l'affinage hors ligne.
- **Reproductibilité :** la meilleure des 10 : données, configurations et checkpoints sont publics.

## A6 — Génération : l'inférence

- **Prédiction séquentielle :** oui, autoregressive ; `transformers.generate` avec cache KV, température/top-p.
- **Sortie :** distribution sur 49 152 jetons à chaque pas.
- **Contexte :** 8 k ; le coût du cache KV est réduit par GQA.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les logits et les cartes d'attention par couche/tête.
- **Ce qui manque :** aucune origine dans la matière ; aucun compteur par tâche ; le format de chat est externe.
- **Loi 9 :** non satisfaite. Le modèle ne distingue pas le monde, la règle et la session.
- **Verdict :** SmolLM2 **disqualifiée comme cerveau entier** par A7. Son architecture compacte et sa transparence restent des candidats.

## Ce que Numenia peut en apprendre

- Un transformeur complet à l'échelle locale : 135 M, 30 couches, 576.
- La transparence : données, configurations et checkpoints publics.
- Le couple SFT + DPO : une recette d'alignement reproductible.

## Ce qu'elle ne peut pas porter

- Les origines : aucun vecteur d'origine.
- La mémoire durable : cache KV éphémère.
- La couverture linguistique : principalement anglais.
- La capacité : 135 M reste petit pour un cerveau général.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidats : GQA compacte, embeddings liés, recette ouverte. SmolLM2 est **classée 3e** en A1 (compacité ouverte), **1re** en A2 (embeddings liés, 576, 8 k), **1re** en A5 (données et configurations ouvertes) et **2e** en A6 (génération + cache KV, local).
