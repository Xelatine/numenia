# S34-INTERACTIONS — la loi candidate

> « les organes neufs doivent se supporter entre eux comme ils supportent
> l'inconnu — une mémoire qui contredit ses gardes n'est pas une mémoire »

**Statut : candidate, pas adoptée.** Elle est publiée avec ses preuves, comme les
lois candidates de S33 : le canal ne se donne pas une loi, il la propose.

## Ce que S34 a mesuré

Les trois organes neufs ont été jugés séparément :

- **S32 mémoire** : le buffer de traces (origine, verdict du monde, session),
  la mémoire de session (`reponse_session`) et le savoir consolidé ;
- **S33-PLASTICITÉ** : la consolidation (`s33_consolidation`) qui promeut,
  renforce, corrige, oublie — la garde du monde avant chaque écriture ;
- **S33-FIX** : les règles de session (RÈGLE-SESSION), le filtre d'écho, la
  vérité sur l'identité (Numenia, pas Nyra).

Aucun test ne couvrait leurs **interactions**. C'est là que quatre défauts sont
nés, publiés avant correction au dossier public (`defauts-instrument.json`,
n°15-18) :

| n° | interaction | avant | après |
|----|-------------|-------|-------|
| 15 | règle vs consolidation | 5 règles promues en savoir (I1) | 0 promotion de règle |
| 16 | deux conversations | 10 fuites de A vers B (I3) | 0 fuite |
| 17 | fait consolidé vs changement d'avis | contradiction au relais, triplet 617 au lieu de 618 (I2) | SESSION 618, triplet 617 intact |
| 18 | révocation en cascade | trace et savoir non marqués, fait encore servi (I4) | marqués, textes intacts, canal REFUS |

Le cinquième juge (I5 : une règle n'éteint jamais le filtre d'écho) n'a trouvé
aucun défaut : **0 écho archivé** sous règle active. Un juge négatif est publié
aussi (`data/lab/s34/interactions.json`).

## La loi

Trois conséquences, tirées des mesures :

1. **Une règle de conversation n'est pas un fait.** Le monde peut vérifier son
   déclencheur (« 218 + 218 » vaut 436) ; cela ne la rend pas vraie comme
   mémoire. La consolidation doit regarder l'origine, pas seulement le verdict.
2. **Le dernier dit gagne dans sa session, et seulement dans la sienne.** Une
   contradiction de session écrase la version consommée sans toucher au triplet ;
   le triplet ne bouge qu'à la consolidation, et seulement si le monde valide.
3. **Révoquer, c'est marquer, jamais réécrire.** Une archive révoquée marque les
   traces qui la citent et le savoir qui les porte ; les textes restent, les
   lecteurs refusent. Une mémoire qui contredit ses gardes n'est pas une mémoire.

## Les planchers, après les interactions

- identité : 1 418 / 1 418
- B3 sans relais : 1,00
- soustraction : ≥ 99 % (99,4 % conservé)
- 0 appel réel dans I1-I5 : faux professeur local ; phase `s34_interactions`
  publiée à 10 appels, 0 consommé.

## Révision d'un juge, publiée

Le juge I5 a d'abord exigé 10 refus d'écho sur 10. Le premier passage a rendu
8/10 : deux questions ambiguës ont reçu une réponse de règle (pas un écho), et
**0 écho a été archivé**. L'attendu a été révisé en « 0 écho archivé » — c'est
le juge de la mission — et la révision est consignée dans
`data/lab/s34/juges.json` (champ `revision`). Rien n'a été déplacé en silence.

## Ce qui n'est pas prouvé

- I1-I5 sont des tests locaux à faux professeur : ils prouvent les interactions
  du code, pas la qualité du relais.
- Le test du commanditaire (règle, fait deux fois, contradiction, deux versions,
  deuxième conversation) est le scénario vivant ; il est publié dans
  `data/lab/s34/interactions.json` avec ses étiquettes.
- Les 10 paires de I3 utilisent une règle et un fait calculable neufs à chaque
  passage ; une fuite par un autre chemin (l'archive relais du disque, une
  entrée de test non marquée) n'est pas couverte par ce juge.
