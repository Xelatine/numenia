# S24 — LE DOUBLE PARFAIT

**Date** : 28 novembre 2026
**Statut** : mission **exécutée** le 28 novembre 2026. Résultats et limites :
`data/lab/RAPPORT-S24-IDENTITE-STRICTE.md` ; compteurs :
`data/lab/s24/COMPTOIR-S24.md` ; point zéro gelé :
`data/lab/s24/point-zero/`. Ce document reste la fiche de mission (tâche,
matériau, critères) et n'est pas réécrit après coup.
**Ce qu'elle répare** : S23 a livré un correspondant qui répond **90,8 %** comme
le professeur en B-qr, parce que trois organes se partageaient la parole (refus,
copie, règles). Le commanditaire demande autre chose : un cerveau qui répond
**exactement** la réponse de l'oracle, sur **chaque** question du corpus,
mot pour mot, et qui gèle cette première version comme **point zéro** pour
mesurer ensuite la dérive du vivant contre elle.

---

## 1. Phase 1 — le double exact (298/298 au pas zéro)

| Règle | Contenu |
|---|---|
| **D1** | l'ordre change : **copie → refus → règle → tête**. Chaque question du corpus reçoit sa réponse d'oracle copiée littéralement dans le relais adressable, AVANT toute règle. Une règle ne parle que si aucune réponse copiée n'existe. |
| **D2** | **la correction est interdite** au pas zéro : les 25 réponses du maître qui s'écartent du monde sont copiées telles quelles. « Fidèle au maître » prime sur « exact au monde » POUR CETTE VERSION. |
| **D3** | **le juge est binaire** : 298 questions re-posées, comparaison mot-à-mot avec l'oracle — 298/298 ou refus de livraison, liste des écarts publiée, chaque écart retravaillé. |
| **D4** | **le snapshot** : état complet gelé (relais canonique + empreintes des trois cerveaux, du vocabulaire, du monde, des paires), empreinte sha256 unique, **rappelable** bit-exact. |

Le relais porte les **298** paires, pas les 143 que S23 copiait : les 32 entités
tenues (jamais apprises par le cerveau) et les 4 questions hors vocabulaire sont
copiées comme le reste.

## 2. Phase 2 — la vie sur la copie

| Règle | Contenu |
|---|---|
| **V1** | une **copie** du point zéro vit (corpus Q&R, 900 pas — V1 en demande 600, V2 exige une mesure à 900) ; la version gelée ne vit jamais. |
| **V2** | **courbe de dérive** : les 298 questions re-posées aux pas 0 / 100 / 300 / 600 / 900 ; trois chiffres par pas — identique au point zéro · changé mais exact au monde · changé et faux. |
| **V3** | « de combien, et vers quoi ? » : si la dérive va vers la justesse (les corrections du maître trompé), elle est une amélioration mesurée ; sinon, une perte mesurée. |
| **V4** | **rollback** bit-exact au point zéro à chaque étape : pureté (le double éternel) ou vivacité (le cerveau qui apprend, dérive publiée), les deux séparés. |

## 3. Phase 3 — le chat du double et les vérifications

| Règle | Contenu |
|---|---|
| **F1** | le chat du point zéro donne exactement la réponse de l'oracle ; capture d'écran. |
| **F2** | tableau à trois colonnes : question → réponse Qwen → réponse du point zéro → réponse du vivant à 900 pas, 298 lignes publiées. |
| **F3** | `py_compile` · `test_chain` 12/12 · md5 du génome `ffa53e…` · `git diff mycelia/brain.py` vide · zéro `strict=False` · 1 thread · 3 semences · barrière (aucun nouvel appel Qwen : l'oracle S23 est réutilisé). |
| **F4** | commit unique de la session. |

## 4. Ce que la mission ne demande pas

Aucun appel au professeur externe (l'oracle de S23 est le matériau), aucune
correction du maître dans la version gelée, aucun remplacement des compteurs
antérieurs (loi 9), aucune renormalisation de la parole du professeur (loi 1).

## 5. Lois candidates

- **Loi 10** — le double copie le maître y compris ses erreurs ; le vivant les
  corrige — les deux rôles ne se mélangent jamais dans une même version.
- **Loi 11** — un point zéro gelé transforme la dérive du vivant en mesure au
  lieu d'une perte.
- **Loi 12** — la fidélité au pas zéro est binaire : 298/298 ou non livré.
