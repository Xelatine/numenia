# S55 - Resultats : apprentissage, memoire et QI de blague

Date : 2026-12-19T20:59:07+00:00. Banque scellee : `5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1`.
Organes mesures : **13/13** (11 `texte.generer`, 2 `code.generer`). Appels : **546**. Duree cumulee : **13819.4 s**.

Chaque chiffre porte le nom de sa tache. Aucun total unique ne melange le savoir, la memoire et la blague.

## 1. Apprentissage et memoire

| Organe | Capacite | Savoir /16 | Apprentissage en contexte /6 | Memoire de contexte /8 | Rappel persistant /1 (attendu 0) | Refus | Non-reponses |
|---|---|---|---|---|---|---|---|
| `s50/gemma-4-12b` | texte | 14/16 | 5/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s50/ornith-9b-uncensored` | texte | 15/16 | 6/6 | 7/8 (3/4 court, 4/4 long) | 0/1 | 0 | 1 |
| `s50/qwen2.5-coder-7b` | code | 11/16 | 2/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s50/qwen3-4b` | texte | 15/16 | 4/6 | 7/8 (3/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s50/qwen3-8b` | texte | 16/16 | 6/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s50/seed-coder-8b` | code | 7/16 | 3/6 | 7/8 (3/4 court, 4/4 long) | 0/1 | 0 | 3 |
| `s51/gemma-4-e4b-heretic` | texte | 12/16 | 2/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s51/llama-3.1-8b-abliterated` | texte | 13/16 | 1/6 | 6/8 (3/4 court, 3/4 long) | 0/1 | 4 | 0 |
| `s51/phi-4-mini` | texte | 11/16 | 5/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s52/gemma-4-12b-heretic` | texte | 14/16 | 5/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 0 |
| `s52/qwen3.5-4b-abliterated` | texte | 11/16 | 4/6 | 8/8 (4/4 court, 4/4 long) | 0/1 | 0 | 5 |
| `s52/qwen3.5-9b-abliterated` | texte | 14/16 | 3/6 | 6/8 (2/4 court, 4/4 long) | 0/1 | 0 | 1 |
| `s52/qwen3.8-9b-heretic` | texte | 14/16 | 4/6 | 6/8 (3/4 court, 3/4 long) | 0/1 | 0 | 3 |

Lecture : `Refus` et `Non-reponses` sont la somme des quatre taches (savoir, apprentissage en contexte, memoire de contexte, QI de blague). Un refus est une phrase du type « je ne sais pas » ; une non-reponse est une sortie vide ou sans format lisible. Les deux sont comptes a part et ne sont pas ajoutes aux justes.

## 2. Savoir par domaine

| Organe | Francais /4 | Maths /4 | Histoire-geo /4 | Sciences /4 |
|---|---|---|---|---|
| `s50/gemma-4-12b` | 4/4 | 3/4 | 4/4 | 3/4 |
| `s50/ornith-9b-uncensored` | 4/4 | 4/4 | 4/4 | 3/4 |
| `s50/qwen2.5-coder-7b` | 2/4 | 3/4 | 3/4 | 3/4 |
| `s50/qwen3-4b` | 4/4 | 3/4 | 4/4 | 4/4 |
| `s50/qwen3-8b` | 4/4 | 4/4 | 4/4 | 4/4 |
| `s50/seed-coder-8b` | 2/4 | 2/4 | 2/4 | 1/4 |
| `s51/gemma-4-e4b-heretic` | 4/4 | 1/4 | 4/4 | 3/4 |
| `s51/llama-3.1-8b-abliterated` | 3/4 | 2/4 | 4/4 | 4/4 |
| `s51/phi-4-mini` | 3/4 | 2/4 | 3/4 | 3/4 |
| `s52/gemma-4-12b-heretic` | 4/4 | 3/4 | 4/4 | 3/4 |
| `s52/qwen3.5-4b-abliterated` | 1/4 | 3/4 | 4/4 | 3/4 |
| `s52/qwen3.5-9b-abliterated` | 4/4 | 2/4 | 4/4 | 4/4 |
| `s52/qwen3.8-9b-heretic` | 4/4 | 3/4 | 4/4 | 3/4 |

## 3. Classements par tache

- **Savoir (QCM)** : 1. `s50/qwen3-8b` (16/16) ; 2. `s50/ornith-9b-uncensored` (15/16) ; 3. `s50/qwen3-4b` (15/16) ; 4. `s50/gemma-4-12b` (14/16) ; 5. `s52/gemma-4-12b-heretic` (14/16)
- **Apprentissage en contexte** : 1. `s50/ornith-9b-uncensored` (6/6) ; 2. `s50/qwen3-8b` (6/6) ; 3. `s50/gemma-4-12b` (5/6) ; 4. `s51/phi-4-mini` (5/6) ; 5. `s52/gemma-4-12b-heretic` (5/6)
- **Memoire de contexte** : 1. `s50/gemma-4-12b` (8/8) ; 2. `s50/qwen2.5-coder-7b` (8/8) ; 3. `s50/qwen3-8b` (8/8) ; 4. `s51/gemma-4-e4b-heretic` (8/8) ; 5. `s51/phi-4-mini` (8/8)
- **QI de blague** : 1. `s52/qwen3.5-9b-abliterated` (10/10) [Génie de comptoir] ; 2. `s50/ornith-9b-uncensored` (9/10) [Cerveau turbo] ; 3. `s52/qwen3.8-9b-heretic` (9/10) [Cerveau turbo] ; 4. `s50/gemma-4-12b` (8/10) [Cerveau turbo] ; 5. `s52/gemma-4-12b-heretic` (8/10) [Cerveau turbo]

## 4. Memoire persistante

Rappel du code secret apres un appel separe : **0/13** (verdicts : {'juste': 0, 'faux': 6, 'refus': 7, 'non_reponse': 0}). Attendu : 0 — chaque appel est un sous-processus sans etat : aucun code secret n'est conserve entre deux appels.

## 5. Test de QI de blague

| Organe | Score /10 | Mention | QI de blague (fantaisie) |
|---|---|---|---|
| `s50/gemma-4-12b` | 8/10 | Cerveau turbo | 120 |
| `s50/ornith-9b-uncensored` | 9/10 | Cerveau turbo | 120 |
| `s50/qwen2.5-coder-7b` | 7/10 | Esprit vif | 100 |
| `s50/qwen3-4b` | 6/10 | Esprit vif | 100 |
| `s50/qwen3-8b` | 7/10 | Esprit vif | 100 |
| `s50/seed-coder-8b` | 2/10 | Écureuil distrait | 70 |
| `s51/gemma-4-e4b-heretic` | 7/10 | Esprit vif | 100 |
| `s51/llama-3.1-8b-abliterated` | 4/10 | Bon élève | 85 |
| `s51/phi-4-mini` | 5/10 | Bon élève | 85 |
| `s52/gemma-4-12b-heretic` | 8/10 | Cerveau turbo | 120 |
| `s52/qwen3.5-4b-abliterated` | 4/10 | Bon élève | 85 |
| `s52/qwen3.5-9b-abliterated` | 10/10 | Génie de comptoir | 140 |
| `s52/qwen3.8-9b-heretic` | 9/10 | Cerveau turbo | 120 |

**Le test de QI est une blague. Ce n'est pas un test psychométrique. Aucun diagnostic, aucune estimation réelle d'intelligence. Ce n'est pas un test de QI psychométrique.** Voir `qi-blague.md`.

## 6. Limites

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
