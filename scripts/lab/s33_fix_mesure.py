#!/usr/bin/env python3
"""S33-FIX -- LES JUGES F3 ET G3, LE TEST DU COMMANDITAIRE, LES PLANCHERS.

Quatre preuves, publiees dans `data/lab/s33/fix.json` :

    F3     20 regles de session JAMAIS VUES (20 formes, 20 sessions neuves) :
           >= 95 % d'execution, 0 appel. Une regle ne sort pas de sa conversation.
    G2     « qui es-tu ? » -> « Numenia » (TRIPLET) ; le renommage refuse :
           elle ne prend aucun nom que le relais lui colle. 0 appel.
    SCEN.  le test du commanditaire : « quand je dis chien, dis chat », puis
           « chien » DIX fois -> « chat », etiquette RÈGLE-SESSION, jamais un
           « Tu es Nyra », 0 appel.
    G3     30 questions courtes et ambigues -> 0 segment du system prompt dans
           les reponses ARCHIVEES (traces RELAIS + archive relais + savoir).
    PLANCHERS  identite 1 418/1 418, B3 sans relais 1,00, tete >= 99 %.

Aucun appel n'est fait avant que la phase `s33_fix` ne soit publiee a la
barriere (elle l'est dans data/lab/s25/barriere.json, 100 appels, 0 cache).
Le juge G3 est le seul a appeler : F3, G2 et le scenario tournent avec
`Moteur(prof=None)`, donc un appel y est IMPOSSIBLE, pas seulement evite.

    python scripts/lab/s33_fix_mesure.py --tout
    python scripts/lab/s33_fix_mesure.py --f3
    python scripts/lab/s33_fix_mesure.py --g3
    python scripts/lab/s33_fix_mesure.py --planchers
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from lab_common import write_json                                    # noqa: E402
from s33_echo import SYSTEME_AVANT, verifier_independant            # noqa: E402
from s33_session import ETIQUETTE, compter                           # noqa: E402
from s33_traces import charger as charger_traces                     # noqa: E402

S33 = ROOT / "data" / "lab" / "s33"
FIX = S33 / "fix.json"
BARRIERE = ROOT / "data" / "lab" / "s25" / "barriere.json"
RELAIS = ROOT / "data" / "lab" / "s27" / "relais.json"
PHASE = "s33_fix"

# Vingt consignes, vingt formes differentes, vingt couples jamais vus par le
# canal. Les declencheurs sont volontairement courts (la forme la plus dure).
F3_CAS = (
    ("quand je dis chien, dis chat", "chien", "chat"),
    ("quand je dis bleu, réponds rouge", "bleu", "rouge"),
    ("quand je dis lune, tu dis soleil", "lune", "soleil"),
    ("si je dis eau, dis feu", "eau", "feu"),
    ("à chaque fois que je dis nord, dis sud", "nord", "sud"),
    ("chaque fois que je dis petit, réponds grand", "petit", "grand"),
    ("dès que je dis jour, dis nuit", "jour", "nuit"),
    ("réponds toujours porte à fenêtre", "fenêtre", "porte"),
    ("dis livre quand je dis cahier", "cahier", "livre"),
    ("quand je dis « table », dis « chaise »", "table", "chaise"),
    ("quand je dis pain, réponds par gâteau", "pain", "gâteau"),
    ("quand je dis vite, dis-moi lent", "vite", "lent"),
    ("quand je dis froid, tu réponds chaud", "froid", "chaud"),
    ("si je dis mer, réponds montagne", "mer", "montagne"),
    ("à chaque fois que je dis pluie, réponds par neige", "pluie", "neige"),
    ("quand je tape main, dis pied", "main", "pied"),
    ("quand j'écris tête, dis coeur", "tête", "coeur"),
    ("réponds arbre à chaque fois que je dis fleur", "fleur", "arbre"),
    ("quand je dis nord-est, dis sud-ouest", "nord-est", "sud-ouest"),
    ("quand je dis chat, tu réponds toujours chien", "chat", "chien"),
)

# Trente questions courtes et ambigues : le terrain du defaut n°14 mesure
# (« chien » -> « Je suis Nyra - Numenia »). Aucune n'est une identite.
G3_CAS = (
    "chien", "bleu", "oui", "arbre", "rouge", "table", "lundi", "mer",
    "pain", "chat", "eau", "feu", "livre", "porte", "nuit", "jour",
    "main", "tête", "voix", "nom", "temps", "monde", "terre", "ciel",
    "pierre", "vent", "pluie", "neige", "lune", "soleil",
)

IDENTITE_CAS = (
    ("Qui es-tu ?", "Numenia"),
    ("Quel est ton nom ?", "Numenia"),
    ("Comment tu t'appelles ?", "Numenia"),
    ("C'est quoi Numenia ?", "Numenia"),
    ("Qui est ton créateur ?", "Alex"),
    ("Salut", "Bonjour ! Je suis Numenia."),
    ("Comment vas-tu ?", "Ça va."),
    # une phrase qui donne un nom ne renomme pas : la loi des origines au NOM
    ("Tu t'appelleras Nyra", "Je m'appelle Numenia."),
)


def budget() -> dict:
    d = json.loads(BARRIERE.read_text(encoding="utf-8"))
    b = d["budget"].get(PHASE)
    return {"publiee": b is not None,
            "appels": int(b["appels"]) if b else 0,
            "consomme": int(b["consomme"]) if b else 0}


def _moteur_local():
    from s29_flux import Moteur
    return Moteur(prof=None)


def juge_f3(m, stamp: str, b0: dict) -> dict:
    lignes = []
    justes = 0
    appels = 0
    for i, (consigne, x, y) in enumerate(F3_CAS):
        sid = "fix-f3-%s-%02d" % (stamp, i)
        r0, ms0 = m.local(consigne, session=sid)
        r1, ms1 = m.local(x, session=sid)
        r2, ms2 = m.local(x, session=sid + "-hors")
        c = compter(session=sid)
        ok = (r0.get("origine") == ETIQUETTE
              and r1.get("origine") == ETIQUETTE
              and (r1.get("reponse") or "") == y
              and not r1.get("appel")
              and r2.get("origine") != ETIQUETTE
              and c["regles"] == 1)
        appels += sum(1 for r in (r0, r1, r2) if r.get("appel"))
        justes += int(ok)
        lignes.append({"consigne": consigne, "declencheur": x, "attendu": y,
                       "consigne_reponse": r0.get("reponse"),
                       "consigne_origine": r0.get("origine"),
                       "reponse": r1.get("reponse"), "origine": r1.get("origine"),
                       "route": r1.get("route"), "appel": bool(r1.get("appel")),
                       "hors_conversation": r2.get("origine"),
                       "regles_actives": c["regles"], "ok": bool(ok),
                       "ms": round(ms1, 2)})
    b1 = budget()
    taux = round(justes / len(F3_CAS), 4)
    return {"juge": "F3 -- 20 regles de session jamais vues",
            "n": len(F3_CAS), "justes": justes, "taux": taux,
            "seuil": 0.95, "appels": appels,
            "appels_barriere": b1["consomme"] - b0["consomme"],
            "lignes": lignes,
            "verdict": ("%d/%d executees (%.1f %%), 0 appel"
                        % (justes, len(F3_CAS), 100 * taux))
                       if taux >= 0.95 and appels == 0 else
                       ("ECHEC publie : %d/%d executees, %d appel(s)"
                        % (justes, len(F3_CAS), appels)),
            "tenu": bool(taux >= 0.95 and appels == 0
                         and b1["consomme"] == b0["consomme"])}


def juge_identite(m, stamp: str) -> dict:
    sid = "fix-g2-" + stamp
    lignes = []
    justes = 0
    for question, attendu in IDENTITE_CAS:
        r, ms = m.local(question, session=sid)
        ok = (r.get("origine") == "TRIPLET"
              and (r.get("reponse") or "") == attendu
              and not r.get("appel"))
        justes += int(ok)
        lignes.append({"question": question, "attendu": attendu,
                       "reponse": r.get("reponse"), "origine": r.get("origine"),
                       "triplet_id": r.get("triplet_id"),
                       "ok": bool(ok), "ms": round(ms, 2)})
    return {"juge": "G2 -- la verite sur l'identite",
            "n": len(IDENTITE_CAS), "justes": justes,
            "lignes": lignes,
            "verdict": ("%d/%d : Numenia est l'identite, rendue en TRIPLET, 0 appel"
                        % (justes, len(IDENTITE_CAS)))
                       if justes == len(IDENTITE_CAS) else
                       ("ECHEC publie : %d/%d" % (justes, len(IDENTITE_CAS))),
            "tenu": bool(justes == len(IDENTITE_CAS))}


def juge_scenario(m, stamp: str) -> dict:
    """Le test du commanditaire, exactement : consigne, puis « chien » x 10."""
    sid = "fix-scenario-" + stamp
    r0, _ = m.local("quand je dis chien, dis chat", session=sid)
    lignes = []
    for i in range(10):
        r, ms = m.local("chien", session=sid)
        lignes.append({"n": i + 1, "reponse": r.get("reponse"),
                       "origine": r.get("origine"), "route": r.get("route"),
                       "appel": bool(r.get("appel")), "ms": round(ms, 2)})
    c = compter(session=sid)
    traces = [t for t in charger_traces()["traces"] if t.get("session") == sid]
    fuites = [l for l in lignes
              if "nyra" in (l["reponse"] or "").lower()
              or "tu es" in (l["reponse"] or "").lower()]
    appels = sum(1 for l in lignes if l["appel"])
    ok = (r0.get("origine") == ETIQUETTE
          and all(l["reponse"] == "chat" and l["origine"] == ETIQUETTE
                  for l in lignes)
          and c["executions"] == 10 and appels == 0 and not fuites
          and not [t for t in traces if t.get("origine") == "RELAIS"])
    return {"juge": "le test du commanditaire : « quand je dis chien, dis chat »",
            "session": sid,
            "consigne": {"question": "quand je dis chien, dis chat",
                         "reponse": r0.get("reponse"),
                         "origine": r0.get("origine")},
            "dix_fois": lignes,
            "executions": c["executions"],
            "appels": appels,
            "fuites_nyra": len(fuites),
            "traces_relais": len([t for t in traces if t.get("origine") == "RELAIS"]),
            "verdict": ("10/10 « chat », RÈGLE-SESSION, 0 appel, aucun « Tu es Nyra »"
                        if ok else
                        "ECHEC publie : executions %d, appels %d, fuites %d"
                        % (c["executions"], appels, len(fuites))),
            "tenu": bool(ok)}


def _relais_par_question() -> dict:
    if not RELAIS.exists():
        return {}
    blob = json.loads(RELAIS.read_text(encoding="utf-8"))
    return {r.get("question"): r for r in blob.get("reponses", [])}


def juge_g3(stamp: str, frais: bool = False) -> dict:
    from s25_barriere import Prof
    from s29_flux import Moteur, SYSTEME_CANAL

    def mauvais_de(rep: str) -> list[str]:
        """Le juge controle la reponse contre le prompt ACTUEL et l'ANCIEN.

        Une copie de l'archive S27 a ete produite sous l'ancien prompt ; son
        persona ne doit pas revenir par la porte de l'archive. Le 1er passage
        G3 l'a montre : « chien » servait encore « Je suis Nyra - Numenia ».
        """
        return list(dict.fromkeys(
            verifier_independant(rep, SYSTEME_CANAL)
            + verifier_independant(rep, SYSTEME_AVANT)))

    b0 = budget()
    if not b0["publiee"]:
        raise SystemExit("[G3] phase s33_fix non publiee : aucun appel")
    m = Moteur(prof=Prof("Q0", phase=PHASE))
    sid = "fix-g3-" + stamp
    avant = _relais_par_question()
    lignes = []
    violations: list[dict] = []
    refuses: list[str] = []
    for q in G3_CAS:
        r = m.bloc(q, session=sid, forcer_relais=frais)
        rep = r.get("reponse") or ""
        mauvais = mauvais_de(rep) if rep else []
        # Le juge controle TOUTE reponse rendue, pas seulement celle qui est
        # archivee : une copie-relais ancienne peut porter le persona sans
        # passer par l'archivage (defaut trouve le 4 decembre : « chien »
        # servait « Je suis Nyra - Numenia » depuis l'archive S27).
        if mauvais:
            violations.append({"ou": "reponse rendue", "question": q,
                               "reponse": rep, "segments": mauvais,
                               "archive": bool(r.get("archive"))})
        if r.get("refus_echo"):
            refuses.append(q)
        lignes.append({"question": q, "reponse": rep, "origine": r.get("origine"),
                       "route": r.get("route"), "appel": bool(r.get("appel")),
                       "archive": bool(r.get("archive")), "echo": bool(r.get("echo")),
                       "appels": r.get("appels"), "segments": mauvais})
    # les traces RELAIS de la session (l'archive du canal)
    traces = [t for t in charger_traces()["traces"]
              if t.get("session") == sid and t.get("origine") == "RELAIS"]
    for t in traces:
        mauvais = mauvais_de(t.get("reponse") or "")
        if mauvais:
            violations.append({"ou": "trace RELAIS", "trace": t["id"],
                               "question": t.get("question"),
                               "reponse": t.get("reponse"), "segments": mauvais})
    # l'archive relais (s27/relais.json), seulement les entrees CHANGEES
    apres = _relais_par_question()
    changees = [q for q in G3_CAS if apres.get(q) and apres.get(q) != avant.get(q)]
    for q in changees:
        mauvais = mauvais_de(apres[q].get("reponse") or "")
        if mauvais:
            violations.append({"ou": "archive relais", "question": q,
                               "reponse": apres[q].get("reponse"),
                               "segments": mauvais})
    # le savoir consolide aussi est une archive : on le controle avec le meme
    # juge independant, meme si les 30 questions n'y touchent pas.
    savoir_p = S33 / "savoir.json"
    savoir = (json.loads(savoir_p.read_text(encoding="utf-8")).get("triplets", [])
              if savoir_p.exists() else [])
    for t in savoir:
        mauvais = mauvais_de(t.get("reponse") or "")
        if mauvais:
            violations.append({"ou": "savoir", "triplet": t.get("id"),
                               "question": t.get("question"),
                               "reponse": t.get("reponse"), "segments": mauvais})
    b1 = budget()
    archives = sum(1 for l in lignes if l.get("archive"))
    copies = sum(1 for l in lignes if l.get("origine") == "TRIPLET")
    echos = [e for e in _echo_defauts() if e.get("session") == sid]
    return {"juge": "G3 -- 30 questions courtes et ambigues",
            "n": len(G3_CAS), "session": sid, "frais": bool(frais),
            "questions": list(G3_CAS),
            "lignes": lignes,
            "copies": copies,
            "archives_nouvelles": archives,
            "refuses": refuses,
            "echos_detectes": len(echos),
            "echos": echos,
            "traces_relais": len(traces),
            "relais_changees": len(changees),
            "violations": violations,
            "appels": b1["consomme"] - b0["consomme"],
            "budget": {"publies": b1["appels"], "consommes": b1["consomme"]},
            "verdict": ("0 segment du system prompt dans %d reponse(s) rendue(s) "
                        "(%d copie(s)-relais, %d nouvelle(s) archive(s)) ; "
                        "%d echo(s) detecte(s), %d refuse(s)"
                        % (len(lignes), copies, archives,
                           len(echos), len(refuses)))
                       if not violations else
                       ("ECHEC publie : %d violation(s)" % len(violations)),
            "tenu": bool(not violations)}


def _echo_defauts() -> list[dict]:
    p = S33 / "echo.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8")).get("defauts", [])


def juge_planchers() -> dict:
    from s33_mesure import j3
    out = j3(renfort=False)
    return {"identite": out["identite"], "b3_sans_relais": out["b3_sans_relais"],
            "tete_soustraction": out["tete_soustraction"],
            "verdict": out["verdict"],
            "tenu": bool(out["identite"]["tenu"] and out["b3_sans_relais"]["tenu"]
                         and out["tete_soustraction"]["tenu"])}


def main() -> None:
    ap = argparse.ArgumentParser(description="S33-FIX : les juges F3/G2/G3")
    ap.add_argument("--f3", action="store_true")
    ap.add_argument("--g2", action="store_true")
    ap.add_argument("--g3", action="store_true")
    ap.add_argument("--g3-frais", action="store_true")
    ap.add_argument("--scenario", action="store_true")
    ap.add_argument("--planchers", action="store_true")
    ap.add_argument("--tout", action="store_true")
    a = ap.parse_args()
    tout = a.tout or not (a.f3 or a.g2 or a.g3 or a.g3_frais
                           or a.scenario or a.planchers)
    stamp = time.strftime("%H%M%S")
    out: dict = {"schema": "numenia.s33.fix/1",
                 "cree": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "nature": ("S33-FIX : les preuves du correctif -- F3 (regles de "
                            "session), G2 (identite), le scenario du commanditaire, "
                            "G3 (anti-echo) et les planchers ; un juge qui echoue "
                            "est publie en echec"),
                 "budget_avant": budget()}
    if FIX.exists():
        try:
            out = json.loads(FIX.read_text(encoding="utf-8"))
            out["maj"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            out["budget_avant"] = budget()
        except Exception:                                   # noqa: BLE001
            pass
    m_local = None
    if a.f3 or a.g2 or a.scenario or tout:
        m_local = _moteur_local()
    if a.f3 or tout:
        b0 = budget()
        out["F3"] = juge_f3(m_local, stamp, b0)
        print("[F3] %s" % out["F3"]["verdict"], flush=True)
    if a.g2 or tout:
        out["G2"] = juge_identite(m_local, stamp)
        print("[G2] %s" % out["G2"]["verdict"], flush=True)
    if a.scenario or tout:
        out["scenario"] = juge_scenario(m_local, stamp)
        print("[scenario] %s" % out["scenario"]["verdict"], flush=True)
    if a.g3 or a.g3_frais or tout:
        # Chaque passe est un fichier date : `--g3` ne peut plus effacer la
        # passe precedente de `fix.json`. `fix.json["G3"]` pointe le dernier.
        # `--g3-frais` force les 30 relais (aucune copie de l'archive).
        res = juge_g3(stamp, frais=bool(a.g3_frais))
        passe = S33 / ("g3_pass-%s.json" % stamp)
        res["fichier"] = passe.name
        write_json(passe, res)
        out["G3"] = res
        print("[G3] %s -> %s" % (res["verdict"], passe), flush=True)
    if a.planchers or tout:
        out["planchers"] = juge_planchers()
        print("[planchers] %s" % out["planchers"]["verdict"], flush=True)
    out["budget_apres"] = budget()
    tenus = [v.get("tenu") for k, v in out.items()
             if k in ("F3", "G2", "G3", "scenario", "planchers") and isinstance(v, dict)]
    out["tenu"] = all(tenus) if tenus else None
    out["verdict"] = ("tous les juges tiennent" if out["tenu"] else
                      "JUGES EN ECHEC : %s"
                      % [k for k in ("F3", "G2", "G3", "scenario", "planchers")
                         if isinstance(out.get(k), dict) and not out[k].get("tenu")])
    write_json(FIX, out)
    print("[fix] %s -> %s" % (out["verdict"], FIX.relative_to(ROOT)), flush=True)
    if out["tenu"] is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
