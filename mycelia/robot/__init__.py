"""Numenia S41 — incarnation : corps bipède simulé, branche motrice, compétences.

The text body stays the S40 transformer; this package is its extension into a
physics simulation.  Nothing here imports a learned model, a checkpoint of
another AI or a network resource.
"""

from .body import BipedBody, GRAVITY, TERRAIN_KINDS, TORQUE_LIMITS
from .policy import MotorBranch, MOTOR_BIRTH_LABELS
from .ars import ARSConfig, RunLog, evaluate, rollout, train_ars
from .sandbox import FusedMotor, MotorSandbox

__all__ = [
    "BipedBody",
    "GRAVITY",
    "TERRAIN_KINDS",
    "TORQUE_LIMITS",
    "MotorBranch",
    "MOTOR_BIRTH_LABELS",
    "ARSConfig",
    "RunLog",
    "evaluate",
    "rollout",
    "train_ars",
    "FusedMotor",
    "MotorSandbox",
]
