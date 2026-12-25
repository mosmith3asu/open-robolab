"""Tests for open_robolab.kinematics. They need no hardware."""

import copy
import json
import math
from pathlib import Path

import mujoco
import numpy as np
import pytest
from open_robolab.kinematics import JOINT_NAMES, Kinematics, load_layout

REPO = Path(__file__).resolve().parents[2]
DESK_LAYOUT_PATH = REPO / "hardware/desk-layout/desk_layout.json"
POSES = 2000
MODEL_PATH = REPO / "software/open_robolab/sim/arm.xml"
TOOL_DOWN = (0.0, 0.0, 1.0, 0.0)  # Half a turn about y


@pytest.fixture(scope="module")
def layout():
    return load_layout()


@pytest.fixture(scope="module")
def arm(layout):
    return Kinematics(layout)


@pytest.fixture(scope="module")
def desk_arm(layout):
    desk = json.loads(DESK_LAYOUT_PATH.read_text(encoding="utf-8"))
    return Kinematics(layout, desk["working_limits_rad"])


def random_angles(arm, count=POSES, seed=0):
    return np.random.default_rng(seed).uniform(arm.lower_rad, arm.upper_rad, (count, 6))


def assert_reaches(arm, q, position, quaternion, tolerance=1e-8):
    """q is within the limits and gives this pose."""
    assert q is not None
    assert np.all((arm.lower_rad <= q) & (q <= arm.upper_rad + 1e-12))
    found_position, found_quaternion = arm.forward(q)
    assert np.abs(found_position - position).max() < tolerance
    # q and -q are the same direction.
    assert min(np.abs(found_quaternion - quaternion).max(),
               np.abs(found_quaternion + quaternion).max()) < tolerance


# --- Joint angles to pose -----------------------------------------------------

def test_poses_worked_out_by_hand(arm):
    up = math.sqrt(0.5)
    # (joint angles in degrees, grasp point in m, quaternion)
    cases = [
        ((0, 0, 0, 0, 0, 0), (0, 0, 0.670), (1, 0, 0, 0)),
        ((0, 90, 0, 0, 0, 0), (0.500, 0, 0.170), (up, 0, up, 0)),
        ((90, 90, 0, 0, 0, 0), (0, 0.500, 0.170), None),
        ((0, 0, 90, 0, 0, 0), (0.325, 0, 0.345), (up, 0, up, 0)),
        ((0, 0, 90, 0, 90, 0), (0.175, 0, 0.195), (0, 0, 1, 0)),
        ((0, 0, 90, 90, 90, 0), (0.175, 0.150, 0.345), None),
        ((0, 0, 0, 0, 0, 90), (0, 0, 0.670), (up, 0, 0, up)),
    ]
    for degrees, position, quaternion in cases:
        found_position, found_quaternion = arm.forward(np.radians(degrees))
        assert found_position == pytest.approx(position, abs=1e-12), degrees
        if quaternion:
            assert found_quaternion == pytest.approx(quaternion, abs=1e-12), degrees


def test_many_poses_at_once_match_single_ones(arm):
    q = random_angles(arm, 20)
    positions, rotations = arm.points(q)
    for i in range(len(q)):
        single, rotation = arm.points(q[i])
        assert np.allclose(rotation, rotations[i], atol=1e-15)
        for name in positions:
            assert np.allclose(single[name], positions[name][i], atol=1e-15)


# --- Pose to joint angles -----------------------------------------------------

@pytest.mark.parametrize("which", ["arm", "desk_arm"])
def test_returns_the_starting_angles(which, request):
    arm = request.getfixturevalue(which)
    for q in random_angles(arm):
        position, quaternion = arm.forward(q)
        found = arm.inverse(position, quaternion, near=q)
        assert_reaches(arm, found, position, quaternion)
        assert np.abs(found - q).max() < 1e-6


@pytest.mark.parametrize("which", ["arm", "desk_arm"])
def test_every_answer_reaches_the_pose(which, request):
    arm = request.getfixturevalue(which)
    most = 0
    for q in random_angles(arm, 500, seed=1):
        position, quaternion = arm.forward(q)
        solutions = arm.inverse_all(position, quaternion)
        assert len(solutions) >= 1
        for found in solutions:
            assert_reaches(arm, found, position, quaternion)
        for i, one in enumerate(solutions):
            assert all(np.abs(one - other).max() > 1e-6 for other in solutions[:i])
        most = max(most, len(solutions))
    assert most <= 8
    if which == "arm":
        assert most == 8


def test_works_without_a_starting_pose(arm):
    for q in random_angles(arm, 200, seed=2):
        position, quaternion = arm.forward(q)
        assert_reaches(arm, arm.inverse(position, quaternion), position, quaternion)


def test_poses_where_joints_can_trade_angles(arm, desk_arm):
    rng = np.random.default_rng(3)
    for kinematics in (arm, desk_arm):
        for q in random_angles(kinematics, 300, seed=4):
            straight_wrist = q.copy()
            straight_wrist[4] = 0
            # Wrist above the base: with equal links, J2 is minus half of J3.
            wrist_on_axis = q.copy()
            wrist_on_axis[2] = rng.uniform(max(kinematics.lower_rad[2], 0), min(kinematics.upper_rad[2], 0.69))
            wrist_on_axis[1] = -wrist_on_axis[2] / 2
            both = wrist_on_axis.copy()
            both[4] = 0
            for start in (straight_wrist, wrist_on_axis, both):
                position, quaternion = kinematics.forward(start)
                near_start = kinematics.inverse(position, quaternion, near=start)
                assert_reaches(kinematics, near_start, position, quaternion)
                assert np.abs(near_start - start).max() < 1e-6
                # Also from elsewhere, where the freely chosen angle must be found.
                assert_reaches(kinematics, kinematics.inverse(position, quaternion), position, quaternion)


def test_close_to_those_poses(arm):
    for offset in (1e-3, 1e-6, 1e-8, 1e-9, 1e-12):
        for q in random_angles(arm, 50, seed=5):
            for changed in ({4: offset}, {1: offset, 2: 0.0}, {1: offset, 2: 0.0, 4: offset}):
                start = q.copy()
                for joint, angle in changed.items():
                    start[joint] = angle
                position, quaternion = arm.forward(start)
                assert_reaches(arm, arm.inverse(position, quaternion, near=start), position, quaternion, 1e-7)


def test_joints_at_their_limits(arm, desk_arm):
    for kinematics in (arm, desk_arm):
        for bits in range(2**6):
            high = np.array([bits >> i & 1 for i in range(6)], dtype=bool)
            q = np.where(high, kinematics.upper_rad, kinematics.lower_rad)
            position, quaternion = kinematics.forward(q)
            assert_reaches(kinematics, kinematics.inverse(position, quaternion, near=q), position, quaternion)


def test_follows_a_straight_line_smoothly(desk_arm, arm):
    """0.25 m/s across the task area, 200 steps per second, gripper straight down."""
    for kinematics in (arm, desk_arm):
        q = None
        for y in np.linspace(-0.15, 0.15, 241):
            found = kinematics.inverse((0.22, y, 0.02), TOOL_DOWN, near=q)
            assert_reaches(kinematics, found, (0.22, y, 0.02), TOOL_DOWN)
            if q is not None:
                assert np.abs(found - q).max() < 0.02
            q = found


def test_straight_down_range_matches_the_joint_layout(arm):
    """docs/joint-layout.md gives 134 to 349 mm, 20 mm above the desk.

    350 mm is the straight arm exactly, which that page's script rounds away.
    """
    reached = [r for r in range(100, 400) if arm.inverse((r / 1000, 0, 0.02), TOOL_DOWN) is not None]
    assert (reached[0], reached[-1]) == (134, 350)
    assert len(reached) == 350 - 134 + 1


def test_poses_out_of_reach(arm, desk_arm, layout):
    assert arm.inverse((0.501, 0, 0.170), (math.sqrt(0.5), 0, math.sqrt(0.5), 0)) is None
    assert arm.inverse((2, 0, 0), TOOL_DOWN) is None
    assert arm.inverse((0.05, 0, 0.02), TOOL_DOWN) is None  # Elbow would fold past its limit
    behind = (-0.22, 0, 0.02)
    assert arm.inverse(behind, TOOL_DOWN) is not None
    assert desk_arm.inverse(behind, TOOL_DOWN) is None
    assert arm.inverse_all((2, 0, 0), TOOL_DOWN).shape == (0, 6)


def test_never_misses_a_reachable_pose(arm, desk_arm):
    """The desk limits reject a pose only if none of the full-limit answers fit them."""
    rejected = 0
    for q in random_angles(arm, 1000, seed=6):
        position, quaternion = arm.forward(q)
        solutions = arm.inverse_all(position, quaternion)
        fits = np.all((solutions >= desk_arm.lower_rad) & (solutions <= desk_arm.upper_rad), axis=1).any()
        assert (desk_arm.inverse(position, quaternion) is not None) == fits
        rejected += not fits
    assert 0 < rejected < 1000


# --- Against the physics model -------------------------------------------------

def test_agrees_with_the_physics_model(arm):
    """Both directions: the model stands where `points` says, and where `inverse` was asked to go."""
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data = mujoco.MjData(model)
    joints = [model.joint(name) for name in JOINT_NAMES]
    address = [joint.qposadr[0] for joint in joints]
    assert np.allclose([joint.range for joint in joints], np.column_stack([arm.lower_rad, arm.upper_rad]))

    def pose_model(q):
        data.qpos[address] = q
        mujoco.mj_kinematics(model, data)
        return data.site("grasp").xpos, data.site("grasp").xmat.reshape(3, 3)

    for q in random_angles(arm, seed=8):
        positions, rotation = arm.points(q)
        found_position, found_rotation = pose_model(q)
        assert np.abs(found_position - positions["grasp"]).max() < 1e-9
        assert np.abs(found_rotation - rotation).max() < 1e-9
        assert np.abs(data.site("flange").xpos - positions["flange"]).max() < 1e-9
        for joint, name in (("J2", "shoulder"), ("J3", "elbow"), ("J5", "wrist")):
            assert np.abs(data.joint(joint).xanchor - positions[name]).max() < 1e-9

        answer = arm.inverse(*arm.forward(q))
        found_position, found_rotation = pose_model(answer)
        assert np.abs(found_position - positions["grasp"]).max() < 1e-8
        assert np.abs(found_rotation - rotation).max() < 1e-8


# --- Settings and bad input ---------------------------------------------------

def test_other_lengths(layout):
    longer = copy.deepcopy(layout)
    hardware = json.loads((REPO / "hardware/joint-layout/layout.json").read_text(encoding="utf-8"))
    longer["lengths_m"].update(hardware["fallback_lengths_m"], elbow_to_wrist=0.140)
    longer["lengths_m"]["flange_to_grasp"] += 0.030  # Mock sensor
    arm = Kinematics(longer)
    assert arm.forward(np.zeros(6))[0] == pytest.approx((0, 0, 0.170 + 0.125 + 0.140 + 0.060 + 0.120))
    for q in random_angles(arm, 300, seed=7):
        position, quaternion = arm.forward(q)
        found = arm.inverse(position, quaternion, near=q)
        assert_reaches(arm, found, position, quaternion)
        assert np.abs(found - q).max() < 1e-6


def test_bad_input_is_refused(arm, layout):
    with pytest.raises(ValueError):
        arm.forward(np.zeros(7))
    with pytest.raises(ValueError):
        arm.inverse((0.2, 0, math.nan), TOOL_DOWN)
    with pytest.raises(ValueError):
        arm.inverse((0.2, 0, 0.1), (0, 0, 0, 0))
    with pytest.raises(ValueError):
        arm.inverse((0.2, 0, 0.1), TOOL_DOWN, near=[math.nan] * 6)
    with pytest.raises(ValueError):
        Kinematics(layout, {"J1": (-4, 4)})
    with pytest.raises(ValueError):
        Kinematics(layout, {"J7": (-1, 1)})
    swapped = copy.deepcopy(layout)
    swapped["joints"].reverse()
    with pytest.raises(ValueError):
        Kinematics(swapped)


def test_joint_names_match_the_layout(layout):
    assert tuple(joint["name"] for joint in layout["joints"]) == JOINT_NAMES
