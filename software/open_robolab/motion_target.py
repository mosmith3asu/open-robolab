"""Motion targets (signal C7): what a demo or an input device asks motion control (S6) to do.

There are three kinds: a gripper velocity, joint angles, and a gripper pose. Motion control follows any of
them, inside the limits. Units are SI and radians. Every target has:

    time_s            when it was made, on the arm's clock: time.perf_counter() on this computer, or the
                      time in the arm's readings if a simulation doesn't run in real time
    sender            who sends it, such as "gamepad_input"
    finger_opening_m  where the fingers should be, not a speed

Joint angles and poses are either steered or single. A steered target is renewed all the time, 30 to 100
times a second, and the arm holds if no new one comes. With `once=True` it is a single move: send it once,
and the arm goes all the way there.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class GripperVelocity:
    """Move the grasp point this fast. All zeros means hold still. Always steered.

    Both speeds are along the axes of the arm's base frame: x away from the operator, y left and
    z up. The turn is about the grasp point, counterclockwise when the axis points at you.
    """

    time_s: float
    sender: str
    linear_m_s: tuple[float, float, float]
    angular_rad_s: tuple[float, float, float]
    finger_opening_m: float


@dataclass(frozen=True)
class JointTarget:
    """Go to these joint angles, from the base to the tool. All joints arrive together."""

    time_s: float
    sender: str
    position_rad: tuple[float, ...]
    finger_opening_m: float
    once: bool = False
    # For a leader arm: stop if the base turn (J1) is further than this from the target
    largest_base_lag_rad: float | None = None


@dataclass(frozen=True)
class GripperPose:
    """Move the grasp point here, in a straight line, turning evenly on the way.

    Both are in the arm's base frame. The quaternion is w, x, y, z.
    """

    time_s: float
    sender: str
    position_m: tuple[float, float, float]
    quaternion: tuple[float, float, float, float]
    finger_opening_m: float
    once: bool = False


MotionTarget = GripperVelocity | JointTarget | GripperPose
