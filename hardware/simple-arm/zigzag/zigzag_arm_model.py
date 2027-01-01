"""3D model of the simplified zigzag arm: a flat upper arm beside the joints, both big motors on the left, wires inside.

    uv run --python 3.12 --with build123d==0.15.0 python hardware/simple-arm/zigzag/zigzag_arm_model.py

Writes zigzag_arm.step and one STL per part into meshes/. Sizes are in zigzag_arm.json.
Same frame as ../simple_arm_model.py: mm, arm straight up, x forward, y left, z up.
Explained in docs/zigzag-arm.md.
"""

import json
import math
import sys
from pathlib import Path

from build123d import Axis, Box, Polygon, Plane, Pos, Rot, SlotCenterToCenter, chamfer, extrude, fillet, make_face, Polyline, revolve, Align

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import simple_arm_model as m  # noqa: E402
import wires  # noqa: E402
from simple_arm_model import FLANGE, HALF, J2, J3, J5, LAYOUT, LONG, M17, M23, SERVO, across, barrel, bored, box, core, lofted, near, plug, seat, slot, upright  # noqa: E402

Z = json.loads((HERE / "zigzag_arm.json").read_text())
W = Z["wires"]
WALL = Z["wall"]
T = Z["connector"]["half_thickness"]
FACE = Z["upper_arm"]["y"][1]                     # inner face of the upper arm, where both gearbox outputs end
PLANE3 = J3 + Z["forearm"]["plane_above_J3"]
LIMITS = {j["name"]: Z["limits_deg"].get(j["name"], (math.degrees(j["min_rad"]), math.degrees(j["max_rad"]))) for j in LAYOUT["joints"]}


def turned(profile, height=0):
    """Solid turned around z. `profile` lists (height, radius)."""
    return revolve(make_face(Polyline((0, 0, height + profile[0][0]), *[(r, 0, height + z) for z, r in profile], (0, 0, height + profile[-1][0]), close=True)), Axis.Z)


def eight(half, cut, y0, y1, height):
    """Block along y with a square outline and cut corners."""
    a, b = half, half - cut
    face = Plane.XZ * Polygon((a, b), (b, a), (-b, a), (-a, b), (-a, -b), (-b, -a), (b, -a), (a, -b), align=None)
    return Pos(0, 0, height) * extrude(face, -y1) - box((-99, 99), (-1, y0), (height - 99, height + 99))


def beside(part, height):
    """Turn a part made around z to lie on -y at a joint's height."""
    return Pos(0, 0, height) * Rot(90, 0, 0) * part


def base():
    b = Z["base"]
    profile = [(z, r) for r, z in b["profile"]]
    inner = profile[0][1] - WALL - 0.3
    part = turned(profile) - turned([(-1, inner), (profile[-2][0] - WALL, inner), (b["height"] - WALL, profile[-1][1] - WALL)])
    for k in range(4):
        foot = upright(b["foot_radius"], 0, b["foot_height"], (b["foot_circle"], 0)) + box((b["radius"] - 6, b["foot_circle"]), (-b["foot_radius"], b["foot_radius"]), (0, b["foot_height"]))
        foot -= upright(b["foot_hole"] / 2, -1, 20, (b["foot_circle"], 0)) + upright(b["radius"] - WALL, -1, 20)
        part += Rot(0, 0, 45 + 90 * k) * foot
    part -= upright(20, b["height"] - 20, b["height"] + 1)
    for k in range(-5, 6):                                                                   # vents at the back, for the drivers
        part -= Rot(0, 0, 180 + 9 * k) * Pos(b["radius"], 0, 22) * slot(20, 4.5, 24)
    return part


def motor_cover(z, motor, height, start):
    c = z["cover"]
    part = eight(c["half"], c["chamfer"], start, c["end"], height)
    part = fillet(part.edges().group_by(Axis.Y)[-1], 2.2)
    inner = motor["side"] / 2 + 0.3
    part -= box((-inner, inner), (start - 1, c["end"] - 2.3), (height - inner, height + inner))
    for k in range(-2, 3):                                                                   # vents, so that the motor can cool
        part -= Pos(0, c["end"], height + 9 * k) * Rot(0, 0, 90) * Rot(90, 0, 0) * slot(1.25 * motor["side"] / 2, 4, 20)
        for side in (1, -1):
            y = (start + c["end"]) / 2 + 7 * k
            part -= Pos(side * c["half"], y, height) * slot(motor["side"] * 0.65, 3.5, 20)
    return part


def turning_base():
    s, b = Z["shoulder"], Z["base"]
    w = [tuple(v) for v in s["waist"]]
    waist = lofted(w, 0) - lofted([(w[0][0] - 0.01, *w[0][1:]), *w[1:]], 0, WALL)
    part = barrel(s["housing_radius"], J2) + (waist - barrel(s["housing_radius"], J2))
    part -= barrel(s["housing_inside"], J2)
    hole = M23["side"] / 2 + 0.3
    part -= box((-hole, hole), (40, 60), (J2 - hole, J2 + hole))
    for k in range(-5, 6):                                                                   # vents beside the motor, front and back
        for turn in (0, 180):
            part -= Pos(0, 39, J2) * Rot(0, turn + 9 * k, 0) * Pos(69, 0, 0) * Box(20, 15, 4)
    r, (z0, z1) = b["plate_radius"], b["plate"]
    plate = fillet(upright(r, z0, z1).edges().group_by(Axis.Z)[-1], 3)
    plate -= upright(r - 2.4, z0 - 1, b["height"] + b["turntable_thickness"])
    part += plate
    return part - upright(16, z0, J2 - 64)


def upper_arm():
    u = Z["upper_arm"]
    (y0, y1), r = u["y"], u["radius"]
    outline = Plane.XZ.offset(-y1) * Pos(0, (J2 + J3) / 2) * SlotCenterToCenter(J3 - J2, 2 * r, rotation=90)
    part = fillet(extrude(outline, y1 - y0).edges(), u["edge"])
    out = u["disc_to"]
    for z, disc in ((J2, u["shoulder_disc"]), (J3, u["elbow_disc"])):
        part += across(disc, y1 - 1.5, out, z)                                                 # closes the round space for the slack loop
        part -= across(Z["connector"]["diameter"] / 2, y1 - 2 * T, out + 1, z)                 # seat for both connector halves
        part -= across(30.7, y0 - 1, y1 - 2 * T + 1, z) + across(u["cap_radius"] + 0.3, y0 - 1, u["cap"][1], z)    # room to reach the bolts
    part -= across(41.3, y1, out + 1, J2) + across(33.2, y1, out + 1, J3)                      # the gearbox outputs pass the discs
    o = u["opening"]
    z0, z1 = J2 + o["from_above_J2"], J3 - o["to_below_J3"]
    x = o["half_width"]
    part -= box((-x, x), (y0 - 1, -62), (z0, z1)) + box((-x - 2, x + 2), (y0 - 1, y0 + 2), (z0 - 2, z1 + 2))
    return part


def opening_cover():
    u = Z["upper_arm"]
    o, y0 = u["opening"], u["y"][0]
    x = o["half_width"] + 1.7
    return box((-x, x), (y0, y0 + 2), (J2 + o["from_above_J2"] - 1.7, J3 - o["to_below_J3"] + 1.7))


def cap(height):
    u = Z["upper_arm"]
    a, b = u["cap"]
    return fillet(across(u["cap_radius"], a, b, height).edges().sort_by(Axis.Y)[0], 1)


def forearm():
    e, f = Z["elbow"], Z["forearm"]
    part = barrel(e["housing_radius"], J3) + upright(f["radius"], J3, PLANE3)
    part -= barrel(e["housing_inside"], J3)
    hole = M17["side"] / 2 + 0.3
    part -= box((-hole, hole), (30, 60), (J3 - hole, J3 + hole))
    part -= box((-16, 16), (-16, 16), (J3 + 54, PLANE3 - T + 0.01))                            # room for the plug's wires
    return part - seat(PLANE3, -1)


def roll_housing():
    f = Z["forearm"]
    r, top = f["radius"], f["roll_housing_top"]
    part = upright(r, PLANE3, J3 + top) - upright(r - WALL, PLANE3 + T, J3 + top - 2)
    part -= box((-HALF - 0.2, HALF + 0.2), (LONG[0] - 0.2, LONG[1] + 0.2), (PLANE3 + T, J3 + top + 1))
    return part - seat(PLANE3, 1)


def leg(y, start, free=""):
    """One side of the wrist fork: straight, with a round end on J5."""
    k = Z["fork"]
    w = k[free + "leg_half_width"]
    return across(k[free + "end_radius"], *y, J5) + box((-w, w), y, (J3 + start, J5))


def servo_room(gap):
    k = SERVO["height"]
    y0 = Z["fork"]["servo_side"][0] + 0.5
    return box((-HALF - gap, HALF + gap), (y0 - gap, y0 + k + gap), (J5 + LONG[0] - gap, J5 + LONG[1] + gap))


def roll():
    k, loop_ = Z["fork"], W["loops"]["J4"]
    part = turned(Z["roll"]["profile"], J3)
    part += leg(k["servo_side"], k["from_above_J3"]) + leg(k["free_side"], k["from_above_J3"], "free_")
    z = J3 + Z["roll"]["profile"][0][0]
    part -= upright(loop_["outside"] + 3, z - 1, z + 7) - upright(loop_["inside"] - 3, z - 2, z + 8)
    part -= across(k["pivot_radius"] + 0.3, k["pivot_to"] - 0.3, 0, J5)
    return part - servo_room(0.3)


def servo_cover():
    k = Z["fork"]
    part = leg(k["cover"], k["cover_from_above_J3"])
    part = fillet(part.edges().group_by(Axis.Y)[-1], 2)
    return part - servo_room(0.3)


def hand():
    h, k = Z["hand"], Z["fork"]
    r, half = h["neck_radius"], h["neck_half"]
    part = lofted([(z, -x, x, y, c) for z, x, y, c in h["sections"]], J5)
    part += across(r, -half, half, J5) + box((-h["sections"][0][1], h["sections"][0][1]), (-half, half), (J5, J5 + h["sections"][0][0] + 1))
    part += across(k["pivot_radius"], k["pivot_to"], 0, J5)                                     # hollow pivot for the wires
    s0 = J5 + h["servo_from"]
    return part - box((-HALF - 0.3, HALF + 0.3), (LONG[0] - 0.3, LONG[1] + 0.3), (s0 - 0.3, s0 + 60))


def rings():
    """Name to (link, ring, parts with a groove for it)."""
    r, s, e, u, k = (Z[n] for n in ("rings", "shoulder", "elbow", "upper_arm", "fork"))
    out = {}

    def round_y(z, radius, y0, y1, depth):
        return across(radius, y0, y1, z) - across(radius - depth, y0 - 1, y1 + 1, z)

    def round_z(radius, z0, z1, depth):
        return upright(radius, z0, z1) - upright(radius - depth, z0 - 1, z1 + 1)

    def on_face(z, face, side, size):
        inner, outer, depth = size
        return across(outer, face - side * depth, face, z) - across(inner, face - 9, face + 9, z)

    widest = lambda z: max(v[1] for v in z["housing_radius"])
    b = r["base"]
    out["base ring"] = ("base", round_z(Z["base"]["profile"][2][0], b["from"], b["to"], b["depth"]), ["base"])
    out["shoulder ring"] = ("link1", round_y(J2, widest(s), r["shoulder"]["from"], r["shoulder"]["to"], r["shoulder"]["depth"]), ["turning base"])
    out["elbow ring"] = ("link3", round_y(J3, widest(e), r["elbow"]["from"], r["elbow"]["to"], r["elbow"]["depth"])
                         - upright(Z["forearm"]["radius"] + 1.5, J3, J3 + 70), ["forearm"])  # open where the forearm leaves the housing
    w = r["forearm"]
    out["forearm ring"] = ("link3", round_z(Z["forearm"]["radius"], PLANE3 - w["half_width"], PLANE3 + w["half_width"], w["depth"]), ["forearm", "forearm roll housing"])
    w = r["tool"]
    out["tool ring"] = ("link6", round_z(Z["connector"]["diameter"] / 2, FLANGE - w["half_width"], FLANGE + w["half_width"], w["depth"]), ["tool connector, arm side", "tool connector, module side"])
    for name, z in (("shoulder", J2), ("elbow", J3)):
        out[f"{name} cap ring"] = ("link2", on_face(z, u["y"][0], -1, r["upper_arm_caps"]), ["upper arm"])
    out["wrist ring, servo side"] = ("link4", on_face(J5, k["cover"][1], 1, r["wrist_servo_side"]), ["wrist servo cover"])
    out["wrist ring, free side"] = ("link4", on_face(J5, k["free_side"][0], -1, r["wrist_free_side"]), ["wrist fork"])
    return out


def loop(name):
    spec = W["loops"][name]
    size, _, _ = wires.loop_size(spec, LIMITS[name], wires.SENSE[name])
    flat = wires.loop_points(spec, size, spec["to_deg"])
    if name in ("J2", "J3"):
        return [(a, spec["at"], b + (J2 if name == "J2" else J3)) for a, b in flat]
    return [(a, b, spec["at"] + (J3 if name == "J4" else J5)) for a, b in flat]


def wire_paths():
    """Name to (link, radius, points)."""
    full, up, past, bus, tool, lead = (W[k] for k in ("through_base", "to_elbow", "past_elbow", "servo_bus", "tool", "motor_leads"))
    two, three, four, six = (W["loops"][k] for k in ("J2", "J3", "J4", "J6"))
    under, over = J2 - 60.6, J3 + 47.6                                # between each gearbox ring and its housing
    lead2, lead3 = J2 - M23["side"] / 2 - lead - 0.65, J3 + M17["side"] / 2 + lead + 0.65
    a = Z["upper_arm"]["opening"]
    first, last = J2 + a["from_above_J2"], J3 - a["to_below_J3"]
    mid = -69.0                                                       # inside the upper arm
    pivot = Z["fork"]["pivot_to"] - 2.7
    return {
        "wires in the base": ("base", full, [(35, 45, 10), (12, 15, 22), (0, 0, 40), (0, 0, 72)]),
        "wires to the shoulder": ("link1", full, [(0, 0, 72), (0, 0, 100), (0, 0, under)]),
        "wires to the shoulder loop": ("link1", up, [(0, 0, under), (0, -42, under), (0, two["at"], J2 - two["inside"])]),
        "shoulder motor leads": ("link1", lead, [(0, 0, under), (0, 46, under), (0, 46, lead2), (0, 104, lead2)]),
        "wires in the upper arm": ("link2", up, [(0, two["at"], J2 + two["outside"]), (0, -58, J2 + two["outside"]), (0, mid, first - 5), (0, mid, first + 10)]),
        "wires along the upper arm": ("link2", up, [(0, mid, first + 24), (0, mid, last - 24)]),
        "wires to the elbow": ("link2", up, [(0, mid, last - 10), (0, mid, last + 2), (0, -58, J3 - three["inside"]), (0, three["at"], J3 - three["inside"])]),
        "wires over the elbow gearbox": ("link3", past, [(0, three["at"], J3 + three["outside"]), (0, -41, over), (0, -22, over)]),
        "elbow motor leads": ("link3", lead, [(0, -22, over), (0, 33, over), (0, 33, lead3), (0, 76, lead3)]),
        "wires in the forearm": ("link3", bus, [(0, -22, over), (0, -18, J3 + 50), (0, 0, J3 + 60), (0, 0, PLANE3 - T + 1)]),
        "wires to the forearm roll": ("link3", bus, [(0, 0, PLANE3 + T - 1), (0, 0, PLANE3 + T - 2.2), (-19.5, 0, PLANE3 + T - 2.2), (-19.5, 0, J3 + 112), (-four["inside"], 0, J3 + four["at"])]),
        "wires to the wrist": ("link4", tool, [(0, -four["outside"], J3 + four["at"]), (0, -four["outside"], J3 + 127), (0, pivot, J3 + 133), (0, pivot, J5), (0, pivot + 2.5, J5)]),
        "wires in the hand": ("link5", tool, [(0, pivot + 2.5, J5), (0, 14.7, J5), (0, 14.7, J5 + 48), (0, six["inside"], J5 + six["at"])]),
        "wires to the tool": ("link6", six["radius"], [(0, -six["outside"], J5 + six["at"]), (0, -six["outside"] + 1, FLANGE - 2.2), (0, 0, FLANGE - 2.2), (0, 0, FLANGE)]),
        "wires in the gripper": ("link6", six["radius"], [(0, 0, FLANGE), (0, 0, FLANGE + 5), (0, 14, FLANGE + 5), (0, 14, FLANGE + 26)]),
        "shoulder loop": ("link2", two["radius"], loop("J2")),
        "elbow loop": ("link3", three["radius"], loop("J3")),
        "forearm roll loop": ("link4", four["radius"], loop("J4")),
        "tool roll loop": ("link6", six["radius"], loop("J6")),
    }


def build():
    """Name to (link, kind, solid)."""
    b, s, e, u = (Z[k] for k in ("base", "shoulder", "elbow", "upper_arm"))
    parts = {"base": ("base", "shell", base())}
    side, x, h = M17["side"] / 2, -b["motor_behind_axis"], b["height"]
    parts["J1 motor"] = ("base", "motor", box((x - side, x + side), (-side, side), (2, 2 + M17["length"])))
    q = b["turntable_side"] / 2
    parts["turntable"] = ("base", "bearing", box((-q, q), (-q, q), (h, h + b["turntable_thickness"])) - upright(20, h - 1, h + 20))
    parts["turning base"] = ("link1", "shell", turning_base())
    parts |= m.drive("link1", "J2", J2, s["output_face"], 1, 1.0, M23)
    parts["shoulder motor cover"] = ("link1", "shell", motor_cover(s, M23, J2, s["housing_radius"][-1][0]))
    parts["upper arm"] = ("link2", "shell", upper_arm())
    parts["upper arm cover"] = ("link2", "shell", opening_cover())
    for name, z in (("shoulder", J2), ("elbow", J3)):
        parts[f"{name} cap"] = ("link2", "shell", cap(z))
        parts[f"{name} connector, gearbox side"] = ("link2", "connector", beside(core(T - FACE, -1), z))
        parts[f"{name} connector, upper arm side"] = ("link2", "connector", beside(core(T - FACE, 1), z))
    first, last = J2 + u["opening"]["from_above_J2"], J3 - u["opening"]["to_below_J3"]
    px, py = (v / 2 for v in Z["connector"]["plug"])
    for name, z in (("shoulder plug", first + 10), ("elbow plug", last - 24)):
        parts[name] = ("link2", "plug", box((-px, px), (-69 - py, -69 + py), (z, z + 14)))
    parts["forearm"] = ("link3", "shell", forearm())
    parts |= m.drive("link3", "J3", J3, e["output_face"], 1, e["scale_of_shoulder"], M17)
    parts["elbow motor cover"] = ("link3", "shell", motor_cover(e, M17, J3, e["housing_radius"][-1][0]))
    parts["forearm connector, arm side"] = ("link3", "connector", bored(PLANE3, -1))
    parts["forearm connector, module side"] = ("link3", "connector", bored(PLANE3, 1))
    parts["forearm plug, arm side"] = ("link3", "plug", plug(PLANE3, -1))
    parts["forearm plug, module side"] = ("link3", "plug", plug(PLANE3, 1))
    parts["forearm roll housing"] = ("link3", "shell", roll_housing())
    parts["J4 servo"] = ("link3", "servo", box((-HALF, HALF), LONG, (PLANE3 + T, PLANE3 + T + SERVO["height"])))
    parts["wrist fork"] = ("link4", "shell", roll())
    parts["wrist servo cover"] = ("link4", "shell", servo_cover())
    parts["J5 servo"] = ("link4", "servo", servo_room(0))
    parts["hand"] = ("link5", "shell", hand())
    s0 = J5 + Z["hand"]["servo_from"]
    parts["J6 servo"] = ("link5", "servo", box((-HALF, HALF), LONG, (s0, s0 + SERVO["height"])))
    parts["tool connector, arm side"] = ("link6", "connector", m.tool_half())
    parts["tool connector, module side"] = ("link6", "connector", core(FLANGE, 1))
    body, fingers = m.gripper()
    parts["gripper"] = ("link6", "gripper", body)
    parts["gripper servo"] = ("link6", "servo", box((-HALF, HALF), LONG, (FLANGE + 11, FLANGE + 11 + SERVO["height"])))
    parts |= fingers
    for name, (link, ring, hosts) in rings().items():
        for host in hosts:
            l, kind, solid = parts[host]
            parts[host] = (l, kind, solid - ring)
        parts[name] = (link, "ring", ring)
    return m.with_wires(parts, wire_paths())


if __name__ == "__main__":
    m.write(build(), HERE, "zigzag_arm.step", "simplified zigzag arm")
