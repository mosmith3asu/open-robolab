"""Checks of the gripper, the desk scene and the scripted lift.

These run from the repository, because they read the files in hardware/.
"""

import json
import sys
import zlib
from pathlib import Path

import mujoco
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "software/scripts"), str(REPO / "hardware/joint-layout"),
                str(REPO / "hardware/cameras")]
import build_scene  # noqa: E402
import check_cameras  # noqa: E402
from check_layout import clear, forward  # noqa: E402
from lift_object import LIFT_M, OBJECTS, Lift, touching  # noqa: E402
from open_robolab.sim.scene import ARM, PARK_POSE_RAD, load_scene, reset  # noqa: E402

LAYOUT, LOADS, DESK, GRIPPER = (build_scene.read(f) for f in (
    "joint-layout/layout.json", "joint-loads/loads.json", "desk-layout/desk_layout.json", "gripper/gripper.json"))
JOINTS = ["J1", "J2", "J3", "J4", "J5", "J6"]
PADS = {"left_pad", "right_pad"}


def run(model, data, seconds):
    for _ in range(round(seconds / model.opt.timestep)):
        mujoco.mj_step(model, data)


@pytest.mark.parametrize("path", build_scene.FILES, ids=lambda p: p.name)
def test_files_match_the_hardware_data(path):
    assert path.read_text(encoding="utf-8") == build_scene.FILES[path](), "run software/scripts/build_scene.py"


def test_the_hole_picture_matches_the_hardware_data():
    def unpacked(png):  # the same picture can be packed in other bytes, as Python 3.15 does on Windows
        size, packed = png[:33], png[33:]
        return size, zlib.decompress(packed[8:8 + int.from_bytes(packed[:4], "big")])

    saved, drawn = unpacked(build_scene.PICTURE.read_bytes()), unpacked(build_scene.hole_picture())
    assert saved == drawn, "run software/scripts/build_scene.py"


@pytest.mark.parametrize("parts", [{}, {"desk": None}, {"gripper": None}, {"gripper": None, "desk": None}])
def test_the_arm_comes_first_and_is_unchanged(parts):
    arm = mujoco.MjModel.from_xml_path(str(ARM))
    model, _ = load_scene(**parts)
    assert [model.joint(i).name for i in range(6)] == JOINTS
    assert [model.actuator(i).name for i in range(6)] == JOINTS
    assert model.opt.timestep == arm.opt.timestep
    np.testing.assert_array_equal(model.jnt_qposadr[:6], range(6))
    for field in ("actuator_forcerange", "actuator_gainprm", "actuator_biasprm", "jnt_range"):
        np.testing.assert_array_equal(getattr(model, field)[:6], getattr(arm, field))
    np.testing.assert_array_equal(model.dof_armature[:6], arm.dof_armature)


def test_gripper_mass_and_place():
    model, data = load_scene(desk=None)
    part = next(p for p in LOADS["parts"] if p["name"] == "gripper")
    data.qpos[:6] = 0
    mujoco.mj_forward(model, data)
    assert model.body("gripper").subtreemass[0] == pytest.approx(part["mass_kg"][1])
    from_wrist = data.body("gripper").subtree_com - data.body("link6").xpos
    np.testing.assert_allclose(from_wrist, [0, 0, part["along_m"]], atol=1e-6)


def test_the_desk_and_objects_are_where_the_layout_says():
    model, data = load_scene()
    desk = data.geom("desk").xpos, model.geom("desk").size
    np.testing.assert_allclose((desk[0] - desk[1])[:2], DESK["desk"]["min_m"])
    np.testing.assert_allclose((desk[0] + desk[1])[:2], DESK["desk"]["max_m"])
    assert (desk[0] + desk[1])[2] == pytest.approx(0)
    cameras = json.loads((REPO / "hardware/cameras/cameras.json").read_text(encoding="utf-8"))
    assert list(PARK_POSE_RAD) == cameras["park_pose_rad"]
    task = DESK["zones"]["task area"]
    before = {name: data.body(name).xpos.copy() for name in OBJECTS}
    run(model, data, 2.0)
    for name in OBJECTS:
        assert (before[name][:2] > task["min_m"][:2]).all() and (before[name][:2] < task["max_m"][:2]).all()
        np.testing.assert_allclose(data.body(name).xpos, before[name], atol=1e-3)
        assert touching(model, data, name) == {"desk"}


def test_fingers_follow_the_target_together():
    model, data = load_scene(desk=None)
    widest = GRIPPER["max_opening_m"]
    assert model.actuator("gripper").ctrlrange[1] == widest
    for target in (0.0, 0.03, widest):
        data.actuator("gripper").ctrl[0] = target
        fastest = 0.0
        for _ in range(round(1.5 / model.opt.timestep)):
            mujoco.mj_step(model, data)
            fastest = max(fastest, abs(data.joint("left_finger").qvel[0]))
        left, right = (data.joint(f"{side}_finger").qpos[0] for side in ("left", "right"))
        assert left + right == pytest.approx(target, abs=2e-4)
        assert left == pytest.approx(right, abs=2e-4)
        assert fastest == pytest.approx(GRIPPER["finger_speed_m_s"], rel=0.05)


def test_most_poses_keep_the_gripper_off_the_arm():
    """In poses that the joint layout calls clear and the desk allows.

    The gripper reaches past the 40 mm radius that the joint layout assumes for
    the hand, so a few poses close to the base do touch. Motion control refuses those.
    """
    model, data = load_scene(desk=None)
    low, high = np.array([DESK["working_limits_rad"][j] for j in JOINTS]).T
    q = np.random.default_rng(5).uniform(low, high, (10_000, 6))
    q = q[clear(LAYOUT, forward(LAYOUT, q)[0])]
    touched = 0
    for pose in q:
        data.qpos[:6] = pose
        mujoco.mj_fwdPosition(model, data)
        for contact in data.contact:
            names = {model.body(model.geom_bodyid[g]).name for g in contact.geom}
            assert names & {"base", "link1", "link2"}, (names, np.degrees(pose))
        touched += data.ncon > 0
    assert touched < 0.05 * len(q)


@pytest.mark.parametrize("name", OBJECTS)
def test_lifts_every_object(name):
    model, data = load_scene()
    lift = Lift(model, data)
    rise, slip = lift.run(name)
    assert rise == pytest.approx(LIFT_M, abs=0.002)
    assert slip < 0.0005
    assert touching(model, data, name) == PADS
    assert (lift.peak_torque_nm < 0.9 * model.actuator_forcerange[:6, 1]).all()
    data.actuator("gripper").ctrl[0] = GRIPPER["max_opening_m"]  # letting go drops it
    run(model, data, 1.5)
    assert touching(model, data, name) == {"desk"}


def test_lifts_from_anywhere_in_the_task_area():
    """Each object alone, at random places and angles."""
    rng = np.random.default_rng(0)
    task = DESK["zones"]["task area"]
    for k in range(30):
        name = OBJECTS[k % len(OBJECTS)]
        model, data = load_scene()
        for i, other in enumerate(OBJECTS):
            data.joint(other).qpos[:2] = [0.42, 0.1 * i]  # out of the way
        turn = rng.uniform(-np.pi, np.pi)
        data.joint(name).qpos[:2] = rng.uniform(task["min_m"][:2], task["max_m"][:2])
        data.joint(name).qpos[3:] = [np.cos(turn / 2), 0, 0, np.sin(turn / 2)]
        place = data.joint(name).qpos[:2].copy()
        rise, _ = Lift(model, data).run(name)
        assert rise > 0.09 and touching(model, data, name) == PADS, (name, place, np.degrees(turn))


def test_a_too_heavy_object_slips():
    """Shows that grip force and friction limit the lift: two pads hold 2 x 0.8 x 20 N = 32 N."""
    model, data = load_scene()
    body = model.body("weight")
    scale = 4.0 / body.mass[0]
    body.mass[:], body.inertia[:] = body.mass * scale, body.inertia * scale
    mujoco.mj_setConst(model, data)
    reset(model, data)
    rise, _ = Lift(model, data).run("weight")
    assert rise < 0.5 * LIFT_M


def test_the_cameras_are_where_the_hardware_files_say():
    cameras = build_scene.read("cameras/cameras.json")
    model, data = load_scene()
    data.qpos[:6] = (0.2, 0.3, 1.2, 0.1, 1.0, 0.4)
    mujoco.mj_forward(model, data)
    points, rot = forward(LAYOUT, data.qpos[:6][None])
    aims = {"scene": (np.array(cameras["scene"]["lens_m"]), np.array(cameras["scene"]["aim_m"])),
            "wrist": (check_cameras.wrist_lens(cameras["wrist"], points, rot)[0], points["grasp"][0])}
    ups = {"scene": (0, 0, 1), "wrist": rot[0, :, 0]}
    for name, (lens, aim) in aims.items():
        right, down, ahead = check_cameras.look_at(lens, aim, ups[name])
        np.testing.assert_allclose(data.camera(name).xpos, lens, atol=1e-5)
        np.testing.assert_allclose(data.camera(name).xmat.reshape(3, 3).T, [right, -down, -ahead], atol=1e-5)
        assert np.radians(model.camera(name).fovy[0]) == pytest.approx(cameras["assumed_webcam"]["vfov_rad"], abs=1e-5)
