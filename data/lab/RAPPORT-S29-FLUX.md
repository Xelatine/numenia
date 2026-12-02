# S29-FLUX — penser dès le premier mot, parler caractère par caractère

**Mission** : le commanditaire précise sa demande. Numenia doit commencer à
réfléchir **dès le premier mot**, et répondre **caractère par caractère** — elle
n'attend jamais d'avoir trouvé toute la réponse pour commencer à la dire.

Trois chantiers, un seul canal :

| chantier | ce qui change | où |
|---|---|---|
| F1 le moteur | la recherche incrémentale O(1) par mot (S29) devient l'écoute de la frappe | `Ecoute` |
| F2 le robinet | l'appel relais passe en `stream=True` ; le front écrit à 30-60 car/s | `Prof.flux`, SSE |
| F3 la réflexion précoce | 1 à 3 candidats dès le premier mot discriminant, écrits pendant la frappe ; recul visible quand la suite change d'avis | `Ecoute` + front |

Interdictions tenues : barrière avant tout appel, génome `ffa53e…` intact,
`mycelia/brain.py` non touché, zéro `strict=False`, témoin (`?temoin=1`),
1 thread + graines (température 0, seed 42, `num_thread` 1).

---

## 1. Les juges, posés avant le premier appel

`scripts/lab/s29_flux_juges.py` écrit `data/lab/s29/juges-flux.json` **avant**
la première mesure, et ouvre la phase `s29_flux` à la barrière :
**14 appels publiés, 0 consommé** au moment de la publication.

| juge | seuil |
|---|---|
| premier caractère, savoir local | **< 100 ms** |
| premier caractère, relais | **< 500 ms + temps du premier token** (les deux publiés) |
| blanc silencieux | aucun intervalle **> 1 000 ms** entre deux événements du canal |
| coût | **1 appel maximum** par question ; une réponse reculée n'est ni comptée ni archivée |
| planchers | 142/149 reformulations, 3 280/3 280 de type |
| identité | les 1 418 triplets, texte rendu **bit-exactement** |

Deux défauts sont nommés et chiffrés au dossier d'instrument (n°9 et n°10) avant
correction, et un troisième (n°11) a été trouvé par le test d'identité.

---

## 2. F2 — le robinet maître ouvert

`Prof.flux` (dans `scripts/lab/s25_barriere.py`) est le **même** appel que
`Prof.generer`, avec `stream=True` : ollama rend du NDJSON, chaque token est
transmis dès qu'il sort. Le compte reste **un appel**, écrit à la fin avec les
tokens réellement générés ; un flux interrompu est compté quand même (1 appel,
0 token) — un appel non compté serait un appel impossible.

Côté serveur (`s29_flux.py`) : SSE `text/event-stream`, un événement par token,
une ligne d'état toutes les 250 ms tant que le maître travaille, et
**l'archivage attend la fin** (`archiver_relais` après le dernier token) : le
scribe ne retarde pas le porte-voix.

Mesure du robinet (4 longueurs, 1 appel chacune, `M2`) :

| mots | 1er token | total | tokens | plus grand trou entre 2 tokens |
|---|---|---|---|---|
| 6 | 1 184,9 ms | 8 734,4 ms | 65 | 174,3 ms |
| 21 | 867,1 ms | 10 445,0 ms | 82 | 189,9 ms |
| 51 | 1 077,5 ms | 14 871,3 ms | 117 | 171,2 ms |
| 101 | 1 884,7 ms | 14 266,0 ms | 104 | 171,1 ms |

Le premier token appartient au maître : c'est du calcul, publié à côté, non
jugé. Ce que le canal ajoute, lui, est mesuré sur le front réel (sonde
HTTP/SSE, question de 34 mots) :

- premier token côté serveur : **898,3 ms**
- premier caractère côté client : **915,5 ms**
- **surcoût du canal : 17,2 ms** (juge < 500 ms) — tenu
- 168 événements pour un flux de 19,8 s

**Avant / après.** Sans flux, le premier caractère est le dernier :
**14 871 ms** (témoin, M2) ; avec le robinet, **915,5 ms**. Le premier caractère
arrive **16 fois plus tôt**, et le texte continue d'arriver ensuite.

---

## 3. F1 — la recherche incrémentale comme moteur

`RetrouveurRapide` (S29) garde ses listes inversées mot → triplets, son cache de
découpage et son cache de normalisation. `Ecoute` s'en sert comme d'un
accumulateur : un mot déjà vu ne coûte **rien**, un mot nouveau ajoute
`poids(mot)` à ses seuls triplets. Le classement lit les candidats, jamais la
phrase.

Deux précisions nécessaires, mesurées :

1. **le mot en cours est provisoire** : « orv » expanse huit pays, qui se
   disputent le score à égalité ; si ces huit poids restaient dans le score,
   « orvjorcel » ne trancherait jamais. L'expansion de préfixe est donc
   **recalculée à chaque frappe et jamais accumulée** — c'est ce qui rend le
   changement d'avis possible ;
2. **la table de l'écoute est le savoir à attribut** : 2 218 triplets (l'oracle
   S27 + les 800 faits S28). Les 10 000 additions n'y sont pas : un calcul ne se
   devine pas, il se compile (REGLE) à la fin de la phrase.

Mesure de la frappe (30 allers-retours HTTP réels, question locale) :
**médiane 1,92 ms, max 45,66 ms** (premier appel à froid), 4 reculs. En
processus sur 825 frappes : **médiane 0,13 ms, p95 0,25 ms, max 0,76 ms**.

---

## 4. F3 — la réflexion précoce et le changement d'avis

Dès le premier mot discriminant, `Ecoute` rend **1 à 3 triplets candidats** ; le
front écrit la réponse du premier à la cadence choisie (30-60 car/s, réglable).
Quand la suite change le premier candidat, le flux est **reculé** : le texte est
effacé, un badge l'annonce (« ↺ reculé ×n — les nouvelles candidates écrivent »),
et les nouvelles candidates écrivent. Le recul est compté et affiché.

Sur la phrase de 100 mots tapée caractère par caractère : **825 frappes,
144 reculs, 0 appel**. Cent quarante-quatre changements d'avis pendant une
phrase, c'est le prix honnête d'une écriture qui commence au premier mot : le
remplissage neutre ne porte aucun fait, et chaque mot nouveau déplace la
candidate. Le recul n'est pas un bug, c'est la réponse qui se corrige avant
d'être envoyée.

---

## 5. F4 — les juges, un par un

| juge | mesure | verdict |
|---|---|---|
| premier caractère local < 100 ms | 0,01 ms médiane, 0,15 ms max (40 questions) ; 2,9 ms au premier caractère du flux local | **tenu** |
| premier caractère relais < 500 ms + 1er token | surcoût du canal **17,2 ms** ; 1er token 898,3 ms (publié) | **tenu** |
| aucun blanc > 1 000 ms | plus grand trou du canal **493,1 ms** (168 événements) ; trous de texte ≤ 189,9 ms | **tenu** |
| 1 appel max / question | 0 appel pendant 825 frappes, **1** à l'envoi ; chaque flux de mesure a consommé exactement 1 | **tenu** |
| reculé ni compté ni archivé | 144 reculs, 0 appel, 0 archive | **tenu** |
| planchers 142/149 et 3 280/3 280 | 142/149, 3 280/3 280, **0** désaccord sur 500 questions | **tenu** |
| identité 1 418/1 418 | **1 417/1 418** | **échec à 1 près** |

### L'échec, nommé

`V0606` stocke « Le résultat de l'addition de 232 et 266 est **598**. » Or
232 + 266 = **498**, et le champ `meta.attendu` du triplet dit 498. La REGLE
compilée calcule 498 et passe avant l'archive : le texte rendu est 498.

Le flux n'y est pour rien, et c'est mesuré : **flux ↔ chemin non-flux =
1 418/1 418**. Aucun triplet n'est réécrit par le flux ; c'est l'**archive S27**
qui est fausse sur un item, et le test d'identité l'a trouvée (défaut n°11).
Le juge reste publié en échec à 1 près, avec sa cause — il n'est ni retiré ni
réécrit.

---

## 6. F5 — les trois captures

1. `mycelia/data/lab/s29/capture-1-frappe.png` — **pendant la frappe** : le
   champ contient « Quelle est la capitale de Orvjorcel » (sans point
   d'interrogation), et la zone de réflexion précoce a déjà écrit **Aldren**.
   Compteurs : 6 mots lus, **0 requête, 0 appel**.
2. `mycelia/data/lab/s29/capture-2-flux-maitre.png` — **le flux maître** : la
   carte RELAIS affiche « 1er token maître · 1 034 ms », « 1er caractère ·
   1 047 ms », et le texte est déjà sorti (« …Cela peut entraîner une confusi »)
   pendant que la génération continue. Au-dessus, la réflexion précoce montre un
   recul : « ↺ reculé ×1 ».
3. `mycelia/data/lab/s29/capture-3-gel.png` — **le gel final étiqueté** :
   « gelé · archivé », 1 appel, 1 gelé, texte complet.

Le mode `?tenir=1` (la frappe ne part qu'au bouton Forcer) sert uniquement à
photographier l'instant 1 ; en mode normal, la ponctuation ou 800 ms de silence
envoient la phrase, comme en S29.

---

## 7. Coût

**14 appels publiés** avant la première mesure, **11 consommés** :

| poste | appels |
|---|---|
| 2 charges JSON malformées (question passée en consigne) — comptées quand même | 2 |
| 1 chauffe du maître | 1 |
| 4 mesures de premier token (6/21/51/101 mots) | 4 |
| 1 flux relais de la sonde HTTP/SSE | 1 |
| 1 envoi accidentel d'une phrase inachevée (pause de 800 ms pendant une capture) | 1 |
| 1 flux de démonstration (capture 2 et 3) | 1 |

3 appels de marge restent publiés, non consommés.

---

## 8. Limites, dites

- **la réponse du maître est coupée à 160 tokens** (`num_predict`) : la capture 3
  s'arrête au milieu d'une phrase. C'est le plafond existant du chat, pas le flux.
- **une pause de 800 ms envoie** : pendant une capture, une phrase inachevée est
  partie et a coûté un appel (compté ci-dessus). La réflexion précoce rend cette
  pause productive, elle ne l'annule pas.
- **144 reculs sur 825 frappes** : le remplissage neutre déplace la candidate à
  chaque mot. Un texte qui nomme tôt une entité de la table recule beaucoup moins.
- le premier token du maître (0,9-1,9 s) n'est pas dans le juge : il appartient au
  maître, il est publié à côté.
- la mesure du front relais porte sur **une** question (168 événements) ; les
  quatre longueurs sont mesurées en processus.

---

## 9. Contrôles

- `py_compile` sur les quatre fichiers touchés : OK.
- `scripts/lab/test_chain.py` : **12/12**.
- `md5 data/genome.pt` = `ffa53e100c1d4f642a0290517d99f856`.
- `git diff mycelia/brain.py` : vide.
- `zéro strict=False` : aucun ajouté.

---

## 10. Loi candidate

> **Loi 25 — Penser dès le premier mot et parler caractère par caractère : la
> réponse qui sort lentement n'est pas une réponse qui arrive tard — elle arrive
> toujours en premier.**

---

## 11. Fichiers

- `scripts/lab/s29_flux.py` — `Ecoute` (incrémentale, préfixe provisoire),
  `Moteur` (local → table étendue → robinet), serveur SSE, front (cadence,
  états, reculs, témoin, `?tenir=1`).
- `scripts/lab/s29_flux_juges.py` — les juges et la phase, avant dépense.
- `scripts/lab/s29_flux_mesure.py` — M1 à M6 + `--fusion`, et M7 + `--devine`.
- `scripts/lab/s29_flux_http.py` — la sonde HTTP/SSE du front réel.
- `scripts/lab/s25_barriere.py` — `Prof.flux` (stream=True, compté une fois).
- `data/lab/s29/juges-flux.json`, `flux.json`, `flux-http.json`,
  `flux-server.log`.
- `data/lab/s28/defauts-instrument.json` — défauts 9, 10, 11.
- `mycelia/data/lab/s29/capture-{1-frappe,2-flux-maitre,3-gel}.png`.
- `data/lab/s29/devine.json` — M7, la devinette mesuree.

---

## 12. Correction du commanditaire — deviner, pas repondre

Le defaut, dit par le commanditaire : la zone precoce **repondait a ce qui etait
deja tape**. « Quelle est la capitale de Orvjorcel » affichait « Aldren » pendant
la frappe. Or ce qu'il faut deviner, c'est la phrase qui vient ; la reponse, elle,
n'arrive qu'a la fin.

### Ce qui a change

- `Devineur` (dans `s29_flux.py`) : deux lectures des 2 218 questions a attribut,
  publiees separement — la **memoire** (les questions qui commencent comme la
  votre, classees par plus court reste puis vraisemblance du tour de phrase) et
  les **mots** (bigrammes/trigrammes, faisceau de 3, mot de fin compris pour
  eviter les boucles). Il ne lit aucune reponse : les triplets ne lui donnent
  que des questions.
- `/api/ecoute` ne transporte plus aucune reponse : les candidates sortent par
  identite et score, `c.pop("reponse")` est explicite dans le handler.
- Le front : la zone dit « je devine ce que vous allez dire » et affiche le tape
  (gris) suivi de la suite devinee (italique), plus la question prevue et deux
  autres suites. Une note dit : « aucune reponse ici ».
- L'envoi n'est plus declenche par une pause de 800 ms : seuls la phrase
  terminee (`? ! .`) et Entree envoient. `?tenir=1` fait meme attendre le bouton
  Forcer. Tant que la phrase n'est pas finie, Numenia devine.
- Deux corrections de mesure : la fin de question est un mot du modele (sans
  elle le faisceau bouclait : « ... la langue de ... la langue de »), et
  `gc.collect()` au demarrage — la premiere frappe payait le ramassage des
  10 800 triplets charges (93,7 ms contre 1,2 ms ensuite).

### Le code couleur demande

| couleur | ce qu'elle dit | ou |
|---|---|---|
| **vert** `#2ea043` | la devinette : la suite de votre phrase, en italique | zone « je devine » |
| **orange** `#e3a008` | la **reponse a la devinette** : provisoire, elle change si la devinette change | sous la devinette |
| **blanc** `#e6edf3` | la **reponse officielle**, inchangee | la carte, apres la phrase finie |

L'orange ne repond pas a ce qui est deja tape : il repond a la question que la
devinette propose, et il disparait des que la phrase est finie (plus rien a
deviner) — la reponse officielle prend alors la place. Il ne s'affiche que si la
question devinee est un **triplet candidat** (deja passe par la classe d'attribut
et l'entite) : interroger la table au meilleur score rendait des listes de
reformulations (« 1. Quelle est la capitale d'Osmor ? 2. ... »), ce n'est pas une
reponse, c'est du bruit. Sur la phrase d'essai, l'orange apparait 8 fois sur 37
frappes (a partir de « Or »), et jamais a la fin.

### Mesure M7 (`--devine`, `data/lab/s29/devine.json`)

| | |
|---|---|
| frappes mesurees | 37 (la phrase entiere, caractere par caractere) |
| devinette, mediane | **1,20 ms** |
| devinette, max | **4,19 ms** (juge < 100 ms : tenu) |
| frappes avec une question prevue | 37/37 |
| appels au professeur | **0** |
| reponse dans la devinette | **aucune** |
| devinette + orange, mediane | **1,04 ms** |
| devinette + orange, max | **3,06 ms** |

La devinette se resserre toute seule : `Quelle est la capital` → « capitale
d'osmor » ; `...de Orv` → **orvjorcel** (et deux autres villes en alternatives) ;
phrase complete → la question exacte, plus rien a deviner. Hors memoire
(« Raconte-moi l'histoire de la ville de Brezane »), le faisceau propose
« brezane appelee durmor », avec « brezane appelee zanmor » en alternative.
La reponse n'existe qu'a la fin : `local()` rend `Aldren` (TRIPLET), 0 appel.

### Verifie dans le navigateur

Frappe « Quelle est la capitale de Orv » : zone precoce = « Quelle est la
capitale de *orvjorcel* », « question prevue : quelle est la capitale de
orvjorcel », alternatives « orvulmkel », « orvbarcel », **0 carte de reponse**.
L'orange s'affiche : « reponse a la devinette · provisoire : « Aldren » », en
`rgb(227, 160, 8)`. La devinette est en `rgb(46, 160, 67)`.

Puis la phrase finie et Forcer : l'orange s'efface (chaine vide), une carte
apparait, etiquettes `TRIPLET`, `route · copie-sens-etendu`, `local · 0 appel`,
`1er caractere · 2 ms` ; le texte sort caractere par caractere en blanc classique
(`rgb(230, 237, 243)`) et se termine « Aldren », `gele a 2 ms · 0 appel`.

Limite de methode : dans l'onglet d'automatisation (arriere-plan), Chromium
ralentit les minuteurs, donc la cadence d'ecriture y parait lente ; ce n'est pas
le canal — le serveur produit le premier caractere en 1-2 ms.

### Limite, dite

Le budget publie de la phase `s29_flux` est **epuise : 14/14**. `Prof.__init__`
apelle `exiger(phase)` : le serveur avec professeur ne demarrait plus, et aucun
appel supplementaire n'etait possible sans une phase nouvelle.

Sur demande, la phase **`s30_demo` a ete publiee avant tout appel**
(`scripts/lab/s30_demo_phase.py`, 12 appels, definition ecrite : « la
demonstration du canal avec le maitre, questions libres, tout archive »), et
`s29_flux.py` prend maintenant `--phase` pour tourner sous cette phase. Un appel
de controle a ete fait : le maitre repond, 1 appel consomme sur 12.

Sa reponse, elle, montre pourquoi le code couleur sert : « Un triplet dans
Numenia est un groupe de trois elements qui, places cote a cote, declenchent un
effet special. » C'est **faux** — le maitre ne sait pas ce qu'est Numenia — et
c'est exactement ce que le blanc doit rendre visible : la reponse officielle
n'est pas forcement la bonne, elle est celle de Numenia ou, a defaut, celle du
prof, et l'etiquette `RELAIS` dit laquelle.
