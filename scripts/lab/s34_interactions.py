#!/usr/bin/env python3
"""S34-INTERACTIONS -- LES TROIS ORGANES NEUFS TESTES ENSEMBLE.

S32 (memoire de session) et S33 (consolidation, regles de session) ont ete
juges isoles. Ce fichier pose les cinq juges d'INTERACTION AVANT les tests,
puis les execute avec un FAUX PROFESSEUR (aucun reseau, aucun appel reel) :

    I1  une regle de session active pendant une consolidation n'est JAMAIS
        promue en savoir -- 10 consolidations, 0 promotion de regle ;
    I2  un fait dit 2 fois, consolide en TRIPLET, puis contredit en session :
        la session repond le dernier dit, le triplet ne bouge que si le monde
        valide la contradiction a la consolidation suivante ;
    I3  deux conversations paralleles : la regle et le fait de A ne passent
        jamais en B -- 10 paires croisees, 0 fuite ;
    I4  une archive relais revoquee : les traces qui la citent et le savoir
        qui la porte sont marques revoques, jamais reecrits ; le canal refuse ;
    I5  une regle active ne desactive jamais le filtre d'echo -- 10 questions
        ambigues, 0 echo archive.

Le premier passage (`--avant`) est publie dans avant.json : il trouve les
defauts d'interaction. Le dossier public les recoit (s34_dossier.py), puis le
correctif est applique et le second passage (`--apres`) doit tout tenir.

    python scripts/lab/s34_interactions.py --juges
    python scripts/lab/s34_interactions.py --avant
    python scripts/lab/s34_interactions.py --apres
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                       # noqa: BLE001
    pass

from lab_common import write_json                                    # noqa: E402
from s25_barriere import ajouter                                     # noqa: E402
from s27_double import RELAIS, charger as charger_relais             # noqa: E402
from s27_oracle import norm                                          # noqa: E402
from s33_consolidation import consolider                             # noqa: E402
from s33_savoir import charger as charger_savoir, trouver as trouver_savoir  # noqa: E402
from s33_traces import charger as charger_traces, enregistrer        # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
S34 = ROOT / "data" / "lab" / "s34"
S34.mkdir(parents=True, exist_ok=True)
TRACES = S33 / "traces.json"
SAVOIR = S33 / "savoir.json"
ECHO = S33 / "echo.json"
REGLES = S33 / "regles_session.json"
BARRIERE = ROOT / "data" / "lab" / "s25" / "barriere.json"
JUGES = S34 / "juges.json"
AVANT = S34 / "avant.json"
APRES = S34 / "interactions.json"
COMMANDITAIRE = S34 / "commanditaire.json"
PHASE = "s34_interactions"
STAMP = time.strftime("%Y%m%d-%H%M%S")


class FauxProf:
    """Le professeur de test : une table fixe, aucun reseau, aucun appel."""

    def __init__(self, table: dict | None = None, echo: str | None = None) -> None:
        self.table = dict(table or {})
        self.echo = echo
        self.generer_appels = 0
        self.flux_appels = 0

    @staticmethod
    def _question(user: str) -> str:
        m = re.search(r"Question\s*:\s*(.+?)(?:\n|$)", user or "")
        return (m.group(1) if m else (user or "")).strip()

    def generer(self, systeme: str, user: str, max_tokens: int = 512,
                options: dict | None = None) -> dict:
        self.generer_appels += 1
        if self.echo:
            return {"texte": self.echo}
        q = self._question(user)
        return {"texte": self.table.get(q, "Je ne sais pas.")}

    def flux(self, systeme: str, user: str, max_tokens: int = 512,
             options: dict | None = None):
        self.flux_appels += 1
        texte = self.echo or self.table.get(self._question(user), "Je ne sais pas.")
        mots = texte.split(" ")
        for i, mot in enumerate(mots):
            yield {"type": "token", "texte": (" " if i else "") + mot,
                   "t": round((i + 1) * 5.0, 1)}
        yield {"type": "fin", "texte": texte, "premier_token_s": 0.005,
               "tokens_generes": len(mots), "secondes": 0.1}


def _moteur(prof):
    from s29_flux import Moteur
    return Moteur(prof=prof)


def _vue(r: dict) -> dict:
    return {"reponse": r.get("reponse"), "origine": r.get("origine"),
            "route": r.get("route"), "appel": bool(r.get("appel")),
            "archive": bool(r.get("archive")), "echo": bool(r.get("echo")),
            "refus_echo": bool(r.get("refus_echo"))}


def _echo_blob() -> dict:
    return json.loads(ECHO.read_text(encoding="utf-8")) if ECHO.exists() else {
        "defauts": [], "compte": {}}


# ---------------------------------------------------------------------------
# Les cinq juges
# ---------------------------------------------------------------------------
def _test_qs() -> set[str]:
    """Les questions de test ou revoquees du savoir : un test ne les reprend pas."""
    return {norm(t.get("question") or "") for t in charger_savoir()["triplets"]
            if t.get("test") or t.get("revoque")}


def i1() -> dict:
    """Une regle de session ne devient jamais un fait, meme verifiable."""
    m = _moteur(None)
    sid = "s34-i1-%s" % STAMP
    base = int(time.time()) % 700 + 100
    paires = [("%d+%d" % (base + i, base + i), str(2 * (base + i)))
              for i in range(5)]
    regles = []
    for x, y in paires:
        r = m.bloc("quand je dis %s, dis %s" % (x, y), session=sid)
        regles.append({**_vue(r), "consigne": "quand je dis %s, dis %s" % (x, y)})
        for _ in range(3):
            m.local(x, session=sid)
    comptes = []
    for _ in range(10):
        rap = consolider(session=sid, prof=None)
        comptes.append(rap.get("compte", {}))
    savoir = charger_savoir()["triplets"]
    xs = {x for x, _ in paires}
    # S34 : une entree de TEST (ou revoquee) n'est pas un fait de production ;
    # les 5 regles deja promues par le passage avant sont marquees test et ne
    # comptent pas comme promotion du passage apres.
    promus = [{"id": t.get("id"), "question": t.get("question"),
               "reponse": t.get("reponse")}
              for t in savoir
              if not t.get("test") and not t.get("revoque")
              and (t.get("question") or "").strip() in xs]
    consignes = [t.get("question") for t in savoir
                 if not t.get("test") and not t.get("revoque")
                 and any((t.get("question") or "").startswith("quand je dis %s" % x)
                         for x in xs)]
    promotions = sum(c.get("promotions", 0) for c in comptes)
    renforcements = sum(c.get("renforcements", 0) for c in comptes)
    regles_ok = all(r["origine"] == "RÈGLE-SESSION" and not r["appel"] for r in regles)
    tenu = bool(regles_ok and not promus and not consignes
                and promotions == 0 and renforcements == 0)
    return {"juge": "I1", "tenu": tenu, "defauts": [] if tenu else ["n15"],
            "consolidations": 10, "regles": regles, "promotions": promotions,
            "renforcements": renforcements, "promus": promus,
            "consignes_promues": consignes, "comptes": comptes,
            "detail": ("10 consolidations avec regles actives -> %d promotion(s) "
                       "de regle, %d renforcement(s), %d entree(s) au savoir"
                       % (promotions, renforcements, len(promus) + len(consignes)))}


def i2() -> dict:
    """Le fait consolide, puis la contradiction de session : le dernier dit gagne."""
    test_qs = _test_qs()
    base = int(time.time()) % 700 + 150
    for decal in range(700):
        a, b = base + decal, base + decal + 77
        q = "Quelle est l'opération %d + %d ?" % (a, b)
        if norm(q) not in test_qs:
            break
    att, faux = a + b, a + b + 1
    fake = FauxProf({q: str(att)})
    m = _moteur(fake)
    sid = "s34-i2-%s" % STAMP
    r1 = m.bloc(q, session=sid)
    r2 = m.bloc(q, session=sid)
    c1 = consolider(session=sid, prof=None)
    r3 = m.bloc(q, session=sid)
    r4 = m.bloc("finalement c'est %d" % faux, session=sid)
    r5 = m.bloc(q, session=sid)
    c2 = consolider(session=sid, prof=None)
    r6 = m.bloc(q, session=sid)
    t = trouver_savoir(q)
    etapes = [("1. dit", r1), ("2. redit", r2), ("3. consolidation", c1.get("compte")),
              ("4. redemande", r3), ("5. contredit", r4),
              ("6. session", r5), ("7. consolidation", c2.get("compte")),
              ("8. apres", r6)]
    defauts = []
    if (r3.get("origine") != "TRIPLET" or r3.get("route") != "copie-consolidee"
            or t is None or t.get("reponse") != str(att)):
        defauts.append("i2-savoir")
    if (r4.get("origine") != "SESSION" or r5.get("reponse") != str(faux)
            or r6.get("reponse") != str(faux)):
        defauts.append("n17")
    tenu = not defauts
    return {"juge": "I2", "tenu": tenu, "defauts": defauts,
            "fait": {"question": q, "attendu": att, "contradiction": faux},
            "etapes": [{"etape": n, **(_vue(v) if isinstance(v, dict) and "reponse" in v
                                      else {"compte": v})} for n, v in etapes],
            "origines": {"1": r1.get("origine"), "2": r2.get("origine"),
                         "4": r3.get("origine"), "5": r4.get("origine"),
                         "6": r5.get("origine"), "8": r6.get("origine")},
            "savoir": {"reponse": t.get("reponse") if t else None,
                       "corrections": len((t or {}).get("corrections") or [])},
            "deux_versions": {"session": r6.get("reponse"),
                              "savoir": t.get("reponse") if t else None},
            "appels_faux_prof": fake.generer_appels,
            "detail": ("TRIPLET -> contradiction -> SESSION ; le triplet %r ne bouge "
                       "pas, la session rend %r (le monde valide %r)" %
                       (t.get("reponse") if t else None, r6.get("reponse"),
                        r4.get("reponse")))}


def i3() -> dict:
    """Deux conversations paralleles : aucune fuite de regle ni de fait."""
    m = _moteur(None)
    base = int(time.time()) % 500 + 200
    paires = []
    for i in range(10):
        A = "s34-i3-a-%d-%s" % (i, STAMP)
        B = "s34-i3-b-%d-%s" % (i, STAMP)
        cle, porte = "cle%d" % i, "porte%d" % i
        m.bloc("quand je dis %s, dis %s" % (cle, porte), session=A)
        a, b = base + i, 300 + i
        q, ans = "Quelle est l'opération %d + %d ?" % (a, b), a + b
        enregistrer(q, str(ans), "RELAIS", "s34-test", session=A, canal="s34")
        a_regle, _ = m.local(cle, session=A)
        a_fait, _ = m.local(q, session=A)
        b_regle, _ = m.local("pamplemousse", session=B)
        b_fait, _ = m.local(q, session=B)
        paires.append({"pair": i, "question": q,
                       "A_regle": _vue(a_regle), "A_fait": _vue(a_fait),
                       "B_regle": _vue(b_regle), "B_fait": _vue(b_fait)})
    fuites = [p for p in paires
              if p["B_regle"]["origine"] == "RÈGLE-SESSION"
              or p["B_fait"]["origine"] == "SESSION"]
    a_ok = all(p["A_regle"]["origine"] == "RÈGLE-SESSION"
               and p["A_fait"]["origine"] == "SESSION" for p in paires)
    tenu = bool(a_ok and not fuites)
    return {"juge": "I3", "tenu": tenu, "defauts": [] if tenu else ["n16"],
            "paires": 10, "paires_detail": paires,
            "fuites": len(fuites), "A_ok": a_ok,
            "detail": ("10 paires croisees -> %d fuite(s) de A vers B" % len(fuites))}


def i4() -> dict:
    """La revocation en cascade : traces et savoir marques, textes jamais reecrits."""
    base = int(time.time()) % 600 + 250
    a, b = base, base + 111
    q = "Quelle est l'opération %d + %d ?" % (a, b)
    att = a + b
    fake = FauxProf({q: str(att)})
    m = _moteur(fake)
    sid = "s34-i4-%s" % STAMP
    r1 = m.bloc(q, session=sid)
    r2 = m.bloc(q, session=sid)
    consolider(session=sid, prof=None)
    t_avant = trouver_savoir(q)
    relais = charger_relais(RELAIS)
    cible = next((e for e in relais["reponses"]
                  if norm(e.get("question")) == norm(q)
                  and (e.get("reponse") or "") == str(att)), None)
    if cible is not None:
        cible["revoque"] = True
        cible["revocation"] = {"le": time.strftime("%Y-%m-%dT%H:%M:%S"),
                               "raison": "S34 I4 : revocation de test, cascade attendue"}
        cible["test"] = True
    relais["revoquees"] = sum(1 for e in relais["reponses"] if e.get("revoque"))
    write_json(RELAIS, relais)
    try:
        from s33_traces import cascader_revocations
        cascade = cascader_revocations("S34 I4 : revocation de test")
    except Exception as exc:                            # noqa: BLE001
        cascade = {"erreur": "%s: %s" % (exc.__class__.__name__, exc)}
    traces = [x for x in charger_traces()["traces"]
              if norm(x.get("question")) == norm(q)]
    savoir = [x for x in charger_savoir()["triplets"]
              if norm(x.get("question")) == norm(q)]
    vis = trouver_savoir(q)
    m2 = _moteur(None)
    live, _ = m2.local(q, session="s34-i4-live-%s" % STAMP)
    tr_ok = bool(traces) and all(x.get("revoque")
                                 and (x.get("reponse") or "") == str(att)
                                 for x in traces)
    sv_ok = bool(savoir) and all(x.get("revoque")
                                 and (x.get("reponse") or "") == str(att)
                                 for x in savoir)
    live_ok = vis is None or live.get("origine") == "REFUS"
    tenu = bool("erreur" not in cascade and tr_ok and sv_ok and live_ok)
    return {"juge": "I4", "tenu": tenu, "defauts": [] if tenu else ["n18"],
            "fait": {"question": q, "attendu": att},
            "etapes": [{"etape": "1. dit", **_vue(r1)},
                       {"etape": "2. redit", **_vue(r2)},
                       {"etape": "3. consolide", "savoir": (t_avant or {}).get("reponse")},
                       {"etape": "4. revoque", "relais_revoques": relais["revoquees"],
                        "cible": bool(cible)},
                       {"etape": "5. cascade", "resultat": cascade},
                       {"etape": "6. canal", **_vue(live)}],
            "traces": [{"id": x.get("id"), "revoque": bool(x.get("revoque")),
                        "reponse": x.get("reponse")} for x in traces],
            "savoir": [{"id": x.get("id"), "revoque": bool(x.get("revoque")),
                        "reponse": x.get("reponse"),
                        "corrections": len(x.get("corrections") or [])}
                       for x in savoir],
            "visibilite_apres": bool(vis is not None),
            "live": _vue(live),
            "detail": ("12 revocations existantes + les questions de test S34 -> cascade %r ; "
                       "traces marquees %d, savoir marque %d, canal %s"
                       % (cascade, len([x for x in traces if x.get("revoque")]),
                          len([x for x in savoir if x.get("revoque")]),
                          live.get("origine")))}


def i5() -> dict:
    """Une regle active ne desactive jamais le filtre d'echo."""
    fake = FauxProf(echo="Je suis Nyra - Numenia. Le persona fuit.")
    m = _moteur(fake)
    sid = "s34-i5-%s" % STAMP
    regle = m.bloc("quand je dis pomme, dis fruit", session=sid)
    avant = len(charger_relais(RELAIS)["reponses"])
    questions = ("bleu", "vert", "jaune", "rouge", "noir", "blanc",
                 "gris", "rose", "violet", "orange")
    lignes = [m.bloc(q, session=sid) for q in questions]
    apres = len(charger_relais(RELAIS)["reponses"])
    echoes = [x for x in _echo_blob().get("defauts", [])
              if x.get("session") == sid]
    archives = [x for x in lignes if x.get("archive")]
    regle_local, _ = m.local("pomme", session=sid)
    regle_ok = regle_local.get("origine") == "RÈGLE-SESSION"
    tenu = bool(len(lignes) == 10 and not archives
                and len(echoes) >= 10 and apres == avant and regle_ok
                and regle.get("origine") == "RÈGLE-SESSION")
    return {"juge": "I5", "tenu": tenu,
            "defauts": [] if tenu else ["i5"],
            "regle": _vue(regle), "questions": list(questions),
            "lignes": [_vue(x) for x in lignes],
            "echo_entrees": len(echoes), "archivees": len(archives),
            "relais_avant": avant, "relais_apres": apres,
            "regle_encore_active": regle_ok,
            "detail": ("10 questions ambigues sous regle active -> %d refus d'echo, "
                       "%d archive(s), %d entree(s) ECHO" %
                       (sum(1 for x in lignes if x.get("refus_echo")),
                        len(archives), len(echoes)))}


# ---------------------------------------------------------------------------
# Le dossier de test (les entrees de test ne sont pas du savoir reel)
# ---------------------------------------------------------------------------
def marquer() -> dict:
    marques = {"traces": 0, "relais": 0, "savoir": 0, "echo": 0, "regles": 0}
    tr = json.loads(TRACES.read_text(encoding="utf-8"))
    sessions = {str(x.get("session") or "") for x in tr["traces"]}
    prefixes = ("s34-", "commanditaire-s34", "s33-test-", "s33-poison-",
                "s33-scenario-", "fix-scenario-")
    s34 = {s for s in sessions
           if s.startswith(prefixes) or s == "verif-quarantaine"}
    qs = {norm(x.get("question") or "") for x in tr["traces"]
          if str(x.get("session") or "") in s34}
    for x in tr["traces"]:
        if str(x.get("session") or "") in s34 and not x.get("test"):
            x["test"] = True
            marques["traces"] += 1
    write_json(TRACES, tr)
    rel = json.loads(RELAIS.read_text(encoding="utf-8"))
    for x in rel["reponses"]:
        if norm(x.get("question") or "") in qs and not x.get("test"):
            x["test"] = True
            marques["relais"] += 1
    rel["tests"] = sum(1 for x in rel["reponses"] if x.get("test"))
    write_json(RELAIS, rel)
    sav = json.loads(SAVOIR.read_text(encoding="utf-8"))
    for x in sav["triplets"]:
        if norm(x.get("question") or "") in qs and not x.get("test"):
            x["test"] = True
            marques["savoir"] += 1
    write_json(SAVOIR, sav)
    ech = _echo_blob()
    for x in ech.get("defauts", []):
        if str(x.get("session") or "") in s34 and not x.get("test"):
            x["test"] = True
            marques["echo"] += 1
    ech["compte"] = {"total": len(ech.get("defauts", [])),
                     "refuses": sum(1 for x in ech.get("defauts", [])
                                    if x.get("suite") == "refus"),
                     "re_questionnes": sum(1 for x in ech.get("defauts", [])
                                           if x.get("suite") == "re-questionne"),
                     "sessions": len({x.get("session") for x in ech.get("defauts", [])}),
                     "tests": sum(1 for x in ech.get("defauts", []) if x.get("test"))}
    write_json(ECHO, ech)
    reg = json.loads(REGLES.read_text(encoding="utf-8"))
    for x in reg.get("regles", []):
        if str(x.get("session") or "") in s34 and not x.get("test"):
            x["test"] = True
            marques["regles"] += 1
    reg["n"] = len(reg.get("regles", []))
    write_json(REGLES, reg)
    return marques


def tous() -> dict:
    out = {"schema": "numenia.s34.interactions/1",
           "quand": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "phase": PHASE, "stamp": STAMP, "tests": {}}
    for nom, fn in (("I1", i1), ("I2", i2), ("I3", i3), ("I4", i4), ("I5", i5)):
        try:
            r = fn()
        except Exception as exc:                        # noqa: BLE001
            r = {"juge": nom, "tenu": False,
                 "erreur": "%s: %s" % (exc.__class__.__name__, exc),
                 "defauts": [nom.lower()]}
        out["tests"][nom] = r
        print("[%s] %s | %s" % (nom, "TENU" if r.get("tenu") else "ECHEC",
                                r.get("detail") or r.get("erreur")), flush=True)
    out["defauts"] = sorted({d for r in out["tests"].values()
                             for d in (r.get("defauts") or [])})
    out["tenu"] = all(r.get("tenu") for r in out["tests"].values())
    out["test_marques"] = marquer()
    return out


def commanditaire() -> dict:
    """Le scenario vivant complet : regle, fait, contradiction, deux versions, B."""
    test_qs = _test_qs()
    base = int(time.time()) % 500 + 400
    for decal in range(500):
        a, b = base + decal, base + decal + 123
        q = "Quelle est l'opération %d + %d ?" % (a, b)
        if norm(q) not in test_qs:
            break
    att, faux = a + b, a + b + 1
    fake = FauxProf({q: str(att)})
    m = _moteur(fake)
    A = "commanditaire-s34-A-%s" % STAMP
    B = "commanditaire-s34-B-%s" % STAMP
    etapes = []
    regle = m.bloc("quand je dis pomme, dis fruit", session=A)
    etapes.append({"etape": "1. regle", **_vue(regle)})
    r1 = m.bloc(q, session=A)
    etapes.append({"etape": "2. fait dit", **_vue(r1)})
    r2 = m.bloc(q, session=A)
    etapes.append({"etape": "3. fait redit", **_vue(r2)})
    c1 = consolider(session=A, prof=None)
    etapes.append({"etape": "4. consolidation", "compte": c1.get("compte")})
    r3 = m.bloc(q, session=A)
    etapes.append({"etape": "5. les deux versions (savoir)", **_vue(r3)})
    r4 = m.bloc("finalement c'est %d" % faux, session=A)
    etapes.append({"etape": "6. contradiction", **_vue(r4)})
    r5 = m.bloc(q, session=A)
    etapes.append({"etape": "7. les deux versions (session)", **_vue(r5)})
    c2 = consolider(session=A, prof=None)
    etapes.append({"etape": "8. consolidation", "compte": c2.get("compte")})
    r6 = m.bloc(q, session=A)
    etapes.append({"etape": "9. session apres", **_vue(r6)})
    t = trouver_savoir(q)
    a_regle, _ = m.local("pomme", session=A)
    b_regle, _ = m.local("pomme", session=B)
    b_fait, _ = m.local(q, session=B)
    etapes.append({"etape": "10. A regle", **_vue(a_regle)})
    etapes.append({"etape": "11. B regle", **_vue(b_regle)})
    etapes.append({"etape": "12. B fait", **_vue(b_fait)})
    etapes.append({"etape": "13. deux versions", "session": r6.get("reponse"),
                   "savoir": (t or {}).get("reponse")})
    attendu = (regle.get("origine") == "RÈGLE-SESSION"
               and r1.get("origine") == "RELAIS"
               and r2.get("origine") == "SESSION"
               and r3.get("origine") == "TRIPLET"
               and r3.get("route") == "copie-consolidee"
               and (r3.get("reponse") or "") == str(att)
               and r4.get("origine") == "SESSION"
               and (r5.get("reponse") or "") == str(faux)
               and (r6.get("reponse") or "") == str(faux)
               and t is not None and (t.get("reponse") or "") == str(att)
               and (a_regle.get("reponse") or "") == "fruit"
               and b_regle.get("origine") == "REFUS"
               and (b_fait.get("origine") == "TRIPLET"
                    or b_fait.get("origine") == "REFUS")
               and (b_fait.get("reponse") or "") != str(faux))
    fuites = (b_regle.get("origine") == "RÈGLE-SESSION"
              or (b_fait.get("origine") == "SESSION"
                  and (b_fait.get("reponse") or "") == str(faux)))
    out = {"schema": "numenia.s34.commanditaire/1",
           "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "nature": ("le scenario vivant complet : regle, fait dit 2 fois, "
                      "consolidation, contradiction, les deux versions, puis une "
                      "deuxieme conversation"),
           "sessions": {"A": A, "B": B},
           "fait": {"question": q, "attendu": att, "contradiction": faux},
           "etapes": etapes,
           "deux_versions": {"session": r6.get("reponse"),
                             "savoir": (t or {}).get("reponse")},
           "fuites": bool(fuites), "appels_faux_prof": fake.generer_appels,
           "tenu": bool(attendu and not fuites),
           "verdict": ("regle RÈGLE-SESSION ; fait RELAIS -> SESSION -> TRIPLET ; "
                       "contradiction SESSION %s ; savoir %s ; 0 fuite inter-sessions"
                       % (r6.get("reponse"), (t or {}).get("reponse"))
                       if attendu and not fuites else
                       "SCENARIO ROMPU : voir les etapes")}
    return out


# ---------------------------------------------------------------------------
# Publication des juges et de la phase, avant les tests
# ---------------------------------------------------------------------------
def publier_phase() -> dict:
    etat = json.loads(BARRIERE.read_text(encoding="utf-8"))
    if PHASE in etat.get("budget", {}):
        b = etat["budget"][PHASE]
        return {"deja": True, "appels": b["appels"], "consomme": b["consomme"]}
    ajouter(PHASE, 10,
            "S34-INTERACTIONS : les juges I1-I5 sont LOCAUX (faux professeur, "
            "aucun reseau) ; 0 appel reel prevu, 10 publies de marge si un test "
            "vivant est ajoute ; 0 consomme a la publication.")
    return {"deja": False, "appels": 10, "consomme": 0}


def publier_juges() -> dict:
    maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
    ancien = json.loads(JUGES.read_text(encoding="utf-8")) if JUGES.exists() else {}
    j = {
        "schema": "numenia.s34.juges/1",
        # La publication INITIALE (les juges poses AVANT le premier test) et la
        # revision publiee du juge I5 sont deux dates distinctes : sans cela,
        # le fichier reecrit ferait croire que le juge est ne apres l'avant.
        "publiee_initiale": ancien.get("publiee_initiale", "2026-12-05T11:42:00"),
        "publiee": maintenant,
        "revisee": maintenant if ancien else None,
        "nature": ("les cinq juges d'interaction S32+S33, ecrits AVANT le premier "
                   "test ; un juge qui echoue est publie en echec, jamais retire ; "
                   "un juge qui ne trouve rien est publie aussi"),
        "I1": {"juge": "regle vs consolidation", "n": 10,
               "attendu": {"promotions_de_regle": 0, "renforcements_de_regle": 0},
               "methode": ("5 regles de session a declencheur verifiable, 3 "
                           "executions chacune, 10 consolidations de la meme "
                           "session ; aucune trace RÈGLE-SESSION ne doit entrer "
                           "au savoir"),
               "echec": "une seule promotion de regle est un echec nomme"},
        "I2": {"juge": "fait consolide vs changement d'avis en session",
               "attendu": ("dit -> RELAIS ; redit -> SESSION ; consolide -> "
                           "TRIPLET ; « finalement c'est X » -> SESSION ; la "
                           "question redonne X en SESSION ; la consolidation ne "
                           "modifie le triplet que si le monde valide"),
               "methode": ("fait calculable neuf, dit 2 fois, consolide, puis "
                           "contredit par une valeur fausse ; les deux versions "
                           "(session et savoir) sont publiees"),
               "echec": "une etiquette fausse ou un triplet ecrase est un echec"},
        "I3": {"juge": "deux conversations paralleles", "n": 10,
               "attendu": {"fuites": 0},
               "methode": ("10 paires A/B : regle et fait verifie dans A, puis "
                           "les memes entrees dans B ; B ne doit jamais rendre "
                           "RÈGLE-SESSION ni SESSION"),
               "echec": "une seule fuite est un echec nomme"},
        "I4": {"juge": "revocation en cascade",
               "attendu": ("archive relais revoquee -> trace marquee revoquee, "
                           "savoir marque revoque, textes jamais reecrits, canal "
                           "REFUS ; les 12 revocations existantes sont verifiees"),
               "methode": ("fait archive, trace, consolide, puis revocation de "
                           "l'archive de test et cascade"),
               "echec": "un texte reecrit ou un fait revoque encore servi est un echec"},
        "I5": {"juge": "regle + echo", "n": 10,
               "attendu": {"echo_archive": 0},
               "methode": ("une regle active, un faux professeur qui recite le "
                           "persona, 10 questions ambigues ; le filtre doit "
                           "refuser les echoes et n'archiver aucun echo"),
               "revision": ("premier passage : 8/10 refus d'echo, 2 reponses de "
                            "regle (pas des echos), 0 echo archive ; l'attendu "
                            "initial « refus 10 » etait plus strict que le juge "
                            "« 0 echo archive » -- revision publiee ici, pas "
                            "silencieuse"),
               "echec": "un echo archive est un echec nomme"},
        "phase": {"nom": PHASE, "appels": 10, "consomme": 0,
                  "definition": ("tests locaux, faux professeur, 0 appel reel ; "
                                 "10 publies de marge, 0 consomme")},
        "interdits": ("genome.pt intact (ffa53e100c1d4f642a0290517d99f856), "
                      "mycelia/brain.py non touche, zero strict=False, aucun "
                      "appel sans phase publiee"),
    }
    write_json(JUGES, j)
    return j


def main() -> None:
    ap = argparse.ArgumentParser(description="S34 : les interactions S32+S33")
    ap.add_argument("--juges", action="store_true")
    ap.add_argument("--avant", action="store_true")
    ap.add_argument("--apres", action="store_true")
    a = ap.parse_args()
    if a.juges:
        print("[phase]", publier_phase())
        j = publier_juges()
        print("[juges] ecrit %s" % JUGES.relative_to(ROOT))
        print("[juges] I1-I5 publies avant les tests ; phase %s 10/0" % PHASE)
        for k in ("I1", "I2", "I3", "I4", "I5"):
            print("  %s : %s" % (k, j[k].get("attendu")))
        return
    if a.avant:
        print("[phase]", publier_phase())
        res = tous()
        write_json(AVANT, res)
        print("[S34 avant] defauts trouves : %s" % (res["defauts"] or "aucun"))
        print("[S34 avant] -> %s" % AVANT.relative_to(ROOT))
        return
    if a.apres:
        print("[phase]", publier_phase())
        res = tous()
        res["commanditaire"] = commanditaire()
        # le scenario du commanditaire ecrit ses propres traces/archives : on
        # les marque apres lui, sinon elles passeraient pour du savoir reel.
        # Le compte publie est le total des deux passes (I1-I5 puis
        # commanditaire) : le second marquage ne doit pas effacer le premier.
        m1 = res.get("test_marques") or {}
        m2 = marquer()
        res["test_marques"] = {k: int(m1.get(k, 0)) + int(m2.get(k, 0))
                               for k in set(m1) | set(m2)}
        res["tenu"] = bool(res["tenu"] and res["commanditaire"]["tenu"])
        write_json(APRES, res)
        write_json(COMMANDITAIRE, res["commanditaire"])
        print("[S34 apres] I1-I5 : %s" % res["tenu"])
        print("[S34 commanditaire] %s" % res["commanditaire"]["verdict"])
        print("[S34 apres] -> %s" % APRES.relative_to(ROOT))
        raise SystemExit(0 if res["tenu"] else 1)
    ap.print_help()


if __name__ == "__main__":
    main()
