"""Plays recorded sessions back on an arm (part of module S12).

    session = load_session("recordings/blocks", 0)
    put_objects_back(arm, session)
    motion.reset(arm.reset_scene)
    play(motion, session)

To watch sessions on the simulated arm, run `python -m open_robolab.playback recordings/blocks`. Explained in
docs/recording.md. Playback goes through motion control like any demo, so all limits hold. Units are SI and
radians.
"""

import argparse
import json
import sys
import time
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from open_robolab.motion_control import THREAD_SWITCH_S, MotionControl, MotionState
from open_robolab.motion_target import JointTarget
from open_robolab.robot import RobotError, make_ready
from open_robolab.session_writer import MISSING
from open_robolab.settings import SettingsError, load_settings
from open_robolab.tasks import HEIGHTS_M

SENDER = "playback"
LONGEST_MOVE_S = 60.0  # to the start or the end of a session


class PlaybackError(Exception):
    """A session can't be loaded or played to its end."""


@dataclass(frozen=True, eq=False)
class Session:
    """One recorded session. The arrays have one row per moment: the joints in rad, then the opening in m."""

    task: str
    rows_per_s: float
    joint_names: tuple[str, ...]
    position: np.ndarray  # where the arm was
    command: np.ndarray  # where it was told to be one row later
    # Position (m) and quaternion (w, x, y, z) by object name, one row per moment. Empty if not recorded
    objects: dict[str, tuple[np.ndarray, np.ndarray]] = field(default_factory=dict)

    @property
    def seconds(self) -> float:
        return len(self.command) / self.rows_per_s


def count_sessions(folder) -> int:
    try:
        return json.loads((Path(folder) / "meta/info.json").read_text(encoding="utf-8"))["total_episodes"]
    except FileNotFoundError:
        raise PlaybackError(f"{folder} holds no recorded sessions") from None


def load_session(folder, number: int = -1) -> Session:
    """Read session `number`, counted from 0. Negative numbers count from the end. Takes some seconds."""
    count = count_sessions(folder)
    if not -count <= number < count:
        raise PlaybackError(f"there is no session {number}. {folder} holds {count}, counted from 0")
    return split_sessions(open_dataset(folder, [number % count]))[0]


def open_dataset(folder, numbers=None):
    """The folder as a LeRobotDataset, with only the sessions in `numbers` if given."""
    try:
        from lerobot.datasets.lerobot_dataset import LeRobotDataset
    except ImportError as error:
        raise PlaybackError(f"{MISSING} ({error})") from None
    return LeRobotDataset(f"local/{Path(folder).name}", root=folder, episodes=numbers, download_videos=False)


def split_sessions(dataset) -> list[Session]:
    """All sessions that were opened, in order, without their pictures."""
    rows = dataset.hf_dataset.with_format("numpy")
    owner = np.array(rows["episode_index"])
    position, command = (np.stack(rows[name]).astype(float) for name in ("observation.state", "action"))
    names = dataset.meta.features["action"]["names"]
    objects = {}
    if "object_poses" in dataset.meta.features:
        poses = np.stack(rows["object_poses"]).astype(float)
        columns = dataset.meta.features["object_poses"]["names"]
        for at in range(0, len(columns), 7):
            objects[columns[at].removesuffix(".x_m")] = poses[:, at:at + 3], poses[:, at + 3:at + 7]
    return [Session(
        task=dataset.meta.episodes[int(number)]["tasks"][0],
        rows_per_s=dataset.fps,
        joint_names=tuple(name.removesuffix("_rad") for name in names[:-1]),
        position=position[owner == number],
        command=command[owner == number],
        objects={name: (place[owner == number], turn[owner == number]) for name, (place, turn) in objects.items()},
    ) for number in np.unique(owner)]


def put_objects_back(arm, session: Session) -> None:
    """Let the next reset of the simulated `arm` put the objects where the session started.

    An older session doesn't say where they were. Then they start at their usual places.
    """
    arm.place_objects({name: (position[0], quaternion[0]) for name, (position, quaternion) in session.objects.items()})


def play(motion: MotionControl, session: Session) -> None:
    """Go to where the session starts, then do what it did, in real time. Waits until the arm has arrived.

    Objects aren't put back, so reset the scene first. Raises PlaybackError if the arm stops on the way.
    """
    _move(motion, session.position[0])
    start_s = time.perf_counter()
    for row, command in enumerate(session.command):
        time.sleep(max(0.0, start_s + row / session.rows_per_s - time.perf_counter()))
        _send(motion, command)
    _move(motion, session.command[-1])


def _send(motion, row, once=False):
    target = JointTarget(time.perf_counter(), SENDER, tuple(row[:-1].tolist()), float(row[-1]), once=once)
    if not motion.send(target):
        time.sleep(0.05)  # until the status shows it
        status = motion.status()
        raise PlaybackError(status.reason if status.needs_resume else f"{status.sender} is steering the arm")


def _move(motion, row):
    _send(motion, row, once=True)
    asked_s = motion.status().time_s
    give_up_s = time.perf_counter() + LONGEST_MOVE_S
    while time.perf_counter() < give_up_s:
        time.sleep(0.005)
        status = motion.status()
        if status.time_s == asked_s:
            continue  # may still be about the time before
        if status.state is MotionState.ARRIVED:
            return
        if status.state is MotionState.STOPPED:
            raise PlaybackError(status.reason)
    raise PlaybackError("the arm didn't arrive")


def main(arguments=None):
    """Play recorded sessions on the simulated arm, with physics, and watch them in the web browser."""
    # Only needed here, so that other programs don't load them
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.sim.scene import DESK, TASK_DESK
    from open_robolab.viewer import Viewer

    parser = argparse.ArgumentParser(prog="python -m open_robolab.playback", description=main.__doc__)
    parser.add_argument("folder", help="the folder with the sessions")
    parser.add_argument("--session", type=int, help="only this one, counted from 0. -1 is the last")
    parser.add_argument("--settings", help="your settings file, if you have one")
    parser.add_argument("--no-browser", action="store_true", help="only print the address of the 3D view")
    options = parser.parse_args(arguments)
    try:
        settings = load_settings(options.settings)
        numbers = range(count_sessions(options.folder)) if options.session is None else [options.session]
        sessions = [load_session(options.folder, number) for number in numbers]
        for session in sessions:
            if session.joint_names != tuple(settings.position_limits_rad):
                raise PlaybackError(f"the sessions are for an arm with the joints {', '.join(session.joint_names)}")
        sys.setswitchinterval(THREAD_SWITCH_S)
        # A folder holds only sessions with the same objects
        desk = TASK_DESK if set(sessions[0].objects) == set(HEIGHTS_M) else DESK
        with (PhysicsArm(settings.arm_description(), desk=desk) as arm,
              Viewer(arm, settings, arm.object_poses, desk=desk) as viewer):
            make_ready(arm)
            with MotionControl(arm, settings) as motion:
                print(f"The 3D view is at {viewer.url}. Press Ctrl+C to stop.", flush=True)
                if not options.no_browser:
                    webbrowser.open(viewer.url)
                    time.sleep(3)  # for the page to load
                for number, session in zip(numbers, sessions):
                    print(f"Session {number}, {session.seconds:.1f} s: {session.task}", flush=True)
                    put_objects_back(arm, session)
                    motion.reset(arm.reset_scene)
                    play(motion, session)
                    time.sleep(1)
    except (PlaybackError, SettingsError, RobotError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        print("Stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
