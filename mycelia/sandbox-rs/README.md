# Sandbox Rust (pont headless) — S46-B

Ce crate porte la boucle de simulation en Rust. Depuis **S46-B**, c'est un
**pont**, pas un acteur. Il sait :

- charger un MJCF et sa keyframe ;
- avancer MuJoCo ;
- appliquer une force ou un couple envoyés par l'appelant ;
- recevoir des **entrées moteur nommées** `[moteur, id, valeur]` et les borner
  aux limites physiques ;
- mesurer l'état et garder la provenance de chaque entrée ;
- arrêter d'urgence sur ordre explicite (`estop`).

Il ne compose **aucun** mouvement : pas de trot, pas de danse, pas de pose de
bras, pas de saut, pas de poussée, pas de table « consigne → action ». Le code
de démarche est vide. Tout mouvement vient de la **matière** (poids appris) et
passe par les entrées nommées.

Le fichier `data/lab/s46b/verdicts.md` publie l'inventaire de ce qui a été
supprimé et ce qui l'a remplacé.

## Construire

```bash
cd mycelia/sandbox-rs
MUJOCO_DOWNLOAD_DIR="$PWD/.mujoco" \
RUSTUP_TOOLCHAIN=1.98.1-x86_64-pc-windows-msvc \
cargo build --release
```

Le binaire est `target/release/mycelia-sandbox.exe`. MuJoCo est téléchargé
dans `.mujoco/` au premier build ; son `bin/` doit être dans `PATH` à
l'exécution, ou le client Python s'en charge.

## Protocole JSON-lines

Une requête par ligne, une réponse par ligne :

```json
{"cmd":"load","path":"G:/mycelia/data/lab/s46/library/menagerie/unitree_go2/scene.xml"}
{"cmd":"targets","source":"<hash de la politique>","intent":"avant",
 "motors":[{"id":"FL_thigh","value":0.9},{"id":"FL_calf","value":-1.8}]}
{"cmd":"step_obs","n":2}
{"cmd":"observe"}
{"cmd":"force","body":"base","force":[30,0,0],"torque":[0,0,0],"duration_s":0.6}
{"cmd":"estop"}
{"cmd":"reset"}
{"cmd":"close"}
```

Commandes : `load`, `reset`, `step`, `step_obs`, `observe`, `state`,
`targets`, `force`, `clear_force`, `estop`, `bench`, `close`. `command`,
`instruct`, `mode` et `trot` n'existent plus : la matière est l'unique
écrivain des cibles. `force` reste une entrée physique de l'opérateur, pas une
compétence.

`targets` accepte une liste d'entrées nommées. Chaque valeur est bornée à la
plage physique de l'articulation et la réponse renvoie la chaîne acceptée
(`seq`, `source`, `intent`, `motors`). Une valeur non finie, un id inconnu ou
une liste vide sont refusés. `command`, `instruct`, `mode` et `trot` n'existent
plus : ils répondent « commande inconnue ». La route HTTP `/library/command`
et le mode manuel répondent 410.

## Client Python

```python
from mycelia.body.rust_engine import RustSandbox

with RustSandbox() as sandbox:
    sandbox.load("G:/mycelia/data/lab/s46/library/menagerie/unitree_go2/scene.xml")
    sandbox.targets([{"id": "FL_thigh", "value": 0.9}], source="test", intent="test")
    obs = sandbox.step_obs(2)
    print(obs["body"], obs["provenance"])
```

Le client ajoute automatiquement le `bin/` MuJoCo au `PATH`.

## La matière

`mycelia/body/matter.py` charge les checkpoints de
`data/lab/s46b/policy/` :

| tête | corps | rôle |
|---|---|---|
| `go2_debout` | Go2 | rester debout |
| `go2_avant` / `go2_locotion` | Go2 | avancer droit |
| `go2_virage` | Go2 | tourner à gauche/droite |
| `go2_arriere` | Go2 | reculer |
| `panda_reach` | Panda | atteindre une cible nommée |

Chaque tête sort des **valeurs moteur cibles** à partir de ses poids. Le
réseau Go2 lit une horloge de phase et des mesures ; la fréquence, les
amplitudes et les phases sont des poids appris, pas des constantes du moteur.
Le routeur par intent choisit une tête apprise ; il n'écrit aucun angle.

Chaque checkpoint porte : les paramètres, les moteurs et leurs plages, un
registre loi 9 (une origine par paramètre), les graines et budgets
d'entraînement, et un hash d'état. Le chargement est strict : une origine
manquante ou un hash différent est refusé.

## Entraînement (essais-erreurs)

```bash
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/train_matter.py --stage all
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/judge_matter.py
```

CEM sur les poids, une épisode par candidat, récompense mesurée dans MuJoCo.
Les juges, graines et budgets sont écrits **avant** dans
`data/lab/s46b/juges.json`. Les échecs sont publiés avec leur diagnostic dans
`data/lab/s46b/verdicts.md`.

## Tests

```bash
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_engine.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_edges.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_session.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_s46b.py
```

- `test_engine.py` : entrées nommées, bornes physiques, provenance, refus des
  canaux supprimés, bench.
- `test_edges.py` : force mal formée refusée, séquence de forces, entrée
  manuelle sur le Panda.
- `test_session.py` : `GenericSession` à 25 Hz, matière chargée, avance,
  caméra, image JPEG (affichage requis pour le rendu MuJoCo).
- `test_s46b.py` : T1 (code sans séquence), T2 (ablation), T3 (provenance),
  T4 (deux corps), loi 9 et rechargement strict.
