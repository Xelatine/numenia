#!/usr/bin/env python3
"""S28 phase C3 -- LE CHAT DES QUATRE ORIGINES.

Chaque reponse affiche son ORIGINE et sa route :

    REGLE    regle compilee (voie A)     -- aucun appel
    TRIPLET  triplet archive (voie B)    -- aucun appel
    TETE     poids appris (voie C)       -- aucun appel
    RELAIS   maitre vivant               -- un appel, compte

Deux voies sont offertes pour une addition : « auto » (la regle) et « tete »
(les poids). C'est la meme question, deux origines : la loi 9 etendue.

    python scripts/lab/s28_chat.py --port 8766
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import Prof, charger as charger_barriere           # noqa: E402
from s27_double import archiver_relais                               # noqa: E402
from s27_oracle import S27, charger                                  # noqa: E402
from s28_double import DoubleV3                                      # noqa: E402
from s28_tete import charger as charger_tete                         # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"
ETAT: dict = {}
VERROU = threading.Lock()

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S28 — quatre origines</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--regle:#58a6ff;
       --triplet:#3fb950;--tete:#bc8cff;--relais:#d29922;--refus:#8b949e}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:26px 28px 14px}
 h1{margin:0;font-size:16px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:22px 28px;max-width:880px}
 .chips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
 .chip{border:1px solid var(--ligne);border-radius:999px;padding:5px 11px;
       color:var(--dim);font-size:11.5px;cursor:pointer;background:none}
 .chip:hover{color:var(--fg);border-color:var(--dim)}
 .voies{display:flex;gap:8px;margin:0 0 12px;font-size:11.5px;color:var(--dim)}
 .voie{border:1px solid var(--ligne);border-radius:5px;padding:4px 10px;cursor:pointer}
 .voie.actif{border-color:var(--regle);color:var(--regle)}
 form{display:flex;gap:8px}
 input{flex:1;background:#0f1620;border:1px solid var(--ligne);color:var(--fg);
       padding:11px 13px;border-radius:6px;font:inherit;outline:none}
 input:focus{border-color:var(--regle)}
 button{background:#1b2532;border:1px solid var(--ligne);color:var(--fg);
        padding:11px 18px;border-radius:6px;font:inherit;cursor:pointer}
 .carte{margin-top:18px;border:1px solid var(--ligne);border-radius:8px;
        padding:16px 18px;background:#0e141b}
 .etiquettes{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
 .tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;
      border-radius:4px;padding:3px 8px;border:1px solid}
 .tag.REGLE{color:var(--regle);border-color:var(--regle)}
 .tag.TRIPLET{color:var(--triplet);border-color:var(--triplet)}
 .tag.TETE{color:var(--tete);border-color:var(--tete)}
 .tag.RELAIS{color:var(--relais);border-color:var(--relais)}
 .tag.REFUS{color:var(--refus);border-color:var(--refus)}
 .tag.route{color:var(--dim);border-color:var(--ligne);text-transform:none;letter-spacing:0}
 .question{color:var(--dim);font-size:12px;margin-bottom:6px}
 .reponse{font-size:15px;white-space:pre-wrap}
 .pied{color:var(--dim);font-size:11.5px;margin-top:12px;border-top:1px solid var(--ligne);
       padding-top:8px}
</style></head><body>
<header><h1>NUMENIA <span>· S28 · quatre origines</span></h1>
<div class="sous">chaque réponse porte son origine : RÈGLE compilée · TRIPLET copié ·
TÊTE apprise · RELAIS maître — jamais confondues</div></header>
<main>
 <div class="chips">
  <button class="chip">Quelle est la capitale de Grayor ?</button>
  <button class="chip">Quel est le résultat de l'addition de 345 et 678 ?</button>
  <button class="chip">Quelle est la langue officielle de Fenzelgal ?</button>
  <button class="chip">Explique-moi pourquoi un double à triplets ne peut pas raisonner seul.</button>
 </div>
 <div class="voies">
  <span>voie pour l'addition :</span>
  <button class="voie actif" data-voie="auto">auto — règle</button>
  <button class="voie" data-voie="tete">tête — poids</button>
 </div>
 <form id="f"><input id="q" placeholder="Posez une question au double…" autocomplete="off">
  <button type="submit">Demander</button></form>
 <div id="sortie"></div>
</main>
<script>
const sortie = document.getElementById('sortie');
let voie = 'auto';
document.querySelectorAll('.voie').forEach(b => b.onclick = () => {
  voie = b.dataset.voie;
  document.querySelectorAll('.voie').forEach(x => x.classList.toggle('actif', x === b));
});
document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
  document.getElementById('q').value = c.textContent.trim();
  document.getElementById('q').focus();
});
document.getElementById('f').onsubmit = async (e) => {
  e.preventDefault();
  const q = document.getElementById('q').value.trim();
  if (!q) return;
  sortie.innerHTML = '<div class="carte"><div class="question">' + q +
    '</div><div class="reponse">…</div></div>';
  const r = await fetch('/api/question', {method:'POST',
    headers:{'Content-Type':'application/json'}, body: JSON.stringify({question:q, voie:voie})});
  const d = await r.json();
  sortie.innerHTML = '<div class="carte">' +
    '<div class="etiquettes">' +
    '<span class="tag ' + d.origine + '">' + d.origine + '</span>' +
    '<span class="tag route">route · ' + d.route + '</span>' +
    (d.triplet_id ? '<span class="tag route">triplet ' + d.triplet_id + '</span>' : '') +
    (d.fiche ? '<span class="tag route">fiche fournie</span>' : '') +
    '</div>' +
    '<div class="question">' + d.question + '</div>' +
    '<div class="reponse"></div>' +
    '<div class="pied">' + d.pied + '</div></div>';
  sortie.querySelector('.reponse').textContent = d.reponse;
};
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def _envoyer(self, code: int, corps: bytes, type_: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self) -> None:                       # noqa: N802
        if self.path in ("/", "/index.html"):
            self._envoyer(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        else:
            self._envoyer(404, b"absent", "text/plain; charset=utf-8")

    def do_POST(self) -> None:                      # noqa: N802
        if self.path != "/api/question":
            self._envoyer(404, b"absent", "text/plain")
            return
        n = int(self.headers.get("Content-Length", 0))
        try:
            charge = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            self._envoyer(400, b'{"erreur":"json"}', "application/json")
            return
        question = (charge.get("question") or "").strip()
        voie = charge.get("voie") or "auto"
        with VERROU:
            double = ETAT["double"]
            avant = ETAT["appels"]
            r = double.repondre(question, "", voie=voie, max_tokens=160, source="chat")
            if r["route"] == "relais-vivant":
                archiver_relais(question, "", r["reponse"], "relais-vivant", "chat-s28")
                ETAT["appels"] += 1
            apres = ETAT["appels"]
            ETAT["origines"][r["origine"]] += 1
        pied = "%d appel(s) au professeur pour cette session · %d pour cette réponse" \
               % (apres, apres - avant)
        if r["triplet_id"]:
            pied += " · triplet %s" % r["triplet_id"]
        self._envoyer(200, json.dumps({
            "question": question, "reponse": r["reponse"], "origine": r["origine"],
            "route": r["route"], "triplet_id": r["triplet_id"],
            "fiche": r["fiche_utilisee"], "pied": pied,
        }, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[chat] " + (fmt % args) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="S28 : le chat des quatre origines")
    ap.add_argument("--port", type=int, default=8766)
    a = ap.parse_args()
    o27 = charger(S27 / "oracle_v2.json")
    t28 = charger(S28 / "triplets.json")
    tete = charger_tete()
    prof = Prof("C1", phase="s28_chat")
    ETAT["double"] = DoubleV3(o27, t28, tete=tete, prof=prof, live=True)
    ETAT["appels"] = 0
    from collections import Counter
    ETAT["origines"] = Counter()
    bar = charger_barriere()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print("[chat] http://127.0.0.1:%d  (%d triplets S28, tete %s, phase s28_chat %d/%d)"
          % (a.port, len(t28["triplets"]), "chargee" if tete else "absente",
             bar["budget"]["s28_chat"]["consomme"], bar["budget"]["s28_chat"]["appels"]),
          flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
