"""The launcher and the teleoperation demo, steered only by key presses or a virtual gamepad."""

import math
import os
import sys
import threading
import time

import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"  # no window

import pygame
from test_gamepad_input import VirtualGamepad, key
from test_recorder import SimpleRecorder, sessions

from open_robolab import launcher, teleoperation
from open_robolab.gamepad_input import CONTROLS
from open_robolab.kinematics import Kinematics
from open_robolab.launcher import DISCARD, GO_ON, RECORD, RESET, Launcher
from open_robolab.recorder import RecordingError
from open_robolab.settings import load_settings

SETTINGS = load_settings()
KINEMATICS = Kinematics(SETTINGS.arm)
CLOSE_ENOUGH_M = 0.006
SLOW_BELOW_M = 0.03


class Keyboard:
    def __init__(self):
        self._down = set()

    def hold(self, controls):
        wanted = {control.key for control in controls}
        for name in self._down - wanted:
            key(name, down=False)
        for name in wanted - self._down:
            key(name)
        self._down = wanted

    def press(self, button):
        key(button.key)
        key(button.key, down=False)


class Gamepad:
    def __init__(self):
        self._pad = VirtualGamepad()

    def hold(self, controls):
        self._pad.release()
        for control in controls:
            self._pad.press(control.pad)

    def press(self, button):
        self._pad.press(button.pad)


class Operator:
    """Does what a person would: looks where the gripper is, and presses what brings it closer to the goal."""

    def __init__(self, demo, device):
        self.demo, self.device = demo, device

    def step(self, controls=()):
        self.device.hold(controls)
        target = self.demo.read()
        assert target is not None
        self.demo.motion.send(target)

    def press(self, button):
        self.device.hold(())
        self.device.press(button)
        self.demo.motion.send(self.demo.read())
        self.step()

    def hold(self, does, seconds):
        end_s = time.perf_counter() + seconds
        while time.perf_counter() < end_s:
            self.step([control for control in CONTROLS if control.does == does])

    def gripper_m(self):
        return KINEMATICS.forward(self.demo.arm.latest_state().position_rad)[0]

    def object_m(self, name):
        return self.demo.arm.object_poses()[name][0]

    def go(self, x=None, y=None, z=None):
        end_s = time.perf_counter() + 15
        while True:
            assert time.perf_counter() < end_s, f"didn't get there: {self.demo.motion.status()}"
            here = self.gripper_m()
            left = [0.0 if goal is None else goal - at for goal, at in zip((x, y, z), here)]
            controls = [control for control in CONTROLS if control.part == "linear"
                        and left[control.axis] * control.sign > CLOSE_ENOUGH_M]
            if not controls:
                break
            if max(map(abs, left)) < SLOW_BELOW_M:
                controls += [control for control in CONTROLS if control.part == "slow"]
            self.step(controls)
        self.hold("nothing", 0.3)

    def pick_and_place(self, name, to_x, to_y):
        x, y, z = self.object_m(name)
        self.go(z=0.12)
        self.go(x=x, y=y)
        self.go(z=z)
        self.hold("Close the fingers", 1.0)
        self.go(z=0.12)
        assert self.object_m(name)[2] > z + 0.05, "it wasn't lifted"
        self.go(x=to_x, y=to_y)
        self.go(z=z + 0.002)
        self.hold("Open the fingers", 1.0)
        self.go(z=0.12)


def start(**options):
    return Launcher(SETTINGS, open_browser=False, **options)


@pytest.fixture
def simple_recorder(monkeypatch):
    monkeypatch.setattr(launcher, "Recorder", SimpleRecorder)


@pytest.mark.parametrize("device", [Keyboard, Gamepad])
def test_an_object_can_be_picked_and_placed(device, tmp_path, simple_recorder):
    with start(record_to=tmp_path / "s", task="move the block") as demo:
        operator = Operator(demo, device())
        before = {name: position for name, (position, _) in demo.arm.object_poses().items()}
        operator.press(RECORD)
        operator.pick_and_place("green_block", 0.32, 0.10)
        operator.press(RECORD)
        x, y, z = operator.object_m("green_block")
        assert math.dist((x, y), (0.32, 0.10)) < 0.02
        assert z == pytest.approx(before["green_block"][2], abs=0.001)  # it stands on the desk again
        for name in ("blue_cylinder", "weight"):
            assert operator.object_m(name) == pytest.approx(before[name], abs=0.001)
    [session] = sessions(tmp_path / "s")
    assert session["task"] == "move the block"


def shown(demo):
    return " / ".join(text for text, _ in demo.operator.messages)


def test_reset_button_puts_everything_back_and_opens_the_fingers():
    with start() as demo:
        operator = Operator(demo, Keyboard())
        before = demo.arm.scene_position()
        operator.hold("Close the fingers", 0.6)
        operator.hold("Move down", 0.6)
        assert abs(demo.arm.scene_position() - before).max() > 0.02
        operator.press(RESET)
        operator.hold("nothing", 0.3)  # neither the arm nor the fingers go back to the old target
        assert demo.arm.scene_position() == pytest.approx(before, abs=0.001)
        assert "The scene was reset" in shown(demo)


@pytest.mark.parametrize("button", [GO_ON, RESET])
def test_a_stopped_arm_moves_again_only_after_a_button(button):
    with start() as demo:
        operator = Operator(demo, Keyboard())
        demo.motion.stop("J6 is blocked or overloaded")
        operator.hold("nothing", 0.1)
        start_m = operator.gripper_m()
        operator.hold("Move down", 0.4)
        assert operator.gripper_m() == pytest.approx(start_m, abs=0.001)
        assert "Stopped: J6 is blocked or overloaded. Press Space or A" in shown(demo)
        operator.press(button)
        operator.hold("Move down", 0.4)
        assert operator.gripper_m()[2] < start_m[2] - 0.02
        assert "Stopped" not in shown(demo)


def test_buttons_do_not_clear_a_fault():
    with start() as demo:
        operator = Operator(demo, Keyboard())
        demo.arm.simulate_fault("emergency stop pressed")
        for button in (GO_ON, RESET):
            operator.press(button)
            operator.hold("Move down", 0.2)
            assert demo.motion.status().needs_resume
        assert "emergency stop pressed. Close this window, look at the arm" in shown(demo)


def test_recording_buttons(tmp_path, simple_recorder, capsys):
    with start(record_to=tmp_path / "s", task="move") as demo:
        operator = Operator(demo, Keyboard())
        operator.press(DISCARD)  # nothing to discard
        operator.press(RECORD)
        operator.hold("Move down", 0.3)
        operator.press(RESET)
        assert demo.recorder.recording and "before you reset" in shown(demo)
        assert "RECORDING: move" in shown(demo)
        operator.press(DISCARD)
        assert not demo.recorder.recording
        operator.press(RECORD)
        operator.hold("Move left", 0.4)
        operator.press(RECORD)
        operator.press(RECORD)  # left unfinished
        operator.hold("nothing", 0.2)
    [session] = sessions(tmp_path / "s")
    assert len(session["position"]) == pytest.approx(0.45 * 30, abs=8)
    printed = capsys.readouterr().out
    assert "The unfinished recording was discarded" in printed and "Saved 1 recording in" in printed


def test_the_recordings_that_cannot_be_saved_are_reported(tmp_path, simple_recorder):
    with pytest.raises(RecordingError, match="the disk is full"):
        with start(record_to=tmp_path / "s", task="break") as demo:
            operator = Operator(demo, Keyboard())
            operator.press(RECORD)
            operator.hold("nothing", 0.2)
            operator.press(RECORD)
            operator.hold("nothing", 0.5)
            assert "can't be saved: the disk is full" in shown(demo)
            operator.press(RECORD)
            assert not demo.recorder.recording


def test_without_a_recorder_the_demo_still_runs(monkeypatch, tmp_path, capsys):
    def missing(*_):
        raise RecordingError("recording needs LeRobot")

    monkeypatch.setattr(launcher, "Recorder", missing)
    with start(record_to=tmp_path, task="move") as demo:
        operator = Operator(demo, Keyboard())
        operator.press(RECORD)
        assert "Recording is off: recording needs LeRobot" in shown(demo)
        before_m = operator.gripper_m()
        operator.hold("Move down", 0.4)
        assert operator.gripper_m()[2] < before_m[2] - 0.02
    assert "Recording is off" in capsys.readouterr().out


def test_closing_the_window_ends_the_demo():
    with start() as demo:
        demo.read()
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        assert demo.read() is None


def test_an_error_in_the_arms_loop_ends_the_demo():
    def broken(state, command):
        raise RuntimeError("broken")

    with pytest.raises(RuntimeError, match="broken"):
        with start() as demo:
            demo.motion.watch(broken)
            end_s = time.perf_counter() + 5
            while demo.read() is not None:
                assert time.perf_counter() < end_s


def test_nothing_keeps_running_when_the_window_cannot_open(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "none_such")
    before = set(threading.enumerate())
    assert "can't open the input window" in teleoperation.main(["--no-browser"])
    assert not [thread for thread in set(threading.enumerate()) - before if thread.name in ("viewer", "motion control")]


def test_threads_do_not_hold_each_other_up_on_windows():
    with start():
        assert sys.getswitchinterval() >= 0.001  # Windows rounds less down to 0, which cut the rate to a tenth


def test_the_command_runs(capsys):
    assert teleoperation.main(["--no-browser", "--seconds", "0.5"]) == 0
    assert "of 200 updates per second" in capsys.readouterr().out
    assert "say in a few words" in teleoperation.main(["--no-browser", "--record", "--task", " "])
