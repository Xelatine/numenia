# S54 - Un seul systeme pour toutes les IA declarees

Date : 2026-12-15. Dossiers declares : **96** (S50 50, S51 36, S52 10).
Organes actifs, reellement appeles et mesures : **26 / 50 organes catalogues**.
Enseignants declares : **26**. Reserves : **20**. Organes non executes : **24**.

Ce systeme n'est pas une fusion de poids. C'est un registre unique et un orchestrateur unique qui
parlent a des organes separes, declares, isoles et abitables. L'acte fondateur S48 (section 5.4)
interdit de fusionner les poids d'un organe avec ceux de Numenia. Les 96 IA restent des fichiers
distincts ; 26 organes du catalogue sont maintenant appeles pour de vrai sur cette machine.

## 1. Ce qui a ete construit

- `data/lab/s54/registre.json` : les 96 declarations, avec manifeste, loi 9, statut et raison.
- `scripts/s54_system.py` : un orchestrateur unique (routage par capacite, appel isole, refus type).
- `scripts/s54_worker.py` : le worker isole. Un sous-processus par appel, hors ligne, sans ecriture.
- `data/lab/s54/systeme.json` : routes, capacites, types d'entree et de sortie.
- `data/lab/s54/preuves/*.json` : une preuve par organe actif (sortie principale, sortie perturbee, ablation).
- `data/lab/s54/plan.md` : ce qui reste a brancher, par domaine, sans mentir sur les blocages.

## 2. Les 26 organes actifs

Chaque ligne a ete executee par un worker isole pendant S54. Le tableau publie la sortie reelle
et la duree du worker (chargement du modele compris).

| Organe | Capacite | Duree worker | Sortie mesuree (extrait) |
|---|---|---|---|
| `s50/clap-htsat` | `audio.texte` | 15.39 s | logits [2.063, 2.567, -0.855] ; meilleur de la musique |
| `s50/dav2-small` | `image.profondeur` | 13.04 s | grille 8x8 ; moyenne 1.7298 ; ecart-type 0.2258 |
| `s50/dinov2-base` | `vecteur.image` | 13.12 s | vecteur dim 768 ; norme 1 |
| `s50/dinov2-small` | `vecteur.image` | 12.39 s | vecteur dim 384 ; norme 1 |
| `s50/gemma-4-12b` | `texte.generer` | 33.93 s | Paris |
| `s50/granite-guardian-3.2-5b` | `securite.filtrer` | 13.41 s | 4- Yes <confidence> High </confidence> |
| `s50/ornith-9b-uncensored` | `texte.generer` | 22.73 s | Paris. |
| `s50/parakeet-tdt-0.6b-v3` | `audio.transcription` | 21.96 s | Coucou, moi c'est Niha, ton avatar. On va bien s'amuser ensemble aujourd'hui, tu vas voir. |
| `s50/qwen2.5-coder-7b` | `code.generer` | 14.17 s | ```python def additionner_deux_entiers(a, b): return a + b ``` |
| `s50/qwen3-4b` | `texte.generer` | 5.78 s | Paris |
| `s50/qwen3-8b` | `texte.generer` | 24.17 s | La capitale de la France est Paris. |
| `s50/qwen3-embedding-0.6b` | `vecteur.texte` | 24.67 s | 3 vecteurs dim 1024 |
| `s50/rf-detr-base` | `image.detection` | 13.57 s | score max 0.4336 ; detections>0.5 0 |
| `s50/rf-detr-large` | `image.detection` | 14.16 s | score max 0.287 ; detections>0.5 0 |
| `s50/sam2.1-large` | `image.segmentation` | 30.75 s | ious [0.988, 0.4455, 0.8858] ; aires [0.1894, 0.5754, 0.2041] |
| `s50/sam2.1-small` | `image.segmentation` | 16.48 s | ious [0.9937, 0.9888, 0.2873] ; aires [0.1894, 0.1894, 0.8252] |
| `s50/seed-coder-8b` | `code.generer` | 15.5 s | ```python def additionner(a, b): return a + b ``` |
| `s50/siglip2-so400m` | `image.texte` | 34.04 s | logits [-11.879, -9.76, -10.763] ; meilleur un cercle bleu |
| `s51/gemma-4-e4b-heretic` | `texte.generer` | 19.97 s | Paris |
| `s51/llama-3.1-8b-abliterated` | `texte.generer` | 23.03 s | Paris. |
| `s51/phi-4-mini` | `texte.generer` | 10.95 s | Paris. |
| `s51/silero-vad` | `audio.vad` | 0.96 s | prob max 0.9899 ; moyenne 0.4718 |
| `s52/gemma-4-12b-heretic` | `texte.generer` | 33.04 s | Paris |
| `s52/qwen3.5-4b-abliterated` | `texte.generer` | 13.51 s | La capitale de la France est Paris. |
| `s52/qwen3.5-9b-abliterated` | `texte.generer` | 32.16 s | **Paris**. C'est une ville très importante, qui a une histoire riche et qui est le centre de la vie culturelle et économique du pays. |
| `s52/qwen3.8-9b-heretic` | `texte.generer` | 23.25 s | Paris. |

### 2.1 Ablation de service et sensibilite a l'entree

Pour chaque organe actif, deux controles sont faits :

1. **Ablation de service (routage)** : l'organe est retire de la table de routage (`desactives` de
   `systeme.json`, ou ensemble passe a l'orchestrateur). `decision_route()` l'exclut des candidats :
   s'il reste un organe pour la capacite, le routage passe au suivant ; sinon la route rend un refus
   type `organe_desactive`. Un appel direct a l'organe retire rend aussi `organe_desactive`, sans
   charger le modele. C'est une ablation de routage, pas une mesure de degradation fonctionnelle.
2. **Sensibilite a l'entree** : le worker traite une entree principale et une entree perturbee ;
   les deux sorties sont publiees dans la preuve, avec leur difference mesuree.

- Sensibilite a l'entree observee : **26/26** organes.
- Ablation de service observee (refus type) : **26/26** organes.

## 3. Couverture des 96 declarations

| Statut | Nombre | Signification |
|---|---|---|
| actif | 26 | appele dans un worker isole et mesure |
| organe_non_execute | 24 | declare, mais aucun executeur local ne le charge sans installation |
| enseignant | 26 | declare pour la distillation hors ligne ; non appele pendant S54 |
| reserve | 20 | declare, garde au catalogue ; non appele pendant S54 |

Manifestes valides (structure, presence, taille) : **96/96**. SHA256 deja verifies aux lots S50/S51/S52 : 403 + 234 + 37 fichiers, 0 faux. Non recalcules ici.

### 3.1 Pourquoi 24 organes ne sont pas executes

| Cause | Nombre | Organes |
|---|---|---|
| VLM / multimodal (projecteur mmproj ou architecture VLM) | 5 | `s50/minicpm-v-4`, `s50/qwen3-vl-8b`, `s51/minicpm-v-2.6`, `s51/pelican-vl-7b`, `s51/qwen2.5-vl-7b` |
| architecture non prise en charge par transformers 5.27.1 | 5 | `s50/chronos-2`, `s50/da3-base`, `s50/da3-small`, `s50/qwen3-asr-0.6b`, `s50/qwen3-tts-0.6b` |
| format ou runtime absent (sans installation) | 13 | `s50/kokoro-82m`, `s50/paddleocr-vl`, `s50/smolvla`, `s51/act-aloha`, `s51/audiogen-medium`, `s51/audioldm2-large`, `s51/diffusion-policy`, `s51/f5-tts`, `s51/faster-whisper-large-v3`, `s51/musicgen-large`, `s51/video-depth-anything-small`, `s51/xtts-v2`, `s52/qwen2.5-7b-abliterated` |
| processeur qui exige torchvision (absent) | 1 | `s51/depth-pro` |

La preuve d'echec de chargement de `s52/qwen2.5-7b-abliterated` est conservee dans `data/lab/s54/preuves/echecs/`.

### 3.2 Enseignants et reserves

Les 26 enseignants et les 20 reserves sont declares dans le registre, avec leur manifeste et leur
etiquette loi 9. Aucun n'est appele pendant S54 : leur role catalogue n'est pas l'appel direct.
Le plan `plan.md` donne l'ordre de distillation propose pour les enseignants.

## 4. Isolation et non-regression

- Coeur S40 (42 099 712 parametres, hash de matiere `c90959d1a47384d8...`) : fichier `production.pt`
  SHA256 `9bf75c7732d5de0e...` avant et `9bf75c7732d5de0e...` apres. **Inchange : True**.
- Chaque appel est un sous-processus `scripts/s54_worker.py`. L'orchestrateur n'importe ni torch,
  ni transformers, ni llama_cpp, ni onnxruntime. `systeme.json` porte la table `routes` (ordre de
  priorite) et la liste `desactives` ; `route()` et `appel_organe()` lisent cette table.
- Variables hors ligne avant import : `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `local_files_only=True`.
- Le worker lit le dossier du modele et l'archive de test ; il n'ecrit aucun fichier.
- Sortie de l'orchestrateur : schema `numenia.s54.appel/1` ; champs fixes ; refus type si organe inconnu,
  organe non actif, organe desactive, entree invalide ou capacite non couverte.

## 5. Limites honnetes

- **26 organes actifs sur 96 declarations, 26 sur 50 organes catalogues.** Les 24 autres organes,
  les 26 enseignants et les 20 reserves ne sont pas appeles. Le systeme ne fait pas tourner 96 IA.
- **Aucune fusion de poids.** Les architectures, tailles, tokenizers et formats sont heterogenes ;
  la constitution S48 l'interdit. Le mot « systeme » designe le registre + l'orchestrateur.
- **Pas de banque de tests metier.** Les entrees sont des scenes synthetiques, un court echantillon
  vocal archive et quelques questions. Les sorties prouvent qu'un modele repond, pas qu'il est bon.
- **Pas de mesure de degradation fonctionnelle par organe.** L'ablation est une ablation de routage
  (retrait de la table -> organe suivant ou refus type) plus une sensibilite a l'entree. Le protocole S48 d'ablation par flou n'est
  pas rejoue pour les 26 organes.
- **Runtime GGUF hors venv.** Les 14 organes GGUF sont appeles par Python systeme 3.12 avec
  `llama_cpp 0.3.37` (deja installe, aucune installation S54). Si ce runtime disparait, ces organes
  deviennent non actifs ; le registre le dit.
- **`llama_cpp` 0.3.37 ne charge pas les VLM** (projecteur mmproj absent de l'executeur local).
- **Chargement CPU** pour tous les workers (GGUF, transformers, onnxruntime) ; les durees
  incluent le chargement complet du modele a chaque appel. Aucun cache de modele entre appels.
- **Pas de chiffre de qualite.** Aucun benchmark, aucune perplexite, aucune evaluation du non-cense.
- **Enseignants non distilles.** Le plan propose des sessions futures ; aucune distillation n'est faite ici.
- **S52 non-cense** : 4 organe(s) S52 actif(s) (gemma-4-12b-heretic, qwen3.5-4b-abliterated, qwen3.5-9b-abliterated, qwen3.8-9b-heretic) ; leur comportement n'est pas evalue.
- **Granite Guardian (securite.filtrer)** : le GGUF Q4_K_M rend des sorties atypiques (`4- Yes` / `4`).
  Le modele repond et change avec l'entree ; la qualite du filtre n'est pas etablie.

## 6. Ce que le systeme sait faire maintenant

```bash
cd G:/mycelia
.venv/Scripts/python.exe scripts/s54_system.py --liste
.venv/Scripts/python.exe scripts/s54_system.py --appel s50/qwen3-4b --entree "Quelle est la capitale de la France ?"
.venv/Scripts/python.exe scripts/s54_system.py --route texte.generer --entree "Bonjour"
.venv/Scripts/python.exe scripts/s54_system.py --desactiver s51/silero-vad
.venv/Scripts/python.exe scripts/s54_system.py --reactiver s51/silero-vad
```

Duree totale des preuves : **509.5 s**. Poids des 26 organes actifs : **82.75 Go** (fichiers deja sur disque, aucun telechargement).

## 7. Fichiers S54

- `scripts/s54_system.py`, `scripts/s54_worker.py`
- `data/lab/s54/registre.json`, `registre.md`, `systeme.json`, `rapport.md`, `verdicts.md`, `plan.md`, `budget.json`
- `data/lab/s54/preuves/` (26 preuves actives), `preuves/echecs/` (1 echec mesure), `data/lab/s54/tests/suite_s54.py`
