"""S46 — the universal body layer of Numenia.

The physics stays MuJoCo; the body is a parameter.  This package builds three
local bodies (biped, arm, quadruped), the named input table of each body, the
anatomy learned by exploration, the tracking journal, the stylised glTF style
and the transportable package.  It contains geometry and measurements, never
downloaded weights.
"""

from .spec import BODIES, body_spec  # noqa: F401

__all__ = ["BODIES", "body_spec"]
