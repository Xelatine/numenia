# Fiche d'organe S62 — s50__kokoro-82m

- **Source** : `models/inbox/kokoro-82m.json` · dossier `data/models/s50/kokoro-82m`
- **Architecture** : non lue · famille **TTS (texte -> audio)** · formats pt, pth
- **Taille** : 0.36 Go · parametres None · poids PyTorch non convertis (necessite le code du modele)
- **Capacite** : `audio.synthese` — synthese texte -> audio
- **Licence** : apache-2.0 (carte Hugging Face (S50)) · statut **permissive** · greffe autorisee=True
- **Duree de dissection** : **21.418 s** (preuve de minutie, pas une performance)
- **Journal de dissection** : 11 entrees horodatees · sha256 `794429017e47052e2d700c2bd45dde0688234c359c0df29a8280873d58b91043` · integrite=True
- **Loi 9** : code 20, etiquette S62

## Lecture integrale

- Manifeste : 8 champs lus integralement (domain, dossier, license, license_source, note, role, slug, source_id)
- Fichiers lus : README.md, config.json, manifest.json
- Generation config : absente du depot · tokenizer : absent (fichiers locaux)
- Carte d'attention / architecture : {}

## Sondes

- Total : **0 sondes** (0 categories) · score None % · troncatures None %
- Taux d'hallucination sur sondes verifiables : **None %** (0/0)
- Sondes : 

## Refus technique devient porte

- Statut : **porte_ouverte_substitution** — refus technique transforme en porte : substitution locale validee
- Voie 1 (runtime_natif) : echec — module kokoro absent, module misaki absent, aucun code d'inference kokoro local ; aucun telechargement autorise
- Voie 2 (substitution_runtime_local) : ok — substitution validee : texte -> parole avec Piper local (data/lab/s31/voix/fr_FR-siwis-medium.onnx), WAV 65580 octets en 1.713 s ; aller-retour voix -> texte Parakeet : « La réponse est 12. »
- Voie 3 (portage_leger) : echec — poids lisibles par torch (state_dict charge), mais la logique d'inference kokoro (StyleTTS2 + phonemiseur misaki) est absente : portage leger non abouti, bloquants listes

## Verdict S62

- **Verdict** : 🟢 porte ouverte par substitution locale (poids originaires non greffés) (substitution_validee)
- **Motif** : refus technique transforme en porte : substitution locale validee : {'runtime': 'piper local (voix deja presente)', 'voix': 'data/lab/s31/voix/fr_FR-siwis-medium.onnx'}
- **Duree de dissection publiee** : 21.418 s
