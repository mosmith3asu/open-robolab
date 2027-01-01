"""Motion control: whatever the target, the arm stays inside its limits and touches nothing."""

import itertools
import math
import os
import time

import numpy as np
import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"  # no window

from test_arm_model import loaded_arm
from test_gamepad_input import VirtualGamepad

from open_robolab.collisions import CollisionCheck
from open_robolab.gamepad_input import GamepadInput
from open_robolab.kinematics import Kinematics
from open_robolab.motion_control import (
    APPROACH_PACE, BLOCKED_S, GIVE_UP_S, RAMP_TIME_S, TARGET_TIMEOUT_S, MotionControl, MotionState, main,
)
from open_robolab.motion_target import GripperPose, GripperVelocity, JointTarget
from open_robolab.robot import ArmRequest, NotReadyError, make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.no_physics import NoPhysicsArm
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import load_scene

SETTINGS = load_settings()
ARM = SETTINGS.arm_description()
KINEMATICS = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
TOOL_DOWN = (0.0, 0.0, 1.0, 0.0)
START = KINEMATICS.inverse((0.22, 0.0, 0.10), TOOL_DOWN)
UPDATE_S = 0.005


class StiffArm(NoPhysicsArm):
    """Can be blocked, as if someone held it."""

    blocked = False

    def _move(self, step_s):
        if not self.blocked:
            super()._move(step_s)


class Drive:
    """An arm and its motion control, one update at a time."""

    def __init__(self, arm=None, start=START):
        self.arm = arm or StiffArm(ARM, start, real_time=False)
        make_ready(self.arm)
        self.motion = MotionControl(self.arm, SETTINGS)
        self.commands = [self.arm.latest_state().position_rad]
        send = self.arm._send_command

        def note(command):
            self.commands.append(command.position_rad)
            send(command)

        self.arm._send_command = note

    @property
    def time_s(self):
        return self.arm.latest_state().time_s

    @property
    def tool_m(self):
        return KINEMATICS.forward(self.arm.latest_state().position_rad)[0]

    def velocity(self, linear=(0, 0, 0), angular=(0, 0, 0), opening=0.04, sender="test"):
        return GripperVelocity(self.time_s, sender, tuple(linear), tuple(angular), opening)

    def joints(self, position, sender="test", **options):
        return JointTarget(self.time_s, sender, tuple(position), 0.04, **options)

    def pose(self, position, quaternion=TOOL_DOWN, sender="test", **options):
        return GripperPose(self.time_s, sender, tuple(position), tuple(quaternion), 0.04, **options)

    def steer(self, make_target, seconds):
        """Renew the target 50 times a second. Returns the states on the way."""
        states = []
        for i in range(round(seconds / UPDATE_S)):
            if i % 4 == 0:
                self.motion.send(make_target())
            states.append(self.motion.update().state)
        return states

    def wait(self, seconds):
        for _ in range(round(seconds / UPDATE_S)):
            status = self.motion.update()
        return status

    def tool_speeds(self):
        points = KINEMATICS.points(np.array(self.commands))[0]
        return np.max([np.linalg.norm(np.diff(at, axis=0), axis=1) for at in points.values()], axis=0) / UPDATE_S

    def check_commands(self):
        """The limits, on every command since the start."""
        positions = np.array(self.commands)
        speeds = np.diff(positions, axis=0) / UPDATE_S
        assert (positions >= ARM.min_position_rad).all() and (positions <= ARM.max_position_rad).all()
        assert np.abs(speeds / ARM.max_velocity_rad_s).max() <= 1 + 1e-9
        ramp = ARM.max_velocity_rad_s / RAMP_TIME_S * UPDATE_S
        assert np.abs(np.diff(speeds, axis=0) / ramp).max() <= 1.5 + 1e-6
        assert self.tool_speeds().max() <= SETTINGS.tool_speed_limit_m_s + 1e-9


@pytest.fixture
def drive():
    return Drive()


# --- Limits -------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["no physics", "physics"])
def test_wild_targets_never_break_a_limit_or_touch_anything(kind):
    """Random targets of all kinds, many through the desk, the arm or out of reach."""
    arm = (StiffArm(ARM, START, real_time=False) if kind == "no physics"
           else PhysicsArm(ARM, load_scene(desk=None)[0], START, real_time=False))  # objects could block it
    drive, check, rng = Drive(arm), CollisionCheck(SETTINGS), np.random.default_rng(4)
    reasons = set()
    for _ in range(30):
        goal = rng.uniform(ARM.min_position_rad, ARM.max_position_rad)
        linear, angular = rng.normal(size=(2, 3)) * [[0.2], [1.0]]
        angular *= rng.integers(2)
        opening = rng.uniform(0, ARM.max_finger_opening_m)
        make_target = [
            lambda: drive.velocity(linear, angular, opening),
            lambda: drive.velocity(linear, angular, opening),
            lambda: drive.joints(goal),
            lambda: drive.pose(*KINEMATICS.forward(goal)),
        ][rng.integers(4)]
        for i in range(rng.integers(40, 240)):
            if i % 4 == 0:
                drive.motion.send(make_target())
            status = drive.motion.update()
            assert not status.needs_resume, status.reason
            reasons.add(status.reason)
            state = arm.latest_state()
            close = check.pose(state.position_rad, state.finger_opening_m)
            assert close is None or close.gap_m > 0, close
    drive.check_commands()
    assert len(reasons) > 5  # it did run into many limits


def test_pushing_into_the_desk_stops_just_above_it(drive):
    drive.steer(lambda: drive.velocity((0, 0, -0.2)), 2.0)
    assert drive.motion.status().state is MotionState.SLOWED
    assert "desk" in drive.motion.status().reason
    assert 0.008 < drive.tool_m[2] < 0.010  # the fingers reach 8 mm past the grasp point
    before = drive.tool_m[2]
    drive.steer(lambda: drive.velocity((0, 0, 0.2)), 0.5)  # and it can leave again
    assert drive.tool_m[2] > before + 0.05
    drive.check_commands()


def test_fingers_do_not_open_into_something():
    """Beside the base, fingers that point at it have no room to open."""
    check = CollisionCheck(SETTINGS)
    for y, angle in itertools.product((0, 0.05, 0.1), np.linspace(-2, 2, 81)):
        q = KINEMATICS.inverse((0.15, y, 0.010), (0, math.sin(angle / 2), math.cos(angle / 2), 0), START)
        if q is not None and check.pose(q, 0.0) is None and check.pose(q, 0.08) is not None:
            break
    else:
        pytest.fail("found no such pose")
    drive = Drive(start=q)
    drive.steer(lambda: drive.velocity(opening=0.0), 1.0)
    drive.steer(lambda: drive.velocity(opening=0.08), 1.5)
    state = drive.arm.latest_state()
    assert 0.02 < state.finger_opening_m < 0.08
    assert check.pose(state.position_rad, state.finger_opening_m) is None
    drive.wait(0.5)
    here = tuple(drive.motion._position)
    drive.motion.send(JointTarget(drive.time_s, "test", here, 0.08, once=True))
    drive.wait(GIVE_UP_S + 1)
    assert drive.motion.status().state is MotionState.STOPPED and "no room" in drive.motion.status().reason


# --- Following ----------------------------------------------------------------

def test_velocity_moves_straight_and_smoothly(drive):
    start = drive.tool_m
    drive.steer(lambda: drive.velocity((0, 0.2, 0)), 0.6)
    drive.steer(lambda: drive.velocity(), 0.5)
    moved, quaternion = drive.tool_m - start, KINEMATICS.forward(drive.commands[-1])[1]
    assert moved[1] == pytest.approx(0.2 * 0.6, abs=0.005)
    np.testing.assert_allclose(moved[[0, 2]], 0, atol=1e-6)
    np.testing.assert_allclose(np.abs(quaternion), TOOL_DOWN, atol=1e-6)
    # 1 m/s2, as in the load calculation
    assert np.abs(np.diff(drive.tool_speeds())).max() / UPDATE_S < 1.05
    assert drive.motion.status().state is MotionState.HOLDING


def test_turning_keeps_the_grasp_point_in_place(drive):
    start = drive.tool_m
    drive.steer(lambda: drive.velocity(angular=(0, 0, 1.0)), 0.8)
    np.testing.assert_allclose(drive.tool_m, start, atol=1e-6)
    assert abs(drive.commands[-1][5] - drive.commands[0][5]) > 0.5


def test_single_moves_arrive(drive):
    goal = (0.20, 0.10, 0.05)
    drive.motion.send(drive.pose(goal, once=True))
    assert drive.wait(0.5).state is MotionState.MOVING
    assert drive.wait(1.5).state is MotionState.ARRIVED
    assert drive.motion.status().sender == "test"
    np.testing.assert_allclose(drive.tool_m, goal, atol=0.001)
    drive.motion.send(drive.joints(START, once=True))
    assert drive.wait(2.0).state is MotionState.ARRIVED
    np.testing.assert_allclose(drive.arm.latest_state().position_rad, START, atol=0.01)
    drive.check_commands()


def test_a_single_move_waits_for_the_fingers():
    drive = Drive(StiffArm(ARM, START, real_time=False))
    drive.steer(lambda: drive.velocity(opening=0.0), 1.5)
    drive.wait(0.5)
    drive.motion.send(drive.joints(START, once=True))  # the arm is there already, but the fingers aren't
    drive.wait(0.2)
    assert drive.motion.status().state is MotionState.MOVING
    drive.wait(0.4)
    assert drive.motion.status().state is MotionState.ARRIVED
    assert drive.arm.latest_state().finger_opening_m == pytest.approx(0.04, abs=0.001)


def test_a_single_move_that_cannot_go_on_ends(drive):
    drive.motion.send(drive.pose((0.22, 0, -0.10), once=True))
    status = drive.wait(1.5 + GIVE_UP_S)
    assert status.state is MotionState.STOPPED and "desk" in status.reason and not status.needs_resume
    assert drive.motion.send(drive.velocity(sender="another"))  # nobody is in command now


def test_steered_joint_angles_are_followed(drive):
    """Like a leader arm that swings back and forth by 30 degrees."""
    began, behind = drive.time_s, []
    for i in range(1200):
        goal = START + np.array([0.26 * math.sin(1.5 * (drive.time_s - began)), 0, 0, 0, 0, 0])
        if i % 2 == 0:
            assert drive.motion.send(drive.joints(goal, largest_base_lag_rad=math.radians(20)))
        assert not drive.motion.update().needs_resume
        behind.append(abs(goal[0] - drive.arm.latest_state().position_rad[0]))
    assert max(behind) < math.radians(5)
    drive.check_commands()


# --- Safety rules -------------------------------------------------------------

def test_a_missing_target_stops_the_arm(drive):
    drive.steer(lambda: drive.velocity((0, 0.2, 0)), 0.5)
    drive.wait(TARGET_TIMEOUT_S - 0.03)
    assert drive.motion.status().state is MotionState.MOVING
    status = drive.wait(0.05)
    assert status.state is MotionState.HOLDING and "no new target from test" in status.reason
    drive.wait(RAMP_TIME_S)
    rest = drive.commands[-1]
    drive.wait(0.5)
    np.testing.assert_array_equal(drive.commands[-1], rest)
    drive.steer(lambda: drive.velocity((0, -0.2, 0)), 0.5)  # new targets count at once
    assert np.abs(drive.commands[-1] - rest).max() > 0.1


@pytest.mark.parametrize("error_s", [-1000.0, 1000.0])
def test_a_wrong_clock_cannot_keep_a_target_alive(drive, error_s):
    target = drive.velocity((0, 0.2, 0))
    drive.motion.send(GripperVelocity(target.time_s + error_s, *list(vars(target).values())[1:]))
    drive.wait(TARGET_TIMEOUT_S + RAMP_TIME_S + 0.05)
    rest = drive.commands[-1]
    drive.wait(0.2)
    np.testing.assert_array_equal(drive.commands[-1], rest)


@pytest.mark.parametrize("kind", ["joints", "pose"])
def test_a_steered_target_that_starts_far_away_is_approached_slowly(drive, kind):
    far = KINEMATICS.inverse((0.22, 0.12, 0.10), TOOL_DOWN, START)
    make_target = (lambda: drive.joints(far)) if kind == "joints" else (lambda: drive.pose((0.22, 0.12, 0.10)))
    drive.steer(make_target, 1.0)
    assert "approaches slowly" in drive.motion.status().reason
    slow = APPROACH_PACE * SETTINGS.tool_speed_limit_m_s
    assert 0.5 * slow < drive.tool_speeds().max() < 1.4 * slow
    drive.steer(make_target, 4.0)
    np.testing.assert_allclose(drive.tool_m, (0.22, 0.12, 0.10), atol=0.002)
    # Caught up, so it now follows at full speed
    count = len(drive.commands)
    start_s = drive.time_s
    drive.steer(lambda: drive.pose((0.22, 0.12 - 0.2 * (drive.time_s - start_s), 0.10)) if kind == "pose"
                else drive.joints(far - [0.8 * (drive.time_s - start_s), 0, 0, 0, 0, 0]), 0.8)
    assert drive.tool_speeds()[count:].max() > 0.15
    # A jump starts over
    drive.steer(make_target, 0.3)
    assert "approaches slowly" in drive.motion.status().reason


def test_leader_arm_stop(drive):
    """The arm must stay within 20 degrees of the leader arm's base turn. The leader arm comes later."""
    limit = math.radians(20)
    turned = START + [math.radians(25), 0, 0, 0, 0, 0]
    drive.steer(lambda: drive.joints(turned, largest_base_lag_rad=limit), 0.5)
    np.testing.assert_allclose(drive.commands[-1], START, atol=1e-9)  # waits for the leader
    assert "25 degrees" in drive.motion.status().reason and not drive.motion.status().needs_resume
    drive.steer(lambda: drive.joints(START, largest_base_lag_rad=limit), 0.2)
    began = drive.time_s
    states = drive.steer(lambda: drive.joints(START + [3.0 * (drive.time_s - began), 0, 0, 0, 0, 0],
                                              largest_base_lag_rad=limit), 0.6)
    assert states[-1] is MotionState.STOPPED and drive.motion.status().needs_resume
    assert not drive.motion.send(drive.velocity((0, 0.2, 0)))


def test_stop_drops_the_target_until_resume(drive):
    drive.motion.send(drive.joints(START + [0.8, 0, 0, 0, 0, 0], once=True))
    drive.wait(0.3)
    drive.motion.stop("someone asked")
    status = drive.wait(RAMP_TIME_S + 0.02)
    assert (status.state, status.reason, status.needs_resume) == (MotionState.STOPPED, "someone asked", True)
    rest = drive.commands[-1]
    assert not drive.motion.send(drive.velocity((0, 0.2, 0)))
    drive.motion.resume()
    assert drive.wait(0.5).state is MotionState.HOLDING
    np.testing.assert_array_equal(drive.commands[-1], rest)
    assert drive.motion.send(drive.velocity((0, 0.2, 0)))


def test_a_reset_drops_the_target():
    drive = Drive(PhysicsArm(ARM, start_rad=START, real_time=False))
    drive.steer(lambda: drive.velocity(opening=0.0), 1.0)
    drive.wait(TARGET_TIMEOUT_S)
    drive.motion.send(drive.joints(START + [0.8, 0, 0.2, 0, 0, 0], once=True))
    drive.wait(0.5)
    drive.motion.reset(drive.arm.reset_scene)
    np.testing.assert_allclose(drive.arm.latest_state().position_rad, START, atol=1e-9)
    assert drive.wait(1.0).state is MotionState.HOLDING
    np.testing.assert_allclose(drive.arm.latest_state().position_rad, START, atol=0.003)
    assert drive.arm.latest_state().finger_opening_m > 0.075  # open, as at the start


def test_after_an_emergency_stop_it_waits_for_resume():
    drive = Drive(PhysicsArm(ARM, start_rad=START, real_time=False))
    drive.steer(lambda: drive.velocity((0, 0.1, 0)), 0.3)
    drive.arm.simulate_fault("emergency stop pressed")
    status = drive.wait(0.5)
    assert status.needs_resume and "emergency stop pressed" in status.reason
    drive.arm.request(ArmRequest.CLEAR_FAULT)
    make_ready(drive.arm)
    where = drive.arm.latest_state().position_rad  # it sank a little
    assert drive.wait(0.3).needs_resume
    drive.motion.resume()
    drive.wait(0.3)
    np.testing.assert_allclose(drive.arm.latest_state().position_rad, where, atol=0.003)
    assert drive.motion.send(drive.velocity())


def test_a_blocked_arm_stops_pushing(drive):
    drive.steer(lambda: drive.velocity((0, 0.2, 0)), 0.3)
    drive.arm.blocked = True
    drive.steer(lambda: drive.velocity((0, 0.2, 0)), BLOCKED_S + 1.0)
    assert drive.motion.status().needs_resume and "blocked" in drive.motion.status().reason
    np.testing.assert_allclose(drive.commands[-1], drive.arm.latest_state().position_rad, atol=1e-9)


def test_one_sender_at_a_time(drive):
    assert drive.motion.send(drive.velocity((0, 0.1, 0), sender="first"))
    drive.wait(0.1)
    assert not drive.motion.send(drive.velocity((0, -0.1, 0), sender="second"))
    assert drive.motion.status().sender == "first"
    drive.wait(TARGET_TIMEOUT_S)
    assert drive.motion.send(drive.velocity((0, -0.1, 0), sender="second"))


def test_full_payload_at_full_speed_is_not_slowed():
    """0.5 kg, near the base where the elbow is weakest."""
    model, _ = loaded_arm()
    drive = Drive(PhysicsArm(ARM, model, KINEMATICS.inverse((0.17, 0, 0.05), TOOL_DOWN), real_time=False))
    drive.wait(0.3)
    count = len(drive.commands)
    states = drive.steer(lambda: drive.velocity((0, 0, 0.24)), 0.6)
    assert drive.tool_speeds()[count:].max() > 0.23
    assert MotionState.STOPPED not in states and "keep up" not in drive.motion.status().reason


# --- Starting and using it ----------------------------------------------------

def test_needs_a_ready_arm():
    with pytest.raises(NotReadyError):
        MotionControl(NoPhysicsArm(ARM, START, real_time=False), SETTINGS)


def test_an_arm_outside_its_limits_is_not_moved(drive):
    drive.arm._position = START + [0, 0, 0, 0, 0, 3.0]
    motion = MotionControl(drive.arm, SETTINGS)
    motion.resume()
    count = len(drive.commands)
    assert "J6 is outside" in motion.update().reason and motion.status().needs_resume
    assert len(drive.commands) == count


@pytest.mark.parametrize("change", [{"linear_m_s": (0, math.nan, 0)}, {"linear_m_s": (0, 0)},
                                    {"finger_opening_m": math.inf}])
def test_broken_targets_are_an_error(drive, change):
    values = {**vars(drive.velocity()), **change}
    with pytest.raises(ValueError):
        drive.motion.send(GripperVelocity(**values))
    with pytest.raises(ValueError):
        drive.motion.send(drive.joints(START[:5]))
    with pytest.raises(ValueError):
        drive.motion.send(drive.pose((0, 0, 0), (2, 0, 0, 0)))


def test_runs_in_its_own_thread_and_slows_down_at_the_end():
    with PhysicsArm(ARM, start_rad=START) as arm:
        make_ready(arm)
        with MotionControl(arm, SETTINGS) as motion:
            end_s = time.perf_counter() + 0.6
            while time.perf_counter() < end_s:
                assert motion.send(GripperVelocity(time.perf_counter(), "test", (0, 0.2, 0), (0, 0, 0), 0.04))
                time.sleep(0.02)
        assert KINEMATICS.forward(arm.latest_state().position_rad)[0][1] > 0.05
        assert not motion._velocity.any()
        assert motion.status().needs_resume


def test_an_error_in_the_thread_is_not_lost(drive):
    def fail():
        raise RuntimeError("cable pulled")

    with pytest.raises(RuntimeError, match="cable pulled"), drive.motion as motion:
        drive.arm.next_state = fail
        time.sleep(0.05)
        assert "cable pulled" in motion.status().reason


def test_a_gamepad_moves_the_arm(drive):
    with GamepadInput(ARM.max_finger_opening_m, finger_opening_m=0.04) as operator:
        pad = VirtualGamepad()
        pad.press("left stick up")
        start = drive.tool_m
        for _ in range(25):
            asked = operator.read()  # its clock is the computer's, but this simulation has its own
            drive.motion.send(drive.velocity(asked.linear_m_s, asked.angular_rad_s, asked.finger_opening_m))
            drive.wait(0.02)
        pad.unplug()
    assert drive.tool_m[0] - start[0] > 0.05
    np.testing.assert_allclose((drive.tool_m - start)[1:], 0, atol=1e-6)


def test_the_command_runs(capsys):
    assert main(["--seconds", "1", "--no-browser"]) == 0
    assert "http://127.0.0.1" in capsys.readouterr().out
