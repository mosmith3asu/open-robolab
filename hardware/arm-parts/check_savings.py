"""Check what the cost-saving ideas do to the motors, the axle and the motor hubs.

Prints the numbers used in docs/cost-review.md. Needs numpy, takes under a minute
on four cores. Uses the project's own joint loads and motor graphs, so the
results are estimates like those.
"""

import copy
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

HARDWARE = Path(__file__).resolve().parent.parent
for folder in ("joint-loads", "joint-layout", "motor-choice", "gearbox-comparison"):
    sys.path.insert(0, str(HARDWARE / folder))
import joint_loads as jl  # noqa: E402
import motor_choice as mc  # noqa: E402

LAYOUT = json.loads((HARDWARE / "joint-layout/layout.json").read_text())
LOADS = json.loads((HARDWARE / "joint-loads/loads.json").read_text())
MOTORS = json.loads((HARDWARE / "motor-choice/drives.json").read_text())["motors"]
# D-181: the 23HS22-2804D borrows the old shoulder motor's graph, scaled by holding torque.
MOTORS["23HS22-2804D"] = dict(MOTORS["23HE22-2804S"], holding_nm=1.2)

# Part masses in kg (light, middle, heavy) that differ from loads.json.
# D-182: a 17HS19 at J4 and a 17HS4401 at J5, 0.17 and 0.08 to 0.16 kg heavier.
NOW = {"J4 drive": [0.47, 0.57, 0.67], "J5 drive": [0.33, 0.47, 0.61]}
# Our estimates: one or two 0.07 kg servos per joint, plus printed brackets.
J6_SERVO = {"J6 drive": [0.08, 0.11, 0.15]}
WRIST_SERVOS = {"J4 drive": [0.30, 0.40, 0.50], "J5 drive": [0.18, 0.22, 0.27], **J6_SERVO}
NO_J4 = {"J4 drive": [0.0, 0.0, 0.0], "J5 drive": NOW["J5 drive"]}

CASES = [  # name, masses, payload (kg), fallback reach
    ("Today (D-181, D-182)", NOW, 0.75, False),
    ("Servo at J6 only", {**NOW, **J6_SERVO}, 0.75, False),
    ("Servos at J5 and J6", WRIST_SERVOS, 0.75, False),
    ("No J4, five joints", NO_J4, 0.75, False),
    ("0.5 kg payload", NOW, 0.5, False),
    ("400 mm reach", NOW, 0.75, True),
    ("Servos and 0.5 kg", WRIST_SERVOS, 0.5, False),
]
PICKS = [("J2", "23HS22-2804D", 36, 0.85), ("J3", "17HS19-2004S1", 36, 0.8), ("J2", "17HS19-2004S1", 45, 1.0)]


def evaluate(case):
    name, masses, payload, fallback = case
    loads, layout = copy.deepcopy(LOADS), LAYOUT
    loads["payload"]["mass_kg"] = payload
    for part in loads["parts"]:
        part["mass_kg"] = masses.get(part["name"], part["mass_kg"])
    if fallback:
        layout, loads = jl.with_fallback_reach(layout, loads)
    motion, gravity = loads["motion"], loads["gravity_m_s2"]
    speed = jl.joint_speeds(layout, motion)
    text = f"{name:<22}"
    for masses_name in ("middle", "heavy"):
        parts = jl.build_parts(layout, loads, masses_name)
        moving, pose = jl.worst(layout, lambda q: jl.moving_torque(layout, parts, q, speed, motion, gravity))
        working, _ = jl.working_torque(layout, parts, motion, gravity)
        slow = [jl.capped(layout, pose[i], speed, motion)[0][i] for i in range(6)]
        for joint, motor, ratio, limit in PICKS:
            i = jl.JOINTS.index(joint)
            both = [(moving[i], slow[i]), (working[i], speed[i])]
            text += "  " + "/".join(f"{mc.margin(MOTORS[motor], ratio, both, 0.8, graph, limit=limit):.2f}"
                                    for graph in ("maker", "cross"))
        text += f"  J5 {moving[4]:.2f} N·m  |"
    return text


def main():
    print("Margin, maker's graph / cross-check: J2 as chosen, J3 as chosen, J2 with a NEMA-17 at 45:1")
    print("First with middle masses, then with heavy masses")
    with Pool() as pool:
        for line in pool.imap(evaluate, CASES):
            print("  " + line, flush=True)

    print("\nWrist margins with lossier gears, planets turning on plain pins (80%, then 65% efficient)")
    for joint, motor, ratio in (("J4", "17HS19-2004S1", 16), ("J5", "17HS4401", 16), ("J6", "17HS08-1004S", 4)):
        print(f"  {joint} " + ", ".join(f"{mc.margin(MOTORS[motor], ratio, [mc.LIGHT[joint]], e, 'maker'):.1f}"
                                        for e in (0.80, 0.65)))

    print("\n8 mm steel rod as the only axle of J1, in two 608 bearings 100 mm apart")
    stiffness = 200e9 * math.pi * 0.008**4 / 64
    for torque in (13.0, 40.0):
        tilt = torque * 0.1 / (3 * stiffness)
        print(f"  {torque:.0f} N·m: bends {math.degrees(tilt):.2f} degrees, {500 * tilt:.1f} mm at 500 mm, "
              f"stress {32 * torque / (math.pi * 0.008**3) / 1e6:.0f} MPa")
    print("8 mm rod as the far-side axle of the shoulder, fork 100 mm wide")
    print(f"  load on it {38.5 / 2 + 2.0 / 0.1:.0f} N working")

    print("\nPressure of a 5 mm motor shaft's flat on a printed hole, 15 mm long")
    flat = 2 * math.sqrt(2.5**2 - 2.0**2) / 1000
    for joint, torque in (("J1", 1.5 / 8 / 0.8), ("J3 at its current limit", 0.472), ("J4 and J5", 1.8 / 16 / 0.8)):
        print(f"  {joint}: {torque:.2f} N·m, {12 * torque / (flat**2 * 0.015) / 1e6:.0f} MPa")

    print("\nShare of an ST3215's stall torque (2.94 N·m) and rated torque (0.98 N·m)")
    for joint, torque, servos in (("J5 with two servos, worst pose", 1.8, 2), ("J5 with one", 1.8, 1),
                                  ("J5 with two, gripper down", 0.31, 2), ("J6", 0.2, 1)):
        print(f"  {joint}: {torque / servos / 2.94:.0%} and {torque / servos / 0.98:.0%}")


if __name__ == "__main__":
    main()
