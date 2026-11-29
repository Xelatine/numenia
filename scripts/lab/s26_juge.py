#!/usr/bin/env python3
"""S26 phase 2/3 -- LE JUGE, LE TABLEAU DES DIX CHIFFRES, ET LE CHAT D'EXAMEN.

Le tableau publie 5 epreuves x 7 lignes x 2 voies. Une voie qui n'existe pas
est ecrite « — » : la tete du DOUBLE n'existe pas, le relais du TEMOIN non plus,
le calculateur d'un modele de langage non plus. Aucune case n'est remplie par
l'autre voie.

Reussite par epreuve, regle publiee :

    E1  « reference » : le fait declare est dans la reponse (120 tours juges)
    E2  « exact »     : le nombre calcule par la regle est dans la reponse
    E3  « pass »      : le programme passe le test cache du monde
    E4  « trouve »    : le span du passage est recopie
    E5  « exacte » ou « reformulee » : la valeur du fait est dans la reponse

Les refus sont comptes a part : le refus honnete n'est pas un echec, il est la
frontiere du savoir rendue visible.

    python scripts/lab/s26_juge.py tableau
    python scripts/lab/s26_juge.py chat
"""
from __future__ import annotations

import html as H
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

import re                                                            # noqa: E402

CANDIDATS = ("DOUBLE", "VIVANT-1", "VIVANT-2", "VIVANT-3", "TEMOIN", "PROF", "QWEN-0.5")
S26 = ROOT / "data" / "lab" / "s26"
EX = S26 / "examen"
REP = S26 / "reponses"
# Correction d'instrument publiee : sous la consigne libre, le maitre refuse en
# disant « je ne trouve pas » / « je n'ai pas d'informations sur » / « ne
# correspond a aucun pays connu ». Ces formules entrent dans le refus ; un refus
# n'est pas un echec, c'est la frontiere du savoir rendue visible.
REFUS = ("je ne sais pas", "je ne sais", "je ne dispose pas", "pas de contexte",
         "je ne connais pas", "je n'ai pas d'information", "je n'ai pas cette",
         "je ne trouve pas", "aucune information", "aucun pays", "aucune donnée",
         "je n'ai pas d'informations")


def write_json(chemin, objet) -> None:
    Path(chemin).write_text(json.dumps(objet, ensure_ascii=False, indent=1), encoding="utf-8")


def charger_examen() -> dict:
    return {nom: json.loads((EX / ("%s.json" % nom)).read_text(encoding="utf-8"))["items"]
            for nom in ("conversations", "maths", "code", "textes", "reformulations")}


def charger_reponses(nom: str) -> dict:
    f = REP / ("%s.json" % nom)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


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

EPREUVES = ("E1", "E2", "E3", "E4", "E5")
TITRES = {"E1": "conversation longue (200 tours de faits juges)",
          "E2": "maths reelles (100 calculs)",
          "E3": "code (30 programmes executes)",
          "E4": "recherche dans un texte (40 passages)",
          "E5": "question libre (150 reformulations)"}
REUSSITE = {"E1": ("reference",), "E2": ("exact",), "E3": ("pass",),
            "E4": ("trouve",), "E5": ("exacte", "reformulee")}
ABSENT = {
    ("DOUBLE", "TETE"): "aucune tete entrainee : le double S25 est copie + regles",
    ("TEMOIN", "SYSTEME"): "aucun relais : le temoin n'a jamais vu une paire Q&R",
}
ABSENT_EPREUVE = {
    ("PROF", "E2"): "aucun calculateur : le maitre n'a pas d'organe de calcul",
    ("PROF", "E3"): "aucun executeur : le code du maitre est juge par l'execution",
    ("PROF", "E5"): "aucune table de faits : le maitre repond de memoire",
    ("QWEN-0.5", "E2"): "aucun calculateur",
    ("QWEN-0.5", "E3"): "aucun executeur : le code est juge par l'execution",
    ("QWEN-0.5", "E5"): "aucune table de faits",
}


def organes(candidat: str, epreuve: str) -> tuple[str, ...]:
    if candidat == "DOUBLE":
        return ("SYSTEME",)
    if candidat == "TEMOIN":
        return ("TETE",)
    if candidat.startswith("VIVANT"):
        return ("SYSTEME", "TETE")
    return ("SYSTEME", "TETE") if epreuve in ("E1", "E4") else ("TETE",)


def absent(candidat: str, voie: str, epreuve: str) -> str | None:
    """La raison publiee d'une case « — », ou None si la case existe."""
    if candidat in ("PROF", "QWEN-0.5") and voie == "SYSTEME" \
            and (candidat, epreuve) in ABSENT_EPREUVE:
        return ABSENT_EPREUVE[(candidat, epreuve)]
    if voie not in organes(candidat, epreuve):
        return ABSENT.get((candidat, voie), "pas d'organe pour cette epreuve")
    return None


def table_reponses() -> dict:
    examen = charger_examen()
    rep: dict[str, dict] = {}

    def put(c: str, v: str, e: str, i: str, t: str) -> None:
        rep.setdefault("%s/%s/%s" % (c, v, e), {})[i] = t or ""

    for source in ("locaux", "modeles", "qwen"):
        for cle, fait in charger_reponses(source).items():
            c, v = cle.split("/")
            for e, d in fait.items():
                for i, r in d.items():
                    put(c, v, e, i, r.get("texte", ""))
    for c in examen["conversations"]:              # PROF TETE E1 = la generation
        for t, r in zip(c["tours"], c["reponses"]):
            put("PROF", "TETE", "E1", "%s/%d" % (c["id"], t["tour"]), r["texte"])
    for x in examen["code"]:                        # PROF TETE E3 = la generation
        put("PROF", "TETE", "E3", x["id"], x["solution"])
    return rep


def execu() -> dict:
    f = REP / "code_execution.json"
    return json.loads(f.read_text(encoding="utf-8"))["items"] if f.exists() else {}


def cellule(cand: str, voie: str, ep: str, rep: dict, examen: dict, ex: dict) -> dict:
    cle = "%s/%s/%s" % (cand, voie, ep)
    données = rep.get(cle, {})
    verdicts: dict[str, int] = {}
    n = 0
    if ep == "E1":
        for c in examen["conversations"]:
            for t in c["tours"]:
                if not t.get("attendu") or not t["texte"].rstrip().endswith("?"):
                    continue
                n += 1
                txt = données.get("%s/%d" % (c["id"], t["tour"]), "")
                if est_refus(txt):
                    verdicts["ignore"] = verdicts.get("ignore", 0) + 1
                elif norm(t["attendu"]) in norm(txt):
                    verdicts["reference"] = verdicts.get("reference", 0) + 1
                else:
                    verdicts["faux"] = verdicts.get("faux", 0) + 1
    elif ep == "E2":
        for x in examen["maths"]:
            if x.get("retire") or not x.get("question"):
                continue
            n += 1
            v = juger_e2(données.get(x["id"], ""), x["attendu"])
            verdicts[v] = verdicts.get(v, 0) + 1
    elif ep == "E3":
        for x in examen["code"]:
            n += 1
            if cand in ("PROF", "QWEN-0.5") and voie == "TETE":
                v = ex.get(cand, {}).get(x["id"], {}).get("verdict", "refus")
            else:
                v = "refus" if not données.get(x["id"], "").strip() else "fail"
            verdicts[v] = verdicts.get(v, 0) + 1
    elif ep == "E4":
        for x in examen["textes"]:
            if not x.get("valide"):
                continue
            n += 1
            v = juger_e4(données.get(x["id"], ""), x["attendu"])
            verdicts[v] = verdicts.get(v, 0) + 1
    else:
        for x in examen["reformulations"]:
            for j, _v in enumerate(x.get("variantes", [])):
                n += 1
                v = juger_e5(données.get("%s/%d" % (x["id"], j), ""), x["attendu"])
                verdicts[v] = verdicts.get(v, 0) + 1
    reussis = sum(verdicts.get(v, 0) for v in REUSSITE[ep])
    return {"candidat": cand, "voie": voie, "epreuve": ep, "n": n,
            "reussis": reussis, "refus": verdicts.get("refus", 0) +
            verdicts.get("ignore", 0), "verdicts": verdicts,
            "taux": round(reussis / max(1, n), 4)}


def tableau() -> dict:
    examen = charger_examen()
    rep = table_reponses()
    ex = execu()
    cellules = []
    for ep in EPREUVES:
        for cand in CANDIDATS:
            for voie in ("SYSTEME", "TETE"):
                raison = absent(cand, voie, ep)
                if raison:
                    cellules.append({"candidat": cand, "voie": voie, "epreuve": ep,
                                     "absent": raison})
                    continue
                if not any(k.startswith("%s/%s/%s" % (cand, voie, ep)) for k in rep):
                    cellules.append({"candidat": cand, "voie": voie, "epreuve": ep,
                                     "absent": "non mesure (passe non jouee)"})
                    continue
                cellules.append(cellule(cand, voie, ep, rep, examen, ex))
    t = {"schema": "numenia.s26.tableau/1", "cellules": cellules,
         "epreuves": {e: TITRES[e] for e in EPREUVES},
         "candidats": list(CANDIDATS),
         "regle": "reussite = le verdict de l'epreuve ; le refus est compte a part",
         "execution": ex}
    write_json(S26 / "tableau.json", t)
    return t


def md(t: dict) -> str:
    lignes = ["# S26 — LE TABLEAU DE L'EXAMEN (5 épreuves × 7 lignes × 2 voies)", ""]
    for ep in EPREUVES:
        lignes += ["## %s — %s" % (ep, TITRES[ep]), "",
                   "| candidat | voie SYSTEME | voie TÊTE |", "|---|---|---|"]
        for cand in CANDIDATS:
            c = {x["voie"]: x for x in t["cellules"]
                 if x["epreuve"] == ep and x["candidat"] == cand}
            cells = []
            for v in ("SYSTEME", "TETE"):
                x = c.get(v, {})
                if x.get("absent"):
                    cells.append("— (%s)" % x["absent"])
                else:
                    cells.append("%d/%d = %.0f %% (refus %d)"
                                 % (x["reussis"], x["n"], 100 * x["taux"], x["refus"]))
            lignes.append("| %s | %s | %s |" % (cand, cells[0], cells[1]))
        lignes.append("")
    return "\n".join(lignes)


def html(t: dict) -> str:
    corps = []
    for ep in EPREUVES:
        corps.append("<h2>%s — %s</h2>" % (ep, H.escape(TITRES[ep])))
        corps.append("<table><tr><th>candidat</th><th>voie SYSTÈME</th>"
                     "<th>voie TÊTE</th></tr>")
        for cand in CANDIDATS:
            c = {x["voie"]: x for x in t["cellules"]
                 if x["epreuve"] == ep and x["candidat"] == cand}
            cells = []
            for v in ("SYSTEME", "TETE"):
                x = c.get(v, {})
                if x.get("absent"):
                    cells.append("<td class='abs'>— <span>%s</span></td>"
                                 % H.escape(x["absent"]))
                else:
                    cells.append("<td><b>%d/%d</b> · %.0f %%<span class='r'>refus %d"
                                 "</span></td>" % (x["reussis"], x["n"], 100 * x["taux"],
                                                   x["refus"]))
            corps.append("<tr><td class='cand'>%s</td>%s</tr>" % (cand, "".join(cells)))
        corps.append("</table>")
    return PAGE.replace("__CORPS__", "".join(corps))


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S26 - le tableau</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--ok:#3fb950;--abs:#5a6672}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:30px 28px 14px}
 h1{margin:0;font-size:17px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:18px 28px;max-width:1040px}
 h2{font-size:12px;letter-spacing:.1em;color:var(--dim);text-transform:uppercase;
    font-weight:400;margin:26px 0 6px}
 table{border-collapse:collapse;width:100%;font-size:12px}
 td,th{border:1px solid var(--ligne);padding:7px 10px;text-align:left}
 th{color:var(--dim);font-weight:400}
 td.cand{width:130px}
 td b{color:var(--ok)}
 td .r{color:var(--dim);font-size:11px;margin-left:8px}
 td.abs{color:var(--abs);font-size:11px}
 td.abs span{font-size:10.5px}
</style></head><body>
<header><h1>NUMENIA <span>· S26 · benchmark</span></h1>
<div class="sous">5 épreuves · 7 lignes · 2 voies · le refus est compté à part du faux</div>
</header><main>__CORPS__</main></body></html>
"""


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "tableau"
    if cmd == "tableau":
        t = tableau()
        (S26 / "tableau.md").write_text(md(t), encoding="utf-8")
        (S26 / "tableau.html").write_text(html(t), encoding="utf-8")
        print(md(t)[:3000])
        print("[tableau] ecrit data/lab/s26/tableau.{json,md,html}")


if __name__ == "__main__":
    main()
