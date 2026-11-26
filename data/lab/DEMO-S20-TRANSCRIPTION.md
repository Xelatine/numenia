# DEMO S20 — le moteur prouvé, la carte exacte, le mécanisme refusé

Tout ce qui suit est **sorti d'un terminal**, pas composé. Les chemins sont ceux
du dépôt, les chiffres sont dans `data/lab/s20/*.json` et `data/lab/s19/*.json`.

## 1. Le moteur Rust se compile avec `rustc` seul, et ses tests passent

Le `rustc` du `PATH` est cassé sur cette machine (toolchain MSVC sans binaire) :
on prend la toolchain GNU, explicitement.

```bash
$ ~/.rustup/toolchains/stable-x86_64-pc-windows-gnu/bin/rustc.exe --version
rustc 1.96.0 (ac68faa20 2026-05-25)

$ "$RUSTC" -O scripts/rust/motor.rs -o data/lab/s20/motor.exe
$ "$RUSTC" --test -O scripts/rust/motor.rs -o data/lab/s20/motor_test.exe
$ data/lab/s20/motor_test.exe
test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
```

Les six tests : aller-retour hexadécimal des flottants, GELU contre valeurs de
référence, LayerNorm à moyenne nulle, bornes de la sigmoïde, ordre séquentiel
explicite d'une couche linéaire, et **déterminisme d'une vie entière** (deux
appels, mêmes bits).

## 2. Le test d'équivalence : le moteur est refusé, et voilà pourquoi

```bash
$ .venv/Scripts/python.exe scripts/lab/s20_equivalence.py --seeds 1 2 3 --n 100
[seed1_professeur] bit-identique 12.95 % | ULP max 524288 | ecart 7.15e-06 | argmax 100.0 % | python det. True
[seed2_professeur] bit-identique 13.37 % | ecart 8.35e-06 | argmax 100.0 %
[seed3_professeur] bit-identique 14.96 % | ecart 8.11e-06 | argmax 100.0 %
[seed1_professeur_gate] bit-identique 13.27 % | ecart 8.11e-06 | argmax 100.0 %
[seed2_professeur_gate] bit-identique 13.82 % | ecart 7.15e-06 | argmax 100.0 %
[seed3_professeur_gate] bit-identique 15.07 % | ecart 7.27e-06 | argmax 100.0 %
[S20] RS2 DIVERGENT : bit-identique 13.91 %, accord argmax 100.0 %
```

Lecture : **le mot est toujours le bon, le nombre n'est jamais le même.** La
divergence n'est pas un bug — un bug a été trouvé et corrigé pendant le portage
(un biais `(N,1)` lu comme un scalaire global, facteur 1,078 sur les sorties,
argmax pourtant correct à 100 %) — c'est l'association des sommes de BLAS contre
une somme scalaire en ordre C. Mesuré : une seule multiplication 16×32 donne
**24,5 %** d'éléments identiques entre torch et une somme séquentielle.

Conséquence, en clair : **le Python reste le moteur de référence** (RS4), et le
Rust ne pourra porter un palier lourd que sous un contrat de tolérance adopté
explicitement.

## 3. Le bénéfice, mesuré au repos

```bash
$ .venv/Scripts/python.exe  # 200 contextes, torch 1 thread
PY paires=200 secondes=14.5954 paires_par_seconde=13.7
$ S20_BENCH=5 data/lab/s20/motor.exe data/lab/s20/bench.txt data/lab/s20/bench_out.txt
S20-BENCH paires=1000 secondes=19.6611 paires_par_seconde=50.9
```

**3,7×**. Au-dessus du seuil de 2× : rentable. Pas équivalent : donc pas adopté.

## 4. La carte du professeur : 100 % lu, 100 % reproduit

```bash
$ .venv/Scripts/python.exe scripts/lab/s20_carte.py
[carte] 1487 fenetres, 11 pas, k=32 -> 49742 entrees, 10975 connexions distinctes
[carte] L2 : 16357 / 16357 identiques (100.0000 %) -> le cartographe reproduit le professeur
[carte] connexions utiles : 876 (faits couverts 1744 / 2400, justes 73.6 %)
[carte] etiquettes : {'structure (amorce)': 105, 'choix de token (gabarit)': 6616, 'memoire de contexte (copie)': 4254}
```

Trois choses à voir dans ces quatre lignes :

1. **49 742 paramètres, 0 sauté** : le professeur de S18 est une table, donc
   lisible entièrement. C'est la seule raison pour laquelle « 100 % » est autre
   chose qu'une vantardise.
2. **16 357 / 16 357** : le résumé (top-1 + prob) reproduit chaque décision du
   professeur, y compris sur les 1 754 préfixes qui apparaissent dans plusieurs
   fenêtres — c'est là qu'un cartographe qui écrase silencieusement une décision
   se ferait prendre.
3. **876 connexions utiles sur 10 975** : le professeur est redondant. On n'a
   pas à copier 10 975 décisions pour tenir 2 000 faits, et c'est ce qui rend la
   transcription possible.

Les étiquettes sont mesurées, pas supposées : l'entropie tombe de 1,61 nat (pas
0) à 0,08 (pas 10) et la part de copies monte de 0 % à 61 %. Le début de la
fenêtre choisit la structure, la fin recopie le contexte — c'est écrit dans les
chiffres, et c'est ce qui décidera du placement en deux régions.

## 5. Le mécanisme D2 : annoncé, mesuré, refusé

```bash
$ .venv/Scripts/python.exe scripts/lab/s19_mecanismes.py --bras D2 --seeds 1 2 3
[D2 seed1] A 64.8 % | B 56.5 % | C 68.2 % | 525 s | consolidees 181/600
[D2 seed2] A 69.5 % | B 63.2 % | C 73.0 % | 508 s | consolidees 178/600
[D2 seed3] A 67.4 % | B 60.2 % | C 73.2 % | 497 s | consolidees 183/600
[D2] A 67.2 % | B 60.0 % | C 71.5 % | ecart 7.2 pts
```

Témoin plat : A 68,5 / B 61,9 / C 74,9. **D2 perd 3,4 points en zone C, sur les
trois semences.** Le mécanisme fonctionne exactement comme écrit (181 arêtes
consolidées sur 600), et c'est son fonctionnement qui coûte. Refusé, consigné,
avec ses trois variantes à tester une par une.

## 6. Ce que cette démo ne montre pas

- **Aucun cerveau biomimétique à deux régions** : D3+D4, D1 et D5 ne sont pas
  mesurés, donc il n'y a rien à montrer. L'ordre D7 l'exige, le temps ne l'a pas
  permis, et le rapport le dit sans le maquiller.
- **Aucune transcription placée** : sans région mesurée, il n'y a pas de
  placement à vérifier token par token.
- **Le 3B** : 0 % cartographié, il ne tient pas en mémoire sur cette machine.
- **Le plancher de règle** dans le moteur Rust : non porté.
