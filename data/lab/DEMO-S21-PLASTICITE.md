# DÉMO S21 — consolider moins fort, et perdre plus

Tout ce qui suit est une sortie réelle, ou un calcul fait sur les fichiers que
la sortie a produits. Rien n'est estimé.

## 1. La commande, et ce qu'elle imprime

```bash
$ .venv/Scripts/python.exe scripts/lab/s19_mecanismes.py \
      --bras D2 --seeds 1 2 3 --plancher 0.3
[D2_p03 seed1] A 65.1 % | B 57.2 % | C 70.8 % | 65082 s | consolidees 18/600
[D2_p03 seed2] A 68.8 % | B 62.7 % | C 74.2 % | 521 s | consolidees 27/600
[D2_p03 seed3] A 62.6 % | B 55.8 % | C 69.0 % | 521 s | consolidees 30/600
[D2_p03] A 65.5 % | B 58.6 % | C 71.3 % | ecart 6.9 pts
```

Le `65082 s` de la première ligne est une horloge fausse : la machine a été
suspendue pendant ce run (démarré le 26/11 à 23:51, ligne écrite le 27/11 à
17:56). Les deux autres semences donnent la durée réelle, ~521 s. Les scores,
eux, sont déterministes à graine fixée.

## 2. Contre quoi on compare

Mêmes 2 400 faits, mêmes zones, même receveur, mêmes semences :

```bash
$ .venv/Scripts/python.exe -c "... moyenne des top1 ..."
plat       {'A': 68.52, 'B': 61.92, 'C': 74.92}
D2 (0.05)  {'A': 67.25, 'B': 60.0,  'C': 71.5}
D2_p03     {'A': 65.48, 'B': 58.58, 'C': 71.33}
```

| | A | B | C |
|---|---|---|---|
| plancher 0,30 − plat | **−3,04** | **−3,34** | **−3,59** |
| plancher 0,30 − plancher 0,05 | **−1,77** | **−1,42** | **−0,17** |

## 3. Le mécanisme a pourtant bien été appliqué

```bash
$ .venv/Scripts/python.exe -c "... plasticite des deux bras ..."
0,05 : consolidees 181 / 178 / 183 | plasticite moyenne 0,5631 / 0,5713 / 0,5727
0,30 : consolidees  18 /  27 /  30 | plasticite moyenne 0,6748 / 0,6837 / 0,6855
```

Sept fois moins d'arêtes gelées, et le score baisse. Ce n'est pas un run
identique au précédent qui aurait mal tourné : c'est la variable qui a changé,
et c'est elle qui coûte.

## 4. Le point qui compte : la réponse n'est pas un curseur

| plasticité moyenne appliquée | zone A | zone B | zone C |
|---|---|---|---|
| 1,00 — aucune consolidation (plat) | **68,52** | **61,92** | **74,92** |
| 0,68 — peu de consolidation | 65,48 | 58,58 | 71,33 |
| 0,56 — consolidation forte | 67,25 | 60,00 | 71,50 |

Consolider un peu est pire que consolider beaucoup, et les deux sont pires que
ne pas consolider. Un mécanisme dont la réponse n'est pas monotone ne se règle
pas : il change la trajectoire d'apprentissage, pas seulement son pas.

## 5. Et le résultat dépend de la semence

| étendue (max − min sur 3 semences) | plat | D2 (0,05) | D2 (0,30) |
|---|---|---|---|
| zone A | 0,88 pt | 4,69 pts | **6,25 pts** |
| zone B | 2,75 pts | 6,75 pts | **7,00 pts** |

La semence 2 de cette variante vaut 68,81 / 62,75 / 74,25 (au niveau du plat) et
la semence 3 vaut 62,56 / 55,75 / 69,00 (−6,4 / −7,7 / −8,3). Citer la
deuxième sans la troisième serait un mensonge par sélection.

## 6. Ce que cette démo ne montre pas

- Elle ne montre **aucun** effet bénéfique de D2 : les deux planchers mesurés
  régressent.
- Elle ne teste **pas** l'hypothèse « vie longue » : pour cela il faut
  réentraîner le plat à 2 700 pas et comparer, ce qui n'a pas été fait.
- Elle ne mesure **ni** D3+D4, **ni** D1, **ni** D5, **ni** le placement en
  deux régions, **ni** le comptoir de transcription.
- Elle ne dit rien du moteur Rust : `plancher` n'y est pas porté, et le contrat
  de tolérance proposé en S20 n'est toujours pas adopté.
