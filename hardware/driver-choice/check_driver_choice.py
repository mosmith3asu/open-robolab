"""Check the proposed motor drivers, control board and home sensors.

Reads driver_choice.json, the motors in ../motor-choice/drives.json and the
prices in ../supporting-hardware/budget.csv. Prints the numbers used in
docs/driver-choice.md. Everything is calculated from listed values.
Needs only the Python standard library. Run from the repository root:

    python hardware/driver-choice/check_driver_choice.py
"""

import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARDWARE = HERE.parent
G = 9.81

# Full speed of each joint (rad/s), from docs/joint-loads.md
FULL_SPEED_RAD_S = {"J1": 1.56, "J2": 1.76, "J3": 3.03, "J4": 1.57, "J5": 1.76, "J6": 1.57}
RAMP_S = 0.25  # time to full speed, from the motion in joint_loads.py

failures = []


def report(what, passed, detail):
    print(f"{'ok  ' if passed else 'FAIL'}  {what}: {detail}")
    if not passed:
        failures.append(what)


def frame_bits(data_bytes):
    """Longest standard CAN frame with this much data, with stuff bits and the gap after it."""
    return 47 + 8 * data_bytes + (34 + 8 * data_bytes - 1) // 4


def motor_rpm(joint_rad_s, ratio):
    return joint_rad_s * ratio * 60 / (2 * math.pi)


def held_on_speed(motor, ratio, bus_v, diodes_v):
    """Joint speed (rad/s) at which the turning motor alone keeps this voltage on the 24 V line.

    The voltage per rad/s of one winding follows from the holding torque with both windings on.
    """
    volts_per_rad_s = motor["holding_nm"] / (math.sqrt(2) * motor["current_a"])
    return (bus_v + diodes_v) / volts_per_rad_s / ratio


def main():
    choice = json.loads((HERE / "driver_choice.json").read_text())
    drives = json.loads((HARDWARE / "motor-choice" / "drives.json").read_text())
    with open(HARDWARE / "supporting-hardware" / "budget.csv", newline="") as file:
        budget = {row["item"]: float(row["listed_usd"]) for row in csv.DictReader(file)}
    limits = choice["max_speed_rpm"]

    for name, joint in drives["joints"].items():
        motor, driver = drives["motors"][joint["motor"]], choice["drivers"][choice["driver_for_joint"][name]]
        current = motor["current_a"] * joint.get("current_limit", 1.0)
        rpm = motor_rpm(FULL_SPEED_RAD_S[name], joint["ratio"])
        report(f"{name} driver", motor["current_a"] <= driver["max_current_a"] and rpm <= limits["with_magnet"],
               f"set to {current:.1f} A of {driver['max_current_a']} A, motor at {rpm:.0f} rpm, "
               f"ramp {rpm / RAMP_S:.0f} rpm per s, 1 rpm is {math.degrees(2 * math.pi / 60 / joint['ratio']):.2f} deg/s "
               f"at the joint, home switch must repeat within +/-{180 / joint['ratio']:.1f} deg, "
               f"{'fits' if rpm <= limits['without_magnet'] else 'too fast'} without a magnet")

    bus = choice["bus"]
    bits = sum(frame_bits(n) for n in bus["bytes_per_joint_and_update"])
    for devices, what in ((7, "six joints and gripper"), (8, "with a 7th joint")):
        rate = devices * bits * bus["updates_per_s"]
        report(f"data bus, {what}", rate / bus["bit_rate"] < 0.7,
               f"{rate / bus['bit_rate']:.0%} at 1 Mbit/s, {rate / bus['default_bit_rate']:.0%} at the default 500 kbit/s")

    new_drivers = sum(choice["drivers"][d]["price_usd"] for d in choice["driver_for_joint"].values())
    board = sum(choice["control_board"].values())
    before = budget["Joint drivers"] + sum(budget[i] for i in choice["replaces_budget_items"])
    after = new_drivers + board + choice["home_switches_usd"]
    report("cost", after <= before, f"drivers {new_drivers:.2f}, control board {board:.2f}, switches "
           f"{choice['home_switches_usd']:.2f}, together {after:.2f}. Budget for the same jobs: {before:.2f}")

    relay = choice["relay"]
    plain_v = 24 * relay["assumed_release_share_of_24v"]
    zener_v = relay["zener_v"] + relay["relay_coil_v"] * relay["assumed_release_share_of_24v"]
    print("\nJoint speed at which a falling arm could keep the power-loss relay switched on (degrees/s)")
    for name in ("J2", "J3"):
        joint = drives["joints"][name]
        speeds = [math.degrees(held_on_speed(drives["motors"][joint["motor"]], joint["ratio"], v,
                                             relay["assumed_diode_drop_v"])) for v in (plain_v, zener_v)]
        print(f"  {name}: {speeds[0]:.0f} with a plain 24 V relay ({plain_v:.1f} V), "
              f"{speeds[1]:.0f} with a 12 V relay and {relay['zener_v']} V Zener diode ({zener_v:.1f} V)")

    extra_kg = drives["motors"]["17HS19-2004S1"]["mass_kg"] - drives["motors"]["17HS08-1004S"]["mass_kg"]
    print(f"\nA 17HS19-2004S1 at J5 adds {extra_kg:.2f} kg: {extra_kg * G * 0.175:.2f} N*m at the elbow "
          f"and {extra_kg * G * 0.350:.2f} N*m at the shoulder, arm stretched out")
    sys.exit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
