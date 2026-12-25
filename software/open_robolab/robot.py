"""The robot interface: one set of commands and readings for every arm, simulated or real.

A demo gets a `RobotArm` and never asks which kind it is. The rules that every arm follows are in
docs/robot-interface.md. Units are SI and radians. Joint arrays run from the base to the tool.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

import numpy as np

LIMIT_TOLERANCE = 1e-6  # rad, rad/s or m: lets a value on the limit survive rounding


class RobotError(Exception):
    """Something the arm can't do. The other errors here are kinds of this one."""


class NotReadyError(RobotError):
    """A joint command arrived while the arm wasn't ready."""


class CommandRefusedError(RobotError):
    """A joint command broke a limit or had the wrong form. The arm keeps its last target."""


class RequestRefusedError(RobotError):
    """An arm request doesn't fit the state that the arm is in."""


class ArmState(Enum):
    OFF = "off"  # motors have no current, so the arm can sink
    ON = "on"  # motors hold still, but the joint angles aren't known yet
    HOMING = "homing"  # finding the joint angles, which may move the arm
    READY = "ready"  # follows joint commands
    FAULT = "fault"  # stopped by a problem, and maybe without power


class ArmRequest(Enum):
    SWITCH_ON = "switch on"
    HOME = "home"
    CLEAR_FAULT = "clear a fault"
    SWITCH_OFF = "switch off"


ALLOWED_REQUESTS = {
    ArmState.OFF: {ArmRequest.SWITCH_ON, ArmRequest.SWITCH_OFF},
    ArmState.ON: {ArmRequest.HOME, ArmRequest.SWITCH_OFF},
    ArmState.HOMING: {ArmRequest.SWITCH_OFF},
    ArmState.READY: {ArmRequest.HOME, ArmRequest.SWITCH_OFF},
    ArmState.FAULT: {ArmRequest.CLEAR_FAULT, ArmRequest.SWITCH_OFF},
}


def _joint_array(values):
    """A read-only copy, so that nobody can change a message after it was made."""
    array = np.array(values, dtype=float)
    if array.ndim != 1:
        raise ValueError(f"expected one value per joint, got an array of shape {array.shape}")
    array.flags.writeable = False
    return array


@dataclass(frozen=True, eq=False)
class ArmDescription:
    """What a program may need to know about the fitted arm. The limits are the ones in force."""

    joint_names: tuple[str, ...]
    min_position_rad: np.ndarray
    max_position_rad: np.ndarray
    max_velocity_rad_s: np.ndarray
    max_finger_opening_m: float  # 0 if no gripper is fitted
    update_rate_hz: float = 200.0

    def __post_init__(self):
        object.__setattr__(self, "joint_names", tuple(self.joint_names))
        for name in ("min_position_rad", "max_position_rad", "max_velocity_rad_s"):
            array = _joint_array(getattr(self, name))
            if len(array) != self.joint_count or not np.all(np.isfinite(array)):
                raise ValueError(f"{name} needs one finite value for each of {self.joint_names}")
            object.__setattr__(self, name, array)
        if np.any(self.min_position_rad >= self.max_position_rad):
            raise ValueError("each min_position_rad must be below its max_position_rad")
        if np.any(self.max_velocity_rad_s <= 0) or not self.update_rate_hz > 0:
            raise ValueError("speed limits and the update rate must be above 0")
        if not (np.isfinite(self.max_finger_opening_m) and self.max_finger_opening_m >= 0):
            raise ValueError("max_finger_opening_m can't be negative")

    @property
    def joint_count(self):
        return len(self.joint_names)


@dataclass(frozen=True, eq=False)
class JointCommand:
    """Signal C8. Go to this position, and pass it at this velocity."""

    time_s: float
    position_rad: np.ndarray
    velocity_rad_s: np.ndarray
    finger_opening_m: float

    def __post_init__(self):
        object.__setattr__(self, "position_rad", _joint_array(self.position_rad))
        object.__setattr__(self, "velocity_rad_s", _joint_array(self.velocity_rad_s))


@dataclass(frozen=True, eq=False)
class JointState:
    """Signal C9. Where the arm was at `time_s`."""

    time_s: float
    position_rad: np.ndarray
    velocity_rad_s: np.ndarray
    finger_opening_m: float
    position_known: bool  # true only while the arm is ready: before homing, angles are a guess
    finger_opening_measured: bool  # false if the opening is only the last commanded one

    def __post_init__(self):
        object.__setattr__(self, "position_rad", _joint_array(self.position_rad))
        object.__setattr__(self, "velocity_rad_s", _joint_array(self.velocity_rad_s))


@dataclass(frozen=True)
class JointStatus:
    state: ArmState
    reason: str = ""


@dataclass(frozen=True)
class ArmStatus:
    """Signal C10. `joints` has one entry per joint, in the order of the joint names."""

    time_s: float
    state: ArmState
    reason: str  # for a person to read. Never empty in a fault
    joints: tuple[JointStatus, ...]


class RobotArm(ABC):
    """An arm with its gripper.

    An implementation fills in the abstract methods. The checks in `send_command` and `request`
    are here so that every arm refuses the same things.
    """

    def __init__(self, description: ArmDescription):
        self.description = description

    # Readings

    @abstractmethod
    def next_state(self) -> JointState:
        """Wait for the next reading and return it.

        This sets the pace of a control loop, and moves time forward in a simulation that doesn't
        run in real time. So only one loop may call it. It keeps returning in every arm state.
        """

    @abstractmethod
    def latest_state(self) -> JointState:
        """The newest reading, without waiting. Any program may call this."""

    @abstractmethod
    def status(self) -> ArmStatus:
        """The newest status, without waiting."""

    # Commands

    def send_command(self, command: JointCommand) -> None:
        """Give the arm a new target, in place of the last one. Returns without waiting."""
        status = self.status()
        if status.state is not ArmState.READY:
            raise NotReadyError(f"the arm is {status.state.value}: {status.reason or 'not ready'}")
        self._check_limits(command)
        self._send_command(command)

    def request(self, request: ArmRequest) -> None:
        """Ask for a change of state. Returns without waiting, so watch `status()` for the result."""
        state = self.status().state
        if request not in ALLOWED_REQUESTS[state]:
            raise RequestRefusedError(f"can't {request.value} while the arm is {state.value}")
        self._request(request)

    @abstractmethod
    def close(self) -> None:
        """End the connection. A ready arm stops and holds, as when the program crashes."""

    @abstractmethod
    def _send_command(self, command: JointCommand) -> None:
        """Pass on a command that has been checked."""

    @abstractmethod
    def _request(self, request: ArmRequest) -> None:
        """Pass on a request that has been checked."""

    def _check_limits(self, command):
        arm = self.description
        for name in ("position_rad", "velocity_rad_s"):
            values = getattr(command, name)
            if len(values) != arm.joint_count:
                raise CommandRefusedError(f"{name} has {len(values)} values for {arm.joint_count} joints")
        for name, position, speed, low, high, top_speed in zip(
            arm.joint_names, command.position_rad, np.abs(command.velocity_rad_s),
            arm.min_position_rad, arm.max_position_rad, arm.max_velocity_rad_s,
        ):
            # Written so that "not a number" is refused too
            if not low - LIMIT_TOLERANCE <= position <= high + LIMIT_TOLERANCE:
                raise CommandRefusedError(f"{name}: {position:.4f} rad is outside {low:.4f} to {high:.4f}")
            if not speed <= top_speed + LIMIT_TOLERANCE:
                raise CommandRefusedError(f"{name}: {speed:.4f} rad/s is above {top_speed:.4f}")
        opening, widest = command.finger_opening_m, arm.max_finger_opening_m
        if not -LIMIT_TOLERANCE <= opening <= widest + LIMIT_TOLERANCE:
            raise CommandRefusedError(f"finger opening {opening:.4f} m is outside 0 to {widest:.4f}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def make_ready(arm: RobotArm, timeout_s: float = 60.0) -> JointState:
    """Switch the arm on and home it. A real arm may move. Returns the first reading once ready.

    Calls `next_state`, so use it before the control loop starts. It never clears a fault: a person
    should look at the arm first.
    """
    start_s = arm.next_state().time_s
    asked = set()
    while True:
        status = arm.status()
        if status.state is ArmState.READY:
            state = arm.next_state()
            if state.position_known:
                return state
        if status.state is ArmState.FAULT:
            raise RobotError(f"the arm has a fault: {status.reason}")
        # Ask once each: a real arm takes a moment to change state
        for state, request in ((ArmState.OFF, ArmRequest.SWITCH_ON), (ArmState.ON, ArmRequest.HOME)):
            if status.state is state and request not in asked:
                arm.request(request)
                asked.add(request)
        if arm.next_state().time_s - start_s > timeout_s:
            raise RobotError(f"the arm is still {arm.status().state.value} after {timeout_s} s")
