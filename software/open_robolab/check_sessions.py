"""Checks recorded sessions of the VLA's tasks before training (part of module S14).

    python -m open_robolab.check_sessions recordings/vla-tasks

It says which sessions are good to learn from, why the others aren't, and which scenes to record again. It
changes nothing. Pauses don't count against a session, because prepare_training.py cuts them. In your own code:

    reports = check_folder("recordings/vla-tasks")
    train_on = [report.number for report in reports if report.good]

Explained in docs/session-check.md. Units are SI and radians.
"""

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from open_robolab.kinematics import Kinematics
from open_robolab.playback import PlaybackError, Session, count_sessions, open_dataset, split_sessions
from open_robolab.session_writer import NOTES, lock_folder
from open_robolab.tasks import FIRST_TEST_SCENE, LET_GO_M, TASKS, TaskScene, task_scene

SCENES = 48  # to begin with, as in docs/vla-tasks.md

# The limits below are chosen, not measured: no model was trained on sessions near them yet
LONGEST_S = 60.0  # without the pauses
LONGEST_PAUSE_S = 2.0  # of those that can't be cut
MOST_DETOUR = 2.0  # times the direct way
MOST_PUSHED_M = 0.030  # along the desk. Closing the fingers around an object moves it by up to 15 mm
HIGHEST_DROP_M = 0.030
FALL_M, FALL_S = 0.035, 0.1  # an object that sinks this far in this time fell. The gripper moves up to 25 mm

STILL_RAD_S, STILL_FINGERS_M_S = 0.03, 0.005  # slower than this is standing still
CLOSED_M = 0.055  # finger opening. Both objects are 50 mm wide
OFF_THE_DESK_M = 0.002
CLEARANCE_M = 0.05  # how high an object is lifted on the direct way
KEPT_ROWS = 3  # at each end of a pause, 0.1 s, so that the arm still slows down and starts gently
LARGEST_STEP_RAD, LARGEST_STEP_M = 0.01, 0.001  # between the rows before and after a cut, for joints and fingers
OBJECT_STILL_M = 0.001  # an object that moves more during a pause, for example falls, is worth seeing
SAME_PLACE_M = 0.002  # objects settle a little at the start
JUMP = 2.0  # times what the fastest joint can do in one row

FLAT_PICTURE = 2.0  # of 255: how much brightness varies in a picture of a single color
FROZEN_PICTURE = 0.5  # of 255: how much two pictures of the same moment differ after saving as video
PICTURES_LOOKED_AT = 5  # per camera and session


@dataclass(frozen=True)
class Report:
    number: int  # of the session in its folder
    scene: TaskScene | None  # None if it isn't one of the numbered scenes
    seconds: float
    longest_pause_s: float
    detour: float  # length of the gripper's way, as a multiple of the direct way. nan if unknown
    problems: tuple[str, ...]

    @property
    def good(self) -> bool:
        return not self.problems


def check_folder(folder) -> list[Report]:
    """Check every session in the folder, with its pictures. Raises PlaybackError if it can't be read."""
    return check_sessions(folder)[0]


def check_sessions(folder):
    """The reports as from check_folder, and the opened LeRobotDataset."""
    if not count_sessions(folder):
        raise PlaybackError(f"{folder} holds no recorded sessions")
    try:
        settings = json.loads((Path(folder) / NOTES).read_text(encoding="utf-8"))["settings"]
    except FileNotFoundError:
        raise PlaybackError(f"{folder} wasn't made by Open RoboLab's recorder") from None
    dataset = open_dataset(folder)
    reports, first_row = [], 0
    for number, session in enumerate(split_sessions(dataset)):
        rows = range(first_row, first_row + len(session.position))
        first_row = rows.stop
        reports.append(check_session(session, settings, number, picture_problems(dataset, rows)))
    return reports, dataset


def check_session(session: Session, settings: dict, number: int = 0, more_problems=()) -> Report:
    """Check everything but the pictures.

    settings: the testbed settings during the session, as a dictionary, such as dataclasses.asdict(settings).
    more_problems: found elsewhere, to go into the report too.
    """
    problems = []
    scene = find_scene(session)
    stretches = pauses(session)
    longest_s = max((end - start for start, end in stretches), default=0) / session.rows_per_s
    detour = math.nan

    values = [session.position, session.command, *(part for pose in session.objects.values() for part in pose)]
    if not all(np.isfinite(part).all() for part in values):
        problems.append("it holds values that aren't numbers")
    else:
        if scene is None:
            problems.append("it doesn't start as one of the numbered scenes with its command")
        else:
            if scene.number >= FIRST_TEST_SCENE:
                problems.append(f"scene {scene.number} is for testing the model, so it must not be trained on")
            grasp_m = Kinematics(settings["arm"]).points(session.position[:, :6])[0]["grasp"]
            found, detour = _handling_problems(session, scene, grasp_m)
            problems += found
        problems += _motion_problems(session, settings, stretches)
    return Report(number, scene, session.seconds, longest_s, detour, (*problems, *more_problems))


def find_scene(session: Session) -> TaskScene | None:
    """The numbered scene that a session shows, from its command and where the objects start."""
    if session.task not in [task.command for task in TASKS]:
        return None
    for number in range(2 * FIRST_TEST_SCENE):
        scene = task_scene(number)
        if (scene.command == session.task and scene.places.keys() == session.objects.keys()
                and all(math.dist(session.objects[name][0][0][:2], place[:2]) < SAME_PLACE_M
                        for name, place in scene.places.items())):
            return scene
    return None


# What the gripper did with the object


def _handling_problems(session, scene, grasp_m):
    """What went wrong, and how long the gripper's way was as a multiple of the direct way."""
    problems = []
    last = {name: (place[-1], turn[-1]) for name, (place, turn) in session.objects.items()}
    opening_m = session.position[:, -1]
    if missing := scene.missing(last, opening_m[-1]):
        problems.append(f"the task isn't done at the end: {missing}")

    name = scene.task.moves
    text = name.replace("_", " ")
    place = session.objects[name][0]
    height_m = place[:, 2] - scene.poses()[name][0][2]
    steps_m = np.linalg.norm(np.diff(place[:, :2], axis=0), axis=1)
    pushed_m = steps_m[(height_m[1:] < OFF_THE_DESK_M) & (steps_m > 1e-4)].sum()
    if pushed_m > MOST_PUSHED_M:
        problems.append(f"the {text} was pushed {1000 * pushed_m:.0f} mm along the desk. Lift it instead")

    # A correction may begin with the fingers closed on nothing, which isn't a grasp
    closed = [stretch for stretch in _closed_stretches(opening_m) if stretch[0] > 0]
    if not closed:
        problems.append("the fingers never closed around anything")
        return problems, math.nan
    if len(closed) > 1:
        problems.append(f"the fingers closed {len(closed)} times. Grasp once, and put it down once")

    rows = round(FALL_S * session.rows_per_s)
    fell = len(height_m) > rows and (height_m[:-rows] - height_m[rows:]).max() > FALL_M
    grasp, release = closed[-1]
    while release > grasp and opening_m[release] > opening_m[release - 1] + 1e-4:
        release -= 1  # back to where the fingers began to open
    if fell:
        problems.append(f"the {text} fell")
    elif height_m[release] > HIGHEST_DROP_M:
        problems.append(f"the {text} was dropped from {1000 * height_m[release]:.0f} mm. Lower it to the desk first")

    # The keyboard moves along one axis at a time, so the direct way does too
    grasp = closed[0][0]
    direct_m = (abs(grasp_m[grasp] - grasp_m[0]).sum()
                + abs(grasp_m[release] - grasp_m[grasp])[:2].sum() + 2 * CLEARANCE_M
                + abs(grasp_m[-1] - grasp_m[release]).sum())
    detour = np.linalg.norm(np.diff(grasp_m, axis=0), axis=1).sum() / direct_m
    if detour > MOST_DETOUR:
        problems.append(f"the gripper's way was {detour:.1f} times the direct one. Go straight for it")
    return problems, detour


def _closed_stretches(opening_m):
    """First and last row of each time the fingers were closed. In between they must open far enough to let go."""
    stretches, start, last = [], None, 0
    for row, opening in enumerate(opening_m):
        if opening < CLOSED_M:
            start, last = row if start is None else start, row
        elif opening >= LET_GO_M and start is not None:
            stretches.append((start, last))
            start = None
    return stretches + ([(start, last)] if start is not None else [])


# How the arm moved


def _motion_problems(session, settings, stretches):
    problems = []
    rate, kept = session.rows_per_s, rows_to_keep(session)
    if len(kept) / rate > LONGEST_S:
        problems.append(f"it took {len(kept) / rate:.0f} s without the pauses. The limit is {LONGEST_S:.0f} s")
    for start, end in stretches:
        left = np.count_nonzero((kept >= start) & (kept < end))
        if left / rate > LONGEST_PAUSE_S:
            problems.append(f"the arm hardly moved for {left / rate:.1f} s after {start / rate:.0f} s, "
                            "but too much happened to cut this out")

    farthest = JUMP * np.array(list(settings["speed_limits_rad_s"].values())) / rate
    for what, values in (("arm", session.position), ("command", session.command)):
        jumps = (abs(np.diff(values[:, :-1], axis=0)) > farthest).any(axis=1)
        if jumps.any():
            problems.append(f"the {what} jumps after {np.argmax(jumps) / rate:.1f} s. The computer may have paused")
            break
    return problems


def pauses(session: Session) -> list[tuple[int, int]]:
    """First row and row after the last of each stretch in which neither the arm nor the fingers moved."""
    limit = np.array([STILL_RAD_S] * (session.position.shape[1] - 1) + [STILL_FINGERS_M_S]) / session.rows_per_s
    moves = np.zeros(len(session.position), bool)
    for values in (session.position, session.command):
        change = np.abs(np.gradient(values, axis=0))  # per row, over the rows before and after
        moves |= (change > limit).any(axis=1)
    edges = np.flatnonzero(np.diff(np.concatenate([[False], ~moves, [False]]).astype(int)))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def rows_to_keep(session: Session) -> np.ndarray:
    """The numbers of the rows that stay when the pauses are cut."""
    keep = np.ones(len(session.position), bool)
    for start, end in pauses(session):
        first, last = start + KEPT_ROWS, end - KEPT_ROWS  # the rows from first to before last go
        if last <= first:
            continue
        # The rows that become neighbors must fit together, though the arm may have crept a little
        steps = [abs(values[last] - values[first - 1]) for values in (session.position, session.command)]
        if any(step[:-1].max() > LARGEST_STEP_RAD or step[-1] > LARGEST_STEP_M for step in steps):
            continue
        if any(np.ptp(place[start:end], axis=0).max() > OBJECT_STILL_M for place, _ in session.objects.values()):
            continue
        keep[first:last] = False
    return np.flatnonzero(keep)


# Pictures


def picture_problems(dataset, rows) -> list[str]:
    """What is wrong with some pictures of each camera, of any size. rows: those of one session."""
    cameras = dataset.meta.camera_keys
    if not cameras:
        return ["it has no pictures"]
    looked_at = np.unique(np.linspace(rows[0], rows[-1], PICTURES_LOOKED_AT).astype(int))
    try:
        moments = [dataset[int(row)] for row in looked_at]
    except Exception as error:  # each video library has its own kinds
        reason = (str(error) or type(error).__name__).splitlines()[0]
        return [f"its pictures can't be read: {reason}"]
    problems = []
    for camera in cameras:
        name = camera.removeprefix("observation.images.")
        pictures = [255 * moment[camera].float().mean(dim=0) for moment in moments]
        if any(float(picture.std()) < FLAT_PICTURE for picture in pictures):
            problems.append(f"a picture of the {name} camera has only one color")
        elif all(float((picture - pictures[0]).abs().mean()) < FROZEN_PICTURE for picture in pictures[1:]):
            problems.append(f"the pictures of the {name} camera never change")
    return problems


# The program


def summary(reports, folder, scenes: int = SCENES) -> tuple[list[str], bool]:
    """What to do next, line by line, and whether scenes 0 to scenes - 1 all have a good session."""
    good = {report.scene.number for report in reports if report.good}
    seen = {report.scene.number for report in reports if report.scene}
    again = sorted(number for number in seen - good if number < FIRST_TEST_SCENE)
    new = [number for number in range(scenes) if number not in seen]
    record = f'python -m open_robolab.teleoperation --vla-tasks --record "{folder}" --scene'
    lines = [f"{sum(report.good for report in reports)} of {len(reports)} sessions are good. "
             f"{len(good & set(range(scenes)))} of the {scenes} scenes have a good one."]
    if again:
        lines += [f"Record again: scene {_ranges(again)}. For each one, start this and close the window after saving:",
                  f"  {record} {again[0]}"]
    if new:
        lines += [f"Not recorded yet: scene {_ranges(new)}. To go on:", f"  {record} {new[0]}"]
    if good:
        lines.append(f"Good sessions, for training: {[report.number for report in reports if report.good]}")
    return lines, good.issuperset(range(scenes))


def _ranges(numbers):
    """[1, 2, 3, 7] as "1 to 3, 7"."""
    parts = []
    for number in numbers:
        if parts and number == parts[-1][1] + 1:
            parts[-1][1] = number
        else:
            parts.append([number, number])
    return ", ".join(str(first) if first == last else f"{first} to {last}" for first, last in parts)


def main(arguments=None):
    """Check recorded sessions of the VLA's tasks before training. It changes nothing."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.check_sessions", description=main.__doc__)
    parser.add_argument("folder", nargs="?", default="recordings/vla-tasks",
                        help="the folder with the sessions (default: %(default)s)")
    parser.add_argument("--scenes", type=int, default=SCENES,
                        help="how many scenes you want to record, from scene 0 (default: %(default)s)")
    options = parser.parse_args(arguments)
    try:
        if count_sessions(options.folder) and not (lock := lock_folder(options.folder)):
            return (f"Recordings in {options.folder} are still being saved, or the demo is still open. "
                    "Wait until it is done, then check again")
        reports = check_folder(options.folder)
    except (PlaybackError, OSError) as error:
        return str(error)
    for report in reports:
        scene = f"scene {report.scene.number}" if report.scene else "unknown scene"
        detour = "" if math.isnan(report.detour) else f", way {report.detour:.1f} x direct"
        print(f"Session {report.number}, {scene}: {'good' if report.good else 'NOT GOOD'} "
              f"({report.seconds:.0f} s, longest pause {report.longest_pause_s:.1f} s{detour})")
        for problem in report.problems:
            print(f"  - {problem}")
    lines, complete = summary(reports, options.folder, options.scenes)
    print("", *lines, sep="\n")
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
