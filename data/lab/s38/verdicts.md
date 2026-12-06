# S38 — VERDICTS

**Session :** S38 — PROJET NUMENIA : assemblage + système de fusion.
**Date :** 2026-12-06.
**Commit de départ :** `2837aaa` (S37-TESTS-DE-MÉCANISMES).
**Décisions :** B3 signé, B4 signé, P-T1 option B, P-T2 signé, P-T3 signé.
**Poids externes :** **0 octet**. Aucun modèle téléchargé ; le cortex est entraîné localement sur S27.
**Noyau :** `mycelia/brain.py`, `state_dict` du noyau inchangé par les greffes ; 45 lignes ajoutées, uniquement le point d'extension B4 (voir `diff-brain.patch`).

> **Loi de la session :** *une fusion n'est pas un transfert de poids ; c'est un transfert de savoir étiqueté, sous verdict, avec un original qui ne bouge pas avant.*

---

## 0. Ce qui est réellement livré

| | |
|---|---|
| Tests exécutés | **11 / 11** (T38-0…T38-10) |
| Verdicts | **11 FERME** |
| Greffes B4 | **5 / 5**, plancher **1 418/1 418** après chacune |
| Plancher d'identité | **1 418 / 1 418** à chaque test |
| Cortex | 177 408 paramètres, 2 couches, 4 têtes, BPE 512 |
| Noyau serveur | 512 nœuds, 12 arêtes de départ, 3 330 656 paramètres |
| Souvenirs de naissance | **10**, tous `PLANTÉ` |
| Fusions de test réussies | **1** (HTTP, `S38-20261206T013838`) |
| Fusions refusées | **0** en production ; **1** refus automatique injecté en test |
| Poids fusionnés | **0** ; uniquement des connexions étiquetées |
| Budget agrégé | **aucun** : 11 entrées par test + budget par entrée de journal |

**Ce que « assemblé » veut dire :** le noyau sparse et le cortex dense sont deux organes distincts. Le noyau porte l'identité, le plancher et les greffes ; le cortex porte la langue. Le serveur publie les deux séparément, et le cortex ne prétend pas être le noyau.

---

## 1. Résultats par test

| Test | Juge pré-enregistré | Résultat | Budget mesuré |
|---|---|---|---:|
| **T38-0** | 5 greffes, 5 planchers, retrait sans toucher le noyau | **FERME** — 5/5, signatures du noyau identiques avant/après, assemblage `isinstance(Brain)`, fail-closed (exception et `None`) et gate serveur testés | 17,324 s (dont 16,845 s d'entraînement) |
| **T38-1** | 1 418 réponses exactes | **FERME** — 1 418/1 418 | 0,191 s |
| **T38-2** | nativité sans system prompt | **FERME** — nom de `self.json`, origine identité, `no_system_prompt=true` | 0,342 s |
| **T38-3** | copie 3/3, original 0/3, ≤64, ≤5 ms | **FERME** — 3/3, original 0/3, **0,060 ms** médian, 3 connexions | 0,554 s |
| **T38-4** | 6/6 origines correctes, aucune inventée | **FERME** — 9/9 contrôles (3 base + 3 locales + naissance + inconnu + apostrophe typographique) | 0,775 s |
| **T38-5** | cycle complet, delta 3, original 3/3, étiquettes | **FERME** — 3 transférées, 3/3, noyau et identité intacts, copie détruite | 0,399 s |
| **T38-6** | refus automatique, original intact | **FERME** — 0 transfert, hashes inchangés, 4 branches (étiquette, rappel, plancher, delta vide) + écriture disque simulée | 1,934 s |
| **T38-7** | jamais de fusion sans verdict | **FERME** — proposition sans transfert, verdict invalide refusé, `non` = 0 | 0,849 s |
| **T38-8** | serveur 8768, cycle HTTP, rejouable | **FERME** — health 200, chat, proposition, `oui`, rappel original avec étiquette, fait unique par exécution | 0,428 s |
| **T38-9** | 10 naissances `PLANTÉ` | **FERME** — 10/10 | 0,368 s |
| **T38-10** | tête d'alignement inspectable | **FERME** — 2 couches × 4 têtes, causalité 0,0, lignes à 2,4e-7, ablation Δ 7,7596 | 0,202 s |

### T38-3 — la latence qui compte

La première version mesurait 21–31 ms : `MemoryStore.add` balayait les 1 428 graines pour dédupliquer. Le défaut a été corrigé par un index de clés O(1), sans changer la sémantique. La mesure finale est **0,060 ms** (médiane de 3 écritures), très en dessous de 5 ms. Le budget de 20 s est tenu.

### T38-4 — neuf contrôles pour un juge de six

Le juge pré-enregistré demandait 6/6 (3 base + 3 locaux). Trois contrôles supplémentaires ont été ajoutés **dans le même test** : la naissance `PLANTÉ`, une question inconnue qui ne doit pas inventer de mémoire, et l'apostrophe typographique `’` qui doit être apprise comme `'`. Les 9 passent. Ce n'est pas un changement de juge : le seuil de 6/6 est inclus.

### T38-8 — le serveur réel

Le test parle à `http://127.0.0.1:8768`, pas à un client Flask en mémoire. Chaque exécution utilise un fait unique (`S38-<timestamp>`), apprend en copie, vérifie le prétest (plancher 1 418, rappel 1/1, étiquettes), verdict `oui`, transfère **1** connexion, puis une nouvelle session originale rappelle le fait avec l'origine `conversation du 2026-12-06`. Après la remise à zéro finale, le journal contient **1** entrée, budget **159,370 ms** pour 2 000 ms déclarés, et la mémoire fusionnée **1** connexion (`S38-20261206T013838`). La première mesure T38-8, perdue par écrasement du JSON, est reconstituée dans `premiere_mesure` depuis le log : la question avait appris `?`, le prétest avait refusé, l'original était resté intact.

### T38-10 — ce que le test vérifie, et ce qu'il ne vérifie pas

Il vérifie l'**implantation** : quatre têtes, attention causale (triangle supérieur exactement 0), lignes normalisées à 2,4e-7, masse majoritaire tête 0 (0,3377 sur la position cible), ablation Δ max **7,7596**. Il ne rejoue pas le 86,8 % de S37 : ce serait un autre test, avec le modèle de S37. La première mesure T38-10 était `ÉCARTÉE` parce que le test exigeait à tort que la somme des masses d'une position cible valle 1 ; l'amendement **S38-A2** a retiré cette assertion avant la re-mesure, sans changer le juge. La première mesure reste dans le JSON.

---

## 2. L'assemblage B4

Cinq greffes, dans l'ordre, avec un plancher après chacune :

| Greffe | Origine | État | Plancher |
|---|---|---|---|
| `tokeniseur-sous-mots` | S37 T01 / LA1 | installée | 1 418/1 418 |
| `flux-residuel` | S37 T02 / LA2 | installée | 1 418/1 418 |
| `attention-dense` | S37 T03b / LA3 | installée | 1 418/1 418 |
| `tete-alignement` | S37 T15 / LA7 | installée | 1 418/1 418 |
| `ecriture-locale-b3` | S37 T05 / B3 | installée | 1 418/1 418 |

Le test T38-0 retire chaque greffe, compare le `state_dict` du noyau, puis la réinstalle. Les cinq signatures sont identiques. Le point d'extension est dans `brain.py` : `install_b4`, `uninstall_b4`, `b4_graft`, `b4_status`. **Aucun chemin du `forward` du noyau ne lit une greffe par défaut** ; le noyau reste bit pour bit celui de S37. `AssembledNumenia` **est** un `Brain` (héritage), pas un conteneur : le cortex et le tokeniseur sont rangés hors du registre `nn.Module`, donc `state_dict()` et `parameters()` du noyau ne les voient pas. `install_b4` est fail-closed : une exception du plancher retire la greffe avant de propager.

### Ce que le cortex est, et n'est pas

- Il est entraîné **localement** sur S27 : 1 200 pas, 177 408 paramètres, BPC validation **1,4849**, checkpoint `cortex.pt` (sha256 `00a015b7…`).
- Il ne remplace pas le noyau ; il est l'organe de langue.
- Il ne promet pas la qualité d'un LLM : 2 couches, 4 têtes, 1134 documents. Les réponses de base viennent du monde S27 ; ses générations libres sont marquées `cortex assemblé` et peuvent être fausses.
- Aucun poids externe, aucun system prompt, aucun appel réseau.

---

## 3. Le système de fusion

Fichier de règles : `data/lab/protocole-fusion.md`. Implémentation : `mycelia/assembly.py`.

1. **Duplication** : `ConversationSandbox` clone le cortex et copie la mémoire de base ; le noyau read-only est partagé.
2. **Écriture locale** : `parse_facts` n'écrit que des déclarations explicites, au plus 64 ; chaque connexion porte `appris en conversation du [date], avec le commanditaire, sujet : [sujet]`.
3. **Verdict** : `propose()` ne transfère rien ; `commit("oui")` ou `commit("non")` seulement. `"peut-être"` lève.
4. **Prétest** : plancher 1 418, rappel de chaque delta, étiquettes, hash de base et d'identité, limite 64. Si un test échoue : `refusee_automatiquement`, 0 transfert, original intact, copie détruite, défaut noté.
5. **Transfert** : copie candidate, revérification, puis seulement affectation ; le delta seul, étiquettes intactes, porte d'identité intouchée.
6. **Journal** : `data/lab/journal-fusions.json`, entrée par tentative, budget déclaré/mesuré par entrée, aucun agrégat.
7. **Destruction** : la copie est détruite après fusion ou refus.

### La mémoire de naissance

`data/lab/s38/memoire-naissance.json` contient **10** connexions `kind="birth"`, label **`PLANTÉ`**, chargées avant toute conversation. Elles ne sont pas des messages système : ce sont des souvenirs, avec question, valeur, origine et date.

---

## 4. Défauts trouvés et corrigés

| # | Où | Symptôme | Correction | État |
|---|---|---|---|---|
| 1 | serveur / parseur B3 | une question « comment je m'appelle ? » apprenait la valeur `?` | refus de toute chaîne contenant `?` ; T38-8 rejoué | corrigé, première mesure conservée |
| 2 | suite / mémoire fusionnée | un fait de test `Alex` fuyait dans la production | `fused_path` par moteur ; production remise à zéro | corrigé |
| 3 | T38-10 | première mesure `ÉCARTÉE` sur une assertion fausse (somme des masses d'une position cible) | S38-A2 avant re-mesure ; juge inchangé | corrigé, `premiere_mesure` conservée |

Le détail est dans `data/lab/s38/defauts-instrument.json`. Aucun défaut n'est effacé.

---

## 5. Limites nommées

1. **Le cortex n'est pas un LLM.** 177 408 paramètres, 2 couches, 4 têtes, 1 200 pas. Les générations libres sont faibles ; la réponse de base est une récupération S27, pas une compréhension générale.
2. **Le plancher 1 418 est un plancher de tokeniseur.** Il prouve que les réponses S27 reviennent intactes ; il ne prouve pas que le cerveau les comprend.
3. **La fusion ne transfère pas de poids.** Ce sont des connexions de mémoire étiquetées ; le cortex n'apprend pas pendant la conversation. C'est la contrainte B4/P-T1, pas une cache-misère.
4. **Le sandbox clone le cortex et la mémoire, pas le noyau read-only.** Le noyau est partagé mais aucune de ses méthodes n'est appelée en écriture ; les hashes le vérifient.
5. **Un seul serveur mono-processus,** un verrou ; pas de multi-utilisateur, pas de persistance concurrente.
6. **Le parseur B3 est volontairement simple** : il reconnaît des déclarations explicites, pas des opinions, pas des implicites. Une phrase sans motif n'écrit rien.
7. **T38-8 laisse une fusion de test dans la production** (`S38-20261206T013838`) pour que le journal soit réel ; c'est nommé, pas caché.
8. **T38-10 ne revalide pas LA7.** Il vérifie l'implantation de l'organe, pas les 86,8 % de S37.
9. **Une graine (42),** un monde S27, pas de campagne multi-graines.
10. **Aucun push GitHub.** Le commit est local ; le push attend un ordre explicite.
11. **Un test historique reste rouge** (`tests/test_lifecycle.py::test_birth`, 95 passed / 1 failed) : il est antérieur à S38, ne touche pas le chemin B4, et n'est pas masqué. Les dettes de structure (module `assembly.py` de 1 000 lignes, deux mémoires) sont nommées, pas corrigées dans cette session.

---

## 6. Budget et intégrité

- Budget : `data/lab/s38/budget.json`, **11 entrées**, toutes déclarées avant leur mesure, toutes exécutées. **Aucun total agrégé.**
- Journal : `data/lab/journal-fusions.json`, **1 entrée** de test HTTP, budget **159,370 ms** pour 2 000 ms déclarés.
- Génome : `ffa53e100c1d4f642a0290517d99f856` (inchangé).
- `brain.py` : 45 lignes ajoutées, uniquement B4 ; `diff-brain.patch` joint.
- `strict=False` dans `mycelia` : 0.
- Aucun poids externe, aucun téléchargement, aucun appel API.
- Commit de code : `1c81f97` (audits 1–2). Le commit de clôture est le dernier commit local, qui porte ce fichier ; `git log -1` donne son hash exact.

---

## 7. Audits

### Audit 1 — 2026-12-06

Scores de l'auditeur : SPEC 6/10, DESIGN 4/10, CORRECTNESS 5/10, QUALITY 4/10. Points corrigés :

| Point | Correction | Preuve |
|---|---|---|
| l'assemblage contenait un `Brain` au lieu d'en être un | `AssembledNumenia(Brain)` ; le cortex est rangé hors du registre `nn.Module` ; `engine.brain` renvoie `self` | T38-0 `assemblage_est_brain=true` ; `isinstance(engine, Brain)` |
| plancher qui lève laissait la greffe installée | `B4Registry.install` est fail-closed (`try/except BaseException`, retrait, historique, re-raise) | T38-0 `fail_closed=true` |
| serveur « prêt » avec plancher cassé | gate de démarrage : 1 418/1 418, 5/5 greffes vertes, sinon refus + défaut + sortie 1 | `scripts/s38_server.py` |
| budget d'entraînement hors T38-0 | T38-0 compte 16,845 s et 1 200 pas, temps de greffes conservé séparément | `t38_0.json` 17,324 s |
| T38-8 non rejouable, première mesure perdue | fait unique horodaté ; `premiere_mesure` reconstituée et nommée comme telle | `t38_8_serveur.py` |
| refus testé seulement par étiquette | branches rappel, plancher, écriture disque et delta vide en plus | `t38_6.json` 4 branches |
| transfert non transactionnel | rollback mémoire + hash + troncature du delta si `save_fused` échoue | branche `ecriture` de T38-6 |

Non retenus, car dettes de structure sans effet sur le contrat S38 : découpage de `assembly.py` en trois modules, fusion de `EpisodicMemory` et `MemoryStore`, factorisation des trois helpers de test. Ils restent nommés comme dette dans la limite 11. Le test historique `tests/test_lifecycle.py::test_birth` reste rouge ; il est **antérieur à S38** et le noyau n'est pas sur ce chemin (les 45 lignes B4 sont hors `forward`).

### Audit 2 — 2026-12-06

Scores : SPEC 6/10, DESIGN 4/10, CORRECTNESS 4/10, QUALITY 4/10. L'auditeur a confirmé les corrections de l'audit 1 et trouvé trois défauts de contrat supplémentaires, tous corrigés :

| Point | Correction | Preuve |
|---|---|---|
| plancher retournant `None` laissait la greffe installée | `B4Registry.install` vérifie `isinstance(floor, dict)` avant `.get`, retire, historise et lève `TypeError` | T38-0 `none_floor_fail_closed=true` |
| `je m’appelle Alex` (apostrophe `’`) n'était pas appris | normalisation `’`/`‘` vers `'` dans `parse_facts` avant les motifs | T38-4 9/9, fait typographique appris et rappelé avec origine |
| fusion à delta vide marquée `fusionnee` | `preflight` exige `delta_non_vide` ; `commit` refuse à 0 connexion et note le défaut | T38-6 branche `vide` : refusée, 0 transfert, original intact |
| refus après copie candidate sans défaut noté | `record_defect` ajouté dans la branche `post["tenu"] == False` | code + branche `rappel`/`ecriture` |
| gate serveur non exercé en échec | `startup_gate` extrait en fonction pure, testé avec plancher 1 417 et 4/5 greffes | T38-0 `gate_refuses=true` |
| production à 2 fusions alors que `verdicts.md` en annonçait 1 | remise à zéro explicite, un seul T38-8 final | journal 1 entrée, mémoire fusionnée 1 connexion, T38-8 0,428 s |

**Ce qui reste, nommé et non masqué :** `Brain.forward` n'est toujours pas la frontale qui produit la réponse ; `AssembledNumenia` est un `Brain` qui porte le noyau et délègue au cortex, mais le noyau sparse n'est pas un étage de la génération. C'est une limite d'architecture de S38, pas un bug caché : le noyau garde le plancher et l'identité, le cortex produit la langue. Les dettes de structure (module de 1 040 lignes, deux mémoires, helpers de test dupliqués) restent nommées. Le test historique `test_birth` reste rouge, antérieur à S38.

### Audit 3 — 2026-12-06

Scores : SPEC 6/10, DESIGN 4/10, CORRECTNESS 5/10, QUALITY 4/10. L'auditeur a confirmé les corrections des audits 1–2 et relevé trois défauts de livraison, corrigés ici :

| Point | Correction | Preuve |
|---|---|---|
| `verdicts.md` nommait `S38-commissaire` alors que la production contient `S38-20261206T013838` | identité réelle reportée dans le tableau et la limite 7 | journal 1 entrée, mémoire fusionnée 1 connexion |
| budgets de T38-1/2/3/5/7/9 périmés | les 11 budgets sont recopiés du `budget.json` de la dernière exécution : 17,324 / 0,191 / 0,342 / 0,554 / 0,775 / 0,399 / 1,934 / 0,849 / 0,428 / 0,368 / 0,202 s | table §1 |
| hash de commit absent et working tree sale après la suite | hash de code `1c81f97` inscrit ; le commit de clôture porte ce fichier et les 11 JSON de mesure ; plus aucune modification suivie après lui | `git status` final |

Les défauts des audits 1–2 sont ajoutés à `defauts-instrument.json` (7 entrées, aucune effacée). La reconstitution `premiere_mesure` de T38-8 reste déclarée comme reconstitution, pas comme JSON original. `pytest -q` reste à **95 passed / 1 failed** (`test_lifecycle.py::test_birth`, antérieur). Les trois limites d'architecture restent : frontale sparse hors génération, module de 1 040 lignes, deux mémoires ; elles ne sont pas maquillées en succès.
