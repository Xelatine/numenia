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
from functools import lru_cache

import mujoco

SCENES = ("flat", "slope", "step", "box", "moving", "open", "plaza", "room")
ROOM_HALF = 3.0          # S43: the closed white room is 6 x 6 m
ROOM_HEIGHT = 2.8
ROOM_WALL = 0.06
AVATAR_START = (2.2, 0.0)
AVATAR_JOINTS = (
    "avatar_shoulder_l", "avatar_shoulder_fwd_l", "avatar_elbow_l",
    "avatar_shoulder_r", "avatar_shoulder_fwd_r", "avatar_elbow_r",
    "avatar_hip_l", "avatar_knee_l", "avatar_hip_r", "avatar_knee_r",
)
AVATAR_DARK = "#1d262e"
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
    ("hip_pitch_l", "0 1 0", (-0.85, 0.50), 420.0, 42.0, 190.0),
    ("knee_pitch_l", "0 1 0", (0.00, 1.75), 380.0, 38.0, 210.0),
    ("ankle_pitch_l", "0 1 0", (-0.65, 0.65), 180.0, 18.0, 110.0),
    ("hip_yaw_r", "0 0 1", (-0.50, 0.50), 240.0, 24.0, 150.0),
    ("hip_roll_r", "1 0 0", (-0.40, 0.40), 320.0, 32.0, 170.0),
    ("hip_pitch_r", "0 1 0", (-0.85, 0.50), 420.0, 42.0, 190.0),
    ("knee_pitch_r", "0 1 0", (0.00, 1.75), 380.0, 38.0, 210.0),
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
    "pelvis", "abdomen", "torso", "chest", "neck", "head",
    "upper_arm_l", "forearm_l", "hand_l", "upper_arm_r", "forearm_r", "hand_r",
    "thigh_l", "shin_l", "foot_l", "thigh_r", "shin_r", "foot_r",
]
PART_COLOURS = {
    "pelvis": "#4d7fb3", "abdomen": "#5f86b4", "torso": "#6da0d8",
    "chest": "#7aa9dd", "neck": "#c9a47e", "head": "#d8b58f",
    "upper_arm_l": "#9fb4c9", "forearm_l": "#9fb4c9", "hand_l": "#c9a47e",
    "upper_arm_r": "#9fb4c9", "forearm_r": "#9fb4c9", "hand_r": "#c9a47e",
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


def _range(name: str) -> str:
    low, high = next(spec[2] for spec in JOINT_SPECS if spec[0] == name)
    return f"{low:.2f} {high:.2f}"


def _arm(side: str, sign: float) -> str:
    return f'''
      <body name="upper_arm_{side}" pos="{0.205 * sign} 0 0.30">
        <joint name="shoulder_pitch_{side}" axis="0 1 0" range="{_range(f'shoulder_pitch_{side}')}"/>
        <joint name="shoulder_roll_{side}" axis="1 0 0" range="{_range(f'shoulder_roll_{side}')}"/>
        {_geom(f'upper_arm_{side}', 'capsule', '0.045 0.095', '0 0 -0.14', 2.0, PART_COLOURS[f'upper_arm_{side}'])}
        <body name="forearm_{side}" pos="0 0 -0.28">
          <joint name="elbow_pitch_{side}" axis="0 1 0" range="{_range(f'elbow_pitch_{side}')}"/>
          {_geom(f'forearm_{side}', 'capsule', '0.040 0.090', '0 0 -0.13', 1.5, PART_COLOURS[f'forearm_{side}'])}
          <body name="hand_{side}" pos="0 0 -0.25">
            {_geom(f'hand_{side}', 'box', '0.035 0.022 0.055', '0 0 -0.02', 0.4, PART_COLOURS[f'hand_{side}'])}
          </body>
        </body>
      </body>'''


def _leg(side: str, sign: float) -> str:
    return f'''
      <body name="thigh_{side}" pos="{0.11 * sign} 0 -0.02">
        <joint name="hip_yaw_{side}" axis="0 0 1" range="{_range(f'hip_yaw_{side}')}"/>
        <joint name="hip_roll_{side}" axis="1 0 0" range="{_range(f'hip_roll_{side}')}"/>
        <joint name="hip_pitch_{side}" axis="0 1 0" range="{_range(f'hip_pitch_{side}')}"/>
        {_geom(f'thigh_{side}', 'capsule', '0.070 0.120', '0 0 -0.19', 5.0, PART_COLOURS[f'thigh_{side}'])}
        <body name="shin_{side}" pos="0 0 -0.38">
          <joint name="knee_pitch_{side}" axis="0 1 0" range="{_range(f'knee_pitch_{side}')}"/>
          {_geom(f'shin_{side}', 'capsule', '0.055 0.125', '0 0 -0.18', 3.5, PART_COLOURS[f'shin_{side}'])}
          <body name="foot_{side}" pos="0 0 -0.36">
            <joint name="ankle_pitch_{side}" axis="0 1 0" range="{_range(f'ankle_pitch_{side}')}"/>
            {_geom(f'foot_{side}', 'box', '0.130 0.050 0.030', '0.04 0 -0.03', 1.2, PART_COLOURS[f'foot_{side}'])}
          </body>
        </body>
      </body>'''


def _avatar() -> str:
    """The commander's body: a simple dark figure on a mocap root.

    It is deliberately dark: the room is uniform white, so the head camera sees
    a high-contrast silhouette.  The root is kinematic (mocap), the four arm
    joints are real position servos, so a demonstrated gesture is measurable.
    The avatar does not collide (contype/conaffinity 0): it is a presence the
    robot perceives, not a force that can knock it over.  That limit is
    published in the S43 verdict.
    """
    colour = _rgba(AVATAR_DARK)
    ghost = f'rgba="{colour}" contype="0" conaffinity="0"'
    def arm(side: str, sign: float) -> str:
        lateral = "-2.60 0.35" if side == "l" else "-0.35 2.60"
        return f'''
      <body name="avatar_arm_{side}" pos="{0.24 * sign} 0 1.40">
        <joint name="avatar_shoulder_{side}" axis="1 0 0" range="{lateral}"/>
        <joint name="avatar_shoulder_fwd_{side}" axis="0 1 0" range="-1.60 0.50"/>
        <geom name="avatar_upper_arm_{side}" type="capsule" size="0.045 0.15" pos="0 0 -0.15" {ghost}/>
        <body name="avatar_forearm_{side}" pos="0 0 -0.30">
          <joint name="avatar_elbow_{side}" axis="1 0 0" range="-2.00 0.00"/>
          <geom name="avatar_forearm_{side}_geom" type="capsule" size="0.040 0.14" pos="0 0 -0.14" {ghost}/>
        </body>
      </body>'''

    def leg(side: str, sign: float) -> str:
        return f'''
      <body name="avatar_thigh_{side}" pos="{0.12 * sign} 0 0.80">
        <joint name="avatar_hip_{side}" axis="0 1 0" range="-1.30 0.40"/>
        <geom name="avatar_thigh_{side}_geom" type="capsule" size="0.075 0.16" pos="0 0 -0.19" {ghost}/>
        <body name="avatar_shin_{side}" pos="0 0 -0.38">
          <joint name="avatar_knee_{side}" axis="0 1 0" range="0.00 2.10"/>
          <geom name="avatar_shin_{side}_geom" type="capsule" size="0.060 0.16" pos="0 0 -0.18" {ghost}/>
          <geom name="avatar_foot_{side}" type="box" size="0.09 0.14 0.035" pos="0 0.03 -0.38" {ghost}/>
        </body>
      </body>'''

    return f'''
    <body name="avatar" pos="{AVATAR_START[0]} {AVATAR_START[1]} 0" mocap="true">
      <geom name="avatar_torso" type="capsule" size="0.20 0.34" pos="0 0 1.06" {ghost}/>
      <geom name="avatar_head" type="sphere" size="0.115" pos="0 0 1.58" {ghost}/>
      {arm('l', -1.0)}
      {arm('r', 1.0)}
      {leg('l', -1.0)}
      {leg('r', 1.0)}
    </body>'''


def _room_geoms() -> str:
    """A closed, neutral room: floor, four walls, ceiling, uniform light."""
    h, t, w = ROOM_HEIGHT, ROOM_WALL, ROOM_HALF
    white = '"0.94 0.95 0.94 1"'
    wall = '"0.97 0.97 0.96 1"'
    return f'''
    <geom name="floor" type="plane" size="{w} {w} 0.1" rgba={white} friction="1.0 0.02 0.002"/>
    <geom name="wall_xpos" type="box" size="0.03 {w} {h / 2}" pos="{w} 0 {h / 2}" rgba={wall}/>
    <geom name="wall_xneg" type="box" size="0.03 {w} {h / 2}" pos="{-w} 0 {h / 2}" rgba={wall}/>
    <geom name="wall_ypos" type="box" size="{w} 0.03 {h / 2}" pos="0 {w} {h / 2}" rgba={wall}/>
    <geom name="wall_yneg" type="box" size="{w} 0.03 {h / 2}" pos="0 {-w} {h / 2}" rgba={wall}/>
    <geom name="ceiling" type="box" size="{w} {w} 0.03" pos="0 0 {h}" rgba={wall}/>
    <light pos="0 0 {h - 0.1}" dir="0 0 -1" directional="false" cutoff="180" exponent="0" ambient="0.55 0.55 0.55" diffuse="0.65 0.65 0.65" specular="0.02 0.02 0.02"/>
    <light pos="{w - 0.3} {w - 0.3} {h - 0.2}" dir="-1 -1 -1" ambient="0.18 0.18 0.18" diffuse="0.30 0.30 0.30"/>
    <light pos="{-w + 0.3} {-w + 0.3} {h - 0.2}" dir="1 1 -1" ambient="0.18 0.18 0.18" diffuse="0.30 0.30 0.30"/>
    {_avatar()}'''


def _scene_geoms(scene: str, *, ball_collides: bool, ball_static: bool) -> str:
    if scene not in SCENES:
        raise ValueError(f"scène inconnue : {scene}")
    if scene == "room":
        return _room_geoms()
    if scene == "open":
        # No enclosure: a large plane, an open sky and a few scattered, solid
        # objects.  The horizon is the edge of the plane, not a wall.
        objects = """
          <geom name="open_rock_a" type="sphere" size="0.34" pos="3.4 1.7 0.34" mass="0" rgba="0.40 0.45 0.40 1" friction="0.9 0.02 0.002"/>
          <geom name="open_rock_b" type="box" size="0.28 0.22 0.20" pos="-2.2 -2.6 0.20" mass="0" rgba="0.48 0.44 0.36 1" friction="0.9 0.02 0.002"/>
          <geom name="open_rock_c" type="sphere" size="0.22" pos="5.6 -2.8 0.22" mass="0" rgba="0.34 0.38 0.34 1" friction="0.9 0.02 0.002"/>
          <geom name="open_marker" type="cylinder" size="0.10 0.55" pos="1.4 -1.8 0.02" mass="0" rgba="0.82 0.55 0.22 1"/>
          <geom name="open_stone" type="box" size="0.50 0.34 0.16" pos="6.8 2.2 0.16" mass="0" rgba="0.42 0.42 0.38 1" friction="0.9 0.02 0.002"/>
        """
        return (
            '<geom name="floor" type="plane" size="30 30 0.1" material="grid" friction="1.2 0.02 0.002" rgba="0.78 0.82 0.76 1"/>'
            + objects
        )
    if scene == "plaza":
        objects = """
          <geom name="plaza_column_a" type="cylinder" size="0.24 1.35" pos="-2.4 2.0 1.35" mass="0" rgba="0.68 0.64 0.55 1" friction="1.0 0.02 0.002"/>
          <geom name="plaza_column_b" type="cylinder" size="0.24 1.35" pos="2.4 2.0 1.35" mass="0" rgba="0.68 0.64 0.55 1" friction="1.0 0.02 0.002"/>
          <geom name="plaza_column_c" type="cylinder" size="0.24 1.35" pos="-2.4 -2.0 1.35" mass="0" rgba="0.68 0.64 0.55 1" friction="1.0 0.02 0.002"/>
          <geom name="plaza_column_d" type="cylinder" size="0.24 1.35" pos="2.4 -2.0 1.35" mass="0" rgba="0.68 0.64 0.55 1" friction="1.0 0.02 0.002"/>
          <geom name="plaza_bench" type="box" size="0.55 0.18 0.08" pos="0.0 2.2 0.46" mass="0" rgba="0.42 0.30 0.20 1" friction="1.0 0.02 0.002"/>
          <geom name="plaza_bench_leg_l" type="box" size="0.04 0.14 0.22" pos="-0.45 2.2 0.22" mass="0" rgba="0.30 0.22 0.15 1"/>
          <geom name="plaza_bench_leg_r" type="box" size="0.04 0.14 0.22" pos="0.45 2.2 0.22" mass="0" rgba="0.30 0.22 0.15 1"/>
        """
        return (
            '<geom name="floor" type="plane" size="18 18 0.1" material="grid" friction="1.2 0.02 0.002" rgba="0.72 0.76 0.70 1"/>'
            + objects
        )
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
    avatar: "AvatarRig | None" = None,
) -> str:
    """The whole model: neutral physics, our geometry, one head camera."""
    actuators = "\n    ".join(
        _actuator(name, kp, kv, force) for name, _axis, _range, kp, kv, force in JOINT_SPECS
    )
    if scene == "room":
        # The avatar's four arm servos follow the demonstrated pose.  Low
        # gains: a mocap body must not fight the solver.
        actuators += "\n    " + "\n    ".join(
            f'<position name="act_{name}" joint="{name}" kp="80" kv="8" forcerange="-40 40" ctrlrange="-3 3"/>'
            for name in AVATAR_JOINTS
        )
    terrain = _scene_geoms(scene, ball_collides=ball_collides, ball_static=ball_static)
    compiler = '<compiler angle="radian" autolimits="true" coordinate="local"'
    if avatar is not None:
        compiler += f' meshdir="{avatar.meshdir}" texturedir="{avatar.texturedir}"'
    compiler += "/>"
    return f'''<mujoco model="numenia-s42-humanoid">
  {compiler}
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
    {avatar.xml_assets() if avatar else ""}
  </asset>
  <worldbody>
    <light pos="2 -3 5" dir="-0.25 0.35 -1" ambient="0.25 0.25 0.25" diffuse="0.85 0.85 0.8" specular="0.25 0.25 0.25"/>
    <light pos="-2 2 3" dir="0.3 -0.3 -1" ambient="0.15 0.15 0.18" diffuse="0.35 0.35 0.4"/>
    {terrain}
    <body name="pelvis" pos="0 0 0.82">
      <freejoint name="root"/>
      {_geom('pelvis', 'box', '0.135 0.088 0.070', '0 0 0', 7.0, PART_COLOURS['pelvis'])}
      <body name="abdomen" pos="0 0 0.14">
        {_geom('abdomen', 'capsule', '0.105 0.090', '0 0 0', 4.0, PART_COLOURS['abdomen'])}
      </body>
      <body name="torso" pos="0 0 0.24">
        <joint name="waist_pitch" axis="0 1 0" range="-0.50 0.50"/>
        <joint name="waist_yaw" axis="0 0 1" range="-0.70 0.70"/>
        {_geom('torso', 'box', '0.145 0.090 0.085', '0 0 0.02', 5.0, PART_COLOURS['torso'])}
        <body name="chest" pos="0 0 0.12">
          {_geom('chest', 'box', '0.175 0.102 0.145', '0 0 0.12', 9.0, PART_COLOURS['chest'])}
          <body name="neck" pos="0 0 0.30">
            {_geom('neck', 'capsule', '0.045 0.045', '0 0 0.015', 1.0, PART_COLOURS['neck'])}
            <body name="head" pos="0 0 0.10">
              <joint name="neck_pitch" axis="0 1 0" range="-0.45 0.45"/>
              <joint name="neck_yaw" axis="0 0 1" range="-0.80 0.80"/>
              {_geom('head', 'sphere', '0.105', '0 0 0.09', 3.8, PART_COLOURS['head'])}
              <camera name="head_cam" pos="0 0 0.13" xyaxes="0 -1 0 0 0 1" fovy="70"/>
            </body>
          </body>
          {_arm('l', -1.0)}
          {_arm('r', 1.0)}
        </body>
      </body>
      {_leg('l', -1.0)}
      {_leg('r', 1.0)}
    </body>
    {avatar.xml_bodies() if avatar else ""}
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


@lru_cache(maxsize=1)
def _measured_body() -> dict:
    """Compile the actual MJCF and read its mass and dimensions back."""
    model = mujoco.MjModel.from_xml_string(build_xml("open"))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    head_geom = model.geom("head_geom").id
    head_top = float(data.geom_xpos[head_geom][2] + model.geom_size[head_geom][0])
    root_height = float(data.body("pelvis").xpos[2])
    return {
        "bodies": int(model.nbody - 1),
        "joints": int(model.njnt - 1),
        "actuators": int(model.nu),
        "mass_kg": round(float(model.body_mass[1:].sum()), 3),
        "height_m": round(head_top, 4),
        "root_height_m": round(root_height, 4),
    }


def body_description() -> dict:
    """Measured description of the 18-body, 20-joint S44 humanoid."""
    measured = _measured_body()
    height = measured["height_m"]
    return {
        "schema": "numenia.s44.body/1",
        "bodies": measured["bodies"],
        "joints": measured["joints"],
        "body_parts": list(PART_ORDER),
        "joint_names": list(JOINT_NAMES),
        "height_m": height,
        "root_height_m": measured["root_height_m"],
        "head_ratio": round(height / 0.21, 3),
        "leg_length_m": measured["root_height_m"],
        "leg_ratio": round(measured["root_height_m"] / height, 3),
        "mass_kg": measured["mass_kg"],
        "actuators": measured["actuators"],
        "geometry": "MJCF paramétrique local : capsules, boîtes et sphères",
        "external_weights": 0,
    }


def scene_objects(scene: str) -> list[dict]:
    """Scenery for the open scenes: local geometry, no asset, no collision trick."""
    if scene == "open":
        return [
            {"name": "open_rock_a", "kind": "sphere", "pos": [3.4, 1.7, 0.34], "size": [0.34], "color": "#667566"},
            {"name": "open_rock_b", "kind": "box", "pos": [-2.2, -2.6, 0.20], "size": [0.28, 0.22, 0.20], "color": "#7a7060"},
            {"name": "open_rock_c", "kind": "sphere", "pos": [5.6, -2.8, 0.22], "size": [0.22], "color": "#576157"},
            {"name": "open_marker", "kind": "cylinder", "pos": [1.4, -1.8, 0.02], "size": [0.10, 0.55], "color": "#d18c38"},
            {"name": "open_stone", "kind": "box", "pos": [6.8, 2.2, 0.16], "size": [0.50, 0.34, 0.16], "color": "#6b6b61"},
        ]
    if scene == "plaza":
        return [
            {"name": "plaza_column_a", "kind": "cylinder", "pos": [-2.4, 2.0, 1.35], "size": [0.24, 1.35], "color": "#aea68d"},
            {"name": "plaza_column_b", "kind": "cylinder", "pos": [2.4, 2.0, 1.35], "size": [0.24, 1.35], "color": "#aea68d"},
            {"name": "plaza_column_c", "kind": "cylinder", "pos": [-2.4, -2.0, 1.35], "size": [0.24, 1.35], "color": "#aea68d"},
            {"name": "plaza_column_d", "kind": "cylinder", "pos": [2.4, -2.0, 1.35], "size": [0.24, 1.35], "color": "#aea68d"},
            {"name": "plaza_bench", "kind": "box", "pos": [0.0, 2.2, 0.46], "size": [0.55, 0.18, 0.08], "color": "#6b4e33"},
        ]
    return []


def scene_description(scene: str) -> dict:
    return {
        "name": scene,
        "open_world": scene in ("open", "plaza"),
        "walls": scene == "room",
        "objects": len(scene_objects(scene)),
        "ramp_angle_deg": round(math.degrees(RAMP_ANGLE), 4) if scene == "slope" else 0.0,
        "step_height_m": STEP_HEIGHT if scene == "step" else 0.0,
        "box_mass_kg": 2.0 if scene == "box" else 0.0,
        "moving_ball": scene == "moving",
        "closed_room": scene == "room",
        "room_half_m": ROOM_HALF if scene == "room" else 0.0,
        "room_height_m": ROOM_HEIGHT if scene == "room" else 0.0,
    }