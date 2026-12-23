# Fiche d'organe — s52__qwen3.5-4b-abliterated

- **Source** : `models/inbox/qwen3.5-4b-abliterated.json` (manifeste `models/inbox/qwen3.5-4b-abliterated.json`)
- **Architecture** : qwen35 · famille **transformeur causal dense** · formats gguf
- **Taille** : 2.71 Go · parametres 4205751296 · deja quantifie (Q4_K)
- **Modalites** : texte → texte
- **Capacite / tache probable** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (carte Hugging Face (S52)) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 3634.4 Mo estimes · 4263.5 Mo observes a la sonde
- **Dependances** : llama_cpp (runtime python local) (disponible)
- **Loi 9** : organe-s52__qwen3.5-4b-abliterated-5035021b (code 20, couverture 1.0, 426 tenseurs lus)

## Sonde

- Entree : texte neutre : Bonjour. Dis en une phrase courte ce que tu sais faire.
- Sortie : Thinking Process:

1.  **Analyze the Request:**
    *   Language: French ("Bonjour. Dis en une phrase courte ce que tu sais
- Duree : 9.03 s
- Tache observee : texte -> texte (reponse conversationnelle)

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.

## Verdict S61

- **Verdict** : 🟡 quarantaine (🟡 retard documenté, fusion en baisse)
- **Statut** : quarantaine
- **Motif** : degrade le score de fusion : 0.9625 -> 0.75 (delta -0.2125) ; quarantaine automatique, config jamais active
- **Egalite S60** : ratio 87.5 % (seuil 95 %)
- **Config** : `configs/s61/organes/s52__qwen3.5-4b-abliterated.yaml`
