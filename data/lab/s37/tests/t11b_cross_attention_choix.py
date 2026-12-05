#!/usr/bin/env python
"""T11b — cross-attention : confirmation pre-enregistree par choix multiple.

Le juge est ecrit AVANT la mesure (protocoles.md A10) ; il ne reutilise pas les modeles de T11.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import harness as H  # noqa: E402
from t11_cross_attention import CrossLM, choice, train_concat, train_cross  # noqa: E402

TEST = "T11b"
TITRE = "Cross-attention — confirmation pre-enregistree par choix multiple"
JUGE = {
    "question": "la cross-attention lie-t-elle deux flux (question, passage) mieux que la concatenation, sur un choix multiple ?",
    "protocole": "S28 640 train / 160 test ; 5 candidats (bonne reponse + 4 distracteurs) ; concat vs cross, d=64, 2 couches, 500 pas, graine 44 ; log-vraisemblance teacher-forced ; exactitude du choix",
    "seuils": "concat >= 20 % ; cross >= concat + 5 points -> PROMU ; ecart < 5 points -> RESERVE ; cross <= concat - 5 points -> ELIMINE ; concat < 20 % -> ECARTEE",
    "plancher_1418": "le tokeniseur BPE doit repasser les 1418 reponses",
    "pre_enregistre": True,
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
        H.save_json(H.LAB / "tests" / "t11b_cross_attention_choix.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return
    texte = H.load_texte()
    torch.manual_seed(44)
    concat = H.TinyLM(tok.vocab_size, 64, 4, 2, 192)
    torch.manual_seed(44)
    cross = CrossLM(tok.vocab_size, 64, 4, 2)
    r_c = train_concat(concat, tok, texte["train"], 500, 16, 3e-4, 44)
    r_x = train_cross(cross, tok, texte["train"], 500, 16, 3e-4, 44)
    c_c = choice(concat, tok, texte["val"], "concat")
    c_x = choice(cross, tok, texte["val"], "cross")
    delta = c_x["taux"] - c_c["taux"]
    if c_c["taux"] < 0.20:
        verdict = "ÉCARTÉE"
        raison = "concat %.1f %% (< 20 %%) : instrument trop faible" % (100 * c_c["taux"])
    elif delta >= 0.05:
        verdict = "PROMU"
        raison = "choix : cross %.1f %% vs concat %.1f %% (+%.1f points)" % (100 * c_x["taux"], 100 * c_c["taux"], 100 * delta)
    elif delta <= -0.05:
        verdict = "ÉLIMINÉ"
        raison = "choix : cross %.1f %% vs concat %.1f %% (%.1f points)" % (100 * c_x["taux"], 100 * c_c["taux"], 100 * delta)
    else:
        verdict = "RÉSERVE"
        raison = "choix : cross %.1f %% vs concat %.1f %% (ecart %.1f points)" % (100 * c_x["taux"], 100 * c_c["taux"], 100 * delta)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True, "graines": [44],
        "corpus": {"source": "S28 triplets_texte.jsonl", "train": 640, "test": 160, "candidats": 5},
        "plancher_1418": floor,
        "mesures": {"concat": {**r_c, **c_c}, "cross": {**r_x, **c_x}, "delta_points": 100 * delta},
        "verdict": verdict, "raison": raison,
        "origines": {"passage": "encodeur bidirectionnel 2 couches", "question": "decodeur causal 2 couches, cross-attention",
                     "juge": "choix multiple pre-enregistre dans ce fichier et protocoles.md A10"},
        "budget_mesure": {"secondes": time.perf_counter() - t0, "pas": 1000,
                          "parametres": r_c["parametres"] + r_x["parametres"], "telecharges_octets": 0},
        "limites": ["5 candidats, 160 exemples, une graine ; distracteurs des autres lignes"],
        "pre_enregistre": True,
    })
    H.save_json(H.LAB / "tests" / "t11b_cross_attention_choix.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
