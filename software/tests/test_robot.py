import threading
import time

import numpy as np
import pytest
from robot_contract import RobotArmContract, example_description, hold, wait_for
from wired_arm import WiredArm

from open_robolab.robot import ArmDescription, ArmRequest, ArmState, make_ready
from open_robolab.sim.no_physics import NoPhysicsArm


class TestNoPhysicsArm(RobotArmContract):
    joint_count = 6

    def make_arm(self):
        return NoPhysicsArm(example_description(self.joint_count), real_time=False)

    def cause_fault(self, arm):
        arm.simulate_fault("emergency stop pressed")


class TestNoPhysicsArmWithSevenJoints(TestNoPhysicsArm):
    joint_count = 7


class TestWiredArm(RobotArmContract):
    """The same tests on a stand-in for the real arm."""

    def make_arm(self):
        return WiredArm(example_description())

    def cause_fault(self, arm):
        arm.firmware.powered = False

    def repair(self, arm):
        arm.firmware.powered = True

    def test_fault_comes_back_if_nothing_was_repaired(self, ready):
        self.cause_fault(ready)
        wait_for(ready, ArmState.FAULT)
        ready.request(ArmRequest.CLEAR_FAULT)
        hold(ready, 0.3)
        assert ready.status().state is ArmState.FAULT


def test_real_time_arm_keeps_the_computers_clock():
    with NoPhysicsArm(example_description()) as arm:
        make_ready(arm)
        start_s = time.perf_counter()
        state = hold(arm, 0.5)
        assert time.perf_counter() - start_s >= 0.5
        assert abs(state.time_s - time.perf_counter()) < 0.1


def test_other_threads_can_read_while_one_loop_runs():
    with NoPhysicsArm(example_description(), real_time=False) as arm:
        seen, done = [], threading.Event()

        def read():
            while not done.is_set():
                seen.append(arm.latest_state().time_s)
                assert arm.status().state in ArmState

        reader = threading.Thread(target=read)
        reader.start()
        make_ready(arm)
        hold(arm, 20.0)
        done.set()
        reader.join()
        assert seen and np.all(np.diff(seen) >= 0)


@pytest.mark.parametrize("change", [
    {"min_position_rad": [0.0, 0.0]},
    {"min_position_rad": [2.0]},
    {"max_velocity_rad_s": [0.0]},
    {"max_velocity_rad_s": [float("nan")]},
    {"max_finger_opening_m": -0.1},
])
def test_description_catches_mistakes(change):
    good = {"joint_names": ["J1"], "min_position_rad": [-1.0], "max_position_rad": [1.0],
            "max_velocity_rad_s": [1.0], "max_finger_opening_m": 0.08}
    ArmDescription(**good)
    with pytest.raises(ValueError):
        ArmDescription(**{**good, **change})
