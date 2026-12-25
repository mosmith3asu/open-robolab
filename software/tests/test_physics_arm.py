"""The simulated arm with physics, behind the robot interface."""

import math
import time

import mujoco
import numpy as np
import pytest
from robot_contract import RobotArmContract, example_description, go_to, hold
from test_arm_model import DRIVES, build, loaded_arm

from open_robolab.kinematics import Kinematics
from open_robolab.robot import ArmDescription, JointCommand, make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.check_arm import LARGEST_ERROR_RAD, move_to, targets
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import load_scene

ARM_ONLY = mujoco.MjModel.from_xml_path(str(build.OUTPUT))
SETTINGS = load_settings()
KINEMATICS = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
TOOL_DOWN = (0.0, 0.0, 1.0, 0.0)
WORKING_POSE = KINEMATICS.inverse((0.22, 0.0, 0.10), TOOL_DOWN)
UPDATE_S = 0.005


class TestPhysicsArm(RobotArmContract):
    """The shared tests, on the arm alone. Their made-up limits reach through the desk."""

    model = ARM_ONLY

    def make_arm(self):
        return PhysicsArm(example_description(), self.model, start_rad=np.zeros(6), real_time=False)

    def cause_fault(self, arm):
        arm.simulate_fault("emergency stop pressed")


class TestPhysicsArmWithGripper(TestPhysicsArm):
    model = load_scene(desk=None)[0]


class WatchedArm(PhysicsArm):
    """Keeps the largest torque, as a share of what the motor could give at that moment, and the top speed."""

    fixed_limits = False

    def __init__(self, *arguments, **options):
        self.most_used, self.top_speed, self.speeds = np.zeros(6), np.zeros(6), []
        super().__init__(*arguments, **options)

    def torque_limit(self, speed_rad_s):
        self.limit = super().torque_limit(np.zeros(6) if self.fixed_limits else speed_rad_s)
        return self.limit

    def _step(self, set_position):
        super()._step(set_position)
        self.most_used = np.maximum(self.most_used, np.abs(self._torque) / self.limit)
        self.top_speed = np.maximum(self.top_speed, np.abs(self._data.qvel[self._speed_at]))
        self.speeds.append(self._data.qvel[self._speed_at].copy())


def ready_arm(model=None, start_rad=WORKING_POSE, kind=WatchedArm, description=None, fixed_limits=False):
    arm = kind(description or SETTINGS.arm_description(), model, start_rad, real_time=False)
    arm.fixed_limits = fixed_limits
    make_ready(arm)
    hold(arm, 0.3)
    arm.most_used, arm.top_speed, arm.speeds = np.zeros(6), np.zeros(6), []
    return arm


# Moving


def test_every_joint_moves_to_its_target_in_the_full_scene():
    with PhysicsArm(SETTINGS.arm_description(), real_time=False) as arm:
        home = make_ready(arm).position_rad
        for target in targets(arm.description, home):
            for goal in (target, home):
                np.testing.assert_allclose(move_to(arm, goal).position_rad, goal, atol=LARGEST_ERROR_RAD)


def straight_line(start_m, end_m, speed_m_s, accel_m_s2=1.0):
    """Joint angles for each update, moving the tool there and back at full speed in between."""
    start_m, end_m = np.array(start_m), np.array(end_m)
    length = np.linalg.norm(end_m - start_m)
    ramp_s, total_s = speed_m_s / accel_m_s2, length / speed_m_s + speed_m_s / accel_m_s2
    assert total_s > 2 * ramp_s
    t = np.append(np.arange(0, total_s, UPDATE_S), total_s)
    s = np.where(t < ramp_s, accel_m_s2 * t**2 / 2,
                 np.where(t > total_s - ramp_s, length - accel_m_s2 * (total_s - t) ** 2 / 2,
                          speed_m_s * (t - ramp_s / 2))) / length
    angles = []
    for part in [*s, *s[-2::-1]]:
        angles.append(KINEMATICS.inverse(start_m + part * (end_m - start_m), TOOL_DOWN,
                                         near=angles[-1] if angles else WORKING_POSE))
        assert angles[-1] is not None
    return np.array(angles)


def follow(arm, angles):
    """Send the angles at 200 per second. Returns the largest tool error in meters."""
    speeds, error = np.gradient(angles, UPDATE_S, axis=0), 0.0
    for q, speed in zip(angles, speeds):
        arm.send_command(JointCommand(arm.latest_state().time_s, q, speed, 0.0))
        reached = arm.next_state().position_rad
        error = max(error, np.linalg.norm(KINEMATICS.forward(reached)[0] - KINEMATICS.forward(q)[0]))
    return error


def fast_elbow_lines(count):
    """Lines through the working area on which the elbow turns fastest, among random ones."""
    rng, lines = np.random.default_rng(0), []
    while len(lines) < 150:
        way = rng.normal(size=3) * [1, 0, 1]
        middle = np.array([rng.uniform(0.16, 0.28), 0, rng.uniform(0.02, 0.15)])
        ends = [middle + side * 0.06 * way / np.linalg.norm(way) for side in (-1, 1)]
        if min(end[2] for end in ends) < 0.01:
            continue
        try:
            angles = straight_line(*ends, 0.25)
        except AssertionError:
            continue
        top = np.abs(np.gradient(angles, UPDATE_S, axis=0)).max(0)
        if np.all(top <= SETTINGS.arm_description().max_velocity_rad_s):
            lines.append((top[2], angles))
    return [angles for _, angles in sorted(lines, key=lambda line: -line[0])[:count]]


@pytest.mark.parametrize("masses", ["middle", "heavy"])
def test_carries_the_payload_at_full_tool_speed(masses):
    """0.75 kg at 0.25 m/s, with 1 m/s2, where the elbow turns fastest and its motor is weakest."""
    model, _ = loaded_arm(masses)
    top_speed, most_used, most_used_fixed = 0.0, np.zeros(6), np.zeros(6)
    for angles in fast_elbow_lines(8):
        with ready_arm(model, angles[0]) as arm:
            assert follow(arm, angles) < 0.002
            most_used, top_speed = np.maximum(most_used, arm.most_used), max(top_speed, arm.top_speed[2])
        with ready_arm(model, angles[0], fixed_limits=True) as arm:
            follow(arm, angles)
            most_used_fixed = np.maximum(most_used_fixed, arm.most_used)
    assert top_speed > 2.7  # rad/s: close to the elbow's full speed
    assert (most_used < (0.75 if masses == "middle" else 0.90)).all()
    assert most_used[2] > most_used_fixed[2] + 0.1  # the loss of torque at speed matters here


def test_an_overloaded_arm_lags_but_never_races():
    model, _ = loaded_arm("heavy", payload_kg=3.0)
    target = np.array([0.5, 1.4, 0.5, 0.0, 0.5, 0.0])  # nearly stretched out
    with ready_arm(model) as arm:
        arm.send_command(JointCommand(0.0, target, np.zeros(6), 0.0))
        state = hold(arm, 4.0)
        assert np.abs(state.position_rad - target).max() > 0.1  # too heavy to hold there
        assert (arm.most_used <= 1.02).all()


def test_the_light_wrist_does_not_shake_at_its_torque_limit():
    """Without a tool the last joint is so light that a cruder torque limit made it spin back and forth."""
    with ready_arm(ARM_ONLY, np.zeros(6), description=example_description()) as arm:
        arm.send_command(JointCommand(0.0, np.full(6, 0.3), np.full(6, 0.5), 0.0))
        state = hold(arm, 1.5)
        np.testing.assert_allclose(state.position_rad, 0.3, atol=0.001)
        assert (arm.top_speed < 1.1 * arm.description.max_velocity_rad_s).all()
        assert np.array(arm.speeds).min() > -0.1  # never turns back


# Motors


def test_torque_limit_follows_the_motors():
    """It never promises more than the motor choice calculated, up to full speed."""
    layout, loads, _ = build.read_inputs()
    low, full, top = build.torque_limits(layout, loads, DRIVES)
    with PhysicsArm(SETTINGS.arm_description(), ARM_ONLY, real_time=False) as arm:
        np.testing.assert_allclose(arm.torque_limit(np.zeros(6)), low, atol=0.01)
        np.testing.assert_allclose(arm.torque_limit(-top), np.minimum(low, full), atol=0.03)
        assert arm.torque_limit(top)[2] == pytest.approx(4.77, abs=0.03)
        for part in np.linspace(0, 1, 50):
            limit = arm.torque_limit(part * top)
            for k, joint in enumerate(build.JOINTS):
                pick = DRIVES["joints"][joint]
                motor = build.motor_torque(DRIVES["motors"][pick["motor"]], part * top[k] * pick["ratio"] / (2 * math.pi),
                                           "maker", pick.get("current_limit", 1.0))
                assert limit[k] <= motor * pick["ratio"] * DRIVES["gearbox_efficiency"] + 0.05
        assert (arm.torque_limit(2 * top) < arm.torque_limit(top)).all()


def test_without_power_the_arm_sinks_slowly():
    """docs/motor-choice.md calculates 3.5 to 10 degrees per second in the worst pose."""
    model, _ = loaded_arm("middle")
    stretched = np.radians([0, 90, 20, 0, 0, 0])
    with ready_arm(model, stretched) as arm:
        arm.simulate_fault("emergency stop pressed")
        shown = arm.latest_state().position_rad
        hold(arm, 0.5)
        sunk = np.degrees(arm.copy_scene().qpos[1] - stretched[1]) / 0.5
        assert 2 < sunk < 12
        # The readings stay at the last known angles
        np.testing.assert_array_equal(arm.latest_state().position_rad, shown)


# The rest of the scene


def test_lifts_the_payload_through_the_interface():
    with PhysicsArm(SETTINGS.arm_description(), real_time=False) as arm:
        make_ready(arm)

        def go(x, z, opening_m, seconds):
            nonlocal near
            start, near = near, KINEMATICS.inverse((x, 0.0, z), TOOL_DOWN, near=near)
            begin_s = arm.latest_state().time_s
            while (t := (arm.latest_state().time_s - begin_s) / seconds) <= 1:
                part, rate = (1 - math.cos(math.pi * t)) / 2, math.pi / 2 * math.sin(math.pi * t) / seconds
                arm.send_command(JointCommand(0.0, start + part * (near - start), rate * (near - start), opening_m))
                arm.next_state()

        near = arm.latest_state().position_rad
        x, _, z = arm.object_poses()["weight"][0]
        go(x, 0.12, 0.08, 1.5)
        go(x, z, 0.08, 1.0)
        go(x, z, 0.0, 1.2)
        assert arm.latest_state().finger_opening_m == pytest.approx(0.07, abs=0.002)  # stopped by the weight
        assert arm.latest_state().finger_opening_measured
        go(x, z + 0.1, 0.0, 1.0)
        go(x, z + 0.1, 0.0, 1.0)
        assert arm.object_poses()["weight"][0][2] == pytest.approx(z + 0.1, abs=0.003)
        assert set(arm.object_poses()) == {"red_block", "blue_cylinder", "weight"}


def test_the_given_model_stays_unchanged():
    model, _ = load_scene()
    before = model.actuator_forcerange.copy()
    with PhysicsArm(SETTINGS.arm_description(), model, real_time=False) as arm:
        make_ready(arm)
    np.testing.assert_array_equal(model.actuator_forcerange, before)


def test_catches_up_after_a_late_call():
    with PhysicsArm(SETTINGS.arm_description(), ARM_ONLY) as arm:
        make_ready(arm)
        before = arm._data.time
        time.sleep(0.05)
        state = arm.next_state()
        assert abs(state.time_s - time.perf_counter()) < 0.02
        assert arm._data.time - before > 0.04


def test_refuses_an_update_rate_that_does_not_fit_the_physics():
    d = example_description()
    odd = ArmDescription(d.joint_names, d.min_position_rad, d.max_position_rad, d.max_velocity_rad_s, 0.08, 150.0)
    with pytest.raises(ValueError, match="time step"):
        PhysicsArm(odd, ARM_ONLY)
