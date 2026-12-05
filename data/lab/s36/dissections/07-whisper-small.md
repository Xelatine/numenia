# 07 — Whisper small

**Famille :** transformeur **encodeur-décodeur** audio → texte.
**Taille :** 244 M ; encodeur 12 couches, décodeur 12 couches, `d_model` 768, 12 têtes, FFN 3 072, vocabulaire 51 865, 80 bandes mel, 1 500 positions source, 448 positions cible.
**Licence vérifiée :** **deux licences distinctes**, toutes deux permissives. Code : **MIT** — dépôt `openai/whisper`, commit `86098128c0b4f24f0e2aa2994de830614b474227`, fichier `LICENSE` (1 063 octets, sha256 `b5d65a59060e68c4ff940e1eddfa6f94b2d68fdf58ed7f4dd57721c997e35e9d`), lu le 2026-12-05. Poids : **Apache-2.0** — HF `openai/whisper-small@973afd24`, licence déclarée `apache-2.0`. **Écart nommé :** le code et les poids ne portent pas la même licence ; les deux autorisent usage commercial, modification et redistribution ; la notice MIT doit accompagner le code, la notice Apache les poids.
**Mécanismes spéciaux :** encodeur audio convolutif + self-attention, décodeur causal + cross-attention, positions sinusoïdales audio, positions apprises texte, têtes d'alignement, décodage avec contraintes de temps.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** `openai/whisper@8609812` — `whisper/model.py`, `whisper/tokenizer.py`, `whisper/decoding.py`, `whisper/transcribe.py`, `whisper/__init__.py`, `model-card.md`, `README.md`, `LICENSE`. Poids HF `openai/whisper-small@973afd24` : `config.json`, `generation_config.json`, `preprocessor_config.json` ; aucun poids téléchargé.

## A1 — Entrée : le tokeniseur

- **Audio :** 80 bandes mel, fenêtre de 30 s, 3 000 trames avant les deux convolutions, 1 500 positions après (`AudioEncoder`, `max_source_positions: 1500`). Pas de tokeniseur audio : le signal est un tenseur mel.
- **Texte :** BPE `tiktoken` multilingue, 51 865 jetons (`vocab_size`), avec des jetons spéciaux de langue, de tâche (`transcribe`/`translate`), d'horodatage et de non-parole. Le tokeniseur contient **99 langues** (`num_languages = 51 865 − 51 765 − 1`) ; les données en couvrent 98 (carte).
- **Entraîné sur quoi :** 680 000 heures d'audio et de transcriptions collectées sur Internet (carte) ; 65 % anglais, 18 % non-anglais avec transcription anglaise, 17 % non-anglais avec transcription native.
- **Contexte :** 30 s par fenêtre ; les longues formes sont découpées et recollées (`transcribe.py`).

## A2 — Sens : les embeddings

- **Dimensions :** 768 pour l'audio et le texte ; pas de partage de poids entre l'encodeur et le décodeur.
- **Positions audio :** sinusoïdales (`sinusoids`), pas apprises ; elles encodent le temps dans la fenêtre.
- **Positions texte :** apprises (`positional_embedding` du décodeur), 448 positions.
- **Similarité :** produit scalaire contextualisé ; l'encodeur construit une représentation de l'audio, le décodeur aligne les tokens texte sur cette représentation par cross-attention.
- **Comment le sens s'y forme :** supervision faible audio-transcription ; le modèle apprend à prédire le token suivant **conditionné sur l'audio**, pas seulement sur le texte.

## A3 — Connexions : le mécanisme

- **Encodeur :** deux convolutions 1D (kernel 3, stride 2) + GELU, positions sinusoïdales, 12 blocs `ResidualAttentionBlock` avec self-attention **bidirectionnelle** sur les 1 500 trames.
- **Décodeur :** 12 blocs avec self-attention **causale**, puis **cross-attention** vers la sortie de l'encodeur (`xa`), puis MLP. C'est le seul des 10 modèles qui a une cross-attention entraînée.
- **Têtes :** 12 têtes, 64 dimensions ; `MultiHeadAttention.qkv_attention` fait Q·K/√d, softmax, V.
- **Comment les connexions se forment à chaque entrée :** l'encodeur relie toutes les trames audio entre elles ; le décodeur relie chaque token texte au passé texte et à toutes les trames audio. Les poids sont gelés.
- **Coût :** O(n²) sur 1 500 trames audio + O(m²) sur 448 tokens + O(m·n) pour la cross-attention.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir audio-texte est dans les 244 M de paramètres ; pas de base externe.
- **Mémoire fraîche :** cache KV du décodeur (`install_kv_cache_hooks`) ; la sortie de l'encodeur est recalculée pour chaque fenêtre.
- **Traitement du neuf :** l'audio nouveau est encodé ; le décodeur le lit par cross-attention ; **aucun poids ne change**.
- **Oubli :** la fenêtre de 30 s est la limite ; le décodage long recolle des fenêtres, avec un risque de coupure aux frontières.

## A5 — Entraînement : les phases

- **Pré-entraînement :** supervision faible sur 680 000 heures, multitâche (transcription, traduction vers l'anglais, détection de langue, horodatage).
- **Affinage :** possible ; le dépôt fournit le code de transcription et d'évaluation, pas une recette d'alignement RLHF.
- **Plasticité :** nulle à l'inférence ; les poids sont gelés.
- **Reproductibilité :** code et poids ouverts ; les données audio ne sont pas redistribuées.

## A6 — Génération : l'inférence

- **Mécanisme :** encodeur-décodeur. Le décodeur génère des tokens un par un, conditionnés sur l'audio encodé.
- **Décodage :** greedy ou beam search (`DecodingOptions` : `beam_size`, `patience`, `length_penalty`), température, `best_of`, repli par température (`transcribe.py`), règles d'horodatage (`ApplyTimestampRules`), suppression des tokens non-parole.
- **Sortie :** texte + horodatages ; 448 positions cible.
- **Spécificité :** le décodage est **contraint** (langue, tâche, timestamps), pas un simple échantillonnage libre.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les têtes d'alignement (`_ALIGNMENT_HEADS`) et les horodatages relient les tokens texte aux trames audio ; on peut dire **quand** un mot a été prononcé.
- **Ce qui manque :** aucun lien de provenance sémantique (monde, règle, session, verdict) ; l'alignement est temporel, pas épistémique. Aucun compteur par tâche.
- **Loi 9 :** non satisfaite. Le modèle ne distingue pas les sources de connaissance ; il aligne du texte sur du son.
- **Verdict :** Whisper **disqualifiée comme cerveau entier** par A7. La cross-attention et les têtes d'alignement restent des candidats.

## Ce que Numenia peut en apprendre

- La cross-attention : un flux audio (ou une autre modalité) peut être lu par un décodeur texte.
- Le décodage contraint : langue, tâche, horodatage, suppression — un contrôle explicite de la sortie.
- Les têtes d'alignement : une trace temporelle vérifiable, plus proche d'une origine que les seules cartes d'attention.

## Ce qu'elle ne peut pas porter

- Les origines : l'alignement est temporel, pas épistémique.
- La mémoire durable : cache KV éphémère.
- Le texte seul : le modèle est entraîné pour l'audio ; il n'est pas un cerveau de conversation.
- L'absence d'hallucination : la carte reconnaît des hallucinations audio-texte.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidats : cross-attention, décodage contraint, têtes d'alignement. Whisper est **classée 1re** en A7 (alignement temporel mesuré) et **8e** en A6 (décodage contraint, mais audio).
