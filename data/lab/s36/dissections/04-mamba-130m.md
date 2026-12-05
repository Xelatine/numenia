# 04 — Mamba-130M

**Famille :** modèle à **espace d'état sélectif** (state-space model, SSM), sans attention.
**Taille :** 130 M ; 24 couches, 768, `d_state` 16, `expand` 2 (`d_inner` 1 536), convolution causale de noyau 4, vocabulaire 50 280 (padded ; tokeniseur 50 277).
**Licence vérifiée :** **Apache-2.0** — dépôt `state-spaces/mamba`, commit `e9594ce1c732d97440f0332fdc43170a2294dbfa`, fichier `LICENSE` (11 348 octets, sha256 `760939b000194d04548ede6a857bbe735d1695d8422ec85955c8e2bd7f4b95c5`), lu le 2026-12-05. Usage commercial, modification et redistribution autorisés ; notice et grant de brevet. La carte HF `state-spaces/mamba-130m-hf` **ne déclare pas de licence** et son texte parle encore de `mamba-2.8b` (copie de carte) : écart de documentation nommé, la licence du dépôt officiel fait foi.
**Mécanismes spéciaux :** scan sélectif input-dépendant, initialisation S4D, convolution causale, état récurrent constant, pas de cache KV.
**Statut :** disséquée ; aucun mécanisme adopté.

> **Sources examinées :** `state-spaces/mamba@e9594ce` — `mamba_ssm/modules/mamba_simple.py`, `mamba_ssm/models/mixer_seq_simple.py`, `mamba_ssm/utils/generation.py`, `README.md`, `usage.md`, `LICENSE`. Poids HF `mamba-130m-hf@1e76775` : `config.json`, `tokenizer_config.json`, `README.md` ; aucun poids téléchargé.

## A1 — Entrée : le tokeniseur

- **Comment :** tokeniseur GPT-NeoX (`tokenizer_class: GPTNeoXTokenizer`), BPE au niveau de l'octet, 50 277 jetons ; le vocabulaire est paddé à 50 280 pour être divisible par un multiple d'efficacité.
- **Taille :** 50 277 / 50 280 ; embedding 768.
- **Entraîné sur quoi :** Pile (README : modèles 130M–2.8B entraînés sur 300 B de jetons du Pile).
- **Contexte :** pas de longueur positionnelle apprise ; la récurrence porte l'ordre. Le README décrit un coût linéaire en longueur.

## A2 — Sens : les embeddings

- **Dimensions :** 768 ; `d_inner` 1 536 (expansion 2) ; la projection d'entrée produit deux flux (x et z) et l'état interne.
- **Similarité :** pas de table de positions ; le sens est porté par la transition d'état, pas par une distance entre positions. Deux tokens identiques à des moments différents peuvent avoir des états différents.
- **Comment le sens s'y forme :** l'état est mis à jour à chaque token par `Δ`, `B`, `C` **dépendants de l'entrée** ; le modèle apprend quand écrire, quand oublier et quand lire.
- **Poids liés :** `MambaLMHeadModel.tie_weights` lie la sortie à l'embedding **si** `config.tie_embeddings` est vrai ; la configuration HF n'expose pas ce drapeau — approximation nommée.

## A3 — Connexions : le mécanisme

- **Mécanisme :** pas d'attention. Chaque bloc Mamba (`mamba_ssm/modules/mamba_simple.py`) fait : `in_proj` → deux flux x/z ; convolution causale 1D (noyau 4) sur x ; `x_proj` → `dt` (rang 48), `B` et `C` (16) ; `selective_scan_fn` avec `A` (initialisation S4D), `D` (skip) et le terme `z` (porte SiLU) ; `out_proj`.
- **Sélectivité :** `dt`, `B` et `C` sont calculés à partir de x, donc la transition d'état dépend du contenu. C'est la différence avec un SSM linéaire fixe (S4).
- **Profondeur :** 24 couches ; chaque couche a un état propre ; résidu et normalisation.
- **Comment les connexions se forment à chaque entrée :** par la mise à jour récurrente de l'état, pas par un graphe d'attention. Le modèle n'a pas de matrice d'attention à inspecter.
- **Coût :** O(n) en longueur, mémoire constante par token ; le noyau `selective_scan` est le point chaud.

## A4 — Mémoire : où vit le savoir

- **Poids seuls :** le savoir est dans les paramètres ; l'état est une mémoire de travail, pas un savoir durable.
- **Mémoire fraîche :** état récurrent par couche : état de convolution (`d_inner × d_conv` = 1 536 × 4) + état SSM (`d_inner × d_state` = 1 536 × 16). Taille **constante** quel que soit le nombre de tokens ; pas de cache KV.
- **Traitement du neuf :** chaque token met à jour l'état (`step` pour un token à la fois) ; **aucun poids ne change**.
- **Oubli :** l'état est compressé ; les détails anciens sont progressivement perdus, selon les dynamiques apprises. Il n'y a pas de recall exact token par token.

## A5 — Entraînement : les phases

- **Pré-entraînement :** Pile, 300 B de jetons (README), objectif de prédiction du jeton suivant.
- **Affinage :** un exemple PEFT/LoRA est fourni dans la carte HF ; hors ligne.
- **Plasticité :** nulle à l'inférence ; l'état change, les poids non.
- **Reproductibilité :** code et poids ouverts ; les noyaux CUDA demandent une compilation locale.

## A6 — Génération : l'inférence

- **Prédiction séquentielle :** oui, autoregressive. `Mamba.step` traite **un seul token** à la fois et met à jour l'état ; `mamba_ssm/utils/generation.py` fournit la boucle d'échantillonnage.
- **Décodage :** température/top-p ; pas de cache KV : l'état est la mémoire.
- **Sortie :** distribution sur 50 280 jetons à chaque pas.
- **Latence :** constante par token (mémoire constante), mais le débit dépend du noyau et du matériel.

## A7 — Traçabilité : peut-on savoir pourquoi ?

- **Ce qui est observable :** les états internes, les valeurs de `dt/B/C`, les sorties. On peut suivre l'évolution d'un état, mais pas attribuer une réponse à un token source précis.
- **Ce qui manque :** l'état est une compression ; aucune origine (monde, règle, session, verdict) n'y est attachée ; aucun compteur par tâche.
- **Loi 9 :** non satisfaite. Un état unique résume tout l'historique ; c'est l'inverse d'un compteur par tâche.
- **Verdict :** Mamba **disqualifiée comme cerveau entier** par A7. L'état sélectif reste un candidat de mémoire à coût constant.

## Ce que Numenia peut en apprendre

- La mémoire à coût constant : un état de taille fixe au lieu d'un cache qui grandit.
- La sélectivité : apprendre quand écrire et quand oublier, plutôt que d'écrire partout.
- Le coût linéaire : une alternative à l'attention quadratique pour les longues séquences.

## Ce qu'elle ne peut pas porter

- Les origines : l'état est opaque et compressé.
- Le recall exact : un état ne restitue pas un token ancien.
- La traçabilité : pas de carte d'attention, pas de source par token.
- L'échelle : 130 M est petit ; les versions 2.8B demandent plus de ressources.

## Verdict d'organe

**Aucun mécanisme adopté.** Candidat : état sélectif à taille constante (test de mémoire longue, pas de provenance). Mamba est **classée 3e** en A3 (constance mémoire, mais opacité) et **3e** en A4 (état constant, mais pas de recall exact).
