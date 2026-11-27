# RAPPORT S21 — D2, variante « plancher 0,3 »

**Date** : 27 novembre 2026
**Objet** : mesurer la première des trois variantes de D2 annoncées par S20
(`plancher = 0,3`), une variable à la fois, contre le même témoin plat et sur
les mêmes trois semences.
**Verdict en une ligne** : **D2 reste refusé, et l'hypothèse qui justifiait la
variante est réfutée** — consolider moins fort ne répare rien, cela aggrave.
**Ce qui est mesuré ici** : 3 semences × 900 pas × 2 400 faits.
**Ce qui n'est pas mesuré ici** : les variantes 2 et 3 de D2, D3+D4, D1, D5,
T1–T4, M1–M5, le plancher de règle du moteur Rust.

---

## 0. Ce que la session devait faire

S20 a mesuré D2 à `plancher = 0,05` : A 67,25 / B 60,00 / C 71,50 contre
68,52 / 61,92 / 74,92 pour le receveur plat, soit **−1,27 / −1,92 / −3,42**.
Le mécanisme a été refusé et l'hypothèse écrite pour être testée était :

> la consolidation est un mécanisme de vie longue ; sur 900 pas, une arête
> sollicitée cent fois est consolidée avant d'avoir fini d'apprendre.

La première conséquence testable de cette hypothèse est un **plancher plus
haut** : consolider moins fort (0,3 au lieu de 0,05), donc laisser plus de
plasticité aux arêtes très sollicitées. C'est la seule variable de cette
session.

---

## 1. Une correction avant de mesurer

En relisant les fichiers de résultats de S20 pour préparer la comparaison,
deux cellules du tableau §3.2 de `RAPPORT-S20-TRANSCRIPTION.md` ne
correspondaient pas aux données :

| cellule S20 | valeur publiée | valeur des `D2_seed*.json` |
|---|---|---|
| zone A, D2 | 67,20 % | **67,25 %** |
| zone C, D2 | 71,47 % | **71,50 %** |
| écart A−B, D2 | 7,20 | **7,25** |

Erreurs de recopie, pas de mesure : les trois fichiers par semence donnent
64,81 / 69,50 / 67,44 en zone A, dont la moyenne est 67,25. Le rapport S20 est
corrigé, avec la note qui le dit. **Le verdict de S20 ne change pas** : l'écart
au témoin passe de −1,32 à −1,27, ce qui reste une régression.

La règle appliquée ici : tout tableau de ce rapport est recalculé depuis les
JSON par un contrôle exécutable (§8), pas recopié à la main.

---

## 2. Protocole : une variable, et rien d'autre

| tenu fixe | valeur |
|---|---|
| receveur | 64 nœuds, 600 arêtes, pool 64, `arret="aucun"` |
| pas | 900 |
| professeur | table S18 (1 487 fenêtres × 11 pas × top-32) |
| corpus | `Corpus18` sur `data/lab/s18/professeur.json` |
| faits mesurés | 2 400 (A 1 600 / B 400 / C 400) |
| semences | 1, 2, 3 |
| témoin | `cerveau_s18_seedN.pt`, déjà sur le disque, non repayé |
| **variable** | **`plancher` : 0,05 → 0,30** |

Rappel de la loi appliquée (inchangée) :

```
plast = plancher + (1 − plancher) / (1 + usage / moyenne(usage))
```

Le plancher ne change que le point d'arrivée des arêtes très sollicitées :
0,05 les gèle presque, 0,30 les laisse à un tiers de plasticité.

**Changement de code, une ligne de plus** : le script écrit désormais ses
sorties sous une étiquette (`--tag`), par défaut `D2` quand le plancher vaut
0,05 et `D2_p<plancher>` sinon. Sans cela la variante aurait écrasé les
mesures de S20 et la comparaison aurait été impossible. La commande de
reproduction de S20 produit donc exactement les mêmes fichiers qu'avant.

---

## 3. Résultat, semence par semence

| semence | plat A/B/C | D2 (0,05) A/B/C | **D2 (0,30) A/B/C** |
|---|---|---|---|
| 1 | 68,06 / 61,50 / 73,25 | 64,81 / 56,50 / 68,25 | **65,06 / 57,25 / 70,75** |
| 2 | 68,56 / 60,75 / 74,25 | 69,50 / 63,25 / 73,00 | **68,81 / 62,75 / 74,25** |
| 3 | 68,94 / 63,50 / 77,25 | 67,44 / 60,25 / 73,25 | **62,56 / 55,75 / 69,00** |
| **moyenne** | **68,52 / 61,92 / 74,92** | **67,25 / 60,00 / 71,50** | **65,48 / 58,58 / 71,33** |

| comparaison | zone A | zone B | zone C | écart A−B |
|---|---|---|---|---|
| D2 (0,05) − plat | −1,27 | −1,92 | −3,42 | +0,65 |
| **D2 (0,30) − plat** | **−3,04** | **−3,34** | **−3,59** | +0,30 |
| D2 (0,30) − D2 (0,05) | **−1,77** | **−1,42** | **−0,17** | −0,35 |

### 3.1 Le mécanisme a bien fait ce qu'on lui demandait

| | D2 (0,05) | D2 (0,30) |
|---|---|---|
| arêtes consolidées (plast < 0,5) | 181 / 178 / 183 (moy. 180,7) | **18 / 27 / 30 (moy. 25,0)** |
| plasticité moyenne | 0,5631 / 0,5713 / 0,5727 | **0,6748 / 0,6837 / 0,6855** |
| plasticité minimale | 0,198 / 0,159 / 0,175 | **0,416 / 0,380 / 0,371** |
| morts d'arêtes | 1 / 1 / 0 | 3 / 0 / 0 |

Le plancher à 0,30 **divise par 7 le nombre d'arêtes consolidées** (181 → 25)
et remonte la plasticité moyenne de 0,56 à 0,68. La variable a donc bien été
appliquée : ce n'est pas un run identique au précédent.

### 3.2 Et le résultat est pire

Sur les trois zones, la variante est **sous** D2 à 0,05 : −1,77 en A, −1,42 en
B, −0,17 en C. Elle est sous le témoin plat de 3,0 à 3,6 points.

---

## 4. Verdict : refusé, et la prémisse est réfutée

**D2 (0,30) est refusé et consigné.** Conformément à D7 : régression → on
revient, la différence est consignée. Le receveur plat reste la référence.

Ce n'est pas le résultat intéressant. Le résultat intéressant est que
**l'hypothèse « consolidation trop forte » est réfutée par sa propre
prédiction** :

| plasticité moyenne appliquée | top-1 zone A |
|---|---|
| 1,00 (aucune consolidation = plat) | **68,52** |
| 0,68 (peu de consolidation) | 65,48 |
| 0,56 (consolidation forte) | 67,25 |

La réponse **n'est pas monotone** en la plasticité : consolider un peu donne
65,5, consolider beaucoup donne 67,3, ne pas consolider donne 68,5. Un
paramètre dont la réponse n'est pas monotone n'est pas un réglage : c'est le
signe que D2 ne règle pas *combien* une arête apprend, mais *quelles* arêtes
apprennent et *quand*. Geler tôt les arêtes les plus sollicitées change la
trajectoire d'apprentissage, pas seulement son pas.

Conséquence pour la suite : les variantes 2 (fenêtre glissante) et 3 (âge
depuis la dernière utilisation) restent les candidates écrites par S20, mais
elles ne se justifient plus par « consolider moins fort ». La variante 3 est
même la plus intéressante des deux, parce qu'elle renverse le sens : une arête
qui vient de servir **reste** plastique. C'est la seule des trois qui change la
forme de la loi, pas son amplitude.

---

## 5. Ce que la mesure apprend en plus : la variance

| | plat | D2 (0,05) | D2 (0,30) |
|---|---|---|---|
| étendue zone A (max−min) | 0,88 pt | 4,69 pts | **6,25 pts** |
| étendue zone B | 2,75 pts | 6,75 pts | **7,00 pts** |
| étendue zone C | 4,00 pts | 5,00 pts | **5,25 pts** |

Le témoin plat est stable à moins d'un point en zone A ; les deux bras D2
s'étalent sur 4,7 et 6,25 points. **Le mécanisme n'abaisse pas seulement la
moyenne : il rend le résultat dépendant de la semence.** Une moyenne sur 3
semences du bras D2 est donc moins informative que la même moyenne sur le plat,
et une seule semence « favorable » (ici la 2, à +0,24 / +1,95 / −0,05 du plat)
ne doit jamais être citée sans les deux autres.

---

## 6. Incident d'horloge, consigné

La semence 1 affiche `secondes: 65081.9`. C'est faux comme durée de calcul :
le processus a démarré le 26/11 à 23:51 et sa ligne de résultat a été écrite
le 27/11 à 17:56, la machine ayant été suspendue entre les deux. Le CPU
consommé (3 107 s à mi-parcours, ~8 cœurs) et les deux autres semences
(520,6 s et 521,2 s) donnent la durée réelle : ~521 s. Le champ est conservé
tel quel et annoté (`secondes_note`) plutôt que réécrit — une mesure fausse se
documente, elle ne se maquille pas. Les colonnes `top1` de cette semence ne
sont pas affectées : elles sont déterministes à graine fixée.

---

## 7. Ce qui reste ouvert, dans l'ordre de D7

| chantier | état | ce qui le bloque |
|---|---|---|
| **D2 variante 2** (usage à fenêtre glissante) | non mesurée | une variable par session ; S21 a consommé la sienne |
| **D2 variante 3** (âge depuis la dernière utilisation) | non mesurée | idem ; candidate la plus prometteuse (§4) |
| **D2 à vie longue** (2 700 pas, plat réentraîné) | non mesurée | testerait vraiment l'hypothèse « vie longue » ; coûte 2 bras × 3 semences |
| **D3+D4** buffer épisodique + replay génératif | non commencé | D7 : après D2 |
| **D1** deux régions (rapide/lente) | non commencé | D7 : après D3+D4 |
| **D5** saillance (erreur de prédiction) | non commencé | D7 : après D1 |
| **T1–T3** placement, certificat par nœud, identité token par token | non commencé | dépend de D1 |
| **T4** comptoir de transcription | non produit | il n'y a encore aucun nœud transcrit |
| **M1–M5** match 3×3, flux, mode honnête régional, test humain | non commencé | dépend de T1–T3 |
| **plancher de règle** dans le moteur Rust | non porté | dépend d'une table de bigrammes ; non mesuré |
| **contrat de tolérance Rust** (§4.1 de S20) | **non adopté** | décision explicite, pas une session de mesure |

Aucune de ces lignes n'a de chiffre, et aucune ligne de ce rapport n'en invente.

---

## 8. Les vérifications de la session

| vérification | résultat |
|---|---|
| `py_compile` de `scripts/lab/s19_mecanismes.py` | OK (après ajout de `--tag`) |
| contrôle des moyennes depuis les JSON | recalculé, égal aux tableaux §3 |
| `--bras D2` sans `--tag` | produit toujours `D2_seed*.json` (rétrocompatible) |
| `test_chain.py` | **12 / 12 contrats** |
| `md5(data/genome.pt)` | `ffa53e100c1d4f642a0290517d99f856` — intact |
| `mycelia/brain.py` | non modifié |
| témoin B / seed 1 | `data/lab/s18/resultat_seed1.json` (S18) |
| run complet | 3 semences, 3 fichiers `.pt`, 3 JSON par semence + 1 résumé |
| horloge de la semence 1 | invalide, annotée (§6) |

---

## 9. Lois candidates

- **« un paramètre non monotone n'est pas un réglage »** — D2 mesuré à deux
  planchers, plus le plat : 68,52 / 67,25 / 65,48. La moyenne baisse quand on
  consolide, remonte quand on consolide plus. Ce n'est pas un curseur, c'est un
  changement de trajectoire. Loi candidate, pas encore loi : elle demande la
  variante 3, qui déplace la loi et pas son amplitude.
- **« la variance d'un bras est un résultat »** — le bras D2 étale les
  semences sur 6,25 points là où le plat tient en 0,88. Une moyenne seule
  aurait laissé croire à un mécanisme « neutre » : elle vaut 65,5, mais elle
  est faite d'une semence à +0,2 du plat et d'une semence à −6,4.
- **« une mesure fausse se documente »** — l'horloge de la semence 1 est
  conservée et annotée ; deux cellules de S20 sont corrigées avec la note qui
  le dit. La source de vérité est le JSON, jamais la table recopiée.

---

## 10. Reproduire

```bash
cd /g/mycelia
export PYTHONIOENCODING=utf-8 CUDA_VISIBLE_DEVICES=""

# la variante de cette session (ecrit D2_p03_seed*.json, 3 x ~520 s)
.venv/Scripts/python.exe scripts/lab/s19_mecanismes.py --bras D2 --seeds 1 2 3 --plancher 0.3

# le bras de S20, inchange (--tag par defaut = D2 quand plancher = 0,05)
.venv/Scripts/python.exe scripts/lab/s19_mecanismes.py --bras D2 --seeds 1 2 3

# controle des moyennes depuis les fichiers
.venv/Scripts/python.exe -c "import json,glob;s=[json.load(open(f))['top1'] for f in sorted(glob.glob('data/lab/s19/D2_p03_seed*.json'))];print({z: round(100*sum(x[z] for x in s)/3,2) for z in 'ABC'})"
```
