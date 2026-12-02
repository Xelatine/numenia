#!/usr/bin/env python3
"""S25 phase 0 -- LA BARRIERE DU NOUVEAU MAITRE (R1) : chiffrer, publier, bloquer.

La session S25 depense plus de calcul que toutes les precedentes : deux
candidats de 7-8 milliards de parametres, un examen de 448 questions chacun, puis
la regeneration complete d'un oracle. Une depense de cette taille ne commence pas
par un appel : elle commence par un CHIFFRE.

Trois commandes, dans cet ordre, et aucune autre porte vers le professeur :

    publier      ecrit `data/lab/s25/barriere.json` : la liste des candidats avec
                 leur taille, leur memoire requise, leur provenance, le cout
                 estime (appels, tokens, secondes, Go lus) et le budget de chaque
                 phase. Rien n'est appele. `autorisations` est faux partout.
    calibrer     4 appels exactement (2 par candidat : 8 threads puis 16 threads),
                 sur une question type. Mesure le debit reel et reecrit le cout
                 estime avec le chiffre mesure, pas avec une intention. La
                 calibration du 1-thread est au dossier
                 (`barriere-calibration-cpu.json`) : 48,3 s par question, 4,7 fois
                 plus lent, pour un texte identique -- la graine et la temperature
                 sont fixees, les threads ne changent pas la reponse.
    autoriser    ouvre UNE phase (`examen`, `regeneration`) apres verification :
                 poids presents, memoire suffisante, calibration faite.

`Prof.generer` est le SEUL chemin vers un modele (ollama, HTTP local) : il refuse
tout appel si la phase n'est pas autorisee, refuse de depasser le budget publie,
et reecrit le compteur de consommation a chaque appel. Un appel non compte est un
appel impossible.

    python scripts/lab/s25_barriere.py publier --examen 448 --regeneration 472
    python scripts/lab/s25_barriere.py calibrer
    python scripts/lab/s25_barriere.py autoriser examen
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                     # noqa: E402

LAB = ROOT / "data" / "lab"
S25 = LAB / "s25"
S25.mkdir(parents=True, exist_ok=True)
BARRIERE = S25 / "barriere.json"
OLLAMA = "http://127.0.0.1:11434"
SCHEMA = "numenia.s25.barriere/1"
_VERROU = threading.Lock()

SYSTEME = (
    "Tu es un professeur de francais. On te donne des CONNAISSANCES sous la forme "
    "« question -> reponse », puis une question. Reponds uniquement avec le groupe "
    "de mots des connaissances qui repond a la question, sans phrase et sans "
    "commentaire. Si les connaissances ne contiennent pas la reponse, tu reponds "
    "exactement : je ne sais pas."
)

# Les candidats (R1), avec ce qu'ils coutent AVANT tout test. Les tailles sont
# lues sur la machine quand les poids y sont, et annoncees sinon.
CANDIDATS = (
    {
        "nom": "Qwen2.5-7B-Instruct", "code": "C1", "tag": "qwen2.5:7b",
        "famille": "Qwen2.5", "parametres": "7,6 B", "quant": "Q4_K_M",
        "poids_go": 4.7, "ram_go": 6.0, "present": True,
        "provenance": "deja sur la machine (G:/ia/models, ollama)",
        "telechargement_go": 0.0,
    },
    {
        "nom": "Llama-3.1-8B-Instruct", "code": "C2", "tag": "llama3.1:8b",
        "famille": "Llama", "parametres": "8,0 B", "quant": "Q4_0",
        "poids_go": 4.9, "ram_go": 6.3, "present": False,
        "provenance": "ollama pull (telechargement 4,9 Go sur G:)",
        "telechargement_go": 4.9,
    },
)
REPLI_API = {
    "statut": "non retenu pour l'examen",
    "raison": ("la memoire suffit (4,7-4,9 Go de poids pour 15,1 Go libres) et "
               "aucune cle d'API de professeur n'est presente dans l'environnement ; "
               "un professeur d'API aurait coute un compte externe et un appel "
               "sortant non archive"),
    "aurait_coute": "~448 appels par candidat, factures a l'appel, texte non gouverne par nous",
}
REFERENCE = {
    "nom": "Qwen2.5-0.5B-Instruct", "code": "Q0", "parametres": "0,5 B",
    "quant": "Q8_0", "poids_go": 0.68,
    "mesure": "S23 : 273/298 exact au monde (91,6 %), 4 inventions hors savoir, 220 s pour 298 appels",
    "role": "le maitre sortant : c'est lui que le nouveau doit battre",
}


class _MEM(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def memoire() -> dict:
    m = _MEM()
    m.dwLength = ctypes.sizeof(_MEM)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return {"libre_go": round(m.ullAvailPhys / 1e9, 2),
                "total_go": round(m.ullTotalPhys / 1e9, 2),
                "charge_pct": int(m.dwMemoryLoad)}
    except Exception:                                    # pragma: no cover
        return {"libre_go": None, "total_go": None, "charge_pct": None}


def _post(chemin: str, charge: dict, timeout: float = 600.0) -> dict:
    data = json.dumps(charge).encode("utf-8")
    req = urllib.request.Request(OLLAMA + chemin, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _get(chemin: str, timeout: float = 20.0) -> dict:
    with urllib.request.urlopen(OLLAMA + chemin, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def modeles_locaux() -> dict:
    """Le parc reel : tag -> octets. Une barriere qui declare un poids absent le dit."""
    try:
        d = _get("/api/tags")
    except (urllib.error.URLError, OSError):
        return {}
    return {m["name"]: int(m.get("size", 0)) for m in d.get("models", [])}


def prompt_type() -> tuple[str, str]:
    """Une question type pour la calibration : la taille reelle d'un appel."""
    faits = [{"q": "ou est le pere ?", "r": "dans le jardin."},
             {"q": "ou dort le pere ?", "r": "dans le jardin."},
             {"q": "qui dort dans le jardin ?", "r": "le pere."},
             {"q": "le pere dort quand ?", "r": "le matin."}]
    lignes = "\n".join("- « %s » -> « %s »" % (f["q"], f["r"]) for f in faits)
    user = ("Connaissances (les seuls faits que tu connais) :\n%s\n\n"
            "Question : ou dort le pere ?\nReponse :" % lignes)
    return SYSTEME, user


def charger() -> dict:
    if not BARRIERE.exists():
        raise SystemExit("barriere absente : rien ne s'appelle avant 'publier'")
    return json.loads(BARRIERE.read_text(encoding="utf-8"))


def exiger(phase: str, etat: dict | None = None) -> dict:
    """La porte : aucune phase sans autorisation ecrite et budget restant."""
    etat = etat or charger()
    if etat.get("schema") != SCHEMA:
        raise SystemExit("barriere d'un autre schema : %r" % etat.get("schema"))
    if not etat["autorisations"].get(phase):
        raise SystemExit(
            "barriere FERMEE pour '%s' : lancer 'autoriser %s' apres avoir publie "
            "le cout. Aucun appel au professeur n'est fait avant." % (phase, phase))
    budget = etat["budget"][phase]
    if budget["consomme"] >= budget["appels"]:
        raise SystemExit("budget '%s' epuise : %d/%d appels consommes"
                         % (phase, budget["consomme"], budget["appels"]))
    return etat


def publier(examen: int, regeneration: int) -> dict:
    parc = modeles_locaux()
    faits = memoire()
    candidats = []
    for c in CANDIDATS:
        c = dict(c)
        reel = parc.get(c["tag"].replace(":latest", "") + ":latest") or parc.get(c["tag"])
        if reel is None:                       # ollama nomme parfois sans tag
            for tag, octets in parc.items():
                if tag.split(":")[0] == c["tag"].split(":")[0]:
                    reel = octets
                    break
        c["present"] = reel is not None
        c["poids_go_reel"] = round(reel / 1e9, 2) if reel else None
        c["ram_requise_go"] = round((c["poids_go_reel"] or c["poids_go"]) + 1.7, 2)
        c["chargeable"] = bool(faits["libre_go"] and c["ram_requise_go"] <= faits["libre_go"])
        c["verdict_memoire"] = (
            "chargeable : %.2f Go requis, %.2f Go libres"
            % (c["ram_requise_go"], faits["libre_go"] or 0) if c["chargeable"]
            else "REFUSE : %.2f Go requis, %.2f Go libres" % (c["ram_requise_go"], faits["libre_go"] or 0))
        c["cout_estime"] = {
            "calibration_appels": 2,
            "examen_appels": examen,
            "appels_total": examen + 2,
            "tokens_generes_estimes": (examen + 2) * 24,
            "secondes_estimees_a_priori": round((examen + 2) * 3.0, 0),
            "lecture_poids_go": round(2 * (c["poids_go_reel"] or c["poids_go"]) + c["telechargement_go"], 1),
        }
        candidats.append(c)
    examen_total = examen * len(CANDIDATS)
    etat = {
        "schema": SCHEMA,
        "publiee": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "nature": ("S25 : le plafond du projet est le MAITRE. Tout appel a un "
                   "professeur est chiffre ici, publie ici, et refuse sans cette "
                   "autorisation (barriere avant depense)."),
        "machine": {"memoire": faits, "ollama": OLLAMA,
                    "parc_modeles": len(modeles_locaux())},
        "maitre_sortant": REFERENCE,
        "candidats": candidats,
        "repli_api": REPLI_API,
        "budget": {
            "calibration": {"appels": 2 * len(CANDIDATS), "consomme": 0,
                            "definition": "2 appels par candidat (8 threads puis 16 threads) sur une question type"},
            "examen": {"appels": examen_total, "consomme": 0,
                       "definition": "%d questions x %d candidats (R2 : 298 corpus + 100 pieges + 50 raisonnement)"
                                     % (examen, len(CANDIDATS))},
            "regeneration": {"appels": regeneration, "consomme": 0,
                             "definition": "N1/N2 : une reponse du professeur elu par paire du nouveau corpus"},
        },
        "autorisations": {"calibration": False, "examen": False, "regeneration": False},
        "calibration": None,
        "consommation": {"appels": 0, "tokens_generes": 0, "tokens_prompt": 0,
                         "secondes": 0.0, "par_candidat": {}},
        "regle": ("aucun appel au professeur avant que ce fichier existe, nomme "
                  "le candidat et son cout, et porte l'autorisation de la phase"),
    }
    write_json(BARRIERE, etat)
    print("[barriere] publiee : %d candidats, %d appels d'examen, %d de regeneration"
          % (len(candidats), examen_total, regeneration))
    print("  %-3s %-24s %-8s %-7s %s" % ("id", "candidat", "poids", "RAM", "verdict"))
    for c in candidats:
        print("  %-3s %-24s %5.2f Go %5.2f Go  %s"
              % (c["code"], c["nom"], c["poids_go_reel"] or c["poids_go"],
                 c["ram_requise_go"], c["verdict_memoire"]))
    print("[barriere] repli API : %s" % REPLI_API["statut"])
    return etat


def calibrer() -> dict:
    """4 appels, pas un de plus : le debit reel remplace l'estimation."""
    etat = charger()
    if etat["autorisations"].get("calibration"):
        raise SystemExit("calibration deja autorisee : la relancer la doublerait")
    etat["autorisations"]["calibration"] = True
    write_json(BARRIERE, etat)
    systeme, user = prompt_type()
    mesures = {}
    for c in etat["candidats"]:
        if not c["present"] or not c["chargeable"]:
            mesures[c["code"]] = {"appele": False, "raison": c["verdict_memoire"]}
            continue
        bloc = {"appele": True, "tag": c["tag"], "mesures": []}
        for threads in (8, 16):
            t0 = time.perf_counter()
            r = _post("/api/chat", {
                "model": c["tag"], "stream": False, "keep_alive": "5m",
                "messages": [{"role": "system", "content": systeme},
                             {"role": "user", "content": user}],
                "options": {"temperature": 0.0, "seed": 42, "num_thread": threads,
                            "num_ctx": 1024, "num_predict": 24, "top_k": 1},
            })
            duree = time.perf_counter() - t0
            bloc["mesures"].append({
                "threads": threads,
                "secondes": round(duree, 2),
                "prompt_tokens": int(r.get("prompt_eval_count", 0)),
                "tokens_generes": int(r.get("eval_count", 0)),
                "tokens_par_seconde": round(r.get("eval_count", 0) / max(1e-6, r.get("eval_duration", 1) / 1e9), 2),
                "texte": (r.get("message") or {}).get("content", "").strip()[:160],
            })
            _compter("calibration", 1, int(r.get("prompt_eval_count", 0)),
                     int(r.get("eval_count", 0)), duree)
        mesures[c["code"]] = bloc
    etat = charger()
    etat["calibration"] = mesures
    # Le debit retenu : le meilleur des deux, publie avec sa mesure.
    retenus = {}
    for code, bloc in mesures.items():
        if not bloc.get("appele"):
            continue
        meilleur = min(bloc["mesures"], key=lambda m: m["secondes"])
        retenus[code] = {"secondes_par_question": meilleur["secondes"],
                         "threads": meilleur["threads"],
                         "tokens_par_seconde": meilleur["tokens_par_seconde"]}
    etat["debit_mesure"] = retenus
    for c in etat["candidats"]:
        d = retenus.get(c["code"])
        if not d:
            continue
        n = c["cout_estime"]["appels_total"]
        c["cout_estime"]["secondes_estimees_mesurees"] = round(n * d["secondes_par_question"], 0)
        c["cout_estime"]["threads_retenus"] = d["threads"]
    total = sum(v["secondes_par_question"] * etat["candidats"][i]["cout_estime"]["appels_total"]
                for i, (k, v) in enumerate(retenus.items()) if i < len(etat["candidats"]))
    etat["cout_total_estime_s"] = round(total, 0)
    etat["autorisations"]["calibration"] = False
    write_json(BARRIERE, etat)
    for code, d in retenus.items():
        print("[calibration] %s : %.2f s/question a %d threads (%.1f tokens/s)"
              % (code, d["secondes_par_question"], d["threads"], d["tokens_par_seconde"]))
    print("[calibration] cout total estime : %.0f s" % etat["cout_total_estime_s"])
    return etat


def _compter(phase: str, appels: int, prompt_tokens: int, generes: int, duree: float,
             candidat: str | None = None) -> None:
    # Le compteur est partage entre les appels paralleles : sans verrou, deux
    # threads ecraseraient le total de l'autre et la barriere mentirait.
    with _VERROU:
        etat = charger()
        etat["budget"][phase]["consomme"] += appels
        c = etat["consommation"]
        c["appels"] += appels
        c["tokens_prompt"] += prompt_tokens
        c["tokens_generes"] += generes
        c["secondes"] = round(c["secondes"] + duree, 2)
        if candidat:
            pc = c["par_candidat"].setdefault(candidat, {"appels": 0, "tokens_generes": 0,
                                                         "secondes": 0.0})
            pc["appels"] += appels
            pc["tokens_generes"] += generes
            pc["secondes"] = round(pc["secondes"] + duree, 2)
        write_json(BARRIERE, etat)


def ajouter(phase: str, appels: int, pourquoi: str) -> dict:
    """Ouvre une phase NOUVELLE sans effacer les comptes deja payes.

    Sert quand une mesure revele un defaut de protocole : la correction se paie
    en appels supplementaires, publies ici avant d'etre faits. Le total publie
    augmente, il ne se reecrit pas.
    """
    etat = charger()
    if phase in etat["budget"]:
        raise SystemExit("phase deja publiee : %r" % phase)
    etat["budget"][phase] = {"appels": int(appels), "consomme": 0,
                             "definition": pourquoi}
    etat["autorisations"][phase] = True
    etat.setdefault("ajouts", []).append({
        "phase": phase, "appels": int(appels), "pourquoi": pourquoi,
        "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "consommation_au_moment_de_l_ajout": dict(etat["consommation"]),
    })
    write_json(BARRIERE, etat)
    print("[barriere] phase '%s' ajoutee : %d appels publies, rien de cache"
          % (phase, appels))
    return etat


def autoriser(phase: str) -> dict:
    etat = charger()
    if phase not in etat["budget"]:
        raise SystemExit("phase inconnue : %r" % phase)
    if phase != "calibration" and not etat.get("calibration"):
        raise SystemExit("autorisation refusee : calibrer d'abord (debit inconnu)")
    faits = memoire()
    for c in etat["candidats"]:
        besoin = c["poids_go_reel"] or c["poids_go"]
        if faits["libre_go"] and besoin + 1.7 > faits["libre_go"]:
            raise SystemExit("autorisation refusee : %s demande %.1f Go, %.1f libres"
                             % (c["nom"], besoin + 1.7, faits["libre_go"]))
        if phase in ("examen", "regeneration") and not c["present"]:
            raise SystemExit("autorisation refusee : %s absent (lancer le pull)" % c["nom"])
    etat["autorisations"][phase] = True
    etat["autorise_le"] = {**etat.get("autorise_le", {}), phase: time.strftime("%Y-%m-%dT%H:%M:%S")}
    write_json(BARRIERE, etat)
    print("[barriere] phase '%s' ouverte : %d appels publies, 0 consommes"
          % (phase, etat["budget"][phase]["appels"]))
    return etat


def etat() -> None:
    e = charger()
    print("[barriere] publiee %s | autorisations %s" % (e["publiee"], e["autorisations"]))
    for phase, b in e["budget"].items():
        print("  %-13s %4d appels publies, %4d consommes" % (phase, b["appels"], b["consomme"]))
    c = e["consommation"]
    print("  consommation : %d appels, %d tokens generes, %.0f s"
          % (c["appels"], c["tokens_generes"], c["secondes"]))


class Prof:
    """Le seul chemin vers un professeur : comptabilise, borne, horodate.

    Aucune autre fonction du laboratoire n'ouvre une connexion a un modele. Un
    appel qui n'a pas de ligne au budget n'existe pas.
    """

    def __init__(self, candidat: dict | str, phase: str = "examen",
                 threads: int | None = None) -> None:
        etat_ = exiger(phase)
        if isinstance(candidat, str):
            trouve = [c for c in etat_["candidats"] if c["code"] == candidat
                      or c["tag"] == candidat or c["nom"] == candidat]
            if not trouve:
                raise SystemExit("candidat inconnu : %r" % candidat)
            candidat = trouve[0]
        self.c = dict(candidat)
        self.phase = phase
        self.threads = int(threads if threads else
                           (etat_.get("debit_mesure") or {}).get(self.c["code"], {})
                           .get("threads", 1))

    def flux(self, systeme: str, user: str, max_tokens: int = 160,
             options: dict | None = None):
        """Le meme appel, mais en FLUX : chaque token est rendu des qu'il sort.

        Le compte reste UN appel, ecrit a la fin avec les tokens reellement
        generes ; le premier evenement `token` porte `t`, le temps depuis
        l'envoi. L'appelant juge le robinet sur `premier_token_s` du `fin`.
        Un flux interrompu est compte quand meme (1 appel, 0 token) : un appel
        non compte est un appel impossible.
        """
        exiger(self.phase)
        t0 = time.perf_counter()
        opts = {"temperature": 0.0, "seed": 42, "num_thread": self.threads,
                "num_ctx": 1024, "num_predict": int(max_tokens), "top_k": 1}
        opts.update(options or {})
        charge = json.dumps({
            "model": self.c["tag"], "stream": True, "keep_alive": "30m",
            "messages": [{"role": "system", "content": systeme},
                         {"role": "user", "content": user}],
            "options": opts,
        }).encode("utf-8")
        req = urllib.request.Request(OLLAMA + "/api/chat", data=charge,
                                     headers={"Content-Type": "application/json"})
        premier = None
        morceaux: list[str] = []
        final: dict = {}
        compte = False
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                for brute in r:
                    brute = brute.strip()
                    if not brute:
                        continue
                    d = json.loads(brute.decode("utf-8"))
                    if d.get("error"):
                        raise RuntimeError("ollama : %s" % d["error"])
                    c = (d.get("message") or {}).get("content") or ""
                    if c:
                        if premier is None:
                            premier = time.perf_counter() - t0
                        morceaux.append(c)
                        yield {"type": "token", "texte": c,
                               "t": round((time.perf_counter() - t0) * 1000, 1)}
                    if d.get("done"):
                        final = d
            duree = time.perf_counter() - t0
            _compter(self.phase, 1, int(final.get("prompt_eval_count", 0)),
                     int(final.get("eval_count", 0)), duree, self.c["code"])
            compte = True
            yield {"type": "fin", "texte": "".join(morceaux).strip(),
                   "secondes": round(duree, 2),
                   "premier_token_s": round(premier if premier is not None else duree, 4),
                   "prompt_tokens": int(final.get("prompt_eval_count", 0)),
                   "tokens_generes": int(final.get("eval_count", 0)),
                   "modele": final.get("model"), "candidat": self.c["code"]}
        finally:
            if not compte:
                _compter(self.phase, 1, int(final.get("prompt_eval_count", 0)),
                         int(final.get("eval_count", 0)),
                         time.perf_counter() - t0, self.c["code"])

    def generer(self, systeme: str, user: str, max_tokens: int = 24,
                options: dict | None = None) -> dict:
        exiger(self.phase)
        t0 = time.perf_counter()
        opts = {"temperature": 0.0, "seed": 42, "num_thread": self.threads,
                "num_ctx": 1024, "num_predict": int(max_tokens), "top_k": 1}
        opts.update(options or {})
        r = _post("/api/chat", {
            "model": self.c["tag"], "stream": False, "keep_alive": "30m",
            "messages": [{"role": "system", "content": systeme},
                         {"role": "user", "content": user}],
            "options": opts,
        })
        duree = time.perf_counter() - t0
        _compter(self.phase, 1, int(r.get("prompt_eval_count", 0)),
                 int(r.get("eval_count", 0)), duree, self.c["code"])
        return {"texte": (r.get("message") or {}).get("content", "").strip(),
                "secondes": round(duree, 2),
                "prompt_tokens": int(r.get("prompt_eval_count", 0)),
                "tokens_generes": int(r.get("eval_count", 0)),
                "modele": r.get("model"), "candidat": self.c["code"]}


def sonder() -> None:
    """Trois appels de plus, pas un de plus : ou passe le temps d'un aller-retour ?

    Mesure deja faite sur cette machine : 3,3 s de lecture du prompt + 0,6 s de
    generation dans le serveur, mais 9,6 s d'aller-retour. La moitie du temps
    n'est ni du calcul ni du modele. On teste la seule explication qui reste
    avant de la publier comme un fait : le gabarit de chat rendu par le serveur.
    Chaque variante est un VRAI appel, compte dans le budget de l'examen.
    """
    systeme, user = prompt_type()
    essais = (
        ("chat", {}),
        ("chat_num_predict_8", {"num_predict": 8}),
        ("chat_ctx_512", {"num_ctx": 512}),
    )
    prof = Prof("C1", phase="examen", threads=16)
    for nom, opts in essais:
        r = prof.generer(systeme, user, 24, options=opts)
        print("  %-20s %.2f s | prompt %d tokens | %d generes | %r"
              % (nom, r["secondes"], r["prompt_tokens"], r["tokens_generes"],
                 r["texte"][:40]))


def main() -> None:
    ap = argparse.ArgumentParser(description="S25 : la barriere du nouveau maitre")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publier")
    p.add_argument("--examen", type=int, default=448)
    p.add_argument("--regeneration", type=int, default=472)
    sub.add_parser("calibrer")
    a2 = sub.add_parser("autoriser")
    a2.add_argument("phase", choices=["calibration", "examen", "regeneration"])
    sub.add_parser("etat")
    sub.add_parser("sonder")
    a3 = sub.add_parser("ajouter")
    a3.add_argument("phase")
    a3.add_argument("appels", type=int)
    a3.add_argument("--pourquoi", required=True)
    a = ap.parse_args()
    if a.cmd == "publier":
        publier(a.examen, a.regeneration)
    elif a.cmd == "calibrer":
        calibrer()
    elif a.cmd == "autoriser":
        autoriser(a.phase)
    elif a.cmd == "sonder":
        sonder()
    elif a.cmd == "ajouter":
        ajouter(a.phase, a.appels, a.pourquoi)
    else:
        etat()


if __name__ == "__main__":
    main()
