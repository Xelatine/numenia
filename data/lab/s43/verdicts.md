# S43 — LA SALLE BLANCHE (SANDBOX MATRIX)

**Penser · voir · parler · imiter**

Session du 7 décembre 2026. Serveur `127.0.0.1:8768` — `/salle`, `/robot`,
`/brainmap`, `/health`.

La salle est un monde clos : 6 × 6 × 2,8 m, sol, murs et plafond blancs,
lumière uniforme, aucun décor. Numenia y vit en direct ; le commanditaire y
entre avec un avatar à dix articulations. Sa caméra de tête est la seule entrée
visuelle : 48 × 48, champ ±35°.

Les juges sont dans `juges.json`, écrits **avant** la première mesure ; les
graines sont fixées ; chaque essai est publié. Un échec reste un échec.

**Ce qui est vert :** la salle, le cycle vocal local sous 3 s, la pensée avant
la parole, la vision avec suivi et mémoire, deux gestes sur quatre imités,
la fusion verdictée, la loi 9 à 100 %, l'identité S40 intacte, les huit tests
T43-R1..R8 sous budget.

**Ce qui n'est pas fait :** la démonstration n'est **pas** une capture des
articulations du commanditaire. Les quatre trajectoires sont scriptées ; les
étiquettes et la page le disent maintenant « trajectoire de référence
scriptée ». La cible 2/4 porte sur l'imitation de ces références, pas sur un
geste humain improvisé. C'est la limite principale de S43, publiée et non
maquillée.

---

## 1. La salle et l'avatar

| Élément | Mesure |
|---|---|
| Dimensions | 6 × 6 × 2,8 m (`ROOM_HALF=3.0`, `ROOM_HEIGHT=2.8`) |
| Caméra de tête | 48×48, champ ±35°, rendue par un seul thread propriétaire du contexte GL |
| Avatar | corps mocap sombre, 10 articulations, **clavier/WASD** ; la souris tourne seulement la caméra, jamais l'avatar |
| Occupation | salle vide **0,0000** ; avatar présent **0,0594** ; avatar mobile **0,0629** |
| Non-collision | corps mocap : Numenia peut traverser l'avatar. **Limite publiée** |

Trois bugs réels corrigés : le suivi du regard lisait `.xpos` sur un tableau
quand l'avatar sortait du champ ; `move_avatar` renvoyait la position de la
frame précédente (`mj_forward` après `set_avatar`) ; et `demo.py` recréait un
monde `defer_vision` après une chute sans rendre de frame.

`/robot` : 45 échantillons autour de deux remises à zéro, **aucun 0 pixel**.
Après reset, `ensure_vision()` puis `render_vision()` remplissent la frame
avant le premier snapshot ; la moyenne de la caméra est **56–72** sur 2 304
pixels. Le classifieur reste biaisé sur une scène statique (souvent `moving`,
0,68–1,0 selon les frames) : la caméra n'est plus noire, le classifieur n'est
pas parfait.

---

## 2. Le cycle vocal complet

Outils locaux, open source, documentés **hors matière et hors loi 9** :

| Organe | Outil | Poids sur disque | Appels réseau |
|---|---|---|---|
| Oreille | Vosk 0.3.45, `vosk-model-small-fr-0.22` | 68 483 807 o | 0 |
| Voix | Piper, `fr_FR-siwis-medium` (S31) | 63 221 984 o | 0 |

Chemin : micro → PCM 16 kHz → Vosk → texte → cerveau S40 → trois pas de pensée
→ réponse → Piper → WAV → son. Aucun prompt système, aucun poids d'IA dans la
matière.

| Graine | Question | Entendu | Sim. | STT | Pensée | Réponse | Voix | Overhead | **Total** | WAV |
|---|---|---|---|---|---|---|---|---|---|---|
| 43560 | Qui es-tu ? | `qui es-tu` | 1,000 | 1 094 ms | 1,50 ms | 324,8 ms | 62 ms | 681,3 ms | **2 162,8 ms** | 56 876 o |
| 43561 | Tu me vois ? | `tu me vois` | 1,000 | 1 490 ms | 1,35 ms | 0,01 ms | 256 ms | 675,6 ms | **2 422,6 ms** | 277 036 o |
| 43562 | Tu te souviens de moi ? | `tu te souviens de moi` | 1,000 | 1 598 ms | 2,17 ms | 0,01 ms | 567 ms | 704,4 ms | **2 871,3 ms** | 654 380 o |

Cible 3 000 ms : **3/3 sous la cible**, la plus lente à 129 ms du seuil. La
suite live sur le code final mesure **2 550,0 ms** (overhead 692,3 ms). Le
cycle HTTP indépendant (Piper → `/salle/hear`) mesurait 2 526 ms. La
reconnaissance est testée sur de la parole **synthétisée par Piper**, pas sur
un micro humain : limite publiée. Les trois essais sont non-intrusifs.

---

## 3. La pensée avant la parole

Trois pas journalisés **avant** la réponse : `reformuler` → `rappeler` →
`choisir`, puis la route. `/brainmap` les affiche en direct.

| Question | Avec pensée | Sans pensée | Changée |
|---|---|---|---|
| Tu me vois ? | route `perception` : « Oui, je te vois. Tu es droit devant moi, à 1,96 m… » | route `langue` : « Je suis Numenia. » | **oui** |
| Tu te souviens de moi ? | route `memoire` : « Oui. je t'ai vu 1 fois ; la dernière fois, session S43-20261207-192341… » | route `langue` : « Je suis Numenia. » | **oui** |

Le journal contient les trois pas et la réponse ; la pensée précède la parole.

---

## 4. La vision du commanditaire

10 essais par classe, 5 échantillons (12 pour le mouvement), graines
43500–43529. Juge : occupation ≥ 0,010 ; mouvement > **2,5** ; majorité.

| Classe | Essais justes | Occupation | Mouvement |
|---|---|---|---|
| Salle vide | **10/10** | 0,0000 | 0,18 |
| Avatar présent | **10/10** | 0,0594 | 1,22 |
| Avatar mobile | **10/10** | 0,0629 | **4,84** |

La classe mobile utilise le **même chemin que la page** (`/salle/avatar/move`,
translation pure, sans articulations explicites). Le cycle de marche du corps
rend le déplacement visible ; aucun joint n'est fourni par le test. Le seuil
2,5 est **lu dans `juges.json`** ; `session.py` échoue au démarrage si le
fichier manque ou est malformé, sans retomber sur une constante dupliquée.

**Suivi réel, avec déplacement mesuré avant/après** : l'avatar passe d'un côté
à l'autre ; la caméra part d'un angle décalé et revient dans le rayon 0,25 rad.

| Départ → arrivée | Avant | Après | Verdict |
|---|---|---|---|
| +1,3 → −1,3 | **+1,187** | **+0,167** | corrigé |
| −1,3 → +1,3 | **−1,208** | **−0,191** | corrigé |
| +1,3 → −0,9 | **+1,010** | **+0,119** | corrigé |

**Mémoire** : une entrée de présence n'est écrite que si le commanditaire a
**bougé** l'avatar (`user_presented`) ; un démarrage du serveur n'écrit plus
« vu le commanditaire ». Le banc utilise une mémoire temporaire
(`benches/memoire_bench_s43.jsonl`) ; le démarrage du serveur final laisse la
mémoire de production à **0 présence**. La vérification finale a déplacé
l'avatar une fois et écrit **1 présence** « vu le commanditaire, session
S43-20261207-192341 ». La mémoire de production contient **1 présence et
8 gestes**, digest `f2af0ab3…`, rechargement strict identique. Les 8 gestes
portent la session du banc `S43-20261207-192146`. Le rappel réel :
« je t'ai vu 1 fois ; la dernière fois, session S43-20261207-192341 ; j'ai
appris lever_bras, pousser, s_accroupir, saluer. »

---

## 5. L'imitation de gestes

Protocole : une trajectoire de référence de **1,4 s** est jouée par l'avatar,
la caméra en enregistre des trames, la trajectoire est rééchantillonnée en
24 keyframes, puis Numenia la rejoue sur son corps réel. La carte 20×10 vient
du **jacobien diagonal mesuré** (10 pas, graine 43000) ; **3 gains** hors
[0,20 ; 1,0] ont été remplacés par 0,55 : joints **7, 14, 19**, publiés dans
`/salle/state.gestures.jacobian` (`fallback: [7,14,19]`). Pas de réseau
entraîné par gradient.

Juge posé avant : similarité ≥ 0,75, amplitude 0,60–1,45, corrélation ≥ 0,70,
ordre, **et pas de chute**. Les quatre seuils sont lus dans `juges.json` ;
`gestes.py` échoue au démarrage si le fichier manque ; T43-R5 vérifie
l'égalité. La démonstration **restaure l'avatar** du commanditaire après coup
(plus de téléportation).

| Geste | Similarité | Amplitude | Corrélation | Ordre | Chute | Verdict |
|---|---|---|---|---|---|---|
| lever le bras | **0,818** | 1,107 | 0,820 | oui | non | **réussi** |
| saluer | **0,761** | 0,735 | 0,746 | oui | non | **réussi** |
| pousser | 0,373 | 0,431 | 0,754 | **non** | non | **échec publié** |
| s'accroupir | 0,715 | 1,396 | 0,964 | oui | **oui** | **échec publié** |

**2 gestes sur 4** — cible 2–3 atteinte pour l'imitation des trajectoires de
référence. Les échecs sont réels : pousser à deux bras bloque un bras contre
le torse (anatomie S42) ; s'accroupir chute malgré une bonne similarité.

**Ce n'est pas une démonstration du commanditaire.** La page le dit : les
quatre trajectoires sont **scriptées**, pas une capture articulaire. Les
étiquettes loi 9 ont été corrigées en conséquence :
« geste saluer, appris par trajectoire de référence scriptée, session
S43-20261207-192146 ». Le code `lever_bras` vaut **3 avant fusion**, **7 après**
la fusion acceptée. Le pipeline observer → enregistrer → imiter → juger est
réel ; l'entrée du geste est une référence, pas la main du commanditaire.

---

## 6. Fusion verdictée et loi 9

Base : hash `e9d21edcb316c9eb45c215c942d4085cca110a7716518f2fa403d7fb39a71db7`.
Fusion sur `lever_bras` :

| Étape | Résultat |
|---|---|
| verdict absent | **refusée** |
| base modifiée pendant la fusion | **refusée**, modification détectée |
| régression volontaire (poids × 0,20) | similarité **0,4207**, Δ **−0,3976** → **refusée** |
| fusion acceptée | **0,8183 → 0,819**, hash `e9d21…` → **`d84a45e22435fae31778f79c6a7304cdddfe097aee2b1db774ca098fd8f907f0`** |

La suite rejoue la porte de régression en direct : 0,4224, Δ −0,3966,
**refusée**. Une fusion acceptée n'est pas un blanc-seing.

**Loi 9** : **1 865 paramètres**, **0 non étiqueté**, aucun code inconnu.
Répartition : 21 (naissance + 20 gains du jacobien) + 4 × 461. Le rechargement
strict restaure paramètres, origines et codes ; le hash du fichier et le hash
recalculé coïncident.

Outils : Piper 63 221 984 o, Vosk 68 483 807 o, `dans_la_matiere: false`,
`appels: 0`, loi 9 « hors matière : outil documenté, aucun paramètre de
Numenia ». Aucun poids d'outil n'entre dans la branche, le texte ou la mémoire.

---

## 7. Non-intrusion et planchers

Session d'observation pure : hash du modèle avant = après =
**`c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b`**.

| Moment | Restitution | Holdout | Hash S40 |
|---|---|---|---|
| avant le banc | **8/8** | **6/8** | `c90959d1a47384d8…` |
| après le banc | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-salle | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-voix | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-pensee | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-vision | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-gestes | **8/8** | **6/8** | `c90959d1a47384d8…` |
| S43-pages | **8/8** | **6/8** | `c90959d1a47384d8…` |

Les entrées par étape sont écrites à la clôture, pas tenues comme journal
historique. Le holdout scellé est évalué par le plancher, jamais inspecté à la
main. Restitution exact 2, F1 0,8302 ; holdout exact 1, F1 0,64.

---

## 8. Tests T43-R1..R8

Banc `benches/s43_bench.json`, session **S43-20261207-192146**, 95,6 s
(budget 900 s). Suite `tests/suite_s43.py --write`, serveur live pour les
mesures directes ; les sessions vivantes utilisent une copie temporaire de la
branche, une mémoire et un journal temporaires. La mémoire du banc est aussi
temporaire ; elle ne touche pas la mémoire de production.

| Test | Verdict | Mesure | Durée / budget |
|---|---|---|---|
| T43-R1 | **OK** | planchers 8/8 et 6/8, hash S40 exact | 4,648 / 180 s |
| T43-R2 | **OK** | 3 cycles, transcription 1,0, WAV, non-intrusion ; direct 2 550,0 ms | 6,422 / 120 s |
| T43-R3 | **OK** | 3 pas, journalisés, 2 cas changent la réponse ; direct changé | 4,437 / 90 s |
| T43-R4 | **OK** | 10/10 vide, 10/10 présent, 10/10 mobile à 2,5 ; suivi 3/3 ; direct 1,177 → 0,178 | 11,108 / 120 s |
| T43-R5 | **OK** | 4 gestes, 2 réussis, 2 échecs, seuils = juge | 0,001 / 60 s |
| T43-R6 | **OK** | rechargement strict, 1 présence + 8 gestes, digest `f2af0ab3…` | 0,013 / 60 s |
| T43-R7 | **OK** | 3 refus, 1 fusion acceptée, régression refusée en direct | 2,897 / 120 s |
| T43-R8 | **OK** | 1 865 paramètres, 0 non étiqueté, outils hors matière | 0,008 / 60 s |

**8/8 verts, tous sous budget.** R5 est vert parce que la cible 2–3 est
atteinte et que les échecs sont publiés. R2 passe à 2 550 ms en direct, sous
3 000 ms.

---

## 9. Les pages et le serveur

| Page | Octets | Contenu vérifié |
|---|---|---|
| `/salle` | 23 903 | salle blanche, avatar, micro, pensée, latences, 4 gestes, mémoire, planchers, note « trajectoires scriptées » |
| `/brainmap` | 10 200 | écoute → pensée → décision → parole → corps ; trois pas affichés |
| `/robot` | 13 822 | 2 304 pixels, aucun 0 autour des resets, moyenne 56–72 |
| `/health` | — | identité 8/8, holdout 6/8, hash S40, S43 `d84a45…`, 1 865 paramètres, loi 9 vraie, Piper/Vosk présents (918,6 / 741,5 ms) |

Serveur sur **127.0.0.1:8768**, pas 0.0.0.0. Aucun message d'erreur dans le
journal. Le champ texte ne perd plus ses espaces et les lettres ne déplacent
plus l'avatar. La page affiche **1 présence et 8 gestes** ; la présence est
celle de la vérification finale (`S43-20261207-192341`), les gestes sont ceux
du banc (`S43-20261207-192146`).

---

## 10. Corrections d'audit et limites

**Corrigé après l'audit 3 :**

1. **Mémoire non polluée** : le banc écrit dans `benches/memoire_bench_s43.jsonl` ;
   la mémoire de production est resynchronisée sur les gestes du banc, puis une
   seule présence de vérification est ajoutée. Un démarrage de serveur n'écrit
   plus de présence (`user_presented` exige un déplacement).
2. **Démonstration honnête** : la page et les étiquettes loi 9 disent
   « trajectoire de référence scriptée » ; plus de « démonstration du
   commanditaire ». L'avatar est restauré après la démonstration.
3. **`/robot` après reset** : `render_vision()` remplit la première frame ;
   45 échantillons, aucun 0 pixel. Le biais du classifieur sur scène statique
   est publié (0,68–1,0 `moving`).
4. **Suivi réel** : mesure avant/après un déplacement d'un côté à l'autre ;
   3/3 corrections (1,18 → 0,17 rad, etc.).
5. **Juges fail-closed** : `juges.json` est chargé au démarrage ; fichier
   absent ou malformé = erreur, pas de constante de secours. `successes_target`
   est chargé aussi.
6. **Jacobien publié** : `fallback: [7,14,19]`, `fallback_count: 3`, graine,
   pas et sonde sont dans `/salle/state.gestures.jacobian`.
7. **Verrou de branche** : `learn()` et la sauvegarde sont sous `branch_lock` ;
   `state()` lit sous le même verrou.
8. **`_previous_frame` remis à zéro** après une chute, pour ne pas fabriquer
   un faux mouvement sur la frame du nouveau monde.
9. **Code mort** : `session_digest` et `lastCycle` retirés.
10. **Souris** : la page et le verdict disent qu'elle tourne la caméra, pas
    l'avatar.

**Limites qui restent :**

1. **Démonstration scriptée** : aucune capture articulaire directe du
   commanditaire. Les 2/4 sont l'imitation de trajectoires de référence.
2. **Pousser échoue** (0,373) : anatomie S42.
3. **S'accroupir chute** (0,715).
4. **Avatar non collisionnant** : corps mocap.
5. **Vision à seuil** : mouvement > 2,5, occupation ≥ 0,010 ; majorité
   d'échantillons ; le classifieur `/robot` reste biaisé sur scène statique.
6. **Voix synthétique** : Piper → Vosk ; pas de micro humain.
7. **Carte locale linéaire** : jacobien diagonal, gains bornés.
8. **Latence** : 2,16–2,87 s, dominée par Vosk ; la plus lente à 129 ms de la
   cible.
9. **Poids des outils** : 125,6 Mio sur disque, hors matière, 0 appel réseau.
10. **Mémoire finale** : une seule présence de vérification, pas une visite
    humaine longue ; les gestes viennent du banc.
11. **Planchers par étape** : étiquetés à la clôture, pas journal historique.
12. **R5** : lit le banc (preuve réelle) mais n'exécute pas un geste en direct
    dans le test ; le banc et les routes ont été exercés.

---

## 11. Verdict

La salle blanche est **ouverte et vivante** : monde clos, avatar contrôlable,
cycle vocal local complet sous 3 s, pensée visible avant la parole, vision avec
suivi mesuré et mémoire propre, deux gestes sur quatre imités, fusion
verdictée, loi 9 à 100 %, identité S40 intacte (8/8, holdout 6/8, hash
`c90959d1…`).

**S43 est verte sur T43-R1..R8**, avec une limite de spec majeure : les gestes
sont appris sur des **trajectoires de référence scriptées**, pas sur une
capture du corps du commanditaire. La cible 2–3 est atteinte pour cette
définition, et les échecs sont publiés.

Annonce : **« la salle blanche est ouverte — entre et parle-lui. »**

---

### Preuves

- `juges.json` — seuils posés avant mesure, source unique fail-closed.
- `benches/s43_bench.json` — 30 essais, suivi, 3 voix, 4 gestes, fusion,
  mémoire temporaire, loi 9, observation.
- `benches/memoire_bench_s43.jsonl` — mémoire du banc, 1 présence + 8 gestes.
- `tests/suite_s43.py`, `tests/t43_r*.json`, `tests/suite.json` — 8 tests,
  durées et budgets.
- `gestes/branch_s43.pt` — hash `d84a45…`, 1 865 paramètres.
- `gestes/demo_*.json`, `gestes/imitation_*.json` — trajectoires et mesures.
- `memoire.jsonl` — 1 présence finale + 8 gestes, digest `f2af0ab3…`.
- `benches/memoire_avant_nettoyage.jsonl` — mémoire avant retrait des
  présences de banc/démarrage, conservée pour l'audit.
- `../s41/floors.jsonl` — planchers et étiquettes de clôture.

---

### Addendum S45 (10 décembre 2026)

La ligne `/salle` ci-dessus est corrigée : la page mesurait **23 903 octets** à la
clôture S43, pas 24 109. Le fichier `salle.html` S44 fait 31 018 octets ; les deux
chiffres portent sur deux états différents du fichier et ne se comparent pas.

La phrase « 2 gestes sur 4 » ne tient plus sur le corps S44 : la remesure S45 sur
le même juge donne **1/4** (s'accroupir stabilisé), lever 0,685 et saluer 0,655
sous le seuil 0,75. Le détail et les causes sont dans `data/lab/s45/verdicts.md`.
