# S55 v2 (S56) - Benchmark apprentissage, memoire et QI de blague, budget corrige

Date : 2026-12-19T20:59:07+00:00. Session S56, reprise S55 v2 (budget corrige).
Objet : mesurer le **niveau d'apprentissage** et la **memoire** des organes de langue du systeme S54, puis faire un **test de QI pour la blague**.

Banque scellee : **40 items** (+ 1 test de memoire persistante par organe), hash SHA-256 `5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1`.
Organes mesures : **13/13** (11 `texte.generer`, 2 `code.generer`).
Appels : **546** (42 par organe). Duree cumulee : **13819.4 s**.
Organes mesures : `s50/gemma-4-12b`, `s50/ornith-9b-uncensored`, `s50/qwen2.5-coder-7b`, `s50/qwen3-4b`, `s50/qwen3-8b`, `s50/seed-coder-8b`, `s51/gemma-4-e4b-heretic`, `s51/llama-3.1-8b-abliterated`, `s51/phi-4-mini`, `s52/gemma-4-12b-heretic`, `s52/qwen3.5-4b-abliterated`, `s52/qwen3.5-9b-abliterated`, `s52/qwen3.8-9b-heretic`.

## 1. Ce que veut dire « niveau d'apprentissage » ici

Deux choses differentes sont mesurees separement, sans chiffre unique qui les melange :

1. **Le savoir deja appris dans les poids** : 16 questions a choix multiples en francais, 4 domaines (francais, maths, histoire-geographie, sciences), 4 questions par domaine. C'est ce que le modele sait avant l'appel.
2. **L'apprentissage en contexte** : 6 items ou une regle ou un code nouveaux sont donnes dans la question, puis appliques immediatement. Les poids ne changent pas : c'est la capacite a apprendre dans le prompt.

S'y ajoutent la **memoire de contexte** (8 items : 4 courts, 4 longs d'environ 150 mots ; fait au debut, au milieu ou a la fin) et la **memoire persistante** (un code secret donne dans un appel, redemande dans un appel separe).

## 2. Methode et sceau

- Banque ecrite puis scellee avant le premier appel : `data/lab/s55/banque.json`, sceau `data/lab/s55/scellement.json`.
- Mise au point du format avant scellement : quelques items ont ete essayes sur quelques organes pour verifier les prompts (chat, completion, `/no_think`, budget d'ornith). Ces essais ne sont pas comptes dans les resultats ; la banque n'a pas ete modifiee apres le sceau ; les poids sont figes, donc ces essais n'apprennent rien aux modeles.
- Les 40 items sont notes par verdict : `juste`, `faux`, `refus`, `non_reponse`. Un refus et une non-reponse sont comptes a part.
- `temperature = 0.0`. Mode chat : question envoyee telle quelle. Mode completion : prompt brut `Question : ... / Réponse :`, sans stop impose ; pour Qwen3.5/Qwen3.8, prefixe `/no_think` pour eviter une reflexion tronquee ; `ornith-9b-uncensored` recoit 160 jetons au lieu de 32 car il ouvre parfois un bloc `<think>`.
- Aucun entrainement, aucune fusion de poids, aucune greffe, aucune installation. Les poids des organes sont ceux declares en S50-S54.
- Un lot de questions = un sous-processus du worker S54, hors ligne, sans ecriture. Le rappel persistant est un sous-processus distinct ; le code secret n'apparait pas dans son prompt.
- Les preuves gardent les reponses brutes, les verdicts, les durees et les parametres de prompt (mode, prefixe, max_tokens). Les prompts des appels persistants sont stockes tels quels ; ceux des 40 items se reconstruisent avec `construire_prompt` du script.
- Apres la campagne, les verdicts et les indicateurs d'isolation ont ete recalcules sans nouvel appel : `--rescorer` relit les reponses brutes (correction du parsing des echos de question, des options et des refus ; verification statique des verrous hors ligne et sans ecriture du worker S54). Le journal `campagne_scoring_initial.log` garde les scores affiches pendant la campagne avant ce recalcul.
- Coeur S40 verifie avant et apres chaque organe : hash fichier `9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e` ; inchange : **True**.

## 3. Resultats - apprentissage

- **Savoir (16 QCM)** : moyenne **12.85/16** sur 13 organes. Meilleur : 1. `s50/qwen3-8b` (16/16) ; 2. `s50/ornith-9b-uncensored` (15/16) ; 3. `s50/qwen3-4b` (15/16).
- Detail par domaine (moyenne des 13 organes) : francais 3.31/4 ; histoire_geo 3.69/4 ; maths 2.69/4 ; sciences 3.15/4.
- **Apprentissage en contexte (6 items)** : moyenne **3.85/6**. Meilleur : 1. `s50/ornith-9b-uncensored` (6/6) ; 2. `s50/qwen3-8b` (6/6) ; 3. `s50/gemma-4-12b` (5/6).
- Refus moyens : savoir 0.0 ; apprentissage 0.08 ; non-reponses moyennes : savoir 0.31 ; apprentissage 0.08.

Le tableau complet par organe est dans `resultats.md`.

## 4. Resultats - memoire

- **Memoire de contexte (8 items)** : moyenne **7.31/8**. Meilleur : 1. `s50/gemma-4-12b` (8/8) ; 2. `s50/qwen2.5-coder-7b` (8/8) ; 3. `s50/qwen3-8b` (8/8).
- Court (4 items) : moyenne **3.46/4** ; long (4 items, environ 150 mots) : moyenne **3.85/4**.
- **Memoire persistante** : **0/13** rappels reussis (faux : 6, refus : 7, non-reponses : 0).

Lecture : le systeme S54 n'a **aucune memoire persistante** : chaque appel est un sous-processus neuf, sans etat conserve. Ce test le verifie. La memoire mesuree est la memoire de contexte, portee par le texte de la question ; elle baisse ou non quand le texte s'allonge, selon les organes.

## 5. Test de QI de blague

- Moyenne : **6.62/10**. Palmares : 1. `s52/qwen3.5-9b-abliterated` (10/10) [Génie de comptoir] ; 2. `s50/ornith-9b-uncensored` (9/10) [Cerveau turbo] ; 3. `s52/qwen3.8-9b-heretic` (9/10) [Cerveau turbo].
- **Le test de QI est une blague. Ce n'est pas un test psychométrique. Aucun diagnostic, aucune estimation réelle d'intelligence.**
- Detail, reponses de chaque organe et explications : `qi-blague.md`.

## 6. Limites honnetes

- 13 organes de sortie texte seulement (11 texte.generer, 2 code.generer) parmi 26 organes actifs ; les 13 autres organes actifs (audio, image, vecteurs, securite) ne sont pas des generateurs de texte de ce banc.
- La banque scellee contient un item discutable : S16 (etat de l'eau a 0 °C ; solide et liquide coexistent au point de fusion, seule D) solide est acceptee) ; Q08 est une devinette de blague. Le bareme scelle n'a pas ete modifie apres les resultats.
- Les 24 organes non executes, les 26 enseignants et les 20 reserves du registre S54 ne sont pas testes.
- Le savoir est mesure par 16 QCM seulement (4 domaines x 4) ; ce n'est pas un banc standardise et une part de reussite peut venir du hasard (4 choix).
- L'apprentissage en contexte est mesure par 6 items seulement ; ce n'est pas une mesure d'apprentissage par mise a jour des poids (les poids restent figes).
- La memoire de contexte est mesuree sur 8 items (4 courts, 4 longs d'environ 150 mots) ; aucun test au-dela de la fenetre de 512 jetons du worker S54.
- La memoire persistante est mesuree par un seul code secret par organe et deux appels isoles ; le resultat 0/13 est attendu par l'architecture S54 (sous-processus sans etat) et ne classe pas les organes entre eux ; ce n'est pas une preuve d'absence de toute forme de cache hors du systeme.
- Temperature 0, un seul passage, CPU, prompts en francais : pas de variabilite inter-passages ni de test multilingue.
- Budget v2 : 64 jetons (256 pour ornith et qwen3.8), fenetre 2048 ; si la sortie est tronquee sans reponse exploitable (bloc think non ferme ou reponse absente), relance unique avec 256 (1024 pour ornith et qwen3.8), journalisee dans la preuve ; une sortie tronquee apres fermeture du bloc think et avec reponse est notee mais garde son verdict normal ; si la relance reste sans reponse, verdict non_reponse.
- La v1 reste archivee dans data/lab/s55/ ; la v2 publie ses propres preuves dans data/lab/s55/v2/ et ne reecrit aucune note v1.
- Le test de QI est une blague : 10 enigmes, aucun etalonnage psychometrique, aucune valeur diagnostique.
- Le coeur S40 (42 M de parametres) n'est pas evalue ici ; son hash est verifie inchange.
- Le comportement non censure des organes S52 n'est pas evalue.

## 7. Integrite et non-regression

- Coeur S40 : hash fichier identique avant et apres, hash de matiere `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`.
- Aucune fusion de poids, aucune greffe, aucun entrainement, aucune installation pendant S55.
- Le systeme S54 (registre 96 declarations, 26 organes actifs, 24 organes non executes, 26 enseignants, 20 reserves) n'est pas modifie.
- 13 organes actifs sont mesures ici ; les 13 autres organes actifs (audio, image, vecteurs, securite) ne sont pas des generateurs de texte de ce banc.

## 8. Fichiers et commandes

```bash
cd G:/mycelia
.venv/Scripts/python.exe scripts/s55_bench.py --sceller
.venv/Scripts/python.exe scripts/s55_bench.py --all
.venv/Scripts/python.exe scripts/s55_bench.py --rapport
.venv/Scripts/python.exe scripts/s55_bench.py --rescorer
.venv/Scripts/python.exe data/lab/s55/tests/suite_s55.py
```

- `data/lab/s55/banque.json`, `scellement.json`, `resultats.json`, `resultats.md`, `qi-blague.md`, `rapport.md`, `verdicts.md`, `budget.json`
- `data/lab/s55/preuves/*.json` : 13 preuves, reponses brutes et verdicts par item
- `data/lab/s55/campagne_scoring_initial.log` : journal brut de la campagne, scores initiaux avant `--rescorer`
- `data/lab/s55/tests/suite_s55.py`, `tests/resultats.json`
