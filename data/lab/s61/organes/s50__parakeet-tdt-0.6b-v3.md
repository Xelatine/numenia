# Fiche d'organe — s50__parakeet-tdt-0.6b-v3

- **Source** : `data/models/s50/parakeet-tdt-0.6b-v3` (manifeste `data/models/s50/parakeet-tdt-0.6b-v3/manifest.json`)
- **Architecture** : asr · famille **STT (audio -> texte)** · formats gguf, nemo, safetensors
- **Taille** : 5.73 Go · parametres 1264386468 · deja quantifie (F32)
- **Modalites** : audio → texte
- **Capacite / tache probable** : `audio.transcription` — transcription audio -> texte
- **Licence** : cc-by-4.0 (manifeste) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 7414.5 Mo estimes · 3095.4 Mo observes a la sonde
- **Dependances** : llama_cpp (runtime python local) (disponible); transformers + torch (venv) (disponible)
- **Loi 9** : organe-s50__parakeet-tdt-0.6b-v3-54d51a8e (code 20, couverture 1.0, 723 tenseurs lus)

## Sonde

- Entree : entree neutre (audio_parakeet)
- Sortie : {"audio": "G:\\mycelia\\data\\lab\\s60\\assets\\audio\\A01_propre.wav", "texte": "Coucou, moi c'est Niha, ton avatar. On va bien s'amuser ensemble aujourd'hui, tu vas voir."}
- Duree : 18.02 s
- Tache observee : transcription audio -> texte

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.
