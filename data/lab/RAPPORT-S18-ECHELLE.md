# RAPPORT S18 — ÉCHELLE

**La question posée** : à 2 000 faits d'échelle, le cerveau comprend ou il
récite ? Et à quel prix — en faits par million de poids, en nœuds, en paliers ?

**Verdict en une ligne** : le tuyau est validé avant de payer (concordance
80,9 % pour l'oracle, 8,3 % pour le 3B — qui reste donc écarté), les 2 000
faits sont tenus à **68,5 % en zone A**, **61,9 % en zone B** (jamais vus) et
**74,9 % en zone C** (verbe jamais vu) : **l'écart A−B est de 6,6 points**, et
quand on le décompose, il ne vient pas d'une encyclopédie-perroquet — il vient
d'un seul genre de faits, l'arithmétique (A 42,0 % → B 6,2 %). Partout ailleurs
le cerveau répond à ce qu'il n'a jamais vu.

---

## 1. Les trois règles de la session, et où elles se voient

| règle | le geste | le chiffre |
|---|---|---|
| **1. on ne paie pas le volume sans le tuyau validé** | `tuyau` = concordance mesurée, puis mini-run à 1/10 du volume, verdict bloquant | oracle **80,9 %**, professeur lourd **8,3 %**, gate zone A **68,8 %** → **PASS** |
| **2. le score jamais-vu est le juge** | zone A (lignes vues) / zone B (lignes jamais vues) / zone C (verbe jamais vu), mêmes gabarits | **A 68,5 % / B 61,9 %**, écart **6,6 pts** (par genre : R +3,2, T +1,4, A +35,8) |
| **3. le comptoir rend le rêve mesurable** | `comptoir` écrit `data/lab/COMPTOIR.md` + `COMPTOIR.json` | **1 344 / 2 000 faits**, **9 265,6 faits par million de poids**, **95 nœuds** pour 2 000 faits |

Le rappel de S16 qui a fixé la règle 1 : la concordance comme simple critère
d'entrée avait coûté la session entière (17,9 % de transmission pour un
professeur à 9,1 % de concordance). Ici la concordance est mesurée **avant**
le volume, et elle décide.

---

## 2. Le tuyau (`python scripts/lab/s18_echelle.py tuyau`)

Le tuyau se mesure dans l'ordre, et s'arrête si un étage ne transporte rien.
Matériau du gate : **200 faits** (160 zone A, 40 zone B, 40 zone C),
**154 fenêtres** de 12 tokens, 600 pas, une semence, **210 s**.

### 2.1 Le professeur oracle tient-il ses propres faits ?

| | valeur |
|---|---|
| concordance top-1 | **80,9 %** |
| faits couverts par le professeur | **110 / 200** (55 %) |
| par genre, sur les faits couverts | relationnel **86,1 %**, copie **87,1 %**, temporel **0,0 %** |

Deux chiffres à lire ensemble :

- **55 % de couverture** : les 80 faits des zones B et C n'ont **pas** de
  professeur par construction (c'est la zone tenue à part) ; les 110 couverts
  sont les faits de la zone A que le flux d'entraînement traverse réellement.
- **temporel 0,0 %** : pour une question temporelle, la réponse n'est pas
  déductible du matériau. Le professeur propose donc *autre chose* que le mot
  attendu. C'est un plafond honnête, publié avant la mesure, pas une excuse
  trouvée après : le cerveau fera **46,8 %** en zone A et **45,4 %** en zone B
  sur ce genre — il bat son propre professeur, parce que le gabarit temporel
  est régulier même quand la réponse ne l'est pas.

### 2.2 Le professeur lourd dit-il la même chose que nous ?

| | valeur |
|---|---|
| `qwen2.5:3b` top-1 sur les faits | **8,3 %** (3 / 36) |
| masse couverte par ses 20 premiers tokens | **0,652** |

Le 3B est disponible, il tourne, et il ne répond **pas** dans notre langue de
faits : 8,3 %, du même ordre que les 9,1 % de S16. C'est la mesure qui, en S16,
aurait dû arrêter la session avant 1 239 pas de cueillette. Elle est ici faite
en 36 requêtes et elle écarte le 3B du chemin : **le professeur de S18 est
l'oracle déterministe du corpus**, dont on sait exactement ce qu'il enseigne.

### 2.3 Le tuyau transporte-t-il à 1/10 du volume ?

| zone | top-1 | n |
|---|---|---|
| A (lignes vues) | **68,8 %** | 160 |
| B (lignes jamais vues) | **72,5 %** | 40 |
| C (verbe jamais vu) | **70,0 %** | 40 |

**Verdict : PASS** (seuil : zone A ≥ 50 %). Le gate coûte 210 s et 0,6 Mo ; il
aurait coûté 20 minutes et 3 semences de payer le volume sans lui. Le script
refuse de démarrer `volume` si `tuyau.json` ne dit pas PASS — la règle 1 est
dans le code, pas dans la bonne volonté.

---

## 3. Le volume (`python scripts/lab/s18_echelle.py volume --seeds 1 2 3`)

### 3.1 Le matériau

| | valeur |
|---|---|
| lignes du corpus | **829** (dont **754 vues** ; 10 % tenues à part) |
| gabarits | **3** : relationnel/copie (R), arithmétique (A), temporel (T) |
| fenêtres d'entraînement | **1 487** (12 tokens, une par fait vu, dédupliquées) |
| faits mesurés | **2 000** : 1 600 zone A, 400 zone B, 400 zone C |
| vocabulaire | 316 mots (celui de S15, inchangé) |
| cerveau | 64 nœuds, 600 arêtes, **145 052 paramètres** (0,60 Mo) |
| entraînement | 900 pas × 3 semences, professeur oracle, `arret="aucun"` (loi 6 de S15) |

Un fait = un couple (contexte ≤ 11 mots → mot attendu). Tenu = top-1 exact,
même unité que les 41 paires de S15. Le train est un **flux** : les fenêtres
sont prises dans les lignes vues mises bout à bout, donc une fenêtre ne peut
jamais contenir un token d'une ligne tenue à part (pas de fuite).

### 3.2 Les trois semences

| semence | zone A (1 600) | zone B (400) | zone C (400) | durée |
|---|---|---|---|---|
| 1 | 68,06 % | 61,50 % | 73,25 % | 427 s |
| 2 | 68,56 % | 60,75 % | 74,25 % | 391 s |
| 3 | 68,94 % | 63,50 % | 77,25 % | 391 s |
| **moyenne** | **68,52 %** | **61,92 %** | **74,92 %** | — |

Écart A−B : **6,60 points**. Dispersion faible (A : 68,06–68,94), donc le
chiffre n'est pas un accident de semence.

### 3.3 Les bascules à battre

| baseline | top-1 |
|---|---|
| hasard uniforme (1 / 316) | 0,32 % |
| classe majoritaire (« ? ») | 13,83 % |
| dernier mot du contexte | 0,00 % |

68,5 % contre 13,8 % pour la classe majoritaire : le gain n'est pas la
fréquence des mots, c'est la position dans le gabarit.

---

## 4. Le jamais-vu, genre par genre (`data/lab/s18/detail.json`)

Moyenne des 3 semences, sur les 2 000 faits.

| genre | zone A (vus) | zone B (jamais vus) | écart | effectifs A / B |
|---|---|---|---|---|
| relationnel (R) | **72,9 %** | **69,7 %** | **+3,2** | 868 / 298 |
| temporel (T) | 46,8 % | 45,4 % | +1,4 | 251 / 86 |
| arithmétique (A) | 42,0 % | **6,2 %** | **+35,8** | 46 / 16 |
| verbe jamais vu (C) | — | **74,9 %** | — | — / 400 |

| fait dont la réponse… | zone A | zone B |
|---|---|---|
| …est déjà dans le contexte (copie) | **81,9 %** | **79,3 %** |
| …vient du gabarit (mot fixe) | 59,9 % | 51,1 % |

Trois lectures, dans l'ordre de ce qu'elles changent :

1. **Le relationnel généralise** (72,9 → 69,7, soit 3,2 points) et la **copie
   généralise** (81,9 → 79,3, 2,6 points). Sur une ligne jamais vue, le cerveau
   retrouve le nom et le lieu qu'on vient de lui donner : il lit, il ne récite
   pas. C'est exactement ce que la règle 2 demandait de mesurer, et c'est la
   première fois qu'on l'obtient à cette échelle.
2. **L'arithmétique est le perroquet, et c'est le seul.** 42,0 % en zone A
   contre **6,2 %** en zone B : ces 36 points d'écart sont de la mémoire de
   couples (a, b) déjà vus, pas du calcul. Le cerveau ne sait pas additionner ;
   il sait se souvenir d'avoir vu « deux et trois ? cinq ». Le chiffre est
   publié tel quel — c'est la preuve que la métrique détecte la récitation
   quand elle existe.
3. **La zone C tient (74,9 %)** : les faits dont le **verbe n'a jamais été vu**
   sont tenus au niveau du relationnel. La compétence n'est donc pas collée aux
   mots vus : le rôle du verbe dans le gabarit se transfère à un verbe neuf.

---

## 5. Ce que cela dit du cerveau, et de la métrique

- **Un esprit, pas une encyclopédie** : à 2 000 faits, un cerveau de 145 052
  paramètres tient 61,9 % de ce qu'il n'a jamais vu. S'il récitait, B serait
  proche de 0 et A proche de 100 ; il est à 6,6 points de A.
- **La métrique fonctionne** : le seul genre récité (arithmétique) ressort avec
  un écart de 35,8 points, contre 3,2 pour le genre compris. Un score global
  seul (68,5 %) aurait caché les deux.
- **Le 3B reste écarté**, mais pour une raison mesurée (8,3 % de concordance),
  pas par principe : c'est la leçon de S16, rejouée en 36 requêtes.
- **Le temporel est plafonné par le matériau** (46,8 / 45,4) : sa réponse n'est
  pas déductible. Le cerveau fait mieux que son professeur (0,0 %), ce qui veut
  dire que la régularité du gabarit porte plus loin que l'information du flux.

## 6. Limites, dites avant le palier suivant

- **2 000 faits, 3 gabarits, 316 mots** : c'est une échelle, pas encore un
  domaine. Le chiffre vaut pour ce matériau.
- **La zone B fait 400 faits** (20 %), la zone C 400 aussi : les écarts de
  genre sont lus sur 16 à 298 faits selon la case — l'arithmétique B (16 faits,
  6,2 %) a une barre d'erreur large. L'écart de 35,8 points, lui, ne l'est pas.
- **Top-1 exact seulement** : pas de score partiel, pas de « presque ».
- **Une seule taille de cerveau** (64 nœuds) et **un seul régime**
  (`arret="aucun"`, 900 pas) : la courbe f(V,R,N) n'a donc qu'un point S18.
- **Ollama n'a pas pu recharger le 3B** en fin de session (`CPU_REPACK buffer
  1,3 Go`, manque de RAM) : la mesure de 8,3 % est celle du premier passage,
  conservée dans `tuyau.json` avec sa note. Elle n'a pas été refaite.
---

## 7. Le comptoir (règle 3) : le rêve devient un compteur

`python scripts/lab/s18_echelle.py comptoir` écrit `data/lab/COMPTOIR.md` et
`COMPTOIR.json`. Il ne mesure rien de neuf : il relit les résultats et les
compte. C'est le point de la règle 3 — un chiffre qui avance à chaque commit
vaut mieux qu'une promesse qui n'avance jamais.

| compteur | valeur |
|---|---|
| faits tenus / visés | **1 344 / 2 000** (67,2 %) |
| jamais-vu (zone B) | **61,9 %** (± 1,4 pt sur 3 semences) |
| faits par million de poids | **9 265,6** (145 052 paramètres, 0,60 Mo) |
| nœuds utilisés | **64** |
| nœuds nécessaires (projection linéaire) | **95** pour 2 000 faits |

La carte f(V, R, N) compte désormais **six points** :

| session | V | R | N | tenu |
|---|---|---|---|---|
| S14 (K2) | 312 | 242 lignes | 64 | 47,2 % |
| S14 (K2) | 1 000 | 242 lignes | 64 | 79,2 % |
| S14 (K2) | 5 000 | 1 444 lignes | 64 | 85,1 % |
| S15 | 316 | 41 paires | 64 | 51,2 % |
| S16 (professeur 3B) | 316 | 41 paires | 64 | 17,9 % |
| **S18** | 316 | **2 000 faits** | 64 | **A 68,5 / B 61,9** |

Ce que la carte dit, et ce qu'elle ne dit pas. Elle dit que le vocabulaire
n'est pas le facteur limitant (S14 : V 312 → 5 000 fait *monter* le score, parce
que le matériau grandit avec lui) ; elle ne dit rien du nombre de nœuds, dont
on n'a **qu'une seule valeur** (64). Les 95 nœuds sont une projection
arithmétique, pas une mesure : elle est publiée comme telle.

## 8. Le palier suivant, décidé par les chiffres et non par l'envie

Trois leviers, classés par ce qu'ils coûtent et par ce qu'ils
débloquent :

1. **L'arithmétique (le seul perroquet, 42,0 → 6,2)**. C'est le seul genre où
   le cerveau récite. Le gabarit « a et b ? a+b » est régulier, mais la réponse
   est une *fonction* : il faut une opération, pas une position. Le levier est
   donc un mécanisme (une règle de report, ou une région qui compose deux
   nombres), pas plus de données — plus de données ne fera que mémoriser plus
   de couples. Coût : faible. Gain attendu : jusqu'à +36 points sur 62 faits
   (3,1 % des faits mesurés), donc petit en score global, mais c'est le seul
   endroit où la différence lire/réciter est encore ouverte.
2. **N (64 → 95 puis 512)**. La projection dit 95 nœuds pour tenir 2 000 faits
   au taux actuel ; l'expérience à 512 est le premier point qui teste vraiment
   f(N). Coût : le temps de vie (900 pas ≈ 400 s à 64 nœuds, et le coût croît
   avec N et les arêtes) ; c'est exactement ce que le moteur Rust doit rendre
   payable — d'où la phase 0 de S20, et sa loi : pas de volume sur un moteur
   non prouvé.
3. **La zone C (74,9 %)**. Elle tient déjà au niveau du relationnel : le
   transfert à un verbe jamais vu fonctionne. Il n'y a donc pas de levier
   immédiat ici, seulement une réserve : la zone C est mesurée sur 400 faits
   dont le verbe est tenu hors de *toutes* les lignes vues, ce qui en fait le
   meilleur test de généralisation du matériau.

Ce que S18 ne permet pas de conclure : que 68,5 % soit une propriété du
*cerveau* plutôt que du *matériau*. Les trois gabarits sont réguliers, et un
gabarit régulier s'apprend par position. C'est précisément la question de S20 :
le **même** savoir, écrit dans une autre disposition, généralise-t-il mieux ?
S18 fournit le point de comparaison (receveur plat, 64 nœuds) sans lequel cette
question n'aurait pas de témoin.

## 9. Reproduire, et l'état du génome

```bash
cd /g/mycelia
export PYTHONIOENCODING=utf-8 CUDA_VISIBLE_DEVICES=""
.venv/Scripts/python.exe scripts/lab/s18_echelle.py matiere
.venv/Scripts/python.exe scripts/lab/s18_echelle.py tuyau      # regle 1 : bloquant
.venv/Scripts/python.exe scripts/lab/s18_echelle.py volume --seeds 1 2 3
.venv/Scripts/python.exe scripts/lab/s18_echelle.py comptoir
```

`volume` refuse de démarrer si `tuyau.json` ne dit pas `PASS`. Chaque semence
est écrite dès qu'elle est mesurée (`resultat_seedN.json`), donc une coupure ne
fait pas repayer les précédentes.

| fichier | ce qu'il contient |
|---|---|
| `scripts/lab/s18_echelle.py` | matière, tuyau, volume, comptoir (une seule source) |
| `data/lab/s18/professeur.json` | 1 487 fenêtres × 11 pas × top-32 (4,6 Mo) |
| `data/lab/s18/faits.json` | 2 000 faits A/B/C avec leur texte (791 Ko) |
| `data/lab/s18/tuyau.json` | concordances + verdict PASS |
| `data/lab/s18/resultats.json`, `detail.json` | les 3 semences et la moyenne par genre |
| `data/lab/s18/cerveau_s18_seed{1,2,3}.pt` | 598 Ko chacun |
| `data/lab/COMPTOIR.md`, `COMPTOIR.json` | le compteur public |

Le génome de Nyra n'a pas été touché : `md5(data/genome.pt)` =
`ffa53e100c1d4f642a0290517d99f856`, identique avant et après la session.
`mycelia/brain.py` n'a pas été modifié (le receveur est une sous-classe,
`RepairedBrain`, et S18 ne l'a pas modifiée non plus).
