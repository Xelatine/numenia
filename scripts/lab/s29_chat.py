#!/usr/bin/env python3
"""S29 phase F2 -- LE FRONT : ON N'ENVOIE PLUS UNE QUESTION QUI N'EST PAS FINIE.

Le defaut n°7 : le systeme repond des la premiere lettre. Un champ qui envoie a
chaque frappe transforme une phrase de 100 mots en 600 requetes, et comme le
serveur repond une requete a la fois, l'attente grandit avec la longueur de la
phrase -- c'est le defaut n°8, et c'est le meme.

Trois regles, tenues par le front ET verifiables par le serveur :

    * debounce 800 ms : la frappe repousse l'envoi, elle ne le declenche plus ;
    * envoi immediat sur « ? », « ! », « . » : une phrase finie part tout de suite ;
    * bouton « Forcer » : l'envoyeur decide, meme sans ponctuation.

Chaque reponse affiche la phrase envoyee ENTIERE, telle que le serveur l'a
recue, et les compteurs : requetes, appels au professeur, cache.

`?naif=1` rejoue l'ancien comportement (envoi a chaque lettre) : c'est le temoin
du defaut, il ne sert qu'avec `--compteur` (aucun appel au professeur).

    python scripts/lab/s29_chat.py --port 8767
    python scripts/lab/s29_chat.py --port 8799 --compteur
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import Prof, charger as charger_barriere            # noqa: E402
from s27_double import archiver_relais                                # noqa: E402
from s27_oracle import S27, charger, norm                             # noqa: E402
from s27_oracle import Index                                          # noqa: E402
from s28_double import DoubleV3                                       # noqa: E402
from s28_tete import charger as charger_tete                           # noqa: E402
from s29_recherche import RetrouveurRapide                             # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"
ETAT: dict = {"requetes": 0, "appels": 0, "cache": 0}
VERROU = threading.Lock()
CACHE: dict[tuple[str, str], dict] = {}

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S29 — la phrase entière</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--regle:#58a6ff;
       --triplet:#3fb950;--tete:#bc8cff;--relais:#d29922;--refus:#8b949e;
       --compteur:#ff7b72}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:26px 28px 14px}
 h1{margin:0;font-size:16px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px}
 main{padding:22px 28px;max-width:900px}
 .chips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
 .chip{border:1px solid var(--ligne);border-radius:999px;padding:5px 11px;
       color:var(--dim);font-size:11.5px;cursor:pointer;background:none}
 .chip:hover{color:var(--fg);border-color:var(--dim)}
 .barre{display:flex;gap:8px;align-items:stretch}
 input{flex:1;background:#0f1620;border:1px solid var(--ligne);color:var(--fg);
       padding:11px 13px;border-radius:6px;font:inherit;outline:none}
 input:focus{border-color:var(--regle)}
 button{background:#1b2532;border:1px solid var(--ligne);color:var(--fg);
        padding:11px 16px;border-radius:6px;font:inherit;cursor:pointer}
 button:active{background:#243040}
 .etat{display:flex;gap:14px;flex-wrap:wrap;color:var(--dim);font-size:11.5px;
       margin-top:8px;min-height:18px}
 .etat b{color:var(--fg);font-weight:500}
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
 .tag.COMPTEUR{color:var(--compteur);border-color:var(--compteur)}
 .tag.route{color:var(--dim);border-color:var(--ligne);text-transform:none;letter-spacing:0}
 .envoyee{color:var(--dim);font-size:11.5px;border-left:2px solid var(--ligne);
          padding-left:10px;margin-bottom:10px}
 .envoyee b{color:var(--fg);font-weight:500;display:block;font-size:13px;
            margin-top:3px;white-space:pre-wrap}
 .reponse{font-size:15px;white-space:pre-wrap}
 .pied{color:var(--dim);font-size:11.5px;margin-top:12px;border-top:1px solid var(--ligne);
       padding-top:8px}
</style></head><body>
<header><h1>NUMENIA <span>· S29 · la phrase entière</span></h1>
<div class="sous">la réponse part quand la question est finie : ponctuation, ou 800 ms de
silence, ou « Forcer » — la phrase envoyée s'affiche entière</div></header>
<main>
 <div class="chips">
  <button class="chip">Quel est le résultat de l'addition de 345 et 678 ?</button>
  <button class="chip">Quelle est la langue officielle de Fenzelgal ?</button>
  <button class="chip">Explique-moi pourquoi un double à triplets ne peut pas raisonner seul.</button>
 </div>
 <div class="barre">
  <input id="q" placeholder="Tapez : rien ne part avant la fin de la phrase…" autocomplete="off">
  <button id="force" title="envoyer maintenant, même sans ponctuation">Forcer</button>
 </div>
 <div class="etat">
  <span>souffle : <b id="souffle">—</b></span>
  <span>requêtes : <b id="req">0</b></span>
  <span>appels professeur : <b id="app">0</b></span>
  <span>cache : <b id="cac">0</b></span>
  <span id="mode"></span>
 </div>
 <div id="sortie"></div>
</main>
<script>
const naif = new URLSearchParams(location.search).get('naif') === '1';
const DEBOUNCE = 800;
const q = document.getElementById('q');
const sortie = document.getElementById('sortie');
const souffle = document.getElementById('souffle');
let timer = null, depart = 0, envois = 0;

document.getElementById('mode').textContent = naif
  ? 'mode naïf (témoin) : envoi à chaque lettre' : '';
document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
  q.value = c.textContent.trim(); q.focus(); planifier(DEBOUNCE);
});

function planifier(delai) {
  clearTimeout(timer);
  if (naif) { envoyer(); return; }
  depart = Date.now();
  souffle.textContent = delai + ' ms';
  timer = setTimeout(envoyer, delai);
}

q.addEventListener('input', () => {
  const dernier = q.value.slice(-1);
  if (naif) { envoyer(); return; }
  if ('?!.'.includes(dernier)) { planifier(0); }
  else { planifier(DEBOUNCE); }
});

document.getElementById('force').onclick = () => { clearTimeout(timer); envoyer(); };

async function envoyer() {
  clearTimeout(timer);
  const texte = q.value.trim();
  souffle.textContent = '—';
  if (!texte) return;
  envois += 1;
  const r = await fetch('/api/question', {method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({question: texte})});
  const d = await r.json();
  document.getElementById('req').textContent = d.requetes;
  document.getElementById('app').textContent = d.appels;
  document.getElementById('cac').textContent = d.cache_hits;
  const carte = document.createElement('div');
  carte.className = 'carte';
  carte.innerHTML = '<div class="etiquettes">' +
    '<span class="tag ' + d.origine + '">' + d.origine + '</span>' +
    '<span class="tag route">route · ' + d.route + '</span>' +
    (d.triplet_id ? '<span class="tag route">triplet ' + d.triplet_id + '</span>' : '') +
    (d.cache ? '<span class="tag route">servie du cache — 0 appel</span>' : '') +
    '</div>' +
    '<div class="envoyee">phrase envoyée, entière (' + d.mots + ' mots)' +
    '<b></b></div>' +
    '<div class="reponse"></div>' +
    '<div class="pied"></div>';
  carte.querySelector('.envoyee b').textContent = d.question;
  carte.querySelector('.reponse').textContent = d.reponse;
  carte.querySelector('.pied').textContent = d.pied;
  sortie.prepend(carte);
}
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
        if self.path in ("/", "/index.html", "/?naif=1"):
            self._envoyer(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/etat":
            with VERROU:
                corps = {"requetes": ETAT["requetes"], "appels": ETAT["appels"],
                         "cache_hits": ETAT["cache"], "cache": len(CACHE),
                         "compteur": ETAT.get("compteur", False)}
            self._envoyer(200, json.dumps(corps).encode("utf-8"), "application/json")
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
        if not question:
            self._envoyer(400, b'{"erreur":"vide"}', "application/json")
            return
        t0 = time.perf_counter()
        with VERROU:
            ETAT["requetes"] += 1
            cle = (norm(question), voie)
            servi = CACHE.get(cle)
            if servi is not None:
                ETAT["cache"] += 1
                r = servi
                cache = True
            elif ETAT.get("compteur"):
                r = {"reponse": "(compteur) requete recue : " + question[:40],
                     "origine": "COMPTEUR", "route": "compteur",
                     "triplet_id": None, "fiche_utilisee": False}
                CACHE[cle] = r
                cache = False
            else:
                double = ETAT["double"]
                avant = ETAT["appels"]
                r = double.repondre(question, "", voie=voie, max_tokens=160,
                                    source="chat")
                if r["route"] == "relais-vivant":
                    archiver_relais(question, "", r["reponse"], "relais-vivant", "chat-s29")
                    ETAT["appels"] += 1
                cache = False
                CACHE[cle] = r
            duree = time.perf_counter() - t0
            appels = ETAT["appels"]
            requetes = ETAT["requetes"]
            hits = ETAT["cache"]
        pied = ("%d requête(s) · %d appel(s) au professeur pour la session · "
                "%.0f ms" % (requetes, appels, duree * 1000))
        if cache:
            pied += " · servie du cache, 0 appel"
        self._envoyer(200, json.dumps({
            "question": question, "mots": len(question.split()),
            "reponse": r["reponse"], "origine": r["origine"], "route": r["route"],
            "triplet_id": r["triplet_id"], "fiche": r["fiche_utilisee"],
            "cache": cache, "requetes": requetes, "appels": appels,
            "cache_hits": hits, "pied": pied,
        }, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[chat29] " + (fmt % args) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="S29 : le chat de la phrase entière")
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--compteur", action="store_true",
                    help="aucun professeur : compte les requetes, repond instantanement")
    a = ap.parse_args()
    ETAT["compteur"] = bool(a.compteur)
    if a.compteur:
        print("[chat29] http://127.0.0.1:%d  (compteur seul, aucun appel possible)"
              % a.port, flush=True)
    else:
        o27 = charger(S27 / "oracle_v2.json")
        t28 = charger(S28 / "triplets.json")
        tete = charger_tete()
        prof = Prof("C1", phase="s29_front")
        ETAT["double"] = DoubleV3(o27, t28, tete=tete, prof=prof, live=True,
                                  chercheur=RetrouveurRapide(o27["triplets"]).retrouver)
        bar = charger_barriere()
        print("[chat29] http://127.0.0.1:%d  (%d triplets S28, tete %s, phase s29_front %d/%d)"
              % (a.port, len(t28["triplets"]), "chargee" if tete else "absente",
                 bar["budget"]["s29_front"]["consomme"],
                 bar["budget"]["s29_front"]["appels"]), flush=True)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    main()
