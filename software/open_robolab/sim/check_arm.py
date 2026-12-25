"""Try the simulated arm on this computer: move every joint, and time the updates.

    python -m open_robolab.sim.check_arm
    python -m open_robolab.sim.check_arm --view   # and watch it in the web browser

It moves each joint to a target and back through the robot interface, in real time, with physics, a gripper
and objects on the desk. Then it reports how far each joint ended from its target, and whether this
computer kept up 200 updates per second. It takes about 25 seconds. The exit code is 1 if a joint missed
its target, and 3 if the joints were fine but the computer was too slow.
"""

import argparse
import contextlib
import math
import os
import platform
import sys
import time
import webbrowser

import mujoco
import numpy as np

from open_robolab.kinematics import Kinematics
from open_robolab.robot import JointCommand, make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm
from open_robolab.viewer import Viewer

LARGEST_ERROR_RAD = 0.005
MOVE_TIME_S = 1.5
SETTLE_TIME_S = 0.3
LEAST_RATE = 0.99  # share of the wanted updates


def move_to(arm, target_rad, work=lambda state: None, move_time_s=MOVE_TIME_S):
    """Move all joints smoothly to a target, and wait for them to settle. Works for any arm.

    `work` is called once per update, in place of what a real control program would calculate.
    """
    state = arm.latest_state()
    start_s, start, travel = state.time_s, state.position_rad, target_rad - state.position_rad
    while state.time_s - start_s < move_time_s + SETTLE_TIME_S:
        t = min((state.time_s - start_s) / move_time_s, 1.0)
        arm.send_command(JointCommand(
            state.time_s,
            start + travel * (1 - math.cos(math.pi * t)) / 2,
            travel * math.pi / 2 * math.sin(math.pi * t) / move_time_s,
            arm.description.max_finger_opening_m,
        ))
        work(state)
        state = arm.next_state()
    return state


def targets(description, home_rad):
    """For each joint, a target 0.4 rad from home, on the side with more room."""
    room_above = description.max_position_rad - home_rad > home_rad - description.min_position_rad
    return [home_rad + 0.4 * (1 if room_above[k] else -1) * np.eye(len(home_rad))[k] for k in range(len(home_rad))]


class TimedArm(PhysicsArm):
    """Notes how long each update takes to calculate, without the waiting, and how late it started."""

    def __init__(self, *arguments, **options):
        super().__init__(*arguments, **options)
        self.move_times_s = []
        self.late_s = []

    def _move(self, step_s):
        began = time.perf_counter()
        self.late_s.append(began - self._time_s - 1 / self.description.update_rate_hz)
        super()._move(step_s)
        self.move_times_s.append(time.perf_counter() - began)


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="python -m open_robolab.sim.check_arm")
    parser.add_argument("--view", action="store_true", help="watch it in the web browser")
    view = parser.parse_args(arguments).view
    settings = load_settings()
    kinematics = Kinematics(settings.arm, settings.position_limits_rad)
    print(f"{platform.platform()}, {platform.machine()}, {os.cpu_count()} CPU threads")
    print(f"Python {platform.python_version()}, MuJoCo {mujoco.__version__}, NumPy {np.__version__}")

    work_times_s = []

    def kinematics_work(state):  # about what motion control will calculate
        began = time.perf_counter()
        kinematics.inverse(*kinematics.forward(state.position_rad), near=state.position_rad)
        work_times_s.append(time.perf_counter() - began)

    missed = False
    with (TimedArm(settings.arm_description()) as arm,
          Viewer(arm, settings, arm.object_poses) if view else contextlib.nullcontext() as viewer):
        if view:
            print(f"The viewer is at {viewer.url}", flush=True)
            webbrowser.open(viewer.url)
        home = make_ready(arm).position_rad
        arm.move_times_s.clear()
        arm.late_s.clear()
        began_s = time.perf_counter()
        for name, target in zip(arm.description.joint_names, targets(arm.description, home)):
            state = move_to(arm, target, kinematics_work)
            error = np.abs(state.position_rad - target).max()
            missed |= not error < LARGEST_ERROR_RAD
            joint = arm.description.joint_names.index(name)
            print(f"{name}: to {target[joint]:6.3f} rad, reached {state.position_rad[joint]:6.3f} rad, "
                  f"largest error of any joint {error:.4f} rad")
            move_to(arm, home, kinematics_work)
        passed_s = time.perf_counter() - began_s
        rate = arm.description.update_rate_hz
        updates = len(arm.move_times_s)
        times_ms = 1000 * np.array(arm.move_times_s)
        late_ms = 1000 * np.array(arm.late_s)
    share = updates / (passed_s * rate)
    print(f"Updates: {updates} in {passed_s:.1f} s, {updates / passed_s:.1f} per second of the {rate:.0f} wanted")
    print(f"Physics per update: {np.median(times_ms):.2f} ms typical, {np.percentile(times_ms, 99):.2f} ms for the "
          f"slowest 1%, {times_ms.max():.2f} ms at worst. There are {1000 / rate:.0f} ms for each")
    print(f"Start of each update: {np.median(late_ms):.2f} ms late typically, {np.percentile(late_ms, 99):.2f} ms for "
          f"the latest 1%, {late_ms.max():.2f} ms at worst")
    print(f"Kinematics per update: {1000 * np.median(work_times_s):.2f} ms typical")
    print("Every joint reached its target." if not missed else "FAILED: a joint missed its target.")
    print("This computer keeps up." if share >= LEAST_RATE else "FAILED: this computer doesn't keep up.")
    return 1 if missed else 3 if share < LEAST_RATE else 0


if __name__ == "__main__":
    sys.exit(main())
