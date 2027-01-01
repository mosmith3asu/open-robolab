"""Tests a VLA model in many scenes that it has never seen (part of module S14).

    python -m open_robolab.vla_test --model outputs/vla/checkpoints/020000/pretrained_model

For each scene it measures whether the task gets done, how often a grasp misses, and how much the gripper
jitters. The simulation doesn't run in real time: the arm's clock stands still while the model calculates, and
every answer counts as if it took `THINKING_S`. So a slow computer gives the same result as a fast one.

What the measures mean is explained in docs/vla-steadiness.md. Units are SI and radians.
"""

import argparse
import json
import math
import sys
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from open_robolab.check_sessions import _closed_stretches
from open_robolab.kinematics import Kinematics
from open_robolab.motion_control import MotionControl
from open_robolab.recorder import ROWS_PER_S
from open_robolab.robot import RobotError, make_ready
from open_robolab.settings import SettingsError, load_settings
from open_robolab.tasks import FIRST_TEST_SCENE, HEIGHTS_M, task_scene
from open_robolab.vla_runner import VlaError, VlaRunner, add_model_options, check_model

SCENES = 40
THINKING_S = 0.33  # per answer. The first tuned model needed 0.30 to 0.36 s on an RTX 3080 laptop card
LONGEST_S = 40.0  # of the arm's time, then the task counts as failed. A demonstration takes about 6 s
AFTER_S = 0.5  # to go on once the task is done
LIFTED_M = 0.010  # an object that rises this far while the fingers are closed was grasped
MOVES_M_S = 0.005  # jitter only counts while the grasp point is faster than this
SEED = 1
FALLEN_M = 0.05  # an object this far below its start has fallen off the desk, so the scene ends
MEASURE = 3  # raise this when a measure changes. Saved tests are then measured again, from the saved motions


@dataclass(frozen=True)
class Result:
    """What happened in one scene."""

    scene: int
    done: bool
    seconds: float  # until the task was done, or until the end
    grasps: int  # how often the fingers closed
    misses: int  # of those, how often the object didn't come along
    jitter_m_s3: float  # typical jerk of the grasp point while it moves
    jump_m: float  # typical distance between two answers in a row, for the same moment. nan if there were none
    answers: int
    reason: str  # what was missing at the end, or ""


def count_grasps(opening_m, height_m) -> tuple[int, int]:
    """How often the fingers closed, and how often they missed. One row per moment.

    opening_m: between the fingers. height_m: of the object above its start.
    """
    stretches = [(start, end) for start, end in _closed_stretches(opening_m) if start > 0]
    lifted = [height_m[start:end + 1].max() > LIFTED_M for start, end in stretches]
    return len(stretches), lifted.count(False)


def fell_off(name) -> str:
    return f"the {name.replace('_', ' ')} fell off the desk"


def at_even_times(values, update_rate_hz):
    """What the rows would have been every 1/30 s exactly.

    A row can only be noted at an update of the arm, up to 5 ms late. Jitter reacts to that so strongly that a smooth
    demonstration would get 25 m/s3 instead of 4. So this calculates the values in between, with cubic curves.
    """
    values, wanted = np.asarray(values, dtype=float), np.arange(len(values)) / ROWS_PER_S
    if len(values) < 4:
        return values
    noted = np.ceil(wanted * update_rate_hz - 1e-3) / update_rate_hz  # the first update that isn't too early
    first = np.clip(np.searchsorted(noted, wanted) - 2, 0, len(values) - 4)
    near = first[:, None] + np.arange(4)
    result = np.zeros_like(values)
    for one in range(4):
        share = np.ones(len(values))
        for other in set(range(4)) - {one}:
            share *= (wanted - noted[near[:, other]]) / (noted[near[:, one]] - noted[near[:, other]])
        result += share[:, None] * values[near[:, one]]
    return result


def jitter(place_m) -> float:
    """The typical (root mean square) jerk of a point in m/s3 while it moves. One row per 1/30 s.

    Jerk is how suddenly the acceleration changes. A smooth motion has little of it, a trembling one a lot.
    """
    if len(place_m) < 4:
        return 0.0
    jerk = np.linalg.norm(np.diff(place_m, 3, axis=0), axis=1) * ROWS_PER_S ** 3
    speed = np.linalg.norm(place_m[2:-1] - place_m[1:-2], axis=1) * ROWS_PER_S  # in the middle of the four rows
    return float(np.sqrt(np.mean(jerk[speed > MOVES_M_S] ** 2))) if (speed > MOVES_M_S).any() else 0.0


def measure_again(folder, results, settings) -> dict:
    """The saved results by scene, as they are measured now."""
    import mujoco

    from open_robolab.sim.scene import TASK_DESK, load_scene

    model, data = load_scene(desk=TASK_DESK)
    columns = [model.joint(name).qposadr[0] for name in settings.arm_description().joint_names]
    kinematics, rate_hz = Kinematics(settings.arm, settings.position_limits_rad), settings.arm_description().update_rate_hz
    for number, one in results.items():
        moments = np.load(Path(folder) / f"scene-{number}.npz")["moments"].astype(float)
        name, opening, height = task_scene(number).task.moves, [], []
        for moment in moments[:round(one.seconds * ROWS_PER_S) + 1]:
            data.qpos[:] = moment
            mujoco.mj_forward(model, data)
            opening.append(data.actuator("gripper").length[0])
            height.append(data.body(name).xpos[2] - HEIGHTS_M[name] / 2)
            if height[-1] < -FALLEN_M and not one.done:
                one = replace(one, seconds=(len(height) - 1) / ROWS_PER_S, reason=fell_off(name))
                break
        grasps, misses = count_grasps(np.array(opening), np.array(height))
        place = at_even_times(kinematics.points(moments[:len(height), columns])[0]["grasp"], rate_hz)
        results[number] = replace(one, grasps=grasps, misses=misses, jitter_m_s3=jitter(place))
    return results


class SceneTest:
    """Runs scenes one after another with one loaded model."""

    def __init__(self, arm, motion, settings, vla):
        self._arm, self._motion, self._vla = arm, motion, vla
        self._kinematics = Kinematics(settings.arm, settings.position_limits_rad)
        self._update_s = 1 / arm.description.update_rate_hz

    def run(self, number: int, longest_s: float = LONGEST_S) -> tuple[Result, np.ndarray]:
        """The result, and where everything was: MuJoCo's qpos, one row per 1/30 s."""
        scene, arm, vla = task_scene(number), self._arm, self._vla
        arm.place_objects(scene.poses())
        self._motion.resume()
        self._motion.reset(arm.reset_scene)
        answers, jumps = vla.answers, len(vla.jumps)
        vla.start(scene.command)
        begin_s = arm.latest_state().time_s
        moments, joints, opening, height = [], [], [], []
        name = scene.task.moves
        done_s, reason = None, ""
        while True:
            state = arm.latest_state()
            now_s = state.time_s - begin_s
            if now_s >= len(moments) / ROWS_PER_S - 1e-6:
                vla.tick()
                if vla.failure:
                    raise VlaError(vla.failure)
                poses = arm.object_poses()
                moments.append(arm.scene_position())
                joints.append(state.position_rad.copy())
                opening.append(state.finger_opening_m)
                height.append(poses[name][0][2] - HEIGHTS_M[name] / 2)
                reason = scene.missing(poses, state.finger_opening_m)
                if not reason and done_s is None:
                    done_s = now_s
                if height[-1] < -FALLEN_M and done_s is None:
                    reason = fell_off(name)
                    break
            status = self._motion.update()
            if status.needs_resume:
                reason = reason and status.reason
                break
            if now_s >= (longest_s if done_s is None else done_s + AFTER_S):
                break
        vla.stop()
        rows = len(joints) if done_s is None else round(done_s * ROWS_PER_S) + 1
        place = at_even_times(self._kinematics.points(np.array(joints[:rows]))[0]["grasp"], 1 / self._update_s)
        grasps, misses = count_grasps(opening[:rows], np.array(height[:rows]))
        between = [math.dist(*self._kinematics.points(np.array(pair)[:, :6])[0]["grasp"]) for pair in vla.jumps[jumps:]]
        return Result(
            number, done_s is not None, now_s if done_s is None else done_s, grasps, misses, jitter(place),
            float(np.sqrt(np.mean(np.square(between)))) if between else math.nan, vla.answers - answers,
            "" if done_s is not None else reason), np.array(moments)


@dataclass(frozen=True)
class Summary:
    scenes: int
    done: int
    grasps: int
    misses: int
    scenes_with_miss: int
    clean: int  # scenes that were done without a missed grasp
    jitter_m_s3: float  # median over the scenes, so that one bad scene doesn't decide
    jump_m: float  # median too
    seconds: float  # median over the scenes that were done, nan if none was

    @property
    def success(self) -> float:
        return self.done / self.scenes

    @property
    def success_range(self) -> tuple[float, float]:
        """Where the success rate probably lies (95%, Wilson), because so many scenes only give an estimate."""
        z, n, p = 1.96, self.scenes, self.success
        middle, spread = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
        return max(0.0, (middle - spread) / (1 + z * z / n)), min(1.0, (middle + spread) / (1 + z * z / n))


def summarize(results) -> Summary:
    def middle(values):
        values = [value for value in values if not math.isnan(value)]
        return float(np.median(values)) if values else math.nan

    return Summary(len(results), sum(one.done for one in results), sum(one.grasps for one in results),
                   sum(one.misses for one in results), sum(one.misses > 0 for one in results),
                   sum(one.done and not one.misses for one in results),
                   middle([one.jitter_m_s3 for one in results]), middle([one.jump_m for one in results]),
                   middle([one.seconds for one in results if one.done]))


def summary_lines(summary: Summary) -> list[str]:
    low, high = summary.success_range
    return [
        f"Success:       {summary.done} of {summary.scenes} scenes, {summary.success:.0%} "
        f"(probably between {low:.0%} and {high:.0%})",
        f"Grasp misses:  {summary.misses} of {summary.grasps} grasps, in {summary.scenes_with_miss} scenes",
        f"Jitter:        {summary.jitter_m_s3:.1f} m/s3",
        f"Answer jumps:  {1000 * summary.jump_m:.1f} mm between two answers in a row",
        f"Time per task: {summary.seconds:.1f} s",
    ]


def test_model(model, folder, scenes, settings, join=True, thinking_s=THINKING_S, longest_s=LONGEST_S, device=None,
               number_format=None, steps=None, rows_used=None, tell=print) -> list[Result]:
    """Test `model` in the scenes with these numbers. Saves each result in `folder`, and goes on there if interrupted."""
    from open_robolab.sim.cameras import SimulatedCameras
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.sim.scene import TASK_DESK
    from open_robolab.vla_runner import ROWS_USED

    check_model(model, settings)  # also before using saved results, which may be from another arm
    folder = Path(folder)
    conditions = {"model": str(Path(model).resolve()) if Path(model).exists() else str(model), "join": join,
                  "thinking_s": thinking_s, "longest_s": longest_s, "number_format": number_format, "steps": steps,
                  "rows_used": rows_used or ROWS_USED, "seed": SEED}
    file = folder / "test.json"
    saved = json.loads(file.read_text(encoding="utf-8")) if file.exists() else None
    if saved and saved["conditions"] != conditions:
        raise VlaError(f"{folder} holds a test of another model or with other options. Choose another folder")
    results = {one["scene"]: Result(**one) for one in saved["results"]} if saved else {}

    def save():
        file.write_text(json.dumps({"measure": MEASURE, "conditions": conditions, "results": [
            asdict(results[key]) for key in sorted(results)]}, indent=1) + "\n", encoding="utf-8")

    if saved and saved.get("measure") != MEASURE:
        tell(f"Measuring the results in {folder} again, from the saved motions")
        results = measure_again(folder, results, settings)
        save()
    todo = [number for number in scenes if number not in results]
    if not todo:
        return [results[number] for number in scenes]
    folder.mkdir(parents=True, exist_ok=True)
    with PhysicsArm(settings.arm_description(), desk=TASK_DESK, real_time=False) as arm:
        make_ready(arm)
        motion = MotionControl(arm, settings)
        vla = VlaRunner(arm, motion, settings, SimulatedCameras(arm), str(model), device, number_format, steps,
                        rows_used or ROWS_USED, join, thinking_s, SEED)
        try:
            test, start_s = SceneTest(arm, motion, settings, vla), time.perf_counter()
            for count, number in enumerate(todo, 1):
                result, moments = test.run(number, longest_s)
                np.savez_compressed(folder / f"scene-{number}.npz", moments=moments.astype(np.float32))
                results[number] = result
                save()
                left_min = (time.perf_counter() - start_s) / count * (len(todo) - count) / 60
                what = f"done in {result.seconds:.0f} s" if result.done else f"NOT DONE, {result.reason}"
                tell(f"Scene {number}: {what}. {result.misses} of {result.grasps} grasps missed, jitter "
                     f"{result.jitter_m_s3:.1f} m/s3. {count} of {len(todo)}, about {left_min:.0f} min left")
        finally:
            vla.close()
    return [results[number] for number in scenes]


test_model.__test__ = False  # pytest would take it for a test


def main(arguments=None):
    """Measure how well a tuned VLA model does its tasks in scenes that it has never seen."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.vla_test", description=main.__doc__)
    add_model_options(parser)
    parser.add_argument("--scenes", type=int, default=SCENES,
                        help=f"how many scenes, from scene {FIRST_TEST_SCENE} (default: %(default)s)")
    parser.add_argument("--to", metavar="FOLDER", default="outputs/vla-test",
                        help="a folder for the results. A test that was stopped goes on there (default: %(default)s)")
    parser.add_argument("--settings", help="your settings file, if you have one")
    options = parser.parse_args(arguments)
    if options.scenes < 1:
        return "--scenes must be at least 1"
    try:
        results = test_model(
            options.model, options.to, range(FIRST_TEST_SCENE, FIRST_TEST_SCENE + options.scenes),
            load_settings(options.settings), not options.separate_answers, device=options.device,
            number_format=options.number_format, steps=options.steps, rows_used=options.rows_used,
            tell=lambda text: print(text, flush=True))
    except (VlaError, RobotError, SettingsError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        return "\nStopped. Start it again to go on from here"
    print("", *summary_lines(summarize(results)), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
