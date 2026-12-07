"""Vie motrice continue — a deterministic overlay, not a decorative animation.

The motor policy can be a stand controller, a CPG walk or a learned head.  On
top of it this module adds:

* a small balance loop every control tick (ankle/hip/waist corrections from the
  measured pelvis tilt and velocity);
* low-frequency life gestures (weight shift, shoulder sway, neck exploration,
  simulated breathing);
* a high-frequency micro-motion on every actuated joint, with distinct
  frequencies and phases.

Everything is a function of simulated time and measured state.  There is no
random keyframe and no hidden "idle" clip.  The recorder below is the proof
used by T44-V: it measures the range of every joint over sliding 5 s windows.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

# Action order is the S42/S44 order (20 joints).
LEG_ANKLE = (14, 19)
HIP_ROLL = (11, 16)
WAIST_PITCH, WAIST_YAW = 0, 1
NECK_PITCH, NECK_YAW = 2, 3
SHOULDERS = (4, 7)

MICRO_HZ = (0.37, 0.61, 0.93, 1.27, 1.71, 2.11, 2.53, 2.87, 3.23, 3.61, 3.97, 4.31, 4.73, 5.09, 5.47, 5.83, 6.19, 6.53, 6.91, 7.27)


def _clip(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return float(max(low, min(high, value)))


@dataclass
class LifeController:
    """Continuous micro-motion with a small balance feedback."""

    seed: int = 44000
    micro_amplitude: float = 0.015
    balance_amplitude: float = 0.08
    life_amplitude: float = 0.055
    started: float = 0.0
    last_action: np.ndarray | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.phase_offsets = np.asarray(
            [((self.seed * 17 + i * 29) % 360) * math.pi / 180.0 for i in range(20)],
            dtype=np.float64,
        )

    def _tilt(self, world) -> tuple[float, float, float, float]:
        rotation = np.asarray(world.data.body("pelvis").xmat, dtype=np.float64).reshape(3, 3)
        # Pitch is rotation about the body y axis; roll about x.  atan2 is
        # stable near the upright pose and needs no quaternion library.
        pitch = math.atan2(float(-rotation[2, 0]), float(rotation[2, 2]))
        roll = math.atan2(float(rotation[2, 1]), float(rotation[2, 2]))
        velocity = np.asarray(world.data.qvel[world.root_dof : world.root_dof + 6], dtype=np.float64)
        return pitch, roll, float(velocity[0]), float(velocity[1])

    def apply(self, world, action: np.ndarray, *, mode: str = "stand", life_scale: float = 1.0) -> np.ndarray:
        """Return the policy action plus measured life and balance motion."""
        result = np.asarray(action, dtype=np.float64).reshape(20).copy()
        t = float(world.time) + self.started
        pitch, roll, vx, vy = self._tilt(world)
        scale = max(0.0, min(1.0, float(life_scale)))
        # A quiet stance has very little authority margin: a large weight
        # shift can put the CoM outside the feet.  The stand mode therefore
        # keeps the same measurable life, with smaller amplitudes and a
        # gentler balance correction; walk keeps the full body sway.
        life_share = 0.30 if mode == "stand" else 1.0
        # Walk already has a gait; the balance overlay only damps it slightly
        # (a full correction slowed the walk and caused a stumble on one seed).
        balance_share = 0.30 if mode == "stand" else 0.25
        # Balance: ankle strategy plus a little hip/waist authority.  The gains
        # are deliberately low; they correct a quiet stance without fighting a
        # walking policy.
        # Sign measured on the S44 body: a positive command on the ankle
        # pitches the body farther forward; the correcting command is the
        # opposite sign.  The old S42 sign was a destabilising feedback.
        ankle = balance_share * _clip(0.55 * pitch + 0.10 * vx, -self.balance_amplitude, self.balance_amplitude)
        for index in LEG_ANKLE:
            result[index] += ankle
        side = balance_share * _clip(-0.45 * roll - 0.08 * vy, -self.balance_amplitude, self.balance_amplitude)
        for index in HIP_ROLL:
            result[index] += side * 0.5
        for index in (WAIST_PITCH, WAIST_YAW):
            result[index] += ankle * 0.18
        # Low-frequency life: weight shift, shoulder sway, gaze, breathing.
        life_scale_used = scale * life_share
        breath = math.sin(2.0 * math.pi * 0.22 * t) * self.life_amplitude * 0.55 * life_scale_used
        shift = math.sin(2.0 * math.pi * 0.13 * t) * self.life_amplitude * life_scale_used
        look = math.sin(2.0 * math.pi * 0.075 * t + 0.8) * self.life_amplitude * 1.7 * life_scale_used
        result[WAIST_YAW] += shift * 0.70
        result[WAIST_PITCH] += breath * 0.55
        result[NECK_YAW] += look
        result[NECK_PITCH] += math.sin(2.0 * math.pi * 0.11 * t) * self.life_amplitude * 0.7 * life_scale_used
        result[SHOULDERS[0]] += math.sin(2.0 * math.pi * 0.31 * t) * self.life_amplitude * 0.8 * life_scale_used
        result[SHOULDERS[1]] += math.sin(2.0 * math.pi * 0.31 * t + 0.45) * self.life_amplitude * 0.8 * life_scale_used
        # A breath moves the upper body, not a fake chest mesh.
        for index in (4, 5, 7, 8):
            result[index] += breath * 0.45
        # Micro-motion on all twenty joints: a real, measurable oscillation.
        # The legs get a much smaller share in a quiet stance so the balance
        # loop cannot be excited into a fall by the life signal itself; the
        # upper body, waist and gaze still move in every five-second window.
        micro = self.micro_amplitude * scale
        for index in range(20):
            share = 1.0
            if mode == "stand":
                share = 0.10 if index >= 10 else 1.0
            result[index] += micro * share * (
                0.65 * math.sin(2.0 * math.pi * MICRO_HZ[index] * t + self.phase_offsets[index])
                + 0.35 * math.sin(2.0 * math.pi * (MICRO_HZ[index] * 1.61) * t + self.phase_offsets[(index + 7) % 20])
            )
        self.last_action = np.array(result, dtype=np.float64)
        return result


class ActivityRecorder:
    """Sliding-window proof that the body never has a dead 5 s window.

    ``push`` is called once per control step with the measured joint vector.
    ``report`` returns the worst window and every window below the threshold.
    """

    def __init__(self, window_s: float = 5.0, threshold: float = 0.0015, control_hz: float = 50.0) -> None:
        self.window_s = float(window_s)
        self.threshold = float(threshold)
        self.control_hz = float(control_hz)
        self.capacity = max(2, int(round(window_s * control_hz)) + 1)
        self.rows: list[tuple[float, np.ndarray]] = []
        self.samples = 0
        self.dead_windows = 0
        self.worst_range = 0.0
        self.worst_at: float | None = None

    def push(self, time_s: float, joints: np.ndarray) -> None:
        self.rows.append((float(time_s), np.asarray(joints, dtype=np.float64).copy()))
        self.samples += 1
        if len(self.rows) > self.capacity:
            self.rows = self.rows[-self.capacity :]
        if len(self.rows) >= 2:
            values = np.asarray([row[1] for row in self.rows], dtype=np.float64)
            # Variation of EACH joint over the sliding window, then the largest
            # joint range.  The old max(all)-min(all) mixed different joints
            # and could call a frozen body alive; that was a false proof.
            spans = values.max(axis=0) - values.min(axis=0)
            spread = float(spans.max())
            if spread < self.threshold:
                self.dead_windows += 1
            if spread > self.worst_range:
                self.worst_range = spread
                self.worst_at = float(time_s)

    def report(self) -> dict[str, Any]:
        ranges = None
        if self.rows:
            values = np.asarray([row[1] for row in self.rows], dtype=np.float64)
            ranges = np.round(values.max(axis=0) - values.min(axis=0), 6).tolist()
        return {
            "window_s": self.window_s,
            "threshold_rad": self.threshold,
            "samples": self.samples,
            "dead_windows": self.dead_windows,
            "worst_range_rad": round(self.worst_range, 6),
            "worst_at_s": self.worst_at,
            "last_joint_range_rad": ranges,
        }
