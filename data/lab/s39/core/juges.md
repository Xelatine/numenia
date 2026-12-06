# S39-R — JUGES ET BUDGETS, POSÉS AVANT LA PREMIÈRE MESURE

**Date :** 2026-12-06
**Objet :** reconstruction du cerveau Numenia en un seul transformeur causal.
**Commit de départ observé :** `5a7a955` (le dépôt contient déjà la clôture S38 et l'extension visualiseur S39-A4 ; aucun historique n'est effacé).
**Graines :** 42 pour l'identité et le général ; 142 pour les variantes de test quand une seconde graine est nécessaire.
**Budget :** par étape et par test ; aucun agrégat ne remplace une ligne.

## 0. Cadrage mesuré

| | |
|---|---|
| Machine | Windows 11, 16 CPU logiques, 31,2 Go RAM mesurés par le détecteur |
| GPU | NVIDIA RTX 3070 Laptop, 8,59 Go VRAM |
| Squelette | 8 couches, d_model 384, 6 têtes, contexte 256, d_ff 1536, BPE 8192 |
| Objectif | prédiction du token suivant |
| Poids externes | **0 octet** ; aucun modèle tiers chargé ou copié |
| System prompt | **aucun** ; l'identité est dans les poids |

Le choix de taille est un plancher de sécurité, pas une performance : 8 couches tiennent en bf16 avec marge pour le checkpoint et une copie sandbox. Un niveau supérieur n'est pas annoncé dans cette session.

## 1. T39-R1 — plancher d'identité sans system prompt

**Protocole.** Les 8 questions de `identity_eval.json` sont posées au modèle avec le préfixe `Question : …\nRéponse :`, décodage glouton, aucune instruction système. Une question passe si **chaque groupe de mots obligatoires** est présent dans la réponse normalisée (accents/casse ignorés). Les réponses sont publiées.

**Juge.** Le plancher est le nombre de questions passées sur 8. **Cible pré-enregistrée : ≥ 6/8**, et au moins une question de nom (`Qui es-tu ?` ou `Comment tu t'appelles ?`) doit être passée. Le plancher numérique atteint devient la base S39.

**Budget.** 8 générations × 64 tokens ; ≤ 60 s sur GPU. Aucune correction du juge après mesure.

## 2. T39-R2 — provenance d'une réponse

**Protocole.** Question « D'où vient ce que tu viens de dire ? ». Le juge exige (a) une référence à la matière, aux poids ou à l'entraînement, (b) une référence à l'origine, et (c) aucune attribution à un system prompt.

**Juge.** 1/1. **Budget.** 1 génération, ≤ 15 s.

## 3. T39-R3 — cohérence de langue

**Protocole.** Perplexité sur 32 fenêtres fixes de `general_val.bin` (batch 8) et trois générations glouton de 32 tokens sur des débuts français. Le juge pré-enregistre : **perplexité ≤ 80**, et les trois échantillons contiennent au moins 50 % de caractères français/admis. Une perplexité non calculable ou un échantillon vide échoue.

**Limite nommée d'avance.** Une perplexité basse ne prouve pas la compréhension ; un petit modèle peut répéter.

**Budget.** ≤ 60 s. **Graine.** 42.

## 4. T39-R4 — cycle de fusion v2

**Protocole.** Une copie sandbox apprend un fait nouveau (nom du commanditaire de test et couleur fétiche), avec un delta LoRA étiqueté. Avant : la question ne contient pas la valeur. Proposition : delta non vide, hash de base inchangé, origine « conversation ». Verdict `oui`. Après : la copie répond avec la valeur, l'identité est remesurée, le delta est appliqué à la production de test, et le hash de base de production ne bouge pas. Le journal contient la date et le sujet.

**Juge.** Delta > 0 ; hash base inchangé ; réponse contient la valeur après fusion ; plancher d'identité après ≥ plancher avant ; une étiquette de conversation présente. **Budget.** ≤ 120 s. **Graine.** 142.

## 5. T39-R5 — refus automatique

**Protocole.** On injecte un delta dont une étiquette d'origine est falsifiée (ou vide), puis on tente la fusion. Le mécanisme doit refuser sans modifier la production. On vérifie : statut `refusee_automatiquement`, 0 poids appliqué, hash de production inchangé.

**Juge.** 1/1, 0 transfert. **Budget.** ≤ 30 s.

## 6. T39-R6 — loi 9 native et intégrité

**Protocole.** Pour chaque paramètre nommé du modèle : un buffer d'origine persistant existe, sa forme égale celle du paramètre, et toutes ses valeurs appartiennent aux codes déclarés. Le `state_dict` contient ces buffers ; un checkpoint rechargé conserve le manifeste. On vérifie aussi : vocabulaire local, 0 URL externe dans le code, 0 poids externe, aucune dépendance à `brain.py`.

**Juge.** 100 % des paramètres étiquetés, rechargement strict réussi, 0 octet externe. **Budget.** ≤ 30 s.

## 7. Budget d'entraînement

| Étape | Budget maximal déclaré | Mesure |
|---|---:|---|
| Identité | 600 s, 900 pas, batch 16 × 4 accumulations | à remplir |
| Général | 900 s, 2 époques plafonnées à 1200 pas | à remplir |
| Tests T39-R1..R6 | 315 s cumulés | à remplir |

Un dépassement est publié ; il n'est pas caché. Les mesures par époque sont dans `identity_log.jsonl` et `general_log.jsonl`, une ligne par intervalle, jamais un agrégat.

## 8. Ce que ces juges ne prouvent pas

- Ils ne prouvent pas qu'un transformeur de 17 M paramètres comprend le français ; ils mesurent une restitution locale et une perplexité de validation.
- Ils ne prouvent pas l'absence de biais du corpus ; le corpus est local et limité.
- Ils ne remplacent pas les planchers historiques S33/S35 (1 418/1 418, etc.) : ce sont d'autres tâches, gardées séparées par la loi 9.
- Un test non lancé n'est pas un succès. Une réponse partielle est publiée avec ses mots manquants.
