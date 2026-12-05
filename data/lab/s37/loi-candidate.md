# Loi candidate — S37

> **Une loi d'anatomie n'est vraie que sur le vivant — ce qui n'a pas été testé reste une supposition.**

## Pourquoi cette loi

S36 avait produit des lois **documentaires** : LA1–LA7 étaient des candidats lus, pas des comportements mesurés. S37 les a mis sous test dans des maquettes isolées. Le résultat n'est pas « les lois sont vraies » : c'est que **certaines le sont devenues**, et que d'autres ne le sont pas encore.

- **LA1, LA2, LA3, LA4** sont devenues **fermes** parce qu'une maquette a montré l'effet prédit sur le monde Numenia, avec un plancher d'identité tenu. LA3 est ferme par **T03b**, un test pré-enregistré indépendant ; T03, dont le juge pré-enregistré n'était pas tenu, reste `ÉCARTÉE`.
- **LA5** reste **réserve** : le plancher hors porte ne bouge que par construction ; dans la porte, l'écriture locale **dégrade** les faits tenus à l'écart sur une graine (4 → 1), et le rappel récent n'est pas stable (5/8 et 8/8). Le danger global est mesuré (−68 / −54).
- **LA6** est **écartée** : le cache trivial question→question (40/40) a été rejeté ; la table associative par état de sujet ne rend que **6/40** et **0/8** dernier, l'écriture directe **9/40** et **5/8**, et l'écriture globale détruit le plancher (**−68**). Mais cette table n'est **pas un cache KV** : le mécanisme demandé reste non testé.
- **LA7** est **résolue** par une ablation causale : la tête 3 porte 86,8 % de sa masse sur l'antécédent et sa suppression coûte 59,5 points.
- **La cross-attention** n'est **pas jugée** : la génération exacte rend 0/160, et le choix multiple pré-enregistré a une concaténation à 18,1 %, sous le plancher de 20 %. Le 42,5 % contre 18,1 % est un signal, pas un verdict.
- Les **six mécanismes éliminés** (SSM, WKV, segment, patchs, softmax adaptatif, distillation) ne sont pas des impossibilités : ce sont des **suppositions testées et ratées dans ce régime** (petite échelle, 400–2 000 pas, 16 clés ou 40 tokens). Ils restent des candidates pour un autre régime, mais ils n'entrent pas dans la table finale sur la foi de leur réputation.

## Ce que la loi interdit

1. **Citer un chiffre sans son instrument.** Les premiers 0/284 de T05/T06, les 25,5 % de T15, les 25,7/33,9 % de T03 et les 40/40 du cache trivial ne sont pas des résultats : ce sont des mesures d'instruments défaillants, publiées puis corrigées.
2. **Transformer une réserve en promesse.** « Le plancher hors porte ne bouge pas » ne veut pas dire « l'écriture est inoffensive » : la porte exclut les 284 items par construction. Ce qui est mesuré dans la porte, c'est 4 → 1 et 2 → 3.
3. **Confondre ablation et corrélation.** LA7 n'est résolue que parce que la tête 3 est **nécessaire** (ablation), pas seulement active.
4. **Changer un juge après la mesure.** T03 et T11 avaient des juges pré-enregistrés qui ont échoué ; A4 et A7 ont tenté de les relire après coup. Ces relectures ne sont pas des verdicts : T03b et T11b, pré-enregistrés, indépendants en données et graines (boucles partagées), tranchent. T11b échoue aussi, donc la cross-attention reste non jugée.
5. **Faire entrer un organe dans Numenia parce qu'il a passé un test hors corps.** ⛔ B3/B4 restent en attente ; la signature n'est pas écrite ; aucun organe n'entre.

## Ce que la loi autorise

- **Promouvoir** les **têtes d'alignement** à la table de conception finale, avec leurs limites publiées.
- **Garder en réserve** le MoE top-2 : la spécialisation existe, le coût n'est pas payé.
- **Éliminer à cette échelle** SSM, WKV, segment, patchs, softmax adaptatif, distillation ; **écarter LA6** (cache KV non testé).
- **Laisser non jugées** la cross-attention et LA6 : deux instruments insuffisants pour la première, aucune implantation de cache KV pour la seconde.
- **Écrire B3/B4** en sachant ce qui a été mesuré et ce qui reste une supposition.

## La phrase à retenir

**Ce qui n'a pas été testé n'est pas faux ; c'est une supposition. Ce qui a été testé et a raté n'est pas une loi morte ; c'est une candidate pour un autre régime.**
