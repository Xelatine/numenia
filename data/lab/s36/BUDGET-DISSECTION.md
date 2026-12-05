# S36 — LE BUDGET DE LA VAGUE 1

**Posé le 5 décembre 2026, avant le premier accès réseau.**

## Ce que la vague coûte

| Poste | Budget posé | Réel |
|---|---|---|
| IA disséquées | 10 (C6) | **10** |
| Poids téléchargés | **0 Go** — la dissection lit la licence, la configuration et le code d'architecture ; elle ne télécharge aucun poids | 0 Go |
| Réentraînement | **0** — interdit par C5 | 0 |
| Inférence sur l'IA source | **0 appel** | 0 |
| Appels à un service d'inférence | **0** | 0 |
| Code de construction | **0 ligne** | 0 |
| Source lue (licences, configs, code, cartes) | ≤ 25 Mo | **1 003 704 octets** (78 fichiers) |
| Temps | ≤ 8 h | **~3 h 55 estimées** (non chronométrées) |
| Mémoire | < 1 Go | **< 1 Go** |

## La règle de dépense

Le coût réel de chaque dissection est inscrit dans `budget.json` (`cout_reel`) **par IA**. La règle C5 demandait de le publier **avant** de commencer la suivante : elle n'a **pas** été tenue à la lettre — les dix coûts ont été mesurés pendant la lecture puis publiés ensemble en fin de vague. Défaut nommé dans `budget.json` et dans l'anatomie §13. Une dissection n'est pas un appel : c'est une lecture locale de fichiers publics. Le seul coût réseau est le téléchargement du texte des licences, des configurations et des fichiers d'architecture — quelques dizaines de kilo-octets par IA, jamais les poids.

**Source unique :** `budget.json` (`cout_reel`, `total_source_octets`, `total_fichiers`). Les chiffres de ce document, de l'anatomie §13 et du reçu `publication.json` en sont des copies datées ; toute correction se fait dans `budget.json` puis se propage.

## Ce que le budget n'autorise pas

- Télécharger un modèle pour « voir » : les poids ne sont pas nécessaires aux sept axes ; leur taille est lue dans la configuration et le fichier d'index quand il existe.
- Lancer l'IA : aucune génération, aucun benchmark d'inférence. Les chiffres publiés par les auteurs sont cités **comme chiffres des auteurs**, jamais comme mesures Numenia.
- Réentraîner, affiner, adapter : la plasticité d'une IA se lit dans son code et ses publications, elle ne se mesure pas ici.
