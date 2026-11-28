# COMPTOIR S22 — LA TRANSCRIPTION CLOSE

| | valeur |
|---|---|
| professeur : poids | **0** (oracle, table de successeurs) |
| décisions à reproduire | **16 357** |
| décisions reproduites | **16 357 / 16 357 (100 %)** |
| logits exacts (erreur max) | **16 357** (0.0) |
| circuits copiés / vus | **4 972 / 4 972** (3.29 décision par circuit) |
| arêtes ajoutées par la banque de circuits | **0** |
| nœuds-relais (circuits par relais, max) | **56** (137) |
| connexions placées | **876 / 876** (S21) |
| règle calculatoire | **1** (somme), 0 paramètre plastique |
| arithmétique jamais vue (B/A) | tête **0.0 %** → hybride **100.0 %** |
| faits tenus — tête seule | A 66.8 % / B 60.5 % / C 69.7 % |
| faits tenus — hybride | A **77.5 %** / B **70.2 %** / C **79.2 %** |
| rétention à 900 pas (cerveau plastique) | **73.2 %** |
| rejeu varié (gabarit) contre rejeu identique (copie), 900 pas | **copie** : -2.16 pt d'IC95 [-3.92, -0.41], 16 paires, signe p = 0.004 |
| poids du transcrit | **468 952** paramètres (2 795,6 faits/Mpoids) |
| capture d'écran | `data/lab/s22/capture-chat.png` |

**Chaque chiffre porte sa tache (loi 7).**

| bloc | tache |
|---|---|
| `lecture` | transcription (parametres lus) |
| `decisions` | continuation (argmax et logits) |
| `faits` | faits tenus (sonde A/B/C, tete et hybride) |
| `moteur` | arithmetique de regle (jamais vue / hybride) |
| `retention` | retention du pose sous vie (900 pas) |
| `rejeu_varie` | retention du pose sous vie (rejeu varie contre identique) |

> la consolidation ne suffit pas : 73.2 % retenu (protection de 600 pas, relachement jusqu'a 900)
