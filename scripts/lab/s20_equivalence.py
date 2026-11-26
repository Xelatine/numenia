#!/usr/bin/env python3
"""S20 phase 0 -- LE TEST D'EQUIVALENCE (RS2) et le benefice mesure (RS3).

Trois semences x deux corpus. Pour chaque couple :

  1. l'etat du cerveau est exporte en bits exacts (s20_export.py) ;
  2. le Python de reference (torch) calcule les logits, position par position ;
  3. le moteur Rust calcule les memes logits ;
  4. on compare BIT A BIT, on mesure l'ecart en ULP, et on separe ce qui vient
     de la tete de lecture (position 0, etat nul) de ce qui vient de la
     propagation (positions >= 1).

Ce que le test ne fait pas : il ne compare pas des poids entraines, il compare
la FONCTION (les logits pour un etat et un contexte donnes). C'est le seul
niveau ou une comparaison bit a bit a un sens sans reentrainer : deux moteurs
qui divergent d'un ULP a la premiere multiplication divergent partout ensuite,
et un entrainement entier ne ferait qu'amplifier l'ecart sans rien apprendre de
plus sur sa cause.

    python scripts/lab/s20_equivalence.py --seeds 1 2 3 --n 100
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

import torch  # noqa: E402

from lab_common import write_json  # noqa: E402
from repaired_mycelia import load_brain  # noqa: E402
import s20_export  # noqa: E402

LAB = ROOT / "data" / "lab"
S20 = LAB / "s20"
S20.mkdir(parents=True, exist_ok=True)
MOTOR = S20 / "motor.exe"


def bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def ulp(a: float, b: float) -> int:
    """Distance en ULP entre deux flottants (monotone, signe compris)."""
    ia, ib = bits(a), bits(b)
    ia = ia if ia < 0x80000000 else 0x80000000 - (ia & 0x7FFFFFFF)
    ib = ib if ib < 0x80000000 else 0x80000000 - (ib & 0x7FFFFFFF)
    return abs(ia - ib)


def comparer(ref: list[list[float]], rust: list[list[float]]) -> dict:
    n = same = 0
    pire = 0.0
    pire_ulp = 0
    pire_ulp_grand = 0
    n_grand = 0
    egaux_par_position: list[float] = []
    ulp_par_position: list[int] = []
    for pos, (a, b) in enumerate(zip(ref, rust)):
        eq = 0
        mu = 0
        for x, y in zip(a, b):
            n += 1
            d = abs(x - y)
            pire = max(pire, d)
            u = ulp(x, y)
            pire_ulp = max(pire_ulp, u)
            # Un ULP n'a de sens que loin de zero : pres de 0 deux flottants
            # voisins sont a des millions d'ULP pour un ecart de 1e-30. On
            # publie donc aussi la borne sur les elements d'amplitude >= 0.01.
            if abs(x) >= 1e-2:
                n_grand += 1
                pire_ulp_grand = max(pire_ulp_grand, u)
            mu = max(mu, u)
            if x == y:
                eq += 1
                same += 1
        egaux_par_position.append(round(eq / max(1, len(a)), 6))
        ulp_par_position.append(mu)
    return {"elements": n, "identiques": same,
            "fraction_identique": round(same / max(1, n), 6),
            "ecart_absolu_max": float("%.3e" % pire), "ulp_max": pire_ulp,
            "ulp_max_grand": pire_ulp_grand, "n_grand": n_grand,
            "identiques_par_position": egaux_par_position,
            "ulp_max_par_position": ulp_par_position}


def main() -> None:
    ap = argparse.ArgumentParser(description="S20 : equivalence bit a bit Python/Rust")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--corpus", nargs="+", default=["professeur.json", "professeur_gate.json"])
    ap.add_argument("--bench", type=int, default=3)
    a = ap.parse_args()

    if not MOTOR.exists():
        raise SystemExit("moteur absent : rustc -O scripts/rust/motor.rs -o data/lab/s20/motor.exe")

    torch.set_num_threads(1)
    faits_de = {"professeur.json": "faits.json", "professeur_gate.json": "faits_gate.json"}
    resultat = {"schema": "numenia.s20.equivalence/1",
                "critere": "RS2 : logits bit a bit identiques, meme etat, meme semence",
                "n_contextes": a.n, "couples": []}

    for corpus in a.corpus:
        for seed in a.seeds:
            cerveau = LAB / "s18" / ("cerveau_s18_seed%d.pt" % seed)
            if not cerveau.exists():
                cerveau = LAB / "s18" / ("gate_seed%d.pt" % seed)
            faits = LAB / "s18" / faits_de[corpus]
            tag = "seed%d_%s" % (seed, corpus.replace(".json", ""))
            etat_txt = S20 / ("state_%s.txt" % tag)
            contexte = s20_export.contextes_de(faits, a.n, "A")
            info = s20_export.exporter(cerveau, contexte, etat_txt)

            brain = load_brain(cerveau)
            # -- reference Python (torch) --
            t0 = time.perf_counter()
            ref: list[list[float]] = []
            argmax_ref: list[int] = []
            for ctx in contexte:
                x = torch.tensor([ctx], dtype=torch.long)
                with torch.no_grad():
                    logits = brain(x, grow=False, trace=False)[0][0].float()
                ref.append([float(v) for v in logits.reshape(-1).tolist()])
                argmax_ref.append(int(logits[-1].argmax()))
            t_python = time.perf_counter() - t0
            # determinisme du Python lui-meme
            with torch.no_grad():
                l1 = brain(torch.tensor([contexte[0]], dtype=torch.long), grow=False, trace=False)[0]
                l2 = brain(torch.tensor([contexte[0]], dtype=torch.long), grow=False, trace=False)[0]
            py_det = bool(torch.equal(l1, l2))

            # -- moteur Rust --
            env = dict(os.environ, S20_BENCH=str(a.bench))
            sortie = S20 / ("traduit_%s.txt" % tag)
            proc = subprocess.run([str(MOTOR), str(etat_txt), str(sortie)],
                                  capture_output=True, text=True, env=env, timeout=1800)
            if proc.returncode != 0:
                raise SystemExit("moteur en echec : %s" % proc.stderr[-2000:])
            lignes = [l.split(" ") for l in sortie.read_text(encoding="utf-8").strip().split("\n")]
            rust: list[list[float]] = []
            argmax_rust: list[int] = []
            for parts in lignes:
                n_pos = int(parts[3])
                vals = [struct.unpack("<f", struct.pack("<I", int(h, 16)))[0] for h in parts[4:]]
                largeur = len(vals) // n_pos
                rust.append(vals)
                argmax_rust.append(int(parts[2]))
            bench = [l for l in proc.stdout.splitlines() if l.startswith("S20-BENCH")]
            paires_s = float(bench[0].split("paires_par_seconde=")[1].split()[0]) if bench else 0.0
            moteur = [l for l in proc.stdout.splitlines() if l.startswith("S20-MOTOR")][0]

            # -- comparaison --
            cmp_all = comparer(ref, rust)
            # position 0 = tete de lecture seule (etat nul) ; >=1 = propagation.
            # La largeur depend de la longueur du contexte, donc elle se calcule
            # par ligne : les contextes n'ont pas tous 11 tokens.
            largeur = int(brain.vocab)
            tete_ref = [r[:largeur] for r in ref]
            tete_rust = [r[:largeur] for r in rust]
            tete = comparer(tete_ref, tete_rust)
            accord_argmax = sum(int(x == y) for x, y in zip(argmax_ref, argmax_rust)) / max(1, len(argmax_ref))
            couple = {
                "seed": seed, "corpus": corpus, "cerveau": cerveau.name,
                "contextes": len(contexte), "positions": len(contexte[0]),
                "python_deterministe": py_det,
                "python_secondes": round(t_python, 3),
                "python_paires_par_seconde": round(len(contexte) / max(1e-9, t_python), 1),
                "rust_paires_par_seconde": paires_s,
                "facteur": round(paires_s / max(1e-9, len(contexte) / max(1e-9, t_python)), 2),
                "comparaison": cmp_all,
                "tete_seule": tete,
                "accord_argmax": round(accord_argmax, 4),
                "moteur": moteur,
                "etat_octets": info["octets"],
            }
            resultat["couples"].append(couple)
            write_json(S20 / ("equivalence_%s.json" % tag), couple)
            print("[%s] bit-identique %.2f %% | ULP max %d | ecart %.2e | argmax %.1f %% | "
                  "python det. %s | %.0fx"
                  % (tag, 100 * cmp_all["fraction_identique"], cmp_all["ulp_max"],
                     cmp_all["ecart_absolu_max"], 100 * accord_argmax, py_det, couple["facteur"]),
                  flush=True)

    if resultat["couples"]:
        fr = [c["comparaison"]["fraction_identique"] for c in resultat["couples"]]
        ulps = [c["comparaison"]["ulp_max"] for c in resultat["couples"]]
        acc = [c["accord_argmax"] for c in resultat["couples"]]
        fac = [c["facteur"] for c in resultat["couples"]]
        resultat["resume"] = {
            "bit_identique_min": min(fr), "bit_identique_moyen": round(sum(fr) / len(fr), 6),
            "ulp_max": max(ulps), "ulp_max_grand": max(c["comparaison"]["ulp_max_grand"]
                                                         for c in resultat["couples"]),
            "accord_argmax_moyen": round(sum(acc) / len(acc), 4),
            "facteur_moyen": round(sum(fac) / len(fac), 2),
            "python_deterministe": all(c["python_deterministe"] for c in resultat["couples"]),
        }
        # RS2 : le critere est l'egalite bit a bit, pas une tolerance.
        resultat["verdict_rs2"] = ("EQUIVALENT" if min(fr) == 1.0 and max(ulps) == 0
                                   else "DIVERGENT")
        resultat["verdict_rs3"] = ("rentable" if sum(fac) / len(fac) >= 2.0
                                   else "non rentable pour l'instant")
        write_json(S20 / "equivalence.json", resultat)
        r = resultat["resume"]
        print("[S20] RS2 %s : bit-identique %.2f %%, ULP max %d, accord argmax %.1f %%" %
              (resultat["verdict_rs2"], 100 * r["bit_identique_moyen"], r["ulp_max"],
               100 * r["accord_argmax_moyen"]))
        print("[S20] RS3 %s : facteur %.1fx" % (resultat["verdict_rs3"], r["facteur_moyen"]))


if __name__ == "__main__":
    main()
