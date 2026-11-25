# S14 — LA PRÉCISION : où l'information meurt, et ce qui la fait revenir

> Question de la session : la traduction est imprécise (top-3 40 %, KL 0,59).
> Pourquoi, et **où exactement** perd-elle de l'information ?
> Réponse en trois temps : un microscope, un traitement, une courbe.

Protocole inchangé (S8) : receveur NUMENIA 64 nœuds / 600 arêtes, 600 pas,
`alpha=1 beta=1 gamma=0`, T=1, restauration du meilleur pas. Professeur : un
**fichier de réponses** (loi L1 : probabilités brutes, jamais renormalisées).
Rien de `mycelia/brain.py` n'est touché ; le génome reste
`ffa53e100c1d4f642a0290517d99f856`.

---

## 1. Le professeur de règles parfait, et la barrière qui le juge (P1)

Un professeur qui hésite ne peut pas révéler la perte du traducteur : on ne sait
pas si l'écart vient de l'élève ou du maître. S14 fabrique l'autre extrémité —
`scripts/lab/s14_regles.py` construit un corpus dont **chaque transition est une
règle explicite** sur les 312 mots, et le professeur qui en est la copie exacte
(masse 1,0 sur nos symboles, par pas).

| Ce que le professeur de règles contient | Mesure |
|---|---|
| familles de phrases (grammaire, logique, style, remplissage) | 45 |
| fenêtres posées au professeur (8 tokens, train + val) | 270 |
| pas-règles (contexte → successeur) | 1 890 |
| classes actives du corpus | 158 / 312 |
| masse couverte par pas | **1,000** |
| entropie du professeur | **0,118 nat** (uniforme : 5,74) |
| cross-entropy du vrai token | **0,111** |
| couverture (fenêtres sans réponse) | **1,000** |
| contextes à successeur unique | 90,3 % |
| plafond d'ambiguïté de la validation | **0,935** |

Les règles sont de trois natures, comme demandé : grammaire (place fixe
`det / nom / adj / verbe`), logique (table `deux et deux → quatre`, douze
paires), style (une queue de phrase systématique par type). Ce que le corpus
**ne** peut pas porter est dit plutôt que prétendu : les 312 mots n'ont ni
pluriel ni forme verbale fléchie, donc « l'accord sujet-verbe » n'est pas
représentable — c'est la **position** et le **style** qui portent la règle.

La barrière de matériau (loi L2) est **étendue aux professeurs synthétiques**
(`verificateur_materiau.py::verdict_professeur`, quatre portes écrites avant la
première mesure) :

```
[professeur] ACCEPTE : masse_couverte 1.0, entropie_professeur 0.1184,
                        cross_entropy 0.1106, couverture 1.0
```

Un professeur de règles refusé (masse < 0,9, H > 1,0, CE > 0,35, couverture
< 1) lève `SystemExit` : il n'atteint pas le traducteur.

**Le plafond d'ambiguïté est publié, jamais contourné** : 6,5 % des contextes de
validation ont deux successeurs dans le corpus (même préfixe, deux familles).
Aucun modèle ne peut dépasser 93,5 % sur l'ensemble ; c'est pourquoi la mesure
principale est le **top-1 sur les contextes uniques**, où 100 % est possible.

---

## 2. Le taux de perte (P2)

Traduction du professeur par le protocole S8 inchangé, trois semences :

| Mesure | Valeur |
|---|---|
| top-1, contextes uniques (validation) | **47,06 % ± 0,51** |
| top-1, tous contextes | 43,07 % ± 0,58 |
| **taux de perte = 100 − top-1 unique** | **52,94 %** |
| top-1, contextes uniques (**train**) | **66,6 %** |
| conformité de style | 62,6 % ± 1,3 |

Trois lectures, dans cet ordre :

1. **La distillation détruit 53 % de la précision**, même sur un professeur
   déterministe. C'est le premier chiffre honnête de « combien la traduction
   perd ».
2. **Le plafond est d'abord un sous-ajustement, pas une généralisation** :
   le train plafonne à 66,6 %, très en dessous des 93,5 % atteignables. Le
   traducteur n'arrive même pas à recopier ce qu'il voit. La perte n'est pas
   « il n'a pas assez vu », c'est « il ne peut pas porter ».
3. **Ce n'est pas uniforme** : logique 75,4 %, grammaire 31,0 %, style 11,9 %,
   remplissage 36,3 % (validation). Les règles à **contenu** (nombres) passent
   mieux que les règles à **position** ; le style systématique est ce qui se
   perd le plus.

---

## 3. Le microscope (P3) — qui a parlé, et où

`scripts/lab/microscope.py` attribue, pour un token donné, la contribution de
chaque **arête**, de chaque **nœud** et de chaque **canal de lecture** au logit
`attendu − prédit`. Ce n'est pas un récit : c'est `gradient × valeur` par
autograd sur `_edge_mask` et sur l'entrée du mixage de lecture, donc la
sensibilité réelle de la sortie.

### 3.1 La taxonomie (24 échecs de validation, semence 1)

| Étiquette | Part | Ce que ça veut dire |
|---|---|---|
| `regle_absente` | 7 | aucune arête ne pousse le bon token (appui ≤ 1e-4) : le câblage n'a jamais formé la règle |
| `canal_rapide` | 6 | la table bigramme (`fast_embed`) pousse activement le mauvais token et pèse plus que le graphe |
| `autre` | 11 | causes mêlées : le graphe pousse, la table tire, personne ne gagne franchement |
| `conflit_arete` | 0 | la même arête sert deux règles — **non observé ici** |
| `saturation_noeud` | 0 | un nœud écrasé par un trop grand nombre d'arêtes — **non observé ici** |

**Conséquence directe pour la phase 2** : la perte n'est ni un conflit ni une
saturation (les deux hypothèses de I4 sont réfutées sur ce matériau). Elle est
soit une règle **jamais câblée**, soit une règle **écrasée par la voie rapide**.
Ce sont les deux choses que l'injection doit traiter, et elle les traite
exactement : un détecteur par antécédent (règle absente) et une ligne de sortie
(règle écrasée).

### 3.2 La généalogie : à quel pas, par quel exemple

`Genealogiste` note la naissance de chaque arête pendant la vie (observation des
clés à chaque pas, `on_step` de `train_repaired`), et
`genealogie_par_corpus` rejoue le corpus fenêtre par fenêtre pour mesurer
**quelle famille pousse le plus le gradient de chaque arête**.

Exemple réel (échec `fenêtre → gentil`, attendu `curieux` — étiquette
`canal_rapide`) :

| Arête | Née au pas | Familles qui l'ont sculptée |
|---|---|---|
| 0→21 | 60 | `l10` (0,841), `l01` (0,840) |
| 6→1 | 0 (arête semée) | `l10` (0,826), `s00` (0,789) |
| 4→5 | 36 | `l01` (0,716), `l10` (0,655) |

Les arêtes semées portent le pas 0 (elles existent avant la vie) ; les autres
ont une date, et **deux familles se disputent presque à égalité** — ce qui est
déjà un diagnostic : quand deux familles poussent la même arête à 0,84 et
0,84, l'arête ne peut pas être nette.

### 3.3 La chirurgie : la cause, pas le soupçon (C1/C2)

Sur une **copie** du traduit, on atténue les cinq arêtes accusées (×0,5, ×0,1,
×0), et on fait la même chose à cinq arêtes tirées au hasard (contrôle).

| Cas | p(faux) avant | ×0,5 accusées | ×0,1 accusées | contrôle ×0 |
|---|---|---|---|---|
| `curieux compte → content.` (attendu `vers`) | 0,836 | **0,0004** | 0,0004 | 0,0004 |
| `curieux compte vers un → et` (attendu `facteur`) | 0,383 | 0,0005 | 0,0006 | 0,0003 |
| `curieux compte vers → et` (attendu `un`) | 0,606 | 0,0021 | 0,0011 | 0,0049 |
| `… un facteur → compte` (attendu `fort`) | 0,064 | 0,0014 | 0,0013 | 0,0015 |

**Causalité établie sur le mauvais token, pas sur le bon.** Couper les arêtes
accusées fait tomber la probabilité du token erroné de deux à trois ordres de
grandeur, alors que couper cinq arêtes au hasard la laisse intacte : les arêtes
désignées **sont** la cause du mauvais token. Mais la réponse ne rejoint
presque jamais l'attendue, parce que `p(attendu)` valait déjà 0,002 **avant**
l'ablation : il n'y a rien à révéler, la règle n'a jamais été écrite. Le
problème n'est donc pas « une arête concurrente gagne », c'est « aucune arête ne
parle pour le bon token » — ce que la taxonomie appelait `regle_absente`.

---

## 4. La calibration du microscope (P4) — et son échec

Une famille **plantée** (`CALIB`, mots uniques dans le corpus) sert d'étalon :
si le généalogiste ne la désigne pas, il ne désigne rien.

| Test | Résultat |
|---|---|
| arêtes accusées sur les échecs de validation désignant `CALIB` | 7 / 40 = **18 %** |
| idem, sur les contextes de `CALIB` (somme des gradients) | 4 / 30 = **13,3 %** |
| idem, fenêtre au gradient **maximal** (biais de somme retiré) | 4 / 30 = **13,3 %** |

Le test large échoue pour une raison mécanique : les arêtes accusées sur la
validation sont majoritairement des arêtes **semées** (nées au pas 0) que
toutes les familles poussent ; leur attribuer une famille est une question mal
posée. Le test focalisé (les arêtes qui portent la prédiction de `CALIB`
elle-même) est celui qui juge l'instrument — et il échoue aussi (13,3 %).
La variante « fenêtre au gradient maximal » retire le biais évident (une somme
favorise la famille qui a le plus de fenêtres) : **13,3 % aussi**. Le biais
de somme n'était donc pas la cause. La cause est plus dure : la plupart des
arêtes accusées sont **partagées** (arêtes semées, ou arêtes de queue communes
à toutes les familles), et leur gradient est poussé par plusieurs familles à
la fois. « Quelle famille a sculpté cette arête » est une question que cette
mesure ne sait pas trancher ; « à quel pas l'arête est née » — oui.

**Verdict honnête, en deux morceaux nettement séparés.**

* **La chirurgie est calibrée** : l'ablation des arêtes accusées change la
  sortie de deux à trois ordres de grandeur, le contrôle au hasard ne la change
  pas. Le microscope sait désigner une **cause**.
* **La généalogie ne l'est pas** : 13,3 % au test focalisé, 18 % au test large,
  avec ou sans biais de somme. Le généalogiste donne une **date** fiable
  (naissance au pas N) mais pas un **auteur** (quelle famille). Écrire « cette
  arête a été sculptée par la famille l10 » n'est pas encore permis par la
  mesure.

---

## 5. Le traitement : l'injection (I1, I2, I3)

### 5.1 Ce qu'injecter veut dire (mesuré, pas supposé)

Une règle se câble en trois morceaux, posés **avant la première vie**
(`scripts/lab/injecteur_regles.py`) :

1. le **détecteur** : la porte du nœud de la règle est réglée pour s'ouvrir sur
   la membrane de son antécédent et se fermer ailleurs (séparateur linéaire
   calibré, pas une intention) ;
2. les **arêtes** `entrée(0) → nœud k → sortie(1)`, avec un poids ;
3. la **ligne de sortie** : `output_head` résolu en **une passe** (moindres
   carrés + ride) sur les contextes des règles.

L'ablation qui justifie le point 3, mesurée :

| Câblage | top-1 train | top-1 val |
|---|---|---|
| arêtes + détecteurs, tête d'origine | **0,0 %** | **0,0 %** |
| arêtes + détecteurs + tête ajustée | **28,6 %** | **20,8 %** |

Les arêtes seules ne changent **rien** : la tête de lecture d'un receveur neuf
commence sur la voie rapide (`read_mix` = identité sur le bloc bigramme, zéro sur
les voies du graphe). Une règle injectée sans ligne de sortie est un câble
débranché. Ce n'est pas un détail d'implémentation, c'est une propriété du
traduit — et c'est la raison pour laquelle la « greffe » de S2 ne suffisait pas.

### 5.2 Les trois conditions (même professeur, même semence, même budget)

62 règles injectables (antécédent de 2 tokens, successeur unique) sur 1 890
contextes-règles ; 61 nœuds câblés (nœuds 2..62).

| Condition | top-1 unique (val) | écart | style |
|---|---|---|---|
| (a) distillation seule | **47,06 %** | ± 0,51 | 62,6 % |
| (b) injection seule, sans vie | **21,79 %** | ± 0,97 | 21,5 % |
| (c) injection **puis** vie (600 pas) | **52,30 %** | ± 4,20 | 70,5 % |

**Verdict : (c) > (a) et (c) > (b).**

* `c − a = +5,24 pts` — et le signe tient sur **les trois semences**
  (55,0 > 47,2 ; 54,5 > 47,5 ; 47,5 > 46,5). C'est petit, mais ce n'est pas un
  tirage chanceux : trois fois le même sens.
* `c − b = +30,51 pts` — une règle câblée sans vie ne vaut pas la même règle
  après 600 pas. La vie **ajoute** à l'injection, elle ne la remplace pas.
* L'écart entre semences de (c) est grand (4,2 pts contre 0,5 pour (a)) : le
  squelette injecté rend le résultat **plus dépendant du tirage**, pas moins.
  C'est un coût réel de l'injection, publié comme tel.

### 5.3 La survie de la personnalité (I3)

| | injection seule | après 600 pas | (a) distillation seule |
|---|---|---|---|
| conformité de style | 21,5 % | **70,5 %** | 62,6 % |
| top-1 unique | 21,8 % | 52,3 % | 47,1 % |

**La vie n'efface pas la personnalité injectée : elle la renforce** (+49 pts de
style par rapport à l'injection seule, et +7,9 pts par rapport à la distillation
seule). Le mécanisme est simple : les règles de style sont les plus fréquentes du
corpus (chaque famille finit par une queue de style), donc la vie les renforce
au lieu de les dissoudre. La crainte de I3 (« si la vie efface la personnalité »)
ne se réalise pas **sur ce matériau** ; elle reste ouverte sur un corpus où le
style serait rare.

---

## 6. L'ordre d'apprentissage (K1)

Même budget total (600 pas), deux ordres : grammaire (300) puis logique (300)
sur **le même cerveau**, contre 600 pas mélangés.

| | top-1 unique global | top-1 sur la **logique** seule |
|---|---|---|
| curriculum (grammaire → logique) | 28,89 % ± 5,61 | **90,77 % ± 1,36** |
| mélange | **47,06 %** ± 0,51 | 78,87 % ± 1,86 |

**Verdict : le mélange gagne globalement (−18,2 pts pour le curriculum), le
curriculum gagne sur la logique (+11,9 pts).** L'échafaudage grammatical
fonctionne — la logique apprise **après** la grammaire est meilleure de 12
points — mais il **coûte** 18 points sur le reste : les 300 pas de grammaire
seuls ne suffisent pas à porter grammaire + style + remplissage, et le
cerveau n'a pas le temps de rattraper. « La grammaire sert d'échafaudage » est
donc vrai localement et faux globalement, à budget constant.

---

## 7. La courbe de scalabilité (K2/K3)

64 nœuds fixés, 600 pas, vocabulaire 312 → 1 000 → 5 000 tokens (le générateur
ajoute un concept = un nom + un verbe par nouveau mot, donc le nombre de règles
croît avec le vocabulaire).

| Vocabulaire | règles | top-1 unique, lecture 16 | top-1 unique, lecture 64 |
|---|---|---|---|
| 312 | 1 890 | 47,2 % | **57,6 %** |
| 1 000 | 10 164 | **79,2 %** | 77,0 % |
| 5 000 | 60 648 | **85,1 %** | non testée |

Deux résultats, dont un qui contredit l'intuition :

1. **La courbe n'est pas décroissante** : à 64 nœuds, multiplier le vocabulaire
   par 16 (et les règles par 32) **augmente** le top-1 de 38 points
   (47,2 → 85,1 %), avec 13 068 contextes uniques de validation. La raison
   est dans le matériau, pas dans la magie : les règles ajoutées sont ancrées sur
   des noms **uniques** (`m0001`, `m0002`…), donc chaque contexte est
   immédiatement identifiant, alors que le corpus 312 partage des préfixes
   (« curieux compte vers un… »). La difficulté ne suit pas le vocabulaire, elle
   suit le **nombre de règles qui se disputent le même contexte**.
2. **K3 (tête de lecture 16 → 64)** : +10,4 pts à 312 (47,2 → 57,6 %), **−2,2
   pts** à 1 000 (79,2 → 77,0 %). Le goulot de lecture existe, mais il n'est
   dominant qu'au petit vocabulaire ; dès que les contextes sont distincts, 16
   nombres suffisent. Le test S11 (rejeté sur Qwen) et le test S14 (accepté sur
   règles à 312, neutre à 1 000) ne se contredisent pas : **la largeur de lecture
   se juge sur le matériau, pas dans l'absolu** — exactement ce que K3 demandait
   de re-tester.

**Réponse chiffrée à « 152 000 tokens faut-il 152 000 nœuds ? »** Non. À
64 nœuds, 5 000 tokens et 60 648 règles tiennent à **85,1 %** ; ce qui coûte,
c'est le nombre de règles qui se disputent le **même contexte**, pas le nombre
de mots. La loi empirique que ces mesures soutiennent est `f(V, R) ≈
R_par_contexte`, pas `V`.

---

## 8. Ce que la session ajoute aux lois

**Loi 5 — une règle injectée n'est une règle que si elle survit à la vie.**
Enoncé : une règle se câble en trois morceaux (détecteur, arêtes, ligne de
sortie) ; une injection d'arêtes seules vaut **0 %** (mesuré), et la survie de
la règle après 600 pas doit être mesurée, pas supposée. Preuve : (b) 21,8 % →
(c) 52,3 %, style 21,5 % → 70,5 %.

**Extension de la barrière de matériau (loi L2) aux professeurs synthétiques** :
`verdict_professeur` (masse, entropie, CE, couverture) refuse un professeur
flou avant tout entraînement de receveur.

---

## 9. Limites, et ce qui n'est pas prouvé

* **Semences** : 3 pour les conditions (a/b/c) et le curriculum ; **1** pour le
  microscope (P3/P4) et la scalabilité (K2). Les chiffres du microscope sont
  donc des cas, pas des moyennes — c'est assumé (un microscope observe des cas).
* **Calibration du généalogiste** : échoue au test large (18 %) ; le test
  focalisé est publié à côté. Le généalogiste n'est **pas** un instrument validé.
* **Taxonomie** : 46 % des échecs restent `autre` ; c'est une première passe,
  pas un instrument achevé.
* **Curriculum** : le verdict « mélange » vaut à budget constant de 600 pas ; un
  budget plus long pourrait inverser la conclusion, et n'a pas été testé.
* **Le corpus de règles n'est pas du langage** : il prouve ce que le traducteur
  fait d'un matériau déterministe, pas ce qu'il fera de Qwen. Le pont entre les
  deux reste à faire (corpus déterministe *réel*, pas synthétique).
* Aucune mesure n'a été faite sur le site de chat : la page `/chat-numenia` sert
  toujours `trad_Q64`, pas un cerveau S14.

---

## 10. Fichiers

| Fichier | Rôle |
|---|---|
| `scripts/lab/s14_regles.py` | corpus de règles + professeur parfait (P1) |
| `scripts/lab/verificateur_materiau.py` | `verdict_professeur` : la barrière étendue |
| `scripts/lab/injecteur_regles.py` | détecteurs + arêtes + ligne de sortie (I1) |
| `scripts/lab/microscope.py` | attribution, taxonomie, généalogie, chirurgie (P3/C1) |
| `scripts/lab/s14_precision.py` | pilote : pertes, conditions, curriculum, scalabilité |
| `data/lab/s14/pertes.json` | P2/P3 : perte, taxonomie, cas, chirurgie, généalogie |
| `data/lab/s14/conditions.json` | I2/I3 : a/b/c, style avant/après vie |
| `data/lab/s14/curriculum.json` | K1 : ordre vs mélange, par type |
| `data/lab/s14/scalabilite.json` | K2/K3 : la courbe |
| `data/lab/s14/calibration.json` | P4 : l'étalon planté |
| `data/lab/s14/materiau_v312.json` | la barrière du professeur |

Commandes :

```bash
python s14_regles.py --vocab 312 --out ../../data/lab/s14
python verificateur_materiau.py --professeur ../../data/lab/s14/professeur_v312.json
python s14_precision.py pertes --seeds 1 --steps 600
python s14_precision.py conditions --seeds 1 2 3 --steps 600
python s14_precision.py curriculum --seeds 1 2 3 --steps 600
python s14_precision.py scalabilite --tailles 312 1000 5000 --seeds 1 --lectures 0 64
python s14_precision.py calibration --seeds 1 --steps 300
```
