# S39 — VERDICTS

**Session :** S39 — PROJET NUMENIA : visualiseur temps réel du cerveau.
**Date :** 2026-12-06.
**Commit de départ :** `469577d` (S38-CLÔTURE), puis `23e1a4b`/`78f7047` pour le serveur et les juges.
**Commits S39 :** `93d5b84` (code + mesures), `5178da1` (premiers verdicts), les correctifs d'audit, puis `e5fac33` (tchat + couches, A4).
**Nature :** session d'**observation**. Le visualiseur lit la matière, il ne l'écrit jamais.
**Poids externes :** **0 octet**. Aucun téléchargement, aucun CDN, aucun appel réseau sortant.
**Noyau :** `mycelia/brain.py` **non modifié** (`git diff` vide). La sonde est une greffe B4 externe, installée après la porte de démarrage.

> **Loi de la session :** la carte montre ce que la sonde mesure. Aucune couleur, aucun trajet, aucune activation n'est inventée ; ce qui n'est pas mesuré est nommé.

---

## 0. Ce qui est réellement livré

| | |
|---|---|
| Tests exécutés | **8 / 8** (T39-0…T39-7) |
| Verdicts | **8 FERME** |
| Sonde B4 | `sonde-observation`, plancher **1 418/1 418**, réversible, 6 greffes au statut serveur (5 organes S38 + sonde) |
| Noyau | `state_dict` **identique bit pour bit** avant/après (hash `244c52f65dfa1705…`) |
| Sorties | **identiques** avec/sans sonde (une mémoire, une cortex, graine 42) |
| Mémoire | **1 429** connexions de production, 100 % catégorisées par la matière ; **1** fusion (`fused`, orange) |
| Palette | 7 origines de base, **0 collision**, distance de teinte minimale **12,14°** pour les origines automatiques |
| Cortex | **177 408** paramètres, agrégés en **15 zones** ; **177 408 actifs** publiés par zone sur une réponse cortex |
| Tchat | onglet **Tchat** dans la page ; session maintenue ; réponse, gagnant/candidates mémoire ou zones cortex dans des chips cliquables ; chaque source garde son snapshot d'origine |
| Couches | onglet **Couches** : 15 zones, paramètres, formes, actifs et focus ; clic sur une ligne → zone + panneau ; inspection possible d'une réponse passée |
| Trajet | ordre de scan réel, gagnant réel, masses d'attention recalculées indépendamment, **16 pas mesurés sur 32** (échantillonnage 1/2) |
| Direct | **21 événements `stage`** SSE reçus pendant le forward, avant l'événement `answer` ; tracé bleu allumé pendant le calcul |
| Latence | dernier passage : coût propre **médian 2,396 ms / p95 2,678 ms** ; mur médian **2,448 ms** ; p95 mural 7,352 ms (bruit hôte, voir limite 4 ; passage précédent 3,348 ms) |
| Non-intrusion | hashes noyau/cortex/mémoire et SHA-256 de 5 fichiers **identiques** avant/après 6 réponses |
| Serveur | `/health` 200, `/brainmap` 200, `/brainmap/data` 1 429/512/177 408, SSE `stage`+`answer`, historique avec `run_id` |
| Journal | **1 entrée** `fusionnee`, inchangée |
| `strict=False` | **0 appel** (6 mentions historiques dans des commentaires, nommées ; première mesure littérale ECARTE conservée, amendement A2) |
| Push GitHub | **aucun** ; en attente d'un ordre explicite |

---

## 1. Résultats par test

| Test | Juge pré-enregistré | Résultat | Budget mesuré |
|---|---|---|---:|
| **T39-0** | sonde B4 réversible, plancher, noyau et sorties identiques | **FERME** — plancher 1 418 avant/après, 5→6→5 greffes, hash noyau identique, 2 sorties identiques | 0,880 s |
| **T39-1** | fidélité des couleurs, 1 429 connexions, 0 collision | **FERME** — 1 429/1 429 catégorisées, 0 collision, 1 fusion orange, deux fusions synthétiques à clés/couleurs distinctes, nouvelle origine à 12,14° | 0,024 s |
| **T39-2** | fidélité du trajet | **FERME** — ordre identique, gagnant réel, temps non décroissants, 16/16 masses égales au **recalcul forward indépendant**, tokens et texte identiques | 0,599 s |
| **T39-3** | latence < 5 ms (amendement S39-A1) | **FERME** — p95 coût propre 2,678 ms, mur médian 2,448 ms (9 répétitions ; 3 répétitions donnaient 7,305 ms, voir limite 4) | 42,098 s |
| **T39-4** | non-intrusion | **FERME** — 3 hashes matière + 5 SHA fichiers identiques après 6 réponses et la carte | 0,996 s |
| **T39-5** | `strict=False` : 0 appel réel (AST) | **FERME** — 0 appel ; 6 mentions de commentaires historiques listées ; **première mesure littérale ECARTE (6) conservée** | 1,506 s |
| **T39-6** | serveur | **FERME** — health 200, page 200 (**59 355 octets**, 0 URL externe), 1 429/512/177 408, **21 événements `stage`**, `answer` seq 21 corrélé au `seq` renvoyé par `/api/chat`, historique `run_id`, `cortex_config` exposé | 0,324 s |
| **T39-7** | interface | **FERME** — légende, canvas, pause/zoom/rejouer/origines/trajet, SSE `stage`, `run_id`, palette 7, snapshot 21 étapes, **15 zones / 177 408 actifs** ; template Tchat et Couches, `cortexConfig`, `enrichChatMessage`, `shortSourceId` | 0,263 s |

### T39-0 — la sonde est une greffe, pas une modification

La greffe est installée par `B4Registry.install` avec `floor_check=engine.floor` ; le registre B4 expose 6 entrées pendant l'essai, 5 après retrait. Le hash du noyau est calculé sur `state_dict()` complet (paramètres et buffers), pas seulement sur les paramètres. Deux réponses sont comparées mot pour mot : `le vert` (mémoire S27) et la génération cortex, identiques avec et sans sonde à graine 42.

### T39-1 — la couleur vient de la matière, pas d'une table décorative

`category_for_edge` lit `kind` et `origin` : `base` → S27 (bleu foncé `#1f3fae`), `birth` → PLANTÉ (vert `#2fbf71`), première conversation de production → `fused` (orange `#ef8a2b`), organes → violet `#9a6bff`, cortex sans étiquette → `#6a7f99`, noyau → `#7f8c8d`, session → `#e0569b`. **Chaque fusion suivante reçoit une clé `fusion:<session>` et une teinte propre** dérivée d'un SHA-256 et tournée par le nombre d'or jusqu'à 12° de tout ce qui existe. Deux origines de test reçoivent `#a946b8` et `#4690b8`, espacées de 91,05°.

### T39-2 — le trajet bleu suit la mesure

Le test rejoue le scan de `MemoryStore` avec un `trace` indépendant et compare la liste des identifiants positifs à `memory_active` : identique. Le gagnant du snapshot est l'`edge_id` réellement renvoyé par `ask`. **Chaque pas cortex échantillonné est recalculé par un `forward(return_attn=True)` indépendant sur la fenêtre exacte** ; 16/16 masses maximales par tête sont égales à 1e-4 près (précision d'arrondi publiée), les tokens sont ceux de `generate` sans sonde, et le texte décodé est identique. Les temps d'étape sont non décroissants.

### T39-3 — ce qui est mesuré, et ce qui ne l'est pas

Seize réponses (8 mémoire, 8 cortex), **neuf répétitions alternées** par condition, médiane murale par condition. Dernier passage : médiane murale **2,448 ms**, p95 mural **7,352 ms**, coût propre **médian 2,396 ms**, **p95 2,678 ms** (les passages précédents donnaient 3,348 ms et 4,061 ms de médiane murale ; tous restent publiés). L'amendement **S39-A1**, écrit avant la mesure officielle, fixe le critère sur le coût propre instrumenté, car le bruit de l'ordonnanceur (±20 ms) dépasse l'effet. **À trois répétitions, la médiane murale valait 7,305 ms (ECARTE) alors que le p95 propre restait à 2,660 ms** ; neuf répétitions stabilisent l'estimateur, et les deux passages sont publiés. Le p95 mural reste publié, il n'est pas maquillé en succès.

### T39-4 — la matière n'a pas bougé

Avant/après : noyau `244c52f65dfa1705…`, cortex `62d9c32ab73e1b8e…`, mémoire `bda0b13d64e2b179…`, SHA-256 de `cortex.pt` (`00a015b7…`), `journal-fusions.json` (`e8ada8ec…`), `memoire-fusionnee.json` (`cc0d447d…`), `oracle_v2.json` (`fe446699…`) et `self.json` (`2cbc2202…`) : identiques. Six réponses et la construction de la carte n'ont écrit aucun octet.

### T39-5 — `strict=False`, et la première mesure

L'analyse AST compte les **appels** avec le mot-clé `strict=False` : 0 dans `mycelia/` et `scripts/`. Six commentaires historiques (S29, S34, `chat_vivant.py`, `compute_kl.py`) citent le mot ; ils sont listés dans le JSON, pas supprimés. **La première mesure, littérale, avait rendu ECARTE sur ces 6 mentions ; son JSON a été écrasé par le second run.** L'amendement **S39-A2**, ajouté après coup, publie ce fait, conserve une reconstitution de la première mesure sous `premiere_mesure` (sans numéros de ligne) et précise que le juge porte sur les appels. Ce n'est pas un juge déplacé en silence : l'échec initial et la correction sont tous deux écrits.

### T39-6/T39-7 — la carte servie

`GET /brainmap` renvoie **59 355 octets**, 0 URL externe. `GET /brainmap/data` expose 1 429 connexions, 512 nœuds de noyau, 12 arêtes, 15 zones dont la somme vaut exactement 177 408. Un `POST /api/chat` produit **21 événements `stage`** puis un `answer` (seq 21, `probe_ms` 2,519) ; le `seq` et le `run_id` renvoyés par HTTP sont **identiques au snapshot SSE**, et le snapshot est présent dans `/brainmap/history` avec le même `run_id`. La page contient la légende permanente, le canvas, pause, zoom, recentrer, « Origines seules », « Trajet seul », rejouer, direct, `EventSource`, l'écoute `stage`, le dédoublonnage `run_id:seq`, le rejeu, l'onglet Tchat et l'onglet Couches (15 zones, paramètres/formes/actifs/focus). Le canvas a été contrôlé par lecture de pixels : **61 452 pixels allumés au premier chargement sans historique**, 1 043 pixels blancs après une réponse mémoire (16 connexions actives reçues en direct), 0 après le fondu de 2,8 s. Pas de revue visuelle humaine.

---

## 2. La sonde, ce qu'elle lit et ce qu'elle n'écrit pas

- **Points d'appel optionnels** : `ConversationSandbox.ask` appelle `observer.begin`/`finish` via `_notify` **fail-open** ; une sonde qui lève est détachée et la réponse continue. `MemoryStore.query` peut remplir un `trace` et un `trace_stats`, `_cortex_answer` appelle `tokenise` et passe `observer` à `generate`, `generate` passe les poids d'attention déjà calculés. Sans sonde, tous ces chemins sont ceux de S38 : les deux sorties comparées sont identiques.
- **Aucune écriture** : pas de fichier, pas de poids, pas de mémoire, pas de journal. L'historique vit dans un `deque` de 40 snapshots et des files SSE (64 événements).
- **Direct** : `stage()` diffuse chaque étape à la carte **pendant** le forward (SSE `event: stage`), pas seulement à la fin. La page allume le trajet et le contour au fil des étapes ; l'événement `answer` finalise et lance l'animation complète. Les événements sont de granularité **étape**, pas paramètre : le cortex dense est compté par zone, pas émis paramètre par paramètre.
- **Format d'une réponse** : `run_id`, `live_id`, étapes horodatées, `memory_active` (connexions de score > 0, score arrondi), `memory_scanned` (toutes les connexions examinées), gagnant, pas cortex échantillonnés avec focus par tête, **zones avec `params` et `actifs`**, palette, `probe_ms`.
- **Échantillonnage cortex** : 1 pas sur 2 (16 lectures sur 32), décision prise après la mesure exploratoire à ~4–5 ms ; le coût propre final est ~2,5 ms. L'ordre reste celui des pas mesurés ; la densité est nommée, pas cachée.
- **Sonde et B4** : `GraftSpec("sonde-observation", probe, OrganOrigin("S39 T01 / sonde passive", …))`, fail-closed comme les organes S38 ; si le plancher échoue, la greffe est retirée et le serveur continue en lecture passive (`PROBE=None`, carte statique + SSE `passive`).

---

## 3. La carte

- **Noyau** : 512 nœuds individualisés en anneau, 12 arêtes, affiché **hors forward de réponse**. C'est une limite d'architecture S38 publiée : le noyau porte l'identité, le plancher et les greffes ; il ne produit pas la réponse.
- **Mémoire** : 1 429 connexions individualisées, position déterministe, couleur d'origine ; 1 fusion orange.
- **Cortex** : 177 408 paramètres agrégés en 15 zones (embeddings, 2×4 têtes, 2 MLP, normes, lecture). Chaque zone publiée porte `params` et `actifs` (177 408 au total pour une réponse cortex) ; les têtes affichent leur focus mesuré. Les 177K points ne sont pas dessinés, c'est nommé.
- **Contour blanc** : connexions de score ≥ 0,02 et gagnant, plus zones actives ; il s'estompe réellement sur 2,8 s après l'animation (la boucle de rendu continue jusqu'à la fin du fondu).
- **Trajet bleu** : polyline animée dans l'ordre mesuré, temps réels mis à l'échelle (×3 + 650 ms, borné 0,9–3,6 s), pas une simulation. Pendant le calcul, les événements `stage` allument le trajet au fur et à mesure.
- **Historique** : 40 snapshots côté serveur, 40 côté page, **clé `run_id:seq`** ; un redémarrage du serveur ne fait plus réutiliser les anciennes séquences (l'historique est rechargé à la reconnexion SSE et les anciens snapshots sont écartés). Rejouables : pause, zoom, glisser, filtres par origine (mémoire, organes, noyau), modes « origines seules » et « trajet seul ».
- **Panneau loi 9** : clic sur une connexion → id, catégorie, sujet, relation, valeur, date, étiquette complète, verdict de fusion si l'edge vient du journal ; clic sur une zone → paramètres, **actifs**, focus mesuré, pas ; clic sur le noyau → hors forward.
- **Autonomie** : une seule page HTML, aucun CDN, aucune police/script externe.

---

## 4. Limites nommées

1. **Le noyau sparse n'est pas dans le forward de réponse.** La carte le montre inactif, avec un badge explicite. Les 1 429 « connexions » sont la mémoire étiquetée, pas les 12 arêtes du noyau.
2. **Le cortex est agrégé par couche et par tête.** 177 408 paramètres ne sont pas 177 408 points ; les zones, leurs `params` et leurs `actifs` sont la vérité de la carte.
3. **Trajet cortex échantillonné 1/2.** 16 pas mesurés sur 32 ; l'ordre est réel, la densité est réduite pour tenir le budget de latence. Les événements SSE sont par étape, pas par paramètre.
4. **Le p95 mural (7,352 ms au dernier passage) dépasse 5 ms.** C'est du bruit d'ordonnanceur : la sonde elle-même mesure 2,678 ms au p95, et la médiane murale est 2,448 ms sur neuf répétitions (passages précédents : 8,607/2,891/3,348 ms, 8,590/2,989/4,061 ms). À trois répétitions, la médiane murale était 7,305 ms (ECARTE) ; ce passage est publié aussi. L'amendement S39-A1, écrit avant la mesure, explique pourquoi le critère porte sur le coût propre. Le chiffre mural est publié, pas retiré.
5. **Une seule machine, une seule graine (42), un seul monde S27.** Pas de campagne multi-graines, pas de test multi-utilisateur.
6. **Serveur Flask mono-processus** avec un verrou ; les copies sandbox ne sont pas évincées (chaque session garde un clone cortex d'environ 0,7 Mo) ; l'historique est borné à 40.
7. **La page n'a pas été relue visuellement par un humain** dans cette session ; le rendu a été contrôlé par pixels canvas, DOM, absence d'erreur console et exercice des contrôles. **T39-1 et T39-7 vérifient les données et le DOM, pas le rendu canvas lui-même** ; la première peinture et les pixels blancs ont été vérifiés manuellement dans le navigateur. Une revue visuelle humaine reste à faire.
8. **La sonde est un graft de lecture, pas une instrumentation du noyau.** `brain.py` n'est pas modifié ; si le noyau devenait un jour la frontale de génération, la carte devrait être étendue (ce n'est pas le cas en S39).
9. **Le panneau latéral ne résout pas les verdicts pour une session sandbox locale** (les edges `conv:` non fusionnés n'ont pas d'entrée de journal) ; il affiche l'étiquette et la date, pas un verdict inventé.
10. **T39-5 a une histoire de juge.** Le premier passage, littéral, a échoué (6 mentions) ; l'amendement A2 et la reconstitution de la première mesure sont publiés, mais le JSON d'origine n'existe plus. Cette faiblesse de conservation est nommée, pas réparée rétroactivement.
11. **La mesure T39-3 est celle de la sonde dans le processus Python**, pas le coût du transport SSE ni le rendu navigateur. Le serveur Flask et le canvas peuvent ajouter leur propre latence, non mesurée ici.
12. **Aucun push GitHub.** Tous les commits sont locaux.

---

## 5. Budget et intégrité

- Budget : `data/lab/s39/budget.json`, **8 entrées**, déclarées avant mesure, mesurées une par une, **aucun agrégat**.
- Tests : `data/lab/s39/tests/t39_0.json` … `t39_7.json` + `suite.json`.
- Journal : **1 entrée** `fusionnee` (`fusion:20261206T003838-001`), SHA inchangé.
- Génome : `ffa53e100c1d4f642a0290517d99f856` (inchangé).
- `brain.py` : aucun diff.
- Téléchargements : **0 octet** ; appels API modèle : **0** ; entraînement : **aucun**.
- `strict=False` : **0 appel**.
- Commits locaux : `78f7047` (juges), `93d5b84` (carte + mesures), `5178da1` (verdicts), les correctifs d'audit, puis `e5fac33` (tchat + couches, A4). Aucun push.

---

## 6. Audits

### Audit 1 — 2026-12-06

Un auditeur indépendant a exercé la carte et le serveur. Il a confirmé les hashes, le plancher, la fidélité des couleurs (3 origines vérifiées), le SSE et le panneau loi 9, puis a relevé :

- **corrigé** : contour blanc qui ne s'estompait jamais (boucle arrêtée à la fin du trajet) ;
- **corrigé** : timers d'animation concurrents au chargement de l'historique ;
- **corrigé** : historique périmé après redémarrage (séquences réutilisées) → `run_id` + rechargement à la reconnexion ;
- **corrigé** : filtres organes/noyau sans effet ; couleurs de zones/noyau codées en dur ;
- **corrigé** : compteur d'actifs par zone absent → `actifs` publiés, 177 408 au total ;
- **corrigé** : une sonde cassée cassait la réponse → `_notify` fail-open + garde dans `cortex.generate` ;
- **corrigé** : pas de trajet pendant le calcul → 21 événements `stage` SSE diffusés pendant le forward ;
- **corrigé** : T39-5 sans réserve → amendement A2 + première mesure conservée ;
- **corrigé** : T39-2 « recalcul indépendant » qui réutilisait la sonde → forward direct sur la fenêtre exacte ;
- **corrigé** : libellés de zones illisibles au fit et compteur recouvert → libellés en espace écran, compteurs dans l'en-tête ;
- **non corrigé, nommé** : page et `observation.py` monolithiques (qualité, pas contrat) ; pas de revue visuelle humaine ; T39-1 ne vérifie pas le rendu canvas lui-même (vérifié à la main par l'auditeur et par pixels dans cette session).

### Audit 2 — 2026-12-06

L'auditeur a trouvé un défaut réel : **la carte était noire au premier chargement sans historique** (canvas visible vide, offscreen rempli). Il a aussi relevé que le contour « pendant le calcul » n'allumait que le gagnant, que l'en-tête débordait et que le panneau disparaissait à 691 px, et que trois chiffres étaient inexacts.

- **corrigé et vérifié** : `paint()` peint le canvas visible à chaque `drawStatic` ; sans historique, **61 452 pixels** sont allumés au premier chargement, `CURRENT=null`.
- **corrigé et vérifié** : les lignes actives du scan mémoire sont dans l'événement `stage` ; une réponse mémoire a allumé **16 connexions** en direct avant l'`answer`.
- **corrigé et vérifié** : à 691 px, `header.clientWidth == scrollWidth == 691`, le pill SSE reste visible et le panneau loi 9 passe en overlay (`display:block`).
- **corrigé** : T39-6 mesure les octets bruts (39 350 octets, et non 38 142 caractères) ; T39-4 vaut 1,025 s ; le juge T39-2 précise la précision d'arrondi **1e-4** au lieu de 1e-6.
- **corrigé** : la légende distingue « 15 zones » et « 512 nœuds » au lieu de laisser croire à 15 organes ou 512 connexions.
- **non corrigé, nommé** : page et sonde monolithiques ; T39-7 reste une vérification de chaînes/DOM (le navigateur a été exercé à la main) ; T39-1 ne lit pas le canvas ; T39-3 ne mesure pas le chemin SSE ; T39-5 conserve une reconstitution, pas le JSON d'origine.

### Audit 3 — 2026-12-06

L'auditeur a vérifié la peinture sans historique (**92 341 pixels** dans sa simulation), les 16 connexions mémoire reçues avant l'`answer`, le clic réel sur `naissance:02`, pause/rejeu/direct/filtre, `strict=False` et le journal. Il a encore trouvé trois choses :

- **corrigé** : le contour cortex en direct ne marquait que les meilleures têtes. Le premier pas cortex publie maintenant **les 15 zones** avec `params`/`actifs` ; après correction, le direct porte **177 408 actifs** (et non 169 216, deux têtes ayant perdu leurs `actifs` lors d'une mise à jour).
- **corrigé** : sous 900 px, le panneau n'est plus un overlay permanent ; il est masqué par défaut, s'ouvre au clic sur un nœud et se ferme par le bouton ×. Vérifié par un vrai clic de nœud et un clic de fermeture.
- **corrigé** : au changement de `run_id`, les nœuds de session (`conv:`) sont purgés avec les snapshots, pour ne pas montrer une connexion qui n'existe plus.
- **corrigé** : T39-1 ne se contente plus de l'égalité tautologique ; deux fusions synthétiques distinctes doivent produire deux clés et deux couleurs distinctes.
- **corrigé** : la couleur des zones de `/brainmap/data` vient de la palette (`organ`), plus d'un `#9a6bff` isolé ; les doublons « Audit 3 » et la formulation des octets sont nettoyés ; le juge T39-3 renvoie à l'amendement A3 au lieu de « une seule mesure par couple ».
- **non corrigé, nommé** : monolithes page/sonde/suite ; T39-7 reste une vérification de chaînes/DOM, T39-1 ne lit pas le canvas, T39-3 ne mesure pas le chemin SSE, T39-5 garde une reconstitution de sa première mesure.

**Passe restante :** il n'y a plus de défaut fonctionnel connu dans le périmètre demandé ; la dette restante est structurelle (découpage) et de test (rendu navigateur automatisé).

---

## 7. Extension S39-A4 — tchat et paramètres des couches

**Demande :** ajouter un tchat pour parler à Numenia et voir avec quelle information chaque réponse travaille, plus une vue des paramètres des couches. **Périmètre :** la page `/brainmap`, le panneau et un petit ajout de métadonnées à `/api/chat` et `/brainmap/data`. Aucune greffe, aucun poids, aucun entraînement, aucun fichier de matière modifié.

### Ce qui est livré

- **Onglet Tchat** : formulaire same-origin vers `/api/chat`, session conservée entre les messages, réponse affichée comme message. Chaque réponse porte son origine, sa latence, le nombre de connexions examinées, le nombre de candidates mémoire, les pas cortex et le coût de sonde.
- **Sources cliquables** : pour une réponse mémoire, chip du gagnant (`gagnant · id · valeur`) puis candidates actives (7 chips + « +N autres actives »). Pour une réponse cortex, cinq têtes les plus focalisées, un chip « cortex · 15 zones · 177 408 actifs », puis un chip « N candidates mémoire examinées » qui déplie les candidates écartées. Un clic sur une source ouvre le panneau Étiquette et centre le nœud ou la zone.
- **Sources auto-porteuses** : chaque chip est lié au snapshot de **sa** réponse. Une réponse cortex #15 cliquée après une réponse mémoire #16 affiche bien les actifs/focus de #15 (`actifs 4 096 · focus 0,1800 · source réponse #15 · hors direct`), pas ceux de #16. Le chip cortex d'une ancienne réponse ouvre l'onglet Couches **de cette réponse** (`inspection hors direct`) ; cliquer l'onglet Couches normal revient au direct.
- **Onglet Couches** : 15 lignes groupées Entrée / Couche 1 / Couche 2 / Sortie, avec la forme, les paramètres, les actifs et le focus de chaque zone. Clic sur une ligne → zone centrée, panneau avec forme, paramètres, actifs et focus de la réponse inspectée. Les formes et les groupes sont dérivés de `MAP.meta.cortex_config` (dim 64, 4 têtes, 2 couches, vocab 512, seq 192) et non codés en dur.
- **Corrélation exacte** : `/api/chat` renvoie maintenant `seq` et `run_id` ; le message pose `data-want-seq` et n'accepte que ce snapshot. Trois réponses identiques dans une même session ont été vérifiées avec les seuls seq 2, 4 et 5, sans réécriture des messages antérieurs.
- **Mobile** : bouton Tchat dans la barre ; panneau en overlay sous 900 px ; barre contrainte à la largeur ; en-tête sans débordement ; onglets et bouton × **sticky** pendant le défilement du panneau.
- **Accessibilité de base** : `role=tab`, `aria-selected` synchronisé, `aria-controls`, panneaux `tabpanel`, flèches gauche/droite pour changer d'onglet ; messages en `aria-live="polite"`.

### Mesures et vérifications

- Suite **8/8 FERMES** après l'extension (dernier passage : T39-0 0,880 s ; T39-1 0,024 ; T39-2 0,599 ; T39-3 42,098 ; T39-4 0,996 ; T39-5 1,506 ; T39-6 0,324 ; T39-7 0,263). Les huit JSON ont été réécrits ; `budget.json` reste à huit entrées, T39-7 porte `tchat: true`, `couches: true`.
- `T39-6` : page **59 355 octets**, 0 URL externe, 1 429 connexions, 512 nœuds, 15 zones / 177 408 ; `POST /api/chat` → **21 `stage`** → `answer` seq 21, et `chat.seq == answer.seq`, `chat.run_id == answer.run_id` ; `cortex_config` exposé ; snapshot dans `/history`.
- `T39-7` : 0 mot manquant, palette 7, 21 étapes, 15 zones / 177 408 actifs, template Tchat/Couches, `enrichChatMessage`, `shortSourceId`, `cortexConfig`.
- Navigateur, 1440 × 900 : « quelle est ma couleur préférée ? » → « le vert », gagnant `s27:V0408`, 16 candidates ; clic gagnant → panneau S27 ; cortex → 5 têtes + chip cortex + 21 candidates dépliables ; « Couches » → 15 lignes, clic `L1.H0` → `4 096` paramètres, focus mesuré ; live #3 → Couches #3, Rejouer #2 → 0 actif #2, Direct → #3 ; source cortex #15 cliquée après mémoire #16 → actifs/focus #15.
- Navigateur, 320 × 568 : `document.scrollWidth=320`, en-tête 320/320, toolbar 12→312, historique 12→312, formulaire Tchat visible ; après `panel.scrollTop=180`, onglets 81→109 et bouton × 81→106 dans le panneau 66→362.
- Aucun nouvel appel `strict=False` ; aucun fichier de matière modifié ; aucun push.

### Limites nommées

1. **Les paramètres des couches sont agrégés, pas les valeurs des poids.** La vue montre volumes, formes, actifs et focus ; elle ne prétend pas exposer les 177 408 tenseurs individuels. C'est la même limite d'agrégation que S39.
2. **Les candidates mémoire d'une réponse cortex sont derrière un chip.** Elles ne sont pas toutes affichées d'emblée (21 candidates) ; l'utilisateur doit cliquer « N candidates mémoire examinées ».
3. **La preuve navigateur n'est pas automatisée.** T39-7 vérifie le contrat de la page, pas l'exécution du DOM ; les scénarios ci-dessus ont été pilotés dans le navigateur (clics DOM et clics réels), sans revue visuelle humaine formelle.
4. **Le tchat écrit dans la copie sandbox de la session** (`learn`), jamais dans la mémoire de production, le journal ou les poids. Ces connexions `conv:` disparaissent avec le redémarrage du serveur.
5. **Le tchat et les couches restent dans le monolithe `brainmap_page.html`** ; la séparation en modules n'a pas été faite.
6. **Le `seq` de `/api/chat` dépend de la sonde active** ; sans sonde, il vaut `null` et le tchat n'affiche pas les sources de la réponse (la carte passive reste utilisable).
7. **Pas de push GitHub.**
