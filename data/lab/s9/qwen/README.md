# Générer `reponses.json` — le paquet portable

Ce dossier contient la **frontière** entre deux machines. D'un côté un modèle
qu'on n'a pas le droit (ou pas la place) de charger ; de l'autre un cerveau
NUMENIA qui n'aura besoin que du fichier.

Trois fichiers voyagent :

| Fichier | Rôle | Taille |
|---|---|---|
| `questions.json` | les 583 questions (fenêtres de 8 symboles) + le vocabulaire des 312 symboles | 260 Ko |
| `../gen_reponses.py` | le générateur, autonome (stdlib + numpy) | 16 Ko |
| `README.md` | ce contrat | — |

Un seul fichier revient : `reponses.json` (schéma `numenia.reponses/1`).
Le traducteur (`s9_blackbox.py translate --reponses ...`) ne lit que celui-là.

## 1. Sur la machine qui possède le modèle

Il faut **un** paquet : `llama-cpp-python` (aucun autre). Puis :

```bash
# un GGUF Qwen2.5 (0.5B à 7B, Q4 à Q8) ; conversion depuis HF avec
# llama.cpp/convert_hf_to_gguf.py si le modèle n'est pas déjà en GGUF
python gen_reponses.py generate \
    --questions questions.json \
    --backend qwen \
    --gguf /chemin/qwen2.5-0.5b-instruct-q8_0.gguf \
    --threads 4 --ctx 128 \
    --out reponses.json
```

Le script lit les logits de chaque position (`logits_all=True`), projette sur les
312 symboles du corpus, et écrit le top-32 **brut** + l'entropie. Aucune
renormalisation trompeuse : `k = 32` et des probabilités réelles, parce qu'un
top-8 renormalisé efface la moitié de la masse et fait mentir le fichier
(KL 4,11 mesurée contre 0,15).

## 2. Sur la machine du traducteur

```bash
python scripts/lab/s9_blackbox.py translate \
    --reponses data/lab/s9/qwen/reponses_qwen.json \
    --out-dir data/lab/s9/qwen --steps 600 --seeds 1 2 3
```

Rien d'autre. Ni le modèle, ni son framework, ni ses poids n'existent ici.

## 3. Le contrat — schéma `numenia.questions/1`

```json
{
  "schema": "numenia.questions/1",
  "vocab": ["<pad>", "<unk>", "?", "a", "ami", "ami.", "..."],
  "seq_len": 8,
  "source": "data/lab/corpus_toy.txt",
  "fenetres": [
    {"ids": [12, 5, 7, 300, 9, 41, 2, 88],
     "texte": "il y a neuf porte. un fleur brille",
     "split": "train"}
  ]
}
```

## 4. Le contrat — schéma `numenia.reponses/1`

```json
{
  "schema": "numenia.reponses/1",
  "modele": "Qwen2.5-0.5B-Instruct Q8_0 (GGUF, llama.cpp, sans transformers)",
  "role": "professeur boite noire",
  "canal": "fichier de reponses : top-k + entropie, aucun poids",
  "vocab": 312, "seq_len": 8, "k": 32,
  "projection": {
    "methode": "premier sous-mot de chaque symbole (avec puis sans espace initial) ; un sous-mot partage distribue sa masse a parts egales ; distribution restreinte aux V symboles puis ramenee a 1",
    "symboles": 312,
    "symboles_mappes": 312,
    "masse_couverte_moyenne": 0.2876,
    "masse_couverte_min": 0.0,
    "exemples": {"<pad>": [151643], "<unk>": [151644]}
  },
  "fenetres_train": 524, "fenetres_val": 59,
  "entropie_moyenne": 3.0975,
  "fenetres": [
    {"ids": [12, 5, 7, 300, 9, 41, 2, 88],
     "split": "train",
     "steps": [ [[symbole, probabilite_brute], "... 32 paires ..."],
                "... 7 pas ..." ],
     "entropie": [2.1, 1.9, 2.4, 2.0, 2.2, 1.8, 2.3],
     "masse_couverte": [0.31, 0.28, 0.35, 0.29, 0.27, 0.33, 0.30]}
  ]
}
```

Règles :

- `steps[i]` est la distribution du symbole `i+1` sachant `0..i` — exactement la
  ligne que l'élève apprend. Il y a `seq_len - 1 = 7` pas.
- Les probabilités sont **brutes** (pas renormalisées sur le top-k).
- `masse_couverte` dit quelle part de la distribution du modèle tombait sur les
  312 symboles ; le reste allait à des tokens hors corpus (ponctuation, espaces,
  mots inconnus). La distribution écrite est **restreinte puis ramenée à 1** :
  c'est une lecture de la forme du modèle sur notre vocabulaire, et cette
  restriction est chiffrée, pas cachée.
- `entropie` est calculée sur cette distribution restreinte.

## 5. La projection 312 → 151 936, en une phrase

Un symbole du corpus devient **le premier sous-mot** que le modèle lui donne,
avec puis sans espace initial. Deux symboles peuvent revendiquer le même
sous-mot — c'est le cas des paires « ami » / « ami. », dont la différence
n'apparaît qu'au token suivant — et sa masse est alors partagée à parts égales
entre eux. Deux corrections ont été payées ici : attribuer le token au premier
arrivant laissait **125 symboles muets** sur 312 (KL 2,27), et compter le token
pour chacun faisait dépasser la masse de 1 (mesuré 1,37). La
probabilité d'un symbole est la somme de ses sous-mots, divisée par la masse
couverte : la masse totale est écrite dans le fichier, l'entropie aussi.

## 6. Ce qui a été vérifié ici

- Le vrai Qwen2.5-0.5B-Instruct (GGUF Q8_0, 675 Mo, md5 `a49598f8…`) a produit
  `reponses_qwen.json` : 583 fenêtres, 2,2 Mo, entropie 2,62 nats.
- Contrôle de lecture : « il y a neuf » → **dix**, « il y a » → *zéro, pas, dix*.
  Le fichier porte bien le savoir du modèle, pas un artefact d'alignement.
- Le traducteur a reproduit ces réponses sans charger Qwen — voir
  `data/lab/RAPPORT-S9-QWEN.md`.
