# Fiche d'organe — s50__qwen3-4b

- **Source** : `data/models/s50/qwen3-4b` (manifeste `data/models/s50/qwen3-4b/manifest.json`)
- **Architecture** : qwen3 · famille **transformeur causal dense** · formats gguf
- **Taille** : 2.5 Go · parametres 4022468096 · deja quantifie (Q4_K)
- **Modalites** : texte → texte
- **Capacite / tache probable** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (manifeste) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 3371.6 Mo estimes · 4458.0 Mo observes a la sonde
- **Dependances** : llama_cpp (runtime python local) (disponible)
- **Loi 9** : organe-s50__qwen3-4b-40119f5e (code 20, couverture 1.0, 398 tenseurs lus)

## Sonde

- Entree : texte neutre : Bonjour. Dis en une phrase courte ce que tu sais faire.
- Sortie : Je suis un modèle de langage à très grande échelle capable de répondre à des questions, de créer du contenu écrit, de raisonner logiquement
- Duree : 7.85 s
- Tache observee : texte -> texte (reponse conversationnelle)

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.
