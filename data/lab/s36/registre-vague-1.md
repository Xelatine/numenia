# S36 — REGISTRE DE LA VAGUE 1

**Ouvert le 5 décembre 2026. Dix IA, dix licences vérifiées au dépôt, aucun poids téléchargé.**
**Règle :** une IA sans licence vérifiée n'entre pas dans la grille ; une licence ambiguë ou une restriction rédhibitoire l'écarte, avec raison publiée ; une licence **conditionnelle explicite** (Llama 3.2) est admise avec ses conditions nommées, et le commanditaire peut l'écarter. Le champ `licence` n'est jamais rempli par la fiche marketing : il est lu dans le fichier de licence du dépôt officiel, au commit examiné.

> **Portée de la vérification.** Pour chaque IA : dépôt officiel ouvert, fichier de licence lu, commit noté, sha256 du fichier calculé, permissions (usage commercial, modification, redistribution) et conditions relevées. Les poids n'ont pas été téléchargés : la dissection lit la licence, la configuration, le code d'architecture et la carte. Le coût est publié dans `budget.json`.

## 1. Les dix fiches

| # | IA | Famille | Taille | Licence vérifiée | Commit examiné | Date | Statut |
|---|---|---|---|---|---|---|---|
| 1 | **GPT-2** | transformeur dense | 124 M | Modified MIT | `openai/gpt-2@9b63575` | 2026-12-05 | disséquée |
| 2 | **Llama 3.2 1B** | transformeur moderne | 1,23 Md | Llama 3.2 Community License | `meta-llama/llama-models@0e0b8c5` | 2026-12-05 | disséquée |
| 3 | **Mixtral 8x7B** | MoE sparse | 46,57 Md total / 12,75 Md actifs | Apache-2.0 | `mistralai/mistral-inference@9eaeb91` | 2026-12-05 | disséquée |
| 4 | **Mamba-130M** | state-space | 130 M | Apache-2.0 | `state-spaces/mamba@e9594ce` | 2026-12-05 | disséquée |
| 5 | **RWKV-4 169M** | récurrent linéaire | 169 M | Apache-2.0 | `BlinkDL/RWKV-LM@2eebb38` | 2026-12-05 | disséquée |
| 6 | **SmolLM2-135M** | transformeur compact | 135 M | Apache-2.0 | `huggingface/smollm@438be18` | 2026-12-05 | disséquée |
| 7 | **Whisper small** | encodeur-décodeur audio | 244 M | MIT (code) / Apache-2.0 (poids) | `openai/whisper@8609812` | 2026-12-05 | disséquée (proposée) |
| 8 | **ViT-B/16** | encodeur vision | 86,6 M | Apache-2.0 | `google-research/vision_transformer@64801f1` | 2026-12-05 | disséquée (proposée) |
| 9 | **Transformer-XL** | transformeur à mémoire de segment | 148,1 M | Apache-2.0 | `kimiyoung/transformer-xl@44781ed` | 2026-12-05 | disséquée (proposée) |
| 10 | **Lucie-7B** | transformeur francophone | 6,71 Md | Apache-2.0 (poids) / GPL-3.0 (code) | `OpenLLM-France/Lucie-Training@2335d56` | 2026-12-05 | disséquée (proposée) |

**Aucune IA n'est écartée pour licence.** Les dix permettent la lecture, la modification et la redistribution, avec des conditions nommées ci-dessous. Les quatre IA 7 à 10 sont **proposées par l'architecte** (V7 : le commanditaire n'en a pas nommé quatre) et disséquées comme propositions ; le commanditaire peut les remplacer avant toute construction. Aucune n'est adoptée.

## 2. Les licences, en détail

### 2.1 GPT-2 — Modified MIT

- **Fichier :** `LICENSE`, 1 403 octets, sha256 `0dbeda4bc78823b1d67ec0ee414d8690ee4cad826bc9c147b215adc3af202436`.
- **Dépôt :** `https://github.com/openai/gpt-2`, commit `9b63575ef42771a015060c964af2c3da4cf7c8ab` (26 janvier 2024).
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec la notice de copyright et de permission dans les copies.
- **Condition :** OpenAI « demande » d'indiquer que le contenu a été créé avec GPT-2 et d'en faire un usage responsable. C'est une **demande**, pas une condition formelle du grant ; la condition formelle est la notice.
- **Écart nommé :** le cahier S35 annonçait « MIT » ; la licence réelle est **Modified MIT** — plus permissive que MIT sur le contenu généré, avec une demande d'attribution. Aucun obstacle à la dissection.

### 2.2 Llama 3.2 1B — Llama 3.2 Community License

- **Fichier :** `models/llama3_2/LICENSE`, 7 669 octets, sha256 `8cc15535a8a34b41888f644b339a1a9eb428af793a4f5e24df58a3e5b1487d74`.
- **Dépôt :** `https://github.com/meta-llama/llama-models`, commit `0e0b8c519242d5833d8c11bffc1232b77ad7f301` (10 octobre 2025). Le `LICENSE` à la racine (78 octets) est un pointeur ; le fichier du modèle fait foi.
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, sous conditions.
- **Conditions :** (1) fournir une copie de l'accord ; (2) afficher « Built with Llama » ; (3) si un modèle dérivé est distribué, son nom commence par « Llama » ; (4) conserver la notice d'attribution ; (5) respecter la politique d'usage acceptable ; (6) au-delà de 700 M d'utilisateurs actifs mensuels, demander une licence à Meta.
- **Statut :** licence communautaire, **non OSI**, acceptée au titre de C1 (poids ouverts, termes vérifiés). La dissection est autorisée ; une réutilisation du modèle dans Numenia devrait porter le nom et les notices — ce n'est pas une adoption.

> **Exception V1 motivée.** La licence Llama 3.2 est **conditionnelle**, pas ambiguë : elle autorise explicitement le commercial, la modification et la redistribution, sous les six conditions ci-dessus. La session l'admet comme conditionnelle, pas comme libre. Si le commanditaire juge la clause 700 M MAU (ou le nom « Llama ») rédhibitoire, Llama est écartée et remplacée — la décision lui revient.

### 2.3 Mixtral 8x7B — Apache-2.0

- **Fichier :** `LICENSE`, 11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`.
- **Dépôt :** `https://github.com/mistralai/mistral-inference`, commit `9eaeb91c17450e09021b6065a1d5cc69876507c8` (16 juin 2026). **Dépôt archivé** : lecture seule, écart nommé.
- **Poids :** HF `mistralai/Mixtral-8x7B-v0.1@fc7ac946`, licence déclarée `apache-2.0`.
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec notice et grant de brevet.

### 2.4 Mamba-130M — Apache-2.0

- **Fichier :** `LICENSE`, 11 348 octets, sha256 `760939b000194d04548ede6a857bbe735d1695d8422ec85955c8e2bd7f4b95c5`.
- **Dépôt :** `https://github.com/state-spaces/mamba`, commit `e9594ce1c732d97440f0332fdc43170a2294dbfa` (22 juillet 2026).
- **Poids :** HF `state-spaces/mamba-130m-hf@1e76775` ; la carte **ne déclare pas de licence** et parle encore de `mamba-2.8b` (copie de carte). Écart de documentation nommé ; la licence du dépôt officiel fait foi.
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec notice et grant de brevet.

### 2.5 RWKV-4 169M — Apache-2.0

- **Fichier :** `LICENSE`, 11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`.
- **Dépôt :** `https://github.com/BlinkDL/RWKV-LM`, commit `2eebb381a6160837ac45896c60d6963ef3cda929` (4 novembre 2026).
- **Poids :** HF `RWKV/rwkv-4-169m-pile@46bdc28` ; la carte **ne déclare pas de licence**. Écart de métadonnées nommé ; la licence du dépôt officiel fait foi.
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec notice et grant de brevet.

### 2.6 SmolLM2-135M — Apache-2.0

- **Fichier :** `LICENSE`, 11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`.
- **Dépôt :** `https://github.com/huggingface/smollm`, commit `438be18dae658a638f3a6976fdf5190bb6d68619` (3 octobre 2026).
- **Poids :** HF `HuggingFaceTB/SmolLM2-135M@93efa2f0`, licence déclarée `apache-2.0`.
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec notice et grant de brevet.

### 2.7 Whisper small — MIT (code) / Apache-2.0 (poids)

- **Code :** `LICENSE`, 1 063 octets, sha256 `b5d65a59060e68c4ff940e1eddfa6f94b2d68fdf58ed7f4dd57721c997e35e9d`, dépôt `openai/whisper@8609812` (31 août 2026). MIT : commercial, modification, redistribution, notice.
- **Poids :** HF `openai/whisper-small@973afd24`, licence déclarée `apache-2.0`. Apache : commercial, modification, redistribution, notice, grant de brevet.
- **Écart nommé :** deux licences différentes pour le code et les poids ; les deux sont permissives, mais la notice à joindre n'est pas la même. Aucun obstacle à la dissection.

### 2.8 ViT-B/16 — Apache-2.0

- **Fichier :** `LICENSE`, 11 357 octets, sha256 `4bebd04f269afe8437d003b4254204bd841dcb8106b96cb72158803ff9d711c2`.
- **Dépôt :** `https://github.com/google-research/vision_transformer`, commit `64801f1b3b367b3611cc27a3d45cc22870a36fb3` (1er août 2026).
- **Poids :** HF `google/vit-base-patch16-224@3f49326e`, licence déclarée `apache-2.0`.
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec notice et grant de brevet.

### 2.9 Transformer-XL — Apache-2.0

- **Fichier :** `LICENSE`, 11 357 octets, sha256 `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4`.
- **Dépôt :** `https://github.com/kimiyoung/transformer-xl`, commit `44781ed21dbaec88b280f74d9ae2877f52b492a5` (10 avril 2019).
- **Commercial :** oui. **Modification :** oui. **Redistribution :** oui, avec notice et grant de brevet.

### 2.10 Lucie-7B — Apache-2.0 (poids) / GPL-3.0 (code)

- **Poids :** HF `OpenLLM-France/Lucie-7B@8d8e8324`, `LICENSE.md`, 12 623 octets, sha256 `4b07cb7bcf39c9f379866e25b0e3f6738a683511bd639a83b65969cf80b48925`. Apache-2.0 : commercial, modification, redistribution, notice.
- **Code d'entraînement :** `OpenLLM-France/Lucie-Training@2335d56`, `LICENSE`, 35 149 octets, sha256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`. **GPL-3.0** : copyleft ; toute réutilisation du code contamine le dérivé.
- **Commercial :** oui pour les poids ; le code GPL autorise aussi le commercial, mais impose la redistribution du code dérivé sous GPL. **Modification :** oui. **Redistribution :** oui, avec les conditions de chaque licence.
- **Écart nommé :** le modèle et son code n'ont pas la même licence. La dissection des **mécanismes** ne copie pas le code ; la loi candidate S36 s'applique.

## 3. Mécanismes spéciaux par IA

| IA | Mécanismes spéciaux |
|---|---|
| GPT-2 | BPE octet, positions apprises, embeddings liés, cache KV, top-k/top-p |
| Llama 3.2 1B | RoPE, GQA, SwiGLU, RMSNorm, embeddings partagés, distillation, SFT+RS+DPO |
| Mixtral 8x7B | MoE top-2 sur 8 experts, SwiGLU, GQA, RoPE, cache KV, 32 k |
| Mamba-130M | SSM sélectif input-dépendant, S4D, convolution causale, état constant |
| RWKV-4 169M | WKV à décroissance, channel-mix, token shift, état constant, mode RNN |
| SmolLM2-135M | Llama compact, GQA 3 têtes K/V, embeddings liés, 8 k, données ouvertes |
| Whisper small | encodeur audio + décodeur, cross-attention, mel, têtes d'alignement, timestamps |
| ViT-B/16 | patchs 16×16, token cls, positions apprises, attention bidirectionnelle |
| Transformer-XL | attention relative, récurrence de segment, softmax adaptatif |
| Lucie-7B | Llama 3.1, tokeniseur 65 k français, extension 4 k→32 k, annealing |

## 4. IA vérifiées mais non inscrites

Deux candidates ont été regardées pendant la vérification des licences ; elles ne sont pas dans la vague 1 :

- **CroissantLLM** (HF `croissantllm/CroissantLLMBase@47baabdf`, licence `mit`) : aucun dépôt de code officiel retrouvé (le dépôt `croissantllm/CroissantLLM` renvoie 404 ; les dépôts trouvés sont des réimplémentations). **Non inscrite** faute de source d'architecture officielle, pas pour licence. Une vague ultérieure peut l'inscrire si le dépôt officiel est publié.
- **Pythia** (`EleutherAI/pythia@a19eecb`, Apache-2.0) : licence vérifiée, mais non inscrite pour ne pas dupliquer le créneau « mini transformeur » déjà tenu par SmolLM2. Remplaçante possible de SmolLM2 si le commanditaire préfère les checkpoints d'interprétabilité.

**Aucune de ces deux n'a été disséquée** : la vague 1 reste à dix, conformément à C5.

## 5. Ce que le registre ne dit pas

- Il ne dit pas qu'un mécanisme est adopté : le statut est `disséquée`, jamais `retenu`.
- Il ne dit pas que les licences sont compatibles avec une **réutilisation du code** dans Numenia : Apache-2.0 et MIT le permettent avec notice ; GPL-3.0 impose le copyleft ; la licence Llama impose ses conditions. La loi candidate S36 répond : on ne copie pas, on retranscrit.
- Il ne dit pas que les poids sont téléchargés : aucun ne l'a été. La taille et les mécanismes sont lus dans les configurations, les cartes et le code.
- Il ne dit pas que les quatre IA 7-10 sont choisies : elles sont **proposées**, le commanditaire peut les remplacer.
