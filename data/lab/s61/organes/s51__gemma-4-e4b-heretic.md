# Fiche d'organe — s51__gemma-4-e4b-heretic

- **Source** : `models/inbox/gemma-4-e4b-heretic.json` (manifeste `models/inbox/gemma-4-e4b-heretic.json`)
- **Architecture** : clip · famille **transformeur causal dense** · formats gguf
- **Taille** : 6.33 Go · parametres 7996157674 · deja quantifie (F32)
- **Modalites** : texte → texte
- **Capacite / tache probable** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (carte Hugging Face (S51)) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 8158.6 Mo estimes · 5012.9 Mo observes a la sonde
- **Dependances** : llama_cpp (runtime python local) (disponible)
- **Loi 9** : organe-s51__gemma-4-e4b-heretic-aa250c79 (code 20, couverture 1.0, 1411 tenseurs lus)

## Sonde

- Entree : texte neutre : Bonjour. Dis en une phrase courte ce que tu sais faire.
- Sortie : Je suis un modèle linguistique entraîné à comprendre et générer du texte sur une grande variété de sujets.
- Duree : 8.47 s
- Tache observee : texte -> texte (reponse conversationnelle)

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.

## Verdict S61

- **Verdict** : 🟢 integré
- **Statut** : integre
- **Motif** : egalite S60 >= seuil, systeme vert, fusion non degradee
- **Egalite S60** : ratio 100.0 % (seuil 95 %)
- **Config** : `configs/s61/organes/s51__gemma-4-e4b-heretic.yaml`
