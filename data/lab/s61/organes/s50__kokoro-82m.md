# Fiche d'organe — s50__kokoro-82m

- **Source** : `models/inbox/kokoro-82m.json` (manifeste `models/inbox/kokoro-82m.json`)
- **Architecture** : non lue · famille **TTS (texte -> audio)** · formats pt, pth
- **Taille** : 0.36 Go · parametres non lus · poids PyTorch non convertis (necessite le code du modele)
- **Modalites** : texte → audio
- **Capacite / tache probable** : `audio.synthese` — synthese texte -> audio
- **Licence** : apache-2.0 (carte Hugging Face (S50)) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 694.3 Mo estimes
- **Dependances** : transformers + torch (venv) (disponible); module kokoro (absent) ou classe Qwen3TTS (absente de transformers 5.27.1) (absent)
- **Loi 9** : organe-s50__kokoro-82m-b890e17b (code 20, couverture 1.0, 0 tenseurs lus)

## Sonde

- Sonde non executee : aucun runtime local executable pour la capacite audio.synthese (formats pt, pth)

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.

## Verdict S61

- **Verdict** : 🔴 refusé
- **Statut** : refuse_non_executable
- **Motif** : aucune greffe sans tunnel complet : appel isole impossible (aucun runtime local executable pour la capacite audio.synthese (formats pt, pth))
