# Fiche juridique — GR00T (N1.6 et N1.7)

## Deux versions, deux régimes

| Version | Dépôt | Révision | Licence des poids | Production commerciale |
|---|---|---|---|---|
| GR00T N1.6 (poids téléchargé en S50) | `nvidia/GR00T-N1.6-3B` | `d0814e7ecb19202e7c8468b46098b0b7ef3a6d61` | NVIDIA OneWay Noncommercial License (22 mars 2022) | **INTERDITE** |
| GR00T N1.7 (catalogue S49 #43) | `nvidia/GR00T-N1.7-3B` | `373d34e2723d928870157d07dc216a19a624b5bb` | NVIDIA Open Model License | **AUTORISÉE sous conditions** |

Le code du dépôt `NVIDIA/Isaac-GR00T` est Apache-2.0, mais la licence des poids gouverne l'usage du modèle.

## GR00T N1.6 — réservé recherche

### Ce qui est permis en recherche
- Utiliser, reproduire et modifier les poids pour la recherche et l'évaluation.
- Publier des résultats de recherche avec attribution.

### Ce qui est interdit en production
- Toute utilisation non commerciale au sens strict : « non-commercially » = recherche ou évaluation seulement.
- Vente, service payant, produit commercial, avantage commercial.
- Redistribution ou dérivé commercial sans licence NVIDIA séparée.

## GR00T N1.7 — commercial OK sous conditions

### Ce qui est permis
- Utiliser, modifier, créer des dérivés, vendre et distribuer les poids, y compris en production commerciale.
- NVIDIA ne revendique pas la propriété des sorties générées.

### Conditions à respecter
- Joindre la notice « Licensed by NVIDIA Corporation under the NVIDIA Open Model License » à toute redistribution.
- Mentionner « Built on NVIDIA Cosmos » pour tout produit utilisant le backbone Cosmos-Reason2-2B.
- Ne pas contourner ou affaiblir les garde-fous du modèle sans remplacement équivalent.
- Les droits s'éteignent en cas de procès en contrefaçon contre NVIDIA ou de violation des conditions.

## Verdict

**GR00T N1.6 (le poids S50) : RÉSERVÉ RECHERCHE.** **GR00T N1.7 : commercial OK sous conditions** (NVIDIA Open Model License, confirmation GitHub issue #803 du 10 nov. 2026).
**Remplaçants open permissifs : X-VLA** (`2toINF/X-VLA-Pt`, Apache-2.0, disponible et vérifié en S56) et **SmolVLA** (`lerobot/smolvla_base`, Apache-2.0).
