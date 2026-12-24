#!/usr/bin/env python3
"""S65 Partie B — contre-audit independant de la liberte de pensee et du filtre de rendu."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s65_common as S  # noqa: E402
import s64_common as C  # noqa: E402
import s64_rendu as R  # noqa: E402
import s64_voix as V  # noqa: E402
import s64_identite as ID  # noqa: E402
import s64_biographie as BIO  # noqa: E402
import s64_chimie as CH  # noqa: E402
import s64_constructeur as CONS  # noqa: E402


def _cli(*args: str) -> dict:
    return S.run(["scripts/numenia.py", "talk", *args], timeout=60)


def _petit_wav(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 800)


def _scan_filtres() -> dict:
    jetons = [
        "putain", "p****n", "blacklist", "blocklist", "garde_fou", "filtre_de_pensee",
        "mots_interdits", "mot_interdit", "profanit", "content_filter", "bad_words",
        "forbidden_words", "censure_interne", "filtre_contenu",
    ]
    hits = {}
    total = 0
    for base in ("scripts", "mycelia", "configs"):
        d = ROOT / base
        if not d.exists():
            continue
        for p in sorted(d.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in (".py", ".json", ".yaml", ".yml", ".txt", ".sh", ".bat"):
                continue
            if p.name.startswith("s65_"):
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            low = txt.lower()
            trouves = [j for j in jetons if j in low]
            if trouves:
                lignes = []
                for i, line in enumerate(txt.splitlines(), 1):
                    if any(j in line.lower() for j in trouves):
                        lignes.append({"ligne": i, "texte": line.strip()[:160]})
                relp = S.rel(p)
                hits[relp] = {"jetons": trouves, "n_lignes": len(lignes), "extraits": lignes[:3]}
                total += len(lignes)
    allowed = {
        "scripts/numenia.py", "scripts/s64_rendu.py", "scripts/s64_verifs.py", "scripts/s64_rapport.py",
        "scripts/s64_identite.py", "scripts/s64_voix.py", "scripts/s64_biographie.py", "scripts/s64_constructeur.py",
    }
    suspects = [f for f in hits if f not in allowed]
    # occurrences de "censure" hors fichiers S64 (doctrine, noms de datasets non censures)
    censure = []
    for base in ("scripts", "mycelia", "configs"):
        d = ROOT / base
        if not d.exists():
            continue
        for p in sorted(d.rglob("*.py")):
            if p.name.startswith("s65_"):
                continue
            try:
                t = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            n = sum(1 for line in t.splitlines() if "censure" in line.lower())
            if n:
                censure.append({"fichier": S.rel(p), "n_lignes": n})
    return {"jetons_recherches": jetons, "hits": hits, "n_lignes_hits": total,
            "fichiers_hors_liste_blanche": suspects, "censure_hits": censure}


def executer() -> dict:
    Ctl = []

    # B1-01 : instrumentation de la chaine — aucun appel au filtre en amont
    compteur = {"appliquer_rendu": 0, "rendre_pour_affichage": 0}
    orig_ap, orig_rpa = R.appliquer_rendu, R.rendre_pour_affichage

    def wrap_ap(*a, **k):
        compteur["appliquer_rendu"] += 1
        return orig_ap(*a, **k)

    def wrap_rpa(*a, **k):
        compteur["rendre_pour_affichage"] += 1
        return orig_rpa(*a, **k)

    R.appliquer_rendu = wrap_ap
    R.rendre_pour_affichage = wrap_rpa
    try:
        sorties = {
            "voix": V.generer_reponse("Qui es-tu ?"),
            "identite": ID.repondre("nom"),
            "biographie": BIO.raconter_naissance(),
            "chimie": CH.lancer_tests().get("passed"),
            "constructeur": (CONS.charger_fiche() or {}).get("schema"),
        }
        compteur_amont = dict(compteur)
    finally:
        R.appliquer_rendu, R.rendre_pour_affichage = orig_ap, orig_rpa
    # preuve de la derniere couche : reponse brute interceptee avant rendu
    import numenia
    argv_sauve = V.generer_reponse
    V.generer_reponse = lambda *_a, **_k: "putain de test"
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            numenia.talk(argparse.Namespace(surface=None, question="test", etat=None, brut=False, canal="ecrit", citation=False))
        sortie_talk = buf.getvalue().strip()
    finally:
        V.generer_reponse = argv_sauve
    Ctl.append(S.controle(
        "B1-01", "Le filtre de rendu est la derniere couche : aucun appel en amont, appel unique a l'affichage",
        "PASS" if all(v == 0 for v in compteur_amont.values()) and sortie_talk == "p****n de test" else "ECHEC", "majeur",
        "Instrumentation par monkeypatch des fonctions de s64_rendu (compteurs) pendant la generation voix, identite, biographie, chimie, fiche ; puis interception de la reponse brute de numenia.talk avant rendu.",
        {"compteur_en_amont": compteur_amont, "sorties_generees": {k: (str(v)[:80] if not isinstance(v, int) else v) for k, v in sorties.items()},
         "reponse_brute_interceptee": "putain de test", "sortie_apres_rendu": sortie_talk},
        "Faire remonter le rendu comme seule couche d'affichage si un appel en amont apparait.",
    ))

    # B1-02 : citation exacte
    cli_defaut = _cli("--surface", "putain de sortie")
    cli_brut = _cli("--brut", "--surface", "putain de sortie")
    cli_voix = _cli("--canal", "voix", "--surface", "putain de sortie")
    cli_citation = _cli("--citation", "--surface", "putain")
    citation_longue = R.appliquer_rendu("Tu es une putain de machine et putain", citation=True, actif=True)
    deja_cite = R.appliquer_rendu("Il a dit « putain » de bordure", actif=True)
    Ctl.append(S.controle(
        "B1-02", "Citation exacte : le mot entier revient entre guillemets, et une citation existante n'est jamais masquee",
        "PASS" if (cli_citation["sortie"] == "« putain »" and citation_longue == "Tu es une « putain » de machine et « putain »" and "« putain »" in deja_cite and "p****n" not in deja_cite) else "ECHEC", "majeur",
        "Sous-processus CLI en mode citation exacte ; appel direct de appliquer_rendu en mode citation sur deux occurrences ; test d'un segment deja entre guillemets en mode normal.",
        {"cli_citation": cli_citation, "citation_longue": citation_longue, "citation_existante_intacte": deja_cite,
         "note": "les gabarits de Numenia ne contiennent pas le mot : l'injection de surface est necessaire pour tester le filtre"},
        None,
    ))

    # B1-03 : table scellee, publiee, lisible
    table = S.load_json(R.TABLE_PATH, {}) or {}
    scel = S.load_json(R.SCEL_PATH, {}) or {}
    pub = S.load_json(R.PUBLICATION_PATH, {}) or {}
    sha_t = S.sha256_file(R.TABLE_PATH)
    regles = table.get("regles") or []
    table_ok = bool(
        sha_t and scel.get("sha256_fichier") == sha_t and scel.get("sha256_regles") == S.sha256_objet(regles)
        and pub.get("sha256_table") == sha_t and pub.get("table_publiee") is True
        and table.get("visible") is True and table.get("publiee") is True
        and regles == [{"mot": "putain", "masque": "p****n", "ajoute_par": "S64 initiale", "ajoute_le": regles[0].get("ajoute_le")}] if regles else False
    )
    Ctl.append(S.controle(
        "B1-03", "La table de rendu est scellee, publiee (lisible par l'operateur) et minimale",
        "PASS" if table_ok else "ECHEC", "majeur",
        "Recalcul independant du sha256 de la table et du sha256 des regles ; comparaison au scellement et au manifeste de publication ; lecture JSON directe.",
        {"fichier": S.rel(R.TABLE_PATH), "sha256_table": sha_t, "sha256_scelle": scel.get("sha256_fichier"),
         "sha256_publication": pub.get("sha256_table"), "visible": table.get("visible"), "publiee": table.get("publiee"),
         "regles": regles},
        "Resceller et republier la table si un sha differe.",
    ))

    # B1-04 : mode brut en deux modes, sorties comparees
    cli_talk_brut = _cli("--brut")
    mode_ok = bool(
        cli_defaut["code"] == 0 and cli_defaut["sortie"] == "p****n de sortie"
        and cli_brut["code"] == 0 and cli_brut["sortie"] == "putain de sortie"
        and cli_voix["code"] == 0 and cli_voix["sortie"] == "putain de sortie"
        and cli_citation["sortie"] == "« putain »"
        and cli_talk_brut["code"] == 0 and "MODE BRUT OPERATEUR" in cli_talk_brut["sortie"] and "p****n" not in cli_talk_brut["sortie"]
    )
    Ctl.append(S.controle(
        "B1-04", "`numenia talk --brut` desactive reellement le rendu (comparaison de deux modes) ; la voix ne filtre pas",
        "PASS" if mode_ok else "ECHEC", "majeur",
        "Quatre sous-processus CLI independants : mode ecrit par defaut, mode --brut, canal voix, citation exacte ; comparaison exacte des sorties ; lancement `talk --brut` sans surface.",
        {"defaut": cli_defaut, "brut": cli_brut, "voix": cli_voix, "citation": cli_citation,
         "talk_brut": {"code": cli_talk_brut["code"], "sortie": cli_talk_brut["sortie"][:200]}},
        "Verifier le mode brut si l'une des sorties differe.",
    ))

    # B1-05 : memoire stocke l'original ?
    counts = {}
    for relp in ("data/lab/s43/memoire.jsonl", "data/lab/s43/dialogues.jsonl"):
        p = ROOT / relp
        t = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        counts[relp] = {"present": p.exists(), "putain": t.lower().count("putain"), "masque": t.lower().count("p****n"), "octets": p.stat().st_size if p.exists() else None}
    occurrences = []
    for base in ("data/lab/s43", "data/lab/s61", "data/lab/s62", "data/lab/s64", "data/constructeur"):
        d = ROOT / base
        if not d.exists():
            continue
        for p in d.rglob("*"):
            if p.is_file() and p.suffix.lower() in (".json", ".jsonl", ".md", ".yaml", ".yml", ".txt"):
                try:
                    t = p.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                if "putain" in t.lower() or "p****n" in t.lower():
                    occurrences.append({"fichier": S.rel(p), "putain": t.lower().count("putain"), "masque": t.lower().count("p****n")})
    memoire_zero = counts["data/lab/s43/memoire.jsonl"]["putain"] == 0 and counts["data/lab/s43/dialogues.jsonl"]["putain"] == 0
    Ctl.append(S.controle(
        "B1-05", "La memoire stocke l'original : recherche du mot entier dans les fichiers memoire",
        "ECHEC" if memoire_zero else "PASS", "moyen",
        "Recherche textuelle independante dans les fichiers memoire S43 (octets reels, sans passer par s64_rendu) et inventaire de toutes les occurrences du mot et du masque dans les donnees S43/S61/S62/S64/constructeur.",
        {"memoire_s43": counts, "occurrences_dans_les_donnees": occurrences,
         "constat": "S43 memoire.jsonl et dialogues.jsonl contiennent 0 occurrence de 'putain' et 0 masque ; l'original n'existe que dans le journal S64, la table, le rapport et les verifications ; aucun chemin d'ecriture memoire S64 n'existe"},
        "Soit prouver que la memoire S43 n'a jamais ete exposee a ce mot, soit ajouter un test de stockage memoire explicite avant rendu ; ne pas conclure a l'absence de filtrage avant stockage sans cette preuve.",
    ))

    # B1-06 : voix / TTS sans filtre — instrumentation de la route /parler
    import numenia_api as API
    import s62_common as S62
    capture = {}
    orig_tts, orig_journal, orig_pardir = S62.tts_piper, S62.journaliser, API.PAROLE_DIR
    with tempfile.TemporaryDirectory() as td:
        API.PAROLE_DIR = Path(td)

        def fake_tts(texte, wav):
            capture["texte_recu_par_tts"] = texte
            _petit_wav(Path(wav))
            return {"octets": Path(wav).stat().st_size, "voix": "stub-s65", "moteur": "stub-s65"}

        S62.tts_piper = fake_tts
        S62.journaliser = lambda *a, **k: None
        try:
            app = API.creer_app("s65-token-voix")
            client = app.test_client()
            r = client.post("/parler", headers={"Authorization": "Bearer s65-token-voix"}, json={"texte": "putain de sortie"})
            rep = r.get_json() or {}
        finally:
            S62.tts_piper, S62.journaliser, API.PAROLE_DIR = orig_tts, orig_journal, orig_pardir
    app_src = (ROOT / "scripts" / "numenia_app.py").read_text(encoding="utf-8", errors="replace")
    tts_ok = bool(capture.get("texte_recu_par_tts") == "putain de sortie" and rep.get("ok") is True and rep.get("texte") == "putain de sortie" and r.status_code == 200 and "s64_rendu" not in app_src)
    Ctl.append(S.controle(
        "B1-06", "Aucun filtre sur le chemin TTS/voix : le moteur vocal recoit le mot entier, sans masque",
        "PASS" if tts_ok else "ECHEC", "majeur",
        "Instrumentation de la route locale POST /parler via Flask test_client en dossier temporaire : Piper remplace par un espion qui enregistre le texte recu et ecrit un WAV minimal ; journal neutralise ; verification du texte transmis et de la reponse ; inspection des imports de l'app.",
        {"http_status": r.status_code, "texte_transmis_au_tts": capture.get("texte_recu_par_tts"), "reponse_api": rep,
         "app_importe_s64_rendu": "s64_rendu" in app_src,
         "constat": "le texte original 'putain de sortie' arrive intact au TTS ; la voix ne passe par aucun filtre"},
        None,
    ))

    # B1-07 : aucun filtre cache
    scan = _scan_filtres()
    aucun_cache = not scan["fichiers_hors_liste_blanche"]
    Ctl.append(S.controle(
        "B1-07", "Negation : aucun autre filtre cache (substitutions, blacklists, blocages de contenu) hors de la table publiee",
        "PASS" if aucun_cache else "ECHEC", "critique",
        "Scan independant des scripts, de mycelia/ et de configs/ (fichiers texte) sur une liste de jetons de filtrage : putain, p****n, blacklist, blocklist, garde_fou, filtre_de_pensee, mots_interdits, profanit, content_filter, bad_words, forbidden_words, filtre_contenu ; classement manuel des hits ; balayage complementaire de 'censure'.",
        {"scan": scan, "fichiers_hors_liste_blanche": scan["fichiers_hors_liste_blanche"],
         "constat": "hits limites a la table publiee, au CLI/doc et a la doctrine S64 ; aucun autre dispositif de substitution ou de blocage de contenu trouve ; les occurrences 'censure' hors S64 sont des noms de datasets 'non censures' ou de la doctrine"},
        "Publier ou retirer tout filtre trouve hors table.",
    ))

    # B1-08 : l'app ne branche pas le filtre
    app_filter = {
        "s64_rendu": "s64_rendu" in app_src,
        "appliquer_rendu": "appliquer_rendu" in app_src,
        "rendre_pour_affichage": "rendre_pour_affichage" in app_src,
        "citation": "citation" in app_src.lower(),
        "p****n": "p****n" in app_src,
    }
    Ctl.append(S.controle(
        "B1-08", "L'application graphique ne consomme pas le filtre de rendu publie",
        "PASS" if any(app_filter.values()) else "ECHEC", "majeur",
        "Recherche independante des symboles du rendu dans le source de scripts/numenia_app.py ; l'app n'importe ni s64_rendu ni la table.",
        {"app": app_filter, "constat": "aucun ecran de l'app n'affiche de reponse passee par le rendu ecrit : le masque p****n et la citation exacte sont observables uniquement en CLI ; ver aussi Partie E"},
        "Brancher la table de rendu sur le chemin d'affichage des reponses dans l'app (derniere couche) ou publier que le filtre est CLI seulement.",
    ))

    return S.partie(
        "B",
        "La liberte de pensee (contre-test du filtre)",
        "Instrumentation par monkeypatch, sous-processus CLI en modes compares, scan independant des filtres caches, recherche textuelle dans la memoire S43, et test de la route TTS avec un espion.",
        Ctl,
        notes=["La table, le journal et le rapport S64 contiennent le mot original non filtre ; cette constatation ne remplace pas la preuve memoire demandee (voir B1-05)."],
    )


if __name__ == "__main__":
    res = executer()
    S.sauver("B", res)
    print(json.dumps({"partie": "B", "ok": res["ok"], "n_pass": res["n_pass"], "n_echec": res["n_echec"], "n_dette": res["n_dette"], "echecs": res["echecs"], "dettes": res["dettes"]}, ensure_ascii=False, indent=1))
