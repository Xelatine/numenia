# S23 — DU LIVRE AU CORRESPONDANT

**Date** : 28 novembre 2026
**Statut** : mission **exécutée** le 28 novembre 2026. Résultats et limites :
`data/lab/RAPPORT-S23-QUESTION-REPONSE.md` ; compteurs :
`data/lab/s23/COMPTOIR-S23.md`. Ce document reste la fiche de mission (tâche,
matériau, critères) et n'est pas réécrit après coup.
**Ce qu'elle répare** : S22 a livré un cerveau qui reproduit 16 357 / 16 357
décisions de **continuation** — et il fait exactement ce pour quoi il a été
construit. Personne n'avait défini la tâche « répondre ». Ce n'est pas une
faille de technologie, c'est une faille de communication : le passage du
**livre** (continuer un flux) au **correspondant** (recevoir une question,
rendre une réponse).

---

## 1. Les deux compteurs sont permanents (loi 7)

| Compteur | Tâche | Statut |
|---|---|---|
| **16 357 / 16 357** (S22) | continuation, argmax + logits | **acquis, jamais rétracté** |
| **compteur de conversation** | question → réponse, top-1 sur paires tenues à part | **inexistant avant S23** |

La règle est écrite dans `LOIS-NUMENIA.md` (loi 7) et gardée par le code
(`scripts/lab/s22_comptoir.py::nommer_taches`). Le 100 % de S22 reste vrai et ne
sera pas réécrit ; il ne remplacera jamais un compteur de conversation, et
inversement. Un chiffre sans tâche est un chiffre qui ment par omission.

---

## 2. Le professeur change de métier, pas d'identité

| | S18 → S22 (rédacteur) | S23 (correspondant) |
|---|---|---|
| ce qu'on lui demande | « quel token suit ce préfixe ? » | « voici une question, réponds » |
| ce qu'il rend | une distribution par pas, top-k brut | **une réponse**, en texte |
| ce qui est transmis | des fins de phrases | des **réponses** |
| canal | `data/lab/s18/professeur.json` (table de successeurs, 0 poids) | `reponses` produites par **Qwen2.5-0.5B-Instruct Q8_0**, déjà sur disque : `data/models/qwen2.5-0.5b-instruct-q8_0.gguf` (675 Mo) |

Même modèle, même barrière, même loi 1 — mais la **nature** du savoir change.
C'est le dernier maillon entre « un cerveau qui sait » (S22) et « un cerveau à
qui on parle » (S23).

**Ce qui existe déjà** : `scripts/lab/gen_reponses.py` (backend `qwen` par
llama.cpp, sans transformers ; a produit `data/lab/s9/qwen/reponses_qwen.json`,
583 fenêtres, masse couverte 0,2876) ; `scripts/lab/verificateur_materiau.py` ;
le corpus conversationnel S15 (41 échanges Q→R, 13 familles, vocabulaire 316).

**Ce qui manque, et c'est le premier livrable** : `gen_reponses.py` ne sait
produire que des **logits de continuation** par pas. S23 exige un mode
**réponse** — template de chat Qwen, génération de N tokens, sortie texte — puis
une mise en table : une question, une réponse, aucune statistique.

---

## 3. Le mur technique à trancher d'abord : le vocabulaire des réponses

Une réponse de Qwen contient des mots hors des 312/316 symboles du receveur. La
tentation est de renormaliser la projection sur la couverture : **interdit**
(loi 1, et S9 l'a payé — KL 2,15 contre 0,81). La décision doit être prise
**avant** la première distillation, et écrite :

- soit projection **brute + masse couverte** en métadonnée (S9) ;
- soit vocabulaire de réponses **étendu et figé** (comme S15 l'a fait pour les
  quatre mots de la salutation, `data/lab/s15/vocab_v316.json`), avec un fichier
  de vocabulaire nouveau, jamais une modification de `vocab.json`.

Tant que ce choix n'est pas écrit et mesuré, il n'y a pas de professeur S23 : il
y a un fichier de texte.

---

## 4. Protocole (une variable à la fois)

| Étape | Ce qui est produit | Garde |
|---|---|---|
| P0 | 200–600 questions **fermées** (réponse déductible ou unique) posées à Qwen en mode réponse | le matériau passe la barrière ; H(professeur) et couverture publiées (loi 2, extension professeur) |
| P1 | table `questions → réponses` : une réponse par question, `train` / `val` séparés par **famille**, pas par tirage | loi 6 : le pas d'arrêt vient du matériau, ou il n'existe pas |
| P2 | choix du vocabulaire de réponses (§3), écrit et daté | loi 1 |
| P3 | receveur Numenia vierge (pool 24 puis 64), recette a1b1g0, 600 pas, 3 semences | témoin B/seed1 à chaque modification (loi 0) |
| P4 | **compteur de conversation** : top-1 sur les paires tenues à part, avec H | loi 7 : le chiffre porte le nom `conversation` |
| P5 | le même cerveau interrogé hors matériau (questions reformulées) | dit à part ; ne remplace pas P4 |
| P6 | vie après apprentissage : le compteur de conversation survit-il à 900 pas ? | loi 5 (une règle qui ne survit pas n'est pas une règle) |

---

## 5. Critères d'acceptation

1. **P4 > hasard de la table** : top-1 sur paires tenues à part, comparé au
   hasard de concurrence du matériau (le plafond de S15 était écrit ainsi).
2. **H(professeur) ≤ 1,0 nat** sur le matériau retenu : sinon la KL ne mesure
   rien et la session s'arrête avant la dépense (extension de la loi 2).
3. **Les deux compteurs publiés côte à côte**, chacun avec sa tâche : aucun
   chiffre de S22 n'est retiré, aucun n'est présenté comme une réponse.
4. **Le pas publié est le pas utilisé**, et il vient du matériau (loi 6).

## 6. Ce qui ne compterait pas

- Relabéliser le 100 % de continuation en « il sait répondre ».
- Un top-1 obtenu sur les questions qui ont servi à l'entraînement.
- Une réponse « juste » qui serait la seule du vocabulaire (hasard de
  concurrence non publié).
- Un compteur de conversation sans son H, ou sans le nombre de paires tenues à
  part.
- Une projection renormalisée sur la couverture, même si le chiffre monte.

## 7. Ce qui n'est pas promis

Que 600 paires suffisent. Que 24 nœuds suffisent (S11 a montré que la capacité
était le mur : top-3 6 % → 40 % en passant de 24 à 64 nœuds, même cible). Que le
savoir conversationnel survive à la vie. Ce que la session promet est plus
étroit et vérifiable : **un compteur de conversation existe, il porte son nom,
et il est mesuré sur des questions que le cerveau n'a pas vues.**
