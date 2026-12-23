#!/usr/bin/env python3
"""S62 — socle commun de la meticule (100 % hors ligne, loi 9, sans pression de duree).

Aucune pression de duree : aucun timeout global, aucune limite de tentatives
arbitraire.  La seule limite est physique (RAM, disque) et constitutionnelle
(licence non commerciale = refus absolu instantane).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

LAB = ROOT / "data" / "lab" / "s62"
S61 = ROOT / "data" / "lab" / "s61"
S60 = ROOT / "data" / "lab" / "s60"
CONFIGS = ROOT / "configs" / "s62"
CONFIGS_S61 = ROOT / "configs" / "s61"
INBOX = ROOT / "models" / "inbox"
QUARANTAINE = ROOT / "models" / "quarantaine"
JOURNAL = LAB / "journal.jsonl"
WORKER = ROOT / "scripts" / "s62_worker.py"
S60_WORKER = ROOT / "scripts" / "s60_worker.py"
VOIX_PIPER = ROOT / "data" / "lab" / "s31" / "voix" / "fr_FR-siwis-medium.onnx"
CORE = ROOT / "data" / "lab" / "s40" / "core" / "checkpoints" / "production.pt"
CORE_HASH = "9bf75c7732d5de0e3f9efd394a94796cac9d07874fd0b9abbf4d386ac145df3e"
MATIERE_HASH = "c90959d1a47384d8211f6f4e13138cec6e606d73a71cd15b061e87c819ac3c7b"
SESSION = "S62"
SEUIL_EGALITE = 95.0
SEUIL_JAUNE = 85.0
SEUIL_SPECS = 5.0
REGLE_TEMPS = "un verdict rendu en 5 minutes est suspect — un verdict rendu après une nuit est normal"
REGLE_CONSTITUTION = "la vitesse n'est pas une vertu, la minutie en est une ; un refus sans tentatives documentees est un abandon, pas un verdict ; un diagnostic absent est une quarantaine infinie deguisee"

_PIPER_VOICE = None


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, payload) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_objet(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def rel(path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def nombre_audio_ok(attendu: int, transcription: str) -> bool:
    """Vrai si la transcription STT (Parakeet local) correspond au nombre attendu.

    Le STT local transcrit parfois le son francais en homophone ("Vin" pour 20,
    "DUSE"/"Dose" pour 12).  On accepte les formes phonetiques reconnues du
    nombre, sans accepter un autre nombre.
    """
    import re as _re

    t = normaliser(transcription)
    if not t:
        return False
    formes = {
        12: (r"(?<!\d)12(?!\d)", r"\b(?:douze|douse|dose|duse|douxe|douz)\b"),
        20: (r"(?<!\d)20(?!\d)", r"\b(?:vingt|vingts|vin|vain|vint|ving)\b"),
    }
    if attendu in formes:
        return any(_re.search(pat, t) for pat in formes[attendu])
    return bool(_re.search(rf"(?<!\d){int(attendu)}(?!\d)", t))


def normaliser(texte: str) -> str:
    txt = unicodedata.normalize("NFKD", str(texte or ""))
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    txt = txt.lower()
    txt = re.sub(r"[^a-z0-9]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def runtime_gguf() -> dict:
    import s54_system  # type: ignore

    return s54_system.trouver_runtime_gguf()


def etat_core() -> dict:
    digest = sha256_file(CORE) if CORE.exists() else None
    return {"sha256": digest, "attendu": CORE_HASH, "inchange": digest == CORE_HASH}


def memoire_physique() -> dict:
    """Limite PHYSIQUE : RAM et disque reels de la machine (jamais un timeout)."""
    ram_tot = ram_dispo = None
    try:
        import ctypes
        from ctypes import wintypes

        class MS(ctypes.Structure):
            _fields_ = [
                ("dwLength", wintypes.DWORD),
                ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            ram_tot = round(m.ullTotalPhys / 1024.0 / 1024.0, 1)
            ram_dispo = round(m.ullAvailPhys / 1024.0 / 1024.0, 1)
    except Exception:
        pass
    disque = None
    try:
        usage = shutil.disk_usage(str(ROOT))
        disque = {"total_go": round(usage.total / 1e9, 2), "libre_go": round(usage.free / 1e9, 2)}
    except Exception:
        pass
    return {
        "ram_totale_mo": ram_tot,
        "ram_disponible_mo": ram_dispo,
        "disque": disque,
        "regle": "seule limite : physique (RAM, disque) et constitutionnelle ; aucun timeout global, aucune limite arbitraire de tentatives",
    }


class Horloge:
    """Horloge reelle, ou horloge acceleree pour le benchmark (1 tick = 1 h simulee)."""

    def __init__(self, virtuelle: bool = False, depart: str | None = None):
        self.virtuelle = bool(virtuelle)
        self.t0 = time.time()
        self._heures = 0.0
        self._base = datetime.fromisoformat(depart) if depart else datetime.now(timezone.utc)

    def iso(self) -> str:
        if not self.virtuelle:
            return now_iso()
        return (self._base + timedelta(hours=self._heures)).isoformat(timespec="seconds")

    def heures(self) -> float:
        if self.virtuelle:
            return round(self._heures, 4)
        return round((time.time() - self.t0) / 3600.0, 6)

    def secondes(self) -> float:
        if self.virtuelle:
            return round(self._heures * 3600.0, 2)
        return round(time.time() - self.t0, 2)

    def avancer(self, heures: float) -> None:
        if self.virtuelle:
            self._heures += float(heures)


class JournalDissection:
    """Journal de dissection obligatoire : chaque hypothese, sonde, reparation, mesure."""

    def __init__(self, organe: str, horloge: Horloge | None = None):
        self.organe = organe
        self.horloge = horloge or Horloge()
        self.ouvert = self.horloge.iso()
        self.entrees: list[dict] = []

    def ajouter(self, type_: str, titre: str, donnees: dict | None = None) -> dict:
        entree = {
            "n": len(self.entrees) + 1,
            "horodatage": self.horloge.iso(),
            "type": type_,
            "titre": titre,
            "donnees": donnees or {},
        }
        self.entrees.append(entree)
        return entree

    def hypothese(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("hypothese", titre, donnees)

    def sonde(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("sonde", titre, donnees)

    def reparation(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("reparation", titre, donnees)

    def mesure(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("mesure", titre, donnees)

    def porte(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("porte", titre, donnees)

    def verdict(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("verdict", titre, donnees)

    def construire(self) -> dict:
        payload = {
            "schema": "numenia.s62.fiche_historique/1",
            "session": SESSION,
            "organe": self.organe,
            "ouvert": self.ouvert,
            "clos": self.horloge.iso(),
            "entrees": self.entrees,
            "n_entrees": len(self.entrees),
            "compte_par_type": {},
        }
        for e in self.entrees:
            payload["compte_par_type"][e["type"]] = payload["compte_par_type"].get(e["type"], 0) + 1
        payload["sha256"] = sha256_objet(self.entrees)
        payload["integrite"] = controler_fiche_historique(payload)
        return payload


class JournalSurFiche:
    """Vue journal (meme interface que JournalDissection) qui ajoute a une fiche existante."""

    def __init__(self, fiche: dict, horloge: Horloge | None = None):
        self.fiche = fiche
        self.horloge = horloge or Horloge()
        self.entrees = (fiche.get("fiche_historique") or {}).get("entrees") or []

    def ajouter(self, type_: str, titre: str, donnees: dict | None = None) -> dict:
        e = ajouter_entree_historique(self.fiche, type_, titre, donnees, self.horloge.iso())
        self.entrees = (self.fiche.get("fiche_historique") or {}).get("entrees") or []
        return e

    def hypothese(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("hypothese", titre, donnees)

    def sonde(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("sonde", titre, donnees)

    def reparation(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("reparation", titre, donnees)

    def mesure(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("mesure", titre, donnees)

    def porte(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("porte", titre, donnees)

    def verdict(self, titre: str, donnees: dict | None = None) -> dict:
        return self.ajouter("verdict", titre, donnees)


def controler_fiche_historique(fh) -> dict:
    """Controle d'integrite : un verdict sans historique documente est INVALIDE."""
    erreurs: list[str] = []
    if not isinstance(fh, dict) or not fh:
        return {"ok": False, "erreurs": ["fiche_historique absente"], "n_entrees": 0}
    if fh.get("schema") != "numenia.s62.fiche_historique/1":
        erreurs.append("schema fiche_historique invalide")
    entrees = fh.get("entrees") or []
    if len(entrees) < 3:
        erreurs.append("historique trop court (moins de 3 entrees horodatees)")
    for i, e in enumerate(entrees):
        if not isinstance(e, dict) or not e.get("horodatage") or not e.get("type") or not e.get("titre"):
            erreurs.append(f"entree {i} incomplete (horodatage/type/titre requis)")
    if fh.get("sha256") != sha256_objet(entrees):
        erreurs.append("sha256 de l'historique different des entrees (historique altere)")
    if not any(e.get("type") == "verdict" for e in entrees if isinstance(e, dict)):
        erreurs.append("aucune entree verdict")
    refus_absolu = any(
        isinstance(e, dict) and ((e.get("donnees") or {}).get("refus_absolu") is True) for e in entrees
    )
    if not refus_absolu and not any(e.get("type") == "sonde" for e in entrees if isinstance(e, dict)):
        erreurs.append("aucune sonde documentee")
    return {
        "ok": not erreurs,
        "erreurs": erreurs,
        "n_entrees": len(entrees),
        "sha256_attendu": sha256_objet(entrees),
        "sha256_declare": fh.get("sha256"),
    }


def ajouter_entree_historique(fiche: dict, type_: str, titre: str, donnees: dict | None = None, horodatage: str | None = None) -> dict:
    """Ajoute une entree horodatee au journal de dissection et rescelle son integrite."""
    fh = fiche.get("fiche_historique")
    if not isinstance(fh, dict) or fh.get("schema") != "numenia.s62.fiche_historique/1":
        fh = {"schema": "numenia.s62.fiche_historique/1", "session": SESSION, "organe": fiche.get("id"), "ouvert": now_iso(), "entrees": []}
    entrees = fh.setdefault("entrees", [])
    entree = {"n": len(entrees) + 1, "horodatage": horodatage or now_iso(), "type": type_, "titre": titre, "donnees": donnees or {}}
    entrees.append(entree)
    fh["n_entrees"] = len(entrees)
    fh["compte_par_type"] = {}
    for e in entrees:
        fh["compte_par_type"][e["type"]] = fh["compte_par_type"].get(e["type"], 0) + 1
    fh["clos"] = horodatage or now_iso()
    fh["sha256"] = sha256_objet(entrees)
    fh["integrite"] = controler_fiche_historique(fh)
    fiche["fiche_historique"] = fh
    return entree


def verdict_valide(fiche: dict | None) -> tuple[bool, list[str]]:
    if not isinstance(fiche, dict):
        return False, ["fiche absente"]
    ctrl = controler_fiche_historique(fiche.get("fiche_historique"))
    return bool(ctrl.get("ok")), list(ctrl.get("erreurs") or [])


def enregistrer_verdict(lab, rec: dict, fiche: dict, etiquette: str | None = None) -> dict:
    """Enregistre un verdict SEULEMENT si la fiche porte un historique valide."""
    ok, erreurs = verdict_valide(fiche)
    if not ok:
        refuse = {
            "schema": "numenia.s62.verdicts.refus/1",
            "session": SESSION,
            "date": now_iso(),
            "id": (fiche or {}).get("id") or rec.get("id"),
            "valide": False,
            "statut": "INVALIDE",
            "motif": "verdict sans fiche_historique valide : " + "; ".join(erreurs),
            "verdict": rec.get("verdict"),
        }
        lab = Path(lab)
        invalides = load_json(lab / "verdicts_invalides.json", {"entrees": []}) or {"entrees": []}
        invalides.setdefault("entrees", []).append(refuse)
        write_json(lab / "verdicts_invalides.json", invalides)
        return refuse
    lab = Path(lab)
    reg_file = lab / "verdicts.json"
    reg = load_json(reg_file, {"schema": "numenia.s62.verdicts/1", "session": SESSION, "entrees": []}) or {"entrees": []}
    rec = dict(rec)
    rec["fiche_historique_sha256"] = (fiche.get("fiche_historique") or {}).get("sha256")
    rec["valide"] = True
    rec.setdefault("date", now_iso())
    reg.setdefault("entrees", []).append(rec)
    write_json(reg_file, reg)
    return rec


def journaliser(etiquette: str, evenement: str, artefacts=None, extra=None, lab=None) -> dict:
    lab = Path(lab) if lab else LAB
    lab.mkdir(parents=True, exist_ok=True)
    journal = lab / "journal.jsonl"
    artefacts = artefacts or []
    if not isinstance(artefacts, (list, tuple)):
        artefacts = [artefacts]
    refs = []
    for item in artefacts:
        p = Path(item)
        if not p.is_absolute():
            p = ROOT / p
        refs.append({"path": rel(p), "sha256": sha256_file(p) if p.exists() else None, "present": p.exists()})
    line = {
        "date": now_iso(),
        "session": SESSION,
        "etiquette": etiquette,
        "evenement": evenement,
        "origine": "S62 / Numenia (evenement local etiquete)",
        "loi9": {"code": 20, "label": f"evenement S62 etiquete : {etiquette}", "origine": "S62"},
        "regle_du_temps": REGLE_TEMPS,
        "artefact": refs[0] if refs else {"path": None, "sha256": None, "present": False},
        "artefacts": refs,
        "statut": "present" if (not refs or all(r["present"] for r in refs)) else "incomplet",
    }
    if extra:
        line["extra"] = extra
    line["etiquete"] = bool(
        line["date"] and line["session"] and line["etiquette"] and line["evenement"] and line["origine"] and line["loi9"].get("label")
    )
    with journal.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


def lire_journal(lab=None) -> list[dict]:
    journal = (Path(lab) if lab else LAB) / "journal.jsonl"
    if not journal.exists():
        return []
    out = []
    for raw in journal.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.strip():
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                pass
    return out


def publier(path, payload: dict, etiquette: str) -> dict:
    """Ecrit une mesure publiee, etiquetee loi 9 (code 20)."""
    payload = dict(payload)
    payload["etiquette"] = etiquette
    payload["loi9"] = {
        "code": 20,
        "session": SESSION,
        "label": f"mesure S62 etiquetee : {etiquette}",
        "origine": "S62",
    }
    if "date" not in payload:
        payload["date"] = now_iso()
    write_json(path, payload)
    return payload


def ecrire_regle_temps(lab=None) -> dict:
    lab = Path(lab) if lab else LAB
    lab.mkdir(parents=True, exist_ok=True)
    path = lab / "regle_du_temps.json"
    payload = {
        "schema": "numenia.s62.regle_temps/1",
        "session": SESSION,
        "date": now_iso(),
        "regle": REGLE_TEMPS,
        "constitution": REGLE_CONSTITUTION,
        "affichee_dans": ["journal S62 (chaque ligne)", "application PC Numenia (bandeau permanent + ecran JOURNAL)"],
        "etiquete": True,
        "loi9": {"code": 20, "label": "regle du temps S62", "origine": "S62"},
    }
    write_json(path, payload)
    journaliser("S62-regle-du-temps", "regle affichee : " + REGLE_TEMPS, [path], {"regle": REGLE_TEMPS}, lab=lab)
    return payload


def appeler_worker(spec: dict, inputs: dict, timeout=None, lab=None) -> dict:
    """Appel worker isole.  timeout=None par defaut : AUCUNE pression de duree.

    Le parametre timeout n'existe que pour compatibilite d'appel ; la boucle S62
    ne l'utilise jamais (la limite est physique : RAM/disque).
    """
    kind = spec["kind"]
    if kind == "gguf_chat":
        rt = runtime_gguf()
        if not rt.get("disponible"):
            return {"ok": False, "erreur": {"type": "RuntimeAbsent", "message": "llama_cpp introuvable"}, "duree_s": 0.0}
        python = rt["python"]
        request = {"kind": kind, "inputs": inputs}
        for k in ("modele", "mode", "n_ctx", "preprocess", "temperature", "seed"):
            if k in spec:
                request[k] = spec[k]
    else:
        request = {"kind": kind, "inputs": inputs}
        request["mode_dir"] = spec.get("model_dir")
        request["model_dir"] = spec.get("model_dir")
        python = sys.executable
    env = dict(os.environ)
    env.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            "NUMENIA_S62_WORKER": "1",
        }
    )
    worker = WORKER if kind == "gguf_chat" else S60_WORKER
    started = time.time()
    kwargs = {}
    if timeout is not None:
        kwargs["timeout"] = timeout
    try:
        process = subprocess.run(
            [python, str(worker)],
            input=json.dumps(request, ensure_ascii=False),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(ROOT),
            env=env,
            **kwargs,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "erreur": {"type": "TimeoutExpired", "message": f"worker depasse {timeout}s"}, "duree_s": round(time.time() - started, 1)}
    lines = [line for line in process.stdout.splitlines() if line.startswith(("S62_RESULT ", "S60_RESULT "))]
    if not lines:
        return {"ok": False, "erreur": {"type": "WorkerSansResultat", "message": (process.stderr or process.stdout or "sortie vide")[-700:]}, "duree_s": round(time.time() - started, 1)}
    try:
        response = json.loads(lines[-1].split(" ", 1)[1])
    except json.JSONDecodeError:
        return {"ok": False, "erreur": {"type": "JSONInvalide", "message": "JSON worker invalide"}, "duree_s": round(time.time() - started, 1)}
    response["duree_processus_s"] = round(time.time() - started, 2)
    response["code_retour"] = process.returncode
    return response


# ---------------------------------------------------------------------------
# Audio local (Piper + parakeet) : runtimes deja presents, aucun telechargement
# ---------------------------------------------------------------------------

def tts_piper(texte: str, wav_path) -> dict:
    global _PIPER_VOICE
    started = time.time()
    if _PIPER_VOICE is None:
        from piper import PiperVoice

        _PIPER_VOICE = PiperVoice.load(str(VOIX_PIPER))
    import wave

    wav_path = Path(wav_path)
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as handle:
        _PIPER_VOICE.synthesize_wav(texte, handle)
    return {
        "ok": True,
        "fichier": rel(wav_path),
        "octets": wav_path.stat().st_size if wav_path.exists() else 0,
        "duree_s": round(time.time() - started, 3),
        "voix": rel(VOIX_PIPER),
        "moteur": "piper local (voix deja presente, aucun telechargement)",
    }


def stt_parakeet_batch(wavs: dict) -> dict:
    spec = {"kind": "audio_parakeet", "model_dir": "data/models/s50/parakeet-tdt-0.6b-v3"}
    inputs = {k: {"audio": rel(v) if not Path(v).is_absolute() else str(v)} for k, v in wavs.items()}
    resp = appeler_worker(spec, inputs)
    out = {}
    if resp.get("ok"):
        for k, v in (resp.get("sorties") or {}).items():
            out[k] = (v or {}).get("texte", "")
    return {"ok": bool(resp.get("ok")), "sorties": out, "duree_s": resp.get("duree_s"), "rapport": resp.get("rapport"), "erreur": resp.get("erreur")}


def memoire_pic_processus() -> float | None:
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi = ctypes.windll.psapi
            fn = psapi.GetProcessMemoryInfo
            fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            fn.restype = wintypes.BOOL
            if fn(kernel32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return round(float(pmc.PeakWorkingSetSize) / (1024.0 * 1024.0), 1)
    except Exception:
        pass
    return None
