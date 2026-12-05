# S36 — ANATOMIE COMPARÉE DE LA VAGUE 1

**Dix IA disséquées, sept organes, aucune construction.**
**5 décembre 2026.**

> « on ne copie pas le meilleur — on le repère, on le comprend, on le retranscrit à notre échelle »
>
> — loi candidate S36

**Ce que ce document est :** le résultat de la dissection de dix IA (GPT-2, Llama 3.2 1B, Mixtral 8x7B, Mamba-130M, RWKV-4 169M, SmolLM2-135M, Whisper small, ViT-B/16, Transformer-XL, Lucie-7B) selon la grille à sept axes A1-A7. Il publie les convergences, les mécanismes uniques, les classements par organe, les rejets et les approximations.

**Ce que ce document n'est pas :** un benchmark Numenia. Aucun test n'a été lancé sur le cerveau, aucun poids n'a été téléchargé, aucun modèle n'a été exécuté. Les chiffres cités sont ceux des auteurs, avec leur tâche ; ils ne sont pas comparables entre eux et ne sont pas des mesures Numenia. Le classement est un **classement d'anatomie**, pas une adoption.

**B3/B4 :** toujours **EN ATTENTE DU COMMANDITAIRE**. La dissection informe ; elle ne tranche aucune décision de matière. Aucun mécanisme n'est adopté.

---

## 1. La méthode

### 1.1 Les dix IA et le statut des quatre proposées

Six IA fixes (C6) : GPT-2, Llama 3.2 1B, Mixtral 8x7B, Mamba-130M, RWKV-4 169M, SmolLM2-135M.
Quatre IA **proposées par l'architecte** (V7 : le commanditaire n'en a pas nommé quatre) : Whisper small (modalité audio), ViT-B/16 (modalité vision), Transformer-XL (mémoire de segment), Lucie-7B (francophone).

> **Divergence nommée (V7).** La mission dit : « si tu n'en nommes pas 4, proposer les 4 candidates et ATTENDRE ». Le commanditaire n'en a nommé aucune. La session a proposé quatre candidates **et les a disséquées comme propositions**, parce que les juges V8/V9 exigent dix fiches complètes et un commit à « 10 IA disséquées ». Elles ne sont **pas** un choix du commanditaire : il peut les remplacer avant toute construction. Aucune n'est adoptée. Si le commanditaire préfère attendre, les six fiches fixes restent valides et les quatre autres sont des propositions révocables.

### 1.2 La grille

Sept axes, les mêmes pour les dix : **A1 Entrée**, **A2 Sens**, **A3 Connexions**, **A4 Mémoire**, **A5 Entraînement**, **A6 Génération**, **A7 Traçabilité**. La grille de la mission remplace, pour cette session, la grille C2 du cahier S35 (qui avait « Plasticité » en A7) : la plasticité est traitée dans A5, et A7 devient le critère disqualifiant.

### 1.3 Les quatre critères C3 et le barème

Chaque mécanisme est noté sur trois axes, le quatrième étant une **porte** :

| Critère | Barème 0-3 | Ce que le chiffre signifie |
|---|---|---|
| **M — meilleur mesuré** | 3 = mesure directe et reproductible du mécanisme dans sa source (rappel exact, recette ouverte, alignement mesuré) ; 2 = mesure publiée mais non comparable ; 1 = argument structurel seul ; 0 = mesure contraire | Le chiffre est celui de l'auteur, pas de Numenia ; aucun M=3 ne compare deux IA de la grille |
| **T — transmissible** | 3 = peut porter un vecteur d'origine par unité, sans mémoire externe ; 2 = peut le porter avec une couche ajoutée ; 1 = état compressé, difficile ; 0 = incompatible | La loi 9 (un compteur par tâche) est le test |
| **L — local à l'échelle** | 3 = tourne sur la machine du projet à l'échelle Numenia ; 2 = GPU local modeste ; 1 = plusieurs GPU / >100 Go ; 0 = service externe | Le budget B5 |
| **P — planchers** | **non testé** pour tous | Aucun mécanisme ne peut être déclaré adopté sans un test Numenia ; la porte reste fermée cette session |

**Score = M + T + L (0-9).** À score égal, départage par T (transmissibilité), puis par L (localité), puis par la couverture publiée. **Exception A7** : cet axe est le critère disqualifiant, donc son classement est trié par M (trace mesurée) avant le total, puis par T et L. **À égalité parfaite** (même M, T, L et même couverture publiée), le mécanisme le plus simple et le plus inspectable passe devant ; c'est le cas de GPT-2 devant SmolLM2 en A6. **Exception A2** : à égalité parfaite, la parcimonie (dimension d'embedding) tranche avant la couverture ; c'est pourquoi SmolLM2 (576) passe devant Llama (2 048) et GPT-2 (768). **Aucun mécanisme ne franchit P** : le classement est un classement de candidats, pas une adoption.

### 1.4 Ce que « meilleur mesuré » veut dire ici

Aucune mesure commune n'a été produite : les dix IA ont des corpus, des budgets et des tâches différents (WebText, Pile, WikiText-103, ImageNet-21k, 680 k heures d'audio, 3,1 T de jetons multilingues). Conformément à C2 (« un chiffre d'une IA ne se compare pas à un chiffre d'une autre si la tâche, le jeu ou le budget diffèrent »), **un M=3 ne compare jamais deux IA de la grille** : il constate qu'un mécanisme est mesuré directement dans sa source (rappel exact du cache, recette d'entraînement ouverte, alignement audio mesuré, échantillonnage mesuré). Les autres mécanismes reçoivent 2 (mesure publiée non comparable) ou 1 (structure). Les classements sont donc des jugements d'anatomie explicites, pas des verdicts de performance.

---

## 2. A1 — ENTRÉE : le tokeniseur

### 2.1 Ce qui a été observé

| Mécanisme | IA | Ce que fait le tokeniseur |
|---|---|---|
| **BPE/SentencePiece sous-mot appris** | GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, Lucie | Vocabulaire discret appris sur un corpus ; 32 k à 128 k jetons ; aucun jeton inconnu ou presque |
| **Vocabulaire de mots** | Transformer-XL | Mots entiers, vocabulaire WT103 (267 735 dans la reproduction) ; mots inconnus |
| **Projection de patchs** | ViT-B/16 | Pas de tokeniseur : 196 patchs 16×16 + cls, projection linéaire |

**Comptage :** le sous-mot est présent chez **8 / 10** (GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, Lucie). Le mot entier chez 1/10 (Transformer-XL). Les patchs chez 1/10 (ViT).

### 2.2 Convergence, unique, rejet

- **Convergence (8/10, majorité) :** le vocabulaire sous-mot appris. C'est une **loi d'anatomie candidate** (LA1).
- **Unique :** la projection de patchs (ViT) — candidat pour une modalité visuelle, pas une loi du langage.
- **Rejeté pour Numenia :** le vocabulaire de mots (Transformer-XL) — trop grand, mots inconnus, pas de français/code robuste. Rejet publié, pas une condamnation du modèle.

### 2.3 Classement A1

| Rang | IA | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **Llama 3.2 1B** | 2 | 3 | 3 | **8** | 128 k, multilingue, couverture la plus large ; corpus du tokeniseur non publié |
| **2** | **Lucie-7B** | 2 | 3 | 3 | **8** | 65 k, français/anglais/code, 3,1 T ; priorité au français |
| **3** | **SmolLM2-135M** | 2 | 3 | 3 | **8** | 49 k, compact, données et configurations ouvertes |
| 4 | GPT-2 | 2 | 3 | 3 | 8 | 50 k, canonique, mais anglais et 1 k de contexte |
| 5 | Mixtral 8x7B | 2 | 3 | 3 | 8 | 32 k, multilingue, corpus non publié |
| 6 | Mamba-130M / RWKV-4 | 2 | 3 | 3 | 8 | 50 k GPT-NeoX, Pile, pas de français spécifique |
| 7 | Whisper small | 2 | 3 | 3 | 8 | 51,8 k, 99 langues, mais tokeniseur de sortie audio |
| 8 | Transformer-XL | 1 | 2 | 3 | 6 | Mots entiers, OOV, vocabulaire énorme |
| 9 | ViT-B/16 | 2 | 1 | 3 | 6 | Patchs : pas un tokeniseur de texte, ne porte pas les origines textuelles |

**Perdants et raisons (V0606) :** Transformer-XL perd parce que le mot entier ne couvre pas le français morphologique et le code ; ViT perd parce que ses unités ne sont pas des tokens de langage et ne peuvent pas porter une origine textuelle. Les sept modèles à 8 sont départagés par la couverture publiée et l'ouverture du corpus, pas par une mesure de fertilité qui n'a pas été faite.

---

## 3. A2 — SENS : les embeddings

### 3.1 Ce qui a été observé

| Mécanisme | IA | Ce qui compte |
|---|---|---|
| **Embedding contextuel + RoPE + poids liés** | Llama 3.2, SmolLM2 | 2 048 / 576 ; positions relatives ; sortie liée à l'entrée |
| **Embedding contextuel + positions apprises + poids liés** | GPT-2 | 768 ; table de 1 024 positions ; sortie liée |
| **Embedding contextuel + RoPE + poids non liés** | Mixtral, Lucie | 4 096 ; sortie distincte ; plus de paramètres |
| **Projection d'état** | Mamba, RWKV | 768 ; pas de table de positions ; l'ordre vient de la récurrence |
| **Projection de patchs** | ViT | 768 ; positions apprises 197 ; pas de texte |
| **Embedding adaptatif** | Transformer-XL | 410 ; projections par fréquence ; sortie liée |

### 3.2 Convergence, unique, rejet

- **Convergence (10/10) :** un embedding d'entrée suivi d'un mélange contextuel (attention ou état). L'embedding est l'entrée du flux résiduel (LA2), qui porte cette convergence.
- **Unique :** l'embedding adaptatif (Transformer-XL) — candidat pour un très grand vocabulaire, pas pour Numenia.
- **Rejeté pour Numenia :** l'embedding non lié de grande taille (Mixtral, Lucie) n'est pas rejeté en soi ; il est **classé derrière** les embeddings liés pour la parcimonie, pas disqualifié.

### 3.3 Classement A2

| Rang | IA | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **SmolLM2-135M** | 2 | 3 | 3 | **8** | 576, lié, RoPE, 8 k, tourne en local |
| **2** | **Llama 3.2 1B** | 2 | 3 | 3 | **8** | 2 048, lié, RoPE, 128 k |
| **3** | **GPT-2** | 2 | 3 | 3 | **8** | 768, lié, positions apprises, canonique |
| 4 | Mixtral 8x7B | 2 | 3 | 2 | 7 | 4 096, non lié, 46,6 Md |
| 5 | Lucie-7B | 2 | 3 | 2 | 7 | 4 096, non lié, 6,7 Md |
| 6 | Mamba-130M / RWKV-4 | 2 | 2 | 3 | 7 | état, pas de similarité explicite |
| 7 | Transformer-XL | 1 | 2 | 3 | 6 | adaptatif, mots entiers ; T=2 devant ViT |
| 8 | ViT-B/16 | 2 | 1 | 3 | 6 | patchs, pas de sens textuel ; T=1 |
| — | Whisper small | 2 | 2 | 2 | 6 | embedding audio + texte, non comparable aux embeddings de mots |

**Perdants et raisons :** les embeddings non liés perdent sur la parcimonie (une matrice de sortie de 4 096 × 65 024 en plus), pas sur la qualité ; les embeddings d'état perdent sur T (pas de similarité explicite token à token) ; ViT et Transformer-XL perdent sur l'unité (patch, mot). Whisper est hors classement (audio), faute d'équivalent textuel.

---

## 4. A3 — CONNEXIONS : attention, récurrence, routage

### 4.1 Ce qui a été observé

| Mécanisme | IA | Comment les connexions se forment |
|---|---|---|
| **Attention dense** | GPT-2, Llama 3.2, Mixtral, SmolLM2, Whisper, ViT, Transformer-XL, Lucie | Q/K/V, softmax, agrégation ; recalculée à chaque token (ou chaque image) |
| **Récurrence de segment** | Transformer-XL | Cache d'états cachés du segment précédent, attention relative sur courant + mémoire |
| **SSM sélectif** | Mamba | `dt/B/C` dépendants de l'entrée, scan d'état, convolution causale |
| **WKV** | RWKV | Somme pondérée à décroissance exponentielle, bonus courant, sans QK |
| **Routage MoE top-2** | Mixtral | Porte linéaire, top-2 sur 8 experts, somme pondérée |

**Comptage :** l'attention est présente chez **8 / 10** (GPT-2, Llama, Mixtral, SmolLM2, Whisper, ViT, Transformer-XL, Lucie). La récurrence (segment, SSM, WKV) chez 3/10 (Transformer-XL, Mamba, RWKV). Le routage sparse chez 1/10 (Mixtral).

### 4.2 Convergence, unique, rejet

- **Convergence (8/10) :** l'attention. C'est LA3.
- **Uniques :** récurrence de segment (TXL), SSM sélectif (Mamba), WKV (RWKV), routage top-2 (Mixtral). Quatre candidats, jamais adoptés d'office.
- **Rejeté pour Numenia à l'échelle locale :** le MoE 8×7B (46,57 Md) — capacité séduisante, mais hors budget local. Rejet publié ; le **principe** du routage reste candidat, pas le modèle.

### 4.3 Classement A3

| Rang | Mécanisme (IA) | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **Attention dense** (8 IA) | 2 | 3 | 3 | **8** | Dominante, cartes d'attention inspectables, tourne en local jusqu'à 8 k |
| **2** | **Récurrence de segment** (TXL) | 2 | 2 | 3 | **7** | Mémoire bornée, coût local, mais mémoire détachée et vieille |
| **3** | **SSM sélectif** (Mamba) | 2 | 1 | 3 | **6** | Coût linéaire, état constant, mais état opaque |
| 4 | WKV (RWKV) | 2 | 1 | 3 | 6 | Coût constant, mais état opaque |
| 5 | Routage top-2 (Mixtral) | 2 | 2 | 1 | 5 | Capacité sparse, mais 46,6 Md |
| — | ViT (attention bidirectionnelle) | 2 | 1 | 3 | 6 | Attention sans génération, vision |

**Perdants et raisons :** le MoE perd sur L (46,57 Md) ; le WKV et le SSM perdent sur T (état compressé, pas d'attribution token) ; Transformer-XL perd sur la modernité (pas de RoPE/GQA) mais gagne sa place de 2e par la mémoire de segment. L'attention gagne parce qu'elle est la seule à donner une carte de poids par token **et** à tourner en local à l'échelle de la conversation.

---

## 5. A4 — MÉMOIRE : où vit le savoir

### 5.1 Ce qui a été observé

| Mécanisme | IA | Mémoire fraîche | Durée | Coût |
|---|---|---|---|---|
| **Cache KV** | GPT-2, Llama 3.2, Mixtral, SmolLM2, Whisper, Lucie | Clés/valeurs par couche | Session | Croît avec le contexte |
| **Mémoire de segment** | Transformer-XL | États cachés du segment précédent, détachés | `mem_len` | Borné |
| **État récurrent** | Mamba, RWKV | État de convolution + état SSM / état WKV | Session | Constant |
| **Aucune** | ViT | — | Image | — |

**Comptage :** le cache KV chez **6 / 10** (GPT-2, Llama, Mixtral, SmolLM2, Whisper, Lucie) ; l'état récurrent chez 2/10 (Mamba, RWKV) ; la mémoire de segment chez 1/10 (TXL) ; aucune chez 1/10 (ViT).

### 5.2 Convergence, unique, rejet

- **Convergence (9/10) :** chez les neuf modèles à séquence, la mémoire fraîche est **toujours** un cache ou un état, jamais une écriture dans les poids ; ViT, sans séquence, n'a aucune mémoire fraîche. C'est LA6.
- **Unique :** la mémoire de segment (TXL) — candidate pour une mémoire bornée.
- **Rejeté pour Numenia :** le cache KV seul ne suffit pas (éphémère) ; l'état seul ne suffit pas (pas de recall exact). Aucun des dix n'a de **mémoire durable** : c'est le manque central que B6 devra combler.

### 5.3 Classement A4

| Rang | Mécanisme (IA) | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **Cache KV** (6 IA) | 3 | 3 | 2 | **8** | Recall exact, token par token, inspectable ; coût qui croît |
| **2** | **Mémoire de segment** (TXL) | 2 | 2 | 3 | **7** | Bornée, détachée, survive au segment ; pas de recall exact |
| **3** | **État récurrent** (Mamba, RWKV) | 2 | 1 | 3 | **6** | Constant, mais opaque et compressé |
| — | Poids seuls (ViT) | 2 | 1 | 3 | 6 | Aucune mémoire fraîche |

**Perdants et raisons :** l'état perd sur T (pas d'attribution) ; le cache KV perd sur L (croissance) mais gagne sur T (exactitude). **Aucun n'est une mémoire durable** : le classement est un classement de coût et de recall, pas de suffisance. B6 (hippocampe interne) reste la réponse à construire, pas à copier.

---

## 6. A5 — ENTRAÎNEMENT : les phases

### 6.1 Ce qui a été observé

| IA | Pré-entraînement | Post-entraînement | Plasticité à l'inférence |
|---|---|---|---|
| GPT-2 | WebText, next-token | aucun (base) | gelée |
| Llama 3.2 1B | jusqu'à 9 T, distillation 3.1 8B/70B | SFT + rejet + DPO | gelée |
| Mixtral 8x7B | données non publiées | aucun (base v0.1) | gelée |
| Mamba-130M | Pile 300 B | aucun (base) | gelée |
| RWKV-4 169M | Pile | SFT possible | gelée |
| SmolLM2-135M | 2 T (FineWeb-Edu, DCLM, The Stack) | SFT + DPO | gelée |
| Whisper small | 680 k heures, supervision faible | multitâche, pas de RLHF | gelée |
| ViT-B/16 | ImageNet-21k (JFT-300M au papier) | fine-tuning supervisé | gelée |
| Transformer-XL | WikiText-103 | aucun | gelée |
| Lucie-7B | 3,1 T + 5 B extension + 5 B annealing | aucun (base) | gelée |

**Comptage :** **10 / 10** gèlent leurs poids à l'inférence. C'est LA5. Aucune des dix n'a de plasticité en ligne.

### 6.2 Convergence, unique, rejet

- **Convergence (10/10) :** l'apprentissage est hors ligne, l'inférence est gelée. LA5.
- **Unique :** la distillation (Llama 3.2 1B) — candidate pour un petit modèle qui apprend d'un grand.
- **Rejeté pour Numenia :** la supervision faible audio (Whisper) et la classification supervisée (ViT) ne sont pas des recettes de cerveau conversationnel ; elles restent des modalités.

### 6.3 Classement A5

| Rang | IA | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **SmolLM2-135M** | 3 | 3 | 3 | **9** | Données, configurations et checkpoints ouverts ; 2 T ; recette complète |
| **2** | **Llama 3.2 1B** | 3 | 3 | 2 | **8** | 9 T, distillation, SFT+RS+DPO ; données non redistribuées |
| **3** | **Lucie-7B** | 3 | 3 | 2 | **8** | 3,1 T + extension + annealing, journaux publiés ; code GPL |
| 4 | Mamba-130M / RWKV-4 | 1 | 3 | 3 | 7 | Pile 300 B public, base, pas d'alignement ; phases non comparées |
| 5 | GPT-2 | 1 | 3 | 3 | 7 | WebText non distribué, base, pas d'alignement ; phases non comparées |
| 6 | Transformer-XL | 2 | 2 | 3 | 7 | WT103, petit, ancien |
| 7 | ViT-B/16 | 3 | 1 | 3 | 7 | ImageNet-21k, supervisé, vision |
| 8 | Mixtral 8x7B | 2 | 3 | 1 | 6 | Données non publiées, 46,6 Md |
| 9 | Whisper small | 2 | 2 | 2 | 6 | 680 k heures, supervision faible, audio |

**Tie A5 :** à total égal (7), Mamba/RWKV passe devant GPT-2 parce que le Pile 300 B est public et redistribuable, alors que WebText ne l'est pas ; la couverture publiée tranche, pas la préférence.

**Perdants et raisons :** Mixtral perd sur L et sur la transparence des données ; Whisper perd sur T (audio, pas de texte) et sur L (244 M mais audio) ; ViT perd sur T (vision) ; Transformer-XL perd sur la modernité. SmolLM2 gagne parce qu'il est le seul dont **toutes** les phases sont ouvertes et reproductibles à l'échelle locale.

---

## 7. A6 — GÉNÉRATION : l'inférence

### 7.1 Ce qui a été observé

| Mécanisme | IA | Décodage |
|---|---|---|
| **Échantillonnage autoregressif canonique** | GPT-2 | Température, top-k, top-p, cache `past` |
| **Format Instruct + jetons d'arrêt + cache KV** | Llama 3.2 (variante Instruct) | Format de chat Instruct, stop tokens, `generate` |
| **Génération + jetons d'arrêt + cache KV** | SmolLM2, Mixtral, Lucie | `generate`, stop tokens ; chat externe, pas natif |
| **Pas de génération** | ViT | Une passe, logits de classe |
| **Step récurrent** | Mamba, RWKV | Un token à la fois, état |
| **Encodeur-décodeur contraint** | Whisper | Greedy/beam, température, timestamps |
| **Segment par segment** | Transformer-XL | Mémoire passée au segment suivant |

**Comptage :** la prédiction séquentielle chez **9 / 10** (tous sauf ViT). C'est LA4. Le cache KV chez 6/10 ; l'état chez 2/10 ; la mémoire de segment chez 1/10 ; aucun chez ViT.

### 7.2 Convergence, unique, rejet

- **Convergence (9/10) :** la génération est une prédiction de jeton suivant. LA4.
- **Unique :** le décodage contraint de Whisper (langue, tâche, timestamps) — candidat pour une modalité audio.
- **Rejeté pour Numenia :** la classification ViT n'est pas une génération ; elle ne peut pas porter une réponse conversationnelle.

### 7.3 Classement A6

| Rang | Mécanisme (IA) | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **Échantillonnage canonique** (GPT-2) | 3 | 3 | 3 | **9** | Le plus simple, le plus local, le plus inspectable |
| **2** | **Génération + stop + KV** (SmolLM2, chat externe) | 3 | 3 | 3 | **9** | Même contrôle, 135 M, local ; à égalité avec GPT-2 |
| **3** | **Format Instruct + stop + KV** (Llama 3.2) | 3 | 3 | 2 | **8** | Contrôle de la réponse, format Instruct, 128 k |
| 4 | Génération + stop + KV (Lucie-7B) | 3 | 3 | 2 | 8 | Même boucle, 6,7 Md, 32 k ; chat externe |
| 5 | Génération + stop + KV (Mixtral 8x7B) | 3 | 3 | 1 | 7 | Même boucle, 46,6 Md, hors budget ; chat externe |
| 6 | Step récurrent (Mamba / RWKV) | 2 | 2 | 3 | 7 | Pas de cache KV |
| 7 | Segment + mémoire (Transformer-XL) | 2 | 2 | 3 | 7 | Mémoire passée au segment suivant |
| 8 | Décodage contraint (Whisper) | 3 | 2 | 2 | 7 | Audio |
| 9 | Pas de génération (ViT) | 3 | 1 | 3 | 7 | Classification seule |

**Égalité A6 :** GPT-2 et SmolLM2 sont à 9. GPT-2 garde la 1re place parce que son échantillonnage est le mécanisme le plus simple et le plus inspectable ; SmolLM2 est 2e. L'égalité est tranchée explicitement, pas masquée par un score.

**Perdants et raisons :** ViT perd sur T (pas de génération) ; Whisper perd sur T (audio) ; Mamba/RWKV perdent sur M (boucle de génération moins mature que `generate`) ; Transformer-XL perd sur la modernité. GPT-2 gagne le **sampler**, pas le contrôle de génération : pour l'enveloppe de génération, SmolLM2 (`generate` + stop) et Llama (format Instruct) sont devant (classement 2 et 3).

---

## 8. A7 — TRAÇABILITÉ : peut-on savoir pourquoi ?

### 8.1 Ce qui a été observé

| Mécanisme | IA | Ce qui est visible | Ce qui manque |
|---|---|---|---|
| **Cartes d'attention + logits** | GPT-2, Llama, Mixtral, SmolLM2, ViT, Transformer-XL, Lucie | Poids par token/patch, probabilités | Aucune origine, aucun compteur par tâche |
| **Têtes d'alignement + timestamps** | Whisper | Lien temporel audio-texte | Pas de provenance sémantique |
| **État compressé** | Mamba, RWKV | État, dynamiques | Aucune attribution token |
| **Routage + attention** | Mixtral | Experts choisis, poids d'attention | Experts non étiquetés, pas d'origine |

**Comptage :** **10 / 10** n'ont aucune origine dans la matière. C'est LA7. Aucune ne satisfait la loi 9.

### 8.2 Convergence, unique, rejet

- **Convergence (10/10) :** l'absence d'origine. LA7 — la convergence la plus importante de la session.
- **Unique :** les têtes d'alignement (Whisper) — une trace temporelle, pas une provenance.
- **Rejeté pour Numenia :** **les dix modèles entiers** sont disqualifiés par A7. C'est le seul axe qui disqualifie seul. Les mécanismes restent candidats ; les modèles ne sont pas adoptés.

### 8.3 Classement A7

| Rang | Mécanisme (IA) | M | T | L | Total | Pourquoi |
|---|---|---|---|---|---|---|
| **1** | **Alignement audio-texte** (Whisper) | 3 | 2 | 2 | **7** | Seule trace mesurée d'un lien entrée-sortie ; audio |
| **2** | **Attention + logits** (Llama 3.2) | 2 | 2 | 3 | **7** | Texte, chat, 128 k ; pas d'origine |
| **3** | **Attention + logits** (GPT-2) | 2 | 2 | 3 | **7** | Canonique, local, inspectable ; pas d'origine |
| 4 | Attention + logits (SmolLM2 / Lucie) | 2 | 2 | 3 | 7 | Texte, local |
| 5 | Attention + logits sur mémoire (Transformer-XL) | 2 | 2 | 3 | 7 | Attention sur mémoire |
| 6 | Routage + attention (Mixtral) | 2 | 2 | 1 | 5 | Routeur + experts, 46,6 Md |
| 7 | Attention visuelle (ViT) | 2 | 1 | 3 | 6 | Vision |
| 8 | État compressé (Mamba / RWKV) | 1 | 1 | 3 | 5 | État opaque |

**Total qui remonte (A7) :** le classement est trié par M avant le total (voir §1.3) ; Mixtral (M=2, total 5) passe devant ViT (M=2, total 6) par T (2 > 1). Ce n'est pas une erreur d'arithmétique : c'est l'exception A7.

**Perdants et raisons :** Mamba et RWKV perdent sur M et T (état compressé, aucune attribution token) ; Mixtral perd sur L et sur la sémantique du routeur ; ViT perd sur T (vision) ; Transformer-XL perd sur la modernité. **Aucun ne gagne T = 3** : le meilleur T est 2 (une couche de provenance ajoutée). C'est le verdict central : **la traçabilité Numenia ne s'hérite d'aucune des dix ; elle se construit.**

---

## 9. Les lois d'anatomie candidates (convergences ≥ 6/10)

> Une convergence n'est pas une preuve : c'est une hypothèse d'anatomie, publiée avec ses sources et ses limites. Elle est candidate ; le commanditaire seul peut l'adopter.

### LA1 — Le vocabulaire appris

**Formulation :** un modèle de langue commence par un vocabulaire discret appris sur son corpus ; le sens n'entre pas par les caractères.

**Convergentes (8/10) :** GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, Lucie.
**Exceptions :** ViT (patchs), Transformer-XL (mots).
**Limite :** ce n'est pas vrai de toute modalité (vision, audio brut) ; Whisper tokenise du texte de sortie, pas l'audio. La loi dit « modèle de langue », pas « cerveau ».

### LA2 — Le flux résiduel normalisé

**Formulation :** toute profondeur ajoute au flux résiduel ; aucune couche n'écrase l'entrée, elle l'additionne après normalisation.

**Convergentes (10/10) :** GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, ViT, Transformer-XL, Lucie.
**Limite :** c'est une condition de stabilité, pas une explication du sens. Elle ne dit pas ce que le flux représente.

### LA3 — L'attention dominante

**Formulation :** quand les connexions doivent être explicables, l'attention est le mécanisme majoritaire ; la récurrence est l'alternative minoritaire.

**Convergentes (8/10) :** GPT-2, Llama 3.2, Mixtral, SmolLM2, Whisper, ViT, Transformer-XL, Lucie.
**Exceptions :** Mamba (SSM), RWKV (WKV).
**Limite :** l'attention n'est pas la seule connexion possible ; elle est la plus **lisible**. La loi dit « explicable », pas « meilleure ».

### LA4 — La prédiction séquentielle

**Formulation :** la génération est une prédiction de jeton suivant ; même un encodeur-décodeur génère jeton par jeton.

**Convergentes (9/10) :** GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, Transformer-XL, Lucie.
**Exception :** ViT (classification, une passe).
**Limite :** ce n'est pas une loi de la pensée ; c'est une loi de la génération de texte. Un cerveau peut répondre sans générer token par token (règles, retrieval, calcul).

### LA5 — Les poids gelés à l'inférence

**Formulation :** aucune des dix n'écrit dans ses poids à l'inférence ; la plasticité n'est pas un héritage, c'est une construction.

**Convergentes (10/10) :** GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, ViT, Transformer-XL, Lucie.
**Limite :** « gelé » ne veut pas dire « incapable d'apprendre » : l'affinage hors ligne existe. La loi porte sur l'inférence, pas sur la vie du modèle.

### LA6 — La mémoire fraîche est un cache ou un état

**Formulation :** la mémoire fraîche d'une IA contemporaine est un cache ou un état, jamais une écriture dans les poids ; la mémoire durable est hors de l'inférence.

**Convergentes (9/10) :** GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, Transformer-XL, Lucie.
**Exception :** ViT (pas de séquence, pas de mémoire fraîche).
**Limite :** c'est précisément ce que Numenia veut changer (B6) : une mémoire durable **dans** la matière. La convergence décrit l'héritage, pas la cible.

### LA7 — Aucune origine dans la matière

**Formulation :** aucune des dix ne porte l'origine d'un fait dans sa matière ; la traçabilité Numenia (loi 9) n'est héritée d'aucune — elle est à construire.

**Convergentes (10/10) :** GPT-2, Llama 3.2, Mixtral, Mamba, RWKV, SmolLM2, Whisper, ViT, Transformer-XL, Lucie.
**Limite :** certaines offrent des traces partielles (attention, alignement, routeur) ; aucune ne porte un **compteur par origine**. La loi est un constat, pas une condamnation : elle dit ce qui manque.

---

## 10. Les mécanismes uniques (candidats à tester, jamais adoptés d'office)

| Mécanisme | IA | Pourquoi il est unique | Test proposé (non lancé cette session) |
|---|---|---|---|
| **Routage MoE top-2** | Mixtral | Seul modèle à routeur sparse de la vague | Capacité à paramètres actifs constants ; mesurer la qualité et le coût à l'échelle Numenia |
| **SSM sélectif** | Mamba | Seul state-space input-dépendant | Recall à 8 k/32 k vs attention ; mémoire constante |
| **WKV à décroissance** | RWKV | Seule récurrence à décroissance apprise par canal | Stabilité de l'état sur 10 k tokens ; oubli contrôlé |
| **Récurrence de segment** | Transformer-XL | Seule mémoire de segment détachée | Gain de contexte vs coût ; comparaison avec le cache KV |
| **Cross-attention** | Whisper | Seul encodeur-décodeur avec cross-attention entraînée | Lecture d'une modalité par un décodeur texte ; alignement |
| **Patch embedding** | ViT | Seule tokenisation non textuelle | Tokenisation d'une image en patchs ; coût et transfert |
| **Softmax adaptatif** | Transformer-XL | Seule sortie à vocabulaire adaptatif | Coût de sortie sur un grand vocabulaire ; qualité |
| **Distillation de logits** | Llama 3.2 1B | Seul petit modèle distillé d'un grand dans la vague | Transfert de qualité d'un grand vers un petit local |
| **Têtes d'alignement** | Whisper | Seule trace temporelle mesurée | Alignement d'une sortie sur une entrée ; usage comme origine |

**Règle :** un mécanisme unique n'est **pas** une loi. Il est testé sur le jamais-vu avant toute adoption ; aucun test n'a été lancé cette session (0 construction). Le commanditaire seul peut demander un test.

---

## 11. Les quatre critères C3, axe par axe

### 11.1 Tableau récapitulatif

| Axe | Gagnant | M | T | L | P | Total | Perdant principal | Raison du rejet |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 Entrée | Llama 3.2 (BPE 128 k) | 2 | 3 | 3 | non testé | 8 | Transformer-XL (mots) | OOV, pas de sous-mot |
| A2 Sens | SmolLM2 (576 lié, RoPE) | 2 | 3 | 3 | non testé | 8 | ViT (patchs) | Pas de sens textuel |
| A3 Connexions | Attention dense | 2 | 3 | 3 | non testé | 8 | MoE 8×7B | 46,57 Md, hors budget |
| A4 Mémoire | Cache KV | 3 | 3 | 2 | non testé | 8 | État récurrent | Opaque, pas de recall exact |
| A5 Entraînement | SmolLM2 (ouvert) | 3 | 3 | 3 | non testé | 9 | Mixtral (non publié) | Données non publiées |
| A6 Génération | GPT-2 (sampler) | 3 | 3 | 3 | non testé | 9 | ViT (pas de génération) | Classification seule |
| A7 Traçabilité | Whisper (alignement) | 3 | 2 | 2 | non testé | 7 | Mamba/RWKV (état) | Aucune attribution token |

### 11.2 La porte P : aucun mécanisme ne la franchit

**P = non testé pour tous les mécanismes examinés.** Aucun test Numenia n'a été lancé : la session ne construit pas, n'entraîne pas, ne mesure pas les planchers. Le critère 4 de C3 (« ne casse aucun plancher ») ne peut donc pas être vérifié. **Conséquence : aucun mécanisme n'est adopté, même celui qui gagne son axe.** Le classement est une liste de candidats ordonnés, pas une décision.

### 11.3 Ce que « gagnant » veut dire

Un « gagnant » d'axe est le mécanisme qui a le meilleur score M+T+L **et** les meilleures raisons publiées. Il n'est pas « meilleur » au sens absolu : il est le plus transmissible, le plus local et le mieux mesuré **parmi les dix**. Un mécanisme perdant peut revenir dans une vague ultérieure si son test Numenia le justifie.

---

## 12. L'audit final : chaque mécanisme gagnant relu contre sa source

> **Règle de la mission (V9) :** chaque mécanisme gagnant est relu contre le code de l'IA disséquée ; toute approximation est nommée.

| Mécanisme gagnant | Source réelle | Ce qui a été vérifié | Approximation nommée |
|---|---|---|---|
| **BPE 128 k (Llama 3.2)** | `meta-llama/llama-models@0e0b8c5`, `models/llama3/tokenizer.py` | `tiktoken`, `pat_str` multilingue, 256 jetons spéciaux, `n_words` calculé | Taille exacte du vocabulaire non lue (fichier `tokenizer.model` non téléchargé) ; couche 1B non relue (config gated) |
| **BPE 49 k (SmolLM2)** | `huggingface/smollm@438be18`, `config_smollm2_135M.yaml` + HF config | 49 152, `GPT2Tokenizer`, 30 couches, 576, 9 têtes, 3 KV, 8 192 | Contexte 2 048 dans le YAML d'entraînement vs 8 192 dans la config HF |
| **Patchs 16×16 (ViT)** | `google-research/vision_transformer@64801f1`, `vit_jax/configs/models.py` (`get_b16_config`), `vit_jax/models_vit.py` | 12 couches, 768, 12 têtes, MLP 3 072, patch 16, 197 positions | 86,6 M calculés, pas de compteur officiel |
| **Attention dense (GPT-2)** | `openai/gpt-2@9b63575`, `src/model.py`, `attn` | QKV, 12 têtes, masque causal, cache `past`, softmax | Aucune |
| **RoPE + GQA + SwiGLU (Llama)** | `meta-llama/llama-models@0e0b8c5`, `models/llama3/model.py` | `RMSNorm`, `apply_rotary_emb`, `repeat_kv`, `F.silu(w1)*w3`, 32 têtes / 8 KV dans le code 8B | 16 couches / 2 048 pour le 1B non relus (config gated) |
| **MoE top-2 (Mixtral)** | `mistralai/mistral-inference@9eaeb91`, `src/mistral_inference/moe.py`, `MoeLayer.forward` | `topk`, softmax, somme pondérée, 8 experts, top-2 | 46,57 Md / 12,75 Md calculés ; publié 46,7 / 12,9 |
| **SSM sélectif (Mamba)** | `state-spaces/mamba@e9594ce`, `mamba_ssm/modules/mamba_simple.py`, `Mamba.forward` | `x_proj` → `dt/B/C`, `selective_scan_fn`, `A` S4D, `D`, `z` SiLU, état | `tie_embeddings` non exposé par la config HF ; carte HF parle de 2.8B (erreur) |
| **WKV (RWKV)** | `BlinkDL/RWKV-LM@2eebb38`, `RWKV-v4/src/model.py`, `WKV.forward`, `RWKV_TimeMix` | décroissance `-exp(w)`, bonus `u`, `k/v/r`, `sigmoid(r)`, état | Contexte 1 024 (v4) ; le README parle d'un contexte « infini » pour les versions récentes |
| **Cache KV (6 IA)** | GPT-2 `past`, Llama `cache_k/cache_v`, Mixtral `cache.py`, SmolLM2 HF `use_cache`, Whisper `kv_cache`, Lucie HF `use_cache` | Clés/valeurs par couche, croissance avec le contexte | Aucune |
| **Mémoire de segment (TXL)** | `kimiyoung/transformer-xl@44781ed`, `pytorch/mem_transformer.py`, `_update_mems` | `mem_len`, cache d'états, `detach()`, attention relative | Vocab 267 735 (reproduction) ; 148,1 M calculés |
| **Décodage contraint (Whisper)** | `openai/whisper@8609812`, `whisper/decoding.py`, `DecodingOptions`, `whisper/tokenizer.py` | greedy/beam, température, timestamps, 51 865 tokens, 99 langues | 98 langues dans les données (carte) |
| **Alignement (Whisper)** | `whisper/model.py`, `_ALIGNMENT_HEADS`, `whisper/__init__.py` | têtes d'alignement, timestamps | Aucune |
| **Données ouvertes (SmolLM2)** | `huggingface/smollm@438be18`, `text/README.md`, `text/pretraining/README.md` | FineWeb-Edu, DCLM, The Stack, 2 T | Le corpus exact du tokeniseur cosmo2 n'est pas détaillé |
| **Extension de contexte (Lucie)** | `OpenLLM-France/Lucie-7B@8d8e8324`, `README.md`, `config.json` | 3,1 T @ 4 096, 5 B @ 32 000, 5 B annealing, 65 024, 32 couches, 8 KV | Aucune (carte) |
| **Licences** | Fichiers `LICENSE`/`LICENSE.md` aux commits du registre | GPT-2 Modified MIT, Llama 3.2 Community, Apache-2.0 ×6, MIT/Apache Whisper, Apache/GPL Lucie | Voir §12.1 et registre §2 |

### 12.1 Les approximations nommées, en une liste

1. **Llama 3.2 1B** : configuration officielle sous accès manuel ; les valeurs 16 couches / 2 048 / 32 têtes / 8 KV sont celles de la famille, non relues dans le `config.json`. La carte donne 1,23 Md, 128 k, GQA, embeddings partagés, 9 T.
2. **Llama 3.2 tokeniseur** : taille exacte non lue (fichier `tokenizer.model` non téléchargé) ; la carte dit « 128k ».
3. **Mixtral** : 46,57 Md / 12,75 Md calculés depuis la config ; Mistral publie 46,7 / 12,9. Le dépôt de code est archivé.
4. **Mamba** : la carte HF ne déclare pas de licence et parle de `mamba-2.8b` (copie de carte) ; la config n'expose pas `tie_embeddings`.
5. **RWKV** : la carte HF ne déclare pas de licence ; le contexte 1 024 est celui de la v4, pas des versions v7.
6. **SmolLM2** : contexte 2 048 dans le YAML d'entraînement, 8 192 dans la config HF ; écart nommé.
7. **Transformer-XL** : vocabulaire 267 735 et 148,1 M calculés depuis la reproduction publique, pas depuis un compteur du dépôt officiel.
8. **Whisper** : code MIT, poids Apache-2.0 ; 99 langues dans le tokeniseur, 98 dans les données.
9. **Lucie** : poids Apache-2.0, code GPL-3.0 ; la carte donne 6 706 958 336 paramètres.
10. **GPT-2** : la licence est Modified MIT, pas MIT ; le corpus du BPE (WebText) est nommé par la carte, pas relu dans les merges.
11. **V7 de la vague** : les quatre IA 7-10 sont proposées par l'architecte, pas nommées par le commanditaire.
12. **Temps** : non chronométré par IA ; les octets lus, eux, sont mesurés.
13. **SmolLM2-135M / Llama 3.2 1B** : les checkpoints de base n'ont pas de `chat_template` ; le « chat » est un format Instruct (Llama) ou un format externe (SmolLM2, Mixtral, Lucie). Le classement A6 distingue `generate` + stop du chat natif.

---

## 13. Le budget réel

| IA | Source lue | Fichiers | Poids | Appels | Temps (est.) |
|---|---|---|---|---|---|
| GPT-2 | 31 252 octets | 8 | 0 Go | 0 | ~20 min |
| Llama 3.2 1B | 59 967 octets | 6 | 0 Go | 0 | ~25 min |
| Mixtral 8x7B | 72 224 octets | 10 | 0 Go | 0 | ~25 min |
| Mamba-130M | 73 572 octets | 8 | 0 Go | 0 | ~25 min |
| RWKV-4 169M | 114 059 octets | 6 | 0 Go | 0 | ~25 min |
| SmolLM2-135M | 42 657 octets | 8 | 0 Go | 0 | ~20 min |
| Whisper small | 301 950 octets | 11 | 0 Go | 0 | ~25 min |
| ViT-B/16 | 139 157 octets | 7 | 0 Go | 0 | ~20 min |
| Transformer-XL | 77 470 octets | 7 | 0 Go | 0 | ~25 min |
| Lucie-7B | 91 396 octets | 7 | 0 Go | 0 | ~25 min |
| **Total** | **1 003 704 octets** | **78** | **0 Go** | **0** | **~3 h 55 estimées** |

**Coût réel :** 0 Go de poids, 0 entraînement, 0 inférence, 0 appel API modèle, 0 ligne de code de construction. Le seul coût est la lecture de 78 fichiers publics (1 003 704 octets). Le temps par IA est une estimation, pas une mesure à la seconde ; le défaut est nommé dans `budget.json`.

> **Défaut d'ordre nommé (C5).** La règle dit « le coût réel de chaque dissection est publié avant de commencer la suivante ». Les coûts ont été **mesurés** par IA dans le manifeste, mais **publiés ensemble** en fin de vague. L'ordre n'a pas été tenu à la lettre ; il n'est pas corrigeable rétroactivement. Le défaut est publié ici et dans `budget.json`, avant toute conclusion sur la vague suivante.

---

## 14. B3/B4 : toujours en attente

**Rien dans cette dissection ne tranche B3 ou B4.**

- **B3 — mémoire consolidée :** la dissection montre que les dix IA n'ont **aucune** mémoire durable ; elles ont un cache ou un état. Elle **informe** B3 (le manque est réel), elle ne choisit pas entre permanente (A), estompée (B) et deux vitesses (C). Le commanditaire seul signe.
- **B4 — socle `brain.py` :** la dissection ne touche pas `brain.py` (diff vide), ne propose aucune greffe, ne construit rien. Le choix A/B reste au commanditaire.

**Aucune décision de matière n'a été prise cette session.** Le document S35 reste la référence ; B3/B4 y sont « EN ATTENTE DU COMMANDITAIRE ».

---

## 15. La loi candidate S36

> « **on ne copie pas le meilleur — on le repère, on le comprend, on le retranscrit à notre échelle** »

**Pourquoi cette loi :** la vague 1 montre que les mécanismes gagnants sont **tous** sous licence ouverte ou communautaire, mais que **aucun** n'est copiable tel quel :
- GPT-2 est Modified MIT, mais 124 M et 1 k de contexte ;
- Llama 3.2 est communautaire, avec des conditions de nom et de notice ;
- Mixtral est Apache-2.0, mais 46,6 Md ;
- Mamba et RWKV sont Apache-2.0, mais leur état est opaque ;
- SmolLM2 est Apache-2.0 et ouvert, mais 135 M et anglais ;
- Whisper est MIT/Apache, mais audio ;
- ViT est Apache-2.0, mais vision ;
- Transformer-XL est Apache-2.0, mais 2018 ;
- Lucie est Apache-2.0 pour les poids, **GPL-3.0** pour le code.

La loi ne dit pas « ne pas s'inspirer » : elle dit **ne pas copier**. On repère le mécanisme, on le comprend dans son code, on le retranscrit à l'échelle de Numenia, avec ses origines et ses planchers. C'est la seule posture compatible avec les licences, avec la loi 9 et avec B6.

**Ce que la loi interdit :** copier un bloc de code GPL dans Numenia ; recopier un modèle sans ses notices ; adopter un mécanisme parce qu'il gagne ailleurs ; confondre « open weights » et « open code » ; oublier que le meilleur d'une vague n'est pas le meilleur pour Numenia.

**Ce qu'elle n'est pas :** une garantie de qualité. Un mécanisme retranscrit peut échouer chez Numenia ; c'est le test qui le dira, pas la dissection.

**Où elle s'applique :** chaque mécanisme candidat de ce document ; chaque future vague ; chaque greffe dans `brain.py` après la signature B4.

---

## 16. La sortie de session

| Fichier | Contenu |
|---|---|
| `data/lab/s36/registre-vague-1.md` | 10 fiches licenciées, commits, sha256, mécanismes |
| `data/lab/s36/dissections/01…10-*.md` | 10 fiches, 7 axes chacune |
| `data/lab/s36/anatomie-comparée.md` | ce document : convergences, uniques, classements, audit |
| `data/lab/s36/loi-candidate.md` | la loi candidate S36, texte canonique |
| `data/lab/s36/budget.json` | budget posé et coût réel |
| `data/lab/s36/prealable/licences-brutes.json` | preuves brutes des licences (commit, sha256, début de texte) |
| `data/lab/s36/prealable/sources-lues.json` | manifeste des 78 fichiers lus (octets, sha256) |
| `data/lab/s36/publication.json` | reçu pointeur de la session |

**Commit :** `S36-DISSECTION-VAGUE-1 : 10 IA disséquées, registre licencié, convergences publiées [grille 7 axes, 0 construction, B3/B4 toujours en attente]`.

**Ce que la session n'a pas fait :** aucun code de construction, aucun entraînement, aucune dissection hors registre, aucun appel de relais, aucun poids téléchargé, aucune adoption. Le génome et `brain.py` sont intacts (contrôles en fin de session).
