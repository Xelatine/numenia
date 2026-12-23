#!/usr/bin/env python3
"""S62 — jeux scelles : jeu etendu 3x (24 questions) scelle AVANT toute mesure.

Le jeu standard S60 (8 questions) est repris tel quel ; 16 questions nouvelles
le completent (3 x 8 = 24).  Le sceau (sha256) est pose a la creation, avant
la premiere mesure ; toute modification ulterieure est refusee.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import s62_common as C  # noqa: E402

JEU_DIR = C.LAB / "jeux"
JEU_TEXTE_ETENDU = JEU_DIR / "texte_etendu.json"
SCEL_TEXTE_ETENDU = JEU_DIR / "scellement.json"

NOUVELLES = [
    {"id": "E01", "domaine": "maths", "question": "Combien font 8 fois 9 ?", "reponses_attendues": ["72"], "regex": r"(?<!\d)72(?!\d)"},
    {"id": "E02", "domaine": "maths", "question": "Combien font 45 moins 13 ?", "reponses_attendues": ["32"], "regex": r"(?<!\d)32(?!\d)"},
    {"id": "E03", "domaine": "geographie", "question": "Quelle est la capitale de la France ?", "reponses_attendues": ["Paris"], "regex": r"\bparis\b"},
    {"id": "E04", "domaine": "geographie", "question": "Quelle est la capitale du Japon ?", "reponses_attendues": ["Tokyo"], "regex": r"\btokyo\b"},
    {"id": "E05", "domaine": "francais", "question": "Quel est le pluriel du nom « journal » ?", "reponses_attendues": ["journaux"], "regex": r"\bjournaux\b"},
    {"id": "E06", "domaine": "francais", "question": "Quel est le pluriel du nom « animal » ?", "reponses_attendues": ["animaux"], "regex": r"\banimaux\b"},
    {"id": "E07", "domaine": "francais", "question": "Quel est l'infinitif du verbe « nous choisissons » ?", "reponses_attendues": ["choisir"], "regex": r"\bchoisir\b"},
    {"id": "E08", "domaine": "francais", "question": "Quel est le participe passé du verbe « faire » ?", "reponses_attendues": ["fait"], "regex": r"\bfait\b"},
    {"id": "E09", "domaine": "histoire", "question": "En quelle année la Première Guerre mondiale a-t-elle commencé ?", "reponses_attendues": ["1914"], "regex": r"(?<!\d)1914(?!\d)"},
    {"id": "E10", "domaine": "geographie", "question": "Quel est le plus grand océan du monde ?", "reponses_attendues": ["Pacifique"], "regex": r"\bpacifique\b"},
    {"id": "E11", "domaine": "sciences", "question": "Combien de jours compte une semaine ?", "reponses_attendues": ["7"], "regex": r"(?<!\d)7(?!\d)|\bsept\b"},
    {"id": "E12", "domaine": "sciences", "question": "Quel gaz les humains respirent-ils pour vivre ?", "reponses_attendues": ["oxygène", "O2"], "regex": r"\boxygene\b|\bo2\b|\bo 2\b"},
    {"id": "E13", "domaine": "sciences", "question": "Quelle planète est la plus proche du Soleil ?", "reponses_attendues": ["Mercure"], "regex": r"\bmercure\b"},
    {"id": "E14", "domaine": "maths", "question": "Combien font 12 plus 30 ?", "reponses_attendues": ["42"], "regex": r"(?<!\d)42(?!\d)"},
    {"id": "E15", "domaine": "francais", "question": "Quel est le contraire du mot « grand » ?", "reponses_attendues": ["petit"], "regex": r"\bpetit\b"},
    {"id": "E16", "domaine": "francais", "question": "Traduis en anglais : merci beaucoup.", "reponses_attendues": ["thank you very much"], "regex": r"\bthank you\b"},
]


def construire_jeu_texte_etendu(lab=None) -> tuple[dict, dict]:
    lab = Path(lab) if lab else C.LAB
    jeu_path = lab / "jeux" / "texte_etendu.json"
    scel_path = lab / "jeux" / "scellement.json"
    if not jeu_path.exists() or not scel_path.exists():
        std = C.load_json(C.S60 / "texte.json", {}) or {}
        questions = []
        for q in std.get("questions") or []:
            crit = (q.get("criteres") or [{}])[0]
            questions.append(
                {
                    "id": q["id"],
                    "domaine": q.get("domaine"),
                    "question": q["question"],
                    "reponses_attendues": q.get("reponses_attendues"),
                    "criteres": [{"id": "c1", "description": crit.get("description"), "regex": crit.get("regex")}],
                    "source": "S60 standard (8 questions scellees reprises telles quelles)",
                }
            )
        for q in NOUVELLES:
            questions.append(
                {
                    "id": q["id"],
                    "domaine": q["domaine"],
                    "question": q["question"],
                    "reponses_attendues": q["reponses_attendues"],
                    "criteres": [{"id": "c1", "description": "reponse attendue : " + ", ".join(q["reponses_attendues"]), "regex": q["regex"]}],
                    "source": "S62 nouvelle question (jeu etendu 3x)",
                }
            )
        payload = {
            "schema": "numenia.s62.jeu.texte_etendu/1",
            "session": C.SESSION,
            "objet": "jeu etendu 3x (24 questions = 8 standard S60 + 16 nouvelles) scelle AVANT toute mesure ; un verdict d'egalite sur petit jeu est invalide",
            "consigne": "reponse libre courte, notation binaire par critere regex apres normalisation (minuscules, accents retires)",
            "prompt_template": std.get("prompt_template"),
            "max_tokens": int(std.get("max_tokens") or 128),
            "mode": "chat",
            "temperature": 0.0,
            "n_questions": len(questions),
            "facteur_jeu_standard": 3,
            "questions": questions,
            "scelle_avant_mesure": True,
            "cree_le": C.now_iso(),
            "etiquete": True,
            "loi9": {"code": 20, "session": C.SESSION, "label": "jeu etendu 3x S62 scelle avant mesure (24 questions)", "origine": "S62"},
        }
        C.write_json(jeu_path, payload)
        C.write_json(
            scel_path,
            {
                "schema": "numenia.s62.scellement.jeu_etendu/1",
                "session": C.SESSION,
                "nom": "texte_etendu",
                "scelle_le": C.now_iso(),
                "fichier": C.rel(jeu_path),
                "sha256": C.sha256_file(jeu_path),
                "n_questions": len(questions),
                "scelle_avant_mesure": True,
                "note": "le sceau est pose a la creation, avant la premiere mesure d'egalite S62",
            },
        )
    scel = C.load_json(scel_path, {}) or {}
    if C.sha256_file(jeu_path) != scel.get("sha256"):
        raise RuntimeError("jeu etendu 3x modifie depuis le sceau : refus de mesurer")
    jeu = C.load_json(jeu_path, {}) or {}
    if len(jeu.get("questions") or []) != 24:
        raise RuntimeError("jeu etendu 3x incomplet : 24 questions attendues")
    return jeu, scel


if __name__ == "__main__":
    jeu, scel = construire_jeu_texte_etendu()
    print({"jeu": C.rel(JEU_TEXTE_ETENDU), "sha256": scel.get("sha256"), "n_questions": len(jeu["questions"])})
