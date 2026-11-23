"""Tests unitaires de l'interface professeur (S9-U1).

Le point sensible de cette interface est l'**alignement des pas** : un cerveau
qui lit avant d'injecter et un dense qui predit le token suivant ne repondent
pas a la meme question au meme indice. Ces tests fixent les deux conventions par
leur nom, pour que le retour du bug de D (professeur decale d'un token) casse un
test et pas une mesure.

Invariant commun : la ligne ``i`` du professeur predit le token ``i+1``, c'est a
dire exactement la ligne que l'eleve apprend. Le decoupage, lui, differe.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch

LAB = Path(__file__).resolve().parents[1] / "scripts" / "lab"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

from teacher import (  # noqa: E402
    BlackboxTeacher,
    BrainTeacher,
    DenseTeacher,
    make_teacher,
    teacher_forward,
)

VOCAB = 7
SEQ = 6


def _one_hot(tokens: torch.Tensor, vocab: int = VOCAB) -> torch.Tensor:
    """Logits dont l'argmax est le token lui-meme : l'echo parfait."""
    return torch.nn.functional.one_hot(tokens, vocab).float() * 10.0


class _EchoBrain:
    """Cerveau factice : le pas t predit deja le token t (comme NUMENIA)."""

    _edge_mask = torch.zeros(1)
    n_nodes = 3
    ne = 2
    dim = 4

    def __init__(self) -> None:
        self._rows = None

    def __call__(self, tokens, grow=False, trace=False):
        self._rows = torch.zeros(tokens.shape[0], tokens.shape[1], self.dim)
        return (_one_hot(tokens), None)

    def readout_rows(self):
        return self._rows

    def parameters(self):
        return iter([torch.zeros(1)])


class _EchoDense:
    """Dense factice : le pas t predit x[t+1] (comme un Transformer)."""

    def __init__(self) -> None:
        self.blocks = [object(), object()]
        self.raw = None

    def parts(self, tokens):
        hidden = torch.zeros(tokens.shape[0], tokens.shape[1], 4)
        # Le pas t predit x[t+1] : la derniere ligne n'a pas de suite.
        target = torch.cat([tokens[:, 1:], tokens[:, -1:]], dim=1)
        self.raw = _one_hot(target)
        return hidden, self.raw

    def parameters(self):
        return iter([torch.zeros(1)])


def test_brain_teacher_aligns_on_step_t() -> None:
    """Cerveau : le pas t predit t, donc l'interface perd le premier pas."""
    tokens = torch.arange(SEQ).unsqueeze(0).repeat(2, 1)
    logits = teacher_forward(_EchoBrain(), tokens)

    assert logits.shape == (2, SEQ - 1, VOCAB)
    # La ligne i predit le token i+1, comme la cible de l'eleve.
    assert torch.equal(logits.argmax(-1), tokens[:, 1:])
    # Le pas 0 du cerveau est jete : il predit deja t au pas t.
    assert torch.equal(logits[:, 0].argmax(-1), tokens[:, 1])


def test_dense_teacher_aligns_on_step_t_minus_1() -> None:
    """Dense : le pas t predit t+1, donc l'interface perd le dernier pas."""
    tokens = torch.arange(SEQ).unsqueeze(0).repeat(2, 1)
    dense = _EchoDense()
    logits = teacher_forward(dense, tokens)

    assert logits.shape == (2, SEQ - 1, VOCAB)
    assert torch.equal(logits.argmax(-1), tokens[:, 1:])
    # C'est la ligne seq-2 du dense qui survit en dernier.
    assert torch.equal(logits[:, -1], dense.raw[:, -2])


def test_adapter_family_detection() -> None:
    """Chaque famille a son adapter, et l'objet inconnu echoue franchement."""
    assert isinstance(make_teacher(_EchoBrain()), BrainTeacher)
    assert isinstance(make_teacher(_EchoDense()), DenseTeacher)
    with pytest.raises(TypeError):
        make_teacher(object())


def test_parts_and_forward_are_the_same_protocol() -> None:
    """``forward`` est le premier element de ``parts`` : un seul contrat."""
    tokens = torch.arange(SEQ).unsqueeze(0)
    adapter = DenseTeacher(_EchoDense())
    logits, hidden = adapter.parts(tokens)
    assert torch.equal(logits, adapter.forward(tokens))
    assert hidden.shape == (1, SEQ - 1, 4)


def test_blackbox_next_token_comes_only_from_the_file() -> None:
    """Boite noire : top-k du fichier, masse manquante repartie, absences comptees."""
    steps = [[[3, 0.7], [5, 0.3]] for _ in range(SEQ)]
    teacher = BlackboxTeacher({tuple(range(SEQ)): steps}, vocab=VOCAB, eps=1e-3)

    known = torch.arange(SEQ).unsqueeze(0)
    probs = teacher.forward(known).exp()

    assert torch.equal(probs.argmax(-1), torch.full((1, SEQ - 1), 3))
    assert torch.allclose(probs.sum(-1), torch.ones(1, SEQ - 1), atol=1e-4)
    assert torch.allclose(probs[..., 5], torch.full((1, SEQ - 1), 0.3), atol=1e-3)
    hors_top = probs[..., [0, 1, 2, 4, 6]].sum()
    assert 0.0 < float(hors_top) < 1e-2
    assert teacher.misses == 0

    teacher.forward(torch.tensor([[0, 1, 2, 3, 4, 99]]))
    assert teacher.misses == 1


def test_blackbox_has_no_parameters() -> None:
    """Un professeur sans poids ne pese aucun parametre : c'est le fichier qui parle."""
    teacher = BlackboxTeacher({(0, 1): [[[1, 1.0]] * SEQ]}, vocab=VOCAB)
    assert teacher.describe()["parametres"] == 0
    assert teacher.describe()["famille"] == "blackbox"
