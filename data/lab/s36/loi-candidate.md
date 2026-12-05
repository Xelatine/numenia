# S36 — LA LOI CANDIDATE

> « **on ne copie pas le meilleur — on le repère, on le comprend, on le retranscrit à notre échelle** »

**Statut : candidate, pas adoptée.** Elle est publiée avec ses preuves, comme les lois candidates de S30, S31, S33, S33-FIX, S34 et S35 : la session ne se donne pas une loi, elle la propose au commanditaire.

## Pourquoi cette loi

La vague 1 a disséqué dix IA. Toutes sont utilisables, mais **aucune n'est copiable telle quelle** :

- **GPT-2** est sous Modified MIT, mais 124 M et 1 024 jetons de contexte ; c'est une référence de lisibilité, pas un cerveau.
- **Llama 3.2 1B** est sous Llama 3.2 Community License : usage commercial, mais conditions de nom, de notice, de 700 M d'utilisateurs actifs. Ce n'est pas une licence OSI.
- **Mixtral 8x7B** est Apache-2.0, mais 46,57 Md de paramètres : hors budget local.
- **Mamba-130M** et **RWKV-4 169M** sont Apache-2.0, mais leur état est opaque : pas d'attribution token par token.
- **SmolLM2-135M** est Apache-2.0 et ouvert, mais 135 M et principalement anglais.
- **Whisper small** est MIT (code) / Apache-2.0 (poids), mais audio.
- **ViT-B/16** est Apache-2.0, mais vision, sans génération.
- **Transformer-XL** est Apache-2.0, mais 2018, tokenisation au mot.
- **Lucie-7B** est Apache-2.0 pour les poids, **GPL-3.0** pour le code d'entraînement : copier le code contaminerait Numenia.

Le meilleur mécanisme de la vague n'est donc **jamais** un bloc à copier. Il est un objet à comprendre : on le repère dans le code, on le lit jusqu'à pouvoir le décrire, puis on le retranscrit avec les contraintes de Numenia — les origines (loi 9), la mémoire interne (B6), les planchers (B8), le budget (B5). C'est la différence entre une greffe et une anatomie.

## Ce que la loi interdit

- Copier un bloc de code GPL-3.0 (Lucie-Training) dans Numenia.
- Recopier un modèle ou des poids sans les notices et conditions de sa licence.
- Adopter un mécanisme parce qu'il gagne ailleurs, sans test sur le jamais-vu Numenia.
- Confondre « poids ouverts » et « code ouvert » : Lucie est Apache-2.0 pour les poids, GPL-3.0 pour le code ; Whisper est MIT pour le code, Apache-2.0 pour les poids.
- Oublier que le meilleur d'une vague est le meilleur **pour sa tâche**, pas pour Numenia.
- Copier un mécanisme sans nommer ce qu'on laisse de côté (contexte, langue, taille, licence).

## Ce que la loi n'est pas

Une garantie que la retranscription réussira. Un mécanisme compris peut échouer à l'échelle Numenia ; c'est le test qui le dira. La loi ne remplace ni le juge, ni les planchers, ni la signature.

Elle n'est pas non plus une interdiction de lire le code des autres : la dissection est justement la lecture. Elle interdit la **copie**, pas la compréhension.

## Où elle s'applique

- **Les mécanismes candidats de S36** : RoPE, GQA, SwiGLU, RMSNorm, MoE top-2, SSM sélectif, WKV, mémoire de segment, cross-attention, patchs, softmax adaptatif, distillation, alignement.
- **Les vagues suivantes** : chaque nouvelle IA est disséquée, jamais recopiée.
- **La construction après signature** : chaque greffe dans `brain.py` est une retranscription, avec ses origines et ses planchers, pas un copier-coller.
- **Les licences** : Apache-2.0 et MIT demandent une notice ; GPL-3.0 impose le copyleft ; Llama impose ses conditions. La loi est la réponse pratique à ces trois régimes.

## La phrase

> « on ne copie pas le meilleur — on le repère, on le comprend, on le retranscrit à notre échelle »
