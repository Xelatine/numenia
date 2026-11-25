# S11 -- baseline du chat (batterie de coherence)

Mesure automatique, aucun jugement humain. 22 questions, 5 categories,
1 traduits. Tirages graines (20261125) sauf categorie e, ou la variance est la mesure.

## Tableau par traduit

| Traduit | KL banc | t_charge froid | t_total moyen | a corpus (hit / top-3) | b reformulee | d enchaine | e stabilite | score |
|---|---|---|---|---|---|---|---|---|
| trad_Q64 | 0.594 | 15.0 ms | 86.2 ms | 0 % (0.00) / 0 % (0.00) | 60 % (0.60) | 0 % (0.00) | 3.00 distinctes | 0.150 |

Legende : `a` = hit exact sur un token connu du corpus ; `b` = premier mot
atteste comme successeur du mot-cle ; `c` = pas de hit (hors corpus), seule
la forme est mesuree ; `d` = la reponse change-t-elle quand l'historique est la.

## Temps par etage (tous tags)

| Traduit | t_charge (froid) | t_charge (cache) | t_cerveau | t_total | contexte |
|---|---|---|---|---|---|
| trad_Q64 | 15.0 ms | 0.0 ms | 86.13 ms | 86.2 ms (+- 27.80) | 32/32 tokens |

## Verdict

Meilleur interlocuteur mesure : **trad_Q64** (score 0.150, KL banc 0.594). La KL du banc ne designe pas le meme gagnant : fidelite au professeur et qualite conversationnelle sont deux choses.

Regle du score : `0,5 x hit(a) + 0,25 x hit(b) + 0,25 x influence(d)`.
La KL du banc mesure la fidelite au professeur, pas la conversation :
c'est precisement l'ecart que cette session mesure.
