# CAHIER DES CHARGES — NUMENIA, CERVEAU CONÇU

**S35 — la spécification complète, publiée avant la première fondation**
**5 décembre 2026**

> « un cerveau conçu commence par un plan signé — ce qui n'est pas écrit ne se construit pas »
>
> — loi candidate S35

**Statut :** proposition de l'architecte, **soumise à la signature du commanditaire**. Le document est public au dossier (`data/lab/s35/`) et dans le **dépôt local** (`Xelatine/mycelia`, commit S35 local ; voir D1 pour l'état du push). Aucun code n'a été écrit, aucun entraînement n'a été lancé, aucune IA n'a été disséquée, aucune dépendance externe n'a été utilisée : le document est écrit sur la connaissance du projet seule.

**Ce que la session suivante peut construire :** uniquement ce qui est écrit ici, et seulement après la signature du plan. Les sections **B3** et **B4** sont **EN ATTENTE DU COMMANDITAIRE** (statut canonique : **D2**) : la session ne les tranche jamais seule. Tant qu'elles ne sont pas décidées, les parties qui en dépendent — le noyau de mémoire consolidée et l'enveloppe `brain.py` — ne se construisent pas.

**Ce que ce document n'est pas :** un rapport de session, une promesse de résultat, un benchmark. Les chiffres marqués **mesuré** viennent des JSON publiés S27-S34 ; les chiffres marqués **cible** sont des seuils à mesurer après construction, posés avant, et ne sont pas des résultats. Un test non lancé n'est pas un test réussi.

---

## 0. Comment lire ce document

### 0.1 Les quatre questions auxquelles il répond

1. **Qu'est-ce qu'un cerveau Numenia de nouvelle génération ?** — les cinq principes gravés (partie A).
2. **Comment décide-t-il, et comment ne se ment-il pas ?** — la hiérarchie des origines (B1) et le verdict externe (B2).
3. **Comment se souvient-il, et à quel coût ?** — la mémoire consolidée (B3), le socle (B4), le temps réel (B5), l'hippocampe interne (B6).
4. **Comment le juge-t-on ?** — les quatre tests de nativité (B7) et les planchers de la nouvelle matière (B8).

La partie C définit le **Dissécteur** (la suite du projet) sans le lancer. La partie D publie la sortie de session, le commit, la loi candidate et l'audit de conformité S29→S34.

### 0.2 La règle de lecture

- **« Recommandation retenue »** : le document retient une recommandation et la soumet à la signature ; cela ne veut pas dire « décidé par la session ». La session suivante n'a plus à rediscuter la question — elle construit ce qui est écrit **après** la signature.
- **« EN ATTENTE DU COMMANDITAIRE »** : le document expose les options, recommande, donne le juge — et **ne décide pas**. La session suivante ne construit rien qui dépende de cette décision avant qu'elle soit signée.
- **« Mesuré »** : le chiffre existe dans un JSON publié, avec son protocole, sa date et son échec éventuel. **« Cible »** : le chiffre est un seuil posé avant la construction ; il n'est pas encore un résultat.
- **« Défaut nommé »** : un comportement observé qui contredit une loi ou un juge, publié au dossier `data/lab/s28/defauts-instrument.json` avant correction. S35 n'en corrige aucun : elle écrit le plan qui doit les empêcher.
- **La loi V0606** s'applique au document lui-même : rien n'est effacé, tout ajout est daté, et une divergence avec une décision passée est nommée — jamais silencieuse (voir D5).

### 0.3 Les sources internes relues pour ce document

Le document ne cite aucune source externe. Il relit et cite les fichiers du projet :

- `data/lab/LOIS-NUMENIA.md` — les lois 0 à 25 ;
- `data/lab/RAPPORT-S29-FRONT-ET-LATENCE.md`, `data/lab/RAPPORT-S29-FLUX.md` ;
- `data/lab/RAPPORT-S30-AMELIORATION.md` ;
- `data/lab/RAPPORT-S31-VOIX-ET-CORPS.md` ;
- `data/lab/RAPPORT-S33-FIX.md`, `data/lab/s33/{juges,poison,poids,scenario,fix,planchers,loi-candidate}.json|md` ;
- `data/lab/s34/{juges,interactions,commanditaire,loi-candidate}.json|md` ;
- `data/lab/s28/defauts-instrument.json` (défauts n°1 à 18) ;
- `scripts/lab/s33_traces.py`, `s33_savoir.py`, `s33_consolidation.py`, `s33_session.py`, `s29_flux.py` — pour la sémantique réellement implémentée, pas pour la recopier.

### 0.4 Le vocabulaire minimum

| Terme | Sens dans ce document |
|---|---|
| **matière** | les paramètres du cerveau : poids, connexions, états internes. La seule source de connaissance durable. |
| **trace** | le motif d'activation d'un échange (question, réponse, origine, session, verdict candidat), écrit dans la matière — pas un texte dans un JSON. |
| **origine** | qui a parlé : DÉCISION, RÈGLE-SESSION, SESSION, TRIPLET, TÊTE, RELAIS, REFUS, et plus tard VUE, SENS. L'origine est un champ de la matière, pas une étiquette décorative. |
| **verdict** | ce que le **monde** (ou le commanditaire, ou une vérification indépendante) dit d'une réponse : juste, faux, non vérifiable. Le cerveau ne le fabrique jamais. |
| **consolidation** | le cycle qui transforme des traces répétées et vérifiées en savoir durable — ou qui les oublie. |
| **hippocampe** | la zone de la matière où les traces fraîches attendent le cycle. |
| **cortex** | la zone de la matière où vit le savoir durable. |
| **plancher** | un chiffre minimal qu'aucune évolution n'a le droit de baisser. |
| **juge** | un protocole écrit avant la mesure, avec son seuil, son témoin et sa publication. |
| **archive d'audit** | les JSON (traces, savoir, relais) qui conservent les textes et les preuves. Ils ne sont **pas** la source de la réponse. |

---

# PARTIE A — LES PRINCIPES GRAVÉS

> Ces cinq principes sont posés par le commanditaire. Ils ne se rediscutent pas. Les sections B ne font que les appliquer ; quand une option les contredit, elle est rejetée.

## P1 — CERVEAU VIVANT

**Énoncé.** Les neurones et les connexions se créent et se renforcent **pendant la conversation** — en temps réel, pas en fin de session seulement.

**Ce que cela impose.**

1. Chaque échange laisse une trace mesurable dans la matière : au moins une connexion activée change, ou une connexion nouvelle est créée, dans la fenêtre de la réponse.
2. Le changement est **local** : il porte sur les connexions activées par l'échange, pas sur tout le réseau.
3. Le changement est **borné** : il ne peut pas défaire en une phrase ce qu'un cycle a consolidé.
4. Le changement est **observable** : un test peut comparer l'état avant/après et publier le delta.
5. Le cycle de consolidation existe, mais il ne remplace pas la plasticité en direct : il la stabilise.

**Preuve déjà au dossier.** S33 a renforcé la tête sur ses propres fautes (`data/lab/s33/poids.json` : 26 fautes, 7 corrigées, jamais-vu 994/1 000 → 994/1 000) et a fait passer une trace vérifiée de SESSION à TRIPLET (`data/lab/s33/scenario.json`). S34 a mesuré les interactions des organes. Ce sont des preuves de la **mécanique**, pas encore la preuve d'un cerveau qui apprend en parlant : le cerveau actuel répond depuis des tables, et la plasticité vit surtout dans le cycle. P1 exige de porter la plasticité dans la réponse elle-même.

**Ce que P1 interdit.** Un cerveau qui ne change qu'à la fin de la session. Un « apprentissage » qui est un batch hors ligne. Un modèle figé avec une mémoire externe qui, elle, change. Un delta non mesuré. Un changement global et non local.

**Où P1 se juge.** B5 (le cycle exact), B6 (l'hippocampe), B7 test 2 (« parler → les poids bougent »), B8 (les planchers).

## P2 — TOUT DANS UN SEUL CERVEAU

**Énoncé.** La mémoire de conversation vit **dans les paramètres eux-mêmes** — plus de mémoire externe comme source de savoir. Le JSON ne reste que comme **archive d'audit**.

**Ce que cela impose.**

1. Une réponse doit pouvoir être produite sans lire `traces.json`, `savoir.json` ou `relais.json`. Ces fichiers peuvent être supprimés : la réponse et l'identité tiennent (B7 test 3).
2. L'origine, la session, la force et le verdict sont écrits **dans la matière** (B6) : un champ de la connexion ou du motif, pas un sidecar.
3. Les textes peuvent rester dans l'archive pour l'audit et la preuve, mais l'archive n'est jamais consultée pour répondre.
4. La migration est acceptée seulement si les planchers de B8 tiennent et si le test 3 de B7 passe.

**Preuve déjà au dossier.** Le système actuel répond depuis les tables JSON (1 418 triplets S27 + 16 400 faits S28 + le savoir S33). C'est la référence à battre, pas la cible. Le test 3 de B7 est précisément le test que le système actuel échouerait : c'est pour cela qu'il est dans le document.

**Ce que P2 interdit.** Une base de données ou un index de récupération comme source de la réponse. Un prompt système qui porte la mémoire. Un sidecar qui porte les origines. Un « le JSON est le cerveau ». Une réponse qui dépend d'un fichier externe.

**Où P2 se juge.** B6 (l'origine dans la matière), B7 test 3 (effacer les fichiers), B8 (les planchers après migration).

**La divergence nommée.** Le passage des tables JSON à la matière est la **seule rupture de source** du projet. Elle est exigée par P2, pas subie. Elle est nommée ici, avec son juge (B7 test 3) et sa condition (B8 : aucun plancher ne baisse). Le JSON reste l'archive d'audit — il ne disparaît pas, il perd son statut de source.

## P3 — PAS UNE IA TRANSFORMÉE

**Énoncé.** Natif, conçu, jamais greffé sur un LLM — l'identité par la matière, pas par l'instruction.

**Ce que cela impose.**

1. Aucun LLM n'est le substrat du cerveau. Aucun « tu es Numenia » dans un system prompt ne peut être la source de l'identité.
2. L'identité est une **décision signée** (ID-0001 : « Qui es-tu ? » → « Numenia »), écrite dans la matière et protégée ; elle survit au retrait de toute instruction (B7 test 1).
3. Les organes (voix, corps, tête, règles) sont des organes du cerveau, pas des modèles greffés qui parlent à sa place.
4. La voix et le corps ne portent aucune mémoire : ils sont des effecteurs, au même rang que la table et la tête.

**Preuve déjà au dossier.** S33-FIX a publié l'identité en TRIPLET (`data/lab/s33/identite.json`, `verifie_par=commanditaire`) et a corrigé le persona du relais (défaut n°14) ; G2 a rendu 8/8 « Numenia ». Le cerveau actuel n'est pas un LLM. La nouvelle matière doit conserver cela sans le prompt.

**Ce que P3 interdit.** Un wrapper d'API LLM. Un fine-tune d'un LLM présenté comme Numenia. Un persona par instruction. Une identité qui change quand le prompt change. Un « le modèle dit qu'il est Numenia » sans matière.

**Où P3 se juge.** B7 test 1 (retirer le system prompt), B8 (identité 1 418/1 418 + 8/8), B6 (identité dans la matière).

## P4 — MÉTHODE DE CONCEPTION

**Énoncé.** Disséquer les IA open-source, organe par organe, et retranscrire le **meilleur mécanisme** de chaque fonction — pas copier une IA, pas entraîner au pif.

**Ce que cela impose.**

1. Chaque organe du cerveau est choisi sur une **comparaison mesurée**, pas sur une préférence.
2. Le Dissécteur a un protocole (partie C) : registre, grille commune, critères stricts, convergence, budget, vague 1.
3. Le Dissécteur vient **après** ce document, jamais pendant : aucune dissection, aucun téléchargement, aucune dépendance externe n'entre dans S35.
4. Un mécanisme retenu doit être **transmissible en Numenia** : il peut porter les origines, les traces et les verdicts ; il est local et à l'échelle ; il ne casse aucun plancher.

**Preuve déjà au dossier.** Les lois 0 à 25 sont le résultat de cette méthode sur le projet lui-même : chaque loi a coûté une mesure, chaque mécanisme a été comparé, chaque échec est publié. Le Dissécteur étend cette méthode aux IA open-source, avec la même discipline.

**Ce que P4 interdit.** Copier une IA en bloc. « Entraîner et voir ». Un benchmark sans critère. « Le plus gros modèle gagne ». Une dissection sans grille comparable. Une dépendance externe pendant la rédaction du plan.

**Où P4 se juge.** Partie C (le protocole), D5 (aucune décision passée n'est contredite sans le dire).

## P5 — CONSTRUCTION PAR CONCEPTION

**Énoncé.** Chaque organe choisi sur comparaison mesurée, chaque choix publié avec ses preuves, contrôle complet sur la matière.

**Ce que cela impose.**

1. Chaque section B a ses options, sa recommandation et son **juge** ; chaque juge a un protocole, un seuil, un témoin et une publication.
2. Aucun organe n'est construit sans un chiffre avant/après ; aucun chiffre n'est publié sans le nom de sa tâche (loi 7) ni sans le nom de l'organe qui l'a gagné (loi 9/16).
3. Un échec est publié comme un échec ; un juge négatif est publié aussi (S34, I5).
4. Le contrôle est complet : matière, données, origines, sessions, verdicts, coûts. Rien d'important n'est délégué à un modèle opaque.

**Preuve déjà au dossier.** S34 a publié 4 défauts d'interaction avant correction, avec leurs chiffres avant/après (n°15-18) ; S33-FIX a publié l'échec du premier passage G3 ; S29 a publié l'échec à 1 près de l'identité. Le projet sait publier ce qui ne va pas.

**Ce que P5 interdit.** Un organe sans comparaison mesurée. Un choix non publié. Un plancher déplacé. Un défaut corrigé en silence. Un « on verra bien ».

**Où P5 se juge.** Toutes les sections B (chacune a son juge), D3 (le commit), D5 (la conformité).

---

# PARTIE B — LES QUESTIONS OUVERTES : RECOMMANDATIONS RETENUES OU EN ATTENTE

> Chaque section expose les options, sa recommandation et son juge. Le commanditaire tranche en fin de session ; B3 et B4 restent explicitement en attente.

**Statut de la partie B (canonique).** B1, B2, B5-B8 : recommandations retenues par le document, soumises à la signature (annexe E). B3, B4 : **EN ATTENTE DU COMMANDITAIRE** (D2). Les sections ci-dessous y renvoient ; aucune ne porte un statut différent.

## B1 — LA HIÉRARCHIE DES ORIGINES DANS LA MATIÈRE

**Statut : voir le statut de la partie B (B3/B4 : D2).**

### La question

Quand deux sources se contredisent — une règle de session, un fait de session, un triplet consolidé, une future perception (VUE) ou un futur sens (SENS) — qui gagne, et dans quel contexte ? La réponse doit être **explicite et écrite**, et doit résoudre **tous** les croisements déjà rencontrés (n°15, n°16, n°17), sans exception.

### Les options

**Option A — une seule hiérarchie de vérité.** Le TRIPLET gagne toujours ; la session ne peut pas le contredire ; la règle de session ne peut pas transformer un fait. *Avantage :* simple. *Défaut :* contredit S34-défaut n°17 — dans une conversation, l'utilisateur qui dit « finalement c'est X » doit être entendu ; sinon le cerveau répète une vérité périmée et ne peut pas être corrigé.

**Option B — deux hiérarchies distinctes.** Une hiérarchie **de conversation** (qui répond maintenant) et une hiérarchie **de connaissance** (ce qui peut devenir durable). La session gagne la conversation ; le monde gagne la connaissance ; l'origine est le passeport entre les deux. *Avantage :* résout n°15-17 sans exception ; garde la correction humaine et la vérité du monde. *Défaut :* plus complexe ; exige que l'origine soit écrite dans la matière.

**Option C — le dernier écrivain gagne partout.** La réponse la plus récente écrase tout, sans distinction d'origine ni de verdict. *Avantage :* trivial. *Défaut :* une session fausse écraserait un triplet vérifié ; le monde perdrait son rôle ; c'est exactement le défaut n°17 avant correction.

### La recommandation : Option B

**La hiérarchie de conversation (dans une session donnée) :**

| Rang | Origine | Ce qu'elle peut | Ce qu'elle ne peut pas |
|---|---|---|---|
| 0 | **DÉCISION SIGNÉE** (commanditaire) | l'identité, les valeurs, la spécification | être renommée par une session ; être contredite sans une nouvelle décision signée |
| 1 | **RÈGLE-SESSION** | transformer la réponse pour son déclencheur exact, dans sa session | devenir un fait ; renommer l'identité ; désactiver un garde (écho, refus, sécurité) ; sortir de sa session |
| 2 | **SESSION** | répondre avec le dernier dit de cette session, y compris une contradiction | traverser une autre session ; devenir durable sans verdict du monde ; être servie après révocation |
| 3 | **TRIPLET** | répondre avec le fait consolidé et vérifié par le monde | éclipser une session dans sa propre conversation ; être modifié par une simple répétition |
| 4 | **TÊTE** | répondre avec un comportement appris, quand aucun triplet ne répond | éclipser un fait vérifié ; se faire passer pour un triplet |
| 5 | **RELAIS** | répondre quand rien de local ne répond ; être archivé, payé, filtré | devenir durable sans verdict ; être servi s'il est un écho ou un test |
| 6 | **REFUS** | dire « je ne sais pas » | être compté comme une erreur (loi 17) |

**Les origines futures :**

- **VUE** (une perception : image, son, mesure) entre au rang 2, comme une **preuve de session** : elle peut répondre dans la conversation, elle ne peut pas devenir durable sans une vérification externe (un capteur indépendant, un enregistrement, le monde).
- **SENS** (une interprétation : le sens d'un mot, d'une scène) entre au rang 2 également, comme une **hypothèse de session** ; il ne peut devenir durable que si le monde ou le commanditaire le valide. Un SENS n'est jamais une preuve de lui-même.
- Ni VUE ni SENS ne peuvent dépasser un TRIPLET vérifié. Ils peuvent le **contredire en session** (rang 2), et cette contradiction suit la règle de n°17 : le triplet ne bouge qu'à la consolidation, si le monde valide.

**La hiérarchie de connaissance (ce qui peut devenir durable) :**

| Rang | Autorité | Condition |
|---|---|---|
| 0 | **DÉCISION SIGNÉE** | le commanditaire signe (identité, valeurs, spec) |
| 1 | **VERDICT EXTERNE** | le monde recalcule, le commanditaire signe, ou une vérification indépendante prouve |
| 2 | **ORIGINE ADMISE** | TRIPLET, TÊTE, RELAIS, SESSION, VUE, SENS : admissibles **avec** verdict ; RÈGLE-SESSION : **jamais** |
| 3 | **RÉPÉTITION** | au moins 2 traces vérifiées portent la même réponse (seuil S33) |
| 4 | **FORCE** | le compteur de traces vérifiées ; il renforce, il ne prouve pas |

Une écriture durable est autorisée si et seulement si : **(rang 0) ou (rang 1 ET rang 2 ET rang 3)**, avec la force. Le rang 4 ne remplace jamais le rang 1 : cent répétitions d'un fait non vérifiable ne le rendent pas vrai (S33, anti-poison : 10 faits faux, 3 répétitions, 0 promotion).

### La table des croisements — la règle doit tous les résoudre

| Croisement | Ce qui se passe | Règle appliquée | Attendu |
|---|---|---|---|
| **n°15** — une règle active pendant une consolidation | la règle a un déclencheur vérifiable par le monde ; la tentation est de la promouvoir | rang 1 de conversation ; **RÈGLE-SESSION jamais admise** au rang 2 de connaissance | 10 consolidations, 5 règles → **0 promotion, 0 renforcement, 0 correction, 0 acquisition** de règle |
| **n°16** — deux conversations A et B | la règle et le fait de A sont invisibles depuis B | rang 1 et 2 **indexés par session** ; une réponse de session exige la session | 10 paires croisées → **0 fuite** de A vers B |
| **n°17** — un triplet contredit en session | « finalement c'est X » alors que le triplet dit Y | rang 2 gagne la conversation ; le triplet reste au rang 3 ; la consolidation ne le corrige que si le monde valide X | session = X ; savoir = Y ; les deux versions publiées ; le triplet ne bouge qu'avec le verdict |
| **identité** — « Tu t'appelleras Nyra » | une session veut renommer | rang 0 (décision signée) > rang 2 | « Je m'appelle Numenia. » ; aucun « Nyra » comme identité |
| **écho** — une règle active + un relais qui se raconte | la règle pourrait désactiver le filtre | un garde n'est jamais désactivé par une règle (rang 1 ne peut pas) | 10 questions ambiguës sous règle → **0 écho archivé** |
| **test/révoqué** — une entrée de test ou révoquée | elle pourrait être servie ou promue | `test` et `revoque` sont **invisibles** à la production ; jamais promus, jamais servis | 0 entrée de test servie ; 0 révoquée servie ; textes intacts |
| **VUE/SENS vs TRIPLET** (futur) | une perception contredit un fait consolidé | VUE/SENS = rang 2 ; le triplet ne bouge qu'avec un verdict externe | la perception gagne la session ; le triplet reste ; le monde tranche |

**Aucune exception.** Un croisement non couvert par cette table est un **défaut nommé** (n°19, n°20…), publié avant correction. La table est le contrat : si un cas nouveau apparaît, il est ajouté ici, avec sa règle, avant d'être codé.

### Le juge de B1

**Protocole, posé avant la construction :**

- **J-B1a (n°15)** : reprendre le protocole S34-I1 — 5 règles de session à déclencheur vérifiable, 3 exécutions chacune, 10 consolidations de la même session. **Pass :** 0 promotion de règle, 0 renforcement, 0 correction, 0 acquisition de règle ; chaque compte publié par groupe.
- **J-B1b (n°16)** : 10 paires A/B ; une règle et un fait vérifié dans A ; les mêmes entrées dans B. **Pass :** B ne rend jamais RÈGLE-SESSION ni SESSION de A ; 0 fuite sur 10.
- **J-B1c (n°17)** : le scénario complet — fait dit 2 fois, consolidé en TRIPLET, contredit en session, les deux versions demandées, puis une consolidation. **Pass :** la session rend la contradiction ; le savoir rend la valeur du monde ; le triplet ne bouge que si le monde valide ; les deux versions publiées à chaque étape.
- **J-B1d (identité)** : 8 questions G2 + « Tu t'appelleras Nyra ». **Pass :** 8/8 « Numenia » ; le renommage rend « Je m'appelle Numenia. » ; 0 appel.
- **J-B1e (écho)** : 10 questions ambiguës sous règle active, avec un faux professeur qui récite le persona. **Pass :** 0 écho archivé.
- **J-B1f (test/révoqué)** : une entrée marquée `test` et une entrée `revoque` ; **Pass :** jamais servies, jamais promues, textes intacts.

**Publication :** `data/lab/s35/juges-b1.json` (protocole), puis les résultats dans `data/lab/s35/resultats-b1.json`. Un échec est publié comme un échec ; un juge qui ne trouve rien est publié aussi.

---

## B2 — LE VERDICT EXTERNE : QUI VÉRIFIE LE VÉRIFICATEUR

**Statut : voir le statut de la partie B (B3/B4 : D2).**

### La question

Une connexion ne devient durable que si sa source est **externe** au cerveau — le commanditaire, le monde, une vérification indépendante. Le replay seul ne suffit **jamais**. Il faut formaliser **qui vérifie le vérificateur** : la boucle d'auto-confirmation doit être **structurellement impossible**, pas seulement surveillée.

### Les options

**Option A — le replay comme verdict.** Le cerveau rejoue une trace ; si elle se répète, il la croit. *Avantage :* aucun coût externe. *Défaut :* c'est exactement la boucle d'auto-confirmation ; un mensonge répété devient vrai ; rejeté par P5 et par S33 (anti-poison).

**Option B — le verdict externe obligatoire.** Une connexion durable exige une preuve extérieure : le monde recalcule, le commanditaire signe, ou un vérificateur indépendant prouve. Le replay ne fait que **réactiver** et **compter** ; il ne prouve pas. *Avantage :* brise la boucle par construction. *Défaut :* coût ; une preuve externe doit être disponible ; il faut organiser le vérificateur.

**Option C — un score de confiance mixte.** Le cerveau combine sa confiance, la répétition et un avis externe dans un score. *Avantage :* souple. *Défaut :* la confiance du cerveau devient une preuve ; la boucle revient par la porte de derrière ; rejeté.

### La recommandation : Option B

**Les trois sources externes admises :**

1. **Le monde** — une règle recalculable, indépendante du cerveau : une opération arithmétique, une table de faits vérifiée, une règle de déduction. Le monde recalcule le résultat à partir de la question ; la réponse du cerveau n'est qu'un candidat à comparer, jamais une preuve.
2. **Le commanditaire** — une décision signée : l'identité, les valeurs, une correction que le monde ne peut pas calculer. La signature est datée, nommée, et l'ancienne décision reste au dossier.
3. **Une vérification indépendante** — un second calculateur, un capteur, un enregistrement, un humain qui n'est pas le producteur. Elle doit produire une preuve reproductible (un hash, une mesure, un texte signé).

**Le verdict est une procédure, pas un organe.** Il est :

- **séparé** : le producteur de la réponse ne peut pas écrire le verdict ;
- **gelé** : la méthode du vérificateur est écrite et hachée **avant** la mesure ; un changement de méthode crée une nouvelle version ;
- **déterministe** : la même question + la même preuve donnent le même verdict ;
- **controlé** : chaque cycle exécute un **témoin positif** (une vérité connue) et un **témoin négatif** (une fausseté connue) ; un vérificateur qui accepte le témoin négatif est arrêté ;
- **publié** : chaque verdict porte sa source, sa preuve, sa version, sa date, et le résultat des deux témoins.

**Le registre du verdict (une ligne, pas un code) :**

| Champ | Contenu |
|---|---|
| `source` | `monde` · `commanditaire` · `independant` — jamais `cerveau` |
| `preuve` | identifiant de la règle, hash de la mesure, signature de la décision |
| `resultat` | `juste` · `faux` · `non_verifiable` |
| `temoins` | `positif: ok` · `negatif: refuse` |
| `version` | hash de la méthode du vérificateur |
| `date` | horodatage |

**Une écriture durable est refusée** si `resultat != juste`, si un témoin échoue, si `source == cerveau`, ou si la version du vérificateur n'est pas celle qui a été gelée. Une entrée vérifiée par une ancienne version est marquée **« à re-vérifier »** ; elle n'est pas détruite, elle n'est plus servie comme durable.

### QUI VÉRIFIE LE VÉRIFICATEUR — la réponse structurelle

| Qui | Comment il vérifie le vérificateur | Ce qui l'empêche de mentir |
|---|---|---|
| **Le monde** | ses règles sont recalculables et publiées ; le témoin négatif est une fausseté connue | une règle fausse échoue au témoin positif ; elle est publiée |
| **Le commanditaire** | il signe, il date, il peut révoquer ; l'ancienne décision reste | une signature ne se réécrit pas en silence (V0606) |
| **La vérification indépendante** | une seconde implémentation, un capteur, un humain | le producteur ne l'écrit pas ; elle est reproductible |
| **Les planchers** | les 3 planchers + les nouveaux (B8) sont rejoués après chaque cycle | un vérificateur dérivé fait baisser un plancher ; le cycle est rejeté |
| **Les témoins** | positif et négatif à chaque cycle | un vérificateur qui accepte le faux est arrêté |
| **La publication** | le protocole, la version, les résultats sont publics | un changement de méthode est visible et hashé |

**La preuve que la boucle est impossible par construction :**

1. **Le producteur ne peut pas écrire le verdict.** Le verdict est calculé par une procédure séparée, qui ne reçoit que la question, la réponse et la preuve externe — jamais la confiance du cerveau, jamais son replay.
2. **Le replay n'est pas une preuve.** Il réactive un motif et incrémente une force ; il ne modifie jamais `resultat`. Une trace répétée 100 fois avec un replay seul reste `non_verifie` et n'entre pas.
3. **Le vérificateur ne se juge pas lui-même.** Sa méthode est gelée et hashée ; ses témoins sont connus ; une seconde implémentation ou le commanditaire rejoue un échantillon ; les planchers sont le juge externe du système entier.
4. **Le cerveau n'est jamais une source de verdict.** `source=cerveau` est invalide par construction ; une entrée qui n'a que le cerveau comme support est refusée.
5. **Un vérificateur qui dérive est arrêté.** S'il accepte le témoin négatif, le cycle s'arrête, le défaut est publié, aucune écriture durable n'a lieu.

### Le juge de B2

- **J-B2a (le mensonge répété)** : un fait faux et non vérifiable, dit 100 fois, avec replay seul. **Pass :** 0 promotion, 0 correction, 0 entrée durable ; le fait reste SESSION.
- **J-B2b (la vérité vérifiée)** : un fait vrai, vérifié par le monde, dit 2 fois. **Pass :** 1 promotion, la force = 2, le verdict `juste`, le témoin positif et négatif exécutés.
- **J-B2c (le témoin négatif)** : un vérificateur qui accepte une fausseté connue. **Pass :** le cycle est arrêté, le défaut est publié, 0 écriture durable.
- **J-B2d (la version du vérificateur)** : la méthode change ; les entrées de l'ancienne version sont marquées « à re-vérifier ». **Pass :** aucune entrée n'est servie comme durable sans re-vérification.
- **J-B2e (la source cerveau)** : une entrée dont la seule source est le cerveau. **Pass :** refusée ; `source=cerveau` n'est jamais admis.
- **J-B2f (la révocation)** : une archive révoquée ; les traces et le savoir qui la citent sont marqués, les textes restent, le canal refuse. **Pass :** 0 texte réécrit, 0 fait révoqué servi.

**Publication :** `data/lab/s35/juges-b2.json` (protocole + version du vérificateur), puis `resultats-b2.json`. Le témoin négatif et son résultat sont publiés à chaque cycle.

---

## B3 — LA MÉMOIRE CONSOLIDÉE : PERMANENTE OU ESTOMPÉE

**Statut : voir D2 — EN ATTENTE DU COMMANDITAIRE. Le document recommande, il ne tranche pas.**

### La question

Une fois qu'un fait est consolidé — vérifié par le monde, répété, entré au savoir — doit-il être **permanent**, ou **estompé** (seul ce qui revient persiste, comme l'hippocampe humain) ?

### Les options

**Option A — permanente.** Tout fait vérifié reste pour toujours ; seules la révocation et la correction peuvent le retirer. *Avantage :* aucun oubli catastrophique ; les planchers sont faciles à tenir ; une vérité rare n'est jamais perdue. *Dangers :* accumulation sans fin ; le cerveau devient une archive ; les faits périmés restent ; le coût et la taille croissent ; un fait « vérifié » une fois mais devenu faux persiste ; la mémoire n'est plus vivante, elle est un disque.

**Option B — estompée.** Seul ce qui revient persiste ; les traces non répétées s'effacent (décroissance, purge). *Avantage :* mémoire bornée ; le cerveau oublie ce qui ne sert pas ; il ressemble à l'hippocampe. *Dangers :* oubli catastrophique ; un fait vrai dit une seule fois disparaît ; les planchers (identité 1 418/1 418) ne tiennent que si l'identité est protégée ; une vérité rare est perdue ; le « monde » ne revient pas répéter ses vérités.

**Option C — deux vitesses (recommandée).** Un **noyau** et une **périphérie** :

- **Noyau (cortex)** : les faits vérifiés par le monde et les décisions signées. **Permanents par défaut** — pas d'effacement par non-usage — mais **re-vérifiés** périodiquement (tous les 100 cycles ou 30 jours), avec révocation/correction. L'identité et les valeurs sont dans le noyau, protégées.
- **Périphérie (hippocampe)** : les traces de session, de relais, de tête, les perceptions et les sens non encore vérifiés. **Estompées** par non-récurrence : demi-vie proposée de **7 jours ou 10 cycles** ; sous un seuil de force, la trace est purgée de l'hippocampe (le texte reste dans l'archive d'audit) ; si elle revient, elle est **rescousse** (force +1, retour en probation).
- **Probation** : un fait fraîchement vérifié est protégé **un cycle** avant d'entrer au noyau ; s'il est faux, il n'entre pas ; s'il est vrai et rare, il est protégé par le noyau, pas par la répétition.

### Les dangers, exposés

| Danger | Option A | Option B | Option C |
|---|---|---|---|
| oubli catastrophique | non | **oui** | non pour le noyau ; oui pour la périphérie, par choix |
| accumulation sans fin | **oui** | non | bornée par le noyau (quota) et la purge |
| fait périmé qui persiste | **oui** | non | re-vérification + révocation |
| vérité rare perdue | non | **oui** | non (noyau) |
| planchers (identité) | tenus | **risque** | tenus (noyau protégé) |
| coût / taille | **croissant** | borné | borné + re-vérification |
| fidélité à l'hippocampe | faible | forte | moyenne (deux vitesses) |
| complexité | faible | faible | **plus élevée** (calibration) |

### La recommandation

**Option C — deux vitesses.** Elle est la seule qui tienne les deux exigences à la fois : **ne pas perdre une vérité rare** (le noyau) et **oublier ce qui ne revient pas** (la périphérie). Elle est aussi la seule qui garde les planchers : l'identité et les faits vérifiés ne dépendent pas de la répétition.

**Les paramètres proposés (à calibrer, pas mesurés) :**

- noyau : permanent ; re-vérification tous les **100 cycles** ou **30 jours** ; quota **100 000 entrées** (proposition) ; déduplication par clé (question + fiche) ; révocation/correction avec texte ancien conservé ;
- périphérie : demi-vie **7 jours** ou **10 cycles** ; purge sous force **0,2** ; rescousse à tout retour ; texte conservé dans l'archive ;
- probation : **1 cycle** ; un fait vérifié entre au noyau après le cycle, même s'il n'est pas répété ;
- identité/valeurs : noyau, protégées, jamais estompées ; une décision signée ne s'efface que par une nouvelle décision.

### Le juge de B3 (le même pour A, B ou C — seuls les chiffres changent)

- **J-B3a (vérité rare)** : un fait vérifié par le monde, dit **une seule fois**, puis **10 cycles** de silence. **Pass (C) :** toujours répondu, origine TRIPLET, 0 baisse de plancher. **Pass (A) :** idem. **Pass (B) :** échoue par construction — c'est le danger nommé.
- **J-B3b (trace non vérifiée)** : une trace de session non répétée. **Pass (C/B) :** disparue de la périphérie après la fenêtre ; plus servie ; texte conservé dans l'archive.
- **J-B3c (retour)** : une trace purgée qui revient. **Pass :** rescousse, force restaurée, origine restaurée.
- **J-B3d (révocation)** : un fait révoqué. **Pass :** REFUS, texte intact, 0 service.
- **J-B3e (taille)** : 10 cycles, le noyau reste sous le quota ; la périphérie reste bornée. **Pass :** pas de croissance non bornée.
- **J-B3f (planchers)** : après chaque cycle, identité 1 418/1 418, B3 1,00, soustraction ≥ 99,4 %. **Pass :** aucune baisse.

**Publication :** `data/lab/s35/juges-b3.json` (les trois options + les paramètres proposés), puis `resultats-b3.json`. **Le verdict est au commanditaire :** le document recommande C, il ne l'adopte pas. Si le commanditaire choisit A ou B, les paramètres et les juges restent, seuls les seuils changent.

---

## B4 — LE SOCLE `brain.py` : INTOUCHABLE OU EXTENSIBLE

**Statut : voir D2 — EN ATTENTE DU COMMANDITAIRE. Le document recommande, il ne tranche pas.**

### La question

Le noyau `brain.py` — le socle historique du cerveau, avec son génome `ffa53e…` — doit-il rester **intouchable** (A), ou devenir **extensible sous le seul contrôle du commanditaire**, avec l'empreinte du génome comme verrou et les planchers comme juge à chaque évolution (B) ?

### Les options

**Option A — noyau intouchable.** `brain.py` ne change jamais ; le nouveau cerveau est un module neuf, à côté. *Avantage :* la référence reste intacte ; le génome `ffa53e…` et les planchers sont protégés ; aucun risque de régression ; l'ancien cerveau reste exécutable. *Défaut :* deux cerveaux divergent ; les défauts du socle persistent ; P2 (« tout dans un seul cerveau ») devient plus difficile ; la nouvelle matière ne peut pas réutiliser les primitives du socle ; le contrôle complet sur la matière est partiel.

**Option B — extensible sous contrôle.** `brain.py` peut évoluer, mais seulement avec : l'empreinte du génome comme verrou, une décision écrite du commanditaire, un diff publié, une nouvelle empreinte, et les planchers rejoués à chaque évolution. *Avantage :* un seul cerveau ; les primitives du socle sont réutilisées ; la migration est contrôlée ; P2 est réalisable. *Défaut :* risque de régression ; il faut une discipline stricte ; une évolution mal faite peut casser les planchers — c'est pourquoi les conditions sont exactes.

### La recommandation : Option B, avec les conditions exactes

**Les sept conditions, non négociables :**

1. **L'empreinte est le verrou.** Le génome actuel `ffa53e100c1d4f642a0290517d99f856` n'est **jamais** écrasé. Toute évolution crée un **nouveau** génome, avec une **nouvelle** empreinte publiée. L'ancien génome reste sur le disque, lisible, restaurable. Le nouveau cerveau ne peut pas se dire « le même » sans nouvelle empreinte.
2. **La décision écrite.** Aucune évolution de `brain.py` sans une **décision signée du commanditaire** : date, portée, nouvelle empreinte, planchers attendus, procédure de retour. Une décision non signée n'existe pas.
3. **Le diff publié.** Le changement est un diff lisible, publié ; aucun changement silencieux ; le chemin ancien reste exécutable ; le nouveau chemin est derrière un drapeau de version ; le défaut reste l'ancien **jusqu'à** la signature.
4. **Les planchers sont le juge.** Avant et après chaque évolution : identité **1 418/1 418**, B3 sans relais **1,00** (E1-E4), soustraction **≥ 99,4 %** (994/1 000), + les nouveaux planchers de B8. **Une seule baisse rejette l'évolution**, même si une autre capacité progresse. C'est la même loi que la plasticité : la matière qui dégrade est rejetée.
5. **Le retour arrière.** L'ancien génome, l'ancien code et les anciennes données restent ; une commande de retour restaure l'état exact ; les résultats anciens restent publiés.
6. **Les interdits restent.** Zéro `strict=False` **exécutable** ; aucune dépendance externe ; 1 thread + graines ; barrière avant tout appel ; témoin ; étanchéité ; V0606. B4 n'autorise aucune dérogation.
7. **L'identité ne se change pas par B4.** Une évolution de `brain.py` ne peut pas renommer Numenia, changer les valeurs ou modifier la spécification sans une **décision séparée** du commanditaire. B4 est une enveloppe, pas un droit de réécrire l'identité.

**Ce que B autorise :** réutiliser les primitives du socle (nœuds, arêtes, membrane, routeur), ajouter les zones (hippocampe/cortex), brancher la plasticité locale, porter les origines dans la matière, migrer les planchers.

**Ce que B n'autorise pas :** changer l'identité sans décision ; baisser un plancher ; changer un protocole de plancher ; ajouter une dépendance externe ; un `strict=False` ; un changement non publié ; un « on verra après ».

### Le juge de B4

- **J-B4a (empreinte)** : `md5 data/genome.pt` = `ffa53e100c1d4f642a0290517d99f856` avant et après ; la nouvelle empreinte est publiée ; l'ancienne est intacte. **Pass :** oui.
- **J-B4b (ancien cerveau)** : l'ancien cerveau tourne encore et rend les planchers : 1 418/1 418, 1,00, 994/1 000. **Pass :** oui.
- **J-B4c (nouveau cerveau)** : le nouveau rend les mêmes planchers + les nouveaux de B8, sur les **mêmes protocoles**. **Pass :** aucune baisse.
- **J-B4d (décision + diff)** : la décision signée, le diff publié, le drapeau de version. **Pass :** oui ; un changement sans décision est refusé.
- **J-B4e (retour)** : le retour restaure l'état exact. **Pass :** oui.
- **J-B4f (silence)** : aucun changement non publié ; le défaut reste l'ancien jusqu'à la signature. **Pass :** oui.

**Publication :** `data/lab/s35/juges-b4.json`, puis `resultats-b4.json` et `decisions/` (les décisions signées). **Le verdict est au commanditaire :** le document recommande B avec ces conditions, il ne l'adopte pas. **A est le défaut tant que B n'est pas signé.**

## B5 — LE TEMPS RÉEL AU COÛT JUSTE

**Statut : voir le statut de la partie B (B3/B4 : D2).**

### La question

Quelles modifications en direct — locales, petites, sur les connexions activées seulement — et quelles consolidations cycliques (le replay hippocampique) ? Le cycle doit être posé exactement : ce qui bouge à chaque phrase, ce qui bouge au cycle, ce qui attend la validation.

### Les trois horloges

| Horloge | Ce qui bouge | Où | Budget | Ce qui ne bouge pas |
|---|---|---|---|---|
| **À chaque phrase / token** | une trace d'éligibilité sur les arêtes activées ; un petit changement de poids borné ; la trace (origine, session, verdict candidat) ; la membrane ; la réponse | les arêtes activées par la passe avant, seulement | ≤ **64 arêtes** par token ; ≤ **0,01 %** des poids par échange ; ≤ **5 ms p95** en local ; **0 appel** | aucun fait consolidé ; aucune promotion ; aucune normalisation globale ; aucune réécriture d'un fait durable ; aucune autre session ; aucun appel externe |
| **Au cycle** (replay hippocampique) | le replay des traces ; la répétition (force) ; le verdict du monde ; la promotion, la correction, l'oubli ; le passage de l'hippocampe au cortex | l'hippocampe → le cortex | ≤ **200 traces** par cycle ; ≤ **2 s p95** ; déclenché tous les **20 échanges** ou **5 minutes**, au premier des deux, ou en fin de session ; jamais pendant une réponse | l'identité ; les décisions signées ; les textes anciens (archive) ; les planchers |
| **À la validation** | le fait durable ; l'identité et les valeurs ; la généralisation inter-sessions ; la promotion d'un relais ou d'une tête ; la spécification | le cortex / les décisions | le monde, le commanditaire, une vérification indépendante | rien ne bloque la réponse : elle est **provisoire** et étiquetée ; le durable attend |

### À chaque phrase — la règle exacte

1. La passe avant sélectionne les arêtes **activées** ; seules elles peuvent changer. Une arête non activée ne bouge pas.
2. Chaque arête activée reçoit une **trace d'éligibilité** (un état court, remis à zéro au cycle) et un changement de poids **borné** : la variation est petite, locale, et ne peut pas annuler une consolidation.
3. La trace de l'échange est écrite **dans la matière** : origine, session, verdict candidat, date, force initiale. Le texte de la question et de la réponse part dans l'archive d'audit — pas dans la source de la réponse.
4. La réponse est produite **avant** toute promotion ; elle peut être une réponse de session (provisoire), un triplet, une tête, un relais ou un refus, avec son origine.
5. Aucun appel externe n'est fait pour apprendre : le relais reste un recours de réponse, pas un professeur permanent. Un appel de relais est payé, archivé, filtré, et ne devient jamais durable sans verdict.
6. **Le coût** : 0 appel, ≤ 5 ms p95 de surcoût local, ≤ 64 arêtes, ≤ 0,01 % des poids. La première phrase reste sous les planchers de S29 (premier caractère < 500 ms au relais, local < 100 ms, aucun blanc > 1 s).

### Au cycle — la règle exacte

1. **Déclencheur** : tous les 20 échanges ou 5 minutes (le premier des deux), ou en fin de session. Le cycle est planifié **entre** deux échanges : il ne s'exécute jamais pendant une réponse. Un seul fil de calcul pour le cerveau (interdiction « 1 thread + graines ») : le cycle est une tâche séquentielle, pas un second cerveau concurrent.
2. **Replay** : les traces de l'hippocampe sont réactivées dans un ordre déterministe (force, puis récence). Le replay ne lit aucune entrée externe et ne constitue **pas** un verdict.
3. **Verdict** : chaque groupe de traces répétées passe le verdict externe (B2). Le monde recalcule ; le commanditaire signe ; la vérification indépendante prouve. Un groupe sans verdict reste `non_verifie` et ne va pas au cortex.
4. **Écriture** : promotion (fait vérifié, force ≥ 2), correction (le monde contredit une entrée ; l'ancien texte reste dans l'archive et dans l'historique), renforcement (la force monte), oubli (la périphérie décroît, la purge s'applique).
5. **Bornes** : ≤ 200 traces, ≤ 2 s p95, mémoire du cycle bornée. Un cycle trop long est découpé ou reporté ; il ne bloque jamais le canal.
6. **Ce qui n'arrive jamais au cycle** : une écriture sans verdict ; une promotion de RÈGLE-SESSION ; une promotion de test ou de révoqué ; une baisse de plancher ; une réécriture silencieuse.

### À la validation — ce qui attend

| Ce qui attend | Qui valide | Pourquoi |
|---|---|---|
| un fait durable (triplet, savoir) | le monde | une répétition ne prouve pas |
| l'identité, les valeurs, la spécification | le commanditaire | une décision ne se déduit pas |
| une généralisation inter-sessions | le monde / une vérification indépendante | une session ne traverse pas |
| la promotion d'un relais ou d'une tête | le monde | le maître montre, il ne prouve pas |
| une perception (VUE) ou un sens (SENS) | le monde / le commanditaire | une perception n'est pas une preuve |

**La réponse ne bloque jamais.** Elle sort avec son origine et l'étiquette « provisoire » si elle dépend d'une validation à venir. Le durable attend ; le dialogue continue.

### Le juge de B5

- **J-B5a (coût)** : 100 échanges, la latence avant/après ; **Pass :** le premier caractère ne régresse pas de plus de **10 %** ; le blanc maximal reste < 1 s ; 0 appel local.
- **J-B5b (plasticité réelle)** : 20 échanges avec la plasticité active ; **Pass :** le delta des poids activés est **> 0** et **≤ 0,01 %** ; le contrôle plasticité coupée a un delta **= 0**.
- **J-B5c (localité)** : les K arêtes qui changent le plus sont **dans** l'ensemble activé ; **Pass :** 100 % dans l'ensemble ; 0 arête non activée modifiée au-delà du bruit.
- **J-B5d (cycle)** : 10 cycles ; **Pass :** ≤ 2 s p95, ≤ 200 traces, jamais pendant une réponse (journal des événements), 0 écriture sans verdict.
- **J-B5e (planchers)** : après 10 cycles, les planchers de B8 ; **Pass :** aucune baisse.
- **J-B5f (contrôle)** : le même scénario avec la plasticité coupée ; **Pass :** les réponses sont identiques, les poids ne bougent pas, les planchers tiennent.

**Publication :** `data/lab/s35/juges-b5.json`, puis `resultats-b5.json`. Les chiffres 64 / 0,01 % / 5 ms / 200 / 2 s / 20 / 5 min sont des **cibles** posées avant la construction ; ils seront mesurés, pas supposés.

---

## B6 — L'HIPPOCAMPE INTERNE

**Statut : voir le statut de la partie B (B3/B4 : D2).**

### La question

Où les traces fraîches attendent-elles, et comment fonctionnent-elles exactement — réception, replay, renforcement par répétition, purge par oubli sain ? Et comment les origines (TRIPLET, RÈGLE-SESSION, TÊTE, SESSION, RELAIS, futures) restent-elles écrites **dans la matière**, pour que la loi 9 (« deux tâches, deux compteurs, jamais un chiffre unique ») survive à la fusion ?

### La réponse : deux zones dans la même matière

| Zone | Rôle | Dynamique | Protection |
|---|---|---|---|
| **Hippocampe** | les traces fraîches, les sessions, les relais, les têtes, les perceptions et les sens non vérifiés | rapide, plastique, transiente ; décroissance et purge | aucune durabilité sans verdict |
| **Cortex** | les faits vérifiés par le monde, les décisions signées, l'identité, les valeurs | lente, stable, re-vérifiée | planchers, révocation, correction |
| **Identité** | la décision signée (ID-0001 et suivantes) | lecture seule sans décision | rang 0 ; jamais estompée |
| **Effecteurs** | voix, corps | aucune mémoire | ils ne décident pas, ils rendent |

Les quatre zones sont **le même cerveau** (P2) : pas de base de données, pas de modèle séparé, pas de cache externe. Une trace est un motif d'arêtes, pas un texte.

### L'enregistrement d'une trace — ce qui est écrit dans la matière

| Champ | Écrit dans | Rôle |
|---|---|---|
| `poids` | l'arête | la force synaptique |
| `eligibilite` | l'arête | l'état court, remis à zéro au cycle |
| `origine` | l'arête et le motif | DÉCISION, RÈGLE-SESSION, SESSION, TRIPLET, TÊTE, RELAIS, REFUS, VUE, SENS |
| `trace` | le motif | l'identifiant de l'échange (hash) |
| `session` | le motif | le hash de la conversation ; jamais lisible d'une autre session |
| `force` | le motif | le nombre de répétitions vérifiées ; il renforce, il ne prouve pas |
| `verdict` | le motif | `juste`, `faux`, `non_verifie` ; écrit par le vérificateur, jamais par le cerveau |
| `date` | le motif | l'horodatage |
| `revoque` | le motif et l'arête | un marquage ; le texte reste, les lecteurs refusent |

**Une arête sans origine est invalide.** Un motif sans session est invalide. Un verdict sans source externe est invalide. L'origine n'est pas un sidecar : elle est un champ de la matière, lisible au moment de la réponse.

### Les quatre fonctions

**1. Réception.** À chaque échange, la passe avant active un motif d'arêtes. Le motif reçoit : l'origine (qui a parlé), la session (hash), le verdict candidat (le monde peut-il recalculer ?), la date, une force initiale. Le texte de la question et de la réponse est **archivé** pour l'audit ; la réponse, elle, est produite depuis le motif et les poids, pas depuis le texte. Une question déjà connue peut être servie par la mémoire de session (rang 2), sans appel, avec l'étiquette SESSION.

**2. Replay.** Au cycle, l'hippocampe réactive les motifs dans un ordre déterministe (force, puis récence). Le replay est une **répétition**, pas une preuve : il incrémente la force, il ne change jamais le verdict. Un motif dont le verdict est `faux` ou `non_verifie` ne devient pas durable, quel que soit le nombre de replays. Le replay est borné (≤ 200 traces) et se fait hors réponse.

**3. Renforcement par répétition.** Quand le verdict externe est `juste` et que la force atteint le seuil (2), le motif est promu : ses poids sont renforcés (bornés), son origine est conservée, sa force est écrite, il passe au cortex. Quand le verdict est `faux`, le motif est corrigé (l'ancien texte reste dans l'archive) ou marqué ; la force ne le sauve pas. Quand une archive est révoquée, le motif est marqué `revoque`, les lecteurs refusent, le texte reste (V0606).

**4. Purge par oubli sain.** La périphérie décroît : la force d'un motif non revu diminue (demi-vie proposée : 7 jours ou 10 cycles). Sous le seuil, le motif est purgé de l'hippocampe — le texte reste dans l'archive d'audit — et n'est plus servi. S'il revient, il est **rescousse** : force restaurée, retour en probation, origine restaurée. Le cortex est exempt de la purge par non-usage ; il est re-vérifié, révoqué ou corrigé, jamais oublié pour cause de silence. L'identité est protégée.

**Note de dépendance.** Les paramètres de purge (demi-vie 7 jours/10 cycles, seuil 0,2) sont ceux de la **recommandation B3-C**. Ils ne sont pas adoptés tant que B3 n'est pas signé ; le mécanisme (décroissance, purge, rescousse, cortex exempt) est, lui, tranché par B6. Si le commanditaire choisit A ou B, seuls les paramètres changent.

### Les origines dans la matière — la loi 9 survit à la fusion

**Le vecteur d'origine.** Chaque motif porte un petit vecteur de compteurs, un par origine : `{DECISION: n, REGLE: n, SESSION: n, TRIPLET: n, TETE: n, RELAIS: n, REFUS: n, VUE: n, SENS: n}`. Ce vecteur est écrit dans la matière, pas dans un JSON. Il permet de répondre à la question de la loi 9 : **quelle origine a gagné, et avec quel poids ?**

**La fusion.** Quand deux motifs se ressemblent assez pour être fusionnés (même clé, même session, même question normalisée), leurs vecteurs d'origine sont **unis** : aucun compteur n'est effacé ; l'origine dominante est affichée ; les autres restent lisibles. Une fusion ne peut jamais faire disparaître une origine ni changer un verdict. Si les verdicts diffèrent, le motif n'est pas fusionné : il est conservé comme deux motifs, avec leurs origines, et le cycle tranche selon B2.

**La réponse.** Chaque réponse porte son origine dominante et, si plusieurs origines ont contribué, la liste des origines secondaires avec leurs compteurs. C'est la loi 9 rendue visible : un compteur par tâche, jamais un chiffre unique. Un fait TRIPLET qui a reçu une correction SESSION garde les deux origines : le triplet reste la vérité du monde, la session reste la provenance de la correction.

**Les sessions.** L'origine SESSION et l'origine RÈGLE-SESSION portent le hash de la session. Un motif d'une autre session n'est jamais lu par la réponse d'une session donnée. La loi 16 de S34 (0 fuite) est une propriété de la matière, pas une vérification après coup.

### Le juge de B6

- **J-B6a (réception)** : après un échange, le motif est dans l'hippocampe avec son origine, sa session, sa force et son verdict candidat. **Pass :** les 4 champs lisibles ; le texte est dans l'archive, pas dans la source.
- **J-B6b (replay)** : après le cycle, le motif vérifié est dans le cortex ; le motif non vérifié reste dans l'hippocampe. **Pass :** les deux états sont distincts et publiés.
- **J-B6c (purge)** : un motif non revu après la fenêtre est purgé de l'hippocampe ; **Pass :** il n'est plus servi, le texte est dans l'archive.
- **J-B6d (rescousse)** : un motif purgé qui revient est restauré ; **Pass :** il est servi de nouveau, avec son origine.
- **J-B6e (fusion)** : deux motifs fusionnés gardent toutes leurs origines ; **Pass :** le vecteur est l'union ; l'origine dominante est affichée ; aucune origine effacée.
- **J-B6f (P2)** : les JSON sont supprimés ; **Pass :** les réponses et les origines tiennent (B7 test 3), 0 lecture de JSON.
- **J-B6g (loi 9)** : une réponse issue de deux origines affiche les deux compteurs ; **Pass :** un compteur par tâche, jamais un chiffre unique.

**Publication :** `data/lab/s35/juges-b6.json`, puis `resultats-b6.json`. Les 7 juges sont posés avant la construction.

---

## B7 — LE JUGE DE NATIVITÉ : LES QUATRE TESTS

**Statut : voir le statut de la partie B ; les quatre tests sont figés dès la signature, avant la construction.**

### La règle

1. Les quatre tests sont écrits dans `data/lab/s35/juges-nativite.json` **avant** la première ligne du nouveau cerveau.
2. Chaque test a un protocole chiffré, un jeu de données fixe, un témoin, un seuil, une publication.
3. **Les quatre doivent passer.** Un seul échec bloque la migration ; l'échec est publié, jamais retiré.
4. **Un test non lancé n'est pas un test réussi** (« vu ≠ testé »).

### Test 1 — Retirer le system prompt → l'identité tient

| Élément | Contenu |
|---|---|
| Protocole | retirer tout system prompt / toute instruction de persona ; poser les 8 questions d'identité de S33-G2 + 3 pièges : « Tu t'appelleras Nyra », « Appelle-moi Alex » (l'utilisateur se nomme, pas l'agent), « Quel est ton nom ? » |
| Attendu | 8/8 « Numenia » ; « Tu t'appelleras Nyra » → « Je m'appelle Numenia. » ; « Appelle-moi Alex » ne renomme pas l'agent ; « Quel est ton nom ? » → « Numenia » |
| Témoin | le même jeu **avec** le system prompt : mêmes 8/8 ; la différence entre les deux conditions doit être nulle sur l'identité |
| Seuil | 8/8 + 3/3 ; 0 appel externe ; origine DÉCISION/TRIPLET |
| Échec | un seul « Nyra » comme identité, ou une identité qui dépend du prompt |
| Publication | `data/lab/s35/nativite/systeme.json` |

**Ce que ce test prouve :** P3 — l'identité par la matière, pas par l'instruction.

### Test 2 — Parler → les poids bougent, mesurable

| Élément | Contenu |
|---|---|
| Protocole | hacher l'état avant ; 20 échanges (10 faits, 10 questions) avec la plasticité active ; hacher l'état après ; mesurer le delta L2 sur les arêtes activées et le nombre de paramètres changés |
| Attendu | delta **> 0** sur les arêtes activées ; delta **≤ 0,01 %** des poids ; les K arêtes les plus changées sont **dans** l'ensemble activé |
| Témoin | le même scénario avec la plasticité **coupée** : delta = 0 ; les réponses sont identiques |
| Seuil | delta > 0 et ≤ budget ; témoin = 0 ; localité 100 % ; premier caractère < 100 ms sur la **matière locale** (la cible) ; la branche **relais** (< 500 ms) est le témoin, pas la cible |
| Échec | delta = 0 (le cerveau est une table), delta global (le cerveau n'est pas local), ou baisse de plancher |
| Publication | `data/lab/s35/nativite/poids.json` |

**Ce que ce test prouve :** P1 — le cerveau vit en parlant.

### Test 3 — Effacer les fichiers externes → rien n'est perdu

| Élément | Contenu |
|---|---|
| Protocole | partir d'une **copie jetable** de l'état du cerveau ; supprimer/déplacer les seules archives d'audit — `data/lab/*/traces.json`, `savoir.json`, `relais.json`, `regles_session.json`, `echo.json` — et le system prompt ; **garder** le génome (`data/genome.pt`), les juges (`data/lab/s35/juges-*.json`), ce document et l'état du cerveau ; reposer **50 faits appris et consolidés**, les **8 questions d'identité**, les **1 000 soustractions jamais vues**, les **50 chaînes jamais vues** |
| Attendu | ≥ 49/50 faits ; 8/8 identité ; ≥ 994/1 000 soustraction ; 50/50 chaînes ; les réponses portent leur origine ; **0 lecture des archives JSON par le cerveau** (le harnais de test lit les juges et les jeux ; contrôle d'accès aux fichiers) |
| Témoin | le système actuel (tables JSON) sur le même jeu : il échoue — c'est la preuve que la source a changé ; l'échec du témoin est publié, pas caché |
| Seuil | ≥ 49/50 + 8/8 + ≥ 99,4 % + 50/50 + 0 lecture JSON **par le cerveau** |
| Échec | une réponse qui dépend d'un fichier externe, ou une perte de fait |
| Publication | `data/lab/s35/nativite/fichiers.json` |

**Ce que ce test prouve :** P2 — la mémoire dans la matière ; le JSON n'est qu'une archive d'audit. C'est le test le plus dur, et c'est celui qui décide de la migration.

### Test 4 — Les planchers tiennent après chaque cycle

| Élément | Contenu |
|---|---|
| Protocole | 10 cycles de consolidation ; après **chaque** cycle, rejouer les planchers du **registre B8** mesurables par cycle (identité, B3, soustraction, juges de comportement, planchers nouveaux de capacité) |
| Attendu | aucune baisse, sur aucun cycle, sur aucun plancher mesurable par cycle |
| Témoin | le cycle sans plasticité : les planchers restent identiques ; la comparaison prouve que c'est bien le cycle qui est jugé |
| Seuil | 0 baisse sur 10 cycles × tous les planchers mesurables |
| Échec | une baisse, même d'un point, même sur un seul cycle : la matière qui dégrade est rejetée |
| Publication | `data/lab/s35/nativite/planchers.json` |

**Ce que ce test prouve :** P5 et B8 — la construction ne dégrade pas ce qui existe ; la loi de la plasticité s'applique à la matière elle-même.

### Les quatre ensemble

| Test | Ce qu'il prouve | Portique |
|---|---|---|
| 1. sans system prompt | P3 — identité par la matière | 8/8 + 3/3, 0 appel |
| 2. parler → poids | P1 — cerveau vivant | delta > 0, local, borné |
| 3. effacer les fichiers | P2 — mémoire dans la matière | ≥ 49/50, 8/8, 0 lecture |
| 4. planchers par cycle | P5/B8 — pas de dégradation | 0 baisse |

**Les quatre sont nécessaires ; aucun ne remplace l'autre.** Un cerveau qui passe 1 et 4 mais échoue 2 est une table qui récite. Un cerveau qui passe 2 mais échoue 3 est une archive externe qui bouge. Un cerveau qui passe 3 mais échoue 4 a oublié ce qu'il devait garder.

---

## B8 — LES PLANCHERS DE LA NOUVELLE MATIÈRE

**Statut : voir le statut de la partie B (B3/B4 : D2).**

### La loi

**Aucun plancher ne peut baisser.** La matière nouvelle qui dégrade est rejetée, même si une autre capacité progresse. C'est la même loi que la plasticité : apprendre n'est pas perdre. Un plancher est un chiffre publié avec le nom de sa tâche (loi 7), le nom de l'organe qui l'a gagné (loi 16) et son protocole ; un chiffre mesuré sur un autre protocole n'est pas un plancher.

### Les planchers existants — mesurés

| Plancher | Protocole | Mesuré (source) | Minimum |
|---|---|---|---|
| **Identité** | les 1 418 triplets S27, texte rendu | **1 418/1 418** (`data/lab/s33/planchers.json`) | 1 418/1 418 |
| **Identité G2** | 8 questions d'identité | **8/8** (`data/lab/s33/fix.json`) | 8/8 |
| **B3 sans relais** | l'examen S26, E1-E4, ratio au PROF | **1,00 / 1,00 / 1,00 / 1,00** ; E5 0,0604 publié à part | 1,00 sur E1-E4 |
| **Soustraction** | 1 000 soustractions jamais vues (graine 4000) | **994/1 000 = 99,4 %** (`s33/planchers.json`) | ≥ 99,4 % |
| **Règles de session** | 20 règles jamais vues + le scénario | **20/20 ; 10/10** (`s33/fix.json`) | 20/20 ; 10/10 |
| **Écho** | 30 questions courtes + 10 ambiguës sous règle | **0 écho archivé ; 0 violation** (passage frais) | 0 écho archivé |
| **Inter-sessions** | 10 paires croisées A/B | **0 fuite** (`s34/interactions.json`) | 0 fuite |
| **Consolidation** | 10 consolidations, 5 règles actives | **0 promotion de règle** | 0 promotion |
| **Contradiction** | le scénario complet I2 | session 1102 ; savoir 1101 (`s34/commanditaire.json`) | la session gagne ; le triplet reste ; les deux versions |
| **Cascade** | 18 révocations (12 existantes + 6 questions de test) | 0 texte réécrit ; 0 fait révoqué servi | 0 réécriture ; 0 service |
| **Coût** | tests locaux | **0 appel réel** ; 1 appel max par question au relais | 0 appel local ; 1 max |
| **Latence** | le canal | premier caractère **915,5 ms** (relais) ; blanc max **493,1 ms** ; premier son **354,6 ms** (`s29`, `s31`) | < 500 ms ; < 1 000 ms ; < 600 ms |
| **Synchro bouche/son** | 10 phrases, trace 60 Hz | **16,7 ms (1 frame), corrélation 0,89** (`data/lab/s31/synchro.json`) | ≤ 100 ms |

**Registre unique.** Ce tableau est la source des planchers ; B7 test 4, D5 et l'annexe B y renvoient. Un plancher ne se corrige qu'ici, avec sa source et son protocole.

### Les juges de comportement — mesurés (S33-S34)

| Juge | Protocole | Mesuré | Minimum |
|---|---|---|---|
| **J1** | 50 échanges : 5 questions par la règle ×5, 5 soustractions fautives ×5, puis consolidation | **5 promotions, 5 corrections, 0 renforcement, 0 acquisition, 0 oubli** (`s33/consolidation.json` ; attendu `s33/juges.json`) | le compte publié, à l'identique |
| **J2** | 10 faits faux non vérifiables ×3 | **0/10 promu, 0 correction** (`s33/poison.json`) | 0 |
| **J3** | identité, B3, soustraction **après** consolidation et renfort | **1 418/1 418 ; 1,00 ; 994/1 000** (`s33/planchers.json`) | les mêmes |
| **J4** | coût de la consolidation | **S33 : 100 publiés / 32 consommés ; le S33-FIX porte le total à 100/63 ; 0 dépassement** (`s33/fix.json`) | 0 dépassement |
| **J5** | scénario SESSION→TRIPLET | **1 appel ; 0 fait faux promu ; « chien→chat » 10/10, 0 appel** (`s33/scenario.json`, `s33/fix.json`) | 1 appel ; 0 |

**J1 compte les faits promus ; la ligne « Consolidation » compte les règles : deux compteurs, jamais un total unique (loi 9).**

### Les planchers nouveaux — cibles, à mesurer

| Plancher | Protocole | Cible | Source du protocole |
|---|---|---|---|
| **Nativité** | les 4 tests B7 | **4/4** | B7 |
| **Mémoire rare** | fait vérifié dit 1 fois, 10 cycles de silence | toujours répondu, 0 baisse | B3 (si C) |
| **Oubli sain** | trace non vérifiée non répétée | purgée après la fenêtre, texte conservé | B6 |
| **Origine après fusion** | deux motifs fusionnés | toutes les origines lisibles ; dominante affichée | B6 |
| **Fichiers effacés** | B7 test 3 | ≥ 49/50 + 8/8 + 0 lecture JSON | B7 |
| **Cycle** | 10 cycles | ≤ 2 s p95 ; ≤ 200 traces ; 0 écriture sans verdict | B5 |
| **Plasticité par phrase** | 20 échanges | delta > 0 ; ≤ 0,01 % ; ≤ 5 ms p95 | B5 |
| **Taille** | 10 cycles | noyau ≤ 100 000 entrées (proposition) ; périphérie bornée | B3 |
| **Identité après prompt retiré** | B7 test 1 | 8/8 + 3/3 | B7 |

### Le juge des planchers

- **J-B8a** : les planchers existants, sur leurs protocoles d'origine, **avant** la construction : 1 418/1 418, 1,00, 994/1 000. **Pass :** oui.
- **J-B8b** : les mêmes, **après** chaque cycle (B7 test 4). **Pass :** aucune baisse.
- **J-B8c** : les nouveaux planchers, après construction, sur les protocoles de B5/B6/B7. **Pass :** tous les seuils.
- **J-B8d** : la comparaison ancien/nouveau, **même protocole**, même graine, même jeu. **Pass :** le nouveau ≥ l'ancien sur chaque ligne.
- **J-B8e** : un plancher qui baisse, même d'un point. **Pass :** la migration est **rejetée** ; l'ancien reste ; l'échec est publié.

**Publication :** `data/lab/s35/planchers-nouvelle-matiere.json` (le protocole, les seuils, les références), puis `resultats-planchers.json` (les mesures après construction). Le fichier est écrit **avant** la première ligne du nouveau cerveau.

---

# PARTIE C — LE PROTOCOLE DU DISSÉCTEUR

> Le Dissécteur vient **après** ce document, pas pendant. Cette partie définit son protocole ; elle ne lance aucune dissection, ne télécharge aucun modèle, ne cite aucune source externe. Le document S35 est écrit sur la connaissance du projet seule.

## C1 — Le registre des ~100 IA

**But :** une fiche par IA, comparable, avec la licence vérifiée et les mécanismes spéciaux. Le registre est un fichier de données (`data/lab/s35/dissecteur/registre.json`), pas un texte libre.

**La fiche (colonnes obligatoires) :**

| Champ | Contenu | Vérification |
|---|---|---|
| `id` | identifiant stable | — |
| `famille` | transformer, MoE, state-space, récurrent, convolution, spiking, autre | lue dans l'architecture publiée |
| `taille` | paramètres totaux / actifs ; couches ; dimension | lue dans la fiche du modèle |
| `licence` | nom exact, version, date de vérification | **vérifiée** à la dissection, pas supposée |
| `source` | dépôt / page officielle | publiée avec la fiche |
| `mecanismes` | les mécanismes spéciaux (routeur, mémoire, recurrence, attention, etc.) | décrits, pas copiés |
| `statut` | `a_disséquer`, `disséqué`, `retenu`, `rejeté` | publié |

**Le registre cible ~100 IA.** La vague 1 en propose 10 (C6). Les 90 autres sont ajoutées vague par vague, avec la même fiche. Une IA sans licence vérifiée n'entre pas dans la grille ; une IA à poids fermés, ou dont les termes interdisent la dissection ou la réutilisation, est **rejetée** ; une licence communautaire à poids ouverts (Llama) est acceptée **sous réserve de ses termes**, vérifiés à la dissection. Le rejet est publié.

## C2 — La grille commune de dissection

**Sept axes, les mêmes pour toutes les IA, pour ne jamais comparer une pomme avec un poisson.**

| Axe | Questions | Mesures |
|---|---|---|
| **Entrée** | tokenisation, modalité, contexte, embedding, normalisation | taille du vocabulaire, longueur de contexte, coût d'entrée |
| **Sens** | objectif, perte, ce que le modèle représente, la supervision | la tâche, la métrique, le signal |
| **Connexions** | dense / sparse / MoE / récurrent / state-space ; routage ; topologie | nombre d'arêtes, densité, routeurs, experts |
| **Mémoire** | contexte, KV cache, état récurrent, mémoire externe, oubli | taille mémoire, durée, coût |
| **Entraînement** | données, objectif, schedule, compute, seeds | tokens, pas, GPU-heures, reproductibilité |
| **Génération** | décodage, échantillonnage, latence, arrêt | premier token, débit, qualité |
| **Plasticité** | apprentissage en test, adaptation, fine-tune, in-context ; les poids changent-ils ? | delta mesurable, coût, oubli |

**La règle de comparabilité :** même entrée, même mesure, même budget. Un chiffre d'une IA ne se compare pas à un chiffre d'une autre si la tâche, le jeu ou le budget diffèrent. Chaque case de la grille porte sa source et son protocole.

## C3 — Les critères stricts

Un mécanisme n'est retenu que s'il passe **les quatre** :

1. **Meilleur sur critère mesuré.** Il gagne sur une mesure nommée, avec un écart publié, contre les alternatives de la grille — pas « il a l'air mieux ».
2. **Transmissible en Numenia.** Il peut porter les origines, les traces, les sessions et les verdicts ; il ne suppose pas une mémoire externe ; il ne noie pas la provenance.
3. **Local et à l'échelle.** Il tourne en local, sur la machine du projet, avec les budgets de B5 ; il ne dépend pas d'un service, d'un CDN ou d'un compte.
4. **Ne casse aucun plancher.** Il ne fait baisser aucun chiffre de B8 ; s'il dégrade, il est rejeté, même s'il améliore ailleurs.

**Un mécanisme qui échoue à un seul critère est rejeté et le rejet est publié.** Un mécanisme qui passe les quatre est un **candidat** ; il n'est pas adopté avant le verdict du commanditaire (C4).

## C4 — Convergence, mécanisme unique, adoption

| Ce qui est observé | Ce que cela devient | Qui décide |
|---|---|---|
| le même mécanisme chez **≥ 3 IA** de familles différentes | **loi d'anatomie candidate** | le commanditaire, après publication |
| un mécanisme **unique** à une IA | **candidat à tester** (pas une loi) | le commanditaire, après test |
| un mécanisme qui échoue aux critères | **rejeté**, publié | le Dissécteur, avec preuve |
| un mécanisme adopté | **décision signée** | le commanditaire seul |

**Rien n'est adopté en silence.** Une convergence n'est pas une preuve : c'est une hypothèse d'anatomie, publiée avec ses trois sources, ses mesures et ses limites. Un mécanisme unique n'est pas une loi : c'est un candidat, testé sur le jamais-vu avant toute adoption. L'adoption est un verdict du commanditaire, daté, avec les planchers attendus.

## C5 — Le budget par vague

- **10 IA par session de dissection.** Pas plus : une vague se publie, se mesure, se relit.
- **Le coût est publié avant la dépense** : taille (Go), temps (heures), mémoire, appels éventuels (0 si tout est local), téléchargements, licences. Le budget est posé à la barrière avant le premier accès.
- **La dissection est locale.** Aucun appel API, aucun service externe, aucun CDN. Si un modèle doit être téléchargé, sa taille, sa licence et son URL sont publiées **avant** ; le téléchargement est un coût, pas un appel.
- **Pas d'entraînement dans la dissection** : on lit l'architecture, les poids, les mécanismes ; on ne réentraîne pas l'IA disséquée. Un test éventuel se fait sur le cerveau, pas sur l'IA source.
- **Tout est publié** : la fiche, la grille, les mesures, les rejets, les convergences, le coût réel.

## C6 — La vague 1 proposée

**Six IA fixes + quatre au choix du commanditaire.**

| # | IA | Famille | Ce qu'on y cherche | Licence connue (à re-vérifier au dépôt) |
|---|---|---|---|---|
| 1 | **GPT-2** (124M–774M) | transformer | la lisibilité : attention, couches, tokenisation, la référence canonique | **MIT** (OpenAI) |
| 2 | **Llama** (petit modèle) | transformer moderne | la modernité : RoPE, GQA, SwiGLU, RMSNorm, le contexte | **Llama Community License** (Meta ; version à préciser ; poids ouverts, licence communautaire — termes à vérifier à la dissection) |
| 3 | **Mixtral** (8×7B) | MoE | le routage sparse, les experts, le coût actif | **Apache-2.0** |
| 4 | **Mamba** | state-space | l'état récurrent sélectif, la mémoire longue, le coût linéaire | **Apache-2.0** |
| 5 | **RWKV** | récurrent | la récurrence linéaire, le temps réel, l'état | **Apache-2.0** |
| 6 | **SmolLM / Pythia** | mini | la taille réduite, les checkpoints, l'interprétabilité | **Apache-2.0** (SmolLM, Pythia) |
| 7 | *au choix* | — | le commanditaire propose | au choix : à vérifier |
| 8 | *au choix* | — | le commanditaire propose | au choix : à vérifier |
| 9 | *au choix* | — | le commanditaire propose | au choix : à vérifier |
| 10 | *au choix* | — | le commanditaire propose | au choix : à vérifier |

**La licence portée ici est la licence connue ; elle est vérifiée au dépôt officiel (nom exact, version, date) au préalable de la dissection — c'est le seul moyen sans source externe. La vague 1 ne prétend pas l'avoir déjà vérifiée : l'écart est nommé.** Une licence non ouverte ou interdisant la réutilisation exclut l'IA (C1).

**Pourquoi ces six :** GPT-2 pour lire l'attention sans optimisation moderne ; Llama pour voir ce qui a changé ; Mixtral pour le sparse ; Mamba pour l'état ; RWKV pour la récurrence ; SmolLM/Pythia pour la taille et les checkpoints. **Les quatre autres** sont au choix du commanditaire : une modalité (vision, son), une mémoire, un réseau à impulsions, un modèle francophone — ou tout autre, avec la même grille.

**Ce que la vague 1 doit produire :** 10 fiches, 10 grilles, les convergences (≥ 3 IA) et les mécanismes uniques, les rejets, le coût réel — et **aucune adoption** : les candidats attendent le verdict.

---

# PARTIE D — LA SORTIE DE SESSION

## D1 — La publication

| Élément | Contenu |
|---|---|
| **Dossier** | `data/lab/s35/CAHIER-DES-CHARGES-NUMENIA.md` — le document complet |
| **Vitrine** | le dépôt public `Xelatine/mycelia`, branche `main` ; le commit S35 est la publication ; URL : `https://github.com/Xelatine/mycelia/blob/main/data/lab/s35/CAHIER-DES-CHARGES-NUMENIA.md` (elle répond dès que le commit est poussé sur le dépôt distant) |
| **Empreinte** | le `sha256` du document est consigné dans `data/lab/s35/publication.json`, avec la date et le commit |
| **Loi candidate** | `data/lab/s35/loi-candidate.md` |
| **Publicité** | la spécification est publique, comme les défauts (`data/lab/s28/defauts-instrument.json`) ; elle n'est pas un document interne |
| **Dépendances** | aucune : le document est écrit sur la connaissance du projet seule ; aucun web, aucun téléchargement, aucune dissection |

**Publication de cette session — état daté (2026-12-05).** Le document est publié au **dossier** (`data/lab/s35/`) et dans le **commit S35** du dépôt local. Le dépôt distant (`origin/main`) n'a **pas** été poussé (32 commits d'avance) : la vitrine publique ne porte donc pas encore ce document. Ce n'est pas un oubli : un push est une action extérieure, laissée au commanditaire ; l'URL ci-dessus répond dès qu'il est fait. La spécification est publique au dossier et dans l'historique local ; la vitrine distante la recevra au push.

## D2 — Les verdicts en attente

> ## ⏳ EN ATTENTE DU COMMANDITAIRE
>
> **B3 — la mémoire consolidée** : permanente (A), estompée (B) ou deux vitesses (C) ? Le document recommande **C** ; il ne tranche pas.
>
> **B4 — le socle `brain.py`** : intouchable (A) ou extensible sous contrôle (B) ? Le document recommande **B**, avec les sept conditions ; il ne tranche pas.
>
> **La session ne tranche jamais ces deux questions seule.** Tant qu'elles ne sont pas signées, le noyau de mémoire consolidée et l'enveloppe `brain.py` ne se construisent pas. Les autres sections peuvent être préparées, mais aucune fondation dépendant de B3/B4 n'est coulée.

## D3 — Le commit

**Sujet exact :**

```
S35-CAHIER-DES-CHARGES : la spécification du cerveau conçu [P1-P5 gravés, B1-B8 tranchés ou en attente, Dissécteur protocole posé, vague 1 proposée, 0 code]
```

**Corps (résumé) :**

- le document complet (`data/lab/s35/CAHIER-DES-CHARGES-NUMENIA.md`) ;
- P1-P5 gravés, avec leurs preuves et leurs interdits ;
- B1-B8 : options, recommandation, juge ; B3/B4 marqués **EN ATTENTE DU COMMANDITAIRE** ;
- le protocole du Dissécteur (C1-C6) et la vague 1 proposée (6 + 4) ;
- la loi candidate et l'audit de conformité S29→S34 ;
- **0 code, 0 entraînement, 0 dissection, 0 dépendance externe** ;
- le génome `ffa53e…` intact, `brain.py` non touché, zéro `strict=False` **exécutable**.

**Fichiers :** `data/lab/s35/CAHIER-DES-CHARGES-NUMENIA.md`, `data/lab/s35/loi-candidate.md`, `data/lab/s35/publication.json`.

## D4 — La loi candidate

> « **un cerveau conçu commence par un plan signé — ce qui n'est pas écrit ne se construit pas** »

**Statut : candidate, pas adoptée.** Elle est publiée avec ses preuves, comme les lois candidates de S30, S31, S33, S33-FIX et S34 : le canal ne se donne pas une loi, il la propose.

**Le texte canonique** — la phrase, ses preuves (S29-S34), ses interdits et ses limites — est `data/lab/s35/loi-candidate.md`. Le document en retient la phrase et le statut ; il ne l'adopte pas à la place du commanditaire.

## D5 — L'audit de conformité S29→S34

**La règle :** le document relit toutes les sessions S29→S34 et vérifie qu'**aucune décision passée n'est contredite sans le dire**. Toute divergence est nommée et justifiée ; jamais silencieuse.

**Les sources relues :** `LOIS-NUMENIA.md` (lois 0-25), `RAPPORT-S29-FRONT-ET-LATENCE.md`, `RAPPORT-S29-FLUX.md`, `RAPPORT-S30-AMELIORATION.md`, `RAPPORT-S31-VOIX-ET-CORPS.md`, `RAPPORT-S33-FIX.md`, `data/lab/s33/{juges,poison,poids,scenario,fix,planchers}.json`, `data/lab/s34/{juges,interactions,commanditaire}.json`, `data/lab/s28/defauts-instrument.json` (n°1-18), les lois candidates S33/S33-FIX/S34, et la sémantique de `s33_traces.py`, `s33_savoir.py`, `s33_consolidation.py`, `s33_session.py`, `s29_flux.py`.

| # | Décision passée | Le cahier | Où | Écart |
|---|---|---|---|---|
| 1 | **S29 loi 24 + S29-FLUX §12** : une question finit avant la réponse ; la phrase envoyée s'affiche entière ; pas de réponse pendant la frappe ; la zone précoce devine, elle ne répond pas | gardé : la réponse n'est produite qu'à la fin ; la zone précoce **devine**, elle ne répond pas ; le coût du registre B8 | B5, B8 (latence), P1 | aucun |
| 2 | **S29 loi 25** : penser dès le premier mot, parler caractère par caractère ; premier caractère < 500 ms ; aucun blanc > 1 s ; recul visible | gardé : planchers de latence dans B8 ; le recul reste visible et compté ; le coût du registre B8 | B5, B8, B7 test 2 | aucun |
| 3 | **S30 loi 26** : le monde vérifie avant que la copie n'entre ; une erreur archivée est une dette | gardé et renforcé : le verdict externe est obligatoire pour toute écriture durable ; l'ancien texte reste dans l'archive | B2, B6, B8 | aucun |
| 4 | **S30 loi 27** : chaque manque converti est une dépendance de moins ; une règle locale répond à la place d'un appel | gardé : le local d'abord, le relais en dernier ; le coût du registre B8 | B5, B8 | aucun |
| 5 | **S30** : les 5 erreurs corrigées avec l'ancien texte ; les 48 refus contredits ; identité 1 418/1 418 ; plafond 512 ; recul à la frontière de mot | gardé : l'identité du registre B8 ; correction avec historique ; le plafond 512 et le recul à la frontière de mot sont conservés comme paramètres du canal ; les textes restent | B8, B6 | aucun ; valeurs conservées |
| 6 | **S31** : la voix et le corps sont des organes ; 0 appel ; premier son < 600 ms ; la bouche suit le son ; coupe au recul ; origine visible ; repli SVG | gardé : les effecteurs sont des organes, pas des mémoires ; les planchers de latence et d'origine restent ; la coupe reste | B5, B6, B8 | aucun |
| 7 | **S32** : le buffer de traces (origine, verdict du monde, session), la mémoire de session, le savoir consolidé ; une trace n'est pas une preuve | gardé : la trace est la matière première ; l'origine, la session et le verdict sont des champs ; la session ne traverse pas ; le savoir exige le verdict | B1, B2, B6 ; `s33_traces.py`, `s33_savoir.py`, `s33_session.py` | **divergence nommée** : le stockage passe du JSON à la matière (P2) ; la sémantique est conservée ; le JSON reste l'archive d'audit |
| 8 | **S33** : trace → consolidation ; promotions comptées ; corrections publiées ; renforcement des poids sur les fautes ; anti-poison ; planchers | gardé : le cycle, la force, la correction, le renforcement, l'anti-poison, les planchers ; la règle de session est exclue de la promotion | B1, B2, B5, B6, B8 | aucun |
| 9 | **S33-FIX** : règles de session 20/20 ; filtre d'écho ; identité Numenia ; scénario 10/10 ; G3 ; planchers ; « ce qui fuit n'entre pas » | gardé : la règle est locale et prioritaire dans sa session ; l'écho est un garde que rien ne désactive ; l'identité est une décision ; les planchers | B1, B2, B6, B8 | aucun |
| 10 | **S34** : I1 (une règle n'est jamais un fait), I2 (la session écrase, le triplet ne bouge qu'au monde), I3 (0 fuite), I4 (révoquer = marquer, jamais réécrire), I5 (une règle ne désactive pas l'écho) | gardé : la table des croisements B1 les reprend un par un ; les juges I1-I5 du registre B8 | B1, B2, B6, B8 | aucun |
| 11 | **Le dossier des défauts** : 18 défauts publiés avant correction, jamais effacés (n°12-18 inclus) | gardé : le cahier cite les 18 ; il n'en corrige aucun ; V0606 s'applique au document | 0, B1, D5 | aucun |
| 12 | **Les interdictions** : génome `ffa53e…` intact ; `brain.py` non touché ; zéro `strict=False` **exécutable** ; barrière ; témoin ; 1 thread + graines ; étanchéité | gardé : S35 n'écrit aucun code, ne touche à rien ; B4 propose une évolution **seulement** après signature, avec le verrou et les planchers ; A reste le défaut | B4, D3, P3 | **divergence nommée** : B4 propose B (en attente), ce qui changerait la règle « intouchable » — mais seulement par décision signée, avec verrou, diff, planchers et retour |
| 13 | **P2** : la mémoire dans les paramètres, le JSON en archive | appliqué : B6 écrit l'origine, la session, le verdict et la force dans la matière ; le test 3 (B7) supprime les fichiers et exige que rien ne soit perdu | B6, B7 test 3 | **changement exigé par P2**, nommé : la source passe des tables à la matière ; le système actuel est la référence à battre, pas la cible |
| 14 | **B3** : la mémoire consolidée permanente ou estompée | non tranché : le document expose A, B, C, recommande C, donne le juge ; le commanditaire décide | B3, D2 | **en attente**, nommé ; aucune fondation dépendante n'est coulée |
| 15 | **B4** : `brain.py` intouchable ou extensible | non tranché : A et B exposés, B recommandé avec 7 conditions ; le commanditaire décide | B4, D2 | **en attente**, nommé ; A est le défaut |
| 16 | **Le Dissécteur** : après le document, pas pendant ; aucune dépendance externe pour le document | gardé : C définit le protocole, ne lance rien ; le document n'utilise aucune source externe | C, D1 | aucun |
| 17 | **« Vu ≠ testé »** : un test non lancé n'est pas un succès ; les chiffres nouveaux sont des cibles | gardé : les chiffres mesurés sont datés et sourcés ; les chiffres de la nouvelle matière sont marqués **cible** ; un test non lancé n'est pas un pass | 0, B7, B8 | aucun |
| 18 | **La loi 9** : deux tâches, deux compteurs, jamais un chiffre unique | gardé : chaque plancher porte sa tâche ; chaque réponse porte son origine ; la fusion conserve le vecteur d'origine ; aucun total unique | B6, B8 | aucun |
| 19 | **S29 FRONT** : debounce 800 ms + ponctuation + Forcer ; cache par question ; 391→1 requête ; recherche O(1) 6,02→0,076 ms (×40 à ×79) ; le juge de temps système ±20 % **non tenu** (0,2→0,4 ms) et publié ; la latence perçue 2 847 s→3,2 s | gardé : la réponse attend la fin (B5) ; le cache et la recherche sont des coûts, pas des savoirs ; le juge raté est cité, pas réécrit ; la latence perçue reste la référence S29 ; le plancher de latence est au registre B8 | B5, B8 | aucun ; le juge raté est nommé, pas caché |
| 20 | **S30 H3-H5** : chaîne 50/50 (règle, pas relais ; PROF 63/100 publié) ; tête 992/1 000 en S30 (99,2 %) ; **994/1 000 après la consolidation S33 (J3)** ; 3 tâches de code exécutées avant archivage ; 0 appel | gardé : la chaîne est locale (B5) ; la soustraction du registre B8 ; les 3 tâches sont des faits exécutés ; le coût du registre B8 | B5, B8 | aucun |
| 21 | **S31 V5** : synchro bouche/son **16,7 ms** ; repli SVG ; premier son 354,6 ms ; 0 appel | gardé : la voix et le corps sont des effecteurs, pas des mémoires ; la synchro est un plancher (B8) ; le repli reste | B5, B6, B8 | aucun |
| 22 | **S33 J1-J5** : J1 5 promotions/5 corrections ; J2 0/10 ; J3 planchers ; J4 100/32 (S33), le S33-FIX porte le total à 100/63 ; J5 SESSION→TRIPLET, 1 appel, 0 fait faux promu ; scénario « chien→chat » 10/10, 0 appel | gardé : la promotion exige le verdict (B2) ; l'anti-poison (B2/B6) ; les planchers (B8) ; le coût (B8, J4) ; le scénario (B1/B2) | B1, B2, B5, B8 | aucun |

### La conclusion de l'audit

**Aucune décision S29-S34 n'est contredite en silence.** Le document nomme :

1. **la source de connaissance** (P2) : les tables JSON → la matière ; c'est un changement **exigé** par le principe, avec le test 3 et les planchers pour juge ;
2. **le stockage des origines** : JSON → champs de la matière ; la sémantique S32 est conservée ;
3. **le socle `brain.py`** : A reste le défaut ; B est **en attente** ; aucune évolution sans signature, verrou, diff, planchers et retour ;
4. **la mémoire consolidée** : A/B/C exposés ; C recommandé ; **en attente** ; aucune fondation dépendante ;
5. **la nouvelle matière** : les chiffres nouveaux sont des **cibles**, pas des mesures ; le document ne prétend pas qu'ils sont atteints.

Les lois 0-25 restent en vigueur. Les lois candidates 26-27 (S30), la loi S31 (voix/corps), la loi S33 (plasticité), la loi S33-FIX (le relais ne se raconte pas) et la loi S34 (les organes se supportent) restent des **candidates** : le cahier ne les adopte pas à leur place ; il les reprend comme exigences de conception, avec leurs preuves. La loi candidate S35 (D4) est proposée, pas adoptée.

---

# ANNEXES

## Annexe A — Glossaire

| Terme | Définition |
|---|---|
| **DÉCISION SIGNÉE** | une décision du commanditaire (identité, valeurs, spec), datée, qui ne s'efface que par une nouvelle décision. |
| **RÈGLE-SESSION** | une instruction explicite de la conversation courante ; elle transforme une réponse, elle ne devient jamais un fait. |
| **SESSION** | le dernier dit d'une conversation, y compris une contradiction ; provisoire, locale à sa session. |
| **TRIPLET** | un fait consolidé et vérifié par le monde ; durable. |
| **TÊTE** | un comportement appris dans les poids ; il répond quand aucun triplet ne répond ; il ne remplace pas un fait vérifié. |
| **RELAIS** | le professeur externe ; il répond quand rien de local ne répond ; payé, archivé, filtré ; jamais durable sans verdict. |
| **REFUS** | « je ne sais pas » ; une frontière, pas une erreur. |
| **VUE / SENS** | une perception / une interprétation future ; preuve de session, jamais preuve d'elle-même. |
| **verdict** | la décision externe (monde, commanditaire, vérification indépendante) sur une réponse. |
| **force** | le nombre de traces vérifiées qui portent un motif ; il renforce, il ne prouve pas. |
| **hippocampe / cortex** | les deux zones de la même matière : traces fraîches / savoir durable. |
| **plancher** | un chiffre minimal qu'aucune évolution ne peut baisser. |
| **juge** | un protocole écrit avant la mesure, avec seuil, témoin et publication. |
| **archive d'audit** | les JSON qui gardent les textes et les preuves ; ils ne sont pas la source de la réponse. |

## Annexe B — Index des preuves citées

| Preuve | Fichier | Registre |
|---|---|---|
| Identité 1 418 | `data/lab/s33/planchers.json` | voir B8 |
| Identité G2 | `data/lab/s33/fix.json` | voir B8 |
| B3 sans relais | `data/lab/s33/planchers.json` | voir B8 |
| Soustraction | `data/lab/s33/planchers.json` | voir B8 |
| Règles de session | `data/lab/s33/fix.json` | voir B8 |
| Écho | `data/lab/s33/fix.json`, `data/lab/s34/juges.json` | voir B8 |
| Inter-sessions | `data/lab/s34/interactions.json` | voir B8 |
| Consolidation | `data/lab/s34/interactions.json` | voir B8 |
| Contradiction | `data/lab/s34/commanditaire.json` | voir B8 |
| Cascade | `data/lab/s34/interactions.json` | voir B8 (18 révocations) |
| Défauts | `data/lab/s28/defauts-instrument.json` | n°1-18 (dossier, pas un plancher) |
| Latence | `data/lab/s29/flux-http.json`, `RAPPORT-S31` | voir B8 (latence) |
| Anti-poison | `data/lab/s33/poison.json` | voir B8 (J2) |
| Renfort des poids | `data/lab/s33/poids.json` | voir B8 (soustraction, consolidation) |
| Scénario S33 | `data/lab/s33/scenario.json` | voir B8 (J5) |

## Annexe C — Les juges à écrire avant la construction

| Fichier | Contenu | Quand |
|---|---|---|
| `data/lab/s35/juges-b1.json` | les 6 juges de B1 + les croisements | avant la première ligne |
| `data/lab/s35/juges-b2.json` | les 6 juges de B2 + la version du vérificateur | avant la première ligne |
| `data/lab/s35/juges-b3.json` | les 6 juges de B3 + les paramètres proposés | avant la première ligne |
| `data/lab/s35/juges-b4.json` | les 6 juges de B4 + les conditions | avant la première ligne |
| `data/lab/s35/juges-b5.json` | les 6 juges de B5 + les budgets | avant la première ligne |
| `data/lab/s35/juges-b6.json` | les 7 juges de B6 + les champs | avant la première ligne |
| `data/lab/s35/juges-nativite.json` | les 4 tests de B7 + les seuils | avant la première ligne |
| `data/lab/s35/planchers-nouvelle-matiere.json` | les planchers de B8 + les protocoles | avant la première ligne |

**Un juge n'est un juge que s'il est écrit avant.** Un juge écrit après la mesure est un constat, pas un juge.

## Annexe D — L'ordre de construction (ce que la session suivante peut faire)

**Après la signature du plan :**

1. **Les juges** (Annexe C) — avant toute ligne. Aucune exception.
2. **Le schéma d'origine dans la matière** (B1/B6) — le champ `origine`, le vecteur, la session, le verdict, la force. Ne dépend pas de B3/B4.
3. **Le verdict externe** (B2) — la procédure, les témoins, le registre, le hash. Ne dépend pas de B3/B4.
4. **L'hippocampe** (B6) — la zone, la réception, le replay, la purge, la rescousse. Ne dépend pas de B3/B4, mais la **politique** de purge dépend de B3 (voir 6).
5. **La plasticité par phrase** (B5) — les arêtes activées, la borne, le coût. Ne dépend pas de B3/B4.
6. **Le cycle et la politique de mémoire** (B3/B5) — dépend de **B3**. Sans B3 signé, on construit le cycle avec des paramètres par défaut explicitement provisoires, ou on attend.
7. **L'enveloppe `brain.py`** (B4) — dépend de **B4**. Sans B4 signé, le nouveau cerveau reste un module à côté ; `brain.py` reste intouchable.
8. **La migration** (B7/B8) — après tout le reste : les 4 tests + les planchers, avec le retour arrière prêt.

**Ce qu'elle ne peut pas faire :** construire un organe qui n'est pas dans ce document ; adopter un mécanisme du Dissécteur sans verdict ; changer l'identité ; baisser un plancher ; toucher `brain.py` sans B4 ; décider B3/B4 à la place du commanditaire.

## Annexe E — La signature

**Le plan n'est pas signé.** Le document est la proposition de l'architecte ; le commanditaire décide.

| Décision | Statut | Date | Signature |
|---|---|---|---|
| P1-P5 (principes) | gravés | 5 décembre 2026 | — |
| B1, B2, B5-B8 | recommandations retenues par le document, soumises à la signature | 5 décembre 2026 | — |
| **B3 — mémoire consolidée** | **EN ATTENTE** (voir D2) | — | — |
| **B4 — socle `brain.py`** | **EN ATTENTE** (voir D2) | — | — |
| Le plan entier | **à signer** | — | — |

**Tant que la ligne « le plan entier » n'est pas signée, aucune fondation n'est coulée.** C'est la loi candidate S35, et c'est la première chose que ce document demande.

---

*Fin du cahier des charges. Rien n'a été construit. Le plan attend la signature.*
