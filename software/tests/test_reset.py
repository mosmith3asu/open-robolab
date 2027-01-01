"""Resetting the simulated scene while it runs."""

import threading

import mujoco
import numpy as np
import pytest
from robot_contract import example_description

from open_robolab.kinematics import Kinematics
from open_robolab.robot import ArmRequest, ArmState, JointCommand, RobotError, make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.no_physics import NoPhysicsArm
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import PARK_POSE_RAD, load_scene

SETTINGS = load_settings()
KINEMATICS = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
TOOL_DOWN = (0.0, 0.0, 1.0, 0.0)


def physics_arm(**options):
    return PhysicsArm(SETTINGS.arm_description(), **{"real_time": False, **options})


def everything(arm):
    """The complete state of the physics, including what it carries over between steps."""
    data = arm.copy_scene()
    values = np.zeros(mujoco.mj_stateSize(arm.model, mujoco.mjtState.mjSTATE_INTEGRATION))
    mujoco.mj_getState(arm.model, data, values, mujoco.mjtState.mjSTATE_INTEGRATION)
    return np.concatenate([values, data.xpos.ravel(), data.xquat.ravel()])


def send(arm, position_rad, opening_m, velocity_rad_s=0.0):
    count = arm.description.joint_count
    arm.send_command(JointCommand(0.0, position_rad, np.full(count, velocity_rad_s), opening_m))


def hold(arm, seconds):
    """Counts updates. Waiting for a time could take one more or less, because the clock's sums are rounded."""
    for _ in range(round(seconds * arm.description.update_rate_hz)):
        state = arm.next_state()
    return state


def grab_the_weight(arm):
    """Lift the weight a little and stop in the middle of the motion, with the object in the fingers."""
    above, at, lifted = (KINEMATICS.inverse((0.25, 0.0, z), TOOL_DOWN, near=PARK_POSE_RAD) for z in (0.12, 0.04, 0.14))
    for pose, opening_m, seconds in ((above, 0.08, 1.5), (at, 0.08, 1.0), (at, 0.0, 1.0), (lifted, 0.0, 0.3)):
        send(arm, pose, opening_m)
        hold(arm, seconds)
    assert arm.object_poses()["weight"][0][2] > 0.045  # off the desk


def push_around(arm):
    """Sweep the arm through the objects."""
    before = arm.object_poses()
    low = KINEMATICS.inverse((0.25, 0.0, 0.04), TOOL_DOWN, near=PARK_POSE_RAD)
    for turn in (-0.8, 0.8):
        send(arm, [turn, *low[1:]], 0.0)
        hold(arm, 1.5)
    after = arm.object_poses()
    assert max(np.linalg.norm(after[name][0] - before[name][0]) for name in before) > 0.05


def switch_off_and_on(arm):
    arm.request(ArmRequest.SWITCH_OFF)
    hold(arm, 0.5)
    make_ready(arm)


@pytest.mark.parametrize("disturb", [grab_the_weight, push_around, switch_off_and_on])
def test_gives_exactly_the_same_scene_whatever_happened_before(disturb):
    with physics_arm() as arm:
        start = everything(arm)
        make_ready(arm)
        disturb(arm)
        assert not np.array_equal(everything(arm), start)
        state = arm.reset_scene()
        np.testing.assert_array_equal(everything(arm), start)
        np.testing.assert_array_equal(state.position_rad, PARK_POSE_RAD)
        np.testing.assert_array_equal(state.velocity_rad_s, 0.0)
        assert state.finger_opening_m == pytest.approx(0.08)


def test_the_same_commands_after_a_reset_give_exactly_the_same_motion():
    """Nothing hidden may be left over, such as a set position or contact forces."""
    with physics_arm() as arm:
        make_ready(arm)
        ends = []
        for disturb in (hold_still, grab_the_weight, push_around):
            disturb(arm)
            arm.reset_scene()
            grab_the_weight(arm)
            ends.append(everything(arm))
        np.testing.assert_array_equal(ends[1], ends[0])
        np.testing.assert_array_equal(ends[2], ends[0])


def hold_still(arm):
    hold(arm, 0.1)


def test_a_new_program_starts_from_the_same_scene():
    with physics_arm() as first, physics_arm() as second:
        make_ready(first)
        push_around(first)
        first.reset_scene()
        np.testing.assert_array_equal(everything(first), everything(second))


def test_the_arm_stays_ready_and_holds_still():
    with physics_arm() as arm:
        make_ready(arm)
        send(arm, np.add(PARK_POSE_RAD, 0.3), 0.0, velocity_rad_s=0.5)
        before = hold(arm, 0.1)
        assert arm.reset_scene().time_s == before.time_s  # the clock goes on
        after = hold(arm, 1.0)
        assert arm.status().state is ArmState.READY
        np.testing.assert_allclose(after.position_rad, PARK_POSE_RAD, atol=0.001)
        assert after.finger_opening_m == pytest.approx(0.08, abs=0.001)
        for name, (position_m, _) in arm.object_poses().items():
            np.testing.assert_allclose(position_m, load_scene()[1].body(name).xpos, atol=0.001)


def test_a_fault_stays_a_fault():
    with physics_arm() as arm:
        make_ready(arm)
        send(arm, np.add(PARK_POSE_RAD, 0.3), 0.0)
        hold(arm, 0.5)
        arm.simulate_fault("emergency stop pressed")
        state = arm.reset_scene()
        assert arm.status().state is ArmState.FAULT and arm.status().reason == "emergency stop pressed"
        assert not state.position_known
        np.testing.assert_array_equal(state.position_rad, PARK_POSE_RAD)


def test_keeps_the_places_of_another_scene():
    """A demo can place the objects elsewhere in its own model, and a reset goes back to those places."""
    model, _ = load_scene()
    at = model.joint(model.body("green_block").jntadr[0]).qposadr[0]
    model.qpos0[at:at + 2] = 0.20, 0.13
    with physics_arm(model=model) as arm:
        make_ready(arm)
        hold(arm, 0.2)
        arm.reset_scene()
        np.testing.assert_array_equal(arm.object_poses()["green_block"][0][:2], (0.20, 0.13))


def test_without_physics():
    start = np.full(6, 0.2)
    with NoPhysicsArm(example_description(), start, real_time=False) as arm:
        make_ready(arm)
        send(arm, np.full(6, 0.8), 0.05)
        hold(arm, 0.2)
        arm.reset_scene()
        state = hold(arm, 0.2)
        np.testing.assert_array_equal(state.position_rad, start)
        np.testing.assert_array_equal(state.velocity_rad_s, 0.0)
        assert state.finger_opening_m == 0.0
        assert arm.status().state is ArmState.READY


@pytest.mark.parametrize("kind", [PhysicsArm, NoPhysicsArm])
def test_refused_after_closing(kind):
    arm = kind(SETTINGS.arm_description(), real_time=False)
    arm.close()
    with pytest.raises(RobotError):
        arm.reset_scene()


def test_from_another_thread_while_the_simulation_runs():
    """In real time, with the control loop in its own thread, as a demo launcher would do it."""
    with physics_arm(real_time=True) as arm:
        start = everything(arm)
        make_ready(arm)
        steering, stop, times, errors = threading.Event(), threading.Event(), [], []

        def control():
            try:
                while not stop.is_set():
                    if steering.is_set():
                        send(arm, np.add(PARK_POSE_RAD, 0.3), 0.0)
                    times.append(arm.next_state().time_s)
            except Exception as error:
                errors.append(error)

        loop = threading.Thread(target=control)
        loop.start()
        try:
            for _ in range(5):
                steering.set()
                stop.wait(0.3)
                assert np.abs(arm.latest_state().position_rad - PARK_POSE_RAD).max() > 0.05
                steering.clear()
                stop.wait(0.05)  # the loop has sent its last command by now
                with arm._lock:  # so that no update comes between the reset and the look at it
                    arm.reset_scene()
                    np.testing.assert_array_equal(everything(arm), start)
                stop.wait(0.1)
                np.testing.assert_allclose(arm.latest_state().position_rad, PARK_POSE_RAD, atol=0.001)
        finally:
            stop.set()
            loop.join()
        assert not errors
        assert np.all(np.diff(times) > 0)
