#!/usr/bin/env python
"""T14 — distillation : un maitre ajoute-t-il du savoir a un eleve sur le monde ?"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import harness as H  # noqa: E402

TEST = "T14"
TITRE = "Distillation — maitre vers eleve"
JUGE = {
    "question": "la distillation d'un maitre vers un eleve ajoute-t-elle du savoir sur le monde ?",
    "protocole": "maitre d=128, 4 couches, 500 pas ; eleve d=64, 400 pas ; etiquettes dures vs distillation (T=2, alpha=0,5) ; BPC de validation",
    "seuils": "distille <= dur - 2 % -> PROMU ; ecart < 2 % -> RESERVE ; distille > dur + 2 % -> ELIMINE",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
}


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    data = H.world_encoded("bpe", 64)
    tok = data["tok"]
    floor = data["floor"]
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t14_distillation.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    torch.manual_seed(42)
    teacher = H.TinyLM(tok.vocab_size, 128, 8, 4, 64)
    r_t = H.train_lm(teacher, data["train"], steps=500, batch=32, seq=64, lr=3e-4, seed=42)
    teacher.eval()

    torch.manual_seed(42)
    hard = H.TinyLM(tok.vocab_size, 64, 4, 4, 64)
    r_h = H.train_lm(hard, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42)

    torch.manual_seed(42)
    kd = H.TinyLM(tok.vocab_size, 64, 4, 4, 64)
    r_kd = H.train_lm(kd, data["train"], steps=400, batch=32, seq=64, lr=3e-4, seed=42,
                      teacher=teacher, kd_alpha=0.5, kd_T=2.0)

    e_h = H.eval_lm(hard, data["val"], tok, seq=64)
    e_kd = H.eval_lm(kd, data["val"], tok, seq=64)
    ratio = e_kd["bpc"] / max(1e-12, e_h["bpc"])
    if ratio <= 0.98:
        verdict = "PROMU"
        raison = "la distillation aide : BPC %.4f vs dur %.4f (x%.3f)" % (e_kd["bpc"], e_h["bpc"], ratio)
    elif ratio < 1.02:
        verdict = "RÉSERVE"
        raison = "ecart non concluant : BPC %.4f vs dur %.4f (x%.3f)" % (e_kd["bpc"], e_h["bpc"], ratio)
    else:
        verdict = "ÉLIMINÉ"
        raison = "la distillation nuit : BPC %.4f vs dur %.4f (x%.3f)" % (e_kd["bpc"], e_h["bpc"], ratio)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True,
        "graines": [42],
        "corpus": {"source": "S27 oracle_v2", "train": 1134, "val": 284},
        "plancher_1418": floor,
        "mesures": {
            "maitre": {**r_t, "bpc": H.eval_lm(teacher, data["val"], tok, seq=64)["bpc"]},
            "eleve_dur": {**r_h, **e_h},
            "eleve_distille": {**r_kd, **e_kd},
            "ratio": ratio,
        },
        "verdict": verdict,
        "raison": raison,
        "origines": {
            "maitre": "d=128, 4 couches, entraine 500 pas sur le monde",
            "distillation": "KL(T=2, alpha=0,5) + cross-entropy dure",
            "eleve": "d=64, 4 couches, 400 pas",
        },
        "budget_mesure": {"secondes": time.perf_counter() - t0, "pas": 1300,
                          "parametres": r_t["parametres"] + r_h["parametres"] + r_kd["parametres"],
                          "telecharges_octets": 0},
        "limites": ["un seul maitre, une seule graine ; le maitre n'est pas un LLM externe",
                    "400 pas d'eleve : la distillation peut payer seulement a convergence"],
    })
    H.save_json(H.LAB / "tests" / "t14_distillation.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
