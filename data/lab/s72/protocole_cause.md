# Protocole de cause S72 — publié AVANT toute instrumentation et toute mesure (contrat)

Session S72 · figé le `2026-12-26T23:45:05+00:00` · sha256 du protocole JSON figé : `73ab2e878a7e6e50d3d268d3ab5c89ae414d3333a79afb54b525a0c2705c6f75`

**Question de cause** : R1 (deduplication par classe d'equivalence dans le vote) est-il une cause de baisse du compteur d'apprentissage, sans toucher a l'elimination par les exemples (composante dominante intouchable) ?

## Mécanisme testé

- **Nom** : R1 — deduplication des hypotheses equivalentes dans le vote
- **Référence sans R1 (ablation)** : mecanisme S70 scelle, priors morts (poids neutres 1.0), vote majoritaire brut des survivants (chaque hypothese pese 1.0, egalite -> OUI)
- **R1 ON** : meme boucle, meme elimination (filtre par les exemples inchange) ; a chaque point de decision les survivants sont partitionnes en classes d'equivalence par leur profil de prediction sur les 10 sondes (identiques sur les 10 sondes) ; chaque classe pese 1.0 ; majorite des classes, egalite -> OUI
- **Contrainte** : R1 ne filtre aucune hypothese ; les survivants sont identiques avec et sans R1 a chaque pas (verifie par trace)

## Choix de conception (par argument publié, pas par résultat)

- **A — reordonnancement de l'espace d'hypotheses AVANT elimination** → **rejete** : L'elimination par les exemples est un filtre d'ensemble (ordre-invariant) et le vote majoritaire est une somme de poids sur les survivants (ordre-invariant), avec egalite tranchee par une regle fixe (OUI). Reordonner l'espace avant l'elimination ne peut donc changer aucun label : le candidat echoue par construction a la contrainte « influencer le vote ». Rejete sur argument, sans essai.
- **B — budget d'elimination gradue** → **rejete** : Un budget d'elimination modifie la regle d'elimination elle-meme (les survivants ne sont plus ceux du filtre par les exemples) : il touche la composante dominante declaree intouchable (S71 : elimination par les exemples, delta +50.3033). Rejete sur contrainte, sans essai ; reporte comme piste R2 non testee en S72.
- **C — deduplication d'hypotheses equivalentes dans le vote (classe d'equivalence sur les sondes)** → **retenu** : L'elimination reste exactement inchangee (meme filtre, meme ensemble de survivants a chaque pas, verifie par trace). Seule l'agregation du vote change : deux survivants equivalents sur les 10 sondes (meme profil de prediction sur toutes les sondes) comptent pour une seule voix au lieu de compter chacun. Repond a un biais structurel reel du vote majoritaire : les hypotheses composites correlees (ET/XOU partageant un composant) forment des grappes qui pesent plusieurs voix pour un meme profil. Sur des survivants unanimes (phase resserrer), une seule classe existe : le vote est identique — R1 ne peut pas renverser une confirmation unanime.

## Contrat (figé, non modifiable après mesures)

- 1. Ce protocole est fige AVANT toute instrumentation et toute mesure ; son sha256 est reporte dans chaque artefact ulterieur ; toute modification posterieure est un echec publie.
- 2. Instrumentation obligatoire : rejeu des 3 tests complets S70 (150 points de decision) dans le banc d'essai S72 avec priors morts (poids neutres 1.0). Verification de non-perturbation : R1 retiree (reference) redonne exactement les sorties S70 publiees (compteurs [4,9,2], predictions finales, phases).
- 3. Porte d'abandon : si R1 ne change AUCUN des 150 labels de decision (0/150), R1 est DECORATIF, declare mort comme les priors, abandonne SANS aucune mesure officielle ; une seule piste R2 est nommee avec son protocole de cause, non testee.
- 4. Si R1 change au moins 1 label sur 150 : exactement 3 mesures officielles (pas de 4e, pas de relance), regles jamais vues (exclues : baseline S67 + S68 + S69 + S70), sondes renouvelees et disjointes (entre mesures, des exemples et de toutes les sondes S67-S70), critere annonce et ecrit AVANT la premiere mesure : maitrise 10/10 sondes tenues a l'ecart, plafond 60, compteur = exemples necessaires.
- 5. Ablation appariee sur les 3 tests officiels : R1 ON vs R1 OFF (vote majoritaire brut). Delta par test d_i = compteur_sans_R1 - compteur_avec_R1 (>0 : retirer R1 degrade). Les survivants et l'elimination sont identiques : seule la composante R1 change.
- 6. Seuil de degradation publie (ablation officielle) : retirer R1 doit degrader le compteur moyen officiel d'au moins +1.0 exemple ET au moins 2 des 3 deltas d_i doivent etre > 0. En dessous : effet negligeable, aucune baisse.
- 7. Seuil de significativite publie : echantillon diagnostique pre-enregistre de 300 tests synthetiques (generateur S70, graine 72, tirage independant ; PAS une mesure officielle), paires R1 ON / R1 OFF. Test de permutation sign-flip sur la moyenne des deltas apparies (H0 : moyenne = 0 ; H1 : moyenne > 0), 10 000 permutations, graine 20261227 ; seuil p < 0.05. Un p >= 0.05 n'est JAMAIS accepte comme effet (rappel : p = 0.75 n'est pas un effet). Seuil pratique complementaire : delta moyen diagnostique >= +0.5 exemple.
- 8. Regle de baisse publiee : baisse publiee SEULEMENT si (a) tendance officielle descendante : moyenne des 3 mesures avec R1 < baseline 5 ET derniere < 5 ET derniere <= premiere ; ET (b) ablation officielle au-dessus du seuil (6) ; ET (c) significativite diagnostique (7 : p < 0.05 et delta moyen >= +0.5) ; ET (d) coherence de signe : delta moyen officiel > 0 et delta moyen diagnostique > 0.
- 9. Sinon : stagnation re-publiee EN TETE, R1 declare mort comme les priors (meme honneur, meme tombe), aucune 4e mesure ; une seule piste R2 peut etre nommee avec son protocole de cause, mais PAS testee cette session (un mecanisme par session).
- 10. La baseline 5 n'est jamais reecrite ; les mesures S68 [4,18,5], S69 [1,2,5], S70 [4,9,2] restent intactes ; 0 simulation.

## Seuils publiés

- `delta_officiel_moyen_min` = `1.0`
- `n_deltas_positifs_min` = `2`
- `delta_diagnostic_moyen_min` = `0.5`
- `alpha` = `0.05`
- `n_permutations` = `10000`
- `graine_permutations` = `20261227`
- `n_diagnostic` = `300`
- `graine_diagnostic` = `72`
- `n_mesures_officielles_max` = `3`
- `baseline` = `5`
- `plafond` = `60`
- `n_sondes` = `10`

**Décision si échec** : `R1_DECLARE_MORT` · **si succès** : `R1_CAUSE_PROUVEE_BAISSE_PUBLIEE`
