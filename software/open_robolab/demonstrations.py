"""Records demonstrations of the VLA's tasks by itself, with smooth motions (part of module S14).

    python -m open_robolab.demonstrations recordings/vla-smooth

It knows where the objects are, which only the simulation can tell, and does two kinds of sessions:

- the whole task, in one flowing motion without stops at the corners
- a correction: the recording begins with the gripper beside the object, or closed on nothing above it, and shows
  how to get from there to a good grasp. A wide one begins much farther beside the object, on the way down. How the gripper got there isn't recorded, so the model doesn't learn it

Explained in docs/vla-steadiness.md. Units are SI and radians.
"""

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

from open_robolab.kinematics import Kinematics
from open_robolab.motion_control import MotionControl
from open_robolab.motion_target import JointTarget
from open_robolab.recorder import Recorder, RecordingError
from open_robolab.robot import RobotError, make_ready
from open_robolab.session_writer import NOTES
from open_robolab.settings import SettingsError, load_settings
from open_robolab.tasks import FIRST_TEST_SCENE, HEIGHTS_M, SQUARE_CENTER_M, TaskScene, task_scene

SENDER = "demonstrations"
TASKS_SHOWN, CORRECTIONS_SHOWN, WIDE_SHOWN = 200, 100, 0  # by default. 100 wide ones made the model no better
TOOL_DOWN = (0.0, 0.0, 1.0, 0.0)

HIGH_M = 0.11  # grasp point above the desk while it carries an object or moves over one
LET_GO_ABOVE_M = 0.002
OPEN_M, GRIP_M = 0.08, 0.03  # finger opening. The objects are 50 mm wide
FASTEST_M_S = 0.18  # of the grasp point, in the middle of a stroke. The limit for the whole arm is 0.25
SHORTEST_STROKE_S = 0.5
GRIP_S, LET_GO_S = 0.55, 0.35  # for the fingers

# A correction begins this far beside the object, in a random direction
FARTHEST_BESIDE_M, LEAST_BESIDE_M = 0.025, 0.008
MISSED_ABOVE_M = 0.012  # between the object's top and closed fingertips, after a missed grasp
MISSED_SHARE = 0.4  # of the corrections begin like that

# A wide correction begins here. The first model trained with corrections came down 60 to 70 mm beside the object
WIDE_LEAST_M, WIDE_FARTHEST_M = 0.03, 0.11
WIDE_LEAST_X_M, WIDE_REACH_M = 0.15, 0.32  # not over the arm's own base, and within its reach when it is high up
TO_MIDDLE_SHARE = 0.7  # of them are off toward the middle of the desk, as that model was


class DemonstrationError(Exception):
    """The arm didn't do the task."""


def smooth_step(share):
    """From 0 to 1 with the least jerk: speed and acceleration are 0 at both ends."""
    share = np.clip(share, 0.0, 1.0)
    return share ** 3 * (10 - 15 * share + 6 * share ** 2)


class Way:
    """A path of the grasp point, made of smooth strokes. A stroke may begin before the one before has ended."""

    def __init__(self, start_m):
        self._start = np.array(start_m, dtype=float)
        self._end = self._start.copy()
        self._strokes, self._openings = [], []
        self.seconds = 0.0

    def to(self, x=None, y=None, z=None, overlap=0.0):
        """Go there. Coordinates that are left out stay. overlap: share of this stroke that runs during the last one."""
        end = np.array([now if new is None else new for now, new in zip(self._end, (x, y, z))])
        change = end - self._end
        lasts_s = max(1.875 * np.linalg.norm(change) / FASTEST_M_S, SHORTEST_STROKE_S)
        begin_s = max(0.0, self.seconds - overlap * lasts_s)
        self._strokes.append((begin_s, lasts_s, change))
        self._end, self.seconds = end, max(self.seconds, begin_s + lasts_s)
        return self

    def fingers(self, opening_m, wait_s=0.0):
        self._openings.append((self.seconds, opening_m))
        self.seconds += wait_s
        return self

    def at(self, time_s):
        """Position in m and finger opening in m, or None before the first `fingers`."""
        place = self._start + sum(change * smooth_step((time_s - begin) / lasts) for begin, lasts, change in self._strokes)
        opening = None
        for begin, new in self._openings:
            if time_s >= begin:
                opening = new
        return place, opening


def _finish(way: Way, scene: TaskScene) -> Way:
    """From above the object: take it, put it on the square, and go up."""
    height = HEIGHTS_M[scene.task.moves] / 2
    x, y = SQUARE_CENTER_M
    way.to(z=height, overlap=0.35).fingers(GRIP_M, GRIP_S)
    way.to(z=HIGH_M).to(x, y, overlap=0.45).to(z=height + LET_GO_ABOVE_M, overlap=0.35)
    return way.fingers(OPEN_M, LET_GO_S).to(z=HIGH_M)


def whole_task(scene: TaskScene, start_m) -> Way:
    x, y, _ = scene.places[scene.task.moves]
    return _finish(Way(start_m).fingers(OPEN_M).to(x, y, HIGH_M), scene)


def correction(scene: TaskScene, start_m) -> Way:
    """From a place beside or above the object that is a little wrong."""
    x, y, _ = scene.places[scene.task.moves]
    clear_m = HEIGHTS_M[scene.task.moves] + 0.03  # the open fingertips are above the object
    way = Way(start_m).fingers(OPEN_M)
    way.to(z=max(clear_m, start_m[2]))
    return _finish(way.to(x, y, overlap=0.4), scene)


def wrong_place(scene: TaskScene) -> tuple[np.ndarray, float]:
    """Where correction `scene.number` begins: the grasp point in m, and the finger opening. Always the same."""
    random = np.random.default_rng([scene.number, 7])
    x, y, _ = scene.places[scene.task.moves]
    height = HEIGHTS_M[scene.task.moves]
    beside, turn = random.uniform(LEAST_BESIDE_M, FARTHEST_BESIDE_M), random.uniform(-math.pi, math.pi)
    missed = random.random() < MISSED_SHARE
    z = height + MISSED_ABOVE_M if missed else height + random.uniform(0.012, 0.05)
    return np.array([x + beside * math.cos(turn), y + beside * math.sin(turn), z]), GRIP_M if missed else OPEN_M


def wide_place(scene: TaskScene) -> tuple[np.ndarray, float]:
    """Where wide correction `scene.number` begins, as `wrong_place` gives it. The open fingers are above everything."""
    random = np.random.default_rng([scene.number, 11])
    x, y, _ = scene.places[scene.task.moves]
    while True:
        beside, turn = random.uniform(WIDE_LEAST_M, WIDE_FARTHEST_M), random.uniform(-math.pi, math.pi)
        if random.random() < TO_MIDDLE_SHARE:
            turn = -math.copysign(math.pi / 2, y) + random.normal(0, 0.3)
        at = np.array([x + beside * math.cos(turn), y + beside * math.sin(turn)])
        if at[0] > WIDE_LEAST_X_M and np.hypot(*at) < WIDE_REACH_M:
            break
    near = [name for name, place in scene.places.items() if math.dist(at, place[:2]) < 0.10 or name == scene.task.moves]
    lowest = max(HEIGHTS_M[name] for name in near) + 0.012
    return np.append(at, random.uniform(lowest, HIGH_M + 0.02)), OPEN_M


class Demonstrator:
    """Does the tasks with a simulated arm, as fast as the computer can."""

    def __init__(self, arm, motion: MotionControl, settings):
        self._arm, self._motion = arm, motion
        self._kinematics = Kinematics(settings.arm, settings.position_limits_rad)
        self._update_s = 1 / arm.description.update_rate_hz

    def begin(self, scene: TaskScene, place=None):
        """Put everything at the start of the scene. place: from `wrong_place`, to go there first."""
        self._arm.place_objects(scene.poses())
        self._motion.reset(self._arm.reset_scene)
        if place is not None:
            (x, y, z), opening_m = place
            self.follow(Way(self._place()).fingers(opening_m).to(x, y, HIGH_M).to(z=z))
            self.follow(Way((x, y, z)).fingers(opening_m, 0.3))

    def follow(self, way: Way):
        begin_s = self._arm.latest_state().time_s
        near = self._arm.latest_state().position_rad
        opening = self._arm.latest_state().finger_opening_m
        while (now_s := self._arm.latest_state().time_s - begin_s) < way.seconds + 0.1:
            place, wanted = way.at(now_s + self._update_s)
            opening = opening if wanted is None else wanted
            angles = self._kinematics.inverse(place, TOOL_DOWN, near=near)
            if angles is None:
                raise DemonstrationError(f"the arm can't reach {np.round(place, 3)}")
            near = angles
            self._motion.send(JointTarget(begin_s + now_s, SENDER, tuple(angles.tolist()), opening))
            status = self._motion.update()
            if status.needs_resume:
                raise DemonstrationError(status.reason)

    def do(self, scene: TaskScene, way):
        """way: whole_task or correction. Raises DemonstrationError if the task isn't done at the end."""
        self.follow(way(scene, self._place()))
        if missing := scene.missing(self._arm.object_poses(), self._arm.latest_state().finger_opening_m):
            raise DemonstrationError(missing)

    def _place(self):
        return self._kinematics.points(self._arm.latest_state().position_rad)[0]["grasp"]


def note_what_was_shown(folder, tasks, corrections) -> dict:
    """Write into the folder's notes how many sessions of each kind it has. Training passes this on."""
    scenes = shown_already(folder)
    shown = {"whole_tasks": sum(number < tasks for number in scenes),
             "corrections": sum(tasks <= number < tasks + corrections for number in scenes),
             "wide_corrections": sum(number >= tasks + corrections for number in scenes)}
    file = Path(folder) / NOTES
    notes = json.loads(file.read_text(encoding="utf-8")) | {"automatic": shown}
    file.write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")
    return shown


def shown_already(folder) -> set[int]:
    """The numbers of the scenes that the folder has sessions of."""
    from open_robolab.check_sessions import find_scene
    from open_robolab.playback import open_dataset, split_sessions

    if not (Path(folder) / "meta/info.json").exists():
        return set()
    scenes = [find_scene(session) for session in split_sessions(open_dataset(folder))]
    return {scene.number for scene in scenes if scene}


def record(folder, tasks: int, corrections: int, wide: int, settings, size_px=None, tell=print) -> list[str]:
    """Record scenes 0 to tasks - 1 as a whole, then corrections, then wide ones. Returns what went wrong.

    Scenes that the folder already has are left out, so an interrupted run can go on.
    """
    from open_robolab.sim.cameras import SIZE_PX, SimulatedCameras
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.sim.scene import TASK_DESK

    done, problems = shown_already(folder), []
    todo = [number for number in range(tasks + corrections + wide) if number not in done]
    if not todo:
        return problems
    start_s = time.perf_counter()
    with PhysicsArm(settings.arm_description(), desk=TASK_DESK, real_time=False) as arm:
        make_ready(arm)
        motion = MotionControl(arm, settings)
        demonstrator = Demonstrator(arm, motion, settings)
        with Recorder(folder, motion, settings, SimulatedCameras(arm, size_px=size_px or SIZE_PX),
                      arm.object_poses) as recorder:
            for count, number in enumerate(todo, 1):
                scene, corrects = task_scene(number), number >= tasks
                far = number >= tasks + corrections
                kind = "wide correction" if far else "correction" if corrects else "whole task"
                try:
                    demonstrator.begin(scene, wide_place(scene) if far else wrong_place(scene) if corrects else None)
                    recorder.begin(scene.command)
                    demonstrator.do(scene, correction if corrects else whole_task)
                except DemonstrationError as error:
                    if recorder.recording:
                        recorder.drop()
                    motion.resume()
                    problems.append(f"scene {number}, {kind}: {error}")
                    tell(f"Left out {problems[-1]}")
                    continue
                seconds = recorder.keep()
                while recorder.waiting and not recorder.failure:
                    time.sleep(0.01)
                left_min = (time.perf_counter() - start_s) / count * (len(todo) - count) / 60
                tell(f"Scene {number}, {kind}: {seconds:.0f} s. {count} of {len(todo)}, about {left_min:.0f} min left")
    return problems


def main(arguments=None):
    """Record smooth demonstrations and corrections of the VLA's tasks, without a person."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.demonstrations", description=main.__doc__)
    parser.add_argument("folder", nargs="?", default="recordings/vla-smooth",
                        help="where the sessions go. A folder of its own (default: %(default)s)")
    parser.add_argument("--tasks", type=int, default=TASKS_SHOWN, help="how many whole tasks (default: %(default)s)")
    parser.add_argument("--corrections", type=int, default=CORRECTIONS_SHOWN,
                        help="how many corrections near the grasp (default: %(default)s)")
    parser.add_argument("--wide-corrections", type=int, default=WIDE_SHOWN,
                        help="how many corrections from farther away, in the scenes after those (default: %(default)s)")
    parser.add_argument("--training", action="store_true",
                        help="then make the training data from them, as prepare_training does")
    parser.add_argument("--settings", help="your settings file, if you have one")
    options = parser.parse_args(arguments)
    numbers = options.tasks, options.corrections, options.wide_corrections
    if min(numbers) < 0 or not 0 < sum(numbers) <= FIRST_TEST_SCENE:
        return f"--tasks, --corrections and --wide-corrections must be 1 to {FIRST_TEST_SCENE} together. Later scenes are for testing"
    os.environ["HF_HUB_OFFLINE"] = "1"  # everything stays on this computer
    os.environ.setdefault("HF_DATASETS_DISABLE_PROGRESS_BARS", "1")
    try:
        problems = record(options.folder, *numbers, load_settings(options.settings),
                          tell=lambda text: print(text, flush=True))
        shown = note_what_was_shown(options.folder, options.tasks, options.corrections)
    except (RecordingError, RobotError, SettingsError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        return "\nStopped. Start it again to go on from here"
    print(f"\nDone. The folder has {shown['whole_tasks']} whole tasks, {shown['corrections']} corrections and "
          f"{shown['wide_corrections']} wide ones. {len(problems)} scenes were left out.")
    if options.training:
        from open_robolab import prepare_training

        return prepare_training.main([options.folder])
    print(f'Next, make the training data:\n  python -m open_robolab.prepare_training "{options.folder}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
