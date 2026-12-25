"""A simulated arm without physics: every joint goes to its target at a limited speed.

It has no weight, no contact and no control error. Use it for the viewer and for tests, not to judge
what the real arm can do.
"""

import threading
import time

import numpy as np

from open_robolab.robot import (
    ArmDescription,
    ArmRequest,
    ArmState,
    ArmStatus,
    JointCommand,
    JointState,
    JointStatus,
    RobotArm,
    RobotError,
)

HOMING_TIME_S = 0.5  # made up, so that programs meet the homing state
FINGER_SPEED_M_S = 0.1  # made up


class NoPhysicsArm(RobotArm):
    """Runs in real time, or as fast as the computer can if `real_time` is false."""

    def __init__(self, description: ArmDescription, start_rad=None, real_time: bool = True):
        super().__init__(description)
        start = np.zeros(description.joint_count) if start_rad is None else np.array(start_rad, dtype=float)
        if start.shape != (description.joint_count,):
            raise ValueError(f"start_rad needs {description.joint_count} values")
        self._position = np.clip(start, description.min_position_rad, description.max_position_rad)
        self._velocity = np.zeros(description.joint_count)
        self._opening = 0.0
        self._target = self._target_opening = None
        self._real_time = real_time
        self._time_s = time.monotonic() if real_time else 0.0
        self._state, self._reason, self._homed_at_s = ArmState.OFF, "", 0.0
        self._lock = threading.RLock()  # the viewer and recorder read from other threads
        self._closed = False

    def next_state(self) -> JointState:
        step_s = 1.0 / self.description.update_rate_hz
        if self._real_time:
            time.sleep(max(0.0, self._time_s + step_s - time.monotonic()))
        with self._lock:
            self._check_open()
            now_s = self._time_s + step_s
            if self._real_time and time.monotonic() - now_s > step_s:
                now_s = time.monotonic()  # after a late call, catch up in one step
            self._step(now_s - self._time_s)
            self._time_s = now_s
            return self.latest_state()

    def latest_state(self) -> JointState:
        with self._lock:
            self._check_open()
            return JointState(self._time_s, self._position, self._velocity, self._opening,
                              position_known=self._state is ArmState.READY, finger_opening_measured=True)

    def status(self) -> ArmStatus:
        with self._lock:
            self._check_open()
            joint = JointStatus(self._state, self._reason)
            return ArmStatus(self._time_s, self._state, self._reason, (joint,) * self.description.joint_count)

    def close(self) -> None:
        with self._lock:
            self._closed = True

    def simulate_fault(self, reason: str) -> None:
        """Act as if something went wrong, such as a pressed emergency stop."""
        with self._lock:
            self._change_state(ArmState.FAULT, reason)

    def _send_command(self, command: JointCommand) -> None:
        with self._lock:
            if self._state is ArmState.READY:  # a fault may have come in since the check
                self._target, self._target_opening = command.position_rad, command.finger_opening_m

    def _request(self, request: ArmRequest) -> None:
        with self._lock:
            if request is ArmRequest.SWITCH_ON:
                self._change_state(ArmState.ON)
            elif request is ArmRequest.HOME:
                self._change_state(ArmState.HOMING)
                self._homed_at_s = self._time_s + HOMING_TIME_S
            elif request is ArmRequest.CLEAR_FAULT or self._state is not ArmState.FAULT:
                self._change_state(ArmState.OFF)

    def _change_state(self, state, reason=""):
        self._state, self._reason = state, reason
        self._target = self._target_opening = None  # never go back to an old target
        self._velocity = np.zeros(self.description.joint_count)

    def _step(self, step_s):
        if self._state is ArmState.HOMING and self._time_s + step_s >= self._homed_at_s:
            self._change_state(ArmState.READY)
        if self._target is None:
            return
        reach = self.description.max_velocity_rad_s * step_s
        move = np.clip(self._target - self._position, -reach, reach)
        self._position = self._position + move
        self._velocity = move / step_s
        reach_m = FINGER_SPEED_M_S * step_s
        self._opening += float(np.clip(self._target_opening - self._opening, -reach_m, reach_m))

    def _check_open(self):
        if self._closed:
            raise RobotError("the connection to the arm is closed")
