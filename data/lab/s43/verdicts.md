# S43 — LA SALLE BLANCHE (SANDBOX MATRIX)

**Penser · voir · parler · imiter**

Session du 7 décembre 2026. Serveur `127.0.0.1:8768` — `/salle`, `/robot`,
`/brainmap`, `/health`.

La salle est un monde clos : 6 × 6 × 2,8 m, sol, murs et plafond blancs,
lumière uniforme, aucun décor. Numenia y vit en direct ; le commanditaire y
entre avec un avatar à dix articulations (clavier/souris depuis la page). Sa
caméra de tête est la seule entrée visuelle : 48 × 48, champ ±35°.

Tout ce qui suit est mesuré sur cette machine. Les juges sont dans
`juges.json`, écrits **avant** la première mesure ; les graines sont fixées ;
chaque essai est publié. Un échec reste un échec. La version auditée a corrigé
quatre défauts réels trouvés après la première passe (seuil de mouvement,
présence à occupation nulle, résumé vocal de `/health`, clavier de la page) ;
ils sont nommés au § 10.

---

## 1. La salle et l'avatar

| Élément | Mesure |
|---|---|
| Dimensions | 6 × 6 × 2,8 m (`ROOM_HALF=3.0`, `ROOM_HEIGHT=2.8`) |
| Caméra de tête | 48×48, champ ±35°, rendue par un seul thread propriétaire du contexte GL |
| Avatar | corps mocap sombre, 10 articulations réelles (épaules, coudes, hanches, genoux), déplacement clavier/WASD + souris |
| Occupation de la silhouette | salle vide **0,0000** ; avatar présent **0,0596** ; avatar mobile **0,0648** |
| Non-collision | l'avatar est un corps mocap : Numenia peut le traverser. **Limite publiée**, pas un bug caché |

Le direct S42 avait des trames noires : deux threads touchaient le contexte GL.
S43 rend la vision dans le thread de la boucle (`defer_vision=True`,
`ensure_vision()` + file de jobs). Le direct `/robot` mesure maintenant une
image réelle : moyenne **71,4** (elle était nulle), classes
`[0,3781, 0,6038, 0,0181]` sur la scène `moving`. La correction est aussi dans
`robot3d/demo.py`.

Deux bugs réels trouvés par les mesures et corrigés :

- le suivi du regard lisait `.xpos` sur un `ndarray` quand l'avatar sortait du
  champ : l'état devenait une erreur et la salle « vide » n'était plus
  classable. Corrigé ; la salle vide répond `vide` avec occupation 0.
- `move_avatar` renvoyait la position de la frame précédente : `mj_forward`
  est maintenant appelé après `set_avatar` ; la page lit la position réelle
  immédiatement.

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

Trois questions, trois cycles complets, trois graines. `overhead` est le
décodage PCM + rééchantillonnage + file de jobs, mesuré comme
`total − (STT + pensée + réponse + voix)` ; il est désormais publié dans le
cycle (`overhead_ms`).

| Graine | Question | Entendu | Sim. | STT | Pensée | Réponse | Voix | Overhead | **Total** | WAV |
|---|---|---|---|---|---|---|---|---|---|---|
| 43560 | Qui es-tu ? | `qui es-tu` | 1,000 | 1 073 ms | 0,57 ms | 357,7 ms | 56 ms | 661,7 ms | **2 148,8 ms** | 58 412 o |
| 43561 | Tu me vois ? | `tu me vois` | 1,000 | 1 346 ms | 0,62 ms | 0,01 ms | 236 ms | 580,1 ms | **2 162,7 ms** | 274 476 o |
| 43562 | Tu te souviens de moi ? | `tu te souviens de moi` | 1,000 | 1 572 ms | 0,46 ms | 0,01 ms | 510 ms | 816,2 ms | **2 899,0 ms** | 621 612 o |

Cible 3 000 ms : **3/3 sous la cible**, la dernière à 101 ms de la limite. La
latence est dominée par la reconnaissance locale (1,07–1,57 s) puis par le
décodage. Le cycle HTTP indépendant (question Piper postée sur `/salle/hear`)
a mesuré **2 526 ms**, transcription exacte « qui es-tu », réponse
« Je m'appelle Numenia. », WAV de 58 412 octets, non-intrusion vraie.
Non-intrusion du cycle : `true` sur les trois essais.

Limite : la reconnaissance est mesurée sur de la parole **synthétisée par
Piper**, pas sur un micro humain. Le chemin navigateur (ScriptProcessor →
PCM16 → `/salle/hear`) est le même, mais la voix humaine n'a pas été mesurée
dans cette session.

---

## 3. La pensée avant la parole

Trois pas, journalisés dans `dialogues.jsonl` **avant** la réponse :
`reformuler` → `rappeler` → `choisir`, puis la route (perception, mémoire,
gestes, langue). La page `/brainmap` lit ces pas en direct.

Comparaison pensée active / pensée contournée, même question, même salle :

| Question | Avec pensée | Sans pensée | Changée |
|---|---|---|---|
| Tu me vois ? | route `perception` : « Oui, je te vois. Tu es droit devant moi, à 1,98 m de ma caméra, et tu es immobile. » | route `langue` : « Je suis Numenia. » | **oui** |
| Tu te souviens de moi ? | route `memoire` : « Oui. je t'ai vu 1 fois ; la dernière fois, session S43-20261207-183231… » | route `langue` : « Je suis Numenia. » | **oui** |

Trois pas dans les deux cas (`steps_min = 3`). Le journal du dernier cycle
contient bien ses trois pas et sa réponse ; la pensée précède la réponse, elle
n'est pas un commentaire ajouté après.

---

## 4. La vision du commanditaire

Protocole : 10 essais par classe, 5 échantillons par essai (12 pour le
mouvement), graines 43500–43529. Le juge : occupation ≥ 0,010 pour « présent »,
mouvement > **2,5** pour « mobile », majorité des échantillons. Pour la classe
mobile, l'avatar **se déplace et balance réellement les bras** (articulations
du corps mocap) : sinon une silhouette constamment recentrée par la tête ne
produit presque aucun pixel nouveau, et le juge mesurerait le suivi, pas le
mouvement.

| Classe | Essais classés juste | Occupation moyenne | Mouvement moyen |
|---|---|---|---|
| Salle vide | **10/10** | 0,0000 | 0,18 |
| Avatar présent | **10/10** | 0,0596 | 1,25 |
| Avatar mobile | **10/10** | 0,0648 | **5,80** |

Le seuil n'est plus dupliqué : `session.MOTION_THRESHOLD` est **lu dans
`juges.json`** (2,5), et la suite T43-R4 vérifie que le code et le juge sont
égaux. La première version du code utilisait 1,5 en silence : la mesure de
l'audit a montré que le 10/10 publié était faux à 2,5, et le protocole mobile
a été refait avec un vrai mouvement de bras avant de remesurer. Le résultat
publié est celui du protocole corrigé, avec le juge inchangé.

**Suivi** : avatar placé à (1,6 ; 0,9), (1,6 ; −1,0), (1,6 ; 1,3) ; l'angle de
caméra après 2,8 s vaut **−0,013 / +0,150 / −0,160 rad**, tous dans le rayon
0,25 rad, avatar visible. Le suivi est une réponse motrice mesurée, pas une
position forcée.

**Mémoire** : à l'entrée, un événement de présence étiqueté loi 9
« vu le commanditaire, session S43-20261207-183231 » est écrit dans
`memoire.jsonl`, avec l'occupation caméra **0,049** (plus de présence à
occupation 0). Après le banc : 1 présence, 8 événements de gestes (4
démonstrations + 4 imitations), digest `1d66746b…` avant et après le
rechargement. Le rappel réel est :
« je t'ai vu 1 fois ; la dernière fois, session S43-20261207-183231 ; j'ai
appris lever_bras, pousser, s_accroupir, saluer. »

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
trajectoire de référence, pas un geste humain improvisé. Cette limite est
publiée ; elle n'est pas maquillée par l'étiquette loi 9.

Juge posé avant : similarité ≥ 0,75, amplitude 0,60–1,45, corrélation ≥ 0,70,
ordre des articulations respecté, **et pas de chute**.

| Geste | Code | Similarité | Amplitude | Corrélation | Ordre | Chute | Verdict |
|---|---|---|---|---|---|---|---|
| lever le bras | 3 | **0,818** | 1,107 | 0,820 | oui | non | **réussi** |
| saluer | 4 | **0,761** | 0,735 | 0,746 | oui | non | **réussi** |
| pousser | 5 | 0,373 | 0,431 | 0,754 | **non** | non | **échec publié** |
| s'accroupir | 6 | 0,715 | 1,396 | 0,964 | oui | **oui** | **échec publié** |

**2 gestes sur 4 maîtrisés** — la cible 2–3 est atteinte. Les deux échecs sont
réels :

- **pousser** : le corps S42 a ses bras attachés selon ±x ; pousser à deux
  bras bloque un bras contre le torse. La similarité tombe à 0,373 et l'ordre
  n'est pas respecté. Changer l'anatomie du corps S42 est hors S43.
- **s'accroupir** : la similarité est bonne (0,715) mais le corps **chute**
  pendant l'imitation. Une chute est un échec, même avec un bon gabarit.

Chaque geste porte une étiquette loi 9 complète :
« geste saluer, appris par démonstration du commanditaire, session
S43-20261207-183231 ». Les quatre étiquettes et l'événement de fusion sont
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
**refusée**. Une fusion acceptée n'est donc pas un blanc-seing : la base est
gelée, le verdict est requis, et une baisse de similarité est refusée.

**Loi 9** : 1 865 paramètres, **0 non étiqueté**, aucun code inconnu.
Répartition : 21 (1 naissance de la branche + **20 valeurs du jacobien
mesuré**) + 4 × 461 (les quatre gestes, dont le geste affiné par fusion). Le
jacobien stocké contient 20 gains mesurés entre **0,205 et 0,55** ; **3 gains**
sont sortis de [0,20 ; 1,0] et ont été remplacés par **0,55** dans la carte
(publié ici, mesuré dans `branch_s43.pt`). Le rechargement strict restaure les
paramètres, les origines et les codes ; le hash du fichier et le hash recalculé
coïncident.

Outils : Piper 63 221 984 o, Vosk 68 483 807 o, `dans_la_matiere: false`,
`appels: 0`, loi 9 « hors matière : outil documenté, aucun paramètre de
Numenia ». Aucun poids d'outil n'entre dans la branche, dans le texte ou dans
la mémoire.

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

Les entrées étiquetées par étape ont été écrites à la clôture, après la
construction ; elles prouvent que l'identité est intacte après chaque
sous-système, mais elles ne remplacent pas un journal historique qui n'a pas
été tenu pendant le développement. Le holdout scellé est évalué par le
plancher, jamais inspecté à la main. Les réponses de restitution mesurent
exact 2, F1 0,8302 ; holdout exact 1, F1 0,64. Le texte n'a pas bougé de toute
la session.

---

## 8. Tests T43-R1..R8

Banc : `benches/s43_bench.json`, session **S43-20261207-183231**, 30 essais de
vision, 3 cycles vocaux, 4 gestes, fusion, mémoire, loi 9. Durée **87,5 s**
(budget 900 s). Suite : `tests/suite_s43.py`, exécutée avec `--write`, serveur
arrêté pour que le banc soit la seule écriture de la branche. Les sessions
vivantes de la suite utilisent une copie temporaire de la branche et une
mémoire temporaire : elles ne polluent plus la mémoire du commanditaire.

| Test | Verdict | Mesure | Durée / budget |
|---|---|---|---|
| T43-R1 | **OK** | planchers 8/8 et 6/8, hash S40 exact | 3,471 / 180 s |
| T43-R2 | **OK** | 3 cycles sur 3, transcription 1,0, WAV, non-intrusion ; direct 2 046,4 ms | 4,986 / 120 s |
| T43-R3 | **OK** | 3 pas, journalisés, 2 cas changent la réponse ; direct changé | 3,817 / 90 s |
| T43-R4 | **OK** | 10/10 vide, 10/10 présent, 10/10 mobile à 2,5, suivi 3/3 ; direct | 8,670 / 120 s |
| T43-R5 | **OK** | 4 gestes mesurés, 2 réussis, 2 échecs publiés | 0,001 / 60 s |
| T43-R6 | **OK** | rechargement strict, hash et digest identiques, étiquettes 183231 | 0,010 / 60 s |
| T43-R7 | **OK** | 3 refus automatiques, 1 fusion acceptée, régression refusée en direct | 2,289 / 120 s |
| T43-R8 | **OK** | 1 865 paramètres, 0 non étiqueté, outils hors matière, hash strict | 0,005 / 60 s |

**8/8 verts, tous sous budget.** Le test R5 est vert parce que la cible 2–3
est atteinte et que les échecs sont publiés, pas parce que les quatre gestes
réussissent. Le test R4 vérifie en plus que le seuil du code est exactement
celui du juge.

---

## 9. Les pages et le serveur

| Page | Octets servis | Contenu vérifié |
|---|---|---|
| `/salle` | 23 760 | canvas 880×560, salle blanche, avatar bleu, humanoïde sombre, micro, pensée, latences, 4 gestes avec similarité et statut, mémoire, planchers |
| `/brainmap` | 10 200 | écoute → pensée → décision → parole → corps, zones lues dans la session |
| `/robot` | 13 822 | direct S42, vision non noire (moyenne 71,4) |
| `/health` | — | identité 8/8, holdout 6/8, hash S40, S43 : 4 gestes, 1 865 paramètres, loi 9 vraie, hash `d84a45…`, Piper et Vosk présents |

Le serveur écoute sur **127.0.0.1:8768** (pas 0.0.0.0). Aucun message
d'erreur dans le journal du serveur. La page a été ouverte dans le navigateur :
aucune erreur console, le rendu montre la salle, les deux corps et le trait de
regard ; les libellés de présence, d'occupation, de mouvement, d'angle et de
distance sont vivants. Le champ texte a été testé : taper « tu me vois » avec
des espaces ne déplace plus l'avatar (position `[2,2 ; 0 ; 0]` inchangée), et
les lettres ne sont plus captées par le gestionnaire clavier global.

---

## 10. Corrections d'audit et limites nommées

**Corrigé après la première passe d'audit :**

1. **Seuil de mouvement** : le code utilisait 1,5, le juge 2,5. Le seuil est
   maintenant lu dans `juges.json`, la suite vérifie l'égalité, le protocole
   mobile inclut un vrai balancement de bras, et la mesure à 2,5 est 10/10.
2. **Présence à occupation nulle** : `_record_presence` exige désormais une
   occupation caméra ≥ 0,010 ; l'événement de mémoire final porte 0,049.
3. **`/health.s43.voice` nul** : le résumé lisait le mauvais niveau du statut ;
   il lit maintenant `voix` et `oreille` (présents, chargés en 821 / 698 ms).
4. **Clavier de la page** : le champ texte ne perd plus ses espaces et les
   lettres ne déplacent plus l'avatar.
5. **Isolation des tests** : la suite utilise une branche, une mémoire et un
   journal temporaires ; la mémoire finale ne contient que la session du banc.
6. **Comptabilité de latence** : `overhead_ms` (décodage + rééchantillonnage)
   est publié dans chaque cycle et dans le tableau § 2.
7. **Lecture concurrente des gestes** : `state()` prend le verrou de branche
   avant de lire les gestes et de valider la loi 9.
8. **Jacobien** : les 20 gains mesurés et les 3 remplacements par 0,55 sont
   publiés au § 6 ; le libellé « naissance » ne couvre plus implicitement les
   20 valeurs.

**Limites qui restent :**

1. **Pousser échoue** (0,373) : anatomie S42, bras attachés selon ±x ; un bras
   se bloque contre le torse. Non corrigé, publié.
2. **S'accroupir chute** (0,715, chute) : le gabarit est bon mais l'équilibre
   ne tient pas. Échec publié.
3. **Démonstration scriptée** : la trajectoire est jouée par l'avatar, pas
   capturée articulairement de la main du commanditaire. Le pipeline est réel,
   la capture directe n'est pas implémentée.
4. **L'avatar ne collisionne pas** : c'est un corps mocap ; Numenia peut le
   traverser. La salle est close, pas le corps.
5. **La vision dépend d'un seuil** : mouvement > 2,5, occupation ≥ 0,010 ; le
   mouvement moyen des essais mobiles est 5,80, avec des échantillons bas
   quand le balancement passe par l'axe de la caméra. La classification par
   essai reste une majorité d'échantillons. Le seuil n'a pas été ajusté après
   la mesure ; le protocole mobile a été renforcé (mouvement réel des bras).
6. **La voix testée est synthétique** : Piper → Vosk. Le micro humain passe
   par le même chemin mais n'a pas été mesuré ici.
7. **La carte des gestes est locale et linéaire** : jacobien diagonal mesuré,
   gains bornés, 1 865 paramètres. Ce n'est pas un réseau entraîné par
   gradient ; c'est une démonstration, pas une généralisation.
8. **La latence est machine-dépendante** : 2,15–2,90 s, dominée par Vosk ;
   la cible 3 s est tenue sur cette machine, à 101 ms près sur le dernier cas.
9. **Les poids des outils restent sur disque** (125,6 Mio) : hors matière,
   hors loi 9, documentés ; 0 appel réseau dans le cycle.
10. **Le serveur et le banc écrivent la même branche** : le banc final a été
    exécuté serveur arrêté. Relancer un banc pendant que le serveur tourne peut
    faire réécrire la branche par la présence du serveur ; c'est une limite
    d'exploitation, pas une propriété de la matière.
11. **Le direct `/robot` garde sa limite S42** : la classe motrice reste
    souvent « moving » sur une scène statique (0,60) ; la vision n'est plus
    noire, mais le classifieur n'est pas parfait.

---

## 11. Verdict

La salle blanche est **ouverte et vivante** : monde clos, avatar contrôlable,
cycle vocal local complet sous 3 s, pensée visible avant la parole, vision du
commanditaire avec suivi et mémoire, deux gestes appris par démonstration et
persistants, fusion verdictée, loi 9 à 100 %, identité S40 intacte (8/8,
holdout 6/8, hash `c90959d1…`).

Deux gestes sur quatre sont maîtrisés ; pousser et s'accroupir échouent pour
des raisons nommées. La cible honnête 2–3 est atteinte. **S43 est verte sur
T43-R1..R8**, avec les limites ci-dessus publiées, dont la démonstration
scriptée.

Annonce : **« la salle blanche est ouverte — entre et parle-lui. »**

---

### Preuves

- `juges.json` — seuils posés avant mesure ; source unique du seuil de
  mouvement.
- `benches/s43_bench.json` — 30 essais de vision, suivi, 3 cycles vocaux,
  4 gestes, fusion, mémoire, loi 9, observation, planchers.
- `tests/suite_s43.py` et `tests/t43_r*.json`, `tests/suite.json` — les huit
  tests, durées et budgets.
- `gestes/branch_s43.pt` — branche loi 9, hash `d84a45…`.
- `gestes/demo_*.json`, `gestes/imitation_*.json` — les démonstrations et les
  imitations mesurées.
- `memoire.jsonl`, `dialogues.jsonl` — présence, gestes, pensées et réponses.
- `../s41/floors.jsonl` — les planchers à chaque étape.
