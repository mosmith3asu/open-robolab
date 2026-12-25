"""Calculate the torque and speed each joint needs.

Reads loads.json (masses and motion) and ../joint-layout/layout.json (lengths
and limits). Prints the results used in docs/joint-loads.md.

Torques are at the joint, after the gearbox. They leave out gearbox friction,
motor rotor inertia and any safety margin.

Needs numpy. If mujoco is installed, torques are also compared with a MuJoCo
model built from the same files.
"""

import argparse
import copy
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "joint-layout"))
from check_layout import AXES, clear, forward, limits, rotation, tool_down  # noqa: E402

JOINTS = ["J1", "J2", "J3", "J4", "J5", "J6"]
STRAIGHT = np.radians([0, 90, 0, 0, 0, 0])


# --- Model ------------------------------------------------------------------

def offsets(layout):
    """Fixed distance along the local z axis before each joint."""
    n = layout["lengths_m"]
    return [0.0, n["desk_to_shoulder"], n["shoulder_to_elbow"], 0.0, n["elbow_to_wrist"], 0.0]


def build_parts(layout, loads, case="middle", payload_kg=None):
    """List of (joint index, mass, center in that joint's frame, radius, length)."""
    column = loads["mass_cases"].index(case)
    parts = [(JOINTS.index(p["moves_with"]), p["mass_kg"][column], np.array([0, 0, p["along_m"]]),
              p["radius_m"], p["length_m"]) for p in loads["parts"]]
    load = loads["payload"]
    mass = load["mass_kg"] if payload_kg is None else payload_kg
    if mass > 0:
        n = layout["lengths_m"]
        center = np.array([load["off_center_m"], 0, n["wrist_to_flange"] + n["flange_to_grasp"]])
        parts.append((5, mass, center, load["radius_m"], load["length_m"]))
    return parts


def frames(layout, q):
    """Position, rotation and turning axis of each joint, in the base frame."""
    rot = np.broadcast_to(np.eye(3), q.shape[:-1] + (3, 3))
    pos = np.zeros(q.shape[:-1] + (3,))
    origins, rotations, axes = [], [], []
    for i, (joint, before) in enumerate(zip(layout["joints"], offsets(layout))):
        pos = pos + rot[..., :, 2] * before
        axes.append(rot @ AXES[joint["axis"]])
        rot = rot @ rotation(joint["axis"], q[..., i])
        origins.append(pos)
        rotations.append(rot)
    return origins, rotations, axes


def torques(layout, parts, q, speed=None, accel=None, gravity=9.81):
    """Joint torques for poses, speeds and accelerations of shape (..., 6).

    Recursive Newton-Euler: motion is worked out from the base to the tool,
    then forces are added up from the tool back to the base.
    """
    q = np.asarray(q, float)
    speed = np.zeros_like(q) if speed is None else np.broadcast_to(speed, q.shape)
    accel = np.zeros_like(q) if accel is None else np.broadcast_to(accel, q.shape)
    origins, rotations, axes = frames(layout, q)
    turn = np.zeros(q.shape[:-1] + (3,))
    turn_rate = np.zeros_like(turn)
    # Accelerating the base upward has the same effect as gravity.
    base = np.zeros_like(turn) + [0, 0, gravity]
    previous = np.zeros_like(turn)
    force, moment = [], []
    for i in range(6):
        step = origins[i] - previous
        base = base + np.cross(turn_rate, step) + np.cross(turn, np.cross(turn, step))
        previous = origins[i]
        spin = axes[i] * speed[..., i, None]
        turn_rate = turn_rate + axes[i] * accel[..., i, None] + np.cross(turn, spin)
        turn = turn + spin
        f, m = np.zeros_like(turn), np.zeros_like(turn)
        for link, mass, center, radius, length in parts:
            if link != i:
                continue
            arm = rotations[i] @ center
            part_force = mass * (base + np.cross(turn_rate, arm) + np.cross(turn, np.cross(turn, arm)))
            across = mass * (3 * radius**2 + length**2) / 12
            inertia = rotations[i] * [across, across, mass * radius**2 / 2] @ np.swapaxes(rotations[i], -1, -2)
            spin_up = (inertia @ turn_rate[..., None])[..., 0]
            spin_up = spin_up + np.cross(turn, (inertia @ turn[..., None])[..., 0])
            f = f + part_force
            m = m + np.cross(arm, part_force) + spin_up
        force.append(f)
        moment.append(m)
    result = np.zeros(q.shape)
    f, m = np.zeros_like(turn), np.zeros_like(turn)
    for i in reversed(range(6)):
        if i < 5:
            m = m + np.cross(origins[i + 1] - origins[i], f)
        f, m = f + force[i], m + moment[i]
        result[..., i] = (m * axes[i]).sum(-1)
    return result


# --- Speeds -----------------------------------------------------------------

def working_area(layout, motion):
    """Straight-down poses covering the working area, and their inverse Jacobians.

    An inverse Jacobian turns a tool velocity into the joint speeds behind it.
    """
    (r0, r1), (z0, z1) = motion["working_radius_m"], motion["working_height_m"]
    r, z = np.meshgrid(np.linspace(r0, r1, 41), np.linspace(z0, z1, 37))
    q, ok = tool_down(layout, r, z)
    if not ok.all():
        raise ValueError("the working area includes positions the arm can't reach")
    q = q.reshape(-1, 6)
    origins, _, axes = frames(layout, q)
    grasp = forward(layout, q)[0]["grasp"]
    jacobian = np.stack([np.concatenate([np.cross(a, grasp - o), a], -1) for a, o in zip(axes, origins)], -1)
    return q, np.linalg.pinv(jacobian, rcond=1e-9)


def joint_speeds(layout, motion):
    """Joint speeds that move the tool at its set speed in the working area.

    The gripper keeps pointing straight down. J4, J5 and J6 must also be able
    to turn the tool at its set turning speed.
    """
    _, inverse = working_area(layout, motion)
    # Row length is the joint's speed for the least favorable direction.
    needed = np.linalg.norm(inverse[..., :3], axis=-1).max(0) * motion["tool_speed_m_s"]
    needed[3:] = np.maximum(needed[3:], motion["tool_turn_rad_s"])
    return needed


def capped(layout, q, speed, motion):
    """Joint speeds and accelerations at a pose, one joint moving at a time.

    A joint far from the tool is slowed so that it alone never moves the tool
    faster than the set speed and acceleration.
    """
    origins, _, axes = frames(layout, q)
    grasp = forward(layout, q)[0]["grasp"]
    lever = np.stack([np.linalg.norm(np.cross(a, grasp - o), axis=-1) for a, o in zip(axes, origins)], -1)
    lever = np.maximum(lever, 1e-9)
    ramp = motion["tool_speed_m_s"] / motion["tool_accel_m_s2"]
    return (np.minimum(speed, motion["tool_speed_m_s"] / lever),
            np.minimum(speed / ramp, motion["tool_accel_m_s2"] / lever))


# --- Worst cases ------------------------------------------------------------

def moving_torque(layout, parts, q, speed, motion, gravity):
    """Largest torque per joint while any one joint speeds up, at full tool speed."""
    still = torques(layout, parts, q, gravity=gravity)
    top_speed, top_accel = capped(layout, q, speed, motion)
    extra = np.zeros_like(still)
    for j in range(6):
        only = np.eye(6)[j]
        push = np.abs(torques(layout, parts, q, accel=top_accel * only, gravity=0.0))
        swing = np.abs(torques(layout, parts, q, speed=top_speed * only, gravity=0.0))
        extra = np.maximum(extra, push + swing)
    return np.abs(still) + extra


def working_torque(layout, parts, motion, gravity, count=100, seed=3):
    """Largest torque and power per joint while the tool moves in the working area.

    All joints move together to push the tool in random directions, at its set
    speed and acceleration, with the gripper straight down.
    """
    q, inverse = working_area(layout, motion)
    way = np.random.default_rng(seed).normal(size=(2, count, 3))
    way /= np.linalg.norm(way, axis=-1, keepdims=True)
    torque, power = np.zeros(6), np.zeros(6)
    for v, a in zip(way[0] * motion["tool_speed_m_s"], way[1] * motion["tool_accel_m_s2"]):
        speed = inverse[..., :3] @ v
        # Joint acceleration also has to cancel the tool's drift from joint speed.
        step = 1e-5
        drift = (tool_velocity(layout, q + speed * step, speed) - tool_velocity(layout, q - speed * step, speed))
        accel = (inverse @ (np.concatenate([a, np.zeros(3)]) - drift / (2 * step))[..., None])[..., 0]
        found = torques(layout, parts, q, speed, accel, gravity)
        torque = np.maximum(torque, np.abs(found).max(0))
        power = np.maximum(power, (found * speed).max(0))
    return torque, power


def tool_velocity(layout, q, speed):
    """Velocity and turning rate of the grasp point."""
    origins, _, axes = frames(layout, q)
    grasp = forward(layout, q)[0]["grasp"]
    return sum(np.concatenate([np.cross(a, grasp - o), a], -1) * speed[..., j, None]
               for j, (a, o) in enumerate(zip(axes, origins)))


def worst(layout, evaluate, count=20_000, rounds=12, seed=0):
    """Largest value per joint over all allowed poses, and the pose for each.

    Starts from random poses, then searches closer and closer around the best.
    """
    rng = np.random.default_rng(seed)
    lo, hi = limits(layout)
    value, pose = np.zeros(6), np.zeros((6, 6))

    def update(q):
        q = q[clear(layout, forward(layout, q)[0])]
        found = evaluate(q)
        for j in range(6):
            k = found[:, j].argmax()
            if found[k, j] > value[j]:
                value[j], pose[j] = found[k, j], q[k]

    update(np.vstack([STRAIGHT, rng.uniform(lo, hi, (count, 6))]))
    for step in 0.5 * 0.6 ** np.arange(rounds):
        update(np.vstack([np.clip(p + rng.normal(0, step, (400, 6)), lo, hi) for p in pose]))
    return value, pose


def with_mock_sensor(layout, loads, thickness_m=0.030, mass_kg=0.10):
    """Same arm with a mock sensor between the tool connector and the gripper."""
    layout, loads = copy.deepcopy(layout), copy.deepcopy(loads)
    flange = layout["lengths_m"]["wrist_to_flange"]
    layout["lengths_m"]["flange_to_grasp"] += thickness_m
    next(p for p in loads["parts"] if p["name"] == "gripper")["along_m"] += thickness_m
    loads["parts"].append({"name": "mock sensor", "moves_with": "J6", "along_m": flange + thickness_m / 2,
                           "mass_kg": [mass_kg] * 3, "radius_m": 0.030, "length_m": thickness_m})
    return layout, loads


def with_fallback_reach(layout, loads):
    """Same arm with the shorter fallback links. Part masses stay the same."""
    layout, loads = copy.deepcopy(layout), copy.deepcopy(loads)
    layout["lengths_m"].update(layout["fallback_lengths_m"])
    for part in loads["parts"]:
        part["along_m"] = loads["fallback"]["along_m"].get(part["name"], part["along_m"])
    loads["motion"]["working_radius_m"] = loads["fallback"]["working_radius_m"]
    return layout, loads


def straight_arm_load(layout, parts, cut_m, gravity):
    """Weight and bending moment carried at a cut, with the arm straight and level.

    `cut_m` is measured from the shoulder axis. Parts centered on the cut count
    as beyond it.
    """
    start = np.cumsum(offsets(layout)) - layout["lengths_m"]["desk_to_shoulder"]
    beyond = [(mass, start[i] + center[2] - cut_m) for i, mass, center, *_ in parts
              if i > 0 and start[i] + center[2] >= cut_m - 1e-9]
    return sum(m for m, _ in beyond) * gravity, sum(m * d for m, d in beyond) * gravity


# --- Check against MuJoCo ---------------------------------------------------

def check_against_mujoco(layout, parts, speed, accel, gravity, count=500):
    """Largest torque difference from MuJoCo for random motion, or None if missing."""
    try:
        import mujoco
    except ImportError:
        return None
    xml = ""
    for i, (joint, before) in enumerate(zip(layout["joints"], offsets(layout))):
        axis = " ".join(str(v) for v in AXES[joint["axis"]])
        xml += f'<body pos="0 0 {before}"><joint axis="{axis}"/>'
        for link, mass, center, radius, length in parts:
            if link == i:
                xml += (f'<geom type="cylinder" size="{radius} {length / 2}" mass="{mass}" '
                        f'pos="{center[0]} {center[1]} {center[2]}" contype="0" conaffinity="0"/>')
    # MuJoCo needs mass on every moving body, and each one here has some.
    model = mujoco.MjModel.from_xml_string(
        f'<mujoco><option gravity="0 0 {-gravity}"/><worldbody>{xml}{"</body>" * 6}</worldbody></mujoco>')
    data = mujoco.MjData(model)
    rng = np.random.default_rng(2)
    q = rng.uniform(*limits(layout), (count, 6))
    qd, qdd = rng.uniform(-1, 1, (2, count, 6)) * np.array([speed, accel])[:, None]
    ours = torques(layout, parts, q, qd, qdd, gravity)
    difference = 0.0
    for k in range(count):
        data.qpos[:], data.qvel[:], data.qacc[:] = q[k], qd[k], qdd[k]
        mujoco.mj_inverse(model, data)
        difference = max(difference, np.abs(data.qfrc_inverse - ours[k]).max())
    return difference


# --- Report -----------------------------------------------------------------

def table(title, rows, digits=2):
    print(f"\n{title}\n{'':34s}" + "".join(j.rjust(8) for j in JOINTS))
    for name, values in rows:
        print(f"{name:34s}" + "".join(f"{v:8.{digits}f}" for v in values))


def main():
    options = argparse.ArgumentParser(description="Calculate the torque and speed each joint needs.")
    options.add_argument("--fallback", action="store_true", help="use the shorter fallback reach")
    options.add_argument("--tool-speed", type=float, metavar="M_S", help="tool speed in m/s, instead of loads.json")
    chosen = options.parse_args()
    if chosen.tool_speed is not None and chosen.tool_speed <= 0:
        options.error("--tool-speed must be above 0")
    layout = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
    loads = json.loads((HERE / "loads.json").read_text())
    if chosen.fallback:
        layout, loads = with_fallback_reach(layout, loads)
    motion, gravity = loads["motion"], loads["gravity_m_s2"]
    if chosen.tool_speed is not None:
        motion["tool_speed_m_s"] = chosen.tool_speed
    print(f"Reach: {sum(list(layout['lengths_m'].values())[1:]) * 1000:.0f} mm")
    print(f"Tool speed: {motion['tool_speed_m_s']} m/s")
    failures = []

    def report(name, ok, detail):
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)

    speed = joint_speeds(layout, motion)
    accel = speed * motion["tool_accel_m_s2"] / motion["tool_speed_m_s"]
    middle = build_parts(layout, loads)

    # Checks
    payload_only = middle[-1:]
    got = abs(torques(layout, payload_only, STRAIGHT, gravity=gravity)[1])
    hand = loads["payload"]["mass_kg"] * gravity * sum(list(layout["lengths_m"].values())[1:])
    report("payload alone at full reach", abs(got - hand) < 1e-9, f"{got:.3f} N·m at J2, by hand {hand:.3f}")
    straight = abs(torques(layout, middle, STRAIGHT, gravity=gravity)[1])
    by_hand = straight_arm_load(layout, middle, 0.0, gravity)[1]
    report("whole arm at full reach", abs(straight - by_hand) < 1e-9,
           f"{straight:.3f} N·m at J2, by hand {by_hand:.3f}")
    difference = check_against_mujoco(layout, middle, speed, accel, gravity)
    if difference is None:
        print("skip  comparison with MuJoCo: not installed")
    else:
        report("torques agree with MuJoCo", difference < 1e-9, f"500 random motions, {difference:.1e} N·m")

    # Torque
    holding, moving, working, power = {}, {}, {}, {}
    for case in loads["mass_cases"]:
        parts = build_parts(layout, loads, case)
        holding[case], pose = worst(layout, lambda q: np.abs(torques(layout, parts, q, gravity=gravity)))
        moving[case], moving_pose = worst(
            layout, lambda q: moving_torque(layout, parts, q, speed, motion, gravity))
        working[case], power[case] = working_torque(layout, parts, motion, gravity)
        if case == "middle":
            middle_pose, middle_moving_pose = pose, moving_pose
    table("Holding torque, worst pose (N·m)", holding.items())
    table("Moving torque, worst pose (N·m)", moving.items())
    print("\nWorst holding pose, middle masses (degrees)")
    for j in range(1, 6):
        print(f"  {JOINTS[j]}: " + " ".join(f"{a:7.0f}" for a in np.degrees(middle_pose[j])))

    sensor_layout, sensor_loads = with_mock_sensor(layout, loads)
    sensor_parts = build_parts(sensor_layout, sensor_loads)
    rows = []
    for name, lay, parts in (("no payload", layout, build_parts(layout, loads, payload_kg=0)),
                             ("0.5 kg payload", layout, build_parts(layout, loads, payload_kg=0.5)),
                             ("0.75 kg and mock sensor", sensor_layout, sensor_parts)):
        rows.append((name, worst(lay, lambda q: moving_torque(lay, parts, q, speed, motion, gravity))[0]))
    table("Moving torque for other loads, middle masses (N·m)", rows)

    # Speed and power
    table("Torque in the working area, gripper straight down (N·m)", working.items())
    slow = np.diag(capped(layout, middle_moving_pose, speed, motion)[0])
    table("Speed", [("full speed (rad/s)", speed), ("full speed (rpm)", speed * 30 / np.pi),
                    ("in the worst torque pose (rad/s)", slow)])
    table("Power in the working area (W)", power.items())
    report("working area needs no more than the worst pose",
           all((working[c] <= moving[c] + 1e-9).all() for c in working), "all joints, all mass cases")

    print("\nWhat J2 holds at full reach, middle masses (N·m)")
    start = np.cumsum(offsets(layout)) - layout["lengths_m"]["desk_to_shoulder"]
    names = [p["name"] for p in loads["parts"]] + ["payload"]
    for name, (i, mass, center, *_) in zip(names, middle):
        if i > 0:
            print(f"  {name:22s}{mass * gravity * (start[i] + center[2]):6.2f}")

    print("\nStraight, level arm at rest: weight carried (N) and bending moment (N·m)")
    n = layout["lengths_m"]
    wrist = n["shoulder_to_elbow"] + n["elbow_to_wrist"]
    cuts = {"tool flange": wrist + n["wrist_to_flange"], "wrist center": wrist,
            "elbow axis": n["shoulder_to_elbow"], "shoulder axis": 0.0}
    for name, cut in cuts.items():
        cells = [straight_arm_load(layout, build_parts(layout, loads, c), cut, gravity) for c in loads["mass_cases"]]
        print(f"  {name:16s}" + "".join(f"{f:8.1f} {m:6.2f}  " for f, m in cells))

    for case in loads["mass_cases"]:
        print(f"moving mass, {case}: {sum(p[1] for p in build_parts(layout, loads, case, 0)):.2f} kg without payload")
    raise SystemExit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
