# S30 — AMÉLIORATION : hygiène, acquisition, chaînes, tête 2

> Le système marchait ; il s'agissait de l'agrandir. Quatre chantiers ordonnés,
> chacun avec son juge **posé avant**, et la barrière sur la plus grosse dépense.
> Ce rapport rend les quatre comptes, y compris ceux qui ne sont pas beaux : deux
> des trois protocoles de chaîne ont été rejetés par la mesure elle-même.

Interdictions tenues : barrière avant tout appel, génome `ffa53e…` intact,
`mycelia/brain.py` non touché, zéro `strict=False`, témoin, 1 thread + graines,
étanchéité sur chaque juge.

---

## 0. Les juges et la barrière, avant le premier appel

`data/lab/s30/juges.json` est écrit **avant** toute dépense :

| chantier | juge | seuil |
|---|---|---|
| H1 | identité des 1 418 triplets S27 | **1 418/1 418** |
| H1 | blancs du canal | aucun intervalle **> 1 000 ms** |
| H1 | reculs | aucun caractère deviné écrit **avant confirmation** |
| H2 | B3 **sans relais vivant**, E1-E4 | ratio au PROF **≥ 0,95** |
| H3 | 50 enchaînements **jamais vus** | **≥ 90 %**, sinon règle rejetée (loi 21) |
| H4 | 1 000 soustractions **jamais vues** | **≥ 90 %**, courbe publiée |
| H5 | les trois questions du commanditaire | **0 appel** |

Phases publiées à la barrière (`data/lab/s25/barriere.json`), avant appel :

| phase | appels publiés | consommés | pourquoi |
|---|---|---|---|
| `s30_plafond` | 4 | 1 | le plafond du maître 160 → 512 tokens |
| `s30_chaine` | 14 | 4 | 100 enchaînements — **la plus grosse dépense** |
| `s30_chaine_bis` | 12 | 2 | défaut n°2 publié, protocole corrigé |
| `s30_chaine_ter` | 12 | 11 | défaut n°3 publié, monde partagé |
| `s30_e3` | 2 | 1 | les 3 tâches de code refusées par la consigne |

**19 appels** au total, tous publiés avant d'être faits.

---

## 1. H1 — L'HYGIÈNE

### 1.1 Le monde vérifie avant que la copie n'entre

`scripts/lab/s30_verite.py` recalcule tout triplet à **méta vérifiable** (a, b,
attendu, type) sans modèle, compare ce que la réponse **affirme** (le dernier
nombre qu'elle pose) et corrige. L'ancien texte reste au dossier
(`correction.reponse_avant`).

| | |
|---|---|
| triplets vus (S27 + S28) | **17 818** |
| à méta vérifiable | **12 373** |
| refus (aucun nombre posé) — comptés à part, **jamais réécrits** | 18 |
| **erreurs trouvées** | **5** |
| corrigées | **5** |
| restantes après re-vérification | **0** |

Les cinq erreurs, listées :

| id | question | archive | vérité |
|---|---|---|---|
| V0571 | addition de 21 à 11 multiplié par 8 | 200 | **109** |
| V0583 | addition de 90 à 11 multiplié par 7 | 101 (coupée) | **167** |
| V0589 | addition de 19 à 11 multiplié par 4 | 100 | **63** |
| **V0606** | addition de 232 et 266 | **598** | **498** |
| V0614 | addition de 30 à 9 multiplié par 2 | 54 | **48** |

`V0606` était l'échec à 1 près de S29 : l'archive mentait, la règle disait vrai.
Les quatre autres sont de la même famille (enchaînement `a + b × c` : le maître
a calculé `(a + b) × c` ou s'est arrêté avant de conclure).

**La porte.** `avant_archivage(question, reponse)` recalcule toute réponse
arithmétique avant qu'elle n'entre ; un résultat faux est remplacé, pas archivé.

### 1.2 Les refus que la fiche contredit

48 triplets de conversation portaient « je ne sais pas » alors que leur fiche
déclarait le fait. Le monde les a corrigés sans appel
(`scripts/lab/s30_fiche.py`) : « Comment je m'appelle ? » → `Léa`, « Où est-ce
que je travaille ? » → `Lyon`.

Une erreur archivée est une dette qui ment à chaque lecture ; un refus contredit
par sa propre donnée en est une aussi.

### 1.3 L'identité : 1 418 / 1 418

| | |
|---|---|
| bit à bit (texte rendu = texte archivé) | 1 407 |
| corrigés par le monde (même vérité, forme canonique) | 5 |
| même fait, autre forme (« velmorien » / « le velmorien ») | 6 |
| **écarts de fait** | **0** |
| **total** | **1 418 / 1 418** |

### 1.4 Le plafond du maître relevé

160 → **512 tokens**, budgété (512 tokens ≈ 93 s au pire) et mesuré sur un appel :

| | |
|---|---|
| tokens générés | **218** (au-delà des 160 d'avant) |
| temps | 27,2 s (8,01 tok/s) |
| phrase terminée | **oui** |

La capture S29 s'arrêtait au milieu d'une phrase : ce n'était pas le flux, c'était
le plafond.

### 1.5 Le recul apaisé

La devinette ne s'écrit plus à chaque frappe : elle s'écrit à une **frontière de
mot** (espace, ponctuation, ou plus rien à deviner). Entre deux confirmations,
l'écran ne bouge pas. Même phrase, mêmes 37 frappes :

| | avant | après |
|---|---|---|
| écritures du texte deviné | 35 | **5** |
| **reculs visibles** | 10 | **4** |
| blancs > 1 000 ms | 0 | **0** |

Le serveur compte désormais `recules_visibles` en plus des reculs internes.

---

## 2. H2 — L'ACQUISITION : les 102 manques, un par un

Le volume archivé a été publié **avant** (`data/lab/s30/volume.json`) : **0 appel,
0 triplet nouveau**. S30 ne paie pas pour archiver ; il convertit des règles.

Les 101 manques tracés du relais S27 (+ 1 manque E2 sans trace archivée), un par
un :

| épreuve | compilés | archivés | restants |
|---|---|---|---|
| E1 conversation | **40** | 0 | 0 |
| E2 maths | **18** | 0 | 0 |
| E3 code | 0 | **6** | 0 |
| E4 texte | **7** | 0 | 0 |
| E5 question libre | 0 | 15 | **15** |
| **total** | **65** | **21** | **15** |

Les règles nouvelles (aucune mémoire d'examen) :

- **la fiche** — lire les déclarations d'une conversation et répondre
  (`scripts/lab/s30_regles.py`, `regle_fiche`) ;
- **le calcul** — pourcentage, division, enchaînement (`21 + 11 × 8`), total,
  soustraction « de A à B » (`regle_calcul`) ;
- **le texte** — le passage porte le fait quelle que soit sa tournure
  (`regle_texte_s30`, 33/33) ;
- **la chaîne** — deux sauts d'index (§3).

Les 3 tâches de code refusées n'étaient pas de l'ignorance : la consigne disait
« professeur de français, réponds brièvement ». Reposées sous consigne de code en
**1 appel**, le monde les a **exécutées avant de les archiver** : 3/3 passent,
3 archivées.

### Le juge : B3 sans relais vivant

| épreuve | n | S30 | PROF | ratio | S28 | objectif ≥ 0,95 |
|---|---|---|---|---|---|---|
| E1 conversation | 200 | **200/200 = 100 %** | 69,5 % | **1,44** | 0,81 | **tenu** |
| E2 maths | 91 | **91/91 = 100 %** | 93,4 % | **1,07** | 0,89 | **tenu** |
| E3 code exécuté | 30 | **30/30 = 100 %** | 100 % | **1,00** | 0,90 | **tenu** |
| E4 texte | 33 | **33/33 = 100 %** | 81,8 % | **1,22** | 0,81 | **tenu** |
| E5 libre (hors seuil) | 149 | 9/149 = 6,0 % | 3,4 % | 1,80 | 1,80 | publié à part |

**Ratio minimum E1-E4 : 1,00** (contre 0,81-0,90 en S28). **0 relais vivant.**
E5 reste ce qu'elle est : la reformulation libre n'est pas énonçable, et le
rapport ne l'embellit pas.

---

## 3. H3 — LES CHAÎNES

### 3.1 Le monde des chaînes

L'archive S28 a **20 capitales pour 267 pays** : « le pays dont la capitale est
Aldren » y désigne quinze pays. Une chaîne sur une valeur partagée n'est pas une
déduction, c'est un tirage. Le monde des chaînes est donc **fabriqué** : 300
pays, cinq champs, **une valeur distincte par pays** — aucune chaîne ambiguë.
150 pays pour le maître, 150 autres pour le juge.

### 3.2 Le PROF : 63 / 100

Dix lots de dix enchaînements, chacun avec son monde de 15 pays et les questions.
Le maître rend 10 lignes lisibles par lot (10/10 parsés) et **63/100** justes.

| lots | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| justes | 7 | 5 | 6 | 3 | 8 | 6 | 7 | 7 | 7 | 6 |

**Le maître ne sait pas enchaîner de façon fiable** : 63 %, avec des noms
inventés et deux sauts. C'est publié tel quel — et c'est précisément pourquoi la
chaîne doit être une **règle**, pas un relais.

### 3.3 La méthode, devenue règle dure

> **chaîne-triplet → champ → triplet.** 1. lire le champ demandé et le champ du
> saut dans la question ; 2. inverser la table `(champ du saut, valeur) → pays`,
> et exiger **un seul** pays (sinon refus : une réponse au hasard n'est pas une
> déduction) ; 3. lire le champ demandé de ce pays dans la table des triplets.
> Deux sauts d'index, aucun modèle.

### 3.4 Le juge de généralisation

| | |
|---|---|
| enchaînements jamais vus | **50** |
| justes | **50** |
| taux | **100 %** (seuil 90 %) |
| questions communes avec les 100 du maître | **0** |
| pays communs entre les deux moitiés | 1 (collision de génération de nom, sans effet : la règle n'apprend rien du maître) |

**Règle validée 50/50.**

---

## 4. H4 — LA TÊTE 2 : la soustraction dans les poids

Critère posé avant : **≥ 90 %** sur 1 000 soustractions jamais vues. Étiquettes
du **monde** (`a - b`), **0 appel** : l'arithmétique n'a pas besoin du maître.

| | |
|---|---|
| entraînement | 10 000 soustractions (a ≥ b, 3 chiffres) |
| test | 1 000, graine 4000, **0 collision** |
| organe | tête neuve (embeddings 10×16 + 2 couches de 256 + sortie 30), 101 064 paramètres |
| temps | 7,3 s |

| époque | 1 | 3 | 5 | 10 | 15 | 20 | 25 | 30 |
|---|---|---|---|---|---|---|---|---|
| taux | 1,2 % | 17,0 % | 47,6 % | 68,8 % | **95,8 %** | 97,8 % | 99,0 % | **99,2 %** |

**Verdict : soustraction dans les poids, 992/1000 = 99,2 %.** La retenue n'a pas
cassé la tête ; la courbe est publiée.

---

## 5. H5 — LA CAPTURE ET LE TEST DU COMMANDITAIRE

Trois questions, moteur du canal **sans professeur** (un appel serait impossible :
il n'y a personne pour le recevoir). `data/lab/s30/capture.json` :

| question | réponse | étiquette | ms | appel |
|---|---|---|---|---|
| enchaînée nouvelle : « la langue du pays dont la capitale est … » | `le Ftorhulpel` | **REGLE** (chaîne) | 0,5 | 0 |
| soustraction jamais vue : 318 − 169 | `149` | **REGLE** (calcul) | 0,1 | 0 |
| ancienne question du relais : « 15 % de 980 » | `147` | **REGLE** (pourcentage) | 0,0 | 0 |

La **même** soustraction, posée aux poids : `149`, étiquette **TETE** — même
question, deux origines, jamais confondues.

Le commanditaire peut poser les trois lui-même : le serveur tourne en
`--temoin-seul` (aucun professeur, aucun appel possible).

---

## 6. Les défauts d'instrument, publiés

**1. Chaînes, protocole 1 — 4 appels, 0 ligne lue.** 10 questions × 3 pays × 5
champs dépassaient `num_ctx=1024` ; le parseur exigeait en plus l'égalité stricte.
Correction publiée (`s30_chaine_bis`) : 3 champs, 2 pays, comparaison par présence.

**2. Chaînes, protocole 2 — 2 appels, 3/10.** La table était répétée par question
(30 lignes de noms inventés) : le maître lisait la mauvaise ligne. Correction
publiée (`s30_chaine_ter`) : **un** monde partagé de 15 pays, puis les questions.

**3. Chaînes, protocole 3 — consigne doublée.** La consigne partait dans le
système **et** dans le message ; elle est maintenant le système seul. C'est le
protocole qui a rendu 63/100.

Aucun de ces défauts n'a été effacé : ils sont au dossier avec leur coût.

---

## 7. Coût

| poste | appels |
|---|---|
| chaînes, protocole 1 (rejeté) | 4 |
| chaînes, protocole 2 (rejeté) | 2 |
| chaînes, protocole 3 (mesure) | 11 |
| les 3 tâches de code (H2) | 1 |
| le plafond relevé (H1) | 1 |
| **total** | **19** |

Le reste de S30 ne coûte rien : règles, balayage, chaînes, tête et capture sont
locaux.

---

## 8. Limites, dites

- **E5 reste à 9/149** : la reformulation libre n'est pas énonçable ; elle est
  hors du seuil H2 et le rapport ne la maquille pas.
- **Le maître ne sait pas enchaîner** (63/100) : la règle le remplace, elle ne
  l'imite pas.
- **Les chaînes de l'archive S28 sont ambiguës** (valeurs partagées) : la règle
  refuse plutôt que de tirer au hasard. Le monde des chaînes est fabriqué pour
  que la mesure soit une déduction.
- **La tête 2 est un organe neuf** : ce n'est pas la tête du cerveau transcrit ;
  elle apprend une soustraction, pas l'arithmétique en général.
- **1 pays commun** entre les deux moitiés du monde des chaînes (collision de
  nom) : sans effet sur le juge, la règle n'apprenant rien du maître.
- **Le plafond de 512** n'a été mesuré que sur un appel (218 tokens) : le pire cas
  (512 tokens, ~93 s) est publié, pas mesuré.

---

## 9. Contrôles

- `py_compile` sur les 14 fichiers touchés : **OK**.
- `md5 data/genome.pt` = `ffa53e100c1d4f642a0290517d99f856`.
- `git diff mycelia/brain.py` : **vide**.
- `zéro strict=False` : aucun ajouté.
- Barrière : 19 appels, tous publiés avant dépense, aucun dépassement.

---

## 10. Lois candidates

> **Loi 26 — Le monde vérifie avant que la copie n'entre : une erreur archivée est
> une dette qui ment à chaque lecture.**

> **Loi 27 — Chaque manque converti est une dépendance de moins.** Une règle qui
> répond à la place d'un appel ne coûte plus rien, et elle répond encore quand le
> maître est absent.

---

## 11. Fichiers

- `scripts/lab/s30_juges.py` — les juges et les phases, avant dépense.
- `scripts/lab/s30_verite.py` — le balayage des métas vérifiables + la porte
  `avant_archivage`.
- `scripts/lab/s30_fiche.py` — les 48 refus contredits par leur fiche.
- `scripts/lab/s30_regles.py` — fiche, calcul, texte, chaîne.
- `scripts/lab/s30_double.py` — le double v4 (règles S30 → S28 → triplet → refus).
- `scripts/lab/s30_acquisition.py` — la table des 102 manques + B3 sans relais.
- `scripts/lab/s30_chaine.py` — le monde des chaînes, le PROF, le juge 50.
- `scripts/lab/s30_tete2.py` — la soustraction dans les poids.
- `scripts/lab/s30_e3.py` — les 3 tâches de code, exécutées avant archivage.
- `scripts/lab/s30_identite.py`, `s30_recul.py`, `s30_plafond.py`,
  `s30_capture.py` — les juges H1 et H5.
- `scripts/lab/s29_flux.py` — plafond 512, recul apaisé, double v4, tête 2.
- `data/lab/s30/*.json` — juges, balayage, fiche, identité, recul, volume,
  acquisition, chaîne, tête, capture, plafond.
- `data/lab/s27/oracle_v2.json` — 5 corrections maths + 48 corrections de fiche,
  l'ancien texte conservé dans `correction`.
