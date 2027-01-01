"""Build the default testbed settings from the hardware data files.

Reads the lengths (joint-layout/layout.json), the joints' ranges, speeds and torques
(simple-arm/zigzag/sim/arm.xml), the desk and its working limits
(desk-layout/desk_layout.json), the arm's clamps
(supporting-hardware/supporting_hardware.json), the gripper (gripper/gripper.json) and
the tool speed (joint-loads/loads.json). Writes software/open_robolab/testbed.json,
which ships with the package. Explained in docs/settings.md.

Run it from the repository again whenever one of those files changes. Users of
the package don't need it. Needs only Python.
"""

import json

from build_arm_model import HARDWARE, NAME, REPO, read_joints
from build_scene import BASE_PLATE_THICKNESS_M, read

OUTPUT = REPO / "software/open_robolab/testbed.json"
# Values that are only assumed so far, and why. Remove a line once its value is settled.
PROVISIONAL = {"gripper.max_opening_m": "assumed until the gripper is designed"}


def build_settings():
    layout, loads, joints = read("joint-layout/layout.json"), read("joint-loads/loads.json"), read_joints()
    desk, gripper, supporting = (read(f) for f in (
        "desk-layout/desk_layout.json", "gripper/gripper.json", "supporting-hardware/supporting_hardware.json"))
    base = desk["zones"]["arm base"]

    def in_force(joint):  # the desk's limits, where the arm can turn that far
        (low, high), (least, most) = desk["working_limits_rad"][joint["name"]], joint["range_rad"]
        return [max(low, least), min(high, most)]

    return {
        "about": "Made by software/scripts/build_settings.py. Don't edit it. To change a value, give load_settings "
                 "a file of your own, as explained in docs/settings.md. SI units and radians.",
        "arm": {
            "name": NAME,
            "lengths_m": layout["lengths_m"],
            "joints": [{"name": joint["name"], "motion": planned["motion"], "axis": planned["axis"],
                        "min_rad": joint["range_rad"][0], "max_rad": joint["range_rad"][1],
                        **{key: joint[key] for key in ("max_speed_rad_s", "low_speed_torque_nm", "full_speed_torque_nm")}}
                       for planned, joint in zip(layout["joints"], joints)],
        },
        "limits": {
            "position_rad": {joint["name"]: in_force(joint) for joint in joints},
            "speed_rad_s": {joint["name"]: joint["max_speed_rad_s"] for joint in joints},
            "tool_speed_m_s": loads["motion"]["tool_speed_m_s"],
        },
        "gripper": {"max_opening_m": gripper["max_opening_m"]},
        "desk": desk["desk"],
        "obstacles": {
            "base_plate": {"min_m": base["min_m"], "max_m": [*base["max_m"][:2], BASE_PLATE_THICKNESS_M]},
            "left_clamp": supporting["zones"]["arm clamp, left"],
            "right_clamp": supporting["zones"]["arm clamp, right"],
            "table": desk["enclosure"]["table"],
            **desk["enclosure"]["walls"],
            "brace": desk["enclosure"]["brace"],
        },
        "provisional": PROVISIONAL,
    }


def build_text():
    return json.dumps(build_settings(), indent=2) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(build_text(), encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(REPO)}")
