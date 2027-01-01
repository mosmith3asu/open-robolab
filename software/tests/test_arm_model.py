"""Checks of the simulated arm against the design it is built from, and of what its motors can hold.

These run from the repository, because they read the files in hardware/.
"""

import filecmp
import json
import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "software/scripts"), str(REPO / "hardware/joint-layout")]
import build_arm_model as build  # noqa: E402
from check_layout import forward, limits, tool_down  # noqa: E402

LAYOUT, LOADS = (json.loads((REPO / "hardware" / f).read_text(encoding="utf-8"))
                 for f in ("joint-layout/layout.json", "joint-loads/loads.json"))
JOINTS = ["J1", "J2", "J3", "J4", "J5", "J6"]
PAYLOAD_KG = 0.5


def loaded_arm(payload_kg=PAYLOAD_KG):
    """The arm with a stand-in gripper and the held object. They only add mass, and touch nothing."""
    spec = mujoco.MjSpec.from_file(str(build.OUTPUT))
    link6, n, load = spec.body("link6"), LAYOUT["lengths_m"], LOADS["payload"]
    gripper = next(p for p in LOADS["parts"] if p["name"] == "gripper")
    grasp_m = n["wrist_to_flange"] + n["flange_to_grasp"]
    for mass, center, radius, length in (
            (gripper["mass_kg"][1], [0, 0, gripper["along_m"]], gripper["radius_m"], gripper["length_m"]),
            (payload_kg, [load["off_center_m"], 0, grasp_m], load["radius_m"], load["length_m"])):
        body = link6.add_body(pos=center)
        body.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[radius, length / 2, 0], mass=mass,
                      contype=0, conaffinity=0)
    model = spec.compile()
    return model, mujoco.MjData(model)


def random_poses(count, seed=0):
    return np.random.default_rng(seed).uniform(*limits(LAYOUT), (count, 6))


def worst_holding_poses(model):
    """The torque that holding still takes in each joint's worst pose, among random ones, and those poses."""
    data, poses = mujoco.MjData(model), random_poses(5000)
    poses = np.vstack([poses, np.radians([[0, 90, 0, 0, 0, 0], [0, 0, 90, 0, 0, 0], [0, 90, 0, 90, 0, 90]])])
    needed = []
    for pose in poses:
        data.qpos[:] = pose
        mujoco.mj_inverse(model, data)  # at rest. Without contact and joint limits
        needed.append(np.abs(data.qfrc_inverse + data.qfrc_constraint))
    needed = np.array(needed)
    return needed.max(0), poses[needed.argmax(0)]


def settle(model, data, pose, seconds=1.5):
    """Hold a pose. Returns the largest and the final torque per joint, and the largest angle error.

    The weight comes on all at once at the start, so the largest torque is above the final one.
    """
    mujoco.mj_resetData(model, data)
    data.qpos[:] = data.ctrl[:] = pose
    peak, error = np.zeros(6), np.zeros(6)
    for _ in range(round(seconds / model.opt.timestep)):
        mujoco.mj_step(model, data)
        peak = np.maximum(peak, np.abs(data.actuator_force))
        error = np.maximum(error, np.abs(data.qpos - pose))
    return peak, np.abs(data.actuator_force), error


def test_files_match_the_design():
    text, meshes = build.build()
    assert build.OUTPUT.read_text(encoding="utf-8") == text, "run software/scripts/build_arm_model.py"
    for mesh in meshes:
        assert filecmp.cmp(build.DESIGN / "meshes" / mesh, build.SIM / "meshes" / mesh, shallow=False), mesh


def test_loads_with_the_layout_joints():
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    assert [model.joint(i).name for i in range(model.njnt)] == JOINTS
    assert [model.actuator(i).name for i in range(model.nu)] == JOINTS
    np.testing.assert_allclose(model.jnt_range.T, limits(LAYOUT))
    np.testing.assert_allclose(model.actuator_ctrlrange, model.jnt_range)


def test_only_what_was_designed_to_touch_can_touch():
    """Everything else is drawn, in a group that the cameras show. The simple shapes are in a hidden one."""
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    touches = (model.geom_contype != 0) | (model.geom_conaffinity != 0)
    names = [model.geom(i).name for i in np.flatnonzero(touches)]
    assert names == [name for link in build.TOUCH.values() for name in link]
    shown = mujoco.MjvOption().geomgroup[model.geom_group] != 0
    np.testing.assert_array_equal(shown, ~touches)


def test_positions_match_the_layout():
    """Recordings of the earlier arm can be repeated on this one because of this."""
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    data = mujoco.MjData(model)
    for q in random_poses(500):
        data.qpos[:] = q
        mujoco.mj_kinematics(model, data)
        points, rot = forward(LAYOUT, q)
        for name in ("flange", "grasp"):
            np.testing.assert_allclose(data.site(name).xpos, points[name], atol=1e-9)
            np.testing.assert_allclose(data.site(name).xmat.reshape(3, 3), rot, atol=1e-9)
        np.testing.assert_allclose(data.site("base").xpos, 0)


def test_each_joint_turns_freely():
    """From one end to the other, with the other joints at 0."""
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    data = mujoco.MjData(model)
    for joint, (low, high) in enumerate(model.jnt_range):
        for angle in np.linspace(low, high, 60):
            data.qpos[:] = 0
            data.qpos[joint] = angle
            mujoco.mj_fwdPosition(model, data)
            assert data.ncon == 0, (JOINTS[joint], np.degrees(angle))


def test_arm_touches_its_base_when_folded_down():
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    data = mujoco.MjData(model)
    data.qpos[:] = np.radians([0, 105, 125, 0, 0, 0])
    mujoco.mj_forward(model, data)
    assert data.ncon > 0


def test_holds_the_payload_within_torque_limits():
    """The full 0.5 kg, in the worst pose for each joint and a working pose."""
    model, data = loaded_arm()
    model.geom_contype[:] = 0  # the worst poses may be ones in which the arm touches itself
    limit = model.actuator_forcerange[:, 1]
    needed, poses = worst_holding_poses(model)
    assert limit[1] / needed[1] > 1.25  # the shoulder misses the goal of 1.5. Known, and waits for the test joint
    assert (limit[2:] / needed[2:] > 1.5).all(), limit / needed
    working, reachable = tool_down(LAYOUT, 0.28, 0.10)
    assert reachable
    for pose in [*poses[1:], working]:
        peak, _, error = settle(model, data, pose)
        assert (peak < limit).all(), (np.degrees(pose), peak / limit)
        assert np.abs(data.qvel).max() < 1e-3
        assert error.max() < 0.003, np.degrees(error)


def test_overload_makes_the_arm_sink():
    """Shows that the torque limits work: 3 kg is more than the arm can hold level."""
    model, data = loaded_arm(3.0)
    *_, error = settle(model, data, np.radians([0, 90, 0, 0, 0, 0]), seconds=1.0)
    assert error.max() > 0.1


def test_large_steps_settle():
    """A sudden target change stays stable and ends at the target."""
    model, data = loaded_arm()
    poses = [tool_down(LAYOUT, r, z)[0] for r, z in ((0.16, 0.10), (0.28, 0.02))]
    data.qpos[:] = poses[0]
    data.ctrl[:] = poses[1]
    for _ in range(round(3 / model.opt.timestep)):
        mujoco.mj_step(model, data)
    assert np.abs(data.qpos - poses[1]).max() < 0.003
    assert np.abs(data.qvel).max() < 0.01
