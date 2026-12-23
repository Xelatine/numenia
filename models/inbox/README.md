# models/inbox/ — depot operateur S61

Deposer ici :
- un manifeste JSON decrivant l'IA (champs : slug, source_id ou dossier, domain, role, license, note),
- un dossier de poids local (safetensors / gguf / onnx / pytorch),
- ou un modele deja telecharge du catalogue (manifeste avec `dossier`).

Aucun telechargement : l'operateur depose, l'agent dissèque.
La boucle `scripts/numenia_loop.py --once --auto` traite chaque nouvel element.
