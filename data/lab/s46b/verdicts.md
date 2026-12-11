# S46-B — verdict : les actions pré-configurées sont supprimées, la matière décide

Date : 11 décembre 2026 · périmètre : moteur Rust `mycelia/sandbox-rs` et pont
Python de `/library` (`mycelia/body/generic.py`, `mycelia/body/matter.py`).

## La loi tenue

Chaîne unique de chaque mouvement :

```
matière (poids loi 9) → entrées nommées [type,id,valeur] → valeurs moteur cibles
→ MuJoCo → tracking → rendu
```

Le pont Rust ne compose aucun mouvement. Il charge, transmet, borne aux limites
physiques, mesure et s'arrête sur `estop`. Le langage ne produit qu'un **intent**
(`debout`, `avant`, `gauche`, `droite`, `arriere`, `atteins`) ; il ne produit
jamais un angle.

## 1. Audit : 11 actions pré-configurées supprimées

Inventaire complet dans `data/lab/s46b/audit_actions.json`. Total : **11
familles, ≈367 lignes** retirées du chemin `/library`.

| # | action supprimée | fichier | effet qui était câblé | taille | remplacement |
|---|---|---|---|---|---|
| 1 | `mode trot` | `sandbox-rs/src/main.rs` | 12 angles périodiques : `TROT_A=0.25`, `TROT_B=0.6`, `TROT_FREQ=2.0`, `TROT_YAW_KD=8.0`, phases FL/RR=0, FR/RL=π, rampe 1 s | ≈95 l. | têtes apprises `go2_avant`, `go2_virage`, `go2_arriere` |
| 2 | `mode move` (danse) | `sandbox-rs/src/main.rs` | tous les actionneurs : `home + 0.22·sin(2π·0.45·t)` | 8 l. | supprimé, aucune danse revendiquée |
| 3 | `pose de bras` | `sandbox-rs/src/main.rs` | 4 actionneurs décalés de ±22 % de leur plage | 14 l. | tête apprise `panda_reach` |
| 4 | `saut` | `sandbox-rs/src/main.rs` | force verticale 200 N pendant 0,2 s | 5 l. | supprimé, aucune politique de force entraînée (échec publié) |
| 5 | `poussée` | `sandbox-rs/src/main.rs` | texte → direction + 35 N + durée | 22 l. | force manuelle seulement ; aucune compétence revendiquée |
| 6 | `instruct` | `sandbox-rs/src/main.rs` | table consigne → action (12 intentions) | 82 l. | `matter.py` : phrase → intent, sans angle |
| 7 | `trot` Python | `body/generic.py` | `LEG_PHASE`, `TROT_A/B/FREQ`, amortisseur de lacet, cibles sinusoïdales | 62 l. | mêmes têtes apprises, en Rust ou en Python |
| 8 | `move` Python | `body/generic.py` | sinusoïde sur tous les actionneurs | 6 l. | supprimé |
| 9 | `_arm_pose` | `body/generic.py` | 4 actionneurs (shoulder/elbow/wrist) décalés de ±0.22·plage | 16 l. | `panda_reach` |
| 10 | `saut` + `poussée` Python | `body/generic.py` | 200 N vertical fixe ; 35 N directionnels issus du texte | 46 l. | force manuelle seulement |
| 11 | `_gait_force` | `body/generic.py` | 35 N sur la racine pendant 0,8 s | 11 l. | supprimé ; sans matière, aucun mouvement |

Hors périmètre, nommé comme dette : les CPG historiques de `body/competences.py`
et `robot3d/branch.py` (bancs `/body` et `/robot`), inchangés et non utilisés par
`/library`.

## 2. Les compétences apprises (essais-erreurs, entrées nommées)

Méthode : CEM sur les poids, une épisode par candidat, récompense mesurée dans
MuJoCo, aucune écriture d'angle par le code. Juges, graines et budgets posés
**avant** dans `data/lab/s46b/juges.json`. Checkpoints dans
`data/lab/s46b/policy/`.

| tête | corps | paramètres | générations | sélection | graine |
|---|---|---|---|---|---|
| `go2_debout` | Go2 | 169 | 12 | meilleur | 4600 |
| `go2_avant` | Go2 | 169 | 55 | meilleur | 4601 |
| `go2_virage` | Go2 | 169 | 40 | meilleur, 2 sens dans la même fitness | 4664 |
| `go2_arriere` | Go2 | 169 | 22 | meilleur | 4603 |
| `panda_reach` | Panda | 112 | 70 | meilleur | 4701 |

Le routeur de `MatterEnsemble` choisit une tête par intent. Il ne copie aucun
angle ; il transporte seulement la phase apprise d'une tête à l'autre.

### Diagnostic des échecs intermédiaires (pas de faux vert)

1. **Premier entraînement Go2** : `go2_locotion` 2/5, distance −1,298 m, lacet
   +133,6° — la moyenne CEM était sauvegardée au lieu du meilleur, et aucune
   pénalité de cap n'existait. Correction : fitness par compétence, pénalité de
   cap, sélection du meilleur individu.
2. **Premier virage** : gauche +66,6° mais droite +96,3° — signe du virage
   inversé. Correction : `gauche=+1`, `droite=-1`, puis mesure du lacet par
   `yaw_deg` (et non `qvel[5]`).
3. **Deuxième virage** : gauche +154°, droite +119° — l'entraînement alternait
   un seul sens par génération ; le meilleur candidat ne savait tourner que
   d'un côté. Correction : les deux sens dans la **même** fitness, horizon 4 s,
   cible ±90° au lieu d'un tour complet. Résultat final : +90,6° / −88,7°.

## 3. Preuves anti-triche

| test | preuve | résultat |
|---|---|---|
| **T1** zéro séquence en dur | lecture de `src/main.rs` et `body/generic.py`, commentaires retirés, identifiants interdits (`TROT_*`, `set_trot`, `LEG_PHASE`, `_gait_force`, `_arm_pose`, `instruct`, `jump`, `salute`, `pousser`) | **0 hit** |
| **T2** ablation | tête `go2_avant` saine : **1,703 m** en 5 s ; lignes des 4 `thigh` (sorties 1,4,7,10) mises à zéro : **−0,009 m** ; poids bruités σ=0,35 : **−0,266 m** | dégradation mesurable |
| **T3** provenance | 15 échantillons : `features` → `forward(poids, features)` → `home+offset` borné → entrées nommées → ack Rust `source=policy_hash` | **15/15** recomposés ; journal `tests/provenance.jsonl` |
| **T4** deux corps | Go2 routé : debout, avant, recul, gauche, droite ; Panda : 3 cibles fraîches | **Go2 5/5, Panda 3/3** |

Détail T4 (juges, aucune chute) :

| intention | distance | lacet | verdict |
|---|---|---|---|
| debout 4 s | 0,020 m | +2,4° | tenu |
| avant 5 s | **+1,703 m** | −8,2° | tenu (seuil 1,0 m) |
| recul 5 s | **−0,987 m** | −0,8° | tenu (seuil −0,5 m) |
| gauche 4 s | +0,124 m | **+90,6°** | tenu (seuil +35°) |
| droite 4 s | −0,261 m | **−88,7°** | tenu (seuil −35°) |
| Panda, 3 cibles | erreurs **0,046 / 0,041 / 0,018 m** | — | 3/3 (seuil 0,05 m) |

Les têtes individuelles ne généralisent pas à tous les intents, et c'est normal :
le juge par tête donne 3/5 pour `go2_locotion`, 3/5 pour `go2_virage`, 3/5 pour
`go2_arriere`. C'est le **routeur par intent** qui donne 5/5 au corps Go2. Aucun
chiffre n'est masqué.

## 4. Vérifications standards

| test | résultat |
|---|---|
| **R1** identité S40 | restitution **8/8**, holdout scellé **6/8**, hash du sceau vérifié ; identité `c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b` |
| **R2** audit du code | **11 actions supprimées**, 0 séquence motrice restante (T1) |
| **R3** compétences | **8/8** compétences entraînées (5 Go2 + 3 cibles Panda), 0 chute ; périmètre limité aux intents appris — voir la table de transparence pour ce qui n'est pas revendiqué |
| **R4** ablation + provenance | T2 et T3 verts |
| **R5** adaptation de corps ×2 | Go2 **5/5**, Panda **3/3**, deux corps réels |
| **R6** loi 9 / paquet / rechargement | 169/169, 169/169, 169/169, 169/169 et 112/112 origines ; couverture **100 %** ; rechargement strict identique ; paramètre altéré sans hash → **refusé** |

Hashes des checkpoints :

```
go2_debout  3ed707548da582983a36c5de290882f4151d0f8be2de4f33f5f55ba65a11723e
go2_avant   a901cc58c0f34b83353e96fb20276a2066c892b34ec4591588e0251aac8ed0b6
go2_virage  8884cab9f580328cc8ef489a4fc97b0b00b8f89b5bf464febbf05bafaa6c3898
go2_arriere 54b19cd016a58825ef16484924a1e64de2f724fc9e9460898b201b2efdb7e373
panda_reach a14503c501373dff38adee91319fd4d512dfac685eef65e7985b79b8c7754a44
```

Tests d'exécution :

- `test_engine.py` : entrées nommées, bornes, provenance, refus de `trot` /
  `mode` / `instruct` ; **0,216 ms/pas** sur 1000 pas.
- `test_edges.py` : force mal formée refusée, séquence 1/2, entrée manuelle Panda.
- `test_session.py` : moteur `rust`, **25,1 images/s**, image JPEG 46 956 octets,
  avance réelle, caméra, reset.
- `test_s46b.py` : **10/10 verts** en 3,5 s.

## 5. Transparence : chaque mouvement type, sa source

| mouvement demandé | qui le compose | preuve | état |
|---|---|---|---|
| « tiens-toi » / debout | matière `go2_debout` | T4 : 0,020 m, aucune chute | appris |
| « avance » | matière `go2_avant` | T4 : 1,703 m | appris |
| « recule » | matière `go2_arriere` | T4 : −0,987 m | appris |
| « gauche » / « droite » | matière `go2_virage` | T4 : +90,6° / −88,7° | appris |
| cible bras x,y,z | matière `panda_reach` | T4 : 3/3, ≤ 0,046 m | appris |
| « saute » | **personne** : macro supprimée, pas de politique de force | audit n°4 ; l'intent est refusé | **non revendiqué** |
| « pousse » | **personne** : macro supprimée ; seule une force manuelle existe | audit n°5 ; la force est une entrée physique de l'opérateur | **non revendiqué** |
| « danse » / « bouge » | « bouge » → intent `avant` appris ; « danse » n'existe plus | audit n°2 et n°8 | pas de danse |
| « salue » | pose supprimée ; l'atteinte apprise est une autre compétence | audit n°3 et n°9 | pas de salut |
| force sur un corps | opérateur (entrée physique), pas Numenia | `force` manuel borné à 500 N / 200 N·m | hors compétences |

Les échecs sont publiés, pas maquillés : saut, poussée, danse et salut ne sont
pas des compétences de Numenia dans S46-B. Aucune ligne de code ne les imite.

## 6. Reproduire

```bash
cd G:/mycelia
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_engine.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_edges.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_session.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/test_s46b.py
PYTHONPATH=/g/mycelia .venv/Scripts/python.exe mycelia/sandbox-rs/judge_matter.py
PYTHONPATH=. .venv/Scripts/python.exe scripts/s40_server.py --port 8768
```

Ouvrir `http://127.0.0.1:8768/library`.

## Conclusion

**Chaque mouvement de Numenia vient maintenant de sa matière — le code ne fait
que transmettre.** Les 11 macros qui prêtaient à Numenia des compétences
qu'elle n'avait pas sont supprimées ; les compétences de locomotion et
d'atteinte sont réapprises par essais-erreurs et passent leurs juges ; le pont
enregistre la chaîne complète et refuse toute valeur hors limites ; la loi 9 est
à 100 % sur les cinq têtes ; l'identité S40 est intacte.

**Regarde la fenêtre — et demande-lui un mouvement : c'est elle qui le compose,
plus personne d'autre.**
