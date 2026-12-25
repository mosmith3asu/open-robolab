"""Motion control (module S6): turns motion targets into smooth joint commands that stay inside the limits.

    make_ready(arm)
    with MotionControl(arm, settings) as motion:  # runs the arm's loop in its own thread
        while not operator.closed:
            motion.send(operator.read())
            time.sleep(1 / READ_RATE_HZ)

Every demo moves the arm through this, simulated or real. Explained in docs/motion-control.md. To steer a
simulated arm with a gamepad or the keyboard, run `python -m open_robolab.motion_control`. Units are SI
and radians.

How it stays safe: before each command it also plans how the arm would stop from there. It only sends the
command if the way to it and the whole way to standstill are inside the joint limits and touch nothing.
Otherwise it takes the way to standstill that it checked one update earlier. So a safe stop always exists.
"""

import argparse
import math
import sys
import threading
import time
import webbrowser
from dataclasses import dataclass
from enum import Enum

import numpy as np

from open_robolab.collisions import CollisionCheck
from open_robolab.kinematics import Kinematics, _matrix_to_quaternion, _quaternion_to_matrix
from open_robolab.motion_target import GripperPose, GripperVelocity, JointTarget, MotionTarget
from open_robolab.robot import ArmState, JointCommand, NotReadyError, RobotArm, RobotError, make_ready
from open_robolab.settings import Settings, SettingsError, load_settings

RAMP_TIME_S = 0.25  # from standstill to top speed and back, for joints and tool, as in docs/joint-loads.md
TURN_SPEED_RAD_S = 1.5  # of the gripper. The slowest wrist joints reach 1.57
FINGER_SPEED_M_S = 0.1

# For sys.setswitchinterval, so that other threads delay the arm's loop by less than the usual 5 ms. Never go
# below 1 ms: Windows rounds that down to 0, and the threads then hold each other up
THREAD_SWITCH_S = 0.001

# Safety rules. The reasons are in docs/motion-control.md
TARGET_TIMEOUT_S = 0.2  # a steered target older than this counts as missing
APPROACH_PACE = 0.2  # share of full speed on the way to a steered target that starts far away
CAUGHT_UP_RAD, CAUGHT_UP_M = 0.1, 0.02  # closer than this, the arm follows at full speed
JUMP_RAD, JUMP_M = 0.35, 0.10  # a steered target that jumps further counts as a new start
LAG_SLOW_RAD, LAG_HOLD_RAD = 0.05, 0.15  # the arm is this far behind its commands: slow down, stand still
BLOCKED_RAD, BLOCKED_S = 0.10, 0.5  # further behind than this for so long: something holds the arm
GIVE_UP_S = 1.0  # a single move that can't get any further ends after this

_ARRIVED_S = 0.002  # of motion at full speed. About 0.5 mm
_MOST_SUDDEN = 1.5  # times the planned change of speed. Curved paths need a little more than planned
_USABLE = 0.98  # share of the speed limits to plan with, because the arm's path is curved
_OUTSIDE_RAD = 0.02  # an arm that starts further outside its limits has to be moved by a person


class MotionState(Enum):
    HOLDING = "holding"  # nobody asks for motion
    MOVING = "moving"
    SLOWED = "slowed"  # moves less than asked, or not at all, to stay inside a limit
    ARRIVED = "arrived"  # at the end of a single move
    STOPPED = "stopped"


@dataclass(frozen=True)
class MotionStatus:
    """Signal C11. `reason` is for a person to read. It is never empty when slowed or stopped."""

    time_s: float
    state: MotionState
    sender: str | None  # who is in command
    reason: str = ""
    needs_resume: bool = False  # ignores all targets until someone calls `resume`


class MotionControl:
    """Moves one arm, which must be ready. It is the only one that may command the arm or call `next_state`.

    Use it with `with`, which runs the arm's loop in a second thread, and slows the arm to a standstill at
    the end. Or call `update` yourself over and over, for example in a simulation that doesn't run in real
    time. The other methods may be called from any thread.
    """

    def __init__(self, arm: RobotArm, settings: Settings):
        self._arm = arm
        about = arm.description
        self._names = about.joint_names
        self._low, self._high = about.min_position_rad, about.max_position_rad
        self._joint_speed = about.max_velocity_rad_s
        self._joint_ramp = self._joint_speed / RAMP_TIME_S  # rad/s2
        self._tool_speed = settings.tool_speed_limit_m_s
        self._widest_m = about.max_finger_opening_m
        self._dt = 1 / about.update_rate_hz
        self._kinematics = Kinematics(settings.arm, dict(zip(self._names, zip(self._low.tolist(), self._high.tolist()))))
        self._check = CollisionCheck(settings)

        self._lock = threading.RLock()
        self._thread, self._closing, self._error = None, threading.Event(), None
        self._watchers = []
        self._latched = ""  # why the arm is stopped until `resume`
        self._opening = None  # last commanded one
        self._refusal = ""  # why a motion was last cut short
        self._drop_target()
        if arm.status().state is not ArmState.READY:
            raise NotReadyError("make the arm ready before starting motion control")
        self._start_from_reading(arm.latest_state())
        self._status = MotionStatus(arm.latest_state().time_s, MotionState.HOLDING, None)

    # For demos and the launcher

    def send(self, target: MotionTarget) -> bool:
        """Ask for a motion. Returns without waiting. False means that the target is ignored.

        That happens while the arm is stopped, and while another sender is in command. A sender stays in
        command until its steered targets stop coming or its single move ends.
        """
        self._check_form(target)
        with self._lock:
            if self._latched or (self._target is not None and target.sender != self._target.sender):
                return False
            if not self._continues(target):
                self._caught_up = False
            self._target, self._received_s = target, None
            self._stuck_s = 0.0
            return True

    def stop(self, reason: str = "stopped by the program") -> None:
        """Slow down to a standstill, drop the target, and ignore new ones until `resume`."""
        with self._lock:
            self._drop_target()
            self._latched = reason or "stopped"

    def resume(self) -> None:
        """Accept targets again. The one from before the stop is gone."""
        with self._lock:
            self._latched = ""

    def reset(self, put_back) -> None:
        """Drop the target, call `put_back`, and go on from where the arm is then.

        For a simulated arm: `motion.reset(arm.reset_scene)`. A stopped arm stays stopped.
        """
        with self._lock:
            self._drop_target()
            put_back()
            self._opening = None
            state = self._arm.latest_state()
            self._start_from_reading(state)
            self._tell(state, None)

    def watch(self, watcher) -> None:
        """Call `watcher(state, command)` in every update, with the reading and the joint command (signal C8).

        The command is None when none was sent, because the arm isn't ready or the scene was just reset.
        The watcher runs inside the arm's loop, so it must be quick and must not wait for anything.
        """
        with self._lock:
            self._watchers.append(watcher)

    def unwatch(self, watcher) -> None:
        """Stop calling it. Once this returns, it isn't running anymore."""
        with self._lock:
            self._watchers.remove(watcher)

    def status(self) -> MotionStatus:
        """The newest status, without waiting."""
        return self._status

    @property
    def running(self) -> bool:
        """Whether the arm's loop runs. After an error in it, leaving the `with` block raises that error."""
        return self._thread is not None and self._thread.is_alive()

    # The loop

    def update(self) -> MotionStatus:
        """Wait for the arm's next reading and send it one command."""
        self._arm.next_state()
        with self._lock:
            # Read again: the scene may have been reset while this waited for the lock
            state = self._arm.latest_state()
            self._status = self._update(state)
            return self._status

    def __enter__(self):
        self._thread = threading.Thread(target=self._run, name="motion control", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, kind, *_):
        self._closing.set()
        self._thread.join()
        if self._error and kind is None:
            raise self._error

    def _run(self):
        try:
            while not self._closing.is_set():
                self.update()
            self.stop("motion control was closed")
            for _ in range(round(2 * RAMP_TIME_S / self._dt)):
                self.update()
                if not self._velocity.any():
                    break
        except Exception as error:  # the arm holds by itself when commands stop
            self._error = error
            with self._lock:
                self.stop(f"motion control failed: {error}")
                self._status = MotionStatus(self._status.time_s, MotionState.STOPPED, None, self._latched, True)

    # One update

    def _update(self, state):
        status = self._arm.status()
        if status.state is not ArmState.READY:
            self._know_position = False
            because = f": {status.reason}" if status.reason else ""
            self.stop(f"the arm is {status.state.value}{because}")
        elif not self._know_position:
            self._start_from_reading(state)
        if not self._know_position:
            self._tell(state, None)
            return self._report(state, MotionState.STOPPED, self._latched)

        self._watch_lag(state)
        self._watch_target(state)
        target, arrived = self._target, False
        opening = self._move_fingers(target, state)
        if target is None:
            goal = None
        elif isinstance(target, JointTarget):
            goal, arrived = self._joint_goal(target)
        else:
            goal, arrived = self._tool_goal(target)
        reason = self._move_arm(goal, isinstance(target, JointTarget), opening) or self._pace_reason
        command = JointCommand(state.time_s, self._position, self._velocity, self._opening)
        try:
            self._arm.send_command(command)
        except NotReadyError:
            command = None  # it changed a moment ago. The next update deals with it
        self._tell(state, command)

        if self._latched:
            return self._report(state, MotionState.STOPPED, self._latched)
        if target is None:
            if self._ended and not self._velocity.any():
                return MotionStatus(state.time_s, *self._ended)
            return self._report(state, MotionState.HOLDING, self._why_holding)
        if getattr(target, "once", False):
            if arrived and self._opening != self._wanted_opening(target):  # the fingers still have to get there
                arrived = False
                reason = reason or self._fingers_refused
            if arrived:
                return self._end_move(state, MotionState.ARRIVED, "")
            self._stuck_s = self._stuck_s + self._dt if reason and not self._moves() else 0.0
            if self._stuck_s > GIVE_UP_S:
                return self._end_move(state, MotionState.STOPPED, reason)
            if not reason:
                return self._report(state, MotionState.MOVING, "")
        if reason:
            return self._report(state, MotionState.SLOWED, reason)
        still = arrived or (goal is not None and not goal.any())
        return self._report(state, MotionState.HOLDING if still and not self._moves() else MotionState.MOVING, "")

    def _tell(self, state, command):
        for watcher in self._watchers:
            watcher(state, command)

    def _report(self, state, kind, reason):
        sender = self._target.sender if self._target else None
        return MotionStatus(state.time_s, kind, sender, reason, bool(self._latched))

    def _end_move(self, state, kind, reason):
        sender = self._target.sender
        self._drop_target()
        self._ended = kind, sender, reason
        return MotionStatus(state.time_s, *self._ended)

    def _moves(self):
        return (np.abs(self._velocity) > 0.005).any()

    def _drop_target(self):
        self._target, self._received_s, self._caught_up = None, None, False
        self._ended, self._why_holding, self._pace_reason = None, "", ""
        self._stuck_s, self._pace, self._share = 0.0, 1.0, 1.0

    def _start_from_reading(self, state):
        """Plan from where the arm really is, at rest."""
        position = np.clip(state.position_rad, self._low, self._high)
        outside = np.abs(state.position_rad - position)
        self._know_position = outside.max() <= _OUTSIDE_RAD
        self._position, self._velocity = position, np.zeros(len(position))
        self._behind_s = 0.0
        if self._opening is None or not self._know_position:
            self._opening = min(max(state.finger_opening_m, 0.0), self._widest_m)
        if not self._know_position:
            self.stop(f"{self._names[int(outside.argmax())]} is outside its limits. Move the arm by hand, then home it")

    def _watch_lag(self, state):
        """Slow down for an arm that can't keep up, and stop if something holds it."""
        behind = np.abs(state.position_rad - self._position)
        joint, most = self._names[int(behind.argmax())], float(behind.max())
        self._pace = min(max((LAG_HOLD_RAD - most) / (LAG_HOLD_RAD - LAG_SLOW_RAD), 0.0), 1.0)
        self._pace_reason = f"{joint} can't keep up" if self._pace < 1 else ""
        self._behind_s = self._behind_s + self._dt if most > BLOCKED_RAD else 0.0
        if self._behind_s > BLOCKED_S:
            self.stop(f"{joint} is blocked or overloaded")
            self._start_from_reading(state)  # so that the arm stops pushing

    def _watch_target(self, state):
        """Drop a steered target that is too old, and decide how fast to follow the others."""
        target = self._target
        if target is None:
            return
        if self._received_s is None:
            self._received_s = state.time_s
        # Whatever the sender's clock says, a target gets old from the moment it arrived
        age_s = state.time_s - min(target.time_s, self._received_s)
        if not getattr(target, "once", False) and age_s > TARGET_TIMEOUT_S:
            sender = target.sender
            self._drop_target()
            self._why_holding = f"no new target from {sender} for {TARGET_TIMEOUT_S} s"
            return
        if isinstance(target, JointTarget) and target.largest_base_lag_rad is not None:
            lag = abs(target.position_rad[0] - state.position_rad[0])
            if lag > target.largest_base_lag_rad:
                apart = f"the base turn is {math.degrees(lag):.0f} degrees from {target.sender}'s"
                if self._caught_up:
                    self.stop(apart)
                    return
                self._pace, self._pace_reason = 0.0, f"{apart}. Bring it closer to start"
        if isinstance(target, GripperVelocity) or target.once or self._caught_up:
            return
        if isinstance(target, JointTarget):
            self._caught_up = np.abs(np.array(target.position_rad) - self._position).max() < CAUGHT_UP_RAD
        else:
            here, rotation = self._pose(self._position)
            turn = _turn_between(rotation, _quaternion_to_matrix(target.quaternion))
            self._caught_up = (math.dist(here, target.position_m) < CAUGHT_UP_M
                               and np.linalg.norm(turn) < CAUGHT_UP_RAD)
        if not self._caught_up:
            self._pace *= APPROACH_PACE
            self._pace_reason = self._pace_reason or "the target is far away, so the arm approaches slowly"

    def _continues(self, target):
        """Whether a steered target follows on from the last one, without a jump."""
        last = self._target
        if type(last) is not type(target) or isinstance(target, GripperVelocity):
            return False
        if isinstance(target, JointTarget):
            return np.abs(np.subtract(target.position_rad, last.position_rad)).max() <= JUMP_RAD
        turn = _turn_between(_quaternion_to_matrix(last.quaternion), _quaternion_to_matrix(target.quaternion))
        return math.dist(target.position_m, last.position_m) <= JUMP_M and np.linalg.norm(turn) <= JUMP_RAD

    # What the target asks for

    def _tool_goal(self, target):
        """The gripper's velocity that the target asks for, as six numbers, and whether it has arrived."""
        fastest = np.array([self._tool_speed, TURN_SPEED_RAD_S])
        if isinstance(target, GripperVelocity):
            goal = np.array([*target.linear_m_s, *target.angular_rad_s], dtype=float)
            return goal * self._pace / max(1.0, *(_sizes(goal) / fastest)), False
        here, rotation = self._pose(self._position)
        turn = _turn_between(rotation, _quaternion_to_matrix(target.quaternion))
        way = np.concatenate([np.subtract(target.position_m, here), turn])
        left_s = max(_sizes(way) / fastest)
        return way * self._speed_for(left_s), left_s < _ARRIVED_S and not self._moves()

    def _joint_goal(self, target):
        """The same for joint angles, as one velocity per joint."""
        way = np.array(target.position_rad, dtype=float) - self._position
        left_s = (np.abs(way) / self._joint_speed).max()
        return way * self._speed_for(left_s), left_s < _ARRIVED_S and not self._moves()

    def _speed_for(self, left_s):
        """Speed per remaining distance, slowing down in time for the end.

        left_s: how long the rest would take at full speed.
        """
        if left_s < 1e-9:
            return 0.0
        slower = 0.9 * self._dt / RAMP_TIME_S  # share of full speed to lose per update, with some room
        share = slower * (math.sqrt(0.25 + 2 * left_s / (slower * self._dt)) - 0.5)
        return min(self._pace, share, left_s / self._dt) / left_s

    # Moving

    def _move_fingers(self, target, state):
        """Move the fingers toward the target. Returns their real opening for the collision check."""
        measured = state.finger_opening_m if state.finger_opening_measured else 0.0
        self._fingers_refused = ""
        if target is not None:
            wanted = self._wanted_opening(target)
            most = FINGER_SPEED_M_S * self._dt
            opening = self._opening + min(max(wanted - self._opening, -most), most)
            if opening != self._opening:
                end = self._position + self._velocity * self._stop_time(self._velocity) / 2
                # Fingers that hold something are further open than commanded
                before, after = max(self._opening, measured), max(opening, measured)
                if (self._check.motion(self._position, self._position, before, after) is None
                        and self._check.motion(self._position, end, after, after) is None):
                    self._opening = opening
                else:
                    self._fingers_refused = "the fingers have no room to open"
        return max(self._opening, measured)

    def _wanted_opening(self, target):
        return min(max(target.finger_opening_m, 0.0), self._widest_m)

    def _move_arm(self, goal, by_joint, opening):
        """Go one update toward the goal velocity, as far as the limits allow. Returns what limits it, or ""."""
        dt, now, velocity = self._dt, self._position, self._velocity
        stop_s = self._stop_time(velocity)
        left = max(0.0, 1 - dt / stop_s) if stop_s > 0 else 0.0  # of the present speed, after braking hard
        reason = ""
        if goal is None and stop_s == 0:
            return ""
        if goal is not None:
            jacobians = self._jacobians()
            if by_joint:
                times, limit = self._too_fast(goal, jacobians)
                goal = goal / max(1.0, times)
                change = goal - velocity
                change /= max(1.0, (np.abs(change) / (self._joint_ramp * dt)).max())
                wanted, braked = velocity + change, velocity * left
            else:
                tool = jacobians["tool"]
                flat = np.linalg.solve(tool.T @ tool + 1e-6 * np.eye(tool.shape[1]), tool.T)
                times, limit = self._too_fast(flat @ goal, jacobians)
                goal = goal / max(1.0, times)
                here, rotation = self._pose(now)
                last, last_rotation = self._pose(now - velocity * dt)
                present = np.concatenate([here - last, _turn_between(last_rotation, rotation)]) / dt
                change = goal - present
                change /= max(1.0, *(_sizes(change) / [self._tool_speed, TURN_SPEED_RAD_S] * RAMP_TIME_S / dt),
                              (np.abs(flat @ change) / (self._joint_ramp * dt)).max())
                wanted, braked = present + change, present * left
            reason = limit if times > 1.05 and self._pace == 1 else ""

            # Between full speed as wanted and braking hard, take the most that is allowed. Starting near the
            # last share saves time and makes the arm slow down evenly in front of an obstacle
            share = min(1.0, self._share + 0.25)
            while True:
                step = braked + share * (wanted - braked)
                if by_joint:
                    position = now + step * dt
                else:
                    position = self._kinematics.inverse(
                        here + step[:3] * dt, _matrix_to_quaternion(_turned(step[3:] * dt) @ rotation), near=now)
                refused = "the target is out of reach" if position is None else self._refuse(position, opening)
                if not refused:
                    self._share = share
                    self._position, self._velocity = position, (position - now) / dt
                    return reason or (self._refusal if share < 0.75 else "")
                self._refusal = refused
                if share == 0.0:
                    break
                share = 0.0 if share <= 0.25 else share / 2
            self._share, reason = 0.0, self._refusal

        # Brake along the way that was checked in the last update
        self._velocity = velocity * left
        self._position = now + self._velocity * dt
        return reason

    def _refuse(self, position, opening):
        """Why the arm may not go to this position in one update, or ""."""
        velocity = (position - self._position) / self._dt
        speeds = np.abs(velocity) / self._joint_speed
        if speeds.max() > 1:
            return f"{self._names[int(speeds.argmax())]} is at its top speed"
        sudden = np.abs(velocity - self._velocity) / (self._joint_ramp * self._dt)
        if sudden.max() > _MOST_SUDDEN:
            return f"{self._names[int(sudden.argmax())]} can't change its speed so fast"
        end = position + velocity * self._stop_time(velocity) / 2
        for name, angle, low, high in zip(self._names, end, self._low, self._high):
            if not low <= angle <= high:
                return f"{name} is at the end of its range"
        points = self._kinematics.points(np.stack([self._position, position]))[0].values()
        if max(math.dist(*point) for point in points) > self._tool_speed * self._dt:
            return "the arm is at its top speed"
        hit = (self._check.motion(self._position, position, opening, opening)
               or self._check.motion(position, end, opening, opening))
        return f"{_plain(hit.first)} would touch {_plain(hit.second)}" if hit else ""

    def _stop_time(self, velocity):
        """How long it takes to stop, with all joints slowing down in proportion."""
        return float((np.abs(velocity) / self._joint_ramp).max())

    def _too_fast(self, velocity, jacobians):
        """How many times too fast these joint speeds are, and which limit that is."""
        speeds = np.abs(velocity) / self._joint_speed
        joint = int(speeds.argmax())
        point = max(np.linalg.norm(jacobian @ velocity) for name, jacobian in jacobians.items() if name != "tool")
        return max((speeds[joint] / _USABLE, f"{self._names[joint]} is at its top speed"),
                   (point / (self._tool_speed * max(self._pace, 0.01)) / _USABLE, "the arm is at its top speed"))

    def _jacobians(self):
        """For each point along the arm, how its velocity follows from the joints'. "tool" adds the turning."""
        small, count = 1e-5, len(self._position)
        steps = small * np.concatenate([np.eye(count), -np.eye(count)])
        points, rotation = self._kinematics.points(self._position + steps)
        found = {name: (at[:count] - at[count:]).T / (2 * small) for name, at in points.items() if name != "shoulder"}
        middle = (rotation[:count] + rotation[count:]) / 2
        spin = (rotation[:count] - rotation[count:]) @ np.swapaxes(middle, 1, 2) / (2 * small)
        turning = np.stack([spin[:, 2, 1], spin[:, 0, 2], spin[:, 1, 0]])
        found["tool"] = np.concatenate([found["grasp"], turning])
        return found

    def _pose(self, position):
        points, rotation = self._kinematics.points(position)
        return points["grasp"], rotation

    def _check_form(self, target):
        """Refuse a target that is broken, not one that is only out of reach."""
        numbers = [target.time_s, target.finger_opening_m]
        if isinstance(target, GripperVelocity):
            sized = ((target.linear_m_s, 3), (target.angular_rad_s, 3))
        elif isinstance(target, JointTarget):
            sized = ((target.position_rad, len(self._names)),)
            if target.largest_base_lag_rad is not None:
                numbers.append(target.largest_base_lag_rad)
        else:
            sized = ((target.position_m, 3), (target.quaternion, 4))
            _quaternion_to_matrix(target.quaternion)
        for values, count in sized:
            if len(values) != count:
                raise ValueError(f"expected {count} numbers, got {len(values)}")
            numbers.extend(values)
        if not all(math.isfinite(number) for number in numbers):
            raise ValueError("a motion target needs finite numbers")


def _sizes(six):
    """Length of the linear and of the turning part."""
    return np.array([math.hypot(*six[:3]), math.hypot(*six[3:])])


def _turn_between(start, end):
    """The turn from one rotation matrix to the other, as an axis times an angle in the base frame."""
    w, *axis = _matrix_to_quaternion(end @ start.T).tolist()
    size = math.hypot(*axis)
    return np.array(axis) * (2 * math.atan2(size, w) / size if size > 1e-12 else 2.0)


def _turned(turn):
    """The rotation matrix of a turn, given as an axis times an angle."""
    angle = math.hypot(*turn)
    share = math.sin(angle / 2) / angle if angle > 1e-12 else 0.5
    return _quaternion_to_matrix((math.cos(angle / 2), *(share * turn)))


def _plain(name):
    return "the " + name.replace("_", " ")


def main(arguments=None):
    """Steer a simulated arm, with physics, with a gamepad or the keyboard, and watch it in the web browser."""
    # Only needed here, so that other programs don't load them
    from open_robolab.gamepad_input import READ_RATE_HZ, GamepadInput, InputError
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.viewer import Viewer

    parser = argparse.ArgumentParser(prog="python -m open_robolab.motion_control", description=main.__doc__)
    parser.add_argument("settings", nargs="?", help="your settings file, if you have one")
    parser.add_argument("--no-browser", action="store_true", help="only print the address of the 3D view")
    parser.add_argument("--seconds", type=float, default=math.inf, help="stop after this time")
    options = parser.parse_args(arguments)
    try:
        settings = load_settings(options.settings)
    except (SettingsError, OSError) as error:
        return str(error)

    sys.setswitchinterval(THREAD_SWITCH_S)
    try:
        with (PhysicsArm(settings.arm_description()) as arm,
              Viewer(arm, settings, arm.object_poses, for_steering=True) as viewer,
              GamepadInput(settings.max_finger_opening_m, make_ready(arm).finger_opening_m) as operator,
              MotionControl(arm, settings) as motion):
            print(f"The 3D view is at {viewer.url}. Steer from the controls window, and close it to stop.", flush=True)
            if not options.no_browser:
                webbrowser.open(viewer.url)
            end_s, shown = time.perf_counter() + options.seconds, None
            while not operator.closed and time.perf_counter() < end_s:
                motion.send(operator.read())
                status = motion.status()
                if status.reason != shown and status.reason:
                    print(f"{status.state.value.capitalize()}: {status.reason}", flush=True)
                shown = status.reason
                if status.needs_resume:
                    return 1
                time.sleep(1 / READ_RATE_HZ)
    except (InputError, RobotError) as error:
        return str(error)
    except KeyboardInterrupt:
        print("Stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
