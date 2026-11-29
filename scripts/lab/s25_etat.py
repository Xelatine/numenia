"""Inspection d'etat S25 (pas de mesure, pas d'appel). Sortie ASCII pure."""
import json
from pathlib import Path

S25 = Path("data/lab/s25")
o = json.loads((S25 / "oracle-s25.json").read_text(encoding="utf-8"))
b = json.loads((S25 / "barriere.json").read_text(encoding="utf-8"))
lignes = [
    "refaits=%s" % sorted(o.get("refaits", {}).keys()),
    "accord_global=%s" % o.get("accord_global"),
]
for t in ("explication", "croisement", "chaine", "comparaison", "somme", "lieu"):
    v = o["accord_par_type"].get(t)
    lignes.append("  %-13s %s" % (t, "%d/%d" % (v["accord"], v["n"]) if v else "?"))
lignes.append("budget=%s" % {k: (v["consomme"], v["appels"]) for k, v in b["budget"].items()})
lignes.append("sceau=%s" % json.loads(
    (S25 / "gel-oracle.json").read_text(encoding="utf-8"))["sha256"][:16])
print("\n".join(lignes))
