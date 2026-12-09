"""Forces and balance measured from the running MuJoCo state.

The support is the convex hull of the contact points where the feet touch the
terrain.  The zero-moment point (ZMP) follows from the same contact wrenches;
the joint loads are the actuator torques.  This module only reads the engine:
the walk and the physics stay untouched.
"""

from __future__ import annotations

from typing import Any

import mujoco
import numpy as np

from .humanoid import JOINT_NAMES

ARMS = range(4, 10)
LEGS = range(10, 20)


def _hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Convex hull in the ground plane, counter-clockwise."""
    unique = sorted(set((round(x, 6), round(y, 6)) for x, y in points))
    if len(unique) <= 2:
        return unique

    def cross(o, a, b) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for point in unique:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper: list[tuple[float, float]] = []
    for point in reversed(unique):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def _margin(polygon: list[tuple[float, float]], point) -> float:
    """Signed distance to a CCW polygon: positive inside, negative outside."""
    if len(polygon) < 3:
        return 0.0
    px, py = float(point[0]), float(point[1])
    margin = float("inf")
    for index, a in enumerate(polygon):
        b = polygon[(index + 1) % len(polygon)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        length = float(np.hypot(ex, ey))
        if length < 1e-9:
            continue
        signed = (ex * (py - a[1]) - ey * (px - a[0])) / length
        margin = min(margin, signed)
    return float(margin) if np.isfinite(margin) else 0.0


def force_report(world) -> dict[str, Any]:
    """Contact forces, ZMP, support margin and joint torques for one state."""
    model = world.model
    data = world.data
    foot_geoms = {
        model.geom("foot_l_geom").id: "foot_l",
        model.geom("foot_r_geom").id: "foot_r",
    }
    terrain = set(world.terrain_geoms)
    foot_force = {"foot_l": 0.0, "foot_r": 0.0}
    points: list[tuple[float, float]] = []
    total = np.zeros(3, dtype=np.float64)
    moment = np.zeros(3, dtype=np.float64)
    for index in range(int(data.ncon)):
        contact = data.contact[index]
        pair = {int(contact.geom1), int(contact.geom2)}
        side = next((name for geom_id, name in foot_geoms.items() if geom_id in pair), None)
        if side is None or not (pair & terrain):
            continue
        local = np.zeros(6, dtype=np.float64)
        mujoco.mj_contactForce(model, data, index, local)
        frame = np.asarray(contact.frame, dtype=np.float64).reshape(3, 3)
        force = frame @ local[:3]
        torque = frame @ local[3:]
        # The returned wrench acts on the first geom; keep the reaction on the foot.
        if force[2] < 0.0:
            force = -force
            torque = -torque
        position = np.asarray(contact.pos, dtype=np.float64)
        total += force
        moment += torque + np.cross(position, force)
        foot_force[side] += float(force[2])
        points.append((float(position[0]), float(position[1])))

    pelvis = model.body("pelvis").id
    com = np.asarray(data.subtree_com[pelvis], dtype=np.float64)
    support = _hull(points) if len(points) >= 3 else []
    fz = float(total[2])
    if fz > 25.0 and len(support) >= 3:
        zmp = np.asarray([-moment[1] / fz, moment[0] / fz], dtype=np.float64)
        margin = _margin(support, zmp)
        com_margin = _margin(support, com[:2])
    else:
        zmp = com[:2].copy()
        margin = 0.0
        com_margin = 0.0

    torques = np.asarray([data.actuator_force[act] for act in world.act_ids], dtype=np.float64)
    absolute = np.abs(torques)
    peak = int(np.argmax(absolute))
    mass = float(model.body_subtreemass[pelvis])
    return {
        "mass_kg": round(mass, 2),
        "weight_n": round(mass * 9.81, 1),
        "foot_left_n": round(foot_force["foot_l"], 1),
        "foot_right_n": round(foot_force["foot_r"], 1),
        "total_n": round(foot_force["foot_l"] + foot_force["foot_r"], 1),
        "com": [round(float(v), 3) for v in com],
        "zmp": [round(float(v), 4) for v in zmp],
        "margin_m": round(float(margin), 4),
        "com_margin_m": round(float(com_margin), 4),
        "support_points": len(points),
        "polygon": [[round(float(x), 3), round(float(y), 3)] for x, y in support],
        "supported": bool(fz > 25.0 and len(support) >= 3),
        "peak_torque_nm": round(float(absolute[peak]), 1),
        "peak_joint": JOINT_NAMES[peak],
        "arm_peak_nm": round(float(absolute[list(ARMS)].max()), 1),
        "leg_peak_nm": round(float(absolute[list(LEGS)].max()), 1),
        "torques_nm": [round(float(v), 1) for v in torques],
    }
