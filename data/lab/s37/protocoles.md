# S37 — PROTOCOLES ET JUGES

**Session :** S37-TESTS-DE-MÉCANISMES — la dissection devient expérimentale.
**Date :** 5 décembre 2026.
**Statut :** expérimental, **hors corps**. Aucun organe n'entre dans Numenia.
**B3/B4 :** **EN ATTENTE DU COMMANDITAIRE** — ces tests informent la signature, ils ne la remplacent jamais.

> **Ce fichier est écrit avant la première mesure.** Les juges, les seuils, les protocoles et les budgets ci-dessous sont posés d'abord ; les résultats sont ensuite produits, puis lus contre eux. Un juge qui échoue est publié en échec, jamais retiré. Un test impossible est **ÉCARTÉ** avec sa raison, jamais contourné.

---

## 0. Règles de lecture

| Terme | Sens exact dans cette session |
|---|---|
| **maquette** | un modèle isolé, jetable, entraîné pour un seul test ; il ne touche ni `mycelia/brain.py`, ni `data/genome.pt`, ni aucun organe de Numenia |
| **organe** | le mécanisme testé hors corps (LA2-LA6, MoE, SSM, WKV, segment, cross-attention, patchs, softmax adaptatif, distillation, alignement) |
| **juge** | le protocole écrit **avant** la mesure, avec son seuil, son témoin et sa règle de verdict |
| **verdict** | `PROMU` (juge tenu), `RÉSERVE` (prometteur, juge insuffisant), `ÉLIMINÉ` (juge raté, raison chiffrée) ; pour une loi : `FERME`, `RÉSERVE`, `ÉCARTÉE` |
| **plancher** | un chiffre minimal qu'aucune maquette n'a le droit de baisser |
| **origine** | l'étiquette portée par chaque arête, chaque token et chaque prédiction : un test sans origines est un test qui ne prouve rien pour la loi 9 |
| **budget** | le coût déclaré **avant** chaque test : pas, paramètres, secondes, octets téléchargés, VRAM ; le coût mesuré est inscrit dans `budget.json` immédiatement après le test, jamais regroupé en fin de vague |

**Règle d'or :** une loi d'anatomie n'est vraie que sur le vivant. Ce qui n'a pas été testé reste une **supposition**.

---

## 1. Le laboratoire de test (T1)

### 1.1 Bac à sable

- Chaque test vit dans **son propre fichier** sous `data/lab/s37/tests/`, avec son propre modèle, sa propre graine, son propre split et son propre JSON de sortie.
- Aucun test ne partage un modèle entraîné avec un autre. Le code partagé (`harness.py`) ne contient que le corpus, les tokeniseurs, les briques et la boucle d'entraînement : **aucune mesure** n'y est écrite.
- Chaque maquette est **étiquetée par ses origines dès sa construction** : type de token, rôle dans la session, tête d'attention, arête plastique, expert routé, segment, cluster. Un résultat sans étiquette d'origine est rejeté.
- Aucune maquette n'écrit dans `mycelia/` : les scripts sont dans `data/lab/s37/` et importent `torch` uniquement.

### 1.2 Poids et réseau

- **Poids téléchargés : 0 octet.** Aucun test n'exige un poids préentraîné : le juge porte sur le **mécanisme**, pas sur le modèle source. Les mécanismes sont réimplantés à l'échelle Numenia (0,05–1 M paramètres) et entraînés **sur le monde Numenia**, pas sur le web. La limite est nommée : les poids des dix IA de S36 ne sont pas utilisés ; le test est une retranscription, pas une greffe.
- Aucun appel API, aucun service d'inférence, aucun téléchargement. Le seul corpus lu est local : `data/lab/s27/oracle_v2.json` (1 418 triplets) et `data/lab/s28/triplets_texte.jsonl` (800 triplets).
- Si un test avait exigé un poids > 1 Go, il aurait été **ÉCARTÉ** faute d'accord préalable. Aucun ne l'exige.

### 1.3 Barrière avant tout appel

- `mycelia/brain.py` : **aucun diff** (md5 `cf9223299ebce20e7c6974d96342e17b`).
- `data/genome.pt` : **intact** (md5 `ffa53e100c1d4f642a0290517d99f856`).
- Zéro `strict=False` dans `mycelia/`.
- Aucune écriture hors `data/lab/s37/`.
- Aucun appel réseau : les tests s'exécutent hors ligne, sur GPU local (RTX 3070 Laptop, 8 Go) ou CPU.

---

## 2. Le monde de test (T4)

Le corpus est **le monde Numenia**, pas le web :

1. **S27** : 1 418 triplets (question, fiche, réponse) du professeur élu — les réponses réelles, gelées, empreinte `95f4ca3f59ba1c56` (triplets).
2. **S28** : 16 400 faits, dont 800 triplets de texte (entité, attribut, passage) et 1 600 de raisonnement — les faits du monde, `verifie: true`.
3. **Sessions de référence** : construites à partir des noms et des phrases du monde (Orvjorcel, Aldren, Tavel, velmorien, fennik, istre, doren, Kel, Sila, Tavo), avec une graine publiée. Ce ne sont pas des conversations externes : c'est le monde qui parle de lui-même, et la construction est déclarée.
4. **Split** : 80 % entraînement / 20 % validation, par `sha256(id)` pour S27, par graine fixe pour les sessions. Aucun item de test n'apparaît dans l'entraînement.

**Plancher d'identité (P-1418).** Chaque maquette doit faire **repasser les 1 418 réponses du monde, mot pour mot, par son tokeniseur** : `decode(encode(réponse)) == réponse`, 1 418/1 418. Une maquette qui perd un seul octet est **morte sur le champ**, quel que soit son résultat par ailleurs.

**Plancher de tâche.** Défini par test (§3) : c'est le score de référence de la maquette avant l'intervention, ou le score de l'arme de référence sur la tâche courte. Une maquette qui le baisse est morte, même si elle gagne ailleurs.

**Honnêteté.** Un test impossible (ressource, taille, licence, temps) est **ÉCARTÉ** avec sa raison écrite. Aucun test n'est simulé, aucun chiffre n'est inventé, aucune mesure n'est recyclée d'une autre session.

---

## 3. Les juges des lois candidates (T2)

### LA1 — vocabulaire appris

- **Question :** un vocabulaire appris (BPE 512, 256 fusions) encode-t-il le monde mieux que l'octet nu (256) ?
- **Protocole :** même transformeur (d=64, 4 couches, 4 têtes), même monde, 400 pas, batch 32 ; bras A octet (seq 128), bras B BPE (seq 64) ; BPC de validation (nats/ln2/octet).
- **Plancher :** P-1418 sur les deux tokeniseurs.
- **Juge :** BPE ≤ octet − 5 % → **LA1 FERME** ; BPE > octet + 2 % → **LA1 ÉCARTÉE** ; sinon **RÉSERVE**.

### LA2 — flux résiduel

- **Question :** une maquette **sans flux résiduel** apprend-elle moins ?
- **Protocole :** même transformeur BPE 4 couches, avec vs sans résidus, 400 pas, même split ; BPC de validation.
- **Plancher :** P-1418 ; la maquette sans résidu doit au moins apprendre (perte < perte initiale).
- **Juge :** sans résidu ≥ avec résidu + 10 % → **LA2 FERME** (le résidu est nécessaire) ; sans résidu ≤ avec + 2 % → **LA2 ÉCARTÉE** (pas une loi) ; sinon **RÉSERVE**.

### LA3 — attention vs récurrence (références de session)

- **Question :** attention dense vs récurrence simple : laquelle résout le mieux « il » → le nom, sur le **même** petit corpus de sessions Numenia ?
- **Protocole :** octet, d=64, 2 couches, seq 160 ; 2 000 sessions d'entraînement, 600 de test ; 600 pas, batch 32 ; deux graines (42, 43) ; exactitude du nom complet (score des 12 noms candidats, argmax).
- **Plancher :** P-1418 ; plancher de tâche = ≥ 60 % sur les sessions **faciles** (pronom unique par genre) pour les deux bras ; sous 60 %, la maquette est morte.
- **Juge :** attention ≥ récurrence + 5 points → **attention PROMUE, LA3 FERME** ; récurrence ≥ attention + 5 points → **LA3 ÉCARTÉE** ; sinon **RÉSERVE**. Les deux graines doivent donner le même signe, sinon **RÉSERVE** nommée.

### LA4 — prédiction séquentielle

- **Question :** la prédiction causale apprend-elle l'ordre du monde mieux qu'un sac de mots ?
- **Protocole :** même transformeur BPE, 400 pas ; bras A causal ; bras B entraîné sur les mêmes fenêtres avec l'ordre des tokens **mélangé** (même distribution, ordre détruit) ; évaluation sur l'ordre vrai ; BPC.
- **Plancher :** P-1418.
- **Juge :** causal ≤ 0,95 × mélangé → **LA4 FERME** ; causal ≥ 0,98 × mélangé → **LA4 ÉCARTÉE** ; sinon **RÉSERVE**.

### LA5 — poids vivants (LE TEST CENTRAL)

- **Question :** une maquette qui **modifie 64 poids pendant l'inférence** apprend-elle le fait de session **sans dégrader le plancher** ?
- **Protocole :**
  - Maquette de base : transformeur BPE d=64, 4 couches, entraîné 500 pas sur 80 % du monde (question+fiche → réponse) ; exactitude de base = top-1 du premier token de réponse sur les 284 triplets de validation.
  - Fait de session : 8 sujets × 8 réponses (noms inventés du monde), 40 faits ; l'organe plastique = **8×8 = 64 arêtes** `M`, alimentées par 8 sondes fixes de l'état caché au token du sujet (projection 64→8, graine fixe), et lues au token du sujet dans la question ; un pas de SGD local par exposition (pas de rétropropagation du modèle entier).
  - Bras A : **gelé** (M = 0, aucune écriture). Bras B : **local** (M mis à jour, appliqué seulement aux questions « Quelle est la capitale de X ? » pour X ∈ 8 sujets). Bras C : **global** (même M, appliqué à toutes les questions) — le danger est mesuré, pas supposé.
  - Mesures : rappel du fait **le plus récent** (40), rappel de **tous** les faits (40), plancher de base avant/après (284), temps de mise à jour (ms, moyenne sur 40), mémoire (64 flottants = 256 octets).
- **Plancher :** P-1418 ; plancher de tâche = exactitude de base après ≥ avant − 1 point (284 items), pour le bras B ; pour le bras C, tout drop est publié.
- **Juge :** bras B rappel récent ≥ 90 %, plancher après ≥ avant − 1 point, mise à jour ≤ 5 ms → **LA5 PROMUE (vision expérimentalement viable à cette échelle)** ; bras B < 90 % ou plancher en baisse ou > 5 ms → **RÉSERVE** ou **ÉCARTÉE** avec la raison ; si le bras C baisse le plancher, le **danger est nommé** (la plasticité globale n'est pas viable à 64 arêtes).
- **Limite nommée :** capacité 8×8, un seul attribut, organe conditionné par la porte ; aucune généralisation au-delà n'est testée.

### LA6 — mémoire fraîche : cache KV vs écriture directe

- **Question :** sur le **même** test de mémoire fraîche (5 faits par sujet), le cache KV et l'écriture directe dans les poids se comportent-ils différemment ?
- **Protocole :** même maquette de base que LA5 (entraînée à part), 8 sujets × 5 faits ; bras A cache KV (clé = état caché du sujet, valeur = réponse ; similarité cosinus) ; bras B écriture directe (les 64 arêtes de LA5, dernière réponse par ligne) ; mesures : rappel du dernier fait, rappel de tous les faits, mémoire (octets), temps de mise à jour.
- **Plancher :** P-1418 ; plancher de base avant/après (284) ; aucun drop > 1 point.
- **Juge :** les deux voies sont mesurées côte à côte. Si cache tous ≥ 90 % et direct dernier ≥ 90 % → **LA6 CONFIRMÉE comme deux régimes distincts** ; si direct tous ≥ 90 % → l'écriture directe suffit, le cache est **RÉSERVE** ; si cache dernier < 90 % → **cache ÉLIMINÉ**. Aucun adoption d'office.

### LA7 — les origines (résolue, pas testée)

- **Décision :** LA7 ne se teste pas ; elle se **résout** par la conception de LA3 et de T15. La maquette de LA3 porte des **origines par token** (rôle NAME1/NAME2/ACTION/PRONON/QUERY/ANSWER) et des **arêtes d'attention** ; la maquette de T15 mesure la masse d'attention sur l'antécédent et l'ablation de la tête. Si T15 est PROMU, la loi 9 (origine par arête) est **implantable dans un mécanisme retranscrit** : **LA7 RÉSOLUE**. Sinon, LA7 reste une supposition et le dit.

---

## 4. Les juges des 9 mécanismes uniques (T3)

Chaque mécanisme reçoit **son juge avant son test**, mesure sur le monde Numenia, et sort avec un verdict chiffré.

### M1 — routage MoE top-2

- **Question :** la spécialisation existe-t-elle à petite échelle ?
- **Protocole :** 4 experts, top-2, 2 couches ; référence dense de même calcul actif (2 experts × largeur 2d) ; 400 pas BPE ; mesures : entropie de routage normalisée (0 = un seul expert, 1 = uniforme), pureté des experts (part de la catégorie de token dominante, pondérée), BPC.
- **Juge :** entropie ≤ 0,90 **et** pureté ≥ 0,35 **et** BPC ≤ dense + 2 % → **PROMU** ; entropie ≤ 0,98 ou BPC ≤ dense + 5 % → **RÉSERVE** ; sinon **ÉLIMINÉ**.

### M2 — SSM sélectif (Mamba)

- **Question :** l'état sélectif garde-t-il une référence longue sans attention ?
- **Protocole :** tâche de rappel clé→valeur (16 clés, 16 valeurs) à distances 8/16/32 ; 2 couches d=64, état 16 ; attention de référence ; 400 pas ; exactitude sur 56 paires tenues à l'écart, par distance.
- **Plancher :** à distance 8, le SSM doit être à ≤ 10 points de l'attention, sinon mort.
- **Juge :** à distance 32, SSM ≥ 70 % et ≤ 10 points derrière l'attention → **PROMU** ; ≥ 40 % → **RÉSERVE** ; sinon **ÉLIMINÉ**.

### M3 — WKV (RWKV)

- **Question :** la variante récurrente WKV tient-elle la même mémoire longue ?
- **Protocole :** même tâche, 2 couches d=64, WKV à décroissance apprise ; 400 pas ; mêmes distances.
- **Plancher :** identique à M2 (distance 8).
- **Juge :** identique à M2 (distance 32).

### M4 — mémoire de segment (Transformer-XL)

- **Question :** la mémoire de segment tient-elle la mémoire fraîche **à travers une frontière**, et est-elle compatible avec l'hippocampe B6 ?
- **Protocole :** fait dans le segment 1, question dans le segment 2 (distance 40–60) ; segment 32 + cache du segment précédent vs attention pleine sur 96 ; 400 pas ; exactitude ; état explicite, de taille fixe, étiqueté par segment.
- **Plancher :** ≥ 50 % de rappel intra-segment (distance 8), sinon mort.
- **Juge :** rappel inter-segment ≥ 80 % et ≤ 10 points derrière l'attention pleine et état étiqueté → **PROMU (compatible B6, non construit)** ; ≥ 50 % → **RÉSERVE** ; sinon **ÉLIMINÉ**.

### M5 — cross-attention

- **Question :** la cross-attention lie-t-elle deux flux (question, passage) mieux que la concaténation ?
- **Protocole :** 640 triplets de texte S28 pour l'entraînement, 160 pour le test ; décodeur à cross-attention vs concaténation, même d=64, 2 couches, 500 pas ; exactitude (génération gloutonne, correspondance complète).
- **Plancher :** P-1418 ; le bras concaténation doit dépasser 5 % (sinon la tâche est trop dure et le test est **ÉCARTÉ**).
- **Juge :** cross ≥ concat + 5 points → **PROMU** ; écart < 5 points → **RÉSERVE** ; cross ≤ concat − 5 points → **ÉLIMINÉ**.

### M6 — patchs (ViT)

- **Question :** les patchs de 4 tokens réduisent-ils le coût sans perdre le monde ?
- **Protocole :** même transformeur BPE, 400 pas ; bras token (seq 64, prédit chaque token) ; bras patch (16 patchs de 4 tokens, prédit les 4 tokens du patch suivant) ; même nombre de tokens vus par pas ; BPC sur les tokens couverts (à partir du token 4) et temps par pas.
- **Plancher :** P-1418 ; le bras patch doit rester ≤ token + 5 %, sinon mort.
- **Juge :** patch ≤ token + 2 % **et** temps ≤ 60 % → **PROMU** ; sinon si patch ≤ token + 5 % → **RÉSERVE** ; sinon **ÉLIMINÉ**.

### M7 — softmax adaptatif

- **Question :** le softmax adaptatif tient-il le vocabulaire du monde à coût réduit ?
- **Protocole :** prédiction du premier token de réponse sur les triplets de texte S28 ; vocabulaire BPE 556 ; softmax plein vs softmax à deux niveaux (8 clusters par premier octet) ; 400 pas ; perte et temps par pas.
- **Plancher :** P-1418 ; perte adaptative ≤ plein + 5 %, sinon mort.
- **Juge :** perte ≤ plein + 2 % **et** temps ≤ 60 % → **PROMU** ; perte ≤ plein + 5 % ou temps ≤ 80 % → **RÉSERVE** ; sinon **ÉLIMINÉ**.

### M8 — distillation

- **Question :** la distillation d'un maître vers un élève ajoute-t-elle du savoir sur le monde ?
- **Protocole :** maître d=128, 4 couches, 500 pas ; élève d=64, 400 pas, deux bras : étiquettes dures vs distillation (T=2, alpha=0,5) ; BPC de validation.
- **Plancher :** P-1418 ; l'élève distillé doit au moins apprendre (perte < initiale).
- **Juge :** distillé ≤ dur − 2 % → **PROMU** ; écart < 2 % → **RÉSERVE** ; distillé > dur + 2 % → **ÉLIMINÉ**.

### M9 — têtes d'alignement

- **Question :** des têtes d'alignement portent-elles l'origine de la référence ?
- **Protocole :** même architecture que LA3 (octet, 2 couches, 600 pas, graine 42), **entraînée à part** ; sur 600 sessions de test, masse d'attention de chaque tête sur les octets du nom antécédent au dernier token de la question ; ablation de la meilleure tête (sortie mise à zéro) et exactitude avant/après.
- **Plancher :** P-1418 ; plancher de tâche = exactitude avant ablation ≥ 60 % sur les sessions faciles.
- **Juge :** une tête a ≥ 50 % de masse sur l'antécédent **et** l'ablation baisse l'exactitude de ≥ 10 points → **PROMU (LA7 implantable)** ; masse ≥ 30 % ou baisse 5–10 points → **RÉSERVE** ; sinon **ÉLIMINÉ**.

---

## 5. Budget initial déclaré, avant la première mesure (T4) — remplacé par A1–A10 ; budget effectif : budget.json

Chaque test est annoncé avec son coût **avant** son exécution. Le coût mesuré est inscrit dans `budget.json` immédiatement après le test, jamais regroupé à la fin.

| Test | Objet | Pas | Paramètres max | Secondes max | Poids téléchargés | Graines |
|---|---|---|---|---|---|---|
| T01 | LA1 vocabulaire | 2 × 400 | 2 M | 180 | 0 o | 42 |
| T02 | LA2 flux résiduel | 2 × 400 | 2 M | 180 | 0 o | 42 |
| T03 | LA3 attention/récurrence | 2 × 600 | 1 M | 300 | 0 o | 42, 43 |
| T04 | LA4 séquentiel | 2 × 400 | 2 M | 180 | 0 o | 42 |
| T05 | LA5 poids vivants | 500 + 40 faits | 2 M | 300 | 0 o | 42, 43 |
| T06 | LA6 cache/écriture | 500 + 40 faits | 2 M | 300 | 0 o | 42 |
| T07 | MoE top-2 | 2 × 400 | 2 M | 240 | 0 o | 42 |
| T08 | SSM sélectif | 2 × 400 | 2 M | 240 | 0 o | 42 |
| T09 | WKV | 2 × 400 | 2 M | 240 | 0 o | 42 |
| T10 | mémoire de segment | 2 × 400 | 2 M | 240 | 0 o | 42 |
| T11 | cross-attention | 2 × 500 | 2 M | 300 | 0 o | 42 |
| T12 | patchs | 2 × 400 | 2 M | 180 | 0 o | 42 |
| T13 | softmax adaptatif | 2 × 400 | 2 M | 240 | 0 o | 42 |
| T14 | distillation | 500 + 2 × 400 | 5 M | 300 | 0 o | 42 |
| T15 | têtes d'alignement | 600 + ablation | 1 M | 240 | 0 o | 42 |

**Total déclaré initial :** 15 tests, ≤ 40 entraînements-équivalents, ≤ 90 min, **0 octet téléchargé**, ≤ 2 Go de VRAM, ≤ 1 Go de RAM système au-delà de torch. **Effectif après A9/A10 : 17 tests.**

**Seuil de sécurité :** aucun test ne dépasse 300 s ; un test qui l'atteint est arrêté et publié comme **ÉCARTÉ** avec sa raison.

---

## 6. Sorties (T5)

- `data/lab/s37/protocoles.md` — ce fichier, écrit avant les mesures.
- `data/lab/s37/budget.json` — budgets déclarés avant, coûts mesurés après chaque test.
- `data/lab/s37/tests/` — une maquette et ses mesures par test (`t01_…py|json` … `t15_…py|json`).
- `data/lab/s37/verdicts.md` — les 9 mécanismes + LA2–LA6 : éliminé / réserve / promu, chiffres à l'appui ; LA1 et LA4 inclus ; LA7 résolue.
- `data/lab/s37/loi-candidate.md` — la loi candidate S37.
- `data/lab/s37/publication.json` — le reçu des fichiers, leurs empreintes et le commit local.

**Commit attendu :**

```
S37-TESTS-DE-MÉCANISMES : dissection devenue expérimentale, LA2-LA6 confrontées au vivant, 9 candidats verdictés [juges posés avant, budget avant dépense, 0 construction, B3/B4 toujours en attente]
```

**Loi candidate :**

> « une loi d'anatomie n'est vraie que sur le vivant — ce qui n'a pas été testé reste une supposition »

**Audit final :** chaque verdict est relu contre sa mesure brute ; toute approximation est nommée. La relecture du défaut n°19 doit montrer que le budget de cette session a bien été publié **avant** la dépense.


---

## 7. Amendements d'instrument (publiés AVANT la re-mesure)

**Règle :** un défaut d'instrument est publié dans `defauts-instrument.json` avant sa correction ; le juge et le seuil ne changent pas ; seule la puissance de l'instrument change, et la première mesure reste publiée.

### Amendement A1 — T03 (LA3) : 600 pas -> 2 000 pas

- **Défaut n°3 :** à 600 pas, les deux bras restent sous le plancher de tâche (60 % sur les sessions faciles) : attention 25,7 / 33,9 %, récurrence 11,4 / 10,0 %. Ce n'est pas une propriété de l'attention, c'est un sous-entraînement.
- **Correction :** mêmes données, même architecture, même juge, même seuil ; 2 000 pas par bras et par graine (au lieu de 600) ; budget secondes du test respecté (≤ 300 s).
- **Ce qui ne change pas :** la première mesure reste dans le JSON comme `premiere_mesure_600`; le verdict final lit la seconde.

### Amendement A2 — T15 (têtes d'alignement) : 600 pas -> 2 000 pas

- **Défaut n°3 (même cause) :** à 600 pas, l'exactitude avant ablation est 25,5 %, sous le plancher de 60 % ; le test est ÉLIMINÉ sans conclure sur les têtes.
- **Correction :** même protocole, 2 000 pas, même juge, budget secondes respecté (≤ 240 s).

### Amendement A3 — T08/T09/T10 : défaut n°1 corrigé

- La tâche de rappel n'incluait pas `[A]` dans l'entrée d'entraînement ; le défaut n°1 est publié et corrigé ; T08 est rejoué. T09 et T10 sont écrits avec la séquence corrigée dès leur première mesure.


### Amendement A4 — T03 : le plancher s'applique à la référence, pas aux deux bras

- **Défaut n°4 :** à 2 000 pas, l'attention tient 99,6 % sur les sessions faciles, la récurrence 20,4 % ; le verdict rendait `ÉCARTÉE` parce que le plancher exigeait que **les deux** bras dépassent 60 %. C'est une erreur de juge : un challenger mauvais est précisément ce que le test doit mesurer.
- **Correction :** le plancher de tâche s'applique au **bras de référence** (attention) ; le challenger qui échoue est `ÉLIMINÉ`, la comparaison reste valide. La mesure n'est pas rejouée : elle est relue. Le verdict initial reste publié sous `verdict_avant_amendement`.
- **Résultat :** attention 99,6 % vs récurrence 20,4-21,1 % ; **LA3 FERME**.


### Amendement A5 — T05/T06 : une base réellement entraînée (500 -> 2 000 pas)

- **Défaut n°5 :** avec 500 pas, la base BPE prédit **0/284** premiers tokens de réponse ; le plancher « avant » est donc vide. Un plancher 0 -> 0 ne prouve pas l'absence de dégradation.
- **Correction :** même architecture, même juge, même seuil ; base entraînée 2 000 pas (au lieu de 500) ; T05 et T06 rejoués ; budget relevé et publié avant la re-mesure.
- **Ce qui ne change pas :** les premières mesures restent dans `tests/historique-500.json` et sont citées dans `verdicts.md`.


### Amendement A6 — T05/T06 : l'espace de « Réponse : » (défaut n°6)

- **Défaut n°6 :** sept invites de mesure finissent par `Réponse :` sans l'espace final, alors que l'entraînement utilise `Réponse : <réponse>`. Le dernier token vu est `:` ; le modèle prédit l'espace, jamais le premier token de la réponse. D'où 0/284, même à 2 000 pas.
- **Correction :** l'espace final est ajouté à `qa_accuracy`, `qa_with_adapter`, `ask_after` (T05/T06) ; mêmes données, même architecture, même juge, même budget ; les mesures sans espace restent dans `tests/historique-2000-sans-espace.json`.


### Amendement A7 — T11 : second juge par choix multiple (publié avant la mesure)

- **Constat :** la génération exacte rend 0 % dans les deux bras (défaut n°2 corrigé) ; ce n'est pas un résultat sur la cross-attention, c'est un instrument trop faible.
- **Nouveau juge, publié avant la mesure :** bonne réponse + 4 distracteurs tirés des autres lignes ; log-vraisemblance teacher-forced de chaque candidat ; exactitude du choix. Seuils : concat < 20 % -> `ÉCARTÉE` ; cross >= concat + 5 points -> `PROMU` ; cross <= concat - 5 -> `ÉLIMINÉ` ; sinon `RÉSERVE`.
- **Ce qui ne change pas :** le premier juge et ses 0 % restent publiés dans le JSON (`exact_generation`) ; mêmes modèles, même entraînement, même budget.


### Amendement A8 — T05/T06 : exposer réellement le plancher à l'écriture (audit 1)

- **Défaut n°7 :** T05 appliquait `W` local uniquement aux questions des 8 sujets ; **0 des 284 items de validation** n'ouvre cette porte, donc 74→74 était vrai **par construction**. T06 mesurait `qa_accuracy` sans `W` après l'écriture directe : 74→74 ne disait rien de l'écriture.
- **Correction :** T05 ajoute **3 capitales par sujet tenues à l'écart** (24 faits), évaluées avec `W` avant/après : c'est la mesure réelle dans la porte ; le plancher hors porte est explicitement marqué « par construction ». T06 applique `W` **globalement** aux 284 items (`qa_with_W`) et mesure le danger ; le cache est requêté par l'**état du sujet**, plus par la question exacte.
- **Ce qui ne change pas :** mêmes modèles, mêmes 2 000 pas, mêmes seuils de rappel et de temps ; les mesures antérieures restent dans les historiques.


### Amendement A9 — T03b : confirmation pré-enregistrée de LA3 (audit 1)

- **Défaut d'ordre :** T03 avait un juge pré-enregistré (les deux bras ≥60 %) que l'attention 99,6 % / récurrence 20,4 % n'a pas passé ; A4 a changé la lecture **après** la mesure. Un verdict `FERME` ne peut pas reposer sur ce changement.
- **Test séparé, juge écrit AVANT :** T03b, sessions **graine 44** disjointes de T03, modèles neufs, 2 000 pas, graines 44/45. Juge : référence attention ≥60 % ; attention ≥ récurrence +10 points -> `FERME` ; écart <10 -> `RÉSERVE` ; récurrence ≥ attention -> `ÉLIMINÉ`.
- **Ce qui reste :** T03 original reste `ÉCARTÉE` (juge pré-enregistré non tenu) et conserve ses chiffres ; LA3 ne lit T03b que si T03b est pré-enregistré et indépendant.

### Amendement A10 — T11b : confirmation pré-enregistrée de la cross-attention (audit 1)

- **Défaut d'ordre :** T11 avait un juge de génération exacte ; 0/160 dans les deux bras. A7 a introduit le choix multiple **après** l'échec et promu le mécanisme. Ce n'est pas un juge pré-enregistré.
- **Test séparé, juge écrit AVANT :** T11b, entraînement neuf graine 44, 500 pas, choix multiple 5 candidats. Juge : concat ≥20 % ; cross ≥ concat +5 points -> `PROMU` ; écart <5 -> `RÉSERVE` ; cross ≤ concat −5 -> `ÉLIMINÉ` ; concat <20 % -> `ÉCARTÉE`.
- **Ce qui reste :** T11 original reste `ÉCARTÉE` (génération exacte) et conserve ses 0/160 ; la cross-attention ne lit T11b que si T11b est pré-enregistré et indépendant.


## 8. Divergences de protocole corrigées (audit 1)

- **§5 est le budget INITIAL.** Il a été remplacé par les amendements A1 (T03 8 000 pas), A2 (T15 2 000), A5 (T05 4 000, T06 2 000), A8 (T05/T06 plancher exposé), A9 (T03b 8 000), A10 (T11b 1 000). Le budget effectif, test par test, est dans `budget.json` ; aucun total agrégé n'est publié.
- **T13** : le protocole M7 annonçait 556 tokens et des clusters par premier octet ; le test utilise **512** tokens et des clusters `id // 64` (familles d'IDs). Le verdict négatif porte sur cette variante, pas sur les 556 ; la limite est dans le JSON.
- **T10** : le protocole M4 annonçait une attention pleine sur **96** ; le test utilise **64**. Le verdict négatif (frontière 40 : 5,4 % vs 98,2 %) est inchangé.
- **T15** : le protocole annonçait 600 pas et un plancher sur les sessions faciles ; le test effectif fait **2 000 pas** (A2) et mesure l'exactitude sur les **600 sessions**. Le plancher de 60 % est tenu (99,5 %) ; la masse et l'ablation portent sur les 600.
- **T05/T06** : le protocole annonçait 500 pas et un cache par question ; le test effectif fait 2 000 pas (A5), un cache par **état de sujet** et un plancher avec `W` global (A8).
