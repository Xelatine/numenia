#!/usr/bin/env python3
"""Numenia S39 server — unified transformer + fusion v2, local only.

Run from the repository root:

    PYTHONPATH=. .venv/Scripts/python.exe scripts/s39_server.py --port 8768

Only 127.0.0.1 is bound.  No external model, no system prompt, no network call.
The production checkpoint is never overwritten by a rejected delta.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, Response, jsonify, request  # noqa: E402

from mycelia.core.chat import CoreEngine  # noqa: E402

HOST = "127.0.0.1"
LOCK = threading.RLock()
ENGINE: CoreEngine | None = None
APP = Flask(__name__)

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Numenia S39 — cerveau unifié</title>
<style>
:root{color-scheme:dark;--bg:#0b0e12;--panel:#121821;--line:#273241;--ink:#e7edf5;--muted:#8fa0b5;--accent:#70e0a8;--warm:#f0c674;--bad:#ff8a8a}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(900px 500px at 20% -10%,#183324 0,#0b0e12 60%);color:var(--ink);font:15px/1.55 system-ui,Segoe UI,sans-serif}
main{max-width:960px;margin:0 auto;padding:28px 18px 60px}h1{font-size:23px;margin:0 0 4px}h1 span{color:var(--accent)}
.sub{color:var(--muted);font-size:13px;margin-bottom:18px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;margin:14px 0;box-shadow:0 10px 30px #0004}
#log{height:350px;overflow:auto;padding:4px}.msg{margin:10px 0;padding:10px 12px;border-radius:10px;background:#0e141c;border:1px solid #1d2936}.msg.me{margin-left:18%;border-color:#2b4a3b}.msg .who{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}.msg .origin{font-size:11px;color:var(--warm);margin-top:6px}
.row{display:flex;gap:10px;align-items:center}input[type=text]{flex:1;background:#090d12;border:1px solid var(--line);color:var(--ink);border-radius:10px;padding:12px;font:inherit}button{background:var(--accent);color:#06110b;border:0;border-radius:10px;padding:11px 15px;font-weight:700;cursor:pointer}button.secondary{background:#273241;color:var(--ink)}button.warn{background:#f0c674;color:#1d1606}button:disabled{opacity:.45;cursor:not-allowed}
.tag{display:inline-block;border:1px solid #2e5b45;color:var(--accent);border-radius:999px;padding:2px 8px;font-size:11px;margin:2px 4px 2px 0}.muted{color:var(--muted);font-size:12px}.tests{white-space:pre-wrap;background:#090d12;border:1px solid var(--line);border-radius:10px;padding:10px;font:12px/1.45 ui-monospace,Consolas,monospace;max-height:260px;overflow:auto}
#fusion{display:none}.ok{color:var(--accent)}.bad{color:var(--bad)}code{color:#c6d4e6}
</style></head><body><main>
<h1>Numenia <span>S39</span> — un seul cerveau</h1>
<div class="sub">Un transformeur causal local, entraîné de zéro. Aucun system prompt, aucun poids externe. Chaque réponse porte son origine ; la fusion attend ton verdict.</div>
<div class="panel"><div id="log"></div>
<div class="row"><input id="q" type="text" autocomplete="off" placeholder="parle à Numenia…"><button id="send">Envoyer</button></div>
<div class="muted" style="margin-top:8px">Session directe : production. Pour apprendre un fait, ouvre une session sandbox et dis par exemple « je m'appelle Alex ».</div></div>
<div class="panel"><div class="row"><button id="session" class="secondary">Nouvelle session sandbox</button><button id="propose" class="secondary" disabled>Proposer la fusion</button><button id="newchat" class="secondary" disabled>Fermer la session</button><span id="state" class="muted">production</span></div>
<div id="fusion"><div id="proposal" class="tests"></div><div class="row" style="margin-top:10px"><button id="yes" class="warn">Oui, fusionner le delta</button><button id="no" class="secondary">Non, refuser</button></div></div></div>
<div class="panel"><span class="tag">loi 9 native</span><span class="tag">8 couches · 384</span><span class="tag">BPE local</span><span class="tag">0 poids externe</span><div id="status" class="muted" style="margin-top:8px"></div></div>
</main><script>
const $=id=>document.getElementById(id);let sid=null;
function add(who,text,origin){const d=document.createElement('div');d.className='msg '+(who==='moi'?'me':'');d.innerHTML='<div class="who">'+who+'</div><div>'+escapeHtml(text)+'</div>'+(origin?'<div class="origin">origine : '+escapeHtml(origin)+'</div>':'');$('log').appendChild(d);$('log').scrollTop=1e9;}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j;}
async function session(){try{const j=await api('/api/session',{});sid=j.session_id;$('state').textContent='session '+sid+' — copie sandbox';$('propose').disabled=true;$('newchat').disabled=false;$('fusion').style.display='none';add('système','copie sandbox ouverte. Le fait appris ici ne touche pas la production avant ton verdict.','sandbox');}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function send(){const text=$('q').value.trim();if(!text)return;$('q').value='';add('moi',text);try{const j=await api('/api/chat',{session_id:sid,message:text});add('numenia',j.answer,j.origin);if(j.learned&&j.learned.length){add('système','delta local : '+j.learned.map(f=>f.relation+' = '+f.answer).join(', '),'conversation');$('propose').disabled=false;}}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function propose(){if(!sid)return;try{const j=await api('/api/fusion/propose',{session_id:sid});$('fusion').style.display='block';$('proposal').textContent=JSON.stringify(j,null,2);$('state').textContent='proposition — attends ton verdict';}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function verdict(v){if(!sid)return;try{const j=await api('/api/fusion/verdict',{session_id:sid,verdict:v});$('fusion').style.display='none';add('système',v==='oui'?('fusion '+j.status+' : '+(j.applied||0)+' paramètres'):'fusion refusée : original intact','journal');$('propose').disabled=true;$('state').textContent='session terminée';$('newchat').disabled=false;}catch(e){add('système','erreur : '+e.message,'aucune');}}
async function closeSession(){if(sid){try{await api('/api/fusion/verdict',{session_id:sid,verdict:'non'});}catch(e){}}sid=null;$('fusion').style.display='none';$('propose').disabled=true;$('newchat').disabled=true;$('state').textContent='production';add('système','session fermée ; production inchangée','sandbox');}
$('send').onclick=send;$('q').onkeydown=e=>{if(e.key==='Enter')send()};$('session').onclick=session;$('propose').onclick=propose;$('newchat').onclick=closeSession;$('yes').onclick=()=>verdict('oui');$('no').onclick=()=>verdict('non');
(async()=>{try{const s=await api('/api/status');$('status').textContent='modèle '+s.parameters+' paramètres · identité '+((s.identity.passed??'—')+'/'+(s.identity.total??'—'))+' · vocab '+s.tokenizer.vocab_size+' · '+s.device+' · origine native : '+s.origins.total+' poids · fusion v2';}catch(e){add('système','serveur indisponible : '+e.message,'aucune');}})();
</script></body></html>"""


def engine() -> CoreEngine:
    if ENGINE is None:
        raise RuntimeError("cerveau S39 non initialisé")
    return ENGINE


@APP.get("/")
@APP.get("/brainmap")
def index():
    return PAGE


@APP.get("/health")
def health():
    with LOCK:
        current = engine()
        status = current.status()
    return jsonify(
        {
            "ok": True,
            "service": "numenia-s39-core",
            "host": HOST,
            "model": status["model"],
            "parameters": status["parameters"],
            "identity": status["identity"],
            "fusion_v2": True,
            "external_weights_bytes": 0,
            "system_prompt": False,
            "no_system_prompt": True,
            "origin_native": status["origins"]["total"] > 0,
            "checkpoint": status["checkpoint"],
            "device": status["device"],
        }
    )


@APP.get("/api/status")
def status():
    with LOCK:
        return jsonify(engine().status())


@APP.get("/api/origins")
def origins():
    name = request.args.get("name", "").strip()
    with LOCK:
        current = engine()
        if name:
            if name not in current.model.origin.parameter_names():
                return jsonify({"ok": False, "error": "paramètre inconnu"}), 404
            return jsonify({"ok": True, "origin": current.model.origin.origin_of(name)})
        return jsonify({"ok": True, "summary": current.model.origin.summary()})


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
            "identity_before": sandbox.base_identity,
        }
    )


@APP.post("/api/chat")
def chat():
    body = request.get_json(silent=True) or {}
    message = " ".join(str(body.get("message", "")).split())
    if not message:
        return jsonify({"ok": False, "error": "message vide"}), 400
    session_id = str(body.get("session_id", "")).strip() or None
    try:
        with LOCK:
            return jsonify(engine().chat(message, session_id=session_id))
    except KeyError:
        return jsonify({"ok": False, "error": "session inconnue"}), 404
    except Exception as error:
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/api/fusion/propose")
def propose():
    body = request.get_json(silent=True) or {}
    session_id = str(body.get("session_id", "")).strip()
    if not session_id:
        return jsonify({"ok": False, "error": "session_id requis"}), 400
    try:
        with LOCK:
            return jsonify(engine().propose(session_id))
    except KeyError:
        return jsonify({"ok": False, "error": "session inconnue"}), 404


@APP.post("/api/fusion/verdict")
def verdict():
    body = request.get_json(silent=True) or {}
    session_id = str(body.get("session_id", "")).strip()
    choice = str(body.get("verdict", "")).strip()
    if not session_id:
        return jsonify({"ok": False, "error": "session_id requis"}), 400
    try:
        with LOCK:
            return jsonify(engine().verdict(session_id, choice))
    except KeyError:
        return jsonify({"ok": False, "error": "session inconnue"}), 404
    except ValueError as error:
        return jsonify({"ok": False, "error": str(error)}), 400


def main() -> None:
    global ENGINE
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=8768)
    args = parser.parse_args()
    ENGINE = CoreEngine()
    checked = ENGINE.model.origin.validate()
    if not checked["ok"]:
        raise SystemExit(f"loi 9 invalide au démarrage: {checked}")
    print(
        json.dumps(
            {
                "service": "numenia-s39-core",
                "model": ENGINE.model.config.to_dict(),
                "parameters": ENGINE.model.count_parameters(),
                "identity": ENGINE.status()["identity"],
                "origin": ENGINE.model.origin.summary()["total"],
                "device": ENGINE.device,
                "external_weights_bytes": 0,
                "system_prompt": False,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    APP.run(host=args.host, port=args.port, threaded=False, use_reloader=False)


if __name__ == "__main__":
    main()
