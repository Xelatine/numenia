# S54 - Verdicts : un seul systeme, 96 declarations, 26 organes actifs

Date : 2026-12-15.

## Verdict

**Fait** : un registre unique declare les 96 dossiers S50-S52 ; un orchestrateur unique les route
par capacite ; **26 organes du catalogue sont reellement appeles** dans des workers isoles et
mesures ; **24 organes**, **26 enseignants** et **20 reserves** restent declares non appeles.

**Non fait, volontairement** : aucune fusion de poids. L'acte fondateur S48 (section 5.4) l'interdit et les
architectures sont heterogenes (dense, MoE, hybride SSM, VLM, diffusion, audio).

## Chiffres mesures

- Declarations : **96** (S50 50, S51 36, S52 10). Manifestes valides : **96/96**.
- Organes actifs : **26** sur 50 organes catalogues ; poids actifs cumules : **82.75 Go**.
- Organes non executes : **24**. Enseignants : **26**. Reserves : **20**.
- Echec de chargement mesure : `s52/qwen2.5-7b-abliterated` (GGUF type 31 Q4_0_4_4 supprime de llama.cpp 0.3.37) ; classe non execute.
- Sensibilite a l'entree : **26/26**. Ablation de service : **26/26** refus types.
- Coeur S40 inchange : **True** (9bf75c7732d5de0e...).
- Duree des preuves : **509.5 s**. Aucune installation, aucun telechargement.

## Ce qui est prouve

1. 26 organes distincts ont ete charges et ont rendu une sortie : clap-htsat, dav2-small, dinov2-base, dinov2-small, gemma-4-12b, granite-guardian-3.2-5b, ornith-9b-uncensored, parakeet-tdt-0.6b-v3, qwen2.5-coder-7b, qwen3-4b, qwen3-8b, qwen3-embedding-0.6b, rf-detr-base, rf-detr-large, sam2.1-large, sam2.1-small, seed-coder-8b, siglip2-so400m, gemma-4-e4b-heretic, llama-3.1-8b-abliterated, phi-4-mini, silero-vad, gemma-4-12b-heretic, qwen3.5-4b-abliterated, qwen3.5-9b-abliterated, qwen3.8-9b-heretic.
2. Chaque appel a tourne dans un sous-processus separe, hors ligne, sans ecrire de fichier.
3. Le retrait d'un organe de la table de routage rend un refus type `organe_desactive` (appel direct) ;
   le routage de sa capacite passe a l'organe suivant, ou refuse si c'est le seul candidat.
4. Le coeur S40 n'a pas bouge : meme SHA256 avant et apres la campagne.
5. Toute entree non active (enseignant, reserve, organe non execute) est refusee par code.

## Ce qui n'est pas prouve

- La qualite des sorties : questions simples, scenes synthetiques et un echantillon vocal archive.
- La qualite du filtre Granite Guardian : sorties atypiques mesurees (`4- Yes` / `4`).
- L'ablation fonctionnelle de chaque organe : seule l'ablation de service et la sensibilite a l'entree
  sont mesurees.
- L'utilisation des 26 enseignants, des 20 reserves et des 24 organes bloques.
- La stabilite sur des entrees reelles, longues, adverses ou non-censees.
- La possibilite de faire tenir les 96 IA en memoire simultanement : ce n'est ni fait ni vise.

## Rappel de la reponse a la demande

Les IA ne sont pas fusionnees en un seul modele : elles sont dans un seul systeme, avec un registre
unique et un orchestrateur unique. 26 organes sont actifs et appeles pour de vrai ; le reste est
classe, avec un plan (`plan.md`) pour continuer sans mentir sur les blocages.
