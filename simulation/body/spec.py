"""Three local bodies, one protocol.

The biped is the measured S44 humanoid.  The arm and the quadruped are built
here as MuJoCo MJCF from boxes, capsules and spheres with our own masses,
limits and torque limits.  No mesh and no learned model enters a body.

Each body exposes the same two things:

* ``joints``: twenty actuated degrees of freedom, each with a French protocol
  name (``cheville_droite_Y``), an axis, a range and a home angle;
* ``parts``: the named segments the tracker writes and the renderer draws.

The table builder (``table.py``) needs nothing else: a body is a parameter.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Callable

from ..robot3d.humanoid import JOINT_SPECS, PART_ORDER, STANCE as BIPED_STANCE, build_xml


@dataclass(frozen=True)
class Joint:
    mujoco: str
    name: str
    part: str
    axis: str
    low: float
    high: float
    home: float
    kp: float
    kv: float
    force: float


@dataclass
class Part:
    mujoco: str
    name: str
    parent: str | None
    kind: str
    size: tuple[float, ...]
    local: tuple[float, float, float]
    mass: float
    geom_local: tuple[float, float, float] = (0.0, 0.0, 0.0)
    geom_euler: tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass
class BodySpec:
    key: str
    label: str
    family: str
    joints: list[Joint]
    parts: list[Part]
    root: str
    camera: str
    actuator_prefix: str
    scene_xml: Callable[[str], str]
    palette: dict[str, str]
    notes: str = ""
    fixed_root: bool = False

    @property
    def joint_names(self) -> list[str]:
        return [joint.name for joint in self.joints]

    @property
    def part_names(self) -> list[str]:
        return [part.name for part in self.parts]

    def joint(self, name: str) -> Joint:
        for joint in self.joints:
            if joint.name == name or joint.mujoco == name:
                return joint
        raise KeyError(f"articulation inconnue pour {self.key} : {name}")

    def part(self, name: str) -> Part:
        for part in self.parts:
            if part.name == name or part.mujoco == name:
                return part
        raise KeyError(f"segment inconnu pour {self.key} : {name}")

    def xml(self, scene: str = "flat") -> str:
        return self.scene_xml(scene)


BIPED_NAMES = {
    "pelvis": "bassin", "abdomen": "abdomen", "torso": "torse", "chest": "poitrine",
    "neck": "nuque", "head": "tete",
    "upper_arm_l": "bras_haut_gauche", "forearm_l": "avant_bras_gauche", "hand_l": "main_gauche",
    "upper_arm_r": "bras_haut_droit", "forearm_r": "avant_bras_droit", "hand_r": "main_droite",
    "thigh_l": "cuisse_gauche", "shin_l": "tibia_gauche", "foot_l": "pied_gauche",
    "thigh_r": "cuisse_droite", "shin_r": "tibia_droite", "foot_r": "pied_droite",
}
BIPED_PARENTS = {
    "abdomen": "pelvis", "torso": "pelvis", "chest": "torso", "neck": "chest", "head": "neck",
    "upper_arm_l": "chest", "forearm_l": "upper_arm_l", "hand_l": "forearm_l",
    "upper_arm_r": "chest", "forearm_r": "upper_arm_r", "hand_r": "forearm_r",
    "thigh_l": "pelvis", "shin_l": "thigh_l", "foot_l": "shin_l",
    "thigh_r": "pelvis", "shin_r": "thigh_r", "foot_r": "shin_r",
}
BIPED_KIND = {
    "pelvis": ("box", (0.135, 0.088, 0.070)), "abdomen": ("capsule", (0.105, 0.090)),
    "torso": ("box", (0.145, 0.090, 0.085)), "chest": ("box", (0.175, 0.102, 0.145)),
    "neck": ("capsule", (0.045, 0.045)), "head": ("sphere", (0.105,)),
    "upper_arm_l": ("capsule", (0.045, 0.095)), "forearm_l": ("capsule", (0.040, 0.090)),
    "hand_l": ("box", (0.035, 0.022, 0.055)),
    "upper_arm_r": ("capsule", (0.045, 0.095)), "forearm_r": ("capsule", (0.040, 0.090)),
    "hand_r": ("box", (0.035, 0.022, 0.055)),
    "thigh_l": ("capsule", (0.070, 0.120)), "shin_l": ("capsule", (0.055, 0.125)),
    "foot_l": ("box", (0.130, 0.050, 0.030)),
    "thigh_r": ("capsule", (0.070, 0.120)), "shin_r": ("capsule", (0.055, 0.125)),
    "foot_r": ("box", (0.130, 0.050, 0.030)),
}
BIPED_MASS = {
    "pelvis": 7.0, "abdomen": 4.0, "torso": 5.0, "chest": 9.0, "neck": 1.0, "head": 3.8,
    "upper_arm_l": 2.0, "forearm_l": 1.5, "hand_l": 0.4,
    "upper_arm_r": 2.0, "forearm_r": 1.5, "hand_r": 0.4,
    "thigh_l": 5.0, "shin_l": 3.5, "foot_l": 1.2,
    "thigh_r": 5.0, "shin_r": 3.5, "foot_r": 1.2,
}
BIPED_LOCAL = {
    "pelvis": (0.0, 0.0, 0.0), "abdomen": (0.0, 0.0, 0.14), "torso": (0.0, 0.0, 0.24),
    "chest": (0.0, 0.0, 0.12), "neck": (0.0, 0.0, 0.30), "head": (0.0, 0.0, 0.10),
    "upper_arm_l": (-0.205, 0.0, 0.30), "forearm_l": (0.0, 0.0, -0.28), "hand_l": (0.0, 0.0, -0.25),
    "upper_arm_r": (0.205, 0.0, 0.30), "forearm_r": (0.0, 0.0, -0.28), "hand_r": (0.0, 0.0, -0.25),
    "thigh_l": (-0.11, 0.0, -0.02), "shin_l": (0.0, 0.0, -0.38), "foot_l": (0.0, 0.0, -0.36),
    "thigh_r": (0.11, 0.0, -0.02), "shin_r": (0.0, 0.0, -0.38), "foot_r": (0.0, 0.0, -0.36),
}
# protocol joint -> (moved segment, axis letter).  The exploration must discover
# this mapping from motion; the table declares it for the human reader.
BIPED_JOINT_MAP = {
    "waist_pitch": ("taille_tangage_Y", "torse", "Y"),
    "waist_yaw": ("taille_lacet_Z", "torse", "Z"),
    "neck_pitch": ("nuque_tangage_Y", "tete", "Y"),
    "neck_yaw": ("nuque_lacet_Z", "tete", "Z"),
    "shoulder_pitch_l": ("epaule_tangage_gauche_Y", "bras_haut_gauche", "Y"),
    "shoulder_roll_l": ("epaule_roulis_gauche_X", "bras_haut_gauche", "X"),
    "elbow_pitch_l": ("coude_gauche_Y", "avant_bras_gauche", "Y"),
    "shoulder_pitch_r": ("epaule_tangage_droite_Y", "bras_haut_droit", "Y"),
    "shoulder_roll_r": ("epaule_roulis_droite_X", "bras_haut_droit", "X"),
    "elbow_pitch_r": ("coude_droite_Y", "avant_bras_droit", "Y"),
    "hip_yaw_l": ("hanche_lacet_gauche_Z", "cuisse_gauche", "Z"),
    "hip_roll_l": ("hanche_roulis_gauche_X", "cuisse_gauche", "X"),
    "hip_pitch_l": ("hanche_tangage_gauche_Y", "cuisse_gauche", "Y"),
    "knee_pitch_l": ("genou_gauche_Y", "tibia_gauche", "Y"),
    "ankle_pitch_l": ("cheville_gauche_Y", "pied_gauche", "Y"),
    "hip_yaw_r": ("hanche_lacet_droite_Z", "cuisse_droite", "Z"),
    "hip_roll_r": ("hanche_roulis_droite_X", "cuisse_droite", "X"),
    "hip_pitch_r": ("hanche_tangage_droite_Y", "cuisse_droite", "Y"),
    "knee_pitch_r": ("genou_droite_Y", "tibia_droite", "Y"),
    "ankle_pitch_r": ("cheville_droite_Y", "pied_droite", "Y"),
}


@lru_cache(maxsize=1)
def biped_spec() -> BodySpec:
    specs = {row[0]: row for row in JOINT_SPECS}
    joints = []
    for mujoco, (name, part, axis) in BIPED_JOINT_MAP.items():
        _m, _axis_text, (low, high), kp, kv, force = specs[mujoco]
        joints.append(
            Joint(
                mujoco=mujoco, name=name, part=part, axis=axis,
                low=float(low), high=float(high), home=float(BIPED_STANCE[mujoco]),
                kp=float(kp), kv=float(kv), force=float(force),
            )
        )
    from ..robot3d.world import PART_GEOM

    parts = []
    for mujoco in PART_ORDER:
        kind, size = BIPED_KIND[mujoco]
        parts.append(
            Part(
                mujoco=mujoco, name=BIPED_NAMES[mujoco],
                parent=BIPED_NAMES.get(BIPED_PARENTS.get(mujoco), None) if mujoco != "pelvis" else None,
                kind=kind, size=tuple(float(v) for v in size),
                local=BIPED_LOCAL[mujoco], mass=BIPED_MASS[mujoco],
                geom_local=tuple(float(v) for v in PART_GEOM[mujoco][2]),
            )
        )
    palette = {
        "bassin": "#8a5a2b", "abdomen": "#a86a32", "torse": "#c9803a", "poitrine": "#df9a4b",
        "nuque": "#e6b877", "tete": "#f0c98f",
        "bras_haut_gauche": "#b47a3c", "avant_bras_gauche": "#c98a45", "main_gauche": "#f0c98f",
        "bras_haut_droit": "#b47a3c", "avant_bras_droit": "#c98a45", "main_droite": "#f0c98f",
        "cuisse_gauche": "#9c6531", "tibia_gauche": "#b77a3c", "pied_gauche": "#5fd6a4",
        "cuisse_droite": "#9c6531", "tibia_droite": "#b77a3c", "pied_droite": "#5fd6a4",
    }
    return BodySpec(
        key="bipede", label="Bipède Numenia (18 segments, 20 articulations)", family="bipede",
        joints=joints, parts=parts, root="bassin", camera="head_cam", actuator_prefix="act_",
        scene_xml=lambda scene: build_xml(scene if scene in (
            "flat", "slope", "step", "box", "moving", "open", "plaza", "room", "arene") else "flat"),
        palette=palette,
        notes="MJCF S44 mesuré, 57 kg, 20 servos de position ; aucun maillage importé.",
    )


def _rgba(hex_colour: str) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return f"{r:.3f} {g:.3f} {b:.3f} 1"


def _actuator(name: str, kp: float, kv: float, force: float) -> str:
    return (
        f'<position name="act_{name}" joint="{name}" kp="{kp}" kv="{kv}" '
        f'forcerange="{-force} {force}" ctrlrange="-3 3"/>'
    )


def _universal_scene(body_xml: str, actuators: list[str], camera_xml: str) -> str:
    return f'''<mujoco model="numenia-s46">
  <compiler angle="radian" autolimits="true" coordinate="local"/>
  <option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast" cone="elliptic" impratio="6" iterations="50"/>
  <size njmax="400" nconmax="160"/>
  <visual>
    <global offwidth="640" offheight="480"/>
    <quality shadowsize="1024"/>
    <map znear="0.01" zfar="50"/>
  </visual>
  <asset>
    <texture name="sky" type="skybox" builtin="gradient" rgb1="0.22 0.32 0.42" rgb2="0.04 0.06 0.09" width="512" height="512"/>
    <texture name="grid" type="2d" builtin="checker" rgb1="0.40 0.44 0.42" rgb2="0.50 0.54 0.52" width="512" height="512"/>
    <material name="grid" texture="grid" texrepeat="12 12" reflectance="0.04"/>
    <material name="skin" rgba="0.8 0.7 0.55 1" specular="0.3" shininess="0.4"/>
  </asset>
  <worldbody>
    <light pos="2 -3 5" dir="-0.25 0.35 -1" ambient="0.28 0.28 0.28" diffuse="0.85 0.85 0.8" specular="0.25 0.25 0.25"/>
    <light pos="-2 2 3" dir="0.3 -0.3 -1" ambient="0.15 0.15 0.18" diffuse="0.35 0.35 0.4"/>
    <geom name="floor" type="plane" size="20 20 0.1" material="grid" friction="1.2 0.02 0.002" rgba="0.72 0.76 0.70 1"/>
    {body_xml}
    {camera_xml}
  </worldbody>
  <actuator>
    {" ".join(actuators)}
  </actuator>
</mujoco>'''


@lru_cache(maxsize=1)
def arm_spec() -> BodySpec:
    ankle = 0.0
    # (mujoco, protocol, part, axis, low, high, home, kp, kv, force)
    rows = [
        ("base_lacet", "base_lacet_Z", "plateau", "Z", -3.14, 3.14, 0.0, 400, 40, 180),
        ("base_tangage", "base_tangage_Y", "epaule", "Y", -1.10, 1.10, 0.0, 420, 42, 200),
        ("base_roulis", "base_roulis_X", "epaule", "X", -0.70, 0.70, 0.0, 420, 42, 200),
        ("epaule_lacet", "epaule_lacet_Z", "bras_haut", "Z", -2.40, 2.40, 0.0, 260, 26, 120),
        ("epaule_tangage", "epaule_tangage_Y", "bras_haut", "Y", -2.20, 2.20, 0.0, 300, 30, 140),
        ("epaule_roulis", "epaule_roulis_X", "bras_haut", "X", -1.40, 1.40, 0.0, 300, 30, 140),
        ("coude_tangage", "coude_tangage_Y", "avant_bras", "Y", 0.00, 2.60, 0.35, 220, 22, 100),
        ("coude_roulis", "coude_roulis_X", "avant_bras", "X", -1.20, 1.20, 0.0, 180, 18, 80),
        ("coude_lacet", "coude_lacet_Z", "avant_bras", "Z", -1.50, 1.50, 0.0, 180, 18, 80),
        ("poignet_tangage", "poignet_tangage_Y", "poignet", "Y", -1.50, 1.50, 0.0, 80, 8, 35),
        ("poignet_roulis", "poignet_roulis_X", "poignet", "X", -1.50, 1.50, 0.0, 80, 8, 35),
        ("poignet_lacet", "poignet_lacet_Z", "poignet", "Z", -1.50, 1.50, 0.0, 80, 8, 35),
    ]
    fingers = []
    for index, (dx, dy) in enumerate(((-0.035, 0.030), (-0.012, 0.034), (0.012, 0.034), (0.035, 0.030)), start=1):
        for rank in (1, 2):
            name = f"doigt{index}_{rank}"
            fingers.append((name, f"doigt{index}_phalange{rank}_Y", f"doigt{index}_phalange{rank}", "Y", 0.0, 1.30, 0.0, 20, 2, 6))
    for row in fingers:
        rows.append(row)
    joints = [Joint(*row) for row in rows]
    parts = [
        Part("socle", "socle", None, "cylinder", (0.10, 0.10), (0.0, 0.0, 0.0), 4.0),
        Part("plateau", "plateau", "socle", "cylinder", (0.09, 0.04), (0.0, 0.0, 0.10), 2.0),
        Part("epaule", "epaule", "plateau", "sphere", (0.08,), (0.0, 0.0, 0.10), 1.4),
        Part("bras_haut", "bras_haut", "epaule", "capsule", (0.055, 0.13), (0.0, 0.0, 0.06), 2.0),
        Part("avant_bras", "avant_bras", "bras_haut", "capsule", (0.045, 0.10), (0.0, 0.0, 0.32), 1.2),
        Part("poignet", "poignet", "avant_bras", "sphere", (0.05,), (0.0, 0.0, 0.28), 0.5),
        Part("paume", "paume", "poignet", "box", (0.050, 0.040, 0.050), (0.0, 0.0, 0.10), 0.4),
    ]
    for index, (dx, dy) in enumerate(((-0.035, 0.030), (-0.012, 0.034), (0.012, 0.034), (0.035, 0.030)), start=1):
        parts.append(Part(f"doigt{index}_phalange1", f"doigt{index}_phalange1", "paume", "box", (0.012, 0.012, 0.030), (dx, dy, 0.060), 0.05))
        parts.append(Part(f"doigt{index}_phalange2", f"doigt{index}_phalange2", f"doigt{index}_phalange1", "box", (0.010, 0.010, 0.024), (0.0, 0.0, 0.045), 0.04))
    arm_geom_local = {
        "socle": (0.0, 0.0, 0.05), "plateau": (0.0, 0.0, 0.03), "epaule": (0.0, 0.0, 0.02),
        "bras_haut": (0.0, 0.0, 0.13), "avant_bras": (0.0, 0.0, 0.10), "poignet": (0.0, 0.0, 0.0),
        "paume": (0.0, 0.0, 0.02),
    }
    for part in parts:
        if part.name in arm_geom_local:
            part.geom_local = arm_geom_local[part.name]
        elif "phalange1" in part.name:
            part.geom_local = (0.0, 0.0, 0.020)
        elif "phalange2" in part.name:
            part.geom_local = (0.0, 0.0, 0.018)
    acts = [_actuator(j.mujoco, j.kp, j.kv, j.force) for j in joints]
    fingers_xml = ""
    for index, (dx, dy) in enumerate(((-0.035, 0.030), (-0.012, 0.034), (0.012, 0.034), (0.035, 0.030)), start=1):
        fingers_xml += f'''
        <body name="doigt{index}_phalange1" pos="{dx} {dy} 0.060">
          <joint name="doigt{index}_1" axis="0 1 0" range="0 1.30"/>
          <geom type="box" size="0.012 0.012 0.030" pos="0 0 0.020" mass="0.05" rgba="0.95 0.75 0.42 1"/>
          <body name="doigt{index}_phalange2" pos="0 0 0.045">
            <joint name="doigt{index}_2" axis="0 1 0" range="0 1.30"/>
            <geom type="box" size="0.010 0.010 0.024" pos="0 0 0.018" mass="0.04" rgba="0.88 0.68 0.38 1"/>
          </body>
        </body>'''
    body_xml = f'''
    <body name="socle" pos="0 0 0">
      <geom name="socle_geom" type="cylinder" size="0.10 0.05" pos="0 0 0.05" mass="4.0" rgba="0.32 0.34 0.36 1"/>
      <body name="plateau" pos="0 0 0.10">
        <joint name="base_lacet" axis="0 0 1" range="-3.14 3.14"/>
        <geom name="plateau_geom" type="cylinder" size="0.09 0.03" pos="0 0 0.03" mass="2.0" rgba="0.46 0.47 0.48 1"/>
        <body name="epaule" pos="0 0 0.10">
          <joint name="base_tangage" axis="0 1 0" range="-1.10 1.10"/>
          <joint name="base_roulis" axis="1 0 0" range="-0.70 0.70"/>
          <geom name="epaule_geom" type="sphere" size="0.08" pos="0 0 0.02" mass="1.4" rgba="0.72 0.55 0.28 1"/>
          <body name="bras_haut" pos="0 0 0.06">
            <joint name="epaule_lacet" axis="0 0 1" range="-2.40 2.40"/>
            <joint name="epaule_tangage" axis="0 1 0" range="-2.20 2.20"/>
            <joint name="epaule_roulis" axis="1 0 0" range="-1.40 1.40"/>
            <geom name="bras_haut_geom" type="capsule" size="0.055 0.13" pos="0 0 0.13" mass="2.0" rgba="0.85 0.62 0.30 1"/>
            <body name="avant_bras" pos="0 0 0.32">
              <joint name="coude_tangage" axis="0 1 0" range="0 2.60"/>
              <joint name="coude_roulis" axis="1 0 0" range="-1.20 1.20"/>
              <joint name="coude_lacet" axis="0 0 1" range="-1.50 1.50"/>
              <geom name="avant_bras_geom" type="capsule" size="0.045 0.10" pos="0 0 0.10" mass="1.2" rgba="0.93 0.70 0.36 1"/>
              <body name="poignet" pos="0 0 0.28">
                <joint name="poignet_tangage" axis="0 1 0" range="-1.50 1.50"/>
                <joint name="poignet_roulis" axis="1 0 0" range="-1.50 1.50"/>
                <joint name="poignet_lacet" axis="0 0 1" range="-1.50 1.50"/>
                <geom name="poignet_geom" type="sphere" size="0.05" mass="0.5" rgba="0.75 0.58 0.30 1"/>
                <body name="paume" pos="0 0 0.10">
                  <geom name="paume_geom" type="box" size="0.050 0.040 0.050" pos="0 0 0.02" mass="0.4" rgba="0.90 0.68 0.36 1"/>
                  <site name="bout" pos="0 0 0.08" size="0.01"/>
                  {fingers_xml}
                </body>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>'''
    camera = '<camera name="head_cam" pos="0.55 0 0.55" xyaxes="0 -1 0 0 0 1" fovy="70"/>'
    palette = {
        "socle": "#4a4e52", "plateau": "#6a6e72", "epaule": "#b08a46",
        "bras_haut": "#d99a4e", "avant_bras": "#eeae5c", "poignet": "#c8964e", "paume": "#f2c078",
        **{f"doigt{i}_phalange{r}": "#f7d39a" for i in range(1, 5) for r in (1, 2)},
    }
    return BodySpec(
        key="bras", label="Bras articulé (3 segments, 4 doigts, 20 articulations)",
        family="bras", joints=joints, parts=parts, root="socle", camera="head_cam",
        actuator_prefix="act_", scene_xml=lambda scene: _universal_scene(body_xml, acts, camera),
        palette=palette, fixed_root=True,
        notes="Construction locale : socle fixe, 3 segments, poignet 3 axes, 4 doigts à 2 phalanges.",
    )


@lru_cache(maxsize=1)
def quadruped_spec() -> BodySpec:
    rows = []
    labels = {
        "avant_gauche": (0.40, 0.26), "avant_droit": (0.40, -0.26),
        "arriere_gauche": (-0.40, 0.26), "arriere_droit": (-0.40, -0.26),
    }
    for leg, (x, y) in labels.items():
        rows.extend([
            (f"hanche_lacet_{leg}", f"hanche_lacet_{leg}_Z", f"hanche_{leg}", "Z", -0.55, 0.55, 0.0, 280, 28, 130),
            (f"hanche_tangage_{leg}", f"hanche_tangage_{leg}_Y", f"cuisse_{leg}", "Y", -0.90, 0.60, -0.30, 520, 52, 320),
            (f"genou_{leg}", f"genou_{leg}_Y", f"tibia_{leg}", "Y", 0.0, 1.10, 0.60, 520, 52, 320),
            (f"cheville_{leg}", f"cheville_{leg}_Y", f"pied_{leg}", "Y", -0.60, 0.60, -0.30, 240, 24, 120),
        ])
    rows.extend([
        ("cou_tangage", "cou_tangage_Y", "cou", "Y", -0.70, 0.70, 0.0, 60, 6, 25),
        ("tete_lacet", "tete_lacet_Z", "tete", "Z", -1.20, 1.20, 0.0, 40, 4, 15),
        ("queue_lacet", "queue_lacet_Z", "queue1", "Z", -0.80, 0.80, 0.0, 25, 2.5, 10),
        ("queue_tangage", "queue_tangage_Y", "queue2", "Y", -0.70, 0.70, 0.0, 25, 2.5, 10),
    ])
    joints = [Joint(*row) for row in rows]
    parts = [
        Part("tronc", "tronc", None, "box", (0.34, 0.22, 0.10), (0.0, 0.0, 0.44), 8.0),
        Part("cou", "cou", "tronc", "box", (0.08, 0.07, 0.07), (0.38, 0.0, 0.05), 0.7),
        Part("tete", "tete", "cou", "sphere", (0.10,), (0.16, 0.0, 0.02), 0.8),
        Part("queue1", "queue1", "tronc", "box", (0.03, 0.03, 0.10), (-0.36, 0.0, 0.04), 0.25),
        Part("queue2", "queue2", "queue1", "box", (0.025, 0.025, 0.08), (-0.20, 0.0, 0.0), 0.15),
    ]
    legs_xml = ""
    for leg, (x, y) in labels.items():
        parts.extend([
            Part(f"hanche_{leg}", f"hanche_{leg}", "tronc", "sphere", (0.045,), (x, y, 0.0), 0.35),
            Part(f"cuisse_{leg}", f"cuisse_{leg}", f"hanche_{leg}", "capsule", (0.040, 0.10), (0.0, 0.0, 0.0), 0.45),
            Part(f"tibia_{leg}", f"tibia_{leg}", f"cuisse_{leg}", "capsule", (0.035, 0.09), (0.0, 0.0, -0.20), 0.35),
            Part(f"pied_{leg}", f"pied_{leg}", f"tibia_{leg}", "box", (0.060, 0.050, 0.025), (0.0, 0.0, -0.18), 0.20),
        ])
        legs_xml += f'''
      <body name="hanche_{leg}" pos="{x} {y} 0">
        <joint name="hanche_lacet_{leg}" axis="0 0 1" range="-0.55 0.55"/>
        <geom type="sphere" size="0.045" mass="0.35" rgba="0.42 0.44 0.46 1"/>
        <body name="cuisse_{leg}" pos="0 0 0">
          <joint name="hanche_tangage_{leg}" axis="0 1 0" range="-0.90 0.60"/>
          <geom type="capsule" size="0.040 0.10" pos="0 0 -0.10" mass="0.45" rgba="0.72 0.55 0.28 1"/>
          <body name="tibia_{leg}" pos="0 0 -0.20">
            <joint name="genou_{leg}" axis="0 1 0" range="0 1.10"/>
            <geom type="capsule" size="0.035 0.09" pos="0 0 -0.09" mass="0.35" rgba="0.86 0.64 0.32 1"/>
            <body name="pied_{leg}" pos="0 0 -0.18">
              <joint name="cheville_{leg}" axis="0 1 0" range="-0.60 0.60"/>
              <geom type="box" size="0.060 0.050 0.025" pos="0 0 -0.025" mass="0.20" rgba="0.30 0.32 0.34 1"/>
            </body>
          </body>
        </body>
      </body>'''
    body_xml = f'''
    <body name="tronc" pos="0 0 0.44">
      <freejoint name="root"/>
      <geom name="tronc_geom" type="box" size="0.34 0.20 0.10" mass="8.0" rgba="0.78 0.58 0.30 1"/>
      <body name="cou" pos="0.38 0 0.05">
        <joint name="cou_tangage" axis="0 1 0" range="-0.70 0.70"/>
        <geom name="cou_geom" type="box" size="0.08 0.07 0.07" pos="0.04 0 0.02" mass="0.7" rgba="0.88 0.66 0.34 1"/>
        <body name="tete" pos="0.16 0 0.02">
          <joint name="tete_lacet" axis="0 0 1" range="-1.20 1.20"/>
          <geom name="tete_geom" type="sphere" size="0.10" mass="0.8" rgba="0.96 0.78 0.44 1"/>
          <camera name="head_cam" pos="0.07 0 0.03" xyaxes="0 -1 0 0 0 1" fovy="70"/>
        </body>
      </body>
      <body name="queue1" pos="-0.36 0 0.04">
        <joint name="queue_lacet" axis="0 0 1" range="-0.80 0.80"/>
        <geom name="queue1_geom" type="box" size="0.03 0.03 0.10" pos="-0.10 0 0" mass="0.25" rgba="0.62 0.45 0.24 1"/>
        <body name="queue2" pos="-0.20 0 0">
          <joint name="queue_tangage" axis="0 1 0" range="-0.70 0.70"/>
          <geom name="queue2_geom" type="box" size="0.025 0.025 0.08" pos="-0.08 0 0" mass="0.15" rgba="0.55 0.40 0.22 1"/>
        </body>
      </body>
      {legs_xml}
    </body>'''
    quad_geom_local = {
        "tronc": (0.0, 0.0, 0.0), "cou": (0.04, 0.0, 0.02), "tete": (0.0, 0.0, 0.0),
        "queue1": (-0.10, 0.0, 0.0), "queue2": (-0.08, 0.0, 0.0),
    }
    for part in parts:
        if part.name in quad_geom_local:
            part.geom_local = quad_geom_local[part.name]
        elif part.name.startswith("cuisse_"):
            part.geom_local = (0.0, 0.0, -0.10)
        elif part.name.startswith("tibia_"):
            part.geom_local = (0.0, 0.0, -0.09)
        elif part.name.startswith("pied_"):
            part.geom_local = (0.0, 0.0, -0.025)
        elif part.name.startswith("hanche_"):
            part.geom_local = (0.0, 0.0, 0.0)
    acts = [_actuator(j.mujoco, j.kp, j.kv, j.force) for j in joints]
    palette = {
        "tronc": "#c98a45", "cou": "#dda05a", "tete": "#f0c078",
        "queue1": "#a87038", "queue2": "#96612f",
        **{
            f"{piece}_{leg}": colour
            for leg in labels
            for piece, colour in (("hanche", "#6d6f72"), ("cuisse", "#b87c3e"), ("tibia", "#d6994f"), ("pied", "#4c4e50"))
        },
    }
    return BodySpec(
        key="quadrupede", label="Quadrupède simple (4 pattes, 20 articulations)",
        family="quadrupede", joints=joints, parts=parts, root="tronc", camera="head_cam",
        actuator_prefix="act_", scene_xml=lambda scene: _universal_scene(body_xml, acts, ""),
        palette=palette,
        notes="Construction locale : tronc, 4 pattes à 4 axes, cou 2 axes, queue 2 axes.",
    )


BODIES = {spec.key: spec for spec in (biped_spec(), arm_spec(), quadruped_spec())}
BODY_ORDER = ("bipede", "bras", "quadrupede")


def body_spec(key: str) -> BodySpec:
    if key not in BODIES:
        raise KeyError(f"corps inconnu : {key}")
    return BODIES[key]


# The style is a palette, not a body: changing it never touches the table, the
# joints or the matter.  Two documented palettes ship with S46.
STYLES = {
    "ambre": {"name": "Ambre", "sky": "#1a2a3a", "ground": "#65705f", "light": "#ffd9a0"},
    "ardoise": {"name": "Ardoise", "sky": "#141b24", "ground": "#59616b", "light": "#cfe4ff"},
}


def styled_palette(spec: BodySpec, style: str = "ambre") -> dict[str, str]:
    """A pure recolour of the same geometry: no vertex, mass or joint changes."""
    if style not in STYLES:
        raise KeyError(f"style inconnu : {style}")
    if style == "ambre":
        return dict(spec.palette)
    # Ardoise: same geometry, a cool material set.  Deterministic, documented.
    return {
        name: "#6f8aa8" if index % 3 == 0 else ("#8ea6c0" if index % 3 == 1 else "#b9c9dc")
        for index, name in enumerate(spec.palette)
    }
