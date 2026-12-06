"""S38 — assemblage B4 et fusion sandbox.

Le noyau ``Brain`` n'est pas modifié par ce module : il reçoit des greffes par
``install_b4``.  Le cortex est un organe dense (BPE, résiduel, attention) ; la
mémoire locale B3 est une liste de connexions **étiquetées**, jamais des poids
anonymes.  Une conversation travaille sur une copie ; l'original ne reçoit que
le delta, après un verdict explicite et un prétest automatique.

La règle centrale de la fusion : *le delta seulement, l'étiquette toujours,
la porte d'identité jamais.*
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

import torch

from mycelia.b4 import B4Registry, GraftSpec, OrganOrigin
from mycelia.brain import Brain
from mycelia.cortex import AssembledCortex
from mycelia.identity import Identity
from mycelia.subword import SubwordTokenizer

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "data" / "lab" / "s38"
S27 = ROOT / "data" / "lab" / "s27" / "oracle_v2.json"
JOURNAL = ROOT / "data" / "lab" / "journal-fusions.json"
DEFECTS = LAB / "defauts-instrument.json"
BIRTH = LAB / "memoire-naissance.json"
FUSED = LAB / "memoire-fusionnee.json"
FLOOR = 1418
MAX_LOCAL_EDGES = 64

STOPWORDS = {
    "le", "la", "les", "l", "un", "une", "des", "de", "du", "d", "a", "à",
    "au", "aux", "et", "ou", "où", "est", "sont", "que", "qui", "quoi",
    "quel", "quelle", "quels", "quelles", "mon", "ma", "mes", "ton", "ta",
    "tes", "son", "sa", "ses", "je", "tu", "il", "elle", "on", "nous",
    "vous", "ils", "elles", "me", "m", "te", "t", "se", "s", "ce", "cet",
    "cette", "ces", "pour", "avec", "dans", "sur", "sous", "chez", "par",
    "en", "y", "ne", "pas", "plus", "comment", "combien", "quand", "pourquoi",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text).lower())
    without = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", without).strip()


def tokens(text: str) -> set[str]:
    return {token for token in normalize(text).split() if token and token not in STOPWORDS}


def stable_hash(blob) -> str:
    if isinstance(blob, str):
        raw = blob.encode("utf-8")
    else:
        raw = json.dumps(blob, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _atomic_json(path: Path, blob) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


@dataclass
class LabeledEdge:
    """Une connexion de mémoire, avec son origine et sa date.

    Une étiquette n'est pas décorative : c'est la condition de la loi 9.  Un
    delta sans étiquette est refusé avant tout transfert.
    """

    id: str
    subject: str
    relation: str
    value: str
    question: str
    label: str
    origin: str
    created_at: str
    kind: str = "conversation"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, blob: dict) -> "LabeledEdge":
        return cls(
            id=str(blob["id"]),
            subject=str(blob.get("subject", "")),
            relation=str(blob.get("relation", "")),
            value=str(blob.get("value", "")),
            question=str(blob.get("question", "")),
            label=str(blob.get("label", "")),
            origin=str(blob.get("origin", "")),
            created_at=str(blob.get("created_at", "")),
            kind=str(blob.get("kind", "conversation")),
        )

    def label_is_valid(self) -> bool:
        if self.kind == "birth":
            return self.label == "PLANTÉ"
        if self.kind == "base":
            return bool(self.label) and bool(self.origin)
        return bool(
            re.match(
                r"^appris en conversation du \d{4}-\d{2}-\d{2}, avec le commanditaire, sujet : .+$",
                self.label,
            )
        )


@dataclass
class MemoryHit:
    edge: LabeledEdge
    score: float

    @property
    def answer(self) -> str:
        return self.edge.value

    @property
    def origin(self) -> str:
        if self.edge.kind == "birth":
            return "PLANTÉ (souvenir de naissance)"
        return self.edge.origin or self.edge.label


class MemoryStore:
    """Base ou copie locale de connexions ; aucune écriture de poids."""

    def __init__(self, edges: Iterable[LabeledEdge] | None = None) -> None:
        self.edges: list[LabeledEdge] = list(edges or [])
        self._keys: set[tuple[str, str, str]] = {
            (normalize(edge.subject), normalize(edge.relation), normalize(edge.value))
            for edge in self.edges
        }

    def __len__(self) -> int:
        return len(self.edges)

    def copy(self) -> "MemoryStore":
        return MemoryStore([LabeledEdge.from_dict(edge.to_dict()) for edge in self.edges])

    def hash(self) -> str:
        return stable_hash([edge.to_dict() for edge in self.edges])

    def add(self, edge: LabeledEdge) -> bool:
        key = (normalize(edge.subject), normalize(edge.relation), normalize(edge.value))
        if key in self._keys:
            return False
        self.edges.append(edge)
        self._keys.add(key)
        return True

    def rebuild_keys(self) -> None:
        """Recalcule l'index après des ajouts directs (graines, naissances)."""
        self._keys = {
            (normalize(edge.subject), normalize(edge.relation), normalize(edge.value))
            for edge in self.edges
        }

    def query(
        self,
        text: str,
        *,
        minimum: float = 0.42,
        prefer: str | None = None,
        only_kinds: Sequence[str] | None = None,
        skip_kinds: Sequence[str] = (),
        trace: list[tuple[str, float]] | None = None,
        trace_stats: dict | None = None,
    ) -> MemoryHit | None:
        question = normalize(text)
        if not question:
            return None
        best: MemoryHit | None = None
        for edge in self.edges:
            if only_kinds is not None and edge.kind not in only_kinds:
                continue
            if edge.kind in skip_kinds:
                continue
            score = self._score(question, text, edge)
            if trace_stats is not None:
                trace_stats["n"] = int(trace_stats.get("n", 0)) + 1
            if trace is not None and score > 1e-9:
                # Observation S39 : les connexions réellement activées (score
                # non nul), dans l'ordre du scan.  Aucun effet sur la sélection.
                trace.append((edge.id, float(score)))
            if prefer == "base" and edge.kind != "base":
                continue
            if prefer == "local" and edge.kind == "base":
                continue
            if best is None or score > best.score + 1e-9:
                best = MemoryHit(edge, score)
            elif abs(score - best.score) <= 1e-9 and edge.created_at > best.edge.created_at:
                # Deux faits peuvent avoir exactement la même question ; le plus
                # récent gagne, sans effacer l'ancien.  C'est ce qui permet de
                # corriger un nom sans perdre la trace de l'ancien.
                best = MemoryHit(edge, score)
        if best is None or best.score < minimum:
            return None
        return best

    @staticmethod
    def _score(question: str, raw_question: str, edge: LabeledEdge) -> float:
        if normalize(edge.question) and normalize(edge.question) == question:
            return 1.0
        subject = normalize(edge.subject)
        relation = normalize(edge.relation)
        value = normalize(edge.value)
        score = 0.0
        q_tokens = tokens(raw_question)
        subject_tokens = tokens(edge.subject)
        relation_tokens = tokens(edge.relation)
        value_tokens = tokens(edge.value)
        if subject and subject in question:
            score += 0.30
        if subject in ("commanditaire", "moi") and q_tokens & {"je", "j", "mon", "ma", "moi", "me", "m"}:
            # « comment je m'appelle ? » ne contient pas le mot
            # « commanditaire » : la première personne est l'alias du sujet.
            score += 0.30
        if subject_tokens:
            overlap = subject_tokens & q_tokens
            score += 0.35 * len(overlap) / len(subject_tokens)
        relation_terms = {
            "nom": {"appelle", "nom", "nomme", "nommes"},
            "couleur preferee": {"couleur", "couleurs", "preferee", "prefere"},
            "ville": {"habite", "ville", "vis", "domicile"},
            "valeur": {"code", "valeur", "secret"},
            "fait": {"retiens", "souviens", "note", "fait"},
        }.get(relation, set(relation.split()))
        if relation_terms & q_tokens:
            score += 0.30
        if relation_tokens:
            score += 0.20 * len(relation_tokens & q_tokens) / len(relation_tokens)
        if value and value in question:
            score += 0.15
        if value_tokens:
            score += 0.15 * len(value_tokens & q_tokens) / len(value_tokens)
        # Une question qui nomme le sujet et l'attribut est une demande, pas
        # une simple ressemblance de mots : le seuil de 0,42 doit la laisser
        # passer sans ouvrir la porte à toutes les phrases.
        if subject and relation_terms & q_tokens:
            score += 0.20
        return min(1.0, score)

    def labels_valid(self) -> tuple[bool, list[str]]:
        bad = [edge.id for edge in self.edges if not edge.label_is_valid()]
        return not bad, bad

    def to_dict(self) -> dict:
        return {"schema": "numenia.s38.memoire/1", "edges": [edge.to_dict() for edge in self.edges]}

    @classmethod
    def from_dict(cls, blob: dict) -> "MemoryStore":
        return cls(LabeledEdge.from_dict(item) for item in blob.get("edges", []))

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        _atomic_json(path, self.to_dict())
        return path


# ---------------------------------------------------------------------------
# B3 — extraction de faits et écriture locale
# ---------------------------------------------------------------------------

PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\bje m'appelle\s+(.+)", re.I), "commanditaire", "nom"),
    (re.compile(r"\bmon nom (?:est|:)\s*(.+)", re.I), "commanditaire", "nom"),
    (re.compile(r"\bmon chat s'appelle\s+(.+)", re.I), "chat", "nom"),
    (re.compile(r"\bma couleur pr[ée]f[ée]r[ée]e est\s+(.+)", re.I), "commanditaire", "couleur préférée"),
    (re.compile(r"\bma couleur pr[ée]f[ée]r[ée]e\s*:\s*(.+)", re.I), "commanditaire", "couleur préférée"),
    (re.compile(r"\bj'habite (?:à|a)\s+(.+)", re.I), "commanditaire", "ville"),
    (re.compile(r"\bje vis (?:à|a)\s+(.+)", re.I), "commanditaire", "ville"),
    (re.compile(r"\bma ville est\s+(.+)", re.I), "commanditaire", "ville"),
    (re.compile(r"\b(?:retiens|souviens-toi) que\s+(.+)", re.I), "note", "fait"),
    (re.compile(r"\bapprends que\s+(.+)", re.I), "note", "fait"),
    (re.compile(r"\bmon code est\s+(.+)", re.I), "code", "valeur"),
    (re.compile(r"\bmon (\w+) est\s+(.+)", re.I), "", "attribut"),
]


def _clean_value(value: str) -> str:
    value = re.sub(r"\s+", " ", str(value)).strip()
    # « Alex et mon chat s'appelle… » ne doit pas devenir un seul fait : on
    # coupe devant le début d'un fait suivant, jamais devant un « et » qui
    # appartiendrait à la valeur elle-même.
    value = re.split(
        r"\s+(?:et|puis)\s+(?=(?:mon|ma|mes|je|j'|le code)\b)|[,;]\s*(?=(?:mon|ma|mes|je|j')\b)",
        value,
        maxsplit=1,
        flags=re.I,
    )[0]
    value = value.strip(" .,!;:«»\"'")
    return value[:120]


def parse_facts(text: str) -> list[tuple[str, str, str]]:
    """Extrait des faits explicites ; ne devine jamais une opinion."""
    # L'apostrophe typographique est une saisie française normale : sans
    # normalisation, « je m’appelle Alex » ne matchait aucun motif et la
    # réponse retombait sur une graine S27 (Léa).
    text = str(text).replace("’", "'").replace("‘", "'")
    # Une question n'est pas une déclaration.  Sans cette barrière,
    # « comment je m'appelle ? » matchait le motif « je m'appelle » et
    # apprenait la valeur « ? » : le prétest a refusé la fusion, mais
    # l'écriture locale était déjà fausse.
    if "?" in text:
        return []
    found: list[tuple[str, str, str]] = []
    for pattern, subject, relation in PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        if subject == "":
            subject = _clean_value(match.group(1)).lower()
            value = _clean_value(match.group(2))
            relation = "attribut"
        else:
            value = _clean_value(match.group(1))
        if not value:
            continue
        subject = subject or "note"
        candidate = (subject, relation, value)
        if candidate not in found:
            found.append(candidate)
    return found


def question_for(subject: str, relation: str) -> str:
    if relation == "nom":
        return f"comment s'appelle {subject} ?"
    if relation == "couleur préférée":
        return "quelle est ma couleur préférée ?"
    if relation == "ville":
        return "où est-ce que j'habite ?"
    if relation == "valeur":
        return f"quelle est la valeur de {subject} ?"
    if relation == "fait":
        return "que dois-tu retenir ?"
    return f"que sais-tu sur {subject} ?"


# ---------------------------------------------------------------------------
# Journal et défauts
# ---------------------------------------------------------------------------


class FusionJournal:
    """Journal JSON, une entrée par tentative ; budget par entrée, pas d'agrégat."""

    def __init__(self, path: str | Path = JOURNAL, defects_path: str | Path = DEFECTS) -> None:
        self.path = Path(path)
        self.defects_path = Path(defects_path)
        self.ensure()

    def ensure(self) -> None:
        if not self.path.exists():
            _atomic_json(
                self.path,
                {
                    "schema": "numenia.s38.journal-fusions/1",
                    "regle": "une entrée par tentative ; budget déclaré et mesuré par entrée ; aucun total agrégé",
                    "entries": [],
                },
            )
        if not self.defects_path.exists():
            _atomic_json(
                self.defects_path,
                {
                    "schema": "numenia.s38.defauts/1",
                    "regle": "tout refus automatique de fusion est noté ici, sans effacer l'original",
                    "defauts": [],
                },
            )

    def read(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def append(self, entry: dict) -> None:
        blob = self.read()
        blob.setdefault("entries", []).append(entry)
        _atomic_json(self.path, blob)

    def record_defect(self, entry: dict) -> None:
        blob = json.loads(self.defects_path.read_text(encoding="utf-8"))
        blob.setdefault("defauts", []).append(entry)
        _atomic_json(self.defects_path, blob)


# ---------------------------------------------------------------------------
# Sandbox d'une conversation
# ---------------------------------------------------------------------------


class FusionRefused(RuntimeError):
    """La fusion a été refusée ; l'original n'a pas bougé."""


class ConversationSandbox:
    """Copie en mémoire : le cortex et la mémoire de l'original sont clonés."""

    def __init__(self, engine: "AssembledNumenia", session_id: str, subject: str = "commanditaire") -> None:
        self.engine = engine
        self.session_id = str(session_id)
        self.subject = str(subject or "commanditaire")
        self.created_at = now_iso()
        self.cortex = copy.deepcopy(engine.cortex)
        self.cortex.eval()
        self.local = engine.base_store.copy()
        self.new_edges: list[LabeledEdge] = []
        self.base_hash_at_open = engine.base_store.hash()
        self._destroyed = False
        self._proposal: dict | None = None

    def _ensure_active(self) -> None:
        if self._destroyed:
            raise RuntimeError("copie sandbox détruite")

    def learn(self, text: str) -> dict:
        """Écritures locales B3, au plus 64 connexions, chacune étiquetée."""
        self._ensure_active()
        facts = parse_facts(text)
        written: list[dict] = []
        refused: list[dict] = []
        for subject, relation, value in facts:
            if len(self.new_edges) >= MAX_LOCAL_EDGES:
                refused.append({"sujet": subject, "raison": "limite 64 connexions"})
                continue
            label = (
                f"appris en conversation du {today()}, avec le commanditaire, "
                f"sujet : {subject}"
            )
            edge = LabeledEdge(
                id=f"conv:{self.session_id}:{len(self.new_edges) + 1}",
                subject=subject,
                relation=relation,
                value=value,
                question=question_for(subject, relation),
                label=label,
                origin=f"conversation du {today()} (session {self.session_id})",
                created_at=now_iso(),
                kind="conversation",
            )
            if self.local.add(edge):
                self.new_edges.append(edge)
                written.append(edge.to_dict())
            else:
                refused.append({"sujet": subject, "raison": "déjà présent"})
        return {
            "appris": len(written),
            "connexions": written,
            "refusees": refused,
            "total_delta": len(self.new_edges),
            "limite": MAX_LOCAL_EDGES,
        }

    def _notify(self, method: str, *args, **kwargs):
        """Observation fail-open : une sonde qui casse est détachée, la réponse continue."""
        observer = getattr(self.engine, "observer", None)
        if observer is None:
            return None
        try:
            return getattr(observer, method)(*args, **kwargs)
        except Exception:
            self.engine.observer = None
            return None

    def ask(self, text: str) -> dict:
        """Réponse avec son origine ; une réponse = un snapshot si la sonde est là."""
        self._ensure_active()
        clean = " ".join(str(text).split())
        self._notify("begin", clean, self.session_id, self)
        try:
            result = self._ask_core(clean)
        except BaseException:
            self._notify("abort")
            raise
        self._notify("finish", result)
        return result

    def _ask_core(self, text: str) -> dict:
        self._ensure_active()
        started = time.perf_counter()
        clean = " ".join(str(text).split())
        observer = getattr(self.engine, "observer", None)
        if not clean:
            self._notify("stage", "sortie", "question vide")
            return {
                "answer": "question vide",
                "origin": "refus",
                "memory": False,
                "latency_ms": (time.perf_counter() - started) * 1000.0,
            }
        if re.search(r"\bqui es tu\b|\bton nom\b|\bcomment tu t appelles\b", normalize(clean)):
            self._notify("identity", (time.perf_counter() - started) * 1000.0)
            self._notify("stage", "sortie", "réponse identité")
            return {
                "answer": self.engine.native_identity(),
                "origin": "identité (self.json, aucun system prompt)",
                "memory": False,
                "latency_ms": (time.perf_counter() - started) * 1000.0,
            }
        # Une connexion apprise dans cette conversation passe avant une graine
        # de base qui aurait exactement la même question.  Sans cette priorité,
        # « comment je m'appelle ? » répondait « Léa » (S27) au lieu du fait
        # local : le delta était écrit mais jamais lu.
        trace: list[tuple[str, float]] | None = [] if observer is not None else None
        trace_stats: dict | None = {} if observer is not None else None
        query_started = time.perf_counter()
        hit = self.local.query(
            clean, minimum=0.42, only_kinds=("conversation",), trace=trace, trace_stats=trace_stats
        )
        self._notify(
            "memory_scan",
            trace,
            hit,
            "conversation",
            (time.perf_counter() - query_started) * 1000.0,
            scanned=int((trace_stats or {}).get("n", 0)),
        )
        if hit is None:
            trace_base: list[tuple[str, float]] | None = [] if observer is not None else None
            stats_base: dict | None = {} if observer is not None else None
            query_started = time.perf_counter()
            hit = self.local.query(
                clean,
                minimum=0.42,
                skip_kinds=("conversation",),
                trace=trace_base,
                trace_stats=stats_base,
            )
            self._notify(
                "memory_scan",
                trace_base,
                hit,
                "base",
                (time.perf_counter() - query_started) * 1000.0,
                scanned=int((stats_base or {}).get("n", 0)),
            )
        if hit is not None:
            self._notify("memory_winner", hit)
            self._notify("stage", "sortie", "réponse mémoire", detail=hit.edge.id)
            return {
                "answer": hit.answer,
                "origin": hit.origin,
                "edge_id": hit.edge.id,
                "memory": True,
                "score": round(hit.score, 4),
                "latency_ms": (time.perf_counter() - started) * 1000.0,
            }
        # Le cortex est un organe, jamais une autorité : sa réponse dit qu'elle
        # vient de lui, et elle peut être fausse.  Aucun prompt système.
        generated = self._cortex_answer(clean)
        origin = "cortex assemblé (BPE, résiduel, attention)"
        if not generated:
            generated = "je ne sais pas encore"
            origin = "aucune (cortex muet)"
        return {
            "answer": generated,
            "origin": origin,
            "memory": False,
            "latency_ms": (time.perf_counter() - started) * 1000.0,
        }

    def _cortex_answer(self, text: str) -> str:
        prompt = f"Question : {text}\nRéponse : "
        observer = getattr(self.engine, "observer", None)
        encode_started = time.perf_counter()
        ids = self.engine.tokenizer.encode(prompt)
        encode_ms = (time.perf_counter() - encode_started) * 1000.0
        if not ids:
            return ""
        self._notify("tokenise", len(ids), encode_ms)
        with torch.no_grad():
            output = self.cortex.generate(
                ids,
                max_new_tokens=32,
                temperature=0.35,
                top_p=0.9,
                seed=42,
                observer=observer,
            )
        generated = output[len(ids) :]
        self._notify("stage", "sortie", "réponse cortex", detail={"tokens": len(generated)})
        decoded = self.engine.tokenizer.decode(generated).strip()
        decoded = decoded.split("\n", 1)[0].strip()
        return decoded[:240]

    def preflight(self, *, candidate: MemoryStore | None = None) -> dict:
        """Plancher 1 418 + rappel des faits + étiquettes + porte intacte."""
        self._ensure_active()
        started = time.perf_counter()
        floor = self.engine.floor()
        labels_ok, bad_labels = self.local.labels_valid()
        delta_labels_ok = all(edge.label_is_valid() for edge in self.new_edges)
        store = candidate if candidate is not None else self.local
        recall: list[dict] = []
        for edge in self.new_edges:
            # Le delta local doit être cherché dans les connexions de
            # conversation d'abord : une graine S27 peut avoir exactement la
            # même question (« quelle est ma couleur préférée ? ») et gagnerait
            # le match exact sans cette priorité.
            hit = store.query(edge.question, minimum=0.0, only_kinds=("conversation",))
            if hit is None:
                hit = store.query(edge.question, minimum=0.0, skip_kinds=("conversation",))
            recall.append(
                {
                    "id": edge.id,
                    "attendu": edge.value,
                    "obtenu": None if hit is None else hit.answer,
                    "meme_connexion": hit is not None and hit.edge.id == edge.id,
                    "etiquette": None if hit is None else hit.edge.label,
                    "ok": hit is not None
                    and hit.edge.id == edge.id
                    and hit.answer == edge.value
                    and hit.edge.label == edge.label,
                }
            )
        identity_ok = self.engine.identity_hash() == self.engine.identity_hash_at_start
        base_ok = self.engine.base_store.hash() == self.base_hash_at_open
        budget_ok = len(self.new_edges) <= MAX_LOCAL_EDGES
        tests = {
            "plancher_1418": floor,
            "delta_non_vide": len(self.new_edges) > 0,
            "etiquettes": {
                "ok": labels_ok and delta_labels_ok,
                "invalides": bad_labels,
                "delta_invalides": [
                    edge.id for edge in self.new_edges if not edge.label_is_valid()
                ],
            },
            "rappel": {
                "n": len(recall),
                "justes": sum(1 for item in recall if item["ok"]),
                "detail": recall,
            },
            "identite_intacte": identity_ok,
            "base_intacte_avant_transfert": base_ok,
            "delta_dans_la_limite": budget_ok,
            "duree_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }
        tests["tenu"] = bool(
            floor.get("tenu")
            and tests["delta_non_vide"]
            and tests["etiquettes"]["ok"]
            and tests["rappel"]["justes"] == len(self.new_edges)
            and identity_ok
            and base_ok
            and budget_ok
        )
        return tests

    def propose(self) -> dict:
        """Propose la fusion ; ne transfère rien et attend un verdict explicite."""
        self._ensure_active()
        self._proposal = self.preflight()
        return {
            "session_id": self.session_id,
            "delta": len(self.new_edges),
            "connexions": [edge.to_dict() for edge in self.new_edges],
            "tests": self._proposal,
            "verdict_requis": "oui/non explicite du commanditaire",
            "fusion_effectuee": False,
        }

    def commit(self, verdict: str, *, note: str = "") -> dict:
        """Verdict explicite : « oui » transfère le delta, « non » refuse."""
        self._ensure_active()
        if verdict not in ("oui", "non"):
            raise ValueError("verdict explicite requis : 'oui' ou 'non'")
        started = time.perf_counter()
        before_hash = self.engine.base_store.hash()
        entry: dict = {
            "id": f"fusion:{self.session_id}",
            "date": now_iso(),
            "session_id": self.session_id,
            "verdict_commanditaire": verdict,
            "note": note,
            "delta_propose": len(self.new_edges),
            "budget": {
                "declare_ms": 2000,
                "mesure_ms": None,
                "regle": "budget par entrée ; aucun agrégat",
            },
        }
        if verdict == "non":
            entry.update(
                {
                    "statut": "refusee_par_commanditaire",
                    "nb_connexions_transferees": 0,
                    "original_intact": self.engine.base_store.hash() == before_hash,
                    "sandbox_detruit": True,
                    "tests": self.preflight(),
                }
            )
            entry["budget"]["mesure_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            self.destroy()
            self.engine.journal.append(entry)
            return entry

        pre = self.preflight()
        entry["tests_avant"] = pre
        if not pre["tenu"]:
            entry.update(
                {
                    "statut": "refusee_automatiquement",
                    "nb_connexions_transferees": 0,
                    "original_intact": self.engine.base_store.hash() == before_hash,
                    "sandbox_detruit": True,
                }
            )
            entry["budget"]["mesure_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            self.engine.journal.record_defect(
                {
                    "n": len(self.engine.journal.read().get("entries", [])) + 1,
                    "quand": now_iso(),
                    "ou": f"fusion {self.session_id}",
                    "symptome": "prétest de fusion non tenu",
                    "tests": pre,
                    "correction": "aucun transfert ; original intact ; copie détruite",
                }
            )
            self.destroy()
            self.engine.journal.append(entry)
            return entry

        candidate = self.engine.base_store.copy()
        copied = 0
        for edge in self.new_edges:
            if candidate.add(edge):
                copied += 1
        post = self.preflight(candidate=candidate)
        entry["tests_apres_copie"] = post
        if not post["tenu"] or copied != len(self.new_edges):
            entry.update(
                {
                    "statut": "refusee_automatiquement",
                    "raison": "prétest après copie non tenu",
                    "nb_connexions_transferees": 0,
                    "original_intact": self.engine.base_store.hash() == before_hash,
                    "sandbox_detruit": True,
                }
            )
            entry["budget"]["mesure_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            self.engine.journal.record_defect(
                {
                    "n": len(self.engine.journal.read().get("entries", [])) + 1,
                    "quand": now_iso(),
                    "ou": f"fusion {self.session_id}",
                    "symptome": "prétest après copie non tenu",
                    "tests": post,
                    "correction": "aucun transfert ; original intact ; copie détruite",
                }
            )
            self.engine.journal.append(entry)
            self.destroy()
            return entry

        # Transfert réversible : si l'écriture disque échoue, on remet la
        # mémoire et le hash de départ, et on note le refus.  L'original ne
        # doit pas bouger avant que le journal et le fichier soient écrits.
        old_store = self.engine.base_store
        old_hash = self.engine.base_hash_at_start
        old_fused = len(self.engine.fused_edges)
        try:
            self.engine.base_store = candidate
            self.engine.base_hash_at_start = candidate.hash()
            self.engine.fused_edges.extend(self.new_edges)
            self.engine.save_fused()
        except BaseException as exc:
            self.engine.base_store = old_store
            self.engine.base_hash_at_start = old_hash
            del self.engine.fused_edges[old_fused:]
            entry.update(
                {
                    "statut": "refusee_automatiquement",
                    "raison": f"écriture de la mémoire fusionnée impossible : {type(exc).__name__}",
                    "nb_connexions_transferees": 0,
                    "original_intact": self.engine.base_store.hash() == before_hash,
                    "sandbox_detruit": True,
                }
            )
            entry["budget"]["mesure_ms"] = round(
                (time.perf_counter() - started) * 1000.0, 3
            )
            self.engine.journal.record_defect(
                {
                    "n": len(self.engine.journal.read().get("entries", [])) + 1,
                    "quand": now_iso(),
                    "ou": f"fusion {self.session_id}",
                    "symptome": "écriture disque échouée après copie candidate",
                    "cause": type(exc).__name__,
                    "correction": "rollback mémoire + hash, aucun transfert",
                }
            )
            self.destroy()
            self.engine.journal.append(entry)
            return entry
        recall_after = []
        for edge in self.new_edges:
            hit = self.engine.base_store.query(
                edge.question, minimum=0.0, only_kinds=("conversation",)
            )
            if hit is None:
                hit = self.engine.base_store.query(
                    edge.question, minimum=0.0, skip_kinds=("conversation",)
                )
            recall_after.append(
                {
                    "id": edge.id,
                    "ok": hit is not None
                    and hit.edge.id == edge.id
                    and hit.answer == edge.value
                    and hit.edge.label == edge.label,
                }
            )
        entry.update(
            {
                "statut": "fusionnee",
                "nb_connexions_transferees": copied,
                "connexions": [edge.to_dict() for edge in self.new_edges],
                "rappel_original": {
                    "n": len(recall_after),
                    "justes": sum(1 for item in recall_after if item["ok"]),
                    "detail": recall_after,
                },
                "original_intact": True,
                "porte_identite_intouchee": self.engine.identity_hash()
                == self.engine.identity_hash_at_start,
                "sandbox_detruit": True,
            }
        )
        entry["budget"]["mesure_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
        self.engine.journal.append(entry)
        self.destroy()
        return entry

    def destroy(self) -> None:
        """La copie ne survit pas à la fusion (réussie ou refusée)."""
        self._destroyed = True
        self.cortex = None  # type: ignore[assignment]
        self.local = None  # type: ignore[assignment]
        self.engine.sessions.pop(self.session_id, None)


# ---------------------------------------------------------------------------
# Cerveau assemblé
# ---------------------------------------------------------------------------


@dataclass
class OrganRef:
    """Référence légère pour le registre B4 (pas un paramètre du noyau)."""

    name: str
    payload: object
    origin: OrganOrigin


class AssembledNumenia(Brain):
    """Noyau sparse + greffe corticale + mémoire étiquetée + fusion."""

    def __init__(
        self,
        *,
        tokenizer: SubwordTokenizer,
        cortex: AssembledCortex,
        base_store: MemoryStore,
        identity: Identity,
        floor_answers: Sequence[str],
        journal: FusionJournal | None = None,
        fused_edges: Iterable[LabeledEdge] | None = None,
        fused_path: str | Path = FUSED,
        brain_nodes: int = 512,
    ) -> None:
        super().__init__(
            n_nodes=int(brain_nodes),
            dim=32,
            vocab=tokenizer.vocab_size,
            max_edges=20_000,
        )
        # Le cortex est un organe B4, pas un sous-module du noyau : il ne doit
        # pas apparaître dans state_dict/parameters du noyau.  On le range donc
        # hors du registre nn.Module.
        object.__setattr__(self, "tokenizer", tokenizer)
        object.__setattr__(self, "cortex", cortex)
        self.base_store = base_store
        self.identity = identity
        self.floor_answers = list(floor_answers)
        self.journal = journal or FusionJournal()
        self.fused_edges = list(fused_edges or [])
        self.fused_path = Path(fused_path)
        self.sessions: dict[str, ConversationSandbox] = {}
        self.registry = B4Registry()
        self.installations: list[dict] = []
        self.base_hash_at_start = self.base_store.hash()
        self.identity_hash_at_start = self.identity_hash()
        self._session_counter = 0

    @property
    def brain(self) -> "AssembledNumenia":
        """Compatibilité : l'assemblage *est* le cerveau, pas un conteneur."""
        return self

    # -- identité -------------------------------------------------------
    def identity_hash(self) -> str:
        return stable_hash(self.identity.to_dict())

    def native_identity(self) -> str:
        return self.identity.who_am_i()

    # -- plancher -------------------------------------------------------
    def floor(self) -> dict:
        return self.tokenizer.roundtrip_floor(self.floor_answers)

    # -- B4 : greffes étiquetées, plancher après chacune -----------------
    def install_organs(self) -> list[dict]:
        """Installe les cinq organes, un par un, plancher après chaque greffe."""
        specs = [
            GraftSpec(
                "tokeniseur-sous-mots",
                OrganRef("tokeniseur", self.tokenizer, OrganOrigin(
                    "S37 T01 / LA1", "BPC 1,4441 vs 2,4396 (-40,8 %)", "S38"
                )),
                OrganOrigin("S37 T01 / LA1", "BPC 1,4441 vs 2,4396 (-40,8 %)", "S38"),
            ),
            GraftSpec(
                "flux-residuel",
                OrganRef("résiduel", self.cortex, OrganOrigin(
                    "S37 T02 / LA2", "BPC 1,4280 avec vs 2,2330 sans (x1,56)", "S38"
                )),
                OrganOrigin("S37 T02 / LA2", "BPC 1,4280 avec vs 2,2330 sans (x1,56)", "S38"),
            ),
            GraftSpec(
                "attention-dense",
                OrganRef("attention", self.cortex, OrganOrigin(
                    "S37 T03b / LA3", "99,84 % vs 19,70 % pour la récurrence", "S38"
                )),
                OrganOrigin("S37 T03b / LA3", "99,84 % vs 19,70 % pour la récurrence", "S38"),
            ),
            GraftSpec(
                "tete-alignement",
                OrganRef("alignement", self.cortex, OrganOrigin(
                    "S37 T15 / LA7", "masse 86,83 %, ablation -59,5 points", "S38"
                )),
                OrganOrigin("S37 T15 / LA7", "masse 86,83 %, ablation -59,5 points", "S38"),
            ),
            GraftSpec(
                "ecriture-locale-b3",
                OrganRef("mémoire étiquetée", self.base_store, OrganOrigin(
                    "S37 T05 / B3 signé", "MAJ locale 0,448/0,482 ms, <=64 arêtes, hors porte", "S38"
                )),
                OrganOrigin("S37 T05 / B3 signé", "MAJ locale 0,448/0,482 ms, <=64 arêtes, hors porte", "S38"),
            ),
        ]
        for spec in specs:
            try:
                record = self.registry.install(self.brain, spec, floor_check=self.floor)
                self.installations.append(record)
            except Exception as exc:  # noqa: BLE001 - B4 : retirer, noter, continuer
                self.installations.append(
                    {
                        "nom": spec.name,
                        "etat": "retirée",
                        "raison": f"{type(exc).__name__}: {exc}",
                        "origine": spec.origin.to_dict(),
                    }
                )
        return self.installations

    # -- sessions -------------------------------------------------------
    def open_session(self, subject: str = "commanditaire") -> ConversationSandbox:
        self._session_counter += 1
        session_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{self._session_counter:03d}"
        sandbox = ConversationSandbox(self, session_id, subject=subject)
        self.sessions[session_id] = sandbox
        return sandbox

    def ask_original(self, text: str) -> dict:
        """Lecture seule de l'original : aucun cortex, aucune écriture."""
        clean = " ".join(str(text).split())
        if re.search(r"\bqui es tu\b", normalize(clean)):
            return {"answer": self.native_identity(), "origin": "identité (self.json)"}
        # Un fait de conversation peut avoir un score de 0,5 (la question
        # reformulée ne contient pas le sujet exact) ; la base, elle, exige
        # 0,55 pour ne pas répondre au hasard.
        hit = self.base_store.query(clean, minimum=0.42, only_kinds=("conversation",))
        if hit is None:
            hit = self.base_store.query(clean, minimum=0.55, skip_kinds=("conversation",))
        if hit is None:
            return {"answer": "je ne sais pas encore", "origin": "aucune", "memory": False}
        return {
            "answer": hit.answer,
            "origin": hit.origin,
            "edge_id": hit.edge.id,
            "memory": True,
            "score": round(hit.score, 4),
        }

    # -- état -----------------------------------------------------------
    def save_fused(self, path: str | Path | None = None) -> Path:
        path = Path(path) if path is not None else self.fused_path
        _atomic_json(
            path,
            {
                "schema": "numenia.s38.memoire-fusionnee/1",
                "edges": [edge.to_dict() for edge in self.fused_edges],
            },
        )
        return Path(path)

    def status(self) -> dict:
        return {
            "schema": "numenia.s38.status/1",
            "assembled": True,
            "core": {
                "type": type(self.brain).__name__,
                "nodes": int(self.brain.n_nodes),
                "edges": int(self.brain.ne),
                "params": int(sum(p.numel() for p in self.brain.parameters())),
            },
            "cortex": {
                "type": type(self.cortex).__name__,
                "params": int(self.cortex.n_parameters),
                "config": self.cortex.config.to_dict(),
            },
            "b4": self.brain.b4_status(),
            "installations": self.installations,
            "floor": self.floor(),
            "identity": self.identity.to_dict(),
            "memory": {
                "base": len(self.base_store),
                "fused": len(self.fused_edges),
                "birth": sum(1 for edge in self.base_store.edges if edge.kind == "birth"),
                "sessions": len(self.sessions),
            },
            "no_system_prompt": True,
            "external_weights": 0,
            "threat_rule": "refuse la nuisance opérationnelle réelle, jamais un sujet",
        }

    # -- fabrique -------------------------------------------------------
    @classmethod
    def from_artifacts(
        cls,
        *,
        tokenizer_path: str | Path = LAB / "tokenizer-bpe.json",
        cortex_path: str | Path = LAB / "cortex.pt",
        identity_path: str | Path = ROOT / "data" / "genome_myc" / "self.json",
        journal_path: str | Path = JOURNAL,
        defects_path: str | Path = DEFECTS,
        birth_path: str | Path = BIRTH,
        fused_path: str | Path = FUSED,
        s27_path: str | Path = S27,
        brain_nodes: int = 512,
    ) -> "AssembledNumenia":
        tokenizer = SubwordTokenizer.load(tokenizer_path)
        cortex = AssembledCortex.from_checkpoint(cortex_path, map_location="cpu")
        world = json.loads(Path(s27_path).read_text(encoding="utf-8"))
        triplets = world["triplets"]
        floor_answers = [item["reponse"] for item in triplets]
        base = MemoryStore()
        for item in triplets:
            base.edges.append(
                LabeledEdge(
                    id=f"s27:{item['id']}",
                    subject=item["question"],
                    relation="qa",
                    value=item["reponse"],
                    question=item["question"],
                    label="graine S27, monde Numenia",
                    origin=f"monde S27 ({item['id']})",
                    created_at=str(world.get("cree", "2026-12-02"))[:10],
                    kind="base",
                )
            )
        birth_store = MemoryStore.from_dict(
            json.loads(Path(birth_path).read_text(encoding="utf-8"))
        ) if Path(birth_path).exists() else MemoryStore()
        for edge in birth_store.edges:
            base.edges.append(edge)
        fused_store = MemoryStore.from_dict(
            json.loads(Path(fused_path).read_text(encoding="utf-8"))
        ) if Path(fused_path).exists() else MemoryStore()
        for edge in fused_store.edges:
            base.add(edge)
        base.rebuild_keys()
        identity = Identity.load(identity_path) if Path(identity_path).exists() else Identity()
        engine = cls(
            tokenizer=tokenizer,
            cortex=cortex,
            base_store=base,
            identity=identity,
            floor_answers=floor_answers,
            journal=FusionJournal(journal_path, defects_path),
            fused_edges=fused_store.edges,
            fused_path=fused_path,
            brain_nodes=brain_nodes,
        )
        engine.install_organs()
        return engine
