"""Lanceur de l'application Numenia S61 (scripts/numenia_app.py).

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe start_numenia.py
    python start_numenia.py [--port 8782] [--no-browser] [--terminal] [--auto]
    double-clic Windows : Lancer-Numenia.cmd

Comportement :
  * choisit l'interpréteur Python qui a flask et yaml (.venv en priorité) ;
  * refuse une seconde instance si le port est déjà pris et rouvre la page ;
  * lance l'application web sur 127.0.0.1, recopie sa sortie ici + dans
    data/lab/s61/app/server.log ;
  * ouvre le navigateur par défaut sur /organes dès que le serveur répond ;
  * Ctrl+C arrête proprement le serveur (jamais de kill global).
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

# Console Windows en cp1252 : forcer l'UTF-8 pour les accents.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parent
APP = ROOT / "scripts" / "numenia_app.py"
LOG = ROOT / "data" / "lab" / "s61" / "app" / "server.log"
PORT_DEFAUT = 8782
ATTENTE_MAX_S = 20.0


def port_valide(valeur: str) -> int:
    try:
        port = int(valeur)
    except ValueError:
        raise argparse.ArgumentTypeError(f"port invalide : {valeur!r}")
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("le port doit être entre 1 et 65535")
    return port


def port_occupe(port: int) -> bool:
    """Vrai si quelque chose écoute déjà sur le port (vraie connexion locale)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1.0)
        try:
            sock.connect(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _a_flask_et_yaml(py: Path) -> bool:
    if py.resolve() == Path(sys.executable).resolve():
        return all(importlib.util.find_spec(m) is not None for m in ("flask", "yaml"))
    try:
        r = subprocess.run(
            [str(py), "-c", "import flask, yaml"],
            capture_output=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def trouver_python() -> Path | None:
    candidats: list[Path] = []
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python", "venv/Scripts/python.exe"):
        p = ROOT / rel
        if p.exists():
            candidats.append(p)
    candidats.append(Path(sys.executable))
    vus: set[str] = set()
    for py in candidats:
        cle = str(py.resolve()).lower()
        if cle in vus:
            continue
        vus.add(cle)
        if _a_flask_et_yaml(py):
            return py
    return None


def ouvrir_navigateur(url: str) -> bool:
    """Ouvre l'URL locale dans le navigateur par défaut, sans réseau sortant."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(url)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def ouvrir_si_demande(url: str, sans_navigateur: bool) -> None:
    if sans_navigateur:
        return
    if not ouvrir_navigateur(url):
        print(f"Navigateur non ouvert — ouvre l'URL manuellement : {url}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Lanceur de l'application Numenia S61 (web locale ou terminal).")
    ap.add_argument("--port", type=port_valide, default=PORT_DEFAUT, help=f"port local 1-65535 (defaut {PORT_DEFAUT})")
    ap.add_argument("--no-browser", action="store_true", help="ne pas ouvrir le navigateur")
    ap.add_argument("--terminal", action="store_true", help="lancer le poste de commande en terminal")
    ap.add_argument("--auto", action="store_true", help="transmettre --auto a l'application (objectifs valides d'office)")
    args = ap.parse_args()

    if not APP.exists():
        print(f"ERREUR : {APP} introuvable.")
        return 1

    py = trouver_python()
    if py is None:
        print("ERREUR : aucun interpréteur Python avec flask et yaml n'a été trouvé (.venv attendu).")
        return 1

    if args.terminal:
        cmd = [str(py), "-u", str(APP), "--terminal"]
        if args.auto:
            cmd.append("--auto")
        return subprocess.run(cmd, cwd=str(ROOT)).returncode

    url = f"http://127.0.0.1:{args.port}/organes"
    if port_occupe(args.port):
        print(f"L'application Numenia tourne déjà sur le port {args.port} — rien à lancer.")
        print(f"URL : {url}")
        ouvrir_si_demande(url, args.no_browser)
        return 0

    LOG.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(py), "-u", str(APP), "--web", "--port", str(args.port)]
    if args.auto:
        cmd.append("--auto")
    print(f"Numenia — lancement de {APP.name} ({py})")
    print(f"URL : {url}")

    process = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    fin = time.monotonic() + ATTENTE_MAX_S
    while time.monotonic() < fin and process.poll() is None:
        if port_occupe(args.port):
            ouvrir_si_demande(url, args.no_browser)
            break
        time.sleep(0.25)

    interrompu = False
    try:
        assert process.stdout is not None
        with LOG.open("a", encoding="utf-8") as journal:
            journal.write(f"\n=== lancement {process.pid} ===\n")
            for line in process.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                journal.write(line)
                journal.flush()
    except KeyboardInterrupt:
        interrompu = True
        print("\nArrêt demandé — extinction du serveur.")
        process.terminate()
    finally:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    print("Numenia — serveur arrêté.")
    if interrompu:
        return 0
    return process.returncode or 0


if __name__ == "__main__":
    raise SystemExit(main())
