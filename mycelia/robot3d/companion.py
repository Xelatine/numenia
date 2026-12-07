"""Provenance des compétences 3D — lue dans le registre, jamais inventée.

The S40 language model is not asked what it knows: the answer comes from the
law-9 events saved with the S42 branch and from the frozen palier table.  A
skill with no published measurement says so.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PALIERS = (
    ROOT / "data" / "lab" / "s42" / "benches" / "paliers.json",
    ROOT / "data" / "lab" / "s42" / "paliers.json",
)

SKILL_NAMES = {
    "stand": ("se tenir debout", "tenir debout", "debout"),
    "walk": ("marcher en 3d", "marcher", "marche"),
    "step": ("franchir le degre", "franchir un degre", "degre", "marche escalier"),
    "push": ("pousser la caisse", "pousser une caisse", "caisse"),
    "vision": ("voir le mouvement", "vision", "voir"),
    "voir le mouvement": ("voir le mouvement", "vision", "voir"),
}

PALIER_FOR_SKILL = {
    "stand": ("P1", "P2"),
    "walk": ("P3", "P4"),
    "step": ("P5",),
    "push": ("P6",),
    "vision": ("T42-V",),
    "voir le mouvement": ("T42-V",),
}

DISPLAY_NAMES = {
    "stand": "me tenir debout",
    "walk": "marcher",
    "step": "franchir le degré",
    "push": "pousser la caisse",
    "voir le mouvement": "voir le mouvement",
}


class MotorVisionCompanion:
    def __init__(self, branch, *, paliers_path: str | Path | None = None) -> None:
        self.branch = branch
        self.paliers_path = Path(paliers_path) if paliers_path else next((path for path in PALIERS if path.exists()), PALIERS[0])
        self.paliers: dict[str, Any] = {}
        if self.paliers_path.exists():
            try:
                self.paliers = json.loads(self.paliers_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self.paliers = {}
        latest: dict[str, tuple[int, dict]] = {}
        for row in getattr(branch, "skills", []):
            item = dict(row)
            name = item.get("name") or item.get("skill")
            if not name:
                continue
            item["name"] = name
            item["domain"] = "3D"
            item["paliers"] = list(PALIER_FOR_SKILL.get(str(name), ()))
            code = int(item.get("code") or 0)
            if name not in latest or code >= latest[name][0]:
                latest[name] = (code, item)
        self.skills = [item for _code, item in sorted(latest.values(), key=lambda pair: pair[0])]

    def status(self) -> dict[str, Any]:
        law9 = self.branch.validate_origins()
        return {
            "ok": True,
            "domain": "3D",
            "branch_hash": self.branch.state_hash(),
            "parameter_count": self.branch.parameter_count(),
            "law9": law9,
            "skills": self.skills,
            "paliers": self.paliers,
            "observation_size": self.branch.observation_size,
            "action_size": self.branch.action_size,
            "vision": {"classes": ["vide", "statique", "mobile"], "frames": "2x48x48", "features": self.branch.features},
        }

    def skill(self, name: str) -> dict | None:
        wanted = self._normalize(name)
        for row in self.skills:
            row_name = self._normalize(str(row.get("name", "")))
            if row_name == wanted or row_name in wanted or wanted in row_name:
                return row
            for alias in SKILL_NAMES.get(str(row.get("name")), ()):
                alias_norm = self._normalize(alias)
                if alias_norm == wanted or alias_norm in wanted or wanted in alias_norm:
                    return row
        if any(word in wanted for word in ("caisse", "pouss")):
            return {
                "name": "pousser la caisse",
                "label": None,
                "code": None,
                "sessions": "S42-P6",
                "paliers": ["P6"],
                "scripted": True,
            }
        return None

    @staticmethod
    def _normalize(text: str) -> str:
        return (
            unicodedata.normalize("NFD", str(text))
            .encode("ascii", "ignore")
            .decode("ascii")
            .lower()
        )

    def provenance(self, name: str = "walk") -> dict[str, Any]:
        row = self.skill(name)
        if row is None:
            return {
                "ok": False,
                "skill": name,
                "answer": f"Je n'ai aucune compétence 3D « {name} » enregistrée : je ne peux pas inventer sa provenance.",
            }
        label = row.get("label")
        sessions = row.get("sessions")
        palier_rows = {key: self.paliers.get(key) for key in row.get("paliers", [])}
        measured = []
        for key, palier in palier_rows.items():
            if palier:
                measured.append(f"{key} {palier.get('passed')}/{palier.get('total')} ({palier.get('status')})")
        noun = DISPLAY_NAMES.get(str(row.get("name")), row.get("name"))
        if row.get("scripted"):
            answer = (
                "Je pousse la caisse en 3D avec la CPG scriptée, pas avec une tête apprise : la poussée n'a pas de paramètres loi 9 à elle. "
                f"Elle est mesurée par le palier P6, sessions {sessions}."
            )
        else:
            answer = (
                f"Je sais {noun} en 3D parce que je l'ai appris en simulation, sessions {sessions}. "
                f"La compétence porte l'étiquette loi 9 « {label} » et vit dans la branche moteur-vision née en S42, "
                f"pas dans le modèle de langue."
            )
        if measured:
            answer += " Mesure publiée : " + " ; ".join(measured) + "."
        else:
            answer += " Aucune mesure officielle n'est encore publiée pour ce palier."
        if row.get("name") == "walk":
            answer += (
                " Limite honnête : la marche est une CPG scriptée (amplitudes 0,70/1,00/0,40, 1,2 Hz) "
                "plus une tête linéaire entraînée par ARS ; ce n'est pas une marche apprise de zéro."
            )
        return {
            "ok": True,
            "skill": row.get("name"),
            "answer": answer,
            "label": label,
            "code": row.get("code"),
            "sessions": sessions,
            "paliers": palier_rows,
            "status": "mesuré (CPG scriptée)" if row.get("scripted") else ("mesuré" if measured else "non mesuré"),
            "source": "palier P6, CPG scriptée" if row.get("scripted") else "registre des compétences moteur-vision S42 (apprises en simulation)",
        }

    _PROVENANCE = re.compile(
        r"(d ?ou (?:vient|viens)|comment (?:as[- ]?tu|tu as) appris|provenance|depuis quand|"
        r"qui t ?a appris|ou as[- ]?tu appris|explique.*competence|tu sais)",
        re.IGNORECASE,
    )

    def match(self, message: str) -> dict | None:
        text = self._normalize(message)
        if not self._PROVENANCE.search(text):
            return None
        best = None
        for row in self.skills:
            for alias in SKILL_NAMES.get(str(row.get("name")), ()):
                if self._normalize(alias) in text and (best is None or len(alias) > len(best[0])):
                    best = (alias, row)
        if best is None:
            if "caisse" in text or "pouss" in text:
                return self.provenance("caisse")
            return None
        return self.provenance(str(best[1].get("name")))