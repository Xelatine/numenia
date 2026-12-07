"""La pensée de S43 — trois pas visibles avant la parole, jamais après.

The loop is deliberately small and inspectable:

1. reformuler  — normalise the heard sentence and name its intent;
2. rappeler   — read what the room and the social memory actually hold;
3. choisir    — pick a route: perception, memory, gesture registry, or the
   frozen S40 language body.

The response is produced AFTER these steps; the route can change the answer.
``answer(..., thought=False)`` is the control used by T43-R3: it sends the same
question straight to the language body and publishes both answers.  The thought
loop owns no weights and never edits the brain; its journal is the proof.
"""

from __future__ import annotations

import re
import time
import unicodedata
from datetime import datetime, timezone
from typing import Any

PRESENCE = re.compile(
    r"(tu me vois|me vois[- ]?tu|tu me regardes|je suis la|qui est la|tu me reconnais|"
    r"ou suis[- ]?je|tu me suis|il y a quelqu ?un)"
)
MEMORY = re.compile(
    r"(tu te souviens|souviens[- ]?toi|tu m ?as (deja )?vu|memoire|tu te rappelles|"
    r"qui etait la|tu m ?as deja vu)"
)
GESTURE = re.compile(
    r"(geste|saluer|salue|lever le bras|leve le bras|imiter|imite|apprends|apprendre|"
    r"accroupir|pousser|demonstration|montre moi)"
)
GREETING = re.compile(r"(bonjour|salut|bonsoir|coucou|hello)")
IDENTITY = re.compile(r"(qui es[- ]?tu|ton nom|tu es qui|comment tu t ?appelles|presente[- ]?toi)")


def normalize(text: str) -> str:
    return (
        unicodedata.normalize("NFD", str(text).lower())
        .encode("ascii", "ignore")
        .decode("ascii")
    )


class Pensee:
    def __init__(self, engine, memoire, gestes, *, floors_provider=None) -> None:
        self.engine = engine
        self.memoire = memoire
        self.gestes = gestes
        self.floors_provider = floors_provider
        self.journal: list[dict] = []

    # ------------------------------------------------------------- steps
    def analyze(self, question: str) -> dict:
        text = normalize(question)
        if PRESENCE.search(text):
            intent = "presence"
        elif MEMORY.search(text):
            intent = "memoire"
        elif GESTURE.search(text):
            intent = "geste"
        elif GREETING.search(text):
            intent = "salutation"
        elif IDENTITY.search(text):
            intent = "identite"
        else:
            intent = "question"
        return {
            "question": " ".join(str(question).split()),
            "normalized": text,
            "intent": intent,
            "keywords": [word for word in text.split() if len(word) > 3][:8],
        }

    def _recall(self, context: dict) -> dict:
        summary = self.memoire.summary()
        learned = []
        for name, row in self.gestes.gestures.items():
            learned.append(
                {
                    "gesture": name,
                    "label": row.get("label"),
                    "code": row.get("code"),
                    "similarity": row.get("similarity"),
                    "passed": row.get("passed"),
                }
            )
        return {
            "presence_events": summary["presence_events"],
            "last_seen_session": summary["last_seen_session"],
            "last_seen_label": summary["last_seen_label"],
            "gesture_events": summary["gesture_events"],
            "gestures": learned,
            "avatar": {
                "visible": bool(context.get("avatar_visible")),
                "moving": bool(context.get("avatar_moving")),
                "distance_m": context.get("avatar_distance"),
                "presence_class": context.get("presence_class"),
            },
            "memory_digest": summary["digest"][:16],
        }

    def think(self, question: str, context: dict) -> dict:
        steps: list[dict] = []
        started = time.perf_counter()

        t0 = time.perf_counter()
        analysis = self.analyze(question)
        steps.append(
            {
                "index": 1,
                "name": "reformuler",
                "detail": f"question reçue ; intention « {analysis['intent']} »",
                "output": analysis,
                "ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }
        )

        t0 = time.perf_counter()
        recall = self._recall(context)
        steps.append(
            {
                "index": 2,
                "name": "rappeler",
                "detail": (
                    f"mémoire : {recall['presence_events']} présence(s), "
                    f"{len(recall['gestures'])} geste(s) appris ; "
                    f"caméra : {'voit' if recall['avatar']['visible'] else 'ne voit pas'}"
                ),
                "output": recall,
                "ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }
        )

        t0 = time.perf_counter()
        route, reason = self._choose(analysis, recall, context)
        steps.append(
            {
                "index": 3,
                "name": "choisir",
                "detail": reason,
                "output": {"route": route},
                "ms": round((time.perf_counter() - t0) * 1000.0, 3),
            }
        )
        return {
            "steps": steps,
            "route": route,
            "analysis": analysis,
            "recall": recall,
            "thought_ms": round(sum(step["ms"] for step in steps), 3),
            "total_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }

    def _choose(self, analysis: dict, recall: dict, context: dict) -> tuple[str, str]:
        intent = analysis["intent"]
        visible = recall["avatar"]["visible"]
        if intent == "presence":
            if visible:
                return "perception", "la caméra le voit : la réponse sera mesurée, pas générée"
            return "perception_absente", "la caméra ne le voit pas : je le dis au lieu de l'inventer"
        if intent == "memoire":
            if recall["presence_events"] or recall["gestures"]:
                return "memoire", "la mémoire sociale contient une trace : je la lis"
            return "memoire_vide", "aucune trace en mémoire : je ne peux pas prétendre me souvenir"
        if intent == "geste":
            if recall["gestures"]:
                return "gestes", "le registre loi 9 contient des gestes appris : je les nomme"
            return "gestes_vides", "aucun geste appris : je le dis"
        if intent == "salutation" and visible:
            return "salutation", "il est là et me salue : je réponds en le regardant"
        return "langue", "aucune mesure de la salle ne répond mieux que le corps S40 : je le laisse parler"

    # ------------------------------------------------------------- answers
    def _presence(self, context: dict) -> str:
        distance = context.get("avatar_distance")
        bearing = context.get("avatar_bearing")
        moving = context.get("avatar_moving")
        side = ""
        if bearing is not None:
            if bearing < -0.12:
                side = " à ma gauche"
            elif bearing > 0.12:
                side = " à ma droite"
            else:
                side = " droit devant moi"
        motion = "tu bouges" if moving else "tu es immobile"
        measured = f"Tu es{side}, à {distance:.2f} m de ma caméra, et {motion}." if distance is not None else f"Je te vois{side}, et {motion}."
        return f"Oui, je te vois. {measured}"

    def _salutation(self, context: dict) -> str:
        return "Bonjour. " + self._presence(context)

    def _memoire(self) -> str:
        return "Oui. " + self.memoire.recall_text()

    def _gestes(self) -> str:
        rows = []
        for name, row in self.gestes.gestures.items():
            similarity = row.get("similarity")
            verdict = "réussi" if row.get("passed") else ("échec" if similarity is not None else "appris")
            shown = f"similarité {similarity:.3f}" if isinstance(similarity, (int, float)) else "pas encore imité"
            rows.append(f"{row.get('label')} (loi 9 code {row.get('code')}, {shown}, {verdict})")
        return "J'ai appris : " + " ; ".join(rows) + "."

    def answer(self, question: str, context: dict, *, thought: bool = True) -> dict:
        started = time.perf_counter()
        thought_record = (
            self.think(question, context)
            if thought
            else {
                "steps": [],
                "route": "langue",
                "analysis": self.analyze(question),
                "recall": self._recall(context),
                "thought_ms": 0.0,
                "total_ms": 0.0,
                "bypassed": True,
            }
        )
        route = thought_record["route"]
        source = "corps S40 (poids gelés)"
        answer_ms = 0.0
        if route in {"perception", "salutation"}:
            t0 = time.perf_counter()
            answer = self._presence(context) if route == "perception" else self._salutation(context)
            answer_ms = (time.perf_counter() - t0) * 1000.0
            source = "caméra de tête + proprioception de la salle (mesuré)"
        elif route == "perception_absente":
            answer = "Non. Je ne te vois pas dans mon champ. Je ne vais pas prétendre le contraire."
            source = "caméra de tête (mesuré)"
        elif route == "memoire":
            t0 = time.perf_counter()
            answer = self._memoire()
            answer_ms = (time.perf_counter() - t0) * 1000.0
            source = f"mémoire sociale S43 ({self.memoire.path.name})"
        elif route == "memoire_vide":
            answer = "Non, je n'ai aucune trace d'une rencontre précédente. Je ne peux pas inventer un souvenir."
            source = "mémoire sociale S43 (fichier vide)"
        elif route == "gestes":
            answer = self._gestes()
            source = "registre des gestes S43 (loi 9)"
        elif route == "gestes_vides":
            answer = "Je n'ai encore appris aucun geste : je ne peux pas prétendre les imiter."
            source = "registre des gestes S43 (vide)"
        else:
            t0 = time.perf_counter()
            result = self.engine.chat(question)
            answer_ms = (time.perf_counter() - t0) * 1000.0
            answer = result["answer"]
            source = result.get("origin") or source
        record = {
            "question": " ".join(str(question).split()),
            "answer": answer,
            "route": route,
            "source": source,
            "thought": thought_record,
            "answer_ms": round(answer_ms, 3),
            "total_ms": round((time.perf_counter() - started) * 1000.0, 3),
            "at": datetime.now(timezone.utc).isoformat(),
        }
        self.journal.append(record)
        if len(self.journal) > 60:
            self.journal = self.journal[-60:]
        return record

    def last(self) -> dict | None:
        return self.journal[-1] if self.journal else None
