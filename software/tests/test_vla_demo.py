"""The VLA demo: what a typed text means, the window for typing, and the arm that follows a typed command.

A program that knows where the objects are stands in for the tuned model. It gets the same questions, and does a
task only if it is given the exact sentence.
"""

import math
import os
import sys
import time

import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"  # no window

import pygame
from test_gamepad_input import key

from open_robolab import vla_demo
from open_robolab.command_input import STOP, CommandInput
from open_robolab.launcher import Launcher
from open_robolab.settings import load_settings
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.tasks import SQUARE_CENTER_M, TASKS, understand
from open_robolab.vla_demo import VlaDemo
from open_robolab.vla_runner import VlaError, VlaRunner

SETTINGS = load_settings()
GREEN, BLUE = TASKS

KNOWING_MODEL = """
import json, pickle, sys, time
import mujoco
import numpy as np
from open_robolab.kinematics import Kinematics
from open_robolab.settings import load_settings
from open_robolab.tasks import HEIGHTS_M, SQUARE_CENTER_M, TASKS

def say(kind, content):
    print(json.dumps([kind, content]), flush=True)

about = pickle.load(sys.stdin.buffer)
if about["model"] == "broken":
    time.sleep(0.5)
    say("failed", "no such model")
    sys.exit(1)
if about["model"] == "slow":
    time.sleep(3600)
settings = load_settings()
arm = Kinematics(settings.arm, settings.position_limits_rad)
model = about["painter"]._model
data = mujoco.MjData(model)
say("ready", {"rows": 50, "seconds": 0.1, "device": "none", "tuned": True})

def goal(name, tool, opening):
    thing, half = data.body(name).xpos, HEIGHTS_M[name] / 2
    there = np.array(SQUARE_CENTER_M)
    if np.hypot(*(thing[:2] - there)) < 0.01 and abs(thing[2] - half) < 0.004:
        return (*thing[:2], tool[2]), 0.08  # let go
    if np.linalg.norm(thing - tool) < 0.015 and opening < 0.056:  # it is held
        if np.hypot(*(tool[:2] - there)) > 0.005:
            return ((*tool[:2], 0.12) if tool[2] < 0.10 else (*there, 0.12)), 0.03
        return (*there, half), 0.03
    if np.hypot(*(tool[:2] - thing[:2])) > 0.006:
        return (*thing[:2], 0.12), 0.08
    return (*thing[:2], half), (0.03 if tool[2] < half + 0.004 else 0.08)

while True:
    try:
        question = pickle.load(sys.stdin.buffer)
    except EOFError:
        break
    state = question["state"]
    rows = np.tile(state, (50, 1))
    data.qpos[:] = question["moment"]
    mujoco.mj_kinematics(model, data)
    for task in TASKS:
        if question["task"] == task.command:
            tool = arm.forward(state[:6])[0]
            place, opening = goal(task.moves, tool, state[6])
            way, joints = np.array(place) - tool, state[:6]
            for k in range(50):  # a straight line at 0.15 m/s
                share = min(1, 0.15 * (k + 1) / 30 / max(np.linalg.norm(way), 1e-9))
                joints = arm.inverse(tool + share * way, (0.0, 0.0, 1.0, 0.0), joints)
                rows[k] = [*joints, opening]
    say("actions", {"number": question["number"], "rows": rows.tolist(), "seconds": 0.1})
"""


class KnowingRunner(VlaRunner):
    _model_command = (sys.executable, "-c", KNOWING_MODEL)


# What a text means


@pytest.mark.parametrize("text, task", [
    ("put the green block on the yellow square", GREEN),
    ("Put the BLUE cylinder on the yellow square.", BLUE),
    ("please move the green block onto the yellow square", GREEN),
    ("put the blue cylindr on teh yelow square", None),  # "teh" is too short to guess
    ("put the blue cylindr on the yelow sqare", BLUE),
    ("blue cylinder, yellow square", BLUE),
    ("don't put the green block on the yellow square", None),
    ("put the green block next to the yellow square", None),
    ("take the green block off the yellow square", None),
    ("put the green block on the red square", None),
    ("put the black block on the yellow square", None),
    ("put the red cylinder on the yellow square", None),
    ("put the yellow square on the green block", None),
    ("put it on the yellow square", None),
    ("put the object on the yellow square", None),
    ("move the green block", None),
    ("put the on yellow square", None),
    ("put the green block on the yellow square and the blue cylinder too", None),
    ("?!", None),
])
def test_a_text_becomes_an_exact_command_or_is_refused(text, task):
    meant, why_not = understand(text)
    assert meant is task
    assert bool(why_not) == (task is None)
    if task is None:
        assert GREEN.command in why_not and BLUE.command in why_not


# The window


def type_in(text):
    for letter in text:
        pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text=letter))


def press(name):
    key(name)
    key(name, down=False)


def test_typing_in_the_window():
    with CommandInput([task.command for task in TASKS]) as window:
        type_in("put the grx")
        press("backspace")
        assert window.read() == "" and window.text == "put the gr"
        type_in("een")
        press("return")
        assert window.read() == "put the green" and window.text == ""
        press("return")  # nothing typed
        assert window.read() == ""
        press("down")
        press("down")
        press("down")
        window.read()
        assert window.text == GREEN.command
        press("up")
        press("return")
        assert window.read() == BLUE.command


def test_held_keys_repeat_but_a_button_counts_once():
    with CommandInput([]) as window:
        type_in("abcdef")
        for _ in range(3):
            key("backspace")
        key("escape")
        window.read()
        assert window.text == "abc" and window.pressed == (STOP,)
        key("escape")
        window.read()
        assert window.pressed == ()
        key("escape", down=False)
        window.read()
        press("escape")
        window.read()
        assert window.pressed == (STOP,)
        type_in("x" * 500)
        window._next_screen_s = 0
        window.messages = (("a long text " * 40, True),)
        window.read()  # draws, although nothing fits
        press("up")  # no known commands
        window.read()


# The demo


class Session:
    """The demo as the command starts it, but with the stand-in."""

    def __init__(self, model="knowing", scene=1000):
        self.launcher = Launcher(SETTINGS, open_browser=False, first_scene=scene, typed=True)
        self.model = model

    def __enter__(self):
        self.demo = self.launcher.__enter__()
        self.vla = KnowingRunner(self.demo.arm, self.demo.motion, SETTINGS, SimulatedCameras(self.demo.arm),
                                 model=self.model, wait=False)
        self.vla.__enter__()
        self.steps = VlaDemo(self.demo, self.vla)
        return self

    def __exit__(self, *error):
        self.vla.__exit__(*error)
        return self.launcher.__exit__(*error)

    def enter(self, text):
        type_in(text)
        press("return")

    def until(self, said, seconds=25.0):
        end_s = time.perf_counter() + seconds
        while said not in self.demo.progress[0]:
            assert time.perf_counter() < end_s, (self.demo.progress, self.demo.motion.status())
            self.step()

    def step(self):
        text = self.demo.read()
        assert text is not None
        self.steps.step(text)

    def wait(self, seconds):
        end_s = time.perf_counter() + seconds
        while time.perf_counter() < end_s:
            self.step()

    def off_the_square_m(self, task):
        return math.dist(self.demo.arm.object_poses()[task.moves][0][:2], SQUARE_CENTER_M)

    def shown(self):
        return " / ".join(text for text, _ in self.demo.operator.messages)


def test_the_arm_follows_typed_commands_one_scene_after_another():
    with Session() as session:
        session.enter("Move the blue cylindr onto the yellow square!")  # while the model still loads
        session.step()
        session.until("Done after")
        assert session.off_the_square_m(BLUE) < 0.03 and session.off_the_square_m(GREEN) > 0.08
        assert session.demo.scene.number == 1000 and session.vla.task == ""
        session.enter(GREEN.command)
        session.until("Scene 1001")
        assert session.off_the_square_m(BLUE) > 0.08  # everything is back
        session.until("Done after")
        assert session.off_the_square_m(GREEN) < 0.03 and session.off_the_square_m(BLUE) > 0.08


def test_other_texts_and_stopping():
    with Session() as session:
        session.until("Ready")
        session.enter("dance")
        session.until("don't know")
        assert not session.steps.doing and not session.vla.task
        session.enter(GREEN.command)
        session.until("Scene 1000")
        session.enter("dance")
        session.until("goes on with")
        assert session.steps.doing and session.vla.task == GREEN.command
        press("escape")
        session.until("Stopped")
        session.wait(0.5)
        assert abs(session.demo.arm.latest_state().velocity_rad_s).max() < 1e-6
        session.enter(BLUE.command)  # another object, from the start of the same scene
        session.until("Scene 1000")
        session.enter("Stop!")
        session.until("Stopped")
        assert not session.vla.task


def test_a_blocked_arm_needs_a_new_command_and_a_fault_a_person():
    with Session() as session:
        session.until("Ready")
        session.enter(GREEN.command)
        session.until("Scene 1000")
        session.wait(0.3)
        session.demo.motion.stop("J6 is blocked or overloaded")
        session.until("Not done")
        session.step()
        assert "J6 is blocked or overloaded. Type a command to start over" in session.shown()
        session.enter(GREEN.command)
        session.until("Scene 1000")
        session.wait(1.0)
        assert session.steps.doing and session.vla.answers and "Stopped" not in session.shown()
        session.demo.arm.simulate_fault("emergency stop pressed")
        session.until("Not done")
        session.enter(GREEN.command)
        session.wait(0.5)
        assert not session.steps.doing
        assert "emergency stop pressed. Close this window, look at the arm" in session.shown()


def test_it_gives_up(monkeypatch):
    monkeypatch.setattr(vla_demo, "MOST_ANSWERS", 2)
    with Session() as session:
        session.enter(GREEN.command)
        session.until("Gave up after 2 answers of the model: the green block isn't on the yellow square")
        assert not session.vla.task


def test_a_model_that_does_not_load_ends_the_demo():
    with pytest.raises(VlaError, match="no such model"):
        with Session("broken") as session:
            session.wait(20)


def test_the_window_can_be_closed_while_the_model_loads():
    with Session("slow") as session:
        session.enter(GREEN.command)
        session.wait(0.3)
        assert "Loading the model. Then" in session.shown()
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        assert session.demo.read() is None
        start_s = time.perf_counter()
    assert time.perf_counter() - start_s < 10


def test_the_command(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vla_demo, "PUBLISHED", None)
    assert "no tuned model in outputs/vla" in vla_demo.main([])
    assert "I can only" in vla_demo.main(["dance"])
    for steps in ("005000", "020000"):
        (tmp_path / "outputs/vla/checkpoints" / steps / "pretrained_model").mkdir(parents=True)
    monkeypatch.setattr(vla_demo, "VlaRunner", KnowingRunner)
    assert vla_demo.main([GREEN.command, "--no-browser", "--seconds", "3"]) == 0
    printed = capsys.readouterr().out
    assert "020000" in printed and f'Scene 1000: "{GREEN.command}"' in printed
    (tmp_path / "outputs/vla-automatic/checkpoints/010000/pretrained_model").mkdir(parents=True)
    assert vla_demo.main([GREEN.command, "--no-browser", "--seconds", "1"]) == 0
    assert "vla-automatic" in capsys.readouterr().out  # the steadier model goes first


def test_a_published_model_is_downloaded_only_when_there_is_none_here(monkeypatch, tmp_path, capsys):
    hub = pytest.importorskip("huggingface_hub")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vla_demo, "VlaRunner", KnowingRunner)
    monkeypatch.setattr(vla_demo, "PUBLISHED", ("someone/some-model", "abc123"))
    asked = []

    def fake(name, revision, allow_patterns):
        asked.append((name, revision))
        return str(tmp_path / "from-the-hub")

    monkeypatch.setattr(hub, "snapshot_download", fake)
    short = [GREEN.command, "--no-browser", "--seconds", "0.5"]
    assert vla_demo.main(short) == 0
    assert asked == [("someone/some-model", "abc123")] and "from-the-hub" in capsys.readouterr().out
    (tmp_path / "outputs/vla/checkpoints/000002/pretrained_model").mkdir(parents=True)
    assert vla_demo.main(short) == 0
    assert vla_demo.main([*short, "--model", "another"]) == 0
    assert len(asked) == 1


def test_a_failed_download_is_explained(monkeypatch, tmp_path):
    hub = pytest.importorskip("huggingface_hub")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vla_demo, "PUBLISHED", ("someone/some-model", "abc123"))

    def fail(*_, **__):
        raise OSError("no internet")

    monkeypatch.setattr(hub, "snapshot_download", fail)
    assert vla_demo.main([]) == "someone/some-model can't be downloaded: no internet"
