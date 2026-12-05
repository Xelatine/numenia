#!/usr/bin/env python3
"""S30 -- LE DOUBLE V4 : les regles du monde passent avant la copie.

L'ordre est publie et ne change pas :

    REGLE S30   fiche de conversation, chaine, calcul, texte  -- aucun appel
    REGLE S28   les sept types compiles de S28                -- aucun appel
    TRIPLET     l'archive rend son texte                       -- aucun appel
    REFUS       la frontiere

Aucun relais vivant : ce double est celui du juge B3 « sans maitre ». S'il ne
sait pas, il le dit ; il n'emprunte pas une reponse.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "lab")]

from s27_oracle import S27, charger, norm                            # noqa: E402
from s28_double import DoubleV3                                      # noqa: E402
from s30_regles import Chaine, resoudre_s30                          # noqa: E402

S28 = ROOT / "data" / "lab" / "s28"


def faits_des_textes(triplets_s28: list[dict]) -> list[dict]:
    """Les 800 triplets de type texte portent (entite, attribut) -> reponse."""
    out = []
    for t in triplets_s28:
        if t.get("type") != "texte":
            continue
        m = t.get("meta") or {}
        if not m.get("entite") or not m.get("attribut"):
            continue
        out.append({"entite": m["entite"], "attribut": m["attribut"],
                    "valeur": t.get("reponse")})
    return out


ARCHIVE_S30 = S30 = ROOT / "data" / "lab" / "s30" / "archive.json"


class DoubleV4(DoubleV3):
    def __init__(self, oracle_s27: dict, triplets_s28: dict | None = None,
                 chaine: Chaine | None = None, **kw) -> None:
        super().__init__(oracle_s27, triplets_s28, **kw)
        t28 = (triplets_s28 or {}).get("triplets", [])
        # Deux tables : les faits de l'archive S28 (valeurs partagees, donc une
        # chaine sur ces valeurs est ambigue et refuse) et le monde des chaines
        # (valeurs uniques, chaine resolue). Aucune des deux n'est un examen.
        faits = faits_des_textes(t28)
        try:
            from s30_chaine import faits as faits_monde, monde
            faits = faits + faits_monde(monde(300, 3003))
        except Exception:                                       # noqa: BLE001
            pass
        self.chaine = chaine or Chaine(faits)
        # L'acquisition S30 : des triplets neufs, verifies par execution ou par le
        # monde, qui repondent AVANT la frontiere.
        self.s30 = {}
        if ARCHIVE_S30.exists():
            blob = charger(ARCHIVE_S30)
            self.s30 = {(norm(t["question"]), norm(t.get("fiche", ""))): t
                        for t in blob.get("triplets", [])}
        # S33 P2 : le savoir consolide (trace verifiee + repetition) repond avant
        # l'archive S30 et avant le relais. Il n'entre ici que ce que le monde a
        # recalcule : la garde est dans s33_savoir, pas dans le double.
        self.s33: dict = {}
        self._s33_mtime = None
        self._savoir_s33()

    def _savoir_s33(self) -> dict:
        """Le savoir consolide, relu des que le fichier change (mtime).

        Sans cette relecture, un moteur construit avant la consolidation
        repondrait encore SESSION apres la promotion : la preuve visible du P6
        serait perdue. Le fichier n'est relu qu'une fois par changement.
        """
        try:
            from s33_savoir import SAVOIR as SAVOIR_S33
            m = SAVOIR_S33.stat().st_mtime
        except OSError:
            return self.s33
        if m != self._s33_mtime:
            from s33_savoir import charger as charger_savoir
            # S34 I4 : un triplet revoque ne se sert plus (la trace et le
            # savoir sont marques, jamais reecrits).
            self.s33 = {(norm(t["question"]), norm(t.get("fiche", ""))): t
                        for t in charger_savoir().get("triplets", [])
                        if not t.get("revoque") and not t.get("test")}
            self._s33_mtime = m
        return self.s33

    def repondre(self, question: str, fiche: str = "", **kw) -> dict:
        kw.pop("voie", None)
        r = resoudre_s30(question, fiche, self.chaine)
        if r:
            return self._r(r[1], "REGLE", r[0], None, None, bool(fiche))
        t = self.s30.get((norm(question), norm(fiche)))
        if t is not None:
            return self._r(t["reponse"], "TRIPLET", "copie-acquise", t["id"], None,
                           bool(fiche))
        t = self._savoir_s33().get((norm(question), norm(fiche)))
        if t is not None:
            return self._r(t["reponse"], "TRIPLET", "copie-consolidee", t["id"], None,
                           bool(fiche))
        return super().repondre(question, fiche, **kw)


def charger_double() -> DoubleV4:
    o27 = charger(S27 / "oracle_v2.json")
    t28 = charger(S28 / "triplets.json") if (S28 / "triplets.json").exists() else None
    return DoubleV4(o27, t28, live=False)


if __name__ == "__main__":
    d = charger_double()
    print("[double v4] chaine : %d faits (entite, attribut)"
          % len(d.chaine.par_cle), flush=True)
    for q in ("Quelle est la langue du pays dont la capitale est Aldren ?",
              "Quelle est la capitale de la ville dont la langue est le velmorien ?"):
        print("  ", q, "->", d.repondre(q), flush=True)
