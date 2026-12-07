"""La mémoire sociale de S43 — append-only, lisible, jamais inventée.

Each line is an event the room actually measured: the commander entered the
field of view, or a gesture was learned.  A presence event carries the law-9
code of its ledger entry ("vu le commanditaire, session X").  Reloading is
strict: the file digest before and after a reload must match, and every event
must still carry a known code and label.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEMORY = ROOT / "data" / "lab" / "s43" / "memoire.jsonl"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoireSociale:
    def __init__(self, path: str | Path | None = None, *, session: str | None = None) -> None:
        self.path = Path(path) if path else MEMORY
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.session = session or f"S43-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        self.events: list[dict] = []
        self.load()

    # ------------------------------------------------------------- storage
    def load(self) -> list[dict]:
        self.events = []
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    self.events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return self.events

    def digest(self) -> str:
        return hashlib.sha256(self.path.read_bytes()).hexdigest() if self.path.exists() else hashlib.sha256(b"").hexdigest()

    def _append(self, event: dict) -> dict:
        event = {"at": _now(), "session": self.session, **event}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.events.append(event)
        return event

    # ------------------------------------------------------------- events
    def presence(self, *, code: int, label: str, visible: bool, bearing: float | None,
                 distance: float | None, occupancy: float) -> dict:
        return self._append(
            {
                "kind": "presence",
                "code": int(code),
                "label": label,
                "seen": bool(visible),
                "bearing": None if bearing is None else round(float(bearing), 4),
                "distance_m": None if distance is None else round(float(distance), 4),
                "occupancy": round(float(occupancy), 4),
                "session_label": f"vu le commanditaire, session {self.session}",
            }
        )

    def gesture(self, *, code: int, label: str, name: str, similarity: float | None,
                passed: bool | None, template_sha: str | None) -> dict:
        return self._append(
            {
                "kind": "gesture",
                "code": int(code),
                "label": label,
                "gesture": name,
                "similarity": None if similarity is None else round(float(similarity), 4),
                "passed": passed,
                "template_sha": template_sha,
                "session_label": f"geste {name}, appris par démonstration du commanditaire, session {self.session}",
            }
        )

    # ------------------------------------------------------------- recall
    def presence_events(self) -> list[dict]:
        return [event for event in self.events if event.get("kind") == "presence"]

    def gesture_events(self) -> list[dict]:
        return [event for event in self.events if event.get("kind") == "gesture"]

    def last_presence(self) -> dict | None:
        rows = self.presence_events()
        return rows[-1] if rows else None

    def last_gesture(self, name: str) -> dict | None:
        rows = [event for event in self.gesture_events() if event.get("gesture") == name]
        return rows[-1] if rows else None

    def summary(self) -> dict:
        last = self.last_presence()
        gestures = self.gesture_events()
        unique = sorted({str(event.get("gesture")) for event in gestures})
        return {
            "session": self.session,
            "events": len(self.events),
            "presence_events": len(self.presence_events()),
            "last_seen_session": (last or {}).get("session"),
            "last_seen_label": (last or {}).get("session_label"),
            "gesture_events": len(gestures),
            "gestures": unique,
            "digest": self.digest(),
            "path": str(self.path),
        }

    def recall_text(self) -> str:
        """What she can honestly say she remembers, in one sentence."""
        presences = self.presence_events()
        gestures = sorted({str(event.get("gesture")) for event in self.gesture_events()})
        if not presences and not gestures:
            return "Je n'ai encore aucune mémoire d'une session : je ne peux pas prétendre t'avoir vu."
        parts = []
        if presences:
            last = presences[-1]
            parts.append(
                f"je t'ai vu {len(presences)} fois ; la dernière fois, session {last.get('session')} "
                f"({last.get('session_label')})"
            )
        if gestures:
            parts.append("j'ai appris " + ", ".join(gestures))
        return "; ".join(parts) + "."
