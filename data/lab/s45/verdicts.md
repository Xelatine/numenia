# S45 — le grand nettoyage : verdicts

Session du 10 décembre 2026. Aucune nouveauté : chaque ligne ci-dessous est une
dette publiée depuis S42, corrigée par une mesure ou laissée publiée avec sa
raison exacte. Les juges, graines et budgets sont dans `data/lab/s45/juges.json`
et ont été posés avant les mesures. Aucun poids d'IA téléchargé, aucun system
prompt, aucun push.

Identité S40 vérifiée à la clôture : **8/8**, holdout scellé **6/8**, hash
`c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`.

## Tableau DETTES

| id | dette d'origine | statut S45 | preuve | raison si non corrigé |
|---|---|---|---|---|
| A1 | P7 relèvement autonome ; le corps ne se relève pas sans R | **non corrigé — négatif publié** | `motor/getup_search.json` : 400 épisodes, graine 45001, 69,6 s ; score 0,03359 ; z final 0,104 m, upright 0,005 ; max z 0,264 m pour un départ à 0,266 m | le juge de recherche (debout 1,0 s) n'est jamais atteint ; le juge 5 s de la mission n'a donc pas été évalué. Bras 55/32 Nm, corps 57 kg : la recherche black-box ne relève pas. R reste le bouton de survie |
| A2 | P5 0/6 par blocage du torse | **diagnostic corrigé — P5 reste 0/6** | `tests/a2_a3_before.json` : 0 contact torse-jambe sur les deux sondes ; hanche −0,393 rad, genou 0,756 rad, waist 0,183 rad ; chute à 2,2 s, −0,7805 m | la mesure contredit « le torse bloque ». La géométrie S44 n'a pas été changée sans preuve. La cause réelle est le contrôle d'équilibre sur la marche, publiée |
| A3 | pente 8° : 0/4 | **non corrigé — 0/4** | `tests/a2_a3_before.json` : référence 0/4 (−0,5907 m), graines fraîches 0/4 (−0,6348 m) ; grille de 6 presets 0/6 et 0/4 partout (`a2_a3_grid.json`) | aucun preset ne passe ; la pente n'est pas la cause isolable, le contrôle l'est |
| A4 | gestes : pousser (ordre faux), s'accroupir (chute), cible 4/4 | **partiel — 1/4** | `tests/a4_final.json` : s'accroupir 0,7734 réussi (stable, h 0,7969 m, upright 0,9391) ; lever 0,6848 ; saluer 0,6552 ; pousser 0,3198 (ordre faux, amplitude 0,4188) ; branche `b7937fa5…`, 1 865 paramètres, loi 9 100 % | le juge `stable_at_end` est corrigé et s'accroupir passe. Les trois autres restent sous 0,75 ; pousser garde un ordre faux. L'alignement au retard servo (lever 0,8302, saluer 0,7640) est un diagnostic, pas le juge officiel |
| B1 | classifieur appris biaisé sur statique | **partiel — décision live corrigée, classifieur biaisé** | `tests/b_vision_after.json` : sur l'avatar statique, juge S43 12/12 « present », classifieur appris 12/12 « mouvement » ; mobile : juge 11/12 | la classe live utilise le juge occupation/mouvement ; les probabilités apprises restent affichées en diagnostic. Le classifieur n'est pas réentraîné : son biais est mesuré, il ne décide plus |
| B2 | vision live trop lourde : 2 304 valeurs / 100 ms | **partiel — coût corrigé, 11/12** | `tests/b_vision_after.json` : 576 valeurs, 2 863 octets, rendu 1,927 ms ; session 10 Hz ; 48×48 (2 304) reste interne au juge | coût ÷ 4 en valeurs, ÷ 3,99 en octets ; discrimination : 12/12 statique présent, 11/12 mobile, 20/20 monde ouvert |
| C1 | monde ouvert : murs par défaut, arène non chargeable | **corrigé** | suite S44 réexécutée S45 : T44-R2 OK 19,14 s ; `/robot` en scène `open` sans murs ; `/arene` + `/arene/state` ajoutés (scène `arene`, ballon, 10×10) ; `/salle` reste chargeable | — |
| C2 | vie motrice non constante / T44-V | **corrigé** | suite S44 réexécutée S45 : T44-R3 OK 21,67 s, 300 s, aucune fenêtre de 5 s sans variation articulaire, traces journalisées | — |
| C3 | paquet transportable absent | **corrigé** | suite S44 réexécutée S45 : T44-R4 OK 0,805 s (open/plaza) ; `tests/c3_arena.json` : open → arene, hashes moteur 88dd…, gestes b793…, mémoire f2af… identiques, corps compilé 18/20/20, identité S40, rapport ok=true | — |
| C4 | avatar qui traverse murs/objets | **partiel — murs corrigés, objets sans scène** | `tests/c4_collision.json` : ancienne limite 2,65 m, torse 0,34 m, face interne 2,94 m → corps à 2,99 m, **5 cm dans le mur** ; nouvelle limite 2,58 m, corps 2,92 m, marge 0,02 m ; place(4,5), move(+10), coin(−9,+9) tous clampés | la salle n'a **aucun objet** (`scene_description('room')['objects'] == 0`) et le monde ouvert n'a pas d'avatar : le cas « objet » n'a pas de scène où s'appliquer. La correction murale est mesurée, le reste publié |
| C5 | vraie démonstration de l'avatar absente (scripts) | **partiel — capture réelle, 0,707 < 0,75** | `tests/c5_demo.json` : capture en boucle fermée 120 ticks (2,4 s) sur l'avatar mesuré ; branche permanente `gestes/branch_s45_demo.pt`, hash 39d23462…, libellé loi 9 « capture fermée sur l'avatar mesuré (pas une trajectoire scriptée) » ; geste appris (13 paramètres, 1 865 au total) ; similarité 0,7070, amplitude 1,22, corrélation 0,6454, ordre vrai, pas de chute, stable (h 0,819 m) | la capture est réelle et la durée de la démo est conservée (`duration_s`), mais la réponse du corps S44 et le juge brut sans alignement laissent 0,707 sous 0,75. L'alignement au retard servo donne 0,830 pour lever, publié en diagnostic. Aucun faux vert |
| D1 | vraie voix du commanditaire non testée | **non corrigé — impossible sans le commanditaire** | `voice_guide.md` : test navigateur en 3 minutes, 3 phrases, taux et latences à relever ; chemin `getUserMedia → POST /salle/hear` ; `sounddevice` absent côté Python | l'agent ne peut pas parler dans le micro du commanditaire ; Piper→Vosk ne mesure pas sa voix. Les taux restent vides tant que les 3 lignes ne sont pas dans le journal |
| E1 | ~100 lignes dupliquées entre /robot et les autres pages | **non corrigé — plan publié** | plan : extraire `drawEye` / `bars` / `api` dans `static/numenia.js`, charger par les 3 pages, self-tests T44-R7/R8 avant/après | les trois pages ont des formes d'état différentes (robot3d live, session salle, trace brainmap) ; non fait ce tour pour ne pas casser sans mesure dédiée |
| E2 | ligne de verdict S43 fausse (24 109 vs 23 903 octets) | **corrigé** | `data/lab/s43/verdicts.md` ligne 249 : **23 903** ; addendum S45 sur la régression des gestes | — |
| E3 | serveur monolithique non découpé | **non corrigé — plan publié** | plan : `server_core` (engine, floors), `server_robot` (/robot, /open, /arene), `server_salle` (/salle, gestes, avatar), `server_health` (/health, dettes) ; table de routes conservée ; T44-R1..R8 avant/après | découpage non exécuté : 1 025 lignes, risque de casser les routes sans passe dédiée ; plan publié, rien n'est cassé |
| E4 | trois passes d'audit S40 non refaites | **corrigé — 3 passes** | audits 1, 2 et 3 du 10 décembre ci-dessous ; corrections en cascade, route `/salle/demo-reelle` | — |

Compte : **5 corrigés** (C1, C2, C3, E2, E4), **6 partiels** (A2 diagnostic, A4 1/4,
B1 décision, B2 11/12, C4 murs, C5 0,707), **5 non corrigés** (A1, A3, D1, E1,
E3). Total 16 lignes, aucune masquée.

## Détail des mesures

### A1 — P7, relèvement autonome

Pose de départ : la vraie chute de la marche S44 graine 44019 (chute à 2,76 s,
settle 1,2 s), pelvis z = 0,266 m, upright = −0,071, main gauche à 0,432 m,
bras droit sous le corps. Recherche black-box de 400 séquences de cibles
articulaires, graine 45001, budget 90 s, 69,6 s utilisées. Meilleur score
0,03359 ; le pelvis finit à **0,104 m**, upright **0,005**, et le maximum de la
meilleure séquence est **0,264 m**, sous la pose initiale. Aucune séquence ne
met le corps debout 1,0 s ; le juge 5 s de la mission n'a jamais été atteint.
Conclusion : **négatif**, R reste une nécessité de survie, pas un bouton
d'observation.

### A2 — P5 et le torse

P5 (juge S42 identique, 1,9 m en 30 s) : **0/6**, distance moyenne −0,6773 m,
6 chutes, 2,66 s de marche moyenne. Sonde graine 43040 : chute à 2,2 s,
−0,7805 m ; hanche −0,393 rad, genou 0,756 rad, waist 0,183 rad ; **0 contact**
torse-jambe. Sonde pente 43104 : 0 contact également. Le torse ne bloque pas ;
la géométrie S44 est conservée. Le nouveau diagnostic publié est le contrôle
d'équilibre sur la marche d'escalier, pas une butée du torse. P5 reste 0/6.

### A3 — pente 8°

Référence 41504–41507 : **0/4**, −0,5907 m. Graines fraîches 43104–43107 :
**0/4**, −0,6348 m. Six presets CPG (hip 0,62–1,00 ; lean 0,20–0,50) :
**0/6** sur la marche et **0/4** sur la pente, partout. La pente n'est pas
corrigée ; le contrôle l'est la cause publiée.

### A4 — gestes

| geste | similarité | amplitude | corrélation | ordre | stable | score |
|---|---:|---:|---:|---|---|---:|
| lever le bras | 0,6848 | 1,223 | 0,8265 | oui | oui | échec |
| saluer | 0,6552 | 0,7561 | 0,8389 | oui | oui | échec |
| pousser | 0,3198 | 0,4188 | 0,1166 | **non** | oui | échec |
| s'accroupir | **0,7734** | 1,1341 | 0,8759 | oui | **oui** | **réussi** |

Le juge exige désormais `stable_at_end` (pas de chute, hauteur ≥ 0,70 m,
upright ≥ 0,85) : s'accroupir passe. Les similarités alignées au retard servo
sont publiées en diagnostic seulement : lever 0,8302, saluer 0,7640, pousser
0,3405. Le juge brut reste officiel. Le jacobien a été remesuré sur le corps
S44 (replis 4, 5, 6, 7, 12, 14, 19). Branche S45 :
`b7937fa50a765ac04cf5adcf8c30403e667c34c78030297891bd5ecd75565593`, 1 865
paramètres, loi 9 100 % (18 tenseurs, 0 non étiqueté), rechargement strict.

### B1/B2 — vision

Avant B2 : 48×48 = 2 304 valeurs, 11 414 octets JSON par 100 ms, session 25 Hz.
Après : 24×24 = **576 valeurs**, **2 863 octets**, rendu 1,927 ms, session
**10 Hz** (`vision_every=5`) ; le 48×48 reste interne pour le juge et le
classifieur. Sur l'avatar statique, le juge S43 donne **12/12 present** tandis
que le classifieur appris donne **12/12 mouvement** : le biais est mesuré. La
classe live utilise le juge ; les probabilités apprises restent affichées en
diagnostic. Discrimination : statique 12/12, mobile 11/12, monde ouvert 20/20
(présent/mouvement).

### C1–C3 — monde ouvert, vie, transport

La suite S44 a été réexécutée après les changements S45, sans `--write` :
**T44-R1..R8 OK**, tous sous budget (log :
`tests/s44_suite_s45.log`). T44-R2 couvre le monde ouvert et le corps 18
segments ; T44-R3 couvre 300 s de vie sans fenêtre morte ; T44-R4 couvre
l'aller-retour du paquet par hash. Le serveur expose maintenant `/arene` et
`/arene/state` (scène 10×10 + ballon) en plus de `/salle` et `/robot`.

### C4 — collision de l'avatar

L'ancienne limite (2,65 m) ne tenait pas compte de la demi-largeur du torse
(0,34 m) : 2,65 + 0,34 = **2,99 m**, soit **5 cm dans le mur** (face interne
2,94 m). Nouvelle limite : `ROOM_HALF − ROOM_WALL − demi-torse − 0,02` =
**2,58 m** ; corps à **2,92 m**, marge **0,02 m**. Tests : place(4,5) → 2,58 ;
move(+10) → 2,58 ; coin(−9,+9) → (−2,58, 2,58) ; tous les contrôles vrais.
La salle a 0 objet ; le monde ouvert n'a pas d'avatar. Le cas objet est donc
sans scène, publié comme tel.

### C5 — vraie démonstration

Capture en boucle fermée : à chaque tick, l'opérateur lit la pose mesurée de
l'avatar et avance la cible de 0,04 rad vers le but (intégrateur, pas une
fonction du temps). 120 ticks = 2,4 s, 13 paramètres appris, durée conservée
dans la branche (`duration_s`). Rejeu avec le même juge S43 : similarité
**0,7070**, amplitude 1,22, corrélation 0,6454, ordre vrai, stable (h 0,819 m,
upright 0,9989). Le seuil 0,75 n'est pas atteint : **échec partiel publié**.
L'alignement au retard servo de la même branche donne 0,830 pour lever
(diagnostic). La démonstration n'est plus un script ; l'imitation reste sous
le juge.

### D1 — voix réelle

Non testée : le micro du commanditaire n'est pas accessible à l'agent et
`sounddevice` n'est pas installé. `voice_guide.md` donne le test navigateur en
3 minutes (3 phrases, taux et latences). Aucun taux n'est inventé.

## Tests T45-R1..R9

| test | résultat | détail |
|---|---|---|
| T45-R1 | **PASS** | identité 8/8, holdout 6/8, hash S40 exact, holdout scellé |
| T45-R2 | **FAIL publié** | P7 négatif : 400 épisodes, z final 0,104 m, upright 0,005, juge 1,0 s jamais atteint |
| T45-R3 | **FAIL publié** | P5 0/6 (−0,6773 m, 6 chutes), pente 0/4 + 0/4 ; 0 contact torse ; diagnostic publié |
| T45-R4 | **FAIL publié** | 1/4 gestes ; scores et causes ci-dessus |
| T45-R5 | **FAIL publié** | biais mesuré, classe live corrigée ; 576 valeurs / 2 863 octets / 10 Hz ; discrimination 12/12 statique, **11/12 mobile**, 20/20 ouvert : le 10/10 n'est pas tenu |
| T45-R6 | **PASS (murs)** | monde ouvert + vie 300 s + transport par hash (S44 8/8) + collision murs (marge 0,02 m) ; C4 objets reste partiel, aucune scène |
| T45-R7 | **FAIL publié** | C5 0,707 < 0,75 ; D1 non testé sans le commanditaire |
| T45-R8 | **PASS** | loi 9 : gestes 1 865 paramètres, 0 non étiqueté ; moteur 29 119 paramètres, loi 9 ok ; rechargement hash identique |
| T45-R9 | **FAIL publié** | E2 corrigé, self-tests verts ; duplication E1 non réduite, E3 plan publié |

Suite : `data/lab/s45/tests/suite_s45.json` (3 PASS, 6 FAIL publiés, tous sous
budget).

## Audit S45 — passes 1, 2 et 3

Audit `freebuff-auditor` du 10 décembre 2026 : spec 5/10, design 4/10, correction
6/10, qualité 5/10. Ce qu'il a trouvé, et ce qui a été corrigé en cascade :

- **aucun commit** : l'audit l'a signalé ; les corrections sont commitées par
  étape après cette passe, sans push ;
- **`/salle` servait encore la branche S44** : `GESTURE_BRANCH` pointe désormais
  sur `branch_s45.pt` ; `/salle/state` renvoie **b7937fa5…**, 1 865 paramètres,
  4 gestes ;
- **la branche C5 était supprimée avec le dossier temporaire** : elle est
  enregistrée dans `data/lab/s45/gestes/branch_s45_demo.pt`, hash
  **39d23462…**, et son libellé loi 9 dit « capture fermée sur l'avatar mesuré
  (pas une trajectoire scriptée) » ;
- **statuts surévalués** : B1 et B2 passent partiels (classifieur encore biaisé ;
  11/12 mobile, pas 10/10), C4 passe partiel (murs seulement), C3 est corrigé
  **avec** la traversée open → arene (`tests/c3_arena.json`, rapport ok=true) ;
- **preuves incohérentes** : le juge de `c4_collision.json` dit maintenant la
  formule réelle (2,58 m), `b_vision_after.json` est nommé pour ce qu'il est,
  les temps C1/C2/C3 sont ceux du dernier log ;
- **`ball_visible` ignorait l'arène** : la scène `arene` est traitée ; le
  ballon de l'arène est dans l'état même si la caméra ne le voit pas ;
- **`/arene` affichait encore « monde ouvert »** : titre, grille 10×10 et
  description de l'arène sont posés.

La passe 2 a vérifié les corrections, puis trouvé : le JSON citait encore
`b_vision_before.json` (corrigé), les temps C1/C2/C3 n'étaient pas ceux du
dernier log (corrigés à 19,14 / 21,67 / 0,805 s), E4 était noté 1/3 alors que
la passe 2 est faite (noté 2/3), C5 n'était pas visible depuis la page (route
`/salle/demo-reelle` et lien ajoutés). Restent la passe 3 et les dettes
ci-dessous. La passe 3 a vérifié les correctifs et signalé le lien `/salle/demo-reelle` en 404 avant redémarrage, la contradiction E4 et les cinq fichiers non commités ; le redémarrage, le passage à 3/3 et le commit ont suivi. Les audits n'ont changé aucun chiffre de mesure.

## Ce qui reste, sans masque

1. **A1** — le relèvement autonome n'existe pas ; le négatif est publié. R
   reste manuel.
2. **A3** — la pente 8° reste 0/4 ; la cause est le contrôle.
3. **D1** — la voix réelle attend le commanditaire ; guide fourni.
4. **E1** — la duplication des pages n'est pas réduite ; plan publié.
5. **E3** — le serveur n'est pas découpé ; plan publié.

Les partiels A2, A4, B1, B2, C4 et C5 sont publiés avec leurs chiffres ; ils ne
sont pas comptés comme corrigés. Les trois passes d'audit sont faites (E4).

## Annonce

Voici les dettes corrigées — C1 (monde ouvert + arène chargeable), C2 (vie
300 s), C3 (paquet open → arene par hash), E2 (ligne S43) et E4 (trois passes
d'audit) — et celles qui
restent — A1 (relèvement autonome, négatif), A3 (pente 0/4), D1 (voix réelle
sans le commanditaire), E1 (duplication des pages, plan), E3 (découpage
serveur, plan) ; les partiels A2 (torse
non bloquant mais P5 0/6), A4 (1/4 gestes), B1 (décision live), B2 (11/12),
C4 (murs) et C5 (démonstration réelle à 0,707) sont publiés avec leurs mesures.
