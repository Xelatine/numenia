#!/usr/bin/env python3
"""Numenia S40 server — chat, fusion v2 and the real-time brainmap.

    PYTHONPATH=. .venv/Scripts/python.exe scripts/s40_server.py --port 8768

Only 127.0.0.1 is bound. No external model, no system prompt, no network call.
The brainmap reads the model through forward hooks; the matter hash is compared
before and after every visualized response.
"""

from __future__ import annotations

import argparse
import base64
import functools
import json
import queue
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from flask import Flask, Response, jsonify, request, send_file, stream_with_context  # noqa: E402

from mycelia.body.generic import GenericSession, index_summary, list_models  # noqa: E402
from mycelia.body.lab import S46Lab  # noqa: E402
from mycelia.body.style import STYLE_DIR  # noqa: E402
from mycelia.core.brainmap import build_map_data, load_page, trace_from_snapshot  # noqa: E402
from mycelia.core.chat import CoreEngine, metric_is_current  # noqa: E402
from mycelia.core.probe import ActivationProbe, measure_probe_latency  # noqa: E402
from mycelia.organs.panel import OrganPanel  # noqa: E402
from mycelia.robot.companion import MotorCompanion  # noqa: E402
from mycelia.robot.sandbox import MotorSandbox  # noqa: E402
from mycelia.robot3d.companion import MotorVisionCompanion  # noqa: E402
from mycelia.robot3d.demo import Robot3DDemo  # noqa: E402
from mycelia.robot3d.humanoid import body_description  # noqa: E402
from mycelia.salle.package import S40_IDENTITY_HASH, load_package  # noqa: E402
from mycelia.salle.session import SalleSession  # noqa: E402
from mycelia.salle.gestes import GESTURES  # noqa: E402

HOST = "127.0.0.1"
CORE = ROOT / "data" / "lab" / "s40" / "core"
LOCK = threading.RLock()
ENGINE: CoreEngine | None = None
APP = Flask(__name__)
RUNS: dict[str, "RunStream"] = {}
LAST_RUN: dict | None = None
PROBE_LATENCY: dict | None = None
COMPANION: MotorCompanion | None = None
ROBOT3D: Robot3DDemo | None = None
SALLE: SalleSession | None = None
SALLE_OPEN: SalleSession | None = None
SALLE_ARENA: SalleSession | None = None
S46: S46Lab | None = None
ORGAN_PANEL: OrganPanel | None = None
ORGAN_LOCK = threading.RLock()
S46_LOCK = threading.RLock()
GENERIC = GenericSession()
GENERIC_LOCK = threading.RLock()
COMPANION3D: MotorVisionCompanion | None = None
MOTOR_SANDBOX = None
MOTOR_LOCK = threading.Lock()
S44_PACKAGE = ROOT / "data" / "lab" / "s44" / "package.json"
S44_INFO: dict = {"present": False}
FLOORS_CACHE: dict = {"at": 0.0, "data": None}
HEALTH_CACHE: dict = {"at": 0.0, "data": None}


@functools.lru_cache(maxsize=1)
def paliers() -> dict:
    for path in (
        ROOT / "data" / "lab" / "s42" / "benches" / "paliers.json",
        ROOT / "data" / "lab" / "s42" / "paliers.json",
    ):
        if not path.exists():
            continue
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def paliers_summary() -> dict:
    """The page only needs the verdicts; do not ship 46 episodes on every poll."""
    return {
        key: {name: value.get(name) for name in ("passed", "total", "status", "mean_distance", "falls")}
        for key, value in paliers().items()
        if key.startswith("P") or key == "T42-V"
    }


def read_json(name: str) -> dict | None:
    path = CORE / name
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def current_matter_hash() -> str | None:
    if ENGINE is None:
        return None
    try:
        return ENGINE.model.all_state_hash()
    except Exception:
        return None


def floors() -> dict:
    # The page polls this route several times a second; hashing 42M parameters
    # on every poll starved every other route.  The floors only change when a
    # training step rewrites them, so a short cache is honest.
    now = time.monotonic()
    cached = FLOORS_CACHE["data"]
    if cached is not None and now - FLOORS_CACHE["at"] < 10.0:
        return dict(cached)
    restitution = read_json("identity_eval_general.json") or {}
    generalization = read_json("identity_holdout_result.json") or {}
    current = current_matter_hash()
    restitution_stale = bool(restitution) and current is not None and not metric_is_current(restitution, current)
    holdout_stale = bool(generalization) and current is not None and not metric_is_current(generalization, current)
    if restitution_stale:
        restitution = {}
    if holdout_stale:
        generalization = {}
    payload = {
        "restitution_stale": restitution_stale,
        "holdout_stale": holdout_stale,
        "restitution": (
            f"{restitution.get('passed')}/{restitution.get('questions')}"
            if restitution
            else "—"
        ),
        "restitution_exact": restitution.get("exact"),
        "restitution_f1": restitution.get("mean_char_f1"),
        "generalization": (
            f"{generalization.get('passed')}/{generalization.get('questions')}"
            if generalization
            else "—"
        ),
        "generalization_exact": generalization.get("exact"),
        "generalization_f1": generalization.get("mean_char_f1"),
        "holdout": "identity_eval_holdout_s40.json",
    }
    FLOORS_CACHE["data"] = payload
    FLOORS_CACHE["at"] = now
    return dict(payload)


class RunStream:
    """One SSE run. Events are kept for replay; the queue only wakes readers."""

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self.events: list[dict] = []
        self.queue: queue.Queue = queue.Queue()
        self.done = False
        self.created = time.time()

    def emit(self, event: str, data: dict) -> None:
        self.events.append({"event": event, "data": data, "at": time.time()})
        self.queue.put(None)

    def close(self) -> None:
        self.done = True
        self.queue.put(None)

    def sse(self):
        cursor = 0
        while True:
            if cursor < len(self.events):
                event = self.events[cursor]
                cursor += 1
                yield (
                    f"event: {event['event']}\n"
                    f"data: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
                )
                if event["event"] == "answer":
                    break
                continue
            if self.done:
                break
            try:
                self.queue.get(timeout=10)
            except queue.Empty:
                yield ": keepalive\n\n"


def get_stream(run_id: str) -> RunStream:
    stream = RUNS.get(run_id)
    if stream is None:
        stream = RunStream(run_id)
        RUNS[run_id] = stream
        if len(RUNS) > 40:
            oldest = sorted(RUNS, key=lambda key: RUNS[key].created)[: len(RUNS) - 40]
            for key in oldest:
                RUNS.pop(key, None)
    return stream


CHAT_PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Numenia S40 — cerveau unifié</title>
<style>
:root{color-scheme:dark;--bg:#080b10;--panel:#0f151d;--line:#243040;--ink:#e8eef6;--muted:#8fa1b6;--accent:#70e0a8;--warm:#f0c674;--bad:#ff8a8a}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(1000px 560px at 18% -10%,#123326 0,#080b10 62%);color:var(--ink);font:15px/1.55 system-ui,Segoe UI,sans-serif}
main{max-width:980px;margin:0 auto;padding:26px 18px 60px}h1{font-size:23px;margin:0 0 4px}h1 span{color:var(--accent)}
.sub{color:var(--muted);font-size:13px;margin-bottom:18px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px;margin:14px 0;box-shadow:0 10px 30px #0004}
#log{height:360px;overflow:auto;padding:4px}.msg{margin:10px 0;padding:10px 12px;border-radius:10px;background:#0b1118;border:1px solid #1c2734;white-space:pre-wrap}.msg.me{margin-left:18%;border-color:#2b4a3b}.msg .who{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}.msg .origin{font-size:11px;color:var(--warm);margin-top:6px}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}input[type=text]{flex:1;min-width:180px;background:#080c12;border:1px solid var(--line);color:var(--ink);border-radius:10px;padding:12px;font:inherit}button{background:var(--accent);color:#06110b;border:0;border-radius:10px;padding:11px 15px;font-weight:700;cursor:pointer}button.secondary{background:#243040;color:var(--ink)}button.warn{background:#f0c674;color:#1d1606}button:disabled{opacity:.45;cursor:not-allowed}
.tag{display:inline-block;border:1px solid #2e5b45;color:var(--accent);border-radius:999px;padding:2px 8px;font-size:11px;margin:2px 4px 2px 0}.muted{color:var(--muted);font-size:12px}.tests{white-space:pre-wrap;background:#080c12;border:1px solid var(--line);border-radius:10px;padding:10px;font:12px/1.45 ui-monospace,Consolas,monospace;max-height:280px;overflow:auto}
#fusion{display:none}.ok{color:var(--accent)}.bad{color:var(--bad)}a{color:var(--accent)}code{color:#c6d4e6}
</style></head><body><main>
<h1>Numenia <span>S40</span> — un seul cerveau</h1>
<div class="sub">Transformeur causal local, identité gravée dans les poids, loi 9 native, fusion sous verdict. <a href="/brainmap">Ouvrir la carte /brainmap</a> · <a href="/egalite">Tableau de vérité /egalite (S60)</a></div>
<div class="panel"><div id="log"></div>
<div class="row"><input id="q" type="text" autocomplete="off" placeholder="parle à Numenia…"><button id="send">Envoyer</button></div>
<div class="muted" style="margin-top:8px">Session directe : production. Pour apprendre un fait, ouvre une session sandbox et dis par exemple « mon nom de code est Zephyr ».</div></div>
<div class="panel"><div class="row"><button id="session" class="secondary">Nouvelle session sandbox</button><button id="propose" class="secondary" disabled>Proposer la fusion</button><button id="newchat" class="secondary" disabled>Fermer la session</button><span id="state" class="muted">production</span></div>
<div id="fusion"><div id="proposal" class="tests"></div><div class="row" style="margin-top:10px"><button id="yes" class="warn">Oui, fusionner le delta</button><button id="no" class="secondary">Non, refuser</button></div></div></div>
<div class="panel"><span class="tag">loi 9 native</span><span class="tag">corpus complet</span><span class="tag">BPE local</span><span class="tag">0 poids externe</span><span class="tag">carte temps réel</span><div id="status" class="muted" style="margin-top:8px"></div></div>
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
(async()=>{try{const s=await api('/api/status');$('status').textContent='modèle '+s.parameters+' paramètres · restitution '+((s.identity.passed??'—')+'/'+(s.identity.total??'—'))+' · généralisation '+((s.generalization.passed??'—')+'/'+(s.generalization.total??'—'))+' · vocab '+s.tokenizer.vocab_size+' · '+s.device+' · loi 9 : '+s.origins.total+' poids · fusion v2';}catch(e){add('système','serveur indisponible : '+e.message,'aucune');}})();
</script></body></html>"""


def engine() -> CoreEngine:
    if ENGINE is None:
        raise RuntimeError("cerveau S40 non initialisé")
    return ENGINE


@APP.get("/")
def index():
    return CHAT_PAGE


@APP.get("/brainmap")
def brainmap_page():
    return (ROOT / "mycelia" / "salle" / "brainmap.html").read_text(encoding="utf-8")


@APP.get("/brainmap/text")
def brainmap_text_page():
    return load_page()


@APP.get("/library")
def library_page():
    return Response((ROOT / "mycelia" / "body" / "library.html").read_text(encoding="utf-8"), mimetype="text/html")


@APP.get("/library/state")
def library_state():
    with GENERIC_LOCK:
        session = GENERIC.state(include_frame=False)
    return jsonify({"ok": True, **index_summary(), "session": session})


@APP.get("/library/list")
def library_list():
    try:
        limit = max(1, min(500, int(request.args.get("limit", 200))))
        offset = max(0, int(request.args.get("offset", 0)))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "limit et offset doivent être des entiers"}), 400
    return jsonify(list_models(
        query=str(request.args.get("q", "")),
        kind=str(request.args.get("kind", "")),
        source=str(request.args.get("source", "")),
        limit=limit,
        offset=offset,
    ))


@APP.post("/library/load")
def library_load():
    body = request.get_json(silent=True) or {}
    path = str(body.get("path", "")).strip()
    if not path:
        return jsonify({"ok": False, "error": "chemin vide"}), 400
    try:
        with GENERIC_LOCK:
            state = GENERIC.load(path)
        return jsonify(state)
    except FileNotFoundError as error:
        return jsonify({"ok": False, "error": str(error)}), 404
    except ValueError as error:
        return jsonify({"ok": False, "error": str(error)}), 400
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.get("/library/session")
def library_session():
    include_frame = str(request.args.get("frame", "1")).lower() not in ("0", "false", "no")
    with GENERIC_LOCK:
        return jsonify(GENERIC.state(include_frame=include_frame))


@APP.get("/library/stream")
def library_stream():
    """One continuous JPEG stream; the page no longer polls a base64 image."""
    def frames():
        last_seq = -1
        idle = 0
        while True:
            if not GENERIC.running():
                idle += 1
                if idle > 500:
                    return
            else:
                idle = 0
            seq, data = GENERIC.frame()
            if data and seq != last_seq:
                last_seq = seq
                yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                       + str(len(data)).encode("ascii") + b"\r\n\r\n" + data + b"\r\n")
            else:
                time.sleep(0.01)

    return Response(stream_with_context(frames()),
                    mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


@APP.get("/library/events")
def library_events():
    """Push compact state over SSE; browser timers no longer drive the clock."""
    def events():
        yield "retry: 1000\n\n"
        idle = 0
        idle_sent = False
        while True:
            if not GENERIC.running():
                idle += 1
                if idle > 20:
                    return
                if not idle_sent:
                    idle_sent = True
                    yield "event: idle\ndata: {}\n\n"
                time.sleep(0.5)
                continue
            idle = 0
            idle_sent = False
            state = GENERIC.state(include_frame=False)
            payload = json.dumps(state, ensure_ascii=False, separators=(",", ": "))
            yield f"data: {payload}\n\n"
            time.sleep(0.1)

    return Response(stream_with_context(events()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@APP.post("/library/command")
def library_command():
    # A direct motor write is exactly what S46-B forbids: the matter is the
    # only writer.  Keep the route to answer the old page honestly.
    return jsonify({"ok": False, "error": "écriture manuelle supprimée : la matière est l'unique source de mouvement"}), 410


@APP.post("/library/mode")
def library_mode():
    body = request.get_json(silent=True) or {}
    mode = str(body.get("mode", "hold")).strip().lower()
    if mode in ("hold", "repos", "tenir"):
        try:
            with GENERIC_LOCK:
                return jsonify(GENERIC.hold())
        except Exception as error:  # noqa: BLE001
            return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400
    return jsonify({"ok": False, "error": "mode supprimé : la matière est l'unique source de mouvement"}), 410


@APP.post("/library/trot")
def library_trot():
    # Kept only to answer the old page honestly.  The gait was removed from the
    # Rust and Python bridges in S46-B.
    return jsonify({"ok": False, "error": "action supprimée : la démarche vient de la matière entraînée"}), 410


@APP.post("/library/reach")
def library_reach():
    body = request.get_json(silent=True) or {}
    target = body.get("target")
    if not isinstance(target, (list, tuple)) or len(target) != 3:
        return jsonify({"ok": False, "error": "cible [x, y, z] attendue"}), 400
    try:
        with GENERIC_LOCK:
            return jsonify(GENERIC.reach([float(value) for value in target]))
    except ValueError as error:
        return jsonify({"ok": False, "error": str(error)}), 400
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400


def _vector3(value, label: str) -> list[float]:
    if value is None:
        return [0.0, 0.0, 0.0]
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{label} doit être une liste de 3 nombres")
    return [float(value[0]), float(value[1]), float(value[2])]


@APP.post("/library/force")
def library_force():
    body = request.get_json(silent=True) or {}
    try:
        force = _vector3(body.get("force"), "force")
        torque = _vector3(body.get("torque"), "torque")
        with GENERIC_LOCK:
            return jsonify(GENERIC.force(body.get("body"), force, torque, float(body.get("duration_s", 0.5))))
    except KeyError as error:
        return jsonify({"ok": False, "error": str(error)}), 404
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400


@APP.post("/library/force/clear")
def library_force_clear():
    try:
        with GENERIC_LOCK:
            return jsonify(GENERIC.clear_force())
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400


@APP.post("/library/camera")
def library_camera():
    body = request.get_json(silent=True) or {}
    try:
        with GENERIC_LOCK:
            return jsonify(GENERIC.camera(
                azimuth=body.get("azimuth"),
                elevation=body.get("elevation"),
                distance=body.get("distance"),
                follow=body.get("follow"),
                reset=bool(body.get("reset")),
            ))
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400


@APP.post("/library/instruct")
def library_instruct():
    body = request.get_json(silent=True) or {}
    text = str(body.get("text", "")).strip()
    if not text:
        return jsonify({"ok": False, "error": "consigne vide"}), 400
    try:
        with GENERIC_LOCK:
            return jsonify(GENERIC.instruct(text))
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400


@APP.post("/library/reset")
def library_reset():
    try:
        with GENERIC_LOCK:
            return jsonify(GENERIC.reset())
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 400


@APP.post("/library/stop")
def library_stop():
    with GENERIC_LOCK:
        GENERIC.stop()
    return jsonify({"ok": True})


@APP.get("/robot")
def robot_page():
    return Response((ROOT / "mycelia" / "body" / "robot.html").read_text(encoding="utf-8"), mimetype="text/html")


@APP.get("/robot/raw")
def robot_raw_page():
    return (ROOT / "mycelia" / "robot3d" / "page3d.html").read_text(encoding="utf-8")


@APP.get("/body")
def body_page():
    return Response((ROOT / "mycelia" / "body" / "body.html").read_text(encoding="utf-8"), mimetype="text/html")


def organ_panel() -> OrganPanel:
    global ORGAN_PANEL
    if ORGAN_PANEL is None:
        core_identity = None
        core_hash = None
        if ENGINE is not None:
            from mycelia.core.eval import evaluate_identity
            core_identity = evaluate_identity(ENGINE.model, ENGINE.tokenizer, CORE / "identity_eval.json")
            core_hash = ENGINE.status()["model_hash"]
        ORGAN_PANEL = OrganPanel(core_identity=core_identity, core_hash=core_hash)
    return ORGAN_PANEL


@APP.get("/organs")
def organs_page():
    return Response((ROOT / "mycelia" / "body" / "organs.html").read_text(encoding="utf-8"), mimetype="text/html")


@APP.get("/organs/status")
def organs_status():
    try:
        with ORGAN_LOCK:
            return jsonify(organ_panel().status())
    except Exception as error:  # noqa: BLE001 - the page must explain, not die
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 503


@APP.get("/organs/sample")
def organs_sample():
    try:
        with ORGAN_LOCK:
            return send_file(organ_panel().sample_path(), mimetype="image/png")
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 503


@APP.get("/organs/observe")
def organs_observe():
    try:
        with ORGAN_LOCK:
            return jsonify(organ_panel().observe())
    except Exception as error:  # noqa: BLE001 - the page must explain, not die
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 503


def s46_state_payload() -> dict:
    if S46 is None:
        return {"ok": False, "error": "banc S46 non démarré"}
    return S46.state()


@APP.get("/body/state")
def body_state():
    with S46_LOCK:
        return jsonify(s46_state_payload())


@APP.post("/body/switch")
def body_switch():
    global HEALTH_CACHE
    body = request.get_json(silent=True) or {}
    key = str(body.get("body", "bipede")).strip()
    style = str(body.get("style", "ambre")).strip()
    if S46 is None:
        return jsonify({"ok": False, "error": "banc S46 non démarré"}), 503
    try:
        with S46_LOCK:
            report = S46.switch_body(key, style=style)
        HEALTH_CACHE = {"at": 0.0, "data": None}
        return jsonify({"ok": True, **report})
    except KeyError as error:
        return jsonify({"ok": False, "error": str(error)}), 400
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/body/explore")
def body_explore():
    global HEALTH_CACHE
    body = request.get_json(silent=True) or {}
    key = str(body.get("body", "")).strip() or None
    if S46 is None:
        return jsonify({"ok": False, "error": "banc S46 non démarré"}), 503
    try:
        with S46_LOCK:
            result = S46.explore(key)
        HEALTH_CACHE = {"at": 0.0, "data": None}
        return jsonify(result)
    except KeyError as error:
        return jsonify({"ok": False, "error": str(error)}), 400
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/body/command")
def body_command():
    body = request.get_json(silent=True) or {}
    text = str(body.get("text", "")).strip()
    if not text:
        return jsonify({"ok": False, "error": "commande vide"}), 400
    if S46 is None:
        return jsonify({"ok": False, "error": "banc S46 non démarré"}), 503
    try:
        degrees = float(body.get("degrees", 20.0))
        with S46_LOCK:
            return jsonify(S46.command(text, degrees))
    except KeyError as error:
        return jsonify({"ok": False, "error": str(error)}), 400
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.get("/robot/s46/state")
def robot_s46_state():
    with S46_LOCK:
        payload = s46_state_payload()
    payload.setdefault("ok", True)
    payload["floors"] = floors()
    return jsonify(payload)


@APP.get("/s46/style/<body>/<style>/<path:name>")
def s46_style(body: str, style: str, name: str):
    path = (STYLE_DIR / body / style / name).resolve()
    if not path.is_file() or STYLE_DIR.resolve() not in path.parents:
        return ("introuvable", 404)
    mime = {".glb": "model/gltf-binary", ".json": "application/json"}.get(path.suffix.lower())
    return send_file(path, mimetype=mime, conditional=True)


@APP.get("/s46/sessions")
def s46_sessions():
    if S46 is None:
        return jsonify([])
    with S46_LOCK:
        return jsonify(S46.sessions())


@APP.get("/s46/replay/<path:name>")
def s46_replay(name: str):
    if S46 is None:
        return jsonify({"ok": False, "error": "banc S46 non démarré"}), 503
    try:
        with S46_LOCK:
            return jsonify(S46.replay(name))
    except FileNotFoundError as error:
        return jsonify({"ok": False, "error": str(error)}), 404
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


ROBOT_ASSETS = ROOT / "mycelia" / "robot3d" / "assets"


@APP.get("/robot/assets/<path:name>")
def robot_asset(name: str):
    """Serve the local CC3 body and the vendored three.js modules.

    Nothing is fetched from a CDN and no path may escape the assets folder.
    """
    path = (ROBOT_ASSETS / name).resolve()
    if not path.is_file() or ROBOT_ASSETS.resolve() not in path.parents:
        return ("introuvable", 404)
    mime = {
        ".js": "text/javascript",
        ".glb": "model/gltf-binary",
        ".json": "application/json",
    }.get(path.suffix.lower())
    return send_file(path, mimetype=mime, conditional=True)


@APP.get("/robot/state")
def robot_state():
    with LOCK:
        payload = ROBOT3D.state() if ROBOT3D is not None else {"ok": False, "error": "démo 3D non démarrée"}
        payload.setdefault("ok", True)
        payload["floors"] = floors()
        payload["paliers"] = paliers_summary()
        if ROBOT3D is not None:
            status = ROBOT3D.status()
            payload["robot"] = status
            payload["skills"] = COMPANION3D.skills if COMPANION3D is not None else (ROBOT3D.branch.skills if ROBOT3D.branch is not None else [])
            payload["skill_events"] = len(ROBOT3D.branch.skills) if ROBOT3D.branch is not None else 0
            payload["law9_ok"] = status.get("law9_ok")
            payload["branch_parameters"] = status.get("parameter_count")
        else:
            payload["robot"] = None
            payload["skills"] = []
        payload["s41_skills"] = COMPANION.skills if COMPANION is not None else []
    return jsonify(payload)


@APP.get("/api/skills")
def skills():
    with LOCK:
        if COMPANION is None:
            return jsonify({"ok": False, "error": "compagnon moteur absent"}), 503
        payload = COMPANION.status()
        payload["s42"] = COMPANION3D.status() if COMPANION3D is not None else None
        payload["paliers"] = paliers_summary()
        return jsonify({"ok": True, **payload})


@APP.post("/api/motor/fusion/propose")
def motor_fusion_propose():
    global MOTOR_SANDBOX
    with LOCK:
        if COMPANION is None:
            return jsonify({"ok": False, "error": "compagnon moteur absent"}), 503
        # Training runs outside the request LOCK so /robot/state keeps
        # answering; a dedicated motor lock serialises fusion proposals.
        with MOTOR_LOCK:
            sandbox = MotorSandbox(COMPANION.branch, subject="commanditaire", seed=5400)
            result = sandbox.learn("slope", episodes=24, seconds=40)
            proposal = sandbox.propose()
        with LOCK:
            MOTOR_SANDBOX = sandbox
        return jsonify({"ok": True, "acceptable": proposal["check"]["acceptable"], "learned": result, **proposal})


@APP.post("/api/motor/fusion/verdict")
def motor_fusion_verdict():
    with LOCK:
        if MOTOR_SANDBOX is None:
            return jsonify({"ok": False, "error": "aucune fusion proposée"}), 409
        body = request.get_json(silent=True) or {}
        if not bool(body.get("approve")):
            return jsonify({"ok": True, "fusion": MOTOR_SANDBOX.refuse("verdict_non")})
        record = MOTOR_SANDBOX.apply_to(COMPANION.branch, approved=True)
        artifact = None
        if record.get("status") == "fusionnee":
            artifact = MOTOR_SANDBOX.save_fused(
                ROOT / "data" / "lab" / "s41" / "motor" / "branch_fused_session.pt",
                meta={"approved_by": "commanditaire", "route": "/api/motor/fusion/verdict"},
            )
        return jsonify({"ok": record.get("status") == "fusionnee", "fusion": record, "artifact_sha256": artifact})


@APP.get("/api/skills/provenance")
def skill_provenance():
    name = request.args.get("skill", "marcher").strip() or "marcher"
    with LOCK:
        if COMPANION3D is not None:
            answer = COMPANION3D.provenance(name)
            if answer.get("ok"):
                return jsonify(answer)
        if COMPANION is None:
            return jsonify({"ok": False, "error": "compagnon moteur absent"}), 503
        return jsonify(COMPANION.provenance(name))


def salle_health() -> dict | None:
    """The S43 room in one compact block (no walls, no 2304-pixel frames)."""
    if SALLE is None:
        return None
    state = SALLE.state()
    cycle = state.get("last_cycle") or {}
    return {
        "salle": True,
        "presence": state.get("presence_class"),
        "avatar_visible": state.get("avatar_visible"),
        "gestures_learned": state.get("gestures", {}).get("learned", []),
        "gestures_parameters": state.get("gestures", {}).get("parameters"),
        "gestures_law9_ok": state.get("gestures", {}).get("law9", {}).get("ok"),
        "gestures_hash": state.get("gestures", {}).get("hash"),
        "memory": state.get("memory"),
        "voice": {
            "present": ((state.get("voice") or {}).get("voix") or {}).get("present"),
            "syntheses": ((state.get("voice") or {}).get("voix") or {}).get("syntheses"),
            "loaded_ms": ((state.get("voice") or {}).get("voix") or {}).get("loaded_ms"),
        },
        "oreille": {
            "present": ((state.get("voice") or {}).get("oreille") or {}).get("present"),
            "utterances": ((state.get("voice") or {}).get("oreille") or {}).get("utterances"),
            "loaded_ms": ((state.get("voice") or {}).get("oreille") or {}).get("loaded_ms"),
        },
        "last_cycle": {
            "heard": cycle.get("heard"),
            "route": cycle.get("route"),
            "answer": cycle.get("answer"),
            "source": cycle.get("source"),
            "stt_ms": cycle.get("stt_ms"),
            "thought_ms": cycle.get("thought_ms"),
            "answer_ms": cycle.get("answer_ms"),
            "voice_ms": cycle.get("voice_ms"),
            "total_ms": cycle.get("total_ms"),
            "overhead_ms": cycle.get("overhead_ms"),
            "non_intrusion": cycle.get("non_intrusion"),
        },
        "tools_hors_matiere": True,
        "tool_weights_in_matter": 0,
        "system_prompt": False,
        "text_intact": state.get("text_intact"),
    }


def s45_debts() -> dict:
    path = ROOT / "data" / "lab" / "s45" / "verdicts.json"
    if not path.exists():
        return {"present": False}
    try:
        return {"present": True, **json.loads(path.read_text(encoding="utf-8"))}
    except Exception as error:  # noqa: BLE001 - health must stay readable
        return {"present": False, "error": f"{type(error).__name__}: {error}"}


def s44_health() -> dict | None:
    if ROBOT3D is None:
        return None
    state = ROBOT3D.state()
    open_state = SALLE_OPEN.state() if SALLE_OPEN is not None else None
    arena_state = SALLE_ARENA.state() if SALLE_ARENA is not None else None
    return {
        "body": state.get("body") or body_description(),
        "scene": state.get("scene"),
        "objects": len(state.get("objects") or []),
        "life": state.get("life"),
        "branch_hash": state.get("branch_hash"),
        "law9_ok": state.get("law9_ok"),
        "package": S44_INFO,
        "arene": {
            "scene": (arena_state or {}).get("scene"),
            "ball": (arena_state or {}).get("ball"),
            "objects": len((arena_state or {}).get("objects") or []),
        } if arena_state else None,
        "open_session": {
            "scene": (open_state or {}).get("scene"),
            "mode": (open_state or {}).get("mode"),
            "life": (open_state or {}).get("life"),
            "last_cycle": (open_state or {}).get("last_cycle"),
        } if open_state else None,
        "identity_s40_hash": S40_IDENTITY_HASH,
        "external_weights_bytes": 0,
        "system_prompt": False,
    }


@APP.get("/arene")
def arene_page():
    return (ROOT / "mycelia" / "robot3d" / "page3d.html").read_text(encoding="utf-8")


@APP.get("/arene/state")
def arene_state_route():
    if SALLE_ARENA is None:
        return jsonify({"ok": False, "error": "arène absente"}), 503
    payload = SALLE_ARENA.state()
    payload["paliers"] = paliers_summary()
    return jsonify(payload)


@APP.get("/s45/debts")
def s45_debts_route():
    return jsonify(s45_debts())


@APP.get("/open/state")
def open_state_route():
    if SALLE_OPEN is None:
        return jsonify({"ok": False, "error": "session open absente"}), 503
    return jsonify({"ok": True, **SALLE_OPEN.state()})


@APP.post("/open/ask")
def open_ask():
    body = request.get_json(silent=True) or {}
    text = " ".join(str(body.get("text", "")).split())
    if not text:
        return jsonify({"ok": False, "error": "texte vide"}), 400
    if SALLE_OPEN is None:
        return jsonify({"ok": False, "error": "session open absente"}), 503
    return jsonify({"ok": True, **SALLE_OPEN.ask(text)})


@APP.get("/s44/package")
def s44_package_info():
    if not S44_PACKAGE.exists():
        return jsonify({"ok": False, "error": "paquet S44 absent"}), 404
    return jsonify({"ok": True, **S44_INFO})


@APP.get("/health")
def health():
    # Three 42M-parameter hashes per call made a health check take ~2 s.
    now = time.monotonic()
    cached = HEALTH_CACHE["data"]
    if cached is not None and now - HEALTH_CACHE["at"] < 5.0:
        return jsonify(dict(cached))
    with LOCK:
        current = engine()
        status = current.status()
        fl = floors()
    payload = (
        {
            "ok": True,
            "service": "numenia-s40-core",
            "host": HOST,
            "model": status["model"],
            "model_hash": status["model_hash"],
            "parameters": status["parameters"],
            "identity": status["identity"],
            "generalization": status["generalization"],
            "floors": fl,
            "fusion_v2": True,
            "external_weights_bytes": 0,
            "external_weights_bytes_note": "cœur S40 seulement ; les organes déclarés sont hors matière",
            "organs": {
                "declared": 1,
                "undeclared_bytes": 0,
                "weights_bytes": 99173660,
                "law9": "organe-depth-anything-v2-small-5426e4f0",
                "page": "/organs",
            },
            "system_prompt": False,
            "no_system_prompt": True,
            "origin_native": status["origins"]["total"] > 0,
            "brainmap": True,
            "brainmap_probe_latency": PROBE_LATENCY,
            "checkpoint": status["checkpoint"],
            "device": status["device"],
            "robot": ROBOT3D.status() if ROBOT3D is not None else None,
            "robot3d": ROBOT3D.status() if ROBOT3D is not None else None,
            "paliers": paliers(),
            "vision": paliers().get("T42-V"),
            "s42_branch": ROBOT3D.branch.state_hash() if ROBOT3D is not None and ROBOT3D.branch is not None else None,
            "s42_law9": ROBOT3D.branch.validate_origins() if ROBOT3D is not None and ROBOT3D.branch is not None else None,
            "s42_parameters": ROBOT3D.branch.parameter_count() if ROBOT3D is not None and ROBOT3D.branch is not None else None,
            "motor_branch": COMPANION.status()["branch_state_hash"] if COMPANION is not None else None,
            "motor_skills": len(COMPANION.skills) if COMPANION is not None else 0,
            "text_intact_with_motor": COMPANION.text_is_intact() if COMPANION is not None else None,
            "s43": salle_health(),
            "s44": s44_health(),
            "s45": s45_debts(),
            "s46": S46.health() if S46 is not None else None,
            "library": {**index_summary(), "session": GENERIC.state().get("path")},
        }
    )
    HEALTH_CACHE["data"] = payload
    HEALTH_CACHE["at"] = now
    return jsonify(payload)


@APP.get("/api/status")
def status():
    with LOCK:
        payload = engine().status()
        payload["floors"] = floors()
        payload["brainmap"] = {
            "probe_latency": PROBE_LATENCY,
            "runs": len(RUNS),
            "last_run": LAST_RUN.get("at") if LAST_RUN else None,
        }
        return jsonify(payload)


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


@APP.get("/brainmap/data")
def brainmap_data():
    with LOCK:
        current = engine()
        payload = build_map_data(current.model, floors=floors())
        payload["probe_latency"] = PROBE_LATENCY
        payload["last_run"] = {
            "stages": (LAST_RUN or {}).get("stages", []),
            "trace": (LAST_RUN or {}).get("trace", []),
            "answer": (LAST_RUN or {}).get("answer"),
            "at": (LAST_RUN or {}).get("at"),
            "non_intrusion": (LAST_RUN or {}).get("non_intrusion"),
        }
        return jsonify(payload)


@APP.get("/brainmap/history")
def brainmap_history():
    with LOCK:
        entries = [
            {
                "run_id": stream.run_id,
                "created": stream.created,
                "done": stream.done,
                "events": len(stream.events),
            }
            for stream in sorted(RUNS.values(), key=lambda item: item.created, reverse=True)[:20]
        ]
    return jsonify({"ok": True, "runs": entries, "last_run": LAST_RUN})


@APP.get("/brainmap/stream")
def brainmap_stream():
    run_id = str(request.args.get("run_id", "")).strip()
    if not run_id:
        return jsonify({"ok": False, "error": "run_id requis"}), 400
    stream = get_stream(run_id)
    return Response(
        stream_with_context(stream.sse()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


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
    global LAST_RUN
    body = request.get_json(silent=True) or {}
    message = " ".join(str(body.get("message", "")).split())
    if not message:
        return jsonify({"ok": False, "error": "message vide"}), 400
    session_id = str(body.get("session_id", "")).strip() or None
    # Motor-skill provenance is answered from the skill registry, never
    # invented by the language model.  Sandbox sessions keep their own path.
    if session_id is None and COMPANION3D is not None:
        provenance3d = COMPANION3D.match(message)
        if provenance3d is not None:
            with LOCK:
                return jsonify(
                    {
                        "ok": True,
                        "session_id": None,
                        "sandbox": False,
                        "answer": provenance3d["answer"],
                        "origin": "registre des compétences moteur-vision S42",
                        "learned": [],
                        "answer_source": provenance3d["source"],
                        "skill": provenance3d,
                        "floors": floors(),
                        "paliers": paliers(),
                    }
                )
    if session_id is None and COMPANION is not None:
        provenance = COMPANION.match(message)
        if provenance is not None:
            with LOCK:
                return jsonify(
                    {
                        "ok": True,
                        "session_id": None,
                        "sandbox": False,
                        "answer": provenance["answer"],
                        "origin": "registre des compétences motrices",
                        "learned": [],
                        "answer_source": provenance["source"],
                        "skill": provenance,
                        "floors": floors(),
                    }
                )
    stream_id = str(body.get("stream_id", "")).strip() or None
    stream = get_stream(stream_id) if stream_id else None
    probe = None
    on_step = None
    started = time.time()
    hash_before = None
    try:
        with LOCK:
            current = engine()
            hash_before = current.model.all_state_hash()
            # A requested probe is honoured with or without an SSE stream;
            # silently accepting probe=true and returning steps=0 was a lie.
            if stream is not None or bool(body.get("probe")):
                probe = ActivationProbe(current.model).attach()

                def on_step(step: int, token: int, snapshot: dict | None) -> None:
                    if snapshot is None:
                        return
                    trace = trace_from_snapshot(
                        snapshot,
                        n_layers=current.model.config.n_layers,
                        n_heads=current.model.config.n_heads,
                    )
                    stream.emit(
                        "stage",
                        {
                            "run_id": stream_id,
                            "seq": step,
                            "step": step,
                            "token_id": int(token),
                            "token": current.tokenizer.decode([int(token)], skip_special_tokens=True),
                            "zones": snapshot["zones"],
                            "path": snapshot["path"],
                            "trace": trace,
                            "forward_ms": snapshot["forward_ms"],
                        },
                    )

            result = current.chat(
                message,
                session_id=session_id,
                probe=probe,
                on_step=on_step if stream is not None else None,
            )
            hash_after = current.model.all_state_hash()
            steps = len(probe.snapshots) if probe is not None else 0
            forward_ms = round(sum(item["forward_ms"] for item in probe.snapshots), 4) if probe is not None else None
            non_intrusion = bool(hash_before == hash_after)
            result["non_intrusion"] = non_intrusion
            result["matter_hash_before"] = hash_before
            result["matter_hash_after"] = hash_after
            result["forward_ms"] = forward_ms
            result["steps"] = steps
            result["run_id"] = stream_id
            result["floors"] = floors()
            if stream is not None:
                last_trace = (
                    trace_from_snapshot(
                        probe.snapshots[-1],
                        n_layers=current.model.config.n_layers,
                        n_heads=current.model.config.n_heads,
                    )
                    if probe is not None and probe.snapshots
                    else []
                )
                stream.emit(
                    "answer",
                    {
                        "run_id": stream_id,
                        "answer": result["answer"],
                        "origin": result["origin"],
                        "steps": steps,
                        "forward_ms": forward_ms,
                        "non_intrusion": non_intrusion,
                        "matter_hash_before": hash_before,
                        "matter_hash_after": hash_after,
                        "duration_ms": round((time.time() - started) * 1000, 3),
                        "trace": last_trace,
                        "floors": result["floors"],
                    },
                )
                stream.close()
                LAST_RUN = {
                    "stages": [item["data"] for item in stream.events if item["event"] == "stage"],
                    "trace": last_trace,
                    "answer": result["answer"],
                    "at": datetime.now(timezone.utc).isoformat(),
                    "non_intrusion": non_intrusion,
                }
            # Hooks must not accumulate across requests; each one is paid on
            # every later forward even when inactive.
            if probe is not None:
                probe.detach()
        return jsonify(result)
    except KeyError:
        if stream is not None:
            stream.emit("error", {"error": "session inconnue"})
            stream.close()
        return jsonify({"ok": False, "error": "session inconnue"}), 404
    except Exception as error:
        if stream is not None:
            stream.emit("error", {"error": f"{type(error).__name__}: {error}"})
            stream.close()
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500
    finally:
        if probe is not None:
            probe.detach()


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


@APP.get("/salle")
def salle_page():
    return (ROOT / "mycelia" / "salle" / "salle.html").read_text(encoding="utf-8")


def salle() -> SalleSession:
    if SALLE is None:
        raise RuntimeError("la salle blanche n'est pas initialisée")
    return SALLE


@APP.get("/salle/state")
def salle_state():
    try:
        payload = salle().state()
    except RuntimeError as error:
        return jsonify({"ok": False, "error": str(error)}), 503
    payload["paliers"] = paliers_summary()
    payload["s42_branch"] = ROBOT3D.branch.state_hash() if ROBOT3D is not None and ROBOT3D.branch is not None else None
    payload["s42_law9"] = ROBOT3D.branch.validate_origins() if ROBOT3D is not None and ROBOT3D.branch is not None else None
    bench_path = ROOT / "data" / "lab" / "s45" / "tests" / "a4_final.json"
    if bench_path.exists():
        try:
            bench = json.loads(bench_path.read_text(encoding="utf-8"))
            payload.setdefault("gestures", {})["bench"] = bench.get("rows", {})
        except Exception as error:  # noqa: BLE001 - the page must still load
            payload.setdefault("gestures", {})["bench_error"] = f"{type(error).__name__}: {error}"
    return jsonify(payload)


@APP.get("/salle/demo-reelle")
def salle_demo_reelle():
    path = ROOT / "data" / "lab" / "s45" / "tests" / "c5_demo.json"
    if not path.exists():
        return jsonify({"ok": False, "error": "mesure C5 absente"}), 404
    return jsonify({"ok": True, **json.loads(path.read_text(encoding="utf-8"))})


@APP.get("/salle/thought")
def salle_thought():
    try:
        current = salle()
    except RuntimeError as error:
        return jsonify({"ok": False, "error": str(error)}), 503
    return jsonify({"ok": True, "last": current.pensee.last(), "journal": current.pensee.journal[-20:]})


@APP.post("/salle/hear")
def salle_hear():
    body = request.get_json(silent=True) or {}
    raw = body.get("wav_b64") or body.get("pcm_b64")
    if not raw:
        return jsonify({"ok": False, "error": "wav_b64 ou pcm_b64 requis"}), 400
    try:
        payload = base64.b64decode(raw, validate=True)
    except Exception:
        return jsonify({"ok": False, "error": "audio base64 invalide"}), 400
    try:
        return jsonify(salle().hear(payload))
    except RuntimeError as error:
        return jsonify({"ok": False, "error": str(error)}), 503
    except Exception as error:  # noqa: BLE001 - the page needs the reason
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/say")
def salle_say():
    body = request.get_json(silent=True) or {}
    text = " ".join(str(body.get("text", "")).split())
    if not text:
        return jsonify({"ok": False, "error": "texte vide"}), 400
    try:
        return jsonify(salle().say(text))
    except RuntimeError as error:
        return jsonify({"ok": False, "error": str(error)}), 503
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/avatar/move")
def salle_avatar_move():
    body = request.get_json(silent=True) or {}
    try:
        return jsonify(salle().move_avatar(float(body.get("dx", 0.0)), float(body.get("dy", 0.0))))
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/avatar/place")
def salle_avatar_place():
    body = request.get_json(silent=True) or {}
    try:
        return jsonify(salle().place_avatar(float(body.get("x", 2.2)), float(body.get("y", 0.0))))
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/gesture/demo")
def salle_gesture_demo():
    body = request.get_json(silent=True) or {}
    name = str(body.get("gesture", "")).strip()
    if name not in GESTURES:
        return jsonify({"ok": False, "error": f"geste inconnu : {name}"}), 400
    try:
        return jsonify(salle().demonstrate(name))
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/gesture/imitate")
def salle_gesture_imitate():
    body = request.get_json(silent=True) or {}
    name = str(body.get("gesture", "")).strip()
    if name not in GESTURES:
        return jsonify({"ok": False, "error": f"geste inconnu : {name}"}), 400
    try:
        return jsonify(salle().imitate(name))
    except KeyError as error:
        return jsonify({"ok": False, "error": str(error)}), 409
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/gesture/learn_all")
def salle_gesture_learn_all():
    try:
        return jsonify(salle().learn_all())
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.post("/salle/fusion")
def salle_fusion():
    body = request.get_json(silent=True) or {}
    name = str(body.get("gesture", "")).strip()
    kind = str(body.get("kind", "accept")).strip()
    if name not in GESTURES:
        return jsonify({"ok": False, "error": f"geste inconnu : {name}"}), 400
    try:
        return jsonify(salle().fusion(name, kind))
    except KeyError as error:
        return jsonify({"ok": False, "error": str(error)}), 409
    except Exception as error:  # noqa: BLE001
        return jsonify({"ok": False, "error": f"{type(error).__name__}: {error}"}), 500


@APP.get("/status")
def s56_status_page():
    try:
        from s56_status import render_status
        return Response(render_status(), mimetype="text/html; charset=utf-8")
    except Exception as error:  # noqa: BLE001 - la page doit rester lisible
        body = f"<h1>S56 status indisponible</h1><pre>{type(error).__name__}: {error}</pre>"
        return Response(body, status=503, mimetype="text/html; charset=utf-8")


@APP.get("/egalite")
def s60_egalite_page():
    try:
        from s60_status import render_status
        return Response(render_status(), mimetype="text/html; charset=utf-8")
    except Exception as error:  # noqa: BLE001 - la page doit rester lisible
        body = f"<h1>S60 egalite indisponible</h1><pre>{type(error).__name__}: {error}</pre>"
        return Response(body, status=503, mimetype="text/html; charset=utf-8")


def main() -> None:
    global ENGINE, PROBE_LATENCY, COMPANION, ROBOT3D, COMPANION3D, SALLE, SALLE_OPEN, SALLE_ARENA, S44_INFO, S46
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--latency-repeats", type=int, default=50)
    args = parser.parse_args()
    ENGINE = CoreEngine(base_dir=CORE)
    checked = ENGINE.model.origin.validate()
    if not checked["ok"]:
        raise SystemExit(f"loi 9 invalide au démarrage: {checked}")
    prompt = ENGINE.tokenizer.encode("Question : Qui es-tu ?\nRéponse :", add_eos=False)
    PROBE_LATENCY = measure_probe_latency(ENGINE.model, prompt, repeats=args.latency_repeats)
    COMPANION = MotorCompanion(ENGINE)
    attached = COMPANION.attach()
    ROBOT3D = Robot3DDemo(task="walk")
    ROBOT3D.start()
    COMPANION3D = MotorVisionCompanion(ROBOT3D.branch) if ROBOT3D.branch is not None else None
    SALLE = SalleSession(ENGINE, floors_provider=floors, with_voice=True, scene="room")
    SALLE_ARENA = SalleSession(
        ENGINE,
        floors_provider=floors,
        with_voice=False,
        scene="arene",
        task="stand",
        gesture_path=ROOT / "data" / "lab" / "s45" / "gestes" / "branch_s45.pt",
        memory_path=ROOT / "data" / "lab" / "s45" / "arene_memoire.jsonl",
        dialogue_path=ROOT / "data" / "lab" / "s45" / "arene_dialogues.jsonl",
    )
    SALLE_OPEN = SalleSession(
        ENGINE,
        floors_provider=floors,
        with_voice=False,
        scene="open",
        task="stand",
        memory_path=ROOT / "data" / "lab" / "s44" / "open_memoire.jsonl",
        dialogue_path=ROOT / "data" / "lab" / "s44" / "open_dialogues.jsonl",
    )
    if S44_PACKAGE.exists():
        try:
            package = load_package(S44_PACKAGE)
            S44_INFO = {"present": True, **package.summary()}
            package.cleanup()
        except Exception as error:
            S44_INFO = {"present": False, "error": f"{type(error).__name__}: {error}"}
    try:
        S46 = S46Lab(floors_provider=floors)
    except Exception as error:  # noqa: BLE001 - chat must still start
        S46 = None
        print(json.dumps({"s46_error": f"{type(error).__name__}: {error}"}, ensure_ascii=False), flush=True)
    print(
        json.dumps(
            {
                "service": "numenia-s40-core",
                "model": ENGINE.model.config.to_dict(),
                "parameters": ENGINE.model.count_parameters(),
                "identity": ENGINE.status()["identity"],
                "generalization": ENGINE.status()["generalization"],
                "floors": floors(),
                "origin": ENGINE.model.origin.summary()["total"],
                "law9": checked,
                "device": ENGINE.device,
                "brainmap_probe_latency": PROBE_LATENCY,
                "external_weights_bytes": 0,
                "system_prompt": False,
                "robot": ROBOT3D.status(),
                "s42_branch": ROBOT3D.branch.state_hash() if ROBOT3D.branch is not None else None,
                "s42_parameters": ROBOT3D.branch.parameter_count() if ROBOT3D.branch is not None else None,
                "motor_branch": COMPANION.status()["branch_state_hash"],
                "motor_skills": len(COMPANION.skills),
                "text_intact_with_motor": attached["ok"],
                "salle": SALLE.state().get("presence_class"),
                "s43_gestures": len(SALLE.gestes.gestures),
                "s43_law9": SALLE.gestes.validate_origins()["ok"],
                "s44_open": SALLE_OPEN.state().get("scene"),
                "s44_body": ROBOT3D.state().get("body"),
                "s44_life": ROBOT3D.state().get("life"),
                "s44_package": S44_INFO,
                "s46": S46.health() if S46 is not None else None,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    APP.run(host=args.host, port=args.port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
