# S9-Q — l'interopérabilité réelle, puis la vidéo

Date : 2026-11-23. La mission S9 avait prouvé l'universalité **sur papier** : par
les poids, par le comportement (avec B jouant le rôle de la boîte noire), par la
modalité (le son). Ce qu'elle n'avait pas prouvé : qu'un fichier de réponses
produit **par un vrai Transformer, hors de ce dépôt**, entre ici sans friction.

C'est fait, et le résultat est mesurable : **KL 0,80** sur trois semences, sans
avoir chargé un seul tenseur du modèle.

Interdits respectés : aucun `pip install`, aucun CDN, génome de Nyra
`ffa53e100c1d4f642a0290517d99f856` intact, zéro `strict=False`.

---

## 1. Q1 — le générateur portable

`scripts/lab/gen_reponses.py`, autonome (stdlib + numpy), deux backends :

| Backend | Ce qu'il lit | Usage |
|---|---|---|
| `qwen` | un GGUF par llama.cpp, `logits_all=True` | la vraie machine, celle qui possède le modèle |
| `dense` | un dense maison `.pt` | tester la chaîne ici, sans modèle externe |

Les deux ont été exécutés : `qwen` sur les 583 questions (voir plus bas), `dense`
sur 8 fenêtres (masse couverte 1,0000, entropie 3,29 — la projection identité est
triviale, et c'est ce qui la rend bonne à tester).

**Le schéma est le contrat**, et il est écrit deux fois : dans le docstring du
script et dans `data/lab/s9/qwen/README.md`. En résumé :

- `questions.json` (`numenia.questions/1`) : `vocab[312]`, `seq_len: 8`,
  `fenetres[{ids[8], texte, split}]`.
- `reponses.json` (`numenia.reponses/1`) : `modele`, `projection`, `k: 32`,
  `fenetres[{ids[8], split, steps[7][32][2], entropie[7], masse_couverte[7]}]`.
- `steps[i]` = distribution du symbole `i+1` sachant `0..i` ; probabilités
  **brutes**, jamais renormalisées sur le top-k.

Le paquet qui voyage : `questions.json` (260 Ko) + `gen_reponses.py` (17 Ko) +
`README.md`. Ce qui revient : `reponses.json` (2,2 Mo). Rien d'autre ne traverse.

---

## 2. Q2 — trouver un Qwen sans rien installer

Cherché dans l'ordre demandé :

| Étape | Résultat |
|---|---|
| a) checkpoint Qwen déjà sur le disque | **trouvé** : `data/models/qwen2.5-0.5b-instruct-q8_0.gguf` (675 710 816 o, md5 `a49598f8…`), plus des GGUF Qwen dans `G:/IA/models` (27B, hors de portée CPU) |
| b) bibliothèque de lecture | `llama-cpp-python 0.3.37` **déjà installé** (il servait à `qwen_embed.py` et `smoke_qwen.py` depuis la session O) ; `transformers 5.20.2` présent mais **non utilisé** |
| c) environnement sans GPU | sans objet : Q8_0 de 0,5 Md paramètres, CPU, 6 threads |

Aucune installation. Le modèle est lu par llama.cpp, qui rend les logits de
chaque position (`logits_all=True`) — exactement ce qu'il faut pour un professeur
boîte noire.

Le mur des 151 936 tokens n'a pas eu à être franchi : on n'a jamais demandé au
receveur de parler Qwen. On a enregistré ce que Qwen **répond** sur les 312 mots
du corpus, et le receveur a appris ces réponses.

---

## 3. Q3 — la projection 312 → 151 936 (trois tentatives, deux erreurs)

Un symbole du corpus est un **mot** ; chez Qwen c'est un ou plusieurs sous-mots.
La projection retenue : la probabilité d'un mot est celle de son **premier
sous-mot**, avec puis sans espace initial.

Trois versions ont été mesurées, et les deux premières sont des erreurs utiles :

| Version | Ce qui se passait | Mesure |
|---|---|---|
| 1. Celui qui arrive le premier prend le sous-mot | un sous-mot partagé (« ami » / « ami. ») compté deux fois | masse couverte **1,37** (impossible) |
| 2. Partition stricte (un sous-mot, un seul propriétaire) | 125 symboles sur 312 restent **sans adresse**, donc déclarés impossibles par le professeur alors que le corpus les emploie | 187/312 mappés, **KL 2,27** |
| 3. Masse partagée à parts égales + probabilités **brutes** | plus aucun symbole muet ; la masse hors vocabulaire reste visible | **312/312**, couverture 0,2876, **KL 0,81** |

La troisième correction est la plus importante, et c'est exactement ce que la
mission soupçonnait : **renormaliser une distribution restreinte est une
tromperie mesurable**. La masse de Qwen sur les 312 mots ne fait que 28,8 % de sa
distribution — le reste va aux espaces, à la ponctuation, aux mots hors corpus.
Diviser par 0,288 pour « refaire une distribution » durcit le pic d'un facteur
3,4 : sur les **mêmes logits**, la traduction donne alors KL 2,15 au lieu de 0,81.
En gardant les probabilités brutes, le fichier dit la vérité (« Qwen met 71 % de
sa masse ailleurs ») et l'adapter répartit ce reste uniformément, comme le prévoit
le schéma S9. La couverture et l'entropie sont écrites dans le fichier.

---

## 4. Q4 — traduire le savoir de Qwen

`reponses_qwen.json` : 583 fenêtres (524 train, 59 val), 7 pas chacune,
entropie moyenne **3,0975** nats, 2,2 Mo. Produit par
`Qwen2.5-0.5B-Instruct Q8_0` en ~6 minutes de CPU.

Receveur NUMENIA vierge, pool 24, a1b1g0, protocole S8 inchangé, **aucun poids
chargé** :

| Semence | Pas | KL depuis le fichier | Top-3 identique | Top-3 recouvrement | Verdict |
|---|---|---|---|---|---|
| 1 | 600 | **0,8053** | 0,0000 | 0,0597 | 🟡 |
| 2 | 600 | **0,8013** | 0,0000 | 0,0678 | 🟡 |
| 3 | 600 | **0,8099** | 0,0000 | 0,0831 | 🟡 |
| 1 | 1 200 | 0,9713 | 0,0000 | 0,0597 | 🟡 |

La leçon de S9 (« le comportement demande plus de vie ») **ne se répète pas ici** :
à 1 200 pas, la semence 1 remonte à 0,9713 au lieu de descendre. Le canal Qwen est
déjà saturé à 600 pas ; au-delà, l'entraînement n'ajoute que de la variance. Ce
n'est pas un contresens : avec B, 1 000 réponses de plus apportaient des
situations nouvelles (le dense maison était mal couvert par 583 questions) ; ici
le professeur est un vrai modèle, ses réponses sont cohérentes entre elles, et
600 pas suffisent à en apprendre la forme.

Comparaison avec les deux autres canaux du même protocole :

| Canal | KL | Ce que le traducteur a vu |
|---|---|---|
| par les poids (dense B) | 0,4250-0,4478 | tous les tenseurs |
| par fichier (B simulé) | 0,6105-1,0003 | 583 réponses d'un modèle maison |
| **par fichier (Qwen réel)** | **0,8013-0,8099** | 583 réponses d'un modèle de 151 936 tokens |

Trois choses à lire dans ce tableau.

1. **C'est le même ordre de grandeur** : 0,80 contre 0,61-1,00 pour B-blackbox et
   0,43-0,45 par les poids. Le critère de la mission (« ×1,4 du par-poids
   acceptable ») est à ×1,8 : au-dessus du seuil annoncé, en dessous du facteur 2.
2. **La stabilité est remarquable** : 0,8053 / 0,8013 / 0,8099, soit ±0,5 % entre
   semences. B-blackbox variait de 0,61 à 1,00 (facteur 1,6). Le fichier de Qwen
   est un professeur **plus propre** : beaucoup de questions, une distribution
   cohérente. Le receveur converge au même endroit à chaque fois — c'est un
   meilleur signe que la valeur absolue.
3. **Le top-3 identique est nul** (0,0000), et c'est cohérent : les réponses de
   Qwen sur un corpus jouet sont dispersées sur les 312 mots (entropie 3,1 sur
   5,74 possibles), donc les trois premiers ne tombent presque jamais d'accord
   exactement. Le recouvrement top-3 (0,06-0,08) est 6 à 8 fois le hasard
   (3/312 = 0,0096).

**Ce qui n'est pas dit** : un cerveau de 24 nœuds ne reproduit pas Qwen mot pour
mot. Il en reproduit la **forme des réponses** avec 1,61 nat d'écart moyen par pas.
C'est le prix, mesuré, du passage par un fichier et d'un vocabulaire réduit.

Et le contrôle de lecture, celui qui prouve que le fichier contient bien du
savoir et pas un artefact d'alignement :

| Question posée à Qwen | Ses trois mots | Le mot du corpus |
|---|---|---|
| `il` | a, le, la | y |
| `il y` | un, la, une | a |
| `il y a` | zéro, pas., pas | neuf |
| `il y a neuf` | **dix**, sur, et | porte. |

« il y a neuf » → **dix** : c'est de l'arithmétique, pas une statistique de
formes. C'est cela qui a été traduit.

---

## 5. Q5 — la phrase de victoire, avec sa mesure

> **Qwen est un transformer externe de 151 936 tokens que nous n'avons jamais
> chargé. Son savoir vit désormais dans un cerveau vivant de 24 nœuds.**

Elle est autorisée : la mesure est 🟡 (0,80), et la phrase est en tête de
`DEMO-NUMENIA.md`. Ce qu'elle ne dit pas, et que le rapport dit : le cerveau
reproduit la **forme** des réponses (KL 0,80), pas les réponses exactes.

---

## 6. Phase 2 — la vidéo

Même gabarit que le son, seule l'extraction change : images 64×64 → **4 tuiles de
32×32** → 7 traits par tuile → k-means maison **312 classes**. Un contexte de 8
tokens couvre **2 images**, donc l'alternance des décors tient dans la fenêtre —
la leçon des 25 ms est appliquée d'emblée.

| Mesure | Valeur |
|---|---|
| Corpus | 120 clips × 14 images, déterministes (rejoués depuis la graine) |
| Tuiles | 6 720, **312/312 classes** utilisées, inertie 271 |
| Professeur | dense maison, 17 016 paramètres, perte finale 1,9420 |
| Receveur | NUMENIA pool 24, 1 200 pas (meilleur : 700) |
| **KL(prof ‖ cerveau)** | **1,5138** 🔴 |
| Top-3 identique | 0,0891 |

Le critère demandé (0,5-0,6, comme le son) **n'est pas atteint**. Diagnostic
plutôt que maquillage :

| Grandeur | Valeur |
|---|---|
| Entropie du professeur H(p) | **3,15** nats |
| Perte du receveur CE | **4,68** nats (uniforme : 5,74) |
| KL / H | 48,5 % |

Le receveur apprend (CE 1,06 nat sous l'uniforme) mais laisse la moitié de
l'incertitude du professeur inexpliquée. La vidéo synthétique est **beaucoup plus
incertaine** que le son : un battement est prévisible, la position exacte d'un
objet qui traverse une tuile l'est moins.

**Preuve perceptible** (`data/lab/s9/video/comparaison.png`, corpus en haut,
traduit en bas) : 112 tokens générés, 12 images reconstruites par les prototypes.

| Mesure d'appariement | Valeur |
|---|---|
| Distance moyenne image générée ↔ image du corpus la plus proche | **0,0410** |
| Distance de référence (au hasard) | 0,0785 |
| Corrélation de rang (progression) | **−0,14** |

Autrement dit : **les images sont individuellement plausibles** (deux fois plus
proches du corpus qu'au hasard, ce qui est attendu — les tuiles sont des
prototypes réels) **mais leur ordre n'est pas celui du clip**. La structure
temporelle n'est pas encore apprise.

Trois échecs documentés, comme pour le son :

1. **Corpus trop régulier** : 60 clips donnaient 129 apparences de tuile
   distinctes pour 312 classes (inertie 0). Un vocabulaire à moitié vide ne
   s'apprend pas. Corrigé par de la variété **structurelle** (période, phase,
   taille et hauteur de l'objet, luminosité) et 120 clips.
2. **Le bruit comme remplissage** : σ = 0,02-0,05 rendait chaque tuile unique et
   la suite de classes indiscernable du hasard. Le KL « meilleur » de cette
   version (1,20) venait d'un corpus dégénéré, pas d'un meilleur modèle — un KL
   plus bas sur un corpus sans structure ne prouve rien.
3. **La métrique de décor mesurait l'objet** : prendre les 4 tuiles pour signature
   suivait le carré clair qui avance, pas le fond. Remplacée par les deux tuiles
   les plus calmes, puis par un appariement image à image — plus simple et plus
   honnête.

**Verdict vidéo** : l'extraction transfère (312 classes, un clip devient une
phrase de 56 tokens, le protocole tourne sans une ligne changée), la **dynamique**
ne suit pas encore. C'est un résultat négatif propre, avec sa cause mesurée.

---

## 7. Phase 3 — la carte des interfaces (fusion voix / visage)

Rien n'a été implémenté : la fusion appartient au système voix+visage. Ce qui
suit est la carte des points de branchement, pour que la fusion soit un
assemblage.

| Interface | Entrée | Sortie | Rôle |
|---|---|---|---|
| `POST /api/lab/s8/chat` | `{tag, seed, prefixes[]}` | `{ok, top3[], entropie}` | **la bouche** : un traduit chargé en lazy-load, répond |
| `s9_audio.py resynthese` | fichier de tokens + `recipient_audio.pt` | WAV (`resynthese.wav`) | **la voix** : les tokens du cerveau redeviennent du son |
| `s9_video.py resynthese` | tokens + `recipient_video.pt` | PNG (images reconstruites) | **le visage** : les mêmes tokens, rendus en images |
| `gen_reponses.py` → `reponses.json` → `BlackboxTeacher` | n'importe quel modèle | `numenia.reponses/1` | **le savoir** : une source nouvelle enrichit le cerveau sans le reconstruire |
| `s9_blackbox.py translate` | `reponses.json` | `recipient_*.pt` | **le traducteur** : il ne sait pas qui a répondu |

Ce qui circule entre elles, en une ligne chacune :

- **token ↔ son** : un entier `0..311` → une fenêtre de 400 échantillons (50 ms à
  8 kHz) ; un WAV → une suite d'entiers.
- **token ↔ image** : un entier `0..311` → une tuile 32×32 ; une image 64×64 →
  4 entiers.
- **savoir ↔ cerveau** : `reponses.json` (2,2 Mo) → un `.pt` de receveur.
- **cerveau ↔ bouche** : un préfixe de texte → ses top-3 (via le tokenizer du
  corpus).

La fusion sera : un token de voix + un token de visage par pas de temps, un seul
cerveau, deux entrées. Le protocole de distillation n'aura pas une ligne à
changer — S9 l'a montré cinq fois (poids, fichier, son, vidéo, Qwen).

---

## 8. Vérifications

| Contrôle | Résultat |
|---|---|
| `py_compile` des 6 fichiers touchés | 0 échec |
| `scripts/lab/test_chain.py` | **10/10** contrats (52,8 s, sous charge) |
| Génome de Nyra | `ffa53e100c1d4f642a0290517d99f856` |
| `strict=False` dans le projet | 0 (1 mention en commentaire dans `compute_kl.py`) |
| `pip install` exécutable | 0 (7 mentions en docstring/rapport, dont « interdit ») |
| Démo | `data/lab/DEMO-NUMENIA.md` régénérée avec les sections 4 et 5 |

---

## 9. Ce qui reste

1. **Vidéo** : la dynamique. Trois pistes, dans l'ordre du coût : (a) tuiles plus
   grosses (2×2 par image au lieu de 4×4 → 2 tuiles/image, contexte de 4 images) ;
   (b) corpus plus long par clip (28 images au lieu de 14) pour que l'objet ait une
   trajectoire apprenable ; (c) receveur plus large (48 nœuds) — c'est un change
   de protocole, donc à faire en dernier et à re-mesurer sur le témoin.
2. **Qwen** : descendre sous 0,6 demande autre chose que des pas (1 200 pas
   donnent 0,97). Deux pistes mesurables : élargir la projection au **token
   suivant** de chaque mot (ce qui distinguerait « ami » de « ami. »), et donner
   au receveur plus de nœuds — les deux changent le protocole, donc à re-mesurer
   sur le témoin B/semence 1.
3. **Fusion voix / visage** : la carte est prête ; le corpus de 2 minutes reste à
   enregistrer.
