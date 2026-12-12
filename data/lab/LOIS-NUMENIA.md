# LES LOIS DE NUMENIA

> Une leçon se raconte. Une loi se teste.
> Ce fichier ne contient que ce qui a coûté une mesure, qui est écrit dans du
> code, et qu'un test refuse de laisser disparaître.

Le projet a assez d'histoire pour avoir une constitution : onze sessions, des
centaines de mesures, et quelques erreurs qui sont revenues parce qu'elles
n'étaient écrites nulle part. Chaque loi ci-dessous porte trois choses — la
preuve, le code qui la garde, le test qui la garde vivante.

---

## Loi 0 — Les inviolables (antérieures à toute mesure)

Elles ne sont pas démontrées ici ; elles sont les conditions du banc.

| Inviolable | Vérification |
|---|---|
| Pas de `pip install`, pas de CDN | `grep` : zéro installation exécutable dans le dépôt |
| Génome de Nyra intact | `md5 data/genome.pt` = `ffa53e100c1d4f642a0290517d99f856` |
| Identifiants `mycelia_*` immuables | aucune écriture sur ces clés |
| Zéro `strict=False` | `grep` : zéro `torch.load(..., strict=False)` exécutable |
| Toute modification re-testée sur le témoin B/seed1 | dérive > 1 % → revert |

Le laboratoire écrit **sous** `data/lab/`, lit `data/genome.pt` sans jamais
l'écrire, et n'ajoute aucune dépendance : tout est torch, numpy, standard.

---

## Loi 1 — Aucune renormalisation du professeur

**Énoncé.** Une distribution restreinte (top-k d'un modèle externe, projection
d'un vocabulaire sur un autre) garde ses probabilités **brutes**. Sa masse
manquante se transporte comme **métadonnée** et se répartit explicitement ; elle
ne se divise jamais en silence par la couverture.

**Preuve, deux fois.**

1. *S9-QWEN, top-8 renormalisé.* La même réponse de Qwen, lue en top-8 puis
   renormalisée, détruisait **4,11 nats** de la distribution réelle. La KL
   mesurée contre ce fichier ne mesurait plus un désaccord de savoir, elle
   mesurait un mensonge de format.
2. *S9-QWEN, projection divisée.* Projeter les 151 936 tokens de Qwen sur les
   312 symboles puis diviser par la couverture (0,2876) durcissait la
   distribution d'un facteur 3,4 et faisait échouer la traduction : **KL 2,15**
   contre **0,81** en probabilités brutes. Le fichier porte désormais
   `masse_couverte` par pas et `masse_couverte_moyenne` par projection.

**Le code qui la garde.**

| Endroit | Ce qu'il fait |
|---|---|
| `scripts/lab/gen_reponses.py::Projection.projeter` | rend les probabilités **brutes** ; `coverage` est rendu séparément |
| `scripts/lab/gen_reponses.py::Projection.describe` | écrit `masse_couverte_moyenne` dans le contrat `numenia.reponses/1` |
| `scripts/lab/teacher.py::BlackboxTeacher.parts` | remplit la masse absente par un plancher uniforme, **sans toucher** aux valeurs du top-k |

**Le test qui la garde vivante.** `test_chain.py::test_no_renormalization_of_teacher`
échoue si la projection retrouve une somme de 1 alors que la couverture vaut
0,28, si la couverture disparaît des métadonnées, ou si un top-k à 0,5 devient
1,0. Il vérifie les deux formes légales (brut + métadonnée ; brut + plancher
explicite) pour qu'aucune correction future ne puisse « simplifier » la loi.

**Ce que la loi interdit.** Diviser une distribution par sa couverture.
Renuméroter un top-k. Comparer une KL à un professeur renormalisé. Écrire un
fichier de réponses sans sa couverture.

---

## Loi 2 — Un corpus n'entre pas parce qu'il existe : il entre mesuré

**Énoncé.** Aucun corpus de modalité (son, vidéo, futur) n'atteint un receveur
avant d'avoir passé le **vérificateur de matériau**. Un corpus refusé arrête la
chaîne, il ne se contourne pas.

**Preuve.** S9 a entraîné 600 pas de cerveau sur un corpus inaprenable :
H(professeur) 3,15, CE 4,68 pour une référence uniforme de 5,74, rang de
l'ordre −0,14. Le diagnostic a coûté une session ; la barrière coûte quarante
secondes et l'aurait refusé avant le premier pas.

Re-mesure S10, sur des fenêtres alignées (voir Loi 4) : H 2,92, CE 3,53,
rang 0,03 → **refusé**. Corpus v2 : H 1,37, CE 0,65, rang 0,90, 312 classes
actives, inertie 6,2 → **accepté**.

**Les cinq portes** (`scripts/lab/verificateur_materiau.py::SEUILS`), écrites
avant la première mesure du corpus v2 et non ajustées après :

| Porte | Seuil | Ce qu'elle protège |
|---|---|---|
| `classes_actives` | ≥ 250 | le vocabulaire est rempli (« 129 classes sur 312 ») |
| `inertie` | > 1,0 | le k-means a tranché dans du contenu, pas dans des doublons |
| `entropie_professeur` | ≤ 2,5 nats | le professeur sait ; sinon la KL ne mesure rien |
| `cross_entropy` | ≤ 2,0 | le vrai token est probable (uniforme 312 = 5,74) |
| `rang_transitions` | ≥ +0,5 | la suite est produite **dans l'ordre** |

**Le code.** `verificateur_materiau.py::barriere` lève `SystemExit` : `distille`
appelle la barrière **après** avoir entraîné le professeur et **avant** de
créer le receveur (dans `s9_video.py`, `s10_video.py`, et demain chaque
modalité). Le passage `--seuils-ouverts` existe pour le diagnostic seulement et
écrit son contournement dans le journal.

**Le test.** `test_chain.py::test_material_verifier_gates_corpus` : un corpus à
grammaire déterministe est accepté, un corpus aléatoire est refusé, et
`barriere` lève bien `SystemExit`.

**Ce que la loi interdit.** Donner un corpus à un receveur sans H(professeur),
CE et rang mesurés. Choisir les seuils après avoir vu les chiffres.

---

## Loi 3 — Un symptôme d'environnement ne se corrige pas dans le code

**Énoncé.** Si les DLL de PyTorch ne se chargent pas (`WinError 1114`,
`WinError 1455`), la cause est la pression mémoire de Windows. On ferme des
applications, on vérifie la mémoire, on relance. On **ne touche pas** au code.

**Preuve, deux épisodes.**

1. Un diagnostic de chat avait conclu « 952 Mo saturés » et proposé de changer
   le code. Faux diagnostic : le commit libre était tombé à ~700 Mo et c'est
   Windows qui refusait de réserver les DLL du système PyTorch.
2. Le contournement propre a été l'interpréteur `.venv` (torch 2.14.0+cu126,
   `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`) — un choix d'**environnement**,
   pas une ligne de code.

**La règle opératoire.**

1. Lire la mémoire libre (RAM et commit) **avant** un gros job.
2. Si `WinError 1114` / `1455` : fermer les applications, relancer.
3. Choisir un interpréteur dont torch charge (`.venv`), jamais réécrire le
   modèle, le protocole ou les données pour faire passer un import.

**Ce que la loi interdit.** Modifier le code pour un symptôme de mémoire.
Réduire un modèle, changer un protocole ou jeter des mesures à cause d'une DLL.

---

## Loi 4 — Une fenêtre de mesure ne traverse jamais deux scènes

**Énoncé.** Sur un corpus de clips (son, vidéo), une fenêtre d'entraînement ou
de mesure commence sur une frontière de scène et ne chevauche jamais deux
clips ; une génération glisse par **unités entières**, jamais par un token.

**Preuve, quatre mesures fausses trouvées en S10.** Aucune ne venait du
cerveau : toutes venaient de la fenêtre.

| Défaut | Effet mesuré | Correction |
|---|---|---|
| validation = décalage de flux (`tokens[cut-9:]`) | CE 5,97 pour une perte d'entraînement de 0,84 ; le meilleur état restauré était un modèle non entraîné | découpage par fenêtres **dans** chaque clip |
| cible de CE décalée d'un pas (`y[:,1:]` au lieu de `y[:,:-1]`) | CE 6,45 au lieu de 0,68 : un bon professeur jugé mauvais | ligne `i` prédit `x[i+1]` ⇒ cible `y[i]` |
| génération glissant d'un token | la tuile 1 occupe la position 0 : le modèle est hors distribution, la suite part au hasard alors que la prédiction forcée coûte 0,18 nat | `fenetre_aliginee` : frontières d'image entières |
| clip de 14 images sur un cycle de 12 | les images 0 et 12 sont identiques : l'appariement préfère la première, rang 0,16 pour une génération exacte | un récit de 14 formes, aucune image répétée |

**Le code.** `verificateur_materiau.py::FluxCorpus` (fenêtres par clip,
validation temporelle), `fenetre_aliginee`, `s10_video.py::RECIT`.

**Le test.** La loi est gardée par construction dans `FluxCorpus` et par le
vérificateur de matériau : une génération désalignée fait tomber
`rang_transitions` sous 0,5, donc le corpus est refusé.

**Ce que la loi interdit.** Mesurer un corpus de scènes avec une fenêtre de
texte. Juger une génération faite avec une fenêtre désalignée.

---

## Loi 5 — Une règle injectée n'est une règle que si elle survit à la vie

**Énoncé.** Une règle ne se câble pas avec une arête. Elle se câble en **trois
morceaux** — un détecteur d'antécédent, les arêtes entrée → nœud → sortie, une
ligne de sortie — et sa survie après la vie se **mesure**, elle ne se suppose
pas. Une règle qui n'est pas encore dans le câblage ne peut pas être révélée par
l'ablation : couper une arête concurrente ne fait pas apparaître une règle
absente.

**Preuve, trois mesures de S14.**

| Mesure | Résultat | Ce qu'elle établit |
|---|---|---|
| arêtes + détecteurs **sans** ligne de sortie | **0,0 %** de top-1 | la lecture d'un receveur neuf ignore le graphe : une arête seule est un câble débranché |
| injection seule (b) | 21,8 % | le squelette seul ne suffit pas |
| injection **puis** 600 pas (c) | **52,3 %** (contre 47,1 % pour la distillation seule) | la vie ajoute au squelette au lieu de l'effacer |
| style injecté, avant → après la vie | 21,5 % → **70,5 %** | la personnalité survit et se renforce quand le style est fréquent dans le corpus |

**Ce que la loi interdit.** Annoncer « règle injectée » après avoir posé des
arêtes sans tête de lecture. Croire qu'une ablation qui change la sortie prouve
que la bonne réponse était là : en S14, couper les cinq arêtes coupables fait
tomber le mauvais token de 0,836 à 0,0004, sans que le bon (0,002) apparaisse.

**Le code.** `scripts/lab/injecteur_regles.py::injecter` (les trois morceaux),
`scripts/lab/microscope.py::chirurgie` (cause vs corrélation),
`scripts/lab/s14_precision.py::chantier_conditions` (a/b/c, trois semences).

**La mesure qui la garde vivante.** `data/lab/s14/conditions.json` porte les
trois conditions, les trois semences et la survie du style ; un chiffre sans son
écart entre semences n'y est pas écrit.

---

## Extension de la loi 2 — la barrière juge aussi les professeurs

**Énoncé.** Un professeur synthétique passe la barrière avant tout entraînement
de receveur : masse couverte ≥ 0,9, entropie ≤ 1,0 nat, cross-entropy ≤ 0,35,
couverture = 1. Un professeur qui hésite ne peut pas révéler la perte du
traducteur, il la mélange à la sienne.

**Preuve.** Le professeur de règles S14 : masse 1,000, H 0,118, CE 0,111,
couverture 1,000 — accepté. Un professeur de type Qwen (masse 0,13, H 5,65)
aurait été refusé, et c'est précisément pour cela que S11 ne pouvait pas
conclure sur la perte.

**Le code.** `verificateur_materiau.py::mesurer_professeur`, `verdict_professeur`,
`barriere_professeur`.

---

## Loi 6 — un savoir de mémoire ne se valide pas sur une question qu'on ne peut pas déduire

**Énoncé.** Quand le matériau est une table de questions → réponses (une réponse
par question, aucune règle qui la produise), la perte de validation mesurée sur
des questions **jamais posées** n'est pas une mesure de généralisation : c'est
une erreur irréductible. Choisir le pas publié sur ce chiffre restaure un
cerveau sous-entraîné, et la perte annoncée est celle de l'arrêt précoce, pas
celle du matériau. Le pas d'arrêt doit venir du matériau que le cerveau doit
savoir, ou ne pas exister ; dans tous les cas le chiffre publié porte le pas
réellement utilisé.

**Preuve (S15, semence 1, même dépense, une seule variable).**

| Arrêt | Pas publié | top-1 paires | train | H |
|---|---|---|---|---|
| validation « familles tenues à part » | 200 / 600 | 19,5 % | 22,2 % | 4,45 |
| aucun (dernier pas) | 600 / 600 | **53,7 %** | **66,7 %** | **1,33** |

**Ce que la loi interdit.** Publier « le cerveau a échoué à apprendre le
corpus » quand c'est la règle d'arrêt qui l'a empêché d'apprendre. En S14 la
validation par familles tenues à part était juste, parce qu'une famille portait
une règle de deux tokens qui se généralise ; en S15 elle ne l'est plus, et le
même protocole devient un piège. Un protocole n'est pas vrai dans l'absolu : il
est vrai pour un matériau.

**Le code.** `scripts/lab/s15_vie.py::entrainer` (paramètre `arret`),
`chantier_arret` (les deux bras, trois semences).

---

## Loi 7 — un pourcentage porte le nom de sa tâche

**Énoncé.** Aucun taux publié dans ce dépôt ne sort sans le nom de la tâche
qu'il mesure. Deux compteurs qui ne mesurent pas la même tâche ne se comparent
pas, ne se somment pas et ne se remplacent pas : un chiffre excellent sur une
tâche ne prouve rien sur une autre, et **un chiffre sans tâche est un chiffre
qui ment par omission**.

**Preuve — trois compteurs, trois tâches, aucune contradiction.**

| Chiffre | Tâche | Ce qu'il mesure exactement |
|---|---|---|
| **16 357 / 16 357** (S22) | **continuation** | 16 357 décisions argmax + logits sur le flux du corpus S18 (9 649 tokens) : « quel token suit ce préfixe ? » |
| **53,7 %** (S15) | **conversation** | top-1 sur les 41 paires question → réponse du matériau S15 (14 tenues à part), H 1,33 |
| **40,4 %** (S11) | **prédiction de continuations** sur cible Qwen | top-3 sur 100 fenêtres de validation, cible = distribution de Qwen2.5-0.5B |
| **73,2 %** (S22, K3) | **rétention du posé sous vie** | 900 pas de vie après consolidation, sonde de 792 décisions |

Le 100 % de S22 et le 53,7 % de S15 ne se contredisent pas : le premier cerveau
n'a jamais eu à répondre à une question (aucune réponse n'était dans son
matériau), le second n'a jamais eu à reproduire 16 357 décisions. L'erreur que
cette loi interdit est exactement celle qui a coûté S22 : lire « 100 % » comme
« il sait répondre ».

**Le code qui la garde.** `scripts/lab/s22_comptoir.py::TACHES` est le registre ;
`nommer_taches` parcourt le comptoir avant écriture et lève `SystemExit` dès qu'un
bloc publie un taux (`pourcent`, `taux`, ou un flottant dans [0, 1]) sans tâche
déclarée. Le comptoir markdown publie la table des tâches, générée du même
registre — les deux ne peuvent pas diverger.

**Ce que la loi interdit.** Écrire « 100 % » sans dire 100 % de quoi. Comparer un
compteur de continuation à un compteur de conversation. Déclarer une régression
parce qu'un chiffre d'une autre tâche est plus bas. Retirer un chiffre d'une
tâche parce qu'un autre chiffre, plus flatteur, existe.

---

## Loi 8 — un savoir transmis ne devient une compétence que si la tâche a été vécue

**Énoncé.** Posséder les faits ne suffit pas à savoir s'en servir : une
compétence n'apparaît que si la **tâche elle-même** a été vécue, avec sa forme
d'entrée, sa forme de sortie et son juge. Transmettre un savoir sans transmettre
la tâche produit un système qui fait autre chose — et qui le fait très bien.

**Preuve — S22 contre S23, même cerveau, même matériau, deux tâches.**

| | S22 (continuation) | S23 (conversation) |
|---|---|---|
| ce qui est donné | un préfixe à continuer | une question étiquetée `[Q] ... [R]` |
| ce qui est mesuré | 16 357 décisions argmax + logits | paires question → réponse, par zone |
| résultat | **100 %** (copie exacte) | A-qr 100 % (copie) · B-qr 90,8 % · refus 100 % |
| tête seule (les poids) | — | **11,0 %** en A-qr, **3,4 %** en B-qr |

Le cerveau de S22 savait tout du corpus et ne savait pas répondre : personne ne
lui avait donné la tâche. En S23, la tâche est vécue (flux `[Q]/[R]`) et la
réponse est néanmoins portée par la table copiée et les règles énoncées, pas par
les poids — la loi ne dit donc pas « il suffit de vivre la tâche », elle dit
qu'on ne peut pas s'en passer.

**Le code.** `scripts/lab/s23_corpus.py` (le flux `[Q]/[R]`),
`scripts/lab/s23_cerveau.py` (`mesurer`, `juger` : chaque zone son chiffre, la
route de chaque tour publiée).

**Ce que la loi interdit.** Lire un 100 % de continuation comme « il sait
répondre ». Croire qu'un savoir transmis est une compétence disponible.
Attribuer à l'apprentissage ce qu'une règle énoncée a fait.

---

## Loi 9 — deux tâches, deux compteurs, jamais un chiffre unique

**Énoncé.** Un projet qui change de tâche publie **un compteur par tâche**, en
permanence, côte à côte. Aucun compteur n'est retiré parce qu'un autre est plus
flatteur, et aucun n'est présenté comme mesurant l'autre. La loi 7 interdisait le
chiffre sans tâche ; celle-ci interdit le **chiffre unique** qui résume des
tâches différentes.

**Preuve.** `data/lab/s23/COMPTOIR-S23.md` publie les deux lignes :

| tâche | chiffre |
|---|---|
| continuation (S22) | 16 357 / 16 357 |
| conversation (S23) | A-qr 100 % · B-qr 90,8 % · refus 100 % |

Les deux sont vrais en même temps. Le second n'annule pas le premier ; le
premier ne dispense pas du second.

**Le code.** `scripts/lab/s23_comptoir.py`, qui **réutilise**
`s22_comptoir.nommer_taches` au lieu de recopier la règle : une règle recopiée
est une règle qui divergera.

**Ce que la loi interdit.** Remplacer un compteur par un autre. Publier « 100 % »
sans dire de quelle tâche. Retirer un chiffre antérieur devenu moins flatteur.

---

## Loi 10 — le double copie le maître y compris ses erreurs ; le vivant les corrige

**Énoncé.** Une version qui doit être **fidèle** copie son maître mot pour mot,
y compris quand le maître se trompe. Une version qui doit être **juste** s'en
écarte et corrige. Les deux rôles ne se mélangent jamais dans une même version :
mélangés, ils produisent un système dont on ne sait plus s'il reproduit ou s'il
juge — et dont aucun chiffre n'est interprétable.

**Preuve — S24, les deux versions séparées.** Le point zéro copie les **25**
réponses du maître qui s'écartent du monde (12 A-qr vues, 11 B-qr, 2 tenues) et
obtient **298 / 298** mot-à-mot, routes `{"copie": 298}`. La version vivante,
qui n'a plus la copie, corrige **14** de ces 25 erreurs sur 75 occasions
(3 semences × 25), aux pas 300 / 600 / 900 — et se trompe le reste du temps
(76,2 % de réponses ni copie ni vérité). Les deux chiffres sont vrais en même
temps, dans deux versions distinctes.

**Le code.** `scripts/lab/s24_double.py` (l'ordre `copie → refus → règle →
tête`, la correction interdite) ; `scripts/lab/s24_vie.py` (la vie sur la
copie, la catégorie « changé et exact au monde »).

**Ce que la loi interdit.** Corriger le maître dans la version gelée. Appeler
« amélioration » un écart au maître sans dire de quel côté on veut être fidèle.
Présenter un système hybride comme s'il était l'un ou l'autre.

---

## Loi 11 — un point zéro gelé transforme la dérive en mesure

**Énoncé.** Sans référence gelée, le changement d'une version vivante n'est
qu'une perte ou un progrès raconté. Avec un point zéro **bit-exact et
rappelable**, chaque pas devient une mesure à trois issues : identique au point
zéro, changé et juste, changé et faux. La dérive cesse d'être subie ; elle est
publiée.

**Preuve — S24.** Les 298 questions sont reposées à la version vivante aux pas
0 / 100 / 300 / 600 / 900 : 6,6 % → 22,3 % identiques, 0,0 % → 1,6 % changés et
justes, 93,4 % → 76,2 % changés et faux. Le retour au point zéro redonne les
**298 réponses identiques une à une** et la même empreinte sha256
(`24ea8828…`, `0b5af032…`, `4df285ea…`) : la référence est réelle, pas
déclarative.

**Le code.** `data/lab/s24/point-zero/etat.json` (+ `--rappeler`),
`scripts/lab/s24_vie.py` (`classer`, `empreinte_reponses`).

**Ce que la loi interdit.** Comparer une version vivante à « avant » sans état
gelé. Publier une courbe de dérive dont le zéro a bougé. Appeler « progrès » un
changement que rien ne mesure.

---

## Loi 12 — la fidélité au pas zéro est binaire

**Énoncé.** Sur un corpus fini et défini, la fidélité n'est pas une moyenne :
c'est **298 / 298 ou rien**. Un écart n'est pas un pourcentage, c'est une ligne
à retravailler. Les moyennes (92,0 %, 90,8 %) décrivent une **généralisation**
— une autre question, une autre tâche — jamais une identité.

**Preuve — S23 contre S24, même matériau.** S23 publiait 92,0 % d'accord avec le
professeur et 90,8 % en B-qr : c'est une mesure de généralisation, utile pour un
correspondant. S24 publie **298 / 298**, routes `{"copie": 298}`, liste d'écarts
vide — et refuse de livrer dans le cas contraire (`SystemExit` avec la liste des
écarts). Les deux chiffres ne mesurent pas la même chose et ne se remplacent
pas (loi 9).

**Le code.** `scripts/lab/s24_double.py` (`juger`, verdict `livre` /
`refus de livraison`).

**Ce que la loi interdit.** Appeler « identique » un accord sémantique. Livrer
une version gelée avec des écarts connus. Remplacer la liste des écarts par un
taux.

---

## Loi 13 — on change la SOURCE avant de perfectionner la COPIE

**Énoncé.** Quand la copie plafonne, le défaut est presque toujours dans ce
qu'elle copie. Avant d'ajouter une couche au double, on change le maître (S25),
le corpus (N1) ou l'oracle (N2) — et on le mesure sur les mêmes questions.

**Preuve — S24 contre S25, mêmes questions.** Le double S24 était parfait sur
son oracle (298/298) et pourtant faible sur le monde : 273/298, 25 silences,
0/50 en raisonnement. Le corriger n'aurait rien donné : son oracle ne
contenait ni pièges ni raisonnement. En changeant la source — un maître 14×
plus gros, un corpus de 408 paires, un oracle régénéré — le même double sans
tête passe à 290/298, 1 silence, 47/50. Le gain vient de l'amont : +74 faits
de couverture, +94 points de raisonnement, **sans une ligne de copie en plus**.

**Le code.** `scripts/lab/s25_barriere.py` (l'embauche), `s25_corpus.py` (la
source), `s25_oracle.py` (le texte), `s25_double.py` (la copie).

**Ce que la loi interdit.** Perfectionner la copie d'un texte pauvre. Croire
qu'un 100 % d'identité prouve quelque chose sur le monde. Appeler « progrès »
un gain obtenu en changeant les questions.

---

## Loi 14 — un refus peut venir de la consigne, pas de l'élève

**Énoncé.** Avant de compter un échec comme une ignorance, on relit la consigne
qu'on a donnée. Une consigne qui interdit la forme de la réponse interdit la
réponse.

**Preuve — S25, deux fois.** La consigne S23 disait « sans phrase » : le maître
a refusé 12/12 des « pourquoi » et 9/12 des croisements — non par ignorance,
parce qu'une justification est une phrase. Reposés sous une consigne qui
l'autorise, les mêmes paires donnent 9/12 et 8/12. Même cause sur les sommes :
trois exemples au lieu de la table, 36 refus sur 91 ; table complète, 89/91. Et
un troisième défaut du même genre, côté mesure : « sont-ils » compté comme un
mot inconnu refusait 8 questions de raisonnement — le trait d'union sépare deux
mots.

**Le code.** `scripts/lab/s25_examen.py` (`SYSTEME_RAISONNEMENT`),
`s25_oracle.py` (`refaire`), `s25_double.py` / `s25_chat.py` (trait d'union).

**Ce que la loi interdit.** Publier un taux de refus comme un taux d'ignorance
sans avoir relu la consigne. Corriger la consigne en silence : chaque
repassage est publié, facturé dans sa propre phase, et l'oracle est re-scellé
avec les deux passages au dossier.

---

## Loi 15 — Un examen étanche mesure ce qui n'a jamais été vu

**Énoncé.** Une question dont la réponse a été copiée ne mesure pas le savoir :
elle mesure la copie. Un examen ne vaut que si chacune de ses questions est
absente du corpus d'entraînement et du relais du double.

**Preuve — S26.** 314 questions de l'examen comparées au savoir copié (473
lignes du relais S25, 5-grammes normalisés) : 0 collision. Et le résultat suit :
le DOUBLE, qui répond 473/473 sur son monde, fait 0/200, 0/91, 0/30, 0/33 et
0/149 sur l'examen. S'il avait récité, il aurait scoré ; il refuse.

**Le code.** `scripts/lab/s26_examen.py` (`etancheite`), `data/lab/s26/etancheite.json`.

**Ce que la loi interdit.** Compter un score élevé sur un corpus déjà vu comme
une compétence. Publier un examen sans la liste des collisions vérifiées.

---

## Loi 16 — Chaque score porte le nom de ce qui l'a gagné

**Énoncé.** Une réponse vient d'un organe : une table (copie, règle, calcul,
span) ou des poids (tête entraînée, modèle en consigne libre). Additionner les
deux dans un seul chiffre efface la seule information qui compte : qui a gagné.

**Preuve — S26.** Les mêmes candidats, le même examen, deux voies : PROF fait
70 % en conversation quand la fiche est fournie et 60 % sans ; 82 % en recherche
de texte avec le passage et 0 % sans ; QWEN-0.5 81 % contre 66 %, 55 % contre
0 %. Un chiffre unique aurait dit « 65 % » et n'aurait rien appris.

**Le code.** `scripts/lab/s26_juge.py` (`organes`, `cellule`), `tableau.md`.

**Ce que la loi interdit.** Remplir une case « — » par la performance de l'autre
voie. Publier un total sans la ventilation système/tête.

---

## Loi 17 — Le refus honnête n'est pas un échec, il est la frontière rendue visible

**Énoncé.** Un candidat qui dit « je ne sais pas » ne se trompe pas : il déclare
l'étendue de son savoir. Le compter comme une erreur, c'est préférer un
menteur confiant à un ignorant exact.

**Preuve — S26, E5.** Sur 149 questions sans contexte, PROF refuse 98 fois et
ne réussit que 5 (3 %) ; QWEN-0.5 refuse une fois et réussit 10 (7 %). Le petit
modèle « gagne » 5 points de plus en inventant, le gros perd en se taisant. Le
tableau publie les deux colonnes : réussites et refus.

**Le code.** `scripts/lab/s26_juge.py` (verdict `refus`, compté séparément).

**Ce que la loi interdit.** Additionner refus et erreurs dans un seul « échec ».
Classer un candidat sur le seul taux de réussite sans publier son taux de refus.

---

## Loi 18 — Le traducteur fidèle copie le maître AVEC sa bibliothèque : la paire ne suffit pas, le triplet fait la fidélité

**Énoncé.** Une réponse n'est pas un couple (question, réponse) : c'est un
triplet (question, fiche, réponse). Le même professeur, posé la même question,
répond « Vintra » quand la fiche du monde lui est fournie et « je ne sais pas »
quand elle ne l'est pas. Archiver la réponse sans la fiche, c'est croire que le
maître parle hors du monde — et rendre le double infidèle au moment précis où il
croit l'être le plus.

**Preuve — S27.** 1 418 triplets gelés, chacun avec la fiche réellement fournie :
la liste des connaissances pour le monde, la fiche des faits déclarés pour une
conversation, le passage pour une recherche de texte, **vide** pour les maths et
les questions libres. Sur l'examen S26, le double atteint le taux du professeur
sur les cinq épreuves (139/200, 85/91, 30/30, 27/33, 9/149) parce qu'il copie le
texte canonisé **avec** la fiche qui l'a produit. Et 20 % des items, exclus de
l'oracle par un split écrit avant la construction, ne peuvent être copiés : ils
sont relayés, comptés à part, versés après la mesure.

**Le code.** `scripts/lab/s27_oracle.py` (`libres`, `canoniser`, `pas_zero`),
`data/lab/s27/oracle_v2.json`, `data/lab/s27/gel-oracle-v2.json`.

**Ce que la loi interdit.** Archiver une réponse sans le contexte qui l'a
produite. Comparer deux réponses venues de fiches différentes. Compter comme
« su » ce qui n'a été obtenu qu'en fournissant le monde au modèle.

---

## Loi 19 — Un double qui grandit grandit par copie archivée, jamais par invention

**Énoncé.** La croissance d'un double se mesure en copies apprises, pas en
réponses générées. Une question inconnue ne reçoit pas une réponse inventée :
elle reçoit un appel au maître, dont la réponse est archivée avec son drapeau.
La courbe doit monter par la copie et reculer par le relais, sans que le refus
bouge.

**Preuve — S27.** Batterie fixe de 30 questions inconnues + 3 illisibles, quatre
mesures : 0 copie / 31 relais / 2 refus → 10 copies / 21 relais / 2 refus →
20 copies / 11 relais / 2 refus → 30 copies / 1 relais / 2 refus. La copie gagne
exactement les 10 questions révélées par session. Une première passe donnait
26 copies à zéro copie apprise : une entité absente de la table recevait le fait
d'une autre. La règle « pas d'entité nommée dans la table → pas de copie par le
sens » a été écrite, et 30 appels de re-mesure publiés **avant** d'être faits.

**Le code.** `scripts/lab/s27_double.py` (`croissance`),
`data/lab/s27/croissance.json`, `croissance-defaut-instrument.json`.

**Ce que la loi interdit.** Compter la réponse d'une autre entité comme une
copie. Grandir par génération et appeler cela un apprentissage. Cacher une
mesure fausse : elle reste au dossier, avec le défaut qui l'a produite.

---

## Loi 20 — Chaque réponse avoue son régime : copie ou relais-maître

**Énoncé.** Une réponse vient d'une bibliothèque gelée ou d'un appel au maître
vivant. Additionner les deux dans un même score efface la seule information qui
compte : qui a répondu, et à quel prix. Chaque réponse affiche donc son organe,
son régime et sa route ; une réponse qui coûte un appel le dit.

**Preuve — S27.** Le chat affiche trois étiquettes : `DOUBLE · copie ·
copie-exacte` pour un fait de l'oracle, `PROF-RELAIS · relais-maître ·
relais-vivant` pour une question inconnue, avec « 1 appel(s) au professeur pour
cette session ». La question complexe posée au chat a reçu une réponse du maître
qui **invente** (« Grayor est un personnage de fiction des Mondes de Poldark ») :
le chat ne la corrige pas, il affiche le régime — la phrase vient du maître, pas
de la bibliothèque. Sur l'examen, les cinq épreuves publient leurs régimes
(160/40, 73/18, 24/6, 26/7, 119/30) et les 101 items de test sont marqués
`apres_mesure`.

**Le code.** `scripts/lab/s27_chat.py`, `data/lab/s27/relais.json`,
`data/lab/s27/fidelite.json`, `mycelia/data/lab/s27/capture-chat-relais.png`.

**Ce que la loi interdit.** Afficher une réponse sans dire si elle a coûté un
appel. Mélanger copie et relais dans un chiffre unique. Faire passer une
invention du maître pour une connaissance du double.

---

## Loi 21 — Une règle n'est une capacité que refaite sur le jamais-vu

**Énoncé.** Une règle écrite en regardant le professeur ne prouve rien tant qu'elle
n'a pas refait le travail sur des problèmes qu'elle n'a jamais vus. La preuve se
pose **avant** : un seuil, un nombre, une graine, et l'étanchéité vérifiée. Une
règle qui n'atteint pas le seuil n'est pas une capacité : elle est publiée comme
échec, avec le chiffre qui l'a rejetée.

**Preuve — S28.** Les trois juges sont écrits avant le premier appel
(`data/lab/s28/juges.json`). Huit types examinés : sept énonçables, un déclaré
non énonçable (la reformulation libre — le professeur y réussit 100/100 et aucune
règle ne peut dire ce qui est « autrement »). Les sept règles refont **50/50 =
100 %** sur 50 problèmes jamais vus **par type**, soit 350/350, sans qu'une seule
question de test apparaisse dans les 100 problèmes d'extraction ni dans un
triplet. x = 7, y = 0, z = 1 : la part compilable de cette surface est 87,5 %.

**Le code.** `scripts/lab/s28_regles.py` (`addition_posee`, `soustraction_posee`,
`multiplication_posee`, `tri_bulles`, `suite_suivante`,
`verification_ligne_a_ligne`, `scan_candidats_verification`),
`data/lab/s28/juges_a.json`.

**Ce que la loi interdit.** Appeler « capacité » une règle vérifiée sur les
exemples qui l'ont fait écrire. Déclarer « non énonçable » sans le publier comme
un manque. Déplacer le seuil après la mesure.

---

## Loi 22 — Chaque triplet porte sa provenance ; le monde vérifie, le maître montre

**Énoncé.** Un corpus de connaissance ne vaut que si chaque ligne dit d'où elle
vient. Un triplet **montré** par le professeur et un triplet **étiqueté** par le
monde n'ont pas le même poids : l'un est un comportement observé, l'autre un fait
recalculé. Les deux se publient, séparément, avec le taux d'erreur du maître par
type. Un résultat faux du maître n'entre pas dans le corpus : il entre au dossier
des écarts, et il y reste.

**Preuve — S28.** 16 400 triplets, sceau `sha256 2c7b432f26978f66` : **1 271**
portent le texte du professeur (`provenance=prof-b1`), **15 129** sont étiquetés
par le monde (`monde-verifie`, `prof=null`). Taux d'écart du professeur publiés
par type : addition 4/150, soustraction 6/200, multiplication 8/250,
comparaison_tri 59/160, suites 9/150, code 10/75, texte 24/96, raisonnement
20/80. La révision de coût (75 s par appel mesurées, 43 appels au lieu de 388)
a été publiée **avant** la dépense.

**Le code.** `scripts/lab/s28_triplets.py`,
`data/lab/s28/{triplets.json,gel-triplets.json,volume-revise.json,ecarts-prof.json}`.

**Ce que la loi interdit.** Faire passer une étiquette du monde pour une réponse
du maître. Compter une réponse fausse du maître comme un triplet. Masquer un
écart en corrigeant le corpus sans le dire.

---

## Loi 23 — Le savoir peut vivre dans les poids ; un organe ne remplace pas le maître

**Énoncé.** Un comportement peut être consolidé dans des poids, sans règle ni
fiche : le maître montre, l'organe répète, l'erreur revient plus souvent au
tirage, et l'organe refait seul sur le jamais-vu. Mais un organe ainsi appris vaut
pour **ce qu'il a appris**. Un double qui n'a ni règle, ni triplet, ni relais pour
une épreuve refuse — et refuser n'est pas répondre.

**Preuve — S28.** Tête neuve (embeddings de chiffres 10×16 + 2 couches de 256,
101 064 paramètres), 10 000 additions distillées du professeur, 1 000 **jamais
vues** : **983/1000 = 98,3 %** en 7 s, 0 collision avec l'entraînement (courbe
publiée : 5 justes à l'époque 1, 360 à l'époque 5, 904 à l'époque 15). Le même
jour, le double **sans relais-maître** sur l'examen S26 : E1 0,81, E2 0,89,
E3 0,90, E4 0,81, E5 1,80 du PROF — trois épreuves sous le seuil, 0 relais,
101 items de test dont 0 relayés. Les points manquants sont exactement ceux que
S27 empruntait au maître (86 réponses en E1, 11 en E2, 5 en E4).

**Le code.** `scripts/lab/s28_tete.py`, `scripts/lab/s28_examen.py`,
`data/lab/s28/{tete.json,examen.json}`,
`mycelia/data/lab/s28/capture-chat-s28.png` (quatre origines affichées).

**Ce que la loi interdit.** Appeler « intelligence propre » une tête qui n'a
appris qu'un comportement. Comparer un double sans relais au maître vivant sans
dire que l'écart est le relais retiré. Compter un refus comme une réponse fausse :
c'est une frontière, et elle s'affiche.

---

## Loi 24 — Une réponse qui part avant la fin de la question est une réponse à une question qui n'a pas été posée

**Énoncé.** Une question se termine : par sa ponctuation, par un silence de
l'envoyeur, ou par sa décision explicite. Tant qu'elle n'est pas finie, le
système n'a rien à répondre — il n'a pas encore de question. Et ce qu'il envoie,
il doit le montrer : **la phrase envoyée s'affiche entière**, pas le champ en
cours de frappe.

**Preuve — S29.** Une phrase de 62 mots (391 caractères) tapée lettre par lettre
dans un champ qui envoyait sur chaque frappe : **391 requêtes, 391 réponses**,
chacune avant le dernier caractère (défaut n°7). Comme le serveur répond une
requête à la fois, l'attente perçue vaut « requêtes × temps d'une réponse » :
**105 s à 5 mots, 2 847 s à 100 mots** (défaut n°8). Le front corrigé (debounce
800 ms, envoi sur `? ! .`, bouton Forcer) envoie **une** requête, paie **un**
appel au maître, et affiche les 391 caractères reçus ; la même question posée
deux fois coûte **un seul** appel, la seconde étant servie du cache.

**Le code.** `scripts/lab/s29_chat.py`, `scripts/lab/s29_front.py`,
`data/lab/s29/{front-avant.json,front-apres.json}`,
`mycelia/data/lab/s29/capture-avant.png` (391 cartes) et `capture-apres.png`
(deux cartes, phrase entière).

**Ce que la loi interdit.** Compter les frappes comme des questions. Appeler
« réactif » un système qui répond à des fragments : il ne répond pas plus vite,
il répond à autre chose, et il fait payer chaque fragment. Cacher la phrase
envoyée derrière un champ qui a changé depuis.
## Loi 25 — Penser dès le premier mot et parler caractère par caractère : la réponse qui sort lentement n'est pas une réponse qui arrive tard — elle arrive toujours en premier

Une réponse qui n'est dite qu'une fois finie n'arrive pas « à la fin » : elle
arrive **en retard sur sa propre pensée**. Le maître produit son premier token en
0,9-1,9 s et son dernier en 8,7-14,9 s ; le canal qui attend le dernier ne gagne
rien et perd tout le reste.

**Ce qui a été mesuré (S29-FLUX).**

| | avant (réponse d'un bloc) | après (flux) |
|---|---|---|
| premier caractère, relais | 14 871 ms (temps total) | **915,5 ms** |
| surcoût du canal | — | **17,2 ms** |
| plus grand blanc du canal | 8 734-14 871 ms | **493,1 ms** |
| premier caractère, savoir local | 0,01-0,15 ms | **2,9 ms** (HTTP) |
| coût d'une phrase tapée (825 frappes) | 1 appel par fragment (S29) | **0 appel**, 1 à l'envoi |

**Le code.** `scripts/lab/s29_flux.py` (`Ecoute`, `Moteur`, serveur SSE),
`Prof.flux` dans `scripts/lab/s25_barriere.py`,
`data/lab/s29/{juges-flux.json,flux.json,flux-http.json}`,
`mycelia/data/lab/s29/capture-{1-frappe,2-flux-maitre,3-gel}.png`.

**Ce que la loi exige.** Que le premier mot de la question ouvre le premier mot
de la réponse. Que la réponse reculée soit effacée, comptée et remplacée — le
changement d'avis est visible, il n'est pas caché. Que le canal dise toujours
où il en est (écoute, recherche, le maître réfléchit, écrit). Qu'un blanc de plus
d'une seconde soit un défaut, pas une attente.

**Ce que la loi interdit.** Croire qu'un texte qui s'affiche vite est un texte
arrivé tôt : la vitesse d'affichage ne crée aucun token. Compter une réponse
reculée : elle n'a jamais appelé personne. Laisser le scribe retenir le
porte-voix — l'archive attend la fin, le premier caractère n'attend pas.

---

## Loi 26 — « 0 poids non déclaré » remplace « 0 octet téléchargé »

**Énoncé.** Un poids d'IA peut entrer dans Numenia seulement s'il est
**DÉCLARÉ**, **ISOLÉ** et **ABLATABLE**. L'ancienne loi « 0 octet de poids d'IA
téléchargé » devient « 0 poids NON DÉCLARÉ ». Le cœur S40 reste né localement et
verrouillé : jamais écrasé, jamais fusionné, hash inchangé. Le test de dilution
identitaire (8/8 après chaque greffe) est obligatoire pour toujours.

**Preuve — S48, acte fondateur.** L'ancienne formulation est conservée dans
`mycelia/verdicts_s40.md` et dans l'histoire de la page `/body`. Le manifeste
d'un organe porte nom, version, source, hash SHA-256, taille, licence et
étiquette loi 9. L'organe est un sensor ou un enseignant, jamais un cerveau.
La décision reste à la matière. L'orchestrateur choisit seulement s'il appelle
l'organe ; il n'écrit ni le cœur ni les moteurs.

**Le code qui la garde.** `data/lab/s48/acte-fondateur.md`,
`data/lab/s48/organs/manifest.json`, `mycelia/organs/` et la suite
`data/lab/s48/tests/suite_s48.py` (R1..R7).

**Le test qui la garde vivante.** T48-R1 vérifie l'ancienne et la nouvelle
formulation, la date et la ratification. T48-R2 vérifie le manifeste et la
barrière. T48-R4 vérifie l'identité 8/8 après greffe. Un poids sans manifeste
est refusé ; un organe sans ablation est refusé.

**Ce que la loi interdit.** Appeler « 0 octet » un système qui contient un poids
téléchargé. Télécharger sans hash, licence ou taille. Présenter un organe comme
le cerveau. Écrire dans le cœur S40. Remplacer le 8/8 par une moyenne.
