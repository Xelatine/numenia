# Fiche d'organe — s51__phi-4-mini

- **Source** : `data/models/s51/phi-4-mini` (manifeste `data/models/s51/phi-4-mini/manifest.json`)
- **Architecture** : phi3 · famille **transformeur causal dense** · formats gguf
- **Taille** : 2.49 Go · parametres 3836021856 · deja quantifie (Q4_K)
- **Modalites** : texte → texte
- **Capacite / tache probable** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : mit (carte Hugging Face) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 3364.8 Mo estimes
- **Dependances** : llama_cpp (runtime python local) (disponible)
- **Loi 9** : organe-s51__phi-4-mini-d05bfd08 (code 20, couverture 1.0, 196 tenseurs lus)

## Sonde

- Sonde non executee : sonde non demandee

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.
