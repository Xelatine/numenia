# RAPPORT S21 — LE PLACEMENT BIOLOGIQUE (la seconde moitié)

**Date** : 27 novembre 2026
**Objet** : écrire la carte vérifiée de S20 (16 357/16 357) dans un receveur à
deux régions, la vérifier par identité fonctionnelle token par token, puis
mesurer le vivant sur ce transcrit (D3 buffer, D4 replay génératif), le match
3×3, le comptoir et le test humain.
**Verdict en une phrase** : **la carte se place (876/876) mais ne se recopie pas
(83,1 % des décisions), et la vie sur le transcrit le réécrit au lieu de le
continuer** — les deux faits sont mesurés, ni l'un ni l'autre n'était acquis.

---

## 0. Ce qui est mesuré, et ce qui ne l'est pas

| | état |
|---|---|
| P1 transcripteur (deux régions, blocs, arêtes) | **fait**, 876 connexions placées |
| P2 refus a priori | **fait**, déficit publié (288 connexions, 32,9 %) |
| P3 certificat par nœud | **fait**, 13 certificats |
| P4 identité fonctionnelle | **fait**, 13 590 / 16 357 en moyenne (83,1 %) |
| V1 D3 buffer épisodique | **fait**, 3 semences |
| V2 D4 replay génératif | **fait**, 3 semences, comparé à D3 |
| V3 ordre D3 puis D4 | **respecté** |
| V4 flux mot par mot, hésitation, retour arrière | **partiel** (chat : p et ms par token, retour arrière ; pas de flux continu) |
| V5 mode honnête régional | **partiel** (couverture lexicale par région, pas de cause probabiliste) |
| M1 match 3×3 | **fait** |
| M2 hypothèse fondatrice | **tranchée : NON** (zone B −1,4 pt) |
| M3 comptoir de transcription | **fait** (§6) |
| M4 test humain | **fait sans capture d'écran** (§7) — c'est un manque, pas un succès |
| 3B | 0 % cartographié (mémoire, inchangé depuis S18) |
| plancher de règle dans le moteur Rust | non porté |
| contrat de tolérance Rust | **toujours non adopté** |

---

## 1. P2 — le refus a priori, avant d'écrire

Le receveur de S18 a **600 arêtes**, dont 12 de tronc commun : **588 libres**.
La carte compte **876 connexions utiles** (préfixes distincts traversés par un
fait mesuré). Une connexion par arête ne tient donc pas :

```
876 connexions utiles | 588 aretes libres -> REFUS : 288 connexions sans arete (32.9 %)
decision : ecriture par BLOCS : 131 aretes portent 876 connexions (6.7 par arete)
```

Le refus est publié, pas contourné en silence : **288 connexions (32,9 %) n'ont
pas d'arête à elles**. La copie littérale est impossible *dans cette anatomie*,
donc la transcription est une **compression en blocs** — et c'est cette
compression, pas la carte, qui décidera du taux d'identité (§4).

---

## 2. P1 — l'écriture, bloc par bloc, région par région

Chaque connexion reçoit un bloc `(région, type de fait, position)` :

| région | règle d'affectation | plafond de densité | densité obtenue |
|---|---|---|---|
| lente | amorce + gabarit (le token prédit n'est pas dans le préfixe) | 10 % | **9,96 %** |
| rapide | copie (le token prédit est déjà dans le préfixe) | 5 % | **5,03 %** |

Treize blocs, treize nœuds (8..15 en lente, 40..44 en rapide), **131 arêtes**
écrites, forces à 1 et usage à 1. Le reste de la colonie (nœuds 2..7, 16..39,
45..63) reste muet : il n'a rien reçu de la carte.

| bloc | nœud | connexions |
|---|---|---|
| rapide/R/milieu | 42 | 359 |
| rapide/C/milieu | 43 | 150 |
| lente/R/milieu | 8 | 109 |
| lente/C/milieu | 10 | 80 |
| rapide/A/milieu | 44 | 44 |
| lente/R/amorce | 15 | 35 |
| les 7 autres | 9, 11..14, 40, 41 | 2 à 16 |

**Ce que la compression coûte est visible dans le tableau** : le bloc rapide
`R/milieu` porte 359 connexions sur un seul nœud. Une arête, treize blocs, une
tête : la fonction du professeur (une table de 16 357 décisions) ne peut pas y
survivre intacte.

---

## 3. P3 — le certificat par nœud

Chaque nœud écrit publie `{nœud, région, blocs, fonction, connexions, familles,
arêtes entrantes, vérifié}` dans `data/lab/s21/transcription_seedN.json`. Extrait
(seed 1) :

```json
{"noeud": 8,  "region": "lente",  "blocs": ["lente/R/milieu"],
 "fonction": {"gabarit": 109}, "connexions": 109, "verifie": true}
{"noeud": 40, "region": "rapide", "blocs": ["rapide/R/milieu"],
 "fonction": {"copie": 359}, "connexions": 359, "verifie": true}
```

`verifie: true` n'est pas une déclaration de confiance : c'est le résultat du
juge de P4, écrit après la mesure, et **un nœud dont le taux est sous 50 % est
marqué déviant** (§4.3).

---

## 4. P4 — le juge : l'identité fonctionnelle, token par token

Le cerveau transcrit est interrogé sur **les 16 357 décisions de la carte**,
c'est-à-dire exactement le chiffre que S20 avait reproduit à 16 357/16 357.

| semence | identiques / 16 357 | taux | région lente | région rapide |
|---|---|---|---|---|
| 1 | 13 703 | **83,77 %** | 85,4 % | 79,7 % |
| 2 | 13 604 | **83,17 %** | 84,8 % | 79,0 % |
| 3 | 13 462 | **82,30 %** | 83,4 % | 79,5 % |
| **total** | **40 769 / 49 071** | **83,08 %** | — | — |

**2 767 décisions de la carte ne sont pas portées** (17 %). Ce n'est pas une
erreur de mesure : le contrôle est le même que celui du cartographe, sur les
mêmes préfixes, avec la même définition de l'accord.

### 4.1 Où la carte se perd

| bloc | taux (seed 1) | n |
|---|---|---|
| lente/A/fin | **20,8 %** | 48 |
| lente/A/milieu | **35,8 %** | 165 |
| lente/T/fin | 52,1 % | 165 |
| rapide/A/milieu | 56,1 % | 157 |
| lente/R/amorce | 99,5 % | 823 |
| rapide/R/milieu | 87,0 % | 4 827 |

La perte est **concentrée sur l'arithmétique** (A : « trois et quatre ? sept »).
Ce n'est pas un hasard : les faits arithmétiques ont la même « forme » de sac de
mots et ne diffèrent que par les deux nombres ; une lecture qui agrège les
membranes ne peut pas la retrouver si les nœuds du bloc sont saturés. Les
amorces (un seul mot de contexte) passent à 99,5 % : c'est exactement ce qu'une
tête linéaire sur 1 024 nombres sait faire.

### 4.2 Le plafond, nommé

La tête du transcrit lit **64 nœuds × 16 dimensions = 1 024 nombres** et les
projette en une seule linéaire (468 952 paramètres au total). Deux préfixes qui
donnent le même sac de mots y donnent le même vecteur : la position, elle, ne
survit que dans l'état des nœuds. Le déficit de 17 % est la mesure de cette
limite, pas un défaut d'optimisation — et il est **plus petit** que ce que le
refus de P2 laissait craindre (32,9 % de connexions sans arête propre).

### 4.3 Le nœud qui dévie : marqué, réécrit, retesté

Le juge marque **un** nœud sous 50 % (nœud 12, bloc `lente/A/milieu`, 35,8 %).
Il est retiré, la tête est résolue à nouveau sans sa contribution, et le cerveau
est retesté :

| semence | avant réécriture | après réécriture | effet |
|---|---|---|---|
| 1 | 13 703 | 13 704 | +1 |
| 2 | 13 604 | 13 577 | −27 |
| 3 | 13 462 | 13 427 | −35 |
| **total** | **40 769** | **40 708** | **−61** |

**La réécriture ne sauve pas le nœud : elle coûte 61 décisions.** Le publier est
la seule option honnête — un certificat qui ne dit que les succès n'est pas un
certificat.

---

## 5. Phase 2 — le vivant sur le transcrit (D3 puis D4)

Protocole : le transcrit de P4 (3 semences), 900 pas, lot 16, lr 2·10⁻³, la
recette de S18 ; une seule variable entre les bras.

| bras | zone A (vus) | zone B (jamais vus) | zone C | écart A−B |
|---|---|---|---|---|
| statique (transcrit de P4, non entraîné) | 66,81 % | 60,50 % | 69,67 % | 6,31 |
| **D3** buffer + rejeu **identique** | **70,88 %** | **62,42 %** | **75,58 %** | 8,46 |
| **D4** buffer + rejeu **varié** | **70,54 %** | **63,58 %** | **74,50 %** | 6,96 |

D3 gagne **+4,1 / +1,9 / +5,9** sur le statique : le critère écrit d'avance
(« B monte sans que A baisse ») est **rempli au niveau de la moyenne**. Mais par
semence, B fait **−2,7 / +3,7 / +4,7** : une semence sur trois baisse.

### 5.1 D4 contre D3 : la différence est la découverte, et elle est mince

| semence | ΔA | ΔB | ΔC |
|---|---|---|---|
| 1 | +2,8 | **+5,8** | +3,0 |
| 2 | −1,1 | +1,2 | −2,5 |
| 3 | −2,7 | **−3,5** | −3,7 |
| **moyenne** | **−0,3** | **+1,2** | **−1,1** |

Le signe de ΔB **change selon la semence** : à trois semences, l'effet du rejeu
varié sur le jamais-vu **n'est pas établi**. Il ne peut donc pas devenir une loi.

### 5.2 Ce qui EST établi : le vivant achète la copie et paie le gabarit

| genre de fait | statique | D3 | D4 |
|---|---|---|---|
| A/copie (réponse dans le contexte) | 78,5 % | **90,3 %** | 87,7 % |
| B/copie | 75,2 % | **87,1 %** | 84,3 % |
| C/copie | 75,6 % | **90,2 %** | 85,7 % |
| A/gabarit | 59,3 % | 58,3 % | 59,5 % |
| **B/gabarit (le jamais-vu de gabarit)** | **51,4 %** | **47,1 %** | **50,7 %** |
| C/gabarit | 64,5 % | 62,8 % | 64,6 % |

Trois faits, tous mesurés, tous dans le même tableau :

1. **Vivre sur le transcrit détruit du gabarit** : B/gabarit 51,4 → 47,1 (D3),
   en échange de +11,8 pts de copies en A. Le cerveau apprend à recopier, pas à
   comprendre — exactement le sens de la critique S15.
2. **Le rejeu varié répare une partie du dégât** : B/gabarit 47,1 → 50,7
   (+3,6), A/gabarit 58,3 → 59,5, au prix de −2,8 pts de copies (87,1 → 84,3).
   C'est le seul signe qui aille dans le sens de « rejouer la règle plutôt que
   l'épisode » — et il est **sous** le statique (50,7 < 51,4).
3. **Aucun des deux bras ne fait mieux que ne pas vivre** sur le gabarit. La
   formulation honnête de la loi candidate n'est pas « le replay varié extrait la
   règle » mais « **le replay varié annule une partie de ce que la vie défait** ».

### 5.3 Le vivant réécrit l'anatomie écrite

Mesuré pendant la session, et c'est une surprise à publier :

| moment | arêtes | zone A |
|---|---|---|
| transcrit de P4 | **143** (12 tronc + 131 écrites) | 66,8 % |
| après **5** pas à lr 2·10⁻³ | **183** | **23,4 %** |
| après 900 pas (D3 ou D4) | **540** (plafond 600) | 70,9 / 70,5 % |

Cinq pas suffisent à faire perdre 43 points et à faire naître 40 arêtes : le
métabolisme (naissances payées par le trafic) traite les arêtes écrites comme un
point de départ qu'il remplace. **La transcription n'est pas un état stable de
la vie ; c'est un instantané.** Pour la conserver, il faudrait une loi de
plasticité qui protège l'écrit (D2, refusé) — c'est-à-dire un problème ouvert,
pas un réglage.

---

## 6. Phase 3 — le match 3×3 et l'hypothèse M2

| cerveau | zone A (vus) | zone B (jamais vus) | zone C |
|---|---|---|---|
| **transcrit** (disposition cérébrale) | 66,8 % | **60,5 %** | 69,7 % |
| **distillé S18** (disposition plate, même savoir) | **68,5 %** | **61,9 %** | **74,9 %** |
| professeur (faits couverts seulement) | 76,0 % (1 338) | 59,1 % (215) | 72,8 % (191) |

Le professeur n'est pas un cerveau : il est mesuré sur les faits qu'il couvre, et
sa couverture est publiée à côté (1 338 des 1 600 faits de A, 215 des 400 de B,
191 des 400 de C). Sa zone B à 59,1 % est un fait à noter : la table couvre une
partie du jamais-vu, parce qu'un préfixe de ligne tenue à part apparaît aussi
dans des lignes vues.

### 6.1 M2, tranchée

**Le même savoir écrit en disposition cérébrale ne généralise pas mieux qu'en
disposition plate : zone B 60,5 % contre 61,9 %, soit −1,4 point.** L'hypothèse
« l'architecture du receveur organise le savoir » est **refusée** sur ce
matériau. Elle n'est pas réfutée pour toujours (le transcrit n'est qu'à 83,1 %
d'identité ; un transcrit exact la testerait mieux), mais elle n'a aujourd'hui
aucun chiffre pour elle.

### 6.2 M3 — le comptoir de transcription

| | valeur |
|---|---|
| paramètres lus | **49 742 / 49 742** (100 %) |
| connexions utiles placées | **876 / 876** |
| arêtes écrites | **131** (densité 9,96 % lente / 5,03 % rapide) |
| nœuds écrits / vérifiés | **13 / 13** |
| décisions reproduites | **13 590 / 16 357** par semence en moyenne (**83,08 %** sur 3 semences) |
| nœuds marqués déviants | 1 (nœud 12), réécrit, retesté, **non sauvé** (−61) |
| faits tenus (zone A+B, statique) | 1 311 / 2 000 |
| paramètres du transcrit | 468 952 |
| faits par million de poids | **2 795** (contre 9 265,6 pour le plat S18) |

Le compteur dit ce qu'il doit dire : **écrire la disposition coûte 3,3× plus de
poids par fait tenu** (la tête de lecture à 1 024 entrées), et rapporte 0,8 point
de moins en zone B. Ce n'est pas une victoire, c'est une mesure.

---

## 7. M4 — le test humain, sans capture d'écran

Le chat du cerveau transcrit est réel (`scripts/lab/s21_chat.py`) ; les sorties
ci-dessous sont des sorties, pas des exemples choisis :

```bash
$ python scripts/lab/s21_chat.py --seed 1 "le chat" --max-new 6 --retour
< jardin. et ? le père. il
   jardin.   p=0.004   158.5 ms
   et        p=0.005    18.7 ms
   ?         p=0.004    27.8 ms
   le        p=0.004    33.0 ms
   père.     p=0.004    36.8 ms
   il        p=0.005    42.1 ms
   hesitation : 6 token(s) sous p=0.25
   retours arriere : 6
```

Ce que ça montre, et ce que ça ne montre pas :

- **la forme est celle du corpus** (« … et ? le père. il ») : le transcrit a bien
  appris des enchaînements ;
- **la confiance est au hasard** : p ≈ 0,004 à 0,007, soit ~1/316, la sortie
  d'une tête non calibrée hors des préfixes de la carte. C'est une mesure, pas
  une impression : 6 tokens sur 6 sont sous 0,25 ;
- **le mode honnête refuse** : `je ne sais pas : xylophone : muet en lente et
  rapide ; dormant : muet en lente et rapide (couverture lexicale régionale :
  106 mots lents, 76 mots rapides)`. Zéro faux positif sur les mots testés, et
  la cause est anatomique (quelle région est muette), pas une excuse ;
- **il n'y a AUCUNE capture d'écran.** Le test humain visuel (M4 tel qu'écrit)
  n'a pas été fait : il faudrait une interface web et des yeux. Le manque est
  publié ici plutôt que compensé par une capture de terminal présentée comme une
  capture d'écran.

---

## 8. Vérifications de la session

| vérification | résultat |
|---|---|
| `py_compile` des quatre scripts | OK (`translateur.py`, `s21_vivant.py`, `s21_match.py`, `s21_chat.py`) |
| `test_chain.py` | **12 / 12 contrats** |
| `md5(data/genome.pt)` | `ffa53e100c1d4f642a0290517d99f856` — intact |
| `mycelia/brain.py` | **non modifié** (le transcrit est une sous-classe) |
| identifiants `mycelia_*` | inchangés |
| `strict=False` | **zéro** dans les scripts de la session |
| témoin B / seed 1 | `data/lab/s18/resultat_seed1.json` |
| mémoire avant chargement | aucun modèle lourd chargé ; 3B non tenté |
| 3 semences | partout : transcription, statique, D3, D4, match |
| reprise | chaque bras reprend par fichier, aucune semence repayée |

---

## 9. Lois candidates

- **« écrire 876 connexions dans 588 arêtes oblige à écrire des blocs, et un
  bloc ne rend pas une connexion »** — 876/876 placées, 13 nœuds, 83,1 % des
  décisions. La perte (17 %) est le prix de la compression, et elle est
  concentrée sur l'arithmétique (20,8 % sur `A/fin`).
- **« la vie sur un cerveau écrit le réécrit »** — 5 pas suffisent à perdre 43
  points et à naître 40 arêtes ; 900 pas portent le transcrit à 540 arêtes. Une
  transcription est un instantané, pas un état stable.
- **« le rejeu varié annule une partie de ce que la vie défait »** — B/gabarit
  51,4 (statique) → 47,1 (rejeu identique) → 50,7 (rejeu varié). La loi
  « le replay qui varie extrait la règle » n'est **pas** établie : le rejeu varié
  ne dépasse pas le statique, il répare.
- **« l'architecture du receveur organise le savoir »** — **refusée** en l'état
  (zone B −1,4 pt contre la disposition plate).

---

## 10. Reproduire

```bash
cd /g/mycelia
export PYTHONIOENCODING=utf-8 CUDA_VISIBLE_DEVICES=""

.venv/Scripts/python.exe scripts/lab/translateur.py capacite
.venv/Scripts/python.exe scripts/lab/translateur.py tout --seed 1     # 2, 3 pour les autres
.venv/Scripts/python.exe scripts/lab/s21_vivant.py --bras statique --seeds 1 2 3
.venv/Scripts/python.exe scripts/lab/s21_vivant.py --bras D3 --seeds 1 2 3
.venv/Scripts/python.exe scripts/lab/s21_vivant.py --bras D4 --seeds 1 2 3
.venv/Scripts/python.exe scripts/lab/s21_match.py
.venv/Scripts/python.exe scripts/lab/s21_chat.py --seed 1 "le chat" --max-new 6 --retour
.venv/Scripts/python.exe scripts/lab/s21_chat.py --seed 1 --honnete "le xylophone dormant"
```

Coût mesuré : transcription ≈ 150 s par semence (16 357 décisions + résolution de
la tête), D3 ≈ 478–582 s par semence, D4 ≈ 441–487 s par semence, statique ≈ 122 s.
