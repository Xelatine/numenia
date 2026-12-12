# S48 — Choix du premier organe : profondeur monoculaire

Date : 12 décembre 2026.
Décision : **un seul organe**, Depth Anything V2 Small, comme **sensor de
profondeur relative**. Il n'est ni un cerveau, ni un décideur, ni une source de
moteur.

## 1. Les candidats, avec leurs limites

| Candidat | Utilité immédiate | Taille | Licence | Limite décisive |
|---|---|---:|---|---|
| Vision 2D (détection d'objets) | nommer et localiser des objets | 6–170 Mo selon le modèle | souvent AGPL (YOLO) ou lourde | la licence AGPL contamine le dépôt ; les classes sont un jeu fermé |
| **Profondeur monoculaire** | **distance relative, obstacles, gauche/centre/droite** | **99,2 Mo** | **Apache-2.0** | profondeur relative, pas de sémantique |
| Langage (petit LLM) | dialogue, reformulation | 1,5–15 Go | variable | le cœur S40 est déjà un cerveau de langage ; un LLM de 7B prendrait presque tout le budget et menacerait l'identité |
| STT (Whisper) | entendre la parole | 0,4–3 Go | MIT | Vosk local existe déjà (68,5 Mo) ; gain marginal pour un coût supérieur |

## 2. Pourquoi la profondeur

Numenia a déjà la parole (S40, Piper, Vosk) et le mouvement (Go2, Panda). Ce qui
lui manque pour **comprendre son environnement** est une mesure spatiale : où
est le vide, où est l'obstacle, quel côté est le plus proche. La profondeur
monoculaire donne cette mesure **sans objet nommé, sans API, sans nuage**.

Le choix est chiffré :

| Critère | Mesure |
|---|---:|
| Poids | **99 173 660 octets** |
| Installation complète | **99 179 785 octets** |
| Part du budget bas de phase 3 (15 Go) | **0,6158 %** |
| Paramètres | **24 785 089** |
| Latence GPU, 5 appels | **53,431 ms** médiane (52,097–54,676) |
| VRAM mesurée | **214 598 656 octets** |
| Chargement | **1 016,3 ms** |
| Licence | **Apache-2.0** |
| Réseau à l'inférence | **0 appel** (`local_files_only=True`) |

Le budget de 15–40 Go reste donc à **99,4 % disponible** pour les organes
suivants. La taille n'est pas un argument de prestige : c'est ce qui permet de
greffer plusieurs sens sans saturer la machine.

## 3. Provenance et installation hors ligne

| Champ | Valeur |
|---|---|
| Nom | `depth-anything-v2-small` |
| Dépôt | `https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf` |
| Révision | `5426e4f0f36572d16453bbda7a8389317b1bef99` |
| Fichier de poids | `model.safetensors` |
| SHA-256 | `3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70` |
| Licence | Apache-2.0 (métadonnée du dépôt, README) |
| Date de téléchargement | 2026-12-12T17:36:13Z |

Installation :

1. télécharger la révision épinglée dans
   `data/models/s48/depth-anything-v2-small/` ;
2. recalculer la taille et le SHA-256 des quatre fichiers ;
3. vérifier la licence et l'étiquette loi 9 `organe-depth-anything-v2-small-5426e4f0` ;
4. charger avec `transformers==5.27.1`, `use_kernels=False`,
   `local_files_only=True` ;
5. refuser le chargement si un octet diffère du manifeste.

Les poids ne sont pas versionnés dans Git. Le manifeste
`data/lab/s48/organs/manifest.json` et le registre
`data/lab/s48/organs/law9-organ.json` le sont. La réinstallation hors ligne
consiste à remettre les quatre fichiers au même chemin et à vérifier le hash.

## 4. Ce que l'organe ne fait pas

- Il ne donne pas une distance métrique : sa sortie est une **profondeur
  relative**, normalisée par image.
- Il ne nomme aucun objet.
- Il n'a pas de mémoire temporelle : une image, une sortie.
- Il a été entraîné sur des images naturelles ; les scènes MuJoCo synthétiques
  sont hors distribution. La mesure de la session le dit.
- Il ne décide pas quand il est appelé : c'est l'orchestrateur.
- Il n'écrit jamais dans le cœur S40, dans la matière ou dans un moteur.

## 5. Décision

**Depth Anything V2 Small est le premier organe de Numenia.** Il est déclaré,
isolé et ablatable. Le protocole de greffe et la distillation sont dans
`data/lab/s48/architecture-greffe.md` et `data/lab/s48/verdicts.md`.
