"""S43 — la salle blanche : un monde clos, une voix, une pensée, des gestes.

The package deliberately lives beside ``robot3d`` and ``core``: the S40 brain is
not edited, the S42 body is not edited.  The room is a new scene, the voice is
two local organs (Piper, Vosk), the thought loop runs outside the weights, and
learned gestures live in their own law-9 branch under ``data/lab/s43``.
"""

from __future__ import annotations

__all__ = ["gestes", "memoire", "pensee", "session", "voix"]
