"""A simulated arm without physics: every joint goes to its target at a limited speed.

It has no weight, no contact and no control error. Use it for the viewer and for tests, not to judge
what the real arm can do.
"""

import numpy as np

from open_robolab.robot import ArmDescription, ArmState, JointState
from open_robolab.sim.simulated_arm import SimulatedArm

FINGER_SPEED_M_S = 0.1  # made up


class NoPhysicsArm(SimulatedArm):
    """Runs in real time, or as fast as the computer can if `real_time` is false."""

    def __init__(self, description: ArmDescription, start_rad=None, real_time: bool = True):
        super().__init__(description, real_time)
        start = np.zeros(description.joint_count) if start_rad is None else np.array(start_rad, dtype=float)
        if start.shape != (description.joint_count,):
            raise ValueError(f"start_rad needs {description.joint_count} values")
        self._start = np.clip(start, description.min_position_rad, description.max_position_rad)
        self._put_back()
        self._velocity = np.zeros(description.joint_count)

    def _put_back(self):
        self._position, self._opening = self._start, 0.0

    def _reading(self):
        return JointState(self._time_s, self._position, self._velocity, self._opening,
                          position_known=self._state is ArmState.READY, finger_opening_measured=True)

    def _state_changed(self):
        self._velocity = np.zeros(self.description.joint_count)

    def _move(self, step_s):
        if self._command is None:
            return
        reach = self.description.max_velocity_rad_s * step_s
        move = np.clip(self._command.position_rad - self._position, -reach, reach)
        self._position = self._position + move
        self._velocity = move / step_s
        reach_m = FINGER_SPEED_M_S * step_s
        self._opening += float(np.clip(self._command.finger_opening_m - self._opening, -reach_m, reach_m))
