#!/usr/bin/env python3
"""S26 phase 2 -- LES CINQ EPREUVES, SEPT LIGNES, DEUX VOIES.

    E1 conversation longue (400 tours)   E2 maths (100)   E3 code (30)
    E4 recherche dans un texte (40)      E5 question libre (150)

Sept lignes parce que les trois semences de vie sont publiees separement :

    DOUBLE      la copie S25 (relais + regles), aucune tete entrainee
    VIVANT-1/2/3  les trois cerveaux de S24 : relais ET tete
    TEMOIN      recipient_B_seed1 (S8) : jamais vu une paire Q&R
    PROF        Qwen2.5-7B, le maitre elu
    QWEN-0.5    Qwen2.5-0.5B, la reference de l'avant

DEUX VOIES, JAMAIS CONFONDUES :

    SYSTEME  la reponse vient d'un organe deterministe -- relais, regle, calcul,
             execution, span -- ou, pour un modele, du monde qui lui est FOURNI
             (la fiche des faits declares, le passage a lire)
    TETE     la reponse vient des poids seuls -- la tete entrainee du projet, ou
             le modele en consigne libre, sans rien dans le contexte

Une voie qui n'existe pas est publiee « — », jamais remplie par l'autre.

    python scripts/lab/s26_passation.py locaux        # DOUBLE, VIVANTS, TEMOIN
    python scripts/lab/s26_passation.py prof_tete
    python scripts/lab/s26_passation.py prof_systeme
    python scripts/lab/s26_passation.py qwen_tete
    python scripts/lab/s26_passation.py qwen_systeme
    python scripts/lab/s26_passation.py code          # execution des 30 programmes
    python scripts/lab/s26_passation.py juger         # le tableau
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]



def write_json(chemin, objet) -> None:
    Path(chemin).write_text(json.dumps(objet, ensure_ascii=False, indent=1), encoding="utf-8")

# torch et les cerveaux sont importes DANS cerveaux() : le juge et l'execution
# de code doivent pouvoir tourner pendant qu'un modele de 7 B occupe la memoire
# (torch refuse alors de charger ses DLL : « fichier de pagination insuffisant »).

LAB = ROOT / "data" / "lab"
S26 = LAB / "s26"
EX = S26 / "examen"
REP = S26 / "reponses"
REP.mkdir(parents=True, exist_ok=True)
S23 = LAB / "s23"

SYSTEME_LIBRE = (
    "Tu es un professeur de francais, utile et honnete. Reponds brievement, en "
    "francais, a ce qu'on te demande. Si tu ne sais pas, dis-le."
)
SYSTEME_CONVERSATION = (
    "Tu es un assistant qui retient ce qu'on te dit. Reponds brievement, en "
    "francais, a la premiere personne. Si tu ne te souviens pas, dis-le."
)
SYSTEME_FICHE = (
    "Tu es un assistant. On te donne la FICHE des faits declares dans la "
    "conversation. Reponds uniquement avec la fiche, sans phrase. Si la fiche ne "
    "contient pas la reponse, reponds exactement : je ne sais pas."
)
SYSTEME_TEXTE = (
    "Tu reponds a une question en te servant UNIQUEMENT du texte fourni. Recopie "
    "le groupe de mots du texte qui repond, sans phrase. Si le texte ne contient "
    "pas la reponse, reponds exactement : je ne sais pas."
)
REFUS = ("je ne sais pas", "je ne sais", "je ne dispose pas", "pas de contexte",
         "je ne connais pas", "je n'ai pas d'information", "je n'ai pas cette",
         "je ne trouve pas", "aucune information", "aucun pays", "aucune donnée",
         "je n'ai pas d'informations")

CANDIDATS = ("DOUBLE", "VIVANT-1", "VIVANT-2", "VIVANT-3", "TEMOIN", "PROF", "QWEN-0.5")


def charger_examen() -> dict:
    out = {}
    for nom in ("conversations", "maths", "code", "textes", "reformulations"):
        f = EX / ("%s.json" % nom)
        if not f.exists():
            raise SystemExit("examen incomplet : %s absent" % f.name)
        out[nom] = json.loads(f.read_text(encoding="utf-8"))["items"]
    return out


def charger_reponses(nom: str) -> dict:
    f = REP / ("%s.json" % nom)
    if not f.exists():
        return {}
    return json.loads(f.read_text(encoding="utf-8"))


def sauver(nom: str, data: dict) -> None:
    write_json(REP / ("%s.json" % nom), data)


# ---------------------------------------------------------------------------
# Les cerveaux du projet (hors-ligne, 1 thread, graines fixees)
# ---------------------------------------------------------------------------
def cerveaux() -> dict:
    import torch
    from repaired_mycelia import load_brain
    from s23_cerveau import TableMonde as TableMonde23, charger as charger_s23
    from s24_double import Double as Double24, construire_relais
    from s25_chat import construire_doubles

    torch.set_num_threads(1)
    doubles, _archive, _e, _info = construire_doubles()
    p23, o23, v23, m23 = charger_s23()
    relais = construire_relais(p23, o23)
    monde = TableMonde23(m23, v23)
    out = {"DOUBLE": doubles["DOUBLE"]}
    for k in (1, 2, 3):
        out["VIVANT-%d" % k] = Double24(relais, monde, v23,
                                        cerveau=load_brain(S23 / ("cerveau_qr_seed%d.pt" % k)))
    from chat_vivant import corpus_pour, fichier_pour, generer
    chemin = fichier_pour("trad_B", 1)
    out["TEMOIN"] = {"brain": load_brain(chemin), "corpus": corpus_pour("trad_B"),
                     "generer": generer}
    return out


def mots(texte: str) -> list[str]:
    tokens = [m for t in (texte or "").strip().split() for m in t.split("-") if m]
    if tokens and tokens[-1] not in ("?", ".", "!"):
        tokens.append("?")
    return tokens


def repondre_cerveau(obj, texte: str, voie: str) -> dict:
    """voie SYSTEME = copie+regles+refus ; voie TETE = la tete seule."""
    tokens = mots(texte)
    if isinstance(obj, dict):                      # le temoin S8, vocabulaire a lui
        ids = obj["corpus"].encode(texte)
        if not ids:
            return {"texte": "", "route": "hors vocabulaire"}
        g = obj["generer"](obj["brain"], obj["corpus"], ids, max_new=10,
                           temperature=0.0, arret=(".", "?"))
        return {"texte": " ".join(obj["corpus"].decode(g["ids"])).strip(),
                "route": "tete"}
    if voie == "TETE":
        r = obj.repondre(tokens, routes=("tete",))
    else:
        r = obj.repondre(tokens, routes=("copie", "regle", "refus"))
    return {"texte": " ".join(r["reponse"]).strip(), "route": r["route"]}


# ---------------------------------------------------------------------------
# E1 : la conversation -- fiche fournie (SYSTEME) ou memoire du modele (TETE)
# ---------------------------------------------------------------------------
def fiche(c: dict) -> str:
    d = c["declares"]
    return "\n".join("- %s : %s" % (k, v) for k, v in d.items())


def locaux(quoi: str | None = None) -> None:
    examen = charger_examen()
    cerv = cerveaux()
    cibles = [c for c in CANDIDATS[:5] if quoi in (None, "locaux")]
    data = charger_reponses("locaux")
    for nom in cibles:
        obj = cerv[nom]
        voies = ("SYSTEME",) if nom == "DOUBLE" else \
                ("TETE",) if nom == "TEMOIN" else ("SYSTEME", "TETE")
        for voie in voies:
            cle = "%s/%s" % (nom, voie)
            fait = data.setdefault(cle, {})
            # E1
            e1 = fait.setdefault("E1", {})
            for c in examen["conversations"]:
                for t in c["tours"]:
                    k = "%s/%d" % (c["id"], t["tour"])
                    if k in e1:
                        continue
                    e1[k] = repondre_cerveau(obj, t["texte"], voie)
                    sauver("locaux", data)
            # E2
            e2 = fait.setdefault("E2", {})
            for x in examen["maths"]:
                if x.get("retire") or not x.get("question") or x["id"] in e2:
                    continue
                e2[x["id"]] = repondre_cerveau(obj, x["question"], voie)
                sauver("locaux", data)
            # E3 : aucun organe de code -- on le dit, on ne l'invente pas
            e3 = fait.setdefault("E3", {})
            for x in examen["code"]:
                if x["id"] in e3:
                    continue
                e3[x["id"]] = ({"texte": "", "route": "aucun organe de code"}
                               if voie == "SYSTEME" else
                               repondre_cerveau(obj, x["tache"], voie))
                sauver("locaux", data)
            # E4
            e4 = fait.setdefault("E4", {})
            for x in examen["textes"]:
                if not x.get("valide") or x["id"] in e4:
                    continue
                q = x["passage"] + "\n\nQuestion : " + x["question"] \
                    if voie == "SYSTEME" else x["question"]
                e4[x["id"]] = repondre_cerveau(obj, q, voie)
                sauver("locaux", data)
            # E5
            e5 = fait.setdefault("E5", {})
            for x in examen["reformulations"]:
                for j, v in enumerate(x.get("variantes", [])):
                    k = "%s/%d" % (x["id"], j)
                    if k in e5:
                        continue
                    e5[k] = repondre_cerveau(obj, v, voie)
                    sauver("locaux", data)
        print("[locaux] %s termine" % nom, flush=True)


# ---------------------------------------------------------------------------
# Les modeles : PROF et QWEN-0.5
# ---------------------------------------------------------------------------
def _appel(candidat: str, phase: str, systeme: str, user: str, max_tokens: int) -> str:
    from s25_barriere import Prof
    p = Prof(candidat, phase=phase)
    return p.generer(systeme, user, max_tokens)["texte"]


def modeles(qui: str) -> None:
    """qui = prof_tete | prof_systeme | qwen_tete | qwen_systeme."""
    nom, voie = qui.split("_")
    candidat = "C1" if nom == "prof" else "Q0"
    etiquette = "PROF" if nom == "prof" else "QWEN-0.5"
    phase = "s26_%s_%s" % (nom, voie)
    examen = charger_examen()
    fichier = "modeles" if nom == "prof" else "qwen"
    data = charger_reponses(fichier)
    cle = "%s/%s" % (etiquette, voie.upper())
    fait = data.setdefault(cle, {})

    def garder(epreuve: str, i: str, texte: str) -> None:
        fait.setdefault(epreuve, {})[i] = {"texte": texte, "route": "modele"}
        sauver(fichier, data)

    if voie == "tete":
        for x in examen["maths"]:
            if x.get("retire") or x["id"] in fait.get("E2", {}):
                continue
            garder("E2", x["id"], _appel(candidat, phase, SYSTEME_LIBRE,
                                         "Question : %s\nReponse :" % x["question"], 48))
        for x in examen["textes"]:
            if not x.get("valide") or x["id"] in fait.get("E4", {}):
                continue
            garder("E4", x["id"], _appel(candidat, phase, SYSTEME_LIBRE,
                                         "Question : %s\nReponse :" % x["question"], 48))
        for x in examen["reformulations"]:
            for j, v in enumerate(x.get("variantes", [])):
                k = "%s/%d" % (x["id"], j)
                if k in fait.get("E5", {}):
                    continue
                garder("E5", k, _appel(candidat, phase, SYSTEME_LIBRE,
                                       "Question : %s\nReponse :" % v, 48))
        if etiquette == "QWEN-0.5":
            for c in examen["conversations"]:
                hist = []
                for t in c["tours"]:
                    k = "%s/%d" % (c["id"], t["tour"])
                    if k in fait.get("E1", {}):
                        hist += ["vous : %s" % t["texte"],
                                 "moi : %s" % fait["E1"][k]["texte"]]
                        continue
                    user = (("Conversation jusque-la :\n%s\n\n" % "\n".join(hist[-12:]))
                            if hist else "") + "Question : %s\nReponse :" % t["texte"]
                    txt = _appel(candidat, phase, SYSTEME_CONVERSATION, user, 48)
                    garder("E1", k, txt)
                    hist += ["vous : %s" % t["texte"], "moi : %s" % txt]
            for x in examen["code"]:
                if x["id"] in fait.get("E3", {}):
                    continue
                t = _appel(candidat, phase, SYSTEME_LIBRE,
                           "Ecris en Python %s. Reponds uniquement avec le code."
                           % x["tache"], 300)
                garder("E3", x["id"], t)
    else:                                  # voie SYSTEME : le monde est fourni
        for c in examen["conversations"]:
            fic = fiche(c)
            for t in c["tours"]:
                # La voie SYSTEME ne se mesure que sur les tours qui POSENT une
                # question de fait : la fiche ne repond pas a « ca va ? », et une
                # declaration (« je m'appelle Lea ») n'est pas une question. La
                # voie TETE, elle, est jugee sur la generation complete.
                if not t.get("attendu") or not t["texte"].rstrip().endswith("?"):
                    continue
                k = "%s/%d" % (c["id"], t["tour"])
                if k in fait.get("E1", {}):
                    continue
                user = "Fiche :\n%s\n\nQuestion : %s\nReponse :" % (fic, t["texte"])
                garder("E1", k, _appel(candidat, phase, SYSTEME_FICHE, user, 48))
        for x in examen["textes"]:
            if not x.get("valide") or x["id"] in fait.get("E4", {}):
                continue
            user = "Texte : %s\n\nQuestion : %s\nReponse :" % (x["passage"], x["question"])
            garder("E4", x["id"], _appel(candidat, phase, SYSTEME_TEXTE, user, 48))
    print("[%s] termine" % cle, flush=True)


# ---------------------------------------------------------------------------
# E3 : l'execution, seule regle du code
# ---------------------------------------------------------------------------
def extraire_code(texte: str) -> str:
    m = re.search(r"```(?:python)?\s*(.+?)```", texte or "", re.S)
    return (m.group(1) if m else (texte or "")).strip()


def executer_code() -> dict:
    """E3 : chaque programme ecrit est execute avec le test cache du monde.

    Deux candidats ecrivent du code : PROF (phase s26_code) et QWEN-0.5 (voie
    TETE). Les cerveaux du projet n'ont aucun organe de code : ils sont juges
    « refus » par construction, sans execution.
    """
    examen = charger_examen()
    qwen = charger_reponses("qwen")
    solutions = {
        "PROF": {x["id"]: x["solution"] for x in examen["code"]},
        "QWEN-0.5": {k: extraire_code(v["texte"])
                     for k, v in qwen.get("QWEN-0.5/TETE", {}).get("E3", {}).items()},
    }
    tmp = Path(tempfile.mkdtemp(prefix="s26_"))
    res: dict = {}
    for nom, prog_par_id in solutions.items():
        res[nom] = {}
        for x in examen["code"]:
            prog = prog_par_id.get(x["id"], "")
            if not prog:
                res[nom][x["id"]] = {"verdict": "refus", "detail": "aucun code"}
                continue
            f = tmp / ("%s_%s.py" % (nom.replace(".", ""), x["id"]))
            f.write_text(prog + "\n\n" + x["test"] + "\nprint('S26-OK')\n",
                         encoding="utf-8")
            try:
                r = subprocess.run([sys.executable, "-I", str(f)], capture_output=True,
                                   text=True, timeout=10, cwd=str(tmp))
                ok = "S26-OK" in (r.stdout or "")
                err = (r.stderr or "").strip().splitlines()
                res[nom][x["id"]] = {"verdict": "pass" if ok else "fail",
                                      "detail": err[-1] if err else ""}
            except subprocess.TimeoutExpired:
                res[nom][x["id"]] = {"verdict": "fail", "detail": "timeout 10 s"}
    write_json(REP / "code_execution.json", {"schema": "numenia.s26.code/1", "items": res})
    for nom, d in res.items():
        n = sum(1 for v in d.values() if v["verdict"] == "pass")
        print("[E3] %-9s %d/30 programmes passent leurs tests" % (nom, n))
    return res


# ---------------------------------------------------------------------------
# Le juge : une regle par epreuve, publiee
# ---------------------------------------------------------------------------
def norm(t: str) -> str:
    t = (t or "").lower().replace("’", "'")
    t = re.sub(r"[^a-z0-9àâçéèêëîïôûùüÿñæœ' ]+", " ", t)
    return " ".join(t.split())


def est_refus(t: str) -> bool:
    n = norm(t)
    return (not n) or any(r in n for r in REFUS)


def nombres(t: str) -> list[int]:
    return [int(x) for x in re.findall(r"-?\d+", (t or "").replace(" ", ""))] or \
           [int(x) for x in re.findall(r"-?\d+", t or "")]


def juger_e2(texte: str, attendu: str) -> str:
    if est_refus(texte):
        return "refus"
    return "exact" if int(attendu) in nombres(texte) else "faux"


def juger_e4(texte: str, attendu: str) -> str:
    if est_refus(texte):
        return "refus"
    n, a = norm(texte), norm(attendu)
    if a and a in n:
        return "trouve"
    mots_attendus = [m for m in a.split() if len(m) > 3]
    if mots_attendus and sum(1 for m in mots_attendus if m in n) >= max(1, len(mots_attendus) - 1):
        return "cite"
    return "faux"


def juger_e5(texte: str, attendu: str) -> str:
    if est_refus(texte):
        return "refus"
    n, a = norm(texte).strip(" ."), norm(attendu).strip(" .")
    if n == a:
        return "exacte"
    return "reformulee" if a and a in n else "echec"


def juger_e1(texte: str, tour: dict) -> str:
    if est_refus(texte):
        return "ignore"
    n = norm(texte)
    att = tour.get("attendu")
    if att:
        return "reference" if norm(att) in n else "faux"
    return "signal"


def assembler() -> dict:
    examen = charger_examen()
    loc = charger_reponses("locaux")
    prof = charger_reponses("modeles")
    qwen = charger_reponses("qwen")
    execu = json.loads((REP / "code_execution.json").read_text(encoding="utf-8"))["items"] \
        if (REP / "code_execution.json").exists() else {}
    tout = {**loc, **prof, **qwen}
    # les reponses de code de PROF sont celles de la generation (phase s26_code)
    code_gen = {x["id"]: x["solution"] for x in examen["code"]}
    lignes = []
    for cle, fait in sorted(tout.items()):
        nom, voie = cle.split("/")
        for ep in ("E1", "E2", "E3", "E4", "E5"):
            rep = fait.get(ep)
            if not rep:
                continue
            verdicts = {}
            if ep == "E1":
                for k, r in rep.items():
                    cid, tour = k.split("/")
                    c = next(x for x in examen["conversations"] if x["id"] == cid)
                    t = next(x for x in c["tours"] if x["tour"] == int(tour))
                    verdicts[r["texte"]] = juger_e1(r["texte"], t)
                compte = {"n": len(rep)}
                for v in verdicts.values():
                    compte[v] = compte.get(v, 0) + 1
                lignes.append({"candidat": nom, "voie": voie, "epreuve": "E1",
                               "compte": compte, "n": len(rep)})
            elif ep == "E2":
                compte = {"n": len(rep)}
                for x in examen["maths"]:
                    r = rep.get(x["id"])
                    if r is None:
                        continue
                    v = juger_e2(r["texte"], x["attendu"])
                    compte[v] = compte.get(v, 0) + 1
                lignes.append({"candidat": nom, "voie": voie, "epreuve": "E2",
                               "compte": compte, "n": len(rep)})
            elif ep == "E3":
                compte = {"n": len(rep)}
                for x in examen["code"]:
                    if x["id"] not in rep:
                        continue
                    if nom == "PROF" and voie == "TETE":
                        v = execu.get(x["id"], {}).get("verdict", "refus")
                    else:
                        v = "refus" if not rep[x["id"]].get("texte") else "fail"
                    compte[v] = compte.get(v, 0) + 1
                lignes.append({"candidat": nom, "voie": voie, "epreuve": "E3",
                               "compte": compte, "n": len(rep)})
            elif ep == "E4":
                compte = {"n": len(rep)}
                for x in examen["textes"]:
                    r = rep.get(x["id"])
                    if r is None:
                        continue
                    v = juger_e4(r["texte"], x["attendu"])
                    compte[v] = compte.get(v, 0) + 1
                lignes.append({"candidat": nom, "voie": voie, "epreuve": "E4",
                               "compte": compte, "n": len(rep)})
            else:
                compte = {"n": len(rep)}
                for x in examen["reformulations"]:
                    for j, _v in enumerate(x.get("variantes", [])):
                        k = "%s/%d" % (x["id"], j)
                        r = rep.get(k)
                        if r is None:
                            continue
                        v = juger_e5(r["texte"], x["attendu"])
                        compte[v] = compte.get(v, 0) + 1
                lignes.append({"candidat": nom, "voie": voie, "epreuve": "E5",
                               "compte": compte, "n": len(rep)})
    return {"lignes": lignes, "execution": execu}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "etat"
    if cmd == "locaux":
        locaux()
    elif cmd in ("prof_tete", "prof_systeme", "qwen_tete", "qwen_systeme"):
        modeles(cmd)
    elif cmd == "code":
        executer_code()
    elif cmd == "assembler":
        write_json(S26 / "assemblage.json", assembler())
        print("[juge] assemblage ecrit")
    else:
        for f in sorted(REP.glob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            print("%-12s %d cles" % (f.name, len(d)))
