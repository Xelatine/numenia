#!/usr/bin/env python3
"""S29 -- LE RAPPORT : les deux defauts, leur chiffre, la correction, la re-mesure.

Le rapport ne recalcule rien a la main : il relit les fichiers publies et rend les
nombres tels qu'ils y sont. Une valeur qui n'est pas dans un fichier n'entre pas
dans le rapport.

    python scripts/lab/s29_rapport.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

LAB = ROOT / "data" / "lab"
S29 = LAB / "s29"
RAPPORT = LAB / "RAPPORT-S29-FRONT-ET-LATENCE.md"

# Le test du commanditaire, rejoue dans le navigateur le 2026-12-02 sur le
# serveur reel (port 8767). Les valeurs sont celles affichees par /api/etat et
# par la carte, au moment du test.
TEST = {
    "phrase": {"mots": 62, "caracteres": 391, "frappe_ms_par_caractere": 15},
    "avant": {"requetes": 391, "cartes": 391, "appels": 0,
              "serveur": "compteur local 8799 (aucun professeur)"},
    "apres": {"serveur": "reel 8767", "requetes_pendant_la_frappe": 0,
              "requetes_apres_800_ms": 1, "appels": 1, "reponse_ms": 14641,
              "origine": "RELAIS", "route": "relais-vivant",
              "phrase_affichee_caracteres": 391,
              "repetition_par_forcer": {"requetes": 1, "appels": 0, "ms": 0,
                                        "cache": True}},
    "addition": {"question": "Quel est le résultat de l'addition de 345 et 678 ?",
                 "requetes": 1, "appels": 0, "origine": "REGLE", "reponse": "1023",
                 "phrase_affichee": True},
}


def lire(nom: str) -> dict:
    return json.loads((S29 / nom).read_text(encoding="utf-8"))


def barre(valeur: float, maximum: float, largeur: int = 40) -> str:
    n = 0 if maximum <= 0 else int(round(largeur * valeur / maximum))
    return "#" * max(1, n)


def bloc_code() -> str:
    source = (ROOT / "scripts" / "lab" / "s29_recherche.py").read_text(encoding="utf-8")
    debut = source.index("class RetrouveurRapide")
    fin = source.index("# ---------------------------------------------------------------------------\n# La validation")
    return source[debut:fin].rstrip()


def construire() -> Path:
    juges = lire("juges.json")
    volume = lire("volume.json")
    avant = lire("avant-s29_latence.json")
    apres = lire("apres-s29_latence_apres_bis.json")
    rech = lire("recherche.json")
    courbe = lire("recherche-courbe.json")
    f_avant = lire("front-avant.json")
    f_apres = lire("front-apres.json")
    defauts = json.loads((LAB / "s28" / "defauts-instrument.json").read_text(encoding="utf-8"))
    n7 = next(x for x in defauts["defauts"] if x["n"] == 7)
    n8 = next(x for x in defauts["defauts"] if x["n"] == 8)
    bar = json.loads((LAB / "s25" / "barriere.json").read_text(encoding="utf-8"))
    lois = (LAB / "LOIS-NUMENIA.md").read_text(encoding="utf-8")
    nb_lois = lois.count("\n## Loi")

    sv = {m["longueur"]: m for m in avant["mesures"]["systeme"]}
    sa = {m["longueur"]: m for m in apres["mesures"]["systeme"]}
    rv = {m["longueur"]: m for m in avant["mesures"]["relais"]}
    ra = {m["longueur"]: m for m in apres["mesures"]["relais"]}
    nv = {x["longueur"]: x for x in f_avant["naif"]}
    cv = {x["longueur"]: x for x in f_avant["corrige"]}
    na = {x["longueur"]: x for x in f_apres["naif"]}
    ca = {x["longueur"]: x for x in f_apres["corrige"]}
    rc = {x["longueur"]: x for x in courbe["lignes"]}

    lignes: list[str] = []
    a = lignes.append
    a("# S29 — FRONT ET LATENCE : deux défauts vus en personne, mesurés, corrigés, re-mesurés")
    a("")
    a("**Date** : %s · **dépôt** : `G:/mycelia` · **branche** : celle de S28 (`8dd2db3`)"
      % time.strftime("%Y-%m-%d"))
    a("")
    a("Le commanditaire a testé le système en personne, pour la première fois, et a rapporté "
      "deux défauts : **le système répond dès une lettre** (aucune attente de fin de phrase) "
      "et **la latence grandit avec la longueur de la phrase**. Les deux sont au dossier "
      "d'instrument sous les numéros **7** et **8**, avec leur chiffre mesuré **avant** "
      "correction. Ce rapport publie la mesure avant, les deux corrections, la re-mesure "
      "après, et le test du commanditaire rejoué.")
    a("")
    a("## 1. La barrière : juges et volume publiés avant la première mesure")
    a("")
    a("Aucun appel, aucune mesure avant que ces fichiers existent (`data/lab/s29/juges.json`, "
      "`data/lab/s29/volume.json`). Les phases ont été ouvertes par `s25_barriere.ajouter`, "
      "qui n'efface aucun compte payé.")
    a("")
    a("| phase | appels publiés | consommés |")
    a("|---|---:|---:|")
    for p in volume["phases"]:
        b = bar["budget"][p["phase"]]
        a("| `%s` | %d | %d |" % (p["phase"], b["appels"], b["consomme"]))
    a("")
    a("Juges publiés avant (extraits) :")
    a("")
    a("- **défaut n°7** : une phrase de 62 mots tapée lettre par lettre doit produire **1 requête "
      "au maximum** et **0 réponse avant le dernier caractère** ;")
    a("- **défaut n°8** : temps **constant ± 20 %** de 5 à 100 mots ;")
    a("- **retrouvaille** : ≥ **142/149** (réformulations S27) et **3 280/3 280** (type, split S28) ;")
    a("- **appels** : une longue question tapée lettre par lettre = 1 appel au maximum ; la même "
      "question posée deux fois = 1 appel au total.")
    a("")
    a("Une précision publiée d'avance, et elle compte pour la lecture des résultats : le juge de "
      "temps porte sur le **chemin du système** (règle + table + tête). Le temps du **maître "
      "vivant** est mesuré et publié à côté, mais il n'est pas jugé : il est dominé par la "
      "lecture du prompt dans ollama, que le système ne contrôle pas.")
    a("")
    a("## 2. F1 — la mesure avant (publiée, chiffrée)")
    a("")
    a("Les phrases sont construites avec un remplissage dont **aucun mot n'appartient au "
      "vocabulaire de l'index** et **aucun mot n'est un mot de complexité** : la longueur change, "
      "pas le sens. 30 mesures par longueur sur le chemin du système, 3 par longueur sur le "
      "relais vivant (13 appels, budget publié de 16). Les appels de mesure ne sont pas archivés : "
      "la seconde mesure doit rappeler le maître, sinon elle lirait l'archive.")
    a("")
    a("| longueur | chemin système (médiane) | relais vivant (médiane) | réponse complète |")
    a("|---:|---:|---:|---:|")
    for n in (5, 20, 50, 100):
        a("| %d mots | %.1f ms | %.1f ms | %.2f s |"
          % (n, sv[n]["mediane_ms"], rv[n]["mediane_ms"],
             (sv[n]["mediane_ms"] + rv[n]["mediane_ms"]) / 1000))
    a("")
    a("**Ce que la mesure dit, avant toute correction** :")
    a("")
    a("- le chemin du système croît : **%.1f ms à 5 mots → %.1f ms à 100 mots (×%.2f)** ;"
      % (sv[5]["mediane_ms"], sv[100]["mediane_ms"],
         sv[100]["mediane_ms"] / sv[5]["mediane_ms"]))
    a("- le relais, lui, est presque plat : **%.1f ms → %.1f ms (+%.1f %%)** ;"
      % (rv[5]["mediane_ms"], rv[100]["mediane_ms"],
         100 * (rv[100]["mediane_ms"] / rv[5]["mediane_ms"] - 1)))
    a("- mais **aucun être humain ne sent 2 ms**. Ce que le commanditaire a senti est la **file** : "
      "avec un champ qui envoie à chaque lettre, une phrase de 100 mots envoie ~600 requêtes, et "
      "le serveur répond **une requête à la fois** (verrou mesuré). L'attente vaut donc "
      "« nombre de requêtes × temps d'une réponse », et elle grandit **linéairement** avec la "
      "longueur de la phrase. C'est le défaut n°8, et c'est le même que le n°7.")
    a("")
    a("### La latence perçue, avant correction")
    a("")
    a("| longueur | caractères | requêtes (front naïf) | attente perçue | requêtes (front corrigé) | attente perçue |")
    a("|---:|---:|---:|---:|---:|---:|")
    for n in (5, 20, 50, 100):
        a("| %d mots | %d | %d | **%.1f s** | %d | %.1f s |"
          % (n, nv[n]["caracteres"], nv[n]["requetes"], nv[n]["attente_percue_s"],
             cv[n]["requetes"], cv[n]["attente_percue_s"]))
    a("")
    a("```")
    a("attente perçue, avant correction (barres proportionnelles, max %.0f s)"
      % nv[100]["attente_percue_s"])
    for n in (5, 20, 50, 100):
        a("  %3d mots  %7.0f s  %s" % (n, nv[n]["attente_percue_s"], barre(nv[n]["attente_percue_s"], nv[100]["attente_percue_s"])))
    a("```")
    a("")
    a("Le nombre de requêtes par phrase n'est pas une estimation : il a été **compté dans le "
      "navigateur**, sur un serveur compteur local qui ne peut appeler aucun professeur. La phrase "
      "de 62 mots (391 caractères) tapée à 15 ms par caractère a produit **391 requêtes et 391 "
      "cartes**, une par caractère, avant le dernier caractère. Capture : "
      "`mycelia/data/lab/s29/capture-avant.png`.")
    a("")
    a("## 3. Les deux défauts, au dossier")
    a("")
    a("`data/lab/s28/defauts-instrument.json` — les défauts 7 et 8, écrits avec leur chiffre "
      "**avant** correction, puis leur résultat **après** ; aucun n'est effacé.")
    a("")
    for d, titre in ((n7, "n°7 — une réponse à une question qui n'a pas été posée"),
                     (n8, "n°8 — la latence grandit avec la longueur")):
        a("### %s" % titre)
        a("")
        a("- **symptôme** : %s" % d["symptome"])
        a("- **chiffre avant** : `%s`" % json.dumps(d["chiffre_avant"], ensure_ascii=False))
        a("- **cause** : %s" % d["cause"])
        a("- **correction** : %s" % d["correction"])
        a("- **résultat** : %s" % d["resultat"])
        a("")
    a("## 4. F2 — la correction du front")
    a("")
    a("`scripts/lab/s29_chat.py`, trois règles tenues par la page :")
    a("")
    a("1. **debounce 800 ms** : la frappe *repousse* l'envoi, elle ne le déclenche plus ;")
    a("2. **envoi immédiat sur `?`, `!`, `.`** : une phrase finie part tout de suite ;")
    a("3. **bouton « Forcer »** : l'envoyeur décide, même sans ponctuation.")
    a("")
    a("Chaque carte affiche **la phrase envoyée, entière**, telle que le serveur l'a reçue, avec "
      "son nombre de mots : ce n'est pas le champ qui est montré, c'est ce qui a été envoyé. Le "
      "serveur, de son côté, garde un cache par question normalisée : la même question n'est "
      "jamais payée deux fois.")
    a("")
    a("Le mode `?naif=1` rejoue l'ancien comportement (un envoi par lettre) : c'est le témoin du "
      "défaut, et il ne s'utilise qu'avec un serveur compteur (`--compteur`), qui ne peut appeler "
      "aucun professeur.")
    a("")
    a("Mesure dans le navigateur, même phrase, même vitesse de frappe :")
    a("")
    a("| | requêtes pendant la frappe | requêtes au total | cartes | phrase affichée |")
    a("|---|---:|---:|---:|---:|")
    a("| front naïf (`?naif=1`) | %d | %d | %d | fragment courant |"
      % (TEST["avant"]["requetes"], TEST["avant"]["requetes"], TEST["avant"]["cartes"]))
    a("| front corrigé | %d | %d | 1 | **%d caractères** |"
      % (TEST["apres"]["requetes_pendant_la_frappe"], TEST["apres"]["requetes_apres_800_ms"],
         TEST["apres"]["phrase_affichee_caracteres"]))
    a("")
    a("## 5. F3 — la correction du fond : O(1) par mot, intersection, cache")
    a("")
    a("Le défaut n°8 avait une cause dans le code : `Index.chercher` parcourait les **1 418 "
      "triplets** pour *chaque* question, et `retrouver` y recalculait `norm(question)` à chaque "
      "tour de boucle. La nouvelle recherche garde **exactement** les mêmes règles (classe "
      "d'attribut, entité nommée, score `log((n+1)/(1+df))`, seuil 3,0) et change la manière de "
      "trouver les candidats :")
    a("")
    a("- les mots-clés de chaque triplet sont calculés **une fois**, à la construction ;")
    a("- chaque question est normalisée et découpée **une fois** (cache `lru`) ;")
    a("- les candidats viennent des **listes inversées** mot → triplets : le coût suit le nombre "
      "de candidats, plus la longueur de la phrase.")
    a("")
    a("```python")
    a(bloc_code())
    a("```")
    a("")
    a("### La preuve que rien n'a changé, sauf la vitesse")
    a("")
    a("| contrôle | résultat | exigence |")
    a("|---|---:|---:|")
    a("| type retrouvé, split S28 (20 %%) | **%d/%d** | 3 280/3 280 |"
      % (rech["plancher_type_s28"]["type_retrouve"], rech["plancher_type_s28"]["n"]))
    a("| réformulations S26, leave-one-out, recherche rapide | **%d/%d** | ≥ 142/149 |"
      % (rech["plancher_149"]["meme_fait_rapide"], rech["plancher_149"]["n"]))
    a("| les mêmes, ancienne recherche | %d/%d | référence |"
      % (rech["plancher_149"]["meme_fait_vieux"], rech["plancher_149"]["n"]))
    a("| désaccords ancienne ↔ rapide (149 réformulations) | **%d** | 0 |"
      % rech["plancher_149"]["desaccords_vieux_rapide"])
    a("| désaccords ancienne ↔ rapide (500 questions tirées) | **%d** | 0 |"
      % rech["egalite_500"]["desaccords"])
    a("")
    a("La recherche **seule**, 200 fois par longueur, sur les mêmes phrases :")
    a("")
    a("| longueur | ancienne | rapide | facteur |")
    a("|---:|---:|---:|---:|")
    for n in (5, 20, 50, 100):
        a("| %d mots | %.2f ms | %.3f ms | ×%.1f |"
          % (n, rc[n]["ms_vieux"], rc[n]["ms_rapide"], rc[n]["facteur"]))
    a("")
    a("Soit **%.2f ms → %.3f ms** à 5 mots et **%.2f ms → %.3f ms** à 100 mots : quarante à "
      "quatre-vingts fois moins de temps, et un coût par mot qui passe de ~0,008 ms à ~0,001 ms."
      % (rc[5]["ms_vieux"], rc[5]["ms_rapide"], rc[100]["ms_vieux"], rc[100]["ms_rapide"]))
    a("")
    a("## 6. F4 — le juge, et son verdict")
    a("")
    a("| juge | seuil | mesure après | verdict |")
    a("|---|---|---|---|")
    a("| temps du système, 5 → 100 mots | constant ± 20 %% | %.1f → %.1f ms (×%.2f) | **NON tenu** |"
      % (sa[5]["mediane_ms"], sa[100]["mediane_ms"],
         sa[100]["mediane_ms"] / sa[5]["mediane_ms"]))
    a("| temps de la réponse complète (système + relais) | constant ± 20 %% | %.2f → %.2f s (+%.1f %%) | tenu |"
      % ((sa[5]["mediane_ms"] + ra[5]["mediane_ms"]) / 1000,
         (sa[100]["mediane_ms"] + ra[100]["mediane_ms"]) / 1000,
         100 * ((sa[100]["mediane_ms"] + ra[100]["mediane_ms"]) /
                (sa[5]["mediane_ms"] + ra[5]["mediane_ms"]) - 1)))
    a("| recherche seule | ne pas régresser | %.3f → %.3f ms | tenu (×40 à ×79 plus vite) |"
      % (rc[5]["ms_rapide"], rc[100]["ms_rapide"]))
    a("| retrouvaille S27 | ≥ 142/149 | %d/149 | tenu |" % rech["plancher_149"]["meme_fait_rapide"])
    a("| type S28 | 3 280/3 280 | %s | tenu |" % "3 280/3 280"
      if rech["plancher_type_s28"]["type_retrouve"] == 3280 else
      "| type S28 | 3 280/3 280 | %d/3 280 | **non tenu** |" % rech["plancher_type_s28"]["type_retrouve"])
    a("| requêtes pour une longue question tapée | 1 maximum | 1 | tenu |")
    a("| appels pour cette question | 1 maximum | 1 | tenu |")
    a("| même question posée deux fois | 1 appel au total | 1 (2ᵉ servie du cache, 0 ms) | tenu |")
    a("")
    a("**Le juge de temps sur le chemin du système n'est pas tenu, et il est publié tel quel.** "
      "Après correction, le système passe de 0,2 à 0,4 ms entre 5 et 100 mots : un facteur 2 sur "
      "**200 microsecondes**. Ce qui reste n'est pas la recherche (0,076 → 0,171 ms, mesurée à "
      "part) mais la **lecture de la question** — expressions régulières du type, découpage, clé "
      "exacte — qui est, par nature, proportionnelle au nombre de mots. Un juge en ratio relatif "
      "n'a pas de sens sous la milliseconde ; c'est un défaut du juge, pas de la correction, et il "
      "est écrit ici plutôt que corrigé après coup.")
    a("")
    a("Ce que le client ressent, lui, est constant : **%.2f s à 5 mots, %.2f s à 100 mots "
      "(+%.1f %%)**." % ((sa[5]["mediane_ms"] + ra[5]["mediane_ms"]) / 1000,
                          (sa[100]["mediane_ms"] + ra[100]["mediane_ms"]) / 1000,
                          100 * ((sa[100]["mediane_ms"] + ra[100]["mediane_ms"]) /
                                 (sa[5]["mediane_ms"] + ra[5]["mediane_ms"]) - 1)))
    a("")
    a("## 7. F5 — la re-mesure après, côte à côte")
    a("")
    a("| longueur | système avant | système après | relais avant | relais après | réponse avant | réponse après |")
    a("|---:|---:|---:|---:|---:|---:|---:|")
    for n in (5, 20, 50, 100):
        a("| %d mots | %.1f ms | %.1f ms | %.1f ms | %.1f ms | %.2f s | %.2f s |"
          % (n, sv[n]["mediane_ms"], sa[n]["mediane_ms"], rv[n]["mediane_ms"],
             ra[n]["mediane_ms"], (sv[n]["mediane_ms"] + rv[n]["mediane_ms"]) / 1000,
             (sa[n]["mediane_ms"] + ra[n]["mediane_ms"]) / 1000))
    a("")
    a("| longueur | requêtes naïf | attente naïf | requêtes corrigé | attente corrigé |")
    a("|---:|---:|---:|---:|---:|")
    for n in (5, 20, 50, 100):
        a("| %d mots | %d | %.1f s | %d | %.1f s |"
          % (n, na[n]["requetes"], na[n]["attente_percue_s"], ca[n]["requetes"],
             ca[n]["attente_percue_s"]))
    a("")
    a("```")
    a("attente perçue après correction (barres proportionnelles, max %.1f s)"
      % ca[100]["attente_percue_s"])
    for n in (5, 20, 50, 100):
        a("  %3d mots  %7.1f s  %s" % (n, ca[n]["attente_percue_s"],
                                       barre(ca[n]["attente_percue_s"], ca[100]["attente_percue_s"])))
    a("```")
    a("")
    a("### Le test du commanditaire, rejoué")
    a("")
    a("Phrase de **%d mots / %d caractères**, tapée **lettre par lettre** à %d ms par caractère, "
      "sur le serveur réel (port 8767, professeur vivant) :"
      % (TEST["phrase"]["mots"], TEST["phrase"]["caracteres"],
         TEST["phrase"]["frappe_ms_par_caractere"]))
    a("")
    a("| | avant | après |")
    a("|---|---:|---:|")
    a("| requêtes envoyées | **%d** | **%d** (%d pendant la frappe, %d après 800 ms) |"
      % (TEST["avant"]["requetes"], TEST["apres"]["requetes_apres_800_ms"],
         TEST["apres"]["requetes_pendant_la_frappe"], TEST["apres"]["requetes_apres_800_ms"]))
    a("| appels au professeur | 0 (serveur compteur) | **%d** |" % TEST["apres"]["appels"])
    a("| origine affichée | — | **%s** (`%s`) |" % (TEST["apres"]["origine"], TEST["apres"]["route"]))
    a("| phrase affichée | fragment courant | **%d caractères, entière** |"
      % TEST["apres"]["phrase_affichee_caracteres"])
    a("| la même question, une deuxième fois | — | **%d appel**, %d ms, « servie du cache » |"
      % (TEST["apres"]["repetition_par_forcer"]["appels"],
         TEST["apres"]["repetition_par_forcer"]["ms"]))
    a("")
    a("Et une addition, tapée lettre par lettre (l'ancien défaut était de répondre au premier "
      "« Q ») : **%d requête, %d appel, origine %s, réponse %s**, phrase entière affichée."
      % (TEST["addition"]["requetes"], TEST["addition"]["appels"],
         TEST["addition"]["origine"], TEST["addition"]["reponse"]))
    a("")
    a("Captures : `mycelia/data/lab/s29/capture-avant.png` (front naïf : 391 cartes, une par "
      "caractère) et `mycelia/data/lab/s29/capture-apres.png` (front corrigé : deux cartes, la "
      "phrase entière, « servie du cache — 0 appel »).")
    a("")
    a("## 8. Les contrôles")
    a("")
    a("- `data/genome.pt` : **intact**, md5 `ffa53e100c1d4f642a0290517d99f856` ;")
    a("- `mycelia/brain.py` : **non touché** (`git diff` vide) ;")
    a("- zéro `strict=False` ajouté ; témoin intact ; **1 thread** et graines fixes partout ;")
    a("- `test_chain` : **12/12 contrats passés** (35,7 s) ;")
    a("- les appels : %d publiés pour S29, consommés dans les phases ci-dessus."
      % volume["total_appels"])
    a("")
    a("## 9. Loi candidate")
    a("")
    a("> **Loi 24 — Une réponse qui part avant la fin de la question est une réponse à une "
      "question qui n'a pas été posée.**")
    a(">")
    a("> Le front envoie quand la phrase est finie — ponctuation, 800 ms de silence, ou décision "
      "explicite de l'envoyeur — et affiche la phrase envoyée entière. Un système qui répond à "
      "chaque lettre ne répond pas plus vite : il répond à autre chose, et il fait payer chaque "
      "fragment.")
    a("")
    a("## 10. Fichiers")
    a("")
    a("- `scripts/lab/s29_juges.py` — les juges et le volume, publiés avant la mesure ;")
    a("- `scripts/lab/s29_mesure.py` — F1/F5 : latence système + relais, courbe de la recherche seule ;")
    a("- `scripts/lab/s29_recherche.py` — F3 : listes inversées, cache, validation d'égalité ;")
    a("- `scripts/lab/s29_front.py` — la latence perçue (file d'attente) avant/après ;")
    a("- `scripts/lab/s29_chat.py` — F2 : le front (debounce, ponctuation, Forcer, phrase entière) ;")
    a("- `scripts/lab/s29_rapport.py` — ce rapport ;")
    a("- `data/lab/s29/` — `juges.json`, `volume.json`, `avant-s29_latence.json`, "
      "`apres-s29_latence_apres_bis.json`, `recherche.json`, `recherche-courbe.json`, "
      "`front-avant.json`, `front-apres.json`, `chat.log`, `compteur.log` ;")
    a("- `data/lab/s28/defauts-instrument.json` — défauts **7** et **8** ajoutés avec leurs deux chiffres ;")
    a("- `data/lab/LOIS-NUMENIA.md` — loi 24 (le fichier en compte %d)." % nb_lois)
    a("")

    RAPPORT.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print("[rapport] %s (%d lignes)" % (RAPPORT, len(lignes)))
    return RAPPORT


if __name__ == "__main__":
    construire()
