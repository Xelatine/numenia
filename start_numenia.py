"""Lanceur de l'application Numenia S61 (scripts/numenia_app.py).

Application PC native (fenêtre Tkinter, style vert phosphore) : aucun serveur
web, aucun navigateur, aucun port.

Usage (depuis G:/mycelia) :
    .venv/Scripts/python.exe start_numenia.py
    .venv/Scripts/python.exe start_numenia.py --terminal
    double-clic Windows : Lancer-Numenia.cmd

Comportement :
  * choisit l'interpréteur Python qui a tkinter et yaml (.venv en priorité) ;
  * ouvre la fenêtre PC de l'application ;
  * recopie sa sortie dans data/lab/s61/app/app.log ;
  * Ctrl+C (ou la croix de la fenêtre) arrête proprement l'application.
"""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

# Console Windows en cp1252 : forcer l'UTF-8 pour les accents.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parent
APP = ROOT / "scripts" / "numenia_app.py"
LOG = ROOT / "data" / "lab" / "s61" / "app" / "app.log"
# Sous Windows, l'enfant python.exe ne doit pas ouvrir de console quand le
# lanceur tourne sans console (pythonw / double-clic).
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform.startswith("win") else 0


def _a_tkinter_et_yaml(py: Path) -> bool:
    if py.resolve() == Path(sys.executable).resolve():
        return all(importlib.util.find_spec(m) is not None for m in ("tkinter", "yaml"))
    try:
        r = subprocess.run(
            [str(py), "-c", "import tkinter, yaml"],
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
        if _a_tkinter_et_yaml(py):
            return py
    return None


def _consigner(message: str) -> None:
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as journal:
            journal.write(message + "\n")
    except OSError:
        pass


def erreur(message: str) -> None:
    if sys.stderr is not None:
        print(message, file=sys.stderr)
    _consigner(message)
    if sys.stdout is None or sys.stderr is None:
        try:
            import tkinter as tk
            from tkinter import messagebox

            racine = tk.Tk()
            racine.withdraw()
            messagebox.showerror("Numenia S61", message)
            racine.destroy()
        except Exception:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="Lanceur de l'application Numenia S61 (fenêtre PC native ou terminal).")
    ap.add_argument("--terminal", action="store_true", help="lancer le poste de commande en terminal")
    ap.add_argument("--auto", action="store_true", help="transmettre --auto a l'application (objectifs valides d'office)")
    args = ap.parse_args()

    if not APP.exists():
        erreur(f"ERREUR : {APP} introuvable.")
        return 1

    py = trouver_python()
    if py is None:
        erreur("ERREUR : aucun interpréteur Python avec tkinter et yaml n'a été trouvé (.venv attendu).")
        return 1

    if args.terminal:
        cmd = [str(py), "-u", str(APP), "--terminal"]
        if args.auto:
            cmd.append("--auto")
        return subprocess.run(cmd, cwd=str(ROOT)).returncode

    LOG.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(py), "-u", str(APP), "--pc"]
    if args.auto:
        cmd.append("--auto")
    if sys.stdout is not None:
        print(f"Numenia — ouverture de la fenêtre PC ({py})")
        print("Aucun navigateur, aucun serveur web, aucun port.")

    process = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        creationflags=CREATE_NO_WINDOW,
    )

    interrompu = False
    try:
        assert process.stdout is not None
        with LOG.open("a", encoding="utf-8") as journal:
            journal.write(f"\n=== lancement PC {process.pid} ===\n")
            journal.flush()
            for line in process.stdout:
                if sys.stdout is not None:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                journal.write(line)
                journal.flush()
    except KeyboardInterrupt:
        interrompu = True
        if sys.stdout is not None:
            print("\nArrêt demandé — fermeture de l'application.")
        process.terminate()
    finally:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    if interrompu:
        return 0
    code = process.returncode or 0
    if code != 0:
        erreur(f"ERREUR : l'application Numenia s'est arrêtée avec le code {code}. Détail dans {LOG}.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
