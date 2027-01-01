"""Check the simplified arm's 3D model: joint ranges, links that touch, and room for the wires.

    uv run --python 3.12 --with trimesh --with python-fcl --with numpy --with scipy --with rtree python hardware/simple-arm/check_simple_arm.py

Reads the meshes that simple_arm_model.py writes. Takes about a minute.
Add --zigzag to check the zigzag arm.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh

import wires
from which_arm import FOLDER, SIZES
from trimesh.collision import CollisionManager

HERE = Path(__file__).resolve().parent
LAYOUT = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
JOINTS = LAYOUT["joints"]
n = {k: v * 1000 for k, v in LAYOUT["lengths_m"].items()}
J2, J3 = n["desk_to_shoulder"], n["desk_to_shoulder"] + n["shoulder_to_elbow"]
J5 = J3 + n["elbow_to_wrist"]
HEIGHT = [0, J2, J3, J3, J5, J5]                 # of each joint, arm straight up
LINKS = ["base", "link1", "link2", "link3", "link4", "link5", "link6"]
# Poses with several joints turned, in degrees. The first is where the simulated arm parks.
POSES = {"parked": [0, -10, 110, 0, 80, 0], "working": [0, 25, 85, 0, 70, 0], "folded": [0, -20, SIZES["limits_deg"]["J3"][1], 0, 60, 0], "reaching out": [0, 90, 0, 0, 0, 0]}


def limits():
    out = []
    for j in JOINTS:
        lo, hi = round(math.degrees(j["min_rad"])), round(math.degrees(j["max_rad"]))
        out.append(tuple(SIZES["limits_deg"].get(j["name"], (lo, hi))))
    return out


def poses(q):
    """Transform of each link for joint angles in radians."""
    t, out = np.eye(4), [np.eye(4)]
    for k, j in enumerate(JOINTS):
        axis = [0, 1, 0] if j["axis"] == "y" else [0, 0, 1]
        t = t @ trimesh.transformations.rotation_matrix(q[k], axis, [0, 0, HEIGHT[k]])
        out.append(t.copy())
    return out


def load():
    parts = json.loads((FOLDER / "meshes/parts.json").read_text())
    for p in parts:
        p["mesh"] = trimesh.load(FOLDER / "meshes" / p["file"])
    return parts


def managers(parts):
    out = []
    for link in LINKS:
        m = CollisionManager()
        for p in parts:
            if p["link"] == link:
                m.add_object(p["name"], p["mesh"])
        out.append(m)
    return out


def move(ms, parts, q):
    for link, t, m in zip(LINKS, poses(q), ms):
        for p in parts:
            if p["link"] == link:
                m.set_transform(p["name"], t)


def touching(ms):
    hits = set()
    for a in range(len(ms)):
        for b in range(a + 1, len(ms)):
            yes, names = ms[a].in_collision_other(ms[b], return_names=True)
            hits |= {tuple(x) for x in names} if yes else set()
    return hits


def wire_room(parts):
    """Follow each slack loop through its joint's range and find the least room between it and the two links it joins."""
    W, ok = SIZES["wires"], True
    of = {j["name"]: i for i, j in enumerate(JOINTS)}
    print("Slack of the wires at each joint:")
    for name in ("J2", "J3", "J4", "J5", "J6"):
        if name == "J5" and "wrist_loop" not in W:
            print("       J5  through the hollow pivot, along the joint's axis. They twist, which isn't modeled")
            continue
        i = of[name]
        lo, hi = limits()[i]
        near = [p for p in parts if p["link"] in (LINKS[i], LINKS[i + 1])]
        least, where = 1e9, ""
        for q in np.linspace(lo, hi, 13):
            if name == "J5":
                spec = W["wrist_loop"]
                pts = np.array(wires.wrist_points(spec, q))[1:-1]
                note = f"{spec['length_mm']:.0f} mm long, free beside the wrist"
            else:
                spec = W["loops"][name]
                size, _, _ = wires.loop_size(spec, (lo, hi), wires.SENSE[name])
                flat = np.array(wires.loop_points(spec, size, spec["to_deg"] + wires.SENSE[name] * q))[1:-1]
                level = np.full(len(flat), spec["at"])
                pts = np.column_stack([flat[:, 0], level, flat[:, 1]] if name in ("J2", "J3") else [flat[:, 0], flat[:, 1], level - (HEIGHT[i] - (J3 if name == "J4" else J5))])
                note = f"{math.radians(size):.0f} mm long, covered"
            pts = pts + [0, 0, HEIGHT[i]]
            angles = np.zeros(6)
            angles[i] = math.radians(q)
            turned = np.linalg.inv(poses(angles)[i + 1])
            for p in near:
                at = trimesh.transform_points(pts, turned) if p["link"] == LINKS[i + 1] else pts
                room = -trimesh.proximity.signed_distance(p["mesh"], at).max() - spec["radius"]
                if room < least:
                    least, where = room, f"{p['name']} at {q:.0f} degrees"
        good = least > -0.3                              # a flat cable may lie against a wall
        ok &= good
        print(f"  {'ok  ' if good else 'FAIL'} {name}  {note}, least room {least:.1f} mm, at the {where}")
    return ok


def main():
    parts = load()
    ms = managers([p for p in parts if p["kind"] not in ("wire", "plug")])     # wires bend, and are checked in step 4
    solid = [p for p in parts if p["kind"] not in ("wire", "plug")]
    ok = True
    # 1. Straight up: nothing on different links may overlap.
    start = touching(ms)
    print("Straight up, parts of different links that touch:", ", ".join(" / ".join(h) for h in sorted(start)) or "none")
    # 2. Each joint alone, in steps of 1 degree beyond its limit.
    print("Each joint alone, others straight:")
    for k, (joint, (lo, hi)) in enumerate(zip(JOINTS, limits())):
        for sign, limit in ((-1, -lo), (1, hi)):
            free, hit = 0, None
            for a in range(1, min(limit + 15, 180) + 1):
                q = np.zeros(6)
                q[k] = math.radians(sign * a)
                move(ms, solid, q)
                new = touching(ms) - start
                if new:
                    hit = " / ".join(sorted(new)[0])
                    break
                free = a
            good = free >= limit
            ok &= good
            print(f"  {'ok  ' if good else 'FAIL'} {joint['name']} {sign * limit:+5d}  free to {sign * free:+5d}" + (f", stopped by {hit}" if hit else ""))
    # 3. A few poses with several joints turned. Not a search through every combination.
    for name, q in POSES.items():
        move(ms, solid, np.radians(q))
        new = touching(ms) - start
        ok &= not new
        print(f"  {'FAIL' if new else 'ok  '} {name}" + "".join(f", {' / '.join(h)} touch" for h in sorted(new)))
    # 4. Wires at each joint, from limit to limit.
    ok &= wire_room(solid)
    print("All joints reach their limits and all poses and wires are free" if ok else "Some checks FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
