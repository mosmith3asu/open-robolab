"""The quality check: good sessions pass, and each kind of bad one is refused with its reason.

Most sessions here come from the simulated arm with physics, and do on purpose what a person may do by mistake.
"""

import dataclasses
import json
import os
import subprocess
import sys
import time

import numpy as np
import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"  # no window

from test_recorder import SimpleRecorder, drawing_works, needs_lerobot, sessions
from test_tasks import ARM, SETTINGS, Placer, start, task_arm
from test_teleoperation import RECORD, Keyboard, Operator

from open_robolab import check_sessions, launcher, prepare_training
from open_robolab.check_sessions import (
    Report,
    check_folder,
    check_session,
    find_scene,
    main,
    rows_to_keep,
    summary,
)
from open_robolab.motion_control import MotionControl
from open_robolab.motion_target import JointTarget
from open_robolab.playback import Session, count_sessions, load_session, open_dataset
from open_robolab.recorder import ROWS_PER_S, Recorder
from open_robolab.robot import make_ready
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.tasks import FIRST_TEST_SCENE, HEIGHTS_M, SQUARE_CENTER_M, TASKS, task_scene

SAVED_SETTINGS = json.loads(json.dumps(dataclasses.asdict(SETTINGS)))


def check(session, **options):
    return check_session(session, SAVED_SETTINGS, **options)


class Demonstrator(Placer):
    """Records what it does, in the same form as a loaded session, but faster than real time."""

    def record(self, scene, do):
        self.start(scene)
        rows, wait = [], round(ARM.update_rate_hz / ROWS_PER_S, 6)
        count = 0

        def note(state, command):
            nonlocal count
            if command is not None:
                if count >= len(rows) * wait:
                    rows.append((state, command, self.arm.object_poses()))
                count += 1

        self.motion.watch(note)
        do(scene)
        self.motion.unwatch(note)
        now, later = rows[:-1], rows[1:]
        return Session(
            scene.command, ROWS_PER_S, ARM.joint_names,
            np.array([[*state.position_rad, state.finger_opening_m] for state, *_ in now]),
            np.array([[*command.position_rad, command.finger_opening_m] for _, command, _ in later]),
            {name: tuple(np.array([poses[name][part] for *_, poses in now]) for part in (0, 1)) for name in HEIGHTS_M})

    def wait(self, seconds):
        for _ in range(round(seconds * ARM.update_rate_hz)):
            self.motion.update()

    def grasp(self, scene, opening_m=0.03):
        name = scene.task.moves
        (x, y, _), z = scene.places[name], HEIGHTS_M[name] / 2
        self.go(x, y, 0.12, 0.08)
        self.go(x, y, z, 0.08)
        self.go(x, y, z, opening_m)
        self.wait(0.3)
        return x, y, z

    def place(self, z, let_go_z=None):
        self.go(*SQUARE_CENTER_M, 0.12, 0.03)
        let_go_z = z + 0.002 if let_go_z is None else let_go_z
        self.go(*SQUARE_CENTER_M, let_go_z, 0.03)
        self.go(*SQUARE_CENTER_M, let_go_z, 0.08)

    def leave(self):
        self.go(*SQUARE_CENTER_M, 0.12, 0.08)


@pytest.fixture(scope="module")
def demonstrator():
    with task_arm() as arm:
        yield Demonstrator(arm)


@pytest.fixture(scope="module")
def good(demonstrator):
    return demonstrator.record(task_scene(0), demonstrator.do)


def only_problem(session):
    [problem] = check(session).problems
    return problem


def edited(session, rows=slice(None), **changes):
    """The session with only these rows, such as an array of row numbers that repeats some."""
    parts = {"position": session.position[rows], "command": session.command[rows],
             "objects": {name: (place[rows], turn[rows]) for name, (place, turn) in session.objects.items()}}
    return dataclasses.replace(session, **{**parts, **changes})


# Good ones


@pytest.mark.parametrize("number", range(8))
def test_good_sessions_pass(demonstrator, number):
    report = check(demonstrator.record(task_scene(number), demonstrator.do))
    assert report.problems == () and report.good
    assert report.scene == task_scene(number)
    assert 0.8 < report.detour < 1.5


def test_a_session_steered_with_keys_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "Recorder", SimpleRecorder)
    with start(record_to=tmp_path / "s", first_scene=1) as demo:
        operator = Operator(demo, Keyboard())
        operator.press(RECORD)
        operator.pick_and_place("blue_cylinder", *SQUARE_CENTER_M)
        operator.press(RECORD)
    [saved] = sessions(tmp_path / "s")
    objects = saved["objects"].astype("float32").reshape(-1, 2, 7)
    report = check(Session(saved["task"], ROWS_PER_S, ARM.joint_names, saved["position"], saved["command"],
                           {name: (objects[:, k, :3], objects[:, k, 3:]) for k, name in enumerate(HEIGHTS_M)}))
    assert report.problems == () and report.scene.number == 1


# What went wrong with the object


def test_an_unfinished_task(good):
    problems = check(edited(good, slice(0, len(good.position) // 2))).problems
    assert any("isn't done at the end: the green block isn't on the yellow square" in problem for problem in problems)


def test_pushing_instead_of_lifting(demonstrator):
    def push(scene):
        x, y, z = demonstrator.grasp(scene)
        demonstrator.go(*SQUARE_CENTER_M, z, 0.03)
        demonstrator.go(*SQUARE_CENTER_M, z, 0.08)
        demonstrator.leave()

    assert "green block was pushed 10" in only_problem(demonstrator.record(task_scene(0), push))


def test_an_object_that_was_let_go_too_high(demonstrator):
    def drop_from(height_m):
        def drop(scene):
            *_, z = demonstrator.grasp(scene)
            demonstrator.place(z, let_go_z=z + height_m)
            demonstrator.leave()

        return demonstrator.record(task_scene(0), drop)

    assert check(drop_from(0.024)).good
    problem = only_problem(drop_from(0.034))
    assert "was dropped from 3" in problem or "fell" in problem


def test_an_object_that_fell(demonstrator):
    def fall(scene):
        *_, z = demonstrator.grasp(scene)
        demonstrator.place(z, let_go_z=0.08)
        demonstrator.leave()

    assert "the green block fell" in check(demonstrator.record(task_scene(0), fall)).problems


def test_a_second_grasp(demonstrator):
    def try_twice(scene):
        x, y, z = demonstrator.grasp(scene)
        demonstrator.go(x, y, z, 0.08)
        demonstrator.do(scene)

    assert "closed 2 times" in only_problem(demonstrator.record(task_scene(0), try_twice))


def test_a_gripper_that_stays_is_fine(demonstrator):
    def stay(scene):
        *_, z = demonstrator.grasp(scene)
        demonstrator.place(z)

    assert check(demonstrator.record(task_scene(0), stay)).good


def test_a_detour(demonstrator):
    def wander(scene):
        for x, y in 4 * ((0.22, 0.10), (0.22, -0.10)):
            demonstrator.go(x, y, 0.12, 0.08)
        demonstrator.do(scene)

    assert "times the direct one" in only_problem(demonstrator.record(task_scene(0), wander))


def test_fingers_that_never_closed(good):
    opened = good.position.copy()
    opened[:, -1] = 0.08
    assert "never closed" in only_problem(edited(good, position=opened))


# How the arm moved


@pytest.fixture(scope="module")
def paused(demonstrator):
    """Like a person at the keyboard, who thinks before each move."""
    def hesitate(scene):
        demonstrator.wait(3)
        *_, z = demonstrator.grasp(scene)
        demonstrator.wait(1.5)
        demonstrator.place(z)
        demonstrator.wait(1.5)
        demonstrator.leave()
        demonstrator.wait(3)

    return demonstrator.record(task_scene(0), hesitate)


def test_pauses_are_fine_and_can_be_cut(paused):
    report = check(paused)
    assert report.good and report.longest_pause_s > 2.5
    cut = edited(paused, rows_to_keep(paused))
    assert paused.seconds - cut.seconds > 7
    assert check(cut).good and check(cut).longest_pause_s < 0.4
    # Nothing but standing still is gone, and the rows still follow each other as before
    assert abs(np.diff(cut.position, axis=0)).max() <= abs(np.diff(paused.position, axis=0)).max() + 1e-9
    assert abs(cut.command[:-1] - cut.position[1:]).max() <= abs(paused.command[:-1] - paused.position[1:]).max() + 0.01


def test_a_pause_stays_if_something_happens_in_it(paused):
    place, turn = paused.objects["blue_cylinder"]
    place = place.copy()
    place[40:, 0] += 0.005  # during the first pause
    moved = edited(paused, objects={**paused.objects, "blue_cylinder": (place, turn)})
    assert set(range(80)) <= set(rows_to_keep(moved)) and not set(range(80)) <= set(rows_to_keep(paused))
    assert "hardly moved for" in only_problem(moved)


def test_a_very_slow_session(good):
    times = np.linspace(0, len(good.position) - 1, 150 * ROWS_PER_S)

    def slow(values):
        return np.column_stack([np.interp(times, np.arange(len(values)), column) for column in values.T])

    problems = check(edited(good, position=slow(good.position), command=slow(good.command),
                            objects={name: tuple(map(slow, pose)) for name, pose in good.objects.items()})).problems
    assert any("without the pauses" in problem for problem in problems)


def test_a_gap(good):
    rows = np.arange(len(good.position))
    middle = int(np.argmax(abs(np.diff(good.position[:, 0]))))  # while J1 is fastest
    assert "arm jumps" in only_problem(edited(good, np.delete(rows, slice(middle, middle + 12))))


def test_values_that_are_no_numbers(good):
    broken = good.position.copy()
    broken[5, 2] = np.nan
    assert "aren't numbers" in only_problem(edited(good, position=broken))


# Scenes


def test_scenes_are_recognized_by_their_places(good):
    assert find_scene(good) == task_scene(0)
    assert find_scene(dataclasses.replace(good, task=TASKS[1].command)) is None
    assert find_scene(dataclasses.replace(good, objects={})) is None
    assert "numbered scenes" in only_problem(dataclasses.replace(good, task="wave"))


def test_no_two_scenes_look_alike():
    places = np.array([[value for name in HEIGHTS_M for value in task_scene(number).places[name][:2]]
                       for number in range(2 * FIRST_TEST_SCENE)])
    for number in (*range(100), *range(FIRST_TEST_SCENE, FIRST_TEST_SCENE + 100)):
        apart = abs(places - places[number]).max(axis=1)
        apart[number] = 1
        same_command = np.arange(len(places)) % 2 == number % 2
        assert apart[same_command].min() > check_sessions.SAME_PLACE_M


def test_scenes_for_testing_are_refused(demonstrator):
    problem = only_problem(demonstrator.record(task_scene(FIRST_TEST_SCENE), demonstrator.do))
    assert "scene 1000 is for testing" in problem


# The summary


def report(number, scene, *problems):
    return Report(number, task_scene(scene) if scene is not None else None, 9.0, 0.5, 1.2, problems)


def test_the_summary_says_what_to_record():
    reports = [report(0, 0), report(1, 1, "bad"), report(2, 2, "bad"), report(3, 3), report(4, 2), report(5, None, "bad")]
    lines, complete = summary(reports, "mine", scenes=8)
    text = "\n".join(lines)
    assert not complete
    assert "3 of 6 sessions are good. 3 of the 8 scenes" in text
    assert "Record again: scene 1." in text and '--record "mine" --scene 1' in text  # scene 2 was done again already
    assert "Not recorded yet: scene 4 to 7." in text and "--scene 4" in text
    assert "for training: [0, 3, 4]" in text

    lines, complete = summary([*reports, report(6, 1)], "mine", scenes=4)
    assert complete and not any("ecord" in line for line in lines[1:])


# With LeRobot


def test_a_folder_without_sessions(tmp_path):
    assert "no recorded sessions" in main([str(tmp_path)])


class Pictures:
    """Two cameras with shapes that the simulated ones don't have. "side" can be broken."""

    names, width_px, height_px = ("top", "side"), 96, 64

    def __init__(self):
        self.broken, self._taken = "", 0

    def capture(self):
        self._taken += 1
        moving = np.tile(np.arange(96, dtype=np.uint8) * 2, (64, 1))
        moving = np.repeat(np.roll(moving, self._taken, axis=1)[..., None], 3, axis=2)
        side = {"": moving, "black": np.zeros_like(moving), "frozen": np.roll(moving, -self._taken, axis=1)}
        return {"top": moving, "side": side[self.broken]}

    def painter(self):
        return None


@needs_lerobot
def test_saved_pictures_of_any_size(tmp_path, capsys):
    """Saves short sessions for real. They fail for other reasons too, so only the pictures count here."""
    cameras = Pictures()
    with task_arm() as arm:
        make_ready(arm)
        motion = MotionControl(arm, SETTINGS)
        with Recorder(tmp_path / "s", motion, SETTINGS, cameras, arm.object_poses) as recorder:
            for cameras.broken in ("", "black", "frozen"):
                arm.place_objects(task_scene(0).poses())
                motion.reset(arm.reset_scene)
                recorder.begin(task_scene(0).command)
                goal = np.array(arm.latest_state().position_rad) + 0.2
                motion.send(JointTarget(arm.latest_state().time_s, "test", tuple(goal), 0.08, once=True))
                for _ in range(200):
                    motion.update()
                recorder.keep()
    reports = check_folder(tmp_path / "s")
    about_pictures = [[problem for problem in report.problems if "camera" in problem or "pictures" in problem]
                      for report in reports]
    assert about_pictures == [[], ["a picture of the side camera has only one color"],
                              ["the pictures of the side camera never change"]]
    assert [report.scene.number for report in reports] == [0, 0, 0]
    assert main([str(tmp_path / "s"), "--scenes", "2"]) == 1
    shown = capsys.readouterr().out
    assert "Session 0, scene 0: NOT GOOD" in shown and "Not recorded yet: scene 1." in shown

    for video in (tmp_path / "s").rglob("*.mp4"):
        video.write_bytes(b"broken")
    # In a new program, because this one still has the videos open
    done = subprocess.run([sys.executable, "-m", "open_robolab.check_sessions", str(tmp_path / "s")],
                          capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
    assert done.returncode == 1 and done.stdout.count("pictures can't be read") == 3, done.stderr


@needs_lerobot
def test_a_good_session_passes_after_saving(tmp_path):
    """The whole way, in real time, with the pictures of the simulated cameras."""
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    scene = task_scene(2)
    with task_arm(real_time=True) as arm:
        make_ready(arm)
        with (MotionControl(arm, SETTINGS) as motion,
              Recorder(tmp_path / "s", motion, SETTINGS, SimulatedCameras(arm, size_px=96), arm.object_poses) as recorder):
            arm.place_objects(scene.poses())
            motion.reset(arm.reset_scene)
            recorder.begin(scene.command)
            RealTime(arm, motion).do(scene)
            recorder.keep()
    [report] = check_folder(tmp_path / "s")
    assert report.problems == () and report.scene == scene
    assert main([str(tmp_path / "s"), "--scenes", "1"]) == 1  # scene 0 is missing

    original = load_session(tmp_path / "s")
    for _ in range(2):  # the second time replaces the first copy
        assert prepare_training.main([str(tmp_path / "s")]) == 0
    copy = load_session(tmp_path / "s-training")
    rows = rows_to_keep(original)
    assert len(rows) < len(original.position)
    np.testing.assert_allclose(copy.position, original.position[rows], atol=1e-6)
    np.testing.assert_allclose(copy.command, original.command[rows], atol=1e-6)
    pictures, others = open_dataset(tmp_path / "s"), open_dataset(tmp_path / "s-training")
    for k in range(0, len(rows), 20):  # each picture still belongs to its row
        for camera in pictures.meta.camera_keys:
            difference = (pictures[int(rows[k])][camera] - others[k][camera]).abs().mean()
            assert float(difference) < 0.03
    assert count_sessions(tmp_path / "s") == 1
    assert "isn't an earlier copy" in prepare_training.main([str(tmp_path / "s-training"), "--to", str(tmp_path / "s")])


class RealTime(Placer):
    def __init__(self, arm, motion):
        self.arm, self.motion = arm, self
        self._motion = motion

    def update(self):
        time.sleep(1 / ARM.update_rate_hz)
        return self._motion.status()

    def send(self, target):
        self._motion.send(dataclasses.replace(target, time_s=time.perf_counter()))
        time.sleep(0.02)  # until the status is about this target
