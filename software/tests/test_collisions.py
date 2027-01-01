"""Tests of the collision check.

They compare it with the physics model, and with distances measured here between points on the
surfaces of the shapes, without MuJoCo's own collision code.
"""

import json
import re
import time
from dataclasses import replace
from pathlib import Path

import mujoco
import numpy as np
import pytest

from open_robolab.collisions import FINGER_SKIN_M, SKIN_M, CollisionCheck
from open_robolab.kinematics import Kinematics
from open_robolab.settings import load_settings
from open_robolab.sim.scene import PARK_POSE_RAD, load_scene

HARDWARE = Path(__file__).resolve().parents[2] / "hardware"
SETTINGS = load_settings()
WORKING = np.array(list(SETTINGS.position_limits_rad.values())).T
FULL = np.array([[joint[k] for joint in SETTINGS.arm["joints"]] for k in ("min_rad", "max_rad")])
SPEED = np.array(list(SETTINGS.speed_limits_rad_s.values()))
WIDEST = SETTINGS.max_finger_opening_m
CLAMPS = {"left_clamp", "right_clamp"}
FINGERS = {"left_finger", "left_pad", "right_finger", "right_pad"}


@pytest.fixture(scope="module")
def check():
    return CollisionCheck(SETTINGS)


@pytest.fixture(scope="module")
def bare():
    """Without skins, so only real contact counts."""
    return CollisionCheck(SETTINGS, skin_m=0, finger_skin_m=0)


def random_poses(limits, count, seed):
    """Joint angles and finger openings, with extra ones at the limits."""
    rng = np.random.default_rng(seed)
    q, pick = rng.uniform(*limits, (count, 6)), rng.random((count, 6))
    return np.where(pick < 0.1, limits[0], np.where(pick > 0.9, limits[1], q)), rng.uniform(0, WIDEST, count)


# --- Against the physics model ------------------------------------------------

@pytest.mark.parametrize("limits", [WORKING, FULL], ids=["working limits", "full range"])
def test_agrees_with_the_physics_model(bare, limits):
    """The scene that the simulated arm runs in finds contact in exactly the same poses."""
    model, data = load_scene()
    objects = np.isin(model.jnt_type[model.body_jntadr[model.geom_bodyid]], mujoco.mjtJoint.mjJNT_FREE)
    objects &= model.body_jntnum[model.geom_bodyid] > 0
    model.geom_contype[objects] = model.geom_conaffinity[objects] = 0
    touching = 0
    for q, opening in zip(*random_poses(limits, 5000, seed=0)):
        data.qpos[:6] = q
        data.joint("left_finger").qpos[0] = data.joint("right_finger").qpos[0] = opening / 2
        mujoco.mj_fwdPosition(model, data)
        found = {frozenset(model.geom(g).name for g in pair) for pair in data.contact.geom[data.contact.dist < 0]}
        gaps = bare._gaps(bare._place(q, opening))
        names = {frozenset(bare._model.geom(g).name for g in pair) for pair in gaps}
        assert found == {pair for pair in names if not pair & CLAMPS}, q  # the scene has no clamps
        touching += bool(found)
    assert 500 < touching < 4500


# --- Against distances measured another way -----------------------------------

def surface(kind, size, spacing=0.004):
    """Points all over a box or an upright cylinder."""
    def line(half):
        return np.linspace(-half, half, max(2, int(np.ceil(2 * half / spacing)) + 1))

    if kind == mujoco.mjtGeom.mjGEOM_BOX:
        grid = np.stack(np.meshgrid(*map(line, size), indexing="ij"), -1).reshape(-1, 3)
        return grid[(np.isclose(np.abs(grid), size)).any(-1)]
    radius, half = size[:2]
    turns = np.linspace(0, 2 * np.pi, int(np.ceil(2 * np.pi * radius / spacing)), endpoint=False)
    rings = [(radius, z) for z in line(half)] + [(r, z) for r in line(radius) if 0 <= r < radius for z in (-half, half)]
    return np.array([(r * np.cos(t), r * np.sin(t), z) for r, z in rings for t in turns])


def distance(points, kind, size):
    """From each point to the surface of a box or cylinder, negative inside."""
    if kind == mujoco.mjtGeom.mjGEOM_BOX:
        out = np.abs(points) - size
    else:
        out = np.stack([np.hypot(points[:, 0], points[:, 1]) - size[0], np.abs(points[:, 2]) - size[1]], -1)
    return np.linalg.norm(np.maximum(out, 0), axis=-1) + np.minimum(out.max(-1), 0)


def test_agrees_with_distances_between_surface_points(check, bare):
    """Every pair with less than its skins between its points is found, and nothing far apart is."""
    model, data = bare._model, bare._data
    size, kind, skin = model.geom_size, model.geom_type, check._skin
    points = [surface(kind[g], size[g]) if model.geom(g).name != "desk" else None for g in range(model.ngeom)]
    compared = close = 0
    for q, opening in zip(*random_poses(WORKING, 300, seed=1)):
        gaps = check._gaps(check._place(q, opening))
        bare._gaps(bare._place(q, opening))  # moves the shapes
        place, turn = data.geom_xpos, data.geom_xmat.reshape(-1, 3, 3)
        for a in range(model.ngeom):
            for b in range(a + 1, model.ngeom):
                # Pairs that the arm's file leaves out can never appear in `gaps`
                if model.body_weldid[model.geom_bodyid[b]] == 0 or _joined(model, a, b):
                    continue
                reach = model.geom_rbound[a] + model.geom_rbound[b] + 0.03
                if model.geom(a).name != "desk" and np.linalg.norm(place[a] - place[b]) > reach:
                    assert (a, b) not in gaps
                    continue
                measured = min(distance((points[i] @ turn[i].T + place[i] - place[j]) @ turn[j], kind[j], size[j]).min()
                               for i, j in ((a, b), (b, a)) if points[i] is not None)
                compared += 1
                skins = skin[a] + skin[b]
                pair = (model.geom(a).name, model.geom(b).name)
                if measured < skins - 1e-4:
                    assert (a, b) in gaps, (pair, measured, q)
                    close += 1
                if (a, b) in gaps:
                    # Skins have sharp corners, and the points are up to 4 mm apart
                    assert measured < np.sqrt(3) * skins + 0.003, (pair, measured, q)
                    assert gaps[a, b] < max(measured, 0) + 0.002, (pair, measured, q)
    assert compared > 3000 and close > 200


def _joined(model, a, b):
    """Whether MuJoCo leaves this pair out, because the links meet at a joint or belong together."""
    bodies = model.geom_bodyid[a], model.geom_bodyid[b]
    links = [model.body_weldid[body] for body in bodies]
    parents = [model.body_weldid[model.body_parentid[link]] for link in links]
    excluded = {(int(s) >> 16, int(s) & 0xFFFF) for s in model.exclude_signature}
    return (links[0] == links[1] or bodies in excluded or bodies[::-1] in excluded
            or 0 not in links and (links[0] == parents[1] or links[1] == parents[0])
            or min(bodies) >= model.body("link6").id)


# --- Motions ------------------------------------------------------------------

def test_a_clear_motion_never_touches(check, bare):
    """Long and short random motions that the check allows, looked at in 100 or more places."""
    starts, openings = random_poses(WORKING, 3000, seed=2)
    ends, other_openings = random_poses(WORKING, 3000, seed=3)
    rng = np.random.default_rng(4)
    clear = blocked = 0
    for start, end, a, b in zip(starts, ends, openings, other_openings):
        if check.pose(start, a):
            continue
        end = start + (end - start) * rng.choice([0.01, 0.1, 1])
        hit = check.motion(start, end, a, b)
        touches = any(bare.pose(start + (end - start) * t, a + (b - a) * t) for t in np.linspace(0, 1, 100))
        assert hit or not touches
        clear, blocked = clear + (hit is None), blocked + bool(hit)
        if clear >= 300 and blocked >= 100:
            return
    pytest.fail("too few motions of one kind")


def test_does_not_jump_over_a_thin_obstacle(tmp_path):
    """Both ends are clear, but the way leads through a 2 mm wall."""
    path = tmp_path / "wall.json"
    path.write_text(json.dumps({"obstacles": {"left_clamp": {"min_m": [0.2, -0.001, 0], "max_m": [0.4, 0.001, 0.5]}}}))
    check = CollisionCheck(load_settings(path))
    left, right = (np.array([side * 0.6, 0.7, 1.2, 0, 1.2, 0]) for side in (1, -1))
    assert check.pose(left) is None and check.pose(right) is None
    assert "left_clamp" in check.motion(left, right)


def test_can_back_out_but_not_go_deeper(check):
    q = np.radians([0, 45, 90, 0, 45, 0])  # straight down, then lowered until the fingers are too close to the desk
    kinematics = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
    position, quaternion = kinematics.forward(q)
    at = {height: kinematics.inverse((position[0], 0, height), quaternion, near=q) for height in (0.0084, 0.0088, 0.02)}
    hit = check.pose(at[0.0088])
    assert "desk" in hit and set(hit[:2]) & FINGERS and hit.gap_m == pytest.approx(0.0008, abs=2e-4)
    assert check.motion(at[0.0088], at[0.02]) is None
    assert check.motion(at[0.0088], at[0.0088]) is None
    assert "desk" in check.motion(at[0.0088], at[0.0084])
    assert "desk" in check.motion(at[0.02], at[0.0088])


def test_opening_the_fingers_is_a_motion(check):
    """Some poses are clear with closed fingers only."""
    for q in random_poses(WORKING, 5000, seed=5)[0]:
        if check.pose(q, 0.0) is None and check.pose(q, WIDEST):
            assert check.motion(q, q, 0.0, WIDEST)
            assert check.motion(q, q, 0.0) is None
            return
    pytest.fail("no such pose found")


# --- On this desk -------------------------------------------------------------

def test_the_task_area_is_clear(check):
    """Gripper straight down, turned any way, over the whole task area, at the lowest grasp and above.

    Close to the base, the wide gripper must not point at it. Every place still has turns that fit.
    """
    kinematics = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
    for x in np.linspace(0.15, 0.29, 8):
        for y in np.linspace(-0.15, 0.15, 7):
            for height in (0.010, 0.030, 0.100):
                hits = []
                for turn in np.radians(range(-90, 90, 30)):
                    down = (0, np.cos(turn / 2), np.sin(turn / 2), 0), (0, -np.sin(turn / 2), np.cos(turn / 2), 0)
                    q = next(q for q in (kinematics.inverse((x, y, height), d) for d in down) if q is not None)
                    hits.append(check.pose(q, WIDEST))
                refused = [hit for hit in hits if hit]
                assert len(refused) < len(hits)
                assert not refused or x < 0.175, (x, y, height, refused)
                assert all(hit.first in ("base", "base_plate") for hit in refused)
    assert check.pose(PARK_POSE_RAD) is None


def test_the_walls_and_the_brace_stop_the_arm(check):
    """Stretched forward it would hit the rear wall, and leaning back the brace. Both are refused."""
    for end, obstacle in (([0, 75, 20, 0, 0, 0], "rear_wall"), ([0, -20, 20, 0, 0, 90], "brace")):
        end = np.radians(end)
        assert obstacle in check.pose(end, 0.0)
        assert obstacle in check.motion(PARK_POSE_RAD, end, 0.0)


def test_the_task_area_is_far_from_the_walls():
    """Gripper straight down and turned any way: nothing of the arm gets within 70 mm of a wall or the brace."""
    walls = {"rear_wall", "left_wall", "right_wall", "brace"}
    wider = {name: (np.array(low) - 0.07, np.array(high) + 0.07)
             for name, (low, high) in SETTINGS.obstacles_m.items() if name in walls}
    assert set(wider) == walls
    check = CollisionCheck(replace(SETTINGS, obstacles_m={**SETTINGS.obstacles_m, **wider}), skin_m=0, finger_skin_m=0)
    kinematics = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
    for x in (0.15, 0.22, 0.29):
        for y in np.linspace(-0.15, 0.15, 7):
            for height in (0.010, 0.100):
                for turn in np.radians(range(-90, 90, 30)):
                    down = (0, np.cos(turn / 2), np.sin(turn / 2), 0), (0, -np.sin(turn / 2), np.cos(turn / 2), 0)
                    q = next(q for q in (kinematics.inverse((x, y, height), d) for d in down) if q is not None)
                    assert not walls & set(check.pose(q, WIDEST) or ()), (x, y, height, np.degrees(turn))


def test_the_gripper_keeps_its_distance_from_everything_else():
    """The layout checks assumed a hand of 40 mm radius. The open fingers reach 50 mm.

    So the items on and under the desk are checked again here with the gripper's real shapes, made larger
    by the 30 mm that the layout asks for. The clamps are allowed to be closer.
    """
    desk, supporting = (json.loads((HARDWARE / f).read_text(encoding="utf-8")) for f in (
        "desk-layout/desk_layout.json", "supporting-hardware/supporting_hardware.json"))
    assert desk["zone_clearance_m"] == supporting["clearance_m"] == 0.030
    items = {**supporting["zones"], "leader base": desk["zones"]["leader base"], "screen": desk["zones"]["screen"]}
    margins = {name: supporting["close_items"].get(name, 0.030) for name in items}
    larger = {name: (np.array(box["min_m"]) - margins[name], np.array(box["max_m"]) + margins[name])
              for name, box in items.items()}
    check = CollisionCheck(replace(SETTINGS, obstacles_m={**SETTINGS.obstacles_m, **larger}), skin_m=0, finger_skin_m=0)
    allowed = 0
    for q in random_poses(WORKING, 20_000, seed=8)[0]:
        gaps = check._gaps(check._place(q, WIDEST))
        touched = {check._model.geom(g).name for pair in gaps for g in pair}
        others = [pair for pair in gaps if not {check._model.geom(g).name for g in pair} & set(items)]
        if not others:  # poses that hit the desk or the arm itself don't count
            allowed += 1
            assert not touched, np.degrees(q)
    assert allowed > 8000


def test_fits_in_one_update(check):
    """One motion at full speed must fit in the 5 ms between two joint commands, with time left for the rest."""
    poses, openings = random_poses(WORKING, 2000, seed=6)
    ways = np.sign(np.random.default_rng(7).uniform(-1, 1, poses.shape)) * SPEED * 0.005
    times = []
    for q, way, opening in zip(poses, ways, openings):
        begin = time.perf_counter()
        check.motion(q, q + way, opening)
        times.append(time.perf_counter() - begin)
    assert np.median(times) < 0.001


# --- Settings and bad input ---------------------------------------------------

def test_the_model_files_and_settings_describe_the_same_desk(bare):
    model, _ = load_scene()
    data = mujoco.MjData(model)
    mujoco.mj_kinematics(model, data)
    for name in ("desk", "base_plate", "table", "rear_wall", "left_wall", "right_wall", "brace"):
        half = np.abs(data.geom(name).xmat.reshape(3, 3)) @ model.geom(name).size  # the walls are turned boxes
        np.testing.assert_allclose(half, bare._model.geom(name).size, atol=1e-9)
        np.testing.assert_allclose(data.geom(name).xpos, bare._model.geom(name).pos, atol=1e-9)


def test_without_a_gripper(tmp_path):
    path = tmp_path / "bare_arm.json"
    path.write_text('{"gripper": {"max_opening_m": 0}}')
    check = CollisionCheck(load_settings(path))
    down = np.radians([0, 80, 100, 0, 0, 0])
    assert "palm" not in {check._model.geom(i).name for i in range(check._model.ngeom)}
    assert check.pose(PARK_POSE_RAD) is None
    assert check.motion(PARK_POSE_RAD, down)


def test_bad_input_is_refused(check, bare):
    good = np.array(PARK_POSE_RAD)
    for q in (np.zeros(5), [np.nan] * 6, [np.inf, 0, 0, 0, 0, 0]):
        with pytest.raises(ValueError):
            check.pose(q)
        with pytest.raises(ValueError):
            check.motion(good, q)
    with pytest.raises(ValueError):
        check.pose(good, np.nan)
    with pytest.raises(ValueError):
        CollisionCheck(SETTINGS, skin_m=-0.001)
    with pytest.raises(ValueError):
        bare.motion(good, good)  # without skins, thin things could be jumped over


def test_the_guide_gives_the_skins_in_use():
    text = (Path(__file__).resolve().parents[2] / "docs/collision-check.md").read_text(encoding="utf-8")
    assert [float(mm) / 1000 for mm in re.findall(r"^\| [^|]+ \| ([\d.]+) mm \|", text, re.M)] == [SKIN_M, FINGER_SKIN_M, 0]
