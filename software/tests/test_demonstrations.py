"""The automatic demonstrations: smooth ways, scenes and corrections that succeed, and what gets recorded."""

import json
import math

import numpy as np
import pytest
from test_recorder import drawing_works, needs_lerobot

from open_robolab import demonstrations
from open_robolab.demonstrations import (
    FARTHEST_BESIDE_M, FASTEST_M_S, GRIP_M, LEAST_BESIDE_M, OPEN_M, DemonstrationError, Demonstrator, Way, WIDE_FARTHEST_M, WIDE_LEAST_M, correction,
    main, record, whole_task, wide_place, wrong_place,
)
from open_robolab.motion_control import MotionControl
from open_robolab.robot import make_ready
from open_robolab.session_writer import NOTES
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import TASK_DESK
from open_robolab.tasks import FIRST_TEST_SCENE, HEIGHTS_M, task_scene
from open_robolab.vla_test import jitter

SETTINGS = load_settings()


def test_a_way_is_smooth_and_not_too_fast():
    way = Way((0.2, 0, 0.1)).fingers(OPEN_M).to(0.3, 0.1).to(z=0.03, overlap=0.4).fingers(GRIP_M, 0.5)
    times = np.arange(0, way.seconds, 1 / 30)
    places = np.array([way.at(time_s)[0] for time_s in times])
    speeds = np.linalg.norm(np.diff(places, axis=0), axis=1) * 30
    assert speeds.max() < 1.25 * FASTEST_M_S  # two strokes overlap
    assert np.abs(np.diff(speeds)).max() < 0.03  # no sudden start, stop or corner
    assert jitter(places) < 10
    assert places[-1] == pytest.approx([0.3, 0.1, 0.03])
    assert way.at(0.1)[1] == OPEN_M and way.at(way.seconds)[1] == GRIP_M


def test_a_correction_begins_a_little_beside_the_object():
    missed = 0
    for number in range(200, 300):
        scene = task_scene(number)
        place, opening_m = wrong_place(scene)
        x, y, _ = scene.places[scene.task.moves]
        assert LEAST_BESIDE_M <= math.dist(place[:2], (x, y)) <= FARTHEST_BESIDE_M
        assert place[2] > HEIGHTS_M[scene.task.moves] + 0.01
        missed += opening_m == GRIP_M
        assert np.array_equal(place, wrong_place(scene)[0])
    assert 25 <= missed <= 55


def test_a_wide_correction_begins_far_beside_the_object_and_above_everything():
    middle = 0
    for number in range(300, 400):
        scene = task_scene(number)
        place, opening_m = wide_place(scene)
        x, y, _ = scene.places[scene.task.moves]
        assert WIDE_LEAST_M <= math.dist(place[:2], (x, y)) <= WIDE_FARTHEST_M and opening_m == OPEN_M
        assert place[2] > HEIGHTS_M[scene.task.moves] + 0.01
        middle += abs(place[1]) < abs(y)
    assert middle > 65


@pytest.fixture(scope="module")
def demonstrator():
    with PhysicsArm(SETTINGS.arm_description(), desk=TASK_DESK, real_time=False) as arm:
        make_ready(arm)
        yield Demonstrator(arm, MotionControl(arm, SETTINGS), SETTINGS)


@pytest.mark.parametrize("number", range(4))
def test_every_kind_of_scene_gets_done(demonstrator, number):
    scene = task_scene(number)
    demonstrator.begin(scene)
    demonstrator.do(scene, whole_task)
    demonstrator.begin(scene, wrong_place(scene))
    demonstrator.do(scene, correction)
    demonstrator.begin(scene, wide_place(scene))
    demonstrator.do(scene, correction)


def test_a_failed_demonstration_is_noticed(demonstrator):
    scene = task_scene(0)
    demonstrator.begin(scene)
    with pytest.raises(DemonstrationError, match="yellow square"):
        demonstrator.do(scene, lambda scene, start_m: Way(start_m).fingers(OPEN_M).to(z=0.2))


@needs_lerobot
def test_recording_goes_on_where_it_stopped(tmp_path, monkeypatch):
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    folder, told = tmp_path / "smooth", []
    assert record(folder, 1, 0, 0, SETTINGS, size_px=64, tell=told.append) == []
    assert record(folder, 1, 1, 1, SETTINGS, size_px=64, tell=told.append) == []
    assert [text.split(":")[0] for text in told] == ["Scene 0, whole task", "Scene 1, correction", "Scene 2, wide correction"]
    shown = {"whole_tasks": 1, "corrections": 1, "wide_corrections": 1}
    assert demonstrations.note_what_was_shown(folder, 1, 1) == shown
    assert json.loads((folder / NOTES).read_text())["automatic"] == shown


def test_the_scenes_for_testing_stay_unseen():
    assert "for testing" in main(["--tasks", str(FIRST_TEST_SCENE), "--corrections", "1"])
