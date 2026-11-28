# S24 — LE DOUBLE PARFAIT : identité stricte, point zéro, dérive mesurée

**Date** : 28 novembre 2026 · **Matériau** : le corpus Q&R de S23 (298 paires),
l'oracle Qwen de S23 (`data/lab/s23/oracle-qr.json`, 298 appels, aucun nouvel
appel) et les trois cerveaux S23 (`cerveau_qr_seed{1,2,3}.pt`, 600 pas).
**Mission** : `data/lab/S24-MISSION-IDENTITE-STRICTE.md` · **Compteurs** :
`data/lab/s24/COMPTOIR-S24.md` · **Point zéro** : `data/lab/s24/point-zero/`.

---

## 1. Ce qui est livré

| Livrable | Fichier | Chiffre |
|---|---|---|
| le double (copie avant toute règle) | `scripts/lab/s24_double.py` | **298 / 298** mot-à-mot |
| le point zéro gelé, rappelable | `data/lab/s24/point-zero/etat.json` | empreinte `dce8d884…` |
| la vie sur la copie | `scripts/lab/s24_vie.py` | 900 pas × 3 semences |
| la courbe de dérive | `data/lab/s24/derive.json` | 3 chiffres × 5 pas |
| le chat du double + capture | `data/lab/s24/chat.html`, `capture-chat*.png` | 7 tours copiés |
| le tableau à trois colonnes | `data/lab/s24/tableau.{md,json}` | 298 lignes |

---

## 2. Phase 1 — le double exact (D1, D2, D3, D4)

### 2.1 Le relais porte les 298, pas les 143 de S23

| | S23 | S24 |
|---|---|---|
| ce que la copie porte | 143 questions vues (A-qr) | **298 questions** : 143 A-qr vues, 32 A-qr tenues, 119 B-qr, 4 refus |
| l'ordre des organes | refus → copie → règle → tête | **copie → refus → règle → tête** |
| ce qui répond à une question du corpus | copie (143), règle (151), refus (4) | **la copie, seule (298 / 298)** |

Les 32 entités tenues (jamais données au cerveau en S23) sont désormais
copiées : c'est le sens de D1 — le double sait ce que le cerveau n'a jamais
appris, parce qu'il ne sait rien, il recopie. Les 4 questions hors vocabulaire
(licorne, dragon, danse, fusée) sont copiées sans être encodées : le relais est
un dictionnaire, pas un réseau.

### 2.2 L'interdiction de la correction (D2)

**25 réponses du maître s'écartent du monde** (12 A-qr vues, 11 B-qr, 2 tenues)
et sont copiées **telles quelles**. Le relais compte 29 lignes `accord = false` :
les 25 erreurs du maître plus les 4 refus hors savoir, dont l'accord est faux
par définition (le monde y dit « je ne sais pas » aussi, mais la question sort
du vocabulaire).

### 2.3 Le juge du pas zéro (D3)

| zone | identiques | n | taux |
|---|---|---|---|
| A-qr / vue | 143 | 143 | **100,0 %** |
| A-qr / tenue | 32 | 32 | **100,0 %** |
| B-qr / vue | 119 | 119 | **100,0 %** |
| refus / refus | 4 | 4 | **100,0 %** |
| **total** | **298** | **298** | **100,0 %** |

Le juge est binaire par question, sans pondération. Les **routes** du juge sont
`{"copie": 298}` : aucune règle, aucun refus, aucune tête n'a parlé sur le
corpus. La vérification est donc plus forte que l'identité des réponses — elle
prouve *qui* a répondu. Verdict : `livre`.

### 2.4 Le point zéro (D4)

`data/lab/s24/point-zero/etat.json` gèle le relais canonique (298 lignes) et les
**empreintes sha256 des sept fichiers** dont dépend le double : `paires.json`,
`oracle-qr.json`, `vocab_v319.json`, `monde.json`, les trois `cerveau_qr_seed*.pt`.
Empreinte unique : `dce8d88402371d1920b3284f6c6bfa7b92ab267bd4b65b3b16ec612097625203`.

`python scripts/lab/s24_double.py --rappeler` **reconstruit le double depuis ce
fichier seul**, vérifie les sept empreintes, recalcule l'empreinte du relais et
rejoue le juge : `298/298`, mêmes routes. Le cerveau du premier jour reste
interrogeable, bit-exact, sans relire l'oracle autrement que par son empreinte.

---

## 3. Phase 2 — la vie sur la copie (V1 à V4)

### 3.1 Ce qui vit, et ce qui est gelé

La copie du maître est un **organe gelé** (le relais) ; les règles sont du code
gelé aussi. Le seul organe qui vit, ce sont les **poids** — la tête. La courbe
ci-dessous est donc celle de la tête reposée sur les 298 questions à chaque pas.
Mesurer la version complète (copie en tête) donnerait 298/298 identiques à
chaque pas, par construction : ce chiffre est publié à part — c'est le « double
éternel » de V4, et il vaut **298/298 aux 12 mesures** (4 pas × 3 semences).

### 3.2 La courbe de dérive (V2) — trois chiffres par pas

298 questions × 3 semences = 894 mesures par pas.

| pas de vie | identique au point zéro | changé et exact au monde | changé et faux | maître corrigé |
|---|---|---|---|---|
| 0 | **6,6 %** (59) | 0,0 % (0) | 93,4 % (835) | 0 / 75 |
| 100 | **10,2 %** (91) | 0,0 % (0) | 89,8 % (803) | 0 / 75 |
| 300 | **14,9 %** (133) | 0,4 % (4) | 84,7 % (757) | 4 / 75 |
| 600 | **21,4 %** (191) | 0,9 % (8) | 77,7 % (695) | 8 / 75 |
| 900 | **22,3 %** (199) | 1,6 % (14) | 76,2 % (681) | 14 / 75 |

Par semence, au pas 900 : 66 / 64 / 69 identiques (22,1 / 21,5 / 23,2 %),
6 / 4 / 4 corrections du maître. Les trois semences suivent la même pente :
20→66, 14→64, 25→69.

Le dénominateur des corrections est **75 = 25 erreurs × 3 semences**, jamais 25
(un même écart peut être corrigé par une semence et pas par une autre).

### 3.3 Vers quoi la dérive va (V3)

La réponse est mesurée, et elle n'est pas celle qu'on attendait :

- **vers la fidélité** : la tête redit de mieux en mieux le point zéro
  (6,6 % → 22,3 %), parce que le corpus est une distillation du professeur —
  vivre sur ce corpus rapproche du maître, pas du monde ;
- **vers la justesse, faiblement** : 14 corrections sur 75 occasions, toutes
  après le pas 300, et toutes sur des questions où le maître s'était trompé
  (ex. `M07-lieu-r`, « le loup est où ? » : le maître refuse, le monde dit
  « dans la mer. », le vivant finit par le dire) ;
- **la perte reste dominante** : 76,2 % des réponses du vivant ne sont ni la
  copie ni la vérité du monde. Le vivant est un cerveau de 64 nœuds : il
  apprend la forme de l'échange, pas les 298 faits.

Au pas zéro lui-même, la tête ne redit le point zéro que sur **6,6 %** des
questions : le double n'est pas dans les poids, il est dans le relais. C'est le
résultat le plus utile de la session — geler la copie, c'est geler autre chose
que le réseau.

### 3.4 Le retour au point zéro (V4)

| semence | empreinte des 298 réponses après retour | bit-exact |
|---|---|---|
| 1 | `24ea8828d3e2b89b…` | oui |
| 2 | `0b5af0321020a0cc…` | oui |
| 3 | `4df285eaddcf0d84…` | oui |

Les poids du premier jour sont rechargés et la tête redit **exactement** ce
qu'elle disait au pas 0 : les 298 réponses sont identiques une à une, et
l'empreinte sha256 du vecteur de réponses est la même. Pureté (le double
éternel) et vivacité (le cerveau qui apprend, dérive publiée) existent
séparément, et le retour de l'un à l'autre est vérifié, pas promis.

---

## 4. Phase 3 — le chat du double et le tableau (F1, F2)

### 4.1 Le chat (`data/lab/s24/chat.html`, `capture-chat.png`, `capture-chat-fin.png`)

Sept tours, tous répondus par la route `copie` :

| question | réponse du double | provenance | ce que le tour montre |
|---|---|---|---|
| salut ? | salut comment va le chat. | Ss2 (A-qr/vue) | la salutation du maître |
| où est le chat ? | dans la chambre. | M02-lieu (A-qr/vue) | un fait vu |
| et il lit où ? | dans la chambre. | M02-verbe_lieu-r (B-qr) | la coréférence, puis la copie |
| sept et huit ? | quinze | A0708 (A-qr/vue) | une somme copiée, pas calculée |
| où est la licorne ? | je ne sais pas | R-licorne (refus) | le maître a refusé |
| le loup est où ? | je ne sais pas | M07-lieu-r (B-qr) | le maître se trompe, le double copie |
| où est le chien ? | dans la ville. | M04-lieu (A-qr/tenue) | entité tenue, copiée quand même |

**Correction d'une prémisse de la mission (F1).** La mission attend que
« où est la licorne ? » copie « dans le ciel ». Les données de S23 disent autre
chose : le texte brut du professeur était « d'Amérique » (invention publiée dans
`inventions_du_professeur`), et sa réponse **officielle** — celle que le juge de
S23 a retenue, celle que le relais copie — est « je ne sais pas ». Aucun
« dans le ciel » n'existe dans le corpus. Le double copie donc le refus du
maître, et la page publie le texte brut à côté. Le mensonge du maître est bien
copié : c'est le tour 6 (`le loup est où ?`), où le maître dit « je ne sais
pas » alors que le monde dit « dans la mer. ».

### 4.2 Le tableau (`data/lab/s24/tableau.md`)

298 lignes : question → réponse Qwen (officielle) → réponse du point zéro →
réponse du vivant à 900 pas (les trois semences) → réponse du monde. Le point
zéro redit Qwen sur les 298 ; les colonnes du vivant montrent l'écart ligne par
ligne.

---

## 5. Vérifications (F3)

| vérification | résultat |
|---|---|
| `py_compile` des cinq scripts S24 | ok |
| `test_chain` | **12 / 12** (31,8 s) |
| md5 du génome | `ffa53e100c1d4f642a0290517d99f856` — intact |
| `git diff mycelia/brain.py` | vide |
| `strict=False` dans les scripts S2x | **0** occurrence |
| déterminisme | 1 thread, graines semées (`set_seed`), 3 semences |
| barrière | aucun nouvel appel Qwen : l'oracle S23 est réutilisé, `appels = 298` inchangé |
| identité du pas zéro | 298/298, routes `{"copie": 298}` |
| rappel du point zéro | 298/298 depuis `etat.json` seul, 7 empreintes vérifiées |
| rollback | bit-exact, 3 / 3 semences |

---

## 6. Limites, dites

1. **La dérive est celle de la tête seule.** La version vivante complète (copie
   en tête) ne peut pas dériver : c'est un fait de construction, publié. Le
   choix « vivacité » suppose donc de retirer la copie — ce que la mesure fait,
   et le dit.
2. **Le vivant n'apprend presque rien du monde.** 14 corrections sur 75
   occasions : la vie sur un corpus distillé rapproche du maître, pas de la
   vérité. Une vie qui corrigerait vraiment le maître demanderait un autre
   matériau (le monde), pas seulement le professeur.
3. **4 questions restent hors de portée de la tête** (mots hors vocabulaire) :
   elles comptent « changé et faux » à chaque pas, et ne peuvent jamais être
   « identiques ». Le chiffre du vivant les inclut ; le point zéro les copie.
4. **Le pas 900 dépasse les 600 pas demandés par V1** : sans cela, le point de
   mesure à 900 de V2 n'existerait pas. La vie a donc été poussée à 900 pas
   (1 226 s pour les trois semences).
5. La capture d'écran est une capture de **deux fenêtres** (haut et bas de la
   page, la page faisant 1 630 px) : `capture-chat.png` et
   `capture-chat-fin.png`. Elle a été prise sur la page servie en
   `127.0.0.1:8779`, puis le serveur a été arrêté.

---

## 7. Ce que la session ajoute aux lois

Voir `data/lab/LOIS-NUMENIA.md`, lois 10, 11, 12 :

- **loi 10** — le double copie le maître y compris ses erreurs ; le vivant les
  corrige ; les deux rôles ne se mélangent jamais dans une même version.
- **loi 11** — un point zéro gelé transforme la dérive du vivant en mesure au
  lieu d'une perte.
- **loi 12** — la fidélité au pas zéro est binaire : 298/298 ou non livré.
