"""The simplified arm as a list of boxes and cylinders, one source for the drawing, the 3D model and the simulation.

Frame: the arm's base frame in mm, x forward, y left, z up, arm straight up.
"""

import json
from pathlib import Path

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
AXIS_HEIGHT = {"base": 0.0, "link1": 0.0, "link2": J2, "link3": J3, "link4": J3, "link5": J5, "link6": J5}
M17, M23, SERVO = (Z["from_maker"][k] for k in ("nema17", "nema23", "servo"))


def box(name, link, kind, x, y, z):
    return {"name": name, "link": link, "kind": kind, "shape": "box", "x": sorted(x), "y": sorted(y), "z": sorted(z)}


def cyl(name, link, kind, axis, center, radius, span):
    """Cylinder along x, y or z. `center` holds the two other coordinates, in x, y, z order."""
    return {"name": name, "link": link, "kind": kind, "shape": "cylinder", "axis": axis, "center": center, "radius": radius, "span": sorted(span)}


def drive(name, link, height, face, side, scale, motor, extra):
    """Gearbox shell, motor and far-side cover along y. `face` is the output face, `side` points from it toward the motor."""
    S, R = JOINT["along_axis_mm"], JOINT["radius_mm"]
    length = S["lever"][0]                       # motor face to output face
    at = lambda s: face + side * (length - s) * scale
    motor_face = at(0)
    end = motor_face + side * motor["length"]
    cover, half = end + side * extra["far_side_cover"], extra["cover_side"] / 2
    ring0, ring1 = S["ring"]
    parts = [cyl(f"{name} output housing", link, "gearbox", "y", (0, height), R["housing_barrel"] * scale, (at(S["front housing web"][1]), at(length))),
             cyl(f"{name} gearbox", link, "gearbox", "y", (0, height), R["ring_outside"] * scale, (at(ring0), at(S["front housing web"][1])))]
    reach = R["ring_bolts"] * scale * 0.70711
    for x in (reach, -reach):
        for z in (reach, -reach):
            parts.append(cyl(f"{name} bolt post", link, "gearbox", "y", (x, height + z), R["ring_lobe"] * scale, (at(ring0), at(S["front housing flange"][1]))))
    parts += [cyl(f"{name} motor plate", link, "gearbox", "y", (0, height), (R["ring_bolts"] + R["ring_lobe"]) * scale, (motor_face, at(ring0))),
              box(f"{name} motor", link, "motor", (-motor["side"] / 2, motor["side"] / 2), (motor_face, end), (height - motor["side"] / 2, height + motor["side"] / 2)),
              box(f"{name} far-side cover", link, "gearbox", (-half, half), (end, cover), (height - half, height + half)),
              cyl(f"{name} axle stub", link, "motor", "y", (0, height), extra["stub"] / 2, (cover, cover + side * 12))]
    return parts, cover


def fork(name, link, height, plate_y, thick, half, bar, bar_half):
    """Two rounded plates and a crossbar. `plate_y` is the inner face of each plate."""
    parts = []
    for y in plate_y:
        out = y + (thick if y > 0 else -thick)
        parts.append(cyl(f"{name} fork end", link, "link", "y", (0, height), half, (y, out)))
        parts.append(box(f"{name} fork plate", link, "link", (-half, half), (y, out), (height, height + bar[1])))
    outer = max(plate_y) + thick
    parts.append(box(f"{name} crossbar", link, "link", (-bar_half, bar_half), (min(plate_y), max(plate_y)), (height + bar[0], height + bar[1])))
    return parts, outer


def connector(name, below, above, z):
    r, t = Z["connector"]["diameter"] / 2, Z["connector"]["half_thickness"]
    return [cyl(f"{name} connector, arm side", below, "connector", "z", (0, 0), r, (z, z + t)),
            cyl(f"{name} connector, module side", above, "connector", "z", (0, 0), r, (z + t, z + 2 * t))]


def build():
    parts = []
    b, u, f, w, g = Z["base"], Z["upper_arm"], Z["forearm"], Z["wrist"], Z["gripper"]
    # Base. The turning part starts above the turntable.
    top = b["height"]
    parts.append(box("base box", "base", "base", b["x"], (-b["half_width"], b["half_width"]), (0, top)))
    parts.append(box("turntable bearing", "base", "bearing", (-b["turntable_side"] / 2, b["turntable_side"] / 2), (-b["turntable_side"] / 2, b["turntable_side"] / 2), (top, top + b["turntable_thickness"])))
    plate = top + b["turntable_thickness"]
    parts.append(cyl("turning plate", "link1", "base", "z", (0, 0), b["turning_plate_radius"], (plate, plate + b["turning_plate_thickness"])))

    # Shoulder, output on the right (-y), so its motor is on the left.
    s = Z["shoulder"]
    inside = JOINT["along_axis_mm"]["lever"][0] + M23["length"] + s["far_side_cover"] + s["gap"]
    face = -inside / 2
    shoulder, cover = drive("shoulder", "link1", J2, face, 1, 1.0, M23, s)
    parts += shoulder
    ring = JOINT["along_axis_mm"]["lever"][0] - JOINT["along_axis_mm"]["ring"][1]
    low = J2 - JOINT["radius_mm"]["ring_outside"] * 0.8
    parts.append(box("shoulder saddle", "link1", "base", (-b["saddle_half_depth"], b["saddle_half_depth"]), (face + ring, face + JOINT["along_axis_mm"]["lever"][0]), (plate + b["turning_plate_thickness"], low)))

    # Upper arm: fork, connector, neck, elbow gearbox.
    items, _ = fork("upper arm", "link2", J2, (face, -face), u["plate"], u["plate_half_depth"], u["crossbar"], u["crossbar_half_depth"])
    parts += items
    z = J2 + u["crossbar"][1]
    parts += connector("upper arm", "link2", "link2", z)
    z += 2 * Z["connector"]["half_thickness"]
    parts.append(box("upper arm neck", "link2", "link", (-u["neck_half_depth"] - u["neck_back"], u["neck_half_depth"] - u["neck_back"]), u["neck_y"], (z, J3 - 30)))

    e = Z["elbow"]
    inside = JOINT["along_axis_mm"]["lever"][0] * e["scale_of_shoulder"] + M17["length"] + e["far_side_cover"] + e["gap"]
    face = inside / 2
    elbow, _ = drive("elbow", "link2", J3, face, -1, e["scale_of_shoulder"], M17, e)
    parts += elbow

    # Forearm: fork, connector, roll servo (J4), then the part that rolls.
    items, _ = fork("forearm", "link3", J3, (face, -face), f["plate"], f["plate_half_depth"], f["crossbar"], f["crossbar_half_depth"])
    parts += items
    z = J3 + f["crossbar"][1]
    parts += connector("forearm", "link3", "link3", z)
    z += 2 * Z["connector"]["half_thickness"]
    a, half = Z["servo_shaft_from_end"], SERVO["width"] / 2
    long = (a - SERVO["length"], a)              # from the shaft along the servo's length
    parts.append(box("J4 servo", "link3", "servo", (-half, half), long, (z, z + SERVO["height"])))
    lo, hi = (J3 + v for v in f["roll_flange"])
    parts.append(cyl("roll flange", "link4", "link", "z", (0, 0), f["roll_flange_radius"], (lo, hi)))
    c, h = f["cup_wall"], SERVO["height"] / 2
    parts.append(box("wrist servo holder", "link4", "link", (-half - c, half + c), (-h, h), (hi, J5 - f["cup_top_below_wrist"])))
    parts.append(box("J5 servo", "link4", "servo", (-half, half), (-h, h), (J5 + long[0], J5 + long[1])))

    # Hand: yoke around the J5 servo, J6 servo, tool connector.
    y0 = h + w["horn"]
    s0 = J5 + w["tool_servo_from"]
    s1 = s0 + SERVO["height"]
    for side in (1, -1):
        parts.append(cyl("yoke end", "link5", "link", "y", (0, J5), w["yoke_half_depth"], (side * y0, side * (y0 + w["yoke_plate"]))))
        parts.append(box("yoke plate", "link5", "link", (-w["yoke_half_depth"], w["yoke_half_depth"]), (side * y0, side * (y0 + w["yoke_plate"])), (J5, s0 + 12)))
    t = w["tool_servo_wall"]
    parts.append(box("J6 servo holder", "link5", "link", (-half - t, half + t), (long[0] - t, y0 + w["yoke_plate"]), (s0 + 4, s0 + 12)))
    parts.append(box("J6 servo", "link5", "servo", (-half, half), long, (s0, s1)))
    t = Z["connector"]["half_thickness"]
    r = Z["connector"]["diameter"] / 2
    parts.append(cyl("tool connector, arm side", "link6", "connector", "z", (0, 0), r, (FLANGE - t, FLANGE)))
    parts.append(cyl("tool connector, module side", "link6", "connector", "z", (0, 0), r, (FLANGE, FLANGE + t)))
    lo, hi = FLANGE + t, FLANGE + t + g["body_height"]
    parts.append(box("gripper body", "link6", "gripper", (-g["half_depth"], g["half_depth"]), (-g["half_width"], g["half_width"]), (lo, hi)))
    for side in (1, -1):
        inner = side * g["opening"] / 2
        parts.append(box("finger", "link6", "gripper", (-g["finger_width"] / 2, g["finger_width"] / 2), (inner, inner + side * g["finger_thickness"]), (hi, GRASP + g["past_grasp"])))
    return parts


def bounds(part):
    if part["shape"] == "box":
        return {a: part[a] for a in "xyz"}
    out = {part["axis"]: part["span"]}
    for a, c in zip([a for a in "xyz" if a != part["axis"]], part["center"]):
        out[a] = [c - part["radius"], c + part["radius"]]
    return out


if __name__ == "__main__":
    for p in build():
        q = bounds(p)
        print(f"{p['link']:6}{p['name']:34}" + "  ".join(f"{a} {q[a][0]:7.1f} {q[a][1]:7.1f}" for a in "xyz"))
