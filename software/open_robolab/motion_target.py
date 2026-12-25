"""Motion targets (signal C7): what a demo or an input device asks motion control (S6) to do.

Only the kind that a gamepad or keyboard sends exists so far. Units are SI and radians.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class GripperVelocity:
    """Move the grasp point this fast. All zeros means hold still.

    Both speeds are along the axes of the arm's base frame: x away from the operator, y left and
    z up. The turn is about the grasp point, counterclockwise when the axis points at you.
    It isn't checked against any limit.
    """

    time_s: float  # time.perf_counter() on this computer, so that an old target can be recognized
    sender: str
    linear_m_s: tuple[float, float, float]
    angular_rad_s: tuple[float, float, float]
    finger_opening_m: float  # where the fingers should be, not a speed
