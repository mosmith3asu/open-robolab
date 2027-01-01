"""Build the MuJoCo model of the arm that the simulation uses, from the 3D design of the zigzag arm.

Reads hardware/simple-arm/zigzag/sim/arm.xml with its meshes. Writes software/open_robolab/sim/arm.xml and the
meshes that can be seen, in sim/meshes. Joints, masses, motors and shapes stay as they are in the design. This only
leaves out parts that are hidden inside others, and names the shapes that can touch something, so that programs can
say what would collide. Explained in docs/physics-model.md.

Run it from the repository again whenever the design changes. Users of the simulation don't need it. Needs only
Python.
"""

import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HARDWARE = REPO / "hardware"
DESIGN = HARDWARE / "simple-arm/zigzag/sim"
SIM = REPO / "software/open_robolab/sim"
OUTPUT = SIM / "arm.xml"
NAME = "zigzag"  # saved with recordings and models, so that they aren't mixed up with those of another arm

# Inside other parts. In 120 random poses and views, they filled at most 1 of 1000 pixels of their neighbors
HIDDEN = ("shoulder-connector-gearbox-side", "shoulder-connector-upper-arm-side", "elbow-connector-gearbox-side",
          "elbow-connector-upper-arm-side", "forearm-connector-arm-side", "forearm-connector-module-side",
          "J4-servo", "J5-servo")
# The shapes that can touch something, in the order of the design
TOUCH = {
    "base": ("base",),
    "link1": ("turning_plate", "waist", "shoulder", "shoulder_motor"),
    "link2": ("upper_arm", "upper_arm_lower_end", "upper_arm_upper_end"),
    "link3": ("elbow", "elbow_motor", "forearm"),
    "link4": ("forearm_roll", "wrist_neck", "wrist_servo", "wrist_servo_end", "wrist_fork", "wrist_fork_end"),
    "link5": ("wrist_hinge", "hand"),
    "link6": ("tool_connector",),
}


def build():
    """The model as text, and the names of the meshes it needs."""
    design = ET.parse(DESIGN / "arm.xml").getroot()
    design.set("model", "open_robolab_arm")
    assets = design.find("asset")
    for mesh in list(assets):
        if mesh.get("name") in HIDDEN:
            assets.remove(mesh)
    for body in design.iter("body"):
        names = iter(TOUCH[body.get("name")])
        for geom in body.findall("geom"):
            if geom.get("class") == "touch":
                geom.set("name", next(names))
            elif geom.get("mesh") in HIDDEN:
                body.remove(geom)
            else:
                geom.set("name", f"look_{geom.get('mesh')}")
        if next(names, None):
            raise ValueError(f"the design has fewer shapes in {body.get('name')} than expected. Update TOUCH")
    ET.indent(design)
    about = ("<!-- Made by software/scripts/build_arm_model.py from hardware/simple-arm/zigzag. Don't edit by hand.\n"
             "     Explained in docs/physics-model.md. SI units and radians. Masses are estimated and torques calculated.\n"
             "     Nothing here has been measured. -->\n")
    return about + ET.tostring(design, encoding="unicode") + "\n", [f"{mesh.get('name')}.stl" for mesh in assets]


def read_joints():
    """What the design says about each joint: name, range, torque at low and at full speed, and full speed. SI units."""
    design = ET.parse(DESIGN / "arm.xml").getroot()
    values = {item.get("name"): [float(v) for v in item.get("data").split()] for item in design.iter("numeric")}
    joints = [joint for joint in design.iter("joint") if joint.get("name")]
    motors = {motor.get("joint"): motor for motor in design.find("actuator")}
    return [{"name": joint.get("name"), "range_rad": [float(v) for v in joint.get("range").split()],
             "low_speed_torque_nm": float(motors[joint.get("name")].get("forcerange").split()[1]),
             "full_speed_torque_nm": full, "max_speed_rad_s": speed}
            for joint, full, speed in zip(joints, values["full_speed_torque_nm"], values["full_speed_rad_s"])]


if __name__ == "__main__":
    text, meshes = build()
    (SIM / "meshes").mkdir(exist_ok=True)
    for mesh in meshes:
        shutil.copyfile(DESIGN / "meshes" / mesh, SIM / "meshes" / mesh)
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(REPO)} and {len(meshes)} meshes")
