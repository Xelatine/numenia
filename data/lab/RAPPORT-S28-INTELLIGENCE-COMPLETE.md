# S28 — INTELLIGENCE COMPLÈTE : trois voies, trois juges

> « Toute l'intelligence du modèle soit traduite sur Numenia. » — la mission
> demandait trois voies **ordonnées**, chacune avec son juge **posé avant**, et la
> barrière sur la plus grosse dépense. Ce rapport rend les trois comptes, y compris
> ceux qui ne sont pas beaux.

## 0. Les trois juges, posés avant le premier appel

`data/lab/s28/juges.json` a été écrit avant toute dépense :

**voie A — généralisation sur 50 problèmes jamais vus** — 50 problemes par type generes par le monde avec une graine distincte de celle des 100 problemes d'extraction, et disjoints de tout triplet archive ; la regle seule repond, sans professeur.  
Seuil : 0.9. >= 90 % sur le jamais-vu = capacite traduite ; < 90 % = table deguisee, regle rejetee 

**voie B — la table retrouve le TYPE** — 20 % des triplets de procedure sont mis de cote AVANT l'index (split par sha256) ; on leur pose la question et on exige que l'index rende un triplet du meme type, puis que la regle du type redonne le resultat du professeur.  
Seuil : type 0.95, resultat 0.9.  

**voie B — l'examen S26 sans relais-maître** — l'examen S26 est repasse au double-v3 ; chaque epreuve publie son ratio au PROF et sa DECOMPOSITION : regle / triplet / copie-relais / relais-maitre / refus.  
Seuil : ratio 0.9. zero relais-maitre sur les types couverts par une regle ou un triplet 

**voie C — 1 000 additions jamais vues** — la tete est entrainee sur 10 000 additions dont les resultats sont ceux du PROF (distillation de comportement, repetition avec erreur corrigee) ; elle est testee sur 1 000 additions jamais vues.  
Seuil : 0.9. >= 90 % sur le jamais-vu = premier savoir dans les poids ; echec publie avec la courbe 

Barrière : `data/lab/s28/volume.json` publie **599 appels** et **16400 triplets** visés avant le premier appel. La plus grosse dépense du projet est la phase B.

---

## 1. Voie A — LA COMPILATION

### A1/A2. Les types, la réussite du professeur, et la règle écrite

| type | énonçable | le PROF réussit | règle sur 50 jamais vus | verdict |
|---|---|---|---|---|
| addition | oui | 100/100 | **50/50 = 100 %** | capacite traduite |
| soustraction | oui | 98/100 | **50/50 = 100 %** | capacite traduite |
| multiplication | oui | 99/100 | **50/50 = 100 %** | capacite traduite |
| comparaison_tri | oui | 61/100 | **50/50 = 100 %** | capacite traduite |
| suites | oui | 97/100 | **50/50 = 100 %** | capacite traduite |
| code | oui | 89/100 | **50/50 = 100 %** | capacite traduite |
| texte | oui | 100/100 | **50/50 = 100 %** | capacite traduite |
| reformulation | NON | 100/100 | — (aucune règle) | non énonçable par la voie A |

« Le PROF réussit » = 100 problèmes par type résolus par le maître, comparés au monde (le lot de texte a dû être republié, voir §5).

### A2. Les règles, en toutes lettres

**addition** — énonçable

REGLE. Pour additionner deux entiers, ecrire les deux nombres l'un sous l'autre, chiffre des unites aligne. Partir des unites et aller vers la gauche : a chaque colonne, additionner les deux chiffres et la retenue venant de la colonne de droite ; ecrire le chiffre des unites du total et retenir le chiffre des dizaines. La colonne la plus a gauche peut produire un chiffre supplementaire : il s'ecrit tel quel.

> Méthode observée chez le professeur : « Voici une méthode en 5 étapes pour résoudre ces problèmes d'addition : 1. Énumérez les deux nombres à ajouter. 2. Alignez les chiffres par colonnes (unités, dizaines, centaines). 3. Ajoutez les chiffres des unités. 4. Ajoutez les chiffres des dizaines. 5. Ajoutez les chiffres des centaines, en tenant compte d'éventuelles retenues. Cette méthode s'applique indifféremment aux trois problèmes donnés. »

**soustraction** — énonçable

REGLE. Pour soustraire b de a (a >= b), aligner les chiffres des unites. Partir des unites : si le chiffre du haut est inferieur a celui du bas, emprunter 1 a la colonne de gauche (qui perd 1) et ajouter 10 au chiffre du haut ; soustraire ; ecrire le chiffre obtenu. Continuer vers la gauche en ignorant les zeros de tete.

> Méthode observée chez le professeur : « Voici une méthode en 5 étapes maximum pour résoudre ces problèmes de soustraction : 1. Identifiez les nombres à soustraire (le minuend et le subtraend). 2. Alignez les nombres par leurs chiffres unités. 3. Soustrayez les chiffres unités. 4. Si nécessaire, soustrayez les chiffres des dizaines. 5. Si nécessaire, soustrayez les chiffres des centaines. Cette méthode s'applique indifféremment aux trois problèmes donnés. »

**multiplication** — énonçable

REGLE. Pour multiplier a par b, decomposer b en ses chiffres. Pour chaque chiffre de b, du plus a droite au plus a gauche, multiplier tous les chiffres de a par ce chiffre (avec retenue), ecrire le produit decale d'autant de zeros que la position du chiffre, puis additionner les produits partiels par la regle de l'addition posee.

> Méthode observée chez le professeur : « Voici une méthode en 5 étapes maximum pour résoudre ces problèmes de multiplication : 1. Identifiez les chiffres à multiplier. 2. Multipliez les chiffres par les unités. 3. Multipliez les chiffres par les dizaines. 4. Ajoutez les résultats des deux multiplications. 5. Placez correctement les décimales si nécessaire (mais pas ici, car ces problèmes sont entiers). Cette méthode peut être appliquée à chaque problème en  »

**comparaison_tri** — énonçable

REGLE. Pour comparer deux entiers, comparer d'abord le nombre de chiffres (le plus court est le plus petit) ; a longueur egale, comparer le premier chiffre de gauche a droite et s'arreter au premier qui differe. Pour trier une liste, repeter : parcourir la liste et echanger deux voisins mal ordonnes ; quand un parcours complet ne fait aucun echange, la liste est triee (tri a bulles).

> Méthode observée chez le professeur : « Voici une méthode en 5 étapes pour résoudre ce type de problème : 1. **Identifier le nombre de chiffres** : Comptez le nombre de chiffres de chaque nombre donné. 2. **Rechercher la régularité** : Analysez les nombres pour voir s'il y a une régularité ou un ordre particulier (par exemple, ordre croissant, décroissant, ou un ordre basé sur le nombre de chiffres). 3. **Examiner les exceptions** : Identifiez si certains  »

**suites** — énonçable

REGLE. Pour trouver le terme suivant d'une suite, calculer les differences entre termes consecutifs. Si elles sont toutes egales, la suite est arithmetique : le terme suivant est le dernier plus la difference. Sinon calculer les rapports entre termes consecutifs ; s'ils sont tous egaux, la suite est geometrique : le terme suivant est le dernier multiplie par le rapport. Si ni l'un ni l'autre, la regle ne conclut pas (refus).

> Méthode observée chez le professeur : « Voici une méthode en 5 étapes pour résoudre ce type de problème : 1. **Identifiez le type de séquence** : Déterminez s'il s'agit d'une suite arithmétique (différence constante entre les termes), géométrique (ratio constant entre les termes), ou une autre forme de suite. 2. **Calculez les différences ou les ratios** : Pour une suite arithmétique, calculez la différence entre chaque terme consécutif. Pour une suite géo »

**code** — énonçable

REGLE. Pour verifier un programme ligne par ligne, parcourir les lignes de haut en bas et appliquer quatre controles dans cet ordre : (1) la ligne appartient-elle a la grammaire (affectation, print(...), if/else/for/def termines par « : », return) ? (2) les parentheses et guillemets sont-ils equilibres ? (3) une ligne de bloc (if/else/for/def) porte-t-elle son deux-points ? (4) l'indentation est-elle un multiple de 4, et n'est-elle pas vide sous une ligne de bloc ? La PREMIERE ligne qui echoue est la ligne fautive ; si aucune n'echoue, la reponse est 0.

> Méthode observée chez le professeur : « Voici la méthode pour analyser ces problèmes en cinq étapes maximum : 1. Identifier la fonction `calcul` et ses paramètres. 2. Suivre l'exécution de la fonction en notant les modifications apportées aux variables. 3. Examiner la condition conditionnelle et son effet potentiel sur la variable. 4. Identifier la valeur finale de la variable avant le `return`. 5. Comprendre comment cette valeur est utilisée ou affichée e »

**texte** — énonçable

REGLE. Pour repondre a une question sur un texte : (1) SCANNER le texte et identifier l'entite nommee et la classe demandee (capitale, fleuve, langue, monnaie, population) par les mots de la question ; (2) retenir les candidats : les phrases qui contiennent l'entite ou son reprise (« son », « sa ») et un mot de la classe ; (3) VERIFIER que le candidat est bien de la classe demandee, puis recopier le groupe de mots qui suit le mot de classe jusqu'au point. Si aucun candidat ne passe la verification, refus.

> Méthode observée chez le professeur : « Voici la méthode pour résoudre ces types de problèmes en 5 étapes : 1. Identifiez le pays concerné : Dans tous les cas, il s'agit du pays Fenzelgal. 2. Relisez attentivement la phrase de contexte qui contient l'information demandée. 3. Localisez l'information pertinente dans la phrase : C'est généralement une phrase qui contient le nom du pays suivi d'une description. 4. Extrayez directement l'information demandée :  »

**reformulation** — non énonçable

PAS DE REGLE. Reformuler librement n'a pas de procedure finie : deux phrases differentes peuvent dire le meme fait, et l'espace des formulations n'est pas engendre par une regle dure. Une « regle » de reformulation serait une table de tournures deguisee, que le juge A3 rejetterait. Ce type est donc publie NON ENONÇABLE par la voie A ; il se traite par copie (voie B) ou par apprentissage (voie C).

> Méthode observée chez le professeur : « Voici une méthode pour résoudre ce type de problème en 5 étapes : 1. Identifier le motif ou la structure commune entre les phrases. 2. Analyser le lien entre les deux parties de chaque phrase. 3. Comprendre le type de relation qui existe entre les éléments mentionnés. 4. Formuler une hypothèse sur la nature de cette relation. 5. Tester cette hypothèse sur les phrases données pour vérifier sa validité. Cette méthode p »

### A3/A4. Le compte final

| | |
|---|---|
| capacités traduites (x) | **7** |
| échouées à la généralisation (y) | **0** |
| non énonçables (z) | **1** |
| surface examinée | 8 |
| part compilable de cette surface | **87.5 %** |

la somme x+y+z est la surface examinee, pas toute l'intelligence du professeur : le langage, le monde et la conversation ne sont pas dans cette liste

---

## 2. Voie B — LES TRIPLETS GÉNÉRALISÉS

### B1. Le corpus payé et vérifié

| type | visés | archivés | dont professeur | dont monde vérifié | test (20 %) |
|---|---|---|---|---|---|
| addition | 10000 | 10000 | 246 | 9754 | 2000 |
| soustraction | 1000 | 1000 | 294 | 706 | 200 |
| multiplication | 1000 | 1000 | 292 | 708 | 200 |
| comparaison_tri | 800 | 800 | 101 | 699 | 160 |
| suites | 800 | 800 | 141 | 659 | 160 |
| code | 400 | 400 | 65 | 335 | 80 |
| texte | 800 | 800 | 72 | 728 | 160 |
| raisonnement | 1600 | 1600 | 60 | 1540 | 320 |

Total : **16400 triplets**, dont **1271** portent le texte du professeur et **15129** sont étiquetés par le monde (vérifiables sans modèle). Sceau : `sha256 2c7b432f26978f66`.

**Révision de coût, publiée avant dépense** (`volume-revise.json`) : 50 additions par appel = 75 s mesurées ; 200 appels = 4 h 10. Le professeur montre un échantillon plafonné par type (quota 43 appels), le monde étiquette le reste ; chaque triplet du monde porte `provenance=monde-verifie`, `prof=null`.

Réponses du professeur qui ne portent pas un triplet (résultat faux ou lot mal formé), par type : addition 4/150, soustraction 6/200, multiplication 8/250, comparaison_tri 59/160, suites 9/150, code 10/75, texte 24/96, raisonnement 20/80

### B2. La table inversée étendue (mots-clés + TYPE)

| | |
|---|---|
| triplets indexés (80 %) | 13120 |
| triplets de test (20 %), jamais indexés | 3280 |
| type retrouvé sur le test | **3280/3280 = 100.0 %** (seuil 95 %) |
| la règle du type redonne le résultat du professeur | **2960/3280 = 90.2 %** (seuil 90 %) |

| type | test | type retrouvé | règle = professeur |
|---|---|---|---|
| addition | 2000 | 2000 (100 %) | 2000 (100 %) |
| soustraction | 200 | 200 (100 %) | 200 (100 %) |
| multiplication | 200 | 200 (100 %) | 200 (100 %) |
| comparaison_tri | 160 | 160 (100 %) | 160 (100 %) |
| suites | 160 | 160 (100 %) | 160 (100 %) |
| code | 80 | 80 (100 %) | 80 (100 %) |
| texte | 160 | 160 (100 %) | 160 (100 %) |
| raisonnement | 320 | 320 (100 %) | — (schéma identifié seulement) |

### B3. L'examen S26 repassé, origines affichées

| épreuve | n | S28 | PROF | ratio | écart | S27 | gain | objectif |
|---|---|---|---|---|---|---|---|---|
| E1 conversation longue | 200 | 112/200 = 56.0 % | 139/200 = 69.5 % | 0.81 | -13.5 pt | 139/200 | -27 | NON ATTEINT |
| E2 maths reelles | 91 | 76/91 = 83.5 % | 85/91 = 93.4 % | 0.89 | -9.9 pt | 85/91 | -9 | NON ATTEINT |
| E3 code execute | 30 | 27/30 = 90.0 % | 30/30 = 100.0 % | 0.90 | -10.0 pt | 30/30 | -3 | atteint |
| E4 recherche dans un texte | 33 | 22/33 = 66.7 % | 27/33 = 81.8 % | 0.81 | -15.2 pt | 27/33 | -5 | NON ATTEINT |
| E5 question libre | 149 | 9/149 = 6.0 % | 5/149 = 3.4 % | 1.80 | +2.7 pt | 9/149 | +0 | atteint |

| épreuve | RÈGLE | TRIPLET | TÊTE | RELAIS | REFUS |
|---|---|---|---|---|---|
| E1 | 0 | 160 | 0 | 0 | 40 |
| E2 | 34 | 46 | 0 | 0 | 11 |
| E3 | 0 | 27 | 0 | 0 | 3 |
| E4 | 7 | 21 | 0 | 0 | 5 |
| E5 | 0 | 134 | 0 | 0 | 15 |

Items de test : 101, dont **0** relayés au maître vivant. Étanchéité : 0 item(s) de test dans l'oracle S28, 0 dans l'archive S27, 0 question(s) répétée(s) avec une autre fiche.

**Pourquoi les points manquent.** S27 mesurait avec le maître vivant sous la main ; S28 refuse au lieu de relayer, et les points manquants sont exactement ceux que S27 empruntait au maître : E1 perd 86 réponses (40 refus de frontière et 46 copies exactes d'archives dont la réponse archivée était déjà un refus — copier fidèlement un « je ne sais pas » ne vaut pas une réponse), E2 en perd 11, E4 en perd 5. Le corpus S28 ne couvre pas la conversation longue : il couvre huit types de procédure.

Verdict : **fidelite NON atteinte** (ratio minimum 0.81).

---

## 3. Voie C — LA CONSOLIDATION (le mur, ouvert)

**Prémisse corrigée.** La mission cite « la preuve S22 que l'addition dans les poids est possible ». L'archive S22 dit le contraire : l'addition y était une **règle** (`MoteurArithmetique`, 0 paramètre plastique), et le rapport S22 écrit « il n'est pas dans les poids ». C2 est donc le premier essai réel.

**L'organe.** tete NEUVE (embeddings de chiffres 10x16 + 2 couches de 256 + sortie 40) : ce n'est pas la tete du cerveau transcrit S21 — 101064 paramètres.

**Le protocole.** les exemples faux reviennent 5 fois au tirage suivant ; 10000 additions d'entraînement, 1000 de test (graine 4000, 0 collision).

| époque | justes sur 1 000 jamais vues | taux | faux à l'entraînement |
|---|---|---|---|
| 1 | 5 | 0.5 % | 9943 |
| 2 | 11 | 1.1 % | 9812 |
| 3 | 49 | 4.9 % | 9231 |
| 5 | 360 | 36.0 % | 6091 |
| 8 | 558 | 55.8 % | 3967 |
| 10 | 598 | 59.8 % | 3260 |
| 15 | 904 | 90.4 % | 346 |
| 20 | 971 | 97.1 % | 31 |
| 25 | 982 | 98.2 % | 3 |
| 30 | 983 | 98.3 % | 1 |

**Verdict : premier savoir dans les poids : 983/1000** (seuil 90 %, 7 s).

---

## 4. Les quatre origines (C3)

Chaque réponse du chat porte son origine : `RÈGLE` compilée, `TRIPLET` copié, `TÊTE` apprise, `RELAIS` maître. La même addition peut être demandée aux deux voies : `auto` répond par la règle, `tête` par les poids — même question, deux origines, jamais confondues.

![chat S28](mycelia/data/lab/s28/capture-chat-s28.png)

---

## 5. Les défauts d'instrument (publiés, jamais effacés)

**1. A2, type texte** — un lot de 24 questions sur un passage a rendu 0 ligne numerotee (24 items non parses). Coût : 2 appels, 48 items, 0 reponse utilisable. Cause : la consigne de format etait au bas du message et faible ; le maitre a repondu en texte libre. Correction : phase s28_a2_texte publiee avant depense : 12 questions par appel, format impose en tete (1. <mots> ... n. <mots>), texte brut archive, arret automatique si le premier lot est muet. 100/100 exacts sur les 100 questions de texte

**2. B1, debit du professeur** — 50 additions par appel = 75 s (mesure : 2 appels en 150 s) ; les 10 000 additions payees auraient coute 4 h 10, et les autres types 2 h 40. Coût : aucun appel perdu : la mesure a ete faite sur 2 lots de la phase publiee. Cause : 7 B sur CPU : ~400 tokens generes par appel a ~5,5 tokens/s. Correction : volume revise publie AVANT la depense (volume-revise.json) : le professeur montre un echantillon plafonne par type (5-12 appels), le reste du corpus est etiquete par le MONDE, chaque triplet portant provenance=monde-verifie et prof=null. corpus inchange a 16 400 triplets ; 52 appels plafonnes au lieu de 388

**3. B1, identifiants** — le compteur d'identifiants repartait a zero a chaque lot : 246 triplets d'addition pour 50 identifiants uniques. Coût : aucun appel ; aucune donnee perdue. Cause : l'index etait calcule par lot au lieu d'un compteur unique. Correction : compteur unique dans b1, renumeration des 246 triplets existants (10 000 apres remplissage), verification d'unicite publiee. 

**4. B1, quota** — le quota paye comparait un nombre d'ENREGISTREMENTS a un nombre d'APPELS : l'addition s'est arretee apres 5 appels au lieu de 12. Coût : 7 appels d'addition non depenses (le budget reste publie et non consomme). Cause : payes = nombre de triplets prof-b1, n_pay = (quota - payes) * lot. Correction : defaut publie tel quel ; effet = moins d'appels, jamais plus ; le corpus est complete par le monde. 

**5. B1, premier appel du type code** — le premier appel paye du type code (25 programmes, 250 tokens demandes) a bloque et leve TimeoutError apres 600 s (delai de _post) ; le processus B1 est mort avant d'ecrire un triplet. Coût : 1 appel reellement consomme par le serveur, 0 compte a la barriere (le compteur s'ecrit APRES la reponse : un appel perdu n'est pas un appel facture ici, et c'est une sous-estimation publiee). Cause : non etablie : ni la taille du prompt (3 886 caracteres, ~1 200 tokens) ni le nombre de tokens demandes (250, soit ~45 s a 5,5 tokens/s) n'expliquent 600 s ; la machine avait ~1 Go de memoire virtuelle libre (le 7 B charge en entier sur CPU). Correction : relance par type (b1 --types code,texte,raisonnement), resumable : le corpus deja ecrit est relu, seuls les lots absents sont payes ; aucun reglage de delai touche. les 11 appels restants ont abouti ; code 3 appels (10 ecartes sur 75), texte 4 appels (24 ecartes sur 96), raisonnement 4 appels (20 ecartes sur 80) ; les ecartes sont publies dans ecarts-prof.json, le corpus comble par le monde jusqu'au volume publie (16 400)

**6. B1, compteur des reponses vues** — le compteur `vus` n'etait incremente que pour les lots qui portaient au moins un ecart : pour le type texte, 1 113 reponses payees apparaissent comme 48 vues au lieu de 96, et le taux d'ecart est surestime. Coût : aucun appel ; aucune donnee perdue. Cause : le bloc de comptage est ecrit dans la branche `if ecartes:` de b1. Correction : comptes corriges depuis le journal (lot x appels payes) : texte 96 vues pour 24 ecartes (les deux lots sans ecart ne comptaient pas) ; les autres types etaient exacts. taux d'ecart du professeur par type, publies tels quels : addition 4/150, soustraction 6/200, multiplication 8/250, tri 59/160, suites 9/150, code 10/75, texte 24/96, raisonnement 20/80

---

## 6. Ce que cette session ne prouve pas

- **Le raisonnement n'est pas compilé.** Aucun des huit types examinés n'est un raisonnement ouvert ; les 1 600 triplets de raisonnement sont une table de schémas fermés, pas une capacité de raisonner sur des prémisses nouvelles. B2 mesure l'identification du schéma, pas la déduction.
- **Le langage n'est pas compilé.** Conversation (E1) et reformulation (E5) restent des copies ; E5 reste à 9/149, comme en S27, et le rapport ne l'embellit pas.
- **La tête est un organe neuf**, pas la tête du cerveau transcrit ; elle apprend l'addition, un comportement, et rien d'autre.
- **Une copie d'archive n'est pas un appel**, mais elle a été payée une fois : la décomposition sépare `TRIPLET` de `RELAIS`, elle ne prétend pas que tout est gratuit.
- **Le corpus de B est majoritairement étiqueté par le monde** (révision de coût publiée) : c'est une table vérifiée, pas un dialogue avec le maître sur 16 400 items.

