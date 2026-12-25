"""Build the MuJoCo model of the arm from the hardware data files.

Reads the lengths and limits (joint-layout/layout.json), the part masses
(joint-loads/loads.json) and the motors and gearing (motor-choice/drives.json).
Writes software/open_robolab/sim/arm.xml. Explained in docs/physics-model.md.

Run it from the repository again whenever one of those files changes. Users of
the simulation don't need it. Needs numpy.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
HARDWARE = REPO / "hardware"
OUTPUT = REPO / "software/open_robolab/sim/arm.xml"
sys.path[:0] = [str(HARDWARE / d) for d in ("joint-layout", "joint-loads", "gearbox-comparison", "motor-choice")]
from check_layout import AXES  # noqa: E402
from gearbox_sizing import LOADS  # noqa: E402
from joint_loads import JOINTS, joint_speeds, offsets  # noqa: E402
from motor_choice import motor_torque  # noqa: E402

TIMESTEP_S = 0.0025        # two steps per 200 Hz joint command
FULL_TORQUE_ERROR_RAD = 0.003  # position error at which a joint pushes with all its torque
REACH_MM = 500             # key into LOADS

# Simple shapes: link, kind, length along the axis, radius, center height on the
# link, and the axis it lies along. Sizes are estimates in meters, kept inside
# the envelope that check_layout.py uses.
SHAPES = [
    ("base",  "base",            0.115, 0.060, 0.0575, "z"),
    ("link1", "shoulder_drive",  0.090, 0.050, 0.170,  "y"),
    ("link2", "upper_arm",       0.110, 0.035, 0.090,  "z"),
    ("link2", "elbow_drive",     0.070, 0.040, 0.175,  "y"),
    ("link3", "roll_drive",      0.050, 0.035, 0.065,  "z"),
    ("link4", "forearm",         0.060, 0.030, 0.120,  "z"),
    ("link4", "wrist_drive",     0.050, 0.030, 0.175,  "y"),
    ("link5", "tool_drive",      0.045, 0.030, 0.0225, "z"),
    ("link6", "tool_connector",  0.015, 0.030, 0.0525, "z"),
]
# Links that meet at a joint. Their simple shapes overlap there, and the joint
# limits keep the real ones apart. MuJoCo skips direct neighbors by itself.
JOINED = [("base", "link1"), ("base", "link2"), ("link2", "link4"), ("link4", "link6")]


def read_inputs():
    files = ("joint-layout/layout.json", "joint-loads/loads.json", "motor-choice/drives.json")
    return tuple(json.loads((HARDWARE / f).read_text()) for f in files)


def torque_limits(layout, loads, drives):
    """Joint torque (N*m) at low speed and at full speed, and the full speed (rad/s).

    The low-speed value is the least the motor gives from standstill up to the
    joint's speed with the arm stretched out, where the load is largest.
    Includes the current limit and gearbox losses.
    """
    full_speed = joint_speeds(layout, loads["motion"])
    low, full = [], []
    for joint, top in zip(JOINTS, full_speed):
        pick = drives["joints"][joint]
        motor, ratio = drives["motors"][pick["motor"]], pick["ratio"]

        def at(speed):
            turns = speed * ratio / (2 * math.pi)
            return motor_torque(motor, turns, "maker", pick.get("current_limit", 1.0)) * ratio * drives["gearbox_efficiency"]

        cases = LOADS[REACH_MM].get((joint, "middle"))
        slow = cases[0][1] if cases else top
        low.append(min(at(s) for s in np.linspace(0, slow, 200)))
        full.append(at(top))
    return np.array(low), np.array(full), full_speed


def link_inertials(loads, case):
    """Mass, center height and inertia about the center for each link, without the gripper."""
    column = loads["mass_cases"].index(case)
    result = []
    for joint in JOINTS:
        parts = [p for p in loads["parts"] if p["moves_with"] == joint and p["name"] != "gripper"]
        mass = np.array([p["mass_kg"][column] for p in parts])
        height = np.array([p["along_m"] for p in parts])
        radius = np.array([p["radius_m"] for p in parts])
        length = np.array([p["length_m"] for p in parts])
        center = (mass * height).sum() / mass.sum()
        across = (mass * (3 * radius**2 + length**2) / 12 + mass * (height - center) ** 2).sum()
        result.append((mass.sum(), center, across, (mass * radius**2 / 2).sum()))
    return result


def stretched_inertia(layout, loads, case="middle"):
    """Rough inertia (kg*m2) that each joint moves with the arm stretched out and loaded."""
    height = np.cumsum(offsets(layout))
    n = layout["lengths_m"]
    column = loads["mass_cases"].index(case)
    points = [(JOINTS.index(p["moves_with"]), p["mass_kg"][column], p["along_m"], p["radius_m"]) for p in loads["parts"]]
    load = loads["payload"]
    points.append((5, load["mass_kg"], n["wrist_to_flange"] + n["flange_to_grasp"], load["radius_m"] + load["off_center_m"]))
    result = np.zeros(6)
    for j, joint in enumerate(layout["joints"]):
        # Roll joints move the most with the next bend at 90 degrees.
        pivot = height[j] if joint["axis"] == "y" else height[min(j + 1, 5)]
        for link, mass, along, radius in points:
            if link < j:
                continue
            arm = height[link] + along - pivot
            swings = j < 5 and (joint["axis"] == "y" or link > j)
            result[j] += mass * ((arm**2 if swings else 0) + radius**2 / 2)
    return result


def num(value):
    return f"{value:.6g}"


def build_xml(case="middle"):
    layout, loads, drives = read_inputs()
    low, full, full_speed = torque_limits(layout, loads, drives)
    inertials = link_inertials(loads, case)
    moved = stretched_inertia(layout, loads)
    lengths = layout["lengths_m"]
    shapes = {}
    for link, name, length, radius, center, along in SHAPES:
        turned = ' euler="1.570796 0 0"' if along == "y" else ""
        kind = "drive" if name.endswith("drive") else "shell"
        shapes.setdefault(link, []).append(
            f'<geom name="{name}" class="{kind}" pos="0 0 {num(center)}"{turned} size="{num(radius)} {num(length / 2)}"/>')

    out = [
        "<!-- Made by software/scripts/build_arm_model.py. Don't edit by hand. Explained in docs/physics-model.md.",
        f"     SI units and radians. Masses are the {case} estimates. Nothing here has been measured. -->",
        '<mujoco model="open_robolab_arm">',
        '  <compiler angle="radian" autolimits="true"/>',
        f'  <option timestep="{TIMESTEP_S}" integrator="implicitfast" gravity="0 0 {-loads["gravity_m_s2"]}"/>',
        "",
        "  <default>",
        '    <default class="shell"><geom type="cylinder" mass="0" rgba="0.85 0.87 0.90 1"/></default>',
        '    <default class="drive"><geom type="cylinder" mass="0" rgba="0.15 0.49 0.88 1"/></default>',
        "  </default>",
        "",
        "  <custom>",
        "    <!-- J1 to J6. Motor torque falls with speed: the actuators' forcerange holds at low speed,",
        "         and these are the torque (N*m) left at full speed, and that speed (rad/s). -->",
        f'    <numeric name="full_speed_torque_nm" data="{" ".join(num(round(v, 2)) for v in full)}"/>',
        f'    <numeric name="full_speed_rad_s" data="{" ".join(num(round(v, 2)) for v in full_speed)}"/>',
        "  </custom>",
        "",
        "  <worldbody>",
        '    <body name="base">',
        "      <!-- Base frame: on the desk under the J1 axis, x forward, y left, z up. -->",
        '      <site name="base" size="0.005"/>',
    ]
    out += ["      " + s for s in shapes["base"]]
    for i, (joint, before) in enumerate(zip(layout["joints"], offsets(layout))):
        pad = "      " + "  " * i
        pick = drives["joints"][joint["name"]]
        armature = drives["motors"][pick["motor"]]["rotor_inertia_kg_m2"] * pick["ratio"] ** 2
        mass, center, across, along = inertials[i]
        axis = " ".join(num(v) for v in AXES[joint["axis"]])
        out += [
            f'{pad}<body name="link{i + 1}" pos="0 0 {num(before)}">',
            f'{pad}  <joint name="{joint["name"]}" axis="{axis}" range="{joint["min_rad"]} {joint["max_rad"]}" '
            f'armature="{num(armature)}"/>  <!-- {joint["motion"]} -->',
            f'{pad}  <inertial mass="{num(mass)}" pos="0 0 {num(center)}" '
            f'diaginertia="{num(across)} {num(across)} {num(along)}"/>',
        ]
        out += [f"{pad}  {s}" for s in shapes[f"link{i + 1}"]]
    flange = lengths["wrist_to_flange"]
    out += [
        f'{pad}  <site name="flange" pos="0 0 {num(flange)}" size="0.005"/>',
        f'{pad}  <site name="grasp" pos="0 0 {num(flange + lengths["flange_to_grasp"])}" size="0.005" rgba="0.96 0.45 0.19 1"/>',
    ]
    out += ["      " + "  " * i + "</body>" for i in reversed(range(6))]
    out += ["    </body>", "  </worldbody>", "", "  <contact>"]
    out += [f'    <exclude body1="{a}" body2="{b}"/>' for a, b in JOINED]
    out += ["  </contact>", "", "  <actuator>", "    <!-- ctrl is the joint's target angle. -->"]
    for joint, torque, inertia in zip(layout["joints"], low, moved):
        torque = round(torque, 2)
        kp = torque / FULL_TORQUE_ERROR_RAD
        out.append(f'    <position name="{joint["name"]}" joint="{joint["name"]}" kp="{kp:.0f}" '
                   f'kv="{num(round(2 * math.sqrt(kp * inertia), 2))}" '
                   f'forcerange="{-torque} {torque}" inheritrange="1"/>')
    out += ["  </actuator>", "</mujoco>", ""]
    return "\n".join(out)


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(build_xml(), encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(REPO)}")
