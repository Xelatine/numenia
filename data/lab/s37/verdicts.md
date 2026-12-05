# S37 — VERDICTS

**Session :** S37-TESTS-DE-MÉCANISMES — la dissection devenue expérimentale.
**Date :** 2026-12-05.
**Périmètre :** 17 maquettes isolées (15 planifiées + 2 confirmations pré-enregistrées après audit), **0 poids téléchargé**, **0 octet de poids**, aucune construction de Numenia.
**État de B3/B4 :** ⛔ **EN ATTENTE**. Ces tests informent la signature ; ils ne la remplacent pas. Aucun organe n'entre dans Numenia.

> **Loi candidate de la session :** *une loi d'anatomie n'est vraie que sur le vivant — ce qui n'a pas été testé reste une supposition.*

---

## 0. Ce que cette session a réellement mesuré

| | |
|---|---|
| Tests exécutés | **17 / 17** (T01–T15, T03b, T11b) |
| Lois candidates | LA1–LA7 |
| Mécanismes uniques | 9 |
| Poids téléchargés | **0 octet** (budget déclaré : 0) |
| Organes entrés dans Numenia | **0** |
| Budget agrégé | **aucun** : le budget est par test dans `budget.json`, pas un total de fin de vague |

**Verdicts des lois :** LA1 **FERME**, LA2 **FERME**, LA3 **FERME** (T03b pré-enregistré ; T03 original `ÉCARTÉE`), LA4 **FERME**, LA5 **RÉSERVE**, LA6 **ÉCARTÉE**, LA7 **RÉSOLUE**.
**Verdicts des mécanismes :** **1 PROMU** (têtes d'alignement), **1 RÉSERVE** (MoE top-2), **6 ÉLIMINÉS** (SSM, WKV, segment, patchs, softmax adaptatif, distillation), **1 ÉCARTÉ** (cross-attention : deux instruments insuffisants, aucun verdict mécaniste).

---

## 1. Les lois candidates, confrontées au vivant

### LA1 — vocabulaire appris (T01) → **FERME**

| | octet nu (256) | BPE 512 (256 fusions) |
|---|---:|---:|
| BPC validation | **2,4396** | **1,4441** |
| Perte | 1,6910 | 1,8066 |
| Paramètres | 241 280 | 270 208 |
| Plancher 1 418 | 1 418 / 1 418 | 1 418 / 1 418 |

Le vocabulaire appris gagne **−0,9955 BPC, soit −40,8 %**. Même transformeur (d=64, 4 couches, 4 têtes), 400 pas, même split 1 134/284 par `sha256(id)`. La loi n'est plus une candidate : sur ce monde et à cette échelle, elle est **ferme**.

**Limite :** 400 pas, une graine ; le gain porte sur le monde S27, pas sur un corpus web.

### LA2 — flux résiduel (T02) → **FERME**

| | avec résidu | sans résidu |
|---|---:|---:|
| BPC validation | **1,4280** | **2,2330** |

Sans flux résiduel, la maquette apprend **×1,56 moins bien** (2,2330 / 1,4280). Plancher 1 418 tenu. La loi 10/10 de S36 devient **LOI D'ANATOMIE FERME** : le résidu n'est pas un détail d'implémentation, c'est une condition d'apprentissage sur ce monde.

**Limite :** une graine, 400 pas, deux couches ; le résidu est testé par retrait total, pas par variantes (scaling, pre-norm).

### LA3 — attention vs récurrence sur les références (T03 / T03b) → **FERME**

**T03 original → `ÉCARTÉE`.** Son juge pré-enregistré exigeait que **les deux bras** dépassent 60 % sur les sessions faciles. À 2 000 pas : attention 99,6 %, récurrence 20,4 %. Le juge a échoué ; le verdict initial `ÉCARTÉE` est conservé. La correction A4 (plancher appliqué à la référence) était une relecture **après** la mesure : elle ne peut pas fonder un verdict `FERME`. Elle est donc **remplacée** par un test séparé.

**T03b — confirmation pré-enregistrée, juge écrit avant la mesure.** Sessions **graine 44**, disjointes de T03 ; modèles neufs ; 2 000 pas ; graines 44 et 45.

| Graine | Attention, faciles | Récurrence, faciles |
|---|---:|---:|
| 44 | 99,68 % | 19,05 % |
| 45 | 100,00 % | 20,32 % |
| **Moyenne** | **99,84 %** | **19,70 %** |

Écart **+80,2 points** sur les sessions faciles. Le plancher de référence (attention ≥60 %) est tenu. **LA3 est FERME** sur ce test pré-enregistré, indépendant de T03.

**Ce que cela dit pour le temps réel :** la référence « il » → nom est gagnée par l'attention, pas par une récurrence simple, à cette échelle. Cela ne dit pas qu'une récurrence *entraînée plus longtemps* ou *avec un état plus large* échouerait ; cela dit que la récurrence testée échoue.

**Limite :** sessions courtes (une action, un pronom), 12 noms, une architecture de récurrence (GRU) ; le test ne couvre pas les références à longue distance ni les chaînes de pronoms.

### LA4 — prédiction séquentielle (T04) → **FERME**

| | causal | mélangé |
|---|---:|---:|
| BPC validation | **1,4280** | **1,7060** |

Le mélange coûte **×0,84** (le causal est meilleur de 16,3 %). Plancher 1 418 tenu. La loi de l'ordre du temps est **ferme** sur ce monde.

**Limite :** 400 pas, une graine ; le « mélangé » est un mélange de positions, pas un modèle bidirectionnel complet.

### LA5 — poids vivants : 64 arêtes pendant l'inférence (T05) → **RÉSERVE**

Base BPE d=64, 4 couches, **2 000 pas**, 8 sujets × 5 faits, adaptateur local **8×8 = 64 arêtes**, 3 expositions, SGD local d'un pas par exposition, boost ×8. Deux graines. **Le plancher est maintenant réellement exposé** : 3 capitales par sujet sont tenues à l'écart de l'écriture et évaluées avec `W` ; le plancher hors porte est marqué « par construction ».

| Graine | Plancher hors porte | Tenu à l'écart (24) | Gelé récent | Rappel récent local | Rappel tous local | MAJ locale | Plancher global | Baisse globale |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 42 | 74 / 284 (26,1 %) | **4 → 1** | 0 / 8 | 5 / 8 | 7 / 40 | **0,448 ms** | 6 / 284 | **−68** |
| 43 | 56 / 284 (19,7 %) | **2 → 3** | 2 / 8 | 8 / 8 | 5 / 40 | **0,482 ms** | 2 / 284 | **−54** |

**Ce qui tient :** la mise à jour locale reste **sous 5 ms** (0,448 / 0,482 ms, moyenne sur 120 expositions par graine) ; le rappel récent atteint 8/8 sur la graine 43. Le plancher **hors porte** ne bouge pas, mais c'est **par construction** : aucun des 284 items n'ouvre la porte. Ce n'est pas une preuve d'innocuité.

**Ce qui ne tient pas :** le rappel récent n'est pas stable (5/8 sur la graine 42). Surtout, **dans la porte**, l'écriture locale **dégrade** les faits tenus à l'écart sur la graine 42 (**4 → 1**) et ne les améliore que de 1 sur la graine 43 (**2 → 3**). L'adaptateur 8×8 interfère avec des faits qu'il n'a pas vus. Verdict **RÉSERVE**, pas PROMU.

**Le danger nommé :** la même écriture appliquée **globalement** (sans porte) détruit le plancher : 74 → 6 et 56 → 2, soit **−68 et −54 items**. Ce n'est pas une hypothèse : c'est mesuré. La conception doit séparer l'écriture locale (porte, contexte de session) de toute écriture globale.

**Historique honnête :** à 500 pas, le plancher était **0/284** (défaut n°5) ; à 2 000 pas avec l'invite sans espace, il était encore **0/284** (défaut n°6). Les deux mesures sont publiées dans `tests/historique-500.json` et `tests/historique-2000-sans-espace.json`. Le plancher n'est devenu informatif qu'après correction de l'espace final, puis après exposition réelle (A8).

**Limite :** 64 arêtes, 8×8, 8 sujets, 5 faits, 3 expositions, deux graines ; ce n'est pas le cerveau, c'est un organe hors corps.

### LA6 — mémoire en cache vs écriture directe (T06) → **ÉCARTÉE**

Même base, même tâche de mémoire fraîche (8 sujets × 5 attributs), **table associative par état de sujet** vs **écriture directe dans les poids** (64 arêtes), 3 expositions. La version précédente du cache (clé = question exacte) rendait 40/40 : c'était un **lookup trivial**, pas une mémoire ; elle est rejetée.

| | Table associative | Écriture directe |
|---|---:|---:|
| Rappel tous | **6 / 40** | 9 / 40 |
| Derniers | **0 / 8** | 5 / 8 |
| Tenus à l'écart (24) | 2 / 24 | 4 → 1 |
| Mémoire | 11 520 octets | 256 octets |
| Mise à jour | 5,74 ms | 0,591 ms |
| Plancher base | 74 / 284 | 74 / 284 |
| Plancher avec W global | 6 / 284 | 6 / 284 |
| Danger global | **−68** | **−68** |

**Verdict : `ÉCARTÉE`, pas `ÉLIMINÉE`.** La structure testée est une **table associative de 40 états de sujet** (cosinus, valeur scalaire), pas un **cache KV** avec clés/valeurs par couche et attention sur le cache. Elle échoue (6/40, 0/8 dernier), l'écriture directe échoue aussi (9/40, 5/8) et dégrade les faits tenus à l'écart (4 → 1) ; mais ces mesures ne condamnent **pas** un cache KV, qui n'a pas été implanté. LA6 reste donc **une supposition** : le mécanisme demandé n'a pas été testé.

**Ce qui est réellement mesuré :** à 64 arêtes et 40 faits, une table associative de sujets et une écriture directe ne suffisent pas ; l'écriture globale détruit le plancher (**−68**). C'est un résultat sur ces deux implémentations, pas sur le cache KV.

**Limite :** 8 sujets × 5 attributs, 40 faits, 64 arêtes ; le cache est une table de 40 clés par sujet, pas une mémoire biographique. Un vrai cache KV, une clé apprise ou un cache de taille supérieure ne sont pas testés.

### LA7 — les origines par arête sont-elles implantables ? (T15) → **RÉSOLUE**

Même architecture que la référence LA3 (octet, 2 couches, 4 têtes), 2 000 pas, graine 42, 600 sessions de test. On mesure la **masse d'attention de chaque tête sur les octets du nom antécédent** au dernier token de la question, puis on **ablate** la meilleure tête.

| Tête | Masse moyenne sur l'antécédent |
|---|---:|
| 0 | 19,75 % |
| 1 | 16,33 % |
| 2 | 9,73 % |
| **3** | **86,83 %** |

| | Avant ablation | Après ablation de la tête 3 |
|---|---:|---:|
| Exactitude | **597 / 600 = 99,5 %** | **240 / 600 = 40,0 %** |
| Baisse | | **−59,5 points** |

La tête 3 porte **86,8 %** de sa masse sur l'antécédent ; la supprimer fait perdre **59,5 points**. Ce n'est pas une corrélation seule : c'est une ablation causale. **LA7 est résolue expérimentalement** : un mécanisme retranscrit (attention) porte des origines par arête, et ces origines sont nécessaires à la référence.

**Ce que « résolue » veut dire ici :** la loi 9 est **implantable** dans un mécanisme de cette famille ; cela ne prouve pas que Numenia entière la porte, ni que toutes ses arêtes aient une origine. C'est une preuve de concept, pas une construction.

**Limite :** une graine, une tête, 600 sessions, ablation de la dernière couche seulement. La première mesure à 600 pas était à 25,5 % (sous-entraînement, défaut n°3) ; elle est conservée dans `premiere_mesure_600`.

---

## 2. Les neuf mécanismes uniques

| # | Mécanisme | Juge (posé avant) | Mesure | Verdict |
|---|---|---|---|---|
| 1 | **MoE top-2** (4 experts) | entropie ≤0,90 ; pureté ≥0,35 ; BPC ≤ dense +2 % | entropie **0,621** ; pureté **0,733** ; BPC **×1,028** ; temps 87,6 s vs 9,0 s | **RÉSERVE** |
| 2 | **SSM sélectif** | distance 32 ≥70 % et ≤10 pts de l'attention ; ≥40 % sinon | **1,8 %** à distance 8 ; **0 %** à 16 ; **1,8 %** à 32 ; attention 75,0 / 76,8 / 66,1 % | **ÉLIMINÉ** |
| 3 | **WKV (RWKV)** | même juge que SSM | **1,8 %** aux trois distances ; attention 75,0 / 76,8 / 66,1 % | **ÉLIMINÉ** |
| 4 | **Mémoire de segment (TXL)** | frontière 40 ≥70 % ; intra 8 ≥90 % | frontière 40 : **5,4 %** vs 98,2 % ; intra 8 : **71,4 %** vs 100 % | **ÉLIMINÉ** |
| 5 | **Cross-attention** | T11 : génération exacte ; T11b : choix multiple, concat ≥20 %, cross ≥ concat +5 | T11 : **0/0** ; T11b : **concat 18,1 %**, **cross 42,5 %** (+24,4), mais concat <20 → instrument | **ÉCARTÉ** |
| 6 | **Patchs** (4 tokens) | BPC ≤ token +2 % et temps ≤60 % | BPC **2,3747** vs 1,6632 (**×1,428**) ; temps **×0,894** | **ÉLIMINÉ** |
| 7 | **Softmax adaptatif** (8×64) | perte ≤ plein +2 % et temps ≤60 % | perte **3,0397** vs 1,6813 (**×1,808**) ; temps **×1,114** | **ÉLIMINÉ** |
| 8 | **Distillation** | BPC distillé ≤ dur −2 % | **1,5095** vs 1,4280 (**×1,057**) ; maître 0,8238 | **ÉLIMINÉ** |
| 9 | **Têtes d'alignement** | masse ≥50 % et ablation ≥10 pts | masse **86,8 %** ; ablation **−59,5 pts** | **PROMU** |

### Détail des verdicts

**1. MoE top-2 — RÉSERVE.** La spécialisation existe : entropie de routage 0,621 (sur 1), pureté 0,733 par catégorie de token, experts utilisés différemment selon la couche. Mais le coût n'est pas payé : BPC 1,7173 vs 1,6698 pour le dense (**+2,84 %**, juste au-dessus du seuil de 2 %), et le temps est **9,7×** celui du dense (87,6 s vs 9,0 s). Prometteur, juge non tenu. Limite : 4 experts, top-2, deux couches ; la spécialisation par token n'est pas une spécialisation par tâche.

**2. SSM sélectif — ÉLIMINÉ.** À distance 8, le SSM ne retrouve la valeur que dans **1,8 %** des 56 paires, contre **75,0 %** pour l'attention ; à distance 16, **0 %** ; à distance 32, **1,8 %**. Le plancher de tâche (≤10 points derrière l'attention à distance 8) est raté de **73,2 points**. Limite : 400 pas, 16 clés / 16 valeurs, état 16, une graine ; cela condamne **cette** implémentation à cette échelle, pas tous les SSM.

**3. WKV — ÉLIMINÉ.** Même résultat : **1,8 %** aux trois distances, **−73,2 points** à distance 8. La variante récurrente ne tient pas la mémoire clé→valeur dans ce test. Limite : état par canal, décroissance apprise, 400 pas, une graine.

**4. Mémoire de segment — ÉLIMINÉ.** À l'intérieur du segment (distance 8), le segment ne tient que **71,4 %** (plancher 90 %) ; à la frontière 40, il tombe à **5,4 %** contre **98,2 %** pour l'attention pleine. Le mécanisme ne franchit pas sa propre frontière. Limite : segment de 16 tokens, 400 pas, une graine.

**5. Cross-attention — ÉCARTÉ.** Deux juges, deux échecs d'instrument :
- **T11 (génération exacte)** : **0/160** dans les deux bras, même après correction de l'invite et du retour à la ligne (défaut n°2). La génération exacte n'est pas mesurable à cette échelle.
- **T11b (choix multiple pré-enregistré, graine 44)** : la cross-attention fait **42,5 %** contre **18,1 %** pour la concaténation (**+24,4 points**), mais la concaténation est **sous le plancher de 20 %** fixé avant la mesure. Le test est `ÉCARTÉ` : on ne peut pas attribuer l'écart au mécanisme si le bras de référence est lui-même sous le hasard à 5 candidats (20 %).
- **Le 42,5 % vs 20,6 % de T11/A7** est une mesure **post-hoc**, après l'échec de la génération ; il n'est pas un verdict et n'entre pas dans la table finale.

Le mécanisme garde un **signal** (42,5 % contre 18,1 %) mais **aucun test pré-enregistré valide**. Il reste une supposition, pas un promu.

**6. Patchs — ÉLIMINÉ.** Les patchs de 4 tokens coûtent **×1,428** en BPC (2,3747 vs 1,6632) pour un temps **×0,894** seulement (10,6 % plus rapides, pas 40 %). Le juge exigeait ≤+2 % de BPC et ≤60 % du temps : les deux sont ratés. Limite : patch = moyenne des embeddings, pas une convolution apprise ; 4 tokens fixes ; une graine.

**7. Softmax adaptatif — ÉLIMINÉ.** À vocabulaire 512, les deux niveaux (8 clusters × 64) coûtent **×1,808** en perte (3,0397 vs 1,6813) et **×1,114** en temps. Le gain attendu n'apparaît pas à ce vocabulaire ; le surcoût de la seconde tête et de l'indexation domine. Limite : 512 tokens, 400 pas ; le gain peut apparaître à 32k+, mais ce n'est pas testé ici.

**8. Distillation — ÉLIMINÉ.** Le maître (d=128, 4 couches, 500 pas) atteint **0,8238 BPC**. L'élève distillé (T=2, α=0,5) fait **1,5095 BPC**, l'élève aux étiquettes dures **1,4280** : la distillation **nuit de 5,7 %**. Limite : un seul maître local, 400 pas d'élève, une graine ; un maître plus fort ou un entraînement plus long pourrait changer le signe, mais ce n'est pas mesuré ici.

**9. Têtes d'alignement — PROMU.** Voir LA7 : tête 3, **86,8 %** de masse sur l'antécédent, ablation **−59,5 points**. C'est le seul mécanisme à passer un juge pré-enregistré sans réserve.

---

## 3. Défauts d'instrument et d'ordre publiés avant correction

La règle de la session : **un défaut est publié avant sa correction ; la première mesure reste publiée ; le juge et le seuil ne changent pas sans un test séparé pré-enregistré.**

| # | Où | Symptôme | Cause | Correction | Coût |
|---|---|---|---|---|---|
| 1 | T08 | les deux bras à 0 % | la séquence de rappel s'arrêtait avant `[A]` | cible ajoutée en fin de séquence ; T08 rejoué | un entraînement SSM + attention |
| 2 | T11 | génération exacte 0/160 | arrêt sur le premier retour à la ligne ; invite sans l'espace final | invite avec espace ; plus d'arrêt sur un retour isolé ; T11 rejoué | deux entraînements de 500 pas |
| 3 | T03/T15 | plancher de tâche non tenu | 600 pas : sous-entraînement | 2 000 pas (A1/A2) ; même juge | 4 entraînements T03 + 1 T15 |
| 4 | T03 | verdict `ÉCARTÉE` alors que l'attention fait 99,6 % | le plancher exigeait que **les deux** bras passent 60 % | **rejeté comme verdict** : A4 est une relecture post-hoc ; T03 reste `ÉCARTÉE`, T03b pré-enregistré tranche | 0 + T03b |
| 5 | T05/T06 | plancher 0/284 | base de 500 pas | base de 2 000 pas (A5) | T05 ×2 graines + T06 |
| 6 | T05/T06 | plancher encore 0/284 à 2 000 pas | sept invites finissent par `Réponse :` sans l'espace vu à l'entraînement | espace final ajouté ; T05/T06 rejoués (A6) | T05 ×2 + T06 |
| 7 | T05/T06 | plancher 74→74 non informatif | T05 : 0 des 284 items n'ouvre la porte ; T06 : `qa_accuracy` après écriture n'applique jamais `W` | T05 : 24 faits tenus à l'écart dans la porte ; T06 : `W` global sur les 284 et cache par état de sujet (A8) | T05/T06 rejoués |

**Défaut d'ordre n°8 (audit 1) :** T03 et T11 avaient des verdicts post-hoc. Correction : **T03b** et **T11b**, juges écrits avant leur propre mesure, données et modèles neufs (A9/A10). T03 et T11 restent `ÉCARTÉE` ; leurs chiffres restent publiés.

**Ce que ces défauts coûtent à la confiance :** les premiers chiffres de T03, T05, T06, T08, T11 et T15 ne sont pas ceux du verdict. Ils sont conservés, mais ils ne doivent pas être cités sans leur correction. C'est précisément la leçon : **un chiffre sans son instrument est une supposition**.

---

## 4. Budget : publié avant, par test, pas agrégé après

- `data/lab/s37/protocoles.md` et `data/lab/s37/budget.json` ont été posés **avant le premier test**. Le premier test (T01) porte `quand = 2026-12-05T20:37:12` ; le budget initial portait `etat = pose_avant_execution`.
- Chaque test appelle `record_budget(TEST, …)` **immédiatement après son exécution** ; le coût mesuré est inscrit dans `budget.json`, test par test. Il n'y a **aucun total agrégé en fin de vague** : le champ `controle_final` de la version précédente a été retiré après l'audit 1.
- Chaque re-mesure a été précédée d'un **amendement publié** (A1–A10) qui relevait ou corrigeait le budget déclaré ; les premières mesures sont dans `tests/historique-500.json`, `tests/historique-2000-sans-espace.json` et dans les champs `premiere_mesure_*` des JSON.
- **Téléchargements : 0 octet.** Aucun poids n'a été téléchargé ; aucun modèle n'a été chargé depuis un hub. Tous les mécanismes ont été réimplantés à l'échelle Numenia (0,03–1,5 M paramètres).
- Le budget est par test ; les plafonds sont dans `budget.json` (`secondes_max`), les mesures dans chaque JSON. Les deux confirmations T03b/T11b ont leur propre entrée, déclarée avant leur exécution.
- **Aucun poids > 1 Go** n'a été approché : il n'y a eu aucun poids.

**La relecture du défaut n°19 :** le défaut n°19 consistait à publier le coût **après** la dépense. Ici, l'ordre est vérifiable : les juges et les budgets sont dans des fichiers antérieurs aux JSON de tests ; chaque test porte son propre `budget_mesure` et le budget global ne contient que des mesures déjà inscrites ; les amendements sont datés et précèdent leurs re-mesures. Le budget n'est pas une reconstruction d'après coup. **Limite honnête :** dans le commit unique, l'antériorité repose sur les `quand` des tests, les entrées d'amendement et l'historique de la session ; il n'y a pas de commit intermédiaire qui horodate chaque déclaration.

---

## 5. Ce qui n'a pas été testé — et reste une supposition

1. **Cross-attention** : deux instruments ont échoué (génération 0/160 ; choix multiple avec concat 18,1 % < 20 %). Le signal 42,5 % vs 18,1 % n'est pas un verdict. La cross-attention reste **une supposition**, pas un promu.
2. **Distillation avec un LLM externe** : aucun poids téléchargé ; le maître est local (d=128). Le résultat négatif ne dit rien d'un maître de 135 M ou 7 B.
3. **MoE à grande échelle** : 4 experts, top-2, deux couches. La spécialisation par token existe ; la spécialisation par tâche n'est pas testée.
4. **SSM/WKV/segment en long contexte** : 16 clés, 40 tokens, 400 pas. Les mécanismes échouent **dans ce régime**, pas nécessairement dans tous.
5. **LA5 au-delà de 64 arêtes** : l'adaptateur 8×8 interfère avec les faits tenus à l'écart (4 → 1 sur une graine). Un adaptateur plus grand, ou une porte plus fine, n'est pas testé. Le danger global est mesuré, pas la solution.
6. **Cache KV** : non testé. T06 mesure une table associative de 40 sujets (6/40) et une écriture directe (9/40) ; aucun cache clés/valeurs par couche n'a été implanté.
7. **LA7 au-delà d'une tête et d'une graine** : la tête 3 est nécessaire sur ce modèle ; la distribution des origines sur toutes les arêtes n'est pas cartographiée.
8. **Numenia entière** : ⛔ aucune construction. B3/B4 restent en attente ; aucun organe n'entre dans le cerveau.

---

## 6. La loi candidate

> **Une loi d'anatomie n'est vraie que sur le vivant — ce qui n'a pas été testé reste une supposition.**

Cette session en donne la démonstration par ses propres défauts : LA2 et LA3 ne sont devenues **fermes** qu'après avoir été mesurées ; LA5 reste **réserve** parce que l'écriture locale interfère avec des faits tenus à l'écart ; LA6 est **écartée** parce que le cache trivial a été rejeté et que la table associative par sujet n'est pas un cache KV ; LA7 n'est **résolue** que parce qu'une ablation a montré que la tête portait bien l'origine. Les mécanismes ÉLIMINÉS ne sont pas des lois mortes : ce sont des **suppositions testées et ratées dans ce régime**, et elles restent des candidates pour un autre régime.

**Conséquence pour la signature :** la table de conception finale peut recevoir les **têtes d'alignement** comme **promues** ; le MoE top-2 comme **réserve** ; les six mécanismes éliminés comme **éliminés à cette échelle** ; LA6 et la cross-attention comme **non testées** (écartée, à retester avec un instrument pré-enregistré). Aucune de ces entrées ne vaut signature : B3/B4 restent à écrire, et aucun organe n'entre dans Numenia avant.

---

## 7. Audit final

**Audit 1 (indépendant, avant corrections).** Scores : SPEC 5/10, DESIGN 5/10, CORRECTNESS 4/10, QUALITY 5/10. Points valables corrigés :
- **T05** : la porte n'ouvrait sur aucun des 284 items ; « 74→74 » était vrai par construction. Corrigé par 24 faits tenus à l'écart dans la porte (A8) : **4→1** et **2→3**.
- **T06** : le plancher après écriture n'appliquait jamais `W` ; le cache 40/40 était un lookup exact question→question. Corrigé par `W` global et cache par **état de sujet** (A8) : cache **6/40, 0/8**, direct **9/40, 5/8**, danger global **−68**. LA6 passe de RÉSERVE à **ÉLIMINÉE** (puis requalifiée **ÉCARTÉE** par l'audit 3 : ce n'est pas un cache KV).
- **T03/T11 post-hoc** : A4 et A7 changeaient le juge après la mesure. Corrigé par **T03b** et **T11b**, pré-enregistrés et indépendants (A9/A10). T03 et T11 restent `ÉCARTÉE` ; T03b est **FERME** ; T11b est **ÉCARTÉE** (concat 18,1 % < 20 %). La cross-attention n'est donc **pas promue**.
- **Agrégat final** : `controle_final` retiré ; budget par test uniquement.
- **Protocoles périmés** : §5 est le budget **initial** ; les budgets effectifs sont dans `budget.json` et les amendements A1–A10. Les divergences T10/T13/T15 sont listées en §8 de `protocoles.md`.

**Ce que l'audit 1 laisse ouvert :** le cache T06 reste une table de 40 clés par sujet ; l'écriture locale T05 reste un adaptateur 8×8 ; la cross-attention n'a pas d'instrument valide. Ces limites sont dans §5 et ne sont pas maquillées.

**Audit 2 (indépendant, après corrections).** Scores : SPEC 6/10, DESIGN 4/10, CORRECTNESS 5/10, QUALITY 4/10. Points valables corrigés :
- **Commit final absent** : les corrections T03b/T11b et les nouveaux chiffres n'étaient pas dans le commit. Corrigé par un amendement du commit exact.
- **Reçu périmé** : les sha256 de `budget.json` et `loi-candidate.md` ne correspondaient plus. Recalculés après les dernières éditions ; le champ `commit_hash` est remplacé par une note honnête (un reçu ne peut pas contenir son propre hash).
- **Total déclaré 15 vs 17 tests** : `totaux_declares.tests` et le §5 de `protocoles.md` sont mis à jour / marqués « initial, remplacé ».
- **T05 « gelé » faux** : le tableau disait 2/8 et 1/8 ; les JSON disent **0/8** et **2/8**. Corrigé.
- **§7 placeholder** : l'audit 1 et l'audit 2 sont maintenant consignés ; l'audit 3 suit.

**Ce que l'audit 2 laisse ouvert :** T05/T06 ont changé de juge après leur premier résultat (corrections conservatrices, jamais des faux positifs) ; T03b/T11b sont indépendants en données et graines mais importent les boucles de T03/T11. Ce sont des limites de provenance, pas des chiffres faux.

**Audit 3 (indépendant, final).** Scores : SPEC 5/10, DESIGN 4/10, CORRECTNESS 4/10, QUALITY 4/10. Points valables corrigés :
- **T06 n'est pas un cache KV** : la table de 40 états de sujet n'a ni clés/valeurs par couche ni attention sur cache. T06 et LA6 passent de `ÉLIMINÉE` à **`ÉCARTÉE`** (mécanisme non testé), pas d'un faux verdict négatif.
- **Défauts n°1–7 périmés** : résultats refermés ; n°4 ne dit plus « LA3 FERME via A4 » mais « A4 rejetée, T03 ÉCARTÉE, LA3 FERME par T03b ». Le défaut d'ordre n°8 (T03/T11 post-hoc) est ajouté.
- **T05 juge déclaré** : `juge_effectif` ajouté (2 000 pas, 24 faits tenus à l'écart, W global) ; le juge de 500 pas reste comme historique.
- **Audit 3 consigné** ici ; le placeholder est fermé.
- **Limites restantes** : T03b/T11b sont indépendants en données et graines mais importent les boucles de T03/T11 ; T05/T06 ont des évaluateurs de plancher dupliqués ; le reçu ne peut pas contenir son propre hash de commit, seulement le hash du commit porteur.

**Score final de l'audit 3 :** SPEC 5/10, DESIGN 4/10, CORRECTNESS 4/10, QUALITY 4/10. Les gaps restants sont des limites de provenance et de puissance (40 faits, un adaptateur 8×8, pas de vrai KV), pas des chiffres faux. La session livre donc des mesures réelles avec leurs limites nommées, et **aucun organe dans Numenia**.
