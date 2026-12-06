# S39 — JUGES POSÉS AVANT MESURE

**Session :** S39 — visualiseur temps réel du cerveau.
**Date de pose :** 2026-12-06, avant l'écriture du code du visualiseur et avant toute mesure.
**Règle :** ces seuils sont figés. Une mesure qui échoue reste dans les JSON ; elle ne se réécrit pas. Un amendement doit être daté, motivé, et conservé à côté de la mesure initiale.

## Contrat d'observation

Le visualiseur **lit**, il n'écrit jamais dans la matière. Une sonde est une greffe B4 : elle porte son origine, elle est réversible, chaque installation vérifie le plancher 1 418/1 418, et l'échec est fail-closed (retrait immédiat). Si la sonde ajoute plus de 5 ms par réponse, elle est retirée et le visualiseur passe en lecture passive.

## Tests et juges

| Test | Juge pré-enregistré | Budget déclaré |
|---|---|---|
| **T39-0** | La sonde est une greffe B4 `sonde-observation` : plancher **1 418/1 418** avant et après installation ; retrait réversible ; le `state_dict` du noyau est **identique bit pour bit** avant/après ; deux sorties (une mémoire, une cortex) sont **identiques** avec et sans sonde, graine 42 ; le registro B4 repasse à 5 greffes après retrait. | 20 s, 0 octet téléchargé |
| **T39-1** | **Fidélité des couleurs** : pour les 1 429 connexions de production, 100 % reçoivent la catégorie imposée par la matière (`kind` + `origin`) — base S27 → bleu foncé, `birth`/`PLANTÉ` → vert, conversation fusionnée → orange, organes S38 → violet, cortex non étiqueté → gris ; **0 collision** entre origines distinctes (distance de teinte ≥ 12°), et une origine nouvelle reçoit une couleur distincte sans écraser les précédentes. Échantillon exhaustif, pas un tirage. | 10 s |
| **T39-2** | **Fidélité du trajet** : les étapes d'un snapshot ont des `t_ms` **non décroissants** ; la liste des connexions scannées est exactement l'ordre de `MemoryStore.edges` (filtres appliqués) ; le gagnant est **l'`edge_id` réellement renvoyé** par `ask` ; les masses de têtes enregistrées par la sonde sont **égales** (≤ 1e-6) à un recalcul indépendant sur la même fenêtre avec les mêmes poids ; les tokens de sortie sont identiques à `generate` sans sonde (graine 42). Échantillon : 1 réponse mémoire + 1 réponse cortex. | 25 s |
| **T39-3** | **Latence** : sur 16 réponses (8 mémoire, 8 cortex), l'écart `avec sonde − sans sonde` a une **médiane < 5 ms** et un **p95 < 5 ms**, graine 42, mêmes questions, même ordre ; la mesure alterne sonde éteinte/allumée. Une seule mesure par couple, pas de moyenne cachée. | 90 s |
| **T39-4** | **Non-intrusion** : après une session de visualisation de 6 réponses (mémoire + cortex) et la lecture de `/brainmap/data`, les hashes du noyau, du cortex et de la mémoire sont **identiques** à l'octet près ; les SHA-256 de `cortex.pt`, `journal-fusions.json`, `memoire-fusionnee.json` et `corpus` S27 sont identiques ; aucune écriture n'a lieu. | 40 s |
| **T39-5** | `strict=False` : **0 occurrence** dans `mycelia/` et `scripts/` (hors `.venv`, hors caches). | 5 s |
| **T39-6** | **Serveur** : `/health` 200 ; `/brainmap` 200 ; la page ne charge **aucune ressource externe** (0 URL `http://` ou `https://` hors loopback) ; `/brainmap/data` expose **1 429** connexions, **512** nœuds de noyau, et des zones cortex dont la somme des paramètres vaut **177 408** ; un `POST /api/chat` produit un événement **SSE** `answer` en < 5 s ; `/brainmap/history` contient ce snapshot ; la réponse HTTP reste celle de S38. | 30 s |
| **T39-7** | **Interface** : la page contient la légende permanente, le canvas, les contrôles pause/zoom/rejouer/filtre/origines-seules/trajet-seul, un `EventSource` ; la palette expose au moins 5 origines ; chaque snapshot porte ses étapes, ses actifs et sa palette. | 5 s |

## Amendement S39-A1 — 2026-12-06, avant la mesure officielle de T39-3

Le temps mural de cet hôte varie de ±20 ms d'une réponse à l'autre (mesures exploratoires : écarts de −31 ms à +26 ms pour une sonde dont le coût propre mesuré est ~2 ms). Un p95 mural à 5 ms n'est donc pas résoluble : le bruit dépasse l'effet. La mesure de T39-3 est précisée **avant** l'exécution officielle, sans changer l'intention (dégradation < 5 ms) :

- **critère principal** : p95 du coût propre instrumenté `probe_ms` (temps passé dans les rappels de la sonde, construction du snapshot incluse) **< 5 ms** ;
- **critère secondaire** : médiane de l'écart mural avec−sans **< 5 ms** ;
- le **p95 mural** est rapporté dans le JSON et `verdicts.md` comme observation, pas comme critère : il mesure l'ordonnanceur de l'hôte, pas la sonde.

Le coût propre n'inclut pas les ajouts de score dans `MemoryStore.query` (seuls les scores non nuls sont tracés) ni les `getattr` ; ils sont couverts par la médiane murale. L'échantillonnage cortex 1 pas sur 2 est une décision de conception, nommée dans `verdicts.md`.

## Ce que ces juges ne prouvent pas

- Ils ne prouvent pas que le noyau sparse calcule la réponse : il ne la calcule pas (limite d'architecture S38, publiée). La carte montre le noyau comme **hors forward de réponse**, jamais comme actif.
- Ils ne prouvent pas la beauté ni l'ergonomie ; le rendu est vérifié par inspection DOM/canvas et capture, pas par un test utilisateur.
- Le cortex est agrégé par couche et par tête : 177 408 points individuels ne sont pas affichés, c'est nommé.
- Une seule graine (42), un seul monde S27, un seul serveur mono-processus.
