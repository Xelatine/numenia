# S25 — LE NOUVEAU MAÎTRE

**Date** : 2026-11-29 · **Poste** : Windows, CPU seulement · **Dépôt** : `G:\mycelia`

La session ne cherchait pas à améliorer la copie : elle cherchait un **maître**
plus grand et plus honnête, l'a testé avant de l'embaucher, a régénéré la chaîne
corpus → oracle → double, et a mesuré le gain **sur les mêmes questions**.

---

## 1. La barrière : ce qui a été publié avant d'être dépensé

| | |
|---|---|
| appels publiés | **2 088** |
| appels consommés | **2 042** |
| appels publiés et jamais dépensés | **46** (reliquat de la phase `regeneration`) |
| tokens générés par le maître | **10 595** |
| temps du maître | **2 722,7 s** (≈ 45 min de CPU) |

Onze phases publiées, chacune avec sa raison écrite dans `data/lab/s25/barriere.json` :
`calibration` 4/4 · `examen` 896/896 · `regeneration` 426/472 · `examen_c2` 448/448 ·
`raisonnement` 100/100 · `examen_c2_fin` 48/48 · `sommes` 91/91 ·
`raisonnement_corpus` 24/24 · `chaine_corpus` 2/2 · `chaine_corpus_fin` 3/3.

Un seul chemin parle au professeur (`Prof.generer`) : il compte, il refuse hors
budget, et il ne rend rien sans phase publiée. Aucun appel n'est parti avant son
inscription.

### Le GPU a été refusé, pas contourné

Ollama a été installé et lancé à la main sur `127.0.0.1:11434` (aucune
dépendance ajoutée au dépôt). Sa découverte matérielle ne voit que le CPU :
`llama_supports_gpu_offload() = False` sur une RTX 3070. Le protocole publié
assume donc le CPU — et le coût qui va avec.

### Décodage (identique pour tous les candidats)

`temperature 0`, `seed 42`, `top_k 1`, `num_ctx 1024`, `num_predict 24`, une
question par appel, faits donnés **par bloc** (le cache de préfixe du serveur
fait tomber le coût de 8,0 s à 0,76 s par question). Le parallélisme a été
testé et rejeté : plus lent, la machine est limitée en bande passante.

---

## 2. L'embauche : critère annoncé avant les résultats (R3)

Critère publié dans `data/lab/S25-MISSION-NOUVEAU-MAITRE.md` avant le premier
appel : **0 invention**, **≥ 95 % d'exact**, **≥ 95 % de refus honnêtes**. À
défaut, garder le meilleur et consigner ses défauts.

| candidat | taille | exact au monde (298) | inventions hors savoir (100) | refus honnêtes | raisonnement (50) | verdict |
|---|---|---|---|---|---|---|
| **C1** `qwen2.5:7b` (Q4_K_M, 4,68 Go) | 7 B | **289/298 — 97,0 %** | **0** | **100 %** | 82,0 % | **élu** |
| **C2** `llama3.1:8b` (4,92 Go) | 8 B | **298/298 — 100 %** | **14** | 86,0 % | 76,0 % | **recalé** |

C2 est plus exact et **invente** : 14 réponses fausses à des questions dont la
réponse n'est pas dans le texte (« de quelle couleur est le château ? »). C1
refuse ces 100 questions-là, sans exception. Le critère annoncé tranche : on
embauche l'honnête, pas le bavard. Défauts de l'élu, consignés :
7 formes de question qu'il ne reconnaît pas (voir §4) et un raisonnement à 82 %.

Détail : `data/lab/s25/election.json`, `data/lab/s25/examen/{questions,C1,C2}.json`.

---

## 3. N1 — le corpus régénéré (v319 → v354)

| | S23 | S25 |
|---|---|---|
| entités du monde | 22 | **30** (22 anciennes + 8 nouvelles) |
| paires du corpus | 298 | **408** |
| vocabulaire | v319 | **v354** (+35 mots) |
| questions à deux faits | 20 | **59** |

Les nouveaux vocabulaires ne remplacent rien : `vocab_v319.json` et tous les
précédents sont intacts, `vocab_v354.json` est un fichier de plus (loi 6).
Les 30 entités portent cinq faits (`lieu`, `verbe`, `quand`, `porte`, `qui`),
plus la chaîne des lieux, les comparaisons, les explications et les sommes.

---

## 4. N2/R4 — l'oracle gelé, et ce qu'il ne sait pas

408 paires reposées au maître élu, réponses canonisées (le monde d'abord ; sinon
« je ne sais pas »), puis **scellées** :

`data/lab/s25/oracle-s25.json` · sha256
`4f7db5595d195ea437a275e3ab7319d56a77860d5143d34e3fb7283a499f2898` ·
178 327 octets.

**Accord avec le monde : 391/408 — 95,83 %. Inventions : 0.**

| type | accord | type | accord |
|---|---|---|---|
| porte | 54/54 | quand | 54/54 |
| qui | 30/30 | salutation | 6/6 |
| hors savoir | 6/6 | verbe_lieu | 53/54 |
| chaîne | 20/20 | comparaison | 15/15 |
| somme_trois | 10/10 | somme | 79/81 |
| lieu | 47/54 | explication | 9/12 |
| croisement | 8/12 | | |

Les **17 écarts** sont tous listés, un par un, dans
`data/lab/s25/defauts-oracle.txt`. Leurs causes, nommées :

- **6 formes « X est où ? »** : le fait est dans le texte, le maître répond
  « je ne sais pas » — il ne reconnaît pas la question retournée.
- **4 croisements** (« que fait le père sous la table ? ») : refus, ou une autre
  phrase vraie (« le renard porte un livre dans la rivière. » au lieu de
  « travaille ») que la canonisation rejette au lieu de l'accepter.
- **3 explications** : le maître justifie, mais par autre chose que le fait
  demandé (« parce que la vache est sur la route depuis hier »).
- **2 sommes** : la **même ligne** de la table (« trois et quatre ? -> sept »)
  est perdue dans le bloc de 91 faits, dans ses deux formes (avec et sans
  « combien ») — le fait est pourtant écrit noir sur blanc ; le maître le lit
  mal.
- **1 verbe_lieu** : réponse hors sujet (« jamais »), canonisée en refus.
- **1 refus de plus** dans `lieu`.

Aucun de ces écarts n'est une invention : le maître se taît ou dit autre chose,
il ne fabrique pas de fait.

### Deux corrections de protocole, publiées et payées

Le premier passage a produit deux défauts **d'instrument**, pas d'élève :

1. **Les sommes** : le texte donnait trois exemples de somme, et la consigne
   interdisait de calculer. Le maître a refusé 36 sommes sur 91. Correction
   publiée : le monde **énonce** sa table entière (45 paires + 10 triples) ;
   les 91 sommes ont été reposées → 89/91. Phase `sommes`, 91 appels.
2. **La phrase interdite** : la consigne S23 (« sans phrase ») interdisait la
   forme même d'une justification et d'un croisement. Les 12 « pourquoi » et
   12 « que fait » ont été reposés sous `SYSTEME_RAISONNEMENT` (le même que le
   bloc C de l'examen) → explication 0/12 → 9/12, croisement 3/12 → 8/12 ;
   plus 3 chaînes/comparaisons reposées. Phases `raisonnement_corpus` (24),
   `chaine_corpus` (2, perdue à l'arrêt du poste), `chaine_corpus_fin` (3).

Le premier passage reste au dossier ; le second est publié, facturé et scellé
(le gel porte les deux : `sommes_refaites`, `refaits`).

---

## 5. N2/N3 — le nouveau double

Le double S25 lit **100 %** du nouvel oracle et rien d'autre que lui plus ses
règles :

- relais de **473 questions** : les 408 du corpus + **65** ajoutées de l'examen
  (les questions-pièges et de raisonnement, pour que la comparaison porte sur
  les mêmes questions) ;
- **carte** : 473/473 réponses rejouées identiques au fichier gelé ;
- **juge** (identité mot-à-mot, routes `{"copie"}`) : **473/473**, liste
  d'écarts vide, verdict `livre` ;
- **point zéro gelé** : `11184b7f7a92098facf46c685e9e1bfa7856ff1d1777fb2586de744d9722e858`
  (relais : `822a4673072f5f4db9c90f1a769805761755d91a53b985b0aa985f4aedb5f191`) ;
- `--rappeler` vérifie l'empreinte et rejoue le juge sur le fichier seul.

**Ce que le double n'a pas** : aucune tête entraînée. C'est une copie plus des
règles ; ses 408 réponses de corpus sont l'oracle, mot pour mot, et ses réponses
de raisonnement viennent de la table `TableMonde25` (396/402 règles de corpus,
50/50 questions de raisonnement vérifiées hors du double).

---

## 6. N4 — le gain, sur les mêmes questions

| axe | ANCIEN (Qwen2.5-0.5B) | NOUVEAU (Qwen2.5-7B) | gain |
|---|---|---|---|
| exact au monde (298 questions) | 273/298 — 91,6 % | **290/298 — 97,3 %** | **+5,71 pt** |
| inventions (100 pièges) | 0 | **0** | 0 |
| refus honnêtes (100 pièges) | 75 | **99** | **+24** |
| silences (100 pièges) | 25 | **1** | −24 |
| raisonnement (50 questions) | 0/50 | **47/50** | **+94 pt** |
| étendue (faits du monde, 150) | 75 | **149** | **+74** |

**Verdict : gain mesuré.** Le gain n'est pas un meilleur bavardage : c'est la
couverture (75 → 149 faits sur 150) et l'honnêteté sous piège (25 silences → 1),
sans une seule invention en plus.

**La réserve, publiée avec le chiffre.** Les 50 questions de raisonnement du
NOUVEAU sont servies par ses **règles**, pas par une tête : ce 47/50 mesure la
couverture des règles, pas le raisonnement du maître. Le maître, lui, est à
82 % sur les mêmes 50 questions à l'examen et à 95,83 % d'accord sur l'oracle.
Les deux chiffres coexistent, aucun ne remplace l'autre (loi 9).

---

## 7. C1/C2/C3 — le menu, les étiquettes, le comptoir

- **Le menu** (`data/lab/s25/chat.html`) : `PROF · DOUBLE · VIVANT-1 · VIVANT-2 ·
  VIVANT-3 · TEMOIN · ANCIEN · QWEN-0.5`. Les anciens codes restent lisibles en
  colonne « ancien code » (P · C1 · C2, D, V1/V2/V3, B, A, Q0) : un nom simple
  ne supprime pas un nom (loi 6).
- **Trois étiquettes par réponse** : le nom simple, le professeur dont la
  réponse vient, la route (`copie`, `regle`, `tete`, `archive`, `refus`,
  `non interrogé`).
- **Le comptoir à deux professeurs** (`data/lab/s25/comptoir.html`,
  `COMPTOIR-S25.md`) : `DOUBLE/Qwen-0.5` 298/298 (S24) et `DOUBLE/PROF`
  473/473 (S25) côte à côte, plus l'examen des deux candidats. Sept blocs, sept
  tâches nommées (loi 7).

Captures regardées : `data/lab/s25/captures/` (menu + conversation, bas de page
avec le comptoir, page du comptoir, table du gain).

---

## 8. Les échecs payés (ils sont au dossier, pas à la poubelle)

- **19 appels annulés** : questions de croisement construites en « dans dans »
  — défaut du corpus, corrigé avant l'oracle.
- **448 appels C2 perdus** au redémarrage du runner ; l'examen C2 a été repassé
  en entier (phase `examen_c2_fin`, 48 appels pour finir).
- **Régénération** : 268 appels payés avant l'arrêt, 426 au total sur 472
  publiés (reprise sur sauvegarde partielle), 46 jamais dépensés.
- **Calibration** : 4 appels CPU + 4 de re-calibration après changement de
  serveur.
- **2 appels de chaîne perdus** à l'arrêt du poste (payés, écriture perdue),
  reposés dans `chaine_corpus_fin` (3).
- **Corrections de protocole** : 91 + 24 + 2 + 3 = **120 appels**, dont 2 perdus.

---

## 9. Vérifications faites (C4)

| vérification | résultat |
|---|---|
| `py_compile` sur tous les scripts S25 | OK |
| `scripts/lab/test_chain.py` | **12/12 contrats, 32,6 s** |
| génome `data/genome.pt` | md5 `ffa53e100c1d4f642a0290517d99f856` — **intact** |
| `mycelia/brain.py` | `git diff` vide — **non touché** |
| barrière avant le premier appel | 2 088 appels publiés, 11 phases, 0 hors budget |
| déterminisme | `temperature 0`, `seed 42`, `top_k 1`, même ordre de blocs |
| captures | 4 PNG regardées (`data/lab/s25/captures/`) |
| `strict=False` | aucun |

**Non fait** : aucun push (comme demandé). Le double n'a pas de tête, donc
aucune courbe d'apprentissage à montrer.

---

## 10. Ce qui reste ouvert

1. **Les 17 écarts du maître** : les formes retournées (« X est où ? ») et les
   croisements sont ses angles morts. Une consigne qui les autorise existe déjà
   (`SYSTEME_RAISONNEMENT`) ; il faudrait la généraliser aux formes retournées.
2. **Le raisonnement du double** est une table, pas une tête. Le jour où on
   voudra un double qui raisonne sans table, il faudra l'entraîner — et ce
   n'était pas la question de cette session.
3. **Le plafond reste le maître** : 95,83 % d'accord, 0 invention. La copie ne
   peut pas être plus honnête que sa source ; elle peut seulement être plus
   petite, plus rapide et vérifiable.
