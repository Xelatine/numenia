# Contrat R2 — pondération par parcimonie syntaxique dans le vote

Session S73 · publié/fiché le `2026-12-27T12:54:13+00:00` · statut : **PUBLIE_ET_FIGE_AVANT_TOUT_ESSAI — NON TESTE EN S73 ; test prevu en S74**

**Question de cause (S74)** : R2 (ponderation par parcimonie syntaxique dans le vote : simples 1.0, composites ET/XOU 0.5) est-il une cause de baisse du compteur d'apprentissage, sans toucher a l'elimination par les exemples (composante dominante S71 intouchable) et sans defaut d'archivage possible (A1 d'office) ?

## Mécanisme (contrat figé avant le premier essai)

- **Nom** : R2 — ponderation par parcimonie syntaxique dans le vote
- **Référence sans R2 (ablation)** : mécanisme S70/S72 scellé, priors morts (poids neutres 1.0), vote majoritaire brut des survivants (chaque hypothèse pèse 1.0), égalité -> OUI
- **R2 ON** : même boucle, même élimination (filtre par les exemples inchangé) ; au vote, les 6 prédicats simples pèsent 1.0 et les 30 composites ET/XOU pèsent 0.5 ; vote majoritaire pondéré des survivants par sonde, égalité -> OUI ; poids fixés avant test, jamais appris
- **Contrainte de conception** : R2 ne filtre aucune hypothèse : les survivants sont identiques avec et sans R2 à chaque pas (vérifié par trace) ; l'élimination par les exemples n'est pas touchée

## Ce qui est retiré et ce qui est mesuré

- **Quid est retiré** : la pondération par parcimonie syntaxique est retirée : tous les survivants pèsent 1.0 (vote majoritaire brut) ; l'élimination par les exemples reste identique dans les deux branches
- **Delta** : compteur_sans_R2 - compteur_avec_R2 (>0 : retirer R2 dégrade le compteur, R2 aide)
- **Appariement** : mêmes tests appariés, mêmes exemples, mêmes sondes, même plafond 60, élimination identique ; seul le poids du vote change

## Rejouabilité garantie par la règle A1 (d'office)

- Règle : règle d'archivage A1 S73 — archive avant mesure, test NUL à la création si archive incomplète · sha256 `bbdb624bfd98ca955f3ff5605c7f7624e46d4dc81b3c196dc5c6aa92a2e05841`
- Archive : chaque test d'ablation R2 archive AVANT que le compteur soit consulté ses 2 branches COMPLÈTES (R2 ON et R2 OFF : tous les exemples, toutes les graines, toutes les sorties, traces de décision, empreinte du flux)
- Contrôle : contre-test A1 : suppression volontaire d'un exemple dans un banc d'essai -> le test se déclare NUL À LA CRÉATION lui-même, aucun delta
- Scellement : archive scellée TPM avec le résultat (clé matérielle NumeniaS69_Sceau, lecture seule des sceaux antérieurs)

## Seuils publiés (avant toute mesure)

- `delta_officiel_moyen_min` = `1.0`
- `n_deltas_positifs_min` = `2`
- `n_mesures_officielles_max` = `3`
- `delta` = `sans R2 - avec R2 (>0 : retirer R2 degrade)`
- `regles_et_sondes_officielles` = `jamais vues S67-S72`
- `plafond_exemples` = `60`
- `n_sondes` = `10`
- `critere_maitrise` = `10/10 sondes tenues a l'ecart, annonce avant`
- `baseline` = `5`
- `seuil_tendance` = `moyenne officielle < 5 et derniere < 5 et derniere <= premiere`
- `n_diagnostic` = `300`
- `graine_diagnostic` = `73`
- `generateur_diagnostic` = `s70_pont.generer_test_s70 (diagnostic non officiel)`
- `sha256_echantillon_diagnostic` = `8070c8b2091606a3cd21d76b22fc8768f5a2f8791a6dfb9dce923366fb5f4c19`
- `n_permutations` = `10000`
- `graine_permutations` = `20261228`
- `alpha` = `0.05`
- `delta_diagnostic_moyen_min` = `0.5`
- `coherence_de_signe` = `signe du delta officiel moyen = signe du delta diagnostique moyen`
- `rejouabilite` = `regle A1 d'office : archive complete des 2 branches avant compteur ; incomplete = NUL a la creation ; scellee TPM`

**Décision si échec** : `R2_DECLARE_MORT (stagnation re-publiee en tete, aucune 4e mesure, aucune relance)` · **si succès** : `R2_CAUSE_PROUVEE_BAISSE_PUBLIEE`
