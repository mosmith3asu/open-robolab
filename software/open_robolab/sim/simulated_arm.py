"""What every simulated arm shares: its clock, its states, and locking for other threads."""

import threading
import time
from abc import abstractmethod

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


class SimulatedArm(RobotArm):
    """Runs in real time, or as fast as the computer can if `real_time` is false.

    A subclass moves the arm in `_move`, reports it in `_reading` and puts it back in `_put_back`. All
    three run with the lock held.
    `_command` is the last command, or None if the arm has no target.
    """

    def __init__(self, description: ArmDescription, real_time: bool = True):
        super().__init__(description)
        self._command = None
        self._real_time = real_time
        self._time_s = time.perf_counter() if real_time else 0.0
        self._state, self._reason, self._homed_at_s = ArmState.OFF, "", 0.0
        self._lock = threading.RLock()  # the viewer and recorder read from other threads
        self._closed = False

    @abstractmethod
    def _move(self, step_s: float) -> None:
        """Move the arm forward in time."""

    @abstractmethod
    def _reading(self) -> JointState:
        """Where the arm is now."""

    @abstractmethod
    def _put_back(self) -> None:
        """Put the arm, and the objects if there are any, back where they started. `_state_changed` follows."""

    def _state_changed(self) -> None:
        """Called after each change of `_state` and after a reset. The target is already gone."""

    def next_state(self) -> JointState:
        step_s = 1.0 / self.description.update_rate_hz
        if self._real_time:
            time.sleep(max(0.0, self._time_s + step_s - time.perf_counter()))
        with self._lock:
            self._check_open()
            now_s = self._time_s + step_s
            if self._real_time and time.perf_counter() - now_s > step_s:
                now_s = time.perf_counter()  # after a late call, catch up in one step
            if self._state is ArmState.HOMING and now_s >= self._homed_at_s:
                self._change_state(ArmState.READY)
            self._move(now_s - self._time_s)
            self._time_s = now_s
            return self._reading()

    def latest_state(self) -> JointState:
        with self._lock:
            self._check_open()
            return self._reading()

    def status(self) -> ArmStatus:
        with self._lock:
            self._check_open()
            joint = JointStatus(self._state, self._reason)
            return ArmStatus(self._time_s, self._state, self._reason, (joint,) * self.description.joint_count)

    def close(self) -> None:
        with self._lock:
            self._closed = True

    def reset_scene(self) -> JointState:
        """Put the arm and the objects back where they started, at once and at rest (part of signal C5).

        Any thread may call this while the simulation runs. The target is dropped, but the arm keeps its
        state and its clock: a ready arm stays ready and holds still, and a fault stays a fault. Whatever
        sends commands must first drop its own target, or its next command moves the arm away again.
        Returns the reading to start from. Only simulated arms have this.
        """
        with self._lock:
            self._check_open()
            self._put_back()
            self._command = None
            self._state_changed()
            return self._reading()

    def simulate_fault(self, reason: str) -> None:
        """Act as if something went wrong, such as a pressed emergency stop."""
        with self._lock:
            self._change_state(ArmState.FAULT, reason)

    def _send_command(self, command: JointCommand) -> None:
        with self._lock:
            if self._state is ArmState.READY:  # a fault may have come in since the check
                self._command = command

    def _request(self, request: ArmRequest) -> None:
        with self._lock:
            if request is ArmRequest.SWITCH_ON:
                self._change_state(ArmState.ON)
            elif request is ArmRequest.HOME:
                self._homed_at_s = self._time_s + HOMING_TIME_S
                self._change_state(ArmState.HOMING)
            elif request is ArmRequest.CLEAR_FAULT or self._state is not ArmState.FAULT:
                self._change_state(ArmState.OFF)

    def _change_state(self, state, reason=""):
        self._state, self._reason = state, reason
        self._command = None  # never go back to an old target
        self._state_changed()

    def _check_open(self):
        if self._closed:
            raise RobotError("the connection to the arm is closed")
