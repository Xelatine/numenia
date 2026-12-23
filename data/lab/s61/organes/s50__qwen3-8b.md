# Fiche d'organe — s50__qwen3-8b

- **Source** : `models/inbox/qwen3-8b.json` (manifeste `models/inbox/qwen3-8b.json`)
- **Architecture** : qwen3 · famille **transformeur causal dense** · formats gguf
- **Taille** : 5.03 Go · parametres 8190735360 · deja quantifie (Q4_K)
- **Modalites** : texte → texte
- **Capacite / tache probable** : `texte.generer` — generation de texte (questions, reponses, calculs)
- **Licence** : apache-2.0 (carte Hugging Face (S50)) · non commerciale=False · greffe autorisee=True
- **Budget memoire** : 6534.7 Mo estimes · 8054.4 Mo observes a la sonde
- **Dependances** : llama_cpp (runtime python local) (disponible)
- **Loi 9** : organe-s50__qwen3-8b-10d34309 (code 20, couverture 1.0, 399 tenseurs lus)

## Sonde

- Entree : texte neutre : Bonjour. Dis en une phrase courte ce que tu sais faire.
- Sortie : <think>
Okay, the user asked me to say in one short sentence what I can do. Let me think. I need to be concise but cover the main
- Duree : 13.07 s
- Tache observee : texte -> texte (reponse conversationnelle)

## Limites

- Lecture des en-tetes, configs et tokenizers uniquement ; aucun poids modifie.
- La tache probable est une estimation ; le verdict d'egalite vient de la boucle S61 sur jeu scelle.

## Verdict S61

- **Verdict** : 🟡 quarantaine (🟡 retard documenté, fusion en baisse)
- **Statut** : quarantaine
- **Motif** : degrade le score de fusion : 0.9625 -> 0.75 (delta -0.2125) ; quarantaine automatique, config jamais active
- **Egalite S60** : ratio 87.5 % (seuil 95 %)
- **Config** : `configs/s61/organes/s50__qwen3-8b.yaml`
