"""Les paires ou le maitre n'a pas donne la reponse du monde (defauts a publier)."""
import json
from pathlib import Path

S25 = Path("data/lab/s25")
oracle = json.loads((S25 / "oracle-s25.json").read_text(encoding="utf-8"))
paires = {p["id"]: p for p in json.loads((S25 / "paires.json").read_text(encoding="utf-8"))["paires"]}
lignes = []
for r in oracle["reponses"]:
    if r.get("accord"):
        continue
    p = paires[r["id"]]
    lignes.append("%-13s %-46s monde=%-34s officiel=%-34s brut=%s"
                  % (p["type"], " ".join(p["question_texte"].split())[:46],
                     " ".join(p["reponse"]), r["reponse_officielle"][:34],
                     " ".join(r["texte_brut"].split())[:60]))
texte = "%d paires sans accord (sur %d)\n\n" % (len(lignes), len(oracle["reponses"])) + "\n".join(lignes) + "\n"
(S25 / "defauts-oracle.txt").write_text(texte, encoding="utf-8")
print("%d defauts ecrits" % len(lignes))
