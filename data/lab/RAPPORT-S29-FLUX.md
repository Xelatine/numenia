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
- `scripts/lab/s29_flux_mesure.py` — M1 à M6 + `--fusion`.
- `scripts/lab/s29_flux_http.py` — la sonde HTTP/SSE du front réel.
- `scripts/lab/s25_barriere.py` — `Prof.flux` (stream=True, compté une fois).
- `data/lab/s29/juges-flux.json`, `flux.json`, `flux-http.json`,
  `flux-server.log`.
- `data/lab/s28/defauts-instrument.json` — défauts 9, 10, 11.
- `mycelia/data/lab/s29/capture-{1-frappe,2-flux-maitre,3-gel}.png`.
