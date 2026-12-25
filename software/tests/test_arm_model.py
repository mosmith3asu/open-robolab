"""Checks of the arm's physics model against the hardware data it is built from.

These run from the repository, because they read the files in hardware/.
"""

import sys
from pathlib import Path

import mujoco
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "software/scripts"), str(REPO / "hardware/joint-layout"), str(REPO / "hardware/joint-loads")]
import build_arm_model as build  # noqa: E402
from check_layout import clear, forward, limits, tool_down  # noqa: E402
from joint_loads import JOINTS, build_parts, torques, worst  # noqa: E402

LAYOUT, LOADS, DRIVES = build.read_inputs()
GRAVITY = LOADS["gravity_m_s2"]
CASES = LOADS["mass_cases"]


def loaded_arm(case="middle", payload_kg=None):
    """The arm with a stand-in gripper and the held object. They only add mass, and touch nothing."""
    spec = mujoco.MjSpec.from_string(build.build_xml(case))
    link6 = spec.body("link6")
    extra = [p for p in build_parts(LAYOUT, LOADS, case, payload_kg) if p[0] == 5]
    held = extra[-1:] if payload_kg != 0 else []
    column = CASES.index(case)
    gripper = next(p for p in LOADS["parts"] if p["name"] == "gripper")
    loads = [(gripper["mass_kg"][column], [0, 0, gripper["along_m"]], gripper["radius_m"], gripper["length_m"])]
    loads += [(mass, center, radius, length) for _, mass, center, radius, length in held]
    for mass, center, radius, length in loads:
        body = link6.add_body(pos=center)
        body.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[radius, length / 2, 0], mass=mass,
                      contype=0, conaffinity=0)
    model = spec.compile()
    return model, mujoco.MjData(model)


def random_poses(count, seed=0):
    return np.random.default_rng(seed).uniform(*limits(LAYOUT), (count, 6))


def worst_holding_poses(case):
    """Per joint, the pose where it holds the most, from the joint load calculation."""
    parts = build_parts(LAYOUT, LOADS, case)
    return worst(LAYOUT, lambda q: np.abs(torques(LAYOUT, parts, q, gravity=GRAVITY)), count=5000)[1][1:]


def settle(model, data, pose, seconds=2.0):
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


def test_file_matches_the_hardware_data():
    assert build.OUTPUT.read_text(encoding="utf-8") == build.build_xml(), "run software/scripts/build_arm_model.py"


def test_loads_with_the_layout_joints():
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    assert [model.joint(i).name for i in range(model.njnt)] == JOINTS
    assert [model.actuator(i).name for i in range(model.nu)] == JOINTS
    np.testing.assert_allclose(model.jnt_range.T, limits(LAYOUT))
    np.testing.assert_allclose(model.actuator_ctrlrange, model.jnt_range)
    expected = sum(p["mass_kg"][1] for p in LOADS["parts"] if p["name"] != "gripper")
    assert model.body_subtreemass[0] == pytest.approx(expected)


def test_positions_match_the_layout():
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


@pytest.mark.parametrize("case", CASES)
def test_torques_match_the_load_calculation(case):
    model, data = loaded_arm(case)
    model.dof_armature[:] = 0  # the load calculation leaves out the motor rotors
    parts = build_parts(LAYOUT, LOADS, case)
    q = random_poses(200)
    speed, accel = np.random.default_rng(1).uniform(-2, 2, (2, 200, 6))
    expected = torques(LAYOUT, parts, q, speed, accel, GRAVITY)
    for k in range(len(q)):
        data.qpos[:], data.qvel[:], data.qacc[:] = q[k], speed[k], accel[k]
        mujoco.mj_inverse(model, data)
        # qfrc_inverse leaves out contact and joint-limit forces.
        np.testing.assert_allclose(data.qfrc_inverse + data.qfrc_constraint, expected[k], atol=1e-4)


def test_clear_poses_touch_nothing():
    """The shapes stay inside the envelope that the joint layout was checked with."""
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    data = mujoco.MjData(model)
    q = random_poses(20_000, seed=4)
    q = q[clear(LAYOUT, forward(LAYOUT, q)[0])]
    assert len(q) > 1000
    for pose in q:
        data.qpos[:] = pose
        mujoco.mj_fwdPosition(model, data)
        assert data.ncon == 0, (np.degrees(pose), [model.geom(g).name for g in data.contact[0].geom])


def test_arm_touches_its_base_when_folded_down():
    model = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
    data = mujoco.MjData(model)
    data.qpos[:] = np.radians([0, 105, 125, 0, 0, 0])
    mujoco.mj_forward(model, data)
    assert data.ncon > 0


@pytest.mark.parametrize("case", CASES)
def test_holds_the_payload_within_torque_limits(case):
    """The full 0.75 kg, for 2 s, in the worst pose for each joint and a working pose."""
    model, data = loaded_arm(case)
    limit = model.actuator_forcerange[:, 1]
    working, reachable = tool_down(LAYOUT, 0.28, 0.10)
    assert reachable
    for pose in [*worst_holding_poses(case), working]:
        peak, final, error = settle(model, data, pose)
        assert (peak < limit).all(), (np.degrees(pose), peak / limit)
        assert (final < limit / 1.5).all(), (np.degrees(pose), final / limit)
        assert np.abs(data.qvel).max() < 1e-3
        assert error.max() < 0.003, np.degrees(error)


def test_overload_makes_the_arm_sink():
    """Shows that the torque limits work: 3 kg is more than the arm can hold level."""
    model, data = loaded_arm("heavy", payload_kg=3.0)
    *_, error = settle(model, data, np.radians([0, 90, 0, 0, 0, 0]), seconds=1.0)
    assert error.max() > 0.1


def test_large_steps_settle():
    """A sudden target change stays stable and ends at the target."""
    model, data = loaded_arm("middle")
    poses = [tool_down(LAYOUT, r, z)[0] for r, z in ((0.16, 0.10), (0.28, 0.02))]
    data.qpos[:] = poses[0]
    data.ctrl[:] = poses[1]
    for _ in range(round(3 / model.opt.timestep)):
        mujoco.mj_step(model, data)
    assert np.abs(data.qpos - poses[1]).max() < 0.003
    assert np.abs(data.qvel).max() < 0.01
