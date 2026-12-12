# S48 — Protocole de greffe du premier organe

Date : 12 décembre 2026.
Organe : `depth-anything-v2-small`, zone `vision.profondeur`.
Rôle : **sensor**. La décision reste à la matière S46.

## 1. Place dans la cartographie

La zone est une **zone déclarée** de l'architecture S47, pas un nouveau cerveau :

```
environnement (image RGB)
        │
        ▼
orchestrateur ── route géométrique : image + intent vision
        │
        ▼
ORGANE depth-anything-v2-small   (sensor, hors cœur, hors matière)
        │  sortie typée depth.sides/1
        ▼
élève de matière (15 137 paramètres, né par distillation)
        │  grille 12×16 de proximité relative
        ▼
décision de la matière S46 ──→ entrées nommées ──→ moteur
```

Aucun trait ne relie l'organe directement à un moteur. L'organe ne reçoit jamais
un angle, une cible ou un identifiant de moteur.

## 2. Étiquette loi 9

`organe-depth-anything-v2-small-5426e4f0`, code **20**, couverture **100 %**,
287 tenseurs, 24 785 089 paramètres. Le registre
`data/lab/s48/organs/law9-organ.json` nomme chaque tenseur.

L'élève porte le code **22** : « représentation de matière née par
distillation ». Ses 15 137 paramètres sont dans
`data/lab/s48/distillation/student-law9.json`. Le journal d'enseignement porte
le code **21** : une ligne par exemple d'entraînement, avec l'image, le hash de
sortie de l'organe et l'étiquette `enseignement reçu de
organe-depth-anything-v2-small, session S48`.

## 3. Interface typée

Entrée :

```
{type: "image.rgb", id: "frame", value: uint8[180,240,3]}
```

Sortie :

```
{ok, organ, version, role: "sensor", input_type: "image.rgb",
 output_type: "depth.sides/1", zones: [gauche, centre, droite],
 nearest_zone: 0|1|2, confidence, depth_grid: 12×16,
 latency_ms, law9, writes: [], output_hash}
```

Le schéma est fermé : aucun champ `motor`, `motors`, `target`, `joint`,
`named_inputs` ou `action` n'existe. `DepthOrgan.receive(request)` vérifie le
type, l'identifiant et la valeur avant tout tenseur ; une entrée qui n'est pas
une image RGB est refusée par `TypeError` ou `ValueError` (test R2).

## 4. Barrière

La barrière est testée, pas seulement écrite :

1. **Imports** : `mycelia/organs/*.py` n'importe ni `mycelia.core`, ni
   `mycelia.body`, ni `mycelia.salle`, ni `scripts`.
2. **Processus** : importer l'organe et l'élève ne charge pas `mycelia.core`
   dans `sys.modules`.
3. **Fichier** : le SHA-256 de `production.pt` est identique avant et après un
   appel de l'organe.
4. **Sortie** : le schéma fermé refuse un champ moteur.
5. **Écriture** : `DepthOrgan.receive` et `describe` n'écrivent aucun fichier. Les seuls écrits
   de la session sont les checkpoints de l'élève et les journaux de mesure.

Le cœur S40 reste **né localement et verrouillé** : hash `c90959d1…`, identité
**8/8**, holdout **6/8** scellé. Le test de dilution est T48-R4.

## 5. Orchestrateur

Deux étages :

- **route géométrique** : `image.rgb` + intent `observer|eviter|depth|voir` →
  `depth-anything-v2-small` ; le texte ne va nulle part (pas d'organe langage
  dans S48) ;
- **gate d'erreur** : régression linéaire locale sur cinq features de l'élève
  (écart-type, moyenne, amplitude de la grille, contraste et moyenne de
  l'image). Il prédit l'erreur de grille et appelle l'organe au-dessus du
  quantile 0,8 de la calibration.

Le gate est né localement, jamais téléchargé. Il ne décide **que l'appel** ; il
n'écrit ni le cœur, ni la matière, ni un moteur.

**Limite mesurée :** sur 40 cas de test, il appelle 32 fois (80 %) ; l'erreur
des cas appelés (0,02885) n'est pas inférieure à celle des cas non appelés
(0,027945). Le gate n'a donc **pas prouvé** de gain (R² de calibration 0,304).
C'est publié ; l'autonomie est mesurée sans lui, avec l'élève seul. La route
`/organs/observe` rend ce gate exécutable : l'organe n'est chargé que s'il dit
oui.

## 6. Distillation

- 120 scènes d'entraînement, 20 de validation, 20 de calibration, **40 de test
  scellées avant le premier appel** (graine 53000, sceau des images
  `4c6c18d1…`). Les **480 paires** sont aussi scellées avant le chargement de
  l'organe et le premier pas de gradient : `test_seal.json`, sceau
  `7828f603…`.
- L'avant et l'après partent de la **même initialisation** (graine 48042,
  checkpoint `b34333ac…`) ; la graine 48043 ne mélange que les exemples.
- L'organe décrit chaque scène : grille 12×16 de proximité relative.
- L'élève part de poids **aléatoires** (graine 48042), apprend par MSE pendant
  180 époques. **Aucun tenseur de l'organe n'est copié** : architectures
  différentes, aucun `load_state_dict` de l'organe, `teacher_weights_copied: 0`.
- Le test n'entre dans aucun pas de gradient. Le journal d'enseignement ne
  contient que les 120 images d'entraînement.
- Après gel de l'élève, le test est lu une fois : 480 paires de pixels à ratio
  de profondeur ≥ 1,4. Le point le plus proche doit recevoir la plus grande
  proximité prédite : **475/480 (98,96 %)** après, **226/480 (47,08 %)** avant,
  professeur **480/480**. Les cinq erreurs sont publiées dans `verdicts.md`.

## 7. Budget d'activation

| Poste | Mesure |
|---|---:|
| Poids de l'organe | 99 173 660 o |
| Installation complète | 99 179 785 o |
| Part du budget bas 15 Go | 0,6158 % |
| Latence GPU, médiane de 5 | 53,431 ms |
| Chargement | 1 016,3 ms |
| VRAM | 214 598 656 o |
| RAM du processus (avec dataset et élève) | 1 469 071 360 o |

Le dataset de mesure (22 Mo) et l'élève (67 Ko) ne font pas partie de
l'installation de l'organe. Le budget total reste sous 1 % du plancher de
15 Go.

## 8. Tests T48

| Test | Objet |
|---|---|
| R1 | acte fondateur : ancienne et nouvelle loi, date, ratification |
| R2 | organe déclaré (hash, licence, taille), loi 9, barrière |
| R3 | ablation : flou rayon 25, corrélation propre → corrélation dégradée |
| R4 | dilution identitaire : S40 **8/8** après greffe, holdout scellé |
| R5 | distillation : autonomie avant/après, journal loi 9, zéro copie |
| R6 | budget d'activation mesuré et publié |
| R7 | zéro régression : `test_s46b` 10/10, mémoire, loi 9 788/788 |

Les résultats sont dans `data/lab/s48/results/suite.json` et
`data/lab/s48/verdicts.md`.
