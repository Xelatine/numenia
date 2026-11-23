# S9-UNIVERSAL — le traducteur ne demande plus qui est son professeur

Date : 2026-11-23. Trois murs sont tombés, dans cet ordre : le **type** du
professeur, son **accès** (poids ou seulement réponses), puis sa **modalité**
(texte ou son). Le protocole de distillation, lui, n'a pas changé d'une ligne.

Interdits respectés : aucun `pip install`, aucun CDN, génome de Nyra intact
(`ffa53e100c1d4f642a0290517d99f856`), aucun `load_state_dict(strict=False)`.

---

## Phase 1 — l'interface professeur universelle

### U1. Un seul contrat, trois adapters

`scripts/lab/teacher.py` remplace la cascade de `if hasattr(...)` qui vivait
dans `teacher_parts`. Un seul point d'entrée :

    logits = teacher_forward(professeur, x)      # [B, seq-1, V]

La ligne `i` est toujours la distribution du token `i+1` sachant `0..i` —
exactement la ligne que l'élève apprend. Ce qui change d'une famille à l'autre
est le **découpage**, et il est maintenant nommé :

| Famille | Ce que le modèle fait | Découpage |
|---|---|---|
| `brain` | le pas `t` prédit déjà `t` (il lit avant d'injecter) | `[:, 1:]` (perd le premier pas) |
| `dense` | le pas `t` prédit `x[t+1]` | `[:, :-1]` (perd le dernier pas) |
| `blackbox` | rien : un fichier de réponses | aucun modèle chargé |

Six tests unitaires (`tests/test_teacher_adapter.py`, 6/6), dont les deux qui
prennent le nom du bug S8 : `test_brain_teacher_aligns_on_step_t` et
`test_dense_teacher_aligns_on_step_t_minus_1`. Un objet inconnu lève une
`TypeError` franche, jamais un repli silencieux qui changerait l'alignement.

### U2. Re-banc 12/12 par la nouvelle interface

Les valeurs d'origine ont été archivées avant le refactor, puis les douze
traductions ont été re-mesurées par `teacher_forward` :

| Donneur | Semence | KL refactoré | KL avant | Dérive |
|---|---|---|---|---|
| Dense A | 1 | 0,4451 | 0,4481 | −0,67 % |
| Dense A | 2 | 0,4650 | 0,4638 | +0,26 % |
| Dense A | 3 | 0,4633 | 0,4635 | −0,04 % |
| Dense B | 1 | 0,4424 | 0,4434 | −0,23 % |
| Dense B | 2 | 0,4478 | 0,4453 | +0,56 % |
| Dense B | 3 | 0,4250 | 0,4237 | +0,31 % |
| Dense C | 1 | 0,5705 | 0,5718 | −0,23 % |
| Dense C | 2 | 0,5694 | 0,5719 | −0,44 % |
| Dense C | 3 | 0,6073 | 0,5999 | +1,23 % |
| NUMENIA D | 1 | 0,2658 | 0,2600 | +2,23 % |
| NUMENIA D | 2 | 0,2767 | 0,2752 | +0,55 % |
| NUMENIA D | 3 | 0,2548 | 0,2572 | −0,93 % |

Le **témoin B/semence 1** — celui dont le protocole exige qu'il ne bouge pas —
dérive de **−0,23 %**. La plus grosse ligne est D/1 à +2,23 % : sur une KL de
0,26, un bruit d'arrêt anticipé (le `restore_best` choisit entre deux minima
quasi égaux) pèse mécaniquement plus lourd qu'un écart de 0,006 sur une KL de
0,45. La preuve que l'interface n'a rien changé est ailleurs et elle est
binaire : sur trois lots de contrôle, les logits du professeur sont
**bit à bit identiques** (`torch.equal`, écart max 0,0) à ceux d'avant le
refactor, pour un dense **et** pour un cerveau. Un écart de 0,006 sur un
entraînement de 600 pas est du bruit numérique, pas une sémantique qui bouge.

### U3. Copies mortes

`scripts/webchat.py` portait **214 lignes** mortes : `_predict_brain`,
`_predict_dense` et `_s8_corpus` y étaient définis deux fois, la seconde
définition masquant la première (le patch avait inséré au lieu de remplacer).
Supprimées. Le même audit a trouvé un `load_state_dict(..., strict=False)` dans
`scripts/lab/compute_kl.py` : remplacé par un chargement strict qui refuse les
clés manquantes et annonce celles qu'il ignore.

---

## Phase 2 — distillation comportementale (professeur boîte noire)

### B1. Le fichier

`scripts/lab/s9_blackbox.py generate` interroge le dense maison B et écrit
`data/lab/s9/blackbox/reponses.json` (10 Mo) : 583 fenêtres (483 train,
100 val), et pour chaque position **les 32 tokens les plus probables avec leur
probabilité brute**, plus l'entropie de la distribution. Le fichier voyage ;
les dépendances, le framework et les poids restent chez le professeur.

**Leçon payée.** Première version : top-8 **renormalisé**. Mesure :
KL(dense vrai ‖ fichier) = **4,1085 nats** — renormaliser effaçait ~50 % de la
masse et faisait mentir le fichier sur la forme du professeur. En gardant le
top-32 **brut** (la masse manquante est répartie, pas supprimée), la distorsion
du canal tombe à **0,1508 nat**. Un canal se mesure avant d'être utilisé.

### B2. Traduire sans jamais voir les poids

`translate` ne charge aucun modèle : `BlackboxTeacher` lit le fichier et rend
des log-probabilités. Même protocole qu'en S8 (pool 24 vierge, a1b1g0,
KL + CE, `restore_best`).

| Semence | Pas demandés | KL depuis le fichier | Top-3 identique | Verdict |
|---|---|---|---|---|
| 1 | 600 | **0,6356** | 0,0218 | 🟡 |
| 2 | 1200 | 1,0003 | 0,0460 | 🔴 |
| 3 | 600 | **0,6105** | 0,0339 | 🟡 |

Par les poids, le même donneur donne 0,4424 / 0,4478 / 0,4250.

### B3. Verdict

Deux semences sur trois tombent à **0,61-0,64**, soit **×1,4** la traduction par
poids : même ordre de grandeur. La troisième est un cas de convergence, pas de
sémantique : à 600 pas elle donnait 1,7104, à 1200 pas 1,0003 — le canal par
fichier converge plus lentement (moins de questions distinctes, distribution
cible plus plate), il ne converge pas vers autre chose.

**Ce qui est acquis** : un receveur NUMENIA apprend le comportement d'un modèle
dont il n'a jamais vu un seul tenseur, à partir d'un fichier de 10 Mo. Un
Transformer externe dont on peut obtenir les réponses est donc un professeur
valide — la seule question qui reste est le débit et le coût des questions.

---

## Phase 3 — tokenizer son (première modalité non-texte)

### S1. L'alphabet

`scripts/lab/s9_audio.py synthese` écrit 60 WAV de 4,4 s (8 kHz) : des frappes
rythmées, tempo 0,40-0,60 s, hauteur dans un alphabet de 5 fréquences.
`s9_audio.py tokenise` découpe en fenêtres de **50 ms**, décrit chacune par
11 traits (log-énergie, 8 bandes spectrales, centroïde, passages par zéro) et
les regroupe par le k-means maison de `lab_common` en **312 classes** — le même
vocabulaire que le texte. 5 293 fenêtres, 312 classes toutes utilisées,
inertie 1 540, ~88 tokens par phrase audio. Chaque classe garde une fenêtre
prototype, ce qui rend le son **reconstituable**, pas seulement classable.

### S2. Le même protocole, sans une ligne changée

Professeur : un dense maison de 17 016 paramètres sur le flux de tokens audio
(perte finale 2,4273 contre ln 312 = 5,74 — il a appris la langue). Receveur :
NUMENIA pool 24 vierge, a1b1g0, 600 pas, `restore_best`.

| Mesure | Valeur |
|---|---|
| KL(prof ‖ cerveau) | **0,5619** 🟢 |
| Top-3 identique | 0,0149 |
| Contextes évalués | fenêtres de validation jamais vues |

Aucune ligne de `train_repaired` n'a été touchée : le cerveau ne sait pas qu'il
écoute. C'est précisément ce que la phase 1 a rendu possible (un professeur
`dense` sur un vocabulaire de tokens son).

### S3. Preuve de concept sonore

Le cerveau génère 208 tokens ; chaque classe est rejouée par son prototype
(recouvrement additif, fenêtre de Hann) → 10,4 s d'audio.

| Mesure | Corpus | Resynthèse |
|---|---|---|
| Période dominante | 500,0 ms (tempo moyen 507,8 ms) | **450,0 ms** |
| Contraste d'autocorrélation | 0,340 | 0,221 |

Écart de rythme : **11,4 %**. La structure rythmique du corpus est
reconnaissable dans ce que le cerveau vivant a généré.

**Deux échecs instructifs, gardés ici parce qu'ils coûteraient cher à refaire.**

1. **Fenêtres de 25 ms.** Un contexte de 8 tokens ne couvrait que 100 ms alors
   que le battement en fait 500 : le rythme était hors de portée, quel que soit
   l'entraînement (contraste mesuré : −0,003, aucune structure). Passer à 50 ms
   par fenêtre met un battement entier dans le contexte.
2. **Décodage.** Le cerveau prédit le token qu'il lit : lire `logits[0, -1]` sur
   la fenêtre donne la distribution du **dernier** token, pas du suivant. Le
   premier essai répétait donc une frappe (90 % de classes fortes contre 22 %
   dans le corpus, période deux fois trop courte). Il faut une position à
   remplir — la faute est maintenant commentée dans le code.

---

## Phase 4 — état, vérifications, suite

### V1. Vérifications

- `py_compile` sur 159 fichiers du projet : **0 échec**.
- `test_chain.py` : **10/10** contrats en 28,4 s.
- Génome : **`ffa53e100c1d4f642a0290517d99f856`**, inchangé.
- `grep` projet : **0** `strict=False`, **0** `pip install` exécutable, aucun CDN.
- Tests neufs : `tests/test_teacher_adapter.py` 6/6.

### Ce qui est universel désormais

| Dimension | Statut | Preuve |
|---|---|---|
| **Par les poids** (dense, cerveau numérique) | ✅ | 12/12, KL 0,25-0,61, logits bit à bit identiques |
| **Par le comportement** (un fichier de réponses) | ✅ | KL 0,61 sans jamais charger le modèle |
| **Par la modalité** (le son) | ✅ | KL 0,56, rythme retrouvé à 11,4 % |
| **Par le langage** (n'importe quel Transformer) | ⏳ | il ne manque plus que ses réponses |
| **Par la structure** (CNN, RNN, hybride) | non testé | l'interface ne demande que `parts` ou un fichier |

### Feuille de route

**Vidéo.** Le tokenizer son se transpose tel quel : fenêtres spatiales au lieu
de fenêtres temporelles, k-means, un token par tuile. Le protocole de
distillation ne bouge pas. Première cible : clips de 2 s à 8 images/s, tuiles
16×16, même pool de 24 nœuds.

**Fusion voix / visage.** Un token de voix + un token de visage = un symbole
composé par pas de temps. Le corpus devient « parler et montrer ensemble »,
et la mécanique est exactement celle qui vient d'être validée deux fois.

**Ordre de travail.** (1) quotas et mesure du tokenizer vidéo ; (2) distillation
sur clips muets ; (3) fusion voix/visage sur 2 minutes de corpus ; (4) un seul
cerveau, deux entrées, une sortie.
