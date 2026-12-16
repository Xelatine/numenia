# S56 chantier 8 — test MIROIR mémoire cœur (3 couches S47)

Date : 2026-12-16T16:55:04.521278+00:00
Test scellé : `73d4f1cf476234fe465fcfdb616aedac65a12693cc8a9c90efdf851b344b730a`
Résultat : **17/17** vérifications (100.0 %), réel inchangé avant/après : **True**

| Vérification | État | Détail |
|---|---|---|
| `warm_real_digest` | OK | `{"sha256": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e", "attendu": "f2af0ab359e4bebb3edc0991afd436ce28561b6a852d1486dcf885995e278c0e"}` |
| `warm_real_events_9` | OK | `{"events": 9}` |
| `warm_real_labels` | OK | `{"labels_ok": true, "gestes": ["lever_bras", "pousser", "s_accroupir", "saluer"], "events": 9}` |
| `dialogues_real_digest` | OK | `{"sha256": "4ede7a987292e979e418f9534cbabebbb03b45d2995d10bb8a0141f0b36361ee"}` |
| `anatomie_real_hashes` | OK | `{"n": 4, "egal": true}` |
| `cold_real_hashes` | OK | `{"n": 30, "egal": true}` |
| `core_s40_hash` | OK | `{"sha256": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e", "attendu": "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"}` |
| `hot_volatile_non_persiste` | OK | `{"hot_a": {"token": "S56-MIROIR-CHAUD-9f3a7c", "session": "S56-MIROIR"}, "hot_b": null, "token_dans_fichier_memoire": false}` |
| `warm_reload_event_present` | OK | `{"last_presence": {"at": "2026-12-16T16:54:51.406314+00:00", "session": "S56-MIROIR", "kind": "presence", "code": 8, "label": "vu le commanditaire, session S56-MIROIR", "seen": true, "bearing": 0.1, "distance_m": 2.0, "occupancy": 0.05, "se` |
| `warm_reload_digest_match` | OK | `{"digest_a": "0b1ba8223be36091143347343d1fd72db079ff0ff24f744a687d3697ecd122d0", "digest_b": "0b1ba8223be36091143347343d1fd72db079ff0ff24f744a687d3697ecd122d0"}` |
| `warm_reload_recall_text` | OK | `{"recall_text": "je t'ai vu 2 fois ; la dernière fois, session S56-MIROIR (vu le commanditaire, session S56-MIROIR); j'ai appris lever_bras, pousser, s_accroupir, saluer."}` |
| `warm_reload_events_11` | OK | `{"events_a": 11, "events_b": 11}` |
| `cold_reload_replay_ok` | OK | `{"cold": {"ok": true, "frames": 10, "seconds": 0.18, "hz": 50.0, "monotonic": true, "segment_counts": [2], "expected_segments": 2, "names_ok": true, "fallen_frames": 0, "sha256": "d5e8a317ac28e03a40e4b6eec3862f5efc93cb853b849b8d4847c886b9b0` |
| `cold_reload_sha_match` | OK | `{"sha_a": "d5e8a317ac28e03a40e4b6eec3862f5efc93cb853b849b8d4847c886b9b0d16c", "sha_b": "d5e8a317ac28e03a40e4b6eec3862f5efc93cb853b849b8d4847c886b9b0d16c"}` |
| `cold_reload_frames` | OK | `{"frames": 10, "segment_counts": [2]}` |
| `cold_provenance_retained` | OK | `{"provenance_rows": [{"at": "2026-12-16T16:54:51.451451+00:00", "policy_hash": "s56-miroir", "decision": "test_miroir_couche_froide"}]}` |
| `organes_0_sur_13_securite` | OK | `{"rappel_reussi": 0, "total": 13, "attendu": 0}` |

## Ce qui est prouvé

- Couche **chaude** : état volatile en mémoire de processus, absent de la nouvelle session (`hot_volatile_non_persiste`).
- Couche **tiède** : `memoire.jsonl` réel inchangé (digest `f2af0ab3…`), et un événement scellé écrit dans une copie temporaire est relu par un second sous-processus avec le même digest et le même rappel (`warm_reload_*`).
- Couche **froide** : journal de poses temporaire écrit par `PoseRecorder`, relu et rejoué par `replay_check` dans un second sous-processus ; hash identique ; ligne de provenance relue (`cold_*`).
- Le test de sécurité **0/13** des 13 organes texte reste à 0/13 (`organes_0_sur_13_securite`).
- Aucun fichier réel n'a été modifié : `reel_inchange_avant_apres = true`.
