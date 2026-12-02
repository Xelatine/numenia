# S31 — VOIX ET CORPS

Le commanditaire a demandé un système vocal et un corps pour l'IA. S31 livre les deux
comme des **organes** : la voix au même rang que la table et la tête, le corps dans le
front du canal. Aucun appel : la voix est locale (Piper), le corps est un modèle VRM
fourni, et tout le reste est du calcul et du dessin.

Les juges ont été écrits et publiés **avant** le premier son (`data/lab/s31/juges.json`,
`scripts/lab/s31_juges.py`), et les deux phases S31 ont été ouvertes à la barrière avec
un budget de **0 appel** avant toute mesure (`s31_voix`, `s31_corps`).

---

## 0. Ce qui existe maintenant

| organe | quoi | coût | étiquette |
|---|---|---|---|
| table | 1 418 triplets S27 + 16 400 faits S28 | 0 appel | TRIPLET |
| règles | fiche, calcul, chaîne, texte (S30) | 0 appel | REGLE |
| tête | soustraction dans les poids (S30) | 0 appel | TETE |
| **voix** | **Piper fr_FR-siwis-medium (onnxruntime, CPU)** | **0 appel** | **VOIX** |
| **corps** | **VRM du commanditaire + couches SVG de repli** | **0 appel** | — |

Le canal est le même : `scripts/lab/s29_flux.py`, servi sur `http://127.0.0.1:8768`.
La voix et le corps n'ont pas leur propre serveur : ils sont branchés sur le flux
d'événements qui porte déjà le texte.

---

## 1. V1 — LA VOIX, ORGANE LOCAL

### 1.1 Installation

```
piper-tts 1.8.0 (onnxruntime CPU) dans .venv
data/lab/s31/voix/fr_FR-siwis-medium.onnx        63 221 984 octets
data/lab/s31/voix/fr_FR-siwis-medium.onnx.json        6 369 octets
```

Rien n'est envoyé nulle part : `PiperVoice.synthesize()` rend du PCM 22 050 Hz mono dans
le processus. Le WAV est emballé à la main (`wave` sur `BytesIO`) et voyage en base64
dans l'événement SSE ; aucun fichier audio n'est écrit sur le disque.

Mesures de l'organe seul (`python scripts/lab/s31_voix.py --dire "…"`) :

- chargement du modèle : **692 ms** ;
- **première** synthèse : **2 528 ms** (initialisation du graphe onnx) — payée au
  démarrage du canal, pas sur la question du commanditaire ;
- synthèses suivantes : **43 à 292 ms** selon la longueur ;
- facteur temps réel : **~21×** (le son dure 21 fois plus longtemps que sa synthèse).

### 1.2 Découpage et file

`decouper()` coupe aux ponctuations fortes, et **le premier segment est court (≤ 46
caractères)** : c'est lui qui fixe la latence du premier son. Les suivants montent à
150 caractères : ils remplissent la file pendant que le premier joue.

`VoixEnDirect` pousse le texte dans une file, un fil producteur synthétise **en série**
(l'ordre des segments est l'ordre des mots), et le générateur du flux rend chaque segment
dès qu'il est prêt. Conséquence mesurée : chaque segment arrive **1,3 s avant** la fin du
précédent — la file ne peut pas manquer, et il n'y a aucun silence entre les segments.

### 1.3 Latence mesurée (juge V5, 20 questions)

Mesurée sur le canal réel (HTTP/SSE), pas en processus : écart entre l'arrivée de
l'événement `local` (premier caractère) et l'arrivée du premier événement `voix`.

| | ms |
|---|---|
| minimum | 78,5 |
| médiane | 131,8 |
| **maximum** | **354,6** |
| seuil | 600 |

**Tenu.** Les 20 questions sont des questions du monde qui répondent par une vraie
phrase (les refus « je ne sais pas » ont été écartés : mesurer une latence sur 14
caractères ne dit rien).

---

## 2. V2 — LE CORPS

### 2.1 Le modèle

Le commanditaire a fourni **`G:\avatarnyra`** (moteur d'avatar VRM, 21 Mo de modèle).
Le corps du canal est donc son avatar, et non un PNGTuber : aucun `.model3.json` libre
n'existe sur la machine, mais un VRM est plus riche qu'un PNGTuber et se pilote par
expressions.

- modèle copié en `data/lab/s31/corps/avatar.vrm`, servi par le canal sur `/corps/avatar.vrm` ;
- rendu `three@0.170` + `@pixiv/three-vrm@3.4.2` (importmap CDN), WebGL2 ;
- expressions disponibles : `aa, ih, ou, ee, oh, blink, blinkLeft, blinkRight,
  neutral, happy, angry, sad, relaxed, Surprised` ;
- pose de repos appliquée au chargement (les bras descendent : le modèle arrive en T-pose) ;
- **repli** : si le CDN ou le WebGL manque, le corps SVG en couches (lueur, visage,
  cheveux, yeux, paupières, bouche, liseré) reste affiché. Le corps ne casse jamais le canal.

### 2.2 La bouche (paramètre prioritaire)

La bouche est l'expression VRM `aa` (plus `ih` à 0,3×), pilotée **à 60 Hz** par le RMS de
l'`AnalyserNode` branché sur le gain de sortie — c'est le son réellement joué, pas une
animation parallèle. Attaque 0,6 / relâchement 0,25 par frame.

⛔ **La bouche s'arrête au dernier mot** : dès que la dernière source est terminée,
`parle = false`, la valeur cible tombe à 0 et la valeur appliquée revient à 0,10
(lèvre fermée). Vérifié dans le navigateur : pendant le son la bouche est ouverte
(capture 01), au silence elle est fermée et le texte sous le corps dit
« silence · bouche fermée » (capture 02).

### 2.3 Clignement et balancement

- clignement : toutes les **2 à 6 s** (2000 + random×4000 ms), 95 ms, expression `blink` ;
  observé sur les captures (yeux fermés à un instant, ouverts à l'autre) ;
- balancement : `hips` (0,012 rad), `upperChest` (0,02), `neck` (0,07 rad de rotation) ;
  la tête accompagne la bouche (−0,03 rad pendant le son).

---

## 3. V3 — L'ORIGINE VIVANTE

La couleur du **liseré** (bordure + halo du cadre) suit l'origine qui parle :
REGLE `#58a6ff`, TRIPLET `#3fb950`, TETE `#bc8cff`, RELAIS `#d29922`, REFUS `#8b949e`.

Le **badge texte reste** : sous le corps (`TRIPLET parle · 2/2 · TRIPLET`) et dans la
carte (étiquette d'origine + `VOIX · organe local · 0 appel`). Les deux preuves
coexistent, la loi 9 devient visible dans le corps.

Changement observé entre deux réponses : vert TRIPLET → violet TETE → bleu REGLE
(captures 01/02 et mesure V3).

---

## 4. V4 — LE RECUL VOCAL

Chaque réponse prend une **génération** (`ServiceVoix.nouvelle()`). Une réponse neuve, ou
un recul visible du devinage (`/api/ecoute` → `reculs_visibles`), appelle
`ServiceVoix.couper()` : la génération saute.

- côté serveur : le producteur s'arrête, un segment d'une génération morte n'est ni
  synthétisé ni envoyé ;
- côté front : `couperVoix()` arrête **toutes** les sources planifiées, vide la file,
  remet la bouche à 0.

Test dans le navigateur : 4 segments en lecture (bouche 0,367, 4 sources, liseré RELAIS),
puis coupe → **0 source, bouche 0,0**, transform de la bouche `matrix(1,0,0,0.1,0,0)`,
état « silence · bouche fermée ». Le texte corrigé repart d'une synthèse neuve : la voix
et le texte ne divergent jamais.

---

## 5. V5 — LES JUGES

| juge | seuil | mesure | verdict |
|---|---|---|---|
| latence du premier son | < 600 ms, 20 questions | max **354,6 ms** (médiane 131,8) | tenu |
| file audio (silence entre segments) | < 500 ms | marge min **+1 307 ms** | tenu |
| synchro bouche/son, 10 phrases | ≤ 100 ms | **1 frame = 16,7 ms**, corrélation 0,89 | tenu |
| blanc au milieu d'une réponse | < 1 000 ms | max **354,5 ms** | tenu |
| coût voix + corps | 0 appel | **0 appel** (compteur global 0 → 0) | tenu |
| planchers S30 | identité 1 418/1 418, B3 ≥ 0,95 | 1 418/1 418, écart 0, ratio min 1,00 | intacts |

La synchro n'est pas une opinion : la trace ~60 Hz de `[rms, bouche]` a été prise dans le
navigateur sur 10 phrases (`data/lab/s31/synchro.json`), corrélation croisée sur les
décalages −3…+12 frames ; le maximum est à **+1 frame** (16,7 ms), le son sort vraiment
(rms max 0,597, bouche max 1,0).

---

## 6. V6 — LE TEST DU COMMANDITAIRE

Le canal tourne en `--temoin-seul` (aucun professeur : 0 appel possible). Trois captures
dans `livraisons/s31/` :

1. `01-bouche-ouverte.png` — TETE violet, bouche ouverte sur le son ;
2. `02-silence-bouche-fermee.png` — REGLE bleu, bouche fermée, « silence » ;
3. `03-canal-voix-et-texte.png` — le canal entier : réponse **en texte** qui s'écrit,
   **en voix** (avatar qui parle), étiquette TRIPLET verte, `VOIX · organe local ·
   0 appel`, `gelé · local`, `0 appel`.

Un quatrième constat, fait à la main dans le navigateur : une question tapée à la main
(« tu pense a quoi ») rend le refus local, sans voix et sans appel — le canal ne parle
pas sur un texte qu'il n'a pas.

---

## 7. CE QUI EST FAIBLE, ET QUI EST DIT

- **la voix lit le texte tel qu'il est**, y compris quand l'archive rend une liste
  numérotée ou du code Python (« def unique(liste): … ») : Piper le prononce. Un
  nettoyage de ce qui est prononçable serait un chantier S32, pas une correction cachée ;
- **le CDN** : three.js et three-vrm viennent de jsdelivr. Hors ligne, le corps VRM ne
  charge pas et le SVG de repli prend la place — le canal, lui, continue ;
- **le premier chargement** du VRM (21 Mo) prend ~1 s ; le modèle est ensuite en mémoire ;
- **la latence mesurée est celle du canal local** (127.0.0.1). Elle ne dit rien d'un
  réseau, et il n'y a pas de réseau : la voix est un organe local ;
- **9 des 20 questions** ont une réponse dont la première phrase dépasse 46 caractères :
  le premier segment est alors coupé à un mot, ce qui peut aplatir l'intonation du début.
  Le juge porte sur la latence, pas sur la prosodie ;
- **la synchro** est mesurée entre le son et la valeur de bouche appliquée dans la même
  image ; c'est le décalage visuel réel, mais il ne mesure pas le rendu de l'écran
  (composition du navigateur).

---

## 8. INTERDICTIONS — VÉRIFIÉES

- barrière avant tout appel : deux phases S31 publiées à **0 appel** avant mesure ;
- génome `ffa53e100c1d4f642a0290517d99f856` inchangé ;
- `mycelia/brain.py` non touché (`git diff` vide) ;
- zéro `strict=False` ;
- témoin : le canal tourne en `--temoin-seul` ;
- 1 thread + graines : rien n'a été entraîné en S31 ;
- étanchéité : les juges mesurent le canal réel, les questions viennent de l'archive et
  les phrases de synchro sont écrites pour la mesure.

---

## 9. LOI CANDIDATE

> **La voix et le corps sont des organes : ils obéissent à la même loi que les mots —
> toujours dire qui parle, jamais parler sur un texte effacé.**

Ce que S31 a appris en la tenant :

1. un organe qui parle doit pouvoir être **coupé** : la génération n'est pas un détail
   technique, c'est la condition pour que le son ne mente jamais sur le texte ;
2. le premier segment est **court** et le reste long : la latence se paie une fois, le
   débit se gagne partout ;
3. une bouche doit suivre le **son**, pas une horloge : 16,7 ms de retard, c'est le son
   qui commande ;
4. un corps sans repli est une panne qui attend : le SVG reste dessous, le canal ne
   tombe pas parce qu'un CDN a hoqueté.
