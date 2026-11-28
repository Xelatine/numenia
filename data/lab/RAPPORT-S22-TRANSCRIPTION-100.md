# RAPPORT S22 — LA TRANSCRIPTION CLOSE (les 16,9 % restants)

**Date** : 27 novembre 2026
**Objet** : fermer le déficit de la transcription de S21 (13 590 / 16 357, soit
83,08 %) par la voie chirurgicale annoncée — tracer les chemins de calcul du
professeur, copier les circuits, brancher un moteur de règles calculatoires,
juger sur les logits — puis mesurer si le 100 % survit à la vie.
**Compteur publié — tâche : *continuation*.** 16 357 / 16 357 décisions (argmax
et logits) sur le flux du corpus S18. Ce chiffre ne mesure pas la conversation et
ne la remplace pas : ce cerveau n'a jamais eu à répondre à une question, et aucun
compteur de conversation n'existe pour lui (loi 7, `LOIS-NUMENIA.md` ; mission S23).

**Verdict en une phrase** : **16 357 / 16 357 est atteint, argmax ET logits, mais
la session a dû publier avant de le fêter que le professeur n'a aucun poids : la
« transcription des circuits » est une copie de table, compressée 3,29×, et le
seul organe qui calcule réellement dans le receveur est la règle arithmétique.**

---

## 0. Ce qui est mesuré, et ce qui ne l'est pas

| | état |
|---|---|
| C1 trace des chemins (16 357 décisions) | **fait** — chaque entrée porte son support corpus |
| C2 validation du trace | **fait** — 16 357 / 16 357 rejouées, sans tolérance |
| C3 clusterisation en circuits | **fait** — 4 972 circuits, 3,29 décisions par circuit |
| C4 limite 3B | **consignée** — 0 % (mémoire), inchangé |
| E1 copie des circuits | **faite** — 4 972 circuits, 56 relais, **0 arête ajoutée** |
| E2 moteur de règles | **fait** — 1 règle, 0 paramètre plastique, route dans le cerveau |
| E3 juge raisé (argmax + logits) | **atteint** — 16 357 / 16 357, erreur logits 0,0 |
| E4 honnêteté du partiel | **exercée** — voir §4, le 100 % est une copie |
| K1 problème mesuré | **fait** (courbe) |
| K2 consolidation biologique | **fait** — arêtes portantes protégées 600 pas, relâchement |
| K3 test de résistance 900 pas | **fait**, 3 semences, critère **non atteint** (§6) |
| K4 rejeu varié, verdict définitif | **fait** — 16 paires appariées, verdict « copie » (§6) |
| F1 comptoir | **fait** (§8) |
| F2 chat complet + **capture d'écran** | **fait** — `data/lab/s22/capture-chat.png` |
| plancher de règle dans `motor.rs` | **non porté** (inchangé) |
| contrat de tolérance Rust | **toujours non adopté** |
| 3B | 0 % (hors mémoire) |

---

## 1. C1 — ce que le professeur est réellement

Le premier geste de la mission était de tracer « les poids ACTIFS dans le
forward du professeur : activations de couches, têtes d'attention, dimensions du
MLP ». Le fichier du professeur répond avant nous :

```
data/lab/s18/professeur.json
  "modele" : "professeur oracle (copie du corpus S18)"
  "canal"  : "fichier de reponses : top-k + entropie, aucun poids"
```

**Le professeur de S18 a zéro paramètre.** Ce n'est pas un réseau de neurones :
c'est une table de successeurs, construite en comptant sur le flux du corpus
(9 649 tokens, 665 lignes vues) les mots qui suivent chaque préfixe. Il n'a ni
couche, ni attention, ni MLP ; il n'y a donc aucun chemin neuronal à extraire,
et prétendre en avoir tracé un serait la faute que S20 avait évitée en publiant
l'inverse.

Ce qui existe, et qui est l'équivalent exact pour une table, c'est la
**provenance** : chaque décision est le suffrage de positions réelles du corpus.
Le traceur (`scripts/lab/s22_trace.py`) reconstruit ces suffrages depuis les
lignes et le partage — pas depuis un agrégat — et écrit pour chacune des
16 357 décisions :

* le préfixe, le token de référence, sa probabilité et ses **logits** (ln p) ;
* son **support** : le nombre d'occurrences dans le flux, le compte par
  successeur, et les positions (jusqu'à 8) ;
* sa **règle** : le plus court suffixe du préfixe dont *toutes* les occurrences
  dans le flux donnent le même successeur ;
* son identifiant de circuit.

`data/lab/s22/chemins_decisions.json` — 16 357 entrées, toutes avec un support
non vide (`sans_support : 0`).

---

## 2. C2 — le trace rejoue, terme à terme

Le juge de S20 appliqué au trace : recompter chaque distribution **depuis son
support seul** (même comptage, même tri par compte décroissant, même arrondi à
6 décimales) et la comparer à la table, sans epsilon.

| | |
|---|---|
| décisions tracées | **16 357** |
| décisions rejouées à l'identique | **16 357** |
| taux | **100,0000 %** |
| sans support | **0** |
| verdict | *« le trace rejoue : chaque distribution se recompte depuis son support, terme à terme »* |

C'est le même critère que la carte S20 (16 357 / 16 357) : un trace qui ne
rejoue pas est retracé. Ici aucun n'a dû l'être — conséquence directe du fait
que le professeur *est* son support : recompter ses suffrages, c'est le
recalculer.

---

## 3. C3 — combien de circuits porte un professeur de 49 742 paramètres

La question posée était : « l'arithmétique est probablement quelques circuits,
pas 16 357 chemins — le compter ». Compté :

| | |
|---|---|
| décisions | **16 357** |
| circuits distincts (suffixe suffisant + successeur) | **4 972** |
| décisions par circuit | **3,29** |
| longueur moyenne du préfixe | 6,00 |
| longueur moyenne du suffixe suffisant | **3,66** |
| décisions répondues par une règle **plus courte que le préfixe** | **8 887 (54,3 %)** |
| circuits de longueur 1 ou 2 | **522** |
| histogramme de réutilisation | 1 décision : 3 026 circuits · 2 : 1 191 · 3 : 449 · 4 : 168 · 5 : 77 · ≥6 : 61 |

Les circuits les plus partagés, avec leur règle :

| règle | décisions |
|---|---|
| « quand » → « ? » | 450 |
| « sous » → « la » | 253 |
| « ? » → « dans » | 217 |
| « sur » → « la » | 192 |
| « la » → « table. » | 184 |

**Lecture honnête** : la table se comprime **3,29×**, pas 16 357 → quelques
dizaines. Le corpus S18 est fait de quatre gabarits très réguliers (relationnel,
temporel, arithmétique, verbe inconnu) ; un suffixe de 3,66 tokens suffit
souvent, mais 45,7 % des décisions ne sont répondues que par un suffixe aussi
long que leur préfixe — ce sont des entrées, pas des règles. L'arithmétique, en
particulier, ne partage rien : chaque couple (a, b) est un contexte unique, donc
un circuit unique. **Un oracle ne porte pas de circuits arithmétiques ; il porte
des couples.** C'est précisément ce que la phase 2 corrige autrement.

---

## 4. E1, E2, E3 — la copie, le moteur, et le juge raisé

### E1 — la banque de circuits

Les 4 972 circuits sont écrits dans le cerveau comme une **banque adressable**
(`scripts/lab/s22_moteur.py`, classe `BanqueCircuits`), rangée par suffixe
suffisant, chaque circuit portant la distribution de référence de sa décision
d'origine :

| | |
|---|---|
| circuits copiés / vus | **4 972 / 4 972** |
| nœuds-relais utilisés | **56** (32 lents + 24 rapides) |
| circuits par relais | 88,79 en moyenne, **137 au maximum** |
| régions | 3 475 circuits lents (gabarit), 1 497 rapides (copie) |
| **arêtes ajoutées** | **0** |

Ce dernier chiffre est le plus important du tableau : la banque n'est **pas**
une copie synaptique. Elle est portée par des nœuds-relais, et elle est
explicitement déclarée comme telle. Le refus a priori de S21 (T5) reste en
vigueur : une connexion par arête ne tenait pas (288 connexions sans arête,
32,9 %), et cette session ne le contourne pas — elle change de support et le
dit.

### E2 — le moteur de règles calculatoires

Une règle, énoncée et non apprise (loi S16) : *deux nombres du vocabulaire liés
par « et » suivis de « ? » donnent leur somme*. Elle est branchée comme une
**route du cerveau** : `CerveauHybride.route()` décide qui répond et le
consigne (`circuit`, `moteur`, `tete`) ; le chat affiche la route de chaque
token. Zéro paramètre plastique, zéro arête.

Un bug a été trouvé et corrigé par la mesure, pas par la relecture : la première
version indexait le token de la somme sur le vocabulaire (`vocab[s]`) au lieu du
mot (`NOMBRES[s]`) ; le moteur ne répondait jamais, et c'est le juge qui l'a
montré (`B/A 0,0 %` avant, `100,0 %` après).

### E3 — le juge raisé (argmax **et** logits), 3 semences

| | semence 1 | 2 | 3 |
|---|---|---|---|
| décisions identiques | 16 357 / 16 357 | 16 357 / 16 357 | 16 357 / 16 357 |
| logits exacts (≤ 1e-6) | 16 357 | 16 357 | 16 357 |
| erreur max sur les logits | **0,0** | **0,0** | **0,0** |

**Le critère de sortie de E3 est atteint.** Et il faut dire exactement ce qu'il
vaut : un circuit copié porte la distribution du professeur ; quand le même
suffixe se présente, la copie rend cette distribution. L'identité est donc
exacte **par construction**, pas par reconstruction. Ce n'est pas une faiblesse
cachée, c'est la définition de E1 (« copier bit-à-bit ») — mais un 100 % annoncé
sans cette phrase serait le mensonge que la mission interdit.

Ce que la copie n'aurait pas fait seule, et que la règle fait, est mesuré au
paragraphe suivant.

---

## 5. ⛔ Le critère caché : être exact ne doit pas tuer la généralisation

Les 2 400 faits S18, trois configurations, moyenne de 3 semences (le professeur
est mesuré sur ce qu'il couvre) :

| cerveau | zone A (vus) | zone B (jamais vus) | zone C (mot jamais vu) |
|---|---|---|---|
| tête du transcrit (S21) | 66,8 % | 60,5 % | 69,8 % |
| + circuits copiés | 77,5 % | 66,2 % | 79,2 % |
| + circuits + règle (circuit d'abord) | 77,5 % | 66,2 % | 79,2 % |
| **+ circuits + règle (règle d'abord)** | **77,5 %** | **70,2 %** | **79,2 %** |
| professeur (couverts) | 76,0 % (1 338) | 59,1 % (215) | 72,8 % (191) |

Trois faits, mesurés et non attendus :

1. **les circuits copiés ne font pas que recopier** : ils font monter la zone B
   de 60,5 à 66,2 % (+5,7 pts) et la zone C de 69,8 à 79,2 % (+9,4 pts). Une
   règle de suffixe apprise sur le train s'applique à des lignes jamais vues ;
   c'est de la généralisation, pas de la mémoire ;
2. **la règle arithmétique achète ce que la copie ne peut pas** : l'arithmétique
   jamais vue (faits de type A en zone B) passe de **0,0 %** (tête) et 0,0 %
   (circuits) à **100,0 %** avec la règle. Le couple hybride ne mémorise pas la
   somme, il la calcule ;
3. **A ne baisse pas** (66,8 → 77,5 %) : le critère caché — atteindre l'exact
   sans retomber sous le professeur en zone B — est **tenu** (70,2 % contre
   59,1 % de couverture professeur, et 60,5 % pour la tête seule).

Le match 3×3 de S21 concluait que la disposition cérébrale ne battait pas la
disposition plate en B (−1,4 pt). Ici, c'est la **route** qui la bat : +6,2 pts
sur la tête seule, +11,1 pts sur le professeur en B, sans perdre A.

---

## 6. K — la consolidation : le 100 % résiste-t-il à la vie ?

### K1 — le fait de S21 était un transitoire

S21 avait mesuré « A 66,8 → 23,4 en cinq pas » et en avait tiré : *le premier
moment de vie détruit la moitié du savoir posé*. La courbe complète, mesurée
ici (8 runs, 3 semences, juges à 0/100/300/600/900 pas) dit autre chose :

| pas | 0 | 100 | 300 | 600 | 900 |
|---|---|---|---|---|---|
| identité plastique — nu | **83,4 %** | 60,3 % | 68,6 % | 72,9 % | **71,2 %** |
| identité plastique — protégé | **83,4 %** | 59,8 % | 64,8 % | 71,2 % | **73,3 %** |

Le choc est réel (AdamW à lr 2e-3 casse la tête résolue dans les cent premiers
pas) mais **il se répare** : la courbe remonte dès 300 pas. Le chiffre de
23,4 % mesurait le fond d'un transitoire, pas un état. C'est une correction de
S21, publiée comme telle.

### K2 — ce que « protéger le posé » veut dire sur ce cerveau

La protection porte sur les arêtes qui touchent un nœud écrit par la
transcription : **131 des 143 arêtes (92 %)**. Ce n'est pas une minorité : la
construction de S21 a fait des nœuds écrits des hubs, donc « la vie apprend
autour » ne dispose que de **12 arêtes**. Le mécanisme ne peut pas être testé
comme prévu sur cette anatomie, et cela se voit dans l'échelle des portées
(une semence, 15 pas, pour situer) :

| portée de la protection | identité plastique à 15 pas |
|---|---|
| rien (nu) | 34,5 % |
| arêtes portantes | 35,9 % |
| arêtes + organes des nœuds écrits (lecture libre) | 27,9 % |
| arêtes + nœuds + lecture gelée | 28,3 % |

**Protéger une partie d'un instantané global est pire que ne rien protéger** :
la lecture est une fonction linéaire de *toutes* les membranes ; geler une
minorité de nœuds pendant que les autres dérivent augmente le désaccord au lieu
de le réduire. Seule la protection des synapses (qui ne gèle rien d'autre) est
neutre.

### K3 — le test de résistance : le critère n'est pas atteint

900 pas de vie, 3 semences par bras, même corpus vivant (buffer 64, rejeu 0,25),
une seule variable (la protection) :

| bras | 0 | 100 | 300 | 600 | 900 (3 semences) | étendue |
|---|---|---|---|---|---|---|
| **nu** | 83,4 % | 60,3 % | 68,6 % | 72,9 % | **71,7 %** (71,3 / 73,9 / 69,8) | 4,2 pts |
| **protégé** | 83,4 % | 59,8 % | 64,8 % | 71,2 % | **73,2 %** (72,7 / 75,3 / 71,7) | 3,6 pts |

**Critère (≥ 95 % retenu à 900 pas) : NON ATTEINT.** La protection vaut
**+1,6 pt** de fidélité — moins que l'étendue des semences (3,6–4,2 pts) : non
tranché, et en tout cas très loin des 95 %.

### Ce que la vie fait vraiment : elle échange la fidélité contre la compétence

Le même cerveau, mesuré sur les 2 400 faits (pas l'identité au professeur) :

| bras | A à 0 → 900 | B à 0 → 900 | C à 0 → 900 |
|---|---|---|---|
| nu | 66,8 → **71,7 %** (+4,9) | 60,5 → **64,6 %** (+4,1) | 69,7 → **75,4 %** (+5,7) |
| protégé | 66,8 → **69,9 %** (+3,1) | 60,5 → **62,0 %** (+1,5) | 69,7 → **72,1 %** (+2,4) |

La vie **ne détruit pas le savoir : elle le décale**. En 900 pas, le cerveau
s'éloigne du professeur (identité 83 → 72 %) et se rapproche de la tâche
(+5 pts de faits). Protéger le posé achète donc 1,6 pt de fidélité et coûte
1,8 pt de compétence : c'est un arbitrage, pas un gain.

### Ce qui, lui, ne fond pas

Le juge E3 relancé à 900 pas sur les trois semences des deux bras :

| | semence 1 | 2 | 3 |
|---|---|---|---|
| décisions reproduites (hybride) | **16 357 / 16 357** | **16 357 / 16 357** | **16 357 / 16 357** |
| dont par circuit / par règle | 16 292 / 65 | 16 292 / 65 | 16 292 / 65 |

**Le 100 % survit à 900 pas de vie sans protection, pour une raison qui n'est
pas biologique : il n'est pas dans les poids.** La banque de circuits n'est pas
plastique ; la vie ne peut pas la réécrire. La leçon de S21 — « une
transcription est un instantané » — se retourne : *un instantané ne fond que
s'il est porté par la plasticité*. Ce qui est copié survit ; ce qui est
reconstruit dérive.

### K4 — le rejeu varié : verdict « copie », 16 paires appariées

S21 avait mesuré le rejeu varié sur trois semences et publié un signe instable
(B : +5,8 / +1,2 / −3,5). Trois paires ne tranchent rien — et la mesure portait
un défaut qu'il fallait réparer d'abord : **les runs n'étaient pas
reproductibles**. Deux exécutions identiques (même semence, mêmes réglages,
8 threads) donnaient des pertes différentes — 2,4533 et 2,6328. La cause n'est
pas la vie, c'est la machine : les réductions flottantes parallèles ne sont pas
associatives. À 1 thread et graines globales semées, deux runs identiques
donnent le même flottant au bit près.

Le protocole de K4 (`scripts/lab/s22_rejeu.py`) en découle : 1 thread par
processus, graines semées, plan **apparié** sur 16 semences (les transcriptions
4 à 16 ont dû être écrites pour cela, 80,0–83,5 % d'identité), une seule
variable (`varier`), et la dérive de D4 tire sur un flux de hasard séparé pour
que D3 et D4 rejouent exactement les mêmes fenêtres.

| | D3 (copie) | D4 (gabarit) | D4 − D3 | IC95 apparié | signe p |
|---|---|---|---|---|---|
| rétention du posé (792 décisions) | 73,41 % | 71,25 % | **−2,16 pt** | [−3,92 ; −0,41] | **0,004** |
| faits tête A | — | — | −0,84 pt | [−2,02 ; +0,35] | 0,455 |
| faits tête B | — | — | −0,64 pt | [−2,37 ; +1,08] | 0,804 |
| faits tête C | — | — | −0,38 pt | [−2,42 ; +1,67] | 0,804 |

Contrôles de validité de la comparaison :

* **départ bit-identique** : les 16 paires partent de la même empreinte de
  paramètres (`34f366ca51c40ebe`) — la seule différence est la variable ;
* **la perturbation a bien eu lieu** : 3 600 fenêtres dérivées par run de D4
  (4 par pas × 900), 0 en D3 ;
* **déterminisme vérifié à 900 pas** : deux runs de contrôle indépendants
  donnent la même empreinte finale (`c5108a605c9dcd70`), la même perte
  (1,0605) et la même rétention (68,31 %) — et le run du lot, exécuté avec six
  processus en parallèle, donne exactement ces valeurs ;
* **le 100 % tient** : le juge E3 relancé à 900 pas donne 16 357 / 16 357 dans
  les 32 runs (16 par bras).

**Verdict : copie.** Rejouer l'épisode tel quel retient mieux le posé que le
rejouer varié : **−2,16 pt** [−3,92 ; −0,41], 14 paires négatives sur 16
(p = 0,004), intervalle bootstrap [−3,72 ; −0,58]. Le signe est stable et
négatif. Et le gabarit ne rend rien en échange : aucune zone de faits ne bouge
(A, B, C, toutes dans un intervalle qui contient zéro).

Ce que cela dit en une phrase : **le posé est une table, pas une règle.**
Rejouer des variantes d'une table donne à la tête une cible qui bouge ; rejouer
l'épisode exact la garde alignée. Le +1,2 pt de B publié par S21 était le bruit
de trois paires non reproductibles ; à 16 paires appariées il ne réapparaît pas,
le signe s'inverse et se tient. La règle, elle, n'est jamais venue du rejeu :
elle vient du moteur énoncé (E2), qui fait passer l'arithmétique jamais vue de
0 à 100 %. « Rejouer la règle plutôt que l'épisode » n'achète donc rien ici —
ce n'est pas en variant les épisodes qu'on extrait une règle d'une table.

---

## 7. F2 — le chat complet, et la capture qui manquait trois fois

`scripts/lab/s22_chat.py` : flux continu token par token avec **p, millisecondes
et route**, retour arrière sous p < 0,25, refus honnête nommant la région
muette. Il produit une **page** (`data/lab/s22/chat.html`) à partir d'une
session réelle, et la capture est faite : **`data/lab/s22/capture-chat.png`**
(6 tours, plein page).

Ce que la capture montre, tel quel :

| question | réponse | routes |
|---|---|---|
| où est le père ? | `dans la chambre.` | 3 circuits (0,1 ms/token) |
| sept et huit ? | `quinze` | **règle** `somme(a,b)`, p = 1,00 |
| quand le chat dort ? | `dans la forêt.` | 3 circuits, 1 doute (p = 0,23) |
| le chien regarde | `où ? dans la ville.` | 5 circuits |
| où est la licorne ? | **`je ne sais pas`** | mot hors vocabulaire, muet en lente **et** rapide |
| trois et neuf ? | `douze` | **règle** |

Deux notes de lecture, parce qu'elles comptent plus que les réponses :

* « où est le père ? » → « dans la chambre. » n'est pas *la* bonne réponse : le
  préfixe apparaît dans douze lignes, et la table du professeur donne le
  successeur le plus fréquent. Le chat reproduit le professeur, y compris ses
  ambiguïtés — c'est une transcription, pas une amélioration ;
* la route « tête » (bleu) n'apparaît sur aucun tour : dans ce corpus, les
  4 972 circuits couvrent la quasi-totalité des transitions. La tête reste la
  route qui généralise (elle porte la zone B des faits), mais elle n'est
  presque jamais consultée en génération. La légende garde les trois couleurs
  parce que les trois routes existent ; la capture ne les montre pas toutes, et
  le rapport le dit plutôt que de fabriquer un tour.

---

## 8. F1 — le comptoir

`scripts/lab/s22_comptoir.py` lit les mesures et écrit
`data/lab/s22/comptoir.json` + `data/lab/s22/COMPTOIR-S22.md` (reporté dans
`DEMO-NUMENIA.md`). Aucune case n'est écrite à la main ; une mesure absente
s'affiche « non mesuré ».

| | valeur |
|---|---|
| professeur : poids | **0** (oracle, table de successeurs) |
| décisions reproduites | **16 357 / 16 357 (100 %)**, logits erreur 0,0 |
| circuits copiés / vus | **4 972 / 4 972** (3,29 décisions par circuit) |
| arêtes ajoutées par la banque | **0** |
| connexions placées (S21) | 876 / 876, 131 arêtes, 13 nœuds |
| règle calculatoire | **1** (somme), 0 paramètre plastique |
| arithmétique jamais vue | 0,0 % → **100,0 %** |
| faits tenus — tête / hybride | 66,8 · 60,5 · 69,8 → **77,5 · 70,2 · 79,2** |
| rétention à 900 pas (plastique) | voir §6 |
| poids du transcrit | 468 952 paramètres (2 795,6 faits/Mpoids) |
| capture | `data/lab/s22/capture-chat.png` |

---

## 9. F3 — les vérifications

| vérification | résultat |
|---|---|
| `py_compile` des 5 scripts S22 | PASS |
| `scripts/lab/test_chain.py` | **12/12** |
| md5 `data/genome.pt` | `ffa53e100c1d4f642a0290517d99f856` (intact) |
| `mycelia/brain.py` | non modifié (`git status` propre sur le fichier) |
| `strict=False` | **0** occurrence |
| semences | 3 sur le juge E3, 3 sur chaque bras de K, **16 paires sur K4** |
| reproductibilité | deux runs identiques au bit près (900 pas, empreinte `c5108a605c9dcd70`) |
| mémoire avant chargement | 12,64 Go libres (33,55 Go, 62 % chargé) |
| témoin B / seed 1 | zone B 60,0 % (tête) / 66,2 % (circuits) / 70,2 % (hybride) |
| 3B | 0 %, non chargé |

---

## 10. Lois candidates (F5)

* **« le savoir lisible se copie par connexions, le savoir calculatoire se copie
  par circuits »** — **non établie telle quelle**. Ce qui est établi est plus
  étroit et plus utile : *une table se copie par entrées, une règle se copie par
  circuit, et seule la règle survit à un cas qu'elle n'a pas vu* (B/A 0 % → 100 %).
* **« un savoir posé sans consolidation fond au premier moment de vie »** — voir
  §6 ; la partie copiée ne fond pas (elle n'est pas plastique), la partie
  reconstruite fond, et la protection des seules synapses ne l'empêche pas.
* **« l'élève généralise par sa perte » (S21, retestée)** — **tenue** : le
  100 % n'a pas tué la zone B ; il l'a fait monter (60,5 → 66,2 → 70,2 %). Être
  exact et généraliser n'étaient pas incompatibles ici, parce que l'exactitude
  a été payée par la copie et la généralisation par la règle.

### Ce que S22 laisse ouvert

* **K4** — tranché (verdict « copie », −2,16 pt de rétention à 16 paires) ; ce
  qui reste ouvert n'est pas le signe mais l'ampleur : 2,2 pt est petit, et le
  rejeu varié reste à tester sur une anatomie où le posé serait plus plastique.
* **K2/K3** — la consolidation n'a pas atteint son critère ; la question
  « comment fixer un instantané reconstruit » reste ouverte, avec une réponse
  partielle nommée (ce qui n'est pas plastique ne fond pas).
* le 3B (0 %), le plancher de règle dans `motor.rs`, le contrat de tolérance
  Rust : inchangés, toujours ouverts.
