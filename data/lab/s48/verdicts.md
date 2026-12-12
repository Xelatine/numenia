# S48 — Verdicts : premier organe, distillation, autonomie

Date : 12 décembre 2026.
Machine : Windows 11, RTX 3070 Laptop 8 Go, torch 2.14.0+cu126, Python 3.12.
Périmètre : un seul organe, `depth-anything-v2-small`, sensor de profondeur
relative. Aucun push.

## 1. Résumé

Numenia a reçu un premier organe **déclaré, isolé et ablatable**. Le cœur S40
est resté intact : **8/8**, holdout **6/8** scellé, hash `c90959d1…`. La matière
a appris une représentation de profondeur par **distillation** : l'élève de
15 137 paramètres passe de **47,08 %** à **99,17 %** sur 480 paires de test
scellées, **sans appeler l'organe**. Le professeur, lui, fait **100 %** sur ces
mêmes paires.

Ce chiffre est un succès sur une tâche nommée et un monde synthétique. Ce n'est
pas une intelligence générale, ni une distance métrique, ni une compréhension
d'objets. Les limites sont au § 6.

## 2. Acte fondateur

L'ancienne formulation « 0 octet de poids d'IA téléchargé » est conservée dans
l'histoire (`mycelia/verdicts_s40.md`) et remplacée par **« 0 poids NON
DÉCLARÉ »** (`data/lab/LOIS-NUMENIA.md`, loi 26 ;
`data/lab/s48/acte-fondateur.md`).

Les trois portes sont tenues :

- **DÉCLARÉ** : nom, révision, source, SHA-256, taille, licence Apache-2.0,
  étiquette loi 9 `organe-depth-anything-v2-small-5426e4f0` ;
- **ISOLÉ** : aucun import du cœur, aucun accès aux moteurs, schéma de sortie
  fermé, hash de `production.pt` identique avant/après appel ;
- **ABLATABLE** : flou rayon 25 → corrélation **0,9944 → −0,1880**, chute
  **1,1825**.

La ratification est l'ordre de mission S48 du 12 décembre 2026. Sans cet ordre,
la règle était : **STOP, ne rien télécharger**.

## 3. L'organe

| Champ | Valeur |
|---|---|
| Nom | `depth-anything-v2-small` |
| Rôle | **sensor** de profondeur relative |
| Révision | `5426e4f0f36572d16453bbda7a8389317b1bef99` |
| Source | `https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf` |
| Poids | `model.safetensors`, **99 173 660 octets** |
| SHA-256 | `3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70` |
| Installation | **99 179 785 octets** |
| Paramètres | **24 785 089** (287 tenseurs) |
| Licence | **Apache-2.0** |
| Loi 9 | code 20, couverture **100 %** |
| Téléchargé | 2026-12-12T17:36:13Z |
| Inférence | `local_files_only=True`, **0 appel réseau** |

## 4. La distillation

| Élément | Valeur |
|---|---|
| Scènes d'entraînement | 120 |
| Validation / calibration | 20 / 20 |
| Test scellé | **40 scènes, 480 paires**, graine 53000, sceau `4c6c18d1…` |
| Élève | 15 137 paramètres, initialisation **aléatoire** (graine 48042) |
| Enseignant | organe, grille 12×16 de proximité relative |
| Pertes | MSE, 180 époques, MSE finale **0,001002** |
| Copie de poids | **0 tenseur** ; architectures disjointes |
| Journal | **120 lignes**, code 21, 60 Ko |
| Checkpoint | `depth_student.pt`, SHA-256 dans `build.json` |
| Loi 9 élève | code 22, couverture **100 %** |

Le test n'a jamais servi à un pas de gradient. Les 120 images du journal sont
disjointes des 40 images de test (hashes vérifiés par T48-R5).

## 5. Autonomie et ablation

Tâche : **ordre de profondeur**. Pour 12 paires de pixels par image, avec un
ratio de profondeur au moins 1,4, le point le plus proche doit recevoir la plus
grande proximité prédite. Vérité : profondeur métrique MuJoCo, grille 12×16.

| Mesure | Avant | Après | Professeur |
|---|---:|---:|---:|
| Paires justes | 226 / 480 | **476 / 480** | 480 / 480 |
| Taux | **47,08 %** | **99,17 %** | **100 %** |
| MAE contre l'organe | 0,3352 | **0,02098** | — |
| Gain | — | **+52,09 points** | — |

Les quatre échecs de l'élève, publiés cas par cas :

| Cas | Justes | Paires fausses | Avant |
|---:|---:|---|---:|
| 20 | 11/12 | 7 | 7/12 |
| 21 | 11/12 | 5 | 5/12 |
| 23 | 10/12 | 0, 3 | 3/12 |

L'organe, lui, fait 12/12 sur ces trois cas. L'élève ne copie donc pas parfaitement
le professeur ; les quatre erreurs restent dans le résultat.

| Ablation | Corrélation avec la vérité |
|---|---:|
| Entrée propre | **0,9944** |
| Entrée floutée (rayon 25) | **−0,1880** |
| Chute | **1,1825** |

Le flou détruit la structure fine dont l'organe a besoin. L'organe n'est donc
pas un décor : il porte une fonction mesurable. Cela ne prouve pas qu'il est
bon sur une vraie pièce.

## 6. Limites honnêtes

### Ce que l'organe ne fait pas

1. Il ne donne pas une **distance métrique** : la sortie est relative et
   normalisée par image.
2. Il ne nomme aucun objet ; il ne dit pas « chaise » ou « mur ».
3. Il n'a pas de mémoire temporelle : une image, une sortie.
4. Il a été entraîné sur des images naturelles ; les scènes MuJoCo sont hors
   distribution. Le 0,9944 est une corrélation de **rang** sur ce monde
   synthétique, pas une précision métrique.
5. Il ne décide pas quand il est appelé : c'est l'orchestrateur.
6. Il n'écrit jamais dans le cœur, la matière ou un moteur.

### Ce que la distillation n'a pas appris

1. **Pas de monde réel** : 120 scènes synthétiques, 40 scènes de test
   synthétiques. Aucune photo de pièce réelle.
2. **Pas de sémantique** : l'élève apprend une grille de proximité, pas des
   catégories d'objets.
3. **Pas de contrôle** : la grille n'est pas encore branchée sur une décision
   motrice. Le lien vers les moteurs reste la matière S46, pas l'élève vision.
   Aucun mouvement de `/library` n'utilise cette grille aujourd'hui ; c'est une
   représentation sensorielle de matière, pas une compétence motrice.
4. **Pas de généralisation hors distribution** : une nouvelle couleur, une
   nouvelle géométrie ou une vraie caméra peuvent casser le 99 %.
5. **Pas de gate utile** : sur 40 cas, le gate appelle 6 fois (15 %) ; l'erreur
   des cas appelés (0,02234) n'est pas inférieure à celle des non appelés
   (0,02074). Le gate a une R² de 0,486 sur 20 cas de calibration, mais **il ne
   prouve pas de gain**. C'est un échec partiel publié, pas un succès.
6. **Pas de test d'identité à chaque image** : le test 8/8 est fait après la
   greffe et après la distillation, pas à chaque appel de l'organe.

### Ce que le protocole ne prouve pas

- La barrière est testée par imports, `sys.modules`, schéma fermé et hash du
  fichier du cœur. Elle ne prouve pas l'absence d'une fuite futur si un
  développeur ajoute un import.
- Le test de dilution utilise la **restitution 8/8** ; le holdout 6/8 est lu
  depuis le résultat scellé, pas réévalué (le holdout reste sacré).
- Le budget de 15–40 Go est un budget de phase 3 ; l'organe en prend 0,62 %.
  Cela ne prouve pas que les 15 Go suffiront à tous les organes suivants.

## 7. Tests T48-R1..R7

Fichier : `data/lab/s48/results/suite.json`. **7/7 verts en 28,655 s** (rejeu après l'entrée typée).

| Test | Objet | Résultat | Temps |
|---|---|---|---:|
| R1 | acte fondateur : ancienne/nouvelle loi, date, ratification | **vert** — 10/10 contrôles | 0,014 s |
| R2 | organe déclaré, loi 9, barrière, schéma fermé | **vert** — 12/12 contrôles, entrée moteur refusée | 13,791 s |
| R3 | ablation : flou rayon 25 | **vert** — chute publique 1,1825 ; 2 cas rejoués | 0,700 s |
| R4 | dilution identitaire S40 après greffe | **vert** — restitution **8/8**, hash `c909…`, holdout 6/8, sceau OK | 4,346 s |
| R5 | distillation, autonomie, journal, zéro copie | **vert** — 12/12 contrôles | 0,276 s |
| R6 | budget d'activation | **vert** — 8/8 contrôles | 0,004 s |
| R7 | zéro régression | **vert** — `test_s46b` **10/10**, mémoire `f2af…`, dialogues `4ede…`, anatomie 20/20, loi 9 **788/788** | 9,534 s |

Détail R7 : la suite S46-B imprime `suite: 10/10 verts` ; la mémoire
sociale garde son digest `f2af0ab3…` ; les dialogues gardent `4ede7a98…` ; les
trois cartes d'anatomie restent 20/20 ; les cinq têtes actives totalisent
**788/788** paramètres étiquetés, couverture 100 %, rechargement strict. Le
journal de poses froid n'est pas figé : S46 l'écrit en direct, il n'entre pas
dans ce digest.

## 8. Budget d'activation après greffe

| Poste | Mesure | Part |
|---|---:|---:|
| Poids de l'organe | 99 173 660 o | 0,6158 % du plancher 15 Go |
| Installation complète | 99 179 785 o | 0,6158 % |
| Latence GPU (médiane de 5) | 59,99 ms | — |
| Latence min / max | 59,12 / 64,96 ms | — |
| Chargement | 1 081,9 ms | — |
| VRAM | 214 598 656 o | 2,56 % des 8 Go de la carte |
| RAM du processus | 1 470 451 712 o | — |
| Dataset de mesure | 22 Mo | hors installation |
| Élève | 67 Ko | hors installation |

Le budget de phase 3 reste à **99,4 % disponible**. Les 15 Go ne sont pas
remplis par ce premier organe.

## 9. La page `/organs`

La page liste l'organe déclaré, ses trois drapeaux, sa loi 9, son hash, sa
licence, son budget et le taux d'autonomie. Elle exécute **l'élève seul** sur un
cas de test par seconde et affiche une fenêtre glissante de 12 cas. Elle
n'appelle jamais l'organe.

Le serveur est lancé sur `127.0.0.1:8768` ; la page est servie avec
`/organs/status` et `/organs/sample`. Aucun CDN.

## 10. Commits et état Git

| Commit | Étape |
|---|---|
| `7d4955a` | acte fondateur, loi 26, textes « non déclaré » |
| `e353634` | choix + manifeste + registre loi 9 de l'organe |
| `dc6d2d6` | greffe : sensor, orchestrateur, barrière, page `/organs` |
| distillation | tests T48, verdicts (voir `git log -1 -- data/lab/s48`) |

Les poids (`data/models/s48/`) et le dataset (22 Mo) ne sont pas versionnés ;
les manifestes, journaux, résultats et hashes le sont. **Push en attente** :
aucun push sans ordre explicite.
