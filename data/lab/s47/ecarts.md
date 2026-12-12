# S47-P2 — Tableau des écarts

Ce tableau compare la liste d'éléments de S47-P1 (telle que fournie dans la
mission S47-P2) au Numenia réel, mesuré le 12 décembre 2026.

**Avertissement de provenance.** Le fichier `data/lab/s47/architecture.md` de
S47-P1 n'était pas présent dans le dépôt au début de cette session. La colonne
« P1 (reconstruit) » reprend donc les formulations de la mission, pas une
citation du fichier absent. Aucun élément n'est supprimé : chaque élément nommé
dans la mission a une ligne. Les seules **estimations conservées** sont les
cibles de la phase 3, clairement marquées ; aucune estimation chiffrée de P1 n'a
pu être vérifiée puisque le texte P1 manque.

Verdicts : **conforme** = le réel correspond ; **corrigé** = le réel diffère,
la révision dit comment ; **estimation conservée** = cible non mesurée, gardée
comme programme et non comme résultat.

| # | Élément S47-P1 (reconstruit) | Ce que P1 supposait | Réel mesuré | Verdict | Correction / raison |
|---:|---|---|---|---|---|
| 1 | Le document P1 lui-même | `data/lab/s47/architecture.md` existe et sert de base | Fichier absent, dossier `s47` absent, aucun commit S47 | **corrigé** | La révision reconstruit la liste depuis la mission et le dit en tête. Aucun P1 cité mot pour mot. |
| 2 | Zone mémoire = une zone à créer | Une architecture mémoire théorique à construire | La mémoire existe déjà : `memoire.jsonl`, `dialogues.jsonl`, 3 cartes d'anatomie, journal de poses, provenance de test, paquet S44/S46 | **corrigé** | La zone devient l'**unification de traces existantes**, pas une création. |
| 3 | Couche chaude = bus d'état | Un bus d'état « déjà défini » dans le document | SSE compact `GET /library/events`, **10 303 octets sur Go2** (3 967 sur Agilex Piper), 10 Hz, état recalculé à 25 Hz | **conforme** | Le bus est réel ; le transport réel est Flask/SSE, pas Rust. |
| 4 | Couche tiède = `memoire.json` | Fichier `memoire.json` du paquet | Le fichier réel est **`memoire.jsonl`** : 3 622 o, 9 événements (1 présence code 8 + 8 gestes codes 3-6), digest `f2af0ab3…` | **corrigé** | Nom, format et contenu exacts rétablis ; l'étiquette loi 9 est portée par chaque événement, pas par des poids. |
| 5 | Couche tiède = carte d'anatomie apprise | Une carte d'anatomie générale | 3 cartes seulement : bipède 20/20, bras 20/20, quadrupède 20/20 ; 100 paramètres chacune ; pas de carte Go2/Panda | **corrigé** | La carte est réelle mais **partielle** ; la couche tiède ne peut pas prétendre couvrir les deux corps de `/library`. |
| 6 | Couche froide = journal de poses | Journal S46 hachable, global | `data/lab/s46/tracking/live_*.jsonl` : 50 Hz, 18 segments pour le bipède (tous pour les autres), 1 740 o/ligne, 10,4 Mo/120 s, 234 Mo sur disque, SHA-256 du fichier entier | **corrigé** | Le journal est **S46**, pas `/library`. Hash au fichier, pas chaîne par ligne ; rétention non définie. |
| 7 | Couche froide = journal de provenance | Journal de provenance S46-B T3 | `data/lab/s46b/tests/provenance.jsonl` : 15 lignes, 14 060 o, 15/15 recomposés ; le direct ne garde que la dernière provenance | **corrigé** | C'est un **journal de test**, pas un journal continu. La révision le nomme comme tel. |
| 8 | Chaque couche : format, accès, coût mesuré ou à mesurer | Coûts estimés dans P1 | Mesurés : mémoire 0,384 ms ; dialogues 0,339 ms ; anatomie 0,317–0,331 ms ; provenance 0,325 ms ; poses 426,3 ms (parse) et 6,9 ms (SHA-256) | **corrigé** | Les estimations sont remplacées par des mesures sur cette machine. Les coûts non mesurés sont dits « non mesurés », pas inventés. |
| 9 | Règle : la mémoire influence la DÉCISION, jamais les moteurs | Règle théorique | Règle écrite ; `/library` ne lit pas la mémoire ; `/salle` l'utilise pour le rappel et la route de langage, pas pour les moteurs | **conforme** (règle) | La règle est conservée et précisée. L'application motrice est **phase 3**, pas un acquis. |
| 10 | Zone langage = « l'existant » | Une zone langage générique | S40 L3 42 099 712 paramètres, hash `c90959d1…`, identité 8/8, holdout 6/8 ; Piper 63 221 984 o + Vosk 68 483 807 o, hors matière, 0 réseau | **corrigé** | La zone est nommée par ses organes réels, pas par un concept. |
| 11 | Zone langage : ce que la phase 3 ajoutera | Ajouts déclarés au-dessus de l'existant | Non construit : contexte mémoire, état de dialogue, juges de identité/provenance | **estimation conservée** | Cibles gardées comme programme ; aucune mesure, donc aucune revendication. |
| 12 | Zone réflexes/jambes ancrée sur Go2 | Les compétences apprises sont les premières du chemin réflexe | Go2 : `debout` 5/5, `avant` 1,703 m, `recul` −0,987 m, `virage` ±90° ; routeur 5/5, têtes seules 3/5 | **conforme** | L'ancrage est réel. La révision ajoute les plafonds et le fait que le 5/5 est le routeur. |
| 13 | Limites des réflexes | Non détaillées dans P1 | Relèvement A1 négatif ; pente 0/4 ; degré 0/6 ; saut, poussée, danse, salut non revendiqués ; endurance non mesurée | **corrigé** | Les limites sont publiées dans la zone, pas cachées dans un verdict séparé. |
| 14 | Zone contrôle moteur ancrée sur Panda + Go2 | Deux corps, une chaîne | Go2 12 moteurs, 5 têtes ; Panda 7 actionneurs, 1 tête ; Rust 0,224 ms/pas ; portes manuelles 410 | **conforme** | L'ancrage est exact ; la révision le rend explicite. |
| 15 | T1–T4, exigences permanentes de la zone | Tests anti-triche connus | T1 0 hit ; T2 1,703 m → −0,009 m (ablation) ; T3 15/15 ; T4 Go2 5/5, Panda 2/3 ; R6 loi 9 100 % | **conforme** | Conservés comme exigences permanentes ; Panda 2/3 reste un échec publié. |
| 16 | Le cycle « d'un instant » | Cycle sans le flux réel | Intent → matière 25 Hz → entrées nommées → Rust/MuJoCo → image 25 Hz → SSE 10 Hz → HUD ; panne SSE → sondage 500 ms ; image → 3 s ; SSE inactif → 10 s | **corrigé** | Le cycle intègre le flux SSE réel, le HUD de vérité et le tracking du rendu (S46). |
| 17 | Les 5 têtes actuelles | Cinq têtes, noms et plafonds | 5 têtes actives : `go2_debout`, `go2_avant`, `go2_virage`, `go2_arriere`, `panda_reach` ; 6e fichier `go2_locotion` = copie de `go2_avant`, non routée | **corrigé** | Les noms, poids, générations, hashes et juges sont donnés ; le doublon est nommé. |
| 18 | Plafonds et juges connus | Des plafonds génériques | Debout 4 s/0,020 m ; avant 5 s/1,703 m ; recul 5 s/−0,987 m ; virage ±90,6/−88,7° ; Panda 2/3 (5,7 cm) | **corrigé** | Chaque plafond est une mesure, pas une estimation. |
| 19 | Entrées nommées actives | `[type,id,valeur]` | Rust documente `[moteur,id,valeur]` ; la matière émet `{id, valeur}` ; Go2 12, Panda 7 ; ack `source=policy_hash` | **corrigé** | La forme exacte est rétablie ; « type » est la famille `moteur`, pas un champ JSON séparé. |
| 20 | Toucher par zones | Entrée active | 72 zones, 20 000 taxels, 20/20 discrimination ; 20 000 → 3 005 o (calme), 3 372 o (contact) ; actif dans `/body` S46, **pas branché dans `/library`** | **corrigé** | Le toucher est actif dans l'état `/body` S46 ; il n'est pas une entrée de `/library`. |
| 21 | Audio/texte via Piper/Vosk locaux | Entrée active | Piper + Vosk locaux, 0 réseau, cycle 2,16–2,87 s, 3/3 sous 3 s ; dans `/salle`, pas `/library` | **conforme** | Réel et local. La révision précise le lieu et le fait que ces outils sont hors matière. |
| 22 | `memoire.json` du paquet | Présences, gestes, souvenirs loi 9 | `memoire.jsonl` 9 événements, digest `f2af0ab3…`, `memory_sha` dans le hash de matière ; dialogues 3 lignes | **corrigé** | Même correction que la ligne 4, appliquée au paquet. |
| 23 | Journal de poses hachable | Hash par pas ou par ligne | SHA-256 du fichier entier à la fermeture ; `replay_check()` ; pas de chaîne de hash par ligne | **corrigé** | « Hachable » est vrai au fichier ; la chaîne par ligne reste à construire. |
| 24 | Journal de provenance | Journal continu | 15 échantillons de test, 0,325 ms ; le direct expose seulement la dernière provenance | **corrigé** | Le journal continu est déplacé en phase 3, pas présenté comme acquis. |
| 25 | Carte d'anatomie apprise | Couvre les corps | 3 cartes S46, 20/20, 20/20, 20/20 ; pas de Go2/Panda | **corrigé** | La couverture est limitée aux corps S46. |
| 26 | Serveur Rust (SSE 10 Hz, repli sondage) | Le serveur Rust sert le SSE | Le Rust est un processus **stdio** ; le serveur HTTP est **Flask/Python** ; SSE 10 Hz, repli 500 ms, fermeture 10 s | **corrigé** | Erreur d'architecture corrigée : Rust = pont physique, Flask = serveur. |
| 27 | Rendu stylisé + HUD de vérité | Un seul rendu stylisé | `/library` : image MuJoCo brute + HUD de vérité ; `/robot` S46 : rendu glTF stylisé + HUD ; `/body` S46 : anatomie et tracking 50 Hz | **corrigé** | Trois chemins distincts ; P1 les confondait. |
| 28 | Chaîne matière → entrées → moteur → simu → tracking → rendu | Chaîne unique | Réelle sur `/library` jusqu'au rendu ; le tracking 50 Hz est en S46 (`/body`/`/robot`), pas sur `/library` | **conforme** (chaîne) | La chaîne est conservée ; la révision sépare les deux rendus et leurs journaux. |
| 29 | Aucun raccourci, 0 action en dur, ablation obligatoire | T1/T2 | T1 0 hit ; T2 1,703 m → −0,009 m (thigh zéro) et −0,266 m (bruit σ=0,35) | **conforme** | Conservé comme règle permanente. |
| 30 | Identité S40 : 8/8, holdout scellé | Identité intacte, holdout scellé | Restitution 8/8 ; holdout **6/8** scellé, hash `460f6946…` ; hash `c90959d1…` | **corrigé** | Le holdout n'est pas 8/8. Les deux chiffres sont publiés ensemble. |
| 31 | Loi 9 à 100 % | Toutes les têtes | 169/169 × 4 + 112/112 = **788/788**, couverture 100 %, rechargement strict | **conforme** | Vérifié par `test_s46b.py` R6 (10/10 en 5,9 s). |
| 32 | 0 octet de poids d'IA | Aucun poids externe | 0 dans la matière ; bibliothèque = MJCF seulement ; Piper/Vosk = 125,6 Mio d'outils hors matière, 0 réseau | **corrigé** | La formulation distingue « matière » et « outils ». |
| 33 | « La mémoire est SA mémoire » | Une mémoire propre à Numenia | Les traces sont bien les siennes : présence, gestes, dialogues, cartes, films ; mais la décision motrice n'est pas encore conditionnée | **corrigé** | La propriété des traces est réelle ; l'influence motrice est explicitement renvoyée en phase 3. |
| 34 | Greffes de phase 3 | Programme | 6 greffes déclarées : entrée mémoire, provenance continue, archive froide, anatomie Go2/Panda, toucher `/library`, réponse mémoire | **estimation conservée** | Aucune n'est mesurée ; elles restent des cibles, pas des compétences. |
| 35 | Échecs et limites publiés | Principe | Panda 2/3 ; pente 0/4 ; degré 0/6 ; relèvement négatif ; saut/poussée/danse/salut non revendiqués | **conforme** | Conservés et repris dans les zones. |
| 36 | Inventaire « tout ce qui existe » | Les cinq têtes suffisent | 5 têtes + branches S41 2D (198 paramètres), S42/S44 3D (29 119), S43 gestes (1 865), S45 gestes (1 865), S45 démonstration | **corrigé** | Section 1.10 ajoutée : les branches hors `/library` sont datées et situées. |
| 37 | Étiquetage loi 9 de tous les artefacts | Tous les journaux sont étiquetés | Mémoire : codes 3-6 et 8 ; cartes : origine 1 et registre ; poses : **pas de code par ligne** ; provenance : `policy_hash`, pas de code propre | **corrigé** | La dette est nommée dans 1.5, 1.6, 2.4 et la règle 8.1 ; elle n'est pas comptée comme couverte. |

## 1. Estimations conservées, et pourquoi

Trois familles seulement restent des estimations :

1. **Les cibles de la phase 3** (lignes 11 et 34). Aucune n'a de mesure : les
   garder comme programme est honnête, les présenter comme acquises ne le serait
   pas.
2. **Les coûts non mesurés** : rétention de l'archive froide, coût d'une entrée
   mémoire dans la matière, coût d'un journal de provenance continu. Ils sont
   écrits « à mesurer » et ne sont jamais utilisés comme résultat.
3. **La couverture future de l'anatomie Go2/Panda**. La méthode S46 existe, mais
   aucune carte n'a été apprise pour ces deux corps.

Aucune estimation chiffrée de P1 n'a pu être vérifiée : le fichier P1 est absent.
Si le commanditaire le fournit, la colonne « P1 (reconstruit) » doit être
remplacée par ses citations exactes et le tableau rediffé.

## 2. Aucune suppression silencieuse

Les formulations remplacées sont nommées, pas effacées :

| Formulation P1 (reconstruite) | Devient dans S47-P2 | Pourquoi |
|---|---|---|
| « zone mémoire à créer » | « unification de traces existantes » | `memoire.jsonl`, cartes, journaux et paquet existent déjà |
| `memoire.json` | `memoire.jsonl` | nom et format réels |
| « serveur Rust qui pousse le SSE » | « pont Rust stdio + serveur Flask/SSE » | le Rust ne sert pas HTTP |
| « rendu stylisé + HUD » dans `/library` | « image MuJoCo brute + HUD dans `/library` ; rendu glTF dans `/robot` » | deux chemins différents |
| « journal de provenance continu » | « 15 échantillons T3 ; dernière provenance en direct » | aucun journal continu n'existe |
| « tracking de `/library` » | « tracking 50 Hz de S46 (`/body`/`/robot`) » | `/library` n'écrit pas de journal de poses |
| « holdout 8/8 » (si P1 le supposait) | « restitution 8/8 + holdout scellé 6/8 » | le holdout officiel a 8 questions et 6 réussies |

Aucun élément de la liste P1 n'est retiré. Les éléments non applicables sont
marqués **estimation conservée**, jamais supprimés.

## 3. Ce que cette révision ne peut pas vérifier

- Le texte exact de P1 et ses éventuels chiffres : fichier absent.
- Le rendu visuel de `/library` après cette session : aucun code n'a changé,
  aucune capture n'a été refaite pour ce document.
- Une mémoire qui influencerait réellement les moteurs : elle n'existe pas
  encore ; c'est une greffe de phase 3.
- Un journal de provenance continu : il n'existe pas ; T3 est un test.
- Une carte d'anatomie Go2/Panda : elle n'existe pas.
- La rétention à long terme des 234 Mo de journaux de poses : aucune politique
  n'est définie.

## 4. Vérifications de la session

| Vérification | Résultat |
|---|---|
| Identité S40 | **8/8** ; holdout scellé **6/8** ; hash `c90959d1…` |
| Loi 9 | **788/788** (169 × 4 + 112), couverture 100 %, rechargement strict |
| Suite S46-B | **10/10** en 5,9 s (T1–T4, R1, R2, R6) |
| Code modifié | **aucun** ; document seulement |
| Téléchargement / entraînement | **aucun** |
| Commit | document S47-P2, voir `git log -1 -- data/lab/s47` |
| Push | **en attente**, aucun push |
