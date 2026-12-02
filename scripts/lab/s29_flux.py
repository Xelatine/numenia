#!/usr/bin/env python3
"""S29-FLUX -- PENSER DES LE PREMIER MOT, PARLER CARACTERE PAR CARACTERE.

Trois chantiers, un seul canal :

    F1  la recherche incrementale O(1) par mot (S29) devient le MOTEUR de la
        reflexion precoce : chaque mot nouveau ajoute ses listes inversees au
        score courant, rien n'est recalcule depuis le debut ;
    F2  le robinet maitre : l'appel relais passe en `stream=True` (ollama NDJSON),
        chaque token est rendu des qu'il sort, le front l'ecrit a 30-60 car/s ;
        l'archivage attend la fin -- le scribe ne retarde pas le porte-voix ;
    F3  la reflexion precoce : des le premier mot discriminant, 1 a 3 triplets
        candidats sont proposes et le flux LOCAL commence a ecrire pendant la
        frappe. Si la suite change les candidats, le flux est RECULE (efface,
        compte) et les nouvelles candidates ecrivent -- le changement d'avis est
        visible, c'est une fonctionnalite.

Le canal ne se tait jamais : une ligne d'etat (ecoute / recherche / le maitre
reflechit avec le temps ecoule / ecrit) est emise au moins toutes les 250 ms
pendant un flux, et les caracteres sortent en continu.

Temoin : `?temoin=1` rejoue la reponse d'un bloc (le defaut n°9 : premier
caractere = temps total).

    python scripts/lab/s29_flux.py --port 8768
    python scripts/lab/s29_flux.py --port 8768 --temoin-seul
"""
from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s25_barriere import Prof                                      # noqa: E402
from s27_double import archiver_relais                              # noqa: E402
from s27_oracle import STOP, SYN, SYSTEME_LIBRE, S27, charger, norm  # noqa: E402
from s28_double import DoubleV3                                    # noqa: E402
from s28_tete import charger as charger_tete                        # noqa: E402
from s29_recherche import RetrouveurRapide                          # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"
PHASE = "s29_flux"
ETAT: dict = {"requetes": 0, "appels": 0, "recules": 0, "geles": 0, "temoin": 0}
SESSIONS: dict[str, dict] = {}
VERROU = threading.Lock()


# ---------------------------------------------------------------------------
# F1/F3 -- l'ecoute incrementale : chaque mot nouveau coute ses seules listes
# ---------------------------------------------------------------------------
class Ecoute:
    """Le score d'une question en cours de frappe, accumule mot par mot.

    Aucun balayage : un mot deja vu ne coute rien, un mot nouveau ajoute
    `poids[mot]` a ses seuls triplets. Le classement lit les candidats, pas la
    phrase. Un mot encore incomplet est expanse par prefixe (2 lettres minimum)
    pour que « Fen » trouve deja « Fenzelgal ».
    """

    def __init__(self, rapide: RetrouveurRapide, k: int = 3) -> None:
        self.r = rapide
        self.k = k
        self.vocab = list(rapide.postings)
        self._prefixes: dict[str, list[str]] = {}
        self.vus: set[str] = set()
        self.scores: dict[int, float] = defaultdict(float)
        self.dernier = ""          # une question neuve repart de zero

    def _prefixe(self, p: str) -> list[str]:
        if p not in self._prefixes:
            self._prefixes[p] = [m for m in self.vocab if m.startswith(p)][:8]
        return self._prefixes[p]

    def voir(self, texte: str) -> dict:
        t0 = time.perf_counter()
        if self.dernier and not texte.startswith(self.dernier):
            # l'utilisateur a efface ou change de question : rien de l'ancienne ne reste
            self.vus.clear()
            self.scores.clear()
        self.dernier = texte
        nq = norm(texte)
        parts = [p for tok in nq.split() for p in tok.split("'") if p]
        mots: list[str] = []
        for p in parts:
            if len(p) < 3 or p in STOP:
                continue
            mots.append(SYN.get(p, p))
        neufs = 0
        for m in mots:
            if m in self.vus:
                continue
            self.vus.add(m)
            p = self.r.postings.get(m)
            if not p:
                continue
            w = self.r.poids[m]
            for i in p:
                self.scores[i] += w
            neufs += 1
        # Le dernier mot PEUT etre incomplet : son expansion par prefixe est
        # PROVISOIRE. Elle n'entre pas dans le score accumule ; on la recalcule
        # a chaque frappe, sinon « orv » laisserait huit pays dans le score
        # meme apres « orvjorcel ». C'est ce qui fait qu'un changement d'avis
        # est possible : la candidate d'hier ne pese pas sur celle d'aujourd'hui.
        provisoire: dict[int, float] = defaultdict(float)
        if texte and parts and texte[-1] not in " ?!.,;:" and not texte.endswith(" "):
            dernier = parts[-1]
            if 2 <= len(dernier) < 24:
                for m in self._prefixe(dernier):
                    p = self.r.postings.get(SYN.get(m, m))
                    if not p:
                        continue
                    w = self.r.poids[SYN.get(m, m)]
                    for i in p:
                        provisoire[i] += w
        total = dict(self.scores)
        for i, w in provisoire.items():
            total[i] = total.get(i, 0.0) + w
        top = sorted(total.items(), key=lambda kv: (-kv[1], kv[0]))[: self.k]
        cands = []
        for i, s in top:
            t = self.r.triplets[i]
            cands.append({"id": t["id"], "question": t["question"],
                          "reponse": t["reponse"], "score": round(s, 3),
                          "attribut": (t.get("meta") or {}).get("attribut"),
                          "entite": (t.get("meta") or {}).get("entite")})
        return {"mots": len(parts), "mots_neufs": neufs, "declenche": bool(cands),
                "candidats": cands, "ms": round((time.perf_counter() - t0) * 1000, 3)}


# ---------------------------------------------------------------------------
# F2 -- le moteur : local d'abord, robinet maitre ensuite, archive a la fin
# ---------------------------------------------------------------------------
class Moteur:
    def __init__(self, prof: Prof | None = None) -> None:
        o27 = charger(S27 / "oracle_v2.json")
        t28 = charger(S28 / "triplets.json")
        self.rapide = RetrouveurRapide(o27["triplets"])
        # L'ecoute precoce lit TOUT le savoir a attribut (S27 + les 6 400 faits
        # S28) : une question de fait commence a s'ecrire des le premier mot
        # discriminant. Les 10 000 additions S28 n'y sont pas : un calcul ne se
        # devine pas, il se compile (REGLE) a la fin de la phrase.
        monde = o27["triplets"] + [t for t in t28["triplets"]
                                   if (t.get("meta") or {}).get("attribut")]
        self.table = RetrouveurRapide(monde)
        self.double = DoubleV3(o27, t28, tete=charger_tete(), prof=None, live=False,
                               chercheur=self.rapide.retrouver)
        self.prof = prof

    def local(self, question: str, fiche: str = "") -> tuple[dict, float]:
        """Le savoir local : regle, copie exacte, puis la table etendue.

        La table etendue (2 218 triplets : l'oracle + les 800 faits a attribut
        de S28) garde les DEUX regles dures de S29 -- classe d'attribut et
        entite nommee -- et le meme seuil. Elle ne remplace pas le double :
        elle prend le relais quand il refuse, et elle rend le triplet tel quel.
        """
        t0 = time.perf_counter()
        if fiche:
            # Un triplet archive EST le texte : dans le flux, la copie exacte
            # passe avant tout recalcul, sinon streamer reecrirait l'archive.
            c = (norm(question), norm(fiche))
            t = self.double.cles28.get(c) or self.double.cles27.get(c)
            if t is not None:
                return ({"reponse": t["reponse"], "origine": "TRIPLET",
                         "route": "copie-exacte", "triplet_id": t["id"],
                         "score": None, "fiche_utilisee": True},
                        (time.perf_counter() - t0) * 1000)
        r = self.double.repondre(question, fiche, max_tokens=160)
        if r["origine"] == "REFUS" and not fiche:
            t, score = self.table.retrouver(question)
            if t is not None:
                r = {"reponse": t["reponse"], "origine": "TRIPLET",
                     "route": "copie-sens-etendu", "triplet_id": t["id"],
                     "score": score, "fiche_utilisee": False}
        return r, (time.perf_counter() - t0) * 1000

    # -- le flux, tel que le navigateur le recoit -----------------------------
    def flux(self, question: str, fiche: str = ""):
        t0 = time.perf_counter()
        yield {"type": "etat", "etat": "recherche", "depuis": 0}
        r, ms = self.local(question, fiche)
        if r["origine"] != "REFUS":
            with VERROU:
                ETAT["geles"] += 1
            yield {"type": "local", "reponse": r["reponse"], "origine": r["origine"],
                   "route": r["route"], "triplet_id": r["triplet_id"],
                   "ms": round(ms, 1), "t": round(ms, 1), "appel": False}
            yield {"type": "fin", "reponse": r["reponse"], "appel": False,
                   "premier_ms": round(ms, 1),
                   "total_ms": round((time.perf_counter() - t0) * 1000, 1),
                   "archive": False}
            return
        if self.prof is None:
            yield {"type": "erreur", "erreur": "aucun professeur dans ce mode"}
            return
        # le maitre : un fil produit, ce generateur ecoute et bat l'etat
        q: queue.Queue = queue.Queue()
        debut = time.perf_counter()

        def travail() -> None:
            try:
                for ev in self.prof.flux(SYSTEME_LIBRE,
                                         "Question : %s\nRéponse :" % question, 160):
                    q.put(ev)
            except Exception as exc:                        # noqa: BLE001
                q.put({"type": "erreur", "erreur": str(exc)})

        threading.Thread(target=travail, daemon=True).start()
        premier_ms = None
        while True:
            try:
                ev = q.get(timeout=0.25)
            except queue.Empty:
                yield {"type": "etat", "etat": "maitre",
                       "depuis": round((time.perf_counter() - debut) * 1000)}
                continue
            if ev["type"] == "token":
                if premier_ms is None:
                    premier_ms = ev["t"]
                yield ev
            elif ev["type"] == "fin":
                # le scribe attend la fin : l'archive ne retarde aucun caractere
                archiver_relais(question, "", ev["texte"], "relais-vivant",
                                "chat-s29-flux")
                with VERROU:
                    ETAT["appels"] += 1
                    ETAT["geles"] += 1
                yield {"type": "fin", "reponse": ev["texte"], "appel": True,
                       "premier_ms": premier_ms,
                       "premier_token_ms": round(ev["premier_token_s"] * 1000, 1),
                       "total_ms": round((time.perf_counter() - t0) * 1000, 1),
                       "archive": True, "tokens_generes": ev["tokens_generes"]}
                return
            else:
                yield ev
                return

    # -- le temoin : la meme reponse, d'un bloc (defaut n°9) -------------------
    def bloc(self, question: str, fiche: str = "") -> dict:
        t0 = time.perf_counter()
        r, ms = self.local(question, fiche)
        if r["origine"] != "REFUS":
            return {"reponse": r["reponse"], "origine": r["origine"],
                    "route": r["route"], "appel": False, "archive": False,
                    "total_ms": round((time.perf_counter() - t0) * 1000, 1)}
        if self.prof is None:
            return {"erreur": "aucun professeur dans ce mode"}
        res = self.prof.generer(SYSTEME_LIBRE, "Question : %s\nRéponse :" % question, 160)
        archiver_relais(question, "", res["texte"], "relais-vivant", "chat-s29-flux")
        with VERROU:
            ETAT["appels"] += 1
            ETAT["geles"] += 1
        return {"reponse": res["texte"], "origine": "RELAIS", "route": "relais-vivant",
                "appel": True, "archive": True,
                "total_ms": round((time.perf_counter() - t0) * 1000, 1)}


MOTEUR: Moteur | None = None

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>NUMENIA S29-FLUX — penser dès le premier mot</title>
<style>
 :root{--bg:#0b0f14;--fg:#e6edf3;--dim:#8b98a5;--ligne:#1e2936;--regle:#58a6ff;
       --triplet:#3fb950;--tete:#bc8cff;--relais:#d29922;--refus:#8b949e;
       --precoce:#2dd4bf;--recul:#ff7b72}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--fg);
      font:14px/1.6 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
 header{border-bottom:1px solid var(--ligne);padding:26px 28px 14px}
 h1{margin:0;font-size:16px;letter-spacing:.14em;text-transform:uppercase}
 h1 span{color:var(--dim);letter-spacing:0}
 .sous{color:var(--dim);font-size:12px;margin-top:6px;max-width:760px}
 main{padding:22px 28px;max-width:960px}
 .chips{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
 .chip{border:1px solid var(--ligne);border-radius:999px;padding:5px 11px;
       color:var(--dim);font-size:11.5px;cursor:pointer;background:none}
 .chip:hover{color:var(--fg);border-color:var(--dim)}
 .barre{display:flex;gap:8px;align-items:stretch}
 input[type=text]{flex:1;background:#0f1620;border:1px solid var(--ligne);color:var(--fg);
       padding:11px 13px;border-radius:6px;font:inherit;outline:none}
 input[type=text]:focus{border-color:var(--regle)}
 button{background:#1b2532;border:1px solid var(--ligne);color:var(--fg);
        padding:11px 16px;border-radius:6px;font:inherit;cursor:pointer}
 button:active{background:#243040}
 .reglages{display:flex;gap:16px;align-items:center;margin-top:10px;color:var(--dim);
           font-size:11.5px;flex-wrap:wrap}
 .reglages input[type=range]{width:130px;vertical-align:middle}
 .etat{display:flex;gap:14px;flex-wrap:wrap;color:var(--dim);font-size:11.5px;
       margin-top:6px;min-height:18px}
 .etat b{color:var(--fg);font-weight:500}
 #vivant{color:var(--precoce)}
 .precoce{margin-top:16px;border:1px dashed #164e4a;border-radius:8px;
          padding:12px 14px;background:#0a1514}
 .precoce .titre{display:flex;gap:10px;align-items:center;color:var(--precoce);
                 font-size:11px;letter-spacing:.1em;text-transform:uppercase;
                 margin-bottom:6px}
 .precoce .texte{white-space:pre-wrap;font-size:14px;min-height:22px;color:#c9f5ef}
 .recul{color:var(--recul);font-size:11px}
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
 .envoyee{color:var(--dim);font-size:11.5px;border-left:2px solid var(--ligne);
          padding-left:10px;margin-bottom:10px}
 .envoyee b{color:var(--fg);font-weight:500;display:block;font-size:13px;
            margin-top:3px;white-space:pre-wrap}
 .reponse{font-size:15px;white-space:pre-wrap;min-height:24px}
 .reponse::after{content:"▌";color:var(--precoce);animation:clignote 1s steps(2) infinite}
 .reponse.fini::after{content:""}
 @keyframes clignote{50%{opacity:0}}
 .pied{color:var(--dim);font-size:11.5px;margin-top:12px;border-top:1px solid var(--ligne);
       padding-top:8px}
</style></head><body>
<header><h1>NUMENIA <span>· S29-FLUX · penser dès le premier mot</span></h1>
<div class="sous">la réponse commence pendant la frappe (réflexion précoce, locale, 0 appel) ;
la phrase finie ouvre le robinet du maître (stream, 1er token mesuré) ; les caractères
sortent à la cadence choisie et le canal ne se tait jamais.</div></header>
<main>
 <div class="chips">
  <button class="chip">Quelle est la capitale de Orvjorcel ?</button>
  <button class="chip">Quel est le résultat de l'addition de 345 et 678 ?</button>
  <button class="chip">Explique-moi pourquoi un double à triplets ne peut pas raisonner seul, et pourquoi le maître reste nécessaire quand la table ne trouve rien.</button>
 </div>
 <div class="barre">
  <input type="text" id="q" placeholder="Tapez : la réflexion commence au premier mot discriminant…" autocomplete="off">
  <button id="force" title="envoyer maintenant, même sans ponctuation">Forcer</button>
 </div>
 <div class="reglages">
  <span>cadence d'écriture <input type="range" id="cad" min="30" max="60" step="5" value="45">
   <b id="cadv">45</b> car/s</span>
  <span>témoin <a href="?temoin=1" style="color:inherit">?temoin=1</a> (réponse d'un bloc, défaut n°9)</span>
  <span>démo <a href="?tenir=1" style="color:inherit">?tenir=1</a> (la frappe ne part qu'au bouton Forcer)</span>
 </div>
 <div class="etat">
  <span>canal : <b id="vivant">écoute</b></span>
  <span>lus : <b id="lus">0 mot</b></span>
  <span>requêtes : <b id="req">0</b></span>
  <span>appels maître : <b id="app">0</b></span>
  <span>reculés : <b id="rec">0</b></span>
  <span>gelés : <b id="gel">0</b></span>
  <span id="mode"></span>
 </div>
 <div class="precoce" id="precoce">
  <div class="titre"><span>réflexion précoce · locale · 0 appel</span>
   <span class="recul" id="badge"></span></div>
  <div class="texte" id="ptexte"></div>
 </div>
 <div id="sortie"></div>
</main>
<script>
const params = new URLSearchParams(location.search);
const temoin = params.get('temoin') === '1';
const tenir = params.get('tenir') === '1';   // demo : aucune envoi automatique
const SID = Math.random().toString(36).slice(2);
const DEBOUNCE = 800;
const q = document.getElementById('q');
const sortie = document.getElementById('sortie');
const vivant = document.getElementById('vivant');
const ptexte = document.getElementById('ptexte');
const badge = document.getElementById('badge');
let timer = null, timerEcoute = null, seq = 0, topPrecoce = null, dernierTexte = '';

document.getElementById('mode').textContent = temoin
  ? 'mode témoin : la réponse arrive d\\'un bloc' : '';
const cad = document.getElementById('cad');
cad.oninput = () => { document.getElementById('cadv').textContent = cad.value; };
const cadence = () => Number(cad.value);

function machine(el, getCadence) {
  let tampon = '', i = 0, timer = null, attente = [];
  function fini() { const f = attente; attente = []; f.forEach(cb => cb()); }
  function tick() {
    if (i >= tampon.length) { timer = null; fini(); return; }
    el.textContent += tampon[i++];
    if (i >= tampon.length) { timer = null; fini(); return; }
    timer = setTimeout(tick, 1000 / getCadence());
  }
  return {
    pousser(t) { if (!t) return; tampon += t; if (!timer) tick(); },
    vider() { tampon = ''; i = 0; attente = []; if (timer) { clearTimeout(timer); timer = null; }
              el.textContent = ''; },
    quandVide(cb) { if (i >= tampon.length && !timer) cb(); else attente.push(cb); },
    reste() { return tampon.length - i; }
  };
}
const mPrecoce = machine(ptexte, cadence);

function tag(parent, texte, classe) {
  if (!texte) return;
  const s = document.createElement('span');
  s.className = 'tag ' + (classe || '');
  s.textContent = texte;
  parent.appendChild(s);
}
function setEtat(t) { vivant.textContent = t; }

function planifier(delai) {
  clearTimeout(timer);
  if (tenir) { document.getElementById('vivant').textContent = 'écoute (démo : Forcer pour envoyer)'; return; }
  timer = setTimeout(envoyer, temoin ? 0 : delai);
}

function planifierEcoute() {
  if (temoin) return;
  clearTimeout(timerEcoute);
  timerEcoute = setTimeout(ecouter, 60);
}

async function ecouter() {
  const texte = q.value;
  if (!texte.trim()) { mPrecoce.vider(); topPrecoce = null; document.getElementById('lus').textContent = '0 mot'; return; }
  const moi = ++seq;
  setEtat('recherche');
  let d;
  try {
    const r = await fetch('/api/ecoute?sid=' + SID + '&q=' + encodeURIComponent(texte));
    d = await r.json();
  } catch (e) { return; }
  if (moi !== seq) return;                       // une frappe plus recente a gagne
  document.getElementById('lus').textContent = d.mots + ' mot' + (d.mots > 1 ? 's' : '');
  document.getElementById('rec').textContent = d.recules;
  if (d.recul) {
    badge.textContent = '↺ reculé ×' + d.recules + ' — les nouvelles candidates écrivent';
    mPrecoce.vider();
  }
  if (d.candidats && d.candidats.length) {
    const top = d.candidats[0];
    if (top.id !== topPrecoce) {
      if (topPrecoce !== null && !d.recul) mPrecoce.vider();
      topPrecoce = top.id;
      mPrecoce.pousser(top.reponse);
      let sc = document.getElementById('score');
      if (!sc) {
        sc = document.createElement('span'); sc.id = 'score'; sc.className = 'tag route';
        document.querySelector('#precoce .titre').appendChild(sc);
      }
      sc.textContent = 'candidat ' + top.score;
    }
    setEtat('écrit (réflexion)');
  } else {
    setEtat('écoute');
  }
}

q.addEventListener('input', () => {
  planifierEcoute();
  if (temoin) return;
  const dernier = q.value.slice(-1);
  if ('?!.'.includes(dernier)) planifier(0); else planifier(DEBOUNCE);
});

document.getElementById('force').onclick = () => { clearTimeout(timer); envoyer(); };
document.querySelectorAll('.chip').forEach(c => c.onclick = () => {
  q.value = c.textContent.trim(); q.focus(); planifierEcoute(); planifier(DEBOUNCE);
});

async function envoyer() {
  clearTimeout(timer);
  const texte = q.value.trim();
  if (!texte || texte === dernierTexte) return;
  dernierTexte = texte;
  const carte = document.createElement('div');
  carte.className = 'carte';
  carte.innerHTML = '<div class="etiquettes"></div>' +
    '<div class="envoyee">phrase envoyée, entière (' + texte.split(/\\s+/).length + ' mots)<b></b></div>' +
    '<div class="reponse"></div><div class="pied"></div>';
  carte.querySelector('.envoyee b').textContent = texte;
  sortie.prepend(carte);
  const tags = carte.querySelector('.etiquettes');
  const zone = carte.querySelector('.reponse');
  const m = machine(zone, cadence);
  const t0 = performance.now();

  if (temoin) {
    setEtat('témoin : le bloc entier');
    const d = await (await fetch('/api/bloc?q=' + encodeURIComponent(texte))).json();
    zone.textContent = d.reponse || d.erreur || ''; zone.classList.add('fini');
    tag(tags, d.origine || 'REFUS'); tag(tags, 'route · ' + (d.route || '—'), 'route');
    tag(tags, 'témoin · bloc', 'route');
    tag(tags, '1er caractère · ' + Math.round(d.total_ms) + ' ms', 'route');
    carte.querySelector('.pied').textContent =
      'gelé à ' + Math.round(d.total_ms) + ' ms · le premier caractère est le dernier';
    setEtat('écoute');
    rafraichir();
    return;
  }

  setEtat('recherche');
  const r = await fetch('/api/flux?q=' + encodeURIComponent(texte) + '&sid=' + SID);
  const lecteur = r.body.getReader();
  const dec = new TextDecoder();
  let tampon = '';
  while (true) {
    const {value, done} = await lecteur.read();
    if (done) break;
    tampon += dec.decode(value, {stream: true});
    let i;
    while ((i = tampon.indexOf('\\n\\n')) >= 0) {
      const bloc = tampon.slice(0, i); tampon = tampon.slice(i + 2);
      if (bloc.indexOf('data: ') !== 0) continue;
      const ev = JSON.parse(bloc.slice(6));
      if (ev.type === 'etat') {
        setEtat(ev.etat === 'maitre'
          ? 'le maître réfléchit · ' + (ev.depuis / 1000).toFixed(1) + ' s'
          : ev.etat);
      } else if (ev.type === 'local') {
        tag(tags, ev.origine); tag(tags, 'route · ' + ev.route, 'route');
        tag(tags, 'local · 0 appel', 'route');
        tag(tags, '1er caractère · ' + Math.round(ev.ms) + ' ms', 'route');
        setEtat('écrit');
        m.pousser(ev.reponse);
      } else if (ev.type === 'token') {
        if (!carte.dataset.premier) {
          carte.dataset.premier = '1';
          tag(tags, 'RELAIS');
          tag(tags, 'route · relais-vivant', 'route');
          tag(tags, '1er token maître · ' + Math.round(ev.t) + ' ms', 'route');
          tag(tags, '1er caractère · ' + Math.round(performance.now() - t0) + ' ms', 'route');
        }
        setEtat('écrit');
        m.pousser(ev.texte);
      } else if (ev.type === 'fin') {
        m.quandVide(() => {
          zone.classList.add('fini');
          tag(tags, ev.archive ? 'gelé · archivé' : 'gelé · local', 'route');
          carte.querySelector('.pied').textContent = 'gelé à ' + Math.round(ev.total_ms) +
            ' ms · ' + (ev.appel ? '1 appel au maître' : '0 appel') +
            (ev.archive ? ' · scribe : archivage après la fin' : ' · rien à archiver');
          setEtat('écoute');
          rafraichir();
        });
      } else if (ev.type === 'erreur') {
        zone.textContent = 'erreur : ' + ev.erreur; zone.classList.add('fini');
        setEtat('écoute');
      }
    }
  }
}

async function rafraichir() {
  const d = await (await fetch('/api/etat')).json();
  document.getElementById('req').textContent = d.requetes;
  document.getElementById('app').textContent = d.appels;
  document.getElementById('rec').textContent = d.recules;
  document.getElementById('gel').textContent = d.geles;
}
setInterval(rafraichir, 2000);
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _corps(self, code: int, corps: bytes, type_: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, obj: dict) -> None:
        self._corps(200, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                    "application/json; charset=utf-8")

    def _sse(self, obj: dict) -> None:
        self.wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n")
                         .encode("utf-8"))
        self.wfile.flush()

    def do_GET(self) -> None:                                   # noqa: N802
        u = urlparse(self.path)
        p = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            self._corps(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif u.path == "/api/etat":
            with VERROU:
                d = dict(ETAT)
                d["sessions"] = len(SESSIONS)
            self._json(d)
        elif u.path == "/api/ecoute":
            q = (p.get("q") or [""])[0]
            sid = (p.get("sid") or ["-"])[0]
            if MOTEUR is None:
                self._json({"mots": 0, "candidats": [], "declenche": False,
                            "recul": False, "recules": 0, "ms": 0.0})
                return
            with VERROU:
                s = SESSIONS.setdefault(sid, {"ecoute": Ecoute(MOTEUR.table),
                                              "top": None, "recules": 0})
            res = s["ecoute"].voir(q)
            top = res["candidats"][0]["id"] if res["candidats"] else None
            recul = bool(top and s["top"] and top != s["top"])
            if recul:
                s["recules"] += 1
                with VERROU:
                    ETAT["recules"] += 1
            s["top"] = top
            res["recul"] = recul
            res["recules"] = s["recules"]
            self._json(res)
        elif u.path == "/api/flux":
            q = (p.get("q") or [""])[0].strip()
            if not q:
                self._json({"erreur": "vide"})
                return
            with VERROU:
                ETAT["requetes"] += 1
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            if MOTEUR is None:
                self._sse({"type": "erreur", "erreur": "moteur absent"})
                return
            try:
                for ev in MOTEUR.flux(q):
                    self._sse(ev)
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif u.path == "/api/bloc":
            q = (p.get("q") or [""])[0].strip()
            if not q or MOTEUR is None:
                self._json({"erreur": "vide"})
                return
            with VERROU:
                ETAT["requetes"] += 1
                ETAT["temoin"] += 1
            self._json(MOTEUR.bloc(q))
        else:
            self._corps(404, b"absent", "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[flux29] " + (fmt % args) + "\n")


def main() -> None:
    global MOTEUR
    ap = argparse.ArgumentParser(description="S29-FLUX : le canal vivant")
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--temoin-seul", action="store_true",
                    help="aucun professeur : le local repond, le reste est refuse")
    a = ap.parse_args()
    if a.temoin_seul:
        MOTEUR = Moteur(prof=None)
        print("[flux29] http://127.0.0.1:%d  (local seul, aucun appel possible)" % a.port,
              flush=True)
    else:
        MOTEUR = Moteur(prof=Prof("C1", phase=PHASE))
        print("[flux29] http://127.0.0.1:%d  (triplets %d, phase %s)"
              % (a.port, len(MOTEUR.rapide.triplets), PHASE), flush=True)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    main()
