"""Tests that every arm behind the robot interface has to pass.

To test a new arm, subclass `RobotArmContract` in a test file and fill in the three methods. The
tests drive the arm as a demo would, and never check which arm it is.
"""

import math

import numpy as np
import pytest

from open_robolab.robot import (
    ArmDescription,
    ArmRequest,
    ArmState,
    CommandRefusedError,
    JointCommand,
    NotReadyError,
    RequestRefusedError,
    RobotError,
    make_ready,
)

# Allowed difference between commanded and reached. Wide enough for a simulated or real arm that
# isn't perfect. These are not accuracy targets.
POSITION_TOLERANCE_RAD = 0.02
OPENING_TOLERANCE_M = 0.002


def example_description(joint_count=6):
    """Made-up limits, not those of the real arm. The joints differ, to catch mixed-up orders."""
    index = np.arange(joint_count)
    return ArmDescription(
        joint_names=[f"J{i + 1}" for i in index],
        min_position_rad=-1.0 - 0.1 * index,
        max_position_rad=1.5 + 0.1 * index,
        max_velocity_rad_s=1.0 + 0.1 * index,
        max_finger_opening_m=0.08,
    )


def wait_for(arm, state, limit_s=20.0):
    start_s = arm.next_state().time_s
    while arm.status().state is not state:
        assert arm.next_state().time_s - start_s < limit_s, f"never got to {state}"


def go_to(arm, position_rad, opening_m, limit_s=10.0):
    """Send one command and wait. The speed limits are left to the arm."""
    state = arm.next_state()
    start_s = state.time_s
    arm.send_command(JointCommand(state.time_s, position_rad, np.zeros(len(position_rad)), opening_m))
    while True:
        state = arm.next_state()
        close = np.all(np.abs(state.position_rad - position_rad) < POSITION_TOLERANCE_RAD)
        if close and abs(state.finger_opening_m - opening_m) < OPENING_TOLERANCE_M:
            return state
        assert state.time_s - start_s < limit_s, f"stuck at {state.position_rad}, wanted {position_rad}"


def hold(arm, seconds):
    end_s = arm.next_state().time_s + seconds
    while (state := arm.next_state()).time_s < end_s:
        pass
    return state


class RobotArmContract:
    def make_arm(self):
        raise NotImplementedError

    def cause_fault(self, arm):
        """Make something go wrong, such as cutting the power."""
        raise NotImplementedError

    def repair(self, arm):
        """Undo `cause_fault`, without telling the interface."""

    @pytest.fixture
    def arm(self):
        with self.make_arm() as arm:
            yield arm

    @pytest.fixture
    def ready(self, arm):
        make_ready(arm)
        return arm

    def command(self, arm, **changes):
        n = arm.description.joint_count
        values = {"time_s": arm.latest_state().time_s, "position_rad": np.full(n, 0.1),
                  "velocity_rad_s": np.zeros(n), "finger_opening_m": 0.0}
        return JointCommand(**{**values, **changes})

    # Starting up

    def test_starts_off_and_refuses_commands(self, arm):
        assert arm.status().state is ArmState.OFF
        assert not arm.next_state().position_known
        with pytest.raises(NotReadyError):
            arm.send_command(self.command(arm))

    def test_start_up_order(self, arm):
        with pytest.raises(RequestRefusedError):
            arm.request(ArmRequest.HOME)
        arm.request(ArmRequest.SWITCH_ON)
        wait_for(arm, ArmState.ON)
        assert not arm.latest_state().position_known
        with pytest.raises(NotReadyError):
            arm.send_command(self.command(arm))
        arm.request(ArmRequest.HOME)
        wait_for(arm, ArmState.READY)
        assert arm.next_state().position_known

    # Readings

    def test_readings_have_the_agreed_form(self, ready):
        n = ready.description.joint_count
        times = []
        for _ in range(20):
            state = ready.next_state()
            times.append(state.time_s)
            assert state.position_rad.shape == state.velocity_rad_s.shape == (n,)
            assert np.all(np.isfinite(state.position_rad)) and np.all(np.isfinite(state.velocity_rad_s))
            assert isinstance(state.finger_opening_measured, bool)
        assert np.all(np.diff(times) > 0)
        assert len(ready.status().joints) == n
        with pytest.raises(ValueError):
            state.position_rad[0] = 1.0

    # Moving

    def test_each_joint_moves_alone_and_in_the_right_order(self, ready):
        n = ready.description.joint_count
        for joint in range(n):
            target = np.zeros(n)
            target[joint] = 0.2 + 0.05 * joint
            go_to(ready, target, 0.0)

    def test_fingers_open_and_close(self, ready):
        n = ready.description.joint_count
        go_to(ready, np.zeros(n), ready.description.max_finger_opening_m)
        go_to(ready, np.zeros(n), 0.0)

    def test_a_far_target_is_reached_within_the_speed_limit(self, ready):
        low, high = ready.description.min_position_rad, ready.description.max_position_rad
        start = go_to(ready, 0.9 * low, 0.0)
        end = go_to(ready, 0.9 * high, 0.0)
        travel = np.abs(end.position_rad - start.position_rad)
        fastest_s = np.max((travel - 2 * POSITION_TOLERANCE_RAD) / ready.description.max_velocity_rad_s)
        assert end.time_s - start.time_s >= 0.95 * fastest_s

    def test_follows_a_smooth_motion(self, ready):
        n = ready.description.joint_count
        start = go_to(ready, np.zeros(n), 0.0)
        while (t := ready.latest_state().time_s - start.time_s) < 1.0:
            position = 0.1 * (1 - math.cos(2 * math.pi * t))
            speed = 0.2 * math.pi * math.sin(2 * math.pi * t)
            ready.send_command(self.command(ready, position_rad=np.full(n, position),
                                            velocity_rad_s=np.full(n, speed)))
            # 0.63 rad/s for 0.1 s: allows a delay of 20 updates
            assert np.all(np.abs(ready.next_state().position_rad - position) < 0.063)

    def test_holds_the_last_position_when_commands_stop(self, ready):
        n = ready.description.joint_count
        target = np.full(n, 0.3)
        # A velocity in the last command must not carry the arm past its position
        ready.send_command(self.command(ready, position_rad=target, velocity_rad_s=np.full(n, 0.5)))
        state = hold(ready, 1.5)
        assert ready.status().state is ArmState.READY
        np.testing.assert_allclose(state.position_rad, target, atol=POSITION_TOLERANCE_RAD)

    # Refusing

    def test_refuses_commands_outside_the_limits(self, ready):
        arm, n = ready.description, ready.description.joint_count
        go_to(ready, np.zeros(n), 0.0)
        last = n - 1
        too_far, too_low, too_fast, not_a_number = (np.zeros(n) for _ in range(4))
        too_far[last] = arm.max_position_rad[last] + 0.01
        too_low[0] = arm.min_position_rad[0] - 0.01
        too_fast[last] = -arm.max_velocity_rad_s[last] - 0.01
        not_a_number[0] = math.nan
        for bad in (
            {"position_rad": too_far}, {"position_rad": too_low}, {"position_rad": not_a_number},
            {"velocity_rad_s": too_fast}, {"velocity_rad_s": not_a_number},
            {"position_rad": np.zeros(n + 1)}, {"velocity_rad_s": np.zeros(n - 1)},
            {"finger_opening_m": -0.01}, {"finger_opening_m": arm.max_finger_opening_m + 0.01},
            {"finger_opening_m": math.nan},
        ):
            with pytest.raises(CommandRefusedError):
                ready.send_command(self.command(ready, **bad))
        state = hold(ready, 0.3)
        np.testing.assert_allclose(state.position_rad, 0.0, atol=POSITION_TOLERANCE_RAD)

    # Stopping

    def test_switching_off(self, ready):
        ready.request(ArmRequest.SWITCH_OFF)
        wait_for(ready, ArmState.OFF)
        assert not ready.next_state().position_known
        make_ready(ready)

    def test_a_fault_stops_the_arm_until_a_new_start(self, ready):
        n = ready.description.joint_count
        go_to(ready, np.zeros(n), 0.0)
        ready.send_command(self.command(ready, position_rad=np.full(n, 0.9)))
        ready.next_state()
        self.cause_fault(ready)
        wait_for(ready, ArmState.FAULT)
        assert ready.status().reason
        assert not ready.next_state().position_known  # readings keep coming
        with pytest.raises(NotReadyError):
            ready.send_command(self.command(ready))
        with pytest.raises(RequestRefusedError):
            ready.request(ArmRequest.SWITCH_ON)
        with pytest.raises(RobotError):
            make_ready(ready)

        self.repair(ready)
        ready.request(ArmRequest.CLEAR_FAULT)
        wait_for(ready, ArmState.OFF)
        before = make_ready(ready)
        after = hold(ready, 0.5)  # the target from before the fault is gone
        np.testing.assert_allclose(after.position_rad, before.position_rad, atol=POSITION_TOLERANCE_RAD)

    def test_closed_arm_refuses_everything(self):
        arm = self.make_arm()
        arm.close()
        arm.close()
        for call in (arm.next_state, arm.latest_state, arm.status, lambda: arm.request(ArmRequest.SWITCH_ON)):
            with pytest.raises(RobotError):
                call()
