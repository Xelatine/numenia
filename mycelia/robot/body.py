"""Le corps S41 : un bipède plan paramétrique, simulé localement.

The body is built from Chipmunk2D primitives through ``pymunk``: boxes, hinge
joints with limits, torque actuators, friction and ray casts.  It is a neutral
physics tool, not a learned model: no AI weights enter the simulation.  The
biped is parametric (masses, lengths and torque limits are ours), which is the
"corps physique paramétrique" the session asked for.

Coordinates are metres, x forward, y up, gravity -9.81 m/s².  Both legs share
the same sagittal plane, so they are placed in one collision group: limbs never
collide with each other, only with the ground, the obstacle and the box.

Control runs at 60 Hz, physics at 240 Hz (four substeps per action).
Observations are hand-normalised to roughly [-1, 1]; the policy is a small
network trained by ARS, never by backprop through the simulator.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

import numpy as np
import pymunk

GRAVITY = -9.81
TERRAIN_KINDS = ("flat", "slope", "step", "box", "moving")

# Flat-pose geometry (metres).  Feet rest on y = 0 before the terrain rotation.
TORSO_SIZE = (0.20, 0.44)
THIGH_SIZE = (0.07, 0.34)
SHIN_SIZE = (0.06, 0.32)
# A human-like foot: the ankle sits about a quarter from the heel, so the
# support polygon has a real heel lever and ankle torque can right the body.
FOOT_SIZE = (0.20, 0.03)
FOOT_X = 0.03
HIP_Y = 0.67
KNEE_Y = 0.35
ANKLE_Y = 0.03
TORSO_Y = 0.89

MASSES = {"torso": 5.0, "thigh": 1.4, "shin": 0.8, "foot": 0.35}
# Order: hip_l, knee_l, ankle_l, hip_r, knee_r, ankle_r.
# Each joint is a torque-limited velocity servo: ``max_force`` is the joint
# torque limit (N.m), the action is the desired joint rate in rad/s.
TORQUE_LIMITS = np.array([40.0, 35.0, 18.0, 40.0, 35.0, 18.0], dtype=np.float64)
RATE_LIMITS = np.array([6.0, 6.0, 4.0, 6.0, 6.0, 4.0], dtype=np.float64)
JOINT_DAMPING = 0.0
# Ray queries see ground (2), box (4) and the moving object (8), never the
# robot's own limbs, which are category 1 and have no ray bit in their mask.
RAY_FILTER = pymunk.ShapeFilter(group=0, categories=16, mask=2 | 4 | 8)


def _rot(x: float, y: float, angle: float) -> tuple[float, float]:
    c, s = math.cos(angle), math.sin(angle)
    return x * c - y * s, x * s + y * c


class BipedBody:
    """One episode of the planar biped on a given terrain."""

    action_size = 6

    def __init__(
        self,
        terrain: str = "flat",
        *,
        seed: int = 0,
        max_seconds: float = 4.0,
        control_hz: int = 60,
        physics_hz: int = 240,
        vision_rays: int = 8,
        vision_every: int = 4,
        vision_range: float = 4.0,
        perturbation: dict[str, Any] | None = None,
        pushable: bool = False,
        motors_enabled: bool = True,
        spawn_height: float = 0.0,
    ) -> None:
        if terrain not in TERRAIN_KINDS:
            raise ValueError(f"terrain inconnu : {terrain}")
        if physics_hz % control_hz != 0:
            raise ValueError("physics_hz doit être un multiple de control_hz")
        self.terrain = terrain
        self.seed = int(seed)
        self.rng = np.random.default_rng(self.seed)
        self.control_hz = int(control_hz)
        self.physics_hz = int(physics_hz)
        self.control_dt = 1.0 / self.control_hz
        self.physics_dt = 1.0 / self.physics_hz
        self.substeps = self.physics_hz // self.control_hz
        self.max_steps = int(round(max_seconds * self.control_hz))
        self.max_seconds = float(max_seconds)
        self.vision_rays = int(vision_rays)
        self.vision_every = max(1, int(vision_every))
        self.vision_range = float(vision_range)
        self.perturbation = dict(perturbation) if perturbation else None
        self.pushable = bool(pushable) or terrain == "box"
        self.motors_enabled = bool(motors_enabled)
        self.spawn_height = float(spawn_height)
        self.slope_angle = 0.14 if terrain == "slope" else 0.0
        self.observation_size = 5 + 6 + 6 + 2 + 2 + 2 + self.vision_rays + 1
        self._perturbation_done = False
        self._build()

    # ------------------------------------------------------------------ build
    def _terrain_segments(self) -> list[tuple[tuple[float, float], tuple[float, float]]]:
        if self.terrain == "slope":
            a = self.slope_angle
            t = math.tan(a)
            return [((-3.0, -3.0 * t), (16.0, 16.0 * t))]
        if self.terrain == "step":
            return [
                ((-3.0, 0.0), (1.4, 0.0)),
                ((1.4, 0.0), (1.4, 0.07)),
                ((1.4, 0.07), (1.75, 0.07)),
                ((1.75, 0.07), (1.75, 0.0)),
                ((1.75, 0.0), (16.0, 0.0)),
            ]
        return [((-3.0, 0.0), (16.0, 0.0))]

    def ground_height(self, x: float) -> float:
        if self.terrain == "slope":
            return x * math.tan(self.slope_angle)
        if self.terrain == "step":
            return 0.07 if 1.4 <= x <= 1.75 else 0.0
        return 0.0

    def _make_box(
        self,
        name: str,
        mass: float,
        size: tuple[float, float],
        position: tuple[float, float],
        angle: float,
        *,
        group: int = 1,
        friction: float = 0.9,
    ) -> tuple[pymunk.Body, pymunk.Poly]:
        moment = pymunk.moment_for_box(mass, size)
        body = pymunk.Body(mass, moment)
        body.position = position
        body.angle = angle
        shape = pymunk.Poly.create_box(body, size)
        shape.friction = friction
        shape.elasticity = 0.0
        # Robot limbs never collide with each other (same group) and are
        # invisible to the ray query (their mask has no ray bit 16).
        shape.filter = pymunk.ShapeFilter(group=group, categories=1, mask=2 | 4)
        self.space.add(body, shape)
        self.parts[name] = {"body": body, "shape": shape, "size": size}
        return body, shape

    def _build(self) -> None:
        self.space = pymunk.Space()
        self.space.gravity = (0.0, GRAVITY)
        self.space.damping = 1.0
        self.space.iterations = 20
        self.space.collision_slop = 0.0005
        # Sleeping would make contact queries and determinism fragile.
        self.space.sleep_time_threshold = float("inf")
        self.parts: dict[str, dict[str, Any]] = {}
        self.ground_shapes: set[int] = set()
        self.ground_segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
        for start, end in self._terrain_segments():
            segment = pymunk.Segment(self.space.static_body, start, end, 0.01)
            segment.friction = 1.0
            segment.elasticity = 0.0
            segment.filter = pymunk.ShapeFilter(group=2, categories=2, mask=1 | 4 | 16)
            self.space.add(segment)
            self.ground_shapes.add(id(segment))
            self.ground_segments.append((start, end))

        # The body stands upright on every terrain; only the feet are rotated
        # to lie flat on the slope.  Rotating the whole body (the first S41
        # attempt) put the centre of mass behind the heels and it tipped over
        # with locked joints -- a spawn bug, not a walking failure.
        clearance = 0.012
        theta = self.slope_angle
        ankle_x = 0.0
        ground_at_ankle = self.ground_height(ankle_x)
        foot_center = (
            ankle_x + FOOT_X * math.cos(theta) + (FOOT_SIZE[1] / 2) * math.sin(theta),
            ground_at_ankle + (FOOT_SIZE[1] / 2) / math.cos(theta) + clearance,
        )
        foot_offset = _rot(FOOT_X, -FOOT_SIZE[1] / 2, theta)
        ankle_y = foot_center[1] - foot_offset[1]
        knee_y = ankle_y + (KNEE_Y - ANKLE_Y)
        hip_y = ankle_y + (HIP_Y - ANKLE_Y)
        torso_y = ankle_y + (TORSO_Y - ANKLE_Y)
        lift = self.spawn_height

        torso, _ = self._make_box("torso", MASSES["torso"], TORSO_SIZE, (0.0, torso_y + lift), 0.0)
        thigh_l, _ = self._make_box("thigh_l", MASSES["thigh"], THIGH_SIZE, (0.0, (hip_y + knee_y) / 2 + lift), 0.0)
        shin_l, _ = self._make_box("shin_l", MASSES["shin"], SHIN_SIZE, (0.0, (knee_y + ankle_y) / 2 + lift), 0.0)
        foot_l, _ = self._make_box("foot_l", MASSES["foot"], FOOT_SIZE, (foot_center[0], foot_center[1] + lift), theta)
        thigh_r, _ = self._make_box("thigh_r", MASSES["thigh"], THIGH_SIZE, (0.0, (hip_y + knee_y) / 2 + lift), 0.0)
        shin_r, _ = self._make_box("shin_r", MASSES["shin"], SHIN_SIZE, (0.0, (knee_y + ankle_y) / 2 + lift), 0.0)
        foot_r, _ = self._make_box("foot_r", MASSES["foot"], FOOT_SIZE, (foot_center[0], foot_center[1] + lift), theta)

        self.torso = torso
        self.joints: dict[str, tuple[pymunk.Body, pymunk.Body, pymunk.PivotJoint, pymunk.RotaryLimitJoint]] = {}
        self.motors: dict[str, pymunk.SimpleMotor] = {}
        anchors = {
            "hip_l": (torso, thigh_l, (0.0, hip_y + lift), (-1.1, 1.1)),
            # Knee flexion moves the shin backwards (negative relative angle),
            # like a human knee; the 0.05 margin avoids hyperextension.
            "knee_l": (thigh_l, shin_l, (0.0, knee_y + lift), (-2.2, 0.05)),
            "ankle_l": (shin_l, foot_l, (0.0, ankle_y + lift), (-0.7, 0.7)),
            "hip_r": (torso, thigh_r, (0.0, hip_y + lift), (-1.1, 1.1)),
            "knee_r": (thigh_r, shin_r, (0.0, knee_y + lift), (-2.2, 0.05)),
            "ankle_r": (shin_r, foot_r, (0.0, ankle_y + lift), (-0.7, 0.7)),
        }
        for index, (name, (parent, child, anchor, limits)) in enumerate(anchors.items()):
            pivot = pymunk.PivotJoint(parent, child, anchor)
            limit = pymunk.RotaryLimitJoint(parent, child, limits[0], limits[1])
            motor = pymunk.SimpleMotor(parent, child, 0.0)
            motor.max_force = float(TORQUE_LIMITS[index]) if self.motors_enabled else 0.0
            self.space.add(pivot, limit, motor)
            self.joints[name] = (parent, child, pivot, limit)
            self.motors[name] = motor

        self.box_body: pymunk.Body | None = None
        if self.pushable:
            mass = 2.0
            self.box_body = pymunk.Body(mass, pymunk.moment_for_box(mass, (0.35, 0.35)))
            self.box_body.position = (1.6, 0.175)
            box_shape = pymunk.Poly.create_box(self.box_body, (0.35, 0.35))
            box_shape.friction = 0.8
            box_shape.elasticity = 0.0
            box_shape.filter = pymunk.ShapeFilter(group=0, categories=4, mask=1 | 2 | 16)
            self.space.add(self.box_body, box_shape)
            self.box_shape = box_shape

        self.ball_body: pymunk.Body | None = None
        if self.terrain == "moving":
            self.ball_body = pymunk.Body(1.0, pymunk.moment_for_circle(1.0, 0.0, 0.15), body_type=pymunk.Body.KINEMATIC)
            self.ball_body.position = (5.0, 1.35)
            self.ball_body.velocity = (-1.1, 0.0)
            ball_shape = pymunk.Circle(self.ball_body, 0.15)
            ball_shape.friction = 0.0
            ball_shape.elasticity = 0.0
            # Collides with nothing (mask 0), but the rays see it (bit 16).
            ball_shape.filter = pymunk.ShapeFilter(group=3, categories=8, mask=16)
            self.space.add(self.ball_body, ball_shape)
            self.ball_shape = ball_shape

        # Small reproducible jitter: identical seeds give identical episodes.
        # A gait that only survives one exact initial pose is not a walk.
        # Every episode starts from a slightly different upright pose, so the
        # learned limit cycle must attract, not balance on a knife edge.
        torso.angle += float(self.rng.uniform(-0.02, 0.02))
        torso.velocity = (float(self.rng.uniform(-0.08, 0.08)), 0.0)

        self.start_x = float(torso.position.x)
        self.steps = 0
        self.time = 0.0
        self._prev_tau = np.zeros(self.action_size, dtype=np.float64)
        self._rays = np.ones(self.vision_rays, dtype=np.float64)
        self._ray_state: list[dict[str, float]] = [{"angle": 0.0, "distance": self.vision_range, "ball": False} for _ in range(self.vision_rays)]
        self._ray_ball_hits = [False] * self.vision_rays
        self.contacts = [False, False]
        self.fallen = False
        self.total_reward = 0.0
        self.distance = 0.0
        self.max_x = self.start_x
        self.joint_angles = np.zeros(6, dtype=np.float64)
        self._last_action = np.zeros(self.action_size, dtype=np.float64)
        self._observe_contacts()
        self._update_vision()
        self._update_joint_angles()

    # ------------------------------------------------------------------ sensors
    def _update_joint_angles(self) -> None:
        values = []
        for side in ("l", "r"):
            hip = self.joints[f"hip_{side}"][1].angle - self.torso.angle
            knee = self.joints[f"knee_{side}"][1].angle - self.joints[f"hip_{side}"][1].angle
            ankle = self.joints[f"ankle_{side}"][1].angle - self.joints[f"knee_{side}"][1].angle
            values.extend([hip, knee, ankle])
        self.joint_angles = np.asarray(values, dtype=np.float64)
        # Order: hip_l, knee_l, ankle_l, hip_r, knee_r, ankle_r.  The torso is
        # upright on every terrain, so the reference pitch is zero.
        self._base_angle = 0.0

    def _observe_contacts(self) -> None:
        contact = [False, False]
        for index, name in enumerate(("foot_l", "foot_r")):
            shape = self.parts[name]["shape"]
            for info in self.space.shape_query(shape):
                if id(info.shape) in self.ground_shapes:
                    contact[index] = True
                    break
        self.contacts = contact

    def _update_vision(self) -> None:
        head_x, head_y = self.torso.position
        hx, hy = _rot(0.02, 0.26, self.torso.angle)
        origin = (head_x + hx, head_y + hy)
        # Dense around the horizon so a forward object is actually visible;
        # the downward rays still read the ground 1-3 m ahead.
        offsets = np.linspace(-0.80, 0.35, self.vision_rays)
        rays: list[dict[str, float]] = []
        ball_hits = [False] * self.vision_rays
        values = np.ones(self.vision_rays, dtype=np.float64)
        for index, offset in enumerate(offsets):
            angle = self.torso.angle + float(offset)
            end = (
                origin[0] + math.cos(angle) * self.vision_range,
                origin[1] + math.sin(angle) * self.vision_range,
            )
            hit = self.space.segment_query_first(origin, end, 0.0, RAY_FILTER)
            distance = self.vision_range
            if hit is not None and hit.shape is not None:
                distance = float(hit.alpha) * self.vision_range
            distance = max(0.0, min(self.vision_range, distance))
            values[index] = distance / self.vision_range
            is_ball = hit is not None and hit.shape is not None and self.ball_body is not None and hit.shape is self.ball_shape
            ball_hits[index] = bool(is_ball)
            rays.append({"angle": round(math.degrees(angle), 2), "distance": round(distance, 4), "ball": bool(is_ball)})
        self._rays = values
        self._ray_state = rays
        self._ray_ball_hits = ball_hits

    def observe(self) -> np.ndarray:
        torso = self.torso
        h = float(torso.position.y - self.ground_height(float(torso.position.x)))
        values = [
            h / 1.5,
            float(torso.angle - self._base_angle),
            float(torso.velocity.x) / 2.0,
            float(torso.velocity.y) / 2.0,
            float(torso.angular_velocity) / 3.0,
        ]
        values.extend((self.joint_angles / 2.5).tolist())
        velocities: list[float] = []
        for side in ("l", "r"):
            for joint in ("hip", "knee", "ankle"):
                parent, child, _pivot, _limit = self.joints[f"{joint}_{side}"]
                velocities.append(float(child.angular_velocity - parent.angular_velocity))
        values.extend((np.asarray(velocities) / 8.0).tolist())
        values.extend([float(self.contacts[0]), float(self.contacts[1])])
        values.extend([
            float(self.parts["foot_l"]["body"].position.y - self.ground_height(float(self.parts["foot_l"]["body"].position.x))) / 0.5,
            float(self.parts["foot_r"]["body"].position.y - self.ground_height(float(self.parts["foot_r"]["body"].position.x))) / 0.5,
        ])
        phase = 2.0 * math.pi * 1.6 * self.time
        values.extend([math.sin(phase), math.cos(phase)])
        values.extend(self._rays.tolist())
        values.append((float(torso.position.x) - self.start_x) / 5.0)
        obs = np.asarray(values, dtype=np.float64)
        if obs.shape[0] != self.observation_size:
            raise RuntimeError(f"observation de taille {obs.shape[0]} au lieu de {self.observation_size}")
        if not np.isfinite(obs).all():
            raise FloatingPointError("capteur non fini")
        return obs

    # ------------------------------------------------------------------ physics
    def _apply_torques(self, action: np.ndarray) -> None:
        """Drive each joint servo; ``max_force`` is its torque limit."""
        for index, name in enumerate(self.joints):
            motor = self.motors[name]
            if not self.motors_enabled:
                motor.rate = 0.0
                motor.max_force = 0.0
                continue
            motor.rate = float(action[index]) * float(RATE_LIMITS[index])
            motor.max_force = float(TORQUE_LIMITS[index])

    def step(self, action: np.ndarray) -> tuple[np.ndarray, float, bool, dict[str, Any]]:
        if self.fallen:
            raise RuntimeError("épisode terminé")
        action = np.clip(np.asarray(action, dtype=np.float64).reshape(self.action_size), -1.0, 1.0)
        # Smooth the rate command; a servo target that jumps every 16 ms is
        # not a motor, it is a step function.
        command = 0.6 * self._prev_tau + 0.4 * action
        self._prev_tau = command
        self._last_action = action

        if self.perturbation is not None and not self._perturbation_done:
            if self.time >= float(self.perturbation.get("time", 1.5)):
                impulse = float(self.perturbation.get("impulse", 6.0))
                direction = float(self.perturbation.get("direction", 1.0))
                self.torso.apply_impulse_at_world_point(
                    (direction * impulse, 0.0),
                    (self.torso.position.x, self.torso.position.y + 0.2),
                )
                self._perturbation_done = True

        for _ in range(self.substeps):
            self._apply_torques(command)
            self.space.step(self.physics_dt)
        self.steps += 1
        self.time = self.steps * self.control_dt

        self._observe_contacts()
        self._update_joint_angles()
        if self.steps % self.vision_every == 0:
            self._update_vision()

        x = float(self.torso.position.x)
        self.max_x = max(self.max_x, x)
        self.distance = x - self.start_x
        local_height = float(self.torso.position.y) - self.ground_height(x)
        pitch = float(self.torso.angle - self._base_angle)
        self.fallen = bool(local_height < 0.52 or abs(pitch) > 1.0)
        done = self.fallen or self.steps >= self.max_steps

        forward = max(0.0, min(1.5, float(self.torso.velocity.x)))
        upright = max(0.0, math.cos(pitch))
        alive = 1.0 if local_height > 0.52 else 0.0
        # Forward progress dominates: standing still is safe but cheap, and a
        # slow shuffle must not outscore a real walk.  Alternating contacts
        # (one foot down, one foot up) reward stepping instead of sliding.
        stepping = 1.0 if self.contacts[0] != self.contacts[1] else 0.0
        # The judge is "distance without falling", so the reward must pay for
        # distance first; survival alone must not outscore a real walk.
        reward = (
            0.5 * alive
            + 3.0 * forward
            + 0.2 * upright
            + 0.2 * stepping
            - 0.02 * float(np.mean(action**2))
        )
        if self.fallen:
            # Diving forward is not walking: a fall costs more than any
            # distance gained before it, so a stable walk beats a fast stumble.
            reward -= 20.0
        self.total_reward += reward
        info = {
            "distance": self.distance,
            "height": local_height,
            "pitch": pitch,
            "contacts": list(self.contacts),
            "fallen": self.fallen,
            "time": self.time,
        }
        return self.observe(), float(reward), done, info

    # ------------------------------------------------------------------ views
    def render_geometry(self) -> dict[str, Any]:
        parts = []
        for name, part in self.parts.items():
            body = part["body"]
            parts.append(
                {
                    "name": name,
                    "x": round(float(body.position.x), 5),
                    "y": round(float(body.position.y), 5),
                    "angle": round(float(body.angle), 5),
                    "w": part["size"][0],
                    "h": part["size"][1],
                }
            )
        state: dict[str, Any] = {
            "terrain": self.terrain,
            "time": round(self.time, 4),
            "distance": round(self.distance, 4),
            "fallen": self.fallen,
            "contacts": list(self.contacts),
            "joints": [round(float(v), 4) for v in self.joint_angles],
            "parts": parts,
            "ground": [[[round(x, 4), round(y, 4)] for x, y in segment] for segment in self.ground_segments],
            "rays": self._ray_state,
            "ball_in_view": bool(any(self._ray_ball_hits)),
            "reward": round(self.total_reward, 4),
        }
        if self.box_body is not None:
            state["box"] = [round(float(v), 4) for v in self.box_body.position]
        if self.ball_body is not None:
            state["ball"] = [round(float(v), 4) for v in self.ball_body.position]
        return state

    def trace_hash(self) -> str:
        digest = hashlib.sha256()
        for part in self.parts.values():
            body = part["body"]
            digest.update(np.asarray([body.position.x, body.position.y, body.angle], dtype=np.float64).tobytes())
        return digest.hexdigest()
