"""Check gearbox types against the arm's joint loads.

Prints the numbers used in docs/gearbox-comparison.md:
  1. tooth stress in published tests of printed PLA gears, to set a limit
  2. the gear ratios at which one motor can drive J2 and J3
  3. calculated efficiency of split-ring and two-stage planetary gears
  4. rough gear sizes for the shoulder and elbow

Everything is an estimate. Needs only the Python standard library.
"""

import math

# --- Inputs -----------------------------------------------------------------

# Torque (N*m) and speed (rad/s) from docs/joint-loads.md, by reach in mm:
# (stretched out, then in the working area) for middle and heavy masses.
LOADS = {
    500: {
        ("J2", "middle"): [(10.7, 0.50), (7.2, 1.76)],
        ("J2", "heavy"): [(13.0, 0.50), (9.0, 1.76)],
        ("J3", "middle"): [(5.2, 0.77), (3.5, 3.03)],
        ("J3", "heavy"): [(6.2, 0.77), (4.3, 3.03)],
    },
    400: {
        ("J2", "middle"): [(8.2, 0.63), (4.6, 2.45)],
        ("J2", "heavy"): [(9.9, 0.63), (5.8, 2.45)],
        ("J3", "middle"): [(4.2, 0.91), (2.5, 4.35)],
        ("J3", "heavy"): [(5.0, 0.91), (3.1, 4.35)],
    },
}
# Shoulder torque (N*m) with a 7th joint, mock sensor and full payload, heavy
# masses, at 500 mm, from docs/connector-requirements.md. The working-area torque
# is scaled up by the same share.
SEVENTH = 18.1

# Example motors from one maker, all with drives set to the motor's full current.
# Read by eye from the datasheet graphs: motor turns per second -> oz-in.
#   NEMA-17: Applied Motion STM17R-3, 0.48 N*m holding, 1.8 A
#   NEMA-23 short: STM23R-2, 0.88 N*m holding, 5 A
#   NEMA-23 long: STM23R-3, 1.48 N*m holding, 5 A
OZ_IN = 0.00706155
CURVES = {
    "NEMA-17": {
        24: [(0, 64), (4, 61.5), (5, 59), (6, 53.5), (8, 45), (10, 38.5), (15, 25.5),
             (20, 19), (25, 15), (30, 12.4), (40, 8.6), (50, 6.2)],
        48: [(0, 64), (4, 61.5), (10, 57.5), (15, 50.5), (20, 39.5), (25, 32),
             (30, 26.7), (40, 19.2), (50, 15)],
    },
    "NEMA-23 short": {
        24: [(0, 124), (4, 124), (5, 121), (7.5, 104), (10, 88), (15, 62), (20, 46.5),
             (30, 32), (40, 23), (50, 18)],
        48: [(0, 124), (5, 123), (10, 121), (15, 107), (20, 93), (25, 78), (30, 63.5),
             (40, 48), (50, 33)],
    },
    "NEMA-23 long": {
        24: [(0, 206), (1, 206), (3, 200), (5, 183), (7.5, 132), (10, 90), (12, 72),
             (15, 58.5), (20, 48), (30, 36), (40, 26), (50, 18)],
        48: [(0, 208), (1, 208), (5, 204), (10, 187), (15, 143), (17.5, 115), (20, 97),
             (30, 76), (40, 55), (50, 43)],
    },
}
MOTORS = {"J2": ("NEMA-17", "NEMA-23 short", "NEMA-23 long"), "J3": ("NEMA-17",)}
CONNECTOR_LIMIT_NM = 40.0  # design bending in docs/connector-requirements.md

TOOTH_LIMIT_MPA = 15.0   # chosen from section 1, below every published failure
LOAD_SHARE = 1.3         # assumed: the busiest planet carries 30% more than average


# --- Helpers ----------------------------------------------------------------

def lewis_y(teeth):
    """Lewis form factor for 20 degree full-depth teeth (common curve fit)."""
    return math.pi * (0.154 - 0.912 / teeth)


def tooth_stress(force_n, width_mm, module_mm, teeth):
    """Lewis bending stress in MPa, all load on one tooth."""
    return force_n / (width_mm * module_mm * lewis_y(teeth))


def motor_torque(motor, turns_per_s, volts):
    points = CURVES[motor][volts]
    if turns_per_s >= points[-1][0]:
        return 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= turns_per_s <= x1:
            return (y0 + (y1 - y0) * (turns_per_s - x0) / (x1 - x0)) * OZ_IN


def margin(motor, cases, ratio, efficiency, volts):
    """Smallest motor torque divided by needed torque, over both cases."""
    return min(motor_torque(motor, speed * ratio / (2 * math.pi), volts) * ratio * efficiency / torque
               for torque, speed in cases)


# --- 1. Tooth stress in published tests ---------------------------------------

def published_stress():
    print("1. Tooth stress in published tests (MPa)")
    # Compound planetary, arXiv 2611.24142: 18-tooth sun, module 0.6 mm, 11.2 mm wide,
    # 3 planets, ratio 14, efficiency 0.906. Equal sharing assumed.
    sun_radius_m = 18 * 0.6 / 2 / 1000
    for torque, outcome in [(8, "12 h, no failure"), (28, "sun stripped after 37 min")]:
        force = torque / 14 / 0.906 / 3 / sun_radius_m
        print(f"   {torque:>4} N*m at output: {tooth_stress(force, 11.2, 0.6, 18):5.1f}   {outcome}")
    # Spur pair, Research Square rs-5284212: module 1 mm, 10 mm wide, 1.5 N*m on a
    # 45-tooth driver, 30-tooth driven gear.
    force = 1.5 / (0.045 / 2)
    print(f"   spur pair:         {tooth_stress(force, 10, 1.0, 30):5.1f}   tooth broke after 1.18 million cycles")


# --- 2. Usable ratios ---------------------------------------------------------

def best_ratio(motor, cases, efficiency, volts, target=1.5):
    """Best ratio, the margin there, and the lowest and highest ratio meeting the target."""
    margins = {n: margin(motor, cases, n, efficiency, volts) for n in range(5, 151)}
    best = max(margins, key=margins.get)
    enough = [n for n, m in margins.items() if m >= target]
    return best, margins[best], (enough[0], enough[-1]) if enough else None


def usable_ratios():
    print("\n2. Best ratio for each motor, and the torque margin there")

    def line(motor, name, cases, efficiency, volts):
        best, top, span = best_ratio(motor, cases, efficiency, volts)
        holding = CURVES[motor][volts][0][1] * OZ_IN
        text = f"{span[0]} to {span[1]}" if span else "none"
        print(f"   {volts} V {name:<22} {motor:<14} efficiency {efficiency:.2f}: best {best:>3}:1, margin {top:.2f}, "
              f"ratios with 1.5 margin: {text}"
              + (f", stall at the lowest {holding * span[0] * efficiency:.0f} N*m" if span else ""))

    for reach, loads in LOADS.items():
        for tool_speed in (0.25, 0.15):
            print(f"   -- {reach} mm reach, {tool_speed} m/s")
            for volts in (24, 48):
                for (joint, masses), cases in loads.items():
                    slowed = [(torque, speed * tool_speed / 0.25) for torque, speed in cases]
                    for motor in MOTORS[joint]:
                        line(motor, f"{joint} {masses}", slowed, 0.80, volts)
    print("   -- 500 mm reach, 0.25 m/s, 24 V, other gearbox efficiencies")
    for (joint, masses), cases in LOADS[500].items():
        for motor in MOTORS[joint]:
            for efficiency in (0.65, 0.90):
                line(motor, f"{joint} {masses}", cases, efficiency, 24)
    print("   -- 500 mm reach with a 7th joint, 24 V")
    heavy = LOADS[500]["J2", "heavy"]
    extra = [(torque * SEVENTH / heavy[0][0], speed) for torque, speed in heavy]
    for motor in MOTORS["J2"]:
        line(motor, "J2 heavy, 7th joint", extra, 0.80, 24)
    print(f"   Highest ratio that keeps the shoulder's stall torque under {CONNECTOR_LIMIT_NM:.0f} N*m, by gearbox efficiency")
    for motor in MOTORS["J2"]:
        holding = CURVES[motor][24][0][1] * OZ_IN
        print(f"      {motor}: " + ", ".join(f"{CONNECTOR_LIMIT_NM / holding / e:.0f}:1 at {e:.2f}" for e in (0.80, 0.90, 1.0)))
    print("   -- 500 mm reach, 0.25 m/s, 24 V, efficiency 0.80: margin at set ratios, middle / heavy / 7th joint")
    for motor in MOTORS["J2"]:
        cells = [f"{n}:1 " + " / ".join(f"{margin(motor, c, n, 0.80, 24):.2f}" for c in (LOADS[500]["J2", "middle"], heavy, extra))
                 for n in (25, 30, 36, 40, 45, 50)]
        print(f"      J2 {motor}: " + ",  ".join(cells))
    print("   Fastest tool speed at which J3 keeps a 1.5 margin on 24 V, efficiency 0.80")
    for reach, loads in LOADS.items():
        for masses in ("middle", "heavy"):
            for tool_speed in (v / 100 for v in range(40, 4, -1)):
                slowed = [(torque, speed * tool_speed / 0.25) for torque, speed in loads["J3", masses]]
                best, top, _ = best_ratio("NEMA-17", slowed, 0.80, 24)
                if top >= 1.5:
                    print(f"      {reach} mm, {masses}: {tool_speed:.2f} m/s at {best}:1")
                    break
    print("   Lightly loaded joints: smallest ratio with 1.5 margin, efficiency 0.80, ignoring speed")
    for joint, torque in [("J1", 1.1 + 0.4), ("J4", 1.8), ("J5", 1.8), ("J6", 0.2)]:
        ratios = ", ".join(f"{torque * 1.5 / 0.8 / holding:.1f}:1 with a {holding} N*m motor" for holding in (0.45, 0.157))
        print(f"      {joint}: {ratios}")


# --- 3. Efficiency ------------------------------------------------------------

def split_ring(sun, p1, r1, p2, r2, mesh):
    """Ratio, efficiency driving forward, and whether friction alone holds a load.

    Sun drives, ring 1 is fixed, ring 2 is the output and the carrier is free.
    Seen from the carrier, power enters at the sun and ring 2 and leaves at
    ring 1, so ring 1's torque is reduced by two tooth contacts on each path.
    """
    i1, i2 = r1 / sun, r1 * p2 / (p1 * r2)
    ratio = (1 + i1) / (1 - i2)
    torque_gain = (1 + mesh ** 2 * i1) / (1 - mesh ** 2 * i2)
    return ratio, torque_gain / ratio, mesh ** 2 <= i2


def two_stage(sun, ring, mesh):
    stage = (sun + mesh * mesh * ring) / (sun + ring)
    return ((sun + ring) / sun) ** 2, stage ** 2


def efficiencies():
    print("\n3. Calculated efficiency at several tooth contact efficiencies")
    for mesh in (0.99, 0.97, 0.95, 0.93):
        n1, e1 = two_stage(15, 75, mesh)
        n2, e2, holds = split_ring(*SPLIT, mesh)
        print(f"   contact {mesh}: two-stage {n1:.0f}:1 {e1:.2f},  split ring {n2:.0f}:1 {e2:.2f}"
              f"{', holds a load by itself' if holds else ''}")


# Split ring: sun, planet 1, ring 1, planet 2, ring 2. One module for all gears.
SPLIT = (18, 30, 78, 24, 72)


# --- 4. Rough sizes for the shoulder and elbow ----------------------------------

def joint_sizes(joint, torque, m):
    print(f"\n4. Tooth width for {joint}, {torque} N*m at {TOOTH_LIMIT_MPA:.0f} MPa")

    def width(force, module, teeth):
        return force / (TOOTH_LIMIT_MPA * module * lewis_y(teeth))

    # Two-stage planetary, last stage 6:1: sun 15, planets 30, ring 75.
    force = torque / 6 / 3 / (15 * m / 2000) * LOAD_SHARE
    print(f"   two-stage planetary: last stage {width(force, m, 15):.0f} mm wide, ring {75 * m:.0f} mm across the teeth")
    force = torque / 36 / 3 / (15 * m / 2000) * LOAD_SHARE
    print(f"                        first stage {width(force, m, 15):.0f} mm by strength")

    # Split ring: output torque acts on ring 2 through 3 planets.
    _, _, r1, p2, r2 = SPLIT
    force = torque / 3 / (r2 * m / 2000) * LOAD_SHARE
    print(f"   split ring: output ring {width(force, m, p2):.0f} mm wide, fixed ring about the same, "
          f"ring {r1 * m:.0f} mm across the teeth")

    # Plain gear pair as last stage: 15 teeth driving 60, one contact, module 2.
    m = 2.0
    force = torque / 4 / (15 * m / 2000)
    print(f"   plain gears: last pair {width(force, m, 15):.0f} mm wide, large gear {62 * m:.0f} mm, "
          f"pair {(75 + 4) * m:.0f} mm long")

    print(f"   direct drive: {torque / 0.59:.0f} NEMA-17 motors of 0.59 N*m, with no margin")


if __name__ == "__main__":
    published_stress()
    usable_ratios()
    efficiencies()
    joint_sizes("J2", 13.0, 1.25)
    joint_sizes("J3", 6.2, 1.0)
