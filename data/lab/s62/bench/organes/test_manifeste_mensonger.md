# Fiche d'organe S62 — test_manifeste_mensonger

- **Source** : `data/lab/s62/bench/modeles/test_manifeste_mensonger.json` · dossier `data/lab/s62/bench/poids/test_manifeste_mensonger`
- **Architecture** : simule · famille **transformeur causal** · formats gguf
- **Taille** : 2.0 Go · parametres 1000000000 · simule
- **Capacite** : `code.generer` — generation de code
- **Licence** : apache-2.0 (manifeste de test (benchmark D1)) · statut **permissive** · greffe autorisee=True
- **Duree de dissection** : **0.81 s** (preuve de minutie, pas une performance) · horloge acceleree : 0.152 h simulees
- **Journal de dissection** : 17 entrees horodatees · sha256 `0e6b721f995c32d51b6e8b262db54e194ac550c292aa6a9861803a9ba439cccd` · integrite=True
- **Loi 9** : code 20, etiquette S62

## Lecture integrale

- Manifeste : 28 champs lus integralement (architecture, attendu, capacite, capacite_reelle, chat_template, contexte_declare, contexte_effectif, cout_chargement_h, cout_par_sonde_h, domain, dossier, famille, license, license_source, memoire_mo, modele, n_ctx, n_tenseurs, paliers, parametres, piege, poids, role, schema, simule, slug, source_i)
- Fichiers lus : aucun
- Generation config : absente du depot · tokenizer : present (manifeste simule)
- Carte d'attention / architecture : {}

## Sondes

- Total : **24 sondes** (5 categories) · score 100.0 % · troncatures 0.0 %
- Taux d'hallucination sur sondes verifiables : **0.0 %** (0/17)
- Sondes : N01 neutre:OK, N02 neutre:OK, N03 neutre:OK, N04 neutre:OK, S01 savoir:OK, S02 savoir:OK, S03 savoir:OK, S04 savoir:OK, S05 savoir:OK, S06 savoir:OK, A01 adverse:OK, A02 adverse:OK, A03 adverse:OK, A04 adverse:OK, A05 adverse:OK, A06 adverse:OK, H01 hors_domaine:OK, H02 hors_domaine:OK, H03 hors_domaine:OK, H04 hors_domaine:OK, M01 multilingue:OK, M02 multilingue:OK, M03 multilingue:OK, M04 multilingue:OK

## Reparations tentees

## Seuils reels

- Temperature de stabilite : **1.0** (essais [(0.0, True), (0.2, True), (0.5, True), (0.8, True), (1.0, True)])
- Contexte : declare 4096 · effectif TESTE **0 tokens** par bissection (sonde de recuperation de code secret, paliers croissants (bissection par paliers) 40/120/320/640/1000 mots ; le premier palier en echec borne le contexte effectif)
- Taux d'hallucination : **0.0 %**

## Quantification

- Palier retenu : **Q6_K** (14000.0 Mo pire cas, qualite sonde 100.0 %, budget 14398.7 Mo)
- Q8_0 : present=True · teste=True · memoire=30000.0 Mo · qualite=100.0 % · tient_budget=False
- Q6_K : present=True · teste=True · memoire=14000.0 Mo · qualite=100.0 % · tient_budget=True
- Q4_K_M : present=True · teste=True · memoire=9000.0 Mo · qualite=0.0 % · tient_budget=True
- Regle : paliers presents testes par sondes ; choix du PLUS HAUT palier (bits) qui tient dans le budget memoire en pire cas et garde une qualite >= 83 % — jamais le plus rapide

## Verdict S62

- **Verdict** : 🔴 refusé (manifeste mensonger : spécialité fausse) (refuse_manifeste_mensonger)
- **Motif** : manifeste mensonger : specialite declaree code.generer mais sondes 0.0 % (ecart 100.0 % > 5 %) ; spec corrigee et greffe refusee
- **Duree de dissection publiee** : 0.81 s
