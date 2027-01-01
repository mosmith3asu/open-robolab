"""Build a simulation model of the simplified arm, separate from the one the demos use.

    uv run --with trimesh --with mujoco --with numpy --with scipy python hardware/simple-arm/build_sim_model.py

Run simple_arm_model.py first. Writes sim/arm.xml and sim/meshes/. Joint, site and
actuator names match software/open_robolab/sim/arm.xml, so the same programs can
load it. Masses are estimated from the 3D shapes, motor torques are calculated.
Nothing is measured. Explained in docs/simple-arm.md.
Add --zigzag to build it for the zigzag arm.
"""

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "arm-parts"))
from check_savings import MOTORS, jl, mc  # noqa: E402
from which_arm import FOLDER, SIZES, ZIGZAG  # noqa: E402

LAYOUT = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
LOADS = json.loads((HERE.parent / "joint-loads/loads.json").read_text())
MESHES, OUT = FOLDER / "meshes", FOLDER / "sim"

# --- Masses: our estimates, kg and mm -----------------------------------------------------------
PLA = 1.24e-6                 # kg per mm3
SKIN_MM, INFILL = 1.35, 0.20  # three printed walls, and the rest of the inside filled to this share
SERVO_KG = 0.055              # data sheet
CONNECTOR_BOLTS_KG = 0.030    # four M6 bolts and nuts, shared by the two halves
GEARBOX_METAL_KG = 0.33       # 9 small and 1 large bearing, pins and long bolts at the shoulder. An estimate
WIRE = 3.0e-6                 # kg per mm3 of bundle, copper with insulation and air
SCREWS = 1.05                 # small screws, and inserts, as a factor on printed parts
MOTOR_KG = {"J1 motor": MOTORS["17HS19-2004S1"]["mass_kg"], "J2 motor": MOTORS["23HS22-2804D"]["mass_kg"], "J3 motor": MOTORS["17HS19-2004S1"]["mass_kg"]}
GEARBOX_PARTS = {"ring": 1, "front-housing": 1, "centering-ring": 1, "carrier-1": 1, "carrier-2-rear": 1, "carrier-2-front": 1, "spacer": 1,
                 "sun-1-shaft-8": 1, "motor-hub": 1, "planet-1-x3": 3, "planet-2-x3": 3}

# --- Motors ---------------------------------------------------------------------------------------
PEAK_A = 1.5                  # A4988 limit, the peak of its sine (D-203). The motor sees 1/sqrt(2) of it
STEPPERS = {"J1": ("17HS19-2004S1", 8), "J2": ("23HS22-2804D", 36), "J3": ("17HS19-2004S1", 36)}
SERVO_NM, SERVO_STALL_NM, SERVO_FREE_RAD_S = 1.96, 2.94, 4.71   # cut-off seen in a published test, data sheet, data sheet
SERVO_ARMATURE = 0.028        # kg m2 at the output, an estimate
FULL_TORQUE_ERROR_RAD = 0.003
COLOR = {"base": "0.76 0.80 0.84 1", "turning base": "0.83 0.85 0.88 1", "upper arm": "0.56 0.75 0.90 1", "shoulder wire cover": "0.46 0.66 0.82 1", "neck cover": "0.46 0.66 0.82 1", "elbow wire cover": "0.54 0.73 0.58 1", "elbow housing": "0.56 0.75 0.90 1", "forearm": "0.64 0.82 0.67 1",
         "forearm roll housing": "0.64 0.82 0.67 1", "forearm roll": "0.94 0.78 0.51 1", "hand": "0.94 0.66 0.41 1", "motor": "0.29 0.33 0.38 1", "servo": "0.24 0.27 0.31 1", "connector": "0.84 0.28 0.42 1", "bearing": "0.5 0.55 0.6 1"}


def printed_kg(mesh):
    skin = min(mesh.volume, mesh.area * SKIN_MM)
    return (skin + INFILL * (mesh.volume - skin)) * PLA


def gearbox_kg(scale):
    folder = HERE.parent / "test-joint/print"
    plastic = sum(n * printed_kg(trimesh.load(folder / f"{name}.stl")) for name, n in GEARBOX_PARTS.items())
    return (plastic + GEARBOX_METAL_KG) * scale**3


def load():
    parts = json.loads((MESHES / "parts.json").read_text())
    for p in parts:
        mesh = p["mesh"] = trimesh.load(MESHES / p["file"])
        kind, name = p["kind"], p["name"]
        p["kg"] = {"motor": lambda: MOTOR_KG[name], "servo": lambda: SERVO_KG, "connector": lambda: printed_kg(mesh) + CONNECTOR_BOLTS_KG / 2, "bearing": lambda: 0.15, "wire": lambda: mesh.volume * WIRE, "plug": lambda: 0.004,
                   "gearbox": lambda: gearbox_kg(1.0 if name.startswith("J2") else SIZES["elbow"]["scale_of_shoulder"])}.get(kind, lambda: printed_kg(mesh) * SCREWS)()
    return parts


HEIGHTS = np.cumsum(jl.offsets(LAYOUT)) * 1000
ORIGIN = dict(zip(["base", "link1", "link2", "link3", "link4", "link5", "link6"], [0.0, *HEIGHTS]))
ON_GRIPPER = lambda p: p["kind"] == "gripper" or p["name"] in ("gripper servo", "tool connector, module side", "wires in the gripper")


def inertial(parts, link):
    """Mass (kg), center (m) and inertia (kg m2) of a link, each part spread evenly over its shape."""
    found = [p for p in parts if p["link"] == link and not ON_GRIPPER(p)]
    mass = sum(p["kg"] for p in found)
    center = sum(p["kg"] * p["mesh"].center_mass for p in found) / mass
    total = np.zeros((3, 3))
    for p in found:
        d = p["mesh"].center_mass - center
        total += p["mesh"].moment_inertia / p["mesh"].volume * p["kg"] + p["kg"] * (d @ d * np.eye(3) - np.outer(d, d))
    center[2] -= ORIGIN[link]
    return mass, center / 1000, total / 1e6


def zigzag_solids():
    """The same for the zigzag arm."""
    b, s, e, u, f, k, h = (SIZES[n] for n in ("base", "shoulder", "elbow", "upper_arm", "forearm", "fork", "hand"))
    out = []
    block = lambda link, x, y, z: out.append((link, "box", [sum(v) / 2 for v in (x, y, z)], [(v[1] - v[0]) / 2 for v in (x, y, z)]))
    turned = lambda link, r, y, z: out.append((link, "y", [0, (y[0] + y[1]) / 2, z], [r, (y[1] - y[0]) / 2]))
    stood = lambda link, r, z: out.append((link, "z", [0, 0, (z[0] + z[1]) / 2], [r, (z[1] - z[0]) / 2]))
    lift = HEIGHTS[2] - HEIGHTS[1]
    stood("base", b["radius"], (0, b["height"] - 5))
    stood("link1", b["plate_radius"], b["plate"])
    w = s["waist"][2]
    block("link1", (w[1], w[2]), (-w[3], w[3]), (b["plate"][1], w[0]))
    for link, z, height in (("link1", s, HEIGHTS[1]), ("link3", e, 0)):
        y = [v[0] for v in z["housing_radius"]]
        turned(link, max(v[1] for v in z["housing_radius"]), (y[0] + 1, y[-1] - 3), height)
        c = z["cover"]["half"]
        block(link, (-c, c), (y[-1], z["cover"]["end"]), (height - c, height + c))
    block("link2", (-u["radius"], u["radius"]), u["y"], (0, lift))
    for z in (0, lift):
        turned("link2", u["radius"], u["y"], z)
    stood("link3", f["radius"], (0, f["roll_housing_top"]))
    r = SIZES["roll"]["profile"]
    stood("link4", r[0][1], (r[0][0], r[1][0]))
    stood("link4", r[2][1], (r[1][0], r[3][0]))
    top = HEIGHTS[4] - HEIGHTS[3]
    for y, free in (((k["servo_side"][0], k["cover"][1]), ""), (k["free_side"], "free_")):
        leg = k[free + "leg_half_width"]
        block("link4", (-leg, leg), y, (r[3][0], top))
        turned("link4", k[free + "end_radius"], y, top)
    q, n = h["sections"], h["neck_half"]
    turned("link5", h["neck_radius"], (-n, n), 0)
    block("link5", (-q[0][1], q[0][1]), (-q[0][2], q[0][2]), (q[0][0], q[2][0]))
    flange = LAYOUT["lengths_m"]["wrist_to_flange"] * 1000
    stood("link6", SIZES["connector"]["diameter"] / 2, (flange - SIZES["connector"]["half_thickness"], flange))
    return out


def solids():
    """Simple shapes for contact, a little inside or on the outline: link, kind, center and half sizes in mm, from the link's joint."""
    u, f, e, h = (SIZES[k] for k in ("upper_arm", "forearm", "elbow", "hand"))
    b, c = SIZES["base"], SIZES["connector"]["diameter"] / 2
    out = []
    block = lambda link, x, y, z: out.append((link, "box", [(x[0] + x[1]) / 2, (y[0] + y[1]) / 2, (z[0] + z[1]) / 2], [(x[1] - x[0]) / 2, (y[1] - y[0]) / 2, (z[1] - z[0]) / 2]))
    turned = lambda link, r, y, z: out.append((link, "y", [0, (y[0] + y[1]) / 2, z], [r, (y[1] - y[0]) / 2]))
    stood = lambda link, r, z: out.append((link, "z", [0, 0, (z[0] + z[1]) / 2], [r, (z[1] - z[0]) / 2]))
    stood("base", b["radius"], (0, b["height"] - 5))
    stood("link1", b["plate_radius"], b["plate"])
    s = SIZES["shoulder"]
    motors_ = SIZES["from_maker"]

    def joint(link, z, height, motor):
        """Housing, motor with its ring, and the wire cover on the next link."""
        y = [v[0] for v in z["housing_radius"]]
        turned(link, z["housing_radius"][1][1], (y[0] + 3, y[-1] - 3), height)
        turned(link, min(z["housing_radius"][0][1], z["housing_radius"][-1][1]), (y[0], y[-1]), height)
        side, half = z["motor_side"], motor["side"] / 2
        block(link, (-half, half), sorted((side * z["inner_width"] / 2, side * (z["inner_width"] / 2 + motor["length"]))), (height - half, height + half))

    def cover(link, z):
        d, side = z["drum"], z["motor_side"]
        turned(link, d["outside"], sorted((side * d["from"], side * d["to"])), 0)

    joint("link1", s, HEIGHTS[1], motors_["nema23"])
    cover("link2", s)
    cover("link3", e)
    w = s["waist"][2]
    block("link1", (w[1], w[2]), (-w[3], w[3]), (b["plate"][1], w[0]))
    for link, z, inner in (("link2", u, SIZES["shoulder"]["inner_width"] / 2 + SIZES["shoulder"]["gap"]), ("link3", f, e["inner_width"] / 2 + e["gap"])):
        s = z["sections"]
        for side in (1, -1):
            y = sorted((side * inner, side * z["cap_half_width"]))
            turned(link, z["cap_radius"], y, 0)
            block(link, (s[2][1], s[2][2]), y, (0, s[2][0]))
        block(link, (s[-1][1], s[-1][2]), (-s[-2][3], s[-2][3]), (s[-2][0], s[-1][0]))
    rim, neck = e["neck"][0], e["neck"][3]
    lift = HEIGHTS[2] - HEIGHTS[1]
    block("link2", (rim[1], rim[2]), (-rim[3], rim[3]), (rim[0], e["neck"][1][0]))
    block("link2", (neck[1], neck[2]), (-neck[3], neck[3]), (e["neck"][1][0], lift - 40))
    joint("link2", e, lift, motors_["nema17"])
    s = f["sections"][-1]
    block("link3", (s[1], s[2]), (-s[3], s[3]), (s[0], f["roll_housing_top"]))
    r = SIZES["roll"]["sections"]
    block("link4", (-r[1][1], r[1][1]), (-r[1][2], r[1][2]), (r[0][0], r[1][0]))
    block("link4", (-r[3][1], r[3][1]), (-r[3][2], r[3][2]), (r[1][0], r[3][0]))
    servo = SIZES["from_maker"]["servo"]
    top = HEIGHTS[4] - HEIGHTS[3] + SIZES["servo_shaft_from_end"]
    block("link4", (-servo["width"] / 2, servo["width"] / 2), (-servo["height"] / 2, servo["height"] / 2), (top - servo["length"], top))
    s = h["sections"]
    for side in (1, -1):
        block("link5", (-11, 11), sorted((side * h["yoke_inner"], side * h["yoke_outer"])), (-11, s[0][0]))
    block("link5", (-s[0][1], s[0][1]), (-s[0][2], s[0][2]), (s[0][0], s[2][0]))
    flange = LAYOUT["lengths_m"]["wrist_to_flange"] * 1000
    stood("link6", c, (flange - SIZES["connector"]["half_thickness"], flange))
    return out


def motors():
    speed = jl.joint_speeds(LAYOUT, LOADS["motion"])
    low, full, armature = [], [], []
    for i, joint in enumerate(LAYOUT["joints"]):
        if joint["name"] in STEPPERS:
            name, ratio = STEPPERS[joint["name"]]
            motor = MOTORS[name]
            share = PEAK_A / math.sqrt(2) / motor["current_a"]
            at = lambda v: mc.motor_torque(motor, v * ratio / (2 * math.pi), "maker", share) * ratio * 0.80
            low.append(at(0.3))
            full.append(at(speed[i]))
            armature.append(motor["rotor_inertia_kg_m2"] * ratio**2)
        else:
            low.append(SERVO_NM)
            full.append(min(SERVO_NM, SERVO_STALL_NM * (1 - speed[i] / SERVO_FREE_RAD_S)))
            armature.append(SERVO_ARMATURE)
    return low, full, speed, armature


WHITE, BLACK, RED = "0.95 0.95 0.96 1", "0.11 0.12 0.13 1", "0.83 0.13 0.17 1"
BLACK_SHELLS = ("upper arm", "upper arm cover", "shoulder cap", "elbow cap", "wrist servo cover", "wrist fork")


def color(p):
    if ZIGZAG:
        if p["kind"] in ("ring", "bearing"):
            return RED if p["kind"] == "ring" else COLOR["bearing"]
        return WHITE if p["kind"] == "shell" and "motor cover" not in p["name"] and p["name"] not in BLACK_SHELLS else BLACK
    return COLOR.get(p["name"], COLOR.get(p["kind"], "0.8 0.8 0.8 1"))


def main():
    parts = load()
    (OUT / "meshes").mkdir(parents=True, exist_ok=True)
    f = lambda values: " ".join(f"{v:.6g}" for v in np.atleast_1d(values))
    low, full, speed, armature = motors()
    print("Estimated masses, kg:")
    shown = [p for p in parts if p["kind"] in ("shell", "servo", "connector", "bearing", "motor", "ring") and not ON_GRIPPER(p)]
    assets = [f'    <mesh name="{p["file"][:-4]}" file="{p["file"]}" scale="0.001 0.001 0.001" inertia="shell"/>' for p in shown]
    for p in shown:
        shutil.copy(MESHES / p["file"], OUT / "meshes" / p["file"])
    out = ["<!-- Made by hardware/simple-arm/build_sim_model.py. Don't edit by hand. Explained in docs/simple-arm.md.",
           "     SI units and radians. Masses are estimated and torques calculated. Nothing here has been measured. -->",
           f'<mujoco model="open_robolab_{"zigzag" if ZIGZAG else "simple"}_arm">', '  <compiler angle="radian" autolimits="true" meshdir="meshes"/>',
           '  <option timestep="0.0025" integrator="implicitfast" gravity="0 0 -9.81"/>', "  <default>",
           '    <default class="look"><geom type="mesh" contype="0" conaffinity="0" group="2" mass="0"/></default>',
           '    <default class="touch"><geom group="3" mass="0" rgba="0.9 0.3 0.3 0.4"/></default>', "  </default>", "  <asset>", *assets, "  </asset>", "  <custom>",
           f'    <numeric name="full_speed_torque_nm" data="{f(np.round(full, 2))}"/>', f'    <numeric name="full_speed_rad_s" data="{f(np.round(speed, 2))}"/>', "  </custom>",
           "  <worldbody>", '    <body name="base">', '      <site name="base" size="0.005"/>']
    shapes = zigzag_solids() if ZIGZAG else solids()

    def geoms(link, pad):
        for p in shown:
            if p["link"] == link:
                out.append(f'{pad}<geom class="look" mesh="{p["file"][:-4]}" pos="0 0 {f(-ORIGIN[link] / 1000)}" rgba="{color(p)}"/>')
        for l, kind, center, size in shapes:
            if l == link:
                extra = 'type="box"' if kind == "box" else 'type="cylinder"' + (' euler="1.570796 0 0"' if kind == "y" else "")
                out.append(f'{pad}<geom class="touch" {extra} pos="{f(np.array(center) / 1000)}" size="{f(np.array(size) / 1000)}"/>')

    geoms("base", "      ")
    limits = SIZES["limits_deg"]
    total = 0.0
    for i, (joint, before) in enumerate(zip(LAYOUT["joints"], jl.offsets(LAYOUT))):
        link, pad = f"link{i + 1}", "      " + "  " * i
        mass, center, tensor = inertial(parts, link)
        total += mass
        print(f"  {link}  {mass:.2f}  " + ", ".join(f"{p['name']} {p['kg']:.2f}" for p in parts if p["link"] == link and not ON_GRIPPER(p)))
        lo, hi = np.radians(limits[joint["name"]]) if joint["name"] in limits else (joint["min_rad"], joint["max_rad"])
        axis = "0 1 0" if joint["axis"] == "y" else "0 0 1"
        out += [f'{pad}<body name="{link}" pos="0 0 {f(before)}">', f'{pad}  <joint name="{joint["name"]}" axis="{axis}" range="{lo:.3f} {hi:.3f}" armature="{f(armature[i])}"/>',
                f'{pad}  <inertial mass="{mass:.4f}" pos="{f(center)}" fullinertia="{f([tensor[0, 0], tensor[1, 1], tensor[2, 2], tensor[0, 1], tensor[0, 2], tensor[1, 2]])}"/>']
        geoms(link, pad + "  ")
    print(f"  moving parts without the gripper: {total:.2f}, gripper as modeled: {sum(p['kg'] for p in parts if ON_GRIPPER(p)):.2f}")
    n = LAYOUT["lengths_m"]
    out += [f'{pad}  <site name="flange" pos="0 0 {f(n["wrist_to_flange"])}" size="0.005"/>',
            f'{pad}  <site name="grasp" pos="0 0 {f(n["wrist_to_flange"] + n["flange_to_grasp"])}" size="0.005" rgba="0.96 0.45 0.19 1"/>']
    out += ["      " + "  " * i + "</body>" for i in reversed(range(6))]
    out += ["    </body>", "  </worldbody>", "  <contact>"] + [f'    <exclude body1="{a}" body2="{b}"/>' for a, b in (("base", "link1"),)] + ["  </contact>", "  <actuator>"]
    moved = [0.35, 0.40, 0.12, 0.02, 0.02, 0.005]          # rough inertia each joint moves, kg m2, for the damping
    for joint, torque, inertia, a in zip(LAYOUT["joints"], low, moved, armature):
        torque = round(torque, 2)
        kp = torque / FULL_TORQUE_ERROR_RAD
        out.append(f'    <position name="{joint["name"]}" joint="{joint["name"]}" kp="{kp:.0f}" kv="{2 * math.sqrt(kp * (inertia + a)):.2f}" forcerange="{-torque} {torque}" inheritrange="1"/>')
    out += ["  </actuator>", "</mujoco>", ""]
    (OUT / "arm.xml").write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("Torque limits, N·m:", " ".join(f"{t:.2f}" for t in low))
    print("Wrote sim/arm.xml")


if __name__ == "__main__":
    main()
