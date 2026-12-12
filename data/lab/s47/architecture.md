# S47-P2 — L'architecture de Numenia, ancrée sur le réel

Date : 12 décembre 2026.
Portée : document seulement. Aucun code, aucun téléchargement, aucun entraînement.
Ce document remplace la version théorique de S47-P1. Il décrit **ce qui existe et
fonctionne**, puis **ce que la phase 3 greffe explicitement**.

## 0. Provenance de ce document, et limites de la révision

Le fichier `data/lab/s47/architecture.md` de S47-P1 **n'était pas présent dans le
dépôt** au début de S47-P2 : pas de dossier `s47`, pas de fichier `architecture`,
aucun commit S47 dans `git log`. Il n'a donc pas pu être cité mot pour mot.

La révision part de la **liste d'éléments P1 fournie dans la mission S47-P2** :
zone mémoire (couches chaude, tiède, froide), zone langage, zone réflexes/jambes,
zone contrôle moteur, cycle d'un instant, les cinq têtes, les entrées nommées, la
mémoire du paquet, les journaux, la carte d'anatomie, le serveur, le rendu et la
chaîne anti-triche. Le tableau `ecarts.md` reprend chaque élément de cette liste.
Aucun élément n'est supprimé en silence. Si le fichier P1 est retrouvé, il faut
comparer les deux textes ; la colonne « P1 » du tableau est une reconstruction,
pas une citation.

## 1. L'inventaire du réel

Cette section ne décrit aucune intention. Chaque ligne a une preuve dans `s40`,
`s41`, `s42`, `s43`, `s44`, `s45`, `s46` ou `s46b`.

### 1.1 Le cerveau de langage

| Élément | Réel |
|---|---|
| Modèle | palier L3 S40, 12 couches, 8 têtes, 42 099 712 paramètres |
| Hash de matière | `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b` |
| Restitution | **8/8** sur les questions de référence |
| Holdout scellé | **6/8**, hash du sceau `460f694603e78c39bddb2c01d305df8c71a1f59ca861b135104cfaa9932e8f16` |
| Poids externes | **0 octet** dans la matière ; 0 system prompt |
| Tokenizer | fichier S39 conservé à l'identique |

Le holdout n'est pas 8/8. Il est scellé et n'a jamais servi à l'entraînement ni à
la sélection. Les deux échecs connus (créateur, provenance) restent publiés dans
`data/lab/s40/verdicts.md`.

### 1.2 Les cinq têtes motrices actuelles

Les cinq têtes sont les seules compétences motrices revendiquées par Numenia
dans `/library`. Elles sont chargées par `mycelia/body/matter.py`. Le dossier
contient six fichiers : `go2_locotion.json` est une copie de `go2_avant.json`
(même hash), gardée comme repli historique ; elle n'est pas routée quand les
quatre têtes Go2 sont présentes.

| Tête | Corps | Poids | Générations | Juge tenu | Mesure réelle | Hash (début) |
|---|---|---:|---:|---|---|---|
| `go2_debout` | Go2 | 169 | 12 | 4 s, aucune chute | 0,020 m, lacet +2,4° | `3ed707548da5` |
| `go2_avant` | Go2 | 169 | 55 | 5 s, ≥ 1,0 m | **1,703 m**, lacet −8,2° | `a901cc58c0f3` |
| `go2_virage` | Go2 | 169 | 40 | 4 s, \|lacet\| ≥ 35° | **+90,6° / −88,7°** | `8884cab9f580` |
| `go2_arriere` | Go2 | 169 | 22 | 5 s, ≤ −0,5 m | **−0,987 m** | `54b19cd016a5` |
| `panda_reach` | Panda | 112 | 70 | 3 cibles tenues à l'écart, erreur ≤ 5 cm | **2/3** ; échec 5,7 cm | `9e6915d27543` |

Total actif : **788 paramètres** (4 × 169 + 112). Chaque tête porte la loi 9 sur
**100 %** de ses paramètres, code 2 « compétence apprise en simulation,
essais-erreurs S46-B ». Le rechargement strict refuse un paramètre absent ou un
hash différent.

**Plafonds connus, et ce qu'ils ne disent pas.**

- Go2 tient **5/5 intents** au niveau du routeur (`debout`, `avant`, `recul`,
  `gauche`, `droite`), mais une tête seule ne généralise pas : les juges par tête
  donnent 3/5 pour `go2_locotion`, 3/5 pour `go2_virage`, 3/5 pour `go2_arriere`.
  Le 5/5 est le résultat du **routeur par intent**, pas d'une tête unique.
- Panda tient **2/3** cibles jamais vues. La troisième est à 5,7 cm pour un seuil
  de 5 cm. C'est un échec publié, pas un succès arrondi.
- Aucune politique de saut, de poussée, de danse ou de salut n'existe. Les macros
  correspondantes ont été supprimées en S46-B. Une force manuelle reste une
  entrée physique de l'opérateur, pas une compétence de Numenia.
- Le relèvement autonome est un négatif publié (S45 A1 : 400 épisodes, score
  0,03359, jamais debout 1,0 s). La pente 8° est 0/4 et le degré 7 cm 0/6 dans
  les juges S42/S45. Ces limites ne sont pas effacées par les cinq têtes.

### 1.3 Les entrées nommées réellement actives

- **Moteur nommé.** La matière écrit des entrées `{id, valeur}`. Le pont Rust
  documente la forme complète `[type = moteur, id, valeur]`. Go2 a 12 moteurs
  nommés (`FL_hip`, `FL_thigh`, `FL_calf`, `FR_*`, `RL_*`, `RR_*`) ; Panda a
  7 actionneurs. Le pont borne chaque valeur à la plage physique, applique un
  petit PD aux actionneurs directs (constante de transmission, pas une
  compétence), et refuse tout le reste.
- **Toucher par zones.** La table S46 contient **72 zones** et **20 000 taxels**.
  La lecture hiérarchique donne 20/20 de discrimination de zone ; une lecture
  calme passe de 20 000 à **3 005 octets** (0,9964 de réduction), un contact
  réel à **3 372 octets** (0,99575). La lecture est **active dans l'état `/body`
  S46** (`inputs.touch`), mais **elle n'est pas branchée dans `/library`**
  aujourd'hui.
- **Audio et texte.** Piper `fr_FR-siwis-medium` (63 221 984 octets) et Vosk
  `vosk-model-small-fr-0.22` (68 483 807 octets) sont locaux, hors matière,
  sans appel réseau. Le cycle micro → PCM 16 kHz → Vosk → texte → S40 → Piper →
  WAV tient **3/3 sous 3 s** (2,16 à 2,87 s ; 2,55 s en direct). Le chemin est
  dans `/salle`, pas dans `/library`. Le texte de `/library` ne produit qu'un
  **intent** ; il ne produit jamais un angle.

### 1.4 La mémoire sociale et les dialogues

Le fichier réel s'appelle **`memoire.jsonl`**, pas `memoire.json` :

| Élément | Réel |
|---|---|
| Chemin | `data/lab/s43/memoire.jsonl` |
| Taille | 3 622 octets |
| Événements | **9** : 1 présence (code 8) + 8 gestes (codes 3, 4, 5, 6, deux chacun) |
| Contenu | présence « vu le commanditaire, session … » ; gestes étiquetés « trajectoire de référence scriptée, session … » |
| Digest SHA-256 | `f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e` |
| Rechargement | `load()` ignore une ligne JSON invalide ; le paquet S44 refuse ce cas ; S46 vérifie le hash, pas le JSON ; T43-R6 vérifie digest, présence et libellés |
| Dialogues | `data/lab/s43/dialogues.jsonl`, 4 486 octets, 3 cycles vocaux journalisés |
| Paquet | les deux fichiers entrent dans le paquet S44/S46 ; leur SHA-256 entre dans le hash de matière |

Chaque événement porte un code et un libellé de la loi 9. La mémoire n'est pas
un tenseur de poids : la loi 9 s'applique ici à l'étiquetage des événements, pas
à une couverture de paramètres. Le chargement seul n'est **pas fail-closed** :
`MemoireSociale.load()` ignore une ligne invalide. Le test S43 vérifie le digest
et les événements chargés ; l'export `matter_hashes` parse chaque ligne. Le
paquet S46 vérifie le hash de matière, pas le JSON de chaque ligne.

### 1.5 Le journal de poses (S46)

| Élément | Réel |
|---|---|
| Format | JSONL, une ligne par tick, 18 segments pour le bipède (tous les segments pour les autres), `p` 3 valeurs, `q` 4 valeurs |
| Fréquence | **50 Hz** |
| Taille mesurée | 10 440 917 octets pour 6 000 images = 120 s, **1 740 octets/ligne**, 87 Ko/s |
| Disque actuel | ≈ **234 Mo** dans `data/lab/s46/tracking` |
| Hash | SHA-256 du fichier entier, calculé à la fermeture par `PoseRecorder.close()` |
| Rejeu | `replay_check()` vérifie temps monotone, segments constants, noms, hash |
| Coût mesuré | lecture + parse complet **426,3 ms** ; SHA-256 **6,9 ms** pour 10,4 Mo |
| Portée | corps S46 (`bipede`, `bras`, `quadrupede`) ; **pas** Go2/Panda de `/library` |

Le journal est lisible, hachable et rejouable, mais **il n'a pas de chaîne de
hash par ligne ni de manifeste d'archive automatique**. Les fichiers `live_*.jsonl`
ne sont pas encore inscrits dans un registre de rétention. **Loi 9 :** le
journal ne porte pas de code par ligne ; il porte le corps, le mode et son
hash. C'est une dette d'étiquetage, pas une couverture.

### 1.6 Le journal de provenance (S46-B T3)

| Élément | Réel |
|---|---|
| Fichier | `data/lab/s46b/tests/provenance.jsonl` |
| Taille | 14 060 octets |
| Lignes | **15** échantillons rejoués |
| Contenu | `features`, `features_hash`, `named_inputs`, `policy_hash`, `intent` |
| Preuve | 15/15 recomposés par `forward(poids, features)`, puis `home + offset` borné, entrées nommées et ack Rust `source=policy_hash` |
| Coût mesuré | parse complet **0,325 ms** |
| Statut | **journal de test**, pas un journal de production continu |

Le direct conserve seulement la **dernière provenance** dans l'état (`provenance`
et `rust_provenance`). Aucun fichier append-only n'écrit chaque pas de `/library`.
Cette distinction est importante : T3 prouve la chaîne, il ne prouve pas une
traçabilité continue. **Loi 9 :** la ligne de provenance n'a pas de code propre ;
son `policy_hash` renvoie au checkpoint étiqueté.

### 1.7 La carte d'anatomie apprise

| Corps | Score exact | Hash de table | Loi 9 |
|---|---:|---|---|
| bipède | **20/20** | `0607a5a93c974b1cacbf567e82139290c687a78ab944cf26994391bc87bb40d1` | 100 paramètres, 0 non étiqueté |
| bras | **20/20** | `a84937c1f52a523a46b5a84168f34fc884df0868d40fb753fa620bb685ae3128` | 100 paramètres, 0 non étiqueté |
| quadrupède | **20/20** | `d3c92de4ad1290b885fb2ace2caa6bd121f0636039322729681fc7ea4ecff960` | 100 paramètres, 0 non étiqueté |

Chaque carte a été apprise par exploration (20 entrées, amplitude 0,45 rad,
graine 46001), sans lire les champs `segment`/`axe` pendant l'exploration. Elle
est stockée dans `data/lab/s46/anatomie/*.json`, avec le registre
`loi9.jsonl`. Coût de lecture mesuré : 0,317 à 0,331 ms par fichier. Le journal
garde un passage antérieur du quadrupède à 17/20 ; le résultat final enregistré
dans `anatomie_all.json` et dans les trois fichiers est **20/20 partout**.

**Limite :** il n'existe **pas** de carte d'anatomie pour Go2 ni pour Panda.
Le qualificatif « apprise » ne s'étend pas aux deux corps de `/library`.

### 1.8 Le transport, le serveur et le rendu

- **Le pont Rust** (`mycelia/sandbox-rs`) n'est **pas un serveur HTTP**. C'est un
  processus stdio : il charge un MJCF, applique les entrées nommées, borne,
  mesure, s'arrête sur `estop`. Coût mesuré : **0,224 ms/pas** sur 1 000 pas.
- **Le serveur HTTP est Flask/Python** (`scripts/s40_server.py`), sur
  `127.0.0.1:8768`. C'est lui qui sert `/library`, `/library/stream`,
  `/library/events` et `/library/session`.
- **Image** : un flux MJPEG continu, JPEG 640 × 420, qualité 82, **25–26 images/s**
  mesurées, environ 47 Ko par image. L'image n'est pas dans le bus d'état.
- **État** : compact, **10 303 octets sur Go2** (3 967 octets sur Agilex Piper
  à l'audit ; la taille dépend du nombre de moteurs), poussé par SSE à **10 Hz**
  (un événement toutes les 100 ms). L'ancien état complet Go2 avec image base64
  pesait 57 885 octets ; il n'est plus lu dans la boucle.
- **Repli** : si SSE échoue, sondage `/library/session?frame=0` toutes les 500 ms.
  Le chien de garde de l'image recharge le flux après 3 s sans nouvelle image.
  Une connexion SSE inactive est fermée après **10 s**. L'horloge affichée vient
  du serveur ; le navigateur ne l'extrapole plus.
- **Rendu** : `/library` affiche l'image MuJoCo brute avec un HUD de vérité
  (chemin, moteur Rust/Python, temps serveur, chute, politique, poids, loi 9,
  intent, nombre d'entrées nommées, force active) et une trace de position dans
  le navigateur. Le **rendu stylisé glTF** et le HUD « simulation invisible »
  appartiennent à `/robot` (S46) ; `/body` montre l'anatomie et le tracking.
  Les deux lisent le même état S46 et ne lisent jamais MuJoCo directement. Ce
  n'est pas le chemin de `/library`.

### 1.9 La chaîne et les preuves anti-triche

```
matière (poids loi 9)
  → entrées nommées [moteur, id, valeur]
  → cibles bornées
  → MuJoCo (Rust, ou Python pour les corps S46)
  → tracking / état mesuré
  → rendu + HUD
```

- **T1 — zéro séquence en dur** : 0 hit sur les identifiants interdits
  (`TROT_*`, `LEG_PHASE`, `_arm_pose`, `instruct`, `jump`, `salute`, …) et sur
  les portes `/library/command`, `data-quick`, `sendMotor`, `mode=manual`.
- **T2 — ablation** : tête `go2_avant` saine **1,703 m** ; les quatre `thigh`
  mis à zéro **−0,009 m** ; poids bruités σ = 0,35 **−0,266 m**. La compétence
  dépend réellement des poids.
- **T3 — provenance** : 15/15 recomposés.
- **T4 — deux corps** : Go2 **5/5**, Panda **2/3** sur des cibles tenues à
  l'écart.
- **Portes fermées** : `/library/command`, `/library/trot` et le mode manuel
  répondent **410** ; `GenericSession.manual()` et `command()` lèvent une erreur.
  La matière est l'unique écrivain des cibles.

### 1.10 Les autres branches réelles, hors des cinq têtes

L'inventaire des compétences ne s'arrête pas aux cinq têtes de `/library`.
Ces branches existent, mais elles ne sont pas des têtes actuelles :

| Branche | Réel | État |
|---|---|---|
| S41 bipède 2D | 198 paramètres, politique `3cd7d952…`, 8/8 à 4 s, chute sur 30 s | archivée ; non utilisée par `/library` |
| S42/S44 motricité 3D | 29 119 paramètres, hash `88dd4927…`, marche CPG + tête linéaire | utilisée par les corps S46 (`branch_s44.pt`) et `/robot` ; pas une tête `/library` |
| S43 gestes | 1 865 paramètres, hash `d84a45e2…`, 2/4 sur trajectoires scriptées | archivée, remplacée par S45 |
| S45 gestes | 1 865 paramètres, hash `b7937fa5…`, 1/4 (s'accroupir) | utilisée par `/salle` ; pas une tête `/library` |
| S45 démonstration | 1 865 paramètres, 13 appris, hash `39d23462…`, C5 0,707 < 0,75 | échec partiel publié |

Les CPG historiques de `body/competences.py` et `robot3d/branch.py` restent une
dette nommée par S46-B : elles servent les bancs `/body` et `/robot`, jamais
`/library`. Les cinq têtes restent les seules compétences motrices revendiquées
par `/library`.

## 2. La zone mémoire, réécrite

### 2.1 Définition

La mémoire de Numenia n'est **pas une zone à créer**. C'est l'unification de
traces qu'elle écrit déjà :

- **couche chaude** : l'état courant, volatile ;
- **couche tiède** : ce qu'elle sait d'elle-même et des autres, déjà étiqueté ;
- **couche froide** : les films de sa vie, archivables et rejouables.

Cette unification est une **organisation de lecture**. Elle n'ajoute aucun poids,
aucun modèle et aucun accès direct aux moteurs.

### 2.2 Couche chaude — l'état courant

| Propriété | Réel |
|---|---|
| Support | état compact de `GenericSession`, poussé par SSE `GET /library/events` |
| Taille | **10 303 octets** sur Go2 ; 3 967 octets sur Agilex Piper (variable avec le corps) |
| Fréquence | 10 Hz ; état recalculé à 25 Hz |
| Contenu | temps serveur, pose, moteurs, cibles, contacts, politique active, loi 9, intent, dernière provenance, force |
| Durée de vie | un processus ; perdu au `stop`, au `reset` ou au rechargement |
| Lecteurs | HUD de `/library`, page, tests de session |
| Écriture | la boucle de simulation et la matière ; jamais le navigateur |

L'image MJPEG n'est pas dans cette couche : elle a son propre flux, pour ne pas
alourdir l'état. La couche chaude est un **bus d'état**, pas une archive.

### 2.3 Couche tiède — ce qu'elle sait déjà

| Artefact | Format réel | Taille | Accès typé | Hash / loi 9 | Coût mesuré |
|---|---|---:|---|---|---:|
| `memoire.jsonl` | JSONL append-only | 3 622 o | `MemoireSociale.load()`, `summary()`, `recall_text()`, `last_presence()`, `last_gesture()` | digest `f2af0ab3…` ; codes 3-6 et 8 | 0,384 ms (parse complet) |
| `dialogues.jsonl` | JSONL | 4 486 o | lecture des cycles vocaux | SHA-256 dans le paquet | 0,339 ms |
| `anatomie/bipede.json` | JSON | 27 284 o | `score`, `rows`, `map_hash` | table `0607a5…` | 0,331 ms |
| `anatomie/bras.json` | JSON | 26 458 o | idem | table `a84937…` | 0,317 ms |
| `anatomie/quadrupede.json` | JSON | 27 205 o | idem | table `d3c92d…` | 0,322 ms |
| `anatomie/loi9.jsonl` | JSONL | — | registre des 3 cartes | origine 1 | lecture ligne à ligne |

La mémoire sociale est petite et se lit en entier sans coût perceptible. La
carte d'anatomie est plus chère mais reste sous la milliseconde par corps. Le
paquet S46 recalcule `memory_sha` et `matter_hash`. Une ligne invalide est
ignorée par `MemoireSociale.load()` ; l'export `matter_hashes` la refuse, mais le
chargement du paquet S46 ne revalide pas chaque ligne. C'est un manque de
validation stricte, pas une garantie.

**Ce qu'elle sait, exactement :** une présence (le commanditaire a bougé
l'avatar), quatre gestes scriptés (lever, saluer, pousser, s'accroupir), trois
dialogues. Elle ne sait pas encore « toute sa vie » : le journal de poses n'est
pas lu par le rappel social, et la carte d'anatomie n'est pas une mémoire
d'épisodes.

### 2.4 Couche froide — les films de sa vie

| Artefact | Format réel | Taille mesurée | Accès | Hash / loi 9 | Coût mesuré |
|---|---|---:|---|---|---:|
| journal de poses S46 | JSONL 50 Hz, 18 segments (bipède) | 10,4 Mo / 120 s ; 234 Mo sur disque | `PoseRecorder`, `replay_check()`, `read_journal()`, paquet `tracking` | SHA-256 du fichier entier ; **pas de code loi 9 par ligne** | 426,3 ms (parse 10,4 Mo) ; 6,9 ms (hash) |
| journal de provenance S46-B | JSONL de test, 15 lignes | 14 060 o | lecture ligne à ligne, test T3 | aucun hash de fichier dans T3 ; `policy_hash` vers le checkpoint | 0,325 ms (parse complet) |

Le journal de poses est le seul artéfact qui mérite le mot « film » : une ligne
par 20 ms, 18 segments pour le bipède (tous pour les autres), positions et quaternions. Il est **hachable** au niveau
du fichier, pas encore chaîné ligne à ligne. Il est **rejouable** et le paquet
S46 peut transporter son hash. Il n'a pas de politique de rétention : 234 Mo
sur disque (33 fichiers `live_*.jsonl` au moment de la mesure), sans purge ni
manifeste d'archive. C'est un coût à décider en phase 3, pas une propriété
acquise.

Le journal de provenance est un **échantillon de preuve**. Le direct ne
l'écrit pas. Pour une mémoire froide de décision, il faudra un journal continu,
avec un hash par pas ou par bloc, et une règle de rotation.

### 2.5 Qui lit quoi, avec quelle sortie typée

| Lecteur | Couche | Sortie typée | Usage | Coût mesuré |
|---|---|---|---|---:|
| HUD `/library` | chaude | état compact (temps, pose, politique, intent) | affichage de vérité | 10 303 o / 10 Hz (Go2) |
| `/salle` | tiède | `summary()`, `recall_text()`, `last_presence()` | réponse de rappel, route de langage | 0,384 ms |
| paquet S44/S46 | tiède + froide | `memory_sha`, `dialogues_sha`, `matter_hash`, `tracking.sha256` | transport et vérification octet par octet | lecture complète à l'export/chargement |
| `/body`, `/robot` (S46) | tiède + froide | `score`, `rows`, `map_hash`, poses 50 Hz | anatomie, rendu, tracking | 0,317–0,331 ms par carte ; 50 Hz en flux |
| tests / rejeu | froide | `replay_check()`, lignes JSONL | preuve de monotonie et de hash | 426,3 ms pour 10,4 Mo |

Aucun de ces lecteurs n'écrit une cible moteur. Le seul écrivain des cibles
reste la matière, via le pont.

### 2.6 La règle : la mémoire influence la décision, jamais les moteurs

Règle permanente, valable pour toute la phase 3 :

1. La mémoire ne peut produire qu'une **sortie typée** : un résumé, un rappel,
   un digest, un contexte nommé, une cible d'atteinte. Jamais un angle, jamais
   un `{id, valeur}` de moteur.
2. Une influence mémoire doit entrer dans la **matière** par une entrée nommée
   et déclarée (par exemple un vecteur `memory_context` ajouté aux features
   d'une tête), avec sa provenance et son hash de mémoire.
3. Le pont Rust ne lit jamais la mémoire. Il ne reçoit que les entrées nommées
   déjà composées par la matière.
4. Un souvenir ne peut pas choisir une macro : il peut changer la **décision**
   de la matière, qui reste seule à écrire les cibles.
5. Le test obligatoire est une **ablation mémoire** : la même scène, le même
   intent, mémoire présente puis absente, doit changer la décision de façon
   mesurable. Si seule la sortie change sans passer par les poids, c'est une
   triche et le test échoue.

**État honnête au 12 décembre 2026 :** cette règle est écrite, mais elle n'est
pas encore branchée pour les moteurs. `/library` ne lit pas `memoire.jsonl`.
`/salle` utilise la mémoire pour répondre (« je t'ai vu 1 fois… ») et pour
choisir une route de langage ; ce n'est pas une influence motrice. La phase 3
doit ajouter l'entrée mémoire déclarée et son juge d'ablation. Jusque-là, dire
« la mémoire influence ses mouvements » serait faux.

## 3. Zone langage — l'existant concret

La zone langage n'est pas « à créer ». Elle est :

- **le cerveau S40 L3** : 42 099 712 paramètres, hash `c90959d1…`, identité
  8/8, holdout scellé 6/8, 0 poids externe, 0 system prompt ;
- **les organes vocaux** : Piper et Vosk locaux, 63,2 Mo + 68,5 Mo, hors
  matière, 0 appel réseau, cycle sous 3 s ;
- **le routeur d'intent de `/library`** : un vocabulaire fini (`avance`,
  `recule`, `gauche`, `droite`, `tiens-toi`, `atteins`) qui ne produit jamais
  d'angle ;
- **la mémoire sociale** pour les réponses de rappel dans `/salle`.

La phase 3 ajoutera **au-dessus**, sans remplacer ce socle :

1. une réponse conditionnée par un contexte mémoire déclaré ;
2. un état de dialogue explicite (pas un prompt système caché) ;
3. des juges d'identité et de provenance pour chaque nouvelle route.

Ces trois ajouts sont des **estimations conservées** : ils ne sont pas mesurés,
donc pas revendiqués. Les planchers 8/8 et 6/8 restent obligatoires après chaque
greffe.

## 4. Zone réflexes/jambes — ancrée sur Go2 réel

Le chemin réflexe commence par les compétences réellement apprises par la
matière, pas par une CPG ni une pose :

| Ordre | Compétence | Tête | Preuve | Limite |
|---:|---|---|---|---|
| 1 | se tenir | `go2_debout` | 0,020 m, +2,4°, 4 s | 4 s seulement |
| 2 | avancer | `go2_avant` | 1,703 m, 5 s | une tête seule : 3/5 |
| 3 | reculer | `go2_arriere` | −0,987 m, 5 s | une tête seule : 3/5 |
| 4 | tourner | `go2_virage` | +90,6° / −88,7°, 4 s | une tête seule : 3/5 |
| — | atteindre (bras) | `panda_reach` | 2/3 cibles à l'écart | 5,7 cm sur la troisième |

Ce qui **n'existe pas** et ne doit pas être simulé par du code : le relèvement
autonome (S45 A1 négatif), la pente 8° (0/4), le degré 7 cm (0/6), le saut, la
poussée, la danse, le salut. La couche de sécurité (bornes, PD, `estop`) est
réelle, mais elle n'est pas une compétence.

La phase 3 pourra greffer un chemin réflexe plus long (posture → locomotion →
virage → récupération), à condition qu'il soit **appris** et jugé. Le négatif
A1 reste la preuve que le code ne doit pas fabriquer ce réflexe à la main.

## 5. Zone contrôle moteur — Panda + Go2, sans raccourci

La zone contrôle moteur est déjà là, sur deux corps :

- **Go2** : 12 moteurs, quatre têtes, routeur par intent, 5/5 au juge T4 ;
- **Panda** : 7 actionneurs, une tête d'atteinte, 2/3 sur cibles tenues à
  l'écart ;
- **Rust** : chargement, bornes, PD, `estop`, mesure ; 0,224 ms/pas ;
- **Python** : miroir de pose, rendu, état, SSE ;
- **portes fermées** : `/library/command`, `/library/trot`, mode manuel → 410.

Les exigences **permanentes** de la zone sont les tests anti-triche :

- **T1** : 0 séquence motrice en dur ;
- **T2** : l'ablation des poids dégrade la compétence (1,703 m → −0,009 m ou
  −0,266 m) ;
- **T3** : la provenance se recompose depuis les features et les poids ;
- **T4** : les cibles du juge sont tenues à l'écart de l'entraînement ;
- **R6** : loi 9 à 100 %, rechargement strict, hash identique.

Toute nouvelle tête ou tout nouveau corps doit passer ces cinq exigences avant
d'être dit « compétent ». Un 2/3 Panda reste un 2/3, pas un 3/3.

## 6. Le cycle d'un instant

1. **Intent.** Le texte ou l'interface produit un intent (`tiens-toi`, `avance`,
   `recule`, `gauche`, `droite`, `atteins`). Aucun angle n'est produit ici.
2. **Observation.** La matière lit la pose réelle : valeurs articulaires,
   vitesses, hauteur, assiette, vitesse de lacet, phase. Go2 a 12 features ;
   Panda a 14 features (cible, erreur, 7 angles, biais).
3. **Décision.** La tête active calcule `tanh(W·features + b)`, met à l'échelle,
   ajoute le `home`, borne à la plage de l'articulation. Elle écrit des entrées
   nommées `{id, valeur}` (12 pour Go2, 7 pour Panda), avec `policy_hash`,
   `features_hash` et `intent`.
4. **Transmission.** Le pont Rust reçoit `[moteur, id, valeur]`, borne, applique
   le PD aux actionneurs directs, avance MuJoCo de deux pas par tick de 40 ms,
   et renvoie la pose, les moteurs et la provenance. Aucun mouvement n'est
   composé par le pont.
5. **Rendu.** Python recopie la pose Rust, rend une image JPEG 640 × 420 à
   25 Hz. L'image part sur `/library/stream` en MJPEG continu.
6. **Bus d'état.** Le serveur pousse l'état compact à 10 Hz sur
   `/library/events`. Le HUD affiche le temps **du serveur**, la politique, la
   loi 9, l'intent, les entrées et la chute. La trace de position est dessinée
   dans le navigateur à partir de cet état.
7. **Mémoire.** La couche chaude est cet état. La couche tiède n'est lue que par
   les routes de rappel ou le paquet ; la couche froide n'est pas écrite par
   `/library`. Le journal 50 Hz et le rendu stylisé appartiennent à S46
   (`/body` pour le diagnostic, `/robot` pour le rendu), pas à `/library`.
8. **Panne.** SSE coupé → sondage 500 ms ; image figée → rechargement après 3 s ;
   SSE inactif → fermeture après 10 s ; `stop` → arrêt propre. La mémoire ne
   peut pas écrire une cible, même en panne.

Coûts mesurés du cycle : contrôle 40 ms, état 100 ms, image 40 ms, état compact
10 303 octets sur Go2 (3 967 sur Agilex Piper), image ≈ 47 Ko, SSE ≈ 100 Ko/s
sur Go2 (≈ 40 Ko/s sur Piper), MJPEG ≈ 1,2 Mo/s. Ces chiffres décrivent la
machine du 12 décembre 2026 ; ils ne sont pas une promesse.

## 7. Ce que la phase 3 greffe — déclaré, pas construit

Ces greffes sont des **estimations conservées** : elles ont une place dans
l'architecture, pas encore une mesure.

1. **Entrée mémoire déclarée dans la matière.** Un contexte typé
   (`memory_context`) ajouté aux features d'une tête, avec hash de mémoire et
   juge d'ablation. Interdit : écrire un moteur depuis la mémoire.
2. **Journal de provenance continu.** Aujourd'hui 15 lignes de test. Demain un
   journal append-only par pas ou par bloc, hashé, avec rotation et lecture
   typée.
3. **Archive froide unifiée.** Un manifeste par session : hash du journal de
   poses, hash de la provenance, digest mémoire, version de politique, date,
   loi 9. Rétention à décider (234 Mo actuels, 10,4 Mo / 2 min).
4. **Cartes d'anatomie Go2 et Panda.** Elles n'existent pas. La méthode S46 est
   réutilisable, mais elle n'a pas été appliquée à ces deux corps.
5. **Toucher par zones dans `/library`.** Les 72 zones et 20 000 taxels existent
   dans le paquet S46 ; le chemin `/library` ne les lit pas.
6. **Réponses conditionnées par la mémoire.** Le rappel social existe ; la
   décision motrice conditionnée n'existe pas encore.

Chaque greffe doit être jugée avant d'être annoncée. Une greffe non mesurée
reste dans cette liste, pas dans les compétences.

## 8. Règles permanentes

1. **La loi 9 n'est jamais optionnelle.** Les poids, les cartes et les événements
   de mémoire portent déjà leur code et leur hash. Le journal de poses n'a pas
   encore de code par ligne ; la provenance n'a pas de code propre mais son
   `policy_hash` pointe vers un checkpoint étiqueté. Ces deux manques sont
   nommés et restent à combler ; aucun octet non étiqueté ne doit être présenté
   comme couvert.
2. **La mémoire ne contourne jamais la chaîne.** Elle influence la décision,
   jamais les moteurs.
3. **Aucun poids d'IA externe dans la matière.** 0 octet. Piper/Vosk sont des
   outils documentés hors matière (125,6 Mio), pas des poids de Numenia.
4. **Aucune action en dur.** Pas de CPG, pas de macro, pas de pose, pas de
   table texte → angle. Le code transmet et borne.
5. **Les échecs restent publiés.** Panda 2/3, pente 0/4, degré 0/6, relèvement
   négatif, saut/poussée/danse/salut non revendiqués.
6. **L'identité S40 reste le plancher.** 8/8 sur la référence, holdout scellé
   6/8, hash inchangé après chaque greffe.
7. **Le direct montre la vérité.** Le HUD affiche le moteur réel, le temps du
   serveur, la politique active et la loi 9. Une image n'est pas une preuve de
   performance ; elle montre l'état mesuré.

## 9. Vérifications S47-P2

- Document seulement : aucun fichier de code, aucun poids, aucun entraînement,
  aucun téléchargement.
- `test_s46b.py` réexécuté le 12 décembre 2026 : **10/10 verts en 5,9 s**.
  R1 vert : identité S40 **8/8**, holdout scellé **6/8**, hash
  `c90959d1…`. R6 vert : loi 9 **169/169** sur les quatre têtes Go2,
  **112/112** sur Panda, couverture 100 %, rechargement strict identique.
- Aucune valeur de loi 9 n'a changé : les hashes des cinq checkpoints sont
  ceux publiés dans `data/lab/s46b/verdicts.md`.
- Commit du document : voir `git log -1 -- data/lab/s47` (commit S47-P2).
- **Push en attente** : aucun push sans ordre explicite.

## 10. Fichiers et hashes utiles

| Objet | Chemin | Hash / preuve |
|---|---|---|
| Cerveau S40 | `data/lab/s40/core/checkpoints/production.pt` | `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b` |
| Sceau holdout | `data/lab/s40/core/identity_eval_holdout_s40.json` | `460f6946…` (vérifié par T40-R1) |
| Têtes Go2 | `data/lab/s46b/policy/go2_*.json` | 169 paramètres, loi 9 100 % |
| Tête Panda | `data/lab/s46b/policy/panda_reach.json` | 112 paramètres, loi 9 100 % |
| Verdict S46-B | `data/lab/s46b/verdicts.md` | 5/5 Go2, 2/3 Panda, R3 partiel 7/8 |
| Mémoire | `data/lab/s43/memoire.jsonl` | `f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e` |
| Dialogues | `data/lab/s43/dialogues.jsonl` | `4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee` |
| Journal de poses | `data/lab/s46/tracking/live_*.jsonl` | SHA-256 à la fermeture, `replay_check()` |
| Provenance T3 | `data/lab/s46b/tests/provenance.jsonl` | 15/15 recomposés |
| Anatomie | `data/lab/s46/anatomie/*.json` | 20/20, 20/20, 20/20 |
| Paquet S46 | `mycelia/body/transport.py` | hash de matière + hash de style séparés |

**Conclusion.** L'architecture n'est plus une page blanche : elle est la
description de ce que Numenia possède déjà. La mémoire est l'ensemble de ses
traces — présence, gestes, dialogues, cartes, films — et non une zone inventée.
Les zones partent de ses cinq têtes réelles, de son pont Rust, de son serveur
Flask, de son rendu mesuré et de ses échecs publiés. Ce qui manque est nommé,
daté et laissé à la phase 3 ; rien n'est masqué.

## 11. Addendum S48 — zone `vision.profondeur`

Cette zone est **greffée** après la ratification S48. Elle ne remplace aucune
zone existante.

| Élément | Réel |
|---|---|
| Organe | `depth-anything-v2-small`, révision `5426e4f0…` |
| Rôle | sensor de profondeur relative ; jamais cerveau, jamais moteur |
| Manifeste | `data/lab/s48/organs/manifest.json` — 99 173 660 o, SHA-256 `3152477c…`, Apache-2.0 |
| Loi 9 | `organe-depth-anything-v2-small-5426e4f0`, code 20, 24 785 089 paramètres, 100 % |
| Interface | entrée `{type: "image.rgb", id, value}` ; sortie `depth.sides/1` ; aucun champ moteur |
| Barrière | aucun import de `mycelia.core` ; hash du cœur identique avant/après appel |
| Élève | 15 137 paramètres, né par distillation, code 22 |
| Autonomie | 47,08 % → **98,96 %** sur 480 paires scellées, sans organe |
| Ablation | corrélation 0,9944 → −0,1880 sous flou rayon 25 |
| Budget | 0,6158 % du plancher 15 Go ; 53,43 ms GPU |
| Limite | scènes synthétiques, profondeur relative, aucun lien moteur encore |

Le protocole complet est dans `data/lab/s48/architecture-greffe.md`. La page
`/organs` lit l'élève seul. Le bouton `/organs/observe` laisse le gate local
décider l'appel ; sur le test, il appelle 80 % des cas et ne prouve pas de
baisse d'erreur : c'est une limite publiée. L'élève est une zone sensorielle
dédiée, pas le cœur identitaire S40 ni une tête motrice.
