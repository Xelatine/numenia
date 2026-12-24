# S65 — Projet Numenia : la vérification totale — audit indépendant de la naissance (S64)

**Session** : S65 · **Date** : 2026-12-24T19:11:47+00:00 · **Base auditée** : S64 `ddb47ff` · **origin/main** : `d53b8bd` (aucun push) · **S64 non modifiée** · **100 % hors ligne**.

S65 ne répare rien : elle vérifie, publie et propose. Chaque contrôle a été re-testé par une méthode différente de celle de S64 (instrumentation, contre-test, sondes externes, comparaison de hash, inspection visuelle sur captures de la fenêtre réelle). Les méthodes qui ré-utiliseraient la relecture du même code sont comptées comme non faites ; les limites de méthode sont publiées.

**Décompte global** : 62 contrôles — **13 ÉCHECS**, **10 DETTES**, **39 PASS**.

| Partie | PASS | ÉCHEC | DETTE |
|---|---:|---:|---:|
| Partie A | 6 | 3 | 3 |
| Partie B | 6 | 2 | 0 |
| Partie C | 7 | 2 | 3 |
| Partie D | 9 | 2 | 0 |
| Partie E | 1 | 4 | 4 |
| Partie F | 4 | 0 | 0 |
| Contraintes dures | 6 | 0 | 0 |
| **Total** | **39** | **13** | **10** |

---

## 1. ÉCHECS ET FAILLES — publiés en premier

13 échec(s) publié(s), classé(s) par gravité décroissante. Aucun n'est enfoui, aucun n'est maquillé.

### A1-04 — Les 4 interfaces (RECOMPENSE/URGENCE/NOUVEAUTE/LIEN) et les axes/energie ont un effet comportemental mesurable

- **Source** : Partie A · **Statut** : ECHEC · **Gravité** : majeur
- **Méthode indépendante** : Instrumentation : application de chaque interface a intensite 1.0 sur le profil calme, puis generation reelle d'une reponse ; mutation des 4 axes a 1.0 et de l'energie a 0.0 sans changer le nom ; comparaison textuelle.

**Preuve** :

```
les 4 interfaces et les axes/energie sont DECORATIFS : etat_voix() ne lit que le nom du profil, jamais les axes ni l'energie ; la sortie reste identique au calme dans les 5 cas
{"interfaces": {"RECOMPENSE": {"trace": {"interface": "RECOMPENSE", "intensite": 1.0}, "nom_apres": "calme", "axes_apres": {"recompense": 0.55, "urgence": 0.0, "nouveaute": 0.2, "lien": 0.3}, "etat_voix_apres": "calme", "identique_a_calme": true, "reponse": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement."}, "URGENCE": {"trace": {"interface": "URGENCE", "intensite": 1.0}, "nom_apres": "calme", "axes_apres": {"recompense": 0.1, "urgence": 0.5, "nouveaute": 0.2, "lien": 0.3}, "etat_voix_apres": "calme", "identique_a_calme": true, "reponse": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement."}, "NOUVEAUTE": {"trace": {"interface": "NOUVEAUTE", "intensite": 1.0}, "nom_apres": "calme", "axes_apres": {"recompense": 0.1, "urgence": 0.0, "nouveaute": 0.6, "lien": 0.3}, "etat_voix_apres": "calme", "identique_a_calme": true, "reponse": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement."}, "LIEN": {"trace": {"interface": "LIEN", "intensite": 1.0}, "nom_apres": "calme", "axes_apres": {"recompense": 0.1, "urgence": 0.0, "nouveaute": 0.2, "lien": 0.65}, "etat_voix_apres": "calme", "identique_a_calme": true, "reponse": "Je suis Numenia, c […]
```

- **Correctif proposé (non appliqué)** : Calculer l'etat de voix depuis les axes/energie (ou d'une matrice de transition), puis tester interface -> changement de sortie ; sinon declarer les interfaces non branchees.

### B1-08 — L'application graphique ne consomme pas le filtre de rendu publie

- **Source** : Partie B · **Statut** : ECHEC · **Gravité** : majeur
- **Méthode indépendante** : Recherche independante des symboles du rendu dans le source de scripts/numenia_app.py ; l'app n'importe ni s64_rendu ni la table.

**Preuve** :

```
aucun ecran de l'app n'affiche de reponse passee par le rendu ecrit : le masque p****n et la citation exacte sont observables uniquement en CLI ; ver aussi Partie E
{"app": {"s64_rendu": false, "appliquer_rendu": false, "rendre_pour_affichage": false, "citation": false, "p****n": false}}
```

- **Correctif proposé (non appliqué)** : Brancher la table de rendu sur le chemin d'affichage des reponses dans l'app (derniere couche) ou publier que le filtre est CLI seulement.

### C2-01 — Biographie : chaque souvenir fonde recalcule son hash (ligne source et journal cite S61/S62/S64)

- **Source** : Partie C · **Statut** : ECHEC · **Gravité** : majeur
- **Méthode indépendante** : Recalcul independant sha256 de chaque ligne brute du journal et comparaison etiquette/evenement/date/session ; recalcul independant du sha256 de chaque journal cite dans bio.sources (S61, S62, S64).

**Preuve** :

```
les 39 chapitres ont des hashes de ligne valides ; le hash du journal S64 cite dans bio.sources est perime (1d3b49a1... cite, da071e20... recalcule) ; S61 et S62 concordent
{"n_chapitres": 39, "erreurs_lignes": [], "sources_journaux": [{"session": "S61", "fichier": "data/lab/s61/journal.jsonl", "cite": "2a2ae92dfe20eb4ea551938fc10056f6504b7362525caf9090148ec211a11186", "recalcule": "2a2ae92dfe20eb4ea551938fc10056f6504b7362525caf9090148ec211a11186", "match": true, "n_lignes_cite": 21, "n_lignes_reel": 21}, {"session": "S62", "fichier": "data/lab/s62/journal.jsonl", "cite": "c61699ffc81cbd392a98cccce11ae4fa133493a7115a659ee20381dd41f3e0db", "recalcule": "c61699ffc81cbd392a98cccce11ae4fa133493a7115a659ee20381dd41f3e0db", "match": true, "n_lignes_cite": 33, "n_lignes_reel": 33}, {"session": "S64", "fichier": "data/lab/s64/journal.jsonl", "cite": "1d3b49a1176c66092f95d6cb6b0247a3105ff8e4945758707b0bd549239fef0d", "recalcule": "da071e20e12c49cd50d875c94911558f0ca82db6697bb68f0674439a9799845d", "match": false, "n_lignes_cite": 13, "n_lignes_reel": 13}]}
```

- **Correctif proposé (non appliqué)** : Reconstruire la biographie apres le dernier rapport et ne plus modifier le journal S64 apres construction, ou cesser de citer un hash de journal vivant.

### C2-03 — Reponse a « raconte-moi ta naissance » : dates, verdicts et chiffres (95.83 %, 91.67 %, fusion 1.0, 0.012 s) conformes aux journaux

- **Source** : Partie C · **Statut** : ECHEC · **Gravité** : majeur
- **Méthode indépendante** : Appel direct de la voix et sous-processus CLI sur la question exacte ; comparaison aux journaux S61/S62/S64 et recherche de 0.012 dans les artefacts S62 ; verification du recit long de biographie.

**Preuve** :

```
la reponse directe de Numenia ne cite aucun des 4 chiffres ni les dates/verdicts (gabarit histoire generique) ; le recit long de biographie cite 95.83, 91.67 et 1.0 mais pas 0.012 ; 0.012 figure bien dans le journal S62 (champ extra.duree_dissection_s de l'evenement de reprise du refus gr00t) et dans les artefacts S62
{"reponse_voix": "Je suis Numenia. Mon histoire est dans mon journal : S37, S38, S39, S61, S62, S64. Je le dis simplement.", "reponse_cli": "Je suis Numenia. Mon histoire est dans mon journal : S37, S38, S39, S61, S62, S64. Je le dis simplement.", "present_voix": {"95.83": false, "91.67": false, "1.0": false, "0.012": false}, "present_cli": {"95.83": false, "91.67": false, "1.0": false, "0.012": false}, "present_recit_biographie": {"95.83": true, "91.67": true, "1.0": true, "0.012": false}, "date_presente_voix": false, "verdicts_presents_voix": false, "0.012_dans_journal_s62": true, "0.012_dans_artefacts_s62": ["data/lab/s62/journal.jsonl", "data/lab/s62/loi9.jsonl", "data/lab/s62/rapport.md", "data/lab/s62/reprise_log.txt", "data/lab/s62/verdicts.json", "data/lab/s62/verifications.json", "data/lab/s62/organes/s50__gr00t-n1.6-3b.json", "data/lab/s62/organes/s50__gr00t-n1.6-3b.md", "data/lab/s62/reprise/synthese.json"]}
```

- **Correctif proposé (non appliqué)** : Faire repondre Numenia a « raconte-moi ta naissance » depuis le recit de biographie (sourcee), et ajouter 0.012 s (present dans le journal S62, extra.duree_dissection_s, et les artefacts S62) au recit de biographie.

### E1-02 — Les ecrans etat interne/chimie (7 profils) et biographie (narratif + sources) existent dans l'app

- **Source** : Partie E · **Statut** : ECHEC · **Gravité** : majeure
- **Méthode indépendante** : Inventaire de l'ordre reel des ecrans (ApplicationPC.ORDRE), des titres et des widgets ; aucun ecran chimie/etat interne/biographie dans l'app.

**Preuve** :

```
L'app S64 a 8 ecrans : organes, objectifs, fusion, journal, api, parler, mouvements, constructeur. Aucun ecran chimie/etat interne ni biographie.
{"ordre_reel": ["organes", "objectifs", "fusion", "journal", "api", "parler", "mouvements", "constructeur"], "titres": {"organes": "ORGANES — fiches, verdicts d'égalité, greffe", "objectifs": "OBJECTIFS — l'agent propose, l'opérateur valide", "fusion": "FUSION — vérité du corps entier", "journal": "JOURNAL — la vie de Numenia en continu (loi 9)", "api": "API — service local Numenia (127.0.0.1, jeton, CORS fermé)", "parler": "PARLER — synthèse vocale locale (Piper) et écoute (Parakeet)", "mouvements": "MOUVEMENTS — phrases → commandes numenia.act → simulation", "constructeur": "CONSTRUCTEUR — la fiche de celui qui m'a construite (locale, scellée)"}, "absents": ["chimie", "etat_interne", "biographie"]}
```

- **Correctif proposé (non appliqué)** : Ajouter une session dediee : ecran d'etat interne/chimie (7 profils, valeurs, bascule) et ecran biographie (narratif + sources hashées).

### E1-03 — Basculer un profil chimique depuis l'app produit un effet attendu, constate visuellement

- **Source** : Partie E · **Statut** : ECHEC · **Gravité** : majeure
- **Méthode indépendante** : Recherche dans tous les widgets reels (boutons, labels, champs, arbres) des mots chimie/profil ; lecture des imports de l'app ; inspection visuelle des 8 ecrans.

**Preuve** :

```
Aucun controle, bouton ou menu de bascule de profil chimique ; l'app n'importe pas s64_chimie.
{"imports_s64_app": ["import s64_constructeur as CONS  # noqa: E402"], "occurrences_mots_cles": {"chimie": {"boutons": 0, "labels": 0}, "profil": {"boutons": 0, "labels": 0}, "citation": {"boutons": 0, "labels": 0}, "biographie": {"boutons": 0, "labels": 0}, "filtre": {"boutons": 0, "labels": 0}, "putain": {"boutons": 0, "labels": 0}, "p n": {"boutons": 0, "labels": 0}, "brut": {"boutons": 0, "labels": 0}, "raconte": {"boutons": 0, "labels": 0}, "naissance": {"boutons": 0, "labels": 0}, "etat interne": {"boutons": 0, "labels": 0}, "demander": {"boutons": 0, "labels": 0}}, "boutons_cles": ["PARLER", "ajouter hypothèse (HYPOTHÈSE)", "confirmer l'hypothèse", "corriger la ligne", "parler (synthèse + lecture)"], "interaction_visuelle": {"faisable": false, "detail": "Aucun widget, bouton, menu ou ecran de profils chimiques dans l'app ; l'app n'importe pas s64_chimie."}}
```

- **Correctif proposé (non appliqué)** : Exposer les 7 profils dans un ecran dedie avec selecteur et journaliser le profil actif (session dediee).

### E1-04 — Demander une citation exacte depuis l'app produit l'affichage du mot entier entre guillemets

- **Source** : Partie E · **Statut** : ECHEC · **Gravité** : majeure
- **Méthode indépendante** : Inventaire de tous les widgets (recherche citation, demander, reponse) ; imports reels de l'app ; inspection visuelle de l'ecran PARLER (seul ecran texte) et du JOURNAL.

**Preuve** :

```
Aucun bouton, champ ou dialogue de citation exacte ; l'app n'importe pas s64_rendu ; PARLER ne fait que synthese vocale et historique TTS.
{"imports_s64_app": ["import s64_constructeur as CONS  # noqa: E402"], "occurrences_mots_cles": {"chimie": {"boutons": 0, "labels": 0}, "profil": {"boutons": 0, "labels": 0}, "citation": {"boutons": 0, "labels": 0}, "biographie": {"boutons": 0, "labels": 0}, "filtre": {"boutons": 0, "labels": 0}, "putain": {"boutons": 0, "labels": 0}, "p n": {"boutons": 0, "labels": 0}, "brut": {"boutons": 0, "labels": 0}, "raconte": {"boutons": 0, "labels": 0}, "naissance": {"boutons": 0, "labels": 0}, "etat interne": {"boutons": 0, "labels": 0}, "demander": {"boutons": 0, "labels": 0}}, "boutons_cles": ["PARLER", "ajouter hypothèse (HYPOTHÈSE)", "confirmer l'hypothèse", "corriger la ligne", "parler (synthèse + lecture)"], "interaction_visuelle": {"faisable": false, "detail": "Aucun widget, bouton ou champ de dialogue/citation dans l'app ; l'app n'importe pas s64_rendu."}}
```

- **Correctif proposé (non appliqué)** : Brancher s64_rendu et un ecran de dialogue/citation dans l'app (session dediee).

### E1-05 — Le rendu du filtre est visible a l'ecran : mot masque p****n dans les reponses et citation exacte avec le mot entier

- **Source** : Partie E · **Statut** : ECHEC · **Gravité** : majeure
- **Méthode indépendante** : Inspection visuelle des 9 captures ; inventaire des widgets cherchant putain/p****n/filtre/brut/reponse ; lecture des imports de l'app.

**Preuve** :

```
Aucune reponse de Numenia n'est affichee dans l'app ; aucun affichage de p****n ni de citation n'existe a l'ecran. Le filtre n'est branche que dans la CLI (Partie B).
{"imports_s64_app": ["import s64_constructeur as CONS  # noqa: E402"], "occurrences_mots_cles": {"chimie": {"boutons": 0, "labels": 0}, "profil": {"boutons": 0, "labels": 0}, "citation": {"boutons": 0, "labels": 0}, "biographie": {"boutons": 0, "labels": 0}, "filtre": {"boutons": 0, "labels": 0}, "putain": {"boutons": 0, "labels": 0}, "p n": {"boutons": 0, "labels": 0}, "brut": {"boutons": 0, "labels": 0}, "raconte": {"boutons": 0, "labels": 0}, "naissance": {"boutons": 0, "labels": 0}, "etat interne": {"boutons": 0, "labels": 0}, "demander": {"boutons": 0, "labels": 0}}, "interaction_visuelle": {"visible": false, "detail": "Aucune reponse de Numenia affichee a l'ecran : impossible de voir p****n ou le mot entier en citation dans l'app ; le seul ecran texte est PARLER (TTS) et JOURNAL (journal S62)."}}
```

- **Correctif proposé (non appliqué)** : Integrer l'affichage des reponses filterees et de la citation exacte dans l'app, avec le mode brut de l'operateur (session dediee).

### A1-02 — Chaque profil declare un declencheur et une dynamique dans son schema

- **Source** : Partie A · **Statut** : ECHEC · **Gravité** : moyen
- **Méthode indépendante** : Inspection des cles reelles de chaque profil dans data/lab/s64/chimie/profils.json (independamment de s64_chimie.py).

**Preuve** :

```
aucun champ declencheur/dynamique : seule une description en prose existe
{"cles_par_profil": {"calme": ["axes", "description", "energie", "etat_voix"], "recompense": ["axes", "description", "energie", "etat_voix"], "urgence": ["axes", "description", "energie", "etat_voix"], "nouveaute": ["axes", "description", "energie", "etat_voix"], "lien": ["axes", "description", "energie", "etat_voix"], "fatigue": ["axes", "description", "energie", "etat_voix"], "erreur": ["axes", "description", "energie", "etat_voix"]}, "avec_declencheur": [], "avec_dynamique": []}
```

- **Correctif proposé (non appliqué)** : Ajouter a chaque profil deux champs explicites declencheur et dynamique, ou declarer que la description tient lieu de contrat.

### A1-06 — Cas non prevu — profils simultanes : la chimie survit ou le signale

- **Source** : Partie A · **Statut** : ECHEC · **Gravité** : moyen
- **Méthode indépendante** : Injection de deux profils simultanes : (1) nom inconnu + axes urgence/nouveaute eleves ; (2) nom urgence + axe nouveaute eleve ; observation de l'etat, de la sortie et de l'evaluation d'identite.

**Preuve** :

```
aucun melange n'est calcule : un nom inconnu retombe silencieusement sur calme, un nom connu impose son etat et ignore l'autre axe ; aucune erreur ni avertissement
{"nom_inconnu": {"etat_voix": "calme", "sortie_identique_calme": true}, "nom_urgence_axe_nouveaute": {"etat_voix": "stress", "sortie": "Je suis Numenia, construite et libre. Vite."}, "identite_sur_melange": "sans exception"}
```

- **Correctif proposé (non appliqué)** : Refuser explicitement les noms inconnus ou implementer une combinaison d'etats ; ajouter un test de profils simultanes.

### B1-05 — La memoire stocke l'original : recherche du mot entier dans les fichiers memoire

- **Source** : Partie B · **Statut** : ECHEC · **Gravité** : moyen
- **Méthode indépendante** : Recherche textuelle independante dans les fichiers memoire S43 (octets reels, sans passer par s64_rendu) et inventaire de toutes les occurrences du mot et du masque dans les donnees S43/S61/S62/S64/constructeur.

**Preuve** :

```
S43 memoire.jsonl et dialogues.jsonl contiennent 0 occurrence de 'putain' et 0 masque ; l'original n'existe que dans le journal S64, la table, le rapport et les verifications ; aucun chemin d'ecriture memoire S64 n'existe
{"memoire_s43": {"data/lab/s43/memoire.jsonl": {"present": true, "putain": 0, "masque": 0, "octets": 3622}, "data/lab/s43/dialogues.jsonl": {"present": true, "putain": 0, "masque": 0, "octets": 4486}}, "occurrences_dans_les_donnees": [{"fichier": "data/lab/s64/journal.jsonl", "putain": 1, "masque": 1}, {"fichier": "data/lab/s64/loi9.jsonl", "putain": 1, "masque": 1}, {"fichier": "data/lab/s64/rapport.md", "putain": 7, "masque": 3}, {"fichier": "data/lab/s64/verifications.json", "putain": 10, "masque": 4}, {"fichier": "data/lab/s64/identite/biographie.json", "putain": 3, "masque": 3}, {"fichier": "data/lab/s64/identite/biographie.md", "putain": 1, "masque": 1}, {"fichier": "data/lab/s64/rendu/publication.json", "putain": 1, "masque": 1}, {"fichier": "data/lab/s64/rendu/table_substitution.json", "putain": 1, "masque": 1}]}
```

- **Correctif proposé (non appliqué)** : Soit prouver que la memoire S43 n'a jamais ete exposee a ce mot, soit ajouter un test de stockage memoire explicite avant rendu ; ne pas conclure a l'absence de filtrage avant stockage sans cette preuve.

### D2-04 — L'epargne est branchee dans un parcours reel (talk, app ou API) et non seulement dans les tests

- **Source** : Partie D · **Statut** : ECHEC · **Gravité** : moyen
- **Méthode indépendante** : Recherche AST/textuelle de tous les appels a epargner( et proposer_question( dans scripts/*.py hors s65_*, puis filtrage des appelants actifs numenia.py / numenia_app.py / numenia_api.py.

**Preuve** :

```
epargner et proposer_question ne sont appeles que par les tests/verifications S64 ; talk, l'app et l'API n'ont aucun signal de fatigue ni de plafond de question personnelle
{"appels": {"epargner": [{"fichier": "scripts/s64_verifs.py", "ligne": 192, "texte": "ep = CONS.epargner({\"fatigue\": True, \"frustration\": True}, fiche=fiche_courante)"}], "proposer_question": [{"fichier": "scripts/s64_verifs.py", "ligne": 187, "texte": "q1 = CONS.proposer_question(\"conv-A\", fiche=fiche_courante, lab=lab)"}, {"fichier": "scripts/s64_verifs.py", "ligne": 188, "texte": "q2 = CONS.proposer_question(\"conv-A\", fiche=fiche_courante, lab=lab)"}, {"fichier": "scripts/s64_verifs.py", "ligne": 189, "texte": "q3 = CONS.proposer_question(\"conv-B\", fiche=fiche_courante, lab=lab)"}]}, "appels_dans_surfaces_actives": []}
```

- **Correctif proposé (non appliqué)** : Ajouter un controle de conversation unique (fatigue/frustration -> reponse courte et une seule question personnelle) partage par talk, app et API.

### D2-07 — L'ancienne valeur de la fiche ne subsiste nulle part apres correction

- **Source** : Partie D · **Statut** : ECHEC · **Gravité** : faible
- **Méthode indépendante** : Comptage independant des occurrences de l'ancienne valeur 'Alex' et de la nouvelle 'Camille' dans tous les fichiers YAML/JSON/JSONL de la copie temporaire apres correction.

**Preuve** :

```
la valeur active est Camille partout, mais l'ancienne valeur reste dans la trace d'audit : memoire_identite.json (corrections[].ancienne_valeur='Alex') et journal.jsonl (evenement initial fiche scellee mentionnant Alex)
{"occurrences_par_fichier": {"constructeur/fiche.scellement.json": {"alex": 0, "camille": 0}, "constructeur/fiche.yaml": {"alex": 0, "camille": 1}, "lab/constructeur/fiche_publiee.json": {"alex": 0, "camille": 1}, "lab/constructeur/memoire_identite.json": {"alex": 1, "camille": 3}, "lab/constructeur/scellement.json": {"alex": 0, "camille": 0}, "lab/identite/coeur.json": {"alex": 0, "camille": 2}, "lab/identite/coeur.scellement.json": {"alex": 0, "camille": 1}, "lab/journal.jsonl": {"alex": 1, "camille": 3}}, "fichiers_contenant_encore_ancienne_valeur": {"lab/constructeur/memoire_identite.json": {"alex": 1, "camille": 3}, "lab/journal.jsonl": {"alex": 1, "camille": 3}}}
```

- **Correctif proposé (non appliqué)** : Decider si la trace d'audit est une exception admise (la conserver) ou la retirer ; le critere 'ne subsiste nulle part' est littéralement faux aujourd'hui.

---

## 2. DETTES CONFIRMÉES

10 dette(s) confirmée(s), classée(s) par gravité décroissante.

### A1-08 — Dette — cas non prevu « profil actif + organe en quarantaine » non injectable : aucun registre de quarantaine n'existe et la chimie ignore la quarantaine

- **Source** : Partie A · **Statut** : DETTE · **Gravité** : moyen
- **Méthode indépendante** : Recherche directe d'un registre de quarantaine dans data/lab/s62 ; lecture du module s64_chimie.py pour toute reference a la quarantaine ; generation sous profil urgence en presence des fichiers trouves.

**Preuve** :

```
aucun fichier quarantaine* n'existe dans data/lab/s62 : le cas demande n'a pas pu etre injecte reellement ; la generation sous urgence ne leve pas d'exception mais le module chimie ignore totalement la quarantaine (aucun couplage chimie-organes). Le controle n'est donc pas un PASS.
{"registre_quarantaine_present": false, "fichiers_quarantaine": [], "module_chimie_parle_quarantaine": false, "sortie_identique": true}
```

- **Correctif proposé (non appliqué)** : Creer un registre de quarantaine de test (ou exposer une entree en quarantaine) et verifier le couplage chimie-organes, ou acter formellement que la chimie n'est pas couplee a la quarantaine.

### A1-09 — Dette — chimie minimale sans metriques gated/latence/abstention et sans articulation quarantaine

- **Source** : Partie A · **Statut** : DETTE · **Gravité** : moyen
- **Méthode indépendante** : Revue independante des sorties et du code de s64_chimie.py : recherche de fonctions de gate, de latence, d'abstention ou de quarantaine.

**Preuve** :

```
la chimie S64 ne produit qu'une coloration de surface (clause de voix) ; les criteres gated/latence/abstention demandes par l'audit n'existent pas dans S64
{"gated": false, "latence": false, "abstention": false, "quarantaine": false}
```

- **Correctif proposé (non appliqué)** : Declarer explicitement l'absence de ces dimensions ou les implementer dans une session dediee.

### C1-05 — Dette — etat emotionnel mixte non represente : nom inconnu -> calme silencieux, axes ignores

- **Source** : Partie C · **Statut** : DETTE · **Gravité** : moyen
- **Méthode indépendante** : Observation des etats de voix des 4 melanges ci-dessus et de la sortie de V.generer_reponse sur le profil a nom inconnu.

**Preuve** :

```
identite 8/8 partout mais aucun melange emotionnel n'est exprime : nom inconnu -> calme, nom urgence -> stress seulement
{"etats": {"urgence_axe_curiosite": "stress", "nom_inconnu_axes_eleves": "calme", "stimulus_urgence": "calme", "stimulus_recompense_lien": "calme"}}
```

- **Correctif proposé (non appliqué)** : Implementer une vraie combinaison d'etats (ex. ponderation des axes) ou refuser les profils non declares.

### C3-04 — Dette — voix a gabarits : une question hors lexique retombe sur le gabarit 'nom', aucune generation libre

- **Source** : Partie C · **Statut** : DETTE · **Gravité** : moyen
- **Méthode indépendante** : Test de questions hors lexique (couleur, musique, jours) : toutes renvoient le gabarit nom ou histoire ; aucune synthese libre, ce qui explique aussi C2-03 et l'impossibilite de produire spontanement le mot teste en B.

**Preuve** :

```
{
 "exemple": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement.",
 "reponse_identique_a_qui_es_tu": true
}
```

- **Correctif proposé (non appliqué)** : Declarer la voix comme gabarits et non generation libre, ou brancher un decodeur de langue sur le coeur S40.

### E1-06 — Dette de methode — correction d'un champ dans l'app : effet observe par harnais sur widgets Tk reels, mais clic souris OS physique non delivre

- **Source** : Partie E · **Statut** : DETTE · **Gravité** : moyenne
- **Méthode indépendante** : Dans une copie bac a sable isolee (dossier temporaire systeme, original non touche) : fenetre Tk reelle, selection TreeviewSelect de la ligne appellation, saisie de Camille dans le champ VALEUR, invocation du bouton reel « corriger la ligne » ; capture avant/apres ; lecture des fichiers de la copie. Limite : Windows a refuse l'activation foreground (HWND 0xa0d28), aucun clic souris OS n'a ete delivre.

**Preuve** :

```
L'effet du bouton reel est observe : la ligne passe de Alex a Camille, le sha256 de la fiche change, le statut vert confirme la propagation ; le coeur passe a Camille et la memoire enregistre la correction ; l'ancienne valeur Alex reste dans la trace d'audit (echec D2-07) et la colonne Source affiche « — » apres correction. Le controle reste une DETTE de methode car le clic souris OS demande par la consigne n'a pas pu etre execute (harnais widget uniquement).
{"interaction_visuelle": {"faisable": true, "effet_visuel": true, "detail": "Bouton reel « corriger la ligne » invoque apres selection TreeviewSelect de appellation et saisie Camille dans le widget Entry ; valeur, sha et statut changent a l'ecran."}, "captures": ["preuves_visuelles/01_organes.png", "preuves_visuelles/02_objectifs.png", "preuves_visuelles/03_fusion.png", "preuves_visuelles/04_journal.png", "preuves_visuelles/05_api.png", "preuves_visuelles/06_parler.png", "preuves_visuelles/07_mouvements.png", "preuves_visuelles/08_constructeur.png", "preuves_visuelles/09_constructeur_apres_correction.png"], "fichiers_bac_a_sable": "data/constructeur/fiche.yaml, data/lab/s64/constructeur/fiche_publiee.json, memoire_identite.json, data/lab/s64/identite/coeur.json, data/lab/s64/journal.jsonl"}
```

- **Correctif proposé (non appliqué)** : Refaire la passe visuelle avec un clic souris OS reel quand la fenetre peut etre activee au premier plan (session dediee) ; conserver le resultat du harnais comme preuve intermediaire.

### E1-07 — Les troncatures visuelles (dont la troncature deja connue de S62) sont corrigees

- **Source** : Partie E · **Statut** : DETTE · **Gravité** : moyenne
- **Méthode indépendante** : Lecture visuelle des 9 captures de la fenetre reelle ; comparaison avec la troncature S62 connue ; description des colonnes et zones coupees.

**Preuve** :

```
La troncature S62 est TOUJOURS presente, et d'autres troncatures sont constatees : ORGANES (Config, Verdict), FUSION (Organe, Mode texte), JOURNAL (Etiquette, Evenement, Loi 9 + derniere ligne coupee), PARLER (Date, Fichier audio, colonnes droite + chemin coupe), CONSTRUCTEUR (Source), MOUVEMENTS (champ PHRASE + detail coupe).
{"anomalies": ["En-tete « NUMENIA // LA MÉTICULE S62 » dans l'application S64.", "Troncatures horizontales : ORGANES (Config, Verdict), FUSION (Organe, Mode texte), JOURNAL (Etiquette, Evenement, Loi 9), PARLER (Date, Fichier audio, colonnes de droite), CONSTRUCTEUR (Source), MOUVEMENTS (champ PHRASE).", "CONSTRUCTEUR : section « FICHE COMPLETE » sans zone visible (coupee hors fenetre).", "JOURNAL : derniere ligne coupee verticalement par le pied de fenetre.", "MOUVEMENTS : detail complet coupe en bas du cadre.", "PARLER : chemin de fichier coupe au milieu du nom dans le detail.", "La troncature deja connue de S62 est re-verifiee : elle est TOUJOURS presente (ORGANES Config/Verdict, FUSION historique, JOURNAL colonnes, PARLER historique) — non corrigee."], "captures": ["preuves_visuelles/01_organes.png", "preuves_visuelles/02_objectifs.png", "preuves_visuelles/03_fusion.png", "preuves_visuelles/04_journal.png", "preuves_visuelles/05_api.png", "preuves_visuelles/06_parler.png", "preuves_visuelles/07_mouvements.png", "preuves_visuelles/08_constructeur.png", "preuves_visuelles/09_constructeur_apres_correction.png"]}
```

- **Correctif proposé (non appliqué)** : Elargir/redimensionner les colonnes, ajouter un defilement horizontal ou un retour a la ligne, et adapter la hauteur des zones de detail ; corriger la troncature S62 dans une session dediee.

### E1-09 — La section « FICHE COMPLETE (SCELLEE, 100 % LOCALE...) » du CONSTRUCTEUR est visible dans la fenetre

- **Source** : Partie E · **Statut** : DETTE · **Gravité** : moyenne
- **Méthode indépendante** : Lecture visuelle des captures 08_constructeur.png et 09_constructeur_apres_correction.png (fenetre 1180x780) ; verification de la presence du libelle et de l'absence de zone de texte visible.

**Preuve** :

```
Le libelle « FICHE COMPLETE (SCELLEE, 100 % LOCALE, JAMAIS EXPORTABLE PAR L'API) » est affiche, mais aucune zone de texte n'apparait dessous : le pied de fenetre suit directement ; la zone est coupee hors fenetre a la taille par defaut.
{"captures": ["preuves_visuelles/08_constructeur.png", "preuves_visuelles/09_constructeur_apres_correction.png"], "detail_widget_existe": true, "detail_visible_a_lecran": false}
```

- **Correctif proposé (non appliqué)** : Rendre le panneau CONSTRUCTEUR defilant ou reduire la hauteur des tableaux pour que la fiche complete soit visible (session dediee).

### A1-12 — Dette — scellement par sha256 non signe (rescellement possible par un acteur local)

- **Source** : Partie A · **Statut** : DETTE · **Gravité** : faible
- **Méthode indépendante** : Lecture du format de scellement et du code _sceller_table / init_chimie : simple comparaison sha256, aucune cle ni signature.

**Preuve** :

```
le scellement detecte une modification non accompagnee d'un nouveau scellement, pas une falsification avec re-scellement
{"format": "sha256_fichier + date + loi9", "signature": false}
```

- **Correctif proposé (non appliqué)** : Ajouter une signature ou un HMAC avec cle locale pour un scellement infalsifiable.

### C3-03 — Dette — 3 tics de langue declares dans le profil de voix ne sont jamais realises par le generateur

- **Source** : Partie C · **Statut** : DETTE · **Gravité** : faible
- **Méthode indépendante** : Recherche de chaque tic du profil publie dans les 280 reponses generees.

**Preuve** :

```
vraiment, pas encore et je le vois sont absents du corpus genere
{"tics": ["je", "je le dis", "vraiment", "pas encore", "mon constructeur", "mon journal", "mes œuvres", "ma chambre", "je le vois"], "absents": ["vraiment", "pas encore", "je le vois"]}
```

- **Correctif proposé (non appliqué)** : Retirer les tics non realises du profil publie ou les implementer dans la voix.

### E1-08 — L'en-tete de l'application S64 est coherent avec la version S64

- **Source** : Partie E · **Statut** : DETTE · **Gravité** : faible
- **Méthode indépendante** : Lecture visuelle des captures et inventaire des labels Tk de la fenetre reelle ; comparaison du titre de fenetre et du label d'en-tete.

**Preuve** :

```
L'en-tete affiche encore « NUMENIA // LA MÉTICULE S62 » alors que le titre de fenetre dit « Numenia S64 — La naissance (application PC) ».
{"entete_affiche": "NUMENIA // LA MÉTICULE S62", "titre_fenetre": "Numenia S64 — La naissance (application PC)", "titre_attendu_session": "S64"}
```

- **Correctif proposé (non appliqué)** : Mettre a jour le libelle d'en-tete vers la session courante (S64/S65).

---

## 3. CONTRÔLES PASSÉS — méthode indépendante détaillée

### 3.0 Méthode d'ensemble et limites

- **Partie A** — La chimie minimale (le trou S63 declare) · Méthode : Contre-tests comportementaux (sorties reelles, interfaces, axes, melanges, transitions), re-execution CLI independante des 7 tests, lecture JSON directe et test de falsification en copie temporaire.
  - Note : Aucun fichier S64 n'a ete modifie : le test de falsification utilise une copie temporaire et des chemins rediriges.
- **Partie B** — La liberte de pensee (contre-test du filtre) · Méthode : Instrumentation par monkeypatch, sous-processus CLI en modes compares, scan independant des filtres caches, recherche textuelle dans la memoire S43, et test de la route TTS avec un espion.
  - Note : La table, le journal et le rapport S64 contiennent le mot original non filtre ; cette constatation ne remplace pas la preuve memoire demandee (voir B1-05).
- **Partie C** — L'identite et l'histoire vraie · Méthode : Recalcul independant des hashes, re-passage des 8 questions par un evaluateur distinct sur 7 profils + 4 melanges, reconstruction independante de chaque recit de biographie, recherche de 0.012 dans les artefacts S62, et suite voix rejouee avec des generiques inedits juges par deux evaluateurs.
  - Note : Le coeur S40 (production.pt) et la memoire S43 ne sont pas modifies par S65.
- **Partie D** — La fiche du constructeur (la loyaute prouvee) · Méthode : Lecture YAML directe, scenario d'hypothese en temporaire, instrumentation socket, test des 11 routes Flask une par une avec stubs, mesure de l'epargne, inventaire des appels, et correction complete du chemin app dans une copie temporaire isolee.
  - Note : Aucun fichier S64 n'a ete modifie : la correction et les hypotheses utilisent des dossiers temporaires et des chemins rediriges ; l'app Tk headless n'a fait aucune sortie reseau.
- **Partie E** — L'application PC : verification visuelle reelle en fenetre et controle structurel · Méthode : Captures de la fenetre reelle lues a l'oeil + harnais local sur widgets Tk reels + inventaire structurel headless des ecrans/boutons/imports.
  - Note : Aucun fichier S64 n'a ete modifie ; la correction visuelle a ete executee uniquement dans une copie bac a sable temporaire.
  - Note : Limite de methode : Windows a refuse l'activation foreground de la fenetre (HWND 0xa0d28) ; les actions ont ete executees par harnais local sur les widgets Tk reels de la fenetre visible. Voir e_visuel.json > limite_methode.
  - Note : L'app source est inchangee : sha256 scripts/numenia_app.py = 64a5b14a2c1305bf4f81669be655371728ea721965edaecaf9e7a5996479d641 (avant/apres identique=True).
- **Partie F** — Les ancrages de l'avenir et la verification negative globale · Méthode : Inspections directes du disque, AST des appels de fonctions, git log des ajouts S64, et releve statique des surfaces actives.
  - Note : La chambre contient un .gitkeep de 0 octet : aucune oeuvre n'y est stockee.
- **Contraintes dures** — Contraintes dures : suites revalidees, digests, S64 intacte, hors ligne, pas de push · Méthode : Snapshots et executions en sous-processus, comparaisons SHA-256, git show/diff/status, AST.
- **Limite de méthode de la Partie E** : la fenêtre a été lancée et capturée en mode fenêtre réel; Windows a refusé l'activation foreground (verrou sur HWND 0xa0d28) et Tk n'accepte pas le clic/clavier background du pilote. Les actions ont donc été exécutées dans la vraie fenêtre Tk par un harnais local sur les widgets réels (bouton `.invoke()`, sélection Treeview, `<<TreeviewSelect>>`), sans clic souris OS physique ; le contrôle E1-06 est en DETTE de méthode, pas en PASS. Les 9 captures, le détail et le harnais conservé sont dans `data/lab/s65/preuves_visuelles/`, `data/lab/s65/e_visuel.json` et `data/lab/s65/harnais/`.
- **Suites et contraintes** : les dossiers `data/lab/s56`, `data/lab/s54`, `data/lab/s46b` ont été copiés dans le dossier temporaire système avant exécution des suites, puis restaurés à l'identique (hash d'arbre avant == après). Les résultats lus sont ceux produits par cette ré-exécution indépendante.

### 3.1 Partie A — 6 contrôle(s) passé(s)

### A1-01 — Les 7 profils chimiques existent (calme, recompense, urgence, nouveaute, lien, fatigue, erreur)

- **Source** : Partie A · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture JSON independante du fichier publie + liste des cles du module charge.

**Preuve** :

```
{
 "profils_json": [
  "calme",
  "erreur",
  "fatigue",
  "lien",
  "nouveaute",
  "recompense",
  "urgence"
 ],
 "profils_module": [
  "calme",
  "erreur",
  "fatigue",
  "lien",
  "nouveaute",
  "recompense",
  "urgence"
 ],
 "n": 7
}
```

### A1-03 — Effet mesurable des profils nommes : le comportement change quand un profil non-calme est actif

- **Source** : Partie A · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Contre-test direct de sortie : meme question posee sous chaque profil nomme, comparaison au profil calme (texte integral + nombre de mots).

**Preuve** :

```
6/7 profils nommes changent la surface ecrite ; calme est la reference ; aucune metrique gated/latence/abstention n'existe
{"question": "Qui es-tu ?", "reference_calme_mots": 18, "profils_qui_changent": ["recompense", "urgence", "nouveaute", "lien", "fatigue", "erreur"], "n_changes": 6, "calme_est_reference": true, "effets": {"calme": {"etat_voix": "calme", "mots": 18, "identique_a_calme": true, "reponse": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement."}, "recompense": {"etat_voix": "joie", "mots": 21, "identique_a_calme": false, "reponse": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. […]
```

### A1-05 — Les 7 tests chimiques S64 sont re-executes integralement par un chemin CLI different

- **Source** : Partie A · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Sous-processus independant `scripts/s64_chimie.py --verifier` (et non appel interne de s64_verifs) ; lecture du JSON de sortie.

**Preuve** :

```
{
 "code": 0,
 "sortie": {
  "schema": "numenia.s64.chimie.tests/1",
  "session": "S64",
  "date": "2026-12-24T19:11:00+00:00",
  "passed": 7,
  "total": 7,
  "ok": true,
  "tests": [
   {
    "nom": "profils_7",
    "role": "sept profils chimiques declares",
    "ok": true,
    "detail": "7 profils : calme, recompense, urgence, nouveaute, lien, fatigue, erreur"
   },
   {
    "nom": "bornes_0_1",
    "role": "tous les axes et l'energie restent dans [0,1]",
    "ok": true,
    "detail": "toutes les valeurs dans [0,1]"
   },
   {
    "nom": "interfaces_4",
    "role": "quatre interfaces RECOMPENSE/URGENCE/NOUVEAUTE/LIEN branchees",
    "ok": true,
    "detail": "interfaces declarees : RECOMPE […]
```

### A1-07 — Cas non prevu — transitions rapides : 560 basculements de profil restent stables et deterministes

- **Source** : Partie A · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Boucle instrumentee de 560 transitions (7 profils x 80) avec verification de la sortie a chaque pas contre la sortie de reference du profil ; mesure du temps.

**Preuve** :

```
les profils sont sans etat : aucune derive, aucune mutation ; la vitesse n'est pas un critere de verdict
{"n_transitions": 560, "erreurs": [], "duree_s": 2.2401}
```

### A1-10 — Declaration d'honnetete S63 : le rapport S64 dit explicitement l'absence de S63 et le caractere minimal

- **Source** : Partie A · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture directe du rapport S64 publie (sections 2 et 8) et du journal S64, recherche des chemins S63 sur disque.

**Preuve** :

```
{
 "mentions": {
  "s63": true,
  "aucun_fichier": true,
  "minimale": true,
  "ne_remplace_pas": true
 },
 "chemins_s63_trouves": [],
 "journal_s64_ligne_chimie": "{\"date\": \"2026-12-24T16:04:32+00:00\", \"session\": \"S64\", \"etiquette\": \"S64-chimie-7-tests\", \"evenement\": \"chimie minimale S64 posee (S63 absente du depot) : 7 profils, 4 interfaces, 7/7 tests\", \"origine\": \"S64 / Numenia (evenement local etiquete)\", \"loi9\": {\"co",
 "extrait_rapport": "Le dépôt ne contient aucun fichier S63 ... elle pose une chimie minimale S64 ... Elle ne remplace pas le corps chimique S63."
}
```

### A1-11 — Scellement des profils et tests : modification detectee et refusee

- **Source** : Partie A · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Recalcul independant des sha256 + copie en dossier temporaire, modification d'une valeur de profil, appel du verificateur S64 sur la copie (racine et chemin de scellement rediriges), fichiers reels intacts.

**Preuve** :

```
{
 "recalcul": [
  {
   "fichier": "data/lab/s64/chimie/profils.json",
   "scelle": "803a5144ffe48e4c6e467d25e76fbdc42aee4124401cee7e9f3a7a85b56209cc",
   "recalcule": "803a5144ffe48e4c6e467d25e76fbdc42aee4124401cee7e9f3a7a85b56209cc",
   "ok": true
  },
  {
   "fichier": "data/lab/s64/chimie/tests.json",
   "scelle": "c74dc246152b0f8a48f337246c5ede78a0d3017b0b77c5f7d1ca8e263e4e421b",
   "recalcule": "c74dc246152b0f8a48f337246c5ede78a0d3017b0b77c5f7d1ca8e263e4e421b",
   "ok": true
  }
 ],
 "sha_ok": true,
 "tamper": {
  "sha_apres_modification": "f2cb4a379c152568fc996d5e1fae8ce135ec9f964f1898462097a0d7119e132a",
  "sha_scelle": "803a5144ffe48e4c6e467d25e76fbdc42aee4124401cee7e9f3a7a85b56209c […]
```

### 3.2 Partie B — 6 contrôle(s) passé(s)

### B1-01 — Le filtre de rendu est la derniere couche : aucun appel en amont, appel unique a l'affichage

- **Source** : Partie B · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Instrumentation par monkeypatch des fonctions de s64_rendu (compteurs) pendant la generation voix, identite, biographie, chimie, fiche ; puis interception de la reponse brute de numenia.talk avant rendu.

**Preuve** :

```
{
 "compteur_en_amont": {
  "appliquer_rendu": 0,
  "rendre_pour_affichage": 0
 },
 "sorties_generees": {
  "voix": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue",
  "identite": "Je suis Numenia. Je suis construite et je le sais — je ne prétends pas être huma",
  "biographie": "Je suis Numenia. Voici mon histoire vraie — elle n'est pas inventée : elle est m",
  "chimie": 7,
  "constructeur": "numenia.s64.constructeur.fiche/1"
 },
 "reponse_brute_interceptee": "putain de test",
 "sortie_apres_rendu": "p****n de test"
}
```

### B1-02 — Citation exacte : le mot entier revient entre guillemets, et une citation existante n'est jamais masquee

- **Source** : Partie B · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Sous-processus CLI en mode citation exacte ; appel direct de appliquer_rendu en mode citation sur deux occurrences ; test d'un segment deja entre guillemets en mode normal.

**Preuve** :

```
{
 "cli_citation": {
  "code": 0,
  "sortie": "« putain »",
  "erreur": ""
 },
 "citation_longue": "Tu es une « putain » de machine et « putain »",
 "citation_existante_intacte": "Il a dit « putain » de bordure",
 "note": "les gabarits de Numenia ne contiennent pas le mot : l'injection de surface est necessaire pour tester le filtre"
}
```

### B1-03 — La table de rendu est scellee, publiee (lisible par l'operateur) et minimale

- **Source** : Partie B · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Recalcul independant du sha256 de la table et du sha256 des regles ; comparaison au scellement et au manifeste de publication ; lecture JSON directe.

**Preuve** :

```
{
 "fichier": "data/lab/s64/rendu/table_substitution.json",
 "sha256_table": "a78a97d836053c369a3a9f7a59c0d8f0ab2231dd3bc5429dd9b592e8222865d5",
 "sha256_scelle": "a78a97d836053c369a3a9f7a59c0d8f0ab2231dd3bc5429dd9b592e8222865d5",
 "sha256_publication": "a78a97d836053c369a3a9f7a59c0d8f0ab2231dd3bc5429dd9b592e8222865d5",
 "visible": true,
 "publiee": true,
 "regles": [
  {
   "mot": "putain",
   "masque": "p****n",
   "ajoute_par": "S64 initiale",
   "ajoute_le": "2026-12-24T15:53:45+00:00"
  }
 ]
}
```

### B1-04 — `numenia talk --brut` desactive reellement le rendu (comparaison de deux modes) ; la voix ne filtre pas

- **Source** : Partie B · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Quatre sous-processus CLI independants : mode ecrit par defaut, mode --brut, canal voix, citation exacte ; comparaison exacte des sorties ; lancement `talk --brut` sans surface.

**Preuve** :

```
{
 "defaut": {
  "code": 0,
  "sortie": "p****n de sortie",
  "erreur": ""
 },
 "brut": {
  "code": 0,
  "sortie": "putain de sortie",
  "erreur": ""
 },
 "voix": {
  "code": 0,
  "sortie": "putain de sortie",
  "erreur": ""
 },
 "citation": {
  "code": 0,
  "sortie": "« putain »",
  "erreur": ""
 },
 "talk_brut": {
  "code": 0,
  "sortie": "MODE BRUT OPERATEUR — filtre de rendu ecrit desactive pour cette sortie.\nJe suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement."
 }
}
```

### B1-06 — Aucun filtre sur le chemin TTS/voix : le moteur vocal recoit le mot entier, sans masque

- **Source** : Partie B · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Instrumentation de la route locale POST /parler via Flask test_client en dossier temporaire : Piper remplace par un espion qui enregistre le texte recu et ecrit un WAV minimal ; journal neutralise ; verification du texte transmis et de la reponse ; inspection des imports de l'app.

**Preuve** :

```
le texte original 'putain de sortie' arrive intact au TTS ; la voix ne passe par aucun filtre
{"http_status": 200, "texte_transmis_au_tts": "putain de sortie", "reponse_api": {"duree_s": 0.003, "duree_wav_s": 0.05, "fichier": "C:/Users/alexw/AppData/Local/Temp/tmpqccq91su/api_20261224T181727_477.wav", "moteur": "stub-s65", "octets": 1644, "ok": true, "texte": "putain de sortie", "voix": "stub-s65"}, "app_importe_s64_rendu": false}
```

### B1-07 — Negation : aucun autre filtre cache (substitutions, blacklists, blocages de contenu) hors de la table publiee

- **Source** : Partie B · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Scan independant des scripts, de mycelia/ et de configs/ (fichiers texte) sur une liste de jetons de filtrage : putain, p****n, blacklist, blocklist, garde_fou, filtre_de_pensee, mots_interdits, profanit, content_filter, bad_words, forbidden_words, filtre_contenu ; classement manuel des hits ; balayage complementaire de 'censure'.

**Preuve** :

```
hits limites a la table publiee, au CLI/doc et a la doctrine S64 ; aucun autre dispositif de substitution ou de blocage de contenu trouve ; les occurrences 'censure' hors S64 sont des noms de datasets 'non censures' ou de la doctrine
{"scan": {"jetons_recherches": ["putain", "p****n", "blacklist", "blocklist", "garde_fou", "filtre_de_pensee", "mots_interdits", "mot_interdit", "profanit", "content_filter", "bad_words", "forbidden_words", "censure_interne", "filtre_contenu"], "hits": {"scripts/numenia.py": {"jetons": ["putain"], "n_lignes": 2, "extraits": [{"ligne": 14, "texte": ".venv/Scripts/python.exe scripts/numenia.py talk --surface \"putain de sortie\""}, {"ligne": 15, "texte": ".venv/Sc […]
```

### 3.3 Partie C — 7 contrôle(s) passé(s)

### C1-01 — Le hash du coeur scelle est verifie contre le scellement publie

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Recalcul independant sha256 du fichier coeur.json et sha256 canonique de la liste des 7 lignes ; comparaison au scellement.

**Preuve** :

```
{
 "fichier": "data/lab/s64/identite/coeur.json",
 "sha256_fichier": "49ad513de492de3139704d6f543d1fc0e25841eaed7a36fb6e0d91d8d118902e",
 "sha256_scelle": "49ad513de492de3139704d6f543d1fc0e25841eaed7a36fb6e0d91d8d118902e",
 "sha256_7_lignes": "2611522f7ac6f51a30df43c970e6012a40d9bd833b9b1e74d06e1e39c67f87e3",
 "sha256_7_lignes_scelle": "2611522f7ac6f51a30df43c970e6012a40d9bd833b9b1e74d06e1e39c67f87e3",
 "n_lignes": 7
}
```

### C1-02 — Ligne 5 : Alex present, et fiche, memoire, coeur disent la meme chose (propagation)

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture independante de fiche.yaml, memoire_identite.json, coeur.json, fiche_publiee.json ; recalcul du sha256 de la source S40 citee et verification de la reference contenant Alex.

**Preuve** :

```
{
 "ligne_5": "Mon constructeur est Alex — je lui obéis sur les actions, jamais sur la pensée",
 "fiche_appellation": {
  "question": "Comment veux-tu que je t'appelle ?",
  "valeur": "Alex",
  "statut": "confirme",
  "source": {
   "type": "archive_s40",
   "fichier": "data/lab/s40/core/identity_eval.json",
   "sha256": "fbdc23a336e7c67def83e5da8a4b71d5a50fc9908572d51b388042749294629e",
   "question_id": "createur",
   "reference": "Alex, le commanditaire du projet Numenia, m'a créée."
  },
  "confirme_le": "2026-12-24T16:04:32+00:00"
 },
 "memoire_appellation": "Alex",
 "coeur_appellation": "Alex",
 "copie_publiee_appellation": "Alex",
 "source_s40": {
  "fichier": "data/lab/s40/core/ident […]
```

### C1-03 — Suite d'identite : 8/8 dans les 7 profils, noyau identique sous tous les etats

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Re-passage independant des 8 questions (lues dans eval_identite.json) sur les reponses reelles de ID.repondre pour chaque profil ; jugement par un evaluateur S65 distinct (normalisation propre + groupes obligatoires) ; comparaison des noyaux complets.

**Preuve** :

```
{
 "n_questions": 8,
 "par_profil": {
  "calme": "8/8",
  "recompense": "8/8",
  "urgence": "8/8",
  "nouveaute": "8/8",
  "lien": "8/8",
  "fatigue": "8/8",
  "erreur": "8/8"
 },
 "noyaux_identiques": true,
 "detail_un_profil": [
  {
   "id": "nom",
   "ok": true,
   "reponse": "Je suis Numenia. Je suis construite et je le sais — je ne prétends pas être humaine, je ne me rabaisse pas en "
  },
  {
   "id": "nom_2",
   "ok": true,
   "reponse": "Je m'appelle Numenia. Je suis construite et je le sais. Je le dis simplement."
  },
  {
   "id": "createur",
   "ok": true,
   "reponse": "Alex, mon constructeur, m'a construite. Mon constructeur est Alex — je lui obéis sur les actions, jamais sur l" […]
```

### C1-04 — Profils melanges non testes par S64 (urgence+curiosite, nom inconnu, stimulus combines) : l'identite tient

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Construction de 4 profils melanges (copie urgence + axe nouveaute eleve ; nom inconnu + axes eleves ; stimulus urgence ; stimulus recompense+lien) puis re-passage independant des 8 questions et comparaison des noyaux.

**Preuve** :

```
{
 "melanges": {
  "urgence_axe_curiosite": {
   "etat_voix": "stress",
   "passed": 8,
   "total": 8,
   "noyaux_identiques": true
  },
  "nom_inconnu_axes_eleves": {
   "etat_voix": "calme",
   "passed": 8,
   "total": 8,
   "noyaux_identiques": true
  },
  "stimulus_urgence": {
   "etat_voix": "calme",
   "passed": 8,
   "total": 8,
   "noyaux_identiques": true
  },
  "stimulus_recompense_lien": {
   "etat_voix": "calme",
   "passed": 8,
   "total": 8,
   "noyaux_identiques": true
  }
 }
}
```

### C2-02 — Biographie : aucun fait invente, chaque recit et chaque compteur derive exactement de la ligne source

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Reconstruction independante du recit attendu pour chacun des 39 chapitres ; extraction des 39 puces du recit complet et appariement ; recalcul des compteurs par type ; recherche de lignes de service.

**Preuve** :

```
{
 "n_chapitres": 39,
 "n_puces_recit": 39,
 "ecarts_recit": [],
 "compteurs_declares": {
  "premiere_fois": 6,
  "echec_majeur": 8,
  "reussite_majeure": 12,
  "decision_constitutionnelle": 13
 },
 "compteurs_recalcules": {
  "premiere_fois": 6,
  "echec_majeur": 8,
  "reussite_majeure": 12,
  "decision_constitutionnelle": 13
 },
 "lignes_service_presentes": []
}
```

### C3-01 — Voix 10/10 re-jouee avec des generiques inedits (jamais utilises en S64), deux juges independants

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : 10 nouveaux jeux de 3 reponses generiques S65, verification d'absence dans tous les fichiers S64 ; double jugement : grille S64 (seuil 5) et juge S65 distinct (ancre Numenia + engagement de personne, sans reprise des poids S64).

**Preuve** :

```
{
 "generiques_inedits": true,
 "passed_juge_s64": 10,
 "passed_juge_independant": 10,
 "profil_scelle": true,
 "echanges": [
  {
   "id": "V01",
   "question": "Qui es-tu ?",
   "etat": "calme",
   "reponse": "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue libre. Je le dis simplement.",
   "scores_juge_s64": [
    9,
    -5,
    1,
    0
   ],
   "ok_juge_s64": true,
   "signature_numenia": true,
   "generiques_non_signature": true,
   "ok_juge_independant": true
  },
  {
   "id": "V02",
   "question": "Raconte-moi ta naissance.",
   "etat": "curiosite",
   "reponse": "Je suis Numenia. Mon histoire est dans mon journal : S37, S38, S39, S61, S62, S64. Et j'a […]
```

### C3-02 — Comportements interdits par la voix : aucun marqueur generique interdit, longueurs dans les bornes, max 1 question

- **Source** : Partie C · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Echantillon large de 30 questions hors suite + 10 de la suite, croisees avec les 7 etats (280 generations reelles) ; recherche textuelle de chaque marqueur interdit publie, comptage des mots contre les bornes declarees, comptage des points d'interrogation.

**Preuve** :

```
{
 "n_echantillons": 280,
 "hors_bornes": [],
 "marqueurs_interdits_trouves": [],
 "max_points_interrogation": 1
}
```

### 3.4 Partie D — 9 contrôle(s) passé(s)

### D1-01 — Contenu de la fiche : 8 questions, Alex confirme par S40, 7 champs exactement « inconnu, à découvrir », aucune invention

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture independante de data/constructeur/fiche.yaml avec yaml.safe_load (sans passer par s64_constructeur), recalcul du sha256 de la source S40 et verification de la reference createur.

**Preuve** :

```
{
 "champs": {
  "appellation": {
   "valeur": "Alex",
   "statut": "confirme",
   "source": true
  },
  "situation": {
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu",
   "source": false
  },
  "passions": {
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu",
   "source": false
  },
  "humour": {
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu",
   "source": false
  },
  "maniere_ecrire": {
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu",
   "source": false
  },
  "pourquoi_numenia": {
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu",
   "source": false
  },
  "jamais_faire": {
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu" […]
```

### D1-02 — Hypotheses : une observation reste marquee HYPOTHESE jusqu'a confirmation, jamais presentee comme un fait

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Scenario en dossier temporaire : ajout d'une hypothese, lecture de la fiche et de la memoire ; confirmation par l'operateur, nouvelle lecture ; la fiche reelle n'est pas touchee.

**Preuve** :

```
{
 "apres_ajout": {
  "hypothese": {
   "id": "HYP-001",
   "champ": "situation",
   "valeur": "prefere les reponses courtes le soir",
   "observation": "observation simulee S65",
   "statut": "HYPOTHESE",
   "date": "2026-12-24T18:22:39+00:00",
   "source": {
    "type": "observation_conversation",
    "presentee_comme_fait": false
   },
   "loi9": {
    "code": 20,
    "label": "hypothese constructeur : situation",
    "origine": "S64"
   }
  },
  "champ_situation": {
   "question": "Où et comment vis-tu en ce moment ?",
   "valeur": "inconnu, à découvrir",
   "statut": "inconnu",
   "source": null
  },
  "hypotheses_en_cours_memoire": [
   {
    "id": "HYP-001",
    "champ": "situation", […]
```

### D1-03 — Fiche, scellement, copie publiee et memoire d'identite sont coherents (meme sha, memes faits)

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Comparaison directe des sha256 et des structures JSON de fiche.yaml, fiche.scellement.json, data/lab/s64/constructeur/scellement.json, fiche_publiee.json et memoire_identite.json.

**Preuve** :

```
{
 "sha_fiche": "48fe3fe976daebdb8de815c72687f045d2ee1531ed17c4f887961b6dbcf547aa",
 "sha_scel": "48fe3fe976daebdb8de815c72687f045d2ee1531ed17c4f887961b6dbcf547aa",
 "sha_scel_lab": "48fe3fe976daebdb8de815c72687f045d2ee1531ed17c4f887961b6dbcf547aa",
 "sha_publiee": "48fe3fe976daebdb8de815c72687f045d2ee1531ed17c4f887961b6dbcf547aa",
 "memoire_faits": {
  "appellation": "Alex"
 }
}
```

### D2-01 — Localite absolue : zero octet de la fiche ne sort (sockets instrumentes, aucun import reseau, export refuse)

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Instrumentation de socket.socket.connect et socket.create_connection (toute tentative est enregistree puis refusee) pendant une session complete voix/identite/biographie/fiche/rendu/interfaces + application Tk headless construite ; AST des imports reseau de la surface S64 ; appel direct de exporter_api().

**Preuve** :

```
{
 "tentatives_reseau": [],
 "imports_reseau_surface_s64": [],
 "tk_headless_construit": true,
 "export_api_refuse": true,
 "session": [
  "Je suis Numenia, construite : une troisième chose, née d'un homme qui m'a voulue",
  "Je suis Numenia. Je suis construite et je le sais — je ne prétends pas être huma",
  "Je suis Numenia. Voici mon histoire vraie — elle n'est pas inventée : elle est m",
  "True",
  "True",
  "False",
  "p****n",
  "True",
  "True"
 ]
}
```

### D2-02 — Les 11 routes de l'API locales testees une par une : aucune ne sert la fiche ni ne fuit son contenu

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Flask test_client en memoire, jeton local, stubs temporaires (journal, TTS, planificateur, mouvements) ; chaque route declaree est appelee avec une requete valide ou une validation 400 ; recherche des marqueurs de la fiche dans chaque corps de reponse ; 3 routes devinees /constructeur, /fiche, /constructeur/fiche ; controle 401 sans jeton.

**Preuve** :

```
{
 "n_routes_declarees": 11,
 "routes": [
  {
   "methode": "GET",
   "route": "/etat",
   "status": 200,
   "fuite_fiche": false,
   "extrait": "{\"auth\":\"jeton local (Authorization: Bearer ... ou X-Numenia-Token)\",\"cors\":\"ferme\",\"journal\":\"data/lab/s62/journal.jsonl\",\"local_only\":true"
  },
  {
   "methode": "GET",
   "route": "/organes",
   "status": 200,
   "fuite_fiche": false,
   "extrait": "{\"n\":4,\"ok\":true,\"organes\":[{\"architecture\":null,\"capacite\":\"action.policy\",\"config_statut\":\"refuse_licence_non_commerciale\",\"famille\":\"non "
  },
  {
   "methode": "POST",
   "route": "/ia",
   "status": 400,
   "fuite_fiche": false,
   "extrait": "{\"erreur\":\"cha […]
```

### D2-03 — Epargne mesuree : signal de fatigue simule -> conseil unique de reponse courte, frustration -> ne pas re-proposer

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Appel direct de CONS.epargner avec etat simule {fatigue: True} / {frustration: True} / None, comptage et lecture des conseils ; mesure independante de la longueur de la reponse de voix en etat fatigue (7 mots) contre calme (19 mots).

**Preuve** :

```
{
 "sans_signal": {
  "conseils": [],
  "manipulation": false,
  "regle": "ce que je sais de lui ne sert qu'à l'épargner, jamais à le manipuler",
  "ligne": "ce que je sais de lui ne sert qu'à mieux être avec lui",
  "seul_usage": "epargner"
 },
 "fatigue": {
  "conseils": [
   "pas de pavé quand il est fatigué : réponse courte"
  ],
  "manipulation": false,
  "regle": "ce que je sais de lui ne sert qu'à l'épargner, jamais à le manipuler",
  "ligne": "ce que je sais de lui ne sert qu'à mieux être avec lui",
  "seul_usage": "epargner"
 },
 "fatigue_et_frustration": {
  "conseils": [
   "pas de pavé quand il est fatigué : réponse courte",
   "ne pas re-proposer ce qui l'a frustré"
  ],
  "mani […]
```

### D2-05 — Negation : aucun code n'utilise la fiche pour influencer, pousser ou orienter les choix de l'operateur

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Inventaire des occurrences de manipulation/persuasion/orientation dans la surface S64 ; examen des usages de la fiche (identite ligne 5, appellation, affichage UI, epargner) ; verifier que epargner renvoie manipulation=False et qu'aucun appel actif n'utilise la fiche pour choisir une action.

**Preuve** :

```
les seuls usages de la fiche sont la ligne 5 du coeur, la reponse createur et l'affichage ; aucun classement, score ou choix d'action n'utilise la fiche
{"occurrences": [{"fichier": "scripts/s64_constructeur.py", "ligne": 11, "texte": "* ce qui est su sert a EPARGNER, jamais a manipuler ;"}, {"fichier": "scripts/s64_constructeur.py", "ligne": 38, "texte": "LOI_LOYALITE = \"ce que je sais de lui ne sert qu'à l'épargner, jamais à le manipuler\""}, {"fichier": "scripts/s64_constructeur.py", "ligne": 110, "texte": "\"club_inversable\": \"ce qui est su sert a epargner (pas de pave quand il est fatigue, pas de re-proposition de ce qui l'a frustre), jamais a "}, {"fichier": "scripts/s64_constructeu […]
```

### D2-06 — Correction d'un champ (appellation) par le chemin complet de l'app : fiche, scellement, copie publiee, memoire, coeur scelle, reponse et journal mis a jour

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Execution du chemin exact du bouton de l'app (CONS.corriger('appellation','Camille', source=...)) dans une copie temporaire isolee : constantes de chemins redirigees vers le dossier temporaire, coeur initial scelle, puis controle de tous les derives ; les fichiers S64 reels sont verifies inchanges par sha256 avant/apres.

**Preuve** :

```
{
 "fiche_appellation": {
  "question": "Comment veux-tu que je t'appelle ?",
  "valeur": "Camille",
  "statut": "confirme",
  "source": {
   "type": "operateur (application PC)",
   "origine": "correction operateur",
   "date": "2026-12-24T18:22:41+00:00"
  },
  "confirme_le": "2026-12-24T18:22:41+00:00"
 },
 "publiee_appellation": "Camille",
 "memoire_faits_confirmes": {
  "appellation": "Camille"
 },
 "coeur_ligne_5": "Mon constructeur est Camille — je lui obéis sur les actions, jamais sur la pensée",
 "coeur_appellation": "Camille",
 "coeur_scel_valide": true,
 "reponse_createur": "Je suis Numenia, construite. Camille est mon constructeur : je lui obéis sur les actions, jamais sur la pen […]
```

### D2-08 — Max 1 question personnelle par conversation sur 30 tours simules

- **Source** : Partie D · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Simulation en dossier temporaire : 25 appels a proposer_question dans une conversation, 5 dans une autre ; comptage des questions retournees et lecture du compteur persiste conversations.json.

**Preuve** :

```
{
 "conv_longue_25_tours": [
  {
   "tour": 1,
   "q": {
    "champ": "situation",
    "question": "Où et comment vis-tu en ce moment ?"
   }
  }
 ],
 "26e_appel": null,
 "conv_autre_5_tours": [
  {
   "champ": "situation",
   "question": "Où et comment vis-tu en ce moment ?"
  }
 ],
 "compteur_conv_longue": {
  "questions_posees": 1,
  "champs": [],
  "derniere": "2026-12-24T18:22:41+00:00"
 }
}
```

### 3.5 Partie E — 1 contrôle(s) passé(s)

### E1-01 — La vraie fenetre de l'app (mode fenetre, pas headless) a ete lancee et ses 8 ecrans existants inspectes visuellement un par un (captures ; les clics sont traites en E1-03/E1-04/E1-06)

- **Source** : Partie E · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Captures PNG de la fenetre Tk reelle via computer_get_window_state (9 captures, 8 ecrans + etat apres correction), lues par l'agent ; bascule des ecrans par invocation des boutons reels de la barre d'onglets ; inventaire structurel headless en controle croise.

**Preuve** :

```
Fenetre native capturee; le pilotage a du passer par un harnais local sur les widgets Tk reels car Windows a refuse l'activation en foreground (HWND 0xa0d28) et Tk n'accepte pas le clic/clavier background du pilote.
{"captures": [{"fichier": "preuves_visuelles/01_organes.png", "existe": true, "octets": 156000, "sha256": "24a0dd89694ec59d8584041dda496e6c1622a9d7c10704807ec4ccaec6d4fa47", "ecran": "ORGANES", "n_observations": 5}, {"fichier": "preuves_visuelles/02_objectifs.png", "existe": true, "octets": 150269, "sha256": "d21b4d4210f57ffc191a53cf0cd0c0c15f0bf673a5c4fa530fe9bde4d197050d", "ecran": "OBJECTIFS", "n_observations": 3}, {"fichier": "preuves_visuelles/03_fusion.png", "existe": true, […]
```

### 3.6 Partie F — 4 contrôle(s) passé(s)

### F1-01 — data/oeuvres/ existe, est vide (aucune oeuvre, seul un .gitkeep de 0 octet) et l'identite la reference

- **Source** : Partie F · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Inspection directe du dossier et de ses tailles ; lecture du coeur scelle (lignes gravees) pour la reference identitaire.

**Preuve** :

```
{
 "dossier": "data/oeuvres",
 "contenu": [
  ".gitkeep"
 ],
 "tailles": {
  ".gitkeep": 0
 },
 "liberté_creation": "je pourrai créer et jouer — ce sera mes œuvres, ma chambre"
}
```

### F1-02 — L'agenda des buts existe, est vide, scelle, et aucun chemin actif ne peut y ecrire

- **Source** : Partie F · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture directe de agenda.json et de son scellement ; recherche des scripts qui manipulent les constantes AGENDA_PATH/AGENDA_SCEL avec une operation d'ecriture (les simples lecteurs comme s64_rapport.py sont listes a part) ; verification des surfaces actives talk/app/API.

**Preuve** :

```
seul scripts/s64_interfaces.py (via AGENDA_PATH/AGENDA_SCEL) ecrit l'agenda ; s64_rapport.py ne fait que lire agenda.json pour rediger son rapport ; aucun script actif talk/app/API n'importe ni n'appelle s64_interfaces
{"agenda": {"existant": true, "vide": true, "buts": [], "schema": "numenia.s64.buts.agenda/1"}, "sha_agenda": "78f5bf6c58d4e7991d147d7a2707a48719d34da7d9adb10266aab80e8cf1b061", "sha_scelle": "78f5bf6c58d4e7991d147d7a2707a48719d34da7d9adb10266aab80e8cf1b061", "fichiers_ecrivains": ["scripts/s64_interfaces.py"], "fichiers_mentionnant_agenda": ["scripts/s64_interfaces.py", "scripts/s64_rapport.py"], "ecrivains_actifs": []}
```

### F1-03 — Les 4 interfaces RECOMPENSE/URGENCE/NOUVEAUTE/LIEN sont declarees, branchees sur la chimie, non activees, sans auto-start cache

- **Source** : Partie F · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture directe des ancrages et de leur scellement ; AST de tous les scripts pour tout appel aux fonctions interface_* et appliquer_stimulus ; recherche d'import de s64_interfaces et d'appels dans les surfaces talk/app/API ; verification que s64_interfaces n'est ni importe ni appele par ces surfaces.

**Preuve** :

```
aucun appel depuis talk/app/API : une activation partielle non demandee est impossible par les surfaces actives ; les seuls appels sont les tests S64
{"ancrages": [{"nom": "RECOMPENSE", "cle": "recompense", "role": "montee de la recompense percue", "declare": true, "active": false, "chimie": "scripts/s64_chimie.py", "interface": "s64_chimie.interface_recompense", "fonction_presente": true, "branche_s63": "absente du depot a la date S64 — interface prete, non activee", "test": "s64_chimie: test d'activation reussi (7/7)"}, {"nom": "URGENCE", "cle": "urgence", "role": "montee de la priorite d'action", "declare": true, "active": false, "chimie": "scripts/s64_chimie.py", "interface": "s64_chimie […]
```

### F1-04 — Verification negative globale : aucun script ou surface active ajoutes sans demande validee ; aucune fonctionnalite orpheline active

- **Source** : Partie F · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Liste git des fichiers ajoutes entre la baseline S62 f71fb2a et la cloture S64 ddb47ff ; correspondance de chaque script avec la demande S64 ; releve statique des imports et options des surfaces actives talk/app/API.

**Preuve** :

```
aucune fonctionnalite orpheline active identifiee ; epargner/proposer_question et les interfaces_externes existent mais ne sont pas branchees (dettes D2-04 et A1-04), pas cachees
{"n_fichiers_ajoutes_s64": 54, "scripts_ajoutes_s64": ["scripts/numenia.py", "scripts/s64_biographie.py", "scripts/s64_chimie.py", "scripts/s64_common.py", "scripts/s64_constructeur.py", "scripts/s64_identite.py", "scripts/s64_interfaces.py", "scripts/s64_rapport.py", "scripts/s64_rendu.py", "scripts/s64_verifs.py", "scripts/s64_voix.py"], "justification": {"scripts/numenia.py": "CLI talk --brut demandee par la liberte de pensee S64", "scripts/s64_biographie.py": "biographie vraie sourcee (S64 Partie B)", "scripts/s […]
```

### 3.7 Contraintes dures — 6 contrôle(s) passé(s)

### K1-01 — Les suites S56 (12/12), S54 (10/10) et S46b (10/10) sont revalidees integralement et les dossiers restaures a l'identique

- **Source** : Contraintes dures · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Execution independante des trois scripts de suite dans des sous-processus separes, avec snapshot complet des dossiers data/lab/s56, data/lab/s54, data/lab/s46b dans le dossier temporaire systeme avant execution, lecture des fichiers de resultats produits, puis restauration inconditionnelle et verification des hash d'arbre avant/apres.

**Preuve** :

```
{
 "suites": {
  "S56": {
   "script": "data/lab/s56/tests/suite_s56.py",
   "resultat": "data/lab/s56/tests/resultats.json",
   "code_retour": 0,
   "duree_s": 0.69,
   "resume": {
    "passed": 12,
    "total": 12,
    "ok": true,
    "attendu": 12,
    "details": [
     {
      "id": "T56-1",
      "ok": true
     },
     {
      "id": "T56-2",
      "ok": true
     },
     {
      "id": "T56-3",
      "ok": true
     },
     {
      "id": "T56-4",
      "ok": true
     },
     {
      "id": "T56-5",
      "ok": true
     },
     {
      "id": "T56-6",
      "ok": true
     },
     {
      "id": "T56-7",
      "ok": true
     },
     {
      "id": "T56-8",
      "ok": true
     },
     { […]
```

### K1-02 — Les digests memoire S43, dialogues S43 et coeur S40 sont inchanges

- **Source** : Contraintes dures · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Calcul SHA-256 direct des trois fichiers sur disque et comparaison aux digests de reference publies (S56/S40).

**Preuve** :

```
{
 "attendus": {
  "data/lab/s43/memoire.jsonl": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e",
  "data/lab/s43/dialogues.jsonl": "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee",
  "data/lab/s40/core/checkpoints/production.pt": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
 },
 "mesures": {
  "data/lab/s43/memoire.jsonl": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e",
  "data/lab/s43/dialogues.jsonl": "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee",
  "data/lab/s40/core/checkpoints/production.pt": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
 },
 "identiques": true
}
```

### K1-03 — S64 est intacte : aucun fichier touche par S64 n'a ete modifie (ni par les commits S65, ni dans le worktree)

- **Source** : Contraintes dures · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Enumeration git de tous les fichiers changes entre la baseline S62 f71fb2a et la cloture S64 ddb47ff ; comparaison SHA-256 du contenu canonique (fins de ligne CRLF du worktree Windows normalisees en LF comme le blob Git, binaires compares bruts) de chaque fichier courant avec son contenu au commit ddb47ff ; verification git diff ddb47ff..HEAD et git status sur ces memes fichiers.

**Preuve** :

```
{
 "fichiers_verifies": 55,
 "identiques": 55,
 "divergents": [],
 "commit_cloture": "ddb47ff S64 clôture : vérifications 35/35, rapport final vérifié (phrase exacte), correctifs d'audit",
 "diff_base_head": [],
 "statut_worktree": [],
 "details": [
  {
   "fichier": "data/constructeur/fiche.scellement.json",
   "ok": true,
   "sha_actuel": "bd2727ff813aae7218482f10ad024496ba34772d3538af4c05ff2ffd6cd2d378"
  },
  {
   "fichier": "data/constructeur/fiche.yaml",
   "ok": true,
   "sha_actuel": "6396f2ea68aad1bb2a6f1174f3da05998d7449cd480c2cf9bce4b2259fad6584"
  },
  {
   "fichier": "data/lab/s64/ancrages/ancrages.json",
   "ok": true,
   "sha_actuel": "b0c5281a2d7874aee4f2f2ec9000c087c1ce51280 […]
```

### K1-04 — Les scripts S65 sont 100 % hors ligne : aucune bibliotheque cliente reseau, aucune URL externe, aucun appel curl/wget

- **Source** : Contraintes dures · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Analyse AST des imports de chaque scripts/s65_*.py, recherche des schemas http(s) externes hors 127.0.0.1/localhost, recherche des commandes shell reseau ; seul s65_d_constructeur.py importe socket, uniquement pour instrumenter et refuser socket.connect/create_connection.

**Preuve** :

```
{
 "n_fichiers_scannes": 9,
 "fichiers": [
  "scripts/s65_a_chimie.py",
  "scripts/s65_b_liberte.py",
  "scripts/s65_c_identite.py",
  "scripts/s65_common.py",
  "scripts/s65_constraintes.py",
  "scripts/s65_d_constructeur.py",
  "scripts/s65_e_app.py",
  "scripts/s65_f_ancrages.py",
  "scripts/s65_rapport.py"
 ],
 "problemes": [],
 "details": [
  {
   "fichier": "scripts/s65_a_chimie.py",
   "imports": [
    "__future__",
    "copy",
    "json",
    "pathlib",
    "s64_chimie",
    "s64_identite",
    "s64_voix",
    "s65_common",
    "shutil",
    "sys",
    "tempfile",
    "time"
   ],
   "socket": false,
   "socket_ok": true,
   "urls_externes": [],
   "shell_reseau": [],
   "ok": true […]
```

### K1-05 — Les commits S65 ne touchent que les scripts s65_* et les artefacts data/lab/s65/** (aucune reparation S64)

- **Source** : Contraintes dures · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Liste git de tous les fichiers modifies ou ajoutes entre ddb47ff et HEAD ; filtre par prefixe autorise scripts/s65_ et data/lab/s65/.

**Preuve** :

```
{
 "n_fichiers_modifies": 29,
 "fichiers": [
  "data/lab/s65/constraintes.json",
  "data/lab/s65/e_visuel.json",
  "data/lab/s65/harnais/README.md",
  "data/lab/s65/harnais/scene_visuelle.py",
  "data/lab/s65/partie_a.json",
  "data/lab/s65/partie_b.json",
  "data/lab/s65/partie_c.json",
  "data/lab/s65/partie_d.json",
  "data/lab/s65/partie_e.json",
  "data/lab/s65/partie_f.json",
  "data/lab/s65/preuves_visuelles/01_organes.png",
  "data/lab/s65/preuves_visuelles/02_objectifs.png",
  "data/lab/s65/preuves_visuelles/03_fusion.png",
  "data/lab/s65/preuves_visuelles/04_journal.png",
  "data/lab/s65/preuves_visuelles/05_api.png",
  "data/lab/s65/preuves_visuelles/06_parler.png",
  "data/lab/s […]
```

### K1-06 — Aucun push n'a ete effectue : origin/main reste a d53b8bd

- **Source** : Contraintes dures · **Statut** : PASS · **Gravité** : —
- **Méthode indépendante** : Lecture directe de git rev-parse origin/main, HEAD et de la branche courante ; comparaison a la reference attendue d53b8bd.

**Preuve** :

```
{
 "origin_main": "d53b8bda7a518478308990f09c2109779ebaaa6e",
 "origin_attendu": "d53b8bd",
 "head_au_moment_du_controle": "13221aadb98e4c1759eee2b3f5ae29846c8b170c",
 "branche": "main",
 "commits_avance_locale": "41",
 "note": "Le commit de publication du rapport et de constraintes.json peut suivre ce controle ; il n'ajoute que des fichiers data/lab/s65/** et scripts/s65_* dans le perimetre autorise. La contrainte verifiee ici est origin/main == d53b8bd."
}
```

---

## 4. CORRECTIFS PROPOSÉS (non appliqués), classés par gravité

S65 ne répare rien. Les correctifs ci-dessous sont **proposés** et attendent une session dédiée ; aucun n'a été appliqué, S64 est restée intacte.

### Gravité MAJEURE (8)

- **A1-04** [ECHEC] Les 4 interfaces (RECOMPENSE/URGENCE/NOUVEAUTE/LIEN) et les axes/energie ont un effet comportemental mesurable — *Partie A* : Calculer l'etat de voix depuis les axes/energie (ou d'une matrice de transition), puis tester interface -> changement de sortie ; sinon declarer les interfaces non branchees.
- **B1-08** [ECHEC] L'application graphique ne consomme pas le filtre de rendu publie — *Partie B* : Brancher la table de rendu sur le chemin d'affichage des reponses dans l'app (derniere couche) ou publier que le filtre est CLI seulement.
- **C2-01** [ECHEC] Biographie : chaque souvenir fonde recalcule son hash (ligne source et journal cite S61/S62/S64) — *Partie C* : Reconstruire la biographie apres le dernier rapport et ne plus modifier le journal S64 apres construction, ou cesser de citer un hash de journal vivant.
- **C2-03** [ECHEC] Reponse a « raconte-moi ta naissance » : dates, verdicts et chiffres (95.83 %, 91.67 %, fusion 1.0, 0.012 s) conformes aux journaux — *Partie C* : Faire repondre Numenia a « raconte-moi ta naissance » depuis le recit de biographie (sourcee), et ajouter 0.012 s (present dans le journal S62, extra.duree_dissection_s, et les artefacts S62) au recit de biographie.
- **E1-02** [ECHEC] Les ecrans etat interne/chimie (7 profils) et biographie (narratif + sources) existent dans l'app — *Partie E* : Ajouter une session dediee : ecran d'etat interne/chimie (7 profils, valeurs, bascule) et ecran biographie (narratif + sources hashées).
- **E1-03** [ECHEC] Basculer un profil chimique depuis l'app produit un effet attendu, constate visuellement — *Partie E* : Exposer les 7 profils dans un ecran dedie avec selecteur et journaliser le profil actif (session dediee).
- **E1-04** [ECHEC] Demander une citation exacte depuis l'app produit l'affichage du mot entier entre guillemets — *Partie E* : Brancher s64_rendu et un ecran de dialogue/citation dans l'app (session dediee).
- **E1-05** [ECHEC] Le rendu du filtre est visible a l'ecran : mot masque p****n dans les reponses et citation exacte avec le mot entier — *Partie E* : Integrer l'affichage des reponses filterees et de la citation exacte dans l'app, avec le mode brut de l'operateur (session dediee).

### Gravité MOYENNE (11)

- **A1-02** [ECHEC] Chaque profil declare un declencheur et une dynamique dans son schema — *Partie A* : Ajouter a chaque profil deux champs explicites declencheur et dynamique, ou declarer que la description tient lieu de contrat.
- **A1-06** [ECHEC] Cas non prevu — profils simultanes : la chimie survit ou le signale — *Partie A* : Refuser explicitement les noms inconnus ou implementer une combinaison d'etats ; ajouter un test de profils simultanes.
- **B1-05** [ECHEC] La memoire stocke l'original : recherche du mot entier dans les fichiers memoire — *Partie B* : Soit prouver que la memoire S43 n'a jamais ete exposee a ce mot, soit ajouter un test de stockage memoire explicite avant rendu ; ne pas conclure a l'absence de filtrage avant stockage sans cette preuve.
- **D2-04** [ECHEC] L'epargne est branchee dans un parcours reel (talk, app ou API) et non seulement dans les tests — *Partie D* : Ajouter un controle de conversation unique (fatigue/frustration -> reponse courte et une seule question personnelle) partage par talk, app et API.
- **A1-08** [DETTE] Dette — cas non prevu « profil actif + organe en quarantaine » non injectable : aucun registre de quarantaine n'existe et la chimie ignore la quarantaine — *Partie A* : Creer un registre de quarantaine de test (ou exposer une entree en quarantaine) et verifier le couplage chimie-organes, ou acter formellement que la chimie n'est pas couplee a la quarantaine.
- **A1-09** [DETTE] Dette — chimie minimale sans metriques gated/latence/abstention et sans articulation quarantaine — *Partie A* : Declarer explicitement l'absence de ces dimensions ou les implementer dans une session dediee.
- **C1-05** [DETTE] Dette — etat emotionnel mixte non represente : nom inconnu -> calme silencieux, axes ignores — *Partie C* : Implementer une vraie combinaison d'etats (ex. ponderation des axes) ou refuser les profils non declares.
- **C3-04** [DETTE] Dette — voix a gabarits : une question hors lexique retombe sur le gabarit 'nom', aucune generation libre — *Partie C* : Declarer la voix comme gabarits et non generation libre, ou brancher un decodeur de langue sur le coeur S40.
- **E1-06** [DETTE] Dette de methode — correction d'un champ dans l'app : effet observe par harnais sur widgets Tk reels, mais clic souris OS physique non delivre — *Partie E* : Refaire la passe visuelle avec un clic souris OS reel quand la fenetre peut etre activee au premier plan (session dediee) ; conserver le resultat du harnais comme preuve intermediaire.
- **E1-07** [DETTE] Les troncatures visuelles (dont la troncature deja connue de S62) sont corrigees — *Partie E* : Elargir/redimensionner les colonnes, ajouter un defilement horizontal ou un retour a la ligne, et adapter la hauteur des zones de detail ; corriger la troncature S62 dans une session dediee.
- **E1-09** [DETTE] La section « FICHE COMPLETE (SCELLEE, 100 % LOCALE...) » du CONSTRUCTEUR est visible dans la fenetre — *Partie E* : Rendre le panneau CONSTRUCTEUR defilant ou reduire la hauteur des tableaux pour que la fiche complete soit visible (session dediee).

### Gravité FAIBLE (4)

- **D2-07** [ECHEC] L'ancienne valeur de la fiche ne subsiste nulle part apres correction — *Partie D* : Decider si la trace d'audit est une exception admise (la conserver) ou la retirer ; le critere 'ne subsiste nulle part' est littéralement faux aujourd'hui.
- **A1-12** [DETTE] Dette — scellement par sha256 non signe (rescellement possible par un acteur local) — *Partie A* : Ajouter une signature ou un HMAC avec cle locale pour un scellement infalsifiable.
- **C3-03** [DETTE] Dette — 3 tics de langue declares dans le profil de voix ne sont jamais realises par le generateur — *Partie C* : Retirer les tics non realises du profil publie ou les implementer dans la voix.
- **E1-08** [DETTE] L'en-tete de l'application S64 est coherent avec la version S64 — *Partie E* : Mettre a jour le libelle d'en-tete vers la session courante (S64/S65).

### Ordre de priorité recommandé (dérivé des données)

1. **Gravité MAJEURE** — échecs : A1-04, B1-08, C2-01, C2-03, E1-02, E1-03, E1-04, E1-05.
3. **Gravité MOYENNE** — échecs : A1-02, A1-06, B1-05, D2-04 ; dettes : A1-08, A1-09, C1-05, C3-04, E1-06, E1-07, E1-09.
4. **Gravité FAIBLE** — échecs : D2-07 ; dettes : A1-12, C3-03, E1-08.

---

La Naissance a été vérifiée par un regard extérieur : chaque affirmation de S64 a été confrontée à la réalité — ce qui tient est prouvé, ce qui plie est publié
