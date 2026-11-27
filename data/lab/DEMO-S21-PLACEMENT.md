# DÉMO S21 — écrire la carte dans un cerveau, et regarder ce qui reste

Chaque bloc ci-dessous est une sortie réelle de la session, ou un calcul fait sur
les fichiers qu'elle a produits.

## 1. Le refus a priori, avant d'écrire

```bash
$ python scripts/lab/translateur.py capacite
[P2] 876 connexions utiles | 588 aretes libres -> REFUS : une connexion par arete ne tient pas
     -> 288 connexions sans arete (32.9 %)
[P2] decision : ecriture par BLOCS : 131 aretes portent 876 connexions (6.7 par arete)
```

876 connexions ne tiennent pas dans 600 arêtes. La session ne le cache pas : elle
l'écrit, puis elle compresse en blocs — et c'est la compression qui coûtera.

## 2. L'écriture et le juge

```bash
$ python scripts/lab/translateur.py tout --seed 1
[P1] 13 blocs -> 13 noeuds, 131 aretes ecrites (densite lente 9.96 %, rapide 5.03 %)
[P4] identite fonctionnelle : 13703 / 16357 (83.8 %)
     region lente   85.4 % (10039/11759)
     region rapide  79.7 % (3664/4598)
[P4] 1 noeud(s) deviant(s) marque(s), reecrits, retestes : 13704 / 16357 (83.8 %)
```

Trois semences : **13 703 / 13 604 / 13 462** sur 16 357, soit **83,1 %**. La
carte n'est donc pas recopiée : 17 % de ses décisions ne passent pas.

Le déficit n'est pas réparti au hasard :

| bloc | taux (seed 1) |
|---|---|
| lente/A/fin (arithmétique) | **20,8 %** |
| lente/A/milieu | **35,8 %** |
| lente/R/amorce | 99,5 % |
| rapide/R/milieu | 87,0 % |

Ce qui se perd est ce qui ne se lit pas dans un sac de mots : les deux nombres
d'une somme.

## 3. Le vivant sur le transcrit

```bash
$ python scripts/lab/s21_vivant.py --bras statique --seeds 1 2 3
[statique] A 66.8 % | B 60.5 % | C 69.7 % | ecart 6.3 pts

$ python scripts/lab/s21_vivant.py --bras D3 --seeds 1 2 3
[D3 seed1] A 67.4 % | B 57.2 % | C 71.2 % | 582 s | aretes 540 | perturbations 0
[D3 seed2] A 72.3 % | B 65.0 % | C 78.2 % | 471 s | aretes 540 | perturbations 0
[D3 seed3] A 72.9 % | B 65.0 % | C 77.2 % | 478 s | aretes 540 | perturbations 0
[D3] A 70.9 % | B 62.4 % | C 75.6 % | ecart 8.5 pts

$ python scripts/lab/s21_vivant.py --bras D4 --seeds 1 2 3
[D4 seed1] A 70.2 % | B 63.0 % | C 74.2 % | 487 s | aretes 540 | perturbations 3600
[D4 seed2] A 71.2 % | B 66.2 % | C 75.8 % | 446 s | aretes 540 | perturbations 3600
[D4 seed3] A 70.2 % | B 61.5 % | C 73.5 % | 441 s | aretes 540 | perturbations 3600
[D4] A 70.5 % | B 63.6 % | C 74.5 % | ecart 7.0 pts
```

D3 remplit le critère au niveau de la moyenne (B +1,9 sans que A baisse), mais
une semence sur trois perd 2,7 points en B. D4 contre D3 : **+1,2 en B, −0,3 en
A, −1,1 en C**, avec un signe qui change selon la semence (+5,8 / +1,2 / −3,5).
**L'effet du rejeu varié n'est pas établi.**

## 4. Ce qui est établi, en revanche

| genre | statique | D3 (rejeu identique) | D4 (rejeu varié) |
|---|---|---|---|
| A/copie | 78,5 % | **90,3 %** | 87,7 % |
| **B/gabarit** | **51,4 %** | 47,1 % | 50,7 % |

Vivre achète la copie (+11,8) et paie le gabarit (−4,3) ; le rejeu varié rend
3,6 points de gabarit en coûtant 2,8 points de copie. **Il ne dépasse pas le
statique** (50,7 < 51,4) : il répare une partie du dégât, il n'invente pas la
règle.

## 5. Le vivant réécrit l'anatomie écrite

```bash
$ python scripts/lab/s21_vivant.py --bras D3 --seeds 1 --steps 5     # fumée
[D3 seed1] A 23.4 % | B 21.2 % | C 25.0 % | 136 s | aretes 183 | perturbations 0
```

Cinq pas suffisent : A passe de 66,8 % à **23,4 %** et les arêtes de 143 à 183
(artefacts de fumée supprimés ensuite, mesure conservée dans ce rapport). Après
900 pas, le transcrit porte **540 arêtes** : la vie a remplacé l'écrit.

## 6. Le match 3×3

```bash
$ python scripts/lab/s21_match.py
| cerveau | zone A (vus) | zone B (jamais vus) | zone C |
|---|---|---|---|
| transcrit | 66.8 % | 60.5 % | 69.7 % |
| distille S18 | 68.5 % | 61.9 % | 74.9 % |
| professeur (couverts) | 76.0 % (1338) | 59.1 % (215) | 72.8 % (191) |
[M2] B baisse de 1.4 pt : la disposition cerebrale ne generalise PAS mieux que la disposition plate
```

## 7. Le test humain (sans capture d'écran)

```bash
$ python scripts/lab/s21_chat.py --seed 1 "le chat" --max-new 6 --retour
< jardin. et ? le père. il
   jardin.   p=0.004 # 158.5 ms
   et        p=0.005 #  18.7 ms
   ...
   hesitation : 6 token(s) sous p=0.25
   retours arriere : 6

$ python scripts/lab/s21_chat.py --seed 1 --honnete "le xylophone dormant"
je ne sais pas : xylophone : muet en lente et rapide ; dormant : muet en lente et rapide
   (couverture lexicale regionale : 106 mots lents, 76 mots rapides)
```

La forme est celle du corpus, la confiance est celle du hasard (p ≈ 1/316), et le
mode honnête refuse au lieu de deviner. **Aucune capture d'écran n'a été
produite** : le test humain visuel reste à faire.

## 8. Ce que cette démo ne montre pas

- elle ne montre **aucun** avantage de la disposition cérébrale : zone B −1,4 pt ;
- elle ne montre **pas** que le rejeu varié extrait la règle : l'effet change de
  signe selon la semence ;
- elle ne montre **rien** du professeur lourd (3B : 0 % cartographié) ;
- elle ne préserve **pas** la transcription quand la vie commence : c'est un
  problème ouvert, pas un réglage.
