# Numenia S41 — incarnation : verdict du banc d'essai

Date : 2026-12-06. Dernier commit S40 : `S40-CLÔTURE`. Session S41 : le
transformeur S40 reçoit un corps simulé localement, apprend à marcher par
essais-erreurs, et le banc mesure l'adaptation — pas seulement la marche.

Aucun poids d'IA n'a été téléchargé ni copié. Le seul téléchargement est le
moteur physique **Pymunk 7.4.0** (Chipmunk2D), un outil neutre comme Python.
Le corps est un bipède paramétrique construit par nos soins (masses, longueurs,
limites de couple), pas un modèle importé. Le transformeur de langue est
inchangé : hash de matière `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`,
42 099 712 paramètres, identité et holdout vérifiés après chaque étape.

## Le corps et le câblage

- Bipède plan : torse, deux cuisses, deux tibias, deux pieds ; articulations à
  limites (hanche, genou, cheville) ; six servos de vitesse limités en couple
  (`max_force` 40/35/18 N·m), commande à 60 Hz, physique à 240 Hz.
- Capteurs : angles et vitesses articulaires, contact au sol par pied,
  inclinaison et vitesse du torse, hauteur des pieds, horloge de phase, et huit
  rayons de vision (sol, caisse, balle) sur 4 m.
- Branche motrice : politique linéaire de **198 paramètres**, à côté du
  transformeur, jamais dedans. Étiquette loi 9 « marcher, appris en simu,
  sessions 1-1404 » ; hash de politique `3cd7d952…`, artefact
  `data/lab/s41/motor/branch_flat.pt` (sha256 `2312fc39…`).
- Apprentissage : ARS local (Augmented Random Search), aucun gradient à travers
  le simulateur. Récompense alignée sur le juge : `0.5·vivant + 3·avance +
  0.2·droit + 0.2·pas − 0.02·a²`, chute `−20`.
- Un épisode = 4,0 s simulées (240 pas de contrôle), graine fixe, journalisé
  ligne par ligne dans `episodes_flat.jsonl` / `episodes_bench.jsonl`.

## Résultats — les deux seuils toujours affichés

| Test | Problème | Juge posé avant | Résultat réel | Statut |
|---|---|---|---|---|
| T41-A | sol plat, horizon 4 s (référence) | ≥ 6/8 à ≥ 1,0 m sans chute | **8/8**, moyenne 1,6633 m, médiane 1,7122 m, 0 chute | vert |
| T41-B | pente 8,021° (réadaptation) | 3/4 au monitor 94000–94003 en ≤ 500 épisodes | **3/4 à 120 épisodes**, puis **2/4** sur les graines fraîches 97100–97103 (0,9723 m) | **partielle** |
| T41-C | degré 7 cm, jamais entraîné | franchir x ≥ 1,9 m sans chute, ≥ 1/6 | **0/6** (torse au-delà de 1,75 m : 1/6) | échec publié |
| T41-C | caisse 2 kg, jamais entraînée | pousser ≥ 0,15 m, ≥ 1/6 | **6/6**, 0,1523–1,0306 m | vert |
| T41-D | mémoire motrice | hash + 8 distances identiques au rechargement | hashes identiques, 8/8 distances identiques, étiquette persistée | vert |
| T41-E | balle en mouvement | ≥ 1/2 détectée, \|Δa\| > 0,01 | **2/2** détectées, latences **33,3 / 100,0 ms**, \|Δa\| **0,174438** | vert |

Détail T41-A (graines 97000–97007, distances en m) :
1,5541 · 1,6823 · 1,7421 · 1,7727 · 1,9271 · 1,2534 · 1,9082 · 1,4668.
Aucune chute, 240 pas partout.

**Horizon réel.** Ce juge dure 4,0 s. Sur des épisodes de 30 s, la politique
tombe sur les huit graines testées, entre **6,85 s** (graine 98003) et **13,80 s**
(graine 98002), après 2,01 à 4,79 m. Ce n'est donc pas une marche stable sur
30 s : c'est un cycle appris qui tient le juge de 4 s puis perd l'équilibre.
Les huit lignes sont dans `benches/t41_a_horizon30.json` ; la vue `/robot`
montre ces chutes en direct, elle ne les cache pas.

Détail T41-B : zéro-shot **0/4** (chutes, −0,34 à −0,42 m). ARS local repart de
la branche plate, bruit 0,02, pas 0,01, 120 épisodes en 16,26 s. Premier point
de surveillance qui passe : 120 épisodes (3/4, 1,0533 m). Mesure finale fraîche :
1,1385 · 0,6932 · 0,9532 · 1,1042 m — **2/4**, moyenne 0,9723 m, 0 chute.
Le statut publié est **partielle**, pas « acquise » : la politique repasse le
seuil sur les graines de surveillance mais pas sur les graines fraîches.
Artefact `branch_slope.pt`, hash de politique `d104ce83…`, étiquette
« marcher en pente, appris en simu, sessions 52000-52119 ».

Détail T41-C : degré 1,3016 · 1,5828 · 1,1883 · 0,6820 (chute) · 1,7703 ·
1,5993 m ; le torse dépasse l'arête aval (1,75 m) une fois, mais le juge
x ≥ 1,9 m reste **0/6**. Caisse : 0,8984 · 0,9298 · 1,0306 · 0,1523 · 0,9206 ·
0,8005 m, **6/6**.

Détail T41-E : avec balle 1,4047 / 1,3822 m, sans balle 1,5418 / 1,6539 m
(écart −0,1371 / −0,2717 m). La balle ne collisionne pas : seules les
perceptions et l'action changent. La latence est mesurée depuis l'entrée de la
**surface** de la balle dans la portée de 4 m (définition corrigée avant la
mesure officielle, publiée dans `juges.md`).

## Les huit juges de la suite

| Test | Objet | Budget | Mesuré | Vert |
|---|---|---|---|---|
| T41-R1 | gravité, chute, contacts, servo, rayons, déterminisme | 60 s | 0,17 s | oui |
| T41-R2 | planchers S40 après attache motrice | 120 s | 7,31 s | oui |
| T41-R3 | T41-A rejoué, graines officielles | 120 s | 0,71 s | oui |
| T41-R4 | T41-B **réentraîné** (120 épisodes), même arrêt, mêmes distances | 180 s | 10,56 s | oui |
| T41-R5 | T41-C degré + caisse, 12 graines rejouées | 120 s | 1,03 s | oui |
| T41-R6 | rechargement strict, hash, distances, loi 9 | 120 s | 0,36 s | oui |
| T41-R7 | fusion mesurée, loader, refus, identité | 240 s | 9,38 s | oui |
| T41-R8 | balle mobile, détection, latence, réaction | 120 s | 0,35 s | oui |

**8/8 verts**, tous sous budget (`data/lab/s41/tests/suite.json`).
`summary.json` garde `all_ok=false` volontairement : T41-B est partielle (2/4
sur les graines fraîches), et un agrégat vert masquerait cette limite. T41-R1
mesure la gravité à 9,7691 m/s² (erreur 0,42 %), la chute sous gravité, les
contacts, le mouvement articulaire commandé, la reproductibilité à graine
égale et la différence à graine différente. T41-R4 **réentraîne la pente depuis la branche
plate** avec la même configuration, les mêmes graines et le même monitor :
elle retrouve l'arrêt à 120 épisodes, le 3/4 du monitor, les mêmes distances
finales (2/4, 0,9723 m) et le même hash de politique. Ce n'est plus une lecture
d'archive, c'est la mesure rejouée. T41-R5 rejoue les **douze** graines du
transfert et reconstruit les juges (degré 0/6, arête aval 1/6, caisse 6/6).
T41-R7 mesure la fusion : sans verdict `verdict_requis` et 0 appliqué ;
étiquette corrompue et delta vide `refusee_automatiquement` ; avec verdict,
198 paramètres appliqués, base inchangée, comportement mesuré sur 8 graines
fraîches, artefact relu et distances identiques ; identité S40 8/8 et holdout
6/8 après.

## Fusion sandbox motrice et provenance

La fusion est **additive** : la branche de production reste gelée, le résidu
(198 paramètres) porte sa propre étiquette loi 9, et les deux registres sont
sauvegardés séparément (le code 2 signifie « marcher » dans la base et
« adaptation motrice » dans le résidu — les confondre serait une faute
d'étiquette). `apply_to` exige `approved=True`, puis **mesure** le résidu :
4 graines fraîches 97500+ sur sol plat, 4 sur la pente, et l'écart d'action au
spawn. Un résidu qui casse la marche plate est refusé même avec le verdict
(`regression_sur_la_marche`), comme un résidu vide ou mal étiqueté.

Mesures du test T41-R7 (12 épisodes de résidu, graines 53000–53011) :

| Terrain | Base | Fusionné |
|---|---|---|
| plat | 4/4, 1,7718 m, 0 chute | 4/4, 1,5324 m, 0 chute |
| pente | 2/4, 0,6718 m, 1 chute | 0/4, 0,8002 m, 0 chute |

Écart d'action au spawn : 0,069255 ; 198 paramètres appliqués ; hash de base
inchangé. Le résidu de 12 épisodes ne dégrade pas la référence plate, mais il n'améliore
pas la pente (0/4 contre 2/4). Les résidus de 24, 120 et 500 épisodes
**régressent le plat** (respectivement 1/4, 3/4 et 0/4) ; le résidu de 500
épisodes fait 1/4 sur la pente avec 3 chutes. **Aucun résidu testé n'améliore
la pente sans dégrader le plat : la fusion est une mécanique verdictée et
rechargeable, pas une compétence utile démontrée.** Les quatre mesures sont
dans T41-R7 (12 épisodes), `benches/t41_fusion_24.json`,
`benches/t41_fusion_120.json` et `benches/t41_fusion_500.json`.
L'artefact temporaire de T41-R7 est relu par `load_fused`, qui vérifie les deux
hashs (hash fusionné `971bef5d…`), valide les origines loi 9 des deux branches
et rejoue deux graines identiques. Il n'est pas versionné : la suite ne salit
pas le dépôt avec un fichier horodaté.

Côté serveur, `POST /api/motor/fusion/propose` entraîne 24 épisodes **hors du
verrou de requête** (la page continue de répondre), mesure le comportement et
publie `acceptable=false` avant tout verdict. Une proposition de 24 épisodes :
plat fusionné 1/4 (1,2955 m, 2 chutes) contre 4/4 (1,7718 m, 0 chute) pour la
base. `POST /api/motor/fusion/verdict` avec `approve=true` la refuse encore
(`regression_sur_la_marche`, 0 paramètre appliqué). C'est le comportement
voulu : un verdict approuve une compétence, pas une régression.

La provenance répond depuis le registre des compétences, jamais inventée par le
modèle de langue :

> « Je sais marcher parce que je l'ai appris en simulation, sessions 1-1404
> (1404 épisodes, graines 41000–42403), sur sol plat. La compétence porte
> l'étiquette loi 9 “marcher, appris en simu, sessions 1-1404” et vit dans la
> branche motrice née en S41, pas dans le modèle de langue. Mesure : 1,6957 m
> de distance moyenne, 0 chute sur 8 épisodes, seuil 1,0 m. »

La même réponse existe pour la pente, avec le statut **partielle** explicite.
Routes : `/api/skills`, `/api/skills/provenance?skill=…`, et `/api/chat`
intercepte les questions de provenance avant le modèle.

## Planchers S40 (identité)

| Étape | Restitution | Holdout scellé | Hash courant |
|---|---|---|---|
| avant banc | 8/8 | 6/8 | oui |
| après banc | 8/8 | 6/8 | oui |
| après fusion motrice (T41-R7) | 8/8 | 6/8 | oui |

Le texte reste intact après attache de la branche (`text_intact_with_motor:
true`, 42 099 712 paramètres, même hash). Un plancher qui baisse aurait arrêté
la session ; aucun ne baisse.

## Limites publiées

1. **Bipède plan**, pas un humanoïde 3D : six articulations dans un seul plan
   sagittal, pas de bras ni de torse actionné. C'est un corps réel mais simple.
2. **L'adaptation T41-B est partielle**, pas acquise : 3/4 au monitor à 120
   épisodes, 2/4 sur les graines fraîches (0,9723 m de moyenne, sous le seuil
   de 1,0 m sur deux graines). Aucun réentraînement sur les graines de mesure.
3. **Le transfert au degré échoue** : 0/6 à x ≥ 1,9 m ; le torse franchit
   l'arête aval une fois (1/6 à 1,75 m), ce qui n'est pas le juge. La caisse,
   elle, est poussée 6/6. Une compétence de poussée émerge, pas un franchissement.
4. **La vision est huit rayons**, pas une caméra : la détection de la balle
   dépend de la géométrie du faisceau ; les latences 33,3 ms et 100,0 ms sont
   des mesures de ce capteur-là.
5. **Budget de marche dépassé de 4 épisodes** : 1404 épisodes pour un plafond
   de 1400 (0,3 %), dû à la dernière itération ARS complète ; le journal le
   montre ligne par ligne, le budget d'adaptation (120/500) est tenu.
6. **Graines officielles gelées après deux corrections du corps** : les graines
   91000+ et 93000+ ont servi au développement (rayons frontaux, spawn en
   pente) ; la mesure officielle utilise 97000+ / 97100+, gelées avant le run
   final. La note de méthode est datée dans `juges.md`.
7. **La démo est une vue mesurée, pas un rendu appris** : le serveur publie la
   géométrie réelle à 20 Hz, la page la dessine ; elle ne prouve pas à elle
   seule la performance, elle montre l'état courant et les planchers. Les
   graines d'affichage sont 98000+, disjointes des benches officiels 97000+.
8. **Serveur local** : Flask de développement sur `127.0.0.1:8768`, sans
   authentification ; il n'est pas exposé au réseau.
9. **La marche n'est pas stable sur 30 s** : les huit épisodes de 30 s tombent
   entre 6,85 s et 13,80 s. Le 8/8 est un juge de 4 s, pas une promesse
   d'endurance ; aucune politique 30 s n'a été entraînée.
10. **La fusion motrice peut régresser** : la porte automatique a refusé le
    résidu de 24 épisodes (plat 1/4 contre 4/4) comme le résidu de 120 épisodes
    (plat 3/4, 1 chute, contre 4/4). Le test de 12 épisodes passe la porte mais
    n'améliore pas la pente (0/4 contre 2/4). Une fusion approuvée n'est pas
    une fusion utile ; les quatre mesures (12, 24, 120, 500 épisodes) sont
    publiées, et aucun résidu testé n'améliore la pente sans casser le plat.
11. **Une proposition de fusion bloque la boucle Python** environ 2,5–3 s
    (l'entraînement tient le GIL même hors du verrou de requête) ; la page
    reprend ensuite et son état ne prend que quelques millisecondes. C'est une
    limite du serveur de laboratoire, pas du banc.

## Reproduire

```bash
cd /g/mycelia
PYTHONIOENCODING=utf-8 PYTHONPATH=/g/mycelia ./.venv/Scripts/python.exe data/lab/s41/tests/suite_s41.py
PYTHONIOENCODING=utf-8 PYTHONPATH=/g/mycelia ./.venv/Scripts/python.exe scripts/s41_bench.py
PYTHONIOENCODING=utf-8 PYTHONPATH=/g/mycelia ./.venv/Scripts/python.exe scripts/s40_server.py --port 8768
```

La suite est déterministe : mêmes graines, mêmes distances. Le banc T41-B
réentraîne la pente (16,26 s sur cette machine) ; la marche plate n'est pas
réentraînée.

## État Git

Commit S41 final : voir `git log -1`. Aucun push : le dépôt distant attend un
ordre explicite. Les fichiers de cette session sont sous `data/lab/s41/` et
`mycelia/robot/` (+ `scripts/s40_server.py`, `scripts/s41_bench.py`).

## Audits

Trois passes `freebuff-auditor`, une à la fois, sans modification par l'auditeur.

1. **Passe 1** : la fusion était tautologique (`applied=0`, `before==after`),
   T41-R4 relisait l'archive au lieu de réentraîner, la démo rejouait les
   graines officielles 97000+, la page codait les seuils en dur et empilait les
   polls, `floors()` recalculait 42 M de paramètres à chaque poll. Corrigé :
   fusion mesurée sur 8 graines fraîches, `load_fused`, R4 réentraîné, R5 sur
   12 graines, graines d'affichage 98000+, page séquentielle, cache 10 s.
2. **Passe 2** : `propose` cachait la régression, le loader ne validait pas les
   origines loi 9, l'artefact de test salissait le dépôt, la page dupliquait le
   holdout, l'entraînement tenait le verrou de requête. Corrigé : `acceptable`
   et comportement dans la proposition, cache de comportement, validation des
   origines, artefact temporaire, tags nettoyés, `MOTOR_LOCK` séparé.
3. **Passe 3** : le verdict citait 10,24 s au lieu de 16,26 s, la mesure de 24
   épisodes n'était pas sauvée, le timeout s'affichait comme une marche, et
   `/health` prenait ~1,9 s. Corrigé : chiffre aligné, `t41_fusion_24.json`,
   libellé « temps écoulé », cache `/health` 5 s, fusion requalifiée
   explicitement (mécanique verdictée, sans gain mesuré).

La suite finale après ces corrections : **8/8**, budgets tenus. Les chiffres
T41-A..E et R1..R8 du verdict ont été comparés aux JSON par les trois passes.
