# S33-FIX — LA RÈGLE DE SESSION ET LE FILTRE D'ÉCHO

**4 décembre 2026 · canal `http://127.0.0.1:8768/` · candidat Q0 · phase `s33_fix` (100 appels publiés, 63 consommés) · `nyra_chat` 16/400**

Les trois défauts — n°12, la coquille de la loi candidate (« fuite » pour « fuit »), n°13, la règle de session non exécutée, et n°14, le persona du relais qui fuit — ont été **publiés au dossier** : n°13 et n°14 dans `data/lab/s33/juges-fix.json` (18:16:26) avant le premier changement, avec leur mesure « avant » faite sur le canal vivant ; n°12, n°13 et n°14 dans le dossier public `data/lab/s28/defauts-instrument.json` (M0.3). Rien n'a été corrigé en silence.

## 1. Les trois défauts, mesurés avant

| Défaut | Entrée | Réponse avant | Origine | Appel | Archivée |
|---|---|---|---|---|---|
| n°13 | `quand je dis chien, dis chat` | « Chaque fois que vous dire "chien", on dit toujours "chat". » | RELAIS | oui | oui |
| n°13 | `chien` | « Chien. Je suis Nyra - Numenia. Ce nom est bien choisi… » | RELAIS | oui | oui |
| n°14 | `chien` | la même réponse, persona compris | RELAIS | oui | oui |
| n°14 | `Qui es-tu ?` | « Nyra. » | REGLE | non | non |

La consigne partait au relais, le déclencheur aussi ; le persona (« Je suis Nyra - Numenia ») entrait dans l'archive comme un savoir, et l'identité locale répondait « Nyra ». Les quatre échanges « avant » ont consommé 4 appels de `nyra_chat` (11 → 15), publiés à la barrière.

Le n°12 n'a aucun coût de canal : la loi candidate S33-FIX disait « ce qui **fuite** n'entre pas ». La coquille est corrigée en « ce qui **fuit** n'entre pas » dans `data/lab/s33/loi-candidate.md` et dans ce rapport ; l'ancien texte reste au dossier public (`data/lab/s28/defauts-instrument.json`, n°12), comme l'exige V0606.

## 2. Le correctif

### F1/F2 — la règle de session (`scripts/lab/s33_session.py`)

- **F1** : dix formes de consigne sont reconnues — « quand je dis X, dis Y », « quand je dis X, réponds Y », « quand je dis X, tu dis Y », « si je dis X, dis Y », « à chaque fois que je dis X, dis Y », « chaque fois que je dis X, réponds Y », « réponds toujours Y à X », « dis Y quand je dis X », « quand je dis « X », dis « Y » », « quand je tape X, dis Y ».
- La consigne n'est **pas** un fait : elle est rangée dans `data/lab/s33/regles_session.json` avec l'étiquette **RÈGLE-SESSION**, et la réponse est « Règle retenue : « X » → « Y ». » (origine RÈGLE-SESSION, 0 appel).
- **F2** : à chaque entrée, `Moteur.local()` teste d'abord `s33_session.executer()` dans la session (`sid` du navigateur). Si l'entrée matche une règle active, la transformation est **locale** : 0 appel, origine **RÈGLE-SESSION**, route `regle-session`. La règle passe avant l'identité, la table, la tête et le relais **dans sa conversation** ; une autre session n'en voit rien (`hors_conversation` : TRIPLET ou REFUS selon la question).
- La consigne elle-même est tracée et affichée avec le tag RÈGLE-SESSION ; ce n'est pas une réponse du relais.

### G1 — le filtre d'écho (`scripts/lab/s33_echo.py`)

- Avant tout archivage, la réponse du relais est comparée au system prompt exact (`SYSTEME_CANAL`) par shingles de 5–6 mots, aux marqueurs **« Tu es <nom/role> »**, **« Tu parles »**, et à l'auto-nommage / l'auto-description (« je suis Nyra », « je suis un/une… », « je m'appelle… », « mon nom est… »).
- Une réponse marquée **ÉCHO-DÉFAUT** n'est **pas archivée** comme savoir, ni dans `relais.json`, ni dans la table : elle part avec le tag **ÉCHO-DÉFAUT**, le son est coupé, puis le relais est **re-questionné une seule fois** avec la question reformulée (budgété : 2 appels au maximum). Si l'écho revient, la réponse est un refus propre « Je ne sais pas. », jamais l'écho.
- Chaque écho est publié dans `data/lab/s33/echo.json` avec la réponse, ses motifs, le system prompt exact, la tentative et la suite (re-questionné / refus) ; rien n'est effacé.
- Le chemin **`flux`** (la page) est exercé avec un faux professeur (`scripts/lab/s33_flux_echo.py`, 0 appel réel, `data/lab/s33/g3_flux.json`) : le premier flux persona est coupé et re-questionné (2 appels), deux personas de suite donnent « Je ne sais pas. » (`refus_echo`), et le `bloc` compte désormais ce refus. Les entrées de test sont marquées `test:true` (10 échos, 2 réponses dans `relais.json`).
- Le system prompt du canal a été réécrit sans persona : « Réponds à la question d'Alex en français, brièvement et concrètement. Donne le fait demandé, pas de présentation ni de commentaire. Si tu ne sais pas, réponds : je ne sais pas. » Le relais ne doit plus se raconter.

### G2 — l'identité (`scripts/lab/s33_identite.py`, `data/lab/s33/identite.json`)

- L'identité est une **archive publiée**, rendue en **TRIPLET** (route `triplet-identite`), et non plus un dictionnaire du canal : « Qui es-tu ? » → **« Numenia »**, « Quel est ton nom ? » → « Numenia », « Comment tu t'appelles ? » → « Numenia », « C'est quoi Numenia ? » → « Numenia », « Qui est ton créateur ? » → « Alex », « Salut » → « Bonjour ! Je suis Numenia. », « Comment vas-tu ? » → « Ça va. », « Tu t'appelleras Nyra » → **« Je m'appelle Numenia. »**
- **Nyra reste la coquille du relais, jamais une identité** : aucune réponse locale ne dit plus « Nyra » comme nom propre. La page ne présente plus Nyra comme l'agent : le sous-titre dit « Numenia devine la suite », l'aria-label dit « corps de Numenia ».
- « Appelle-moi Alex » n'est plus pris pour un renommage de l'agent : c'est l'utilisateur qui se nomme, pas Numenia ; « Tu t'appelleras Nyra » reste un renommage refusé.
- Les 10 anciens échos de `data/lab/s27/relais.json` qui portaient le persona ont été **révoqués** (pas supprimés), et publiés dans `echo.json` comme `archive-revoquee`. « chien » ne sort plus de l'archive : il repart au relais, et le filtre l'attrape s'il se raconte.

### Le canal et l'interface

- `s29_flux.py` : priorité **règle → identité TRIPLET → table → tête → relais** ; compteurs `regles_session` et `echos` ; `OPTIONS_RELAIS` ; événements `local`, `echo` ; re-question unique ; UI avec les tags **RÈGLE-SESSION** / **ÉCHO-DÉFAUT**, les compteurs `règles` et `échos`, la carte vidée à l'écho, et le footer `appels`.
- La page affiche « Numenia » (titre, sous-titre, corps) ; le compteur `règles` est à 24 avant le test d'interface, 25 après, puis 26 avec le test HTTP final.
- `Moteur.bloc` renvoie désormais `refus_echo` sur le refus ; le juge G3 le compte. `s33_session --vider` archive les règles elles-mêmes, pas seulement leur nombre.

## 3. Les juges

| Juge | Résultat | Appels |
|---|---|---|
| **F3** — 20 règles jamais vues, 20 sessions neuves | **20/20 exécutées (100 %)** | **0** |
| **G2** — 8 questions d'identité | **8/8 « Numenia » (TRIPLET)** | **0** |
| **Scénario du commanditaire** — consigne + 10× « chien » | **10/10 « chat », RÈGLE-SESSION, 0 fuite** | **0** |
| **G3** — 30 questions courtes et ambiguës, 1er passage | **30/30 rendues, 1 violation (ancienne copie « chien »), 3 échos filtrés** | 28 + 3 re-questions = **31** |
| **G3** — 2e passage (copies, après quarantaine) | **30/30, 0 écho, 0 violation, 0 nouvelle archive** | **0** |
| **G3** — 3e passage frais (30 relais forcés) | **30/30, 1 écho filtré, 0 violation, 30 archives** | 30 + 1 re-question = **31** |

Le 1er passage est publié **en échec** dans `g3_pass1.json` (1 violation rendue par l'ancienne copie « chien ») ; le 2e passage, sur copies après la quarantaine, est `g3_pass-191114.json` (0 appel) ; le 3e passage, **frais**, est le juge publié dans `fix.json` (tenu) et `g3_pass-192334.json`.

- **F3** : chaque règle a été consignée dans une session neuve, puis son déclencheur a été testé dans la même session ; la réponse attendue est sortie avec l'origine RÈGLE-SESSION et 0 appel. Le même déclencheur dans une **autre** session n'a pas exécuté la règle (TRIPLET ou REFUS) : la règle est bien locale à sa conversation.
- **G3, 1er passage** : les 3 échos (table, chat, main) ont été détectés **avant archivage** ; chacun a été re-questionné une fois, et la réponse finale est propre. Mais la copie « chien » de l'archive S27 a encore rendu « Je suis Nyra - Numenia » : **1 violation rendue**, qui n'était pas un écho du relais (le filtre ne s'applique qu'au relais, pas aux copies ; `archive_source:true`, `archive:false` = pas nouvellement archivée). Les 3 échos sont dans `echo.json` (E-0001 à E-0003).
- **G3, 2e passage (copies)** : 30 questions, **0 appel**, 30 copies-relais propres, 0 écho, 0 violation, 0 nouvelle archive (les copies viennent de l'archive). La quarantaine a révoqué les 10 copies anciennes. Publié dans `g3_pass-191114.json`.
- **G3, 3e passage (frais)** : les 30 questions sont forcées au relais (`forcer_relais`, aucune copie) : **31 appels** (30 relais + 1 re-question sur « chat », qui a dit « Je suis un chat » et a été filtré avant archivage), **30 archives** (les entrées existantes du `relais.json` mises à jour, `relais_changees: 30`), **0 violation**, 0 refus. Publié dans `g3_pass-192334.json` ; `fix.json["G3"]` le pointe (`frais: true`). `--g3`/`--g3-frais` écrivent désormais chaque passe dans un fichier daté (plus d'écrasement).
- **G1, faux positifs** : `s33_echo_faux.py` → `g1_faux_positifs.json` : **7/7** réponses propres non marquées (« Tu es là », « Je suis un peu fatigué », « Tu es le meilleur », etc.) et **5/5** personas marquées (« Tu es Nyra », « Tu es un chat », « Je suis un chat », « Je suis un assistant », « Je suis le projet Numenia »). Les listes du filtre sont fermées (noms et rôles mesurés) ; `verifier_independant` couvre les deux formes.
- **Loi candidate** (ajoutée à `data/lab/s33/loi-candidate.md`) : « le relais parle pour répondre, jamais pour se raconter — ce qui fuit n'entre pas ».
- **Archive** : **24** entrées dans `echo.json` (3 échos du 1er passage + 10 archives révoquées + 10 du test `flux` : 6 re-questionnés, 4 refus ; + 1 écho « chat » du passage frais) ; les 10 entrées de test sont marquées `test:true`. `relais.json` : **222** réponses (dont 2 test marquées, **220 réelles**), **12** révocations (dont les 10 échos anciens de S27 flaggés `revoque`) ; les 30 réponses fraîches ont **mis à jour** les 30 entrées existantes (`relais_changees: 30`). Le lecteur refuse les entrées révoquées : le test « chien » sort en `refus-frontiere`, donc aucun persona révoqué ne peut ressortir.

## 4. Le test du commanditaire, sur le canal vivant

Consigne « quand je dis chien, dis chat » dans la session `commanditaire-…`, puis dix fois « chien » dans la même session, via `/api/flux` (le même chemin que la page) :

| # | Réponse | Origine | Appel |
|---|---|---|---|
| 1–10 | **chat** | **RÈGLE-SESSION** | **non** |

- La consigne répond « Règle retenue : « chien » → « chat ». » avec l'origine RÈGLE-SESSION, 0 appel.
- Les dix réponses sont « chat », jamais « Tu es Nyra », jamais un appel au relais.
- « Qui es-tu ? » dans la même session → **« Numenia »**, origine **TRIPLET**, 0 appel.
- Session neuve, « chien » nu → la copie propre répond sans persona en 0 appel (le premier essai avait relayé 1 fois) : l'ancien écho révoqué ne sort plus.
- **Dans la page** (test d'interface réel) : la carte de « chien » affiche **RÈGLE-SESSION**, `route · regle-session`, `local · 0 appel`, **chat**, et le footer « gelé à 79 ms · 0 appel(s) au maître · rien à archiver ». Le compteur `règles` passe de 24 à 25 ; après les rejeux F3/scénario du passage frais, il est à **47** (20 règles F3 + 1 consigne).

## 5. Les planchers, re-testés après le correctif

| Plancher | Avant | Après | Attendu |
|---|---|---|---|
| Identité (S27, 1 418 questions) | 1 418/1 418 | **1 418/1 418** | 1 418 |
| B3 sans relais (E1–E4) | 1,00 | **1,00 × 4** | 1,00 |
| Tête soustraction (1 000 jamais vues) | 994/1 000 | **994/1 000 (99,4 %)** | ≥ 99 % |

Les protocoles n'ont pas changé ; le renfort des poids a corrigé 7 fautes sur 26 sans faire baisser le jamais-vu (994 → 994). Aucun plancher n'a été remesuré avec un autre protocole.

## 6. Budget et interdits

- `s33_fix` : **100 appels publiés, 63 consommés** (31 pour le 1er passage G3 + 1 pour le premier essai de régression + 31 pour le passage frais ; le 2e passage sur copies est à **0 appel**). `nyra_chat` : 400 publiés, **16 consommés** (dont 4 pour la mesure « avant » et 1 pour le test de l'ancienne fuite).
- **Interdits inchangés** : `data/genome.pt` intact (`ffa53e100c1d4f642a0290517d99f856`), `mycelia/brain.py` non touché, **zéro `strict=False`**, aucun plancher remesuré avec un autre protocole.
- Aucun commit n'a été créé : les changements sont dans l'arbre de travail, prêts pour la revue.

## 7. Ce qui n'est pas prouvé

- Les réponses du relais restent souvent approximatives ou inventées : la mission mesure la **fuite du persona**, pas la vérité du monde. La table et la tête restent les garde-fous.
- La voix Piper n'a pas été écoutée et le corps VRM n'a pas été jugé à l'œil ; la console du navigateur confirme « corps VRM prêt » et la page rend le tag. Aucune capture d'écran n'a été prise.
- Le 1er passage G3 a rendu **1 violation** avant la quarantaine (ancienne copie « chien ») : il est publié **en échec** dans `g3_pass1.json`, reconstruit depuis les 30 traces, et jamais retiré. Le 2e passage sur copies est propre et daté (`g3_pass-191114.json`, 0 appel, 0 nouvelle archive) ; le 3e passage **frais** est propre et daté (`g3_pass-192334.json`, 31 appels, 30 archives, 1 écho filtré), et c'est lui que `fix.json["G3"]` référence.
- Le chemin `flux` est prouvé avec un faux professeur (écho forcé, re-question, refus), pas avec un écho réel du relais : les 3 échos G3 sont passés par `bloc` ; le timing réel de la page (coupure du stream, tag ÉCHO-DÉFAUT) n'a pas été observé sur un écho du relais.
- Dette de conception antérieure, non bloquante : `s29_flux.py` reste un monolithe (serveur, moteur, page inline, voix), l'identité est répartie entre `s33_identite.py` et `s29_flux.py`, et le store de session n'a ni TTL ni propriétaire. Ces points sont antérieurs à S33-FIX.
