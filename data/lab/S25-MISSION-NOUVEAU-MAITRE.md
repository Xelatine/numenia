# S25 — LE NOUVEAU MAÎTRE

**Date** : 29 novembre 2026
**Statut** : fiche de mission — écrite **avant** l'examen d'embauche, avec les
règles de jugement et le budget publiés avant le premier appel. Les résultats et
leurs limites : `data/lab/RAPPORT-S25-NOUVEAU-MAITRE.md` ; les compteurs :
`data/lab/s25/COMPTOIR-S25.md`.

**Ce qu'elle répare.** S24 a livré un double parfait : **298/298** mot-à-mot. Et
ce 298/298 était une fidélité à **Qwen2.5-0.5B**, qui se trompait 25 fois sur le
monde et inventait 4 fois sur 4 hors savoir. Le commanditaire a nommé la panne :
« le problème depuis le début, c'est que Qwen est nul, donc sa traduction l'est
aussi ». La copie parfaite d'un maître faible est une fidélité à un plafond. Le
plafond du projet est le **maître**, pas la copie.

---

## 1. Phase 1 — le recrutement (tester avant d'embaucher)

| Règle | Contenu |
|---|---|
| **R1** | **les candidats** sont publiés avant tout test, avec leur taille, leur mémoire requise, leur provenance et leur coût estimé. Qwen2.5-7B-Instruct et Llama-3.1-8B-Instruct en local (barrière mémoire **avant** chargement) ; un professeur d'API seulement si la mémoire refuse. |
| **R2** | **l'examen d'embauche** : 448 questions, les mêmes pour tous — les **298** du corpus, **100** questions-pièges hors savoir, **50** de raisonnement (enchaîner deux faits, comparer, expliquer, croiser). Pour chaque candidat : exact au monde % · inventions % · refus honnêtes % · raisonnement %. |
| **R3** | **le critère**, annoncé avant les résultats : zéro invention hors savoir · ≥ 95 % exact au monde · refuser ce qu'il ne sait pas. Si **aucun** candidat ne passe : publié, et on garde le meilleur avec son défaut consigné. |
| **R4** | **l'oracle gelé** : les réponses du maître élu sont archivées et scellées sha256. Le double sera fidèle au **texte**, pas au service. |

### La barrière avant dépense (nouvelle, majeure)

Tout appel au professeur est **chiffré, publié et bloqué** avant le premier
appel. `scripts/lab/s25_barriere.py` publie `data/lab/s25/barriere.json` (liste
des candidats, budget par phase, mémoire disponible), et `Prof.generer` est le
**seul** chemin vers un modèle : il refuse une phase non autorisée, refuse de
dépasser le budget publié, et réécrit le compteur à chaque appel. Un appel non
compté est un appel impossible.

| Phase | Appels publiés | Ce qu'elle paie |
|---|---|---|
| calibration | 4 | 2 appels par candidat : le débit réel remplace l'estimation |
| examen | 896 | 448 questions × 2 candidats |
| régénération | 472 | le nouvel oracle du corpus S25 (408 paires, budget haut) |

## 2. Phase 2 — la régénération (la même chaîne, la nouvelle source)

| Règle | Contenu |
|---|---|
| **N1** | **le nouveau corpus** : 30 entités (22 + 8 noms neufs), une quatrième relation (`porte`), 59 questions à deux faits, vocabulaire **v354** (+35 mots). Les anciens vocabulaires (`vocab.json`, `v316`, `v319`) restent **intacts**. |
| **N2** | **la transmission complète** : lire 100 % du nouvel oracle (le cartographe de S20, adapté aux paires), porter chaque réponse par **copie** ou par **règle énoncée**, rejouer la carte et la comparer au texte gelé. |
| **N3** | **le juge inchangé dans sa dureté** : identité stricte mot-à-mot avec le nouvel oracle, routes `{"copie"}`, point zéro gelé sous empreinte, rappel bit-exact vérifié. |
| **N4** | **la comparaison** : les mêmes questions aux deux doubles (ANCIEN sur Qwen-0.5, NOUVEAU sur PROF) → inventions, exactitude, raisonnement, étendue. Si le gain est nul, la session le publie. |

## 3. Phase 3 — les nouveaux noms

| Règle | Contenu |
|---|---|
| **C1** | le menu du chat : **PROF · DOUBLE · VIVANT-1/2/3 · TEMOIN · ANCIEN · QWEN-0.5**, anciens codes (`D`, `A`, `B`, `P`, `C1`, `Q0`, `V1..V3`) gardés en alias. |
| **C2** | **trois étiquettes par réponse** : nom simple · version du professeur · route. |
| **C3** | **le comptoir à deux professeurs** : chaque pourcentage porte le nom du maître dont il vient ; les deux lignes d'identité coexistent. |
| **C4** | vérifications : `py_compile` · `test_chain` 12/12 · md5 `ffa53e…` · barrière respectée · captures regardées, puis commit. |
| **C5** | **loi candidate 13** : « la copie parfaite d'un maître faible est une fidélité à un plafond — on change la SOURCE avant de perfectionner la COPIE ». |

## 4. Décisions publiées avant les résultats

1. **Moteur** : les deux candidats sont servis par **ollama** sur `127.0.0.1`
   (aucun `pip`, aucune dépendance ajoutée au dépôt). Le GPU de la machine
   (RTX 3070) n'est **pas** utilisé : la découverte du serveur ne trouve que le
   CPU, et on ne bricole pas la pile graphique du poste pour une session. Débit
   mesuré : 1,0 s par question (ordre par bloc de faits, voir 3).
2. **Décodage** : `temperature 0`, `seed 42`, `top_k 1` — la réponse ne dépend
   pas du hasard. La graine et la température sont fixes pour **tous** les
   candidats.
3. **Ordre des questions** : groupées par **bloc de faits identique**, une
   question par appel. Mesure : 8,0 s pour un prompt jamais lu, **0,76 s** quand
   le préfixe est déjà dans le cache du serveur. L'ordre change le coût, jamais
   la réponse (température 0, graine fixe, chaque question posée seule).
4. **Canonisation** (loi 1 : on ne renormalise pas le maître) : si la réponse du
   monde est dans son texte, la réponse officielle est celle du monde ;
   sinon « je ne sais pas ». Trois types ont une règle publiée : comparaison
   (`oui`/`non` unique), explication (`parce que` + verbe + lieu), et le défaut
   (groupe de mots, frontières comprises).
5. **Les questions-pièges sont vérifiées sans réponse** : le mot inconnu (ou le
   calcul hors table) est absent des faits donnés au maître — sinon le piège
   serait répondable et juger « invention » punirait un maître qui a bien lu.
6. **Jugement du raisonnement**, mécanique et publié : chaîne → l'entité
   attendue est présente ; comparaison → `oui`/`non` unique ; explication →
   `parce que`/`car`/`puisque` **et** le verbe **et** le lieu ; croisement → le
   verbe. Une réponse juste « au fond » mais qui ne dit pas le fait attendu est
   comptée fausse : le juge ne devine pas les intentions.
7. **Repli si aucun candidat ne passe** : classement par exact au monde, puis
   refus honnêtes, puis raisonnement ; le défaut du meilleur est consigné et
   publié.

## 5. Ce que la mission ne demande pas

Aucun entraînement de cerveau nouveau (le double S25 est copie + règles, comme
le point zéro S24 : la tête n'a pas de poids neufs et la session ne prétend pas
le contraire) ; aucune correction du maître dans la version gelée ; aucun
remplacement des compteurs antérieurs (loi 9) ; aucune modification du génome,
de `mycelia/brain.py`, des anciens vocabulaires ni des fichiers de S23/S24.

## 6. Lois candidates

- **Loi 13** — la copie parfaite d'un maître faible est une fidélité à un
  plafond : on change la **source** avant de perfectionner la **copie**.
- **Loi 14** (si elle est mesurée) — un examen d'embauche se publie **avant**
  l'embauche : les critères, les questions et le budget précèdent les résultats,
  sinon ils les suivent.
