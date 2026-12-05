#!/usr/bin/env python
"""T02 — LA2 : une maquette sans flux residuel apprend-elle moins ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import harness as H  # noqa: E402

TEST = "T02"
TITRE = "LA2 — flux residuel (avec vs sans)"
JUGE = {
    "question": "une maquette sans flux residuel apprend-elle moins ?",
    "protocole": "meme transformeur BPE d=64, 4 couches, 400 pas, monde S27 80/20 ; BPC de validation",
    "seuil_ferme": "sans residu >= avec residu + 10 %",
    "seuil_ecartee": "sans residu <= avec residu + 2 %",
    "plancher_1418": "le tokeniseur doit repasser les 1418 reponses",
}


def run():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        return {"ok": False, "raison": "plancher 1418 perdu", "plancher_1418": floor}

    torch.manual_seed(42)
    m_avec = H.TinyLM(tok.vocab_size, 64, 4, 4, 64, residual=True)
    torch.manual_seed(42)
    m_sans = H.TinyLM(tok.vocab_size, 64, 4, 4, 64, residual=False)
    r_avec = H.train_lm(m_avec, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    r_sans = H.train_lm(m_sans, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)
    e_avec = H.eval_lm(m_avec, data["val"], tok, seq=64)
    e_sans = H.eval_lm(m_sans, data["val"], tok, seq=64)
    ratio = e_sans["bpc"] / max(1e-12, e_avec["bpc"])
    if ratio >= 1.10:
        verdict = "FERME"
        raison = "sans residu, la maquette apprend moins : %.4f -> %.4f BPC (x%.2f)" % (e_avec["bpc"], e_sans["bpc"], ratio)
    elif ratio <= 1.02:
        verdict = "ÉCARTÉE"
        raison = "sans residu, la maquette apprend autant : %.4f -> %.4f BPC (x%.2f)" % (e_avec["bpc"], e_sans["bpc"], ratio)
    else:
        verdict = "RÉSERVE"
        raison = "ecart intermediaire : %.4f -> %.4f BPC (x%.2f)" % (e_avec["bpc"], e_sans["bpc"], ratio)
    return {
        "ok": True,
        "plancher_1418": floor,
        "mesures": {
            "avec_residu": {**r_avec, **e_avec},
            "sans_residu": {**r_sans, **e_sans},
            "ratio": ratio,
        },
        "verdict": verdict,
        "raison": raison,
        "budget_mesure": {
            "secondes": time.perf_counter() - t0,
            "pas": 800,
            "parametres": r_avec["parametres"] + r_sans["parametres"],
            "telecharges_octets": 0,
        },
        "origines": {
            "residu": "somme x + attention, x + MLP ; ablation = suppression des deux sommes",
            "tokeniseur": "BPE 512",
        },
        "limites": ["aucune convergence complete visee ; le juge porte sur 400 pas"],
    }


def main():
    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    r = run()
    out.update(r)
    out["graines"] = [42]
    out["corpus"] = {"source": "S27 oracle_v2", "s27": 1418, "train": 1134, "val": 284}
    H.save_json(H.LAB / "tests" / "t02_la2_flux_residuel.json", out)
    H.record_budget(TEST, {"ok": r.get("ok", False), **r.get("budget_mesure", {})})
    print(TEST, out.get("verdict"), out.get("raison"))


if __name__ == "__main__":
    main()
