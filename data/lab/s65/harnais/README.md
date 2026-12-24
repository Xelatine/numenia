# S65 — harnais visuel conservé (Partie E)

Le harnais qui a piloté la vraie fenêtre Tk de l'application Numenia pendant la Partie E est conservé ici pour la reproductibilité.

## Ce qu'il fait

- Lance la vraie fenêtre `ApplicationPC` (mode fenêtre, pas headless) d'une **copie bac à sable** du projet.
- Exécute une scène sur les widgets réels : invocation des boutons d'onglets (`Button.invoke`), sélection d'une ligne du Treeview et génération de `<<TreeviewSelect>>`, invocation du bouton réel « corriger la ligne ».
- Écrit le résultat de la scène dans un journal local.

## Ce qu'il ne fait pas

- Aucun clic souris OS physique : Windows a refusé l'activation foreground de la fenêtre (verrou sur HWND `0xa0d28`) et Tk n'accepte pas le clic/clavier background du pilote. La limite est publiée dans `e_visuel.json` et dans le rapport (§3.0, contrôle E1-06 en DETTE de méthode).
- Aucune écriture dans le projet original : la copie bac à sable est dans le dossier temporaire système et a été supprimée après les captures.

## Reproduction

1. Copier dans un dossier temporaire `BAC_A_SABLE` : `scripts/`, `configs/`, `data/constructeur/`, `data/lab/s64/`, `data/lab/s62/`, `data/lab/s61/`, `data/oeuvres/`, et `data/lab/s40/core/identity_eval.json`.
2. Copier `scene_visuelle.py` dans `BAC_A_SABLE/scripts/`.
3. Lancer avec l'interpréteur du projet :

   ```bash
   .venv/Scripts/python.exe <BAC_A_SABLE>/scripts/scene_visuelle.py constructeur_apres C:/Temp/s65_scene.log
   ```

4. Capturer la fenêtre avec l'outil de capture de fenêtre (PNG), lire l'image et le journal. Les captures publiées sont dans `data/lab/s65/preuves_visuelles/` ; les observations sont dans `data/lab/s65/e_visuel.json`.

Scènes disponibles : `organes`, `objectifs`, `fusion`, `journal`, `api`, `parler`, `mouvements`, `constructeur`, `constructeur_apres`.

Note : toutes les captures ont été prises sur une copie bac à sable aux données identiques à l'original (l'original n'a jamais été modifié). Les captures 01 à 08 montrent les écrans de l'application réelle lancée dans le bac à sable ; la capture 09 et le journal de correction proviennent de la scène `constructeur_apres`. La copie n'a pas été conservée ; le script et cette procédure permettent de la refaire à l'identique.
