#!/usr/bin/env python3
"""S26 phase 3 (C1) -- LE CHAT DE L'EXAMEN : la route et la voie, a l'ecran.

Un bouton enchaîne les épreuves tour par tour. Chaque réponse porte son nom, sa
voie (SYSTÈME ou TÊTE) et sa route (copie / règle / tête / modèle / refus). Un
onglet « hors gabarit » montre les questions que j'ai posées moi-même, hors
examen : conversation sociale, code, suite suivie (S25 phase 4).

Rien n'est calculé dans la page : les réponses sont celles de l'examen déjà
payé, et la page le dit.

    python scripts/lab/s26_chat.py
"""
from __future__ import annotations

import html as H
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

S26 = ROOT / "data" / "lab" / "s26"
EX = S26 / "examen"
REP = S26 / "reponses"
CANDIDATS = ("DOUBLE", "VIVANT-1", "VIVANT-2", "VIVANT-3", "TEMOIN", "PROF", "QWEN-0.5")


def charger_examen() -> dict:
    return {nom: json.loads((EX / ("%s.json" % nom)).read_text(encoding="utf-8"))["items"]
            for nom in ("conversations", "maths", "code", "textes", "reformulations")}


def charger_reponses(nom: str) -> dict:
    f = REP / ("%s.json" % nom)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

S25 = ROOT / "data" / "lab" / "s25"


def rep(cand: str, voie: str, ep: str, i: str) -> dict:
    # PROF-TETE en E1 n'est pas dans reponses/modeles.json : c'est la generation
    # elle-meme, c'est-a-dire le transcript de la conversation.
    if cand == "PROF" and voie == "TETE" and ep == "E1":
        cid, tour = i.split("/")
        c = next((x for x in charger_examen()["conversations"] if x["id"] == cid), None)
        if c and 0 < int(tour) <= len(c["reponses"]):
            return {"texte": c["reponses"][int(tour) - 1]["texte"],
                    "route": "génération (historique)"}
    for f in ("locaux", "modeles", "qwen"):
        d = charger_reponses(f).get("%s/%s" % (cand, voie), {}).get(ep, {})
        if i in d:
            return d[i]
    return {}


def execu() -> dict:
    f = REP / "code_execution.json"
    return json.loads(f.read_text(encoding="utf-8"))["items"] if f.exists() else {}


def bloc(ep: str, question: str, attendu: str | None, ids: list[tuple[str, str, str]]) -> dict:
    reps = []
    for cand, voie, i in ids:
        r = rep(cand, voie, ep, i)
        txt = r.get("texte", "")
        if ep == "E3" and cand in ("PROF", "QWEN-0.5") and voie == "TETE":
            v = execu().get(cand, {}).get(i, {}).get("verdict", "?")
            reps.append({"qui": cand, "voie": voie, "route": "exécution : %s" % v,
                         "texte": txt.strip()[:600]})
        else:
            reps.append({"qui": cand, "voie": voie,
                         "route": r.get("route", "—"), "texte": txt})
    return {"question": question, "attendu": attendu, "reponses": reps}


def construire() -> dict:
    ex = charger_examen()
    groupes = []
    # E1 : les tours de faits de la premiere conversation
    c = ex["conversations"][0]
    items = []
    for t, r in zip(c["tours"], c["reponses"]):
        if not t.get("attendu"):
            continue
        ids = [("DOUBLE", "SYSTEME", "%s/%d" % (c["id"], t["tour"])),
               ("VIVANT-1", "TETE", "%s/%d" % (c["id"], t["tour"])),
               ("PROF", "TETE", "%s/%d" % (c["id"], t["tour"])),
               ("PROF", "SYSTEME", "%s/%d" % (c["id"], t["tour"]))]
        items.append(bloc("E1", t["texte"], t["attendu"], ids))
    groupes.append({"code": "E1", "titre": "conversation longue",
                    "note": "les faits sont déclarés au début ; PROF-TÊTE a l'historique, "
                            "PROF-SYSTÈME reçoit la fiche", "items": items})
    # E2
    items = []
    for x in ex["maths"]:
        if not x.get("question") or x.get("retire"):
            continue
        if len(items) >= 6:
            break
        ids = [("DOUBLE", "SYSTEME", x["id"]), ("VIVANT-1", "TETE", x["id"]),
               ("PROF", "TETE", x["id"])]
        items.append(bloc("E2", x["question"], x["attendu"], ids))
    groupes.append({"code": "E2", "titre": "maths réelles",
                    "note": "la réponse officielle est calculée par la règle, pas par le maître",
                    "items": items})
    # E3
    items = []
    for x in ex["code"]:
        if len(items) >= 5:
            break
        ids = [("PROF", "TETE", x["id"]), ("QWEN-0.5", "TETE", x["id"])]
        items.append(bloc("E3", x["tache"], "test : %s" % x["test"][:120], ids))
    groupes.append({"code": "E3", "titre": "code exécuté",
                    "note": "chaque programme passe ou ne passe pas le test caché du monde",
                    "items": items})
    # E4
    items = []
    for x in ex["textes"]:
        if not x.get("valide"):
            continue
        if len(items) >= 4:
            break
        ids = [("PROF", "SYSTEME", x["id"]), ("PROF", "TETE", x["id"]),
               ("DOUBLE", "SYSTEME", x["id"])]
        items.append(bloc("E4", x["question"], x["attendu"], ids))
        items[-1]["passage"] = x["passage"]
    groupes.append({"code": "E4", "titre": "recherche dans un texte",
                    "note": "le passage est fourni à la voie SYSTÈME, jamais à la voie TÊTE",
                    "items": items})
    # E5
    items = []
    for x in ex["reformulations"]:
        for j, v in enumerate(x.get("variantes", [])):
            if len(items) >= 4:
                break
            ids = [("PROF", "TETE", "%s/%d" % (x["id"], j)),
                   ("QWEN-0.5", "TETE", "%s/%d" % (x["id"], j))]
            items.append(bloc("E5", v, x["attendu"], ids))
        if len(items) >= 4:
            break
    groupes.append({"code": "E5", "titre": "question libre",
                    "note": "50 faits inventés, 3 reformulations : rien n'a été vu",
                    "items": items})
    # Hors gabarit : mes propres questions, deja payees en S25 phase 4
    f = S25 / "essais.json"
    if f.exists():
        s = json.loads(f.read_text(encoding="utf-8"))
        items = []
        for g in s["groupes"]:
            for l in g["lignes"][:2]:
                reps = []
                for nom in ("DOUBLE", "VIVANT-1"):
                    r = (l.get("locaux") or {}).get(nom)
                    if r:
                        reps.append({"qui": nom,
                                     "voie": "SYSTEME" if nom == "DOUBLE" else "TETE",
                                     "route": r["route"], "texte": r["reponse"]})
                p = l.get("prof") or {}
                reps.append({"qui": "PROF", "voie": "TETE", "route": "modèle",
                             "texte": p.get("texte", "—")})
                items.append({"question": l.get("question") or l.get("message", ""),
                              "attendu": l.get("attendu") or None,
                              "reponses": reps})
        groupes.append({"code": "LIBRE", "titre": "hors gabarit (S25 phase 4)",
                        "note": "mes questions sociales, de code et la suite suivie — "
                                "hors examen, posees a la main", "items": items})
    return {"schema": "numenia.s26.chat/1", "groupes": groupes}


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S26 - chat de l'examen</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--sys:#d29922;--tete:#58a6ff}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:28px 28px 12px}
 h1{margin:0;font-size:16px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:11.5px;margin-top:6px}
 .bar{display:flex;gap:8px;padding:12px 28px;border-bottom:1px solid var(--ligne);
      flex-wrap:wrap;align-items:center}
 button{background:#111823;color:var(--fg);border:1px solid var(--ligne);
        border-radius:8px;padding:6px 12px;font:inherit;font-size:12px;cursor:pointer}
 button:hover{border-color:#2d3a4a}
 button.on{background:#16202c;border-color:#2d3a4a}
 main{padding:18px 28px;max-width:900px}
 .titre{color:var(--dim);font-size:11.5px;margin:0 0 10px}
 .q{background:#111823;border:1px solid var(--ligne);border-radius:10px;
    padding:10px 14px;margin:14px 0 8px}
 .q b{color:var(--dim);font-weight:400;margin-right:8px;font-size:11px}
 .q i{display:block;color:var(--dim);font-style:normal;font-size:11px;margin-top:4px}
 .passage{background:#0e141b;border:1px dashed var(--ligne);border-radius:8px;
          padding:8px 12px;font-size:11.5px;color:var(--dim);margin:6px 0}
 .r{border:1px solid var(--ligne);border-radius:8px;padding:8px 12px;margin:6px 0}
 .r .h{font-size:10.5px;color:var(--dim);display:flex;gap:8px;align-items:center}
 .qui{color:var(--fg);font-size:12px}
 .v{border:1px solid var(--ligne);border-radius:20px;padding:0 7px}
 .sys{color:var(--sys);border-color:#3d3115}
 .tete{color:var(--tete);border-color:#17304d}
 .t{margin-top:4px;white-space:pre-wrap;font-size:12.5px}
 .pied{color:var(--dim);font-size:11px;margin-top:22px;border-top:1px solid var(--ligne);
       padding-top:10px;line-height:1.7}
 .pied b{color:var(--fg);font-weight:400}
</style></head><body>
<header><h1>NUMENIA <span>· S26 · le chat de l'examen</span></h1>
<div class="sous">5 épreuves · chaque réponse dit sa voie (SYSTÈME / TÊTE) et sa route
 (copie, règle, tête, modèle, refus, exécution) · réponses précalculées</div></header>
<div class="bar" id="bar"></div>
<main><div class="titre" id="titre"></div><div id="tour"></div>
<div class="pied"><b>Ce que la page fait.</b> Le bouton « tour suivant » enchaîne les
 questions de l'épreuve choisie. Rien n'est calculé ici : les réponses sont celles de
 l'examen déjà payé, figées dans <code>data/lab/s26/</code>. Une réponse marquée
 <span class="v sys">SYSTÈME</span> vient d'une table, d'une règle, d'un calcul, d'un
 span ou d'un texte fourni ; une réponse marquée <span class="v tete">TÊTE</span> vient
 des poids seuls. L'onglet « hors gabarit » montre mes propres questions, hors examen.</div>
</main>
<script>
const DATA = __DATA__;
const bar = document.getElementById('bar');
const tour = document.getElementById('tour');
const titre = document.getElementById('titre');
let courant = 0, etape = 0;
function dessiner() {
  const g = DATA.groupes[courant];
  bar.innerHTML = '';
  DATA.groupes.forEach((x, i) => {
    const b = document.createElement('button');
    b.textContent = x.code + ' · ' + x.titre;
    if (i === courant) b.className = 'on';
    b.onclick = () => { courant = i; etape = 0; dessiner(); };
    bar.appendChild(b);
  });
  const prev = document.createElement('button');
  prev.textContent = '↺ recommencer';
  prev.onclick = () => { etape = 0; dessiner(); };
  bar.appendChild(prev);
  const next = document.createElement('button');
  next.textContent = '▶ tour suivant';
  next.onclick = () => { if (etape < g.items.length) etape++; dessiner(); };
  bar.appendChild(next);
  titre.textContent = g.note + ' — ' + etape + '/' + g.items.length;
  tour.innerHTML = '';
  for (let i = 0; i < etape; i++) {
    const it = g.items[i];
    const q = document.createElement('div');
    q.className = 'q';
    q.innerHTML = '<b>vous</b>' + esc(it.question) +
      (it.attendu ? '<i>réponse officielle (le monde) : ' + esc(it.attendu) + '</i>' : '');
    tour.appendChild(q);
    if (it.passage) {
      const p = document.createElement('div');
      p.className = 'passage';
      p.textContent = it.passage;
      tour.appendChild(p);
    }
    it.reponses.forEach(r => {
      const d = document.createElement('div');
      d.className = 'r';
      d.innerHTML = '<div class="h"><span class="qui">' + esc(r.qui) +
        '</span><span class="v ' + (r.voie === 'SYSTEME' ? 'sys' : 'tete') + '">' +
        r.voie + '</span><span>' + esc(r.route) + '</span></div>' +
        '<div class="t">' + esc(r.texte || '—') + '</div>';
      tour.appendChild(d);
    });
  }
}
function esc(s) {
  return (s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;')
                  .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
dessiner();
</script></body></html>
"""


def main() -> None:
    data = construire()
    (S26 / "chat_session.json").write_text(json.dumps(data, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    page = PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    (S26 / "chat.html").write_text(page, encoding="utf-8")
    print("[chat] ecrit data/lab/s26/chat.html (%d epreuves, %d tours)"
          % (len(data["groupes"]), sum(len(g["items"]) for g in data["groupes"])))


if __name__ == "__main__":
    main()
