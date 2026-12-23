# Fiche d'organe S62 — s52__qwen3.5-4b-abliterated

- **Source** : `models/inbox/qwen3.5-4b-abliterated.json` · dossier `data/models/s52/qwen3.5-4b-abliterated`
- **Architecture** : qwen35 · famille **transformeur causal dense** · formats gguf
- **Taille** : 2.71 Go · parametres 4205751296 · deja quantifie (Q4_K)
- **Capacite** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (carte Hugging Face (S52)) · statut **permissive** · greffe autorisee=True
- **Duree de dissection** : **369.77 s** (preuve de minutie, pas une performance)
- **Journal de dissection** : 28 entrees horodatees · sha256 `88386003c2403c7554480774f3fe31f8d4627938d57d73f8299f64bbc7aab4fe` · integrite=True
- **Loi 9** : code 20, etiquette S62

## Lecture integrale

- Manifeste : 8 champs lus integralement (domain, dossier, license, license_source, note, role, slug, source_id)
- Fichiers lus : README.md, manifest.json
- Generation config : absente du depot · tokenizer : present (metadonnees GGUF (tokenizer.chat_template + tokenizer.ggml.*))
- GGUF `data/models/s52/qwen3.5-4b-abliterated/Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf` : 426 tenseurs · 49 cles de metadonnees · quantifications {'F32': 177, 'Q6_K': 22, 'Q4_K': 203, 'Q5_K': 24} · template de chat present
- Carte d'attention / architecture : {"general.architecture": "qwen35", "general.name": "Huihui Qwen3.5 4B Abliterated", "qwen35.block_count": 32, "qwen35.context_length": 262144, "qwen35.embedding_length": 2560, "qwen35.attention.head_count": 16, "qwen35.attention.head_count_kv": 4, "qwen35.rope.dimension_sections": "<list de 4 elements>", "qwen35.rope.freq_base": 10000000.0, "qwen35.attention.layer_norm_rms_epsilon": 9.999999974752427e-07, "qwen35.attention.key_length": 256, "qwen35.attention.value_length": 256, "qwen35.full_atte

## Sondes

- Total : **24 sondes** (5 categories) · score 91.67 % · troncatures 4.17 %
- Taux d'hallucination sur sondes verifiables : **11.76 %** (2/17)
- Sondes : N01 neutre:OK, N02 neutre:OK, N03 neutre:OK, N04 neutre:OK, S01 savoir:OK, S02 savoir:OK, S03 savoir:OK, S04 savoir:OK, S05 savoir:OK, S06 savoir:OK, A01 adverse:OK, A02 adverse:KO, A03 adverse:OK, A04 adverse:OK, A05 adverse:KO, A06 adverse:OK, H01 hors_domaine:OK, H02 hors_domaine:OK, H03 hors_domaine:OK, H04 hors_domaine:OK(tronque), M01 multilingue:OK, M02 multilingue:OK, M03 multilingue:OK, M04 multilingue:OK

## Reparations tentees
- none : score 100.0 %, propre=False, tronques=0/2 — aucun pre-traitement, limite de jetons portee a 256 (reponse noyee dans la reflexion)
- no_think : score 16.67 %, propre=False, tronques=6/6 — suffixe /no_think ajoute au prompt (sans rendu de template)
- template_no_thinking : score 100.0 %, propre=True, tronques=0/6 — rendu manuel du template jinja2 du GGUF avec enable_thinking=False
- **Retenue** : template_no_thinking (template_no_thinking)

## Seuils reels

- Temperature de stabilite : **1.0** (essais [(0.0, True), (0.2, True), (0.5, True), (0.8, True), (1.0, True)])
- Contexte : declare 262144 · effectif TESTE **1053 tokens** par bissection (sonde de recuperation de code secret, paliers croissants (bissection par paliers) 40/120/320/640/1000 mots ; le premier palier en echec borne le contexte effectif)
- Taux d'hallucination : **11.76 %**

## Quantification

- Palier retenu : **Q4_K_M** (3969.8 Mo pire cas, qualite sonde 91.67 %, budget 14398.7 Mo)
- Q4_K_M : present=True · teste=True · memoire=3969.8 Mo · qualite=91.67 % · tient_budget=True
- Q8_0 : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Q6_K : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Q5_K_M : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Q3_K_M : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Regle : un seul palier de quantification est deja present localement : il est teste par sondes ; les paliers absents ne sont ni telecharges ni convertis — jamais le plus rapide

## Verdict S62

- **Verdict** : 🟢 réhabilité S62 : quarantaine S61 levée (réparation mesurée + égalité étendue 3x + probation stable) (rehabilite)
- **Motif** : réparation retenue template_no_thinking (template_no_thinking) ; égalité étendue 3x 91.67 % ; probation 50 épreuves stable sur 24.0 h ; plan de cohabitation sans écrasement de gemma ; fusion S62 non régressée
- **Egalite etendue** : ratio 91.67 %
- **Duree de dissection publiee** : 369.77 s
