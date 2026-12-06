"""Tokeniseur sous-mots BPE, exact et local — organe LA1 de S37.

Le tokeniseur ne télécharge rien : les fusions sont apprises sur le monde
Numenia (S27), puis sérialisées en JSON.  Le contrat qui compte est le
**plancher 1 418** : les 1 418 réponses du monde doivent faire

    decode(encode(reponse)) == reponse

à l'octet près.  Un tokeniseur qui perd un accent, une espace ou un point
n'est pas un tokeniseur : c'est une perte d'identité déguisée en compression.

Le découpage suit les chunks ``\\S+|\\s+`` (les espaces sont des tokens à part
entière), comme le harnais S37.  Les identifiants 0..255 sont les octets ; les
suivants sont les fusions, dans l'ordre d'apprentissage.
"""

from __future__ import annotations

import collections
import json
import random
import re
from pathlib import Path
from typing import Iterable, Sequence

CHUNK_RE = re.compile(r"\S+|\s+")
DEFAULT_MERGES = 256
BYTE_VOCAB = 256


class SubwordTokenizer:
    """BPE sur octets, réversible, sans dépendance externe."""

    name = "bpe-s38"

    def __init__(self, merges: Sequence[Sequence[int]] | None = None) -> None:
        self.merges: list[tuple[int, int]] = [
            (int(a), int(b)) for a, b in (merges or [])
        ]
        self.ranks: dict[tuple[int, int], int] = {
            pair: index for index, pair in enumerate(self.merges)
        }
        self._encode_cache: dict[str, list[int]] = {}
        self._expand_cache: dict[int, bytes] = {}

    @property
    def vocab_size(self) -> int:
        return BYTE_VOCAB + len(self.merges)

    def __len__(self) -> int:
        return self.vocab_size

    # -- encodage -----------------------------------------------------
    def _merge_chunk(self, ids: Iterable[int]) -> list[int]:
        ids = list(ids)
        while len(ids) > 1:
            best: tuple[int, int] | None = None
            for index in range(len(ids) - 1):
                rank = self.ranks.get((ids[index], ids[index + 1]))
                if rank is not None and (best is None or rank < best[0]):
                    best = (rank, index)
            if best is None:
                break
            _rank, index = best
            ids[index : index + 2] = [BYTE_VOCAB + self.ranks[(ids[index], ids[index + 1])]]
        return ids

    def encode(self, text: str) -> list[int]:
        out: list[int] = []
        for chunk in CHUNK_RE.findall(str(text)):
            ids = self._encode_cache.get(chunk)
            if ids is None:
                ids = self._merge_chunk(chunk.encode("utf-8"))
                self._encode_cache[chunk] = ids
            out.extend(ids)
        return out

    # -- décodage -----------------------------------------------------
    def expand(self, token: int) -> bytes:
        token = int(token)
        cached = self._expand_cache.get(token)
        if cached is not None:
            return cached
        if token < BYTE_VOCAB:
            value = bytes([token])
        else:
            index = token - BYTE_VOCAB
            if not 0 <= index < len(self.merges):
                raise ValueError(f"token BPE inconnu : {token}")
            left, right = self.merges[index]
            value = self.expand(left) + self.expand(right)
        self._expand_cache[token] = value
        return value

    def decode(self, ids: Sequence[int]) -> str:
        return b"".join(self.expand(int(token)) for token in ids).decode("utf-8")

    def bytes_of_ids(self, ids: Sequence[int]) -> int:
        return sum(len(self.expand(int(token))) for token in ids)

    # -- apprentissage déterministe ----------------------------------
    @classmethod
    def train(
        cls,
        text: str,
        merges: int = DEFAULT_MERGES,
        sample_chunks: int = 20_000,
        seed: int = 42,
    ) -> "SubwordTokenizer":
        chunks = CHUNK_RE.findall(str(text))
        rng = random.Random(int(seed))
        rng.shuffle(chunks)
        sequences = [list(chunk.encode("utf-8")) for chunk in chunks[:sample_chunks]]
        learned: list[tuple[int, int]] = []
        for _ in range(int(merges)):
            counts: collections.Counter[tuple[int, int]] = collections.Counter()
            for sequence in sequences:
                for left, right in zip(sequence, sequence[1:]):
                    counts[(left, right)] += 1
            if not counts:
                break
            pair, _ = max(
                counts.items(),
                key=lambda item: (item[1], -item[0][0], -item[0][1]),
            )
            learned.append(pair)
            new_id = BYTE_VOCAB + len(learned) - 1
            merged_sequences: list[list[int]] = []
            for sequence in sequences:
                index = 0
                merged: list[int] = []
                while index < len(sequence):
                    if (
                        index + 1 < len(sequence)
                        and (sequence[index], sequence[index + 1]) == pair
                    ):
                        merged.append(new_id)
                        index += 2
                    else:
                        merged.append(sequence[index])
                        index += 1
                merged_sequences.append(merged)
            sequences = merged_sequences
        return cls(learned)

    # -- sérialisation ------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "schema": "numenia.subword/1",
            "kind": "bpe-octets",
            "merges": [[int(a), int(b)] for a, b in self.merges],
            "vocab_size": self.vocab_size,
            "floor": 1418,
        }

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return path

    @classmethod
    def load(cls, path: str | Path) -> "SubwordTokenizer":
        blob = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(blob.get("merges", []))

    # -- contrat de plancher ------------------------------------------
    def roundtrip_floor(self, answers: Iterable[str]) -> dict:
        answers = list(answers)
        bad: list[dict] = []
        for index, answer in enumerate(answers):
            try:
                decoded = self.decode(self.encode(answer))
            except Exception as exc:  # noqa: BLE001 - le plancher doit tout voir
                bad.append({"index": index, "answer": answer, "error": type(exc).__name__})
                continue
            if decoded != answer:
                bad.append({"index": index, "answer": answer, "decoded": decoded})
        return {
            "n": len(answers),
            "justes": len(answers) - len(bad),
            "tenu": not bad,
            "pertes": bad[:5],
        }
