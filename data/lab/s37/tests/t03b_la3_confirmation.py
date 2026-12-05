#!/usr/bin/env python
"""T03b — LA3 : confirmation pre-enregistree sur des sessions neuves.

Le juge de ce test est ecrit AVANT la mesure, dans ce fichier et dans protocoles.md (A9).
Il ne reutilise ni les sessions ni les modeles de T03.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch  # noqa: E402
import harness as H  # noqa: E402
from t03_la3_attention_recurrence import train_coref  # noqa: E402

TEST = "T03b"
TITRE = "LA3 — confirmation pre-enregistree (attention vs recurrence)"
JUGE = {
    "question": "sur des sessions Numenia neuves, l'attention resout-elle la reference « il » -> nom mieux qu'une recurrence simple ?",
    "protocole": "sessions graine 44 (2000 train / 600 test), disjointes de T03 ; octet ; attention 2 couches / recurrence GRU 2 couches ; 2000 pas, graines 44 et 45 ; exactitude du nom complet par vraisemblance teacher-forced",
    "seuils": "reference attention faciles >= 60 % ; attention >= recurrence + 10 points -> FERME ; ecart < 10 points -> RESERVE ; recurrence >= attention -> ELIMINE",
    "plancher_1418": "le tokeniseur octet doit repasser les 1418 reponses",
    "pre_enregistre": True,
}
SEQ = 160


def main():
    t0 = time.perf_counter()
    w = H.load_world()
    tok = H.ByteTok()
    floor = H.floor_1418(tok, w["answers"])
    if not floor["tenu"]:
        out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
        out.update({"plancher_1418": floor, "verdict": "ÉCARTÉE", "raison": "plancher 1418 perdu"})
        H.save_json(H.LAB / "tests" / "t03b_la3_confirmation.json", out)
        H.record_budget(TEST, {"ok": False, "raison": "plancher 1418 perdu"})
        print(TEST, "plancher perdu")
        return

    train_s, test_s = H.coref_sessions(seed=44)
    names = H.NOMS_M + H.NOMS_F
    seqs = [tok.encode(f"{s['texte']} {s['question']} {s['reponse']}")[:SEQ] for s in train_s]
    seqs = [c for c in seqs if len(c) >= 8]
    easy = [s for s in test_s if s["facile"]]
    resultats = []
    for seed in (44, 45):
        torch.manual_seed(seed)
        att = H.TinyLM(256, 64, 4, 2, SEQ)
        r_att = train_coref(att, seqs, 2000, 32, 3e-4, seed)
        torch.manual_seed(seed)
        rec = H.RecurrentLM(256, 64, 2, SEQ)
        r_rec = train_coref(rec, seqs, 2000, 32, 3e-4, seed)
        e_att = H.score_names(att, tok, test_s, names, seq=SEQ)
        e_rec = H.score_names(rec, tok, test_s, names, seq=SEQ)
        a_easy = H.score_names(att, tok, easy, names, seq=SEQ)
        r_easy = H.score_names(rec, tok, easy, names, seq=SEQ)
        resultats.append({"graine": seed, "attention": {**r_att, "toutes": e_att, "faciles": a_easy},
                          "recurrence": {**r_rec, "toutes": e_rec, "faciles": r_easy}})

    att_easy = sum(r["attention"]["faciles"]["taux"] for r in resultats) / len(resultats)
    rec_easy = sum(r["recurrence"]["faciles"]["taux"] for r in resultats) / len(resultats)
    delta = att_easy - rec_easy
    if att_easy < 0.60:
        verdict = "ÉCARTÉE"
        raison = "plancher de reference non tenu : attention %.1f %% (< 60 %%)" % (100 * att_easy)
    elif delta >= 0.10:
        verdict = "FERME"
        raison = "attention %.1f %% vs recurrence %.1f %% sur les faciles (ecart +%.1f points)" % (100 * att_easy, 100 * rec_easy, 100 * delta)
    elif delta >= 0.0:
        verdict = "RÉSERVE"
        raison = "attention %.1f %% vs recurrence %.1f %% (ecart +%.1f points, sous 10)" % (100 * att_easy, 100 * rec_easy, 100 * delta)
    else:
        verdict = "ÉLIMINÉ"
        raison = "la recurrence egale ou depasse l'attention : %.1f %% vs %.1f %%" % (100 * rec_easy, 100 * att_easy)

    out = H.result_shell(TEST, TITRE, JUGE, JUGE["question"])
    out.update({
        "ok": True, "graines": [44, 45],
        "corpus": {"source": "sessions Numenia graine 44", "train": 2000, "test": 600, "faciles": len(easy)},
        "plancher_1418": floor,
        "mesures": {"resultats": resultats, "attention_faciles_moyenne": att_easy,
                    "recurrence_faciles_moyenne": rec_easy, "ecart_points": 100 * delta},
        "verdict": verdict, "raison": raison,
        "origines": {"sessions": "graine 44, disjointes de T03 (graine 42)",
                     "juge": "ecrit dans ce fichier et publie dans protocoles.md A9 avant l'execution"},
        "budget_mesure": {"secondes": time.perf_counter() - t0, "pas": 8000,
                          "parametres": sum(r["attention"]["parametres"] + r["recurrence"]["parametres"] for r in resultats),
                          "telecharges_octets": 0},
        "limites": ["sessions courtes, 12 noms, une architecture de recurrence ; deux graines"],
        "pre_enregistre": True,
    })
    H.save_json(H.LAB / "tests" / "t03b_la3_confirmation.json", out)
    H.record_budget(TEST, {"ok": True, **out["budget_mesure"]})
    print(TEST, verdict, raison)


if __name__ == "__main__":
    main()
