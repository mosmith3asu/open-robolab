"""Build the default testbed settings from the hardware data files.

Reads the lengths and joint ranges (joint-layout/layout.json), the desk and its
working limits (desk-layout/desk_layout.json), the motors and gearing
(motor-choice/drives.json), the gripper (gripper/gripper.json), and the joint
speeds and torques calculated from them. Writes software/open_robolab/testbed.json,
which ships with the package. Explained in docs/settings.md.

Run it from the repository again whenever one of those files changes. Users of
the package don't need it. Needs numpy.
"""

import json

from build_arm_model import HARDWARE, REPO, read_inputs, torque_limits

OUTPUT = REPO / "software/open_robolab/testbed.json"
# Values that are only assumed so far, and why. Remove a line once its value is settled.
PROVISIONAL = {"gripper.max_opening_m": "assumed until the gripper is designed"}


def build_settings():
    layout, loads, drives = read_inputs()
    desk, gripper = (json.loads((HARDWARE / f).read_text(encoding="utf-8"))
                     for f in ("desk-layout/desk_layout.json", "gripper/gripper.json"))
    low, full, speed = ([round(float(v), 2) for v in values] for values in torque_limits(layout, loads, drives))
    names = [joint["name"] for joint in layout["joints"]]
    return {
        "about": "Made by software/scripts/build_settings.py. Don't edit it. To change a value, give load_settings "
                 "a file of your own, as explained in docs/settings.md. SI units and radians.",
        "arm": {
            "lengths_m": layout["lengths_m"],
            "joints": [{**joint, "max_speed_rad_s": v, "low_speed_torque_nm": a, "full_speed_torque_nm": b}
                       for joint, v, a, b in zip(layout["joints"], speed, low, full)],
        },
        "limits": {
            "position_rad": {name: desk["working_limits_rad"][name] for name in names},
            "speed_rad_s": dict(zip(names, speed)),
        },
        "gripper": {"max_opening_m": gripper["max_opening_m"]},
        "desk": desk["desk"],
        "provisional": PROVISIONAL,
    }


def build_text():
    return json.dumps(build_settings(), indent=2) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(build_text(), encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(REPO)}")
