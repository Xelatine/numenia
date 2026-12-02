# S29 — FRONT ET LATENCE : deux défauts vus en personne, mesurés, corrigés, re-mesurés

**Date** : 2026-12-02 · **dépôt** : `G:/mycelia` · **branche** : celle de S28 (`8dd2db3`)

Le commanditaire a testé le système en personne, pour la première fois, et a rapporté deux défauts : **le système répond dès une lettre** (aucune attente de fin de phrase) et **la latence grandit avec la longueur de la phrase**. Les deux sont au dossier d'instrument sous les numéros **7** et **8**, avec leur chiffre mesuré **avant** correction. Ce rapport publie la mesure avant, les deux corrections, la re-mesure après, et le test du commanditaire rejoué.

## 1. La barrière : juges et volume publiés avant la première mesure

Aucun appel, aucune mesure avant que ces fichiers existent (`data/lab/s29/juges.json`, `data/lab/s29/volume.json`). Les phases ont été ouvertes par `s25_barriere.ajouter`, qui n'efface aucun compte payé.

| phase | appels publiés | consommés |
|---|---:|---:|
| `s29_latence` | 16 | 13 |
| `s29_latence_apres` | 16 | 13 |
| `s29_front` | 6 | 1 |

Juges publiés avant (extraits) :

- **défaut n°7** : une phrase de 62 mots tapée lettre par lettre doit produire **1 requête au maximum** et **0 réponse avant le dernier caractère** ;
- **défaut n°8** : temps **constant ± 20 %** de 5 à 100 mots ;
- **retrouvaille** : ≥ **142/149** (réformulations S27) et **3 280/3 280** (type, split S28) ;
- **appels** : une longue question tapée lettre par lettre = 1 appel au maximum ; la même question posée deux fois = 1 appel au total.

Une précision publiée d'avance, et elle compte pour la lecture des résultats : le juge de temps porte sur le **chemin du système** (règle + table + tête). Le temps du **maître vivant** est mesuré et publié à côté, mais il n'est pas jugé : il est dominé par la lecture du prompt dans ollama, que le système ne contrôle pas.

## 2. F1 — la mesure avant (publiée, chiffrée)

Les phrases sont construites avec un remplissage dont **aucun mot n'appartient au vocabulaire de l'index** et **aucun mot n'est un mot de complexité** : la longueur change, pas le sens. 30 mesures par longueur sur le chemin du système, 3 par longueur sur le relais vivant (13 appels, budget publié de 16). Les appels de mesure ne sont pas archivés : la seconde mesure doit rappeler le maître, sinon elle lirait l'archive.

| longueur | chemin système (médiane) | relais vivant (médiane) | réponse complète |
|---:|---:|---:|---:|
| 5 mots | 1.2 ms | 3294.4 ms | 3.30 s |
| 20 mots | 1.3 ms | 3388.3 ms | 3.39 s |
| 50 mots | 1.6 ms | 3347.6 ms | 3.35 s |
| 100 mots | 1.9 ms | 3450.6 ms | 3.45 s |

**Ce que la mesure dit, avant toute correction** :

- le chemin du système croît : **1.2 ms à 5 mots → 1.9 ms à 100 mots (×1.58)** ;
- le relais, lui, est presque plat : **3294.4 ms → 3450.6 ms (+4.7 %)** ;
- mais **aucun être humain ne sent 2 ms**. Ce que le commanditaire a senti est la **file** : avec un champ qui envoie à chaque lettre, une phrase de 100 mots envoie ~600 requêtes, et le serveur répond **une requête à la fois** (verrou mesuré). L'attente vaut donc « nombre de requêtes × temps d'une réponse », et elle grandit **linéairement** avec la longueur de la phrase. C'est le défaut n°8, et c'est le même que le n°7.

### La latence perçue, avant correction

| longueur | caractères | requêtes (front naïf) | attente perçue | requêtes (front corrigé) | attente perçue |
|---:|---:|---:|---:|---:|---:|
| 5 mots | 32 | 32 | **105.4 s** | 1 | 3.3 s |
| 20 mots | 140 | 140 | **474.4 s** | 1 | 3.4 s |
| 50 mots | 365 | 365 | **1221.9 s** | 1 | 3.3 s |
| 100 mots | 825 | 825 | **2846.7 s** | 1 | 3.5 s |

```
attente perçue, avant correction (barres proportionnelles, max 2847 s)
    5 mots      105 s  #
   20 mots      474 s  #######
   50 mots     1222 s  #################
  100 mots     2847 s  ########################################
```

Le nombre de requêtes par phrase n'est pas une estimation : il a été **compté dans le navigateur**, sur un serveur compteur local qui ne peut appeler aucun professeur. La phrase de 62 mots (391 caractères) tapée à 15 ms par caractère a produit **391 requêtes et 391 cartes**, une par caractère, avant le dernier caractère. Capture : `mycelia/data/lab/s29/capture-avant.png`.

## 3. Les deux défauts, au dossier

`data/lab/s28/defauts-instrument.json` — les défauts 7 et 8, écrits avec leur chiffre **avant** correction, puis leur résultat **après** ; aucun n'est effacé.

### n°7 — une réponse à une question qui n'a pas été posée

- **symptôme** : le systeme repond a une question qui n'a pas ete posee : une phrase de 62 mots (391 caracteres) tapee lettre par lettre a produit 391 requetes et 391 reponses, une par caractere, avant le dernier caractere
- **chiffre avant** : `{"mots": 62, "caracteres": 391, "requetes": 391, "reponses_avant_la_fin": 391, "appels": 0, "ou_mesure": "serveur compteur local, aucun professeur"}`
- **cause** : le champ envoyait sur l'evenement `input`, sans delai ni attente de ponctuation
- **correction** : debounce 800 ms + envoi immediat sur ? ! . + bouton Forcer ; la phrase envoyee s'affiche entiere ; la meme question normalisee n'est payee qu'une fois (cache serveur)
- **résultat** : front corrige : 391 caracteres tapes lettre par lettre = 1 requete, 1 appel au maitre, 0 requete pendant la frappe ; la phrase entiere (391 caracteres) s'affiche sous chaque reponse ; la meme question posee deux fois = 1 appel au total, la seconde servie du cache en 0 ms

### n°8 — la latence grandit avec la longueur

- **symptôme** : la latence croit avec la longueur de la phrase : 1,2 ms a 5 mots, 1,9 ms a 100 mots (x1,58) sur le chemin du systeme, et cote front 391 requetes en file pour 62 mots, chacune payant le temps d'une reponse
- **chiffre avant** : `{"systeme_ms": {"5": 1.2, "20": 1.3, "50": 1.6, "100": 1.9}, "ratio_100_sur_5": 1.58, "relais_ms": {"5": 3294.4, "20": 3388.3, "50": 3347.6, "100": 3450.6}, "requetes_front_62_mots": 391}`
- **cause** : `Index.chercher` parcourt les 1 418 triplets pour CHAQUE question et `retrouver` y recalcule `norm(question)` a chaque tour de boucle : le cout suit la longueur de la phrase
- **correction** : listes inversees mot -> triplets, intersection des candidats, mots-cles et decoupage caches ; meme classe, meme entite, meme score, meme seuil (s29_recherche.py)
- **résultat** : systeme 1,2->1,9 ms devient 0,2->0,4 ms ; recherche seule 6,02->6,79 ms devient 0,076->0,171 ms (x40 a x79) ; latence percue d'une phrase de 100 mots : 2 847 s en file -> 3,2 s ; le juge +/-20 % sur le chemin du systeme n'est PAS tenu (0,2->0,4 ms, x2,0) et il est publie tel quel : sous la milliseconde, ce qui reste est la lecture de la question

## 4. F2 — la correction du front

`scripts/lab/s29_chat.py`, trois règles tenues par la page :

1. **debounce 800 ms** : la frappe *repousse* l'envoi, elle ne le déclenche plus ;
2. **envoi immédiat sur `?`, `!`, `.`** : une phrase finie part tout de suite ;
3. **bouton « Forcer »** : l'envoyeur décide, même sans ponctuation.

Chaque carte affiche **la phrase envoyée, entière**, telle que le serveur l'a reçue, avec son nombre de mots : ce n'est pas le champ qui est montré, c'est ce qui a été envoyé. Le serveur, de son côté, garde un cache par question normalisée : la même question n'est jamais payée deux fois.

Le mode `?naif=1` rejoue l'ancien comportement (un envoi par lettre) : c'est le témoin du défaut, et il ne s'utilise qu'avec un serveur compteur (`--compteur`), qui ne peut appeler aucun professeur.

Mesure dans le navigateur, même phrase, même vitesse de frappe :

| | requêtes pendant la frappe | requêtes au total | cartes | phrase affichée |
|---|---:|---:|---:|---:|
| front naïf (`?naif=1`) | 391 | 391 | 391 | fragment courant |
| front corrigé | 0 | 1 | 1 | **391 caractères** |

## 5. F3 — la correction du fond : O(1) par mot, intersection, cache

Le défaut n°8 avait une cause dans le code : `Index.chercher` parcourait les **1 418 triplets** pour *chaque* question, et `retrouver` y recalculait `norm(question)` à chaque tour de boucle. La nouvelle recherche garde **exactement** les mêmes règles (classe d'attribut, entité nommée, score `log((n+1)/(1+df))`, seuil 3,0) et change la manière de trouver les candidats :

- les mots-clés de chaque triplet sont calculés **une fois**, à la construction ;
- chaque question est normalisée et découpée **une fois** (cache `lru`) ;
- les candidats viennent des **listes inversées** mot → triplets : le coût suit le nombre de candidats, plus la longueur de la phrase.

```python
class RetrouveurRapide:
    """Meme semantique que `retrouver(Index(...))`, sans balayage complet."""

    def __init__(self, triplets: list[dict]) -> None:
        self.triplets = triplets
        self.n = len(triplets)
        self.mots = [mots_cles(t) for t in triplets]        # calcule UNE fois
        self.postings: dict[str, list[int]] = defaultdict(list)
        for i, s in enumerate(self.mots):
            for m in s:
                self.postings[m].append(i)
        self.poids = {m: math.log((self.n + 1) / (1 + len(v)))
                      for m, v in self.postings.items()}
        # l'entite cherchee est la PREMIERE nommee par un triplet (ordre de la
        # liste), comme dans `retrouver` ; on garde cet ordre.
        vues: dict[str, tuple[int, str]] = {}
        for t in triplets:
            e = (t.get("meta") or {}).get("entite")
            if not e:
                continue
            k = norm(e)
            if k and k not in vues:
                vues[k] = (len(vues), e)
        self.entites = [k for k in vues]
        self.entite_nom = {k: v[1] for k, v in vues.items()}
        self._norm = functools.lru_cache(maxsize=8192)(norm)

    # -- la question, une seule fois -----------------------------------------
    def question(self, q: str) -> tuple[str, set[str]]:
        nq = self._norm(q)
        mots = {SYN.get(m, m) for m in _jetons_normes(nq)
                if len(m) >= 3 and m not in STOP}
        return nq, mots

    def retrouver(self, question: str, exclure: str | None = None):
        nq, q = self.question(question)
        une = _premiere_classe_norme(nq)
        classes = {une} if une else set()
        entite = None
        for k in self.entites:                     # O(entites), jamais O(triplets)
            if k in nq:
                entite = self.entite_nom[k]
                break
        if not classes or not entite:
            return None, 0.0
        # les seuls candidats possibles : ceux qui partagent un mot avec la question
        scores: dict[int, float] = defaultdict(float)
        for m in q:
            p = self.postings.get(m)
            if not p:
                continue
            w = self.poids[m]
            for i in p:
                scores[i] += w
        if not scores:
            return None, 0.0
        best_i, best_s = -1, -1.0
        for i, s in scores.items():
            t = self.triplets[i]
            if exclure is not None and t["id"] == exclure:
                continue
            meta = t.get("meta") or {}
            if classes and meta.get("attribut") not in classes:
                continue
            if entite and norm(meta.get("entite") or "") != norm(entite):
                continue
            if s > best_s or (s == best_s and i < best_i):
                best_i, best_s = i, s
        if best_i < 0:
            return None, 0.0
        t = self.triplets[best_i]
        score = round(best_s, 3)
        if score < SEUIL_SENS:
            return None, score
        return t, score
```

### La preuve que rien n'a changé, sauf la vitesse

| contrôle | résultat | exigence |
|---|---:|---:|
| type retrouvé, split S28 (20 %) | **3280/3280** | 3 280/3 280 |
| réformulations S26, leave-one-out, recherche rapide | **142/149** | ≥ 142/149 |
| les mêmes, ancienne recherche | 142/149 | référence |
| désaccords ancienne ↔ rapide (149 réformulations) | **0** | 0 |
| désaccords ancienne ↔ rapide (500 questions tirées) | **0** | 0 |

La recherche **seule**, 200 fois par longueur, sur les mêmes phrases :

| longueur | ancienne | rapide | facteur |
|---:|---:|---:|---:|
| 5 mots | 6.02 ms | 0.076 ms | ×79.0 |
| 20 mots | 6.54 ms | 0.102 ms | ×64.0 |
| 50 mots | 6.46 ms | 0.151 ms | ×42.7 |
| 100 mots | 6.79 ms | 0.171 ms | ×39.8 |

Soit **6.02 ms → 0.076 ms** à 5 mots et **6.79 ms → 0.171 ms** à 100 mots : quarante à quatre-vingts fois moins de temps, et un coût par mot qui passe de ~0,008 ms à ~0,001 ms.

## 6. F4 — le juge, et son verdict

| juge | seuil | mesure après | verdict |
|---|---|---|---|
| temps du système, 5 → 100 mots | constant ± 20 % | 0.2 → 0.4 ms (×2.00) | **NON tenu** |
| temps de la réponse complète (système + relais) | constant ± 20 % | 2.94 → 3.24 s (+10.4 %) | tenu |
| recherche seule | ne pas régresser | 0.076 → 0.171 ms | tenu (×40 à ×79 plus vite) |
| retrouvaille S27 | ≥ 142/149 | 142/149 | tenu |
| type S28 | 3 280/3 280 | 3 280/3 280 | tenu |
| requêtes pour une longue question tapée | 1 maximum | 1 | tenu |
| appels pour cette question | 1 maximum | 1 | tenu |
| même question posée deux fois | 1 appel au total | 1 (2ᵉ servie du cache, 0 ms) | tenu |

**Le juge de temps sur le chemin du système n'est pas tenu, et il est publié tel quel.** Après correction, le système passe de 0,2 à 0,4 ms entre 5 et 100 mots : un facteur 2 sur **200 microsecondes**. Ce qui reste n'est pas la recherche (0,076 → 0,171 ms, mesurée à part) mais la **lecture de la question** — expressions régulières du type, découpage, clé exacte — qui est, par nature, proportionnelle au nombre de mots. Un juge en ratio relatif n'a pas de sens sous la milliseconde ; c'est un défaut du juge, pas de la correction, et il est écrit ici plutôt que corrigé après coup.

Ce que le client ressent, lui, est constant : **2.94 s à 5 mots, 3.24 s à 100 mots (+10.4 %)**.

## 7. F5 — la re-mesure après, côte à côte

| longueur | système avant | système après | relais avant | relais après | réponse avant | réponse après |
|---:|---:|---:|---:|---:|---:|---:|
| 5 mots | 1.2 ms | 0.2 ms | 3294.4 ms | 2937.2 ms | 3.30 s | 2.94 s |
| 20 mots | 1.3 ms | 0.2 ms | 3388.3 ms | 3064.5 ms | 3.39 s | 3.06 s |
| 50 mots | 1.6 ms | 0.3 ms | 3347.6 ms | 3003.3 ms | 3.35 s | 3.00 s |
| 100 mots | 1.9 ms | 0.4 ms | 3450.6 ms | 3241.7 ms | 3.45 s | 3.24 s |

| longueur | requêtes naïf | attente naïf | requêtes corrigé | attente corrigé |
|---:|---:|---:|---:|---:|
| 5 mots | 32 | 94.0 s | 1 | 2.9 s |
| 20 mots | 140 | 429.0 s | 1 | 3.1 s |
| 50 mots | 365 | 1096.2 s | 1 | 3.0 s |
| 100 mots | 825 | 2674.4 s | 1 | 3.2 s |

```
attente perçue après correction (barres proportionnelles, max 3.2 s)
    5 mots      2.9 s  ####################################
   20 mots      3.1 s  #######################################
   50 mots      3.0 s  ######################################
  100 mots      3.2 s  ########################################
```

### Le test du commanditaire, rejoué

Phrase de **62 mots / 391 caractères**, tapée **lettre par lettre** à 15 ms par caractère, sur le serveur réel (port 8767, professeur vivant) :

| | avant | après |
|---|---:|---:|
| requêtes envoyées | **391** | **1** (0 pendant la frappe, 1 après 800 ms) |
| appels au professeur | 0 (serveur compteur) | **1** |
| origine affichée | — | **RELAIS** (`relais-vivant`) |
| phrase affichée | fragment courant | **391 caractères, entière** |
| la même question, une deuxième fois | — | **0 appel**, 0 ms, « servie du cache » |

Et une addition, tapée lettre par lettre (l'ancien défaut était de répondre au premier « Q ») : **1 requête, 0 appel, origine REGLE, réponse 1023**, phrase entière affichée.

Captures : `mycelia/data/lab/s29/capture-avant.png` (front naïf : 391 cartes, une par caractère) et `mycelia/data/lab/s29/capture-apres.png` (front corrigé : deux cartes, la phrase entière, « servie du cache — 0 appel »).

## 8. Les contrôles

- `data/genome.pt` : **intact**, md5 `ffa53e100c1d4f642a0290517d99f856` ;
- `mycelia/brain.py` : **non touché** (`git diff` vide) ;
- zéro `strict=False` ajouté ; témoin intact ; **1 thread** et graines fixes partout ;
- `test_chain` : **12/12 contrats passés** (35,7 s) ;
- les appels : 38 publiés pour S29, consommés dans les phases ci-dessus.

## 9. Loi candidate

> **Loi 24 — Une réponse qui part avant la fin de la question est une réponse à une question qui n'a pas été posée.**
>
> Le front envoie quand la phrase est finie — ponctuation, 800 ms de silence, ou décision explicite de l'envoyeur — et affiche la phrase envoyée entière. Un système qui répond à chaque lettre ne répond pas plus vite : il répond à autre chose, et il fait payer chaque fragment.

## 10. Fichiers

- `scripts/lab/s29_juges.py` — les juges et le volume, publiés avant la mesure ;
- `scripts/lab/s29_mesure.py` — F1/F5 : latence système + relais, courbe de la recherche seule ;
- `scripts/lab/s29_recherche.py` — F3 : listes inversées, cache, validation d'égalité ;
- `scripts/lab/s29_front.py` — la latence perçue (file d'attente) avant/après ;
- `scripts/lab/s29_chat.py` — F2 : le front (debounce, ponctuation, Forcer, phrase entière) ;
- `scripts/lab/s29_rapport.py` — ce rapport ;
- `data/lab/s29/` — `juges.json`, `volume.json`, `avant-s29_latence.json`, `apres-s29_latence_apres_bis.json`, `recherche.json`, `recherche-courbe.json`, `front-avant.json`, `front-apres.json`, `chat.log`, `compteur.log` ;
- `data/lab/s28/defauts-instrument.json` — défauts **7** et **8** ajoutés avec leurs deux chiffres ;
- `data/lab/LOIS-NUMENIA.md` — loi 24 (le fichier en compte 25).

