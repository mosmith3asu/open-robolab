"""Calculate what the common connector has to carry.

Reads connector.json, ../joint-loads/loads.json and ../joint-layout/layout.json.
Prints the results used in docs/connector-requirements.md: the loads at four
places on the arm, bolt forces, clearances, current and bus traffic.

Every pose within the joint limits counts, even ones where links would touch,
so the loads are on the safe side.

Needs numpy. If mujoco is installed, the arm with a 7th joint is also compared
with a MuJoCo model.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "joint-loads"), str(HERE.parent / "joint-layout")]
import joint_loads  # noqa: E402
from check_layout import AXES, limits, rotation  # noqa: E402

FORCES = ["bending", "torsion", "pull", "shear"]


# --- Arm model that can take added modules ----------------------------------

class Arm:
    """A chain of joints, each with the parts that move with it.

    `before[i]` is the distance from joint i-1 to joint i. A part is
    (joint index, mass, center, radius, length). A place is (joint index,
    distance along that link).
    """

    def __init__(self, layout, loads, case, speed):
        self.axes = [j["axis"] for j in layout["joints"]]
        self.before = joint_loads.offsets(layout)
        self.parts = joint_loads.build_parts(layout, loads, case)
        self.lo, self.hi = limits(layout)
        self.speed = np.array(speed)
        n = layout["lengths_m"]
        self.end = n["wrist_to_flange"] + n["flange_to_grasp"]
        self.places = {"shoulder axis": (1, 0.0), "elbow axis": (1, n["shoulder_to_elbow"]),
                       "wrist center": (3, n["elbow_to_wrist"]), "tool flange": (5, n["wrist_to_flange"])}

    def insert(self, place, module, mass, turns=False):
        """Add a module at a place. Everything past it moves out by its thickness.

        If it turns, it is a roll joint whose motor sits in the module.
        """
        link, along = self.places[place]
        thick = module["thickness_m"]
        up = np.array([0.0, 0.0, 1.0])
        moved = []
        for i, m, center, radius, length in self.parts:
            past = i == link and center[2] >= along - 1e-9
            if turns and (past or i > link):
                moved.append((i + 1, m, center + up * (thick - along) * past, radius, length))
            else:
                moved.append((i, m, center + up * thick * past, radius, length))
        radius = module.get("radius_m", 0.030)
        moved.append((link + 1 if turns else link, mass, up * (thick / 2 + (0 if turns else along)), radius, thick))
        self.parts = moved
        last = link == len(self.axes) - 1
        if turns:
            self.axes.insert(link + 1, "z")
            self.before.insert(link + 1, along)
            if last:
                self.end += thick - along
            else:
                self.before[link + 2] += thick - along
            self.lo = np.insert(self.lo, link + 1, -module["limit_rad"])
            self.hi = np.insert(self.hi, link + 1, module["limit_rad"])
            self.speed = np.insert(self.speed, link + 1, module["speed_rad_s"])
        elif last:
            self.end += thick
        else:
            self.before[link + 1] += thick
        # The load is wanted on the arm side of the added module, so that place stays put.
        for name, (i, a) in self.places.items():
            past = i == link and a > along
            if turns and (i > link or past):
                self.places[name] = (i + 1, a + (thick - along) * past)
            elif past:
                self.places[name] = (i, a + thick)
        return self

    def frames(self, q):
        rot = np.broadcast_to(np.eye(3), q.shape[:-1] + (3, 3))
        pos = np.zeros(q.shape[:-1] + (3,))
        origins, rotations, axes = [], [], []
        for i, axis in enumerate(self.axes):
            pos = pos + rot[..., :, 2] * self.before[i]
            axes.append(rot @ AXES[axis])
            rot = rot @ rotation(axis, q[..., i])
            origins.append(pos)
            rotations.append(rot)
        return origins, rotations, axes

    def part_loads(self, q, speed, accel, gravity):
        """Position, force and spin-up moment that each part needs, per pose."""
        origins, rotations, axes = self.frames(q)
        turn, rate = np.zeros(q.shape[:-1] + (3,)), np.zeros(q.shape[:-1] + (3,))
        base = np.zeros_like(turn) + [0, 0, gravity]
        previous = np.zeros_like(turn)
        result = []
        for i, origin in enumerate(origins):
            step = origin - previous
            base = base + np.cross(rate, step) + np.cross(turn, np.cross(turn, step))
            previous = origin
            spin = axes[i] * speed[..., i, None]
            rate = rate + axes[i] * accel[..., i, None] + np.cross(turn, spin)
            turn = turn + spin
            for link, mass, center, radius, length in self.parts:
                if link != i:
                    continue
                arm = rotations[i] @ center
                force = mass * (base + np.cross(rate, arm) + np.cross(turn, np.cross(turn, arm)))
                across = mass * (3 * radius**2 + length**2) / 12
                inertia = rotations[i] * [across, across, mass * radius**2 / 2] @ np.swapaxes(rotations[i], -1, -2)
                spin_up = (inertia @ rate[..., None])[..., 0]
                spin_up = spin_up + np.cross(turn, (inertia @ turn[..., None])[..., 0])
                result.append((link, center[2], origin + arm, force, spin_up))
        return result, origins, rotations, axes

    def joint_torques(self, q, speed, accel, gravity):
        parts, origins, _, axes = self.part_loads(q, speed, accel, gravity)
        columns = []
        for j, (origin, axis) in enumerate(zip(origins, axes)):
            moment = sum(np.cross(p - origin, f) + s for link, _, p, f, s in parts if link >= j)
            columns.append((moment * axis).sum(-1))
        return np.stack(columns, -1)

    def connector_loads(self, place, q, speed, accel, gravity):
        """Bending, torsion, pull and shear at a place, each of shape (...)."""
        link, along = self.places[place]
        parts, origins, rotations, _ = self.part_loads(q, speed, accel, gravity)
        out = rotations[link][..., :, 2]
        at = origins[link] + out * along
        # Parts centered on the cut count as past it.
        past = [(p, f, s) for i, a, p, f, s in parts if i > link or (i == link and a >= along - 1e-9)]
        force = sum(f for _, f, _ in past)
        moment = sum(np.cross(p - at, f) + s for p, f, s in past)
        torsion, pull = (moment * out).sum(-1), (force * out).sum(-1)
        return np.stack([np.linalg.norm(moment - torsion[..., None] * out, axis=-1), np.abs(torsion),
                         np.abs(pull), np.linalg.norm(force - pull[..., None] * out, axis=-1)], -1)

    def tool_levers(self, q):
        """Distance from each joint's axis to the grasp point."""
        origins, rotations, axes = self.frames(q)
        grasp = origins[-1] + rotations[-1][..., :, 2] * self.end
        return np.stack([np.linalg.norm(np.cross(a, grasp - o), axis=-1) for a, o in zip(axes, origins)], -1)


def worst(arm, place, motion, gravity, count=4000, rounds=12, seed=0):
    """Largest of each load over all poses, while any one joint moves and speeds up."""
    rng = np.random.default_rng(seed)
    n = len(arm.axes)
    best, pose = np.zeros(4), np.zeros((4, n))

    def update(q):
        lever = np.maximum(arm.tool_levers(q), 1e-9)
        ramp = motion["tool_speed_m_s"] / motion["tool_accel_m_s2"]
        speed = np.minimum(arm.speed, motion["tool_speed_m_s"] / lever)
        accel = np.minimum(arm.speed / ramp, motion["tool_accel_m_s2"] / lever)
        for j in range(n):
            only = np.eye(n)[j]
            for sign in (-1, 1):
                found = arm.connector_loads(place, q, speed * only, sign * accel * only, gravity)
                for k in range(4):
                    top = found[:, k].argmax()
                    if found[top, k] > best[k]:
                        best[k], pose[k] = found[top, k], q[top]

    straight = np.zeros(n)
    straight[1] = np.pi / 2
    update(np.vstack([straight, rng.uniform(arm.lo, arm.hi, (count, n))]))
    for step in 0.5 * 0.6 ** np.arange(rounds):
        update(np.vstack([np.clip(p + rng.normal(0, step, (200, n)), arm.lo, arm.hi) for p in pose]))
    return best


def worst_everywhere(arm, motion, gravity):
    return {place: worst(arm, place, motion, gravity) for place in arm.places}


# --- Checks -----------------------------------------------------------------

def mujoco_difference(arm, gravity, count=300):
    try:
        import mujoco
    except ImportError:
        return None
    xml = ""
    for i, axis in enumerate(arm.axes):
        xml += f'<body pos="0 0 {arm.before[i]}"><joint axis="{" ".join(str(v) for v in AXES[axis])}"/>'
        for link, mass, c, radius, length in arm.parts:
            if link == i:
                xml += (f'<geom type="cylinder" size="{radius} {length / 2}" mass="{mass}" '
                        f'pos="{c[0]} {c[1]} {c[2]}" contype="0" conaffinity="0"/>')
    model = mujoco.MjModel.from_xml_string(
        f'<mujoco><option gravity="0 0 {-gravity}"/><worldbody>{xml}{"</body>" * len(arm.axes)}</worldbody></mujoco>')
    data = mujoco.MjData(model)
    rng = np.random.default_rng(1)
    q = rng.uniform(arm.lo, arm.hi, (count, len(arm.axes)))
    qd, qdd = rng.uniform(-3, 3, (2,) + q.shape)
    ours = arm.joint_torques(q, qd, qdd, gravity)
    difference = 0.0
    for k in range(count):
        data.qpos[:], data.qvel[:], data.qacc[:] = q[k], qd[k], qdd[k]
        mujoco.mj_inverse(model, data)
        difference = max(difference, np.abs(data.qfrc_inverse - ours[k]).max())
    return difference


def main():
    layout = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
    loads = json.loads((HERE.parent / "joint-loads/loads.json").read_text())
    c = json.loads((HERE / "connector.json").read_text())
    motion, gravity = loads["motion"], loads["gravity_m_s2"]
    speed = joint_loads.joint_speeds(layout, motion)
    sensor, extra = c["added_modules"]["mock sensor"], c["added_modules"]["7th joint"]
    failures = []

    def report(name, ok, detail):
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)

    def arm(case, *modules):
        """Arm with modules, each (kind, place). Later ones sit on the arm side of earlier ones."""
        built = Arm(layout, loads, case, speed)
        column = loads["mass_cases"].index(case)
        for kind, place in modules:
            built.insert(place, c["added_modules"][kind], c["added_modules"][kind]["mass_kg"][column], kind == "7th joint")
        return built

    # Checks of the model
    rng = np.random.default_rng(4)
    q, qd, qdd = rng.uniform(-1.9, 1.9, (3, 300, 6))
    plain = arm("middle")
    gap = np.abs(plain.joint_torques(q, qd, qdd, gravity)
                 - joint_loads.torques(layout, plain.parts, q, qd, qdd, gravity)).max()
    report("joint torques agree with joint_loads.py", gap < 1e-9, f"300 random motions, {gap:.1e} N·m")
    for place in ("shoulder axis", "tool flange"):
        gap = mujoco_difference(arm("heavy", ("7th joint", place), ("mock sensor", place)), gravity)
        if gap is None:
            print("skip  comparison with MuJoCo: not installed")
        else:
            report(f"added modules at the {place} agree with MuJoCo", gap < 1e-9, f"{gap:.1e} N·m")
    still = np.zeros((1, 6))
    level = np.radians([[0, 90, 0, 0, 0, 0]])
    n = layout["lengths_m"]
    cuts = {"shoulder axis": 0.0, "elbow axis": n["shoulder_to_elbow"],
            "wrist center": n["shoulder_to_elbow"] + n["elbow_to_wrist"],
            "tool flange": n["shoulder_to_elbow"] + n["elbow_to_wrist"] + n["wrist_to_flange"]}
    gap = 0.0
    for place, cut in cuts.items():
        found = arm("heavy").connector_loads(place, level, still, still, gravity)[0]
        gap = max(gap, abs(found[0] - joint_loads.straight_arm_load(
            layout, joint_loads.build_parts(layout, loads, "heavy"), cut, gravity)[1]))
    report("level arm at rest agrees with joint_loads.py", gap < 0.01, f"{gap:.1e} N·m at four places")

    # Loads
    setups = {"arm as designed": [],
              "sensor at tool": [("mock sensor", "tool flange")],
              "sensor at shoulder": [("mock sensor", "shoulder axis")],
              "7th joint at tool": [("7th joint", "tool flange")],
              "7th joint in upper arm": [("7th joint", "shoulder axis")],
              "7th in upper arm, sensor tool": [("7th joint", "shoulder axis"), ("mock sensor", "tool flange")],
              "7th and sensor in upper arm": [("7th joint", "shoulder axis"), ("mock sensor", "shoulder axis")]}
    keys = [(case, name) for case in ("middle", "heavy") for name in setups]
    with ProcessPoolExecutor() as pool:
        jobs = [pool.submit(worst_everywhere, arm(case, *setups[name]), motion, gravity) for case, name in keys]
        top = {key: job.result() for key, job in zip(keys, jobs)}
    for case in ("middle", "heavy"):
        print(f"\nLargest loads while moving, {case} masses, no factor "
              f"(bending N·m, torsion N·m, pull N, shear N)\n{'':32s}" + "".join(p.rjust(27) for p in cuts))
        for name in setups:
            row = top[case, name]
            print(f"{name:32s}" + "".join("  " + "".join(f"{v:6.1f}" for v in row[p]) + " " for p in cuts))
    largest = np.max([v for (case, _), row in top.items() if case == "heavy" for v in row.values()], axis=0)
    needed = largest * c["design_factor"]
    print("\nLargest anywhere, heavy: " + ", ".join(f"{k} {v:.1f}" for k, v in zip(FORCES, largest)))
    print(f"With a factor of {c['design_factor']}: " + ", ".join(f"{k} {v:.1f}" for k, v in zip(FORCES, needed)))
    report("design bending covers it", c["design_bending_nm"] >= needed[0], f"{c['design_bending_nm']} N·m")
    report("design torsion covers it", c["design_torsion_nm"] >= needed[1], f"{c['design_torsion_nm']} N·m")

    # Bolts. All bending is taken by the two bolts farthest from the bending axis.
    f = c["flange"]
    print("\nPull on one bolt at the design bending")
    for circle in c["other_bolt_circles_m"] + [f["bolt_circle_m"]]:
        print(f"  {circle * 1000:5.1f} mm circle: {c['design_bending_nm'] / circle:6.0f} N")
    pull = c["design_bending_nm"] / f["bolt_circle_m"] + needed[2] / f["bolts"]
    report("preload keeps the faces closed", f["preload_per_bolt_n"] >= pull,
           f"{f['preload_per_bolt_n']} N per bolt, needs {pull:.0f} N")
    seat = np.pi / 4 * (f["washer_outer_m"] ** 2 - f["bolt_hole_m"] ** 2)
    print(f"  pressure under the washer at preload: {f['preload_per_bolt_n'] / seat / 1e6:.1f} MPa")
    print(f"  bolt torque for that preload, about: {0.2 * f['preload_per_bolt_n'] * 0.006:.1f} N·m")
    print(f"  shear on the pin at design torsion: {c['design_torsion_nm'] / (f['bolt_circle_m'] / 2):.0f} N")
    print(f"  stiffness for the allowed tilt at the largest load: {largest[0] / f['allowed_tilt_rad']:.0f} N·m/rad")
    print(f"  that tilt at the grasp point, from the shoulder: "
          f"{f['allowed_tilt_rad'] * sum(list(n.values())[1:]) * 1000:.2f} mm")

    # Clearances. How far a disc must sit from a joint to clear the other link at full bend.
    est = layout["clearance_estimates_m"]
    bend = {j["name"]: j["max_rad"] for j in layout["joints"]}

    def distance(disc_radius, other_radius, angle):
        inside = np.pi - angle  # angle between the two links
        return (other_radius + disc_radius * np.cos(inside)) / np.sin(inside)

    disc = f["outer_diameter_m"] / 2
    print("\nSmallest distance from the joint axis to a disc that clears the other link (mm)")
    for name, value in {
            "flange past the wrist": distance(disc, est["forearm_radius"], bend["J5"]),
            "plug past the wrist": distance(c["plug_radius_m"], est["forearm_radius"], bend["J5"]),
            "flange on the upper arm, from the elbow": distance(disc, est["forearm_radius"], bend["J3"]),
            "flange on the forearm, from the elbow": distance(disc, est["upper_arm_radius"], bend["J3"])}.items():
        print(f"  {name:42s}{value * 1000:6.1f}")
    print(f"  back of the arm-side half, from the wrist {(n['wrist_to_flange'] - f['arm_side_thickness_m']) * 1000:6.1f}")

    # Power past the base
    p = c["power"]
    _, work = joint_loads.working_torque(layout, joint_loads.build_parts(layout, loads, "heavy"), motion, gravity)
    # Wrist torques are the heavy-mass values in docs/joint-loads.md.
    wrist_and_extra = [1.8 * speed[3], 1.8 * speed[4], 0.2 * speed[5],
                       top["heavy", "7th in upper arm, sensor tool"]["shoulder axis"][1] * extra["speed_rad_s"]]
    output = work[1] + work[2] + sum(wrist_and_extra)
    heat = p["heat_per_stepper_w"] * p["steppers_past_base"] + p["shoulder_extra_heat_w"]
    devices = p["steppers_past_base"] + 2
    total = heat + output / p["gearbox_and_driver_efficiency"] + p["gripper_w"] + devices * p["electronics_per_device_w"]
    print(f"\nPower past the base (W): motor heat {heat:.0f}, motion {output:.0f} out and "
          f"{output / p['gearbox_and_driver_efficiency']:.0f} in, gripper {p['gripper_w']:.0f}, total {total:.0f}")
    report("rated current covers it", p["rated_current_a"] >= total / p["supply_v"],
           f"{total / p['supply_v']:.1f} A at {p['supply_v']:.0f} V, {total / 12:.1f} A at 12 V")
    print(f"  drop to the tool at rated current: "
          f"{p['rated_current_a'] * 2 * p['wire_length_m'] * p['wire_ohm_per_m']:.2f} V")
    b = c["bus"]
    traffic = (b["drives"] * b["frames_per_drive"] + b["sensor_frames"]) * b["bits_per_frame"] * b["updates_per_s"]
    report("bus has room", traffic < 0.7 * b["bit_rate"], f"{traffic / b['bit_rate']:.0%} used")
    raise SystemExit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
