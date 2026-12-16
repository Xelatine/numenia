# X-VLA — fiche complète E/G/D/L/C (S56)

## Verdict du nouveau probe

Le dépôt `lerobot/xvla` (et `lerobot/xVLA`) reste en HTTP 401 : ce n'était pas le bon chemin.
Le dépôt officiel est public et disponible :

| Élément | Valeur |
|---|---|
| Dépôt principal | `2toINF/X-VLA-Pt` (Foundation Edition) |
| Révision | `c1c4a64a7e03ac5b95c468bf1578f3d03651b53b` |
| Licence | Apache-2.0 |
| Paramètres | 0,9 B (879 738 545 paramètres F32) |
| Taille | 3 519 068 172 octets (F32) ; ~1,8 Go en FP16 |
| Poids | `model.safetensors` SHA-256 `433acffc992f457b1737d35ae20f81a895521f38eadaf03c736b6c0b0af1c93e` |
| Variante LIBERO | `2toINF/X-VLA-Libero` (rév. `129e71460678b7236cee6fc9707f09d9fa0c3590`) |
| Miroir LeRobot | `lerobot/xvla-base` (rév. `cdb7964e4fe842935d671bfab5a5ebe00a96648c`) |
| Gated | non |
| Code | https://github.com/2toinf/X-VLA — papier arXiv:2510.10274 |

Le dépôt `2toINF/X-VLA-Pt` n'est pas gated et ne demande aucune acceptation de licence.
Il n'y a donc pas lieu de chercher un remplaçant : X-VLA est réparé par le bon nom de dépôt.

## Fiche E/G/D/L/C

| Critère | Note | Justification |
|---|---:|---|
| E — efficacité | 9/10 | LIBERO 98,1 ; CALVIN ABC-D 4,43 ; 0,9 B seulement. |
| G — généralité | 8/10 | Prompt-learning cross-embodiment ; variantes WidowX, Google Robot, LIBERO, CALVIN, RoboTwin2, SoftFold. |
| D — documentation | 8/10 | Papier arXiv, GitHub officiel, carte HF, collection HF, code d'évaluation et intégration LeRobot. |
| L — licence | 9/10 | Apache-2.0 (poids et code), usage commercial permis. |
| C — coût | 9/10 | 0,9 B ; 3,52 Go F32, ~1,8 Go FP16 ; pas de GGUF officiel listé. |

**Rôle catalogue : DIRECT.** Note globale : **8,6/10** (identique au catalogue S49).
**Statut S56 : disponible et vérifié par probe API.** Aucun poids n'a été téléchargé pendant S56
(sonde API uniquement) ; le manifeste des fichiers et le SHA-256 du poids sont dans `probe.json`.
