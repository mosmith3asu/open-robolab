"""Size other printed gearing for the arm's joints and compare it with the planned gearboxes.

Reads gearing_alternatives.json. For planetary, split-ring and stepped-planet
gearboxes it checks that the gears can be assembled, then estimates tooth stress,
contact pressure, slack, efficiency, motor margin, rubbing, size and cost. Does the
same for rope drives where it applies, and draws the elbow versions and a base rope drive.

Every gearbox uses the same rules, so the comparison is fairer than the numbers are
exact. Nothing here is measured. Needs numpy and matplotlib.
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
sys.path[:0] = [str(HERE.parent / "motor-choice"), str(HERE.parent / "gearbox-comparison"), str(HERE.parent / "test-joint")]
import motor_choice  # noqa: E402
import check_test_joint as test_joint  # noqa: E402
from gearbox_sizing import CONNECTOR_LIMIT_NM, lewis_y  # noqa: E402

D = json.loads((HERE / "gearing_alternatives.json").read_text())
DRIVES = json.loads((HERE.parent / "motor-choice" / "drives.json").read_text())
JOINTS, LIMIT, GAP, PLA = D["joints"], D["stress_limit_mpa"], D["backlash_per_mesh"], D["pla"]
ANGLE = math.radians(20)
STIFF = 3000 / (1 - 0.35 ** 2)               # plane-strain stiffness of PLA in MPa, as in the cycloidal comparison
CARRIER_PLATE, WALL = 3, 3.5                 # mm: split ring's carrier only guides planets; ring walls
check, failures = test_joint.check, test_joint.failures


# --- Tooth contacts -------------------------------------------------------------

def shift(teeth):
    """Profile shift that keeps small gears from being undercut."""
    return 0.3 if teeth < 14 else 0.2 if teeth < 17 else 0.0


def contact(z1, x1, z2, x2, internal, module):
    """Loss factor (loss = friction x factor), and worn flank length of both gears in mm."""
    side = -1 if internal else 1
    r = [z / 2 for z in (z1, z2)]
    base = [v * math.cos(ANGLE) for v in r]
    tip = [r[0] + 1 + x1, max(r[1] + side + x2, base[1])]
    reach = [math.sqrt(t * t - b * b) for t, b in zip(tip, base)]
    pitch, mid = math.pi * math.cos(ANGLE), [v * math.sin(ANGLE) for v in r]
    after = (reach[0] - mid[0]) / pitch
    before = min(side * (reach[1] - mid[1]) / pitch, mid[0] / pitch)
    factor = math.pi * (1 / z1 + side / z2) * (1 - (after + before) + after ** 2 + before ** 2)
    flanks = [(reach[0] ** 2 - (mid[0] - before * pitch) ** 2) / 2 / base[0],
              abs((mid[1] + side * before * pitch) ** 2 - (mid[1] - side * after * pitch) ** 2) / 2 / base[1]]
    return factor, [v * module for v in flanks]


class Mesh:
    """One set of planet contacts. Torque is on the central gear, per unit of joint torque; turns are relative to the carrier, per joint turn."""

    def __init__(self, name, central, planet, module, width, internal, torque, turns, shifts, planets):
        self.name, self.central, self.planet, self.m, self.width = name, central, planet, module, width
        self.internal, self.torque, self.turns, self.n = internal, torque, turns, planets
        self.share = 1.3 if planets == 3 else 1.5       # assumed: the busiest planet carries this much more than average
        x_central, x_planet = shifts
        self.factor, (flank_p, flank_c) = contact(planet, x_planet, central, x_central, True, module) if internal else \
            contact(planet, x_planet, central, x_central, False, module)
        self.flank = {"planet": (flank_p, planets * planet), "central": (flank_c, central)}

    def force(self, load):
        return load * 1000 * self.torque / self.n / (self.m * self.central / 2) * self.share

    def bending(self, load):
        smaller = self.planet if self.internal else min(self.central, self.planet)
        return self.force(load) / (self.width * self.m * lewis_y(smaller))

    def pressure(self, load):
        side = -1 if self.internal else 1
        bend = 2 / self.m * (1 / self.planet + side / self.central) / math.sin(ANGLE)
        return math.sqrt(self.force(load) / math.cos(ANGLE) / self.width * STIFF / 2 * bend / math.pi)

    def rubbing(self, load):
        """Rubbing work per joint turn on each mm2 of the harder-worked gear, divided by friction (mJ/mm2)."""
        work = load * 1000 * self.torque * 2 * math.pi * self.turns * self.factor
        return max(work / (count * self.width * length) for length, count in self.flank.values())


class Gearbox:
    def __init__(self, design):
        self.__dict__.update(design)
        self.spec, self.n = JOINTS[self.joint], self.planets
        m1, m2 = self.module
        w1, w2 = self.width
        t = self.spec["plate"]
        if self.type == "planetary":
            s, p, r = self.teeth
            i, x = 1 + r / s, shift(s)
            self.ratio, self.orbit = i * i, m1 * (s + p) / 2
            stage = lambda k, w, torque, turns: [
                Mesh(f"sun {k}", s, p, m1, w, False, torque / i, turns * (i - 1), (x, -x), self.n),
                Mesh(f"ring {k}", r, p, m1, w, True, torque * (1 - 1 / i), turns, (-x, -x), self.n)]
            self.meshes = stage(1, w1, 1 / i, i) + stage(2, w2, 1, 1)
            self.closes, self.spaced = r == s + 2 * p, (s + r) % self.n == 0
            self.planet_tip = m1 * (p / 2 + 1 - x)
            self.diameter = m1 * (r + 2.5) + 2 * (WALL + 1.5)
            self.length = w1 + w2 + 3 * t + 3
            self.slack = GAP / self.orbit * (1 + 1 / i)
            self.printed = 2 + 2 * self.n + 3          # suns, planets, carrier 1, carrier 2 in two parts; plus the ring below
        elif self.type == "split_ring":
            s, p1, r1, p2, r2 = self.teeth
            i1, i2 = r1 / s, r1 * p2 / (p1 * r2)
            self.ratio, self.orbit = (1 + i1) / (1 - i2), m1 * (s + p1) / 2
            carrier = self.ratio / (1 + i1)
            self.meshes = [Mesh("sun", s, p1, m1, w1, False, 1 / self.ratio, self.ratio - carrier, (0, 0), self.n),
                           Mesh("fixed ring", r1, p1, m1, w1, True, 1 - 1 / self.ratio, carrier, (0, 0), self.n),
                           Mesh("turning ring", r2, p2, m2, w2, True, 1, carrier - 1, (0, 0), self.n)]
            self.closes = s + p1 == r1 - p1 == r2 - p2
            self.spaced = (s + r1) % self.n == 0 and (p2 * r1 - p1 * r2) % (self.n * math.gcd(p1, p2)) == 0
            self.planet_tip = m1 * (p1 / 2 + 1)
            self.diameter = max(m1 * (r1 + 2.5) + 2 * (WALL + 1.5), m2 * (r2 + 2.5) + 2 * (2 * WALL + 1))
            self.length = w1 + w2 + 2 * CARRIER_PLATE + t + 2.5
            self.slack = GAP / (m2 * r2 / 2) * (1 + p2 / p1) + GAP / (m1 * s / 2) / self.ratio
            self.printed = 1 + self.n + 2 + 1
        else:
            s, p1, p2, r = self.teeth
            self.ratio, self.orbit = 1 + p1 * r / (s * p2), m1 * (s + p1) / 2
            self.meshes = [Mesh("sun", s, p1, m1, w1, False, 1 / self.ratio, self.ratio - 1, (shift(s), -shift(s)), self.n),
                           Mesh("ring", r, p2, m2, w2, True, 1 - 1 / self.ratio, 1, (shift(p2), shift(p2)), self.n)]
            self.closes = abs(m1 * (s + p1) - m2 * (r - p2)) < 1e-6
            self.spaced = (p2 * s + p1 * r) % (self.n * math.gcd(p1, p2)) == 0
            self.planet_tip = m1 * (p1 / 2 + 1 - shift(s))
            self.diameter = max(2 * (self.orbit + self.planet_tip + 0.8 + WALL), m2 * (r + 2.5) + 2 * (WALL + 1.5))
            self.length = w1 + w2 + 2 * t + 3
            self.slack = GAP / self.orbit
            self.printed = 1 + self.n + 2
        self.printed += 1                              # the outer ring or housing

    def efficiency(self, friction):
        loss = {k.name: friction * k.factor for k in self.meshes}
        if self.type == "planetary":
            i = math.sqrt(self.ratio)
            e = math.prod(1 - (1 - 1 / i) * (loss[f"sun {k}"] + loss[f"ring {k}"]) for k in (1, 2))
        elif self.type == "split_ring":
            s, p1, r1, p2, r2 = self.teeth
            i1, i2 = r1 / s, r1 * p2 / (p1 * r2)
            fixed = 1 - loss["fixed ring"]
            e = (1 + (1 - loss["sun"]) * fixed * i1) / (1 - fixed * (1 - loss["turning ring"]) * i2) / self.ratio
        else:
            e = 1 - (1 - 1 / self.ratio) * sum(loss.values())
        return 1 / (1 / e + self.spec["drag_nm"] * self.ratio / self.spec["torque_nm"])

    def margin(self, friction, graph="maker"):
        return margin(self.joint, self.ratio, self.efficiency(friction), graph)

    def plastic_g(self):
        """Rough solid mass: rings, planets, suns and plates as plain cylinders."""
        area = lambda r: math.pi * r * r
        across, (m1, m2), (w1, w2), t = self.diameter / 2, self.module, self.width, self.spec["plate"]
        planet = lambda z, m, w: self.n * w * (area(m * z / 2) - area(4 if self.type != "stepped" else 2.5))
        inside = lambda z, m: area(across) - area(m * z / 2)
        if self.type == "planetary":
            s, p, r = self.teeth
            volume = (w1 + w2) * (inside(r, m1) + area(m1 * s / 2)) + planet(p, m1, w1 + w2) + 3 * t * area(self.orbit + 8) * 0.8 + (self.length - w1 - w2) * inside(r, m1)
        elif self.type == "split_ring":
            s, p1, r1, p2, r2 = self.teeth
            volume = w1 * (inside(r1, m1) + area(m1 * s / 2)) + w2 * inside(r2, m2) + planet(p1, m1, w1) + planet(p2, m2, w2) \
                + 2 * CARRIER_PLATE * area(self.orbit + 6) * 0.7 + t * area(m2 * r2 / 2)
        else:
            s, p1, p2, r = self.teeth
            volume = w1 * (area(across) - area(across - WALL) + area(m1 * s / 2)) + w2 * inside(r, m2) + planet(p1, m1, w1) + planet(p2, m2, w2) \
                + 2 * t * area(self.orbit + 8) * 0.8
        return volume / 1000 * PLA["density_g_cm3"]


def margin(joint, ratio, efficiency, graph="maker"):
    pick = DRIVES["joints"][joint]
    return motor_choice.margin(DRIVES["motors"][pick["motor"]], ratio, motor_choice.joint_cases(joint, "heavy"),
                               efficiency, graph, limit=pick.get("current_limit", 1.0))


# --- Report -----------------------------------------------------------------------

def report(boxes):
    low, middle, high = D["friction"]
    for joint, spec in JOINTS.items():
        print(f"\n{joint}: {spec['torque_nm']} N*m, heavy masses at 0.25 m/s")
        for g in (b for b in boxes if b.joint == joint):
            working, blocked = spec["torque_nm"], spec["motor_limit_nm"] * g.ratio
            print(f" {g.name}, teeth {g.teeth}, module {g.module[0]}, {g.planets} planets, {g.ratio:.1f}:1")
            check("gears fit together and planets are evenly spaced", g.closes and g.spaced, f"center distance {g.orbit:.2f} mm")
            check("planets clear each other", 2 * g.orbit * math.sin(math.pi / g.n) - 2 * g.planet_tip >= 1,
                  f"{2 * g.orbit * math.sin(math.pi / g.n) - 2 * g.planet_tip:.1f} mm")
            check("fits the joint", g.diameter <= spec["diameter_max"] + 0.05, f"{g.diameter:.0f} mm across, {spec['diameter_max']} allowed")
            if joint == "J2":
                check("stall torque under the connector's limit", blocked <= CONNECTOR_LIMIT_NM, f"{blocked:.1f} N*m")
            bend = {k: max((c.bending(t), c.name) for c in g.meshes) for k, t in (("working", working), ("blocked", blocked))}
            press = {k: max((c.pressure(t), c.name) for c in g.meshes) for k, t in (("working", working), ("blocked", blocked))}
            for k in bend:
                check(f"tooth bending, {k}", bend[k][0] <= LIMIT[k], f"{bend[k][0]:.0f} MPa at the {bend[k][1]}, limit {LIMIT[k]:g}")
            rub = max((c.rubbing(working), c.name) for c in g.meshes)
            print(f"        contact pressure {press['working'][0]:.0f} MPa ({press['working'][1]}), blocked {press['blocked'][0]:.0f};"
                  f" rubbing {rub[0]:.0f} mJ/mm2 per turn ({rub[1]})")
            print(f"        efficiency {g.efficiency(high):.0%} to {g.efficiency(low):.0%}, margin {g.margin(high):.2f} to {g.margin(low):.2f},"
                  f" weaker motor graph {g.margin(middle, 'cross'):.2f}")
            if joint in motor_choice.HOLD:
                motor = DRIVES["motors"][DRIVES["joints"][joint]["motor"]]
                sinking = [motor_choice.sink(motor, g.ratio, g.efficiency(middle), load) for load in motor_choice.HOLD[joint]]
                print(f"        power lost, windings shorted: resists {sinking[0][0]:.1f} N*m; with middle, then heavy masses: "
                      + ", ".join("falls" if v is None else f"sinks {math.degrees(v):.0f} degrees/s" for _, v in sinking))
            print(f"        slack {math.degrees(g.slack):.2f} degrees, gears {g.length:.0f} mm long, {g.printed} printed parts, about {g.plastic_g():.0f} g if solid")
    print("\nElbow: best possible margin by ratio, with a lossless gearbox and with 90%")
    print("        " + ", ".join(f"{r}:1 {margin('J3', r, 1.0):.2f}/{margin('J3', r, 0.9):.2f}" for r in (16, 20, 25, 30, 36, 45)))


def ropes(boxes):
    rope = D["rope"]
    for name in ("J1", "J2 last stage"):
        r = rope[name]
        ratio = r["drum_pitch"] / r["sheave_pitch"]
        first = 1.0 if name == "J1" else 6.0
        blocked = r["motor_limit_nm"] * ratio * first
        pull = lambda t: t * 1000 / (r["drum_pitch"] / 2)
        preload = pull(blocked) / 2
        strength = rope["strength_n"][str(r["rope"])]
        turns = 2 * r["limit_deg"] / 360 * ratio + r["holding_wraps"]
        print(f"\nRope drive, {name}: {ratio:g}:1, {r['rope']} mm rope on a {r['sheave_pitch']} mm sheave and a {r['drum_pitch']} mm drum")
        check("rope isn't bent too sharply", r["sheave_pitch"] / r["rope"] >= 8, f"sheave {r['sheave_pitch'] / r['rope']:g} times the rope, needs 8")
        check("rope is strong enough when blocked", (pull(blocked) + preload) / strength <= 0.4,
              f"{pull(r['torque_nm']):.0f} N working, {pull(blocked):.0f} blocked + {preload:.0f} preload, {(pull(blocked) + preload) / strength:.0%} of its strength")
        print(f"        sheave carries {turns:.1f} turns of rope, {turns * r['groove_pitch']:.0f} mm long; side load on its bearings up to {pull(blocked) + 2 * preload:.0f} N")
        length = 100                                    # mm of rope that stretches: free span and part of the wraps, assumed
        stretch = pull(r["torque_nm"]) / (0.3 * strength) * rope["stretch_at_30_percent_load"] * length / (r["drum_pitch"] / 2)
        print(f"        stretch at the working torque about {math.degrees(stretch):.2f} degrees")
        if name == "J1":
            print(f"        the planned gear pair's slack: {math.degrees(GAP / r['gear_radius']):.2f} degrees, {GAP / r['gear_radius'] * 500:.1f} mm at 500 mm")
            print(f"        margin at 95%: {margin('J1', ratio, rope['efficiency']):.2f}, 80%: {margin('J1', ratio, 0.8):.2f}")
        else:
            box = next(b for b in boxes if b.joint == "J2" and b.type == "planetary")
            stage = [1 - 5 / 6 * f * sum(c.factor for c in box.meshes[:2]) for f in D["friction"]]
            total = [1 / (1 / (s * rope["efficiency"]) + 0.02 * 36 / 13) for s in stage]
            print(f"        with a 6:1 planetary stage first: efficiency {total[2]:.0%} to {total[0]:.0%}, margin {margin('J2', 36, total[2]):.2f} to {margin('J2', 36, total[0]):.2f}")
            print(f"        slack from the first stage {math.degrees(GAP / box.orbit / ratio):.2f} degrees; axes {(r['drum_pitch'] + r['sheave_pitch']) / 2:g} mm apart,"
                  f" about {55 + (r['drum_pitch'] + r['sheave_pitch']) / 2 + r['drum_pitch'] / 2 + 5:.0f} mm long")


def cost(boxes):
    print("\nElbow: cost of the gears, whole packs")
    for g in (b for b in boxes if b.joint == "J3"):
        bought = sum(v for _, v in D["elbow_costs_usd"][g.name])
        plastic = g.plastic_g() / 1000 * PLA["filament_usd_per_kg"]
        print(f"        {g.name:<26} ${bought:.2f} bought + ${plastic:.2f} plastic = ${bought + plastic:.2f}")


# --- Drawing -------------------------------------------------------------------------

C = test_joint.C
EDGE = dict(ec="#222", lw=0.7)


def gear(ax, teeth, module, x, center, angle, color, internal=False, z=2):
    keep, test_joint.m = test_joint.m, module
    points = test_joint.turned(test_joint.tooth_outline(teeth, x, internal, thin=GAP), angle, center)
    test_joint.m = keep
    ax.fill(*points.T, fc=color, zorder=z, **EDGE)


def face(ax, g):
    """Gears seen along the joint axis, sun and large planets in front."""
    m1, m2 = g.module
    ax.add_patch(Circle((0, 0), g.diameter / 2, fc=C["ring"], **EDGE))
    spots = [2 * math.pi * k / g.n + math.pi / 2 for k in range(g.n)]
    if g.type == "stepped":
        s, p1, p2, r = g.teeth
        ax.add_patch(Circle((0, 0), g.orbit + g.planet_tip + 0.8, fc="#eef2df", **EDGE))
        gear(ax, r, m2, shift(p2), (0, 0), 0, "white", True)
    else:
        s, p1, r = g.teeth[:3]
        gear(ax, r, m1, -shift(s), (0, 0), 0, "white", True)
        if g.type == "split_ring":
            p2 = g.teeth[3]
    outer, planet = (r, p2) if g.type == "stepped" else (r, p1)
    for a in spots:
        center = g.orbit * np.array([math.cos(a), math.sin(a)])
        # The planet's tooth pattern must match the ring's where they touch, in direction a. The ring
        # outline is its hollow, so both outlines have a tooth at angle 0 there.
        turn = a - (a * outer % (2 * math.pi)) / planet
        x1 = -shift(s) if g.type != "split_ring" else 0
        gear(ax, p1, m1, x1, center, turn, C["gear2"], z=3)
        if g.type != "planetary":
            gear(ax, p2, m2, shift(p2), center, turn, "#f0b89a", z=4)
        ax.add_patch(Circle(center, 2.5 if g.type == "stepped" else 4, fc=C["steel"], zorder=5, **EDGE))
    # The sun's tooth spaces must match a planet's teeth on the line to the first planet.
    a, center_turn = spots[0], spots[0] - (spots[0] * outer % (2 * math.pi)) / planet
    phase = ((a + math.pi - center_turn) * p1) % (2 * math.pi)
    gear(ax, s, m1, shift(s) if g.type != "split_ring" else 0, (0, 0), a + (math.pi + phase) / s, C["gear1"], z=3)
    ax.annotate("", (-g.diameter / 2, -56), (g.diameter / 2, -56), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(0, -56, f"{g.diameter:.0f}", ha="center", va="center", fontsize=9, bbox=dict(fc="white", ec="none", pad=1))


def section(ax, g):
    """Half-section: the gears cut through a planet at the top. Left is the motor side."""
    (m1, m2), (w1, w2), t, outside = g.module, g.width, g.spec["plate"], g.diameter / 2

    def box(x, w, r0, r1, color, mirror=True, z=1):
        for low in (r0, -r1) if mirror else (r0,):
            ax.add_patch(Rectangle((x, low), w, r1 - r0, fc=color, zorder=z, **EDGE))

    def planet(x, w, teeth, m, color):
        box(x, w, g.orbit - m * teeth / 2, g.orbit + m * teeth / 2, color, z=3)

    hole = 2.5 if g.type == "stepped" else 4
    if g.type == "planetary":
        s, p, r = g.teeth
        a, b = 0, w1 + 1 + 2 * t + 1                    # start of each planet row
        box(0, g.length, m1 * r / 2, outside, C["ring"])
        planet(a, w1, p, m1, C["gear2"]), planet(b, w2, p, m1, C["gear2"])
        box(a, w1, 0, m1 * s / 2, C["gear1"]), box(w1 + 1 + t, b + w2 - w1 - 1 - t, 0, m1 * s / 2, C["gear1"], z=2)
        box(w1 + 1, t, 0, g.orbit + 8, C["carrier"]), box(b - 0.5 - t + 0.5, t - 0.5, m1 * s / 2 + 1, g.orbit + 8, C["carrier"])
        box(b + w2 + 1, t, 0, g.orbit + 8, C["carrier"])
        box(a, w1 + 1 + t, g.orbit - hole, g.orbit + hole, C["steel"], z=4), box(b - t, w2 + 2 * t + 1, g.orbit - hole, g.orbit + hole, C["steel"], z=4)
    elif g.type == "split_ring":
        s, p1, r1, p2, r2 = g.teeth
        a = CARRIER_PLATE + 0.5
        b = a + w1 + 0.5
        end = b + w2 + 0.5
        box(0, b - 0.5, m1 * r1 / 2, outside, C["ring"])
        box(b, g.length - b, m2 * r2 / 2 + 1.25 * m2 + WALL + 1, outside, C["ring"])
        box(b, w2 + 1 + CARRIER_PLATE + t, m2 * r2 / 2, m2 * (r2 / 2 + 1.25) + WALL, C["lever"], z=2)
        box(end + CARRIER_PLATE + 0.5, t, 0, m2 * r2 / 2, C["lever"], z=2)
        planet(a, w1, p1, m1, C["gear2"]), planet(b - 0.5, w2 + 0.5, p2, m2, "#f0b89a")
        box(0, a + w1, 0, m1 * s / 2, C["gear1"])
        box(0, CARRIER_PLATE, m1 * s / 2 + 1, g.orbit + 6, C["carrier"]), box(end, CARRIER_PLATE, 0, g.orbit + 6, C["carrier"])
        box(0, end + CARRIER_PLATE, g.orbit - hole, g.orbit + hole, C["steel"], z=4)
    else:
        s, p1, p2, r = g.teeth
        a = t + 1
        b = a + w1 + 1
        box(0, b, outside - WALL, outside, C["ring"]), box(b, g.length - b, m2 * r / 2, outside, C["ring"])
        planet(a, w1, p1, m1, C["gear2"]), planet(b - 1, w2 + 1, p2, m2, "#f0b89a")
        box(0, a + w1, 0, m1 * s / 2, C["gear1"])
        box(0, t, m1 * s / 2 + 1, g.orbit + 8, C["carrier"]), box(b + w2 + 1, t, 0, g.orbit + 8, C["carrier"])
        box(0, g.length, g.orbit - hole, g.orbit + hole, C["steel"], z=4)
    ax.plot([-5, g.length + 5], [0, 0], color="#c00", lw=0.7, ls="-.", zorder=6)
    ax.annotate("", (0, -56), (g.length, -56), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(g.length / 2, -56, f"{g.length:.0f}", ha="center", va="center", fontsize=9, bbox=dict(fc="white", ec="none", pad=1))


def rope_views(top, side):
    r = D["rope"]["J1"]
    drum, sheave = r["drum_pitch"] / 2, r["sheave_pitch"] / 2
    apart, tall = drum + sheave, 20
    cross = math.acos((drum + sheave) / (apart + 1.5))    # the drums stand 1.5 mm apart so the rope can cross over
    top.add_patch(Circle((0, 0), drum, fc=C["ring"], **EDGE)), top.add_patch(Circle((apart + 1.5, 0), sheave, fc=C["gear1"], **EDGE))
    top.add_patch(Circle((apart + 1.5, 0), 2.5, fc=C["steel"], **EDGE)), top.add_patch(Circle((0, 0), 12, fc="white", **EDGE))
    for sign, color in ((1, "#c0392b"), (-1, "#1f5fbf")):
        a = sign * cross
        top.plot([drum * math.cos(a), apart + 1.5 - sheave * math.cos(a)], [drum * math.sin(a), -sheave * math.sin(a)], color=color, lw=1.6, zorder=5)
        t = np.linspace(a, sign * math.radians(168), 90)
        top.plot(drum * np.cos(t), drum * np.sin(t), color=color, lw=1.6, zorder=5)
        end = sign * math.radians(168)
        top.add_patch(Circle(((drum - 5) * math.cos(end), (drum - 5) * math.sin(end)), 2, fc=C["steel"], zorder=6, **EDGE))
    t = np.linspace(0, 2 * math.pi, 60)
    top.plot(apart + 1.5 + sheave * np.cos(t), sheave * np.sin(t), color="#7d3c98", lw=1.6, zorder=5)
    top.text(0, 28, "drum on the\nturning base", ha="center", va="center", fontsize=8.5)
    top.annotate("sheave on\nthe motor", (apart, 7), (apart - 2, 34), ha="center", fontsize=8.5, arrowprops=dict(arrowstyle="-", lw=0.7))
    top.annotate("screws that\ntighten the rope", (-drum + 5, 0), (-20, -30), ha="center", fontsize=8.5, arrowprops=dict(arrowstyle="-", lw=0.7))
    top.annotate("", (-drum, -62), (apart + 1.5 + sheave, -62), arrowprops=dict(arrowstyle="<->", lw=0.8))
    top.text(8, -62, f"{drum + apart + 1.5 + sheave:.0f}", ha="center", va="center", fontsize=9, bbox=dict(fc="white", ec="none", pad=1))
    side.add_patch(Rectangle((-drum, 0), 2 * drum, tall, fc=C["ring"], **EDGE)), side.add_patch(Rectangle((-12, -4), 24, tall + 8, fc="white", **EDGE))
    side.add_patch(Rectangle((apart + 1.5 - sheave, 1), 2 * sheave, tall - 2, fc=C["gear1"], **EDGE))
    side.add_patch(Rectangle((apart + 1.5 - 2.5, tall - 1), 5, 6, fc=C["steel"], **EDGE)), side.add_patch(Rectangle((apart + 1.5 - 21, tall + 5), 42, 48, fc=C["motor"], **EDGE))
    for x in (-8, 4):
        side.add_patch(Rectangle((apart + 1.5 + x, -5), 4, 5, fc="white", **EDGE))
    side.add_patch(Rectangle((apart + 1.5 - 4, -5), 8, 7, fc=C["steel"], **EDGE))
    side.annotate("second bearing for the sheave", (apart - 4, -4), (10, -20), ha="center", fontsize=8.5, arrowprops=dict(arrowstyle="-", lw=0.7))
    side.text(apart + 1.5, tall + 29, "NEMA-17", ha="center", va="center", fontsize=8.5)
    for k in range(11):
        y = 2.2 + 1.5 * k
        side.plot([apart + 1.5 - sheave, apart + 1.5 + sheave], [y, y + 0.7], color="#7d3c98", lw=1.1)
    side.plot([-drum, drum], [3, 9], color="#1f5fbf", lw=1.4), side.plot([-drum, drum], [11, 17], color="#c0392b", lw=1.4)
    side.annotate("", (-drum - 5, 0), (-drum - 5, tall), arrowprops=dict(arrowstyle="<->", lw=0.8))
    side.text(-drum - 12, tall / 2, f"{tall}", ha="center", va="center", fontsize=9)
    side.text(-30, 42, "side view", ha="center", fontsize=8.5, color="#555")


def draw(boxes):
    elbow = [b for b in boxes if b.joint == "J3"]
    figure, axes = plt.subplots(2, 5, figsize=(21, 9.4), width_ratios=[1, 1, 1, 1, 1.35], height_ratios=[1, 1])
    planned = elbow[0]
    for column, g in enumerate(elbow):
        face(axes[0, column], g), section(axes[1, column], g)
        axes[0, column].set_title(f"Elbow: {g.name if g.type == 'planetary' else f'{g.name} {g.ratio:.0f}:1'}", fontsize=12)
        if g is not planned:
            axes[1, column].add_patch(Rectangle((0, -planned.diameter / 2), planned.length, planned.diameter, fc="none", ec="#1f5fbf", ls="--", lw=1.3, zorder=8))
        axes[0, column].set_xlim(-50, 50), axes[0, column].set_ylim(-60, 50)
        axes[1, column].set_xlim(-22, 78), axes[1, column].set_ylim(-60, 50)
    rope_views(axes[0, 4], axes[1, 4])
    axes[0, 4].set_title("Base: rope drive 8:1", fontsize=12)
    axes[0, 4].set_xlim(-66, 84), axes[0, 4].set_ylim(-68, 62)
    axes[1, 4].set_xlim(-76, 90), axes[1, 4].set_ylim(-30, 90)
    for ax in axes.flat:
        ax.set_aspect("equal"), ax.axis("off")
    figure.text(0.02, 0.02, "Millimeters. Top: seen along the joint axis. Bottom: cut along the axis, motor on the left. Blue dashes: size of the planned 36:1 gearbox."
                " Orange: sun. Red-brown: planets. Violet: carriers. Blue: the split ring's turning output.", fontsize=10)
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    figure.savefig(IMAGES / "gearing-alternatives.png", dpi=110)


if __name__ == "__main__":
    all_boxes = [Gearbox(d) for d in D["designs"]]
    report(all_boxes)
    ropes(all_boxes)
    cost(all_boxes)
    draw(all_boxes)
    print("\nAll checks passed" if not failures else f"\nFAILED: {', '.join(failures)}")
    raise SystemExit(bool(failures))
