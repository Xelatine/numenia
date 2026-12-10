# D1 — tester la vraie voix du commanditaire

Ce guide ne remplace pas la mesure : il permet au commanditaire de la faire en
3 minutes, sans installation.

## Pourquoi ce n'est pas déjà mesuré

Le micro est capté par le navigateur (`getUserMedia`) dans `/salle`, puis envoyé
en PCM base64 à `POST /salle/hear`. Le Python du projet n'a pas de capture
audio directe (`sounddevice` n'est pas installé), et l'agent ne peut pas parler
dans le micro du commanditaire. Un test Piper → Vosk en boucle ne mesure pas la
voix humaine : il ne compte pas.

## Test

1. Ouvre `http://127.0.0.1:8768/salle` dans le navigateur.
2. Autorise le micro quand le navigateur le demande.
3. Dis trois fois, à voix normale, à 30–50 cm du micro :
   - « Qui es-tu ? »
   - « Où sommes-nous ? »
   - « Montre-moi le monde ouvert. »
4. La page journalise pour chaque prise : le texte entendu, `STT` en ms, le
   temps total et la réponse. Le serveur écrit les tours dans
   `data/lab/s43/dialogues.jsonl`.
5. Relève les trois lignes et compare le texte entendu au texte dit.

## Taux à publier

- reconnaissance = mots corrects / mots prononcés (moyenne des trois prises) ;
- latence STT médiane et totale médiane ;
- cause d'un échec : micro, niveau, accent, vocabulaire Vosk, bruit.

Tant que ces trois lignes ne sont pas dans le journal, D1 reste **non mesuré**.
Le guide est un mode d'emploi, pas une preuve.
