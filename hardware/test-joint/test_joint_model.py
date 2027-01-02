"""3D model of the shoulder test joint. Writes the STEP assembly and the print files.

Sizes come from test_joint.json, which the approved 2D sheet was drawn from.
Sizes that only matter in 3D, such as fits, are the constants below. All in mm.

    uv run --python 3.12 --with build123d==0.15.0 --with matplotlib python hardware/test-joint/test_joint_model.py

Parts are built with the joint axis along Z, the lever toward +Z and the desk
toward -Y. The assembly is then turned to match the sheet: Z up, front from -Y.
"""

import json
import math
import sys
from pathlib import Path

from build123d import (Align, Axis, Box, Compound, Cone, Cylinder, Face, Line, Location, Plane, Polyline, Pos,
                       RegularPolygon, Rot, Spline, Wire, export_step, export_stl, extrude)

from check_test_joint import D, G, HERE, ORBIT, R, RING_TIP, S, STAND, LEVER, RANGE, SUN_TIP, m, n, tooth_outline, xp, xs, zp, zr, zs

# --- Fits: diameters, added to the nominal size. Guesses until a part is printed. ---
BEARING_608_FIT = 0.10
BEARING_6810_FIT = 0.15
JOURNAL_FIT = -0.10
PIN_FIT = 0.05
SLIDE_FIT = 0.40          # parts that center each other
M4_HOLE = 4.5             # screw clearance hole
M4_HEAD = (8.0, 4.6)      # socket head: diameter, depth
M4_NUT = (7.2, 3.7)       # across flats, depth
M4_THREAD = 3.5           # hole for a screw that cuts its own thread in the plastic
TIP_RELIEF = 0.6          # chamfer on gear edges that lie on the bed

SHAFT = 8.0               # 23HS30-2804S2, D-280
STEEL_HUB = {"flange": 32, "barrel": 16, "length": 13, "flange_thickness": 3, "hole_circle": 24}
FIRST_GEAR_FLANGE = 16    # radius
CLAMP_FIT = 0.15          # printed hub on the motor shaft, before the clamp screws close it
H = D["hub"]              # printed hub
HUB_SCREW_SEAT = 5        # depth of the heads in the hub, so that 12 mm screws end flush with the gear's flange
SWITCH = {"length": 20, "height": 10, "thickness": 6.4, "holes": 9.5}
BOARD = 23.0

UP = (Align.CENTER, Align.CENTER, Align.MIN)
PLANET_ANGLES = [90 + 360 / n * k for k in range(n)]
PILLAR_ANGLES = [a + 180 / n for a in PLANET_ANGLES]
CORNERS = (45, 135, 225, 315)


def cyl(radius, s0, s1, at=(0, 0)):
    return Pos(at[0], at[1], s0) * Cylinder(radius, s1 - s0, align=UP)


def tube(outer, inner, s0, s1):
    return cyl(outer, s0, s1) - cyl(inner, s0 - 1, s1 + 1)


def block(x0, x1, y0, y1, s0, s1):
    return Pos(x0, y0, s0) * Box(x1 - x0, y1 - y0, s1 - s0, align=(Align.MIN,) * 3)


def polar(radius, degrees):
    return radius * math.cos(math.radians(degrees)), radius * math.sin(math.radians(degrees))


def hexagon(flats, s0, s1, at, turn=0):
    shape = extrude(RegularPolygon(flats / 2, 6, major_radius=False), s1 - s0)
    return Pos(at[0], at[1], s0) * Rot(0, 0, turn) * shape


def sector(outer, inner, a0, a1, s0, s1):
    """Part of a ring between two angles in degrees."""
    a0, a1 = sorted((a0, a1))             # counterclockwise, so that the face points up
    steps = max(2, int((a1 - a0) / 15) + 1)
    far = outer * 1.2
    points = [(0, 0)] + [polar(far, a0 + (a1 - a0) * k / steps) for k in range(steps + 1)]
    wedge = Pos(0, 0, s0) * extrude(Face(Wire.make_polygon([(*p, 0) for p in points], close=True)), s1 - s0)
    return tube(outer, inner, s0, s1) & wedge


def gear(teeth, shift, s0, s1, internal=False):
    """Solid with an involute outline. The outline is the one checked in 2D, with each tooth side as one curve."""
    thin = G["backlash_per_mesh_mm"] / 2
    points = [tuple(p) for p in tooth_outline(teeth, shift, internal, thin)]
    per_tooth = len(points) // teeth
    extra = (per_tooth - 24) // 2          # 1 when the outline has a straight piece below the involute
    edges = []
    for k in range(teeth):
        tooth = points[k * per_tooth:(k + 1) * per_tooth]
        after = points[((k + 1) * per_tooth) % len(points)]
        side_1, side_2 = tooth[extra:extra + 12], tooth[extra + 12:extra + 24]
        if extra:
            edges.append(Line(tooth[0], side_1[0]))
        edges += [Spline(*side_1[::3], side_1[-1]) if 11 % 3 else Spline(*side_1[::3]), Line(side_1[-1], side_2[0]),
                  Spline(*side_2[::3], side_2[-1]) if 11 % 3 else Spline(*side_2[::3])]
        if extra:
            edges.append(Line(side_2[-1], tooth[-1]))
        edges.append(Line(tooth[-1], after))
    return Pos(0, 0, s0) * extrude(Face(Wire(edges)), s1 - s0)


def bed_chamfer(radius, s, up=1):
    """Material to cut from a gear's rim so that a spread first layer can't jam the teeth."""
    c = TIP_RELIEF
    cone = Cone(radius - c, radius, c, align=UP)
    ring = Cylinder(radius + 1, c, align=UP) - cone
    return Pos(0, 0, s) * (ring if up == 1 else Rot(180, 0, 0) * ring)


# --- Printed parts ----------------------------------------------------------------------

def stand():
    s0, s1 = S["stand upright"]
    h, half = STAND["axis_height_mm"], STAND["upright_width_mm"] / 2
    back = s1 - STAND["base_depth_mm"]
    low = -h + STAND["base_thickness_mm"]
    part = block(-half, half, -h, STAND["upright_height_mm"] - h, s0, s1)
    part += block(-STAND["base_width_mm"] / 2, STAND["base_width_mm"] / 2, -h, low, back, s1)
    for sign in (1, -1):
        x = STAND["rib_x_mm"][0] if sign == 1 else -STAND["rib_x_mm"][1]
        side = Face(Wire.make_polygon([(x, 55, s0), (x, low, s0), (x, low, back), (x, low + 8, back)], close=True))
        part += extrude(side, STAND["rib_x_mm"][1] - STAND["rib_x_mm"][0], dir=(1, 0, 0))
    part -= cyl((D["motor"]["pilot_diameter_mm"] + 0.4) / 2, s0 - 1, s1 + 1)
    part -= tube(CENTER_OUT + 0.15, CENTER_IN - 0.15, s1 - 2, s1 + 1)
    c = D["motor"]["hole_spacing_mm"] / 2
    for x in (c, -c):
        for y in (c, -c):
            part -= cyl(M4_HOLE / 2, s0 - 1, s1 + 1, (x, y)) + cyl(M4_HEAD[0] / 2, s1 - M4_HEAD[1], s1 + 1, (x, y))
    for a in CORNERS:
        at = polar(R["ring_bolts"], a)
        part -= cyl(M4_HOLE / 2, s0 - 1, s1 + 1, at) + hexagon(M4_NUT[0], s0 - 1, s0 + M4_NUT[1], at)
    return part


CENTER_OUT, CENTER_IN = 48.3, 41.0       # centering ring, radii
TONGUE_OUT, TONGUE_IN = 52.0, 49.0       # rim on the ring that centers the front housing


def centering_ring():
    """Centers the ring on the stand, and keeps the first planets from sliding back."""
    return tube(CENTER_OUT, CENTER_IN, 8.2, 13) + tube(44.8, CENTER_IN, 13, 19.4)


def ring():
    s0, s1 = S["ring"]
    part = cyl(R["ring_outside"], s0, s1)
    for a in CORNERS:
        part += cyl(R["ring_lobe"], s0, s1, polar(R["ring_bolts"], a))
    part += cyl(TONGUE_OUT, s1, s1 + 2.3)
    part -= gear(zr, xp, s0 + 5, s1 + 0.5, internal=True)
    part -= cyl(TONGUE_IN, s1, s1 + 3)
    part -= cyl(CENTER_OUT + SLIDE_FIT / 2, s0 - 1, 16)
    part -= Pos(0, 0, 16) * Cone(CENTER_OUT + SLIDE_FIT / 2, RING_TIP - 0.1, 3.1, align=UP)
    for a in CORNERS:
        part -= cyl(M4_HOLE / 2, s0 - 1, s1 + 1, polar(R["ring_bolts"], a))
    return part


def sun_1():
    """First gear. Three screws from the hub cut their thread in its flange. A steel hub may need other holes."""
    s0, s1 = S["hub"][1], S["sun 1 teeth"][1]
    top = S["sun 1 flange"][1]
    part = cyl(FIRST_GEAR_FLANGE, s0, top)
    part -= cyl((SHAFT + SLIDE_FIT) / 2, s0 - 1, 23)
    for a in CORNERS:
        part -= cyl(M4_THREAD / 2, s0 - 1, top + 1, polar(H["bolt_circle_mm"] / 2, a))
    return part + (gear(zs, xs, top, s1) - cyl((SHAFT + SLIDE_FIT) / 2, top - 1, D["motor"]["shaft_length_mm"] + 1.5))


def motor_hub():
    """Split clamp for the motor shaft. One M4 screw closes it, and it presses on the shaft's flat.

    Drawn with the slit toward +X and the flat toward +Y, then turned to the holes of the first gear.
    """
    s0, s1 = S["hub"]
    r = (SHAFT + CLAMP_FIT) / 2
    flat = D["motor"]["shaft_across_flat_mm"] - SHAFT / 2 + CLAMP_FIT / 2          # from the axis
    flat_from = D["motor"]["shaft_length_mm"] - D["motor"]["shaft_flat_length_mm"]
    part = cyl(H["radius_mm"], s0, s1) - cyl(r, s0 - 1, s1 + 1)
    part += cyl(r + 0.5, flat_from + 0.3, s1) & block(-r, r, flat, r + 0.5, flat_from + 0.3, s1)
    part -= block(0, H["radius_mm"] + 1, -H["slit_mm"] / 2, H["slit_mm"] / 2, s0 - 1, s1 + 1)
    x, head, nut = H["clamp_screw_x_mm"], H["clamp_head_y_mm"], H["clamp_nut_y_mm"]
    part -= Pos(x, -30, H["clamp_screw_s_mm"]) * Rot(-90, 0, 0) * Cylinder(4.3 / 2, 60, align=UP)
    part -= block(x - 4, 30, -30, -head, s0 - 1, s1 + 1)                            # seat for the head
    part -= block(x - M4_NUT[0] / 2, x + M4_NUT[0] / 2, nut, 30, s0 - 1, s1 + 1)    # slot that holds the nut
    for a in (90, 180, 270):                                                        # the fourth hole falls in the slit
        at = polar(H["bolt_circle_mm"] / 2, a)
        loose = M4_HOLE if a == 180 else M4_HOLE + 0.4                              # lets the two halves close
        part -= cyl(loose / 2, s0 - 1, s1 + 1, at) + cyl(M4_HEAD[0] / 2, s0 - 1, s0 + HUB_SCREW_SEAT, at)
    return Rot(0, 0, 45) * part


def planet(stage):
    s0, s1 = S[f"planets {stage}"]
    r = (D["bearings"]["planet"]["outside"] + BEARING_608_FIT) / 2
    part = gear(zp, xp, s0, s1) - bed_chamfer(m * (zp / 2 + 1 + xp), s0)
    if stage == 1:                       # one bearing, pushed in from the front
        return part - cyl(9.5, s0 - 1, s1 + 1) - cyl(r, s0 + 2.5, s1 + 1)
    return part - cyl(9.5, s0 - 1, s1 + 1) - cyl(r, s0 - 1, s0 + 8) - cyl(r, s1 - 8, s1 + 1)


def carrier_1():
    s0, s1 = S["carrier 1"]
    part = cyl(R["carrier"], s0, s1) + gear(zs, xs, s1, S["sun 2 teeth"][1])
    part += tube(17, 14, s1, s1 + 0.7)                                   # rubs on carrier 2
    for a in PLANET_ANGLES:
        at = polar(ORBIT, a)
        part -= cyl((D["pins_mm"]["diameter"] + PIN_FIT) / 2, s0 - 1, s1 + 1, at)
    part -= cyl(M4_HEAD[0] / 2, s0 - 1, s0 + 5, ) + cyl(M4_HOLE / 2, s0 - 1, 80)
    part -= hexagon(M4_NUT[0], S["sun 2 teeth"][1] - M4_NUT[1], 80, (0, 0))
    return part


LEVER_SEAT = 7            # depth of the heads in the lever, so that 40 mm screws fill their nuts
SPIGOT = 1.5                              # pillars reach this far into the front plate


def carrier_2_rear():
    s0, s1 = S["carrier 2 rear plate"]
    front = S["carrier 2 front plate"][0]
    part = cyl(R["carrier"], s0, s1) - cyl(SUN_TIP + 1.5, s0 - 1, s1 + 1)
    for a in PLANET_ANGLES:
        at = polar(ORBIT, a)
        part += cyl(5.5, s1, s1 + 1.9, at)
        part -= cyl((D["pins_mm"]["diameter"] + PIN_FIT) / 2, D["pins_mm"]["stage_2_from"], s1 + 5, at) + cyl(3.5, s0 - 1, s1, at)
    for a in PILLAR_ANGLES:
        at = polar(R["pillar_center"], a)
        part += cyl(R["pillar"], s1, front + SPIGOT, at)
        part -= cyl(M4_HOLE / 2, s0 - 1, front + 5, at) + cyl(M4_HEAD[0] / 2, s0 - 1, s0 + M4_HEAD[1], at)
    return part


def carrier_2_front():
    s0, s1 = S["carrier 2 front plate"]
    end = S["lever"][0] - 0.2
    journal = D["bearings"]["output"]["bore"] / 2
    part = cyl(R["carrier"], s0, s1 - 0.5) + cyl(27.5, s1 - 0.5, s1) + cyl(journal + JOURNAL_FIT / 2, s1, end)
    pin_end = D["pins_mm"]["stage_2_from"] + D["pins_mm"]["stage_2_length"]
    for a in PLANET_ANGLES:
        at = polar(ORBIT, a)
        part -= cyl((D["pins_mm"]["diameter"] + PIN_FIT) / 2, s0 - 1, pin_end + 0.2, at)
    for a in PILLAR_ANGLES:                                              # the screws from behind cut their thread here
        at = polar(R["pillar_center"], a)
        part -= cyl(R["pillar"] + 0.1, s0 - 1, s0 + SPIGOT + 0.1, at) + cyl(M4_THREAD / 2, s0 - 1, s1 + 1, at)
    for a in CORNERS:
        at = polar(R["output_bolts"], a)
        part -= cyl(M4_HOLE / 2, s0 - 1, end + 1, at) + hexagon(M4_NUT[0], s0 - 1, s0 + M4_NUT[1], at, a)
    return part


def pin_washer(stage):
    """Loose washer between a carrier and the bearing's inner ring. Loose, so that the carriers print flat."""
    s1 = S["carrier 1"][0] if stage == 1 else S["carrier 2 front plate"][0]
    return tube(5.5, 4.1, s1 - (3.4 if stage == 1 else 1.9), s1)


def spacer():
    return tube(27.5, D["bearings"]["output"]["bore"] / 2 + 0.1, S["bearing 1"][1], S["bearing 2"][0])


TAB = (-68, -48, 20)                      # sensor bracket's seat on the front housing: x from, x to, half width


def front_housing():
    s0, s1 = S["front housing flange"]
    w1, end = S["front housing web"][1], S["front housing barrel"][1]
    seat = (D["bearings"]["output"]["outside"] + BEARING_6810_FIT) / 2
    part = cyl(R["ring_outside"], s0, s1) + cyl(R["housing_web"], s1, w1) + cyl(R["housing_barrel"], w1, end)
    for a in CORNERS:
        part += cyl(R["ring_lobe"], s0, s1, polar(R["ring_bolts"], a))
    part += block(TAB[0], TAB[1], -TAB[2], TAB[2], s0, s1)
    for sign in (1, -1):                  # hard stops
        a0 = 180 - RANGE["lug_half_deg"] - RANGE["stop_deg"]
        part += sector(R["lever_hub"], R["lever_track_inner"], sign * a0, sign * (a0 - RANGE["stop_block_deg"]), w1 - 1, S["stop blocks"][1])
    part += block(R["lever_hub"] + 0.2, 53, -12, 12, s1, 97)            # wall that carries the switch
    part -= cyl(TONGUE_OUT + SLIDE_FIT / 2, s0 - 1, s0 + 2.5) + cyl(R["carrier"] + 1.5, s0, s1) + cyl(30.5, s0, end + 1)
    part -= cyl(seat, s1 - 1, S["bearing 1"][1]) + cyl(seat, S["bearing 2"][0], end + 1)
    part -= block(R["carrier"] + 1.3, R["lever_hub"] + 0.2, -10.5, 10.5, s1, 101)
    for y in (SWITCH["holes"] / 2, -SWITCH["holes"] / 2):               # upright slots, so the switch can be adjusted
        for s in (89, 90, 91, 92):
            part -= Pos(45, y, s) * Rot(0, 90, 0) * Cylinder(1.2, 12, align=UP)
    for a in CORNERS:
        part -= cyl(M4_HOLE / 2, s0 - 1, s1 + 1, polar(R["ring_bolts"], a))
    x = -RANGE["sensor_strut_inner_mm"]
    part -= block(TAB[0] - 1, x, -RANGE["sensor_strut_half_width_mm"] - 0.15, RANGE["sensor_strut_half_width_mm"] + 0.15, s0 - 1, s1 + 1)
    for y in (8, -8):
        part -= Pos(x - 1, y, 83.2) * Rot(0, 90, 0) * Cylinder(M4_THREAD / 2, 8.5, align=UP)
    return part


def sensor_bracket():
    s0, s1 = S["front housing flange"][0], S["sensor bracket"][1]
    face, half, x = S["sensor bracket"][0], RANGE["sensor_strut_half_width_mm"], -RANGE["sensor_strut_inner_mm"]
    part = block(TAB[0], x, -half, half, s0, s1) + block(TAB[0], 12, -half, half, face, s1)
    fit = BOARD / 2 + 0.25
    part -= block(-fit, 20, -fit, fit, face - 1, face + 3)              # board pocket, open to the right
    part -= cyl(5, face - 1, s1 + 1)
    part -= block(-22, -fit + 0.1, -5, 5, face - 1, s1 + 1)             # wires
    for y in (8, -8):
        part -= Pos(TAB[0] - 1, y, 83.2) * Rot(0, 90, 0) * (Cylinder(M4_HOLE / 2, 20, align=UP) + Cylinder(M4_HEAD[0] / 2, 1 + 3, align=UP))
    return part


def lever():
    s0, s1 = S["lever"]
    half, end, length = LEVER["arm_half_width_mm"][0], LEVER["arm_half_width_mm"][1] + 3, LEVER["length_mm"]
    x = math.sqrt(R["lever_hub"] ** 2 - half ** 2)
    arm = Face(Wire.make_polygon([(0, -half, s0), (x, -half, s0), (length, -end, s0), (length, end, s0), (x, half, s0), (0, half, s0)], close=True))
    part = cyl(R["lever_hub"], s0, s1) + extrude(arm, s1 - s0, dir=(0, 0, 1)) + cyl(end, s0, s1, (length, 0))
    part += tube(27.5, 25.3, S["bearing 2"][1], s0)                      # clamps the bearings' inner rings
    inner = R["lever_track_inner"]
    part += sector(R["lever_hub"], inner, -120, 0, S["lever track"][0], s0 + 1)
    lug = RANGE["lug_half_deg"]
    part += sector(R["lever_hub"], inner, 180 - lug, 180 + lug, S["stop lug"][0], s0 + 1)
    for r in LEVER["hole_radii_mm"]:
        part -= cyl(M4_HOLE / 2, s0 - 1, s1 + 1, (r, 0))
    for a in CORNERS:
        at = polar(R["output_bolts"], a)
        part -= cyl(M4_HOLE / 2, s0 - 1, s1 + 1, at) + cyl(M4_HEAD[0] / 2, s1 - LEVER_SEAT, s1 + 1, at)
    return part - cyl(3.05, s1 - 2.6, s1 + 1)


# --- Bought parts, simplified ----------------------------------------------------------------

def hub_turn():
    return 45 + spins()[1]


def motor_shaft():
    M = D["motor"]
    shaft = cyl(SHAFT / 2, 0, M["shaft_length_mm"])
    shaft -= block(-5, 5, M["shaft_across_flat_mm"] - SHAFT / 2, 5, M["shaft_length_mm"] - M["shaft_flat_length_mm"], 30)
    return Rot(0, 0, hub_turn()) * shaft


def screw(length, thread=False):
    """M4 socket head screw with its head below zero. `thread` leaves out the part that cuts into the plastic."""
    return Cylinder((M4_THREAD if thread else 4) / 2, length, align=UP) + Pos(0, 0, -4) * Cylinder(3.5, 4, align=UP)


def steel_hub():
    """The fallback for the printed hub."""
    s0, s1 = S["hub"][0], S["hub"][0] + STEEL_HUB["length"]
    return (tube(STEEL_HUB["barrel"] / 2, SHAFT / 2, s0, s1)
            + tube(STEEL_HUB["flange"] / 2, SHAFT / 2, s1 - STEEL_HUB["flange_thickness"], s1))


def bought():
    M, B, p = D["motor"], D["bearings"], D["pins_mm"]
    half = M["size_mm"] / 2
    items = {"motor": block(-half, half, -half, half, -M["body_length_mm"], 0) + cyl(M["pilot_diameter_mm"] / 2, 0, M["pilot_height_mm"])
             + motor_shaft()}
    x, y = H["clamp_screw_x_mm"], H["clamp_head_y_mm"]
    nut = Pos(0, 0, y + H["clamp_nut_y_mm"]) * extrude(RegularPolygon(3.5, 6, major_radius=False, rotation=30), 3.2)
    items["M4x20 clamp"] = Rot(0, 0, hub_turn()) * Pos(x, -y, H["clamp_screw_s_mm"]) * Rot(-90, 0, 0) * (screw(20) + nut)
    for k, a in enumerate((90, 180, 270)):
        items[f"M4x12 hub {k + 1}"] = Pos(*polar(H["bolt_circle_mm"] / 2, a + hub_turn()), S["hub"][0] + HUB_SCREW_SEAT) * screw(12, thread=True)
    for k, y in enumerate((8, -8)):
        items[f"M4x16 bracket {k + 1}"] = Pos(TAB[0] + 3, y, 83.2) * Rot(0, 90, 0) * screw(16, thread=True)
    b = B["planet"]
    for k, a in enumerate(PLANET_ANGLES):
        at = polar(ORBIT, a)
        for label, s in (("1", 22.5), ("2a", 49), ("2b", 70)):
            # Rings only: the inner ring is taken as 12 mm across, the usual size.
            items[f"608 {label}-{k + 1}"] = Pos(*at, 0) * tube(b["outside"] / 2, b["bore"] / 2, s, s + b["width"])
        s = S["planets 1"][0]
        items[f"pin 1-{k + 1}"] = cyl(4, s, s + p["stage_1_length"], at)
        items[f"pin 2-{k + 1}"] = cyl(4, p["stage_2_from"], p["stage_2_from"] + p["stage_2_length"], at)
    b = B["output"]
    for name in ("bearing 1", "bearing 2"):
        items[f"6810 {name[-1]}"] = tube(b["outside"] / 2, b["bore"] / 2, *S[name])
    for k, a in enumerate(CORNERS):
        at = polar(R["ring_bolts"], a)
        top = S["front housing flange"][1]
        items[f"M4x90 {k + 1}"] = Pos(*at, top) * Rot(180, 0, 0) * screw(90) + hexagon(7, 0.3, 3.5, at)
        at = polar(R["output_bolts"], a)
        top = S["lever"][1] - LEVER_SEAT
        items[f"M4x40 {k + 1}"] = Pos(*at, top) * Rot(180, 0, 0) * screw(40) + hexagon(7, 79.3, 82.5, at, a)
        x, y = (M["hole_spacing_mm"] / 2 * (1 if v > 0 else -1) for v in at)
        items[f"M4 head {k + 1}"] = cyl(2, 0.1, 6, (x, y)) + cyl(3.5, 5.4, 9.4, (x, y))
    for k, a in enumerate(PILLAR_ANGLES):
        items[f"M4x40 carrier {k + 1}"] = Pos(*polar(R["pillar_center"], a), S["carrier 2 rear plate"][0] + M4_HEAD[1]) * screw(40, thread=True)
    items["M4x40 core"] = Pos(0, 0, 38) * screw(40) + hexagon(7, 74.5, 77.7, (0, 0))
    return items


# --- Assembly -----------------------------------------------------------------------------------

def spins():
    """Angles that make the drawn planets and sun mesh with the ring, as in the 2D check."""
    step, turns = 360 / zr, []
    for a in PLANET_ANGLES:
        turns.append(a - (a - round(a / step) * step) * zr / zp)
    a, step = PLANET_ANGLES[0], 360 / zp
    offset = turns[0] - round((turns[0] - a - 180) / step) * step - a - 180
    return turns, a - offset * zp / zs + 180 / zs


def printed():
    """Every printed part in its place, with the joint axis along Z. The lever is level, pointing right."""
    turns, sun_turn = spins()
    parts = {"stand": stand(), "centering ring": centering_ring(), "ring": ring(),
             "motor hub": Rot(0, 0, sun_turn) * motor_hub(),
             "sun 1": Rot(0, 0, sun_turn) * sun_1(),
             "carrier 2 rear": carrier_2_rear(), "carrier 2 front": carrier_2_front(), "spacer": spacer(),
             "front housing": front_housing(), "lever": lever(), "sensor bracket": sensor_bracket()}
    # Only the teeth of sun 2 turn to mesh: its carrier holds the first planets at the angles drawn.
    global gear
    plain = gear
    gear = lambda *a, **k: Rot(0, 0, sun_turn) * plain(*a, **k)
    parts["carrier 1"] = carrier_1()
    gear = plain
    for stage in (1, 2):
        shape = planet(stage)
        for k, (a, turn) in enumerate(zip(PLANET_ANGLES, turns)):
            parts[f"washer {stage}-{k + 1}"] = Pos(*polar(ORBIT, a), 0) * pin_washer(stage)
            parts[f"planet {stage}-{k + 1}"] = Pos(*polar(ORBIT, a), 0) * Rot(0, 0, turn) * shape
    return parts


# How each part lies on the bed: turned about X so that this side is down, count, material.
PRINT = {
    "stand": (180, 1, "PLA"), "centering ring": (0, 1, "PLA"), "ring": (0, 1, "PLA"), "motor hub": (180, 1, "PLA"), "sun 1": (0, 1, "PLA"),
    "planet 1-1": (0, 3, "PLA"), "planet 2-1": (0, 3, "PLA"), "carrier 1": (0, 1, "PLA"),
    "carrier 2 rear": (0, 1, "PLA"), "carrier 2 front": (0, 1, "PLA"), "spacer": (0, 1, "PLA"),
    "washer 1-1": (0, 3, "PLA"), "washer 2-1": (0, 3, "PLA"),
    "front housing": (0, 1, "PLA"), "lever": (180, 1, "PLA"), "sensor bracket": (180, 1, "PLA"),
}


def for_print(name, part):
    part = Rot(PRINT[name][0], 0, 0) * part
    if name == "lever":
        part = Rot(0, 0, 45) * part
    box = part.bounding_box()
    return Pos(-box.center().X, -box.center().Y, -box.min.Z) * part


def file_name(name):
    return name.replace("planet 1-1", "planet-1-x3").replace("planet 2-1", "planet-2-x3").replace("washer 1-1", "washer-1-x3").replace("washer 2-1", "washer-2-x3").replace("sun 1", "sun-1-shaft-8").replace(" ", "-")


def placed(parts):
    """Turn to the axes of the approved sheet."""
    out = []
    for name, part in parts.items():
        part = Pos(0, 0, STAND["axis_height_mm"]) * Rot(90, 0, 0) * part
        part.label = name
        out.append(part)
    return Compound(label="shoulder test joint", children=out)


if __name__ == "__main__":
    parts = printed()
    out = HERE / "print"
    out.mkdir(exist_ok=True)
    for name in PRINT:
        export_stl(for_print(name, parts[name]), str(out / f"{file_name(name)}.stl"), tolerance=0.02, angular_tolerance=0.2)
    export_step(placed(parts), str(HERE / "test_joint.step"))
    print(f"Wrote {len(PRINT)} print files and test_joint.step")
