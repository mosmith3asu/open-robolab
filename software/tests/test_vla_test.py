"""The test over many unseen scenes, and the comparison of two models. A program that knows where the objects are
stands in for the model, once steady and once shaky."""

import json
import sys

import numpy as np
import pytest
from test_recorder import drawing_works
from test_vla_demo import KNOWING_MODEL

from open_robolab import compare_vla, vla_test
from open_robolab.compare_vla import Side, find_model, results_text, scenes_to_show, used_methods
from open_robolab.settings import load_settings
from open_robolab.sim.scene import TASK_DESK, load_scene
from open_robolab.tasks import HEIGHTS_M, task_scene
from open_robolab.train_vla import RECORD
from open_robolab.vla_runner import VlaError, VlaRunner
from open_robolab.vla_test import Result, at_even_times, count_grasps, jitter, summarize, test_model

SETTINGS = load_settings()
SHAKY_MODEL = KNOWING_MODEL.replace(
    'say("actions"', 'rows[:, :6] += np.random.default_rng(question["number"]).normal(0, 0.012, 6) '
    '* ("shaky" in about["model"])\n    say("actions"')
assert SHAKY_MODEL != KNOWING_MODEL


def result(scene, done=True, misses=0, jitter_m_s3=5.0, jump_m=0.001):
    return Result(scene, done, 8.0, 1 + misses, misses, jitter_m_s3, jump_m, 20, "" if done else "not there")


def test_a_grasp_counts_as_missed_if_the_object_stays_down():
    opening = np.array([0.08] * 5 + [0.03] * 20 + [0.08] * 5 + [0.05] * 20 + [0.08] * 5)
    height = np.zeros(55)
    assert count_grasps(opening, height) == (2, 2)
    height[35:45] = 0.05
    assert count_grasps(opening, height) == (2, 1)
    assert count_grasps(opening[7:], height[7:]) == (1, 0)  # closed from the start isn't a grasp
    assert count_grasps(np.full(9, 0.08), np.zeros(9)) == (0, 0)


def test_jitter_is_the_jerk_while_moving():
    times = np.arange(90) / 30
    line = np.column_stack([0.1 * times, 0 * times, 0 * times])
    assert jitter(line) == pytest.approx(0, abs=1e-6)
    cubic = np.column_stack([0.1 * times + 2 * times ** 3 / 6, 0 * times, 0 * times])
    assert jitter(cubic) == pytest.approx(2.0, rel=0.01)  # x = a t^3 / 6 has the jerk a
    shaky = line + np.random.default_rng(0).normal(0, 0.0005, line.shape)
    assert jitter(shaky) > 20
    resting = np.concatenate([line, np.repeat(line[-1:], 500, axis=0)])
    assert jitter(resting) < jitter(shaky) / 5  # standing still doesn't make a model look smoother
    assert jitter(np.zeros((50, 3))) == 0 and jitter(line[:2]) == 0


def test_uneven_moments_dont_count_as_jitter():
    even = np.arange(120) / 30
    noted = np.ceil(even * 200 - 1e-3) / 200  # as the test notes them, at updates of the arm

    def way(times):
        return np.column_stack([0.1 * np.sin(1.5 * times), 0.05 * np.cos(times), 0 * times])

    right = jitter(way(even))
    assert jitter(way(noted)) > 10 * right
    assert jitter(at_even_times(way(noted), 200)) == pytest.approx(right, rel=0.05)
    shaky = way(even) + np.random.default_rng(0).normal(0, 0.0005, (120, 3))
    assert jitter(at_even_times(shaky, 200)) > 10 * right  # real trembling stays


def test_the_summary_says_how_sure_it_is():
    summary = summarize([result(k, done=k < 36, misses=k % 4 == 0) for k in range(40)])
    assert (summary.done, summary.success, summary.misses, summary.scenes_with_miss) == (36, 0.9, 10, 10)
    assert summary.success_range == pytest.approx((0.769, 0.960), abs=0.001)  # Wilson
    assert summarize([result(0)]).success_range[1] == 1.0
    nothing = summarize([result(0, done=False, jump_m=float("nan"))])
    assert np.isnan(nothing.seconds) and np.isnan(nothing.jump_m)
    assert "0 of 1" in vla_test.summary_lines(nothing)[0]


def test_the_gifs_show_a_fixed_scene_and_a_typical_one():
    before = [result(1000, jitter_m_s3=20), result(1001, jitter_m_s3=50), result(1002, done=False, jitter_m_s3=22),
              result(1003, misses=1, jitter_m_s3=60)]
    after = [result(1000), result(1001), result(1002), result(1003)]
    shown = scenes_to_show(before, after)
    assert [number for number, _ in shown] == [1002, 1001]
    assert "missed" in shown[0][1] and "middle" in shown[1][1]
    assert all("middle" in why for _, why in scenes_to_show(after, after))


def test_the_gifs_show_the_arm_inside_the_walls():
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    replay = compare_vla.Replay()
    try:
        moment = replay._data.qpos.copy()
        before = replay.draw(moment, [], compare_vla.COLORS["after"]).astype(int)
        moment[0] += 0.5  # turn the arm
        moved = np.abs(replay.draw(moment, [], compare_vla.COLORS["after"]) - before).max(axis=2) > 30
    finally:
        replay.close()
    assert moved.mean() > 0.05


def test_a_gif_keeps_rare_colors(tmp_path):
    from PIL import Image

    shades = np.random.default_rng(0).integers(0, 60, (200, 300, 1)) + [120, 80, 50]
    picture = Image.fromarray(shades.astype(np.uint8))
    picture.paste((220, 20, 30), (10, 10, 16, 16))
    compare_vla.save_gif([picture, picture], tmp_path / "test.gif")
    shown = Image.open(tmp_path / "test.gif").convert("RGB").getpixel((12, 12))
    assert np.abs(np.subtract(shown, (220, 20, 30))).max() < 20


def test_a_skipped_scene_is_left_out_openly():
    sides = [Side("before", "Before", "old", False, ()), Side("after", "After", "new", True, ())]
    before = [result(1000), result(1001, misses=1)]
    after = [result(1000), result(1001, done=False, misses=14)]
    text = results_text(sides, [before, after], range(1000, 1002), [], skipped=[1001])
    assert "| Scenes done | 1 of 1 (100%) | 1 of 1 (100%) |" in text  # for both models
    assert "scene 1001" in text and "| Scenes done | 2 of 2 | 1 of 2 |" in text
    assert "Scene 1001: 14 of 15 grasps missed" in text
    assert "Left out" not in results_text(sides, [before, after], range(1000, 1002), [])


def test_nothing_counts_after_the_object_fell_off(tmp_path):
    """The gripper goes on closing on nothing, which says nothing about its aim."""
    model, data = load_scene(desk=TASK_DESK)
    scene = task_scene(1021)
    name = scene.task.moves
    moments = np.tile(data.qpos, (100, 1))
    start = model.jnt_qposadr[model.body_jntadr[model.body(name).id]]
    moments[:, start + 2] = HEIGHTS_M[name] / 2
    moments[40:, start + 2] = -0.7
    fingers = [k for k in range(model.nq) if "finger" in model.joint(k).name] if model.nq == model.njnt else [
        model.jnt_qposadr[k] for k in range(model.njnt) if "finger" in model.joint(k).name]
    assert fingers
    moments[:, fingers] = 0.04
    for closed in (slice(10, 20), slice(50, 60), slice(70, 80)):  # once before it falls, twice after
        moments[closed, fingers[0]] = moments[closed, fingers[-1]] = 0.015
    np.savez(tmp_path / "scene-1021.npz", moments=moments)
    old = Result(1021, False, 99 / 30, 3, 3, 9.0, 0.001, 9, "the blue cylinder isn't on the yellow square")
    new = vla_test.measure_again(tmp_path, {1021: old}, SETTINGS)[1021]
    assert (new.grasps, new.misses, new.reason) == (1, 1, "the blue cylinder fell off the desk")
    assert new.seconds == pytest.approx(40 / 30) and not new.done


def make_run(path, record):
    model = path / "checkpoints/000040/pretrained_model"
    model.mkdir(parents=True)
    (model / "config.json").write_text("{}")
    (path / RECORD).write_text(json.dumps(record))
    return model


def test_the_methods_come_from_the_notes_of_the_training(tmp_path):
    old = make_run(tmp_path / "old", {"data": {"sessions": [0]}})
    new = make_run(tmp_path / "new", {"jerk_penalty": 0.01, "data": {
        "automatic": {"whole_tasks": 200, "corrections": 100}}})
    assert find_model(tmp_path / "old") == old == find_model(old)
    assert find_model(tmp_path / "none") is None
    assert used_methods(old, False) == () and used_methods(old, True) == ("Joined answers",)
    assert used_methods(new, True) == ("Joined answers", "200 smooth demonstrations", "100 corrections near the grasp",
                                       "Jerk penalty in training")


@pytest.fixture
def knowing(monkeypatch):
    if not drawing_works():
        pytest.skip("this computer can't draw pictures")
    monkeypatch.setattr(VlaRunner, "_model_command", (sys.executable, "-c", SHAKY_MODEL))


def test_a_stopped_test_goes_on(tmp_path, knowing):
    told = []
    first = test_model("steady", tmp_path, [1000], SETTINGS, tell=told.append)
    assert first[0].done and first[0].misses == 0 and first[0].grasps >= 1
    again = test_model("steady", tmp_path, [1000, 1001], SETTINGS, tell=told.append)
    assert again[0] == first[0] and len(told) == 2  # scene 1000 wasn't repeated
    assert np.load(tmp_path / "scene-1001.npz")["moments"].shape[0] > 60
    file = tmp_path / "test.json"  # as if it came from before the jitter was corrected
    old = json.loads(file.read_text())
    old["measure"], old["results"][0]["jitter_m_s3"] = 1, 99.0
    file.write_text(json.dumps(old))
    corrected = test_model("steady", tmp_path, [1000, 1001], SETTINGS, tell=told.append)
    assert "again" in told[-1] and corrected[0].jitter_m_s3 == pytest.approx(first[0].jitter_m_s3, rel=0.01)
    with pytest.raises(VlaError, match="another model"):
        test_model("steady", tmp_path, [1000], SETTINGS, join=False)
    elsewhere = test_model("steady", tmp_path / "again", [1000], SETTINGS, tell=told.append)
    assert elsewhere == first  # the same result however fast the computer is


def test_the_comparison_makes_everything(tmp_path, knowing):
    from PIL import Image

    make_run(tmp_path / "shaky", {})
    make_run(tmp_path / "steady", {"jerk_penalty": 0.01})
    folder = tmp_path / "comparison"
    arguments = ["--before", str(tmp_path / "shaky"), "--after", str(tmp_path / "steady"), "--to", str(folder),
                 "--scenes", "1", "--longest", "8"]
    assert compare_vla.main(arguments) == 0
    results = json.loads((folder / "results.json").read_text())
    assert list(results) == ["before", "before-joined", "after"]
    assert results["after"]["summary"]["jitter_m_s3"] < results["before"]["summary"]["jitter_m_s3"]
    for name in ("before", "after", "side-by-side"):
        with Image.open(folder / f"{name}.gif") as gif:
            assert gif.n_frames > 30 and 60 <= gif.info["duration"] <= 70
    assert "| Scenes done without a missed grasp |" in (folder / "results.md").read_text(encoding="utf-8")
    assert "among the tested ones" in compare_vla.main([*arguments, "--gif-scenes", "3"])
    another = make_run(tmp_path / "another", {})
    assert compare_vla.test_folder(folder, "after", find_model(tmp_path / "steady")) == "after"  # its tests are reused
    assert compare_vla.test_folder(folder, "after", another) == "after-2"
    assert "no scene" in compare_vla.main([*arguments, "--skip", "1000"])
    assert "no tuned model" in compare_vla.main(["--before", str(tmp_path / "none")])
