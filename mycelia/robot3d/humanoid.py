"""L'humanoïde 3D paramétrique de S42 — de la géométrie, pas une IA.

The body is generated locally as MuJoCo MJCF: boxes, capsules and spheres with
our own masses, lengths, joint limits and torque limits.  No mesh, no learned
model, no downloaded asset enters this file.  Twenty actuated joints plus a
free root: torso, head, two arms, two legs.

MuJoCo is a neutral physics engine (like Pymunk in S41).  PyBullet has no
Windows/Python 3.12 wheel on this machine and no MSVC compiler, so the 3D
engine is MuJoCo; the substitution is published in the verdict.

The camera lives in the head and looks forward (+x).  ``build_xml`` also builds
the named, reproducible scenes: flat, slope, step, box, moving.
"""

from __future__ import annotations

import math

SCENES = ("flat", "slope", "step", "box", "moving")
RAMP_ANGLE = 0.14  # 8.021 degrees, the same slope as S41
STEP_HEIGHT = 0.07
STEP_START = 1.4
STEP_END = 1.75

# Joint order is the action order.  Parent, axis, range, servo gains and
# torque limit are ours; they are geometry and actuation, not a learned model.
JOINT_SPECS = [
    ("waist_pitch", "0 1 0", (-0.50, 0.50), 320.0, 32.0, 140.0),
    ("waist_yaw", "0 0 1", (-0.70, 0.70), 220.0, 22.0, 90.0),
    ("neck_pitch", "0 1 0", (-0.45, 0.45), 60.0, 6.0, 25.0),
    ("neck_yaw", "0 0 1", (-0.80, 0.80), 40.0, 4.0, 15.0),
    ("shoulder_pitch_l", "0 1 0", (-2.00, 1.10), 90.0, 9.0, 55.0),
    ("shoulder_roll_l", "1 0 0", (-1.30, 0.45), 80.0, 8.0, 50.0),
    ("elbow_pitch_l", "0 1 0", (-2.20, 0.05), 55.0, 5.5, 32.0),
    ("shoulder_pitch_r", "0 1 0", (-2.00, 1.10), 90.0, 9.0, 55.0),
    ("shoulder_roll_r", "1 0 0", (-0.45, 1.30), 80.0, 8.0, 50.0),
    ("elbow_pitch_r", "0 1 0", (-2.20, 0.05), 55.0, 5.5, 32.0),
    ("hip_yaw_l", "0 0 1", (-0.50, 0.50), 240.0, 24.0, 150.0),
    ("hip_roll_l", "1 0 0", (-0.40, 0.40), 320.0, 32.0, 170.0),
    ("hip_pitch_l", "0 1 0", (-1.20, 0.65), 420.0, 42.0, 190.0),
    ("knee_pitch_l", "0 1 0", (0.00, 2.20), 380.0, 38.0, 210.0),
    ("ankle_pitch_l", "0 1 0", (-0.65, 0.65), 180.0, 18.0, 110.0),
    ("hip_yaw_r", "0 0 1", (-0.50, 0.50), 240.0, 24.0, 150.0),
    ("hip_roll_r", "1 0 0", (-0.40, 0.40), 320.0, 32.0, 170.0),
    ("hip_pitch_r", "0 1 0", (-1.20, 0.65), 420.0, 42.0, 190.0),
    ("knee_pitch_r", "0 1 0", (0.00, 2.20), 380.0, 38.0, 210.0),
    ("ankle_pitch_r", "0 1 0", (-0.65, 0.65), 180.0, 18.0, 110.0),
]
JOINT_NAMES = [spec[0] for spec in JOINT_SPECS]

# A slightly bent stance keeps the knees out of their singularity and puts the
# feet flat.  The ankle cancels hip+knee so the sole stays parallel to the
# ground.  This is the spawn pose; holding it is not a learned skill.
STANCE = {name: 0.0 for name in JOINT_NAMES}
for side, sign in (("l", -1.0), ("r", 1.0)):
    STANCE[f"shoulder_roll_{side}"] = 0.08 * sign
    STANCE[f"elbow_pitch_{side}"] = -0.15
    STANCE[f"hip_pitch_{side}"] = -0.06
    STANCE[f"knee_pitch_{side}"] = 0.12
    STANCE[f"ankle_pitch_{side}"] = -0.06

ACTION_SCALE = 0.55  # action 1.0 asks for 0.55 rad beyond the stance

PART_ORDER = [
    "pelvis", "torso", "head",
    "upper_arm_l", "forearm_l", "upper_arm_r", "forearm_r",
    "thigh_l", "shin_l", "foot_l", "thigh_r", "shin_r", "foot_r",
]
PART_COLOURS = {
    "pelvis": "#4d7fb3", "torso": "#6da0d8", "head": "#d8b58f",
    "upper_arm_l": "#9fb4c9", "forearm_l": "#9fb4c9",
    "upper_arm_r": "#9fb4c9", "forearm_r": "#9fb4c9",
    "thigh_l": "#8aa6c2", "shin_l": "#8aa6c2",
    "thigh_r": "#8aa6c2", "shin_r": "#8aa6c2",
    "foot_l": "#70e0a8", "foot_r": "#70e0a8",
}


def _geom(body: str, kind: str, size: str, pos: str, mass: float, colour: str) -> str:
    return (
        f'<geom name="{body}_geom" type="{kind}" size="{size}" pos="{pos}" '
        f'mass="{mass}" rgba="{_rgba(colour)}" material="skin"/>'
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


def _arm(side: str, sign: float) -> str:
    return f'''
      <body name="upper_arm_{side}" pos="{0.205 * sign} 0 0.31">
        <joint name="shoulder_pitch_{side}" axis="0 1 0" range="-2.00 1.10"/>
        <joint name="shoulder_roll_{side}" axis="1 0 0" range="{'-1.30 0.45' if side == 'l' else '-0.45 1.30'}"/>
        {_geom(f'upper_arm_{side}', 'capsule', '0.045 0.095', '0 0 -0.14', 2.0, PART_COLOURS[f'upper_arm_{side}'])}
        <body name="forearm_{side}" pos="0 0 -0.28">
          <joint name="elbow_pitch_{side}" axis="0 1 0" range="-2.20 0.05"/>
          {_geom(f'forearm_{side}', 'capsule', '0.040 0.090', '0 0 -0.13', 1.5, PART_COLOURS[f'forearm_{side}'])}
        </body>
      </body>'''


def _leg(side: str, sign: float) -> str:
    return f'''
      <body name="thigh_{side}" pos="{0.11 * sign} 0 -0.02">
        <joint name="hip_yaw_{side}" axis="0 0 1" range="-0.50 0.50"/>
        <joint name="hip_roll_{side}" axis="1 0 0" range="-0.40 0.40"/>
        <joint name="hip_pitch_{side}" axis="0 1 0" range="-1.20 0.65"/>
        {_geom(f'thigh_{side}', 'capsule', '0.070 0.120', '0 0 -0.19', 5.0, PART_COLOURS[f'thigh_{side}'])}
        <body name="shin_{side}" pos="0 0 -0.38">
          <joint name="knee_pitch_{side}" axis="0 1 0" range="0.00 2.20"/>
          {_geom(f'shin_{side}', 'capsule', '0.055 0.125', '0 0 -0.18', 3.5, PART_COLOURS[f'shin_{side}'])}
          <body name="foot_{side}" pos="0 0 -0.36">
            <joint name="ankle_pitch_{side}" axis="0 1 0" range="-0.65 0.65"/>
            {_geom(f'foot_{side}', 'box', '0.130 0.050 0.030', '0.04 0 -0.03', 1.2, PART_COLOURS[f'foot_{side}'])}
          </body>
        </body>
      </body>'''


def _scene_geoms(scene: str, *, ball_collides: bool, ball_static: bool) -> str:
    if scene not in SCENES:
        raise ValueError(f"scène inconnue : {scene}")
    if scene == "slope":
        a = RAMP_ANGLE
        centre_z = 4.0 * math.tan(a) - 0.1 / math.cos(a)
        terrain = (
            f'<geom name="catch" type="plane" pos="0 0 -2" size="30 30 0.1" rgba="0.12 0.14 0.13 1"/>'
            f'<geom name="ramp" type="box" size="6 2.5 0.1" pos="4 0 {centre_z:.6f}" '
            f'euler="0 {-a:.6f} 0" material="grid" friction="1.2 0.02 0.002" rgba="0.32 0.38 0.35 1"/>'
        )
    else:
        terrain = '<geom name="floor" type="plane" size="30 30 0.1" material="grid" friction="1.2 0.02 0.002" rgba="1 1 1 1"/>'
    if scene == "step":
        terrain += (
            f'<geom name="step" type="box" size="{(STEP_END - STEP_START) / 2:.4f} 1.5 {STEP_HEIGHT / 2:.4f}" '
            f'pos="{(STEP_START + STEP_END) / 2:.4f} 0 {STEP_HEIGHT / 2:.4f}" material="grid" '
            f'rgba="0.45 0.40 0.32 1" friction="1.2 0.02 0.002"/>'
        )
    if scene == "box":
        terrain += (
            '<body name="pushbox" pos="1.6 0 0.175"><freejoint name="pushbox_joint"/>'
            '<geom name="pushbox_geom" type="box" size="0.175 0.175 0.175" mass="2.0" '
            'rgba="0.78 0.52 0.28 1" friction="0.9 0.02 0.002"/></body>'
        )
    if scene == "moving":
        contype = 1 if ball_collides else 0
        vx = 0.0 if ball_static else -0.9
        vy = 0.0 if ball_static else -0.9
        terrain += (
            f'<body name="ball" pos="2.8 1.4 1.15" gravcomp="1"><freejoint name="ball_joint"/>'
            f'<geom name="ball_geom" type="sphere" size="0.20" mass="1.0" rgba="0.98 0.82 0.25 1" '
            f'contype="{contype}" conaffinity="{contype}" friction="0.2 0.01 0.001"/>'
            f'<camera name="ball_cam" pos="0 0 0" xyaxes="0 -1 0 0 0 1"/></body>'
        )
    return terrain


def build_xml(
    scene: str = "flat",
    *,
    ball_collides: bool = False,
    ball_static: bool = False,
) -> str:
    """The whole model: neutral physics, our geometry, one head camera."""
    actuators = "\n    ".join(
        _actuator(name, kp, kv, force) for name, _axis, _range, kp, kv, force in JOINT_SPECS
    )
    terrain = _scene_geoms(scene, ball_collides=ball_collides, ball_static=ball_static)
    return f'''<mujoco model="numenia-s42-humanoid">
  <compiler angle="radian" autolimits="true" coordinate="local"/>
  <option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast" cone="elliptic" impratio="10" iterations="50"/>
  <size njmax="600" nconmax="240"/>
  <visual>
    <global offwidth="640" offheight="480"/>
    <quality shadowsize="1024"/>
    <map znear="0.01" zfar="50"/>
    <headlight ambient="0.45 0.45 0.45" diffuse="0.55 0.55 0.55" specular="0.10 0.10 0.10"/>
  </visual>
  <asset>
    <texture name="sky" type="skybox" builtin="gradient" rgb1="0.22 0.32 0.42" rgb2="0.04 0.06 0.09" width="512" height="512"/>
    <texture name="grid" type="2d" builtin="checker" rgb1="0.42 0.46 0.44" rgb2="0.52 0.56 0.54" width="512" height="512"/>
    <material name="grid" texture="grid" texrepeat="10 10" reflectance="0.04"/>
    <material name="skin" rgba="0.7 0.75 0.8 1" specular="0.25" shininess="0.4"/>
  </asset>
  <worldbody>
    <light pos="2 -3 5" dir="-0.25 0.35 -1" ambient="0.25 0.25 0.25" diffuse="0.85 0.85 0.8" specular="0.25 0.25 0.25"/>
    <light pos="-2 2 3" dir="0.3 -0.3 -1" ambient="0.15 0.15 0.18" diffuse="0.35 0.35 0.4"/>
    {terrain}
    <body name="pelvis" pos="0 0 0.82">
      <freejoint name="root"/>
      {_geom('pelvis', 'box', '0.140 0.090 0.080', '0 0 0', 8.0, PART_COLOURS['pelvis'])}
      <body name="torso" pos="0 0 0.22">
        <joint name="waist_pitch" axis="0 1 0" range="-0.50 0.50"/>
        <joint name="waist_yaw" axis="0 0 1" range="-0.70 0.70"/>
        {_geom('torso', 'box', '0.170 0.100 0.190', '0 0 0.12', 12.0, PART_COLOURS['torso'])}
        <body name="head" pos="0 0 0.36">
          <joint name="neck_pitch" axis="0 1 0" range="-0.45 0.45"/>
          <joint name="neck_yaw" axis="0 0 1" range="-0.80 0.80"/>
          {_geom('head', 'sphere', '0.110', '0 0 0.11', 4.0, PART_COLOURS['head'])}
          <camera name="head_cam" pos="0 0 0.14" xyaxes="0 -1 0 0 0 1" fovy="70"/>
        </body>
        {_arm('l', -1.0)}
        {_arm('r', 1.0)}
      </body>
      {_leg('l', -1.0)}
      {_leg('r', 1.0)}
    </body>
  </worldbody>
  <actuator>
    {actuators}
  </actuator>
</mujoco>'''


def terrain_height(scene: str, x: float) -> float:
    """Ground height under a point, for spawn, falls and the live page."""
    if scene == "slope":
        return x * math.tan(RAMP_ANGLE)
    if scene == "step" and STEP_START <= x <= STEP_END:
        return STEP_HEIGHT
    return 0.0


def scene_description(scene: str) -> dict:
    return {
        "name": scene,
        "ramp_angle_deg": round(math.degrees(RAMP_ANGLE), 4) if scene == "slope" else 0.0,
        "step_height_m": STEP_HEIGHT if scene == "step" else 0.0,
        "box_mass_kg": 2.0 if scene == "box" else 0.0,
        "moving_ball": scene == "moving",
    }