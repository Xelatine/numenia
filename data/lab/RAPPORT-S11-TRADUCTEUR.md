# RAPPORT S11 — pourquoi le traduit répond à côté, et ce qui a été corrigé

*2026-11-25. Aucun `pip install`, aucun CDN, génome `ffa53e10…` intact,
identifiants `mycelia_*` inchangés, zéro `strict=False`. `test_chain` : 12/12.*

## Le symptôme, mis en chiffres

« La structure est logique mais ça n'a rien à voir avec ma question. » C'est
exact, et trois mesures le montrent :

1. **Le donneur n'est pas meilleur que son traduit.** Après `le chat dort`, le
   cerveau D donne `je 0,12 · il 0,10 · ma 0,07` ; le traduit donne
   `ma 0,09 · cette 0,08 · ce 0,08`. Les deux sont diffus (H 3,3–4,7 sur un
   maximum de 5,74) : le traducteur n'a pas perdu le savoir, **il n'y en avait
   pas**.
2. **La cible de Qwen était à 87 % inventée.** Le fichier `reponses_qwen.json`
   stocke 32 probabilités brutes qui somment à **0,104** (masse couverte du pas :
   0,1275). `BlackboxTeacher` répartissait les 0,896 restants uniformément sur
   les 280 autres symboles : le professeur devenait quasi uniforme
   (**H 5,65 / 5,74**) et l'élève apprenait surtout à l'être. La KL de 0,80
   mesurait cette ressemblance-là.
3. **L'élève ne fittait même pas son entraînement.** Top-3 sur les fenêtres de
   *train* : **5,5 %** (KL train 0,84 contre 0,80 en validation). Ce n'est pas du
   surapprentissage, c'est un sous-ajustement : 24 nœuds, 16 dimensions de
   lecture, 524 contextes, 312 sorties.

## Ce qui a été testé, une variable à la fois

| Essai | Ce qui change | Train top-3 | Val top-3 | KL val | Verdict |
|---|---|---|---|---|---|
| trad_Q (S9) | 24 nœuds / 220 arêtes / lecture 16 | 5,5 % | 6,0 % | 0,805 | référence |
| cible conditionnelle | division par la masse couverte | 6,2 % | 7,2 % | 3,93* | ❌ rejeté |
| **capacité** | **64 nœuds / 600 arêtes** | **44,0 %** | **40,4 %** | **0,594** | ✅ adopté |
| lecture élargie | + `read_width=64` | 40,7 % | 37,6 % | 0,671 | ❌ rejeté |
| fenêtre 32 au chat | contexte de conversation | — | — | — | b 40 %→60 %, d inchangé |

\* La KL conditionnelle n'est pas comparable à la KL brute : c'est une autre
cible, plus nette. Le modèle conditionnel était aussi **plus mauvais sur les
deux** (2,34 brut / 3,93 cond contre 0,81 / 2,57 pour l'ancien).

## Ce qui a été changé dans le code

- `scripts/lab/s11_interlocuteur.py` : entraînement paramétrable (nœuds, arêtes,
  largeur de lecture, cible), mesure **train ET validation**, sondes de
  conversation, et mesure sur le fichier **relu** (l'objet en mémoire après
  `restore_best` ne donnait pas les mêmes chiffres que le fichier sauvegardé).
- `scripts/lab/teacher.py` : option `cible="conditionnelle"` (dénominateur =
  masse couverte). **Le fichier, lui, reste brut** : la loi L1 est intacte, et
  le mode par défaut (`brute`) reproduit exactement l'ancien comportement.
- `scripts/lab/repaired_mycelia.py` : option `read_width` (tête de lecture
  élargie), désactivée par défaut. Les cerveaux existants se rechargent à
  l'identique (`read_width` absent ⇒ `dim`).
- `scripts/lab/chat_vivant.py` / `batterie_chat.py` : tag `trad_Q64`.
- Site : option « traduit Q64 — Qwen, 64 nœuds (top-3 40 %) ».

## Ce que la conversation montre encore

`il y a neuf` → **`école brille les soleil est fatigué. ce crie.`**
Le premier mot est maintenant un **nom** (`ours.` en top-3), plus un mot
grammatical : le modèle a appris la forme. Il n'a pas appris le **sens**, et il
ne peut pas : le corpus est fait de 1 000 phrases tirées au hasard
(`il y a neuf porte.`, `il y a neuf montagne.`, `il y a neuf loup.`…). Après
`il y a deux`, le corpus autorise cinq suites différentes ; la « bonne » réponse
n'existe pas, et le plafond du hasard est écrit dans la batterie (1/concurrence).

Qwen lui-même n'est pas plus sûr : sur `il y a neuf`, il met **2,5 %** sur
`dix`. Ce n'est pas un savoir qu'on peut distiller à 312 symboles, c'est un
frémissement.

## Conclusion honnête

- **Le traducteur était bien défaillant** : sa capacité (24 nœuds) et sa mesure
  (KL vers un professeur aplati) cachaient un élève qui n'apprenait rien.
  Corrigé : top-3 ×7, KL 0,59, et la KL mesure enfin quelque chose.
- **La relevance, elle, n'est pas un problème de traducteur.** Aucune
  amélioration du traduit ne fera répondre à une question un modèle dont le
  matériau ne contient aucune question. C'est la leçon S10, appliquée au texte :
  *le matériau, pas la machine*.
- Prochaine étape, si on veut un interlocuteur : un corpus **déterministe**
  (une chaîne de nombres, des paires question→réponse construites dans les 312
  mots) puis re-traduction par le même protocole. Le vérificateur de matériau
  S10 sait déjà dire si ce corpus vaut la peine avant de dépenser le receveur.
