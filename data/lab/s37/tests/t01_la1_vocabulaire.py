#!/usr/bin/env python
"""T01 — LA1 : un vocabulaire appris encode-t-il le monde mieux que l'octet nu ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import harness as H  # noqa: E402

TEST = "T01"
TITRE = "LA1 — vocabulaire appris (octet vs BPE 512)"
JUGE = {
    "question": "un vocabulaire appris (BPE 512, 256 fusions) encode-t-il le monde mieux que l'octet nu (256) ?",
    "protocole": "meme transformeur d=64, 4 couches, 4 tetes ; 400 pas, batch 32 ; monde S27 80/20 ; BPC de validation",
    "seuil_ferme": "BPE <= octet - 5 %",
    "seuil_ecartee": "BPE > octet + 2 %",
    "plancher_1418": "les deux tokeniseurs doivent repasser les 1418 reponses mot pour mot",
}


def run():
    t0 = time.perf_counter()
    w = H.load_world()
    byte = H.world_encoded("byte", 128)
    bpe = H.world_encoded("bpe", 64)
    floor_byte = byte["floor"]
    floor_bpe = bpe["floor"]
    if not (floor_byte["tenu"] and floor_bpe["tenu"]):
        return {"ok": False, "raison": "plancher 1418 perdu", "plancher_1418": {"octet": floor_byte, "bpe": floor_bpe}}

    torch.manual_seed(42)
    m_byte = H.TinyLM(256, 64, 4, 4, 128)
    m_bpe = H.TinyLM(bpe["tok"].vocab_size, 64, 4, 4, 64)
    r_byte = H.train_lm(m_byte, byte["train"], steps=400, batch=32, seq=128, lr=3e-4, seed=42)
    r_bpe = H.train_lm(m_bpe, bpe["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    e_byte = H.eval_lm(m_byte, byte["val"], byte["tok"], seq=128)
    e_bpe = H.eval_lm(m_bpe, bpe["val"], bpe["tok"], seq=64)
    delta = (e_bpe["bpc"] - e_byte["bpc"]) / max(1e-12, e_byte["bpc"])
    if e_bpe["bpc"] <= e_byte["bpc"] * 0.95:
        verdict = "FERME"
        raison = "le vocabulaire appris gagne : %.4f -> %.4f BPC (%.1f %%)" % (e_byte["bpc"], e_bpe["bpc"], -100 * delta)
    elif e_bpe["bpc"] > e_byte["bpc"] * 1.02:
        verdict = "ÉCARTÉE"
        raison = "le vocabulaire appris perd : %.4f -> %.4f BPC (+%.1f %%)" % (e_byte["bpc"], e_bpe["bpc"], 100 * delta)
    else:
        verdict = "RÉSERVE"
        raison = "ecart non concluant : %.4f -> %.4f BPC (%+.1f %%)" % (e_byte["bpc"], e_bpe["bpc"], 100 * delta)
    return {
        "ok": True,
        "plancher_1418": {"octet": floor_byte, "bpe": floor_bpe},
        "mesures": {
            "octet": {**r_byte, **e_byte},
            "bpe": {**r_bpe, **e_bpe},
            "delta_bpc": delta,
        },
        "verdict": verdict,
        "raison": raison,
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_byte["parametres"] + r_bpe["parametres"],
            "telecharges_octets": 0,
        },
        "origines": {
            "vocabulaire": "BPE 512 appris sur le train du monde, 256 fusions, chunks de 12 000",
            "monde": w["sha"],
            "split": "80/20 par sha256(id), 1 134 train / 284 validation",
        },
        "limites": ["la comparaison porte sur 400 pas, pas sur une convergence complete"],
    }


def main():
    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    r = run()
    out.update(r)
    out["graines"] = [42]
    out["corpus"] = {"source": "S27 oracle_v2", "s27": 1418, "train": 1134, "val": 284}
    H.save_json(H.LAB / "tests" / "t01_la1_vocabulaire.json", out)
    H.record_budget(TEST, {"ok": r.get("ok", False), **r.get("budget_mesure", {})})
    print(TEST, out.get("verdict"), out.get("raison"))


if __name__ == "__main__":
    main()
