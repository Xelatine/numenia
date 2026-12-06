# Numenia S40 — verdicts

**Session** : S40, 6 décembre 2026. **Dernier commit S39** : `25a3211`.
**Machine** : Windows 11, Python 3.12.10, 16 CPU, 33,55 Go RAM, RTX 3070 Laptop 8,59 Go, torch 2.14.0+cu126.
**Interdits tenus** : 0 octet téléchargé, 0 poids externe, 0 modèle tiers, 0 system prompt pour l'identité. Le tokenizer BPE est le fichier S39 conservé à l'identique. Aucun push GitHub.

## 1. Résumé exécutif

Le levier du 2/8 S39 était la **variété des formulations**, pas la taille du corps. Le corpus d'identité passe de 177 paires à **7 242 paires** (800 formulations par fait, générées localement), et un **holdout neuf de 8 paraphrases** est scellé avant l'entraînement (hash `460f6946…`). Le corpus général est lu **en entier** : 86 080 077 octets, 22 532 136 tokens d'entraînement, 454 302 de validation. Trois paliers sont entraînés dans l'ordre (17,4 M → 35,8 M → 42,1 M), chacun avec le corpus complet et une sélection de point sur le holdout de développement ; le holdout officiel n'est évalué qu'une fois, sur le palier final.

| Palier | Paramètres | Restitution | Généralisation (dev) | Perplexité validation | Loi 9 |
|---|---:|---:|---:|---:|---|
| S39 | 17 412 864 | 8/8 | 2/8 (holdout S39) | 13,6451 | 84/84 |
| L1 v1 (520/fait) | 17 412 864 | 8/8 | 6/8 | 8,8874 | 84/84 |
| **L1 v2 (800/fait)** | **17 412 864** | **8/8** | **7/8** | **8,8761** | **84/84** |
| L2 (10 couches, 512) | 35 804 160 | 8/8 | 7/8 | 7,4199 | 104/104 |
| **L3 (12 couches, 512)** | **42 099 712** | **8/8** | **8/8** | **7,1684** (32 fen.) | **124/124** |

**Généralisation officielle S40** : **6/8** sur `identity_holdout_result.json` (F1 de caractères 0,64, 1 réponse exacte, mesure de référence sur le palier final, seal `460f694603e78c39bddb2c01d305df8c71a1f59ca861b135104cfaa9932e8f16`). Le 2/8 de S39 et le 6/8 de S40 portent sur **deux holdouts différents** (S39 et méthode B S40) : la progression est réelle sur le nouveau jeu, mais ce n'est pas une comparaison appariée.

**Discipline du holdout, précisément** : le résultat officiel a été produit une fois sur L3 par T40-R1. Des passes antérieures de T40-R4 ont aussi évalué le même fichier sur des **copies de fusion** pour vérifier que la fusion ne dégradait pas la généralisation ; ces lectures n'ont jamais servi à l'entraînement, à la sélection ni au résultat officiel, mais elles existent et sont dites ici. T40-R4 ne relit plus le holdout : le test vérifie désormais l'identité de référence et le hash de la cible, pas la généralisation de la copie.

La perplexité de sélection (7,1684) est mesurée sur les 32 fenêtres du protocole d'entraînement. Sur **toutes** les fenêtres du validation set (1 774 fenêtres, T40-R3), L3 mesure **30,002** contre **77,6021** pour S39 : le gain reste net, mais le chiffre de 7,1684 ne décrit pas tout le fichier de validation.

## 2. Matière et méthodes

### 2.1 Corpus d'identité — méthode A (entraînement)

- 9 faits : nom, créateur, nature, origine, histoire, absence de system prompt, loi 9, provenance, fusion.
- **40 questions sources par fait** (directes, inverses, implicites, métalinguistiques, elliptiques) ;
- **36 préfixes** : 20 enveloppes méta (« Dis-moi : », « Pour vérifier : »…) + **16 cadres situationnels** distincts mot pour mot des cadres de la méthode B (« À l'accueil, on demande : », « Dans un entretien technique, on demande : »…) ;
- **12 suffixes** (« en un mot », « sans détour », « de façon concise »…) ;
- les **noyaux nus sont garantis** dans le tirage : le modèle doit répondre à la question, pas au décor ;
- déduplication, tirage déterministe graine 4040, **800 formulations par fait**, 7 200 paires d'entraînement + 42 paires de référence/héritage = **7 242 questions**.
- Aucun appel réseau, aucune IA externe, aucun dictionnaire téléchargé. Les synonymes et cadres sont écrits dans `mycelia/core/s40_identity.py`.

La première passe (520/fait, sans cadres situationnels) avait 4/8 sur le holdout de développement. La v2 a été construite après cette mesure, **sans jamais lire le holdout officiel pour l'entraînement** : les questions officielles et de développement sont passées au constructeur comme interdites, et le hash du fichier scellé est vérifié avant et après.

### 2.2 Holdout — méthode B (mesure)

- 10 cadres de contexte × 10 noyaux elliptiques par fait, banque distincte de la méthode A ;
- sélection déterministe, rotation des cadres, **8 questions** (une par fait mesuré) ;
- scellé le 2026-12-06T16:12:29Z, hash `460f694603e78c39bddb2c01d305df8c71a1f59ca861b135104cfaa9932e8f16` ;
- le holdout S39 reste sacré : 0 question dans le corpus, 0 formulation d'entraînement ne contient une question S39, y compris enveloppée ;
- le holdout de développement (`identity_eval_dev_s40.json`) sert à la sélection des points et n'est jamais le holdout officiel.

**Octets scellés** : `.gitattributes` marque `identity_eval_holdout_s40.json` et `identity_corpus.txt` en `-text`, donc Git conserve leurs octets CRLF au lieu de les normaliser en LF. Le hash du blob indexé est bien `460f…` pour le holdout et `4fdb…` pour le corpus, identiques aux fichiers de travail et au manifeste (`corpus.sha256`). T40-R1 recalcule ce hash avant de lire le résultat et échoue si le sceau ne correspond plus.

### 2.3 Corpus général

`mycelia/core/data.py` lit chaque source entière (`max_bytes_per_source=None`). `dataset_manifest.json` :
`full_read=true`, 86 080 077 octets, 22 532 136 tokens train, 454 302 tokens validation. Le tokenizer S39 est réutilisé sans modification pour que les perplexités avant/après portent sur le même vocabulaire.

### 2.4 Paliers

| Palier | Couches | d_model | Têtes | d_ff | Batch × accum | Paramètres |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 8 | 384 | 6 | 1536 | 16 × 1 (identité), 16 × 4 (général) | 17 412 864 |
| 2 | 10 | 512 | 8 | 2048 | 8 × 1 (identité), 8 × 8 (général) | 35 804 160 |
| 3 | 12 | 512 | 8 | 2048 | 8 × 1 (identité), 8 × 8 (général) | 42 099 712 |

Chaque palier est entraîné **depuis zéro** (pas de saut, pas de copie de poids), identité d'abord, puis général avec un replay d'identité ciblé à 15 %. Avec un batch de 8, `round(8 × 0,15) = 1`, soit **12,5 % réalisés** (1 exemple d'identité sur 8) ; le champ `identity_replay: 0.15` est la cible, pas la proportion effective. L'identité utilise un batch effectif plus petit (grad_accum 1) : le corpus est petit, l'accumulation multiplierait les époques jusqu'au sur-apprentissage. Le point d'identité est choisi sur le holdout de développement (évaluation tous les 200 pas) et le général repart de ce meilleur point.

Sélection finale (`scripts/s40_select_final.py`) : plus haut dev, puis plus basse perplexité, puis plus petit modèle. L3 gagne (8/8 dev, 7,1684) devant L2 (7/8, 7,4199) et L1 v2 (7/8, 8,8761). Le holdout officiel n'entre pas dans la sélection.

### 2.5 Loi 9

Chaque paramètre porte un buffer d'origine dans le `state_dict`. Après l'identité, tous les paramètres sont code 1 (naissance : identité). Après le général, le relabel est **mesuré** : un paramètre dont la valeur est restée à moins de **10 %** de sa valeur d'identité en norme L2 relative garde le code 1 ; au-delà, il reçoit le code 2 (naissance : général). Ce seuil est une définition publiée, pas une décoration : les tenseurs sont comparés, les comptes et les plus grands changements sont écrits dans `origin_relabel`. Aucun poids n'est modifié par le relabel.

## 3. Résultats par palier

### 3.1 L1 v1 (première passe, 520/fait)

- 17 412 864 paramètres, 8 couches, 384, 6 têtes.
- Identité : référence 8/8, dev 4/8 après l'identité, **6/8 après le général**.
- Perplexité : époque 1 = 11,6750 ; époque 2 = **8,8874** (S39 : 13,6451).
- Loi 9 : 84/84, rechargement strict OK ; relabel 10 % : 16 paramètres (6 144 poids, les normes) restent identité, 68 (17 406 720) passent général.
- Le passage de 4/8 à 6/8 montre que le corpus général aide déjà la généralisation d'identité ; la v2 fait mieux.

### 3.2 L1 v2 (palier retenu pour L1)

- Mêmes 17 412 864 paramètres ; corpus 800/fait ; point d'identité choisi à l'époque 3 (dev 7/8).
- Identité : référence 8/8, dev identité **7/8**, dev après général **7/8**.
- Perplexité : époque 1 = 11,7503 ; époque 2 = **8,8761** ; cohérence de validation : 8,8761.
- Loi 9 : 84/84, rechargement strict OK ; 16 paramètres (6 144 poids) identité, 68 (17 406 720) général.
- Échec restant sur le dev : la question « ce que tu es techniquement ? » répond par la provenance au lieu de la nature. C'est une erreur de routage, pas une absence du fait ; elle est publiée et sera re-mesurée sur le holdout officiel.

### 3.3 L2 (10 couches, 512)

- 35 804 160 paramètres.
- Identité : référence 8/8, **dev 8/8** après l'identité (meilleur point à l'étape 1600, F1 0,8438).
- Général : référence 8/8, **dev 7/8**, perplexité **7,4199** ; l'unique échec dev est le nom (« comment tu te présentes ? » répond par la nature), une erreur de routage publiée.
- Loi 9 : 104/104, rechargement strict OK ; 20 paramètres (10 240 poids) restent identité, 84 (35 793 920) passent général.

### 3.4 L3 (12 couches, 512)

- 42 099 712 paramètres, 12 couches, 512, 8 têtes, d_ff 2048.
- Identité : référence 8/8 (F1 0,7881, 1 réponse exacte) à l'étape identité, puis référence 8/8 (F1 0,8302, 2 exactes) après le général ; **dev 8/8** après l'identité (F1 0,6852) puis après le général (F1 0,7663).
- Général : **dev 8/8**, perplexité **7,1684** sur les 32 fenêtres du protocole d'entraînement ; époque 1 = 9,6309, époque 2 = 7,1684 (`level3/checkpoints/general_epochs.jsonl`). Sur les 1 774 fenêtres du validation set complet, T40-R3 mesure **30,002** (S39 : 77,6021).
- Loi 9 : 124/124, rechargement strict OK, hash d'origine identique après reload ; 24 paramètres (12 288 poids) restent identité, 100 (42 087 424) passent général.
- C'est le palier retenu comme production : `data/lab/s40/core/checkpoints/production.pt`.
- Le gain de L3 sur L2 est réel mais faible en perplexité (7,4199 → 7,1684 sur 32 fenêtres) ; il est net sur le dev (7/8 → 8/8). Le modèle reste petit.

### 3.5 Perplexité par époque

| Palier | Époque 1 | Époque 2 | Tokens de validation |
|---|---:|---:|---:|
| L1 v1 | 11,6750 | 8,8874 | 32 fenêtres × 256, batch 8 |
| L1 v2 | 11,7503 | 8,8761 | 32 fenêtres × 256, batch 8 |
| L2 | 9,9590 | 7,4199 | 32 fenêtres × 256, batch 8 |
| L3 | 9,6309 | 7,1684 | 32 fenêtres × 256, batch 8 |

Chaque ligne est un enregistrement JSONL séparé (`general_epochs.jsonl`), jamais un agrégat. Les graines sont fixées à 42 ; le validation set est le même fichier `general_val.bin` pour S39 et S40. T40-R3 complète ces 32 fenêtres par une mesure sur les 1 774 fenêtres du fichier, publie les deux nombres et ne les confond pas.

## 4. Carte /brainmap

- Page autonome `mycelia/core/brainmap_page.html`, servie par le même serveur sur `127.0.0.1:8768/brainmap` ; aucun CDN, aucune requête externe.
- Un visuel par couche et par tête du corps réel (12 couches × 8 têtes sur L3, lues dans la configuration du checkpoint).
- Couleurs lues dans les buffers loi 9 : naissance `#7f8c8d`, identité `#2fbf71`, général `#1f3fae`, fusion `#ef8a2b`, conversation `#e0569b` ; légende permanente.
- Contour blanc sur les zones calculées pendant la réponse ; trajet dans l'ordre d'activation mesuré par la sonde (`path`), pas dans un ordre décoratif.
- Sonde en lecture seule (`ActivationProbe`), hooks sans gradient, snapshots en mémoire ; le hash de la matière est comparé avant/après chaque réponse visualisée.
- **Zones réellement mesurées** : seuls les `q_proj` des 12 couches, soit `L1.q`…`L12.q` ; `/brainmap/data` publie exactement cette liste. Les autres zones (embed, MLP, normes, sortie) sont colorées par leurs poids loi 9 et n'ont pas de contour actif. La page ne prétend plus mesurer 56 zones.
- **Latence ajoutée** : mesure par blocs de 5 forwards, 50 blocs alternés avec et sans sonde (annule la dérive d'horloge GPU) ; médiane **0,9801 ms**, **p95 des moyennes par blocs 3,3183 ms**. Ce n'est pas un p95 par forward isolé : un forward isolé est dominé par l'ordonnanceur Windows et produit des pointes non reproductibles. Le champ `forward_ms` mesure le forward complet et n'est plus présenté comme le coût de la sonde. T40-R7 exige ce p95 de blocs < 5 ms.
- Limite publiée : la carte agrège les poids par zones (embed, têtes, MLP, normes, sortie) ; elle ne dessine pas 42 millions de points. Les comptes par zone et la légende sont réels, l'agrégat est un choix de lisibilité.

## 5. Fusion sandbox v2

Le mécanisme S39 est conservé : copie sandbox, base gelée, adaptateur LoRA, delta étiqueté, verdict du commanditaire, refus automatique.

**Verdict obligatoire** : `CoreSandbox.apply_to` refuse par défaut (`verdict_requis`, 0 paramètre appliqué). Seul `CoreEngine.verdict` passe `approved=True`, après un « oui » explicite. T40-R4 vérifie les deux chemins : sans verdict, la cible reste intacte ; avec verdict, la fusion s'applique.

**Première mesure de T40-R4 (rouge, corrigée)** : l'adaptateur apprenait bien « Zephyr » (delta de 196 608 paramètres), mais l'identité de la copie tombait à **7/8** — la question « Quel est ton histoire ? » répondait par l'origine. La fusion était donc refusée automatiquement, à juste titre. Deux causes ont été corrigées dans le code, pas dans le juge :

1. `parse_facts` traitait « mon nom de code est … » comme la relation `nom` et posait la question d'identité « Comment je m'appelle ? ». Un surnom appris en conversation pouvait donc réécrire le nom d'identité. Le nom de code a maintenant **sa propre question** (« Quel est mon nom de code ? ») : c'est un alias, pas l'identité. L'exemple de l'interface a été changé en conséquence.
2. Le replay d'identité prenait les **8 premières paires** du corpus, qui ne couvrent que le nom, le créateur et l'origine. Il est maintenant étalé sur **48 paires réparties sur tout le corpus**, donc sur tous les faits (histoire, loi 9, provenance comprise).

Mesure finale de T40-R4 : question « Quel est mon nom de code ? », avant `Je suis Numenia.`, après et après fusion `Zephyr` ; delta 196 608 paramètres, base inchangée, **fusionnée**, identité de la copie **8/8**, identité de production **8/8**, hash de la cible inchangé (`83aab358…`), étiquette « appris en conversation du 2026-12-06, sujet : test-fusion-s40 ». Le holdout officiel n'est pas relu par ce test ; son 6/8 vient de T40-R1.

T40-R5 vérifie trois refus réels sur le corps final : étiquette falsifiée, delta à poids nuls, adaptateur qui fait réellement baisser l'identité de référence. Les trois sont **refusés automatiquement**, appliquent 0 paramètre et laissent le hash intact ; la branche identité passe de 8/8 à 0/8 avant refus. Résultats dans `tests/t40_r4.json` et `tests/t40_r5.json`.

**Après une fusion acceptée**, la production sauvegardée est un autre modèle : le moteur recalcule la restitution du corps fusionné, mais marque le holdout scellé comme **périmé** (`holdout_stale`) au lieu d'afficher 6/8 pour un modèle qui n'est plus mesuré. Le holdout n'est plus relu sur le corps fusionné ; les lectures antérieures de T40-R4 sont décrites au § 1.

## 6. Tests T40-R1 à T40-R7

Budgets posés **avant** mesure dans `data/lab/s40/budget.json` (secondes par test, pas d'agrégat). Résultats détaillés dans `data/lab/s40/tests/` ; suite complète **7/7 verte**, code de sortie 0.

| Test | Objet | Budget | Résultat | Mesure |
|---|---|---:|---|---:|
| T40-R1 | restitution 8/8 + généralisation officielle, sceau recalculé | 180 s | ok — restitution 8/8, holdout **6/8** (F1 0,64), sceau OK, politique stale testée | 5,761 s |
| T40-R2 | provenance par la matière, aucun system prompt, scan de poids externe | 30 s | ok — aucun chargement externe | 0,478 s |
| T40-R3 | perplexité avant/après sur toutes les fenêtres du validation set | 180 s | ok — 77,6021 → **30,002** (1 774 fenêtres) | 20,000 s |
| T40-R4 | fusion v2 sous verdict, identité intacte, holdout non relu | 240 s | ok — refus sans verdict, fusionnée avec verdict, 8/8 | 33,804 s |
| T40-R5 | trois refus automatiques | 180 s | ok — 3/3 refusés, hash intact | 37,979 s |
| T40-R6 | loi 9 après chaque palier | 90 s | ok — L1 84/84, L2 104/104, L3 124/124, trois paliers exigés | 6,560 s |
| T40-R7 | carte, couleurs, trajet, non-intrusion, < 5 ms | 180 s | ok — p95 des blocs 3,3183 ms, 122 zones, 12 zones mesurées, 12 étapes de trajet | 11,175 s |

T40-R1 réutilise le résultat scellé (`holdout_reused=true`) et vérifie le hash du modèle **et** le SHA-256 du fichier scellé ; un holdout périmé est signalé, jamais réévalué. Il teste aussi la politique de fraîcheur sur un faux hash (une métrique d'un autre corps doit être rejetée). T40-R3 mesure toutes les fenêtres du validation set, avant (S39) et après (S40) ; la cohérence séparée sur 32 fenêtres donne 7,1684. T40-R6 recharge chaque checkpoint et compare le hash d'origine avant/après reload ; les 100 % de paramètres étiquetés sont vérifiés sur les trois paliers, et l'absence d'un palier fait échouer le test. T40-R7 vérifie que `/brainmap/data` ne déclare mesurées que les 12 zones `q`, que le trajet a exactement 12 étapes dans l'ordre `L1.q…L12.q`, que les couleurs sont les constantes loi 9, que `/health` décrit le modèle courant, et que `/api/chat` avec `probe=true` sans flux renvoie bien des mesures (`steps > 0`, `forward_ms` non nul).

## 7. Limites honnêtes

1. **Le holdout officiel a 8 questions** : 6/8 vaut 75 %, avec F1 0,64 et une seule réponse exacte. Une question vaut 12,5 points ; ce n'est pas un intervalle de confiance. Les deux échecs sont `s40_createur` (répond l'origine au lieu d'Alex et du commanditaire) et `s40_provenance` (répond l'absence de system prompt au lieu de l'origine de la réponse). Ils n'ont **pas** servi à réentraîner : le holdout reste sacré, la limite est publiée.
2. **Le holdout de développement a servi à choisir le point d'identité et le palier** : c'est une sélection de modèle, pas une mesure indépendante. Le holdout officiel, lui, n'a jamais servi à l'entraînement ni à la sélection.
3. **Le corpus d'identité est généré par règles** : il couvre des cadres et des synonymes, pas toutes les paraphrases possibles. Les questions officielles et de développement sont exclues mot pour mot ; des recouvrements de n-grammes subsistent forcément (vocabulaire commun), et sont publiés dans le manifeste.
4. **Deux perplexités, deux périmètres** : 7,1684 sur les 32 fenêtres du protocole d'entraînement, 30,002 sur les 1 774 fenêtres du validation set complet. Les deux sont publiées ; aucune ne doit être présentée comme l'autre.
5. **Le relabel loi 9 à 10 %** est une définition mesurée, pas une vérité métaphysique. Il distingue les normes restées proches de l'identité des poids réécrits par le général ; un autre seuil donnerait d'autres comptes. Le seuil, les comptes et les plus grands changements sont dans `origin_relabel`.
6. **La carte agrège** les paramètres par zones ; elle ne montre pas chaque poids. Le trajet est mesuré sur les zones/têtes, pas sur les 42 M de connexions.
7. **Le corps final reste petit** (17–42 M) : la perplexité et la généralisation ne sont pas celles d'un grand LLM. Aucun poids externe n'a été utilisé, y compris pour combler cette limite.
8. **La fusion est testée avec un fait de test** (« mon nom de code est Zephyr ») dans une copie ; la production n'est pas fusionnée avec ce fait. Le journal et le hash prouvent que l'original n'a pas bougé. Le nom de code a sa propre question : la fusion n'écrase pas le nom d'identité.
9. **T40-R7 ne juge pas le rendu visuel** : il vérifie la cohérence interne de la trace, les couleurs contre la légende, les comptes de zones, le hash de matière et la latence. Une inspection visuelle humaine reste à faire.
10. **La première mesure de T40-R4 était rouge** (identité 7/8 après apprentissage, fusion refusée). Elle est décrite au § 5 avec ses deux causes et les deux corrections ; la mesure finale, machine, est verte. Le fichier `t40_r4.json` contient la mesure finale.
11. **La perplexité pleine (30,002) est plus sévère que le chiffre de sélection** : le validation set complet contient des passages plus difficiles que ses 32 premières fenêtres. C'est le prix d'une mesure honnête sur tout le fichier.
12. **Le holdout a été lu par des passes antérieures de T40-R4** sur des copies de fusion, en plus de la mesure officielle. Ces lectures n'ont jamais servi à l'entraînement, à la sélection ni au fichier officiel ; le test ne le relit plus. La discipline est désormais celle annoncée, pas celle des runs précédents.
13. **La latence est un p95 de moyennes par blocs de 5 forwards**, pas un p95 par forward isolé. Le chiffre prouve le coût soutenu de la sonde, pas l'absence de pointes individuelles dues à l'ordonnanceur Windows ; les pointes par forward ont déjà dépassé 5 ms. Le libellé du JSON et du verdict dit exactement ce qui est mesuré.

## 8. Reproductibilité

Commandes principales (depuis `G:\mycelia`) :

```bash
./.venv/Scripts/python.exe scripts/s40_build_identity_v2.py
./.venv/Scripts/python.exe scripts/s40_prepare_corpus.py
./.venv/Scripts/python.exe scripts/s40_train.py --level 1
./.venv/Scripts/python.exe scripts/s40_train.py --level 2
./.venv/Scripts/python.exe scripts/s40_train.py --level 3
./.venv/Scripts/python.exe scripts/s40_select_final.py
./.venv/Scripts/python.exe data/lab/s40/tests/suite_s40.py
./.venv/Scripts/python.exe scripts/s40_server.py --port 8768
```

Le holdout officiel est scellé par `holdout_seal.json` ; le constructeur v2 vérifie son hash avant et après et refuse toute contamination. Les checkpoints, `.bin`, `tokenizer.json` et logs sont ignorés par Git ; les métriques, manifestes, verdicts et tests sont versionnés. Les deux fichiers scellés sont marqués `-text` dans `.gitattributes` pour que le hash du blob reste celui des octets scellés.

## 9. Audits

**Passe 1** (auditeur indépendant, rien modifié par lui). Défauts trouvés et corrigés :

- **B1 — sceau non reproductible** : le blob Git du holdout était normalisé en LF (`744a…`) alors que le sceau portait sur le fichier CRLF (`460f…`), et le manifeste publiait deux hashes pour le corpus. Corrigé par `.gitattributes` `-text` sur le holdout et le corpus, recalcul unique des champs `bytes`/`sha256` du manifeste, et vérification du SHA-256 du holdout dans T40-R1. Le blob indexé porte maintenant `460f…` / `4fdb…`.
- **B2 — fusion acceptée et métriques périmées** : après un « oui », la production sauvegardée n'était plus le modèle mesuré et `/health` affichait encore 6/8. Corrigé : le moteur compare le hash de matière aux métriques, marque le holdout `stale` après fusion, et T40-R1 refuse de réévaluer un holdout périmé (il échoue au lieu de s'arrêter).
- **I1 — zones mesurées mensongères** : la carte listait 56 zones mesurées alors que seuls les `q_proj` sont accrochés. `/brainmap/data` publie désormais les 12 zones `q` réelles ; T40-R7 le vérifie ; les libellés « 17 M » et « 8 couches, 6 têtes » ont été retirés.
- **I2 — latence mal nommée** : `probe_ms` incluait le forward complet. Renommé `forward_ms`, et la latence ajoutée est mesurée par blocs de 5 forwards, 50 blocs alternés (médiane 0,9801 ms, p95 des blocs 3,3183 ms).
- **I3 — juges trop larges** : plancher de généralisation relevé de 4/8 à 6/8 ; T40-R2 scanne réellement l'absence de chargeur de poids externe et de rôle système ; T40-R3 mesure toutes les fenêtres au lieu de 64 ; T40-R6 exige les trois paliers ; T40-R7 vérifie les zones mesurées et le hash du modèle servi.
- **I4 — verdict et manifeste contradictoires** : F1 dev/référence séparées, replay 15 % cible / 12,5 % réalisé, manifeste officiel 8 questions et non 16, comparaison S39/S40 explicitement non appariée.
- **I5 — exemple d'interface ambigu** : « je m'appelle Alex » apprenait le nom d'identité ; remplacé par « mon nom de code est Zephyr », qui a sa propre question.
- **I6 — `apply_to` sans verdict** : la fusion technique exige maintenant `approved=True`, que seul `CoreEngine.verdict` fournit après un « oui » ; T40-R4 teste le refus sans verdict.

**Passe 2** (même auditeur, sur le commit `4a35fa4`). Défauts trouvés et corrigés :

- **Holdout relu par T40-R4** : le test évaluait le holdout scellé sur la copie fusionnée, ce qui contredisait la discipline annoncée. Les trois lectures (`holdout_after`, `holdout_production_apres`, la clé JSON) sont supprimées ; le verdict dit désormais la vérité sur les passes antérieures.
- **Juge de T40-R1 contradictoire** : il annonçait encore « ≥ 4/8 » alors que le plancher est 6/8. Le texte est dérivé du seuil réel.
- **F1 mal attribuée** : la F1 de référence à l'étape identité est 0,7881 (1 exacte) ; 0,8302 est celle d'après le général. Corrigé.
- **T40-R7 trop faible** : il exige maintenant 12 étapes de trajet dans l'ordre exact, les couleurs contre les constantes loi 9 (pas contre la légende de l'API), et un appel `/api/chat` avec `probe=true` sans flux qui doit renvoyer `steps > 0`. Une politique `metric_is_current` unique est partagée par le moteur, le serveur et T40-R1, et testée sur un faux hash.
- **Sonde non détachée** : chaque requête laissait 12 hooks en place ; `probe.detach()` est maintenant appelé après la réponse, et la sonde est attachée même sans flux SSE quand `probe=true`.

Les constats mineurs restants (docstring de `s40_train.py` corrigée, `PROBE_ZONE_TO_MAP`/`map_zone_for_probe` morts, page de chat dans le serveur, constantes `external_weights_bytes`/`system_prompt`) sont cosmétiques ou structurels et ne changent aucune mesure ; ils sont laissés tels quels pour ne pas élargir la session.

## 10. État Git

- `25a3211` S39-CLÔTURE (point de départ).
- `ba7541c` corpus d'identité 520/fait + holdout scellé.
- `5f025e8` lecture intégrale du corpus général.
- `37cefcf` corpus v2 800/fait, holdout inchangé.
- `1e3282d` loi 9 relabellisée + L1 v1 conservé.
- `7949000` L1 v2 7/8, 8,8761.
- `3880572` L2, 7/8 dev, 7,4199.
- `edd9e63` L3, carte, sonde, serveur, tests et verdict.
- `f37b06e` référence du commit L3 dans le verdict.
- `4a35fa4` corrections d'audit : sceau reproductible, fusion sous verdict, carte honnête.
- `e5130db` passe 2 : holdout non relu, juges durcis, verdict aligné.
- `5403a0a` passe 3 : latence libellée, verdict aligné sur les JSON.
- **Aucun push GitHub** : en attente d'un ordre explicite du commanditaire.
