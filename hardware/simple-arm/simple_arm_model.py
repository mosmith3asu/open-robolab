"""3D model of the simplified whole arm: slim lofted links, motors outside, and the wires inside.

    uv run --python 3.12 --with build123d==0.15.0 python hardware/simple-arm/simple_arm_model.py

Writes simple_arm.step and one STL per link and kind into meshes/. Sizes are in
simple_arm.json. All in mm, in the arm's base frame with the arm straight up:
x forward, y left, z up. Explained in docs/simple-arm.md.
"""

import json
import math
from pathlib import Path

from build123d import (Align, Axis, Box, Compound, Cylinder, Plane, Polyline, Pos, RectangleRounded, Rot, export_step,
                       export_stl, extrude, fillet, loft, make_face, revolve, Sphere, Vector)

import wires

HERE = Path(__file__).resolve().parent
Z = json.loads((HERE / "simple_arm.json").read_text())
LAYOUT = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
JOINT = json.loads((HERE.parent / "test-joint/test_joint.json").read_text())

L = {k: v * 1000 for k, v in LAYOUT["lengths_m"].items()}
J2 = L["desk_to_shoulder"]
J3 = J2 + L["shoulder_to_elbow"]
J5 = J3 + L["elbow_to_wrist"]
FLANGE = J5 + L["wrist_to_flange"]
GRASP = FLANGE + L["flange_to_grasp"]
ORIGIN = {"base": 0.0, "link1": 0.0, "link2": J2, "link3": J3, "link4": J3, "link5": J5, "link6": J5}
M17, M23, SERVO = (Z["from_maker"][k] for k in ("nema17", "nema23", "servo"))
WALL = Z["wall"]
MIN3 = (Align.MIN,) * 3


# --- Shapes ---------------------------------------------------------------------------------

def box(x, y, z):
    (x0, x1), (y0, y1), (z0, z1) = sorted(x), sorted(y), sorted(z)
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN3)


def upright(radius, z0, z1, at=(0, 0)):
    return Pos(at[0], at[1], z0) * Cylinder(radius, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def across(radius, y0, y1, height, x=0):
    """Cylinder along y."""
    y0, y1 = sorted((y0, y1))
    return Pos(x, (y0 + y1) / 2, height) * Rot(90, 0, 0) * Cylinder(radius, y1 - y0)


def barrel(profile, height, grow=0.0, ends=0.0):
    """Turned shape around a joint axis along y. `profile` lists (y, radius)."""
    p = [(y, r + grow) for y, r in profile]
    p[0], p[-1] = (p[0][0] - ends, p[0][1]), (p[-1][0] + ends, p[-1][1])
    face = make_face(Polyline((0, p[0][0]), *[(r, y) for y, r in p], (0, p[-1][0]), close=True))
    return Pos(0, 0, height) * revolve(face, Axis.Y)


def lofted(sections, height, inset=0.0):
    """Smooth body through rounded rectangles: (height, x from, x to, half width in y, corner radius)."""
    faces = []
    for z, x0, x1, half, corner in sections:
        w, d = x1 - x0 - 2 * inset, 2 * (half - inset)
        r = min(max(corner - inset, 1.0), min(w, d) / 2 - 0.1)
        faces.append(Plane.XY.offset(height + z) * Pos((x0 + x1) / 2, 0) * RectangleRounded(w, d, r))
    return loft(faces)


def lofted_block(section, height):
    """Straight block with one of the sections above as its outline."""
    z, x0, x1, half, corner = section
    return Pos((x0 + x1) / 2, 0) * extrude(Plane.XY.offset(z) * RectangleRounded(x1 - x0, 2 * half, corner), height)


def slot(length, width, depth):
    """Rounded slot standing along z, cut along x."""
    return Box(depth, width, length - width) + Pos(0, 0, (length - width) / 2) * Rot(0, 90, 0) * Cylinder(width / 2, depth) \
        + Pos(0, 0, -(length - width) / 2) * Rot(0, 90, 0) * Cylinder(width / 2, depth)


def near(a, b):
    return all(getattr(a.min, k) < getattr(b.max, k) and getattr(b.min, k) < getattr(a.max, k) for k in "XYZ")


def tube_pieces(points, radius):
    """Round wire bundle, or the channel for one, as straight pieces with a ball at each bend."""
    out = []
    for p, q in zip(points, points[1:]):
        v = Vector(*q) - Vector(*p)
        out += [Plane(origin=p, z_dir=v) * Cylinder(radius, v.length, align=(Align.CENTER, Align.CENTER, Align.MIN)), Pos(*q) * Rot(31, 47, 13) * Sphere(1.03 * radius)]     # touching exactly makes cuts fail
    return out


def bolt_circle(part, height, spec, y0, y1):
    """Holes that bolt a fork to the gearbox output."""
    r, count, size = spec
    for k in range(count):
        a = 2 * math.pi * k / count
        part -= across(size / 2, y0, y1, height + r * math.sin(a), r * math.cos(a))
    return part


def core(z, up):
    """One half of the common connector: disc with four bolt holes and a pin hole. `up` is 1 above the plane, -1 below."""
    c = Z["connector"]
    t = c["half_thickness"]
    lo, hi = sorted((z, z + up * t))
    part = upright(c["diameter"] / 2, lo, hi)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        part -= upright(c["bolt_hole"] / 2, lo - 1, hi + 1, (c["bolt_circle"] / 2 * math.cos(a), c["bolt_circle"] / 2 * math.sin(a)))
    return part - upright(c["pin_hole"] / 2, lo - 1, hi + 1, (c["pin_circle"] / 2, 0))


def bored(z, up):
    """Connector half with room for the plug in its middle."""
    t = Z["connector"]["half_thickness"]
    return core(z, up) - upright(Z["connector"]["wire_bore"] / 2, z - t - 1, z + t + 1)


def plug(z, up):
    x, y = (v / 2 for v in Z["connector"]["plug"])
    return box((-x, x), (-y, y), (z, z + up * (Z["connector"]["half_thickness"] - 1)))


def seat(z, up):
    lo, hi = sorted((z, z + up * Z["connector"]["half_thickness"]))
    return upright(Z["connector"]["diameter"] / 2, lo, hi)


def drive(link, name, height, face, side, scale, motor):
    """Bought and printed insides of J2 or J3. `face` is the output face, `side` points from it to the motor."""
    S, R = JOINT["along_axis_mm"], JOINT["radius_mm"]
    length = S["lever"][0]
    at = lambda s: face + side * (length - s) * scale
    shell = across(R["ring_outside"] * scale, at(S["stand upright"][0]), at(S["front housing web"][1]), height)
    shell += across(R["housing_barrel"] * scale, at(S["front housing web"][1]), at(length), height)
    reach = R["ring_bolts"] * scale * math.sqrt(0.5)
    for x in (reach, -reach):
        for z in (reach, -reach):
            shell += across(R["ring_lobe"] * scale, at(S["stand upright"][0]), at(S["front housing flange"][1]), height + z, x)
    m = motor["side"] / 2
    end = at(0) + side * motor["length"]
    return {f"{name} gearbox": (link, "gearbox", shell), f"{name} motor": (link, "motor", box((-m, m), (at(0), end), (height - m, height + m)))}


# --- Wires ------------------------------------------------------------------------------------
# Each path belongs to the link that carries it. Its channel is cut from that link's printed parts.

W = Z["wires"]
LIMITS = {j["name"]: Z["limits_deg"].get(j["name"], (math.degrees(j["min_rad"]), math.degrees(j["max_rad"]))) for j in LAYOUT["joints"]}


def loop(name):
    """Slack loop with the arm straight up."""
    spec = W["loops"][name]
    size, _, _ = wires.loop_size(spec, LIMITS[name], wires.SENSE[name])
    flat = wires.loop_points(spec, size, spec["to_deg"])
    if name in ("J2", "J3"):
        return [(a, spec["at"], b + (J2 if name == "J2" else J3)) for a, b in flat]
    return [(a, b, spec["at"] + (J3 if name == "J4" else J5)) for a, b in flat]


def wire_paths():
    """Name to (link, radius, points)."""
    base_, elbow_, bus, tool, lead = (W[k] for k in ("through_base", "to_elbow", "servo_bus", "tool", "motor_leads"))
    plane2, plane3 = J2 + Z["upper_arm"]["plane_above_J2"], J3 + Z["forearm"]["plane_above_J3"]
    t = Z["connector"]["half_thickness"]
    two, three, four, six = (W["loops"][k] for k in ("J2", "J3", "J4", "J6"))
    under2, under3 = J2 - 60.6, J3 - 48.2                   # between the gearbox ring and the shell
    beside2, beside3 = J2 - 34.6, J3 - 25.6                 # between the motor and the ring around it
    plate2, plate3 = 46.0, -35.8                            # inside the gearbox's motor plate
    m2, m3 = J2 - M23["side"] / 2 - lead - 0.2, J3 - M17["side"] / 2 - lead - 0.2
    return {
        "wires in the base": ("base", base_, [(35, 45, 10), (12, 15, 22), (0, 0, 40), (0, 0, 72)]),
        "wires to the shoulder": ("link1", base_, [(0, 0, 72), (0, 0, 100), (0, 8, under2), (0, plate2, under2), (0, plate2, beside2), (0, 60, beside2)]),
        "wires around the shoulder motor": ("link1", elbow_, [(0, 60, beside2), (0, two["at"], beside2), (0, two["at"], J2 - two["inside"])]),
        "shoulder motor leads": ("link1", lead, [(0, 104, m2), (0, 60, m2)]),
        "wires in the upper arm": ("link2", elbow_, [(0, two["at"], J2 + two["outside"]), (0, 60, J2 + 59), (0, 59, J2 + 68), (0, 50, J2 + 78.6), (0, 0, J2 + 78.6), (0, 0, plane2 - t + 1)]),
        "wires to the elbow": ("link2", elbow_, [(0, 0, plane2 + t - 1), (0, 0, plane2 + t + 6), (-12, 0, plane2 + t + 14), (-10, -8, under3 - 4), (0, -18, under3), (0, plate3, under3), (0, plate3, beside3), (0, -46, beside3)]),
        "wires around the elbow motor": ("link2", bus, [(0, -46, beside3), (0, three["at"], beside3), (0, three["at"], J3 - three["inside"])]),
        "elbow motor leads": ("link2", lead, [(0, -85, m3), (0, -46, m3)]),
        "wires in the forearm": ("link3", bus, [(0, three["at"], J3 + three["outside"]), (0, -49.5, J3 + three["outside"] + 0.5), (0, -48.6, J3 + 56), (0, -40, J3 + 62), (0, 0, J3 + 62), (0, 0, plane3 - t + 1)]),
        "wires to the forearm roll": ("link3", bus, [(0, 0, plane3 + t - 1), (0, 0, plane3 + t - 2.2), (19.5, 0, plane3 + t - 2.2), (19.5, 0, J3 + 112), (four["inside"], 0, J3 + four["at"])]),
        "wires to the wrist": ("link4", tool, [(0, four["outside"], J3 + four["at"]), (0, 25.5, J3 + 129), (0, 22, J3 + 136), (0, W["wrist_loop"]["from_mm"][1], J5 + W["wrist_loop"]["from_mm"][2])]),
        "wires in the hand": ("link5", tool, [(0, W["wrist_loop"]["to_mm"][1], J5 + W["wrist_loop"]["to_mm"][2]), (0, 31, J5 + 38), (0, 14.7, J5 + 48), (0, six["inside"], J5 + six["at"])]),
        "wires to the tool": ("link6", W["loops"]["J6"]["radius"], [(0, -six["outside"], J5 + six["at"]), (0, -six["outside"] + 1, FLANGE - 2.2), (0, 0, FLANGE - 2.2), (0, 0, FLANGE)]),
        "wires in the gripper": ("link6", W["loops"]["J6"]["radius"], [(0, 0, FLANGE), (0, 0, FLANGE + 5), (0, 14, FLANGE + 5), (0, 14, FLANGE + 26)]),
        "shoulder loop": ("link2", two["radius"], loop("J2")),
        "elbow loop": ("link3", three["radius"], loop("J3")),
        "forearm roll loop": ("link4", four["radius"], loop("J4")),
        "wrist loop": ("link5", W["wrist_loop"]["radius"], [(x, y, z + J5) for x, y, z in wires.wrist_points(W["wrist_loop"], 0)]),
        "tool roll loop": ("link6", six["radius"], loop("J6")),
    }


# --- Links ------------------------------------------------------------------------------------

def base():
    b = Z["base"]
    r, h = b["radius"], b["height"]
    solid = lambda d: fillet((upright(r - d, 0, h - d)).edges().group_by(Axis.Z)[-1], 18 - d)
    part = solid(0) - solid(WALL) - upright(r - WALL, -1, 20)
    part -= upright(20, h - 20, h + 1)                                                      # wires
    for k in range(36):
        part -= Rot(0, 0, 10 * k + 5) * Pos(r, 0, 30) * slot(26, 5, 20)
    return part


def housing(z, height):
    """Shell around a gearbox, as wide as the gearbox, with a ring around the motor that the next link turns on."""
    side = z["motor_side"]
    part = barrel(z["housing_radius"], height)
    end = side * (z["inner_width"] / 2)
    part += across(z["ring_outside"], end - side * 2, side * z["ring_to"], height)
    part -= barrel(z["housing_inside"], height)
    part -= across(z["ring_inside"], end - side * 5, side * (z["ring_to"] + 1), height)
    scale = z.get("scale_of_shoulder", 1)
    return part - across(JOINT["radius_mm"]["housing_barrel"] * scale + 0.5, -end * 0.9, -end * 1.1, height)     # gearbox output


def turning_base():
    s, b = Z["shoulder"], Z["base"]
    w = [tuple(v) for v in s["waist"]]
    waist = lofted(w, 0) - lofted([(w[0][0] - 0.01, *w[0][1:]), *w[1:]], 0, WALL)
    part = housing(s, J2) + (waist - barrel(s["housing_radius"], J2))
    r, (z0, z1) = b["plate_radius"], b["plate"]
    plate = fillet(upright(r, z0, z1).edges().group_by(Axis.Z)[-1], 3)
    plate -= upright(r - 2.4, z0 - 1, b["height"] + b["turntable_thickness"])               # skirt over the turntable
    part += plate
    return part - upright(16, z0, J2 - 64)                                                     # wires


def drum(z, height):
    """Round cover for the slack loop, on the outside of the fork around the motor."""
    d, side = z["drum"], z["motor_side"]
    a, b, t = side * d["from"], side * d["to"], d["wall"]
    part = across(d["outside"], a, b, height)
    part = fillet(part.edges().sort_by(Axis.Y)[-1 if side > 0 else 0], 2)
    part -= across(d["outside"] - t, a + side * t, b - side * t, height)
    return part - across(d["inside"], a - side, b + side, height)


def fork(z, joint, held):
    """Upper arm or forearm half that holds a joint on both sides, up to the connector plane."""
    plane, side = z["sections"][-1][0], held["motor_side"]
    inner = held["inner_width"] / 2 + held["gap"]
    r, half = z["cap_radius"], z["cap_half_width"]
    part = fillet(across(r, -half, half, joint).edges(), 5) + lofted(z["sections"], joint)
    c = z["clearance"]
    arch = held["housing_radius"]
    part &= box((-200, 200), (-half, half), (0, joint + plane))                                 # a loft can bulge past its outlines
    part -= barrel(arch, joint, grow=c, ends=0.01)
    part -= box((-200, 200), (-inner, inner), (joint - 200, joint))
    part -= across(max(arch[0][1], arch[-1][1]) + c, -inner, inner, joint)
    part -= across(held["ring_outside"] + 0.4, side * (inner - 1), side * (half + 1), joint)
    part = bolt_circle(part, joint, z["output_bolts"], -side * (inner - 1), -side * (half + 1))
    part -= box((-4, 4), (0, side * 30), (joint + plane - 13, joint + plane))                   # the wires can be laid in from above
    return part - seat(joint + plane, -1)


def upper_arm():
    return fork(Z["upper_arm"], J2, Z["shoulder"])


NECK_OPENING = (12, 26, 17)                       # above the connector plane, half width, height


def elbow_housing():
    e = Z["elbow"]
    n = e["neck"]
    part = lofted(n[:2], J2) + (lofted(n[1:], J2) - barrel(e["housing_radius"], J3)) + housing(e, J3)
    z0 = J2 + n[0][0] + NECK_OPENING[0]
    part -= box((-36, 9), (-30, 30), (z0, J3 - 49))                                            # room for the connector's bolts and the wires
    part -= box((-80, -35), (-NECK_OPENING[1], NECK_OPENING[1]), (z0, z0 + NECK_OPENING[2]))   # opening to reach them, at the back
    return part - seat(J2 + n[0][0], 1)


def neck_cover():
    z0 = J2 + Z["elbow"]["neck"][0][0] + NECK_OPENING[0]
    h = NECK_OPENING[1] - 0.3
    part = box((-39, -36.5), (-h, h), (z0 + 0.3, z0 + NECK_OPENING[2] - 0.3))
    for y in range(-18, 19, 6):
        part -= Pos(-38, y, z0 + NECK_OPENING[2] / 2) * slot(11, 2.5, 10)
    return part


def forearm():
    return fork(Z["forearm"], J3, Z["elbow"])


def roll_housing():
    z = Z["forearm"]
    p, top = z["sections"][-1], z["roll_housing_top"]
    sec = [(p[0], *p[1:]), (top, *p[1:])]
    t = Z["connector"]["half_thickness"]
    part = lofted(sec, J3) - lofted([(p[0] + t, *p[1:]), (top + 1, *p[1:])], J3, WALL)
    for y in range(-24, 25, 8):
        part -= Pos(0, y, J3 + p[0] + 21) * slot(18, 4, 100)
    lid = lofted([(top - 2, *p[1:]), (top, *p[1:])], J3)                                        # floor under the slack loop
    lid -= box((-HALF - 0.2, HALF + 0.2), (LONG[0] - 0.2, LONG[1] + 0.2), (J3 + top - 9, J3 + top + 1))
    part += lid
    return part - seat(J3 + p[0], 1)


SHAFT = Z["servo_shaft_from_end"]
HALF = SERVO["width"] / 2
LONG = (SHAFT - SERVO["length"], SHAFT)


def roll():
    r = Z["roll"]
    part = lofted([(z, -x, x, y, c) for z, x, y, c in r["sections"]], J3)
    g = r["servo_clearance"]
    z = J3 + r["from_above_J3"]
    loop_ = W["loops"]["J4"]
    part -= upright(loop_["outside"] + 2, z - 1, z + 7) - upright(loop_["inside"] - 2, z - 2, z + 8)       # round space for the slack loop
    return part - box((-HALF - g, HALF + g), (-SERVO["height"] / 2 - g, SERVO["height"] / 2 + g), (J5 + LONG[0] - g, J5 + 50))


def hand():
    h = Z["hand"]
    part = lofted([(z, -x, x, y, c) for z, x, y, c in h["sections"]], J5)
    for side in (1, -1):
        a, b = side * h["yoke_inner"], side * h["yoke_outer"]
        part += across(h["end_radius"], a, b, J5) + box((-h["end_radius"], h["end_radius"]), (a, b), (J5, J5 + h["sections"][0][0] + 2))
        part -= across(3, side * 15, side * 40, J5)
    s0 = J5 + h["servo_from"]
    return part - box((-HALF - 0.3, HALF + 0.3), (LONG[0] - 0.3, LONG[1] + 0.3), (s0 - 1, s0 + 60))


def tool_half():
    """Arm side of the tool connector, with a round groove below for the slack loop around J6."""
    six, t = W["loops"]["J6"], Z["connector"]["half_thickness"]
    groove = upright(six["outside"] + 1.4, FLANGE - t - 1, FLANGE - t + 4.4) - upright(six["inside"] - 1.4, FLANGE - t - 2, FLANGE - t + 5)
    return core(FLANGE, -1) - groove


def gripper():
    g = Z["gripper"]
    part = lofted([(z, -x, x, y, c) for z, x, y, c in g["sections"]], FLANGE)
    top = g["sections"][-1][0]
    part -= box((-HALF, HALF), LONG, (FLANGE + 11, FLANGE + 11 + SERVO["height"]))
    fingers = {}
    for name, side in (("left finger", 1), ("right finger", -1)):
        y = side * g["opening"] / 2
        f = box((-g["finger_width"] / 2, g["finger_width"] / 2), (y, y + side * g["finger_thickness"]), (FLANGE + top, GRASP + g["past_grasp"]))
        fingers[name] = ("link6", "gripper", fillet(f.edges().filter_by(Axis.Z), 2))
    return part, fingers


def with_wires(parts, paths):
    """Cut a channel for each wire path and add the wires."""
    cut = ("shell", "gearbox", "connector", "gripper")
    for name, (link, radius, points) in paths.items():
        if name.endswith("loop"):                            # these lie in the round spaces above
            continue
        for piece in tube_pieces(points, radius + W["clearance"]):          # one at a time: a joined cutter fails at some bends
            space = piece.bounding_box()
            for key, (l, kind, solid) in parts.items():
                if l == link and kind in cut and near(space, solid.bounding_box()):
                    parts[key] = (l, kind, solid - piece)
    for name, (link, radius, points) in paths.items():
        parts[name] = (link, "wire", sum(tube_pieces(points, radius)[1:], tube_pieces(points, radius)[0]))
    return parts


def build():
    """Name to (link, kind, solid)."""
    b = Z["base"]
    parts = {"base": ("base", "shell", base())}
    m = M17["side"] / 2
    x = -b["motor_behind_axis"]
    h = b["height"]
    parts["J1 motor"] = ("base", "motor", box((x - m, x + m), (-m, m), (2, 2 + M17["length"])))
    q = b["turntable_side"] / 2
    parts["turntable"] = ("base", "bearing", box((-q, q), (-q, q), (h, h + b["turntable_thickness"])) - upright(20, h - 1, h + 20))
    s, e = Z["shoulder"], Z["elbow"]
    parts["turning base"] = ("link1", "shell", turning_base())
    parts |= drive("link1", "J2", J2, -s["motor_side"] * (s["inner_width"] / 2 + s["gap"]), s["motor_side"], 1.0, M23)
    plane2, plane3 = J2 + Z["upper_arm"]["plane_above_J2"], J3 + Z["forearm"]["plane_above_J3"]
    parts["upper arm"] = ("link2", "shell", upper_arm())
    parts["shoulder wire cover"] = ("link2", "shell", drum(s, J2))
    parts["upper arm connector, arm side"] = ("link2", "connector", bored(plane2, -1))
    parts["upper arm connector, module side"] = ("link2", "connector", bored(plane2, 1))
    parts["upper arm plug, arm side"] = ("link2", "plug", plug(plane2, -1))
    parts["upper arm plug, module side"] = ("link2", "plug", plug(plane2, 1))
    parts["elbow housing"] = ("link2", "shell", elbow_housing())
    parts["neck cover"] = ("link2", "shell", neck_cover())
    parts |= drive("link2", "J3", J3, -e["motor_side"] * (e["inner_width"] / 2 + e["gap"]), e["motor_side"], e["scale_of_shoulder"], M17)
    parts["forearm"] = ("link3", "shell", forearm())
    parts["elbow wire cover"] = ("link3", "shell", drum(e, J3))
    parts["forearm connector, arm side"] = ("link3", "connector", bored(plane3, -1))
    parts["forearm connector, module side"] = ("link3", "connector", bored(plane3, 1))
    parts["forearm plug, arm side"] = ("link3", "plug", plug(plane3, -1))
    parts["forearm plug, module side"] = ("link3", "plug", plug(plane3, 1))
    parts["forearm roll housing"] = ("link3", "shell", roll_housing())
    top = plane3 + Z["connector"]["half_thickness"]
    parts["J4 servo"] = ("link3", "servo", box((-HALF, HALF), LONG, (top, top + SERVO["height"])))
    parts["forearm roll"] = ("link4", "shell", roll())
    k = SERVO["height"] / 2
    parts["J5 servo"] = ("link4", "servo", box((-HALF, HALF), (-k, k), (J5 + LONG[0], J5 + LONG[1])))
    parts["hand"] = ("link5", "shell", hand())
    s0 = J5 + Z["hand"]["servo_from"]
    parts["J6 servo"] = ("link5", "servo", box((-HALF, HALF), LONG, (s0, s0 + SERVO["height"])))
    parts["tool connector, arm side"] = ("link6", "connector", tool_half())
    parts["tool connector, module side"] = ("link6", "connector", core(FLANGE, 1))
    body, fingers = gripper()
    parts["gripper"] = ("link6", "gripper", body)
    parts["gripper servo"] = ("link6", "servo", box((-HALF, HALF), LONG, (FLANGE + 11, FLANGE + 11 + SERVO["height"])))
    parts |= fingers
    return with_wires(parts, wire_paths())


def overlaps(parts):
    """Volume in mm3 shared by parts of one link, which must be zero for the insides to fit."""
    names = list(parts)
    out = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            kinds = {parts[a][1], parts[b][1]}
            if parts[a][0] == parts[b][0] and near(parts[a][2].bounding_box(), parts[b][2].bounding_box()) and kinds not in ({"gearbox", "motor"}, {"wire"}, {"wire", "plug"}):
                shared = parts[a][2] & parts[b][2]
                volume = sum(s.volume for s in shared.solids()) if shared else 0
                if volume > 1:
                    out[f"{a} / {b}"] = volume
    return out


def write(parts, folder, step, label):
    """Print each part, and write the meshes, their list and a STEP file."""
    shared = overlaps(parts)
    print("Parts of one link that overlap:", ", ".join(f"{k} {v:.0f} mm3" for k, v in shared.items()) or "none")
    out = folder / "meshes"
    out.mkdir(exist_ok=True)
    listing = []
    for name, (link, kind, solid) in parts.items():
        box_ = solid.bounding_box()
        size = " x ".join(f"{v:.0f}" for v in (box_.size.X, box_.size.Y, box_.size.Z))
        print(f"{link:6}{kind:10}{name:36}{len(solid.solids())} solid, valid {solid.is_valid}, {size} mm, {solid.volume / 1000:.0f} cm3")
        file = name.replace(",", "").replace(" ", "-") + ".stl"
        export_stl(solid, str(out / file), tolerance=0.25, angular_tolerance=0.35)
        listing.append({"name": name, "link": link, "kind": kind, "file": file, "volume_cm3": round(solid.volume / 1000, 1)})
        solid.label = name
    (out / "parts.json").write_text(json.dumps(listing, indent=1) + "\n")
    export_step(Compound(label=label, children=[s for _, _, s in parts.values()]), str(folder / step))


if __name__ == "__main__":
    write(build(), HERE, "simple_arm.step", "simplified arm")
