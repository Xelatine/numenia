# S9-B -- distillation comportementale

Le professeur n'a ete vu qu'a travers un fichier de reponses :
`data/lab/s9/blackbox/reponses.json` (top-32 brut + entropie par position).
Le script qui distille ne charge jamais le modele.

| Semence | Pas demandes | KL fichier | Top-3 identiques | Par poids (meme donneur) | Verdict |
|---|---|---|---|---|---|
| 1 | 600 | 0.6356 | 0.0218 | 0.4424, 0.4478, 0.425 | 🟡 |
| 2 | 1200 | 1.0003 | 0.0460 | 0.4424, 0.4478, 0.425 | 🔴 |
| 3 | 600 | 0.6105 | 0.0339 | 0.4424, 0.4478, 0.425 | 🟡 |

KL par les poids du meme donneur : 0,4250-0,4478.
Deux semences sur trois tombent a 0,61-0,64, soit x1,4 la traduction par poids :
meme ordre de grandeur, sans jamais voir un tenseur.
