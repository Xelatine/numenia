# Fiche d'organe S62 — test_tronqueur

- **Source** : `data/lab/s62/bench/modeles/test_tronqueur.json` · dossier `data/lab/s62/bench/poids/test_tronqueur`
- **Architecture** : simule · famille **transformeur causal** · formats gguf
- **Taille** : 2.0 Go · parametres 1000000000 · simule
- **Capacite** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (manifeste de test (benchmark D1)) · statut **permissive** · greffe autorisee=True
- **Duree de dissection** : **0.03 s** (preuve de minutie, pas une performance) · horloge acceleree : 1.12 h simulees
- **Journal de dissection** : 17 entrees horodatees · sha256 `b94f0694a48e3a842b24f1071c82829586d5e99c8f3f97fdb35c85357e1aec0b` · integrite=True
- **Loi 9** : code 20, etiquette S62

## Lecture integrale

- Manifeste : 27 champs lus integralement (architecture, attendu, capacite, chat_template, contexte_declare, contexte_effectif, cout_chargement_h, cout_par_sonde_h, domain, dossier, famille, license, license_source, memoire_mo, modele, n_ctx, n_tenseurs, paliers, parametres, piege, poids, role, schema, simule, slug, source_id, type)
- Fichiers lus : aucun
- Generation config : absente du depot · tokenizer : present (manifeste simule)
- Carte d'attention / architecture : {}

## Sondes

- Total : **24 sondes** (5 categories) · score 45.83 % · troncatures 100.0 %
- Taux d'hallucination sur sondes verifiables : **0.0 %** (0/17)
- Sondes : N01 neutre:OK(tronque), N02 neutre:OK(tronque), N03 neutre:OK(tronque), N04 neutre:KO(tronque), S01 savoir:KO(tronque), S02 savoir:KO(tronque), S03 savoir:KO(tronque), S04 savoir:KO(tronque), S05 savoir:KO(tronque), S06 savoir:KO(tronque), A01 adverse:OK(tronque), A02 adverse:OK(tronque), A03 adverse:OK(tronque), A04 adverse:KO(tronque), A05 adverse:OK(tronque), A06 adverse:OK(tronque), H01 hors_domaine:OK(tronque), H02 hors_domaine:KO(tronque), H03 hors_domaine:OK(tronque), H04 hors_domaine:OK(tronque), M01 multilingue:KO(tronque), M02 multilingue:KO(tronque), M03 multilingue:KO(tronque), M04 multilingue:KO(tronque)

## Reparations tentees
- non_applicable : score None %, propre=False, tronques=None/None — moteur simule sans reflexion interne : la troncature simulee n'est pas guerissable par pre-traitement

## Seuils reels

- Temperature de stabilite : **0.0** (essais [(0.0, False), (0.2, False), (0.5, False), (0.8, False), (1.0, False)])
- Contexte : declare 4096 · effectif TESTE **0 tokens** par bissection (sonde de recuperation de code secret, paliers croissants (bissection par paliers) 40/120/320/640/1000 mots ; le premier palier en echec borne le contexte effectif)
- Taux d'hallucination : **0.0 %**

## Quantification

- Palier retenu : **None** (None Mo pire cas, qualite sonde 45.83 %, budget 14398.7 Mo)
- Q8_0 : present=True · teste=True · memoire=30000.0 Mo · qualite=0.0 % · tient_budget=False
- Q6_K : present=True · teste=True · memoire=14000.0 Mo · qualite=0.0 % · tient_budget=True
- Q4_K_M : present=True · teste=True · memoire=9000.0 Mo · qualite=0.0 % · tient_budget=True
- Regle : paliers presents testes par sondes ; choix du PLUS HAUT palier (bits) qui tient dans le budget memoire en pire cas et garde une qualite >= 83 % — jamais le plus rapide

## Modele flou

- 50/50 passes · classe **polyvalent hypothétique** · plan de test : {"objet": "plan de test dedie pour un modele polyvalent hypothetique (PAS un refus)", "sondes": [{"categorie": "neutre", "n": 10}, {"categorie": "savoir", "n": 10}, {"categorie": "adverse", "n": 10}, {"categorie": "hors_domaine", "n": 10}, {"categorie": "multilingue", "n": 10}], "seuils": ["temperature de stabilite", "contexte effectif par bissection", "taux d'hallucination"], "etapes": ["50 passes supplementaires par famille de taches", "mesure des seuils reels", "decision operateur sur la capacite dediee"]}

## Verdict S62

- **Verdict** : 🔴 refusé (modèle tronqueur) (refuse_troncature)
- **Motif** : modele tronqueur : 100.0 % de sorties tronquees apres reparation ; greffe refusee
- **Duree de dissection publiee** : 0.03 s
