"""Repeats recorded sessions in the simulation as it is now, and draws their pictures again (part of module S12).

    python -m open_robolab.redraw recordings/vla-tasks

Use it after the arm, the objects or the desk changed their look, so that nobody has to record again. The arm gets
every recorded joint command once more, with physics. That also repeats the gripper's path, as long as the lengths
between the joints stay the same. Sessions that no longer finish their task are left out.

It writes to recordings/vla-tasks-redrawn and leaves the recordings as they are. If it is stopped, the same command
goes on from there. Explained in docs/redraw.md. Units
are SI and radians.
"""

import argparse
import hashlib
import json
import math
import os
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from open_robolab.check_sessions import find_scene
from open_robolab.collisions import CollisionCheck
from open_robolab.kinematics import Kinematics
from open_robolab.playback import PlaybackError, Session, count_sessions, open_dataset, split_sessions
from open_robolab.recorder import ROWS_PER_S, Recorder, RecordingError
from open_robolab.robot import JointCommand, RobotError, make_ready
from open_robolab.session_writer import NOTES, lock_folder
from open_robolab.settings import SettingsError, load_settings
from open_robolab.tasks import HEIGHTS_M

# Objects that changed since something was recorded: the name before and now. Commands change in the same way
RENAMED = {"red_block": "green_block"}
LIMIT_TOLERANCE_RAD = 0.002  # a command this far past a limit is moved onto it


class Repeater:
    """Gives a simulated arm the commands of sessions. To a Recorder, it looks like motion control."""

    def __init__(self, arm, settings):
        self._arm, self._settings = arm, settings
        self._check = CollisionCheck(settings)
        self._kinematics = Kinematics(settings.arm, settings.position_limits_rad)
        self._watchers = []

    def watch(self, watcher) -> None:
        self._watchers.append(watcher)

    def unwatch(self, watcher) -> None:
        self._watchers.remove(watcher)

    def refusal(self, session: Session) -> str:
        """Why this arm can't make the motions of a session, or ""."""
        low, high = np.array(list(self._settings.position_limits_rad.values())).T
        for values in (session.position, session.command):
            past = np.maximum(low - values[:, :-1], values[:, :-1] - high)
            if past.max() > LIMIT_TOLERANCE_RAD:
                row, joint = np.unravel_index(past.argmax(), past.shape)
                return (f"{session.joint_names[joint]} would have to go to {math.degrees(values[row, joint]):.0f} "
                        f"degrees, and may only go from {math.degrees(low[joint]):.0f} to {math.degrees(high[joint]):.0f}")
        for row in session.command:
            if hit := self._check.pose(np.clip(row[:-1], low, high), row[-1]):
                return f"the {hit.first.replace('_', ' ')} would touch the {hit.second.replace('_', ' ')}"
        return ""

    def put_back(self, session: Session) -> None:
        """The arm and the objects to where the session started."""
        self._arm.place_objects({name: (place[0], turn[0]) for name, (place, turn) in session.objects.items()})
        self._arm.place_arm(session.position[0, :-1], session.position[0, -1])
        self._arm.reset_scene()

    def repeat(self, session: Session, velocity: np.ndarray) -> float:
        """Give the commands. velocity: of the command, one row per moment. Returns how far the gripper was off, in m."""
        update_hz = self._arm.description.update_rate_hz
        positions, velocities, openings = commands_between(session, velocity, update_hz)
        low, high = np.array(list(self._settings.position_limits_rad.values())).T
        reached, off = [], 0.0
        for position, speed, opening in zip(np.clip(positions, low, high), velocities, openings):
            state = self._arm.next_state()
            command = JointCommand(state.time_s, position, speed, opening)
            self._arm.send_command(command)
            for watcher in self._watchers:
                watcher(state, command)
            reached.append(state.position_rad)
        noted = update_numbers(len(session.position), update_hz)
        now, before = (self._kinematics.points(q)[0]["grasp"]
                       for q in (np.array(reached)[noted], session.position[:, :-1]))
        off = np.linalg.norm(now - before, axis=1).max()
        return float(off)


def update_numbers(rows, update_rate_hz) -> np.ndarray:
    """In which update of the arm each row was noted: the first one that isn't too early."""
    return np.ceil(np.arange(rows) / ROWS_PER_S * update_rate_hz - 1e-3).astype(int)


def commands_between(session: Session, velocity, update_rate_hz):
    """The commands at every update of the arm: joint positions, velocities and finger openings.

    A row holds the command of one row later. In between, these are cubic curves that fit the recorded positions and
    velocities at both ends.
    """
    at = update_numbers(len(session.command) + 1, update_rate_hz)
    # At the very start, the arm was told to stay where it was
    position = np.vstack([session.position[:1, :-1], session.command[:, :-1]])
    speed = np.vstack([np.zeros_like(velocity[:1]), velocity])
    updates = np.arange(at[-1] + 1)
    first = np.clip(np.searchsorted(at, updates, side="right") - 1, 0, len(at) - 2)
    lasts_s = ((at[first + 1] - at[first]) / update_rate_hz)[:, None]
    u = ((updates - at[first]) / (at[first + 1] - at[first]))[:, None]
    change = position[first + 1] - position[first]
    begin, end = speed[first] * lasts_s, speed[first + 1] * lasts_s
    positions = (position[first] + u * begin + u**2 * (3 * change - 2 * begin - end)
                 + u**3 * (begin + end - 2 * change))
    velocities = (begin + 2 * u * (3 * change - 2 * begin - end) + 3 * u**2 * (begin + end - 2 * change)) / lasts_s
    openings = np.interp(updates, at, np.append(session.position[0, -1], session.command[:, -1]))
    return positions, velocities, openings


def rename(session: Session) -> Session:
    """The session with the objects' present names, also in its command."""
    task = session.task
    for before, now in RENAMED.items():
        task = task.replace(before.replace("_", " "), now.replace("_", " "))
    return replace(session, task=task, objects={RENAMED.get(name, name): pose for name, pose in session.objects.items()})


def redraw(folder, target, settings, numbers=None, size_px=None, tell=print) -> tuple[int, list[str]]:
    """Repeat the sessions of `folder` and save them in `target`. Returns how many, and why others were left out.

    numbers: only these sessions, counted from 0.
    """
    from open_robolab.sim.cameras import SIZE_PX, SimulatedCameras
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.sim.scene import DESK, TASK_DESK

    folder, target = Path(folder).resolve(), Path(target).resolve()
    if target == folder:
        raise PlaybackError("the new sessions need a folder of their own")
    _check_ours(target)
    count = count_sessions(folder)
    numbers = list(range(count)) if numbers is None else sorted(set(numbers))
    if not count or not numbers or not 0 <= numbers[0] <= numbers[-1] < count:
        raise PlaybackError(f"{folder} holds {count} sessions, counted from 0")
    dataset = open_dataset(folder, numbers)
    sessions = [rename(session) for session in split_sessions(dataset)]
    rows = dataset.hf_dataset.with_format("numpy")
    velocities = np.split(np.stack(rows["command_velocity"]).astype(float),
                          np.cumsum([len(session.command) for session in sessions])[:-1])
    for session in sessions:
        if session.joint_names != tuple(settings.position_limits_rad) or session.rows_per_s != ROWS_PER_S:
            raise PlaybackError("the sessions are for an arm with other joints, or have another number of rows per second")

    unfinished = target.with_name(target.name + ".unfinished")  # so that an interrupted run never looks complete
    progress = unfinished.with_name(unfinished.name + ".json")
    job = _job(folder, numbers, settings, size_px or SIZE_PX)
    kept, problems, farthest_m = _earlier(unfinished, progress, job)
    ready = len(kept) + len(problems)
    if ready:
        tell(f"Going on after {ready} of {len(numbers)} sessions")
    else:
        _remove(unfinished)
    start_s = time.perf_counter()

    def note():
        new = progress.with_name(progress.name + ".new")
        new.write_text(json.dumps({"job": job, "kept": kept, "problems": problems, "farthest_m": farthest_m}),
                       encoding="utf-8")
        new.replace(progress)  # at once, so that it is never half written

    desk = TASK_DESK if set(sessions[0].objects) == set(HEIGHTS_M) else DESK
    with PhysicsArm(settings.arm_description(), desk=desk, real_time=False) as arm:
        make_ready(arm)
        repeater = Repeater(arm, settings)
        with Recorder(unfinished, repeater, settings, SimulatedCameras(arm, size_px=size_px or SIZE_PX),
                      arm.object_poses) as recorder:
            for done, (number, session, velocity) in enumerate(
                    list(zip(numbers, sessions, velocities))[ready:], ready + 1):
                problem = repeater.refusal(session)
                if not problem:
                    repeater.put_back(session)
                    recorder.begin(session.task)
                    off_m = repeater.repeat(session, velocity)
                    problem = recorder.interruption or _missing(session, arm)
                    if problem:
                        recorder.drop()
                if problem:
                    problems.append(f"session {number}: {problem}")
                    note()
                    tell(f"Left out {problems[-1]}")
                    continue
                kept.append(number)
                farthest_m = max(farthest_m, off_m)
                note()  # before saving, because a session that is being saved is finished even after Ctrl+C
                seconds = recorder.keep()
                while recorder.waiting and not recorder.failure:
                    time.sleep(0.01)
                left_min = (time.perf_counter() - start_s) / (done - ready) * (len(numbers) - done) / 60
                tell(f"Session {number}, {seconds:.0f} s: the gripper stayed within {1000 * off_m:.1f} mm of its "
                     f"recorded path. {done} of {len(numbers)}, about {left_min:.0f} min left")
    if kept:
        _write_notes(folder, unfinished, kept, farthest_m)
        _remove(target)
        unfinished.rename(target)
    _remove(unfinished)
    _remove(progress)
    _remove(unfinished.with_name(unfinished.name + ".lock"))
    return len(kept), problems


def _job(folder, numbers, settings, size_px) -> dict:
    """What a run is made from. An interrupted one only goes on if all of it is still the same."""
    from open_robolab import sim

    code = hashlib.sha256()
    for file in sorted(path for path in Path(sim.__file__).parent.rglob("*")
                       if path.is_file() and path.suffix != ".pyc"):
        code.update(file.read_bytes())
    recordings = hashlib.sha256((folder / "meta/info.json").read_bytes() + (folder / "meta/stats.json").read_bytes())
    job = {"folder": str(folder), "recordings": recordings.hexdigest(), "simulation": code.hexdigest(),
           "sessions": numbers, "size_px": size_px, "settings": asdict(settings)}
    return json.loads(json.dumps(job))  # as it comes back from a file


def _earlier(unfinished, progress, job) -> tuple[list[int], list[str], float]:
    """What an interrupted run of the same job had finished: the kept sessions, the problems and the largest distance."""
    nothing = [], [], 0.0
    if not progress.exists() and not unfinished.exists():
        return nothing
    if not (lock := lock_folder(unfinished)):
        raise PlaybackError("the last session of the stopped run is still being saved. Try again in a minute")
    lock.release()
    try:
        before = json.loads(progress.read_text(encoding="utf-8"))
        kept, saved = before["kept"], count_sessions(unfinished) if unfinished.exists() else 0
    except (OSError, ValueError, KeyError, PlaybackError):
        return nothing
    if before["job"] != job or saved not in (len(kept), len(kept) - 1):
        return nothing
    return kept[:saved], before["problems"], before["farthest_m"]


def _missing(session, arm):
    """What is still to do at the end, in a session of the VLA's tasks."""
    scene = find_scene(session)
    return scene.missing(arm.object_poses(), arm.latest_state().finger_opening_m) if scene else ""


def _check_ours(target):
    """Raise if `target` holds anything but an earlier result of this program."""
    if target.exists():
        try:
            ours = "redrawn_from" in json.loads((target / NOTES).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ours = False
        if not ours:
            raise PlaybackError(f"{target} exists and wasn't made by this program. Choose another folder with --to")


def _remove(path):
    import shutil

    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _write_notes(folder, target, kept, farthest_m):
    before = json.loads((folder / NOTES).read_text(encoding="utf-8"))
    file = target / NOTES
    notes = json.loads(file.read_text(encoding="utf-8")) | {
        "about": "Made by Open RoboLab's redraw: recorded sessions, repeated with the testbed settings below and drawn "
                 "again. SI units and radians.",
        "redrawn_from": folder.name, "redrawn_sessions": kept, "farthest_from_recorded_path_m": round(farthest_m, 5)}
    if shown := before.get("automatic"):  # how many of each kind, if they were recorded by demonstrations.py
        if len(kept) == count_sessions(folder):
            notes["automatic"] = shown
    file.write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")


def main(arguments=None):
    """Repeat recorded sessions with the present arm and objects, and draw their pictures again."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.redraw", description=main.__doc__)
    parser.add_argument("folder", nargs="?", default="recordings/vla-tasks",
                        help="the folder with the sessions (default: %(default)s)")
    parser.add_argument("--to", metavar="FOLDER", help="where the new ones go (default: the same name with -redrawn)")
    parser.add_argument("--sessions", type=int, nargs="+", metavar="NUMBER",
                        help="only these, counted from 0, to try it")
    parser.add_argument("--training", action="store_true",
                        help="then make the training data from them, as prepare_training does")
    parser.add_argument("--settings", help="your settings file, if you have one")
    options = parser.parse_args(arguments)
    target = options.to or str(Path(options.folder)) + "-redrawn"
    os.environ["HF_HUB_OFFLINE"] = "1"  # everything stays on this computer
    os.environ.setdefault("HF_DATASETS_DISABLE_PROGRESS_BARS", "1")
    try:
        count_sessions(options.folder)  # raises if there is nothing to read
        if not (lock := lock_folder(options.folder)):
            return f"Recordings in {options.folder} are still being saved, or the demo is still open. Try again later"
        try:
            kept, problems = redraw(options.folder, target, load_settings(options.settings), options.sessions,
                                    tell=lambda text: print(text, flush=True))
        finally:
            lock.release()
    except (PlaybackError, RecordingError, RobotError, SettingsError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        return "\nStopped. Start it again to go on from here"
    print(f"\nRedrew {kept} of {kept + len(problems)} sessions" + (f" to {target}." if kept else "."))
    if problems:
        print("Left out:", *problems, sep="\n  ")
    if not kept:
        return 1
    if options.training:
        from open_robolab import prepare_training

        return prepare_training.main([target])
    print(f'To watch: python -m open_robolab.playback "{target}"\n'
          f'To make training data: python -m open_robolab.prepare_training "{target}"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
