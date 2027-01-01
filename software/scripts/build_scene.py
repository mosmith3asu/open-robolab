"""Build the MuJoCo models of the first gripper and of the desk with its objects.

Reads the gripper (gripper/gripper.json), its mass and center
(joint-loads/loads.json), its place on the arm (joint-layout/layout.json),
the desk (desk-layout/desk_layout.json) and both cameras (cameras/cameras.json).
Writes gripper.xml, desk.xml and task_desk.xml in software/open_robolab/sim,
which scene.py there joins to the arm. task_desk.xml is the desk for the VLA's
tasks, from software/open_robolab/tasks.py. Explained in docs/simulated-scene.md.

Run it from the repository again whenever one of those files or a size below
changes. Users of the simulation don't need it. Needs only Python.
"""

import json
import math
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "software"))
from open_robolab.tasks import SQUARE_CENTER_M, SQUARE_SIDE_M  # noqa: E402

HARDWARE = REPO / "hardware"
SIM = REPO / "software/open_robolab/sim"

# --- Shapes and stiffness of the gripper. Estimates until it is designed. Meters. ---
FULL_FORCE_ERROR_M = 0.002  # opening error at which the fingers push with all their force
FINGER_ARMATURE_KG = 1.0   # the servo's spinning parts, as felt at each finger. Keeps the grip steady
PAD_CONTACT_S = 0.005      # how fast a pad pushes back. MuJoCo needs at least two time steps
FINGER_WIDTH_M, FINGER_THICKNESS_M, PAD_THICKNESS_M = 0.020, 0.010, 0.002
PAD_LENGTH_M = 0.040
# The body as in the 3D design of the arm (hardware/gripper/meshes): round at the connector, then wide for the fingers
PALM_HALF_M = (0.0315, 0.0315)  # across the fingers' motion, and along it
PALM_LENGTH_M, RAIL_LENGTH_M = 0.022, 0.026
RAIL_HALF_M = (0.0255, 0.055)
MESHES = ("gripper-body", "tool-connector-module-side")
WHITE, BLACK = "0.95 0.95 0.96 1", "0.11 0.12 0.13 1"  # as the arm's parts

# --- Desk. Meters. ---
DESK_THICKNESS_M = 0.040   # as desk_layout.json assumes for what hangs under it
DESK_HEIGHT_M = 0.750      # estimate, only sets where the floor is
BASE_PLATE_THICKNESS_M = 0.010  # estimate

# Objects: name, shape, size (x, y, z, or diameter and height), mass, position on
# the desk, color. Masses of the two light ones are estimates for printed parts.
# Their 50 mm tops fit the tags in docs/cameras.md.
OBJECTS = [
    # Green, because the arm has red rings
    ("green_block",   "box",      (0.050, 0.050, 0.040), 0.050, (0.220, 0.100),  "0.10 0.55 0.20 1"),
    ("blue_cylinder", "cylinder", (0.050, 0.060),        0.060, (0.220, -0.100), "0.16 0.35 0.75 1"),
]
OBJECT_FRICTION = 0.5
WEIGHT_POSITION_M = (0.250, 0.0)  # a cylinder with the payload's size from loads.json
PAYLOAD_KG = 0.5  # decision D-190. The loads in loads.json are still those of the earlier arm, for 0.75 kg


def num(value):
    return f"{value:.6g}"


def nums(*values):
    return " ".join(num(v) for v in values)


def read(name):
    return json.loads((HARDWARE / name).read_text(encoding="utf-8"))


def camera_lines(name, lens, aim, up, indent):
    """A camera at `lens` that looks at `aim`, with `up` pointing up in the picture. It only takes pictures.

    A second one, "<name>_square", sees only the square that recordings and the VLA get.
    """
    def cross(a, b):
        return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

    def unit(v):
        return [x / math.hypot(*v) for x in v]

    ahead = unit([a - b for a, b in zip(aim, lens)])
    right = unit(cross(ahead, up))
    cameras = read("cameras/cameras.json")
    webcam, square = cameras["assumed_webcam"], cameras["model_pictures"][name]
    width, height, side = webcam["width_px"], webcam["height_px"], square["side_px"]
    place = f'pos="{nums(*lens)}" xyaxes="{nums(*right, *cross(right, ahead))}"'
    focal_px = height / 2 / math.tan(webcam["vfov_rad"] / 2)
    # From the middle of the whole picture to the middle of the square, right and down
    middle_px = square["left_px"] + side / 2 - width / 2, square["top_px"] + side / 2 - height / 2
    return [
        f'{indent}<camera name="{name}" {place} fovy="{num(math.degrees(webcam["vfov_rad"]))}"/>',
        f'{indent}<camera name="{name}_square" {place} resolution="{side} {side}" sensorsize="0.001 0.001" '
        f'focalpixel="{nums(focal_px, focal_px)}" principalpixel="{nums(*middle_px)}"/>',
    ]


def header(model, about, meshdir=""):
    return [
        f"<!-- Made by software/scripts/build_scene.py. Don't edit by hand. Explained in docs/simulated-scene.md.\n     {about} -->",
        f'<mujoco model="{model}">',
        '  <compiler angle="radian" autolimits="true"' + (f' meshdir="{meshdir}"' if meshdir else "") + "/>",
    ]


def build_gripper_xml():
    layout, loads = read("joint-layout/layout.json")["lengths_m"], read("joint-loads/loads.json")
    gripper = read("gripper/gripper.json")
    max_opening, force, finger_mass = (gripper[k] for k in ("max_opening_m", "grip_force_n", "finger_mass_kg"))
    pad_friction, finger_speed = gripper["pad_friction"], gripper["finger_speed_m_s"]
    part = next(p for p in loads["parts"] if p["name"] == "gripper")
    mass = part["mass_kg"][loads["mass_cases"].index("middle")]
    center = part["along_m"] - layout["wrist_to_flange"]

    tip = layout["flange_to_grasp"] + gripper["finger_past_grasp_m"]
    start = PALM_LENGTH_M + RAIL_LENGTH_M
    finger_center, pad_center = (start + tip) / 2, tip - PAD_LENGTH_M / 2
    # The palm carries what is left of the mass, placed so that the whole gripper's center is right.
    palm_mass = mass - 2 * finger_mass
    palm_center = (mass * center - 2 * finger_mass * finger_center) / palm_mass
    x, y, z = 2 * PALM_HALF_M[0], 2 * PALM_HALF_M[1], start
    palm_inertia = [palm_mass * s / 12 for s in (y * y + z * z, x * x + z * z, x * x + y * y)]
    w, t, h = FINGER_WIDTH_M, FINGER_THICKNESS_M, tip - start
    finger_inertia = [finger_mass * s / 12 for s in (t * t + h * h, w * w + h * h, w * w + t * t)]

    out = header("two_finger_gripper", "SI units. All sizes, forces and speeds are estimates. Only its outer shape is designed.", meshdir="meshes") + [
        "  <asset>",
        *(f'    <mesh name="{name}" file="{name}.stl" scale="0.001 0.001 0.001" inertia="shell"/>' for name in MESHES),
        "  </asset>",
        "  <default>",
        "    <!-- The shells touch things, and the look is drawn. The fingers do both. -->",
        '    <default class="gripper_shell"><geom type="box" mass="0" group="3" rgba="0.9 0.3 0.3 0.4"/></default>',
        '    <default class="gripper_look"><geom type="mesh" contype="0" conaffinity="0" group="2" mass="0"/></default>',
        f'    <default class="finger_shell"><geom type="box" mass="0" rgba="{BLACK}"/></default>',
        "    <!-- priority: the pad's friction counts, whatever it touches. -->",
        f'    <default class="pad"><geom type="box" mass="0" rgba="0.20 0.20 0.22 1" priority="1" condim="4" '
        f'friction="{num(pad_friction)} 0.005 0.0001" solref="{num(PAD_CONTACT_S)} 1"/></default>',
        "    <!-- The damping stands in for the servo's top speed. -->",
        f'    <default class="finger"><joint type="slide" range="0 {num(max_opening / 2)}" '
        f'damping="{num(force / finger_speed)}" armature="{num(FINGER_ARMATURE_KG)}"/></default>',
        "  </default>",
        "",
        "  <worldbody>",
        "    <!-- Origin on the flange, z out of the tool. The fingers move along y, clear of the wrist camera's view. -->",
        '    <body name="gripper">',
        f'      <inertial mass="{num(palm_mass)}" pos="0 0 {num(palm_center)}" diaginertia="{nums(*palm_inertia)}"/>',
        f'      <geom name="look_gripper" class="gripper_look" mesh="{MESHES[0]}" rgba="{WHITE}"/>',
        f'      <geom name="look_gripper_connector" class="gripper_look" mesh="{MESHES[1]}" rgba="{BLACK}"/>',
        f'      <geom name="palm" class="gripper_shell" pos="0 0 {num(PALM_LENGTH_M / 2)}" size="{nums(*PALM_HALF_M, PALM_LENGTH_M / 2)}"/>',
        f'      <geom name="rail" class="gripper_shell" pos="0 0 {num(PALM_LENGTH_M + RAIL_LENGTH_M / 2)}" size="{nums(*RAIL_HALF_M, RAIL_LENGTH_M / 2)}"/>',
    ]
    for name, side in (("left", 1), ("right", -1)):
        back = FINGER_THICKNESS_M - PAD_THICKNESS_M
        out += [
            f'      <body name="{name}_finger">',
            f'        <joint name="{name}_finger" class="finger" axis="0 {side} 0"/>',
            f'        <inertial mass="{num(finger_mass)}" pos="0 {num(side * t / 2)} {num(finger_center)}" diaginertia="{nums(*finger_inertia)}"/>',
            f'        <geom name="{name}_finger" class="finger_shell" pos="0 {num(side * (PAD_THICKNESS_M + back / 2))} {num(finger_center)}" size="{nums(w / 2, back / 2, h / 2)}"/>',
            f'        <geom name="{name}_pad" class="pad" pos="0 {num(side * PAD_THICKNESS_M / 2)} {num(pad_center)}" size="{nums(w / 2, PAD_THICKNESS_M / 2, PAD_LENGTH_M / 2)}"/>',
            "      </body>",
        ]
    wrist = read("cameras/cameras.json")["wrist"]
    out += [
        "      <!-- Its view only. The camera's body isn't modeled. -->",
        *camera_lines("wrist", (-wrist["offset_m"], 0, wrist["along_m"]), (0, 0, layout["flange_to_grasp"]), (1, 0, 0),
                      "      "),
        "    </body>",
        "  </worldbody>",
        "",
        "  <contact>",
        '    <exclude body1="left_finger" body2="right_finger"/>',
        "  </contact>",
        "",
        "  <equality>",
        "    <!-- One servo drives both fingers, so they always move together. -->",
        '    <joint name="fingers_together" joint1="left_finger" joint2="right_finger"/>',
        "  </equality>",
        "",
        "  <tendon>",
        "    <!-- Its length is the opening between the pads, in meters. -->",
        '    <fixed name="opening"><joint joint="left_finger" coef="1"/><joint joint="right_finger" coef="1"/></fixed>',
        "  </tendon>",
        "",
        "  <actuator>",
        "    <!-- ctrl is the target opening in meters. The force acts on each finger. -->",
        f'    <position name="gripper" tendon="opening" kp="{num(force / FULL_FORCE_ERROR_M)}" '
        f'ctrlrange="0 {num(max_opening)}" forcerange="{nums(-force, force)}"/>',
        "  </actuator>",
        "</mujoco>",
        "",
    ]
    return "\n".join(out)


def build_desk_xml(for_tasks=False):
    """for_tasks: with the yellow square of the VLA's tasks, and without the weight and the green area."""
    layout, payload = read("desk-layout/desk_layout.json"), read("joint-loads/loads.json")["payload"]

    def flat_box(name, low, high, bottom, top, rest):
        middle = [(a + b) / 2 for a, b in zip(low, high)]
        half = [(b - a) / 2 for a, b in zip(low, high)]
        return (f'    <geom name="{name}" type="box" pos="{nums(*middle, (bottom + top) / 2)}" '
                f'size="{nums(*half, (top - bottom) / 2)}" {rest}/>')

    desk, zones = layout["desk"], layout["zones"]
    base, task = zones["arm base"], zones["task area"]
    scene = read("cameras/cameras.json")["scene"]
    out = header("desk", "SI units, in the arm's base frame: x forward, y left, desktop at z = 0. Object masses are estimates.") + [
        '  <asset><texture name="sky" type="skybox" builtin="gradient" rgb1="0.93 0.95 0.97" rgb2="0.70 0.76 0.82" width="256" height="256"/></asset>',
        "",
        "  <worldbody>",
        '    <light name="lamp" pos="0.3 -0.3 1.2" dir="-0.1 0.25 -1" diffuse="0.7 0.7 0.7"/>',
        *camera_lines("scene", scene["lens_m"], scene["aim_m"], (0, 0, 1), "    "),
        f'    <geom name="floor" type="plane" pos="0 0 {num(-DESK_HEIGHT_M)}" size="2 2 0.1" rgba="0.55 0.57 0.60 1"/>',
        flat_box("desk", desk["min_m"], desk["max_m"], -DESK_THICKNESS_M, 0, 'rgba="0.80 0.72 0.60 1"'),
        flat_box("base_plate", base["min_m"][:2], base["max_m"][:2], 0, BASE_PLATE_THICKNESS_M, 'rgba="0.85 0.87 0.90 1"'),
        "    <!-- Only a mark: nothing touches it. -->",
    ]
    if for_tasks:
        low, high = ([c + s * SQUARE_SIDE_M / 2 for c in SQUARE_CENTER_M] for s in (-1, 1))
        out.append(flat_box("yellow_square", low, high, 0, 0.0005, 'contype="0" conaffinity="0" rgba="0.98 0.85 0.10 1"'))
    else:
        out.append(flat_box("task_area", task["min_m"][:2], task["max_m"][:2], 0, 0.0005,
                            'contype="0" conaffinity="0" rgba="0.55 0.75 0.60 1"'))
    weight = ("weight", "cylinder", (2 * payload["radius_m"], payload["length_m"]), PAYLOAD_KG,
              WEIGHT_POSITION_M, "0.35 0.36 0.40 1")
    for name, shape, size, mass, position, color in OBJECTS if for_tasks else [*OBJECTS, weight]:
        half = [s / 2 for s in size]
        out += [
            f'    <body name="{name}" pos="{nums(*position, half[-1])}">',
            f'      <freejoint name="{name}"/>',
            f'      <geom name="{name}" type="{shape}" size="{nums(*half)}" mass="{num(mass)}" '
            f'friction="{OBJECT_FRICTION} 0.005 0.0001" rgba="{color}"/>',
            "    </body>",
        ]
    return "\n".join(out + ["  </worldbody>", "</mujoco>", ""])


FILES = {SIM / "gripper.xml": build_gripper_xml, SIM / "desk.xml": build_desk_xml,
         SIM / "task_desk.xml": lambda: build_desk_xml(for_tasks=True)}

if __name__ == "__main__":
    for name in MESHES:
        shutil.copyfile(HARDWARE / f"gripper/meshes/{name}.stl", SIM / f"meshes/{name}.stl")
    for path, build in FILES.items():
        path.write_text(build(), encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(REPO)}")
