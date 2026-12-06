#!/usr/bin/env python3
"""Serveur local S38 — cerveau assemblé + fusion sandbox.

Écoute **127.0.0.1:8768**, jamais 0.0.0.0.  Aucun modèle externe, aucun appel
réseau sortant.  Chaque conversation ouvre une copie ; la fusion n'est proposée
qu'à la fin et n'est exécutée qu'après un `oui` explicite.
"""

from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, Response, jsonify, request, stream_with_context  # noqa: E402

from mycelia.assembly import AssembledNumenia  # noqa: E402
from mycelia.b4 import GraftSpec, OrganOrigin  # noqa: E402
from mycelia.observation import ObservationProbe  # noqa: E402

HOST = "127.0.0.1"
PORT = 8768
LOCK = threading.RLock()
ENGINE: AssembledNumenia | None = None
PROBE: ObservationProbe | None = None
APP = Flask(__name__)
MAP_PAGE_PATH = ROOT / "mycelia" / "brainmap_page.html"

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Numenia S38 — assemblée</title>
<style>
:root{color-scheme:dark;--bg:#0b0e12;--panel:#121821;--line:#273241;--ink:#e7edf5;--muted:#8fa0b5;--accent:#70e0a8;--warm:#f0c674}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(900px 500px at 20% -10%,#183324 0,#0b0e12 60%);color:var(--ink);font:15px/1.55 system-ui,Segoe UI,sans-serif}
main{max-width:940px;margin:0 auto;padding:28px 18px 60px}h1{font-size:22px;margin:0 0 4px}h1 span{color:var(--accent)}
.sub{color:var(--muted);font-size:13px;margin-bottom:18px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;margin:14px 0;box-shadow:0 10px 30px #0004}
#log{height:340px;overflow:auto;padding:4px}.msg{margin:10px 0;padding:10px 12px;border-radius:10px;background:#0e141c;border:1px solid #1d2936}.msg.me{margin-left:18%;border-color:#2b4a3b}.msg .who{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}.msg .origin{font-size:11px;color:var(--warm);margin-top:6px}
.row{display:flex;gap:10px;align-items:center}input[type=text]{flex:1;background:#090d12;border:1px solid var(--line);color:var(--ink);border-radius:10px;padding:12px;font:inherit}button{background:var(--accent);color:#06110b;border:0;border-radius:10px;padding:11px 15px;font-weight:700;cursor:pointer}button.secondary{background:#273241;color:var(--ink)}button.warn{background:#f0c674;color:#1d1606}button:disabled{opacity:.45;cursor:not-allowed}
.tag{display:inline-block;border:1px solid #2e5b45;color:var(--accent);border-radius:999px;padding:2px 8px;font-size:11px;margin:2px 4px 2px 0}.muted{color:var(--muted);font-size:12px}.tests{white-space:pre-wrap;background:#090d12;border:1px solid var(--line);border-radius:10px;padding:10px;font:12px/1.45 ui-monospace,Consolas,monospace;max-height:180px;overflow:auto}
#fusion{display:none}.ok{color:var(--accent)}.bad{color:#ff8a8a}code{color:#c6d4e6}
</style></head><body><main>
<h1>Numenia <span>S38</span> — le cerveau assemblé</h1>
<div class="sub">noyau sparse + cortex BPE / résiduel / attention / alignement + mémoire étiquetée. Chaque conversation est une copie ; l'original ne bouge qu'après ton verdict.</div>
<div class="panel"><div id="log"></div>
<div class="row"><input id="q" type="text" autocomplete="off" placeholder="parle à Numenia… (dis-lui un fait : « je m'appelle… »)"><button id="send">Envoyer</button></div>
<div class="muted" style="margin-top:8px">Aucun system prompt. Réponse toujours accompagnée de son origine. Zéro garde d'opinion ; refus de la nuisance opérationnelle réelle seulement.</div></div>
<div class="panel"><div class="row"><button id="propose" class="secondary" disabled>Proposer la fusion</button><span id="state" class="muted">session en cours…</span><button id="newchat" class="secondary" style="margin-left:auto" disabled>Nouvelle conversation</button></div><div id="fusion"><div id="proposal" class="tests"></div><div class="row" style="margin-top:10px"><button id="yes" class="warn">Oui, fusionner le delta</button><button id="no" class="secondary">Non, détruire la copie</button></div></div></div>
<div class="panel"><span class="tag">plancher 1 418</span><span class="tag">0 poids externe</span><span class="tag">B3 local</span><span class="tag">B4 réversible</span><div id="status" class="muted" style="margin-top:8px"></div></div>
</main><script>
const $=id=>document.getElementById(id);let sid=null;
function add(who,text,origin){const d=document.createElement('div');d.className='msg '+(who==='moi'?'me':'');d.innerHTML='<div class="who">'+who+'</div><div>'+text.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</div>'+(origin?'<div class="origin">origine : '+origin.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</div>':'');$('log').appendChild(d);$('log').scrollTop=1e9;}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j;}
async function session(){const j=await api('/api/session',{});sid=j.session_id;$('state').textContent='session '+sid+' — copie sandbox';}
async function send(){const text=$('q').value.trim();if(!text||!sid)return;$('q').value='';add('moi',text);try{const j=await api('/api/chat',{session_id:sid,message:text});if(j.session_id&&j.session_id!==sid){sid=j.session_id;$('fusion').style.display='none';$('state').textContent='session '+sid+' — copie sandbox (nouvelle)';}add('numenia',j.answer,j.origin);if(j.appris)add('système','écriture locale : '+j.appris+' connexion(s) étiquetée(s)','B3');$('propose').disabled=!(j.delta>0);}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function newchat(){try{await session();$('log').innerHTML='';$('fusion').style.display='none';$('proposal').textContent='';$('q').disabled=false;$('send').disabled=false;$('q').value='';$('q').placeholder="parle à Numenia… (dis-lui un fait : « je m'appelle… »)";$('propose').disabled=true;$('newchat').disabled=true;$('q').focus();}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function propose(){try{const j=await api('/api/fusion/propose',{session_id:sid});$('fusion').style.display='block';$('proposal').textContent=JSON.stringify(j,null,2);$('state').textContent='proposition — attends ton verdict explicite';}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function verdict(v){try{const j=await api('/api/fusion/verdict',{session_id:sid,verdict:v});$('fusion').style.display='none';add('système',v==='oui'?('fusion '+j.statut+' : '+j.nb_connexions_transferees+' connexion(s) transférée(s)'):'fusion refusée : copie détruite', 'journal');$('propose').disabled=true;$('q').disabled=true;$('send').disabled=true;$('newchat').disabled=false;$('q').placeholder='session terminée — clique « Nouvelle conversation »';$('state').textContent='session terminée — clique « Nouvelle conversation »';}catch(e){add('système','erreur : '+e.message,'aucune');}}
$('send').onclick=send;$('q').onkeydown=e=>{if(e.key==='Enter')send()};$('propose').onclick=propose;$('newchat').onclick=newchat;$('yes').onclick=()=>verdict('oui');$('no').onclick=()=>verdict('non');
(async()=>{try{await session();const s=await api('/api/status');$('status').textContent='noyau '+s.core.nodes+' nœuds / '+s.core.edges+' arêtes · cortex '+s.cortex.params+' paramètres · mémoire '+s.memory.base+' connexions · greffes B4 : '+s.b4.map(x=>x.nom).join(', ')+' · plancher '+s.floor.justes+'/'+s.floor.n;}catch(e){add('système','serveur indisponible : '+e.message,'aucune');}})();
</script></body></html>"""


def engine() -> AssembledNumenia:
    if ENGINE is None:
        raise RuntimeError("cerveau non initialisé")
    return ENGINE


@APP.get("/")
def index():
    return PAGE


@APP.get("/health")
def health():
    with LOCK:
        current = engine()
        floor = current.floor()
    return jsonify(
        {
            "ok": True,
            "service": "numenia-s38",
            "host": HOST,
            "port": PORT,
            "floor": floor,
            "b3": True,
            "b4": True,
            "external_weights": 0,
            "no_system_prompt": True,
            "threat_rule": "refusal only for real operational harm, never a subject",
        }
    )


@APP.get("/api/status")
def status():
    with LOCK:
        return jsonify(engine().status())


@APP.post("/api/session")
def open_session():
    body = request.get_json(silent=True) or {}
    subject = str(body.get("subject", "commanditaire"))[:80]
    with LOCK:
        sandbox = engine().open_session(subject=subject)
        return jsonify(
            {
                "ok": True,
                "session_id": sandbox.session_id,
                "subject": subject,
                "sandbox": True,
                "original_moved": False,
            }
        )


@APP.post("/api/chat")
def chat():
    body = request.get_json(silent=True) or {}
    message = " ".join(str(body.get("message", "")).split())
    if not message:
        return jsonify({"ok": False, "error": "message vide"}), 400
    with LOCK:
        current = engine()
        session_id = str(body.get("session_id", "")).strip()
        sandbox = current.sessions.get(session_id) if session_id else None
        if sandbox is None:
            sandbox = current.open_session()
        write = sandbox.learn(message)
        answer = sandbox.ask(message)
        snapshot = None
        observer = getattr(current, "observer", None)
        if observer is not None:
            try:
                snapshot = observer.last()
            except Exception:
                snapshot = None
    return jsonify(
        {
            "ok": True,
            "session_id": sandbox.session_id,
            "seq": snapshot.get("seq") if snapshot else None,
            "run_id": snapshot.get("run_id") if snapshot else None,
            "answer": answer["answer"],
            "origin": answer["origin"],
            "memory": bool(answer.get("memory", False)),
            "appris": write["appris"],
            "connexions": write["connexions"],
            "refusees": write["refusees"],
            "delta": len(sandbox.new_edges),
            "latency_ms": answer.get("latency_ms"),
            "no_system_prompt": True,
        }
    )


@APP.post("/api/fusion/propose")
def fusion_propose():
    body = request.get_json(silent=True) or {}
    session_id = str(body.get("session_id", "")).strip()
    with LOCK:
        sandbox = engine().sessions.get(session_id)
        if sandbox is None:
            return jsonify({"ok": False, "error": "session inconnue ou détruite"}), 404
        proposal = sandbox.propose()
    return jsonify({"ok": True, **proposal})


@APP.post("/api/fusion/verdict")
def fusion_verdict():
    body = request.get_json(silent=True) or {}
    session_id = str(body.get("session_id", "")).strip()
    verdict = str(body.get("verdict", "")).strip().lower()
    if verdict not in ("oui", "non"):
        return jsonify({"ok": False, "error": "verdict explicite requis : 'oui' ou 'non'"}), 400
    with LOCK:
        sandbox = engine().sessions.get(session_id)
        if sandbox is None:
            return jsonify({"ok": False, "error": "session inconnue ou détruite"}), 404
        entry = sandbox.commit(verdict, note="verdict HTTP explicite")
    return jsonify({"ok": True, **entry})


@APP.get("/api/journal")
def journal():
    return jsonify(engine().journal.read())


# ---------------------------------------------------------------------------
# S39 — visualiseur temps réel.  La carte lit la matière, elle ne l'écrit pas.
# ---------------------------------------------------------------------------
@APP.get("/brainmap")
def brainmap_page():
    return Response(MAP_PAGE_PATH.read_text(encoding="utf-8"), mimetype="text/html")


@APP.get("/brainmap/data")
def brainmap_data():
    with LOCK:
        current = engine()
        probe = PROBE or ObservationProbe()
        return jsonify(probe.map_data(current))


@APP.get("/brainmap/history")
def brainmap_history():
    probe = PROBE
    snapshots = probe.history() if probe is not None else []
    return jsonify(
        {
            "schema": "numenia.s39.history/1",
            "run_id": probe.run_id if probe is not None else None,
            "snapshots": snapshots,
        }
    )


@APP.get("/brainmap/events")
def brainmap_events():
    """SSE : chaque réponse mesurée part vers la carte, sans écriture disque."""
    probe = PROBE
    if probe is None:
        return Response("event: passive\ndata: {}\n\n", mimetype="text/event-stream")

    def stream():
        channel = probe.subscribe()
        try:
            yield "retry: 1000\n\n"
            while True:
                try:
                    snapshot = channel.get(timeout=15)
                except queue.Empty:
                    yield ": keepalive\n\n"
                    continue
                kind = str(snapshot.get("kind", "answer")) if isinstance(snapshot, dict) else "answer"
                yield "event: " + kind + "\ndata: " + json.dumps(snapshot, ensure_ascii=False) + "\n\n"
        finally:
            probe.unsubscribe(channel)

    return Response(
        stream_with_context(stream()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def build() -> AssembledNumenia:
    return AssembledNumenia.from_artifacts()


def install_probe(engine: AssembledNumenia) -> ObservationProbe | None:
    """Installe la sonde comme greffe B4 ; fail-closed comme les cinq organes."""
    global PROBE
    probe = ObservationProbe()
    origin = OrganOrigin(
        "S39 T01 / sonde passive",
        "lecture seule des activations reelles ; cout mesure par T39-3",
        "S39",
    )
    spec = GraftSpec("sonde-observation", probe, origin)
    try:
        record = engine.registry.install(engine, spec, floor_check=engine.floor)
    except BaseException as exc:  # B4 : retirer et continuer en lecture passive
        engine.installations.append(
            {
                "nom": spec.name,
                "etat": "retirée",
                "raison": f"{type(exc).__name__}: {exc}",
                "origine": origin.to_dict(),
            }
        )
        PROBE = None
        return None
    probe.attach(engine)
    engine.installations.append(record)
    PROBE = probe
    return probe


def startup_gate(status_blob: dict, records: list[dict]) -> tuple[bool, str]:
    """Porte de démarrage : plancher 1 418 et cinq greffes vertes.

    Fonction pure pour être testable sans lancer Flask ; le serveur refuse de
    servir si elle retourne False.
    """
    floor = status_blob.get("floor", {}) if isinstance(status_blob, dict) else {}
    green = len(records) == 5 and all(
        row.get("etat") == "installée_et_plancher_tenu"
        and row.get("plancher", {}).get("justes") == 1418
        for row in records
    )
    if not floor.get("tenu") or floor.get("justes") != 1418:
        return False, f"plancher {floor.get('justes', -1)}/1418"
    if not green:
        return False, f"greffes vertes {len(records)}/5"
    return True, "plancher 1418 et 5/5 greffes"


def main() -> int:
    global ENGINE, HOST, PORT
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost"):
        raise SystemExit("S38 : le serveur est loopback seulement (127.0.0.1)")
    HOST, PORT = args.host, int(args.port)
    print("S38 — assemblage du cerveau…", flush=True)
    ENGINE = build()
    status_blob = ENGINE.status()
    records = ENGINE.installations
    gate_ok, gate_reason = startup_gate(status_blob, records)
    if not gate_ok:
        # Un serveur qui annonce « prêt » avec un plancher cassé serait pire
        # qu'un serveur qui ne démarre pas : on refuse, on note, on sort.
        ENGINE.journal.record_defect(
            {
                "n": 4,
                "quand": time.strftime("%Y-%m-%d"),
                "ou": "démarrage serveur S38",
                "symptome": "plancher ou greffes non verts au démarrage",
                "cause": "assemblage incomplet",
                "cout": "aucune session servie",
                "correction": "refus de démarrer",
                "resultat": "serveur arrêté avant toute réponse",
                "fichiers": ["scripts/s38_server.py"],
            }
        )
        print(
            "S38 REFUS : %s — serveur non démarré" % gate_reason,
            file=sys.stderr,
            flush=True,
        )
        return 1
    print(
        "S38 prêt : noyau %(n)d nœuds, cortex %(p)d paramètres, plancher %(f)d/%(f)d"
        % {
            "n": status_blob["core"]["nodes"],
            "p": status_blob["cortex"]["params"],
            "f": status_blob["floor"]["justes"],
        },
        flush=True,
    )
    probe = install_probe(ENGINE)
    if probe is None:
        print("S39 : sonde retirée — carte en lecture passive", file=sys.stderr, flush=True)
    else:
        print(
            "S39 : sonde-observation installée (greffe B4 de lecture, plancher %d/%d)"
            % (status_blob["floor"]["justes"], status_blob["floor"]["n"]),
            flush=True,
        )
    print("le serveur tourne, tu peux tester l'IA", flush=True)
    print(f"http://{HOST}:{PORT}  (loopback, aucun poids externe)", flush=True)
    print(f"la carte est prête : http://{HOST}:{PORT}/brainmap", flush=True)
    APP.run(host=HOST, port=PORT, debug=False, threaded=True, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
