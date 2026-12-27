"""Size a printed cycloidal gearbox for the shoulder and compare it with the planetary one.

Reads cycloidal_gearbox.json and the test joint's test_joint.json. Checks that the
disks turn without cutting into the pins and that parts clear each other. Then
estimates load, contact pressure, slack, losses, rubbing, plastic and cost for both
gearboxes with the same formulas and the same assumed friction, and draws them.

Nothing here is measured. Needs numpy and matplotlib.
"""

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle

HERE = Path(__file__).resolve().parent
IMAGES = HERE.parents[1] / "docs" / "images"
sys.path[:0] = [str(HERE.parent / "test-joint"), str(HERE.parent / "motor-choice"), str(HERE.parent / "gearbox-comparison")]
import check_test_joint as planetary  # noqa: E402
import motor_choice  # noqa: E402
from gearbox_sizing import LOADS as JOINT_LOADS  # noqa: E402

D = json.loads((HERE / "cycloidal_gearbox.json").read_text())
PINS, DISK, OUT, CAM, S, RAD = (D[k] for k in ("ring_pins", "disk", "output_pins", "cam_bearing", "along_axis", "radius"))
R, N, E = PINS["circle_radius"], PINS["count"], D["eccentricity"]
PIN_R, LO, GAP, WIDTH = PINS["diameter"] / 2, OUT["circle_radius"], DISK["gap_per_side"], DISK["width"]
RATIO = N - 1
HOLE_R = OUT["sleeve_diameter"] / 2 + E + GAP
STIFF = D["pla"]["modulus_mpa"] / (1 - D["pla"]["poisson"] ** 2)   # plane-strain modulus
SPRING = math.pi / 4 * STIFF * WIDTH / 2                           # N/mm per contact, halved for bending of the lobes
LOADS = planetary.LOADS
check, at_least, failures = planetary.check, planetary.at_least, planetary.failures


# --- Shape ------------------------------------------------------------------------

def disk_outline(gap=GAP, points=14400):
    """Disk profile around its own center, and its curvature (positive where it bulges out)."""
    t = np.linspace(0, 2 * np.pi, points, endpoint=False)
    psi = np.arctan(np.sin(RATIO * t) / (np.cos(RATIO * t) - R / (E * N)))
    r = PIN_R + gap
    xy = np.c_[R * np.cos(t) - r * np.cos(t + psi) - E * np.cos(N * t),
               -R * np.sin(t) + r * np.sin(t + psi) + E * np.sin(N * t)][::-1]
    step = lambda a: (np.roll(a, -1, 0) - np.roll(a, 1, 0)) / 2
    d, dd = step(xy), step(step(xy))
    return xy, (d[:, 0] * dd[:, 1] - d[:, 1] * dd[:, 0]) / np.hypot(*d.T) ** 3


def ring_centers():
    a = 2 * np.pi * np.arange(N) / N
    return R * np.c_[np.cos(a), np.sin(a)]


def rotated(xy, angle):
    c, s = math.cos(angle), math.sin(angle)
    return xy @ np.array([[c, s], [-s, c]])


def placed_disk(outline, cam_angle):
    """The disk with its center pushed toward cam_angle. It turns backward, RATIO times slower."""
    return rotated(outline, -cam_angle / RATIO + PHASE) + E * np.array([math.cos(cam_angle), math.sin(cam_angle)])


def clearance(outline, cam_angle):
    d = placed_disk(outline, cam_angle)[None] - ring_centers()[:, None]
    return np.hypot(d[..., 0], d[..., 1]).min() - PIN_R


def find_phase():
    """Turn of the disk that centers it between the pins when the cam points along x."""
    global PHASE
    outline, _ = disk_outline(points=3600)
    best = (-9, 0)
    for PHASE in np.linspace(0, 2 * np.pi / RATIO, 120, endpoint=False):
        best = max(best, (clearance(outline, 0.0), PHASE))
    PHASE = best[1]


def shape():
    print("1. Shape")
    find_phase()
    outline, bend = disk_outline(points=7200)
    check("ratio is odd, so both disks are the same part", RATIO % 2 == 1, f"{RATIO}:1")
    check("lobes not undercut", E * N / R < 1 and 1 / bend.max() > 0.5,
          f"eccentricity x pins / circle radius = {E * N / R:.2f}, sharpest outward curve {1 / bend.max():.1f} mm")
    least = min(clearance(outline, a) for a in np.linspace(0, 2 * np.pi, 145))
    check("disk turns once around without cutting into a pin", least > 0.6 * GAP, f"smallest gap {least:.3f} mm, planned {GAP}")
    radii = np.hypot(*outline.T)
    root, tip = radii.min(), radii.max()
    at_least("plastic between ring pins", 2 * R * math.sin(math.pi / N) - 2 * PIN_R, 2)
    at_least("pin ring wall behind the pins", RAD["pin_ring_outside"] - R - PIN_R, 5)
    at_least("disk clears the pin ring's bore", R - tip - E, 0.5)
    at_least("disk wall, bearing to output hole", LO - HOLE_R - CAM["outside"] / 2, 3)
    at_least("disk wall, output hole to lobe root", root - LO - HOLE_R, 3)
    at_least("disk wall between output holes", 2 * LO * math.sin(math.pi / OUT["count"]) - 2 * HOLE_R, 5)
    at_least("output plates clear the ring pins", R - PIN_R - RAD["plate"], 1)
    at_least("plate wall outside the output pins", RAD["plate"] - LO - OUT["diameter"] / 2, 3)
    nut = 4.65
    at_least("front 608 bearing to the lever's nuts", planetary.R["output_bolts"] - nut - 11, 1)
    at_least("output pins held in the rear plate", S["rear plate"][1] - S["output pins"][0], 5)
    at_least("output pins held in the front plate", S["output pins"][1] - S["front plate"][0], 5)
    at_least("center pin to motor shaft", S["center pin"][0] - planetary.M["shaft_length_mm"], 0.5)
    check("housing, bearings and lever sit as in the test joint",
          all(abs((planetary.S[k][1] - planetary.S[k][0]) - (S[k][1] - S[k][0])) < 1e-9
              for k in ("front housing flange", "front housing web", "front housing barrel", "bearing 1", "bearing 2", "lever")),
          f"all moved back by {planetary.S['lever'][1] - S['lever'][1]} mm")


# --- Loads ----------------------------------------------------------------------------

def disk_loads(torque, gap=GAP):
    """Contact loads on one of the two disks, worst over a turn. Pins take load like equal springs behind a gap."""
    need, worst = torque * 1000 / DISK["count"], {"force": 0, "pressure": 0, "cam": 0}
    counts, rub, lever = [], [], 0
    outline, bend = disk_outline(points=7200)
    for cam in np.linspace(0, 2 * np.pi / N, 24, endpoint=False):
        toward = np.array([math.cos(cam), math.sin(cam)])
        pitch = E * N * toward                                  # the disk rolls about this point
        d = pitch - ring_centers()
        far = np.hypot(*d.T)
        unit = d / far[:, None]
        arm = (N - 1) * E * (toward[0] * unit[:, 1] - toward[1] * unit[:, 0])
        low, high = 0.0, 1.0
        for _ in range(60):
            turn = (low + high) / 2
            low, high = (turn, high) if (SPRING * np.clip(turn * arm - gap, 0, None) * arm).sum() < need else (low, turn)
        force = SPRING * np.clip(high * arm - gap, 0, None)
        touching = force > 0
        body = placed_disk(outline, cam)
        for i in np.flatnonzero(touching):
            spot = ring_centers()[i] + PIN_R * unit[i]
            k = bend[np.hypot(*(body - spot).T).argmin()]
            worst["pressure"] = max(worst["pressure"], math.sqrt(force[i] / WIDTH * STIFF * max(1 / PIN_R + k, 0.01) / math.pi))
        # Output pins push along the cam's direction. Same springs, same gap.
        a = 2 * np.pi * np.arange(OUT["count"]) / OUT["count"] + cam / 3
        arms = LO * np.sin(a)
        share = np.clip(arms, 0, None)
        hole = share * need / (share * arms).sum()
        net = np.hypot(*((force[:, None] * unit).sum(0) + hole.sum() * toward))
        worst["cam"] = max(worst["cam"], net)
        worst["force"] = max(worst["force"], force.max())
        worst["hole"] = max(worst.get("hole", 0), hole.max())
        counts.append(int(touching.sum()))
        rub.append((force * (far - PIN_R)).sum() / need)
        lever = max(lever, arm.max())
    return {**worst, "touching": (min(counts), max(counts)), "ring_rub": float(np.mean(rub)), "hole_sum": 4 / math.pi / LO, "arm": lever}


def sun_pressure(torque, stage):
    """Contact pressure between two printed teeth at the pitch point, MPa."""
    g, m = planetary.G, planetary.m
    width = planetary.S[f"planets {stage}"][1] - planetary.S[f"planets {stage}"][0]
    tangential = torque * 1000 / planetary.STAGE / g["planets"] / (m * g["sun_teeth"] / 2) * planetary.LOAD_SHARE
    a = math.radians(g["pressure_angle_deg"])
    bend = (2 / (m * g["sun_teeth"]) + 2 / (m * g["planet_teeth"])) / math.sin(a)
    return math.sqrt(tangential / math.cos(a) / width * STIFF / 2 * bend / math.pi)


def strength():
    print("2. Load on the plastic, estimated")
    for load in ("hold_heavy", "working", "blocked"):
        t = LOADS[load]
        now, ideal = disk_loads(t), disk_loads(t, 0.0)
        width = planetary.S["planets 2"][1] - planetary.S["planets 2"][0]
        bend = t * 1000 / planetary.STAGE / 3 / (planetary.m * planetary.zs / 2) * planetary.LOAD_SHARE / (width * planetary.m * planetary.lewis_y(planetary.zs))
        print(f"   {load} {t} N*m")
        print(f"        cycloidal: {now['touching'][0]} to {now['touching'][1]} of {N} pins share the load ({ideal['touching'][0]} to {ideal['touching'][1]} with no gap),"
              f" largest {now['force']:.0f} N, {now['pressure']:.0f} MPa contact ({ideal['pressure']:.0f} with no gap)")
        print(f"                   output hole {now['hole']:.0f} N, bearing in the disk {now['cam']:.0f} N or {now['cam'] / CAM['outside'] / CAM['width']:.1f} MPa on the plastic")
        print(f"        planetary: second sun {sun_pressure(t, 2):.0f} MPa contact, {bend:.0f} MPa bending at the tooth root")
        if load == "blocked":
            check("cam bearings hold the load", now["cam"] < CAM["static_load_n"], f"{now['cam']:.0f} N, rated {CAM['static_load_n']} N")


# --- Slack, losses, rubbing -------------------------------------------------------------

def slack():
    print("3. Slack at the output, estimated with the same 0.15 mm gap at every contact")
    arm = disk_loads(LOADS["working"])["arm"]
    ring, holes = (math.degrees(2 * GAP / x) for x in (arm, LO))
    orbit = planetary.ORBIT
    gear = math.degrees(2 * planetary.G["backlash_per_mesh_mm"] / (2 * orbit)) * (1 + 1 / planetary.STAGE)
    print(f"        cycloidal {ring + holes:.2f} degrees ({ring:.2f} at the lobes, {holes:.2f} at the output pins), planetary {gear:.2f}")


def tooth_contact(z1, x1, z2, x2, internal=False):
    """Loss factor of a tooth contact (loss = friction x factor), and the length of the first gear's worn flank."""
    m, a = planetary.m, math.radians(planetary.G["pressure_angle_deg"])
    side = -1 if internal else 1
    r = [m * z / 2 for z in (z1, z2)]
    base = [v * math.cos(a) for v in r]
    tip = [r[0] + m * (1 + x1), r[1] + side * m + m * x2]
    reach = [math.sqrt(t * t - b * b) for t, b in zip(tip, base)]
    pitch = math.pi * m * math.cos(a)
    after = (reach[0] - r[0] * math.sin(a)) / pitch
    before = side * (reach[1] - r[1] * math.sin(a)) / pitch
    factor = math.pi * (1 / z1 + side / z2) * (1 - (after + before) + after ** 2 + before ** 2)
    start = max(r[0] * math.sin(a) - before * pitch, 0)
    return factor, (reach[0] ** 2 - start ** 2) / 2 / base[0]


def efficiency(plastic, sleeve, torque):
    """Share of the motor's work that reaches the joint: cycloidal, then planetary."""
    f = D["friction"]
    now = disk_loads(torque)
    # Per output work: ring pins rub on the disk; sleeves rub on the output pins, RATIO+1 times faster.
    loss = plastic * now["ring_rub"] + sleeve * now["hole_sum"] * E * N * OUT["diameter"] / OUT["sleeve_diameter"]
    loss += f["bearing"] * now["cam"] * CAM["bore"] / 2000 * DISK["count"] * RATIO / torque
    loss += f["drag_nm_at_motor"] * RATIO / torque
    sun, ring = (tooth_contact(planetary.zp, planetary.xp, planetary.zr, planetary.xp, True)[0],
                 tooth_contact(planetary.zs, planetary.xs, planetary.zp, planetary.xp)[0])
    share = planetary.zr / (planetary.zs + planetary.zr)
    stage = 1 - share * plastic * (sun + ring)
    return 1 / (1 + loss), 1 / (1 / stage ** 2 + f["drag_nm_at_motor"] * planetary.STAGE ** 2 / torque)


def losses():
    print("4. Efficiency at 13 N*m, estimated, and the motor's margin with heavy masses at 0.25 m/s")
    drives = json.loads((HERE.parent / "motor-choice" / "drives.json").read_text())
    pick = drives["joints"]["J2"]
    motor, limit = drives["motors"][pick["motor"]], pick["current_limit"]
    cases = JOINT_LOADS[500]["J2", "heavy"]
    margin = lambda ratio, e, g="maker": motor_choice.margin(motor, ratio, cases, e, g, limit=limit)
    for name, plastic, sleeve in zip(("low friction", "middle", "high friction"), D["friction"]["plastic"], D["friction"]["sleeve"]):
        c, p = efficiency(plastic, sleeve, LOADS["working"])
        print(f"        {name:<14} cycloidal {c:.0%}, margin {margin(RATIO, c):.2f};  planetary {p:.0%}, margin {margin(36, p):.2f}")
    print("        margin at set efficiencies, cycloidal at 35:1: " + ", ".join(f"{e:.0%} {margin(RATIO, e):.2f}" for e in (0.6, 0.66, 0.7, 0.8, 0.9)))
    low = next(e / 100 for e in range(40, 100) if margin(RATIO, e / 100) >= 1.5)
    print(f"        the cycloidal gearbox needs at least {low:.0%} for a margin of 1.5")


def rubbing():
    print("5. Rubbing work on each mm2 of the hardest-worked plastic flank, per joint turn at 13 N*m (divided by friction)")
    t = LOADS["working"]
    work = 2 * math.pi * t * 1000                                  # N*mm per output turn
    outline, _ = disk_outline(points=7200)
    around = np.hypot(*np.diff(np.vstack([outline, outline[:1]]), axis=0).T).sum()
    disk = work * disk_loads(t)["ring_rub"] / (DISK["count"] * WIDTH * around / 2)
    result = {"cycloidal disk": disk}
    factor, flank = tooth_contact(planetary.zs, planetary.xs, planetary.zp, planetary.xp)
    for stage in (1, 2):
        width = min(planetary.S[f"planets {stage}"][1] - planetary.S[f"planets {stage}"][0], 99)
        result[f"planetary sun {stage}"] = work * planetary.zr / (planetary.zs + planetary.zr) * factor / (planetary.zs * width * flank)
    for name, value in result.items():
        print(f"        {name:<16} {value:5.0f} mJ/mm2, {value / result['planetary sun 1']:.1f} times planetary sun 1")
    arm = disk_loads(t)["arm"]
    grow = disk / arm, (result["planetary sun 2"] + result["planetary sun 1"] / planetary.STAGE) / planetary.ORBIT
    print(f"        slack that this wear adds at the joint, cycloidal over planetary, if both plastics wear alike: {grow[0] / grow[1]:.1f}")
    print(f"        load cycles per joint turn: each lobe {RATIO}, first sun's teeth {3 * (36 - 6)}, second sun's teeth {3 * 5}")


# --- Plastic, parts, cost -----------------------------------------------------------------

def plastic_cm3():
    outline, _ = disk_outline(points=3600)
    x, y = outline.T
    disk_area = abs((x * np.roll(y, -1) - y * np.roll(x, -1)).sum()) / 2
    circle = lambda r: math.pi * r * r
    long = lambda k: S[k][1] - S[k][0]
    nuts_and_holes = 4 * circle(2.75) * 27
    parts = {
        "disks": 2 * WIDTH * (disk_area - circle(CAM["outside"] / 2) - 6 * circle(HOLE_R)),
        "cam": circle(CAM["bore"] / 2) * (long("cam rear") + long("cam front")) - circle(4) * 24,
        "rear plate": long("rear plate") * (circle(42) - circle(21) - 6 * circle(4)),
        "front plate and journal": long("front plate") * (circle(42) - circle(11) - 6 * circle(4)) + 20 * circle(25) - nuts_and_holes,
        "pin ring": long("pin ring") * (circle(55) - circle(R)) + 3 * (circle(R) - circle(36)) - N * circle(PIN_R) * PINS["length"] / 2
                    + 4 * long("pin ring") * 95,
    }
    return {k: v / 1000 for k, v in parts.items()}


def cost():
    print("6. Plastic, bought parts and cost between the hub and the output bearings")
    c = D["costs_usd"]
    volumes = {"planetary": sum(D["planetary_printed_cm3"].values()), "cycloidal": sum(plastic_cm3().values())}
    for name in ("planetary", "cycloidal"):
        mass = volumes[name] * D["pla"]["density_g_cm3"]
        bought = sum(row[2] for row in c[name])
        filament = mass / 1000 * c["filament_per_kg"]
        used = sum(row[2] * row[4] for row in c[name])
        print(f"        {name}: ${used:.2f} of the bought parts ends up in one gearbox")
        print(f"        {name}: {volumes[name]:.0f} cm3, {mass:.0f} g if solid, ${bought:.2f} bought + ${filament:.2f} plastic = ${bought + filament:.2f}")
    ring = next(row[2] for row in c["cycloidal"] if "ring pins" in row[0])
    print(f"        cycloidal with the pins printed as part of the ring: ${ring:.2f} less")
    print(f"        cycloidal plastic by part (cm3): " + ", ".join(f"{k} {v:.0f}" for k, v in plastic_cm3().items()))
    train = lambda s, a, b: s[b][1] - s[a][0]
    print(f"        length from the motor's face to the lever's front: cycloidal {S['lever'][1]} mm, planetary {planetary.S['lever'][1]} mm")
    print(f"        length of the gears alone: cycloidal {train(S, 'pin ring', 'front plate')} mm, planetary {train(planetary.S, 'ring', 'carrier 2 front plate')} mm")


# --- Drawings ------------------------------------------------------------------------------------

C = planetary.C


def draw_section(ax):
    M, PR, stand = planetary.M, planetary.R, planetary.STAND

    def box(name, r0, r1, color, sides=(1, -1), z=1, **kw):
        s0, s1 = S[name] if isinstance(name, str) else name
        for sign in sides:
            ax.add_patch(Rectangle((s0, r0 if sign == 1 else -r1), s1 - s0, r1 - r0, fc=color, ec="#222", lw=0.8, zorder=z, **kw))

    def bearing(s0, s1, r0, r1, sides=(1, -1), up=0.0):
        for sign in sides:
            a, b = (sign * r0 + up, sign * r1 + up)
            ax.add_patch(Rectangle((s0, min(a, b)), s1 - s0, abs(b - a), fc="white", ec="#222", lw=0.8, zorder=4))
            ax.plot([s0, s1], [a, b], "k", lw=0.5, zorder=5), ax.plot([s0, s1], [b, a], "k", lw=0.5, zorder=5)

    half = M["size_mm"] / 2
    ax.add_patch(Rectangle((-M["body_length_mm"], -half), M["body_length_mm"], 2 * half, fc=C["motor"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((-82, -26), 8, 52, fc="none", ec="#666", ls="--", lw=1))
    top, low = stand["upright_height_mm"] - stand["axis_height_mm"], -stand["axis_height_mm"]
    ax.add_patch(Rectangle((0, 19.05), 10, top - 19.05, fc=C["stand"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((0, low), 10, -19.05 - low, fc=C["stand"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((-110, low), 110, 10, fc=C["stand"], ec="#222", lw=0.8))
    box("pin ring", R, RAD["pin_ring_outside"], C["ring"])
    box((10, 13), RAD["stop_shoulder"], R, C["ring"])
    box("ring pins", R - PIN_R, R + PIN_R, C["steel"], z=3)
    box("front housing flange", 43.5, 55, C["housing"])
    box("front housing web", 32.5, 53, C["housing"])
    box("front housing barrel", 32.5, 40.5, C["housing"])
    box((59, 63), 30.5, 32.5, C["housing"])
    outline, _ = disk_outline(points=3600)
    edge = np.hypot(*outline.T).mean()
    for name, up in (("disk 1", E), ("disk 2", -E)):
        s0, s1 = S[name]
        ax.add_patch(Rectangle((s0, -edge + up), s1 - s0, 2 * edge, fc=C["gear2"], ec="#222", lw=0.8, zorder=1))
        ax.add_patch(Rectangle((s0, LO - HOLE_R + up), s1 - s0, 2 * HOLE_R, fc="white", ec="#222", lw=0.6, zorder=2))
        ax.add_patch(Rectangle((s0, LO - 5), s1 - s0, 10, fc="#e8d9a8", ec="#222", lw=0.6, zorder=3))
        mid = (s0 + s1) / 2
        ax.add_patch(Rectangle((mid - 5, -15 + up), 10 if name == "disk 1" else 5.5, 30, fc=C["gear1"], ec="#222", lw=0.8, zorder=3))
        bearing(mid - 3.5, mid + 3.5, 15, 21, up=up)
    box((14, 22), 0, 15, C["gear1"], z=3)
    box((32, 32.5), 0, 14, C["gear1"], z=3), box((32.5, 33), 0, 14, C["gear1"], z=3)
    box("rear plate", 21, RAD["plate"], C["carrier"])
    bearing(14, 21, 15, 21)
    box("front plate", 11, RAD["plate"], C["carrier"])
    box((52, 72), 0, 25, C["carrier"])
    bearing(45, 52, 4, 11)
    box("output pins", LO - 4, LO + 4, C["steel"], sides=(1,), z=4)
    box("center pin", 0, 4, C["steel"], z=5)
    for name in ("bearing 1", "bearing 2"):
        bearing(*S[name], 25, 32.5)
    box((59, 63), 25, 27.5, "#ddd")
    s0, s1 = S["lever"]
    ax.add_patch(Rectangle((s0, -PR["lever_hub"]), s1 - s0, 2 * PR["lever_hub"], fc=C["lever"], ec="#222", lw=0.8))
    ax.add_patch(Rectangle((s1 + 2, -12), 6, 24, fc=C["sensor"], ec="#222", lw=0.8))
    box((0, 21), 0, 3.175, C["steel"], z=6)
    box((2, 12), 3.175, 5, "#bdbdbd", z=6), box((12, 14), 3.175, 11, "#bdbdbd", z=6)
    ax.plot([-90, 106], [0, 0], color="#c00", lw=0.7, ls="-.", zorder=7)
    # Outline of the planetary version, for size
    ghost = dict(fc="none", ec="#1f5fbf", ls="--", lw=1.4, zorder=8)
    ax.add_patch(Rectangle((106, -50), 20, 100, **ghost))
    ax.text(116, 0, "lever of the\nplanetary\nversion", color="#1f5fbf", ha="center", va="center", fontsize=8.5, zorder=9)
    notes = [("NEMA-23 motor", (-30, 14), (-30, 14)), ("Driver", (-78, 26), (-78, 38)), ("Same steel hub", (8, -8), (-34, -42)),
             ("36 steel ring pins, 5 mm", (30, 48), (-2, 86)), ("Two disks, half a turn apart", (28, 39), (40, 76)),
             ("Output pins, 8 mm,\nwith lined sleeves", (48.5, 31), (84, 82)), ("Two-part cam", (36, -10), (24, -84)),
             ("Three 6806 bearings", (27, -18), (-26, -84)), ("Center pin\nand 608 bearing", (49, -7), (66, -84)),
             ("Same front housing,\nbearings and lever", (66, -36), (112, -76))]
    for text, xy, at in notes:
        ax.annotate(text, xy, at, ha="center", va="center", fontsize=9, zorder=10,
                    arrowprops=dict(arrowstyle="-", lw=0.7, color="#333") if xy != at else None)
    for a, z, y, color in ((0, 92, -99, "#222"), (0, 126, -108, "#1f5fbf"), (-56, 0, -99, "#222")):
        ax.annotate("", (a, y), (z, y), arrowprops=dict(arrowstyle="<->", lw=0.9, color=color))
        ax.text((a + z) / 2, y, f"{z - a}", ha="center", va="center", fontsize=9, color=color, bbox=dict(fc="white", ec="none", pad=1))
    ax.set_xlim(-114, 136), ax.set_ylim(-114, 96)
    ax.set_aspect("equal"), ax.axis("off")
    ax.set_title("Cycloidal version on the same stand, cut through the joint axis (mm)", fontsize=12)


def draw_face(ax):
    ax.add_patch(Circle((0, 0), 55, fc=C["ring"], ec="#222"))
    for a in (45, 135, 225, 315):
        x, y = (58 * f(math.radians(a)) for f in (math.cos, math.sin))
        ax.add_patch(Circle((x, y), 8, fc=C["ring"], ec="#222", zorder=0)), ax.add_patch(Circle((x, y), 2.7, fc="white", ec="#222"))
    ax.add_patch(Circle((0, 0), R, fc="white", ec="#222", lw=0.8))
    cam = math.pi / 2
    outline, _ = disk_outline(points=3600)
    center = E * np.array([math.cos(cam), math.sin(cam)])
    ax.fill(*placed_disk(outline, cam).T, fc=C["gear2"], ec="#222", lw=0.8)
    for x, y in ring_centers():
        ax.add_patch(Circle((x, y), PIN_R, fc=C["steel"], ec="#222", lw=0.6))
    for k in range(OUT["count"]):
        a = 2 * math.pi * k / OUT["count"]
        at = LO * np.array([math.cos(a), math.sin(a)])
        ax.add_patch(Circle(at + center, HOLE_R, fc="white", ec="#222", lw=0.8))
        ax.add_patch(Circle(at, 5, fc="#e8d9a8", ec="#222", lw=0.8)), ax.add_patch(Circle(at, 4, fc=C["steel"], ec="#222", lw=0.8))
    ax.add_patch(Circle(center, 21, fc="white", ec="#222")), ax.add_patch(Circle(center, 15, fc=C["gear1"], ec="#222"))
    ax.add_patch(Circle((0, 0), 4, fc=C["steel"], ec="#222"))
    ax.annotate("", (-55, -72), (55, -72), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(0, -72, "110", ha="center", va="center", fontsize=9, bbox=dict(fc="white", ec="none", pad=1))
    for text, xy, at in (("Disk, 35 lobes", (20, 41), (34, 72)), ("36 ring pins", (-36, 30), (-62, 66)),
                         ("Output pin in its\noversized hole", (31, 0), (74, 22)), ("Cam, 0.9 mm\noff center", (-8, -6), (-70, -44))):
        ax.annotate(text, xy, at, ha="center", va="center", fontsize=9, arrowprops=dict(arrowstyle="-", lw=0.7, color="#333"))
    ax.set_xlim(-86, 90), ax.set_ylim(-84, 80)
    ax.set_aspect("equal"), ax.axis("off")
    ax.set_title("One disk from the front (mm)", fontsize=12)


if __name__ == "__main__":
    shape()
    strength()
    slack()
    losses()
    rubbing()
    cost()
    figure, axes = plt.subplots(1, 2, figsize=(17, 7.8), width_ratios=[1.5, 1])
    draw_section(axes[0])
    draw_face(axes[1])
    figure.tight_layout(pad=2)
    figure.savefig(IMAGES / "cycloidal-gearbox-section.png", dpi=130)
    print("\nAll checks passed" if not failures else f"\nFAILED: {', '.join(failures)}")
    raise SystemExit(bool(failures))
