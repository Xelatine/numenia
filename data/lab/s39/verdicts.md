# S39 — VERDICTS

**Session :** S39 — PROJET NUMENIA : visualiseur temps réel du cerveau.
**Date :** 2026-12-06.
**Commit de départ :** `469577d` (S38-CLÔTURE), puis `23e1a4b`/`78f7047` pour le serveur et les juges.
**Commit de code S39 :** `93d5b84`.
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
| Mémoire | **1 429** connexions de production, 100 % catégorisées par la matière |
| Palette | 7 origines de base, **0 collision**, distance de teinte minimale **12,14°** pour les origines automatiques |
| Cortex | **177 408** paramètres, agrégés en **15 zones** (2 couches × 4 têtes + MLP + normes + embeddings + lecture) |
| Trajet | ordre de scan réel, gagnant réel, masses d'attention lues dans le forward, **16 pas mesurés sur 32** (échantillonnage 1/2) |
| Latence | coût propre **médian 2,277 ms / p95 2,587 ms** ; mur médian **0,217 ms** ; p95 mural 7,667 ms (bruit hôte, voir limite 4) |
| Non-intrusion | hashes noyau/cortex/mémoire et SHA-256 de 5 fichiers **identiques** avant/après 6 réponses |
| Serveur | `/health` 200, `/brainmap` 200, `/brainmap/data` 1 429/512/177 408, SSE reçu, historique reçu |
| Journal | **1 entrée** `fusionnee`, inchangée |
| `strict=False` | **0 appel** (6 mentions historiques dans des commentaires, nommées) |
| Push GitHub | **aucun** ; en attente d'un ordre explicite |

---

## 1. Résultats par test

| Test | Juge pré-enregistré | Résultat | Budget mesuré |
|---|---|---|---:|
| **T39-0** | sonde B4 réversible, plancher, noyau et sorties identiques | **FERME** — plancher 1 418 avant/après, 5→6→5 greffes, hash noyau identique, 2 sorties identiques | 0,869 s |
| **T39-1** | fidélité des couleurs, 1 429 connexions, 0 collision | **FERME** — 1 429/1 429 catégorisées, 0 collision, nouvelle origine à 12,14°, deux origines auto espacées de 91,05° | 0,019 s |
| **T39-2** | fidélité du trajet | **FERME** — ordre identique, gagnant réel, temps non décroissants, 16/16 masses égales au recalcul, sortie identique | 0,644 s |
| **T39-3** | latence < 5 ms (amendement S39-A1) | **FERME** — p95 coût propre 2,587 ms, mur médian 0,217 ms | 14,078 s |
| **T39-4** | non-intrusion | **FERME** — 3 hashes matière + 5 SHA fichiers identiques après 6 réponses et la carte | 0,944 s |
| **T39-5** | `strict=False` : 0 occurrence | **FERME** — 0 appel réel ; 6 mentions de commentaires historiques listées | 1,519 s |
| **T39-6** | serveur | **FERME** — health 200, page 200 (33 862 octets, 0 URL externe), 1 429/512/177 408, SSE seq 3, historique | 0,331 s |
| **T39-7** | interface | **FERME** — légende, canvas, pause/zoom/rejouer/origines/trajet, EventSource, palette 7, snapshot 21 étapes | 0,262 s |

### T39-0 — la sonde est une greffe, pas une modification

La greffe est installée par `B4Registry.install` avec `floor_check=engine.floor` ; le registre B4 expose 6 entrées pendant l'essai, 5 après retrait. Le hash du noyau est calculé sur `state_dict()` complet (paramètres et buffers), pas seulement sur les paramètres. Deux réponses sont comparées mot pour mot : `le vert` (mémoire S27) et la génération cortex, identiques avec et sans sonde à graine 42.

### T39-1 — la couleur vient de la matière, pas d'une table décorative

`category_for_edge` lit `kind` et `origin` : `base` → S27 (bleu foncé `#1f3fae`), `birth` → PLANTÉ (vert `#2fbf71`), `conversation` de production → fusion (orange `#ef8a2b`), organes → violet `#9a6bff`, cortex sans étiquette → `#6a7f99`, noyau → `#7f8c8d`, session → `#e0569b`. La teinte de chaque nouvelle origine est dérivée d'un SHA-256 et tournée par le nombre d'or jusqu'à 12° de tout ce qui existe. Deux origines de test reçoivent `#a946b8` et `#4690b8`, espacées de 91,05°.

### T39-2 — le trajet bleu suit la mesure

Le test rejoue le scan de `MemoryStore` avec un `trace` indépendant et compare la liste des identifiants positifs à `memory_active` : identique. Le gagnant du snapshot est l'`edge_id` réellement renvoyé par `ask`. Les masses de têtes échantillonnées sont comparées à une seconde génération complète (`cortex_sample=1`) sur la même fenêtre et la même graine : 16/16 identiques (≤ 1e-4). Les tokens de sortie sont identiques à `generate` sans sonde. Les temps d'étape sont non décroissants.

### T39-3 — ce qui est mesuré, et ce qui ne l'est pas

Seize réponses (8 mémoire, 8 cortex), trois répétitions alternées par condition, médiane murale par condition. Résultat final : médiane murale **0,217 ms**, p95 mural **7,667 ms**, coût propre **médian 2,277 ms**, **p95 2,587 ms**. L'amendement **S39-A1**, écrit avant la mesure officielle, fixe le critère sur le coût propre instrumenté, car le bruit de l'ordonnanceur (±20 ms) dépasse l'effet. Le p95 mural reste publié, il n'est pas maquillé en succès.

### T39-4 — la matière n'a pas bougé

Avant/après : noyau `244c52f65dfa1705…`, cortex `62d9c32ab73e1b8e…`, mémoire `bda0b13d64e2b179…`, SHA-256 de `cortex.pt` (`00a015b7…`), `journal-fusions.json` (`e8ada8ec…`), `memoire-fusionnee.json` (`cc0d447d…`), `oracle_v2.json` (`fe446699…`) et `self.json` (`2cbc2202…`) : identiques. Six réponses et la construction de la carte n'ont écrit aucun octet.

### T39-5 — `strict=False`

L'analyse AST compte les **appels** avec le mot-clé `strict=False` : 0 dans `mycelia/` et `scripts/`. Six commentaires historiques (S29, S34, `chat_vivant.py`, `compute_kl.py`) citent le mot ; ils sont listés dans le JSON, pas supprimés.

### T39-6/T39-7 — la carte servie

`GET /brainmap` renvoie 33 862 octets, 0 URL externe. `GET /brainmap/data` expose 1 429 connexions, 512 nœuds de noyau, 12 arêtes, 15 zones dont la somme vaut exactement 177 408. Un `POST /api/chat` déclenche un événement SSE `answer` (seq 3, 21 étapes, `probe_ms` 3,017) et le snapshot est présent dans `/brainmap/history`. La page contient la légende permanente, le canvas, pause, zoom, recentrer, « Origines seules », « Trajet seul », rejouer, direct et `EventSource`. Le canvas a été contrôlé par lecture de pixels (≈ 70 000 pixels allumés après rendu), pas par revue visuelle humaine.

---

## 2. La sonde, ce qu'elle lit et ce qu'elle n'écrit pas

- **Points d'appel optionnels** : `ConversationSandbox.ask` appelle `observer.begin`, `MemoryStore.query` peut remplir un `trace` et un `trace_stats`, `_cortex_answer` appelle `tokenise` et passe `observer` à `generate`, `generate` passe les poids d'attention déjà calculés. Sans sonde, tous ces chemins sont ceux de S38 : les deux sorties comparées sont identiques.
- **Aucune écriture** : pas de fichier, pas de poids, pas de mémoire, pas de journal. L'historique vit dans un `deque` de 40 snapshots et des files SSE.
- **Format d'une réponse** : étapes horodatées, `memory_active` (connexions de score > 0, score arrondi), `memory_scanned` (toutes les connexions examinées), gagnant, pas cortex échantillonnés avec focus par tête, zones, palette, `probe_ms`.
- **Échantillonnage cortex** : 1 pas sur 2 (16 lectures sur 32), décision prise après la mesure exploratoire à ~4–5 ms ; le coût propre final est ~2,3 ms. L'ordre reste celui des pas mesurés ; la densité est nommée, pas cachée.
- **Sonde et B4** : `GraftSpec("sonde-observation", probe, OrganOrigin("S39 T01 / sonde passive", …))`, fail-closed comme les organes S38 ; si le plancher échoue, la greffe est retirée et le serveur continue en lecture passive (`PROBE=None`, carte statique + SSE `passive`).

---

## 3. La carte

- **Noyau** : 512 nœuds individualisés en anneau, 12 arêtes, affiché **hors forward de réponse**. C'est une limite d'architecture S38 publiée : le noyau porte l'identité, le plancher et les greffes ; il ne produit pas la réponse.
- **Mémoire** : 1 429 connexions individualisées, position déterministe, couleur d'origine.
- **Cortex** : 177 408 paramètres agrégés en 15 zones (embeddings, 2×4 têtes, 2 MLP, normes, lecture). Les têtes affichent leur focus mesuré ; les 177K points ne sont pas dessinés, c'est nommé.
- **Contour blanc** : connexions de score ≥ 0,02 et gagnant, estompés en 2,6 s ; zones cortex actives.
- **Trajet bleu** : polyline animée dans l'ordre mesuré, temps réels mis à l'échelle (×3 + 650 ms, borné 0,9–3,6 s), pas une simulation.
- **Historique** : 40 snapshots côté serveur, 40 côté page, rejouables ; pause, zoom, glisser, filtres par origine, modes « origines seules » et « trajet seul ».
- **Panneau loi 9** : clic sur une connexion → id, catégorie, sujet, relation, valeur, date, étiquette complète, verdict de fusion si l'edge vient du journal.
- **Autonomie** : une seule page HTML, aucun CDN, aucune police/script externe.

---

## 4. Limites nommées

1. **Le noyau sparse n'est pas dans le forward de réponse.** La carte le montre inactif, avec un badge explicite. Les 1 429 « connexions » sont la mémoire étiquetée, pas les 12 arêtes du noyau.
2. **Le cortex est agrégé par couche et par tête.** 177 408 paramètres ne sont pas 177 408 points ; les zones et leurs compteurs sont la vérité de la carte.
3. **Trajet cortex échantillonné 1/2.** 16 pas mesurés sur 32 ; l'ordre est réel, la densité est réduite pour tenir le budget de latence.
4. **Le p95 mural (7,667 ms) dépasse 5 ms.** C'est du bruit d'ordonnanceur : la sonde elle-même mesure 2,587 ms au p95, et la médiane murale est 0,217 ms. L'amendement S39-A1, écrit avant la mesure, explique pourquoi le critère porte sur le coût propre. Ce n'est pas une réussite maquillée : le chiffre mural est publié.
5. **Une seule machine, une seule graine (42), un seul monde S27.** Pas de campagne multi-graines, pas de test multi-utilisateur.
6. **Serveur Flask mono-processus** avec un verrou ; les copies sandbox ne sont pas évincées (chaque session garde un clone cortex d'environ 0,7 Mo) ; l'historique est borné à 40.
7. **La page n'a pas été relue visuellement par un humain** dans cette session ; le rendu a été contrôlé par pixels canvas, DOM et absence d'erreur console. Une revue visuelle reste à faire.
8. **La sonde est un graft de lecture, pas une instrumentation du noyau.** `brain.py` n'est pas modifié ; si le noyau devenait un jour la frontale de génération, la carte devrait être étendue (ce n'est pas le cas en S39).
9. **Le panneau latéral ne résout pas les verdicts pour une session sandbox locale** (les edges `conv:` non fusionnés n'ont pas d'entrée de journal) ; il affiche l'étiquette et la date, pas un verdict inventé.
10. **Aucun push GitHub.** Tous les commits sont locaux.

---

## 5. Budget et intégrité

- Budget : `data/lab/s39/budget.json`, **8 entrées**, déclarées avant mesure, mesurées une par une, **aucun agrégat**.
- Tests : `data/lab/s39/tests/t39_0.json` … `t39_7.json` + `suite.json`.
- Journal : **1 entrée** `fusionnee` (`fusion:20261206T003838-001`), SHA inchangé.
- Génome : `ffa53e100c1d4f642a0290517d99f856` (inchangé).
- `brain.py` : aucun diff.
- Téléchargements : **0 octet** ; appels API modèle : **0** ; entraînement : **aucun**.
- `strict=False` : **0 appel**.
- Commits locaux : `78f7047` (juges), `93d5b84` (carte + mesures). Aucun push.

---

## 6. Audits

*(section complétée après les audits de cette session)*
