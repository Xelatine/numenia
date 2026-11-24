# PLAN D'ASSEMBLAGE — voix / visage / savoir

> **Rien n'est implémenté ici.** Ce plan prépare le port : chaque étage dit qui
> l'appelle, quel fichier passe la frontière, quel test prouve l'étage, et ce
> qui manque encore. La fusion appartient au système voix + visage parallèle.

La carte de S9-QWEN a établi que les quatre interfaces existent déjà et se
parlent. Ce document les met en séquence d'allumage : savoir → bouche → voix →
visage. Aucune ligne de code n'est écrite pour la fusion dans cette session, et
aucun étage ne dépend d'un autre étage non testé.

## Vue d'ensemble

```
[1] SAVOIR      brain .pt  ──(lazy load)──▶  /api/lab/s8/chat
                                                │ JSON {top3, entropie}
[2] BOUCHE      le cerveau répond en tokens du corpus
                                                │ liste de tokens
[3] VOIX        tokens ──(prototypes)──▶ WAV    │  même suite, deux sorties
[4] VISAGE      tokens ──(prototypes)──▶ tuiles ┘
```

Le point clé : les étages 3 et 4 consomment **la même suite de tokens**. C'est
pourquoi la distillation n'aura pas une ligne à changer — et pourquoi chaque
sortie doit être prouvée séparément, avec sa propre métrique.

---

## Étage 1 — SAVOIR : les traduits chargés à la demande

| | |
|---|---|
| **Qui l'appelle** | `scripts/webchat.py::api_lab_s8_chat` (`POST /api/lab/s8/chat`) |
| **Fichier qui passe la frontière** | `data/lab/s8/<tag>.pt` (`A`,`B`,`C`,`D`,`trad_A`…) — `torch.load` puis `load_brain` / `DenseTransformer` selon `config.type` |
| **Forme qui passe** | requête `{tag, seed, prefixes[], temperature, top_k}` → réponse `{top3, entropie}` par préfixe |
| **Test qui prouve l'étage** | le `POST` répond avec un `top3` de taille `top_k` pour un préfixe connu, et le `GET /api/lab/s8` déclare les quatre donneurs `pret: true` |
| **État** | **existe et tourne** (webchat sur `127.0.0.1:8080`, `/api/status` répond) |
| **Ce qui manque** | rien pour l'étage ; le chargement est déjà paresseux (`load_brain` relit le fichier, le blob est relâché) |

## Étage 2 — BOUCHE : le traduit répond en tokens du corpus

| | |
|---|---|
| **Qui l'appelle** | le même endpoint, tag `trad_*` (cerveau NUMENIA traduit) |
| **Fichier qui passe la frontière** | le `.pt` traduit (`load_brain`) + `data/lab/vocab.json` (312 symboles) |
| **Forme qui passe** | tokens du corpus (entiers 0..311) et leur texte par `vocab.json` |
| **Test qui prouve l'étage** | la réponse contient des identifiants **dans** `[0, 312)` et le texte décodé correspond au `vocab.json` ; la KL du traduit reste celle publiée (Qwen 0,80 / son 0,56) |
| **État** | **existe** (le chat token par token de S8) |
| **Ce qui manque** | un test nommé qui vérifie l'appartenance au vocabulaire — aujourd'hui c'est implicite dans `_predict_brain` |

## Étage 3 — VOIX : la suite de tokens redevient du son

| | |
|---|---|
| **Qui l'appelle** | `scripts/lab/s9_audio.py resynthese` (hors serveur, par choix : le WAV se fabrique, il ne se streame pas) |
| **Fichier qui passe la frontière** | `data/lab/s9/audio/prototypes.npz` (une fenêtre brute par classe) + la suite de tokens |
| **Forme qui passe** | `data/lab/s9/audio/resynthese.wav` + `resultat_resynthese.json` |
| **Test qui prouve l'étage** | la période mesurée du WAV tombe près de celle du corpus : **450 ms contre 507,8 attendus (écart 11 %)** ; la structure rythmique est là |
| **État** | **mesuré** (`resultat_audio.json` : KL 0,56 🟢) |
| **Ce qui manque** | brancher la sortie de l'étage 2 (tokens de la *réponse*) sur `resynthese`, au lieu d'un prompt fixe ; décider si le WAV est écrit à la demande ou pré-calculé |

## Étage 4 — VISAGE : les tokens visuels pilotent les tuiles

| | |
|---|---|
| **Qui l'appelle** | `scripts/lab/s10_video.py resynthese` (même choix que la voix) |
| **Fichier qui passe la frontière** | `data/lab/s9/video/v2/prototypes.npz` (une tuile 32×32 par classe) + la suite de tokens |
| **Forme qui passe** | `data/lab/s9/video/comparaison_v2.png` (corpus en haut, traduit en bas) + `resultat_resynthese_v2.json` |
| **Test qui prouve l'étage** | le rang de l'ordre produit : **0,90 mesuré par le professeur** sur le matériau ; côté cerveau vivant, −0,145 (voir le rapport S10 : le receveur de 24 nœuds ne tient pas l'état) |
| **État** | **mesuré, non validé** : l'étage fonctionne (PNG produit, tokens → tuiles), la fidélité du cerveau n'atteint pas le critère |
| **Ce qui manque** | un receveur qui tient la suite (KL ≤ 0,6) avant de brancher le visage sur une réponse réelle |

---

## Séquence d'allumage proposée

1. **Savoir** : charger `trad_*` à la première requête, jamais au démarrage.
   Critère de passage : `top3` non vide, vocabulaire respecté.
2. **Bouche** : la réponse est une suite de tokens du corpus ; on la garde en
   mémoire avec sa longueur et sa température (la température change la suite,
   donc elle doit voyager avec elle).
3. **Voix** : `resynthese(tokens)` → WAV ; critère : la période mesurée reste à
   ±15 % de celle du corpus (le seuil déjà tenu par le son).
4. **Visage** : `resynthese(tokens)` → tuiles ; critère : le rang de l'ordre
   produit ≥ +0,5 **côté cerveau**, sinon l'étage précédent n'est pas prêt.

Chaque étage s'allume seul, avec son test, et aucun étage ne s'allume sur un
étage non prouvé. C'est la même règle que la barrière de matériau : on ne passe
pas à l'étape suivante parce que l'étape existe, mais parce qu'elle est mesurée.

## Ce que cette session ne fait pas

- Aucun endpoint de fusion, aucun streaming audio/vidéo, aucun couplage
  temps réel voix + visage.
- Aucune modification de `webchat.py`.
- Aucun entraînement multi-modal : le plan ne décrit que des **ports**, pas une
  architecture nouvelle.

La fusion est un assemblage de sorties déjà mesurées ; elle appartient au
système voix + visage parallèle, qui reprendra ce plan étage par étage.
