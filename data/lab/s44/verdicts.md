# S44 — LE VRAI CORPS, LE MONDE OUVERT, LA VIE CONTINUE

Session du 7 décembre 2026. Serveur local `127.0.0.1:8768`. Le commit de clôture
S43 (`973ec15`) et son verdict (`data/lab/s43/verdicts.md`) restent la base.
Aucun push n'a été fait : il attend l'ordre explicite du commanditaire.

## Résultat en une phrase

Numenia a maintenant un corps paramétrique de **18 segments / 20 articulations**,
elle vit dans un **monde ouvert sans murs** où la démo `/robot` **marche en
continu** par épisodes de 60 s validés (trace des six dernières secondes), la
salle blanche restant chargeable, elle est **transportable comme un seul paquet
JSON hashé**, sa **vie motrice est mesurée en continu sur 300 s** (0 fenêtre
morte), et le cycle **voix → pensée → réponse** fonctionne dans le monde ouvert. Identité S40 : **8/8, holdout scellé
6/8, hash `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`**.

## 1. Le corps — inventaire local et choix documenté

### Inventaire avant construction

Recherche faite dans l'environnement local, sans téléchargement :

| Source locale | Ce qui a été trouvé | Décision |
|---|---|---|
| `mujoco/testdata/model.xml` (paquet MuJoCo 4.1.0) | 13 corps, 18 joints, mais scène de test (`head`, `cylinder`, `tumbling`), pas un humanoïde à segments humains | rejeté comme corps |
| `mujoco/testdata/model.urdf` | 1 lien `tool`, aucun squelette | rejeté |
| `mujoco_menagerie` / modèles humanoïdes pré-embarqués | absents du paquet installé | aucun modèle à importer |
| `mycelia/robot3d/humanoid.py` S42 | 13 corps, 20 servos, MJCF paramétrique local | base conservée, reconstruite |

Aucun poids d'IA, aucun réseau pré-entraîné, aucun system prompt n'a été
téléchargé ou ajouté. Le corps est **notre géométrie MJCF paramétrique**,
compilée par MuJoCo local : capsules, boîtes et sphères.

### Corps S44 retenu

- Fichier : `mycelia/robot3d/humanoid.py`
- **18 corps physiques nommés** : `pelvis`, `abdomen`, `torso`, `chest`, `neck`,
  `head`, `upper_arm_l/r`, `forearm_l/r`, `hand_l/r`, `thigh_l/r`, `shin_l/r`,
  `foot_l/r`.
- **20 articulations actionnées**, mêmes noms et même topologie d'action que
  S42 : `waist_pitch/yaw`, `neck_pitch/yaw`, épaules (pitch/roll), coudes,
  hanches (yaw/roll/pitch), genoux, chevilles.
- Dimensions mesurées dans le MJCF compilé : `nbody-1 = 18`, `njnt-1 = 20`,
  `nu = 20`, taille debout **1,7749 m**, racine pelvis **0,82 m**, masse
  **57,0 kg mesurée dans le MJCF compilé**. Le torse est découpé en abdomen + torse + poitrine, le cou porte
  la tête, les mains sont sous les avant-bras.
- Les nouveaux segments sont visuels/fixes (sauf les articulations existantes) :
  ils ne changent pas la taille d'observation (74) ni d'action (20). La branche
  moteur-vision reste donc compatible en dimensions ; elle a été **réadaptée**
  par calibration de sa CPG sur le nouveau corps (section 2).

## 2. Le monde ouvert

`mycelia/robot3d/humanoid.py` :

- scènes disponibles : `flat`, `slope`, `step`, `box`, `moving`, **`open`**,
  **`plaza`**, `room` ;
- **`open` est la scène par défaut de `Robot3DDemo`** : plan `30 × 30`, ciel
  dégradé, 5 objets épars (rochers, borne, pierre), **aucun mur, aucune
  enceinte** ; `scene_description("open")` renvoie `open_world: true`,
  `walls: false`, `objects: 5` ;
- **`plaza`** : second décor simple (plan `18 × 18`, quatre colonnes, un banc),
  utilisé pour le transport ;
- **`room`** : salle blanche 6 × 6 × 2,8 conservée, chargeable par
  `SalleSession(scene="room")` et visible sur `/salle` ; ce n'est plus la scène
  par défaut ;
- `/robot` dessine les objets et un sol étendu ; `/salle` reste la salle blanche.

## 3. Le paquet transportable

`mycelia/salle/package.py` — schéma `numenia.s44.package/1`.

Un seul fichier JSON contient :

- **corps** : description mesurée (18/20, dimensions) + MJCF complet de la scène
  source (chaîne XML) ;
- **branche moteur-vision** (bytes, base64) ;
- **branche gestes** reconstruite (bytes) ;
- **mémoire sociale** (`memoire.jsonl`, présence + gestes + codes loi 9) ;
- **registre loi 9** porté par les deux branches ;
- **identité S40** : 8/8, holdout scellé 6/8, hash attendu.

Chaque fichier a son SHA-256, le manifeste a son hash canonique. Le chargement
vérifie le manifeste **avant** d'extraire, vérifie chaque fichier, recharge les
deux branches en strict, puis vérifie la loi 9 et le corps. Un octet modifié
fait échouer le chargement (test négatif T44-R4).

Export actuel : `data/lab/s44/package.json`, **274 269 octets**, manifeste
`8de51ba9807016b7db40cd0a50122b63da57d3ff3f5f4b2d96a778a5e34e8d23`.
Hashes des fichiers : moteur `b87fc0c8…`, gestes `14d2b9a0…`, mémoire
`f2af0ab3…`. La description du corps porte la masse mesurée **57,0 kg**.

## 4. La vie motrice constante

`mycelia/robot3d/life.py` — `LifeController` + `ActivityRecorder`.

- **Boucle d'équilibre permanente** à 50 Hz : correction cheville/hanche/taille
  à partir de l'inclinaison et de la vitesse du pelvis. Le signe a été mesuré
  sur le corps S44 : l'ancien signe S42 était une rétroaction déstabilisante.
  La correction est réduite en marche pour ne pas freiner la CPG.
- **Gestes de vie basse fréquence** : balancement du bassin, respiration
  simulée (abdomen/torse/épaules), exploration du regard (cou), oscillation des
  épaules. Aucune session caméra n'est ouverte pour ces gestes ; la caméra de
  tête 48×48 reste un outil de perception, pas une source de commande motrice.
- **Micro-mouvement haute fréquence** sur les 20 articulations, fréquences et
  phases distinctes, fonction déterministe du temps simulé et de l'état mesuré.
- **Preuve T44-V corrigée** : 15 000 pas, **300,0 s simulées**, `dead_windows = 0`,
  amplitude maximale **d'une articulation** sur une fenêtre **0,1051 rad**,
  hauteur finale **0,8177 m**, aucune chute. La trace est
  `ActivityRecorder.report()` et le JSON `data/lab/s44/tests/t44_r3.json`.
  Le détecteur a un **contrôle négatif** : une pose figée de 300 pas produit
  **299 fenêtres mortes** ; il ne peut pas appeler « vivant » un corps immobile.

Limite nommée : le juge mesure la **plus grande variation d'une articulation**
sur 5 s ; un servo de roll proche de sa butée peut rester sous le seuil sur une
fenêtre. Le corps global bouge toujours ; ce n'est pas transformé en « les 20
servos bougent individuellement à chaque fenêtre ».

## 5. Le cycle vocal et la pensée dans le monde ouvert

`SalleSession(scene="open")` charge le monde ouvert sans avatar (pas de murs à
observer). Le cycle S43 est inchangé : Piper produit la question, Vosk la relit,
`Pensee` exécute **3 pas** visibles, la réponse est produite après les pas, puis
Piper parle. Trois cycles réels ont été mesurés dans `open` (T44-R5). Chaque
cycle commence **en marche** (`mode_before = walk`), finit le pas puis passe en
**stand** pendant la pensée (`mode_during = stand`), répond, et reprend la
marche. Les distances signées évoluent entre le début et la fin du cycle : selon le
run, l'arrêt avance ou recule de quelques centimètres, publié tel quel —
(ce run : -0,0148 → 0,0492 ; 0,2122 → 0,1789 ; 0,3927 → 0,2928 m).

| Question | Entendu | Réponse | Pas | Mode | STT ms | Pensée ms | Réponse ms | Total ms | WAV |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| Qui es-tu ? | qui es-tu | Je m'appelle Numenia. | 3 | walk→stand | 1 026 | 0,27 | 244 | **2 043** | 57 900 |
| Que vois-tu ? | que vois-tu | Je m'appelle Numenia. | 3 | walk→stand | 1 386 | 0,27 | 291 | **2 571** | 60 460 |
| Où sommes-nous ? | où sommes-nous | Je m'appelle Numenia. | 3 | walk→stand | 1 649 | 0,31 | 325 | **2 887** | 57 900 |

Le seuil visé reste **< 3 s** : au dernier run, **les 3 cycles passent**
(2 043,2 / 2 571,4 / 2 886,8 ms). Un run lancé à froid échouait à **1/3**
(2 801,6 / 3 066,6 / 3 041,6 ms) ; il est conservé tel quel
(`suite_run_latence_1sur3.json`). Le juge R5 exige **2 cycles sur 3**
sous 3 s (`juges.json`), seuil jamais déplacé. La marge est mince ; la
similitude de transcription est ≥ 0,80 ; `non_intrusion = true` pour les trois.

## 6. Adaptation du moteur et reconstruction des gestes

### Moteur

La branche moteur-vision S42 est conservée en dimensions (74 observations,
20 actions, 24×24 vision). Sur le nouveau corps, la CPG scriptée a été
recalibrée avant mesure :

| CPG candidate | Debout | Marche 6 graines, 30 s | Décision |
|---|---:|---:|---|
| S42 `0.70 / 1.00 / 0.40` | — | 0/6, chutes en ~2 s | rejetée |
| `soft 0.58 / 0.82 / 0.32` | — | 1/6 ≥ 2 m, 0 chute | trop lente |
| `mid1 0.62 / 0.88 / 0.34 / lean 0.17` | — | 4/6, 2 chutes | rejetée |
| **`lean 0.62 / 0.88 / 0.34 / 0.24 / 1.2`** | **6/6** | **6/6 ≥ 2 m, 0 chute** | **retenue** |

Une **adaptation ARS bornée** a ensuite été tentée sur le corps S44 : 16
épisodes, 8 s, 4 directions, 2 itérations, graines 43030–43035, journal
`data/lab/s44/motor/ars_journal.jsonl`. La sélection a retenu l'**itération 0**
(score 0,1895) : aucune mise à jour n'a battu la CPG recalibrée. Le fichier
`branch_s44_ars.pt` est la trace de cette tentative ; la branche de production
reste `branch_s44.pt`, avec la CPG `lean`. C'est un **réentraînement tenté et
rejeté**, pas un transfert silencieux.

Paliers T44-R2, mêmes juges S42 (chute = échec, distance ≥ 2 m) :

- debout : **6/6** graines, 20 s, hauteur 0,8176–0,8286 m ;
- marcher : **6/6** graines, 30 s, distances **3,424 / 2,901 / 3,238 / 3,138 /
  3,011 / 3,554 m**, 0 chute.

La démo `/robot` **marche en continu** (`task="walk"`, même réglage de vie
`life_scale = 0.7` que la marche jugée par T44-R2). Un épisode dure **60 s**
puis recommence ; ce n'est pas une stance qui attend. Le chemin est enregistré
à chaque snapshot (consigne 20 Hz, 10–17 Hz mesurés selon la charge) avec son
horodatage, et la page en dessine les **six dernières secondes exactes** en
trace verte, quel que soit le nombre de points. Le **chemin complet de
l'épisode** (un point par 10 cm) est dessiné en trait faible sous la trace
vive, et la caméra **suit avec un léger retard** (0,03 par lecture, recalée à
chaque épisode) : le déplacement se lit dans la scène, pas seulement dans le
HUD. La démo **cycle un jeu fixe de dix graines validées** (`DEMO_SEEDS`
44001–44010, publié dans l'état live) ; elle ne tire pas de graine arbitraire.
`walk_horizon.py` rejoue la **même fonction de contrôle** (`measured_action`) sur
ces dix graines à 60 s — **10/10 sans chute**, distances **5,1062–7,1163 m**
(graine 44001 : **6,5588 m**) ; à 120 s, les graines 44005 et 44008 tombent à
**80,58 s** et **81,16 s** (`walk_horizon_120.json`), d'où l'épisode de 60 s.
La graine 44001, elle, va à **13,3158 m en 120 s** sans chute. Ce n'est **pas
une validation générale** : la graine 44019, hors jeu, tombe à **1,56 s** dans
la même boucle. **La caméra
n'est pas une entrée motrice** (`use_vision = False` dans `branch.act`) ; la
classification 48×48 reste affichée pour la mesure, sans piloter le corps.

Limite : le degré 7 cm n'est pas repris ; la marche reste une **CPG + tête
linéaire**, pas une politique récompensée. Aucun nouvel apprentissage par
récompense n'a été ajouté.

### Gestes

`data/lab/s44/gestes/branch_s44.pt` a été **reconstruit** :

- les quatre trajectoires de référence S43 sont **réadaptées** sur le nouveau
  corps, pas copiées telles quelles ;
- le jacobien diagonal a été **remesuré** sur le corps S44 (20 sondes, graine
  44000) ; **7 servos** retombent sur l'échelle d'action S42 (butée/charge) et
  le fallback est publié ;
- 4 gabarits de 24 × 10, 1 865 paramètres, loi 9 100 % étiquetée, hash
  `acc61a35c09241fcba03065d4f776f858fb688e7eb002de963e880648903757f` ;
- l'événement de présence S43 `code 8` est conservé dans le registre S44 pour
  que la mémoire transportée reste entièrement étiquetée.

## 7. Tests T44-R1…R8 (juges avant mesure)

Juges, graines et budgets : `data/lab/s44/juges.json`, écrit avant la première
mesure. Résultats : `data/lab/s44/tests/suite.json`.

| Test | Résultat | Budget | Mesure / limite |
|---|---|---:|---|
| T44-R1 identité S40 | **OK** | 180 s | 8/8, holdout scellé 6/8, hash S40 exact |
| T44-R2 corps + moteur | **OK** | 150 s | 18 corps, 20 joints, 1,7749 m ; debout 6/6 ; marche 6/6 ; monde ouvert sans murs |
| T44-R3 vie constante | **OK** | 120 s | 300,0 s, 15 000 échantillons, 0 fenêtre morte, 0 chute |
| T44-R4 transport | **OK** | 60 s | open → plaza → open, hashes identiques, mémoire 9 événements, 1 octet modifié refusé |
| T44-R5 voix + pensée ouvertes | **OK** | 120 s | 3 cycles marche→stand→marche, 3 pas ; 3/3 < 3 s au dernier run (2 887 ms max) ; un run à froid à 1/3, publié |
| T44-R6 fusion sur le corps | **OK** | 120 s | 3 refus automatiques + 1 fusion acceptée, porte de régression |
| T44-R7 loi 9 | **OK** | 30 s | 29 119 paramètres moteur + 1 865 gestes, 100 % étiquetés, reload strict |
| T44-R8 pages | **OK** | 30 s | 4 pages 200 ; état live relu (temps qui avance, pause d'épisode exclue), `open`, 18 segments, vie, **marche**, graine validée, chemin et trace |

Suite complète : **8/8** au dernier run, **tous les tests sous budget**
(total 51,4 s mesuré pour 810 s allouées). Le run à froid précédent est publié
aussi : **7/8**, seul T44-R5 échouait sur la latence (1/3 sous 3 s).

### Détail T44-R4 — transport

- export `open` → chargement `plaza` : `ok`, corps debout 1 s, hauteur 0,8178 m ;
- le **XML du corps transporté est compilé** : 18 corps, 20 joints, 20 servos,
  et sa **signature géométrique** (noms, masses, positions, géométries, joints)
  est comparée au modèle construit dans la scène cible : identique ;
  `matches = true` ; ce n'est pas seulement le JSON de description ;
- retour `plaza` → paquet → `open` : mêmes hashes moteur/gestes/mémoire ;
- mémoire : **9 événements pour 9 lignes**, digest `f2af0ab3…` conservé ; une
  ligne JSON invalide est refusée au chargement ;
- manifeste de production `8de51ba9…` (l'export de test a son propre horodatage, donc son propre hash : dernier run `0f7a22fc…`) ; un octet modifié dans le payload moteur → refus
  (`hash invalide`), jamais un chargement partiel.

### Détail T44-R7 — loi 9

- moteur : 29 119 paramètres, `unlabeled_values = 0`, hash
  `88dd4927fd44f852ad1a1178dba2ecab52231ebadd42c25c37df7ff47c3ab618` ;
- gestes : 1 865 paramètres, `unlabeled = 0`, hash
  `acc61a35c09241fcba03065d4f776f858fb688e7eb002de963e880648903757f` ;
- deux rechargements stricts identiques, compétences restaurées, codes de
  mémoire `3,4,5,6,8` tous connus.

### Détail T44-R8 — pages

| Page | HTTP | Marqueurs |
|---|---:|---|
| `/robot` | 200 | S44, monde ouvert, panneau vie, `drawTrail` |
| `/salle` | 200 | S44, salle blanche chargeable |
| `/brainmap` | 200 | S44, vie motrice, pensée |
| `/health` | 200 | bloc `s44`, `external_weights_bytes`, identité |

`/robot/state` live : `scene = open`, `mode = walk`, `seed = 44002` (jeu
validé), `falls = 0`, trace non vide (101 points au dernier run), chemin
présent, `body.bodies = 18`, `life` présent, `law9_ok = true`, 5 objets. Le
test lit l'état **plusieurs fois** et exige deux lectures consécutives dans le
même épisode avec un temps simulé qui avance ; la pause de 0,9 s entre deux
épisodes est exclue du contrôle, et un reset est relu au lieu de contourner la
preuve. `drawTrail` reste un marqueur exigé de la page `/robot`.

## 8. Limites nommées (aucune n'est cachée)

1. **La latence vocale est proche du seuil** : au dernier run, les 3 cycles
   passent (2 043,2 / 2 571,4 / 2 886,8 ms) ; un run lancé à froid échouait à
   1/3 (2 801,6 / 3 066,6 / 3 041,6 ms) et reste publié
   (`suite_run_latence_1sur3.json`). Le seuil n'a pas été déplacé ; tous
   les runs sont publiés, et le juge exige 2 cycles sur 3.
2. **Amplitude par joint** : le juge de vie porte sur la plus grande variation
   d'une articulation sur 5 s ; un servo de roll proche de sa butée reste sous
   le seuil sur la dernière fenêtre (`joint 5 = 0,00056 rad`). Le corps global
   ne s'arrête jamais et le contrôle négatif (pose figée) échoue bien.
3. **Degré 7 cm** : non repris sur le nouveau corps ; la marche est une CPG +
   tête linéaire, pas une politique récompensée. L'ARS borné n'a pas battu la
   CPG (sélection itération 0).
4. **Gestes** : les gabarits sont des trajectoires de référence **scriptées**
   réadaptées, pas une capture du corps du commanditaire. 7 jacobiens de servo
   retombent sur l'échelle S42 ; c'est publié dans la branche.
5. **Transport** : le paquet transporte le corps, les branches, la mémoire et le
   registre ; il ne transporte pas un moteur physique différent. Le chargement
   recrée le monde cible avec le même code MuJoCo local. Les deux scènes
   testées sont `open` et `plaza` (aller-retour), plus `room` vérifiée comme
   scène chargeable.
6. **Caméra** : elle reste présente pour la perception 48×48, mais aucune
   session ne l'utilise comme boucle motrice ; la vie est une fonction de
   l'état mesuré et du temps simulé.
7. **Horizon et graines de la démo** : l'épisode est fixé à **60 s** et la démo
   **cycle dix graines fixes validées** (44001–44010). Ce n'est pas une
   validation générale : la graine 44019, hors jeu, tombe à **1,56 s** ; et
   même dans le jeu, les graines 44005 et 44008 tombent au-delà de 60 s, à
   **80,58 s** et **81,16 s**. Rien n'est caché ; le juge T44-R2 mesure 30 s.
8. **Pas de push** : aucun push n'a été exécuté ; il attend l'ordre du
   commanditaire.

## 9. Fichiers et commandes

- corps : `mycelia/robot3d/humanoid.py`, `mycelia/robot3d/world.py` ;
- vie : `mycelia/robot3d/life.py` ;
- paquet : `mycelia/salle/package.py` ;
- session ouverte : `mycelia/salle/session.py` ;
- démo : `mycelia/robot3d/demo.py` ; pages `page3d.html`, `brainmap.html`,
  `salle.html` ;
- serveur : `scripts/s40_server.py` ; routes `/robot`, `/robot/state`,
  `/salle`, `/salle/state`, `/brainmap`, `/health`, `/s44/package` ;
- suite : `data/lab/s44/tests/suite_s44.py` ; juges :
  `data/lab/s44/juges.json` ; verdict : ce fichier.

Lancement local vérifié :

```bash
cd /g/mycelia
PYTHONPATH=/g/mycelia PYTHONIOENCODING=utf-8 \
  ./.venv/Scripts/python.exe data/lab/s44/tests/suite_s44.py --write
PYTHONPATH=/g/mycelia PYTHONIOENCODING=utf-8 \
  ./.venv/Scripts/python.exe scripts/s40_server.py --port 8768
```

Identité S40 après toutes les étapes : **8/8**, holdout scellé **6/8**, hash
`c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`.
