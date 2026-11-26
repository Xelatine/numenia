# DEMO S18 — 2 000 faits, et ce que le cerveau en fait

Tout ce qui suit est **mesuré**, pas illustré : les commandes sont celles qui
ont tourné, les prédictions sortent de `cerveau_s18_seed1.pt`, et les chiffres
sont relus dans `data/lab/s18/*.json`.

## 1. Le tuyau d'abord (règle 1)

```bash
$ .venv/Scripts/python.exe scripts/lab/s18_echelle.py tuyau
[tuyau] materiau 1/10 : 200 faits (160 A / 40 B / 40 C), 154 fenetres
[tuyau] concordance oracle : 80.9 % sur 110 faits couverts (200 interroges)
[tuyau] concordance qwen2.5:3b : 8.3 % (masse 0.652) sur 36 faits
[tuyau] zone A 68.8 % / B 72.5 % / C 70.0 % -> PASS (21 s)
```

Le 3B est écarté **par la mesure** (8,3 %), pas par principe. 21 secondes pour
le savoir, contre les 1 239 pas de cueillette de S16.

## 2. Le volume

```bash
$ .venv/Scripts/python.exe scripts/lab/s18_echelle.py volume --seeds 1 2 3
[seed1] A 68.1 % (n 1600) | B 61.5 % (n 400) | C 73.2 % (n 400) | 427 s
[seed2] A 68.6 % (n 1600) | B 60.8 % (n 400) | C 74.2 % (n 400) | 391 s
[seed3] A 68.9 % (n 1600) | B 63.5 % (n 400) | C 77.2 % (n 400) | 391 s
```

Écart A−B : **6,6 points**. Le jamais-vu est à 61,9 %, très loin des 13,8 % de
la classe majoritaire (« ? ») et des 0,3 % du hasard.

## 3. Des prédictions réelles, mot pour mot (semence 1)

| zone | contexte donné au cerveau | attendu | prédit | |
|---|---|---|---|---|
| A | `où est le père ? sous la table. et il dort` | **où** | où | ✔ |
| A | `sous la table. et il dort où ? sous la table.` | **qui** | qui | ✔ |
| A | `où est le père` | **?** | ? | ✔ |
| A | `où ? sous la table. qui dort sous la table. ?` | **le** | la | ✘ |
| A | `où est le père ? dans le jardin. et il` | **mange** | écrit | ✘ |
| B | `où` | **est** | est | ✔ |
| B | `où est le père ?` | **dans** | dans | ✔ |
| B | `où est le père ? dans la ville. et` | **il** | il | ✔ |
| B | `la ville. et il brille où ? dans la ville. qui` | **brille** | dessine | ✘ |
| B | `où est le père ? dans la maison. et il` | **regarde** | dessine | ✘ |
| C | `où` | **est** | est | ✔ |
| C | `où est` | **le** | le | ✔ |
| C | `où est le père ?` | **dans** | dans | ✔ |
| C | `où est le` | **père** | garçon | ✘ |
| C | `la ville. et il écoute où ? dans la ville. qui` | **écoute** | dessine | ✘ |

Ce que chaque ligne prouve :

- **B tenu `où -> est`** : la ligne n'a jamais été vue, et le cerveau donne le
  mot de structure. Ce n'est pas de la mémoire de phrase, c'est le gabarit.
- **B tenu `où est le père ? -> dans`** et **`... dans la ville. et -> il`** :
  même sur une ligne neuve, la réponse dépend du lieu qu'on vient de donner et
  de la position dans la phrase. C'est le comportement qu'on cherchait.
- **C tenu `où est -> le`** : le verbe `écoute`/`écrit`/`pousse`/`saute`
  n'apparaît dans aucune ligne vue ; les faits C tiennent pourtant à 74,9 %.
- **B raté `... et il brille où ? ... qui -> brille`** prédit `dessine` : le
  cerveau a la bonne *classe* de mot (un verbe) et se trompe de verbe parmi
  ceux qu'il connaît. C'est une erreur de lecture, pas de position.
- **A raté `où ? sous la table. qui dort sous la table. ? -> le`** prédit `la` :
  l'article dépend du nom qui suit, à trois mots de distance. Erreur locale.

## 4. Le comptoir

```bash
$ .venv/Scripts/python.exe scripts/lab/s18_echelle.py comptoir
[comptoir] 1344 / 2000 faits tenus | jamais-vu 61.9 % | ecart 6.6 pts | 9265.6 faits/Mpoids | noeuds 95
```

`data/lab/COMPTOIR.md` est le même chiffre, en page publique : faits tenus /
visés, jamais-vu, faits par million de poids, nœuds nécessaires.

## 5. Ce que la démo ne montre pas

- Le temporel (46,8 / 45,4) : la réponse n'est pas déductible du matériau, et
  le professeur oracle lui-même y fait 0,0 %. Le cerveau bat son professeur,
  ce qui n'est pas une victoire mais un plafond de matériau.
- L'arithmétique (42,0 → 6,2) : le seul genre récité. Il est publié comme tel.
- Une seule taille de cerveau, un seul régime d'entraînement : f(N) n'a qu'un
  point.
