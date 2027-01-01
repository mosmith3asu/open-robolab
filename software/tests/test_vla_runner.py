"""The VLA runner: whatever the model answers, and however late, the arm moves safely and at the right times.

A simple program stands in for the model, except in the last test, which needs LeRobot's parts for the VLA and
the published model on this computer (`python -m open_robolab.vla_runner` downloads it).
"""

import importlib.util
import sys
import time

import numpy as np
import pytest
from test_motion_control import ARM, SETTINGS, START, Drive, StiffArm
from test_recorder import Pictures, drawing_works

from open_robolab import vla_runner
from open_robolab.collisions import CollisionCheck
from open_robolab.motion_control import MotionControl, MotionState
from open_robolab.robot import make_ready
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import TASK_DESK, load_scene
from open_robolab.vla_model import BASE_MODEL, Model, hold_shares
from open_robolab.vla_runner import BLEND_S, ROWS_PER_S, SENDER, VlaError, VlaRunner

UPDATE_S = 0.005
SPEED_RAD_S = 0.2  # of the base turn, when the simple model is told to turn

SIMPLE_MODEL = """
import json, pickle, sys, time
import numpy as np
def say(kind, content):
    print(json.dumps([kind, content]), flush=True)
about = pickle.load(sys.stdin.buffer)
if about["model"] == "broken":
    say("failed", "no such model")
    sys.exit(1)
say("ready", {"rows": 50, "seconds": 0.1, "device": "none", "tuned": True})
rng = np.random.default_rng(1)
while True:
    try:
        question = pickle.load(sys.stdin.buffer)
    except EOFError:
        break
    task, state = question["task"], question["state"]
    assert set(question["moment"]) == set(about["cameras"])
    if task == "crash":
        sys.exit(1)
    if task == "hang":
        time.sleep(3600)
    rows = np.tile(state, (50, 1))
    if task == "turn":
        rows[:, 0] += np.arange(1, 51) / 30 * SPEED
        rows[:, 6] = 0.05
    if task == "wild":
        rows = rng.normal(size=(50, 7)) * 0.3 + rng.normal(size=7) * 2
    if task == "too far":
        rows[:, 0], rows[:, 6] = 9, 9
    say("actions", {"number": question["number"], "rows": rows.tolist(), "seconds": 0.1})
""".replace("SPEED", str(SPEED_RAD_S))


class SimpleRunner(VlaRunner):
    _model_command = (sys.executable, "-c", SIMPLE_MODEL)


class LateInbox:
    """Holds each answer back until it is `thinking_s` old on the arm's clock, however long it really took."""

    def __init__(self, vla, drive):
        self.vla, self.drive, self.inbox, self.thinking_s = vla, drive, vla._inbox, 0.0

    def empty(self):
        asked = self.vla._asked
        if asked is None or self.drive.time_s < self.vla._asked_s + self.thinking_s - 1e-9:
            return True
        end_s = time.perf_counter() + 10
        while self.inbox.empty() and not self.vla.failure and time.perf_counter() < end_s:
            time.sleep(0.0005)
        return self.inbox.empty()

    def get(self):
        return self.inbox.get()

    def put(self, answer):
        self.inbox.put(answer)


class Rig:
    """A runner with a simple model, one update of the arm at a time."""

    def __init__(self, thinking_s=0.2, arm=None, **options):
        self.drive = Drive(arm)
        self.vla = SimpleRunner(self.drive.arm, self.drive.motion, SETTINGS, Pictures(), **options)
        self.vla._inbox = self.inbox = LateInbox(self.vla, self.drive)
        self.inbox.thinking_s = thinking_s
        self._since = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.vla.close()

    def run(self, seconds):
        """Returns the states of the arm and of motion control on the way."""
        seen = []
        for _ in range(round(seconds / UPDATE_S)):
            if self._since % 7 == 0:  # about 30 times a second
                self.vla.tick()
            self._since += 1
            status = self.drive.motion.update()
            seen.append((self.drive.arm.latest_state(), status))
        return seen


def test_the_arm_keeps_moving_while_a_quick_model_thinks():
    with Rig(thinking_s=0.3) as rig:
        rig.vla.start("turn")
        rig.run(1.0)
        seen = rig.run(2.5)
        assert not rig.vla.takes_turns
        assert rig.vla.answers >= 5 and rig.vla.dropped == 0
        speeds = np.array([state.velocity_rad_s[0] for state, _ in seen])
        # Each answer starts from where the arm was at the look, which is a little behind its commands
        assert speeds.min() > 0.3 * SPEED_RAD_S and speeds.max() < 1.7 * SPEED_RAD_S
        assert speeds.mean() == pytest.approx(SPEED_RAD_S, rel=0.25)
        assert seen[-1][0].finger_opening_m == pytest.approx(0.05)
        rig.drive.check_commands()


def test_the_arm_waits_for_a_slow_model():
    with Rig(thinking_s=3.0, rows_used=15) as rig:
        rig.vla.start("turn")
        start_rad = rig.drive.arm.latest_state().position_rad[0]
        seen = rig.run(12.0)
        assert rig.vla.takes_turns and rig.vla.dropped == 0
        assert rig.vla.answers == 3
        # Each answer moves the arm for 15 rows, and none of them is skipped although it is 3 s old
        assert seen[-1][0].position_rad[0] - start_rad == pytest.approx(3 * SPEED_RAD_S * 15 / ROWS_PER_S, rel=0.1)
        still = np.mean([abs(state.velocity_rad_s[0]) < 1e-3 for state, _ in seen])
        assert still > 0.7
        rig.drive.check_commands()


def test_one_late_answer_is_not_followed():
    with Rig(thinking_s=0.2) as rig:
        rig.vla.start("turn")
        rig.run(1.0)
        rig.inbox.thinking_s = 2.5
        seen = rig.run(3.1)
        assert rig.vla.dropped == 1
        assert abs(seen[-1][0].velocity_rad_s[0]) < 1e-6  # it stands at the end of the last answer
        rig.inbox.thinking_s = 0.2
        answers = rig.vla.answers
        assert rig.run(1.5)[-1][0].velocity_rad_s[0] > 0.1  # and goes on
        assert rig.vla.answers >= answers + 2
        rig.drive.check_commands()


def test_rows_belong_to_the_time_after_the_look():
    rows = np.outer(np.arange(1, 51), np.ones(7))  # row k is for k + 1 thirtieths of a second after the look
    plan = vla_runner._Plan(rows, start_s=2.0, looked_s=2.0, taken_s=2.3, until_s=2.0 + 50 / ROWS_PER_S)
    assert plan.at(2.0 + 1 / ROWS_PER_S)[0] == pytest.approx(1)
    assert plan.at(2.0 + 10.5 / ROWS_PER_S)[0] == pytest.approx(10.5)
    assert plan.at(1.0)[0] == 1
    assert plan.at(9.0)[0] == 50


@pytest.mark.parametrize("kind", ["no physics", "physics"])
@pytest.mark.parametrize("thinking_s", [0.1, 2.0])
def test_a_wild_model_never_breaks_a_limit_or_touches_anything(kind, thinking_s):
    arm = (StiffArm(ARM, START, real_time=False) if kind == "no physics"
           else PhysicsArm(ARM, load_scene(desk=None)[0], START, real_time=False))
    check = CollisionCheck(SETTINGS)
    with Rig(thinking_s, arm) as rig:
        rig.vla.start("wild")
        start_rad = rig.drive.arm.latest_state().position_rad
        far_rad = 0.0
        for state, status in rig.run(20.0):
            assert not status.needs_resume, status.reason
            far_rad = max(far_rad, np.abs(state.position_rad - start_rad).max())
            close = check.pose(state.position_rad, state.finger_opening_m)
            assert close is None or close.gap_m > 0, close
        assert rig.vla.answers > 5
        assert far_rad > 0.2  # it did move
        rig.drive.check_commands()


def test_a_joint_beyond_its_range_goes_to_the_end_of_it():
    with Rig() as rig:
        rig.vla.start("too far")
        state, status = rig.run(12.0)[-1]
        assert status.state is not MotionState.STOPPED
        assert state.position_rad[0] == pytest.approx(ARM.max_position_rad[0], abs=0.01)
        assert state.finger_opening_m == pytest.approx(SETTINGS.max_finger_opening_m)


def test_a_reset_makes_it_look_again():
    with Rig(thinking_s=0.5) as rig:
        rig.vla.start("turn")
        while rig.vla.answers < 2 or not rig.vla._asked:
            rig.run(0.05)
        rig.drive.motion.reset(rig.drive.arm.reset_scene)
        start_rad = rig.drive.arm.latest_state().position_rad[0]
        # It stands until it has looked and thought, and follows nothing from before the reset
        assert max(abs(state.position_rad[0] - start_rad) for state, _ in rig.run(0.5)) < 1e-6
        assert rig.run(1.5)[-1][0].position_rad[0] > start_rad + 0.1
        assert rig.vla.dropped == 1


def test_a_blocked_arm_waits_for_resume_and_a_new_look():
    with Rig() as rig:
        rig.vla.start("too far")
        rig.run(1.0)
        rig.drive.arm.blocked = True
        assert rig.run(2.0)[-1][1].needs_resume
        rig.drive.arm.blocked = False
        answers = rig.vla.answers
        rig.run(1.0)
        assert rig.vla.answers == answers
        before_rad = rig.drive.arm.latest_state().position_rad[0]
        rig.drive.motion.resume()
        assert rig.run(1.5)[-1][0].position_rad[0] > before_rad + 0.05


def test_stop_and_another_task():
    with Rig() as rig:
        rig.vla.start("turn")
        rig.run(1.0)
        rig.vla.start("stay")
        rig.run(1.0)
        state, status = rig.run(0.1)[-1]
        assert rig.vla.task == "stay" and status.sender == SENDER
        assert np.abs(state.velocity_rad_s).max() < 1e-3
        rig.vla.stop()
        status = rig.run(0.5)[-1][1]
        assert (status.state, status.sender) == (MotionState.HOLDING, None)
        with pytest.raises(ValueError):
            rig.vla.start(" ")


def test_a_person_steering_comes_first():
    with Rig() as rig:
        rig.drive.motion.send(rig.drive.velocity((0, 0, 0.05), sender="person"))
        rig.vla.start("turn")
        for _ in range(200):
            rig.drive.motion.send(rig.drive.velocity((0, 0, 0.05), sender="person"))
            _, status = rig.run(UPDATE_S)[-1]
            assert status.sender == "person"
        assert rig.run(1.5)[-1][1].sender == SENDER


@pytest.mark.parametrize("task, reason", [("crash", "ended unexpectedly"), ("hang", "hasn't answered")])
def test_the_arm_holds_when_the_model_fails(task, reason, monkeypatch):
    monkeypatch.setattr(vla_runner, "LONGEST_THINKING_S", 1.0)
    with Rig() as rig:
        rig.vla.start("turn")
        rig.run(1.0)
        rig.vla.start(task)
        rig.inbox.thinking_s = 0.0 if task == "crash" else 100
        state, status = rig.run(2.0)[-1]
        assert reason in rig.vla.failure
        assert status.state is MotionState.HOLDING and not state.velocity_rad_s.any()


def test_a_model_that_does_not_load_is_an_error():
    drive = Drive()
    with pytest.raises(VlaError, match="no such model"):
        SimpleRunner(drive.arm, drive.motion, SETTINGS, Pictures(), model="broken")
    with pytest.raises(VlaError, match="1 to 50"):
        SimpleRunner(drive.arm, drive.motion, SETTINGS, Pictures(), rows_used=51)


def test_in_real_time_with_its_own_thread():
    with StiffArm(ARM, START) as arm:
        make_ready(arm)
        with MotionControl(arm, SETTINGS) as motion, SimpleRunner(arm, motion, SETTINGS, Pictures()) as vla:
            vla.start("turn")
            time.sleep(2.0)
            assert vla.answers >= 2 and not vla.failure
            assert arm.latest_state().position_rad[0] > START[0] + 0.2
            assert vla.thinking_s < BLEND_S + 0.2


def test_the_command_says_why_it_cannot_run(monkeypatch):
    if importlib.util.find_spec("lerobot") is None:
        assert "software[vla]" in vla_runner.main(["--no-browser", "--seconds", "1"])
    else:
        monkeypatch.setenv("HF_HUB_OFFLINE", "1")
        assert vla_runner.main(["--no-browser", "--seconds", "1", "--model", "nobody/nothing"])


def has_published_model():
    if any(importlib.util.find_spec(name) is None for name in ("lerobot", "transformers", "num2words")):
        return False
    from huggingface_hub import try_to_load_from_cache

    return isinstance(try_to_load_from_cache(BASE_MODEL, "model.safetensors"), str)


@pytest.mark.skipif(not has_published_model(), reason="the published model isn't on this computer")
def test_the_published_model_moves_the_arm(monkeypatch):
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    with PhysicsArm(ARM, desk=TASK_DESK) as arm:
        make_ready(arm)
        with (MotionControl(arm, SETTINGS) as motion,
              VlaRunner(arm, motion, SETTINGS, SimulatedCameras(arm), number_format="float32", steps=2) as vla):
            assert vla.tuned is False
            start_rad = arm.latest_state().position_rad
            vla.start("put the green block on the yellow square")
            end_s = time.perf_counter() + 60
            while vla.answers < 2 and time.perf_counter() < end_s:
                time.sleep(0.05)
                assert not vla.failure, vla.failure
            time.sleep(0.5)
            assert vla.answers >= 2
            assert np.abs(arm.latest_state().position_rad - start_rad).max() > 0.02


class Watched:
    """A queue that remembers what was put in."""

    def __init__(self, inside):
        self.inside, self.seen, self.empty, self.get = inside, [], inside.empty, inside.get

    def put(self, what):
        self.seen.append(what)
        self.inside.put(what)


def test_a_joined_answer_is_asked_with_the_rest_of_the_one_before():
    with Rig(thinking_s=0.3) as rig:
        rig.vla._looks = Watched(rig.vla._looks)
        asked = rig.vla._looks.seen
        rig.vla.start("turn")
        rig.run(2.0)
        assert asked[0]["previous"] is None
        previous = asked[2]["previous"]  # the first answer that came while the arm moved
        assert 30 <= len(previous) <= 36 and previous.shape[1] == 7  # 50 rows without the 15 that were followed
        assert np.diff(previous[:, 0]) == pytest.approx(SPEED_RAD_S / 30, rel=1e-3)
        assert asked[2]["kept"] in (9, 10)  # the arm follows these while the model thinks for 0.3 s
        assert len(rig.vla.jumps) == rig.vla.answers - 1
    with Rig(join=False) as rig:
        rig.vla._looks = Watched(rig.vla._looks)
        asked = rig.vla._looks.seen
        rig.vla.start("turn")
        rig.run(2.0)
        assert len(asked) > 2 and all(question["previous"] is None for question in asked)


def test_a_set_thinking_time_replaces_the_real_one():
    drive = Drive()
    vla = SimpleRunner(drive.arm, drive.motion, SETTINGS, Pictures(), thinking_s=0.5)
    try:
        vla.start("turn")
        for step in range(500):
            if step % 7 == 0:
                vla.tick()
                assert vla._plan is None or vla.thinking_s == pytest.approx(0.5, abs=0.04)
            drive.motion.update()
        assert vla.answers >= 2 and vla.dropped == 0
    finally:
        vla.close()


def test_a_joined_answer_is_held_less_and_less():
    shares = hold_shares(50, kept=10, known=35)
    assert (shares[:10] == 1).all() and (np.diff(shares) <= 0).all() and (shares[20:] == 0).all()
    assert 0 < shares[15] < 1
    assert (hold_shares(50, kept=10, known=5)[5:] == 0).all()  # nothing to hold on to there


@pytest.mark.skipif(not has_published_model(), reason="the published model isn't on this computer")
def test_the_published_model_goes_on_from_its_answer_before(monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    model = Model(BASE_MODEL, 7, ("scene", "wrist"), "cpu", "float32", 4)
    state = np.append(START[:6], 0.05)
    pictures = {name: np.full((512, 512, 3), 90, np.uint8) for name in ("scene", "wrist")}
    model.start_again(3)
    first = model.answer("put the green block on the yellow square", state, pictures)
    model.start_again(3)
    assert np.allclose(model.answer("put the green block on the yellow square", state, pictures), first)
    rest = first[15:]
    joined = model.answer("put the green block on the yellow square", state, pictures, rest, 10)
    afresh = model.answer("put the green block on the yellow square", state, pictures)
    assert joined.shape == afresh.shape == (50, 7)
    apart = [np.abs(answer[:10, :6] - rest[:10, :6]).max() for answer in (joined, afresh)]
    assert apart[0] < 0.002 and apart[1] > 10 * apart[0]
