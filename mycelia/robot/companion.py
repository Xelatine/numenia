"""La branche motrice à côté du cerveau S40, jamais dedans.

``MotorCompanion`` is the interface between the text body and the simulated
body.  It holds the motor branch and the skill registry, and it checks that the
transformer's matter hash did not move while the branch was attached.  The text
model is not wrapped, fine-tuned or modified: the companion only reads it to
compare hashes.  Skill provenance is answered from the registry of what was
actually learned, never invented by the language model.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .policy import MotorBranch

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BRANCH = ROOT / "data" / "lab" / "s41" / "motor" / "branch_flat.pt"
DEFAULT_SKILLS = ROOT / "data" / "lab" / "s41" / "motor" / "skills.jsonl"


def _load_skill_rows(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


class MotorCompanion:
    def __init__(
        self,
        engine,
        *,
        branch_path: str | Path | None = None,
        skills_path: str | Path | None = None,
    ) -> None:
        self.engine = engine
        self.branch_path = Path(branch_path) if branch_path else DEFAULT_BRANCH
        self.skills_path = Path(skills_path) if skills_path else DEFAULT_SKILLS
        self.text_hash_at_attach = engine.model.all_state_hash()
        self.text_parameters = engine.model.count_parameters()
        if self.branch_path.exists():
            self.branch = MotorBranch.load(self.branch_path)
            self.branch_loaded = True
        else:
            self.branch = MotorBranch(observation_size=32, action_size=6, hidden=0)
            self.branch_loaded = False
        self.skills = _load_skill_rows(self.skills_path)
        self.attached_at = datetime.now(timezone.utc).isoformat()

    # ------------------------------------------------------------- integrity
    def text_is_intact(self) -> bool:
        return self.engine.model.all_state_hash() == self.text_hash_at_attach

    def attach(self) -> dict:
        """Attach the branch and prove the text body did not move.

        The comparison is against the hash captured at construction time, not
        a hash taken on both sides of an empty block: if anything had written
        into the transformer between construction and attach, this fails.
        """
        now = self.engine.model.all_state_hash()
        return {
            "ok": now == self.text_hash_at_attach,
            "text_hash": self.text_hash_at_attach,
            "text_hash_after_attach": now,
            "text_parameters": self.text_parameters,
            "branch_loaded": self.branch_loaded,
            "branch_parameters": self.branch.parameter_count(),
            "branch_state_hash": self.branch.state_hash(),
            "law9": self.branch.validate_origins(),
            "skills": len(self.skills),
        }

    def status(self) -> dict:
        floors = self.engine.status()
        return {
            "attached": True,
            "text_is_intact": self.text_is_intact(),
            "text_hash": self.text_hash_at_attach,
            "text_parameters": self.text_parameters,
            "identity": floors["identity"],
            "generalization": floors["generalization"],
            "branch_loaded": self.branch_loaded,
            "branch_path": str(self.branch_path),
            "branch_parameters": self.branch.parameter_count(),
            "branch_state_hash": self.branch.state_hash(),
            "branch_all_state_hash": self.branch.all_state_hash(),
            "branch_law9": self.branch.validate_origins(),
            "skills": self.skills,
            "observation_size": self.branch.observation_size,
            "action_size": self.branch.action_size,
        }

    # ------------------------------------------------------------- provenance
    def skill(self, name: str = "marcher") -> dict | None:
        for row in reversed(self.skills):
            if str(row.get("name", "")).lower() == name.lower() and row.get("status", "acquis") not in {"refuse", "echec"}:
                return row
        return None

    def provenance(self, name: str = "marcher") -> dict:
        row = self.skill(name)
        if row is None:
            return {
                "ok": False,
                "skill": name,
                "answer": f"Je n'ai aucune compétence « {name} » enregistrée : je ne peux pas inventer sa provenance.",
            }
        evaluation = row.get("evaluation", {})
        episodes = row.get("episodes")
        sessions = row.get("sessions")
        first = row.get("first_seed")
        last = row.get("last_seed")
        threshold = row.get("threshold_m")
        status = row.get("status", "acquis")
        terrain_raw = str(row.get("terrain", "flat"))
        if terrain_raw == "flat":
            terrain_label = "sol plat"
        elif terrain_raw.startswith("slope"):
            terrain_label = "sol penché 8,021°"
        else:
            terrain_label = terrain_raw
        answer = (
            f"Je sais {name} parce que je l'ai appris en simulation, sessions {sessions} "
            f"({episodes} épisodes, graines {first}–{last}), sur {terrain_label}. "
            f"La compétence porte l'étiquette loi 9 « {row.get('label')} » et vit dans la branche "
            f"motrice née en S41, pas dans le modèle de langue. "
            f"Mesure : {evaluation.get('mean_distance')} m de distance moyenne, "
            f"{evaluation.get('falls')} chute(s) sur {evaluation.get('total')} épisodes, "
            f"seuil {threshold} m."
        )
        if status == "partielle":
            answer += (
                " Statut honnête : adaptation PARTIELLE — elle repasse le seuil sur les graines "
                "de surveillance mais pas sur les graines de mesure fraîches (2/4)."
            )
        return {
            "ok": True,
            "skill": name,
            "answer": answer,
            "status": status,
            "label": row.get("label"),
            "code": row.get("code"),
            "sessions": sessions,
            "episodes": episodes,
            "first_seed": first,
            "last_seed": last,
            "evaluation": evaluation,
            "policy_hash": row.get("policy_hash"),
            "source": "registre des compétences motrices (apprises en simulation)",
        }

    _PROVENANCE = re.compile(
        r"(d ?ou (?:vient|viens)|comment (?:as[- ]?tu|tu as) appris|"
        r"provenance|depuis quand|qui t ?a appris|ou as[- ]?tu appris|"
        r"explique.*competence)",
        re.IGNORECASE,
    )

    @staticmethod
    def _normalize(text: str) -> str:
        return (
            unicodedata.normalize("NFD", str(text))
            .encode("ascii", "ignore")
            .decode("ascii")
            .lower()
        )

    def match(self, message: str) -> dict | None:
        """Only motor-skill provenance questions are answered from the registry."""
        text = self._normalize(message)
        if not self._PROVENANCE.search(text):
            return None
        skill = None
        # Longest name first: "marcher en pente" must win over "marcher".
        names = sorted({row.get("name", "") for row in self.skills} | {"marcher"}, key=len, reverse=True)
        for name in names:
            if name and self._normalize(name) in text:
                skill = name
                break
        if skill is None:
            return None
        return self.provenance(skill)
