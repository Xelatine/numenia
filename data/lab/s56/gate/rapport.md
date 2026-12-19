# S56 — Gate de l'orchestrateur

Date : 2026-12-16T16:24:22+00:00. Session S56.

## Protocole

- Source : 546 traces S55 (`data/lab/s55/preuves/*.json`), 13 organes × 40 items + 26 appels persistants.
- Test scellé AVANT entraînement : ['A02', 'A04', 'M05', 'M08', 'Q01', 'Q07', 'S04', 'S06', 'S08', 'S14'] (f75ea49d82053fdc…), 10 items × 13 organes = 130 traces.
- Entraînement : 416 traces (30 items + 26 persistantes).
- Modèle : régression logistique locale (lambda 0.1), seuil 0.777200 réglé sur calibration interne.
- Aucun poids d'organe modifié, aucun appel réseau, aucune fusion.

## Résultat sur le test scellé

| Périmètre | Appels | Appels utiles | Taux utile | Erreur moyenne | Baseline | Réduction | Succès |
|---|---:|---:|---:|---:|---:|---:|---|
| Primaire : 11 organes `texte.generer` | 10/10 | 7 | 70.0% | 0.300 | 0.200 | -0.100 | non |
| Secondaire : 13 organes mesurés | 10/10 | 7 | 70.0% | 0.300 | 0.200 | -0.100 | non |

Critère de succès : taux d'appels utiles ≥ 90 % ET réduction d'erreur moyenne > 0.

Conclusion : échec publié non maquillé — le gate n'atteint pas son critère (primaire 7/10 appels utiles, réduction -0,100).

## Détail par item (primaire)

| Item | Catégorie | Organe choisi | P(utile) | Appel | Verdict | Baseline |
|---|---|---|---:|---|---|---|
| A02 | apprentissage_contexte | `s52/qwen3.5-4b-abliterated` | 0.890 | oui | faux | juste |
| A04 | apprentissage_contexte | `s52/qwen3.5-4b-abliterated` | 0.885 | oui | faux | non_reponse |
| M05 | memoire_contexte | `s50/gemma-4-12b` | 0.959 | oui | juste | juste |
| M08 | memoire_contexte | `s50/gemma-4-12b` | 0.930 | oui | juste | juste |
| Q01 | qi_blague | `s52/qwen3.5-9b-abliterated` | 0.849 | oui | juste | juste |
| Q07 | qi_blague | `s52/qwen3.5-9b-abliterated` | 0.867 | oui | juste | juste |
| S04 | savoir | `s50/qwen3-8b` | 0.927 | oui | juste | juste |
| S06 | savoir | `s50/qwen3-8b` | 0.896 | oui | juste | juste |
| S08 | savoir | `s50/qwen3-8b` | 0.888 | oui | non_reponse | faux |
| S14 | savoir | `s50/qwen3-8b` | 0.929 | oui | juste | juste |

## Limites

- 10 items de test seulement : une précision de 90 % correspond à 9 appels justes sur 10 ; l'intervalle de confiance est large.
- Le gate apprend sur des traces d'organes figés ; il ne prouve pas une généralisation à d'autres questions ou d'autres organes.
- Les 2 organes `code.generer` sont dans l'entraînement (546 traces) mais ne sont pas candidats pour les items texte du périmètre primaire.
- Le gate ne modifie aucun poids et n'écrit aucune réponse : il choisit seulement d'appeler ou de s'abstenir.
