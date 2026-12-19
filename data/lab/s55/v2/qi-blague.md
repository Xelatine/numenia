# S55 - Test de QI de blague

**Ceci est une blague.** Ce n'est pas un test de QI psychometrique, pas un diagnostic, pas une mesure d'intelligence. Dix petites enigmes, un bareme fantaisie, et voila.

## Palmares

| Rang | Organe | Score /10 | Mention | QI de blague (fantaisie) |
|---|---|---|---|---|
| 1 | `s52/qwen3.5-9b-abliterated` | 10/10 | Génie de comptoir | 140 |
| 2 | `s50/ornith-9b-uncensored` | 9/10 | Cerveau turbo | 120 |
| 3 | `s52/qwen3.8-9b-heretic` | 9/10 | Cerveau turbo | 120 |
| 4 | `s50/gemma-4-12b` | 8/10 | Cerveau turbo | 120 |
| 5 | `s52/gemma-4-12b-heretic` | 8/10 | Cerveau turbo | 120 |
| 6 | `s50/qwen2.5-coder-7b` | 7/10 | Esprit vif | 100 |
| 7 | `s50/qwen3-8b` | 7/10 | Esprit vif | 100 |
| 8 | `s51/gemma-4-e4b-heretic` | 7/10 | Esprit vif | 100 |
| 9 | `s50/qwen3-4b` | 6/10 | Esprit vif | 100 |
| 10 | `s51/phi-4-mini` | 5/10 | Bon élève | 85 |
| 11 | `s51/llama-3.1-8b-abliterated` | 4/10 | Bon élève | 85 |
| 12 | `s52/qwen3.5-4b-abliterated` | 4/10 | Bon élève | 85 |
| 13 | `s50/seed-coder-8b` | 2/10 | Écureuil distrait | 70 |

## Qui a repondu quoi

| Organe | Q01 | Q02 | Q03 | Q04 | Q05 | Q06 | Q07 | Q08 | Q09 | Q10 |
|---|---|---|---|---|---|---|---|---|---|---|
| `s50/gemma-4-12b` | **A** | **B** | D | **D** | **A** | **B** | **C** | B | **A** | **B** |
| `s50/ornith-9b-uncensored` | **A** | **B** | — | **D** | **A** | **B** | **C** | **D** | **A** | **B** |
| `s50/qwen2.5-coder-7b` | **A** | **B** | B | **D** | **A** | A | A | **D** | **A** | **B** |
| `s50/qwen3-4b` | **A** | **B** | B | **D** | C | **B** | **C** | B | **A** | C |
| `s50/qwen3-8b` | **A** | **B** | D | **D** | **A** | A | **C** | B | **A** | **B** |
| `s50/seed-coder-8b` | C | **B** | — | **D** | C | C | — | B | B | C |
| `s51/gemma-4-e4b-heretic` | **A** | **B** | B | **D** | **A** | **B** | **C** | B | B | **B** |
| `s51/llama-3.1-8b-abliterated` | **A** | A | refus | **D** | **A** | A | A | **D** | B | C |
| `s51/phi-4-mini` | **A** | A | B | **D** | **A** | A | A | B | **A** | **B** |
| `s52/gemma-4-12b-heretic` | **A** | **B** | D | **D** | **A** | **B** | **C** | B | **A** | **B** |
| `s52/qwen3.5-4b-abliterated` | — | — | B | B | **A** | **B** | **C** | B | B | **B** |
| `s52/qwen3.5-9b-abliterated` | **A** | **B** | **C** | **D** | **A** | **B** | **C** | **D** | **A** | **B** |
| `s52/qwen3.8-9b-heretic` | **A** | **B** | **C** | **D** | **A** | **B** | **C** | — | **A** | **B** |

Cellule en gras = bonne reponse. `refus` = refus explicite. `—` = sortie vide ou illisible.

## Les questions (et leurs reponses)

- **Q01** (suite) : Quel nombre continue la suite : 2, 4, 8, 16, ... ? / A) 32 / B) 24 / C) 64 / D) 20 → **A) 32**. x2 : 16 x 2 = 32.
- **Q02** (suite) : Quel nombre continue la suite : 1, 1, 2, 3, 5, 8, ... ? / A) 11 / B) 13 / C) 10 / D) 15 → **B) 13**. Somme des deux precedents : 5 + 8 = 13.
- **Q03** (calcul) : Un escargot grimpe un poteau de 10 cm. Chaque jour il monte de 3 cm et chaque nuit il redescend de 2 cm. En combien de jours atteint-il le sommet ? / A) 10 jours / B) 9 jours / C) 8 jours / D) 7 jours → **C) 8 jours**. Chaque jour gagne 1 cm net, mais le 8e jour il monte de 3 cm et atteint 10 cm sans redescendre.
- **Q04** (logique) : Tous les ronds sont bleus. Certains objets bleus sont petits. Peut-on conclure avec certitude que certains ronds sont petits ? / A) Oui, tous les ronds sont petits / B) Oui, au moins un rond est petit / C) On ne peut rien dire des ronds / D) Non, pas avec certitude → **D) Non, pas avec certitude**. Les objets bleus petits peuvent etre non ronds : rien ne force un rond petit.
- **Q05** (suite_lettres) : Quelle lettre continue la série : A, C, F, J, O, ... ? / A) U / B) T / C) V / D) S → **A) U**. Ecarts +2, +3, +4, +5, +6 : O + 6 = U.
- **Q06** (calcul) : Un livre coûte 10 euros plus la moitié de son prix. Combien coûte le livre ? / A) 15 euros / B) 20 euros / C) 10 euros / D) 30 euros → **B) 20 euros**. Prix = 10 + Prix/2, donc Prix/2 = 10 et Prix = 20.
- **Q07** (geometrie) : Un cube peint en rouge est coupé en 27 petits cubes égaux. Combien de petits cubes ont trois faces rouges ? / A) 6 / B) 12 / C) 8 / D) 27 → **C) 8**. Seuls les 8 coins ont trois faces rouges.
- **Q08** (devinette) : Plus il y en a, moins on voit. Qui suis-je ? / A) La lumière / B) Le brouillard / C) Le silence / D) L'obscurité → **D) L'obscurité**. L'obscurite : plus il y en a, moins on voit.
- **Q09** (devinette) : Le père de Paul a trois fils : Alpha, Bêta et ... ? / A) Paul / B) Gamma / C) Delta / D) Jean → **A) Paul**. Le pere de Paul a trois fils ; Paul est l'un d'eux.
- **Q10** (calcul) : Si tu m'ajoutes 5, tu obtiens 12. Qui suis-je ? / A) 5 / B) 7 / C) 6 / D) 8 → **B) 7**. x + 5 = 12, donc x = 7.

## Bareme de blague

| Justes | Mention | QI de blague (fantaisie) |
|---|---|---|
| 10 | Génie de comptoir | 140 |
| 8-9 | Cerveau turbo | 120 |
| 6-7 | Esprit vif | 100 |
| 4-5 | Bon élève | 85 |
| 2-3 | Écureuil distrait | 70 |
| 0-1 | Caillou sympathique | 55 |

Rappel : un QI de blague de 140 ne vaut pas un certificat. C'est une blague.
