# PROTOCOLE DE FUSION — S38

**Décision :** P-T1 option B, fusion sandbox.
**Principe :** une conversation ne touche jamais l'original. Elle travaille sur une copie en mémoire ; à la fin, le commanditaire verdict. La fusion ne transfère que le **delta étiqueté**, jamais des poids anonymes.

---

## a. Duplication sandbox

Chaque conversation duplique le cerveau en mémoire : le cortex est cloné, la mémoire de base est copiée, et la copie reçoit un identifiant de session. **L'original ne bouge jamais pendant l'échange.** Aucune écriture de poids du cortex, aucun ajout à la mémoire de base avant le verdict.

## b. Apprentissage local et étiquette

La copie apprend par **écriture locale B3** : au plus 64 connexions par conversation, chacune avec un sujet, une relation, une valeur et une question de rappel. Chaque connexion nouvelle reçoit exactement l'étiquette :

```text
appris en conversation du [date], avec le commanditaire, sujet : [sujet]
```

L'étiquette est un champ de la connexion, pas un commentaire. Une connexion sans étiquette valide est refusée avant tout transfert. C'est la loi 9 : le savoir transféré reste traçable.

## c. Verdict du commanditaire

En fin de conversation, le système **propose** la fusion : nombre de connexions, étiquettes, résultats du prétest. Il attend un **oui ou un non explicite**. Aucun délai, aucune minuterie, aucun défaut implicite ne vaut accord. `commit("peut-être")` lève une erreur et ne transfère rien.

## d. Transfert du delta seulement

La fusion transfère **uniquement** les connexions nouvellement écrites de la copie vers l'original. Chaque connexion garde son étiquette, sa date, son sujet et son identifiant de session. Le noyau sparse, ses paramètres, son génome et la porte d'identité (`self.json`) sont **intouchés**. Aucune connexion de base n'est réécrite ; les doublons sont refusés.

## e. Prétest automatique et refus

**Avant validation**, le système vérifie :

1. plancher d'identité **1 418 / 1 418** (tokeniseur) ;
2. rappel des faits appris : chaque nouvelle connexion doit être retrouvée, valeur et étiquette identiques ;
3. étiquettes intactes et valides ;
4. hash de la base et hash d'identité inchangés avant transfert ;
5. delta ≤ 64.

Si un seul test échoue : **fusion REFUSÉE automatiquement**, zéro connexion transférée, original intact, copie détruite, défaut noté dans `data/lab/s38/defauts-instrument.json` et entrée `refusee_automatiquement` dans le journal. Le commanditaire ne peut pas forcer une fusion qui échoue au prétest.

## f. Destruction de la copie

Après une fusion réussie, la copie sandbox est détruite : le cortex cloné, la mémoire locale et l'entrée de session sont libérés. Une copie refusée est détruite pour la même raison : aucun savoir non verdicté ne reste en mémoire.

## g. Interdit absolu : les poids externes

**Aucune fusion de poids des 10 IA externes.** Les raisons sont techniques et non négociables :

- **dissolution de la traçabilité** : un poids fondu ne dit plus d'où il vient ; une connexion étiquetée, si ;
- **absence de filtre** : on ne peut pas vérifier ce qu'un tenseur anonyme a appris ;
- **licences** : les poids externes ont leurs conditions, la mémoire étiquetée reste locale.

La **retranscription** — apprendre un fait explicite, le nommer, l'étiqueter — reste le seul chemin externe autorisé. Le cortex est entraîné localement ; aucun octet de poids n'est téléchargé.

---

## Format du journal

`data/lab/journal-fusions.json` contient une entrée par tentative :

```json
{
  "id": "fusion:...",
  "date": "...",
  "verdict_commanditaire": "oui|non",
  "delta_propose": 3,
  "nb_connexions_transferees": 3,
  "tests_avant": {"plancher_1418": {"tenu": true}, "rappel": {"justes": 3}},
  "budget": {"declare_ms": 2000, "mesure_ms": 12.4},
  "statut": "fusionnee|refusee_automatiquement|refusee_par_commanditaire",
  "original_intact": true,
  "sandbox_detruit": true
}
```

Chaque entrée porte son budget déclaré et mesuré. Aucun total agrégé.
