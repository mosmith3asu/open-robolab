"""Check how far each joint of the simplified arm can turn before two parts touch.

    python hardware/simple-arm/check_simple_arm.py

Needs numpy and mujoco, takes a few seconds. Uses the boxes and cylinders of
arm_parts.py, so rounding, screws and wires are left out.
"""

import math
import sys

import mujoco
import numpy as np

from arm_parts import AXIS_HEIGHT, GRASP, LAYOUT, Z, bounds, build

GAP = 1.0                                    # smallest gap we accept between moving parts, mm
JOINTS = LAYOUT["joints"]
LINKS = list(AXIS_HEIGHT)
# Pairs that touch on purpose: bearings, output faces, axle stubs and servo horns.
MEANT = [("turntable bearing", "turning plate"), ("output housing", "fork"), ("axle stub", "fork"), ("J4 servo", "roll flange"),
         ("J5 servo", "yoke"), ("J6 servo", "tool connector")]
TURN = {"x": "0 90 0", "y": "90 0 0", "z": "0 0 0"}


def geom(part, height, name=None, extra=""):
    b = bounds(part)
    c = [sum(b[a]) / 2 / 1000 for a in "xyz"]
    c[2] -= height / 1000
    pos = " ".join(f"{v:.5f}" for v in c)
    if part["shape"] == "box":
        shape = 'type="box" size="' + " ".join(f"{(b[a][1] - b[a][0]) / 2000:.5f}" for a in "xyz") + '"'
    else:
        shape = f'type="cylinder" size="{part["radius"] / 1000:.5f} {(part["span"][1] - part["span"][0]) / 2000:.5f}" euler="{TURN[part["axis"]]}"'
    return f'<geom name="{name or part["name"]}" {shape} pos="{pos}"{extra}/>'


def model(parts):
    out = ['<mujoco><compiler angle="degree"/><worldbody>']
    for k, link in enumerate(LINKS):
        if k:
            j = JOINTS[k - 1]
            axis = "0 1 0" if j["axis"] == "y" else "0 0 1"
            step = (AXIS_HEIGHT[link] - AXIS_HEIGHT[LINKS[k - 1]]) / 1000
            out.append(f'<body name="{link}" pos="0 0 {step:.5f}"><joint name="{j["name"]}" type="hinge" axis="{axis}"/>')
        out += [geom(p, AXIS_HEIGHT[link], f"{i}") for i, p in enumerate(parts) if p["link"] == link]
    out.append(f'<site name="grasp" pos="0 0 {(GRASP - AXIS_HEIGHT["link6"]) / 1000:.5f}"/>')
    return mujoco.MjModel.from_xml_string("".join(out) + "</body>" * (len(LINKS) - 1) + "</worldbody></mujoco>")


def pairs(parts):
    link = [LINKS.index(p["link"]) for p in parts]
    out = []
    for i in range(len(parts)):
        for k in range(i + 1, len(parts)):
            a, b = parts[i]["name"], parts[k]["name"]
            meant = abs(link[i] - link[k]) == 1 and any((p in a and q in b) or (p in b and q in a) for p, q in MEANT)
            if link[i] != link[k] and not meant:
                out.append((i, k))
    return out


def closest(m, d, some, q, limit=0.1):
    d.qpos[:] = q
    mujoco.mj_kinematics(m, d)
    best = (limit, None)
    for i, k in some:
        if np.linalg.norm(d.geom_xpos[i] - d.geom_xpos[k]) - m.geom_rbound[i] - m.geom_rbound[k] > best[0]:
            continue
        gap = mujoco.mj_geomDistance(m, d, i, k, best[0], None)
        if gap < best[0]:
            best = (gap, (i, k))
    return best[0] * 1000, best[1]


def main():
    parts = build()
    m = model(parts)
    d = mujoco.MjData(m)
    some = pairs(parts)
    names = lambda pair: " and ".join(parts[i]["name"] for i in pair) if pair else "nothing near"
    mujoco.mj_forward(m, d)
    ok = abs(d.site("grasp").xpos[2] * 1000 - GRASP) < 0.01
    gap, pair = closest(m, d, some, np.zeros(6))
    print(f"Straight up: grasp point at {d.site('grasp').xpos[2] * 1000:.1f} mm, smallest gap {gap:.1f} mm, {names(pair)}")
    ok &= gap >= GAP
    print(f"Range of each joint, others straight, with at least {GAP:g} mm between parts:")
    for j, joint in enumerate(JOINTS):
        for sign, key in ((-1, "min_rad"), (1, "max_rad")):
            planned = abs(round(math.degrees(joint[key])))
            allowed = abs(Z["limits_deg"].get(joint["name"], [planned] * 2)[0 if sign < 0 else 1])
            reached, hit, tightest = None, None, 1e9
            for a in range(0, 181):
                q = np.zeros(6)
                q[j] = math.radians(sign * a)
                gap, pair = closest(m, d, some, q)
                if gap < GAP:
                    hit = pair
                    break
                reached = a
                if a <= allowed:
                    tightest = min(tightest, gap)
            good = reached is not None and reached >= allowed
            ok &= good
            print(f"  {'ok  ' if good else 'FAIL'} {joint['name']} {sign * allowed:5d}  turns to {sign * (reached or 0):4d}, planned {sign * planned:4d}, smallest gap {tightest:5.1f} mm"
                  + (f", stopped by {names(hit)}" if hit else ""))
    print("All checks passed" if ok else "Some checks FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
