"""Check whether the arm would touch the desk, its walls, its clamps or itself (used by motion control, S6).

    check = CollisionCheck(load_settings())
    check.pose(q, opening_m)               # None if clear, else the closest pair of parts
    check.motion(q_now, q_next, opening_m)  # the same, for the whole way from one to the other

It only does geometry, so it works for the simulated and the real arm, and without a running simulation.
The shapes are the ones in the simulation's files, each made larger by a skin. Two parts count as too
close when their skins touch. Explained in docs/collision-check.md.
"""

import math
from typing import NamedTuple

import mujoco
import numpy as np

from open_robolab.settings import Settings
from open_robolab.sim.scene import GRIPPER, build_spec, without_name_warnings

SKIN_M = 0.005
FINGER_SKIN_M = 0.001  # less, because the fingers have to pick things up from the desk
DESK_THICKNESS_M = 0.024  # as in the simulated scene. The top is at z = 0
_SHAPES = {  # how many of a shape's sizes grow with the skin
    mujoco.mjtGeom.mjGEOM_SPHERE: 1,
    mujoco.mjtGeom.mjGEOM_CAPSULE: 1,
    mujoco.mjtGeom.mjGEOM_ELLIPSOID: 3,
    mujoco.mjtGeom.mjGEOM_CYLINDER: 2,
    mujoco.mjtGeom.mjGEOM_BOX: 3,
}


class Collision(NamedTuple):
    """Two parts that touch or are too close, by their names in the MuJoCo files."""

    first: str
    second: str
    gap_m: float  # about how far apart they are. Below 0 they overlap


class CollisionCheck:
    """The arm with its gripper, the desk, and the obstacles in the testbed settings.

    gripper: MuJoCo file of the gripper. It is left out if the settings say that none is fitted.
    skin_m: added all around every part of the arm and every obstacle, but not the desk.
    finger_skin_m: the same for the fingers.

    Links that meet at a joint aren't compared with each other. The joint limits have to keep those
    apart, so check these first. Held objects aren't included. Use one object per thread.
    """

    def __init__(self, settings: Settings, gripper=GRIPPER, skin_m=SKIN_M, finger_skin_m=FINGER_SKIN_M):
        if not (0 <= skin_m < math.inf and 0 <= finger_skin_m < math.inf):
            raise ValueError("a skin can't be negative")
        with without_name_warnings():
            spec = build_spec(gripper if settings.max_finger_opening_m > 0 else None, desk=None)
            for geom in list(spec.geoms):
                if geom.contype == 0 and geom.conaffinity == 0:  # only drawn
                    spec.delete(geom)
            _add_boxes(spec, settings)
            plain = spec.compile()
            tool = plain.body("link6").id  # this body and the ones after it are the tool
            fingers = {plain.body(i).name for i in range(tool + 1, plain.nbody)
                       if plain.body_weldid[i] != plain.body_weldid[tool]}

            def skin_of(geom, body):
                return 0.0 if geom == "desk" else finger_skin_m if body in fingers else skin_m

            for geom in spec.geoms:
                _grow(geom, skin_of(geom.name, geom.parent.name))
            self._model = model = spec.compile()
        self._data = mujoco.MjData(model)
        self._tool = tool
        self._skin = np.array([skin_of(model.geom(i).name, model.body(model.geom_bodyid[i]).name)
                               for i in range(model.ngeom)])

        # The finger joints go from closed to open together
        self._fingers = model.jnt_range[6:].copy()
        self._widest_m = 0.0
        if len(self._fingers):
            self._model_opening_m = float(model.actuator("gripper").ctrlrange[1])
            self._widest_m = min(settings.max_finger_opening_m, self._model_opening_m)
        self._reach_m = self._reaches()
        moving = model.body_weldid[model.geom_bodyid] != 0
        # Between two checked poses no point may move further than this, or it could pass through something
        self._step_m = 2 * self._skin[moving].min()

    def pose(self, q, finger_opening_m=None) -> Collision | None:
        """The closest pair of parts that touch or are too close at these joint angles, or None.

        Without `finger_opening_m`, the fingers are fully open.
        """
        gaps = self._gaps(self._place(q, finger_opening_m))
        return self._closest(gaps) if gaps else None

    def motion(self, start, end, start_opening_m=None, end_opening_m=None) -> Collision | None:
        """The first collision on the way, with all joints moving in proportion, or None.

        Parts that are already too close at the start may move apart, but not closer. So the arm can
        always be driven out again. Use `pose` to find out about the start itself. Without
        `end_opening_m`, the fingers stay as they are.
        """
        if self._step_m <= 0:
            raise ValueError("a motion can only be checked with skins above 0")
        first = self._place(start, start_opening_m)
        last = self._place(end, start_opening_m if end_opening_m is None else end_opening_m)
        change = last - first
        longest_m = self._reach_m @ np.abs(change[:6]) + np.abs(change[6:]).sum()
        steps = math.ceil(longest_m / self._step_m)
        allowed = self._gaps(first) if steps else {}
        for i in range(1, steps + 1):
            gaps = self._gaps(first + change * (i / steps))
            closer = {pair: gap for pair, gap in gaps.items() if gap < allowed.get(pair, math.inf)}
            if closer:
                return self._closest(closer)
        return None

    def _place(self, q, opening_m):
        """Every joint's position in the model, with the fingers' ones after the arm's."""
        opening_m = self._widest_m if opening_m is None else opening_m
        q = np.asarray(q, dtype=float)
        # Without this, a joint angle that isn't a number would count as clear
        if q.shape != (6,) or not np.isfinite(q).all() or not math.isfinite(opening_m):
            raise ValueError("expected six finite joint angles and a finite finger opening")
        if not len(self._fingers):
            return q
        share = min(max(opening_m / self._model_opening_m, 0.0), 1.0)
        return np.concatenate([q, self._fingers[:, 0] + share * (self._fingers[:, 1] - self._fingers[:, 0])])

    def _gaps(self, place):
        """The gap of every pair of parts whose skins touch."""
        model, data = self._model, self._data
        data.qpos[:] = place
        mujoco.mj_kinematics(model, data)
        mujoco.mj_collision(model, data)
        gaps = {}
        if data.ncon:
            for (a, b), overlap in zip(data.contact.geom.tolist(), data.contact.dist.tolist()):
                if min(model.geom_bodyid[a], model.geom_bodyid[b]) >= self._tool:
                    continue  # the gripper's own parts
                gap = overlap + self._skin[a] + self._skin[b]
                pair = min(a, b), max(a, b)
                gaps[pair] = min(gap, gaps.get(pair, math.inf))
        return gaps

    def _closest(self, gaps):
        a, b = min(gaps, key=gaps.get)
        return Collision(self._model.geom(a).name, self._model.geom(b).name, float(gaps[a, b]))

    def _reaches(self):
        """For each arm joint, the longest distance in meters from its axis to anything it moves."""
        model = self._model
        reach = np.zeros(model.nbody)  # from a body's origin
        for body in reversed(range(1, model.nbody)):
            for geom in np.flatnonzero(model.geom_bodyid == body):
                reach[body] = max(reach[body], np.linalg.norm(model.geom_pos[geom]) + model.geom_rbound[geom])
            for joint in np.flatnonzero(model.jnt_bodyid == body):
                if model.jnt_type[joint] == mujoco.mjtJoint.mjJNT_SLIDE:
                    reach[body] += np.abs(model.jnt_range[joint]).max()
            parent = model.body_parentid[body]
            reach[parent] = max(reach[parent], np.linalg.norm(model.body_pos[body]) + reach[body])
        return reach[model.jnt_bodyid[:6]]


def _add_boxes(spec, settings):
    """The desk and the obstacles, in the arm's base frame."""
    low, high = settings.desk_min_m, settings.desk_max_m
    boxes = {"desk": ((*low, -DESK_THICKNESS_M), (*high, 0.0)), **settings.obstacles_m}
    for name, corners in boxes.items():
        low, high = np.array(corners, dtype=float)
        spec.worldbody.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, pos=(low + high) / 2, size=(high - low) / 2)


def _grow(geom, skin_m):
    if geom.type not in _SHAPES or not np.isnan(geom.fromto[0]):
        raise ValueError(f"can't add a skin to {geom.name!r}: use a box, cylinder, capsule, sphere or ellipsoid, "
                         "placed by pos and size")
    size = np.array(geom.size)
    size[:_SHAPES[geom.type]] += skin_m
    geom.size = size
