# S43 — LA SALLE BLANCHE (SANDBOX MATRIX)

**Penser · voir · parler · imiter**

Session du 7 décembre 2026. Serveur `127.0.0.1:8768` — `/salle`, `/robot`,
`/brainmap`, `/health`.

La salle est un monde clos : 6 × 6 × 2,8 m, sol, murs et plafond blancs,
lumière uniforme, aucun décor. Numenia y vit en direct ; le commanditaire y
entre avec un avatar à dix articulations (clavier/souris depuis la page). Sa
caméra de tête est la seule entrée visuelle : 48 × 48, champ ±35°.

Les juges sont dans `juges.json`, écrits **avant** la première mesure ; les
graines sont fixées ; chaque essai est publié. Un échec reste un échec. Les
corrections issues des deux audits sont nommées au § 10, avec ce qui reste
non résolu.

---

## 1. La salle et l'avatar

| Élément | Mesure |
|---|---|
| Dimensions | 6 × 6 × 2,8 m (`ROOM_HALF=3.0`, `ROOM_HEIGHT=2.8`) |
| Caméra de tête | 48×48, champ ±35°, rendue par un seul thread propriétaire du contexte GL |
| Avatar | corps mocap sombre, 10 articulations réelles, déplacement clavier/WASD + souris, cycle de marche visible (bras et jambes alternés) |
| Occupation de la silhouette | salle vide **0,0000** ; avatar présent **0,0588** ; avatar mobile **0,0635** |
| Non-collision | l'avatar est un corps mocap : Numenia peut le traverser. **Limite publiée** |

Le direct S42 avait des trames noires : deux threads touchaient le contexte GL.
S43 rend la vision dans le thread de la boucle (`defer_vision=True`,
`ensure_vision()` + file de jobs). Le direct `/robot` rend maintenant une image
réelle après **chaque** remise à zéro d'épisode : 2 304 pixels, moyenne
**72,1**, classes `[0,0046, 0,973, 0,0224]` à l'épisode 4. La correction est
aussi dans `robot3d/demo.py`.

Trois bugs réels trouvés par les mesures et corrigés :

- le suivi du regard lisait `.xpos` sur un `ndarray` quand l'avatar sortait du
  champ : l'état devenait une erreur et la salle « vide » n'était plus
  classable. Corrigé.
- `move_avatar` renvoyait la position de la frame précédente : `mj_forward`
  est maintenant appelé après `set_avatar`.
- `Robot3DDemo` recréait un monde `defer_vision` après une chute sans appeler
  `ensure_vision()` : la caméra du direct /robot devenait vide. Corrigé après
  la remise à zéro ; un filet de sécurité recrée la frame dans le thread de la
  boucle si elle manque.

---

## 2. Le cycle vocal complet

Outils locaux, open source, documentés **hors matière et hors loi 9** :

| Organe | Outil | Poids sur disque | Appels |
|---|---|---|---|
| Oreille | Vosk 0.3.45, `vosk-model-small-fr-0.22` | 68 483 807 octets | 0 |
| Voix | Piper, `fr_FR-siwis-medium` (S31) | 63 221 984 octets | 0 |

Le chemin est : micro → PCM 16 kHz → Vosk → texte → cerveau S40 → trois pas de
pensée → réponse → Piper → WAV → son. Aucun prompt système
(`/health.no_system_prompt = false`), aucun poids d'IA dans la matière.

`overhead` est le décodage PCM + rééchantillonnage + file de jobs, mesuré comme
`total − (STT + pensée + réponse + voix)` et publié dans chaque cycle.

| Graine | Question | Entendu | Sim. | STT | Pensée | Réponse | Voix | Overhead | **Total** | WAV |
|---|---|---|---|---|---|---|---|---|---|---|
| 43560 | Qui es-tu ? | `qui es-tu` | 1,000 | 932 ms | 0,49 ms | 304,0 ms | 56 ms | 724,3 ms | **2 016,7 ms** | 59 436 o |
| 43561 | Tu me vois ? | `tu me vois` | 1,000 | 1 378 ms | 0,55 ms | 0,01 ms | 226 ms | 795,8 ms | **2 400,8 ms** | 267 308 o |
| 43562 | Tu te souviens de moi ? | `tu te souviens de moi` | 1,000 | 1 369 ms | 0,50 ms | 0,01 ms | 542 ms | 797,7 ms | **2 709,0 ms** | 658 988 o |

Cible 3 000 ms : **3/3 sous la cible**. La latence est dominée par la
reconnaissance locale (0,93–1,38 s) puis par le décodage. Le cycle HTTP
indépendant (question Piper postée sur `/salle/hear`) a mesuré **2 526 ms** ; la suite live, sur le code final, mesure **2 845,1 ms**,
transcription exacte « qui es-tu », réponse « Je m'appelle Numenia. », WAV de
58 412 octets, non-intrusion vraie. Non-intrusion des trois essais : `true`.

Limite : la reconnaissance est mesurée sur de la parole **synthétisée par
Piper**, pas sur un micro humain. Le chemin navigateur (ScriptProcessor →
PCM16 → `/salle/hear`) est le même ; le bouton micro a été exercé jusqu'au
PCM, pas avec une vraie permission micro.

---

## 3. La pensée avant la parole

Trois pas, journalisés dans `dialogues.jsonl` **avant** la réponse :
`reformuler` → `rappeler` → `choisir`, puis la route (perception, mémoire,
gestes, langue). La page `/brainmap` lit ces pas en direct ; vérifié après un
cycle : les trois pas et la décision « la mémoire sociale répond » sont
affichés.

| Question | Avec pensée | Sans pensée | Changée |
|---|---|---|---|
| Tu me vois ? | route `perception` : « Oui, je te vois. Tu es droit devant moi, à 1,98 m de ma caméra, et tu es immobile. » | route `langue` : « Je suis Numenia. » | **oui** |
| Tu te souviens de moi ? | route `memoire` : « Oui. je t'ai vu 1 fois ; la dernière fois, session S43-20261207-184546… » | route `langue` : « Je suis Numenia. » | **oui** |

Trois pas dans les deux cas. Le journal du dernier cycle contient ses trois pas
et sa réponse ; la pensée précède la réponse.

---

## 4. La vision du commanditaire

Protocole : 10 essais par classe, 5 échantillons par essai (12 pour le
mouvement), graines 43500–43529. Juge : occupation ≥ 0,010 pour « présent »,
mouvement > **2,5** pour « mobile », majorité des échantillons.

La classe mobile utilise **le même chemin que la page** : `move_avatar`
translations, sans articulations explicites. Le corps de l'avatar exécute un
cycle de marche (bras et jambes alternés) à chaque pas ; sinon une silhouette
recentrée par la tête ne produit presque aucun pixel nouveau et le juge
mesurerait le suivi, pas le mouvement. Une vérification en direct par le route
`/salle/avatar/move`, identique au WASD, classe **11/12** échantillons
`mouvement` (un `present` à 1,49), après la correction du cycle de marche.

| Classe | Essais classés juste | Occupation moyenne | Mouvement moyen |
|---|---|---|---|
| Salle vide | **10/10** | 0,0000 | 0,20 |
| Avatar présent | **10/10** | 0,0588 | 1,23 |
| Avatar mobile | **10/10** | 0,0635 | **5,03** |

Le seuil n'est dupliqué nulle part : `session.MOTION_THRESHOLD` est **lu dans
`juges.json`** (2,5) et la suite T43-R4 vérifie l'égalité. La première version
utilisait 1,5 en silence : l'audit a montré que le 10/10 publié était faux à
2,5 ; le protocole a été corrigé (cycle de marche réel) et la mesure refaite
avec le juge inchangé.

**Suivi** : avatar placé à (1,6 ; 0,9), (1,6 ; −1,0), (1,6 ; 1,3) ; l'angle de
caméra après 2,8 s vaut **−0,131 / +0,146 / −0,185 rad** au banc, **−0,139**
en direct dans la suite, tous dans le rayon 0,25 rad, avatar visible.

**Mémoire** : à l'entrée, un événement de présence étiqueté loi 9
« vu le commanditaire, session S43-20261207-184546 » est écrit dans
`memoire.jsonl`, avec l'occupation caméra **0,049** (plus de présence à
occupation 0). Après le banc : 1 présence, 8 événements de gestes (4
démonstrations + 4 imitations), digest `a2b10241…` avant et après le
rechargement. Le rappel réel au banc :
« je t'ai vu 1 fois ; la dernière fois, session S43-20261207-184546 ; j'ai
appris lever_bras, pousser, s_accroupir, saluer. »

Après les deux démarrages du serveur final, la mémoire de production contient
**3 présences** (banc 184546, démarrages 184803 et 185107) et 8 gestes ; digest
`c2760cca…`, rechargement strict identique ; rappel « je t'ai vu 3 fois ; la
dernière fois, session S43-20261207-185107 ». Les deux présences
supplémentaires sont des démarrages du serveur, pas des visites humaines : elles
sont étiquetées et publiées, pas cachées.

---

## 5. L'imitation de gestes

Protocole : la démonstration est une trajectoire de **1,4 s** jouée par
l'avatar (70 images), déclenchée par le bouton « démontrer » du commanditaire ;
la caméra en enregistre 9 trames 48×48, la trajectoire est rééchantillonnée en
24 keyframes, puis Numenia rejoue le gabarit sur son corps réel. La carte
d'action 20×10 est construite sur le **jacobien diagonal mesuré** (sonde de 10
pas, graine 43000), pas sur un réseau entraîné par gradient. 1 865 paramètres
loi 9.

**Limite de démonstration, nommée** : la trajectoire est scriptée par la
bibliothèque de gestes et jouée par l'avatar ; ce n'est **pas** une capture
articulaire directe de la main du commanditaire. Le pipeline « observer →
enregistrer → imiter → juger » est réel, mais le geste démontré est une
trajectoire de référence, pas un geste humain improvisé. C'est la principale
limite de spec de S43.

Juge posé avant : similarité ≥ 0,75, amplitude 0,60–1,45, corrélation ≥ 0,70,
ordre des articulations respecté, **et pas de chute**. Les quatre seuils sont
maintenant lus depuis `juges.json` dans `gestes.py` ; la suite T43-R5 vérifie
l'égalité.

| Geste | Code | Similarité | Amplitude | Corrélation | Ordre | Chute | Verdict |
|---|---|---|---|---|---|---|---|
| lever le bras | 3 | **0,818** | 1,107 | 0,820 | oui | non | **réussi** |
| saluer | 4 | **0,761** | 0,735 | 0,746 | oui | non | **réussi** |
| pousser | 5 | 0,373 | 0,431 | 0,754 | **non** | non | **échec publié** |
| s'accroupir | 6 | 0,715 | 1,396 | 0,964 | oui | **oui** | **échec publié** |

**2 gestes sur 4 maîtrisés** — la cible 2–3 est atteinte. Les deux échecs sont
réels :

- **pousser** : le corps S42 a ses bras attachés selon ±x ; pousser à deux
  bras bloque un bras contre le torse. Similarité 0,373, ordre non respecté.
- **s'accroupir** : bonne similarité (0,715) mais le corps **chute** pendant
  l'imitation. Une chute est un échec.

Chaque geste porte une étiquette loi 9 complète :
« geste saluer, appris par démonstration du commanditaire, session
S43-20261207-184546 ». Les quatre étiquettes et l'événement de fusion sont
dans la branche sauvegardée.

---

## 6. Fusion verdictée et loi 9

Branche apprise : hash `e9d21edcb316c9eb45c215c942d4085cca110a7716518f2fa403d7fb39a71db7`.
Fusion sur `lever_bras` :

| Étape | Résultat |
|---|---|
| verdict absent | **refusée** (`applied: false`) |
| base modifiée pendant la fusion | **refusée**, modification détectée (`detected: true`) |
| régression volontaire (poids × 0,20) | similarité **0,4207**, Δ **−0,3976** → **refusée** |
| fusion acceptée | similarité **0,8183 → 0,819**, hash `e9d21…` → **`d84a45e22435fae31778f79c6a7304cdddfe097aee2b1db774ca098fd8f907f0`** |

La suite rejoue la porte de régression en direct : 0,4224, Δ −0,3966,
**refusée**. Une fusion acceptée n'est pas un blanc-seing : la base est gelée,
le verdict est requis, une baisse de similarité est refusée.

**Loi 9** : 1 865 paramètres, **0 non étiqueté**, aucun code inconnu.
Répartition : 21 (1 naissance de la branche + **20 valeurs du jacobien
mesuré**) + 4 × 461 (les quatre gestes, dont le geste affiné par fusion). Le
jacobien stocké contient 20 gains mesurés entre **0,205 et 0,55** ; **3 gains**
sont sortis de [0,20 ; 1,0] et ont été remplacés par **0,55** dans la carte.
Le rechargement strict restaure les paramètres, les origines et les codes ; le
hash du fichier et le hash recalculé coïncident.

Outils : Piper 63 221 984 o, Vosk 68 483 807 o, `dans_la_matiere: false`,
`appels: 0`, loi 9 « hors matière : outil documenté, aucun paramètre de
Numenia ». Aucun poids d'outil n'entre dans la branche, le texte ou la mémoire.

---

## 7. Non-intrusion et planchers

Session d'observation pure (7 s, avatar déplacé, aucune parole) :
hash du modèle avant = après = **`c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`**.

| Moment | Restitution | Holdout | Hash du modèle |
|---|---|---|---|
| avant le banc | **8/8** | **6/8** | `c90959d1a47384d8…` |
| après le banc | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-salle | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-voix | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-pensee | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-vision | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-gestes | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-pages | **8/8** | **6/8** | `c90959d1a47384d8…` |

Les entrées étiquetées par étape ont été écrites à la clôture, pas pendant le
développement ; elles prouvent l'identité après chaque sous-système, pas un
journal historique. Le holdout scellé est évalué par le plancher, jamais
inspecté à la main. Restitution exact 2, F1 0,8302 ; holdout exact 1, F1 0,64.

---

## 8. Tests T43-R1..R8

Banc : `benches/s43_bench.json`, session **S43-20261207-184546**, 30 essais de
vision, 3 cycles vocaux, 4 gestes, fusion, mémoire, loi 9. Durée **87,6 s**
(budget 900 s). Suite : `tests/suite_s43.py --write`, serveur arrêté pour que
le banc soit la seule écriture de la branche. Les sessions vivantes de la
suite utilisent une copie temporaire de la branche, une mémoire et un journal
temporaires : elles ne polluent pas la mémoire du commanditaire.

| Test | Verdict | Mesure | Durée / budget |
|---|---|---|---|
| T43-R1 | **OK** | planchers 8/8 et 6/8, hash S40 exact | 4,788 / 180 s |
| T43-R2 | **OK** | 3 cycles sur 3, transcription 1,0, WAV, non-intrusion ; direct 2 845,1 ms | 7,035 / 120 s |
| T43-R3 | **OK** | 3 pas, journalisés, 2 cas changent la réponse ; direct changé | 4,629 / 90 s |
| T43-R4 | **OK** | 10/10 vide, 10/10 présent, 10/10 mobile à 2,5, suivi 3/3 ; direct | 9,203 / 120 s |
| T43-R5 | **OK** | 4 gestes mesurés, 2 réussis, 2 échecs publiés, seuils = juge | 0,001 / 60 s |
| T43-R6 | **OK** | rechargement strict, hash et digest identiques, étiquettes 184546 | 0,013 / 60 s |
| T43-R7 | **OK** | 3 refus automatiques, 1 fusion acceptée, régression refusée en direct | 2,774 / 120 s |
| T43-R8 | **OK** | 1 865 paramètres, 0 non étiqueté, outils hors matière, hash strict | 0,008 / 60 s |

**8/8 verts, tous sous budget.** R5 est vert parce que la cible 2–3 est
atteinte et que les échecs sont publiés, pas parce que les quatre gestes
réussissent. R4 vérifie en plus que le seuil du code est celui du juge.

---

## 9. Les pages et le serveur

| Page | Octets servis | Contenu vérifié |
|---|---|---|
| `/salle` | 23 760 | canvas 880×560, salle blanche, avatar bleu, humanoïde sombre, micro, pensée, latences, 4 gestes avec similarité et statut, mémoire, planchers |
| `/brainmap` | 10 200 | écoute → pensée → décision → parole → corps, trois pas et décision affichés après un cycle |
| `/robot` | 13 822 | direct S42, 2 304 pixels après remise à zéro, moyenne 72,1 |
| `/health` | — | identité 8/8, holdout 6/8, hash S40, S43 : 4 gestes, 1 865 paramètres, loi 9 vraie, hash `d84a45…`, Piper et Vosk présents (1 032,0 / 765,2 ms) |

Le serveur écoute sur **127.0.0.1:8768** (pas 0.0.0.0). Aucun message
d'erreur dans le journal. La page a été ouverte dans le navigateur : aucune
erreur console, la salle, les deux corps et le trait de regard sont rendus ;
les libellés sont vivants. Le champ texte a été testé : taper « tu me vois »
avec des espaces ne déplace plus l'avatar (position `[2,2 ; 0 ; 0]` inchangée).
Le déplacement par le même endpoint que le WASD classe 11/12 échantillons
`mouvement`.

---

## 10. Corrections d'audit et limites

**Corrigé après les audits :**

1. **Seuil de mouvement** : le code utilisait 1,5, le juge 2,5. Le seuil est lu
   dans `juges.json`, la suite vérifie l'égalité ; le protocole mobile est un
   vrai cycle de marche par translation, mesuré 10/10 à 2,5.
2. **Déplacement pur** : le WASD ne produisait que 2/12 `mouvement` à 2,5 ; le
   cycle de marche (bras/jambes) porte le même chemin à 11/12 en direct.
3. **Présence à occupation nulle** : `_record_presence` exige une occupation
   caméra ≥ 0,010 ; l'événement final porte 0,049.
4. **`/health.s43.voice` nul** : lecture du bon niveau `voix`/`oreille` ;
   présents, chargés en 853,8 / 740,0 ms.
5. **Clavier de la page** : le champ texte ne perd plus ses espaces et les
   lettres ne déplacent plus l'avatar.
6. **Isolation des tests** : branche, mémoire et journal temporaires pour les
   sessions vivantes ; la mémoire finale ne contient que la session du banc et
   les démarrages du serveur.
7. **Latence** : `overhead_ms` publié dans `hear`, `say`, `/health` et le
   tableau § 2.
8. **Lecture concurrente** : `state()` prend le verrou de branche avant de lire
   les gestes et de valider la loi 9.
9. **Jacobien** : 20 gains mesurés et 3 remplacements par 0,55 publiés.
10. **`/robot` après remise à zéro** : `ensure_vision()` est appelé sur chaque
    nouveau monde, avec un filet dans la boucle ; la caméra revient à 2 304
    pixels après l'épisode 2.
11. **Juges R5** : les quatre seuils sont lus dans `juges.json` et la suite
    vérifie l'égalité, comme pour le mouvement.
12. **Overhead de `say`** : le résultat typé publie aussi son overhead.

**Limites qui restent :**

1. **Pousser échoue** (0,373) : anatomie S42, bras attachés selon ±x.
2. **S'accroupir chute** (0,715) : le gabarit est bon, l'équilibre ne tient pas.
3. **Démonstration scriptée** : trajectoire jouée par l'avatar, pas capture
   articulaire de la main du commanditaire. Le pipeline est réel, la capture
   directe n'est pas implémentée.
4. **L'avatar ne collisionne pas** : corps mocap ; Numenia peut le traverser.
5. **La vision dépend d'un seuil** : mouvement > 2,5, occupation ≥ 0,010 ; la
   classification par essai est une majorité d'échantillons, avec des passages
   bas quand le balancement traverse l'axe de la caméra.
6. **La voix testée est synthétique** : Piper → Vosk ; pas de micro humain.
7. **Carte des gestes locale et linéaire** : jacobien diagonal mesuré, gains
   bornés, pas de réseau entraîné par gradient.
8. **Latence machine** : 2,02–2,71 s, dominée par Vosk ; cible 3 s tenue ici.
9. **Poids des outils sur disque** : 125,6 Mio, hors matière et hors loi 9,
   0 appel réseau dans le cycle.
10. **Serveur et banc écrivent la même branche** : le banc final a été exécuté
    serveur arrêté ; un banc lancé pendant le serveur peut être réécrit par la
    présence du serveur.
11. **Direct `/robot`** : le classifieur reste souvent « moving » sur une scène
    statique (0,97) ; la caméra n'est plus vide, le classifieur n'est pas
    parfait.
12. **Planchers par étape** : étiquetés à la clôture, pas tenus comme journal
    historique.

---

## 11. Verdict

La salle blanche est **ouverte et vivante** : monde clos, avatar contrôlable
avec cycle de marche, cycle vocal local complet sous 3 s, pensée visible avant
la parole, vision du commanditaire avec suivi et mémoire, deux gestes appris
par démonstration et persistants, fusion verdictée, loi 9 à 100 %, identité S40
intacte (8/8, holdout 6/8, hash `c90959d1…`).

Deux gestes sur quatre sont maîtrisés ; pousser et s'accroupir échouent pour
des raisons nommées. La cible 2–3 est atteinte. **S43 est verte sur
T43-R1..R8**, avec les limites publiées, dont la démonstration scriptée.

Annonce : **« la salle blanche est ouverte — entre et parle-lui. »**

---

### Preuves

- `juges.json` — seuils posés avant mesure ; source unique des seuils de
  mouvement et de gestes.
- `benches/s43_bench.json` — 30 essais de vision, suivi, 3 cycles vocaux,
  4 gestes, fusion, mémoire, loi 9, observation, planchers.
- `tests/suite_s43.py`, `tests/t43_r*.json`, `tests/suite.json` — les huit
  tests, durées et budgets.
- `gestes/branch_s43.pt` — branche loi 9, hash `d84a45…`.
- `gestes/demo_*.json`, `gestes/imitation_*.json` — démonstrations et
  imitations mesurées.
- `memoire.jsonl`, `dialogues.jsonl` — présence, gestes, pensées et réponses.
- `../s41/floors.jsonl` — planchers, y compris les étiquettes de clôture.
