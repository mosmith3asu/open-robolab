"""3D model of the simplified whole arm: lofted links, enclosed joints, and the bought parts inside them.

    uv run --python 3.12 --with build123d==0.15.0 python hardware/simple-arm/simple_arm_model.py

Writes simple_arm.step and one STL per link and kind into meshes/. Sizes are in
simple_arm.json. All in mm, in the arm's base frame with the arm straight up:
x forward, y left, z up. Explained in docs/simple-arm.md.
"""

import json
import math
from pathlib import Path

from build123d import (Align, Axis, Box, Compound, Cylinder, Plane, Polyline, Pos, RectangleRounded, Rot, export_step,
                       export_stl, extrude, fillet, loft, make_face, revolve)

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
COLOR = {"shell": "#8fbfe6", "gearbox": "#cfe0a4", "motor": "#8d949c", "servo": "#f3b77a", "connector": "#d6486a", "bearing": "#7f8b98", "gripper": "#d9c7ee"}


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


def cap_vents(part, height, r0, r1, count, y0, y1, width=5):
    """Ring of slots through a wall that lies across the joint axis."""
    for k in range(count):
        cut = Pos(0, 0, (r0 + r1) / 2) * Rot(0, 0, 90) * slot(r1 - r0, width, abs(y1 - y0))
        part -= Pos(0, (y0 + y1) / 2, height) * Rot(0, 360 / count * k, 0) * cut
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


# --- Links ------------------------------------------------------------------------------------

def base():
    b = Z["base"]
    x, y, h = b["half_x"], b["half_y"], b["height"]
    outer = lambda d, z1: [(z1 - 16 - d, -x + d, x - d, y - d, 18 - d), (z1 - 5 - d, -x + 4 + d, x - 4 - d, y - 4 - d, 18 - d), (z1 - d, -x + 13 + d, x - 13 - d, y - 13 - d, 18 - d)]
    part = upright_block(x, y, 18, 0, h - 16) + loft_ruled(outer(0, h))
    part -= upright_block(x - WALL, y - WALL, 18 - WALL, -1, h - 16 - WALL) + loft_ruled(outer(WALL, h))
    part -= upright(20, h - 20, h + 1)                                                      # wires
    for k in range(-5, 6):
        part -= Pos(0, 12 * k, 28) * slot(26, 5, 400)
        part -= Pos(12 * k, 0, 28) * Rot(0, 0, 90) * slot(26, 5, 400)
    return part


def upright_block(x, y, r, z0, z1):
    return extrude(Plane.XY.offset(z0) * RectangleRounded(2 * x, 2 * y, r), z1 - z0)


def loft_ruled(sections):
    faces = [Plane.XY.offset(z) * Pos((x0 + x1) / 2, 0) * RectangleRounded(x1 - x0, 2 * half, r) for z, x0, x1, half, r in sections]
    return loft(faces, ruled=True)


def turning_base():
    s = Z["shoulder"]
    prof = s["housing_radius"]
    w = [tuple(v) for v in s["waist"]]
    waist = lofted(w, 0) - lofted([(w[0][0] + 6, *w[0][1:]), *w[1:]], 0, WALL)
    waist += lofted_block(w[0], 6)
    waist -= barrel(prof, J2)
    house = barrel(prof, J2)
    inside = barrel([(y, r - WALL + 0.5) for y, r in prof], J2, ends=-WALL)
    part = house + waist - inside
    part -= across(JOINT["radius_mm"]["housing_barrel"] + 0.5, -91, -80, J2)               # output of the gearbox
    part -= upright(20, w[0][0] - 1, J2 - 60)                                      # wires
    for y in range(24, 73, 8):                                                              # beside the motor, front and back
        part -= Pos(0, y, J2) * slot(56, 4, 300)
    part = cap_vents(part, J2, 20, 38, 10, 84, 94)
    return part + across(s["stub"] / 2, 86, 100, J2)                                         # axle stub


def fork(z, joint, arch, inner):
    """Upper arm or forearm half that holds a joint on both sides, up to the connector plane."""
    plane = z["sections"][-1][0]
    r, half = z["cap_radius"], z["cap_half_width"]
    caps = across(r, -half, half, joint)
    caps = fillet(caps.edges(), 6)
    part = caps + lofted(z["sections"], joint)
    c = z["clearance"]
    part -= barrel([(y, q) for y, q in arch], joint, grow=c, ends=0.01)
    part -= box((-200, 200), (-inner, inner), (joint - 200, joint))
    part -= across(max(q for y, q in arch if abs(y) == max(abs(v) for v, _ in arch)) + c, -inner, inner, joint)
    return part - seat(joint + plane, -1)


def upper_arm():
    z = Z["upper_arm"]
    inner = Z["shoulder"]["inner_width"] / 2 + Z["shoulder"]["gap"]
    part = fork(z, J2, Z["shoulder"]["housing_radius"], inner)
    part = cap_vents(part, J2, 32, 50, 12, inner - 2, inner + 20)
    part = cap_vents(part, J2, 32, 50, 12, -inner + 2, -inner - 20)
    return part - across(Z["shoulder"]["stub"] / 2 + 0.25, inner - 5, inner + 9, J2)


def elbow_housing():
    e, prof = Z["elbow"], Z["elbow"]["housing_radius"]
    n = e["neck"]
    rim = lofted(n[:2], J2)
    neck = lofted(n[1:], J2)
    part = rim + neck + barrel(prof, J3)
    part -= barrel([(y, r - WALL + 1) for y, r in prof], J3, ends=-WALL)
    t = Z["connector"]["half_thickness"]
    z0 = n[0][0] + t + 3
    part -= box((-39, 8), (-53, 53), (J2 + z0, J3 - 50))                                      # room behind the connector's bolts
    part -= box((-80, -38), (-34, 34), (J2 + z0, J2 + z0 + 17))                           # opening to reach them, at the back
    part -= across(JOINT["radius_mm"]["housing_barrel"] * e["scale_of_shoulder"] + 0.5, 66, 80, J3)
    for y in range(-56, -9, 8):
        part -= Pos(0, y, J3 + 4) * slot(44, 4, 300)
    part = cap_vents(part, J3, 17, 30, 8, -68, -80)
    return part + across(e["stub"] / 2, -70, -82, J3) - seat(J2 + n[0][0], 1)


def forearm():
    z, e = Z["forearm"], Z["elbow"]
    inner = e["inner_width"] / 2 + e["gap"]
    part = fork(z, J3, e["housing_radius"], inner)
    part = cap_vents(part, J3, 25, 39, 10, inner - 2, inner + 20, 4.4)
    part = cap_vents(part, J3, 25, 39, 10, -inner + 2, -inner - 20, 4.4)
    return part - across(e["stub"] / 2 + 0.25, -inner + 5, -inner - 8, J3)


def roll_housing():
    z = Z["forearm"]
    p, top = z["sections"][-1], z["roll_housing_top"]
    sec = [(p[0], *p[1:]), (top, *p[1:])]
    t = Z["connector"]["half_thickness"]
    part = lofted(sec, J3) - lofted([(p[0] + t, *p[1:]), (top + 1, *p[1:])], J3, WALL)
    for y in range(-24, 25, 8):
        part -= Pos(0, y, J3 + p[0] + 23) * slot(22, 4, 100)
    return part - seat(J3 + p[0], 1)


SHAFT = Z["servo_shaft_from_end"]
HALF = SERVO["width"] / 2
LONG = (SHAFT - SERVO["length"], SHAFT)


def roll():
    r = Z["roll"]
    part = lofted([(z, -x, x, y, c) for z, x, y, c in r["sections"]], J3)
    g = r["servo_clearance"]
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
    parts["turning base"] = ("link1", "shell", turning_base())
    face = -(Z["shoulder"]["inner_width"] / 2 + Z["shoulder"]["gap"])
    parts |= drive("link1", "J2", J2, face, 1, 1.0, M23)
    plane2, plane3 = J2 + Z["upper_arm"]["plane_above_J2"], J3 + Z["forearm"]["plane_above_J3"]
    parts["upper arm"] = ("link2", "shell", upper_arm())
    parts["upper arm connector, arm side"] = ("link2", "connector", core(plane2, -1))
    parts["upper arm connector, module side"] = ("link2", "connector", core(plane2, 1))
    parts["elbow housing"] = ("link2", "shell", elbow_housing())
    face = Z["elbow"]["inner_width"] / 2 + Z["elbow"]["gap"]
    parts |= drive("link2", "J3", J3, face, -1, Z["elbow"]["scale_of_shoulder"], M17)
    parts["forearm"] = ("link3", "shell", forearm())
    parts["forearm connector, arm side"] = ("link3", "connector", core(plane3, -1))
    parts["forearm connector, module side"] = ("link3", "connector", core(plane3, 1))
    parts["forearm roll housing"] = ("link3", "shell", roll_housing())
    top = plane3 + Z["connector"]["half_thickness"]
    parts["J4 servo"] = ("link3", "servo", box((-HALF, HALF), LONG, (top, top + SERVO["height"])))
    parts["forearm roll"] = ("link4", "shell", roll())
    k = SERVO["height"] / 2
    parts["J5 servo"] = ("link4", "servo", box((-HALF, HALF), (-k, k), (J5 + LONG[0], J5 + LONG[1])))
    parts["hand"] = ("link5", "shell", hand())
    s0 = J5 + Z["hand"]["servo_from"]
    parts["J6 servo"] = ("link5", "servo", box((-HALF, HALF), LONG, (s0, s0 + SERVO["height"])))
    parts["tool connector, arm side"] = ("link6", "connector", core(FLANGE, -1))
    parts["tool connector, module side"] = ("link6", "connector", core(FLANGE, 1))
    body, fingers = gripper()
    parts["gripper"] = ("link6", "gripper", body)
    parts["gripper servo"] = ("link6", "servo", box((-HALF, HALF), LONG, (FLANGE + 11, FLANGE + 11 + SERVO["height"])))
    return parts | fingers


def overlaps(parts):
    """Volume in mm3 shared by parts of one link, which must be zero for the insides to fit."""
    names = list(parts)
    out = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if parts[a][0] == parts[b][0] and {parts[a][1], parts[b][1]} != {"gearbox", "motor"}:
                shared = parts[a][2] & parts[b][2]
                volume = sum(s.volume for s in shared.solids()) if shared else 0
                if volume > 1:
                    out[f"{a} / {b}"] = volume
    return out


if __name__ == "__main__":
    parts = build()
    shared = overlaps(parts)
    print("Parts of one link that overlap:", ", ".join(f"{k} {v:.0f} mm3" for k, v in shared.items()) or "none")
    out = HERE / "meshes"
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
    export_step(Compound(label="simplified arm", children=[s for _, _, s in parts.values()]), str(HERE / "simple_arm.step"))
