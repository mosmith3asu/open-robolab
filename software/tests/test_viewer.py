"""The viewer shows what the arm reports, and never moves it. A web browser isn't needed here."""

import time
import urllib.request
from dataclasses import replace

import mujoco
import numpy as np
import pytest

from open_robolab.kinematics import Kinematics
from open_robolab.robot import ArmState, ArmStatus, JointState, JointStatus, RobotError
from open_robolab.settings import load_settings
from open_robolab.sim.scene import load_scene
from open_robolab.viewer import EXAMPLE_PACE_RAD_S, EXAMPLE_REACH_RAD, Viewer, example_target_rad, main

SETTINGS = load_settings()


class ReadOnlyArm:
    """Has only the calls that the viewer may use. Any other fails."""

    def __init__(self, position_rad=(0,) * 6, state=ArmState.READY, reason="", opening_m=0.05):
        self.description = SETTINGS.arm_description()
        self.position_rad, self.state, self.reason, self.opening_m = position_rad, state, reason, opening_m
        self.closed = False
        self.reads = 0

    def latest_state(self):
        if self.closed:
            raise RobotError("the connection to the arm is closed")
        self.reads += 1
        return JointState(0.0, self.position_rad, np.zeros(6), self.opening_m,
                          position_known=self.state is ArmState.READY, finger_opening_measured=False)

    def status(self):
        return ArmStatus(0.0, self.state, self.reason, (JointStatus(self.state),) * 6)


def wait_for(condition, timeout_s=5.0):
    end_s = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < end_s, "the viewer didn't show it in time"
        time.sleep(0.01)


def wait_for_new_picture(arm):
    reads = arm.reads
    wait_for(lambda: arm.reads >= reads + 3)


def rotate(quaternion, vector):
    result = np.zeros(3)
    mujoco.mju_rotVecQuat(result, np.array(vector, dtype=float), np.array(quaternion, dtype=float))
    return result


def test_shows_the_designed_arm_and_not_its_simple_shapes():
    with Viewer(ReadOnlyArm(), SETTINGS, port=0) as viewer:
        names = {shape.name.split("/")[-1] for shape in viewer._arm_shapes}
    assert {"look_forearm", "look_upper-arm"} <= names and "forearm" not in names


def test_shows_the_arm_where_the_kinematics_puts_it():
    kinematics = Kinematics(SETTINGS.arm)
    arm = ReadOnlyArm()
    grasp_m = [0, 0, sum(SETTINGS.arm["lengths_m"][part] for part in ("wrist_to_flange", "flange_to_grasp"))]
    with Viewer(arm, SETTINGS) as viewer:
        last_link = viewer._links[viewer._model.body("link6").id]
        for q in np.random.default_rng(0).uniform(kinematics.lower_rad, kinematics.upper_rad, (10, 6)):
            arm.position_rad = q
            wait_for_new_picture(arm)
            shown = last_link.position + rotate(last_link.wxyz, grasp_m)
            assert shown == pytest.approx(kinematics.forward(q)[0], abs=1e-6)


def test_shows_the_gripper_opening():
    arm = ReadOnlyArm()
    with Viewer(arm, SETTINGS) as viewer:
        fingers = [viewer._links[viewer._model.body(f"{side}_finger").id] for side in ("left", "right")]
        for opening_m in (0.0, 0.03, 0.08):
            arm.opening_m = opening_m
            wait_for_new_picture(arm)
            assert np.linalg.norm(fingers[0].position - fingers[1].position) == pytest.approx(opening_m, abs=1e-6)


def test_shows_live_numbers():
    arm = ReadOnlyArm(position_rad=(0.5, 0, 0, 0, 0, -1.25))
    with Viewer(arm, SETTINGS) as viewer:
        wait_for(lambda: "| J1 | 0.500 | 28.6 |" in viewer._readings.content)
        assert "| J6 | -1.250 | -71.6 |" in viewer._readings.content
        assert "50 mm (commanded, not measured)" in viewer._readings.content
        arm.position_rad = (0.6, 0, 0, 0, 0, 0)
        wait_for(lambda: "| J1 | 0.600 |" in viewer._readings.content)


def test_unknown_angles_dont_look_real():
    arm = ReadOnlyArm(state=ArmState.FAULT, reason="emergency stop pressed")
    with Viewer(arm, SETTINGS) as viewer:
        wait_for(lambda: "emergency stop pressed" in viewer._readings.content)
        assert "| J1 | - | - |" in viewer._readings.content
        assert all(shape.opacity for shape in viewer._arm_shapes)
        arm.state, arm.reason = ArmState.READY, ""
        wait_for(lambda: "| J1 | 0.000 |" in viewer._readings.content)
        assert all(shape.opacity is None for shape in viewer._arm_shapes)


def test_a_closed_arm_doesnt_look_live():
    arm = ReadOnlyArm()
    with Viewer(arm, SETTINGS) as viewer:
        wait_for_new_picture(arm)
        arm.closed = True
        wait_for(lambda: "Stopped" in viewer._readings.content)
        wait_for(lambda: all(shape.opacity for shape in viewer._arm_shapes))


def test_shows_only_the_objects_it_is_given():
    arm = ReadOnlyArm()
    objects = {}
    with Viewer(arm, SETTINGS, get_objects=lambda: dict(objects)) as viewer:
        block = viewer._objects["green_block"]
        wait_for_new_picture(arm)
        assert not any(frame.visible for frame in viewer._objects.values())

        _, data = load_scene()
        objects["green_block"] = data.body("green_block").xpos, data.body("green_block").xquat
        wait_for(lambda: block.visible)
        assert block.position == pytest.approx([0.22, 0.1, 0.02])
        assert not viewer._objects["weight"].visible

        objects.clear()
        wait_for(lambda: not block.visible)


def test_works_without_a_gripper():
    arm = ReadOnlyArm(opening_m=0.0)
    arm.description = replace(arm.description, max_finger_opening_m=0.0)
    with Viewer(arm, SETTINGS) as viewer:
        wait_for(lambda: "| J1 |" in viewer._readings.content)
        assert "Gripper" not in viewer._readings.content


def test_two_viewers_get_their_own_address():
    with Viewer(ReadOnlyArm(), SETTINGS) as first, Viewer(ReadOnlyArm(), SETTINGS) as second:
        assert first.url != second.url
        for viewer in (first, second):
            assert urllib.request.urlopen(viewer.url, timeout=5).status == 200


def test_the_example_stays_clear_and_inside_the_limits():
    description = SETTINGS.arm_description()
    model, data = load_scene()
    objects = {model.body(name).id for name in ("green_block", "blue_cylinder", "weight")}
    assert np.all(EXAMPLE_REACH_RAD * EXAMPLE_PACE_RAD_S < description.max_velocity_rad_s)
    for time_s in np.arange(0, 300, 0.1):
        q = example_target_rad(description, time_s)
        assert np.all((q >= description.min_position_rad) & (q <= description.max_position_rad))
        data.qpos[:6] = q
        for finger in ("left_finger", "right_finger"):
            data.joint(finger).qpos[0] = SETTINGS.max_finger_opening_m / 2
        mujoco.mj_fwdPosition(model, data)
        touching = [set(model.geom_bodyid[[c.geom1, c.geom2]]) for c in data.contact]
        assert all(pair & objects for pair in touching), f"touches something at {time_s:.1f} s"


def test_the_example_runs(capsys):
    assert main(["--no-browser", "--seconds", "0.5"]) == 0
    assert "http://" in capsys.readouterr().out
    assert "missing.json" in main(["missing.json"])


def test_marks_the_spot_below_the_grasp_point_for_steering():
    kinematics, arm = Kinematics(SETTINGS.arm), ReadOnlyArm((0.4, 0.3, 1.5, 0.2, 1.0, 0.1))
    with Viewer(arm, SETTINGS, for_steering=True) as viewer:
        wait_for_new_picture(arm)
        line, spot = viewer._aim
        grasp = kinematics.forward(arm.position_rad)[0]
        assert line.points[0] == pytest.approx(np.array([grasp, [*grasp[:2], 0]]), abs=1e-5)
        assert spot.position == pytest.approx([*grasp[:2], 0], abs=1e-6)
    with Viewer(arm, SETTINGS) as viewer:
        assert viewer._aim is None
