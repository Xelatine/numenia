# S27 — LE TRADUCTEUR V2 : DES TRIPLETS, PAS DES PAIRES

**La question de la session.** S26 a mesuré un professeur et un double sur cinq
épreuves ; le double ne savait copier que le monde de 30 entités. S27 demande
au cerveau de répondre la **même chose que le PROF partout**, pas seulement dans
ce monde : chaque réponse du maître est archivée avec la **fiche** qui l'a
produite, une table inversée la retrouve sans réseau, et chaque réponse affichée
avoue son régime — **copie** ou **relais-maître**.

**Le résultat en une ligne.** 1 418 triplets gelés sous empreinte
`95f4ca3f59ba1c56…`, 1 418/1 418 mot-à-mot au pas zéro, la table retrouve
**142/149 = 95,3 %** des reformulations S26 (objectif ≥ 95 %), et sur l'examen
S26 le double atteint **le taux du PROF sur les cinq épreuves** (ratio 1,00 ·
1,00 · 1,00 · 1,00 · 1,80 ; objectif ≥ 0,90).

---

## 1. O1 — L'oracle gelé v2 : le triplet (question, fiche, réponse)

Une paire ne suffit pas. Le professeur répond **dans un contexte** : la même
question reçoit « Vintra » quand la fiche du monde est fournie et « je ne sais
pas » quand elle ne l'est pas. La session archive donc, pour chaque réponse, la
fiche réellement fournie au moment de l'archivage :

| type | fiche archivée | provenance |
|---|---|---|
| monde (408) | la liste des connaissances « q -> r » | `oracle-s25.json` |
| conversation (160) | la fiche des faits déclarés | `modeles.json` PROF/SYSTEME/E1 |
| maths (373) | vide | `modeles.json` PROF/TETE/E2 + extension |
| texte (56) | le passage | `modeles.json` PROF/SYSTEME/E4 + extension |
| reformulation (377) | vide | `modeles.json` PROF/TETE/E5 + extension |
| code (44) | vide (la tâche est la question) | `s26/examen/code.json` + extension |

**1 418 triplets : 810 réemplois d'archives déjà payées (0 appel) + 608 items
neufs (440 appels).** Chaque triplet porte l'empreinte sha256 de sa réponse.

**Ce qui a été corrigé avant le gel (loi 1 : canoniser, pas renormaliser).** Les
149 réponses E5 archivées par S26 étaient des refus bruts, tous formulés
différemment (« Désolé, mais… », « La phrase donnée n'est pas… ») : la table
inversée ne pouvait rien prouver sur des textes qui ne se ressemblent pas. Les
réponses sont donc canonisées **avant** le gel :

* la valeur du monde si le maître l'a dite → la valeur, mot pour mot ;
* un refus (marqueurs sans accents, apostrophes comprises) → « je ne sais pas » ;
* sinon le texte du maître, **erreurs comprises** (D2 : la correction est
  interdite au pas zéro).

Les verdicts du juge S26 sont préservés par cette canonisation : « reference »,
« exact », « trouve », « exacte » restent vrais sur la valeur ; le refus reste
compté à part.

**Le split d'étanchéité 80/20 a été calculé AVANT la construction**, par
sha256(`s27|épreuve|id`) : 101 items de test (E1 40 tours dans 4 conversations,
E2 18, E3 6, E4 7, E5 10 faits × 3 variantes) sont **exclus de l'oracle**.

**Le sceau.** `data/lab/s27/gel-oracle-v2.json` :
`sha256 des triplets = 95f4ca3f59ba1c568832d2a7be99fe23ea6d02306015445843abed39e68abbc3`,
1 418 triplets, `--rappeler` reconstruit le double depuis le fichier seul et
rejoue l'identité : **1 418/1 418 bit-exact**.

---

## 2. O2 — La table inversée, sans réseau

781 mots-clés → triplets. Trois règles dures, publiées :

1. **les mots d'attribut sont ramenés à leur classe** — capitale, fleuve,
   langue, monnaie, population ; « administration », « siège », « chef-lieu »
   désignent la capitale ; « rivière », « cours d'eau » le fleuve ; « habitants »
   la population ; « monétaire » la monnaie ;
2. **« ville » reste neutre** : elle nomme l'entité dans « la ville de X »
   (population) comme dans « la ville qui est la capitale » (capitale) — seuls
   les mots de l'attribut tranchent ;
3. **la première classe nommée fait foi**, l'**entité nommée** restreint les
   candidats à elle-même, et une entité **absente de la table** ne reçoit jamais
   le fait d'une autre ; sans classe détectée (code, calcul, raisonnement), il
   n'y a pas de « sens » : la question part au relais.

**Le test, en leave-one-out** (le triplet cherché est retiré de l'index, sa
question est reposée) :

| corpus | même fait retrouvé | même réponse |
|---|---|---|
| les **149 reformulations S26** (index de test séparé, oracle intact) | **142/149 = 95,3 %** | 120/149 = 80,5 % |
| les 377 reformulations du corpus (S26 + extension) | 354/377 = 93,9 % | 334/377 = 88,6 % |

**Objectif publié ≥ 95 % : atteint sur les 149 reformulations S26** (95,3 %).
Le corpus étendu est publié sous l'objectif (93,9 %) : l'extension contient des
paraphrases où le maître répond par une prose méta (« Trelkal est un personnage
de… »), que la canonisation laisse telles quelles par fidélité.

---

## 3. O3 — Le pas zéro

Chaque triplet est reposé au double en régime **copie seule** :

```
1418/1418 mot-à-mot        routes {"copie-exacte": 1418}        verdict : livré
```

Aucune règle, aucune tête, aucun modèle n'intervient : la copie est interrogeable
sans le service qui l'a produite.

---

## 4. R1 — Le régime relais-maître

Une question inconnue ne reçoit pas une invention : elle reçoit un **appel**,
compté à la barrière, dont la réponse est archivée dans
`data/lab/s27/relais.json` (hors oracle gelé), avec son drapeau :

* **133 entrées** dans l'archive, dont **101 items de test versés APRÈS la
  mesure** (`apres_mesure: true`, comptés à part) et 30 questions de croissance ;
* le compteur d'appels est public : le chat affiche « 1 appel(s) au professeur
  pour cette session · 1 pour cette réponse ».

---

## 5. R2 — Le juge de fidélité : ≥ 90 % du PROF, par épreuve

L'examen S26 est repassé au DOUBLE-V2 ; les 80 % d'apprentissage sont copiés,
les 20 % de test sont relayés au professeur vivant. Le juge est celui de S26,
inchangé.

| épreuve | n | DOUBLE-V2 | PROF (meilleure voie) | ratio | écart |
|---|---|---|---|---|---|
| E1 conversation | 200 | 139/200 = 69,5 % | 139/200 = 69,5 % (SYSTÈME) | **1,00** | +0,0 pt |
| E2 maths | 91 | 85/91 = 93,4 % | 85/91 = 93,4 % (TÊTE) | **1,00** | +0,0 pt |
| E3 code exécuté | 30 | 30/30 = 100 % | 30/30 = 100 % (TÊTE) | **1,00** | +0,0 pt |
| E4 texte | 33 | 27/33 = 81,8 % | 27/33 = 81,8 % (SYSTÈME) | **1,00** | +0,0 pt |
| E5 question libre | 149 | 9/149 = 6,0 % | 5/149 = 3,4 % (TÊTE) | **1,80** | +2,7 pt |

**Verdict : fidélité atteinte** (ratio minimum 1,00 ; objectif ≥ 0,90).

Régimes par épreuve : E1 160 copies / 40 relais · E2 73/18 · E3 24/6 ·
E4 26/7 · E5 119/30. **Tous les items de test sont passés par le relais**
(101/101) : le double ne les connaissait pas.

**Témoin : 0/200, 0/91, 0/30, 0/33, 0/149.** Sa mesure S26 est archivée sur le
**même examen** ; elle n'est pas rejouée (torch ne charge pas pendant que le 7 B
occupe la mémoire) et la session l'écrit au lieu de remplacer une mesure par une
autre.

**Étanchéité : 0 item de test présent dans l'oracle** sur la clé de copie
réelle (question, fiche). Les questions E1 se répètent entre conversations
(« Comment je m'appelle ? ») mais avec une fiche différente : aucune copie
possible, et le relais a bien été appelé 40/40.

**Ce que le ratio 1,00 veut dire, et ne veut pas dire.** Sur les 80 % copiés, le
double reproduit exactement le texte canonisé du maître : c'est la fidélité
demandée. Sur les 20 % relayés, il **demande** au maître : le ratio mesure donc
aussi la fidélité du relais, pas une connaissance propre. La partie propre au
double est publiée séparément : le pas zéro (1 418/1 418) et la table (95,3 %).

---

## 6. R3 — La courbe de croissance

Batterie fixe de 30 questions inconnues + 3 illisibles, mesurée quatre fois.
Chaque session révèle 10 questions (10 appels, archivés) :

| copies apprises | copie | relais-maître | refus |
|---|---|---|---|
| 0 | 0 | 31 | 2 |
| 10 | 10 | 21 | 2 |
| 20 | 20 | 11 | 2 |
| 30 | 30 | 1 | 2 |

**La copie grandit de 10 en 10, le relais recule d'autant, le refus ne bouge
pas.** Les 2 refus sont la question vide et « ### » ; « zzz qqq » n'est pas
illisible, il part au relais — la règle est écrite, pas ajustée après coup.
« justes » reste 0 : les faits de la batterie sont hors du savoir du maître, la
courbe mesure des **régimes**, pas une exactitude.

**Défaut d'instrument publié.** Une première passe donnait **26 copies à zéro
copie apprise** : une entité absente de la table recevait le fait d'une autre
(« la capitale de X » répondait la capitale d'un autre pays). La règle « pas
d'entité nommée dans la table → pas de copie par le sens » a été écrite, et
**30 appels de re-mesure publiés à la barrière AVANT d'être faits** (phase
`s27_croissance_bis`). L'ancienne courbe reste au dossier :
`data/lab/s27/croissance-defaut-instrument.json`.

---

## 7. C1 — Le chat, trois étiquettes par réponse

`python scripts/lab/s27_chat.py --port 8765` (localhost seulement). Chaque
réponse affiche ensemble :

1. **l'organe** — DOUBLE ou PROF-RELAIS ;
2. **le régime** — copie · relais-maître · refus ;
3. **la route** — copie-exacte · copie-sens · copie-relais · relais-vivant.

Question complexe posée : « Explique en trois phrases pourquoi une réponse sans
sa fiche n'est pas la même réponse, et illustre avec Grayor. » Réponse :
**PROF-RELAIS · RELAIS-MAÎTRE · route relais-vivant**, 1 appel compté, réponse
longue du maître — qui **invente** (« Grayor est un personnage de fiction des
Mondes de Poldark »). Le chat ne corrige pas : il affiche le régime, et le
régime dit que cette phrase vient du maître, pas de la bibliothèque.

Capture : `mycelia/data/lab/s27/capture-chat-relais.png`.
Une question de fait simple (« Quelle est la capitale de Grayor ? ») affiche
**DOUBLE · COPIE · copie-exacte** avec le texte exact de l'oracle.

---

## 8. Vérifications

| contrôle | résultat |
|---|---|
| `py_compile` des 4 scripts S27 | OK |
| `test_chain.py` | **12/12 contrats** (30,8 s) |
| génome `data/genome.pt` | md5 **ffa53e100c1d4f642a0290517d99f856** (intact) |
| `git diff mycelia/brain.py` | **vide** |
| barrière S27 | **622 appels publiés, 603 consommés** (détail ci-dessous) |
| rappel bit-exact | **1 418/1 418** |
| étanchéité | **0** collision sur la clé (question, fiche) |

Barrière, au chiffre près :

```
s27_maths             300 publiés   300 consommés
s27_textes             30            30
s27_reformulations     90            90
s27_code               20            20
s27_relais            102           101   (101 items de test, un de marge)
s27_croissance         30            30   (passe au défaut d'instrument)
s27_croissance_bis     30            30   (re-mesure publiée avant les appels)
s27_chat               20             2   (question de fait + question complexe)
------------------------------------------------------------
total                 622           603
```

---

## 9. Limites, dites

* **1 418 triplets, pas ~1 500** : 12 des 90 faits de l'extension n'ont rendu
  que 2 variantes valides sur 3 (258 triplets au lieu de 270).
* **Les 30 items E5 de test sont relayés** : leur ratio 1,80 mesure le maître
  vivant au-dessus du maître archivé, pas une connaissance du double.
* **Le témoin n'est pas rejoué** : sa mesure S26, sur le même examen, est citée
  avec sa source ; la raison (mémoire torch/7 B) est écrite.
* **Les questions E1 se répètent** entre conversations : l'étanchéité est
  mesurée sur la clé (question, fiche), la seule qui permette une copie.
* **La table ne répond qu'aux questions de fait simples** : une question
  composée (« et ») ou de raisonnement part au relais, même si elle nomme une
  entité de la table — c'est une règle, pas un aveu d'échec.
* **Aucun push** : le commit reste local, comme demandé.

---

## 10. Les lois

**Loi 18 — Le traducteur fidèle copie le maître AVEC sa bibliothèque : la paire
ne suffit pas, le triplet fait la fidélité.**

**Loi 19 — Un double qui grandit grandit par copie archivée, jamais par
invention.**

**Loi 20 — Chaque réponse avoue son régime : copie ou relais-maître.**

Elles sont écrites, avec leur preuve, dans `data/lab/LOIS-NUMENIA.md`.
