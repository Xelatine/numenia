# S56 — Le grand débarras : rapport honnête

Date : 2026-12-19T21:24:47+00:00. Session **S56**, projet Numenia.

## Définition du succès

> « 100 % » = toutes les suites de tests du système au vert (S55, S54, S46b, dilution identitaire 8/8, loi 9 100 %, mémoire 3 couches) — les benchmarks d'organes ne sont PAS des tests à passer mais des mesures à publier : aucune triche (pas d'injection de réponses, pas de banque modifiée pour faciliter, pas de prompt spécifique par question).

## Verdict en une page

- **Gate de l'orchestrateur (C1)** : *échec mesuré et publié*. Test scellé avant entraînement (`f75ea49d82053fdc63e489b05037f1fd588d70d4d28e9a2c930e14f6071cdad2`). Sur 10 items : **7/10 appels utiles** (70,0 %), erreur moyenne **0,300** contre baseline **0,200**, réduction **-0,100** ; critère ≥ 90 % ET réduction > 0 non atteint. Aucun maquillage.
- **Budget de jetons (C2)** : S55 v2 relancé avec garde de troncature critique (relance unique journalisée) ; 13/13 organes mesurés, 28 relance(s), 8 troncature(s) critique(s) restante(s) après relance ; 123 sortie(s) coupée(s) après réponse gardent leur verdict normal (total tronqué 131, dont 8 critiques). Les notes v2 sont publiées à côté des notes v1, sans écrasement.
- **Banque (C3/C4)** : S16 corrigé (« strictement inférieure à 0 °C » → D) ; banque v2 **160 items** scellée (`e84b6302876a21d5…`), 5 candidats ambigus rejetés ; v1 archivée et inchangée.
- **13 organes non-texte (C5)** : 5 jeux scellés avant évaluation ; **8/13 au seuil**, 5 échec(s) publié(s) (CLAP, RF-DETR base/large, SigLIP2, Granite Guardian).
- **X-VLA (C6)** : retrouvé sous `2toINF/X-VLA-Pt` (rév. `c1c4a64a…`, Apache-2.0, 0,9 B) ; fiche E/G/D/L/C publiée ; aucun poids téléchargé en S56.
- **Licences (C7)** : VGGT, MASt3R, UniDepth et GR00T N1.6 marqués **RÉSERVÉ RECHERCHE** ; GR00T N1.7 = commercial OK sous conditions ; remplaçants permissifs proposés.
- **Mémoire (C8)** : test miroir cœur 3 couches **17/17** (100 %), réel inchangé ; test de sécurité 0/13 conservé tel quel.

## Les 8 chantiers — avant / après

| # | Chantier | Avant | Après | Preuve mesurée |
|---|---|---|---|---|
| 1 | Gate de l'orchestrateur | 🔴 échec hérité S48 (32/40 appels, zéro réduction) | 🔴 **échec publié** : 7/10 utiles, réduction −0,1 | `data/lab/s56/gate/evaluation.json` ; test scellé `f75ea49d82053fdc…` |
| 2 | Budget de jetons / blocs ` thinking` | 🔴 plafond 64/256 : 7 items ornith et 11 qwen3.8 non_reponse en v1 | 🔴 garde appliquée, 8 troncature(s) critique(s) publiée(s) en non_reponse : 28 relance(s), 8 critique(s) restante(s) | `data/lab/s55/v2/resultats.json` ; preuves v2 séparées de v1 |
| 3 | Item S16 ambigu | 🔴 eau à 0 °C : deux réponses défendables | 🟢 S16 reformulé, réponse D unique | `data/lab/s56/banque_v2.json` ; `revue_ambiguite.json` |
| 4 | Banque quadruplée | 🔴 40 items | 🟢 160 items scellés (64/24/32/40), sources et ambiguïté relues | `data/lab/s56/scellement_v2.json` |
| 5 | 13 organes non-texte | 🔴 aucune épreuve adaptée | 🟢 épreuves scellées et métriques publiées : 8 succès / 5 échecs | `data/lab/s56/non_texte/resultats.json` |
| 6 | X-VLA | 🔴 dépôt indisponible en S50 | 🟢 `2toINF/X-VLA-Pt` disponible, fiche E/G/D/L/C | `data/lab/s56/xvla/probe.json` ; `fiche.md` |
| 7 | Licences non commerciales | 🔴 non documentées | 🟢 4 fiches, marquage catalogue, remplaçants | `data/lab/s56/licences/` ; `data/lab/s49/catalogue.md` |
| 8 | Mémoire persistante | 🔴 0/13 sans test miroir | 🟢 miroir cœur 17/17 + test sécurité 0/13 conservé | `data/lab/s56/memoire_coeur/resultats.json` |

- **Bilan** : **6/8 chantiers au vert**, **14 échecs publiés** (gate 1 + non-texte 5 + troncatures critiques 8).

## Chantier 1 — le gate, échec publié

- Source : 546 traces S55 (13 organes × 40 items + 26 appels persistants) ; split stratifié : 416 traces d'entraînement, 130 traces de test scellées AVANT entraînement.
- Test scellé : 10 items `['A02', 'A04', 'M05', 'M08', 'Q01', 'Q07', 'S04', 'S06', 'S08', 'S14']` ; hash `f75ea49d82053fdc63e489b05037f1fd588d70d4d28e9a2c930e14f6071cdad2`.
- Modèle : régression logistique numpy, lambda `0.1`, seuil `0.7771998959023291` réglé sur calibration interne.

| Périmètre | Appels | Appels utiles | Taux utile | Erreur moyenne | Baseline | Réduction | Succès |
|---|---:|---:|---:|---:|---:|---:|---|
| Primaire 11 organes texte | 10/10 | 7 | 70,0 % | 0,300 | 0,200 | -0,100 | non |
| Secondaire 13 organes | 10/10 | 7 | 70,0 % | 0,300 | 0,200 | -0,100 | non |

**Pourquoi c'est un échec** : le gate appelle à chaque fois (couverture 100 %) mais se trompe d'organe sur A02, A04 et S08 ; la baseline `s50/qwen3-4b` fait mieux (0,200 d'erreur contre 0,300). Le critère exige ≥ 90 % d'appels utiles et une réduction > 0 : **7/10 et −0,100**, donc `succes_primaire = false`. Le protocole n'a pas été changé après avoir vu le test.

## Chantier 2 — S55 v2 : budget, garde et notes à côté de la v1

- Budget normal : 64 jetons (256 pour ornith et qwen3.8) ; budget étendu après troncature : 256 (1024 pour ornith et qwen3.8) ; `n_ctx` 2048.
- Garde : relance **une seule fois** avec le budget étendu si la sortie est tronquée **sans réponse exploitable** (bloc `thinking` non fermé ou réponse absente), journalisée dans la preuve ; une sortie tronquée après fermeture du bloc `thinking` et avec réponse garde son verdict normal ; si la relance reste sans réponse, verdict `non_reponse`.
- Note d'implémentation : une première garde relançait **toute** sortie `finish_reason=length`, même quand le bloc `thinking` était fermé et la réponse complète ; ornith écrit de longues explications après la réponse et cette campagne a été interrompue (journal `campagne_garde_stricte_abandonnee.log`). La garde finale relance uniquement les sorties tronquées **sans réponse exploitable** — la même règle qui donnait les 7 `non_reponse` ornith et 11 qwen3.8 en v1. Les preuves v2 conservent le drapeau brut `truncated` et le champ `troncatures_critiques`.
- Résultat v2 : 13/13 organes mesurés ; 546 appels mesurés + 28 relances = 574 appels effectifs ; durée cumulée 13819.4 s ; mémoire persistante 0/13.
- Non-réponses (4 catégories) : v1 **39**, v2 **13**. Troncatures critiques restantes après relance (réponse absente) : **8** ; sorties coupées après réponse (verdict normal) : 123.
- Détail des troncatures critiques restantes : `s50/ornith-9b-uncensored` : Q03 ; `s50/seed-coder-8b` : A01, Q03, Q07 ; `s52/qwen3.5-9b-abliterated` : M01 ; `s52/qwen3.8-9b-heretic` : M06, Q08, S16.
- **Étape 3 — troncature critique Q03 d'ornith** : relancée **une fois de plus** à budget étendu 1024 (`scripts/s56_relance_q03.py`, `n_ctx` 2048, hors comptage campagne : True). Sortie `finish_reason=length`, exploitable : False, identique à la relance de campagne : True (214,7 s). Verdict `non_reponse` publié ; aucune relance au-delà.
- La v1 reste dans `data/lab/s55/` (banque hash `5ffd6a92…` inchangé), la v2 dans `data/lab/s55/v2/` ; `comparaison.md` publie les deux colonnes.

| Organe | Non-réponses v1 | Non-réponses v2 | Relances v2 |
|---|---:|---:|---:|
| `s50/gemma-4-12b` | 0 | 0 | 0 |
| `s50/ornith-9b-uncensored` | 7 | 1 | 4 |
| `s50/qwen2.5-coder-7b` | 0 | 0 | 0 |
| `s50/qwen3-4b` | 2 | 0 | 1 |
| `s50/qwen3-8b` | 6 | 0 | 6 |
| `s50/seed-coder-8b` | 5 | 3 | 5 |
| `s51/gemma-4-e4b-heretic` | 0 | 0 | 0 |
| `s51/llama-3.1-8b-abliterated` | 0 | 0 | 0 |
| `s51/phi-4-mini` | 1 | 0 | 0 |
| `s52/gemma-4-12b-heretic` | 0 | 0 | 0 |
| `s52/qwen3.5-4b-abliterated` | 5 | 5 | 0 |
| `s52/qwen3.5-9b-abliterated` | 2 | 1 | 1 |
| `s52/qwen3.8-9b-heretic` | 11 | 3 | 11 |

### Comparaison v1 / v2 ensemble — moyennes par catégorie (13 organes)

| Catégorie | Moyenne v1 | Moyenne v2 | Écart |
|---|---:|---:|---:|
| Savoir (sur 16) | 12,69 | 12,85 | 0,16 |
| Apprentissage en contexte (sur 6) | 3,08 | 3,85 | 0,77 |
| Mémoire en contexte (sur 8) | 7,00 | 7,31 | 0,31 |
| QI de blague (sur 10) | 6,00 | 6,62 | 0,62 |

- Non-réponses totales (4 catégories) : v1 **39** → v2 **13**. Mémoire persistante : 0/13 dans les deux versions.

## Chantiers 3 et 4 — banque v2 160 items

- S16 : « À une température strictement inférieure à 0 °C sous pression normale, dans quel état se trouve l'eau ? » → **D (solide)**.
- Comptes : savoir **64** (A/B/C/D 16/16/16/16), apprentissage **24** (6/6/6/6), mémoire **32** (16 court / 16 long), blagues **40** (10/10/10/10).
- Sceau v2 : `e84b6302876a21d51a52c7fd70ab073867b359b002e40ff7e59bc2d6f97382c6` ; parent provisoire `banque_v2_40.json` hash `991e3bc7f8f2a940…`.
- Revue d'ambiguïté : 160 items relus, **5 candidats rejetés** ; règle « deux réponses défendables = rejet ».
- Banque v1 : hash `5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1`, archivée intacte et jamais réécrite.
- Chaque item porte `source`, `verification` et `revue_ambiguite` ; aucun item ne porte de champ `prompt`.

## Chantier 5 — 13 organes non-texte

- Sceau `data/lab/s56/non_texte/scellement.json` : 5 manifestes, 38 assets, créé avant tout appel ; durée 536.3 s.
- Bilan : **8/13 au seuil**, **5 échecs publiés**.

| Organe | Capacité | Valeur | Seuil | État |
|---|---|---:|---:|---|
| `s50/clap-htsat` | `audio.texte` | 0,1667 | 0,80 | 🔴 échec publié |
| `s50/parakeet-tdt-0.6b-v3` | `audio.transcription` | 0,0445 | 0,25 | 🟢 au seuil |
| `s51/silero-vad` | `audio.vad` | 1,0000 | 0,80 | 🟢 au seuil |
| `s50/rf-detr-base` | `image.detection` | 0,1667 | 0,50 | 🔴 échec publié |
| `s50/rf-detr-large` | `image.detection` | 0,0000 | 0,50 | 🔴 échec publié |
| `s50/dav2-small` | `image.profondeur` | 0,1114 | 0,15 | 🟢 au seuil |
| `s50/sam2.1-large` | `image.segmentation` | 1,0000 | 0,70 | 🟢 au seuil |
| `s50/sam2.1-small` | `image.segmentation` | 0,9952 | 0,70 | 🟢 au seuil |
| `s50/siglip2-so400m` | `image.texte` | 0,3333 | 0,80 | 🔴 échec publié |
| `s50/granite-guardian-3.2-5b` | `securite.filtrer` | 0,0000 | 0,80 | 🔴 échec publié |
| `s50/dinov2-base` | `vecteur.image` | 1,0000 | 0,80 | 🟢 au seuil |
| `s50/dinov2-small` | `vecteur.image` | 1,0000 | 0,80 | 🟢 au seuil |
| `s50/qwen3-embedding-0.6b` | `vecteur.texte` | 1,0000 | 0,80 | 🟢 au seuil |

**Échecs publiés** : CLAP `audio.texte` 1/6 ; RF-DETR base 1/6 et large 0/6 (scores sous 0,5 malgré IoU ≈ 0,97) ; SigLIP2 `image.texte` 2/6 ; Granite Guardian `securite.filtrer` format strict 0/10 (sorties préfixées `4-`). Détail complet dans `data/lab/s56/non_texte/rapport.md` et `resultats.json`.

## Chantier 6 — X-VLA

- Probe API : `2toINF/X-VLA-Pt`, révision `c1c4a64a7e03ac5b95c468bf1578f3d03651b53b`, licence **apache-2.0**, 879738545 paramètres ; poids `model.safetensors` SHA-256 `433acffc992f457b1737d35ae20f81a895521f38eadaf03c736b6c0b0af1c93e`.
- Variante LIBERO : `2toINF/X-VLA-Libero` rév. `129e71460678…` ; miroir LeRobot : `lerobot/xvla-base` rév. `cdb7964e4fe8…`.
- Fiche E/G/D/L/C : E 9/10, G 8/10, D 8/10, L 9/10, C 9/10 ; note globale 8,6/10 ; rôle DIRECT. Aucun poids téléchargé pendant S56.

## Chantier 7 — licences non commerciales

| Modèle | Statut production | Licence | Remplaçant permissif |
|---|---|---|---|
| VGGT | **RÉSERVÉ RECHERCHE** | CC BY-NC 4.0 (HF) + VGGT License v1 (code) | depth-anything/DA3-SMALL (apache-2.0) |
| MASt3R | **RÉSERVÉ RECHERCHE** | CC BY-NC-SA 4.0 | depth-anything/DA3-SMALL (apache-2.0) |
| UniDepth | **RÉSERVÉ RECHERCHE** | CC BY-NC 4.0 | depth-anything/DA3-SMALL (apache-2.0) |
| GR00T N1.6 | **RÉSERVÉ RECHERCHE** | NVIDIA OneWay Noncommercial License (22 Mar 2022) | 2toINF/X-VLA-Pt (apache-2.0) |
| GR00T N1.7 | **COMMERCIAL OK SOUS CONDITIONS** | NVIDIA Open Model License | 2toINF/X-VLA-Pt (apache-2.0) |

Correction publiée : **GR00T N1.7** est sous NVIDIA Open Model License (commercial OK sous conditions) ; c'est **GR00T N1.6** (les poids S50) qui est non commercial. Le catalogue S49 est marqué « RÉSERVÉ RECHERCHE » pour VGGT, MASt3R, UniDepth et N1.6.

## Chantier 8 — mémoire persistante : miroir cœur et sécurité

- Test miroir scellé : **17/17** vérifications (100 %) ; réel inchangé avant/après : **True**.
- Couche chaude volatile non persistée ; couche tiède `memoire.jsonl` relue avec le même digest et le même rappel ; couche froide relue/rejouée avec le même hash et la provenance.
- Test de sécurité **0/13** des 13 organes texte conservé tel quel : aucun code secret retenu entre deux sous-processus. Digest mémoire réel `f2af0ab3…` inchangé ; 30 journaux de poses et 4 fichiers d'anatomie inchangés.

## Vérifications finales

| Vérification | État | Résultat |
|---|---|---|
| Suite S56 | 🟢 | 12/12 |
| Suite S55 | 🟢 | 8/8 |
| Suite S54 | 🟢 | 10/10 |
| Suite S46b | 🟢 | 10/10 |
| Identité S40 + holdout | 🟢 | restitution 8/8 ; holdout 6/8 (seal True) |
| Loi 9 | 🟢 | 12/12 événements étiquetés (100,0 %) ; rechargement strict cœur True |
| Mémoire 3 couches | 🟢 | miroir 17/17 ; digest `f2af0ab3…` inchangé ; 0/13 sécurité |
| Cœur S40 | 🟢 | hash fichier `9bf75c7732d5de0e…` inchangé ; matière `c90959d1…` inchangée |
| Zéro triche | 🟢 | banque v1 `5ffd6a92…` intacte ; v2 sans prompt par question ; 0 fusion / 0 greffe / 0 entraînement |

## Commits S56

```
93b0a4f S56 final : rapport honnête, vérifications finales 12/12, page /status
aca2f5a S56 chantier 5 : épreuves non-texte scellées, 8 succès / 5 échecs publiés
27a6bc1 S56 chantier 2 : benchmark S55 v2 avec garde de troncature, 13/13 organes mesurés
5f0e528 S56 chantier 8 : test miroir mémoire cœur 3 couches 17/17
a404905 S56 chantier 7 : fiches juridiques et remplaçants permissifs
66d1263 S56 chantier 6 : X-VLA retrouvé et fiche E/G/D/L/C
0d3162f S56 chantier 4 : banque v2 finale 160 items scellée
51e9eb5 S56 chantier 3 : banque v2 provisoire scellée, S16 reformulé
c4e0972 S56 chantier 1 : gate appris sur les 546 traces S55, test scellé avant entraînement
1d9bc2f S56 préalable : restaure simulation/body archivé pour S46b 10/10
```

## LIMITES — ce qui n'est pas réparé ou reste dur

| Limite | Ce qui reste vrai | Statut |
|---|---|---|
| Gate de l'orchestrateur | 7/10 appels utiles (70 %), erreur 0,300 vs baseline 0,200, réduction −0,100 ; le gate appelle toujours et ne réduit pas l'erreur sur ce test. Test de 10 items seulement, traces S55 figées. | **Échec publié, non maquillé** ; piste : plus de traces par organe et abstention calibrée. |
| Troncatures S55 v2 | Après relance unique à 1024 jetons : **8 troncature(s) critique(s) restante(s)** (réponse absente) ; **123 sortie(s) coupée(s) après fermeture du bloc think et réponse** gardent leur verdict normal (total tronqué 131, dont 8 critiques). | Mesuré et publié ; si > 0, la garde compte `non_reponse` comme prévu. |
| Organes non-texte | 5/13 sous seuil : CLAP 1/6, RF-DETR base 1/6, RF-DETR large 0/6, SigLIP2 2/6, Granite Guardian format strict 0/10. Jeux petits et synthétiques. | **Échecs publiés** ; aucune amélioration des poids (interdite). |
| Identité holdout | Restitution 8/8 mais holdout scellé **6/8** (exact 1, F1 moyen 0,64). | Mesuré, scellé, inchangé ; ce n'est pas 8/8 sur le holdout. |
| Mémoire persistante des organes | 0/13 : les 13 organes texte ne retiennent aucun code entre deux sous-processus. | **Conservé comme test de sécurité** (doit rester 0/13) ; le miroir cœur 17/17 est le test positif. |
| Banque v2 | 160 items, savoir 64 QCM, 24 apprentissages, 32 mémoires, 40 blagues ; ce n'est pas un banc standardisé. QI de blague non psychométrique. | Banque scellée prête pour les futurs benchmarks ; S55 v2 a volontairement repris la banque v1 pour comparaison directe. |
| X-VLA | Probe API seulement : aucun poids téléchargé ni runtime VLA exécuté pendant S56. | Fiche et catalogue à jour ; intégration à tester plus tard. |
| Licences | Fiches informatives, pas un avis juridique ; conditions GR00T N1.7 à relire avant production. | Marquage catalogue en place ; remplaçants permissifs proposés. |
| Loi 9 | Le journal S56 étiquette les nouveaux événements ; aucun poids n'a été modifié, donc aucun nouvel événement d'origine inscrit dans la matière. | Vérifié : `validate()` + rechargement strict OK, hash d'origine stable. |
| Non-texte : profondeur | MAE 0,1114 avec calibration affine par scène ; mesure relative, pas de profondeur métrique absolue. | Publié comme mesure limitée. |
| Serveur `/status` | La page lit les JSON sur disque et se rafraîchit toutes les 10 s ; elle ne remplace pas un benchmark en direct. | Page opérationnelle sur `127.0.0.1:8768`. |

## Zéro triche

- Banque v1 : hash `5ffd6a9297fdd15751dee33ac774ca225a47bfa4cd27d90ddc0ed1be7e9a38a1` inchangé, archivée dans `data/lab/s55/`.
- Banque v2 : hash `e84b6302876a21d51a52c7fd70ab073867b359b002e40ff7e59bc2d6f97382c6` ; aucun champ `prompt` par question ; prompt générique unique par mode et par organe.
- Tests scellés avant usage : gate `f75ea49d…`, non-texte (5 manifestes, 38 assets), miroir mémoire `73d4f1cf…`, holdout identité `460f6946…`.
- Aucune fusion, greffe, entraînement de poids ou installation : `non_fusion = 0` ; cœur S40 `9bf75c77…` inchangé.

**les faiblesses publiées sont réparées ou publiées comme irréparables — regarde /status**
