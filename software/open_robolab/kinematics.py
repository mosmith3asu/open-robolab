"""Convert between joint angles and the gripper's pose (module S5).

A pose is the grasp point's position in meters and the gripper's direction as a
unit quaternion (w, x, y, z), both in the arm's base frame. Joint angles are in
radians, J1 to J6. The joint layout is explained in docs/joint-layout.md.

    arm = Kinematics(load_layout())
    position_m, quaternion = arm.forward(q)
    q = arm.inverse(position_m, quaternion, near=q_now)  # None if unreachable

Only joint limits are checked. A returned pose can still touch the desk or the
arm itself, so the caller has to check `points` for that.
"""

import json
import math
from pathlib import Path

import numpy as np

LAYOUT_PATH = Path(__file__).resolve().parents[2] / "hardware/joint-layout/layout.json"
JOINT_NAMES = ("J1", "J2", "J3", "J4", "J5", "J6")

# The joint axes this module's equations are written for.
_AXES = ("z", "y", "y", "z", "y", "z")
# Angles this far past a limit are rounding error, and are moved onto the limit.
_LIMIT_TOLERANCE_RAD = 1e-9
# Closer than this to the J1 axis, the wrist's position doesn't determine J1.
_ON_AXIS_M = 1e-9
# Closer than this to straight, the wrist only determines the sum of J4 and J6.
_STRAIGHT_WRIST_RAD = 1e-8


def load_layout(path=LAYOUT_PATH):
    """Read the arm's lengths and joint limits."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Kinematics:
    """Forward and inverse kinematics for one set of lengths and joint limits.

    layout: the contents of layout.json. For a module that makes the tool
        longer, such as the mock sensor, add its length to "flange_to_grasp".
    limits_rad: narrower limits by joint name, such as a desk's working limits:
        {"J1": (-0.873, 0.873)}. Joints left out keep the layout's limits.
    """

    def __init__(self, layout, limits_rad=None):
        joints = layout["joints"]
        if tuple(j["name"] for j in joints) != JOINT_NAMES or tuple(j["axis"] for j in joints) != _AXES:
            raise ValueError("the layout's joints aren't J1 to J6 about z, y, y, z, y, z")
        lengths = layout["lengths_m"]
        self.shoulder_height_m = lengths["desk_to_shoulder"]
        self.upper_arm_m = lengths["shoulder_to_elbow"]
        self.forearm_m = lengths["elbow_to_wrist"]
        self.flange_m = lengths["wrist_to_flange"]
        self.tool_m = lengths["wrist_to_flange"] + lengths["flange_to_grasp"]

        limits = {j["name"]: (j["min_rad"], j["max_rad"]) for j in joints}
        for name, (low, high) in (limits_rad or {}).items():
            if name not in limits:
                raise ValueError(f"unknown joint {name}")
            if not limits[name][0] <= low <= high <= limits[name][1]:
                raise ValueError(f"the limits for {name} must lie inside the layout's limits")
            limits[name] = (low, high)
        self.lower_rad, self.upper_rad = np.array([limits[name] for name in JOINT_NAMES], dtype=float).T
        if max(-self.lower_rad[[2, 4]].min(), self.upper_rad[[2, 4]].max()) >= math.pi:
            raise ValueError("J3 and J5 must stay short of folding back completely (180 degrees)")

    def points(self, q):
        """Positions along the arm, and the gripper's rotation matrix.

        q can hold many poses at once, with shape (..., 6). Positions are a dict
        of shoulder, elbow, wrist, flange and grasp, each (..., 3).
        """
        q = np.asarray(q, dtype=float)
        if q.shape[-1:] != (6,):
            raise ValueError("expected six joint angles")
        turn = _rotation_z(q[..., 0])
        upper_arm = turn @ _rotation_y(q[..., 1])
        forearm = turn @ _rotation_y(q[..., 1] + q[..., 2])
        hand = forearm @ _rotation_z(q[..., 3]) @ _rotation_y(q[..., 4]) @ _rotation_z(q[..., 5])

        shoulder = np.zeros(q.shape[:-1] + (3,))
        shoulder[..., 2] = self.shoulder_height_m
        elbow = shoulder + self.upper_arm_m * upper_arm[..., :, 2]
        wrist = elbow + self.forearm_m * forearm[..., :, 2]
        positions = {
            "shoulder": shoulder,
            "elbow": elbow,
            "wrist": wrist,
            "flange": wrist + self.flange_m * hand[..., :, 2],
            "grasp": wrist + self.tool_m * hand[..., :, 2],
        }
        return positions, hand

    def forward(self, q):
        """Pose of the gripper: position (3,) in meters and quaternion (4,)."""
        positions, rotation = self.points(q)
        if rotation.ndim != 2:
            raise ValueError("forward takes one pose; use points for many")
        return positions["grasp"], _matrix_to_quaternion(rotation)

    def inverse(self, position_m, quaternion, near=None):
        """Joint angles (6,) for a pose, or None if it can't be reached.

        Of the possible answers, this gives the one closest to the angles in
        `near`. Pass the present joint angles there while the arm is moving.
        Without `near`, it gives the one closest to the middle of the limits.

        The closest answer can still be far from `near`, for example when the
        path passes close to the J1 axis or a straight wrist. Compare them
        before moving.
        """
        near = self._near(near)
        solutions = self.inverse_all(position_m, quaternion, near)
        if len(solutions) == 0:
            return None
        return solutions[np.argmin(((solutions - near) ** 2).sum(axis=1))]

    def inverse_all(self, position_m, quaternion, near=None):
        """Every way to reach a pose within the joint limits, as an (n, 6) array.

        There are up to eight: the base facing the wrist or away from it, the
        elbow on either side, and the wrist bent either way. In some poses, two
        joints can trade angles freely. Those give endless answers, and only
        ones close to `near` are listed.
        """
        near = self._near(near)
        position = np.asarray(position_m, dtype=float)
        if position.shape != (3,) or not np.isfinite(position).all():
            raise ValueError("expected a position of three finite numbers")
        rotation = _quaternion_to_matrix(quaternion)

        x, y, z = (position - self.tool_m * rotation[:, 2]).tolist()
        height = z - self.shoulder_height_m
        radius = math.hypot(x, y)
        if radius > _ON_AXIS_M:
            facing = math.atan2(y, x)
            solutions = self._solve(facing, radius, height, rotation, near)
            solutions += self._solve(facing + math.pi, -radius, height, rotation, near)
        else:
            solutions = self._solve(near[0], 0.0, height, rotation, near)
            if not solutions:
                solutions = self._search_j1(height, rotation, near)
        return np.array(solutions).reshape(-1, 6)

    def _near(self, near):
        if near is None:
            return (self.lower_rad + self.upper_rad) / 2
        near = np.asarray(near, dtype=float)
        if near.shape != (6,) or not np.isfinite(near).all():
            raise ValueError("expected `near` to be six finite joint angles")
        return near

    def _search_j1(self, height, rotation, near):
        """Answers for a wrist on the J1 axis, from the J1 angle nearest to `near` that has any.

        As J1 turns, the other joints follow. The J1 angles that work form
        ranges, which end where J1, J4, J5 or J6 reaches a limit. Trying all of
        these ends, and the middles between them, finds every range.
        """
        ends = [self.lower_rad[0], self.upper_rad[0]]
        for _, _, forearm in self._solve_arm(0.0, 0.0, height, near):
            forearm_axis, tool_axis = forearm[:, 2], rotation[:, 2]
            for limits in (self.lower_rad, self.upper_rad):
                across = np.array([math.sin(limits[3]), -math.cos(limits[3]), 0.0])
                roll = np.array([math.sin(limits[5]), math.cos(limits[5]), 0.0])
                ends += _turns_to_reach(tool_axis, forearm @ across, 0.0)
                ends += _turns_to_reach(tool_axis, forearm_axis, math.cos(limits[4]))
                ends += _turns_to_reach(rotation @ roll, forearm_axis, 0.0)
        ends = [self._within_limits(0, end, near) for end in ends]
        ends = np.sort([end for end in ends if end is not None])
        options = np.concatenate([ends, (ends[:-1] + ends[1:]) / 2])
        for q1 in options[np.argsort(np.abs(options - near[0]))]:
            solutions = self._solve(q1, 0.0, height, rotation, near)
            if solutions:
                return solutions
        return []

    def _solve(self, q1, radius, height, rotation, near):
        """Answers with the base at q1 and the wrist `radius` in front of it."""
        q1 = self._within_limits(0, q1, near)
        if q1 is None:
            return []
        return [
            (q1, q2, q3, *wrist)
            for q2, q3, forearm in self._solve_arm(q1, radius, height, near)
            for wrist in self._solve_wrist(forearm.T @ rotation, near)
        ]

    def _solve_arm(self, q1, radius, height, near):
        """J2, J3 and the forearm's rotation, with the elbow on either side."""
        a, b = self.upper_arm_m, self.forearm_m
        cos_q3 = (radius**2 + height**2 - a**2 - b**2) / (2 * a * b)
        if abs(cos_q3) > 1 + 1e-9:
            return []
        bend = math.acos(max(-1.0, min(1.0, cos_q3)))

        solutions = []
        for q3 in {bend, -bend}:
            q2 = math.atan2(radius, height) - math.atan2(b * math.sin(q3), a + b * math.cos(q3))
            q2, q3 = self._within_limits(1, q2, near), self._within_limits(2, q3, near)
            if q2 is not None and q3 is not None:
                solutions.append((q2, q3, _rotation_z(q1) @ _rotation_y(q2 + q3)))
        return solutions

    def _solve_wrist(self, hand, near):
        """J4 to J6 for the hand's rotation relative to the forearm."""
        bend = math.atan2(math.hypot(hand[0, 2], hand[1, 2]), hand[2, 2])
        if bend < _STRAIGHT_WRIST_RAD:
            return self._solve_straight_wrist(math.atan2(hand[1, 0], hand[0, 0]), near)
        solutions = []
        for side in (1, -1):
            q4 = math.atan2(side * hand[1, 2], side * hand[0, 2])
            q6 = math.atan2(side * hand[2, 1], -side * hand[2, 0])
            wrist = [self._within_limits(i, q, near) for i, q in ((3, q4), (4, side * bend), (5, q6))]
            if None not in wrist:
                solutions.append(wrist)
        return solutions

    def _solve_straight_wrist(self, total, near):
        """J4 and J6 share the roll `total`. Keep J4 as close to `near` as the limits allow."""
        q5 = self._within_limits(4, 0.0, near)
        if q5 is None:
            return []
        solutions = []
        for turns in (-1, 0, 1):
            roll = total + turns * 2 * math.pi
            low = max(self.lower_rad[3], roll - self.upper_rad[5])
            high = min(self.upper_rad[3], roll - self.lower_rad[5])
            if low <= high:
                q4 = min(max(near[3], low), high)
                solutions.append((q4, q5, roll - q4))
        return solutions

    def _within_limits(self, joint, angle, near):
        """The same angle, plus or minus full turns, inside the joint's limits and closest to `near`."""
        low, high = self.lower_rad[joint], self.upper_rad[joint]
        best = None
        for turns in (-1, 0, 1):
            option = math.remainder(angle, 2 * math.pi) + turns * 2 * math.pi
            if low - _LIMIT_TOLERANCE_RAD <= option <= high + _LIMIT_TOLERANCE_RAD:
                option = min(max(option, low), high)
                if best is None or abs(option - near[joint]) < abs(best - near[joint]):
                    best = option
        return best


def _turns_to_reach(fixed, turning, target):
    """Angles about z that bring the dot product of `turning` with `fixed` to `target`."""
    along = fixed[0] * turning[0] + fixed[1] * turning[1]
    across = fixed[1] * turning[0] - fixed[0] * turning[1]
    size = math.hypot(along, across)
    needed = target - fixed[2] * turning[2]
    if size < 1e-12 or abs(needed) > size * (1 + 1e-12):
        return []
    middle = math.atan2(across, along)
    if abs(needed) > size * (1 - 1e-12):  # The two angles meet
        return [middle if needed > 0 else middle + math.pi]
    spread = math.acos(needed / size)
    return [middle - spread, middle + spread]


def _rotation_y(angle):
    c, s = np.cos(angle), np.sin(angle)
    matrix = np.zeros(np.shape(angle) + (3, 3))
    matrix[..., 0, 0], matrix[..., 0, 2] = c, s
    matrix[..., 1, 1] = 1.0
    matrix[..., 2, 0], matrix[..., 2, 2] = -s, c
    return matrix


def _rotation_z(angle):
    c, s = np.cos(angle), np.sin(angle)
    matrix = np.zeros(np.shape(angle) + (3, 3))
    matrix[..., 0, 0], matrix[..., 0, 1] = c, -s
    matrix[..., 1, 0], matrix[..., 1, 1] = s, c
    matrix[..., 2, 2] = 1.0
    return matrix


def _quaternion_to_matrix(quaternion):
    q = np.asarray(quaternion, dtype=float)
    if q.shape != (4,) or not np.isfinite(q).all():
        raise ValueError("expected a quaternion of four finite numbers")
    length = math.sqrt(q @ q)
    if abs(length - 1) > 1e-3:
        raise ValueError(f"expected a unit quaternion, got length {length:.4f}")
    w, x, y, z = (q / length).tolist()
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ])


def _matrix_to_quaternion(m):
    """Unit quaternion with w >= 0, from the largest component for accuracy."""
    xx, yy, zz = m[0, 0], m[1, 1], m[2, 2]
    squares = [1 + xx + yy + zz, 1 + xx - yy - zz, 1 - xx + yy - zz, 1 - xx - yy + zz]
    rows = [
        [squares[0], m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]],
        [m[2, 1] - m[1, 2], squares[1], m[0, 1] + m[1, 0], m[0, 2] + m[2, 0]],
        [m[0, 2] - m[2, 0], m[0, 1] + m[1, 0], squares[2], m[1, 2] + m[2, 1]],
        [m[1, 0] - m[0, 1], m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], squares[3]],
    ]
    q = np.array(rows[int(np.argmax(squares))])
    q /= np.linalg.norm(q)
    return -q if q[0] < 0 else q
