"""Recording sessions, saving them in LeRobot's format, and playing them back.

The tests of the format need LeRobot (`pip install -e "software[record]"`) and are skipped without it. The
others replace the program that saves the sessions with a simple one.
"""

import importlib.util
import json
import pickle
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from test_motion_control import ARM, KINEMATICS, SETTINGS, START, TOOL_DOWN, Drive

from open_robolab.check_sessions import main as check_sessions
from open_robolab.motion_control import MotionControl, MotionState
from open_robolab.motion_target import GripperPose
from open_robolab.playback import PlaybackError, Session, load_session, main, play
from open_robolab.recorder import LONGEST_GAP_S, ROWS_PER_S, Recorder, RecordingError
from open_robolab.robot import make_ready
from open_robolab.session_writer import lock_folder
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.sim.no_physics import NoPhysicsArm
from open_robolab.sim.physics import PhysicsArm

HAS_LEROBOT = importlib.util.find_spec("lerobot") is not None
needs_lerobot = pytest.mark.skipif(not HAS_LEROBOT, reason="LeRobot isn't installed")

# Saves the raw messages instead of a LeRobot dataset
SIMPLE_WRITER = """
import json, pickle, sys
description = pickle.load(sys.stdin.buffer)
print(json.dumps(["ready", ""]), flush=True)
with open(description["folder"], "wb") as file:
    pickle.dump(description, file)
    while True:
        try:
            message = pickle.load(sys.stdin.buffer)
        except EOFError:
            break
        pickle.dump(message, file)
        if isinstance(message, dict):
            if message["task"] == "break":
                print(json.dumps(["failed", "the disk is full"]), flush=True)
                sys.exit(1)
            print(json.dumps(["saved", ""]), flush=True)
"""


class SimpleRecorder(Recorder):
    _writer_command = (sys.executable, "-c", SIMPLE_WRITER)


def messages(path):
    """The description, and what came after it."""
    with open(path, "rb") as file:
        found = []
        while True:
            try:
                found.append(pickle.load(file))
            except EOFError:
                return found[0], found[1:]


def sessions(path):
    return [message for message in messages(path)[1] if isinstance(message, dict)]


class Pictures:
    """Stands in for real cameras, which deliver finished pictures."""

    names, width_px, height_px = ("left", "right"), 64, 48
    shown = 0

    def capture(self):
        self.shown += 1
        return {"left": np.full((48, 64, 3), min(self.shown * 5, 255), np.uint8),
                "right": np.full((48, 64, 3), 200, np.uint8)}

    def painter(self):
        return None


# Taking notes


def test_rows_hold_what_the_arm_did_and_was_told(tmp_path):
    drive = Drive()
    seen = []
    drive.motion.watch(lambda state, command: seen.append((state, command)))
    with SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS) as recorder:
        recorder.begin("  move left ")
        assert recorder.recording
        drive.steer(lambda: drive.velocity((0, 0.1, 0), opening=0.06), 1.0)
        length_s = recorder.keep()
        assert not recorder.recording
    [session] = sessions(tmp_path / "s")
    assert session["task"] == "move left"
    assert length_s == pytest.approx(1.0, abs=0.05)
    assert len(session["position"]) == len(session["command"]) == round(length_s * ROWS_PER_S)
    start_s = seen[0][0].time_s
    for row in range(len(session["position"])):
        # Each row is the first update at or after its time. Its action is the command one row later
        state, _ = next(pair for pair in seen if pair[0].time_s >= start_s + row / ROWS_PER_S - 1e-6)
        _, command = next(pair for pair in seen if pair[0].time_s >= start_s + (row + 1) / ROWS_PER_S - 1e-6)
        np.testing.assert_array_equal(session["position"][row], [*state.position_rad, state.finger_opening_m])
        np.testing.assert_array_equal(session["velocity"][row], state.velocity_rad_s)
        np.testing.assert_array_equal(session["command"][row], [*command.position_rad, command.finger_opening_m])
        np.testing.assert_array_equal(session["command_velocity"][row], command.velocity_rad_s)


def test_only_kept_sessions_are_saved(tmp_path):
    drive = Drive()
    with SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS) as recorder:
        for task, end in (("first", recorder.keep), ("second", recorder.drop), ("third", recorder.keep)):
            recorder.begin(task)
            drive.steer(lambda: drive.velocity(), 0.3)
            end()
        recorder.begin("unfinished")
        drive.steer(lambda: drive.velocity(), 0.3)
    assert recorder.waiting == 0
    assert [session["task"] for session in sessions(tmp_path / "s")] == ["first", "third"]


def test_the_writer_pauses_during_a_session(tmp_path):
    drive = Drive()
    with SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS) as recorder:
        for end in (recorder.keep, recorder.drop):
            recorder.begin("wait")
            drive.steer(lambda: drive.velocity(), 0.2)
            end()
    kinds = [message if isinstance(message, str) else "session" for message in messages(tmp_path / "s")[1]]
    assert kinds == ["pause", "go on", "session", "pause", "go on"]


def test_mistakes_are_refused(tmp_path):
    drive = Drive()
    with SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS) as recorder:
        with pytest.raises(ValueError, match="task"):
            recorder.begin(" ")
        with pytest.raises(RecordingError, match="no session"):
            recorder.keep()
        recorder.begin("one")
        with pytest.raises(RecordingError, match="already"):
            recorder.begin("two")
        with pytest.raises(RecordingError, match="nothing was recorded"):
            recorder.keep()
    with pytest.raises(RecordingError, match="closed"):
        recorder.begin("late")


def test_a_reset_or_fault_ends_the_recording(tmp_path):
    drive = Drive()
    with SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS) as recorder:
        for interrupt in (lambda: drive.motion.reset(drive.arm.reset_scene), lambda: drive.arm.simulate_fault("test")):
            recorder.begin("move")
            drive.steer(lambda: drive.velocity((0, 0.1, 0)), 0.5)
            assert recorder.interruption == ""
            interrupt()
            drive.steer(lambda: drive.velocity(), 0.5)
            assert "stopped following" in recorder.interruption
            assert recorder.keep() == pytest.approx(0.5, abs=0.05)
    first, _ = sessions(tmp_path / "s")
    assert np.abs(np.diff(first["position"], axis=0)).max() < 0.1  # no jump back to the start


def test_pauses_of_the_computer(tmp_path):
    drive = Drive()
    with SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS) as recorder:
        for pause_s in (0.08, LONGEST_GAP_S + 0.02):
            recorder.begin("pause")
            drive.steer(lambda: drive.velocity(), 0.5)
            drive.arm._time_s += pause_s
            drive.steer(lambda: drive.velocity(), 0.5)
            assert ("paused" in recorder.interruption) == (pause_s > LONGEST_GAP_S)
            recorder.keep()
    short, long = sessions(tmp_path / "s")
    assert len(short["position"]) == pytest.approx(1.08 * ROWS_PER_S, abs=1)  # rows stay on the clock
    assert len(long["position"]) == pytest.approx(0.5 * ROWS_PER_S, abs=1)


def test_a_failure_while_saving_is_reported(tmp_path):
    drive = Drive()
    recorder = SimpleRecorder(tmp_path / "s", drive.motion, SETTINGS)
    recorder.begin("break")
    drive.steer(lambda: drive.velocity(), 0.2)
    recorder.keep()
    end_s = time.perf_counter() + 10
    while not recorder.failure and time.perf_counter() < end_s:
        time.sleep(0.01)
    with pytest.raises(RecordingError, match="disk is full"):
        recorder.begin("more")
    with pytest.raises(RecordingError, match="disk is full"):
        recorder.close()


def test_a_writer_that_dies_is_noticed(tmp_path):
    class Broken(Recorder):
        _writer_command = (sys.executable, "-c", "")

    with pytest.raises(RecordingError, match="ended unexpectedly"):
        Broken(tmp_path / "s", Drive().motion, SETTINGS)


@pytest.mark.skipif(HAS_LEROBOT, reason="LeRobot is installed")
def test_without_lerobot_it_says_what_to_install(tmp_path):
    with pytest.raises(RecordingError, match=r"software\[record\]"):
        Recorder(tmp_path / "s", Drive().motion, SETTINGS)


# Cameras


def test_simulated_cameras_only_note_the_scene():
    with PhysicsArm(ARM, real_time=False) as arm:
        cameras = SimulatedCameras(arm)
        moment = cameras.capture()
        np.testing.assert_array_equal(moment, arm.copy_scene().qpos)
        make_ready(arm)
        assert not np.array_equal(moment, cameras.capture())  # a copy, not a view
        pickle.loads(pickle.dumps(cameras.painter()))
        with pytest.raises(ValueError, match="scene, wrist"):
            SimulatedCameras(arm, names=("side",))


# Playing back


def a_session(end, seconds=1.0):
    """From START to `end`, at an even pace."""
    share = np.linspace(0, 1, round(seconds * ROWS_PER_S) + 1)[:, None]
    rows = np.hstack([START + share * (np.asarray(end) - START), 0.08 - 0.05 * share])
    return Session("test", ROWS_PER_S, ARM.joint_names, rows[:-1], rows[1:])


def test_playback_goes_to_the_start_and_then_the_end():
    session = a_session(START + 0.2)
    with NoPhysicsArm(ARM) as arm:
        make_ready(arm)
        with MotionControl(arm, SETTINGS) as motion:
            seen = []
            motion.watch(lambda state, _: seen.append([*state.position_rad, state.finger_opening_m]))
            play(motion, session)
            assert motion.status().state is MotionState.ARRIVED
    np.testing.assert_allclose(seen[-1], session.command[-1], atol=0.002)
    seen = np.array(seen)
    for row in session.position:  # it passed through every recorded position
        assert np.abs(seen - row).max(1).min() < 0.01


def test_playback_stops_when_the_arm_does():
    with NoPhysicsArm(ARM, START) as arm:
        make_ready(arm)
        with MotionControl(arm, SETTINGS) as motion:
            motion.stop("someone pressed stop")
            with pytest.raises(PlaybackError, match="someone pressed stop"):
                play(motion, a_session(START + 0.2))


def test_playback_says_what_is_missing(tmp_path):
    with pytest.raises(PlaybackError, match="no recorded sessions"):
        load_session(tmp_path)
    assert "no recorded sessions" in main([str(tmp_path), "--no-browser"])


# With LeRobot


@needs_lerobot
def test_all_sessions_are_saved_after_the_demo_was_stopped(tmp_path):
    """Also those that were still waiting."""
    program = """
import os, sys, time
sys.path.insert(0, sys.argv[2])
from test_recorder import SETTINGS, Drive, Pictures, Recorder
drive = Drive()
recorder = Recorder(sys.argv[1], drive.motion, SETTINGS, Pictures())
for task in ("one", "two", "three"):
    recorder.begin(task)
    drive.steer(lambda: drive.velocity((0, 0.1, 0)), 1.0)
    recorder.keep()
while not recorder._outbox.empty():
    time.sleep(0.01)
time.sleep(0.2)
os._exit(0)  # as if it was killed, without waiting for the writer
"""
    folder = tmp_path / "blocks"
    subprocess.run([sys.executable, "-c", program, folder, str(Path(__file__).parent)], check=True)
    end_s = time.perf_counter() + 60
    while not (lock := lock_folder(folder)) and time.perf_counter() < end_s:
        time.sleep(0.1)
    assert lock
    lock.release()
    assert [load_session(folder, k).task for k in range(3)] == ["one", "two", "three"]


@needs_lerobot
def test_a_folder_that_is_in_use_is_refused(tmp_path):
    folder = tmp_path / "blocks"
    (folder / "meta").mkdir(parents=True)
    (folder / "meta/info.json").write_text('{"total_episodes": 1}')
    lock = lock_folder(folder)
    with pytest.raises(RecordingError, match="still saves"):
        Recorder(folder, Drive().motion, SETTINGS, Pictures())
    assert "still being saved" in check_sessions([str(folder)])
    lock.release()


@needs_lerobot
def test_a_dataset_with_pictures(tmp_path):
    from lerobot.configs.types import FeatureType
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    from lerobot.utils.feature_utils import dataset_to_policy_features

    folder = tmp_path / "blocks"
    recorded = []
    drive = Drive()
    for tasks in (("pick up the green block", "push it"), ("pick up the green block",)):  # the second run adds to it
        with Recorder(folder, drive.motion, SETTINGS, Pictures()) as recorder:
            for task in tasks:
                recorder.begin(task)
                drive.motion.watch(note := lambda state, _: recorded.append(state.position_rad))
                drive.steer(lambda: drive.velocity((0, 0.1, 0)), 1.0)
                drive.motion.unwatch(note)
                recorder.keep()

    dataset = LeRobotDataset("local/blocks", root=folder)
    assert dataset.num_episodes == 3 and dataset.fps == ROWS_PER_S
    assert [dataset.meta.episodes[k]["tasks"] for k in range(3)] == [["pick up the green block"], ["push it"],
                                                                     ["pick up the green block"]]
    kinds = {name: feature.type for name, feature in dataset_to_policy_features(dataset.meta.features).items()}
    assert kinds == {"observation.state": FeatureType.STATE, "action": FeatureType.ACTION,
                     "observation.images.left": FeatureType.VISUAL,
                     "observation.images.right": FeatureType.VISUAL}
    first = dataset[0]
    assert first["task"] == "pick up the green block"
    np.testing.assert_allclose(first["observation.state"][:6], recorded[0], atol=1e-6)
    # Every picture belongs to its row: the left one gets brighter by 5 per row
    rows = [dataset[row] for row in range(dataset.meta.episodes[0]["length"])]
    brightness = [float(row["observation.images.left"].mean()) * 255 for row in rows]
    np.testing.assert_allclose(brightness, 10 + 5 * np.arange(len(rows)), atol=4)
    assert rows[0]["observation.images.right"].shape == (3, 48, 64)

    notes = json.loads((folder / "meta/open_robolab.json").read_text(encoding="utf-8"))
    assert notes["settings"]["max_finger_opening_m"] == SETTINGS.max_finger_opening_m
    with pytest.raises(RecordingError, match="other cameras"):
        Recorder(folder, drive.motion, SETTINGS)
    (tmp_path / "other").mkdir()
    (tmp_path / "other/file.txt").write_text("mine")
    with pytest.raises(RecordingError, match="isn't empty"):
        Recorder(tmp_path / "other", drive.motion, SETTINGS)
    session = load_session(folder, 1)
    assert session.task == "push it" and session.joint_names == ARM.joint_names
    with pytest.raises(PlaybackError, match="holds 3"):
        load_session(folder, 3)


def drawing_works():
    code = ("import os, sys; sys.platform == 'linux' and not os.environ.get('DISPLAY') and "
            "os.environ.setdefault('MUJOCO_GL', 'egl'); import mujoco; "
            "mujoco.Renderer(mujoco.MjModel.from_xml_string('<mujoco/>'))")
    return subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


@needs_lerobot
def test_a_recorded_pick_up_works_again(tmp_path):
    """The whole way: move the block with physics and both cameras, save, load, reset, and play back."""
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")

    def block():
        return arm.object_poses()["green_block"][0]

    def go(position_m, opening_m):
        motion.send(GripperPose(time.perf_counter(), "test", position_m, TOOL_DOWN, opening_m, once=True))
        asked_s = motion.status().time_s
        while motion.status().time_s == asked_s or motion.status().state is not MotionState.ARRIVED:
            assert motion.status().state is not MotionState.STOPPED or motion.status().time_s == asked_s
            time.sleep(0.01)

    with PhysicsArm(ARM) as arm:
        make_ready(arm)
        with MotionControl(arm, SETTINGS) as motion:
            with Recorder(tmp_path / "s", motion, SETTINGS, SimulatedCameras(arm, size_px=96)) as recorder:
                motion.reset(arm.reset_scene)
                recorder.begin("pick up the green block")
                go((0.22, 0.10, 0.10), 0.08)
                go((0.22, 0.10, 0.02), 0.08)
                go((0.22, 0.10, 0.021), 0.0)
                time.sleep(0.3)  # for the grip to get firm
                go((0.25, 0.0, 0.15), 0.0)
                recorder.keep()
                lifted = block()
            assert lifted[2] > 0.1
            session = load_session(tmp_path / "s")
            motion.reset(arm.reset_scene)
            assert block()[2] < 0.03
            play(motion, session)
            np.testing.assert_allclose(block(), lifted, atol=0.005)

    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    dataset = LeRobotDataset("local/s", root=tmp_path / "s")
    start, end = (dataset[row]["observation.images.scene"] for row in (0, len(dataset) - 1))
    assert start.shape == (3, 96, 96) and float(abs(start - end).mean()) > 0.01
    assert KINEMATICS.forward(session.position[-1][:6])[0][2] > 0.1
