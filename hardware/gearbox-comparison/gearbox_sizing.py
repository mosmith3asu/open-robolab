"""Check gearbox types against the arm's joint loads.

Prints the numbers used in docs/gearbox-comparison.md:
  1. tooth stress in published tests of printed PLA gears, to set a limit
  2. the gear ratios at which one NEMA-17 can drive J2 and J3
  3. calculated efficiency of split-ring and two-stage planetary gears
  4. rough gear sizes for the shoulder and elbow

Everything is an estimate. Needs only the Python standard library.
"""

import math

# --- Inputs -----------------------------------------------------------------

# Torque (N*m) and speed (rad/s) from docs/joint-loads.md:
# (stretched out, then in the working area) for middle and heavy masses.
LOADS = {
    ("J2", "middle"): [(12.0, 0.46), (8.5, 1.56)],
    ("J2", "heavy"): [(14.6, 0.46), (10.6, 1.56)],
    ("J3", "middle"): [(5.7, 0.72), (3.9, 2.70)],
    ("J3", "heavy"): [(6.8, 0.72), (4.9, 2.70)],
}

# Example NEMA-17 (Applied Motion STM17R-3, 0.48 N*m holding, 1.8 A).
# Read by eye from the datasheet graph: motor turns per second -> oz-in.
OZ_IN = 0.00706155
CURVE = {
    24: [(0, 64), (4, 61.5), (5, 59), (6, 53.5), (8, 45), (10, 38.5), (15, 25.5),
         (20, 19), (25, 15), (30, 12.4), (40, 8.6), (50, 6.2)],
    48: [(0, 64), (4, 61.5), (10, 57.5), (15, 50.5), (20, 39.5), (25, 32),
         (30, 26.7), (40, 19.2), (50, 15)],
}

TOOTH_LIMIT_MPA = 15.0   # chosen from section 1, below every published failure
LOAD_SHARE = 1.3         # assumed: the busiest planet carries 30% more than average


# --- Helpers ----------------------------------------------------------------

def lewis_y(teeth):
    """Lewis form factor for 20 degree full-depth teeth (common curve fit)."""
    return math.pi * (0.154 - 0.912 / teeth)


def tooth_stress(force_n, width_mm, module_mm, teeth):
    """Lewis bending stress in MPa, all load on one tooth."""
    return force_n / (width_mm * module_mm * lewis_y(teeth))


def motor_torque(turns_per_s, volts):
    points = CURVE[volts]
    if turns_per_s >= points[-1][0]:
        return 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= turns_per_s <= x1:
            return (y0 + (y1 - y0) * (turns_per_s - x0) / (x1 - x0)) * OZ_IN


def margin(cases, ratio, efficiency, volts):
    """Smallest motor torque divided by needed torque, over both cases."""
    return min(motor_torque(speed * ratio / (2 * math.pi), volts) * ratio * efficiency / torque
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

def usable_ratios():
    print("\n2. Best ratio for one NEMA-17, and the torque margin there")
    for volts in (24, 48):
        for (joint, masses), cases in LOADS.items():
            for efficiency in (0.65, 0.80, 0.90):
                best = max(range(5, 151), key=lambda n: margin(cases, n, efficiency, volts))
                ok = [n for n in range(5, 151) if margin(cases, n, efficiency, volts) >= 1.5]
                span = f"{ok[0]} to {ok[-1]}" if ok else "none"
                print(f"   {volts} V {joint} {masses:<6} efficiency {efficiency:.2f}: best {best:>3}:1, "
                      f"margin {margin(cases, best, efficiency, volts):.2f}, ratios with 1.5 margin: {span}")
    print("   Lightly loaded joints: smallest ratio with 1.5 margin, efficiency 0.80, ignoring speed")
    for joint, torque in [("J1", 1.2 + 0.4), ("J4", 1.8), ("J5", 1.8), ("J6", 0.2)]:
        ratios = ", ".join(f"{torque * 1.5 / 0.8 / holding:.1f}:1 with a {holding} N*m motor" for holding in (0.45, 0.157))
        print(f"      {joint}: {ratios}")
    for (joint, masses), cases in LOADS.items():
        slow = [(torque, speed * 0.6) for torque, speed in cases]
        best = max(range(5, 151), key=lambda n: margin(slow, n, 0.8, 24))
        print(f"   24 V {joint} {masses:<6} at 0.15 m/s, efficiency 0.80: best {best}:1, "
              f"margin {margin(slow, best, 0.8, 24):.2f}")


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
    joint_sizes("J2", 14.6, 1.25)
    joint_sizes("J3", 6.8, 1.0)
