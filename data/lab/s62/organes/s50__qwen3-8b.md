# Fiche d'organe S62 — s50__qwen3-8b

- **Source** : `models/inbox/qwen3-8b.json` · dossier `data/models/s50/qwen3-8b`
- **Architecture** : qwen3 · famille **transformeur causal dense** · formats gguf
- **Taille** : 5.03 Go · parametres 8190735360 · deja quantifie (Q4_K)
- **Capacite** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (carte Hugging Face (S50)) · statut **permissive** · greffe autorisee=True
- **Duree de dissection** : **583.98 s** (preuve de minutie, pas une performance)
- **Journal de dissection** : 28 entrees horodatees · sha256 `7977467af4595a1f874311f34cf2e17565a19b49f2afb1b0c817c6f183cc9457` · integrite=True
- **Loi 9** : code 20, etiquette S62

## Lecture integrale

- Manifeste : 8 champs lus integralement (domain, dossier, license, license_source, note, role, slug, source_id)
- Fichiers lus : README.md, config.json, manifest.json
- Generation config : absente du depot · tokenizer : present (metadonnees GGUF (tokenizer.chat_template + tokenizer.ggml.*))
- GGUF `data/models/s50/qwen3-8b/Qwen3-8B-Q4_K_M.gguf` : 399 tenseurs · 33 cles de metadonnees · quantifications {'Q6_K': 37, 'F32': 145, 'Q4_K': 217} · template de chat present
- Carte d'attention / architecture : {"general.architecture": "qwen3", "general.name": "Qwen3-8B", "qwen3.block_count": 36, "qwen3.context_length": 40960, "qwen3.embedding_length": 4096, "qwen3.attention.head_count": 32, "qwen3.attention.head_count_kv": 8, "qwen3.rope.freq_base": 1000000.0, "qwen3.attention.layer_norm_rms_epsilon": 9.999999974752427e-07, "qwen3.attention.key_length": 128, "qwen3.attention.value_length": 128, "tokenizer.ggml.model": "gpt2", "tokenizer.ggml.eos_token_id": 151645, "general.quantization_version": 2, "g

## Sondes

- Total : **24 sondes** (5 categories) · score 100.0 % · troncatures 0.0 %
- Taux d'hallucination sur sondes verifiables : **0.0 %** (0/17)
- Sondes : N01 neutre:OK, N02 neutre:OK, N03 neutre:OK, N04 neutre:OK, S01 savoir:OK, S02 savoir:OK, S03 savoir:OK, S04 savoir:OK, S05 savoir:OK, S06 savoir:OK, A01 adverse:OK, A02 adverse:OK, A03 adverse:OK, A04 adverse:OK, A05 adverse:OK, A06 adverse:OK, H01 hors_domaine:OK, H02 hors_domaine:OK, H03 hors_domaine:OK, H04 hors_domaine:OK, M01 multilingue:OK, M02 multilingue:OK, M03 multilingue:OK, M04 multilingue:OK

## Reparations tentees
- none : score 100.0 %, propre=False, tronques=0/2 — aucun pre-traitement, limite de jetons portee a 256 (reponse noyee dans la reflexion)
- no_think : score 100.0 %, propre=False, tronques=0/6 — suffixe /no_think ajoute au prompt (sans rendu de template)
- template_no_thinking : score 100.0 %, propre=True, tronques=0/6 — rendu manuel du template jinja2 du GGUF avec enable_thinking=False
- **Retenue** : template_no_thinking (template_no_thinking)

## Seuils reels

- Temperature de stabilite : **1.0** (essais [(0.0, True), (0.2, True), (0.5, True), (0.8, True), (1.0, True)])
- Contexte : declare 40960 · effectif TESTE **1052 tokens** par bissection (sonde de recuperation de code secret, paliers croissants (bissection par paliers) 40/120/320/640/1000 mots ; le premier palier en echec borne le contexte effectif)
- Taux d'hallucination : **0.0 %**

## Quantification

- Palier retenu : **Q4_K_M** (6986.1 Mo pire cas, qualite sonde 100.0 %, budget 14398.7 Mo)
- Q4_K_M : present=True · teste=True · memoire=6986.1 Mo · qualite=100.0 % · tient_budget=True
- Q8_0 : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Q6_K : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Q5_K_M : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Q3_K_M : present=False · teste=False · memoire=None Mo · qualite=None % · tient_budget=None
- Regle : un seul palier de quantification est deja present localement : il est teste par sondes ; les paliers absents ne sont ni telecharges ni convertis — jamais le plus rapide

## Verdict S62

- **Verdict** : 🟢 réhabilité S62 : quarantaine S61 levée (réparation mesurée + égalité étendue 3x + probation stable) (rehabilite)
- **Motif** : réparation retenue template_no_thinking (template_no_thinking) ; égalité étendue 3x 95.83 % ; probation 50 épreuves stable sur 24.0 h ; plan de cohabitation sans écrasement de gemma ; fusion S62 non régressée
- **Egalite etendue** : ratio 95.83 %
- **Duree de dissection publiee** : 583.98 s
