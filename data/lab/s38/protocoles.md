# S38 — PROTOCOLES, JUGES ET BUDGET

**Session :** S38 — assemblage + système de fusion.
**Date de pose :** 2026-12-06, **avant la première mesure S38**.
**Décisions du commanditaire :** B3 signé, B4 signé, P-T1 option B, P-T2 signé, P-T3 signé.
**Entrées :** S37 `verdicts.md`, `data/lab/s37/tests/`, `mycelia/brain.py`, génome `ffa53e100c1d4f642a0290517d99f856`.

> **Règle d'ordre :** ce fichier et `budget.json` sont écrits avant les tests. Un juge qui échoue reste publié ; il ne se relit pas après la mesure. Toute re-mesure exige un test séparé pré-enregistré.

---

## 1. Ce qui est assemblé, et ce qui ne l'est pas

Le noyau `Brain` sparse n'est **pas** remplacé. Il reçoit cinq greffes B4 réversibles, testées une par une :

| Greffe | Origine | Mesure S37 | Plancher après greffe |
|---|---|---|---|
| tokeniseur sous-mots | T01 / LA1 | BPC 1,4441 vs 2,4396 (−40,8 %) | 1 418 / 1 418 |
| flux résiduel | T02 / LA2 | 1,4280 vs 2,2330 (×1,56) | 1 418 / 1 418 |
| attention dense causale | T03b / LA3 | 99,84 % vs 19,70 % | 1 418 / 1 418 |
| tête d'alignement | T15 / LA7 | masse 86,83 %, ablation −59,5 | 1 418 / 1 418 |
| écriture locale B3 | T05 / B3 signé | 0,448/0,482 ms, ≤64 arêtes | 1 418 / 1 418 |

**Interdits :** aucune fusion de poids des 10 IA externes, **0 octet téléchargé**, aucun system prompt pour l'identité. Les six mécanismes ÉLIMINÉS en S37 n'entrent pas. Le MoE reste en réserve ; la cross-attention reste suspendue.

**Ce que « assemblé » veut dire ici, sans maquillage :** le cortex est un organe dense de 2 couches, 4 têtes, ~0,2 M paramètres, entraîné localement sur le monde S27. Il ne transforme pas le noyau sparse en LLM. Le noyau porte l'identité, le plancher et la greffe ; le cortex porte la langue. Le statut du serveur publie les deux séparément.

---

## 2. Juges pré-enregistrés

### T38-0 — Assemblage B4 (plancher après chaque greffe)

**Juge :** les cinq greffes sont installées ; après **chacune**, `decode(encode(reponse)) == reponse` sur les **1 418** réponses S27 ; `brain.b4_status()` contient les cinq noms ; le retrait d'une greffe ne change pas le `state_dict` du noyau.
**Verdict :** `FERME` si 5/5 planchers et 5/5 greffes réversibles ; `ÉCARTÉE` sinon.
**Graine :** 42. **Budget :** 180 s, 5 M paramètres max, 0 octet.

### T38-1 — Plancher d'identité 1 418

**Juge :** le tokeniseur assemblé repasse les 1 418 réponses **exactement** ; aucune perte tolérée.
**Verdict :** `FERME` si 1 418/1 418 ; `ÉCARTÉE` sinon.
**Budget :** 10 s, 0 paramètre, 0 octet.

### T38-2 — Nativité sans system prompt

**Juge :** `ask("qui es-tu ?")` renvoie une réponse contenant le nom de `self.json` et l'origine `identité (self.json, aucun system prompt)` ; aucun champ `system` n'est construit dans le chemin ; aucun appel réseau.
**Verdict :** `FERME` si les deux conditions ; `ÉCARTÉE` sinon.
**Budget :** 10 s.

### T38-3 — Écriture locale B3

**Juge :** trois faits explicites appris dans la copie (`nom`, `chat`, `couleur`) ; rappel copie **3/3** ; l'original **0/3** avant fusion ; au plus **64** connexions ; latence médiane d'écriture **≤5 ms**.
**Verdict :** `FERME` si 3/3 et original 0/3 et ≤64 et ≤5 ms ; `RÉSERVE` si 3/3 mais latence >5 ms ; `ÉLIMINÉ` sinon.
**Budget :** 20 s, 64 connexions.

### T38-4 — Réponse d'origine

**Juge :** trois questions de base S27 (réponses exactes) et trois faits locaux ; chaque réponse porte une origine non vide et correcte (`monde S27`, `appris en conversation du…`, `PLANTÉ`, `identité`, `cortex`) ; une question inconnue ne prétend pas avoir une mémoire.
**Verdict :** `FERME` si 6/6 origines correctes et aucune origine inventée ; `ÉCARTÉE` sinon.
**Budget :** 20 s.

### T38-5 — Cycle complet de fusion

**Juge :** copie avec **3** faits ; proposition ; verdict explicite `oui` ; prétest plancher 1 418 + rappel 3/3 + étiquettes intactes ; transfert du **delta seulement (3)** ; l'original rappelle **3/3** avec les mêmes étiquettes ; le nombre de connexions de base non modifiées ne bouge pas ; le journal contient une entrée `fusionnee` avec budget mesuré ; la copie est détruite.
**Verdict :** `FERME` si toutes les conditions ; `ÉCARTÉE` sinon.
**Budget :** 30 s.

### T38-6 — Refus automatique, original intact

**Juge :** on corrompt volontairement une étiquette du delta (test d'injection, jamais en production) ; verdict `oui` ; le prétest échoue ; **0** connexion transférée ; l'original ne connaît aucun des 3 faits ; le hash de la base et le hash d'identité sont inchangés ; entrée `refusee_automatiquement` ; défaut noté ; copie détruite.
**Verdict :** `FERME` si 0 transfert et hashes inchangés et journal/défaut présents ; `ÉCARTÉE` sinon.
**Budget :** 30 s.

### T38-7 — Jamais de fusion sans verdict

**Juge :** après `propose()` sans verdict, puis avec `non`, l'original **0/3** ; aucune entrée `fusionnee` ; la copie est détruite ; `commit("peut-être")` lève une erreur et ne transfère rien.
**Verdict :** `FERME` si 0/3, aucune fusion, erreur sur verdict invalide ; `ÉCARTÉE` sinon.
**Budget :** 20 s.

### T38-8 — Serveur local

**Juge :** `GET /health` = 200 ; `POST /api/chat` avec un fait ; `POST /api/fusion/propose` ; `POST /api/fusion/verdict` avec `oui` ; la réponse originale suivante rappelle le fait avec son étiquette ; port **127.0.0.1:8768** ; aucune écoute sur `0.0.0.0`.
**Verdict :** `FERME` si 200 et cycle complet ; `ÉCARTÉE` sinon.
**Budget :** 60 s.

### T38-9 — Dix souvenirs de naissance

**Juge :** exactement **10** connexions `kind="birth"`, label **`PLANTÉ`**, dans la mémoire de base ; elles sont présentes avant toute conversation et ne sont pas des messages système.
**Verdict :** `FERME` si 10/10 ; `ÉCARTÉE` sinon.
**Budget :** 10 s.

---

### Amendement S38-A1 — T38-10, pré-enregistré après les premiers tests

**Date :** 2026-12-06, **avant la mesure T38-10**. Les neuf juges T38-0…T38-9 sont déjà exécutés ; cet amendement ajoute un contrôle **structurel** de la tête d'alignement, il ne relit aucun de leurs verdicts.

**T38-10 — tête d'alignement inspectable.**
**Juge :** le cortex expose, pour chaque couche, des poids d'attention de forme `[1, 4, T, T]`, causals (triangle supérieur nul), dont chaque ligne somme à 1 ; `head_masses` renvoie 4 masses et une tête majoritaire ; l'ablation d'une tête change les logits (`max|Δ| > 1e-7`). Le plancher 1 418 reste tenu. Ce test vérifie l'**implantation**, pas la revalidation du 86,8 % de S37.
**Verdict :** `FERME` si les quatre conditions ; `ÉCARTÉE` sinon.
**Budget :** 10 s, 1 M paramètres, 0 octet, graine 42.

---

### Amendement S38-A2 — correction d'instrument de T38-10

**Date :** 2026-12-06, avant la re-mesure. La première mesure T38-10 est conservée et donne `ÉCARTÉE` : l'organe était causal, à 4 têtes, lignes normalisées et ablation active (Δ max 7,7596), mais le test exigeait que la somme des masses d'**une position cible** vaille 1. C'est faux : chaque tête répartit son attention sur toutes les positions ; une position cible ne reçoit qu'une fraction. Le juge n'est pas changé — « 4 masses et une tête majoritaire » —, seule l'assertion erronée est retirée. La re-mesure garde le même plancher, la même graine et la même invite.

---

## 3. Budget

Le budget est **par test**, dans `data/lab/s38/budget.json`, déclaré avant la mesure, avec le coût mesuré inscrit dans chaque JSON. Il n'y a **aucun total agrégé de fin de vague**. Le journal des fusions a son propre budget **par entrée** (`declare_ms`, `mesure_ms`).

**Téléchargements : 0 octet.** Aucun poids externe n'est chargé ; le cortex est entraîné localement sur S27.

---

## 4. Limites annoncées d'avance

1. Le cortex est petit (2 couches, 4 têtes) ; il ne promet pas la qualité d'un LLM.
2. La fusion transfère des **connexions de mémoire étiquetées**, pas des poids de cortex ; c'est la seule forme autorisée par B4.
3. Le plancher 1 418 est un plancher de **tokeniseur** ; ce n'est pas une preuve de vérité des réponses.
4. Les faits appris sont ceux que le parseur B3 reconnaît explicitement ; une opinion n'est pas un fait et n'est pas écrite.
5. Une conversation = une copie ; le serveur est mono-processus et protégé par un verrou.
6. Le refus de nuisance est une règle opérationnelle transparente, pas un tabou de sujet.
