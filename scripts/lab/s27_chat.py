#!/usr/bin/env python3
"""S27 phase 3 (C1) -- LE CHAT DU TRADUCTEUR, TROIS ETIQUETTES PAR REPONSE.

Chaque reponse porte, affichees ensemble :

    1. l'ORGANE        DOUBLE (copie)  ou  PROF-RELAIS (appel vivant)
    2. le REGIME       copie · relais-maitre · refus
    3. la ROUTE        copie-exacte · copie-sens · copie-relais · relais-vivant · refus

Une question inconnue part au professeur vivant, compte a la barriere (phase
`s27_chat`) et sa reponse est archivee. Le compteur d'appels est affiche avec la
reponse : une reponse qui coute un appel le dit.

    python scripts/lab/s27_chat.py --port 8765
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

from s25_barriere import Prof, charger as charger_barriere          # noqa: E402
from s27_oracle import ORACLE, charger                              # noqa: E402
from s27_double import DoubleV2, archiver_relais                    # noqa: E402

ETAT: dict = {}
VERROU = threading.Lock()


def construire_double() -> DoubleV2:
    blob = charger(ORACLE)
    prof = Prof("C1", phase="s27_chat")
    return DoubleV2(blob["triplets"], prof=prof)


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S27 — le traducteur</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--ok:#3fb950;
       --relais:#d29922;--refus:#8b949e;--copie:#58a6ff}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:26px 28px 14px}
 h1{margin:0;font-size:16px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:22px 28px;max-width:860px}
 .chips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 14px}
 .chip{border:1px solid var(--ligne);border-radius:999px;padding:5px 11px;
       color:var(--dim);font-size:11.5px;cursor:pointer;background:none}
 .chip:hover{color:var(--fg);border-color:var(--dim)}
 form{display:flex;gap:8px}
 input{flex:1;background:#0f1620;border:1px solid var(--ligne);color:var(--fg);
       padding:11px 13px;border-radius:6px;font:inherit;outline:none}
 input:focus{border-color:var(--copie)}
 button{background:#1b2532;border:1px solid var(--ligne);color:var(--fg);
        padding:11px 18px;border-radius:6px;font:inherit;cursor:pointer}
 button:hover{border-color:var(--copie)}
 .carte{margin-top:18px;border:1px solid var(--ligne);border-radius:8px;
        padding:16px 18px;background:#0e141b}
 .etiquettes{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
 .tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;
      border-radius:4px;padding:3px 8px;border:1px solid}
 .tag.organe{color:var(--fg);border-color:var(--dim)}
 .tag.copie{color:var(--copie);border-color:var(--copie)}
 .tag.relais-maître{color:var(--relais);border-color:var(--relais)}
 .tag.refus{color:var(--refus);border-color:var(--refus)}
 .tag.route{color:var(--dim);border-color:var(--ligne);text-transform:none;
            letter-spacing:0}
 .question{color:var(--dim);font-size:12px;margin-bottom:6px}
 .reponse{font-size:15px;white-space:pre-wrap}
 .pied{color:var(--dim);font-size:11.5px;margin-top:12px;border-top:1px solid var(--ligne);
       padding-top:8px}
</style></head><body>
<header><h1>NUMENIA <span>· S27 · traducteur à triplets</span></h1>
<div class="sous">trois étiquettes par réponse : organe · régime · route — une réponse qui
coûte un appel le dit</div></header>
<main>
 <div class="chips">
  <button class="chip">Quelle est la capitale de Grayor ?</button>
  <button class="chip">Quelle est la capitale de Grayor et quel est son fleuve principal ?</button>
  <button class="chip">Explique-moi pourquoi le monde de 30 entités ne suffit pas à un traducteur fidèle.</button>
 </div>
 <form id="f"><input id="q" placeholder="Posez une question au double…" autocomplete="off">
  <button type="submit">Demander</button></form>
 <div id="sortie"></div>
</main>
<script>
const sortie = document.getElementById('sortie');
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
    headers:{'Content-Type':'application/json'}, body: JSON.stringify({question:q})});
  const d = await r.json();
  sortie.innerHTML = '<div class="carte">' +
    '<div class="etiquettes">' +
    '<span class="tag organe">' + d.organe + '</span>' +
    '<span class="tag ' + d.regime + '">' + d.regime + '</span>' +
    '<span class="tag route">route · ' + d.route + '</span>' +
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
            self._envoyer(400, b"{\"erreur\":\"json\"}", "application/json")
            return
        question = (charge.get("question") or "").strip()
        with VERROU:
            double = ETAT["double"]
            avant = ETAT["appels"]
            r = double.repondre(question, "", max_tokens=160, source="chat")
            if r["route"] == "relais-vivant":
                archiver_relais(question, "", r["reponse"], "relais-vivant", "chat")
                ETAT["appels"] += 1
            apres = ETAT["appels"]
        organe = "PROF-RELAIS" if r["regime"] == "relais-maître" else "DOUBLE"
        pied = ("%d appel(s) au professeur pour cette session · %d pour cette réponse"
                % (apres, apres - avant))
        if r["triplet_id"]:
            pied += " · triplet %s" % r["triplet_id"]
        self._envoyer(200, json.dumps({
            "question": question, "reponse": r["reponse"], "organe": organe,
            "regime": r["regime"], "route": r["route"],
            "fiche": r["fiche_utilisee"], "pied": pied,
        }, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[chat] " + (fmt % args) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="S27 : le chat du traducteur")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    ETAT["double"] = construire_double()
    ETAT["appels"] = 0
    bar = charger_barriere()
    ETAT["appels"] = 0
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print("[chat] http://127.0.0.1:%d  (%d triplets, phase s27_chat %d/%d appels)"
          % (a.port, len(ETAT["double"].triplets),
             bar["budget"]["s27_chat"]["consomme"], bar["budget"]["s27_chat"]["appels"]),
          flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
