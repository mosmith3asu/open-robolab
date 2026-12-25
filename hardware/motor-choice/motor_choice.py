"""Check the chosen motor and gear ratio at each joint.

Reads drives.json and prints the numbers used in docs/motor-choice.md: torque
margin, stall torque, how the arm sinks when power is lost, and cost.

Uses the maker's torque-speed graph for each motor, and a similar motor's graph
as a cross-check. The results are estimates.
Needs only the Python standard library.
"""

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gearbox-comparison"))
from gearbox_sizing import CONNECTOR_LIMIT_NM, LOADS, OZ_IN, SEVENTH  # noqa: E402

REACH = 500
RAMP_S = 0.25   # time to full speed, from the motion in joint_loads.py
POLE_PAIRS = 50  # any 1.8 degree stepper

# The maker's 24 V pull-out graphs, read by eye: turns per second -> N*m.
# Holding torque is for the motor on the graph. The 17HS4401 has no graph of its
# own, so it uses the 17HS16-2004S1's, scaled by holding torque.
MAKER = {
    "23HE22-2804S": {"holding_nm": 1.24, "points": [
        (0.5, 0.82), (1.25, 0.88), (3.75, 0.82), (5, 0.82), (6.25, 0.78), (7.5, 0.72), (10, 0.60),
        (12.5, 0.46), (15, 0.36), (17.5, 0.26), (20, 0.18), (22.5, 0.14)]},
    "17HS19-2004S1": {"holding_nm": 0.59, "points": [
        (1, 0.30), (1.5, 0.43), (2, 0.43), (2.5, 0.42), (5, 0.42), (6.25, 0.40), (7.5, 0.39), (10, 0.33),
        (12.5, 0.23)]},
    "17HS16-2004S1": {"holding_nm": 0.45, "points": [
        (1, 0.22), (1.5, 0.34), (2, 0.33), (2.5, 0.32), (3.75, 0.315), (5, 0.31), (6.25, 0.30), (7.5, 0.29),
        (8.75, 0.28)]},
    "17HS08-1004S": {"holding_nm": 0.16, "points": [
        (0.75, 0.120), (2.5, 0.121), (3.75, 0.124), (6.25, 0.123), (7.5, 0.126), (8.75, 0.145), (10, 0.145),
        (11.25, 0.127), (12.5, 0.125)]},
}

# Cross-check: Applied Motion motors at 24 V, read by eye from the graphs in the
# STR2 and STR4 drive manuals: turns per second -> oz-in. Each is the weaker
# published graph of that motor. For HT23-598 it is the 48 V graph in series,
# which is electrically the same as 24 V in parallel.
CROSS = {
    "HT23-598": {"holding_oz_in": 158, "current_a": 4.24, "inductance_mh": 1.4,
                 "points": [(1, 136), (2, 130), (3, 123), (4, 119), (5, 113), (10, 90), (15, 65), (20, 46),
                         (25, 28), (30, 26), (40, 24)]},
    "HT17-275": {"holding_oz_in": 77.9, "current_a": 1.70, "inductance_mh": 3.2,
                 "points": [(1, 48), (3, 46), (5, 44), (10, 31), (15, 28), (20, 19), (25, 17), (30, 14), (40, 10)]},
    "HT17-271": {"holding_oz_in": 52.4, "current_a": 1.70, "inductance_mh": 3.0,
                 "points": [(1, 37.5), (3, 34.5), (5, 34), (10, 27.5), (15, 20), (20, 15), (25, 12), (30, 10), (40, 8)]},
    "HT17-268": {"holding_oz_in": 31.2, "current_a": 1.34, "inductance_mh": 2.5,
                 "points": [(1, 27), (3, 25), (5, 24), (10, 23), (15, 20), (20, 17), (25, 13), (30, 11), (40, 8)]},
}

# Joints with one case only: heavy torque (N*m) and full speed (rad/s) from
# docs/joint-loads.md. J1 includes 0.4 N*m for an unlevel desk.
LIGHT = {"J1": (1.5, 1.56), "J4": (1.8, 1.57), "J5": (1.8, 1.76), "J6": (0.2, 1.57)}
HOLD = {"J2": (9.9, 12.1), "J3": (4.8, 5.7)}  # N*m, middle and heavy, same document


def interpolate(points, x):
    """Value at x. Past the last point, torque falls as 1/speed (constant power)."""
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1] * points[-1][0] / x
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def motor_torque(motor, turns_per_s, graph, limit):
    """Pull-out torque (N*m) with the driver at `limit` times the rated current.

    Lower current caps the torque at low speed. At high speed the voltage is the
    limit instead, so the graph still holds there.
    """
    if graph == "maker":
        curve = MAKER[motor["curve_from"]]
        points = [(x, y * min(1.0, motor["holding_nm"] / curve["holding_nm"])) for x, y in curve["points"]]
        return min(interpolate(points, turns_per_s), limit * max(y for _, y in points))
    # A motor with more inductance times current runs out of voltage sooner, so
    # its speed axis shrinks. Torque is scaled by holding torque, never up.
    curve = CROSS[motor["cross_check"]]
    scale = min(1.0, motor["holding_nm"] / (curve["holding_oz_in"] * OZ_IN)) * OZ_IN
    x = turns_per_s * motor["inductance_mh"] * motor["current_a"] / (curve["inductance_mh"] * curve["current_a"])
    return min(interpolate(curve["points"], x) * scale, limit * motor["holding_nm"])


def margin(motor, ratio, cases, efficiency, graph, share=1.0, limit=1.0):
    """Smallest motor torque over needed torque. `share` scales the tool speed.

    The torque to spin up the rotor is added to the joint's torque. `limit` is
    the driver's current as a share of the motor's rating, which caps torque.
    """
    found = []
    for torque, speed in cases:
        rotor = motor["rotor_inertia_kg_m2"] * ratio * speed / RAMP_S
        needed = torque / (ratio * efficiency) + rotor
        found.append(motor_torque(motor, speed * share * ratio / (2 * math.pi), graph, limit) / needed)
    return min(found)


def joint_cases(joint, masses):
    return LOADS[REACH][joint, masses] if joint in ("J2", "J3") else [LIGHT[joint]]


def sink(motor, ratio, efficiency, load):
    """Peak holding-back torque at the joint with shorted windings, and sink speed (rad/s).

    Shorted windings only resist turning, so the joint sinks slowly. Gear loss
    helps here. Returns None for the speed if the load is above the peak.
    """
    constant = motor["holding_nm"] / (math.sqrt(2) * motor["current_a"])  # N*m per A
    inductance, resistance = motor["inductance_mh"] / 1000, motor["resistance_ohm"]
    peak = constant**2 / (2 * POLE_PAIRS * inductance)
    used = load * efficiency / ratio / peak
    if used > 1:
        return peak * ratio / efficiency, None
    x = (1 - math.sqrt(1 - used**2)) / used
    return peak * ratio / efficiency, x * resistance / (POLE_PAIRS * inductance) / ratio


def main():
    data = json.loads((HERE / "drives.json").read_text())
    motors, joints, efficiency = data["motors"], data["joints"], data["gearbox_efficiency"]

    print("Margin at 0.25 m/s, 24 V: maker's graph, then the cross-check")
    for joint, pick in joints.items():
        motor = motors[pick["motor"]]
        for masses in ("middle", "heavy") if joint in HOLD else ("heavy",):
            cases = joint_cases(joint, masses)
            cells = [margin(motor, pick["ratio"], cases, efficiency, g, limit=pick.get("current_limit", 1.0)) for g in ("maker", "cross")]
            print(f"  {joint} {pick['motor']:<14}{pick['ratio']:>3}:1 {masses:<7}{cells[0]:5.2f} {cells[1]:5.2f}")
    heavy = LOADS[REACH]["J2", "heavy"]
    seventh = [(torque * SEVENTH / heavy[0][0], speed) for torque, speed in heavy]
    pick = joints["J2"]
    cells = [margin(motors[pick["motor"]], pick["ratio"], seventh, efficiency, g) for g in ("maker", "cross")]
    print(f"  J2 with a 7th joint, heavy, full current: {cells[0]:.2f} {cells[1]:.2f}")

    print("\nMargin by ratio at full current (middle, heavy, heavy cross-check)")
    for joint in HOLD:
        motor = motors[joints[joint]["motor"]]
        for ratio in (20, 25, 30, 36, 45):
            print(f"  {joint} {ratio}:1 " + " ".join(
                f"{margin(motor, ratio, joint_cases(joint, m), efficiency, g):.2f}"
                for m, g in (("middle", "maker"), ("heavy", "maker"), ("heavy", "cross"))))

    print("\nMargin at the chosen ratio by gearbox efficiency (heavy)")
    for joint in HOLD:
        pick = joints[joint]
        print(f"  {joint} " + ", ".join(
            f"{e:.2f}: {margin(motors[pick['motor']], pick['ratio'], joint_cases(joint, 'heavy'), e, 'maker', limit=pick['current_limit']):.2f}"
            for e in (0.65, 0.80, 0.90)))

    print("\nElbow margin by tool speed (middle, heavy, heavy cross-check)")
    pick = joints["J3"]
    for tool_speed in (0.25, 0.22, 0.20, 0.18, 0.15, 0.10):
        print(f"  {tool_speed:.2f} m/s: " + " ".join(
            f"{margin(motors[pick['motor']], pick['ratio'], joint_cases('J3', m), efficiency, g, tool_speed / 0.25, pick['current_limit']):.2f}"
            for m, g in (("middle", "maker"), ("heavy", "maker"), ("heavy", "cross"))))

    print("\nStall torque (N*m), with gear loss and without: full current, then with the current limit")
    for joint, pick in joints.items():
        stall = motors[pick["motor"]]["holding_nm"] * pick["ratio"]
        limit = pick.get("current_limit", 1.0)
        print(f"  {joint}: {stall * efficiency:.1f} {stall:.1f}, {stall * efficiency * limit:.1f} {stall * limit:.1f}"
              + ("  over the connector limit at full current" if stall > CONNECTOR_LIMIT_NM else ""))

    print("\nPower lost, windings shorted: peak resistance (N*m), sink speed at the worst pose (degrees/s)")
    for joint, loads in HOLD.items():
        pick = joints[joint]
        for masses, load in zip(("middle", "heavy"), loads):
            peak, speed = sink(motors[pick["motor"]], pick["ratio"], efficiency, load)
            print(f"  {joint} {masses}: {peak:.1f}, " + ("too weak" if speed is None else f"{math.degrees(speed):.1f}"))


if __name__ == "__main__":
    main()
