"""Repeating recorded sessions in the simulation as it is now: the commands, what is refused, and what gets saved."""

import hashlib
import json
from dataclasses import replace

import numpy as np
import pytest
from test_recorder import drawing_works, needs_lerobot

from open_robolab import redraw as program
from open_robolab.check_sessions import main as check_sessions
from open_robolab.demonstrations import record
from open_robolab.playback import PlaybackError, Session, load_session
from open_robolab.redraw import Repeater, commands_between, main, redraw, rename, update_numbers
from open_robolab.robot import make_ready
from open_robolab.session_writer import NOTES
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import PARK_POSE_RAD, TASK_DESK
from open_robolab.tasks import SQUARE_CENTER_M, TASKS, task_scene

SETTINGS = load_settings()
JOINTS = tuple(SETTINGS.position_limits_rad)


def a_session(position, command, **options):
    """Joint angles per row, with open fingers."""
    with_fingers = [np.column_stack([rows, np.full(len(rows), 0.05)]) for rows in (position, command)]
    return Session("test", 30, JOINTS, *with_fingers, **options)


def still(pose, rows=4):
    return np.tile(np.array(pose, dtype=float), (rows, 1))


def test_the_commands_meet_the_recorded_ones_and_are_smooth_in_between():
    times = np.arange(13) / 30  # a row every 1/30 s, and the arm takes 200 commands per s
    way = np.array(PARK_POSE_RAD) + 0.1 * np.sin(3 * times)[:, None]
    speed = np.tile(0.3 * np.cos(3 * times)[:, None], (1, 6))
    speed[0] = 0
    session = a_session(way[:-1], way[1:])
    positions, velocities, openings = commands_between(session, speed[1:], 200)
    at = update_numbers(13, 200)
    np.testing.assert_allclose(positions[at], way)
    np.testing.assert_allclose(velocities[at], speed, atol=1e-12)
    assert np.allclose(openings, 0.05) and len(positions) == at[-1] + 1
    after_start = np.arange(at[1], at[-1] + 1)
    np.testing.assert_allclose(positions[after_start, 0], np.interp(after_start, at, way[:, 0]), atol=2e-4)
    np.testing.assert_allclose(np.diff(positions, axis=0)[at[1]:] * 200, velocities[at[1]:-1], atol=0.06)


def test_objects_get_their_present_names():
    places = {name: (np.zeros((2, 3)), np.zeros((2, 4))) for name in ("red_block", "blue_cylinder")}
    old = replace(a_session(still(np.zeros(6), 2), still(np.zeros(6), 2)), objects=places,
                  task="put the red block on the yellow square")
    new = rename(old)
    assert new.task in [task.command for task in TASKS] and set(new.objects) == {"green_block", "blue_cylinder"}
    assert rename(new).task == new.task and set(old.objects) == set(places)


def test_motions_that_this_arm_cannot_make_are_refused():
    with PhysicsArm(SETTINGS.arm_description(), desk=TASK_DESK, real_time=False) as arm:
        repeater = Repeater(arm, SETTINGS)
        good = still(PARK_POSE_RAD)
        assert repeater.refusal(a_session(good, good)) == ""
        bent = good.copy()
        bent[2, 4] = np.radians(109)  # possible on the first arm
        assert repeater.refusal(a_session(good, bent)) == "J5 would have to go to 109 degrees, and may only go from 0 to 100"
        folded = still([0, 1.5, 1.5, 0, 0.5, 0])
        assert "would touch" in repeater.refusal(a_session(good, folded))


def test_the_arm_starts_where_the_session_did():
    scene = task_scene(1)
    start = np.array(PARK_POSE_RAD) + [0.3, 0, 0.1, 0, 0, 0]
    objects = {name: (np.tile(place, (4, 1)), np.tile(turn, (4, 1))) for name, (place, turn) in scene.poses().items()}
    with PhysicsArm(SETTINGS.arm_description(), desk=TASK_DESK, real_time=False) as arm:
        make_ready(arm)
        repeater = Repeater(arm, SETTINGS)
        session = a_session(still(start), still(start), objects=objects)
        repeater.put_back(session)
        np.testing.assert_allclose(arm.latest_state().position_rad, start, atol=1e-3)
        assert arm.latest_state().finger_opening_m == pytest.approx(0.05, abs=1e-3)
        assert scene.missing(arm.object_poses(), 0.05)
        assert repeater.repeat(session, np.zeros((4, 6))) < 1e-3
        with pytest.raises(ValueError, match="6 values"):
            arm.place_arm([0, 0], 0.05)


def checksums(folder):
    return {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(folder.rglob("*")) if path.is_file()}


@needs_lerobot
def test_sessions_are_repeated_and_the_recordings_stay_as_they_are(tmp_path, monkeypatch, capsys):
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    folder, target, told = tmp_path / "tasks", tmp_path / "tasks-redrawn", []
    record(folder, 2, 0, 0, SETTINGS, size_px=64, tell=told.append)
    before = checksums(folder)

    assert redraw(folder, target, SETTINGS, size_px=64, tell=told.append) == (2, [])
    old, new = load_session(folder, 1), load_session(target, 1)
    assert new.task == old.task and len(new.command) == len(old.command)
    np.testing.assert_allclose(new.command, old.command, atol=1e-3)
    block = new.objects[task_scene(1).task.moves][0][-1]
    assert np.linalg.norm(block[:2] - SQUARE_CENTER_M) < 0.03
    notes = json.loads((target / NOTES).read_text())
    assert notes["redrawn_from"] == "tasks" and notes["redrawn_sessions"] == [0, 1]
    assert notes["farthest_from_recorded_path_m"] < 0.001
    check_sessions([str(target)])
    assert "2 of 2 sessions are good" in capsys.readouterr().out

    # Only what it made itself is replaced, and only once something new is complete
    assert redraw(folder, target, SETTINGS, [1], size_px=64, tell=told.append) == (1, [])
    made = checksums(target)
    monkeypatch.setattr(program, "_missing", lambda session, arm: "the block isn't on the square")
    kept, problems = redraw(folder, target, SETTINGS, [0], size_px=64, tell=told.append)
    assert kept == 0 and problems == ["session 0: the block isn't on the square"]
    assert checksums(target) == made
    with pytest.raises(PlaybackError, match="wasn't made by this program"):
        redraw(target, folder, SETTINGS)
    with pytest.raises(PlaybackError, match="folder of their own"):
        redraw(folder, folder, SETTINGS)
    with pytest.raises(PlaybackError, match="holds 2 sessions"):
        redraw(folder, target, SETTINGS, [2])
    assert checksums(folder) == before
    assert {path.name for path in tmp_path.iterdir() if path.is_dir()} == {"tasks", "tasks-redrawn"}


@needs_lerobot
def test_a_stopped_run_goes_on(tmp_path, monkeypatch):
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    folder, target, told = tmp_path / "tasks", tmp_path / "new", []
    record(folder, 3, 0, 0, SETTINGS, size_px=64, tell=told.append)
    missing, repeat = program._missing, Repeater.repeat
    monkeypatch.setattr(program, "_missing",
                        lambda session, arm: "no" if session.task == task_scene(0).command else missing(session, arm))

    def stop_at(count):
        calls = []

        def one(self, session, velocity):
            calls.append(session)
            if len(calls) == count:
                raise KeyboardInterrupt
            return repeat(self, session, velocity)

        monkeypatch.setattr(Repeater, "repeat", one)
        return calls

    def run(numbers=None):
        told.clear()
        return redraw(folder, target, SETTINGS, numbers, size_px=64, tell=told.append)

    left_out = [number for number in range(3) if task_scene(number).command == task_scene(0).command]
    stop_at(3)
    with pytest.raises(KeyboardInterrupt):
        run()
    assert not target.exists()
    calls = stop_at(0)
    assert run() == (3 - len(left_out), [f"session {number}: no" for number in left_out])
    assert told[0] == "Going on after 2 of 3 sessions" and len(calls) == 1
    assert json.loads((target / NOTES).read_text())["redrawn_sessions"] == [n for n in range(3) if n not in left_out]
    assert sorted(path.name for path in tmp_path.iterdir()
                  if not path.name.endswith(".lock")) == ["new", "tasks"]

    # Another choice of sessions is another job, which begins anew. So does one whose last session wasn't saved
    stop_at(2)
    with pytest.raises(KeyboardInterrupt):
        run([1, 2])
    stop_at(0)
    assert run([1]) == (1, []) and "Going on" not in told[0]
    progress = tmp_path / "new.unfinished.json"
    stop_at(2)
    with pytest.raises(KeyboardInterrupt):
        run([1, 2])
    notes = json.loads(progress.read_text())
    progress.write_text(json.dumps(notes | {"kept": [*notes["kept"], 2]}))  # noted, but the computer went off
    calls = stop_at(0)
    done = run([1, 2])
    assert told[0] == "Going on after 1 of 2 sessions" and len(calls) == 1 and done[0] + len(done[1]) == 2


@needs_lerobot
def test_the_command_says_what_is_missing(tmp_path):
    assert "holds no recorded sessions" in main([str(tmp_path / "nothing")])
