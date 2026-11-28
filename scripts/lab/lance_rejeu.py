#!/usr/bin/env python3
"""Lance les paires K4 (D3, D4) en parallele, un processus par run.

Chaque run ecrit son propre journal (`data/lab/s22/log_rejeu_<bras>_<seed>.txt`).
Les paires sont lancees dans le meme lot pour qu'elles partagent la machine ;
le protocole est a 1 thread par processus et les graines sont semees, donc
l'ordre d'execution ne change pas les flottants.

    python scripts/lab/lance_rejeu.py --seeds 1 2 3 4 5 6 --par 8
"""
from __future__ import annotations

import argparse
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
S22 = ROOT / "data" / "lab" / "s22"


def job(bras: str, seed: int, steps: int, tag: str) -> tuple[str, int, int, float]:
    log = S22 / ("log_rejeu_%s%s_%d.txt" % (bras, ("_" + tag) if tag else "", seed))
    cmd = [str(PY), str(ROOT / "scripts" / "lab" / "s22_rejeu.py"),
           "--bras", bras, "--seeds", str(seed), "--steps", str(steps)]
    if tag:
        cmd += ["--tag", tag]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", CUDA_VISIBLE_DEVICES="",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    debut = time.perf_counter()
    with open(log, "w", encoding="utf-8") as f:
        code = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env).returncode
    return bras, seed, code, round(time.perf_counter() - debut, 1)


def main() -> None:
    ap = argparse.ArgumentParser(description="K4 : lance les paires en parallele")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--bras", nargs="+", default=["D3", "D4"], choices=["D3", "D4"])
    ap.add_argument("--par", type=int, default=8)
    ap.add_argument("--steps", type=int, default=900)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()

    travaux = []
    for seed in a.seeds:
        for bras in a.bras:
            travaux.append((bras, seed, a.steps, a.tag))
    print("[K4] %d runs, %d en parallele, %d pas" % (len(travaux), a.par, a.steps), flush=True)
    echecs = []
    with ThreadPoolExecutor(max_workers=a.par) as pool:
        futurs = [pool.submit(job, *t) for t in travaux]
        for fut in as_completed(futurs):
            bras, seed, code, sec = fut.result()
            print("[K4] %s seed%d %s en %.0f s" % (bras, seed, "OK" if code == 0 else "ECHEC(%d)" % code, sec),
                  flush=True)
            if code != 0:
                echecs.append((bras, seed))
    if echecs:
        raise SystemExit("runs en echec : %s" % echecs)
    print("[K4] tous les runs sont termines", flush=True)


if __name__ == "__main__":
    main()
