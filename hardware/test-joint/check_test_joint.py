"""Check the shoulder test joint and draw it.

Reads test_joint.json. Checks that the gears can be assembled, that parts clear
each other, that every printed part fits the bed, and estimates the stress in
the teeth and pins. Then draws the section and the gear view, and writes
test_joint_views.json, the three-view sheet that the 3D model is compared with.

Nothing here is measured. Needs numpy and matplotlib.
"""

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle

HERE = Path(__file__).parent
IMAGES = HERE.parents[1] / "docs" / "images"
D = json.loads((HERE / "test_joint.json").read_text())
G, M, S, R = D["gears"], D["motor"], D["along_axis_mm"], D["radius_mm"]
LEVER, RANGE, STAND, LOADS = D["lever"], D["range"], D["stand"], D["loads_nm"]

LOAD_SHARE = 1.3          # busiest planet carries 30% more than average, as in gearbox_sizing.py
EFFICIENCY = 0.80
SHOWN_SAFE_MPA = 18       # printed PLA teeth ran 12 hours, docs/gearbox-comparison.md
SHOWN_BROKEN_MPA = 63     # printed PLA sun stripped after 37 minutes, same place

m = G["module_mm"]
zs, zp, zr, n = G["sun_teeth"], G["planet_teeth"], G["ring_teeth"], G["planets"]
xs, xp = G["profile_shift_sun"], -G["profile_shift_sun"]
ORBIT = m * (zs + zp) / 2
STAGE = 1 + zr / zs
SUN_TIP, SUN_ROOT = m * (zs / 2 + 1 + xs), m * (zs / 2 - 1.25 + xs)
PLANET_TIP, PLANET_ROOT = m * (zp / 2 + 1 + xp), m * (zp / 2 - 1.25 + xp)
RING_TIP, RING_ROOT = m * (zr / 2 - 1 + xp), m * (zr / 2 + 1.25 + xp)
failures = []


def check(name, ok, detail):
    print(f"   {'ok  ' if ok else 'FAIL'} {name}: {detail}")
    if not ok:
        failures.append(name)


def at_least(name, value, least, unit="mm"):
    check(name, value >= least - 1e-9, f"{value:.1f} {unit}, needs {least} {unit}")


def lewis_y(teeth):
    return math.pi * (0.154 - 0.912 / teeth)


# --- Gears --------------------------------------------------------------------

def gears():
    print("1. Gears")
    check("ring closes the stage", zr == zs + 2 * zp, f"{zs} + 2 x {zp} = {zr}")
    check("planets can be spaced evenly", (zs + zr) % n == 0, f"({zs} + {zr}) / {n} = {(zs + zr) / n:g}")
    check("ratio", STAGE ** 2 == 36, f"{STAGE:g} x {STAGE:g} = {STAGE ** 2:g}:1")
    needed = 1 - zs * math.sin(math.radians(G["pressure_angle_deg"])) ** 2 / 2
    check("sun teeth not undercut", xs >= needed, f"profile shift {xs}, needs {needed:.2f}")
    at_least("gap between planets", 2 * ORBIT * math.sin(math.pi / n) - 2 * PLANET_TIP, 1)
    print(f"        across the tips: sun {2 * SUN_TIP:.2f}, planet {2 * PLANET_TIP:.2f}, ring {2 * RING_TIP:.2f} mm;"
          f" planet centers on {2 * ORBIT:.2f} mm")
    slack = math.degrees(2 * G["backlash_per_mesh_mm"] / (2 * ORBIT))
    print(f"        slack from tooth gaps alone, estimated: {slack * (1 + 1 / STAGE):.2f} degrees at the output")


# --- Space ----------------------------------------------------------------------

def space():
    print("2. Space")
    b, p = D["bearings"], D["pins_mm"]
    at_least("sun 1 wall around an 8 mm shaft (8.4 hole)", SUN_ROOT - 4.2, 2)
    at_least("planet wall around its bearing", PLANET_ROOT - b["planet"]["outside"] / 2, 3)
    at_least("ring wall", R["ring_outside"] - RING_ROOT, 5)
    at_least("sun and hub pass through the motor hole", M["pilot_diameter_mm"] / 2 - max(R["sun_1_flange"], D["hub"]["radius_mm"]), 1)
    at_least("sun 1 flange to planets 1, along the axis", S["planets 1"][0] - S["sun 1 flange"][1], 1)
    pillar_to_planet = math.sqrt(ORBIT ** 2 + R["pillar_center"] ** 2 - ORBIT * R["pillar_center"])
    at_least("carrier pillar to planet", pillar_to_planet - PLANET_TIP - R["pillar"], 1)
    at_least("carrier pillar to ring teeth", RING_TIP - R["pillar_center"] - R["pillar"], 1)
    at_least("carrier to ring teeth", RING_TIP - R["carrier"], 1)
    at_least("carrier plate outside the planet pins", R["carrier"] - ORBIT - p["diameter"] / 2, 3)
    nut = 4.05                                         # M4 nut, half its corner width
    at_least("output nuts to planet pins, around the axis",
             math.sqrt(ORBIT ** 2 + R["output_bolts"] ** 2 - 2 * ORBIT * R["output_bolts"] * math.cos(math.radians(15)))
             - p["diameter"] / 2 - nut, 1)
    at_least("output nuts inside the journal", b["output"]["bore"] / 2 - R["output_bolts"] - nut, 2)
    pin_0 = p["stage_2_from"]
    pin_1 = pin_0 + p["stage_2_length"]
    at_least("stage 2 pins inside the rear plate", S["carrier 2 rear plate"][1] - pin_0, 4)
    at_least("stage 2 pins inside the front plate", pin_1 - S["carrier 2 front plate"][0], 4)
    check("stage 1 pins fit", S["carrier 1"][1] - S["planets 1"][0] >= p["stage_1_length"],
          f"{S['carrier 1'][1] - S['planets 1'][0]} mm for {p['stage_1_length']} mm")
    at_least("housing wall around the output bearings", R["housing_barrel"] - b["output"]["outside"] / 2, 5)
    at_least("lever track outside the housing", R["lever_track_inner"] - R["housing_barrel"], 2)
    at_least("lever track inside the ring bolt heads", R["ring_bolts"] - 3.5 - R["lever_hub"], 2)
    at_least("lever to sensor strut", RANGE["sensor_strut_inner_mm"] - R["lever_hub"], 4)

    at_least("housing web to ring bolt heads", R["ring_bolts"] - 3.5 - R["housing_web"], 0.5)
    at_least("lever track passes over the stop blocks", S["lever track"][0] - S["stop blocks"][1], 1)
    at_least("stop lug clears the housing web", S["stop lug"][0] - S["front housing web"][1], 1)

    # Lever against the sensor strut, which sits opposite the middle of the range.
    r = math.hypot(RANGE["sensor_strut_inner_mm"], RANGE["sensor_strut_half_width_mm"])
    lever_half = math.degrees(math.asin(LEVER["arm_half_width_mm"][0] / r))
    strut_half = math.degrees(math.asin(RANGE["sensor_strut_half_width_mm"] / r))
    at_least("lever to sensor strut at the hard stop", 180 - strut_half - lever_half - RANGE["stop_deg"], 5, "degrees")
    # The stop lug sits opposite the lever, and must not reach the switch at 0 degrees.
    at_least("stop lug to home switch at the hard stop",
             180 - RANGE["lug_half_deg"] - RANGE["stop_deg"] - 15, 5, "degrees")
    at_least("gearbox above the desk", STAND["axis_height_mm"] - R["ring_outside"], 5)
    at_least("motor to stand ribs", STAND["rib_x_mm"][0] - M["size_mm"] / 2, 15)
    at_least("room behind the motor for its rear shaft and wires",
             STAND["base_depth_mm"] - S["stand upright"][1] - M["body_length_mm"] - M["rear_shaft_length_mm"], 20)


def printing():
    print("3. Print size (mm), upright as printed")
    bed = D["bed_mm"]
    across = 2 * R["ring_outside"]
    # The lever lies along the bed's diagonal: its two end circles touch opposite corners.
    hub, end = R["lever_hub"], LEVER["arm_half_width_mm"][1] + 3
    parts = {
        "stand, front face down": (STAND["base_width_mm"], STAND["upright_height_mm"], STAND["base_depth_mm"]),
        "ring": (across, across, S["ring"][1] - S["ring"][0]),
        "front housing": (across + 13, across, 26),
        "lever, along the diagonal": ((LEVER["length_mm"] / math.sqrt(2)) + hub + end,) * 2 + (32,),
        "carrier 2 with its journal, in two parts": (2 * R["carrier"], 2 * R["carrier"], 58),
        "sensor bracket": (90, 40, 56),
    }
    for name, size in parts.items():
        check(name, max(size) <= bed, " x ".join(f"{v:.0f}" for v in size) + f", bed {bed}")


# --- Strength -----------------------------------------------------------------------

def strength():
    print("4. Strength, estimated")
    widths = {"stage 2": S["planets 2"][1] - S["planets 2"][0], "stage 1": S["planets 1"][1] - S["planets 1"][0]}
    for load in ("working", "blocked"):
        torque = LOADS[load]
        limit = SHOWN_SAFE_MPA if load == "working" else SHOWN_BROKEN_MPA / 2
        for stage, carrier_torque in (("stage 2", torque), ("stage 1", torque / STAGE / math.sqrt(EFFICIENCY))):
            force = carrier_torque * 1000 / STAGE / n / (m * zs / 2) * LOAD_SHARE
            stress = force / (widths[stage] * m * lewis_y(zs))
            check(f"sun teeth, {stage}, {load} {torque:g} N*m", stress <= limit,
                  f"{stress:.1f} MPa, limit {limit:g}, {force:.0f} N on a tooth")
        pin = torque * 1000 / n / ORBIT * LOAD_SHARE
        plate = S["carrier 2 rear plate"][1] - D["pins_mm"]["stage_2_from"]
        print(f"        planet pin {pin:.0f} N, pressing on the plastic with {pin / 2 / (D['pins_mm']['diameter'] * plate):.1f} MPa")
        twist = 16 * torque * 1000 / STAGE / math.sqrt(EFFICIENCY) / (math.pi * (2 * SUN_ROOT) ** 3)
        print(f"        sun 2 twisting stress {twist:.1f} MPa, before its steel core bolt")
        w = 2 * LEVER["arm_half_width_mm"][0]
        print(f"        lever bending {torque * 1000 * 6 / (LEVER['thickness_mm'] * w ** 2):.1f} MPa")
        print(f"        stand presses {torque / (STAND['base_width_mm'] / 1000 - 0.04):.0f} N up and down at the clamps")
    face = (S["stop blocks"][1] - S["stop lug"][0]) * (R["lever_hub"] - R["lever_track_inner"])
    push = LOADS["blocked"] * 2000 / (R["lever_hub"] + R["lever_track_inner"])
    print(f"        hard stop, if driven into it at full motor torque: {push:.0f} N, {push / face:.0f} MPa on its face")
    print("        weight to hang (kg), by torque and hole. The lever's own weight is taken off")
    for name in ("working_middle", "working_heavy", "hold_middle", "hold_heavy", "working"):
        own = LEVER["mass_kg_estimate"] * 9.81 * 0.07
        print(f"          {name:<14} {LOADS[name]:>5} N*m: " + ", ".join(
            f"{(LOADS[name] - own) / 9.81 / (r / 1000):.1f} at {r} mm" for r in LEVER["hole_radii_mm"]))
    print(f"        a luggage scale at {LEVER['length_mm']} mm reads {LOADS['blocked'] / 9.81 / LEVER['length_mm'] * 1000:.0f} kg when blocked")


# --- Motor on an A4988 ---------------------------------------------------------------

def motor_torque(limit_a):
    """Largest torque in 1/16 steps. The limit is the peak of a sine, while the motor's rating is for both windings at once."""
    return M["holding_nm"] * limit_a / (math.sqrt(2) * M["rated_current_a"])


def motor_and_hub():
    print("5. Motor on an A4988, estimated")
    ratio = STAGE ** 2
    for limit in D["driver"]["current_limits_a"]:
        torque = motor_torque(limit)
        own = LEVER["mass_kg_estimate"] * 9.81 * 0.07
        kg = (torque * ratio * EFFICIENCY - own) / 9.81 / (LEVER["length_mm"] / 1000)
        scale = torque * ratio / 9.81 / (LEVER["length_mm"] / 1000)
        print(f"        limit {limit} A: motor {torque:.2f} N*m, joint lifts {torque * ratio * EFFICIENCY:.1f} N*m or {kg:.1f} kg at 200 mm,"
              f" pushes at most {torque * ratio:.0f} N*m or {scale:.0f} kg when blocked, windings {limit ** 2 * M['resistance_ohm']:.1f} W,"
              f" reference {8 * limit * D['driver']['sense_ohm']:.2f} V with {D['driver']['sense_ohm']} ohm resistors")
    print("6. Printed hub, estimated")
    H, r = D["hub"], M["shaft_diameter_mm"] / 2
    worst = motor_torque(max(D["driver"]["current_limits_a"]))
    s0, s1 = S["hub"]
    wall_mid = (H["radius_mm"] + r) / 2                       # hinge opposite the slit
    screws = H["screw_pull_n"]
    press = screws * (H["clamp_screw_x_mm"] + wall_mid) / wall_mid
    grip = 2 * H["friction"] * press * r / 1000
    check("grip on the shaft, screw tight", grip >= 2 * worst, f"{grip:.1f} N*m, motor gives up to {worst:.2f}")
    check("grip with a quarter of the tension left", grip * H["pull_left"] >= worst, f"{grip * H['pull_left']:.2f} N*m")
    check("pressure on the shaft bore", press / (2 * r * (s1 - s0)) <= 25, f"{press / (2 * r * (s1 - s0)):.0f} MPa, limit 25")
    head = H["screw_pull_n"] / (math.pi / 4 * (7 ** 2 - 4.3 ** 2))
    check("pressure under the clamp screw head", head <= 40, f"{head:.0f} MPa, limit 40, about two thirds of PLA's strength")
    # Tension and bending in the hinge, without the material the screw hole at 180 degrees takes away.
    hinge = (H["radius_mm"] - r) * (s1 - s0) - 5 * 8 - (s1 - s0 - 5) * 4.5
    print(f"        hinge pulled with {(press - screws) / hinge:.0f} MPa")
    print(f"        each screw thread in the first gear's flange carries {worst * 1000 / 3 / (H['bolt_circle_mm'] / 2):.0f} N sideways")
    half = math.sqrt(r ** 2 - (M["shaft_across_flat_mm"] - r) ** 2)
    on_flat = s1 - (M["shaft_length_mm"] - M["shaft_flat_length_mm"])
    push = worst * 1000 / (2 / 3 * half) * 2 / (half * on_flat)
    print(f"        without any grip, the flat alone would press with {push:.0f} MPa, so the clamp has to hold")


# --- Drawings ------------------------------------------------------------------------

C = {"stand": "#9fb4c7", "ring": "#c9d6a3", "housing": "#8fb996", "gear1": "#f2c078", "gear2": "#e58f65",
     "carrier": "#b8a1d9", "lever": "#7fb7d6", "steel": "#8a8a8a", "motor": "#d9d9d9", "hub": "#7cc4b8", "sensor": "#f4a6b7"}


def tooth_outline(teeth, shift, internal=False, thin=0.0):
    """Points around a gear with involute sides, starting with a tooth at angle 0."""
    a = math.radians(G["pressure_angle_deg"])
    inv = lambda t: math.tan(t) - t
    pitch, base = m * teeth / 2, m * teeth / 2 * math.cos(a)
    tip, root = (m * (teeth / 2 + 1.25 + shift), m * (teeth / 2 - 1 + shift)) if internal else \
                (m * (teeth / 2 + 1 + shift), m * (teeth / 2 - 1.25 + shift))
    half = math.pi / (2 * teeth) + 2 * shift * math.tan(a) / teeth + (thin if internal else -thin) / (2 * pitch)
    radii = np.linspace(max(root, base), tip, 12)
    side = [half + inv(a) - inv(math.acos(min(1, base / r))) for r in radii]
    points = []
    for k in range(teeth):
        c = 2 * math.pi * k / teeth
        flank = [(r, c - s) for r, s in zip(radii, side)]
        flank += [(r, c + s) for r, s in zip(radii[::-1], side[::-1])]
        if root < base:
            flank = [(root, c - side[0])] + flank + [(root, c + side[0])]
        points += flank
    return np.array([(r * math.cos(t), r * math.sin(t)) for r, t in points])


def turned(points, angle, center=(0, 0)):
    c, s = math.cos(angle), math.sin(angle)
    return points @ np.array([[c, s], [-s, c]]) + np.array(center)


def draw_section(ax):
    def box(name, r0, r1, color, both=True, **kw):
        s0, s1 = S[name] if isinstance(name, str) else name
        for sign in ((1, -1) if both else (1,)):
            low = r0 if sign == 1 else -r1
            ax.add_patch(Rectangle((s0, low), s1 - s0, r1 - r0, fc=color, ec="#222", lw=0.8, **kw))

    b, pin = D["bearings"], D["pins_mm"]["diameter"] / 2
    half = M["size_mm"] / 2
    ax.add_patch(Rectangle((-M["body_length_mm"], -half), M["body_length_mm"], 2 * half, fc=C["motor"], ec="#222", lw=0.8))
    # Stand: upright and base, side seen through the axis
    top, low = STAND["upright_height_mm"] - STAND["axis_height_mm"], -STAND["axis_height_mm"]
    s0, s1 = S["stand upright"]
    ax.add_patch(Rectangle((s0, M["pilot_diameter_mm"] / 2), s1 - s0, top - M["pilot_diameter_mm"] / 2, fc=C["stand"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((s0, low), s1 - s0, -M["pilot_diameter_mm"] / 2 - low, fc=C["stand"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((s1 - STAND["base_depth_mm"], low), STAND["base_depth_mm"] - (s1 - s0), 10, fc=C["stand"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((-112, low - 20), 112 + s1, 20, fc="#eee4d3", ec="#999", lw=0.8))
    ax.text(-62, low - 10, "desk (its front edge at the upright)", ha="center", va="center", fontsize=8, color="#666")
    # Ring and housing
    box("ring", RING_TIP, R["ring_outside"], C["ring"])
    box((S["ring"][0], S["sun 1 teeth"][0]), RING_TIP, RING_ROOT + 0.3, "white")
    box("front housing flange", R["carrier"] + 1.5, R["ring_outside"], C["housing"])
    box("front housing web", b["output"]["outside"] / 2, R["housing_web"], C["housing"])
    box("front housing barrel", b["output"]["outside"] / 2, R["housing_barrel"], C["housing"])
    box((93, 97), 30.5, 32.5, C["housing"])
    # Gears, cut through a planet at the top. The lower half shows a carrier pillar.
    box("sun 1 flange", 0, R["sun_1_flange"], C["gear1"])
    box("sun 1 teeth", 0, SUN_TIP, C["gear1"])
    for name, color, length in (("planets 1", C["gear1"], 1), ("planets 2", C["gear2"], 2)):
        s0, s1 = S[name]
        ax.add_patch(Rectangle((s0, ORBIT - PLANET_TIP), s1 - s0, 2 * PLANET_TIP, fc=color, ec="#222", lw=0.8))
        places = [(s0 + s1) / 2 - 3.5] if length == 1 else [s0 + 1, s1 - 8]
        for p in places:
            for r in (ORBIT + pin, ORBIT - b["planet"]["outside"] / 2):
                ax.add_patch(Rectangle((p, r), 7, 7, fc="white", ec="#222", lw=0.8))
                ax.plot([p, p + 7], [r, r + 7], "k", lw=0.5), ax.plot([p, p + 7], [r + 7, r], "k", lw=0.5)
    box("carrier 1", 0, R["carrier"], C["carrier"])
    box("sun 2 teeth", 0, SUN_TIP, C["gear2"])
    box("carrier 2 rear plate", SUN_TIP + 1.5, R["carrier"], C["carrier"])
    s0, s1 = S["carrier 2 rear plate"][1], S["carrier 2 front plate"][0]
    ax.add_patch(Rectangle((s0, -R["pillar_center"] - R["pillar"]), s1 - s0, 2 * R["pillar"], fc=C["carrier"], ec="#222", lw=0.8))
    box("carrier 2 front plate", 0, R["carrier"], C["carrier"])
    box((86, 106), 0, 25, C["carrier"])
    box((93, 97), 25, 27.5, "#ddd")
    for name in ("bearing 1", "bearing 2"):
        box(name, 25, 32.5, "white")
        s0, s1 = S[name]
        for r in (25, -32.5):
            ax.plot([s0, s1], [r, r + 7.5], "k", lw=0.5), ax.plot([s0, s1], [r + 7.5, r], "k", lw=0.5)
    # Lever with its rear track, magnet and sensor
    s0, s1 = S["lever"]
    ax.add_patch(Rectangle((s0, -R["lever_hub"]), s1 - s0, 2 * R["lever_hub"], fc=C["lever"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((102, R["lever_track_inner"]), 4, 7, fc=C["lever"], ec="#222", lw=0.8))
    box((104, 106), 25, 27.5, C["lever"])
    box((123.5, 126), 0, 3, "#444")
    ax.add_patch(Rectangle((S["sensor bracket"][0], -12), 6, 24, fc=C["sensor"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((87, R["lever_track_inner"] + 0.5), 13, 6.4, fc="#f7e27c", ec="#222", lw=0.8))
    # Steel: shaft, hub, pins, bolts
    ax.add_patch(Rectangle((0, -M["shaft_diameter_mm"] / 2), M["shaft_length_mm"], M["shaft_diameter_mm"], fc=C["steel"], ec="#222", lw=0.8))
    box("hub", M["shaft_diameter_mm"] / 2, D["hub"]["radius_mm"], C["hub"])
    ax.add_patch(Rectangle((20, ORBIT - pin), 20, 2 * pin, fc=C["steel"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((43, ORBIT - pin), 40, 2 * pin, fc=C["steel"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((38, -2), 40, 4, fc=C["steel"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((80, -R["output_bolts"] - 2), 40, 4, fc=C["steel"], ec="#222", lw=0.8))
    ax.plot([-90, 140], [0, 0], color="#c00", lw=0.7, ls="-.")

    notes = [("NEMA-23 motor", (-28, 12), (-28, 20)),
             ("Stand, printed", (4, 55), (-32, 66)), ("Hub for the 8 mm shaft, printed", (8, -4), (-30, -44)),
             ("Stage 1, 6:1", (26, 42), (16, 92)), ("Shared 75-tooth ring", (44, 51), (40, 81)),
             ("Stage 2, 6:1, teeth 30 mm wide", (63, 40), (66, 92)), ("Home switch", (93, 47), (98, 81)),
             ("Lever", (116, 40), (125, 70)), ("Magnet and output\nangle sensor", (131, 8), (150, 32)),
             ("Two 6810 bearings", (90, -29), (118, -76)), ("Carrier 1 with sun 2", (37, -30), (24, -76)),
             ("Carrier 2, the output", (64, -34), (72, -84))]
    for text, xy, at in notes:
        ax.annotate(text, xy, at, ha="center", va="center", fontsize=9, arrowprops=dict(arrowstyle="-", lw=0.7, color="#333"))
    for a, z, y in ((0, 106, -92), (106, 126, -92), (-M["body_length_mm"], 0, -92)):
        ax.annotate("", (a, y), (z, y), arrowprops=dict(arrowstyle="<->", lw=0.8))
        ax.text((a + z) / 2, y - 5, f"{z - a:g}", ha="center", va="center", fontsize=9)
    ax.set_xlim(-114, 172), ax.set_ylim(-102, 100)
    ax.set_aspect("equal"), ax.axis("off")
    ax.set_title("Section through the joint axis (mm). The lower half is cut through a carrier pillar", fontsize=12)


def draw_gears(ax):
    ax.add_patch(Circle((0, 0), R["ring_outside"], fc=C["ring"], ec="#222"))
    for a in (45, 135, 225, 315):
        x, y = R["ring_bolts"] * math.cos(math.radians(a)), R["ring_bolts"] * math.sin(math.radians(a))
        ax.add_patch(Circle((x, y), R["ring_lobe"], fc=C["ring"], ec="#222", zorder=0))
        ax.add_patch(Circle((x, y), 2.7, fc="white", ec="#222"))
    thin = G["backlash_per_mesh_mm"] / 2
    # The spaces of an internal gear have the shape of an external gear's teeth.
    space_shape = tooth_outline(zr, xp, internal=True, thin=thin)
    planet, sun = tooth_outline(zp, xp, thin=thin), tooth_outline(zs, xs, thin=thin)
    ax.fill(*space_shape.T, fc="white", ec="#222", lw=0.8)
    for k in range(n):
        a = 2 * math.pi * k / n + math.pi / 2
        center = (ORBIT * math.cos(a), ORBIT * math.sin(a))
        # Ring space k*2*pi/zr faces the planet: turn the planet so that a tooth points there.
        nearest = round(a / (2 * math.pi / zr)) * 2 * math.pi / zr
        ring_offset = a - nearest
        spin = a - ring_offset * zr / zp
        ax.fill(*turned(planet, spin, center).T, fc=C["gear2"], ec="#222", lw=0.8)
        ax.add_patch(Circle(center, 11, fc="white", ec="#222"))
        ax.add_patch(Circle(center, 4, fc=C["steel"], ec="#222"))
        c = a + math.pi / n
        ax.add_patch(Circle((R["pillar_center"] * math.cos(c), R["pillar_center"] * math.sin(c)), R["pillar"], fc=C["carrier"], ec="#222"))
        # Sun tooth space must face each planet's tooth: tested by drawing the same sun once.
        if k == 0:
            tooth = round((spin - (a + math.pi)) / (2 * math.pi / zp)) * 2 * math.pi / zp
            offset = (spin - tooth) - (a + math.pi)
            sun_spin = a - offset * zp / zs + math.pi / zs
    ax.fill(*turned(sun, sun_spin).T, fc="#f2c078", ec="#222", lw=0.8)
    ax.add_patch(Circle((0, 0), 2, fc=C["steel"], ec="#222"))
    ax.annotate("", (-55, -72), (55, -72), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(0, -77, "110", ha="center", va="center", fontsize=9)
    for text, xy, at in (("Sun, 15 teeth", (4, 6), (-62, 72)), ("Planet, 30 teeth", (6, 38), (22, 72)),
                         ("Ring, 75 teeth", (50, 14), (70, 58)), ("Carrier pillar", (0, -36), (52, -62))):
        ax.annotate(text, xy, at, ha="center", va="center", fontsize=9, arrowprops=dict(arrowstyle="-", lw=0.7, color="#333"))
    ax.set_xlim(-82, 86), ax.set_ylim(-84, 80)
    ax.set_aspect("equal"), ax.axis("off")
    ax.set_title("Stage 2 from the front (mm)", fontsize=12)


def gears_overlap(steps=60):
    """Turn the stage through three ring teeth and count outline points that lie inside another gear."""
    from matplotlib.path import Path as Outline
    thin = G["backlash_per_mesh_mm"] / 2
    ring, planet, sun = tooth_outline(zr, xp, True, thin), tooth_outline(zp, xp, thin=thin), tooth_outline(zs, xs, thin=thin)
    places = [2 * math.pi * k / n + math.pi / 2 for k in range(n)]
    step = 2 * math.pi / zr
    spins = [a - (a - round(a / step) * step) * zr / zp for a in places]
    step = 2 * math.pi / zp
    a = places[0]
    offset = spins[0] - round((spins[0] - a - math.pi) / step) * step - a - math.pi
    sun_spin = a - offset * zp / zs + math.pi / zs
    bad = 0
    for turn in np.linspace(0, 3 * 2 * math.pi / zr, steps):            # of the planet carrier
        center = turned(sun, sun_spin + turn * STAGE)
        for a, spin in zip(places, spins):
            shape = turned(planet, spin - turn * (zr / zp - 1), (ORBIT * math.cos(a + turn), ORBIT * math.sin(a + turn)))
            bad += int((~Outline(ring).contains_points(shape)).sum())
            bad += int(Outline(shape).contains_points(center).sum()) + int(Outline(center).contains_points(shape).sum())
    return bad


# --- Three-view sheet ------------------------------------------------------------------

def views():
    """Front from the lever side, lever level to the right. x from the stand's left edge, y from the sensor bracket."""
    x0, h, front = STAND["base_width_mm"] / 2, STAND["axis_height_mm"], S["sensor bracket"][1]
    y = lambda s: front - s
    half_w, end = LEVER["arm_half_width_mm"][0], LEVER["arm_half_width_mm"][1] + 3
    length = LEVER["length_mm"]
    back = STAND["base_depth_mm"] - S["stand upright"][1]
    size = [x0 + length + end, front + back, STAND["upright_height_mm"]]
    hub, up = R["lever_hub"], STAND["upright_width_mm"] / 2
    ry = lambda name, x_0, x_1, **kw: {"rect": [x_0, y(S[name][1]), x_1 - x_0, S[name][1] - S[name][0]], **kw}
    arm_start = math.sqrt(hub ** 2 - half_w ** 2)
    hub_arc = [(hub * math.cos(t), hub * math.sin(t)) for t in
               np.linspace(math.atan2(half_w, arm_start), 2 * math.pi - math.atan2(half_w, arm_start), 60)]
    end_arc = [(length + end * math.cos(t), end * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 24)]
    lever = [[round(x0 + px, 3), round(h + pz, 3)] for px, pz in hub_arc + end_arc]
    ghost_motor = M["size_mm"] / 2
    lobe = R["ring_bolts"] / math.sqrt(2)
    front_view = {
        "shapes": [
            {"rect": [0, 0, 2 * x0, 10]},
            {"rect": [x0 - up, 0, 2 * up, size[2]]},
            *[{"circle": [x0 + sx * lobe, h + sz * lobe, 2 * R["ring_lobe"]]} for sx in (-1, 1) for sz in (-1, 1)],
            {"rect": [x0 - 68, h - 20, 20, 40]},
            {"circle": [x0, h, 2 * R["ring_outside"]]},
            {"poly": lever, "fill": "#dcecf5"},
            {"rect": [x0 - 68, h - 15, 80, 30], "fill": "#f9dde4"},
            *[{"circle": [x0 + r, h, 8.5], "name": "weight hole"} for r in LEVER["hole_radii_mm"]],
        ],
        "dims": [
            {"from": [0, 0], "to": [2 * x0, 0], "side": "bottom", "status": "assumed", "name": "base width"},
            {"from": [x0, 0], "to": [x0 + length, 0], "side": "bottom", "level": 2, "status": "assumed", "name": "axis to weight"},
            {"from": [0, 0], "to": [0, h], "side": "left", "status": "assumed", "name": "axis height"},
            {"from": [0, 0], "to": [0, size[2]], "side": "left", "level": 2, "status": "assumed", "name": "stand height"},
            {"from": [x0 - R["ring_outside"], size[2]], "to": [x0 + R["ring_outside"], size[2]], "side": "top", "status": "assumed", "name": "gearbox"},
        ]}
    top_view = {
        "shapes": [
            {"rect": [0, y(10), 2 * x0, STAND["base_depth_mm"]]},
            ry("stand upright", x0 - up, x0 + up),
            *[{"rect": [x0 + sx, y(0), 8, back]} for sx in (-58, 50)],
            ry("ring", x0 - 55, x0 + 55),
            ry("front housing flange", x0 - 68, x0 + 55),
            ry("front housing web", x0 - 53, x0 + 53),
            ry("front housing barrel", x0 - 40.5, x0 + 40.5),
            ry("lever", x0 - hub, x0 + length + end, fill="#dcecf5"),
            {"rect": [x0 - 68, 0, 12, 56], "fill": "#f9dde4"},
            {"rect": [x0 - 68, 0, 80, 6], "fill": "#f9dde4"},
            {"rect": [x0 - ghost_motor, y(0), M["size_mm"], M["body_length_mm"]], "ghost": True},
        ],
        "dims": [
            {"from": [0, 0], "to": [0, size[1]], "side": "left", "status": "assumed", "name": "overall depth"},
            {"from": [x0 - hub, 0], "to": [x0 + length + end, 0], "side": "bottom", "status": "assumed", "name": "lever"},
            {"from": [2 * x0, y(10)], "to": [2 * x0, size[1]], "side": "right", "status": "assumed", "name": "base depth"},
            {"from": [x0 - ghost_motor, size[1]], "to": [x0 + ghost_motor, size[1]], "side": "top", "status": "given", "name": "motor"},
        ],
        "labels": [{"at": [x0, y(-28)], "text": "Motor"}, {"at": [x0 + 130, y(116)], "text": "Lever"}]}
    rs = lambda name, z0, z1, **kw: {"rect": [y(S[name][1]), z0, S[name][1] - S[name][0], z1 - z0], **kw}
    right_view = {
        "shapes": [
            {"rect": [y(10), 0, STAND["base_depth_mm"], 10]},
            rs("stand upright", 0, size[2]),
            {"poly": [[y(0), size[2] - 5], [y(0), 10], [size[1], 10], [size[1], 18]]},
            rs("ring", h - 55, h + 55),
            rs("front housing flange", h - 55, h + 55),
            rs("front housing web", h - 53, h + 53),
            rs("front housing barrel", h - 40.5, h + 40.5),
            rs("lever", h - hub, h + hub, fill="#dcecf5"),
            {"rect": [0, h - 15, 6, 30], "fill": "#f9dde4"},
            {"rect": [y(0), h - ghost_motor, M["body_length_mm"], M["size_mm"]], "ghost": True},
        ],
        "dims": [
            {"from": [y(126), 0], "to": [y(0), 0], "side": "bottom", "status": "assumed", "name": "lever front to motor"},
            {"from": [y(0), size[2]], "to": [y(-M["body_length_mm"]), size[2]], "side": "top", "status": "given", "name": "motor"},
            {"from": [y(126), 0], "to": [y(106), 0], "side": "bottom", "level": 2, "status": "assumed", "name": "lever"},
        ]}
    for shape in front_view["shapes"] + top_view["shapes"] + right_view["shapes"]:
        for key in ("rect", "circle"):
            if key in shape:
                shape[key] = [round(v, 3) for v in shape[key]]
    sheet = {"title": "Shoulder test joint", "size": size, "views": {"front": front_view, "top": top_view, "right": right_view}}
    (HERE / "test_joint_views.json").write_text(json.dumps(sheet, indent=1) + "\n")


if __name__ == "__main__":
    gears()
    check("drawn teeth don't overlap", gears_overlap() == 0, "one stage turned through three ring teeth, with the tooth gaps above")
    space()
    printing()
    strength()
    motor_and_hub()
    figure, axes = plt.subplots(1, 2, figsize=(17, 7.6), width_ratios=[1.75, 1])
    draw_section(axes[0])
    draw_gears(axes[1])
    figure.tight_layout(pad=2)
    figure.savefig(IMAGES / "test-joint-section.png", dpi=130)
    views()
    print("\nAll checks passed" if not failures else f"\nFAILED: {', '.join(failures)}")
    raise SystemExit(bool(failures))
