# RAPPORT S20 — TRANSCRIPTION BIOMIMÉTIQUE V2

**La question posée** : peut-on lire le professeur paramètre par paramètre, le
réécrire dans la disposition d'un cerveau (deux régions, double plasticité,
buffer épisodique, replay génératif, saillance), et prouver que le nouveau
moteur Rust fait exactement ce que fait le Python avant de lui confier quoi que
ce soit ?

**Verdict en une ligne, en trois temps** : le **professeur est lu à 100 %** et la
carte le reproduit **token par token (16 357 / 16 357)** ; le **moteur Rust est
3,7× plus rapide mais DIVERGENT au bit** (13,9 % d'éléments identiques,
écart absolu 8,4 × 10⁻⁶, **argmax identique à 100 %** sur 600 contextes) — il est
donc **refusé comme moteur de référence** par la règle RS2, et la divergence est
la découverte de la session : elle mesure l'association des sommes de BLAS, pas
un bug du portage ; enfin **D2 (double plasticité) est le seul mécanisme mesuré**
(c'est l'ordre imposé par D7), et D3+D4, D1, D5, le placement et le match 3×3
restent ouverts.

---

## 0. État réel du dépôt, et ce que cela change

Au début de la session, le dépôt contenait S18 **non commité** (rapport arrêté à
§6) et **aucune trace de S19** : pas de `data/lab/s19`, pas de
`scripts/lab/s19_*.py`, pas de rapport, `git log` s'arrêtant à S16.

Conséquence, dite avant tout chiffre : **le prérequis S19 n'existait pas**. La
phase 2 de S20 (« les mécanismes que la comparaison a identifiés comme
manquants ») ne pouvait donc pas s'appuyer sur des mécanismes déjà testés. Deux
choix étaient possibles : empiler les cinq mécanismes d'un coup (et ne plus rien
pouvoir attribuer), ou respecter D7 — un mécanisme à la fois, mesuré seul. D7 a
été respecté : **D2 est mesuré ici**, et les trois autres bras sont laissés
ouverts avec leur protocole écrit (§4).

Ce qui a été fait avant S20 :

- S18 terminé (sections 7 à 9 : comptoir, palier suivant, reproduction) et
  **commité** (`1ebc3fe`), avec `DEMO-S18-ECHELLE.md` construit sur des
  prédictions réelles (`data/lab/s18/exemples.json`), pas sur des exemples
  inventés.

---

## 1. Phase 0 — le moteur Rust, et son test d'équivalence

### 1.1 Ce qui a été porté, et avec quoi

`scripts/rust/motor.rs`, compilé par `rustc` seul (aucun `cargo`, aucune crate) :

| élément | état |
|---|---|
| propagation saut par saut (graphe épars, 64 nœuds, 600 arêtes) | portée |
| état persistant d'un token à l'autre (la mémoire de la colonie) | porté |
| tete de lecture (lent + témoin nœud 1 + voie rapide, mélange, LayerNorm) | portée |
| forge d'arêtes (F3 : un émetteur sans synapse en fabrique une) | portée, déterministe (argmax au lieu du tirage) |
| plancher de règle | **non porté** (voir 1.5) |
| lecture de `genome.pt` / écriture de `traduit.pt` | **impossible en std seul** (voir 1.5) |

Détail qui compte : le `rustc` du `PATH` est cassé sur cette machine
(« the 'rustc.exe' binary … is not applicable to the 'stable-x86_64-pc-windows-msvc'
toolchain »). Le moteur est compilé avec la toolchain **GNU** :
`~/.rustup/toolchains/stable-x86_64-pc-windows-gnu/bin/rustc.exe`, `rustc 1.96.0`.

### 1.2 Le protocole du test (RS2)

Même cerveau (`cerveau_s18_seed{1,2,3}.pt`), mêmes contextes (100 faits de zone
A par couple), même état initial. Trois semences × deux corpus
(`professeur.json` et `professeur_gate.json`) = **six couples**, 600 contextes,
6 600 positions, 2 085 600 logits comparés.

Le test compare la **fonction** (les logits pour un état et un contexte donnés),
pas un réentraînement complet. C'est volontaire : deux moteurs qui divergent
d'un ULP à la première multiplication divergent partout ensuite, et un
entraînement entier ne ferait qu'amplifier l'écart sans rien apprendre sur sa
cause. Le test est donc plus sévère, pas moins.

### 1.3 Le résultat : DIVERGENT

| semence / corpus | bit-identique | écart absolu max | ULP max (|x| ≥ 0,01) | accord argmax |
|---|---|---|---|---|
| 1 / professeur | 12,95 % | 7,15 × 10⁻⁶ | 3 584 | **100 %** |
| 2 / professeur | 13,37 % | 8,35 × 10⁻⁶ | 3 968 | **100 %** |
| 3 / professeur | 14,96 % | 8,11 × 10⁻⁶ | 2 432 | **100 %** |
| 1 / gate | 13,27 % | 8,11 × 10⁻⁶ | 3 184 | **100 %** |
| 2 / gate | 13,82 % | 7,15 × 10⁻⁶ | 6 016 | **100 %** |
| 3 / gate | 15,07 % | 7,27 × 10⁻⁶ | 3 344 | **100 %** |
| **moyenne** | **13,91 %** | **8,4 × 10⁻⁶** | — | **100 %** |

**Verdict RS2 : DIVERGENT.** Le critère était l'égalité bit à bit ; 13,9 % ne
l'est pas. Le moteur est donc **refusé** comme moteur de référence (RS4), et
toute mesure du projet reste sur le Python de référence.

### 1.4 La cause, mesurée et non supposée

La divergence n'est pas un bug de portage — un bug a été trouvé et corrigé, il
est raconté ci-dessous — c'est une propriété des noyaux de torch :

| sonde | résultat |
|---|---|
| torch vs torch, même entrée, deux appels | **identiques** (déterministe) |
| torch vs somme scalaire séquentielle f32, une multiplication 16×32 | **24,5 %** d'éléments identiques, écart 3,8 × 10⁻⁶ |
| torch vs `numpy.einsum` | non identique |
| `gelu` torch vs formule exacte (erf) | **27,8 %** identiques, écart 4,8 × 10⁻⁷ |
| `layer_norm` torch vs formule manuelle | non identique, écart 4,8 × 10⁻⁷ |

Torch est reproductible **avec lui-même** et non reproductible **contre une autre
association de sommes**. Un moteur scalaire `std` ne peut donc pas être
bit-identique à BLAS sans réimplémenter BLAS, ce que l'interdiction de crates
rend hors de portée. C'est la découverte de la session, et elle est utile :
elle dit que la « référence » du projet est une référence *de noyau*, pas *de
mathématiques*.

**Le bug trouvé en portant** (il vaut d'être publié, parce qu'il montre ce que
le test attrape) : la première version lisait tout biais de forme `(N, 1)` comme
un biais global (`data[o]` au lieu de `data[id]`). `bank.gate_b` est exactement
de cette forme : la porte de chaque nœud était donc remplacée par celle du nœud
0, ce qui donnait un facteur **1,078** constant sur les sorties (mesuré sur
quatre nœuds). Symptôme : argmax correct à 100 %, logits faux de 0,3. Après
correction : écart 4,8 × 10⁻⁶. Un test qui n'aurait regardé que l'argmax aurait
validé un moteur faux.

### 1.5 Les limites, dites avant les chiffres de vitesse

- **Le format `.pt` n'est pas lisible en `std` seul.** Un `.pt` est une archive
  ZIP contenant un pickle ; `std` n'a ni inflate ni pickle. L'échange se fait
  donc par un fichier texte où **chaque flottant est écrit en hexadécimal de ses
  32 bits** (`scripts/lab/s20_export.py`) : aucun arrondi décimal, le génome est
  transcrit, pas réinterprété. RS1 demandait « formats inchangés » : ce point
  n'est **pas** tenu, et il est publié comme tel.
- **Le plancher de règle n'est pas porté.** Il dépend d'une table de bigrammes
  du corpus et d'une décision de substitution ; l'implémenter sans le mesurer
  aurait ajouté une variable non testée. Il reste à faire.
- La forge d'arêtes est **déterministe** (argmax d'affinité) là où le Python tire
  au sort (Gumbel) : ce n'est donc pas la même fonction, seulement la même
  intention (F3). Elle n'entre pas dans la comparaison.

### 1.6 RS3 : le bénéfice mesuré

Mesure sur **200 contextes**, machine au repos, banc dédié (le facteur des six
couples, mesuré pendant la session, était pollué par un entraînement concurrent
et ne doit pas être publié) :

| moteur | paires / seconde |
|---|---|
| Python de référence (torch, 1 thread) | **13,7** |
| moteur Rust | **50,9** |
| **facteur** | **3,7×** |

C'est **au-dessus du seuil de 2×**, donc « rentable » (RS3). Mais RS4 reste :
rentable ne veut pas dire équivalent. Le Rust ne devient le moteur des paliers lourds
qu'après un contrat de tolérance **décidé** — pas supposé — et ce contrat est
proposé en §4, pas adopté ici.

---

## 2. Phase 1 — la lecture complète du professeur

### 2.1 Ce qu'est le professeur (et pourquoi 100 % est possible)

Le professeur de S18 n'est pas le 3B : c'est une **table de décisions** —
1 487 fenêtres × 11 pas × 32 candidats, soit **49 742 couples (token,
probabilité)**. On peut donc le lire intégralement, sans échantillon. C'est ce
que fait `scripts/lab/s20_carte.py` ; le résultat est
`data/lab/s20/carte_professeur.json`.

| L1 — la lecture | valeur |
|---|---|
| fenêtres | 1 487 |
| pas par fenêtre | 11 |
| largeur top-k | 32 |
| paramètres lus / total | **49 742 / 49 742 (100 %)** |
| connexions distinctes (préfixe → distribution) | **10 975** |
| connexions dupliquées (même préfixe, autre fenêtre) | 1 754 |
| paires par connexion | 4,53 |

### 2.2 L2 — le cartographe reproduit-il le professeur ?

La carte **résumée** (top-1 + probabilité par préfixe, k = 1) est comparée au
professeur **sur toutes les connexions**, pas sur un échantillon :

**16 357 / 16 357 comparaisons identiques — 100,0000 %.**

C'est une validation nécessaire mais faible, et il faut le dire : un résumé qui
garde l'argmax reproduit l'argmax par construction. Ce que L2 prouve réellement,
c'est qu'aucune connexion n'a été perdue ou mal indexée en route (les 1 754
doublons auraient pu écraser une décision). Un cartographe qui aurait inventé
une couche ou sauté une fenêtre serait tombé ici.

### 2.3 L1bis — les connexions utiles, par test de coupure

Une connexion est **utile** si un fait mesuré la traverse. Couper la connexion
rend le fait non couvert : le fait tombe. Ce n'est donc pas une estimation,
c'est un certificat.

| | valeur |
|---|---|
| faits mesurés | 2 400 (A + B + C) |
| faits couverts par le professeur | 1 744 |
| **connexions utiles (certificats)** | **876** |
| argmax du professeur juste sur les faits couverts | **73,6 %** |
| — zone A | 76,0 % (1 338 faits) |
| — zone B | 59,1 % (215 faits) |
| — zone C | 72,8 % (191 faits) |

Sur 10 975 connexions, **876 seulement sont sollicitées** par les faits mesurés :
le professeur est très redondant, et c'est cette redondance qui rend la
transcription possible (on n'a pas à copier 10 975 décisions pour tenir 2 000
faits). Le 73,6 % est aussi le plafond du professeur **par préfixe** : le
cerveau S18 fait 68,5 % en zone A, donc à 7,5 points de son professeur sur les
faits couverts.

### 2.4 L3 — les étiquettes fonctionnelles, mesurées

Chaque pas de fenêtre reçoit son rôle **mesuré** (part de copies, entropie),
pas son rôle supposé :

| pas | rôle mesuré | entropie moyenne (nats) | p(top-1) | part de copies | successeurs distincts |
|---|---|---|---|---|---|
| 0 | structure (amorce) | 1,612 | 0,434 | 0,0 % | 12 |
| 1 | choix de token | 0,974 | 0,569 | 0,8 % | 46 |
| 2 | choix de token | 0,787 | 0,630 | 2,1 % | 61 |
| 3 | choix de token | 0,527 | 0,744 | 6,8 % | 75 |
| 4 | choix de token | 0,512 | 0,763 | 17,0 % | 75 |
| 5 | choix de token | 0,274 | 0,865 | 28,6 % | 85 |
| 6 | choix de token | 0,160 | 0,914 | 35,8 % | 104 |
| 7 | choix de token | 0,154 | 0,918 | 49,0 % | 97 |
| 8 | mémoire de contexte | 0,105 | 0,941 | 51,5 % | 102 |
| 9 | mémoire de contexte | 0,079 | 0,955 | 56,5 % | 79 |
| 10 | mémoire de contexte | 0,076 | 0,952 | 61,1 % | 94 |

Etiquettes par connexion : **6 616** « choix de token (gabarit) », **4 254**
« mémoire de contexte (copie) », **105** « structure (amorce) ».

Ce tableau est la matière de la phase 3 : les pas 8 à 10 sont des **copies** —
ils doivent aller dans la région rapide (buffer d'épisodes) ; les pas 0 à 7 sont
des **choix de structure** — ils doivent aller dans la région lente. C'est une
étiquette mesurée sur le professeur, pas une intuition sur le cerveau.

### 2.5 L4 — l'honnêteté des limites

- **Professeur utilisé : 100 % cartographié.**
- **Professeur lourd (Qwen2.5-3B) : 0 % cartographié.** Il ne tient pas en
  mémoire sur cette machine (S16 : 2,9 Go contigus refusés ; S18 : 1,3 Go). La
  discipline FlyWire est tenue : 100 % de ce qui est annoncé, 0 de plus. Le 3B
  n'est donc pas dans la carte, et aucune ligne de ce rapport ne prétend le
  contraire.
---

## 3. Phase 2 — D2, la double plasticité, mesurée seule (D7)

### 3.1 Le mécanisme, en une variable

`scripts/lab/s19_mecanismes.py --bras D2`. Chaque arête porte un **usage** :
moyenne mobile de son gradient. La plasticité appliquée à son gradient au pas
suivant est

    plast = plancher + (1 − plancher) / (1 + usage / moyenne(usage))

Une arête jamais sollicitée reste à 1 (libre), une arête moyenne tombe vers 0,5,
une arête très sollicitée se consolide vers le plancher (0,05). Rien d'autre ne
bouge : ni le taux d'apprentissage, ni la perte, ni le corpus, ni l'arrêt
(`arret="aucun"`), ni les 900 pas. Le témoin est exactement la recette S18 —
ses trois cerveaux sont sur le disque, ils n'ont pas été repayés.

### 3.2 Le résultat : régression

| | zone A | zone B | zone C | écart A−B |
|---|---|---|---|---|
| témoin plat (S18) | **68,52 %** | **61,92 %** | **74,92 %** | 6,60 |
| D2 (moyenne 3 semences) | 67,25 % | 60,00 % | 71,50 % | 7,25 |
| écart | **−1,27** | **−1,92** | **−3,42** | +0,65 |

Par semence, la zone C baisse **les trois fois** (68,2 / 73,0 / 73,2 contre
73,25 / 74,25 / 77,25) : ce n'est pas une semence malheureuse, c'est le
mécanisme. La zone A, elle, est dans le bruit (64,8 / 69,5 / 67,4 — une semence
au-dessus du témoin, deux en dessous).

A la fin de la vie, **181 / 600 arêtes** sont consolidées (30 %), avec une
plasticité moyenne de 0,94 et un minimum de 0,07 : le mécanisme fait exactement
ce qu'il annonce, et c'est précisément ce qui coûte.

### 3.3 Le verdict, et l'hypothèse à tester ensuite

*(Chiffres de ce tableau corrigés en S21 : 67,20 / 71,47 / 7,20 étaient des
erreurs de recopie, les fichiers `data/lab/s19/D2_seed*.json` donnent
67,25 / 71,50 / 7,25. Le verdict ne change pas.)*

**D2 est refusé et consigné** (D7 : « une régression à une étape → on revient,
la différence est consignée »). Le receveur plat reste la référence.

L'hypothèse, écrite pour être testée et non pour excuser : la consolidation est
un mécanisme de **vie longue** (le cerveau d'une année consolide ce qu'il a
beaucoup vu), et on l'a appliqué à une vie de **900 pas**. Une arête sollicitée
cent fois en 900 pas est consolidée avant d'avoir fini d'apprendre. Trois
variantes sont donc candidates pour S21, chacune une variable :

1. `plancher = 0,3` au lieu de 0,05 (consolider moins fort) ;
2. usage à **fenêtre glissante** (oubli) au lieu d'une moyenne cumulée ;
3. **âge depuis la dernière utilisation** au lieu de l'usage cumulé — une arête
   qui vient de servir reste plastique, c'est le sens biologique inverse.

Aucune n'est essayée ici : ce serait trois variables dans la même session, et
c'est exactement ce que D7 interdit.

---

## 4. Ce qui reste ouvert, et pourquoi ce n'est pas fait

La liste est publiée telle quelle. Rien de ce qui suit n'a de chiffre, et aucune
ligne de ce rapport n'en invente.

| chantier | état | ce qui le bloque |
|---|---|---|
| **D3+D4** buffer épisodique + replay génératif | non commencé | D7 : vient après D2, qui vient d'échouer ; le couple se mesure ensemble |
| **D1** deux régions (rapide/lente) | non commencé | D7 : après D3+D4 |
| **D5** saillance (erreur de prédiction) | non commencé | D7 : après D1, sur la nouvelle architecture |
| **T1–T3** placement biologique + certificat par nœud + identité token par token | non commencé | dépend de D1 (il n'y a de « région » qu'une fois D1 mesuré) |
| **T4** comptoir de transcription | non produit | il compte des nœuds transcrits ; il n'y en a pas encore |
| **M1–M5** match 3×3, flux, mode honnête régional, test humain | non commencé | dépend de T1–T3 |
| **plancher de règle** dans le moteur Rust | non porté | dépend d'une table de bigrammes ; l'ajouter non mesuré serait une variable de plus |

**Le prérequis manquant est la vraie cause** : S19 (les mécanismes testés un par
un) n'existait pas dans le dépôt. S20 a donc dû rouvrir S19 pour son propre
compte, et n'a pu en mesurer que le premier bras dans le temps d'une session.
Le reste n'est pas « à faire » : il est **ordonné**, et l'ordre est la loi.

### 4.1 Le contrat de tolérance proposé pour le Rust (à décider, pas à supposer)

RS2 a refusé l'équivalence bit à bit. RS3 a mesuré 3,7×. Ces deux faits ne se
contredisent pas : ils disent que le Rust est un **bon moteur approché** et un
**mauvais moteur de référence**. Le contrat proposé pour S21, explicite et
testable :

- le moteur de référence reste Python pour toute mesure publiée ;
- le Rust peut porter un palier lourd **si et seulement si**, sur 3 semences,
  l'argmax est identique à 100 % **et** l'écart absolu reste sous 10⁻⁴ ;
- tout écart d'argmax sur un fait mesuré invalide le run Rust, sans exception.

C'est un contrat plus faible que RS2, et il doit être **adopté explicitement**
avant usage — pas glissé dans une session suivante.

### 4.2 Reproduire

```bash
cd /g/mycelia
export PYTHONIOENCODING=utf-8 CUDA_VISIBLE_DEVICES=""
RUSTC=~/.rustup/toolchains/stable-x86_64-pc-windows-gnu/bin/rustc.exe

"$RUSTC" -O  scripts/rust/motor.rs -o data/lab/s20/motor.exe
"$RUSTC" --test -O scripts/rust/motor.rs -o data/lab/s20/motor_test.exe
data/lab/s20/motor_test.exe                     # 6 tests, 6 OK

.venv/Scripts/python.exe scripts/lab/s20_carte.py
.venv/Scripts/python.exe scripts/lab/s20_equivalence.py --seeds 1 2 3 --n 100
.venv/Scripts/python.exe scripts/lab/s19_mecanismes.py --bras D2 --seeds 1 2 3
```

### 4.3 Les vérifications de la session (M6, partiel)

| vérification | résultat |
|---|---|
| `py_compile` des quatre scripts | OK |
| `rustc --test` | **6 / 6** |
| `test_chain.py` | **12 / 12 contrats** (41,4 s) |
| `md5(data/genome.pt)` | `ffa53e100c1d4f642a0290517d99f856` — intact |
| `mycelia/brain.py` | non modifié |
| témoin B / seed 1 | produit et committé en S18 (`resultat_seed1.json`) |
| mémoire avant chargement | mesurée par S18 (`tuyau.json`) ; aucun chargement de modèle lourd ici |
| comptoir T4 | **non produit** (aucun nœud transcrit) |

---

## 5. Les lois candidates de la session

- **« le nouveau moteur se prouve par équivalence, il n'est pas adopté sur
  foi »** — RS2 l'a appliquée contre le Rust lui-même : 13,9 % d'égalité bit à
  bit, refus. La loi tient, et elle a coûté 3,7× de vitesse pour être honnête.
- **« un test qui ne regarde que l'argmax valide un moteur faux »** — le bug du
  biais `(N,1)` donnait 100 % d'accord d'argmax avec des logits faux de 0,3.
  C'est la leçon la plus transférable de la session.
- **« lire le professeur est possible quand il est une table ; l'imiter ne
  l'est pas »** — 100 % lu, 100 % reproduit, 0 % du 3B. La transmission exacte
  commence par la lecture exacte, et s'arrête où la mémoire s'arrête.
- **« la consolidation est une loi de vie longue »** — D2, appliqué à 900 pas,
  régresse de 3,4 points en zone C. Candidate, pas encore loi : elle attend sa
  variante à fenêtre glissante.
