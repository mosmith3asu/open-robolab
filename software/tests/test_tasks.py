"""The VLA's tasks: numbered scenes, the check whether a task is done, and what the cameras see of them."""

import json
import math
import os
import pickle
import subprocess
import sys
import time

import mujoco
import numpy as np
import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"  # no window

from test_recorder import SimpleRecorder, drawing_works, messages, needs_lerobot, sessions
from test_teleoperation import RECORD, RESET, Keyboard, Operator, shown

from open_robolab import launcher, playback, teleoperation
from open_robolab.kinematics import Kinematics
from open_robolab.launcher import DISCARD, Launcher
from open_robolab.motion_control import MotionControl, MotionState
from open_robolab.motion_target import GripperPose
from open_robolab.recorder import Recorder
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import TASK_DESK, load_scene
from open_robolab.tasks import FIRST_TEST_SCENE, HEIGHTS_M, SQUARE_CENTER_M, START_X_M, START_Y_M, TASKS, task_scene

SETTINGS = load_settings()
ARM = SETTINGS.arm_description()
KINEMATICS = Kinematics(SETTINGS.arm, SETTINGS.position_limits_rad)
TOOL_DOWN = (0.0, 0.0, 1.0, 0.0)


def task_arm(**options):
    return PhysicsArm(ARM, desk=TASK_DESK, **{"real_time": False, **options})


def everything(arm):
    """The complete state of the physics, including what it carries over between steps."""
    values = np.zeros(mujoco.mj_stateSize(arm.model, mujoco.mjtState.mjSTATE_INTEGRATION))
    mujoco.mj_getState(arm.model, arm.copy_scene(), values, mujoco.mjtState.mjSTATE_INTEGRATION)
    return values[1:]  # without the time


class Placer:
    """Does a task with single moves, as fast as the computer can."""

    def __init__(self, arm):
        make_ready(arm)
        self.arm, self.motion = arm, MotionControl(arm, SETTINGS)

    def start(self, scene):
        self.arm.place_objects(scene.poses())
        self.motion.reset(self.arm.reset_scene)

    def go(self, x, y, z, opening_m):
        self.motion.send(GripperPose(self.arm.latest_state().time_s, "test", (x, y, z), TOOL_DOWN, opening_m, once=True))
        for _ in range(4000):
            status = self.motion.update()
            if status.state is MotionState.ARRIVED:
                return
            assert status.state is not MotionState.STOPPED, status.reason
        raise AssertionError("it didn't arrive")

    def do(self, scene):
        name = scene.task.moves
        (x, y, _), z = scene.places[name], HEIGHTS_M[name] / 2
        self.go(x, y, 0.12, 0.08)
        self.go(x, y, z, 0.08)
        self.go(x, y, z, 0.03)
        for _ in range(60):  # for the grip to get firm
            self.motion.update()
        self.go(x, y, 0.12, 0.03)
        self.go(*SQUARE_CENTER_M, 0.12, 0.03)
        self.go(*SQUARE_CENTER_M, z + 0.002, 0.03)
        assert scene.missing(self.arm.object_poses(), self.arm.latest_state().finger_opening_m)
        self.go(*SQUARE_CENTER_M, z + 0.002, 0.08)
        self.go(*SQUARE_CENTER_M, 0.12, 0.08)


# The scenes


def test_a_number_always_gives_the_same_scene():
    # Written down once, so that a change of the code can't silently change the scenes
    assert task_scene(0).places == {"green_block": (0.22, 0.105, 0.0), "blue_cylinder": (0.22, -0.105, 0.0)}
    assert task_scene(7) == task_scene(7)
    assert task_scene(7) != task_scene(8)
    with pytest.raises(ValueError):
        task_scene(-1)


def test_scenes_cover_the_task_evenly():
    scenes = [task_scene(number) for number in range(48)]
    kinds = [(scene.command, scene.places["green_block"][1] > 0) for scene in scenes]
    for first in range(45):
        assert len(set(kinds[first:first + 4])) == 4
    assert {scene.command for scene in scenes} == {task.command for task in TASKS}
    for kind in set(kinds):  # each command and side meets near and far, inside and outside
        moved = np.array([scene.places[scene.task.moves][:2] for scene, k in zip(scenes, kinds) if k == kind])
        shares = ((abs(moved) - [START_X_M[0], START_Y_M[0]])
                  / [START_X_M[1] - START_X_M[0], START_Y_M[1] - START_Y_M[0]])
        for column in shares.T:
            assert np.histogram(column, 3, (0, 1))[0].min() >= 2, kind


@pytest.mark.parametrize("first", [0, FIRST_TEST_SCENE])
def test_objects_start_inside_the_task_area_and_at_rest(first):
    low, high = (0.150, -0.150), (0.290, 0.150)  # in hardware/desk-layout/desk_layout.json
    with task_arm() as arm:
        for number in range(first, first + 24):
            scene = task_scene(number)
            arm.place_objects(scene.poses())
            arm.reset_scene()
            data = arm.copy_scene()
            for name in HEIGHTS_M:
                geom = arm.model.geom(name)
                turn = data.geom(name).xmat.reshape(3, 3)
                reach = (abs(turn) @ geom.size)[:2] if name == "green_block" else geom.size[:1]
                assert (data.body(name).xpos[:2] - reach > low).all() and (data.body(name).xpos[:2] + reach < high).all()
            for _ in range(20):
                arm.next_state()
            for name, (position, _) in arm.object_poses().items():
                assert position == pytest.approx(scene.poses()[name][0], abs=5e-4)
            assert "isn't on the yellow square" in scene.missing(arm.object_poses(), 0.08)


def test_a_scene_resets_the_same_way_every_time():
    """After other scenes, and after the objects and the arm were moved, down to the last digit."""
    with task_arm() as arm:
        placer = Placer(arm)
        seen = {}
        for number in (3, 4, 3, 1000, 4, 3):
            placer.start(task_scene(number))
            start = everything(arm)
            np.testing.assert_array_equal(seen.setdefault(number, start), start)
            placer.do(task_scene(number))
    with task_arm() as arm:  # in a new program too
        arm.place_objects(task_scene(4).poses())
        arm.reset_scene()
        np.testing.assert_array_equal(everything(arm), seen[4])


def test_unknown_objects_are_refused():
    with task_arm() as arm, pytest.raises(ValueError, match="no weight"):
        arm.place_objects({"weight": ((0.2, 0, 0), (1, 0, 0, 0))})


# Doing the tasks


@pytest.mark.parametrize("first", range(4))
def test_the_arm_can_do_the_task_in_every_kind_of_scene(first):
    with task_arm() as arm:
        placer = Placer(arm)
        for number in (first, first + 4, FIRST_TEST_SCENE + first):
            scene = task_scene(number)
            placer.start(scene)
            placer.do(scene)
            assert scene.missing(arm.object_poses(), arm.latest_state().finger_opening_m) == ""


def test_what_counts_as_done():
    scene = task_scene(0)
    x, y = SQUARE_CENTER_M
    flat, other = (1, 0, 0, 0), scene.poses()["blue_cylinder"]

    def missing(position=(x, y, 0.02), quaternion=flat, blue=other, opening_m=0.08):
        return scene.missing({"green_block": (position, quaternion), "blue_cylinder": blue}, opening_m)

    assert missing() == ""
    assert missing((x + 0.037, y - 0.037, 0.02)) == ""
    assert "isn't on the yellow square" in missing((x + 0.039, y, 0.02))
    assert "doesn't stand" in missing((x, y, 0.05))
    assert "doesn't stand" in missing((x, y, 0.02), (math.cos(0.1), math.sin(0.1), 0, 0))
    assert missing((x, y, 0.02), (math.cos(0.7), 0, 0, math.sin(0.7))) == ""  # turned, but upright
    assert "fingers" in missing(opening_m=0.05)
    assert "blue cylinder was pushed" in missing(blue=((0.22, -0.12, 0.03), flat))


# Pictures


def test_the_square_views_are_cut_from_the_whole_views():
    """Finds every corner of the objects in both, by calculation."""
    model, data = load_scene(desk=TASK_DESK)
    cuts = {"scene": (688, 70, 720), "wrist": (420, 0, 1080)}  # in hardware/cameras/cameras.json
    points = np.random.default_rng(1).uniform((0.15, -0.15, 0), (0.29, 0.15, 0.1), (50, 3))
    for name, (left, top, side) in cuts.items():
        whole, square = model.camera(name), model.camera(f"{name}_square")
        place, turn = data.camera(name).xpos, data.camera(name).xmat.reshape(3, 3)
        np.testing.assert_allclose(data.camera(f"{name}_square").xmat, data.camera(name).xmat)
        seen = (points - place) @ turn
        x, y = seen[:, 0] / -seen[:, 2], seen[:, 1] / seen[:, 2]  # right and down
        focal_px = 540 / math.tan(math.radians(whole.fovy[0]) / 2)
        in_whole = np.column_stack([960 + focal_px * x, 540 + focal_px * y])
        fx, fy, cx, cy = model.cam_intrinsic[square.id] / model.cam_sensorsize[square.id][0] * side
        in_square = np.column_stack([side / 2 - cx + fx * x, side / 2 - cy + fy * y])
        np.testing.assert_allclose(in_square, in_whole - [left, top], atol=0.1)


LOOK = """
import os, pickle, sys
if sys.platform == "linux" and not os.environ.get("DISPLAY"):
    os.environ.setdefault("MUJOCO_GL", "egl")
paint, moments = pickle.load(sys.stdin.buffer)
pickle.dump([paint(moment) for moment in moments], sys.stdout.buffer)
"""


def test_everything_that_matters_is_in_the_pictures():
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    with task_arm() as arm:
        cameras = SimulatedCameras(arm)
        moments = []
        for number in range(8):
            arm.place_objects(task_scene(number).poses())
            arm.reset_scene()
            moments.append(cameras.capture())
    # In a second program, as for recordings, because the way to draw has to be chosen before MuJoCo is loaded
    done = subprocess.run([sys.executable, "-c", LOOK], input=pickle.dumps((cameras.painter(), moments)),
                          capture_output=True, check=True, env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
    for pictures in pickle.loads(done.stdout):
        assert {name: picture.shape for name, picture in pictures.items()} == {
            "scene": (512, 512, 3), "wrist": (512, 512, 3)}
        red, green, blue = pictures["scene"].astype(int).transpose(2, 0, 1)
        arm = np.zeros((512, 512), bool)
        arm[:220, 280:] = True  # the arm
        for seen in ((green > 1.5 * red) & (green > 1.5 * blue) & (green > 60),  # the block
                     (blue > 1.5 * red) & (blue > 60) & ~arm,  # the cylinder
                     (red > 200) & (green > 180) & (blue < 100)):  # the square
            assert seen.sum() > 1000


# In the demo


@pytest.fixture
def simple_recorder(monkeypatch):
    monkeypatch.setattr(launcher, "Recorder", SimpleRecorder)


def start(**options):
    return Launcher(SETTINGS, open_browser=False, **{"first_scene": 0, **options})


def test_recording_one_scene_after_another(tmp_path, simple_recorder):
    with start(record_to=tmp_path / "s") as demo:
        operator = Operator(demo, Keyboard())
        operator.press(RECORD)
        operator.press(RECORD)  # too early
        assert demo.recorder.recording and "RECORDING scene 0: put the green block" in shown(demo)
        assert "Not done yet: the green block isn't on the yellow square" in shown(demo) and "Not saved" in shown(demo)
        operator.pick_and_place("green_block", *SQUARE_CENTER_M)
        assert " / Done. Move the gripper up, then save" in shown(demo)
        operator.press(RECORD)
        assert not demo.recorder.recording
        assert "Scene 1: put the blue cylinder on the yellow square" in shown(demo)
        for name, (position, _) in task_scene(1).poses().items():
            assert operator.object_m(name) == pytest.approx(position, abs=0.001)
        operator.press(RECORD)
        operator.press(DISCARD)
        assert "Scene 1:" in shown(demo)  # the same again
    [session] = sessions(tmp_path / "s")
    assert session["task"] == TASKS[0].command
    assert messages(tmp_path / "s")[0]["objects"] == ["green_block", "blue_cylinder"]
    begin, end = session["objects"][0].reshape(2, 7), session["objects"][-1].reshape(2, 7)
    assert begin[0, :3] == pytest.approx(task_scene(0).poses()["green_block"][0], abs=0.001)
    assert end[0, :2] == pytest.approx(SQUARE_CENTER_M, abs=0.02)


def test_an_interrupted_recording_is_not_saved(tmp_path, simple_recorder):
    with start(record_to=tmp_path / "s") as demo:
        operator = Operator(demo, Keyboard())
        operator.press(RECORD)
        operator.hold("Move down", 0.2)
        demo.recorder._interruption = "the computer paused for 0.3 s"
        demo.arm.place_objects({"green_block": ((*SQUARE_CENTER_M, 0.02), (1, 0, 0, 0))})
        demo.motion.reset(demo.arm.reset_scene)
        operator.press(RECORD)
        assert "Not saved" in shown(demo) and "Not done yet: the recording ended before" in shown(demo)
    assert sessions(tmp_path / "s") == []


def test_practice_goes_on_after_a_finished_scene():
    with start(first_scene=1000) as demo:
        operator = Operator(demo, Keyboard())
        operator.press(RESET)
        assert "Scene 1000:" in shown(demo)
        demo.arm.place_objects({"green_block": ((*SQUARE_CENTER_M, 0.02), (1, 0, 0, 0))})
        demo.motion.reset(demo.arm.reset_scene)
        operator.press(RESET)
        assert "Scene 1001:" in shown(demo)


def test_the_command_goes_on_where_the_folder_ends(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(teleoperation, "launch", lambda options, run, scene=None: started.append(
        (options.record, scene)))
    monkeypatch.chdir(tmp_path)
    for folder, count in (("recordings/vla-tasks", 3), ("mine", 5)):
        (tmp_path / folder / "meta").mkdir(parents=True)
        (tmp_path / folder / "meta/info.json").write_text(json.dumps({"total_episodes": count}))
    for arguments in ("--record", "--vla-tasks", "--vla-tasks --record", "--vla-tasks --record mine",
                      "--vla-tasks --record new", "--vla-tasks --record mine --scene 9"):
        teleoperation.main(arguments.split())
    assert started == [("recordings/teleoperation", None), (None, 0), ("recordings/vla-tasks", 3), ("mine", 5),
                       ("new", 0), ("mine", 9)]
    assert "needs --vla-tasks" in teleoperation.main(["--scene", "1"])
    assert "for testing" in teleoperation.main(["--vla-tasks", "--record", "--scene", "1000"])
    assert "start at 0" in teleoperation.main(["--vla-tasks", "--scene", "-1"])


@needs_lerobot
def test_playback_puts_the_objects_where_they_were(tmp_path, monkeypatch):
    """Record a scene with other places than the usual ones, save it, load it, and play it back."""
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    scene = task_scene(6)
    with task_arm(real_time=True) as arm:
        make_ready(arm)
        with (MotionControl(arm, SETTINGS) as motion,
              Recorder(tmp_path / "s", motion, SETTINGS, SimulatedCameras(arm, size_px=64), arm.object_poses) as recorder):
            def go(x, y, z, opening_m):
                motion.send(GripperPose(time.perf_counter(), "test", (x, y, z), TOOL_DOWN, opening_m, once=True))
                asked_s = motion.status().time_s
                while motion.status().time_s == asked_s or motion.status().state is not MotionState.ARRIVED:
                    assert motion.status().state is not MotionState.STOPPED
                    time.sleep(0.01)

            arm.place_objects(scene.poses())
            motion.reset(arm.reset_scene)
            recorder.begin(scene.command)
            x, y, _ = scene.places["green_block"]
            go(x, y, 0.10, 0.08)
            go(x, y, 0.02, 0.08)
            go(x, y, 0.021, 0.03)
            time.sleep(0.3)
            go(*SQUARE_CENTER_M, 0.08, 0.03)
            go(*SQUARE_CENTER_M, 0.022, 0.03)
            go(*SQUARE_CENTER_M, 0.022, 0.08)
            assert scene.missing(arm.object_poses(), 0.08) == ""
            recorder.keep()

    ends = []
    real_play = playback.play

    def play_and_look(motion, session):
        real_play(motion, session)
        ends.append(motion._arm.object_poses())

    monkeypatch.setattr(playback, "play", play_and_look)
    assert playback.main([str(tmp_path / "s"), "--no-browser"]) == 0
    assert scene.missing(ends[0], 0.08) == ""
