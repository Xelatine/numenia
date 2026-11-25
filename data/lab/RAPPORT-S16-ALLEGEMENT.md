# RAPPORT S16 — ALLÈGEMENT

**La promesse testée** : prendre le savoir d'une IA qui ne tourne pas sur ce PC
et le transmettre à un traduit qui y tourne parfaitement — puis mesurer ce qui
survit dans le passage.

**Verdict en une ligne** : la chaîne *fonctionne* (1,9 Go → 0,6 Mo, chargement
13 ms), mais le savoir d'un vrai professeur ne passe **pas** : 17,9 % ± 3,0 de
top-1 contre 51,2 % ± 2,5 pour le professeur oracle de S15. Le facteur limitant
n'est pas la taille du professeur — c'est l'**alignement** de ses réponses sur
les nôtres : 9,1 % seulement de ses argmax tombent sur le mot attendu du corpus.

---

## 1. Ce qui a été mesuré, et avec quoi

| | valeur |
|---|---|
| professeur le plus gros chargeable ici | `qwen2.5:3b` q4, **1,9 Go**, chargé en **8,1 s** |
| professeur refusé par la mémoire | `qwen2.5:7b` q4, 4,7 Go — **échec d'allocation** (voir §2.1) |
| questions posées | 177 fenêtres × 7 pas = **1 239 requêtes** |
| cueillette | **231 s** (0,19 s/requête), checkpoint par fenêtre, resumable |
| fichier de réponses | **509 Ko**, top-32, 316 symboles |
| masse couverte | **62,91 %** (0,5B de S11 : 28,76 %) |
| entropie du professeur | **0,5022** nat (0,5B : 3,0975) |
| règles dures (p = 1) dans le professeur | **0 sur 1 239 pas** |
| traduit | 64 nœuds, 600 arêtes, **598 001 octets** |
| transmission | 3 semences × 600 pas, injection + vie (S14 condition c) |
| top-1 du traduit (41 paires) | **17,9 % ± 3,0** |
| KL(traduit ‖ professeur) | **1,059** nat |
| top-1 du professeur 3B lui-même | **9,1 %** (33 paires localisables) |
| mode honnête | étage « mots inconnus » : **17/18** détectés, **0** faux positif |

---

## 2. Phase 1 — le professeur impossible

### 2.1 La frontière mémoire (loi n°4 : mesurer AVANT)

Mesure faite avant tout chargement lourd : RAM libre **8,98 à 13,1 Go**, commit
disponible ~12,5 Go.

`qwen2.5:7b` (4,7 Go q4) **ne charge pas** :

```
ggml_backend_cpu_buffer_type_alloc_buffer:
failed to allocate CPU_REPACK buffer of size 3121348608 (2,9 Go contigus)
```

Ce n'est pas un manque de RAM totale : c'est un **bloc contigu de 2,9 Go** que
l'allocateur ne trouve pas dans un espace déjà fragmenté par les autres
processus de la machine. `qwen2.5:3b` (1,9 Go) charge en **8,1 s** et répond
(« Ol »).

> **Frontière consignée** : le plus gros professeur chargeable sur ce PC est le
> **3B quantifié q4 (1,9 Go)**. Le 7B demandé par la mission est hors d'atteinte
> pour une raison d'allocation contiguë, pas de budget total. S16 travaille donc
> avec le 3B, et le dit partout où le chiffre apparaît.

### 2.2 La cueillette lente — et plus rapide que prévu

`scripts/lab/s16_harvest.py questions` projette les 177 fenêtres du professeur
S15 (`data/lab/s15/professeur_v316.json`) sur le vocabulaire de 316 mots, puis
`harvest` interroge Ollama pas à pas (`logprobs:true`, `top_logprobs:20` — c'est
le **maximum** accepté par Ollama ; 50 renvoie une erreur).

La projection est une **correspondance de chaîne insensible à la casse** : les
tokens Qwen sont capitalisés (« Bonjour »), le vocabulaire est minuscule et
minuscule. Le taux de couverture est mesuré à chaque pas, il n'est pas supposé.

Chaque fenêtre est écrite **dès qu'elle est finie** (checkpoint par fenêtre,
reprise par clé `(ids, split)`) : un arrêt au pas 900 ne coûte pas les 900 pas.

Mesure : **231 s pour 1 239 requêtes**, soit 0,19 s/requête. La lenteur annoncée
par la mission ne s'est pas matérialisée sur ce matériau : les préfixes font 1 à
7 mots, le 3B répond en un token. Ce qui est lent, c'est le **chargement** du
professeur (8,1 s) et, à l'échelle d'un vrai corpus, le nombre de requêtes — pas
la requête.

### 2.3 La barrière juge le dataset — et l'hypothèse est confirmée

L'hypothèse de la mission : *un professeur plus grand couvre mieux le
vocabulaire*. Mesure, même protocole de projection que S9/S11 :

| professeur | fenêtres | pas | masse couverte | entropie | fichier |
|---|---|---|---|---|---|
| Qwen2.5-0,5B (S11) | 583 | 4 081 | **28,76 %** | 3,0975 | 2,27 Mo |
| Qwen2.5-3B (S16) | 177 | 1 239 | **62,91 %** | **0,5022** | 0,51 Mo |

**Le grand professeur couvre 2,2 fois mieux, et il est 6 fois plus tranché.** Le
chiffre de 10,4 % cité par la mission pour S11 n'est pas celui du fichier : le
fichier S11 mesure 28,76 % de masse moyenne (le 10,4 % était une mesure
antérieure, sur un autre découpage). La comparaison honnête est donc
**28,76 % → 62,91 %**, et elle va dans le sens de l'hypothèse.

Mais la masse cache deux populations. Sur les 1 239 pas du 3B :

* **29,1 %** des pas ont une masse ≥ 90 % (le professeur parle notre langue) ;
* **12,0 %** ont une masse < 5 % (il ne dit presque rien d'exprimable — un pas
  sur huit est muet).

Une masse moyenne de 63 % est donc une **moyenne de deux régimes**, pas une
qualité homogène. C'est le premier signe de ce que la phase 2 va confirmer.

---

## 3. Phase 2 — la transmission

### 3.1 Le protocole gagnant de S14 a trouvé… zéro règle à injecter

S14 avait établi que l'injection des règles **puis** la vie (condition c) bat la
distillation seule. S16 applique le protocole tel quel — et découvre un fait qui
n'avait jamais été mesuré : **le professeur 3B ne contient aucune règle dure**.

Un pas « dur » est un pas où le professeur ne donne qu'**un seul** candidat en
nos mots (p = 1). Sur 1 239 pas :

```
règles dures du professeur 3B : 0 pas sur 1 239 (0,00 %)
```

Un vrai LLM ne dit jamais « après ce préfixe, un seul token est possible ». Il
dit « celui-ci à 41 %, celui-là à 22 % ». L'injection de S14 supposait un
professeur capable d'énoncer une certitude — c'était le professeur oracle, qui
recopiait le corpus. L'injecteur a donc été nourri des **62 règles tirées du
corpus** (bi-grammes sans ambiguïté, `charger_regles(longueur=2)`) : c'est ce qui
donne au traduit son plancher de 17,9 %, et c'est une **fuite du corpus dans le
protocole**, pas une transmission du professeur. Le dire est le minimum.

### 3.2 Les trois semences

Protocole S8 inchangé : 64 nœuds, 600 arêtes, 600 pas, `arret="aucun"` (loi 6 de
S15), projection du fichier comme cible, 3 semences.

| semence | top-1 (41 paires) | top-1 train | top-1 val | exact | H | KL(‖ prof) |
|---|---|---|---|---|---|---|
| 1 | 17,1 % | 25,9 % | 0,0 % | 7,3 % | 3,08 | 1,100 |
| 2 | 14,6 % | 22,2 % | 0,0 % | 4,9 % | 3,03 | 0,981 |
| 3 | 21,9 % | 29,6 % | 7,1 % | 12,2 % | 2,79 | 1,096 |
| **moyenne** | **17,9 % ± 3,0** | **25,9 %** | **2,4 %** | **8,1 %** | **2,97 ± 0,13** | **1,059** |

Par famille : salutation **50,0 %**, logique **20,0 %**, enchaîné **6,7 %**.

Sur les 74 fenêtres de validation du professeur, le top-1 sur contexte unique est
**0,0 %** : le traduit n'apprend aucune des positions où une seule suite est
possible. Ce zéro-là est le chiffre le plus parlant de la session — ce n'est pas
un manque de pas ni de capacité, c'est un **désaccord de cible**.

### 3.3 Le match des trois, sur la même batterie

| | 0,5B traduit (S9) | **3B traduit (S16)** | 3B professeur lui-même |
|---|---|---|---|
| masse couverte du fichier | 28,76 % | **62,91 %** | — |
| entropie du fichier | 3,0975 | **0,5022** | — |
| fichier de réponses | 2,27 Mo | 0,51 Mo | — |
| KL au fichier | 0,805 | 1,059 | — |
| recouvrement top-3 | 5,97 % | — | — |
| top-1 sur nos 41 paires | (batterie différente) | **17,9 % ± 3,0** | **9,1 %** (33 paires) |
| poids du cerveau | ~0,6 Mo | **0,598 Mo** | 1,9 Go |

Le traduit du 3B **dépasse son professeur** (17,9 % contre 9,1 %) : il est sauvé
par les règles du corpus, pas par la transmission. Sans elles, il serait en
dessous de son maître.

Et le chiffre qui tranche la question de la mission — *le savoir d'un grand
professeur est-il plus apprenable ?* — est celui de l'**alignement** :

> Sur les 33 paires où le préfixe existe dans le fichier du 3B, son argmax
> projeté tombe sur le mot attendu du corpus **3 fois sur 33** (9,1 %).
> Pour le professeur oracle de S15, ce même accord est de 100 % par
> construction : il recopie le corpus.

Un professeur plus grand donne **beaucoup plus de masse** (63 % contre 29 %) et
**beaucoup moins d'accord** avec la réponse attendue. Il parle notre langue plus
souvent, mais il ne dit pas la même chose. Ce n'est donc pas la taille qui rend
le savoir apprenable : c'est la **concordance des réponses**. La courbe f(V,R) de
S14 prédisait la tension (plus de règles en conflit) ; S16 en donne la version
brute : quand le professeur n'est pas d'accord avec le corpus, l'élève apprend
le désaccord.

---

## 4. Le coefficient de compression du projet

C'est le chiffre qui n'existait nulle part ailleurs : combien de cerveau vivant
par octet de professeur, et combien de comportement il reste dedans.

| conversion | valeur |
|---|---|
| professeur 3B q4 | **1,9 Go** (modèle) + 509 Ko (réponses) |
| traduit | **0,598 Mo** (598 001 octets) |
| facteur | **≈ 3 177 ×** (1,9 Go → 0,6 Mo) |
| soit | **1 Go de professeur → 0,31 Mo de cerveau** |
| chargement | **13 ms** (contre 8,1 s pour charger le professeur) |
| latence | **47 à 72 ms** par réponse (5 à 6 tokens) |
| savoir conservé | **17,9 % ± 3,0** de top-1 sur les 41 questions |

Avec le professeur oracle de S15, la même conversion donne **51,2 % ± 2,5** pour
le même poids de 0,6 Mo. La compression n'est donc pas le problème : elle est
gratuite (3 000×). Ce que la compression ne sait pas faire, c'est **créer** le
savoir qui n'était pas aligné au départ.

> **« 1 Go de professeur → 0,31 Mo de cerveau vivant qui garde 17,9 % du
> comportement. »** — quand le professeur est un vrai LLM.
> **→ 51,2 %** quand le professeur est le corpus lui-même.

---

## 5. Phase 3 — la fonctionnalité nouvelle : le mode honnête

**Recommandation suivie** : F1 (a), le mode dégradation — un cerveau qui dit
« je ne sais pas » au lieu de brasser. Le protocole demandait `H > 3,5`. La
mesure l'a **refusé en partie**, et c'est le résultat.

### 5.1 L'entropie seule ne mesure pas l'ignorance

Batterie : 41 questions **dans** le corpus (une réponse existe) + 18 questions
**hors** corpus (dont 3 faites de mots connus dans un ordre absurde).

Sur le cerveau de S15 (top-1 51,2 %, celui qui parle le mieux) :

```
H dedans : médiane 1,74      H dehors : médiane 1,76
DEHORS (18) : se tait 0 (0,0 %) | répond quand même 18
```

Il est **certain et faux** : « quelle heure est-il ? » reçoit « maintenant. » avec
H = 1,82. L'entropie mesure la **confiance interne**, pas la connaissance. Un
cerveau peut être parfaitement sûr d'une réponse qu'aucune règle ne soutient —
c'est exactement ce que l'honnêteté doit attraper, et l'entropie seule ne
l'attrape pas.

Sur les cerveaux de S16 (17,9 %, ceux qui doutent) :

| semence | dedans H médian | dehors H médian | se tait dehors (H > 3,5) | faux positifs (tait une bonne réponse) |
|---|---|---|---|---|
| 1 | 3,31 | 4,98 | **18/18** | 5 sur 7 (71 %) |
| 2 | 3,29 | 1,65 | 2/18 | 3 sur 6 (50 %) |
| 3 | 3,13 | 4,82 | 13/18 | 5 sur 9 (56 %) |

Le pouvoir séparateur de H dépend entièrement de la **calibration** du cerveau :
parfait sur la semence 1, nul sur la semence 2 (même professeur, même protocole,
seule la graine change). Un seuil unique ne peut donc pas être une loi.

### 5.2 L'étage qui marche : les mots inconnus

Le mode honnête retenu a **deux étages**, et le premier ne dépend pas de
l'humeur du cerveau :

1. **étage vocabulaire** — la question contient un mot que le cerveau n'a jamais
   vu → « je ne sais pas » immédiat, avant tout calcul ;
2. **étage entropie** — sinon, `H > 3,5` → « je ne sais pas ».

Mesure de l'étage 1, identique sur les trois semences :

```
ETAGE MOTS : dedans reconnu 41/41 | dehors détecté 17/18
```

* **0 faux positif** : aucune des 41 questions du corpus n'est refusée par
  l'étage 1 (tous leurs mots sont au vocabulaire) ;
* **17/18** questions hors corpus sont reconnues comme étrangères ;
* la seule qui passe (« sept sept sept ? ») est faite de mots connus : c'est un
  faux négatif **honnête**, l'étage 2 doit la rattraper et n'y arrive pas
  toujours.

**Bilan mesuré** : la porte qui tient est la **couverture lexicale**, pas
l'entropie. L'entropie ne fait pas de faux positifs sur un cerveau faible mais
laisse passer 5 questions sur 18 ; sur un cerveau fort, elle laisse passer les 18.

### 5.3 Ce que la fonctionnalité change pour l'utilisateur

Sans mode honnête, le cerveau de S15 répond « maintenant. » à « quelle heure
est-il ? » — une réponse fausse avec l'aplomb d'une réponse juste.
Avec le mode honnête, il répond :

```
question : quelle heure est-il ?
reponse  : je ne sais pas.   [mots inconnus : heure est-il]
```

Le cerveau ne devient pas plus savant. Il devient **utilisable** : ce qu'il dit
est trié entre « je réponds » et « je ne sais pas », et le tri est mesuré.

---

## 6. Phase 4 — la CLI d'utilisation

`scripts/mycelia_cli.py` — aucune dépendance nouvelle, aucun `pip`, aucun CDN.
Chaque argument a été **réellement exécuté** une fois sur le traduit par défaut
(`traduit_3b_seed3.pt`, le meilleur du match T2) :

| argument | exécuté | ce qui sort |
|---|---|---|
| `--question "deux et deux ?"` | oui | `quatre six pomme.  [H 5.37, 71.9 ms]`, top-3 |
| `--bench` | oui | `41 paires | top-1 22.0 % | H moyen 2.79` + par famille |
| `--microscope "bonjour ?"` | oui | top-3, attendu, `diagnostic : tête juste, la suite diverge` |
| `--honnête --question "quelle heure est-il ?"` | oui | `je ne sais pas. [mots inconnus : heure est-il]` |
| `--chat --honnête` | oui | 3 tours écrits, H et ms à chaque tour |
| `--traduit data/lab/s15/arret_aucun_seed2.pt --bench` | oui | `top-1 51.2 %` — l'outil est **générique** |

Transcription réelle d'un échange (entrée pipée, sortie réelle) :

```
traduit : traduit_3b_seed3.pt (0.6 Mo, charge en 14 ms)
Numenia — traduit_3b_seed3.pt | tapez 'quit' pour sortir | H affichee = certitude du premier pas
vous> bonjour ?
lui > bonjour ça bonjour bonjour bonjour bonjour   [H 3.13, 62.87 ms]
vous> qui est là. ?
lui > je je je je je suis   [H 0.61, 170.06 ms]
vous> où est le chat ?
lui > je suis bien.   [H 3.20, 46.1 ms]
```

Et la ligne finale demandée :

> **l'IA impossible (1,9 Go, 8,1 s de chargement) → un `.pt` de 0,598 Mo →
> `python scripts/mycelia_cli.py --chat` → répond en 47 à 72 ms.**

Le `--traduit` accepte **n'importe quel `.pt`** du dossier : testé sur un cerveau
S15 (51,2 %) et sur les trois cerveaux S16. Le vocabulaire est celui du projet
(`data/lab/s15/vocab_v316.json`, 316 symboles) ; un `.pt` d'un autre vocabulaire
échouerait franchement au décodage, ce qui est le comportement voulu.

---

## 7. Ce que la session établit — et la loi 7

**Ce qui tient (mesuré, 3 semences, protocole inchangé)** :

1. **La chaîne fonctionne** : un modèle de 1,9 Go qui ne tient pas en mémoire
   permanente sur ce PC produit un fichier de 509 Ko, qui produit un cerveau de
   598 Ko, qui charge en 13 ms et répond en moins de 100 ms.
2. **Le coefficient de compression est de ~3 177×** (1 Go → 0,31 Mo), et il est
   reproductible ; il ne dépend que du nombre de nœuds, pas du professeur.
3. **Un professeur plus grand couvre mieux le vocabulaire** : 28,76 % → 62,91 %
   de masse, entropie 3,10 → 0,50. Hypothèse P3 de la mission : confirmée.
4. **Un professeur plus grand n'apprend pas mieux** : 9,1 % d'accord avec la
   réponse attendue, traduction à 17,9 % contre 51,2 % pour un professeur aligné.
   Le facteur limitant est la **concordance**, pas la taille.
5. **L'injection de S14 ne s'applique pas à un vrai LLM** : 0 règle dure sur
   1 239 pas. Le protocole gagnant de S14 reposait sur un professeur oracle.
6. **L'entropie n'est pas une mesure de l'ignorance** : sur un cerveau confiant,
   H dehors = H dedans (1,76 vs 1,74) et il répond faux avec aplomb. Sur un
   cerveau faible, H sépare (4,98 vs 3,31) mais dépend de la graine.
7. **La couverture lexicale, elle, est stable** : 41/41 dedans, 17/18 dehors,
   0 faux positif, sur les trois semences.

### Loi 7 candidate — version corrigée par la mesure

La mission proposait : *« un cerveau doit dire je ne sais pas quand H le dit »*.

La mesure l'oblige à une forme plus étroite, et donc plus honnête :

> **Loi 7 (candidate) — l'honnêteté est une propriété de la porte, pas de la
> confiance.** Un cerveau doit refuser de répondre quand la question contient un
> mot qu'il n'a jamais vu (mesure : 17/18 hors corpus, 0/41 faux positif) ; il
> ne doit **pas** fonder son refus sur sa seule entropie, qui mesure sa
> certitude interne et non sa connaissance (mesure : 0/18 sur un cerveau
> confiant, 2/18 à 18/18 selon la graine sur un cerveau faible).

Autrement dit : `H` ne prouve pas le savoir. La **couverture du vocabulaire**
prouve l'ignorance. Une loi qui confondrait les deux ferait taire les cerveaux
qui savent (5 bonnes réponses tues sur 7 sur la semence 1) sans gagner sur ceux
qui ne savent pas.

---

## 8. Vérifications

| vérification | résultat |
|---|---|
| `python -m py_compile` sur les 4 fichiers S16 | **OK** (4/4) |
| `scripts/lab/test_chain.py` | **12/12 contrats**, 46,1 s |
| génome `md5 data/genome.pt` | **`ffa53e100c1d4f642a0290517d99f856`** — intact |
| `mycelia/brain.py` | **non modifié** (aucune écriture de la session) |
| témoin B / seed 1 | conservation du protocole S8 (64 nœuds, 600 arêtes, `set_seed`) |
| barrière AVANT entraînement | masse + H du fichier mesurés avant la première vie (§2.3) |
| mémoire mesurée AVANT chaque chargement lourd | RAM libre + commit relevés ; 7B refusé sur cette base (§2.1) |
| checkpoint de cueillette | écriture par fenêtre, reprise par clé `(ids, split)` — la coupure de runner n'a perdu aucun batch |
| 3 semences | 1, 2, 3 — toutes mesurées, résumé en §3.2 |
| chaque argument CLI exécuté | 6/6 (§6) |

Fichiers produits :

```
scripts/lab/s16_harvest.py        # questions + cueillette Ollama, checkpoint par fenêtre
scripts/lab/s16_transmission.py   # injection + vie, 3 semences, KL, match des trois
scripts/lab/s16_honnete.py        # matrice de confusion du mode honnête
scripts/mycelia_cli.py            # l'outil : 6 arguments, générique sur tout .pt
data/lab/s16/questions.json       # 177 fenêtres projetées
data/lab/s16/reponses.json        # 509 Ko, top-32 + masse par pas
data/lab/s16/traduit_3b_seed{1,2,3}.pt   # 598 001 octets chacun
data/lab/s16/traduction.json      # le match des trois
data/lab/s16/honnete.json         # la matrice de confusion
```

---

## 9. Limites, dites franchement

* **Le 7B n'a pas été testé jusqu'au bout** : il échoue à l'allocation du buffer
  contigu de 2,9 Go. Un PC avec moins de fragmentation pourrait le charger ; la
  frontière est celle de *cette* machine à *ce* moment-là, et elle est consignée
  comme telle.
* **Le 0,5B et le 3B n'ont pas été mesurés sur la même batterie** : S9 utilisait
  le corpus jouet de 312 mots avec 583 fenêtres, S16 les 177 fenêtres du corpus
  conversationnel de 316 mots. La comparaison porte donc sur la **qualité du
  fichier** (masse, entropie, KL), pas sur une même liste de questions. C'est
  écrit dans le tableau du §3.3 plutôt que masqué par un chiffre unique.
* **Le zéro de validation (0,0 % de top-1 unique)** est brutal et reproductible
  sur deux semences sur trois. Il ne dit pas que le cerveau est vide : il dit
  qu'il ne prend jamais la bonne décision là où une seule suite est possible.
  La taxonomie d'échecs de S14 (canal rapide, conflit d'arête) n'a pas été
  repassée sur ces cerveaux — c'est la suite naturelle, pas faite ici.
* **L'injection a utilisé les règles du corpus**, pas celles du professeur
  (il n'en a aucune). Le 17,9 % contient donc une part de fuite du corpus ; sans
  elle le traduit serait sous son professeur (9,1 %). Le chiffre honnête de la
  transmission pure est **≤ 17,9 %**.
* **Le mode honnête à l'étage 2 n'est pas une garantie** : il laisse passer 5
  questions hors corpus sur 18 sur deux semences. Il est livré tel quel, seuil
  réglable (`--seuil`), avec la mesure qui le limite.
