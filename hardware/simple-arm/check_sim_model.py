"""Try the simplified arm in the project's simulated scene, with its gripper and desk.

    uv run --with mujoco --with numpy python hardware/simple-arm/check_sim_model.py          # checks
    uv run --with mujoco --with numpy python hardware/simple-arm/check_sim_model.py --show   # opens a window

Uses software/open_robolab/sim from this repository, but not its arm.xml.
"""

import json
import math
import sys
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "software"))
from open_robolab.sim import scene  # noqa: E402

scene.ARM = HERE / "sim/arm.xml"
LIMITS = json.loads((HERE / "simple_arm.json").read_text())["limits_deg"]
JOINTS = [f"J{k}" for k in range(1, 7)]
PAYLOAD_KG, OFF_CENTER_M = 0.5, 0.020
WORKING = np.radians([0, 25, 85, 0, 70, 0])


def touching(model, data, arm):
    """Pairs of links in contact, seen from the arm."""
    out = set()
    for c in data.contact[: data.ncon]:
        a, b = (model.body(model.geom_bodyid[g]).name for g in (c.geom1, c.geom2))
        if (a in arm or b in arm) and c.dist < 0:
            out.add(f"{a} / {b}")
    return out


def holding(model, data, load, count=20000):
    """Largest torque to hold still in any pose within the limits, with the load on the gripper."""
    rng = np.random.default_rng(1)
    lo, hi = model.jnt_range[:6].T
    worst = np.zeros(6)
    jac = np.zeros((3, model.nv))
    hand = model.body("link6").id
    point = np.array([OFF_CENTER_M, 0, model.site("grasp").pos[2]])
    poses = np.vstack([rng.uniform(lo, hi, (count, 6)), np.radians([[0, 90, 0, 0, 0, 0], [0, -90, 0, 0, 0, 0], [0, 0, 90, 0, 0, 0], [0, 90, 0, 90, 0, 90], [0, 90, 0, 90, 0, -90]])])
    for q in poses:
        data.qpos[:6] = q
        mujoco.mj_kinematics(model, data)
        mujoco.mj_comPos(model, data)
        mujoco.mj_comVel(model, data)
        mujoco.mj_rne(model, data, 0, data.qfrc_bias)
        mujoco.mj_jac(model, data, jac, None, data.xpos[hand] + data.xmat[hand].reshape(3, 3) @ point, hand)
        worst = np.maximum(worst, np.abs(data.qfrc_bias[:6] + jac[2, :6] * load * 9.81))
    return worst


def main():
    model, data = scene.load_scene()
    if "--show" in sys.argv:
        from mujoco import viewer

        viewer.launch(model, data)
        return 0
    ok = True
    arm = ["link1", "link2", "link3", "link4", "link5", "link6", "gripper"]
    data.qpos[:6] = 0
    mujoco.mj_forward(model, data)
    grasp = data.site("grasp").xpos
    good = np.allclose(grasp, [0, 0, 0.670], atol=1e-6)
    ok &= good
    print(f"{'ok  ' if good else 'FAIL'} Straight up, the grasp point is at {grasp[2] * 1000:.1f} mm")
    lone, lone_data = scene.load_scene(desk=None)
    for k, name in enumerate(JOINTS):
        for limit in np.degrees(lone.jnt_range[k]):
            lone_data.qpos[:6] = 0
            lone_data.qpos[k] = math.radians(limit)
            mujoco.mj_forward(lone, lone_data)
            hits = touching(lone, lone_data, arm)
            ok &= not hits
            if hits:
                print(f"FAIL {name} at {limit:.0f} degrees touches: {', '.join(sorted(hits))}")
    print("     Contact shapes checked with each joint at both limits")
    limit = model.actuator_forcerange[:6, 1]
    for load in (0.0, PAYLOAD_KG):
        need = holding(lone, lone_data, load)
        print(f"     Largest torque to hold still with {load} kg, N·m: " + ", ".join(f"{n} {t:.2f} of {m:.2f}" for n, t, m in zip(JOINTS, need, limit)))
    # Hold a working pose for 3 s with the payload pulling on the gripper.
    for load in (0.0, PAYLOAD_KG):
        scene.reset(model, data)
        data.qpos[:6] = data.ctrl[:6] = WORKING
        mujoco.mj_forward(model, data)
        for _ in range(int(3 / model.opt.timestep)):
            data.xfrc_applied[model.body("gripper").id, 2] = -load * 9.81
            mujoco.mj_step(model, data)
        off = np.degrees(np.abs(data.qpos[:6] - WORKING)).max()
        hits = touching(model, data, arm)
        good = off < 0.5 and not hits
        ok &= good
        print(f"{'ok  ' if good else 'FAIL'} Working pose held for 3 s with {load} kg, {off:.2f} degrees off at most, touching {', '.join(hits) or 'nothing'}")
    print("All checks passed" if ok else "Some checks FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
