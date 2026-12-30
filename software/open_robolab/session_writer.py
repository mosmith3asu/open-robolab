"""Saves recorded sessions as a LeRobot dataset. recorder.py runs this as a second program.

It reads pickled messages from its input: first a description, then one message per session. For each it
writes one line of JSON to its output: ready, saved or failed. In between, "pause" and "go on" say when the
arm's loop needs the computer for itself. It ends when the input ends, also if the recording program
crashed, after saving everything that arrived. The columns are explained in docs/recording.md.
"""

import ctypes
import json
import os
import pickle
import queue
import sys
import threading
import warnings
from pathlib import Path

NOTES = "meta/open_robolab.json"  # our own file in the dataset. LeRobot ignores it
MISSING = 'recording needs LeRobot, with Python 3.12 to 3.14: pip install -e "software[record]"'


def lock_folder(folder):
    """Reserve a folder of sessions for this program until it ends. None if another program has it.

    Two programs that save in the same folder would damage it, and one that reads may miss sessions.
    """
    from filelock import FileLock, Timeout  # comes with LeRobot

    folder = Path(folder).resolve()
    folder.parent.mkdir(parents=True, exist_ok=True)
    lock = FileLock(folder.with_name(folder.name + ".lock"))
    try:
        lock.acquire(timeout=0)
    except Timeout:
        return None
    return lock


def give_back_memory():
    """Return freed memory to Linux. Call it after each session.

    The C library keeps memory that the pictures and the video encoder no longer use, but can't use most of it again.
    That was over 100 MB per session, so making a copy of 300 sessions ran out of memory.
    """
    if sys.platform == "linux":
        try:
            ctypes.CDLL(None).malloc_trim(0)
        except (AttributeError, OSError):
            pass  # another C library, which doesn't have this


class Writer:
    def __init__(self, folder, rows_per_s, joint_names, settings, cameras, objects, painter, example, may_work):
        self._folder = Path(folder)
        self._rows_per_s = rows_per_s
        self._painter = painter
        self._may_work = may_work
        self._cameras = tuple(cameras)
        self._notes = {
            "about": "Made by Open RoboLab's recorder. The testbed settings during these sessions. SI units and radians.",
            "settings": settings,
        }
        positions = [f"{name}_rad" for name in joint_names] + ["finger_opening_m"]
        speeds = [f"{name}_rad_s" for name in joint_names]

        def numbers(names):
            return {"dtype": "float32", "shape": (len(names),), "names": names}

        self._features = {
            "observation.state": numbers(positions),
            "action": numbers(positions),
            "joint_velocity": numbers(speeds),
            "command_velocity": numbers(speeds),
            "finger_opening_measured": {"dtype": "bool", "shape": (1,), "names": None},
            **{f"observation.images.{name}": {"dtype": "video", "shape": tuple(shape),
                                              "names": ["height", "width", "channels"]}
               for name, shape in cameras.items()},
        }
        self._has_objects = bool(objects)
        if objects:
            parts = ("x_m", "y_m", "z_m", "qw", "qx", "qy", "qz")
            self._features["object_poses"] = numbers([f"{name}.{part}" for name in objects for part in parts])
        if self._folder.exists() and any(self._folder.iterdir()):
            self._check_folder()
        if cameras:
            self._pictures(example)  # find out now if drawing doesn't work here

    def _check_folder(self):
        """Raise if new sessions don't fit the ones that are already there."""
        try:
            info = json.loads((self._folder / "meta/info.json").read_text(encoding="utf-8"))
            notes = json.loads((self._folder / NOTES).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ValueError(f"{self._folder} isn't empty and holds no sessions of this recorder. "
                             "Choose another folder") from None
        there = {name: (feature["dtype"], tuple(feature["shape"])) for name, feature in info["features"].items()}
        ours = {name: (feature["dtype"], feature["shape"]) for name, feature in self._features.items()}
        automatic = {"timestamp", "frame_index", "episode_index", "index", "task_index"}
        if info["fps"] != self._rows_per_s or {k: v for k, v in there.items() if k not in automatic} != ours:
            raise ValueError(f"the sessions in {self._folder} have other cameras or columns. Choose another folder")
        if notes["settings"] != self._notes["settings"]:
            raise ValueError(f"the sessions in {self._folder} were recorded with other testbed settings. "
                             "Choose another folder")

    def _open(self):
        from lerobot.datasets.lerobot_dataset import LeRobotDataset

        name = f"local/{self._folder.name}"
        # Never leave out pictures: nothing here is in a hurry
        options = {"root": self._folder, "streaming_encoding": True, "encoder_drop_on_full": False,
                   "encoder_threads": 1}
        if (self._folder / "meta/info.json").exists():
            return LeRobotDataset.resume(name, **options)
        if self._folder.exists():
            self._folder.rmdir()  # empty. LeRobot wants to make it
        dataset = LeRobotDataset.create(name, self._rows_per_s, self._features, robot_type="open_robolab", **options)
        (self._folder / NOTES).write_text(json.dumps(self._notes, indent=2) + "\n", encoding="utf-8")
        return dataset

    def save(self, task, position, velocity, opening_measured, command, command_velocity, moments, objects):
        # Opened and closed for each session, so that the folder is complete after each one
        dataset = self._open()
        for row in range(len(position)):
            self._may_work.wait()
            pictures = self._pictures(moments[row]) if self._cameras else {}
            dataset.add_frame({
                "task": task,
                "observation.state": position[row].astype("float32"),
                "action": command[row].astype("float32"),
                "joint_velocity": velocity[row].astype("float32"),
                "command_velocity": command_velocity[row].astype("float32"),
                "finger_opening_measured": opening_measured[row:row + 1],
                **({"object_poses": objects[row].astype("float32")} if self._has_objects else {}),
                **{f"observation.images.{name}": pictures[name] for name in self._cameras},
            })
        dataset.save_episode()
        dataset.finalize()
        give_back_memory()

    def _pictures(self, moment):
        return self._painter(moment) if self._painter else moment


def receive(inbox, may_work):
    """Sort the messages as they come in, also while a session is being saved."""
    try:
        while True:
            message = pickle.load(sys.stdin.buffer)
            if message == "pause":
                may_work.clear()
            elif message == "go on":
                may_work.set()
            else:
                inbox.put(message)
    except EOFError:
        may_work.set()
        inbox.put(None)


def main():
    # Libraries print to the output too, so keep it for our messages and send theirs to the error output
    answers = os.dup(1)
    os.dup2(2, 1)

    def answer(kind, text=""):
        try:
            os.write(answers, (json.dumps([kind, text]) + "\n").encode())
        except OSError:
            pass  # the recording program was stopped. Go on, to save what it already sent

    if sys.platform == "linux":  # use only time that no other program wants. On Windows, the recorder sets this
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))
    if sys.platform == "linux" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        os.environ.setdefault("MUJOCO_GL", "egl")  # draw without a screen
    os.environ["HF_HUB_OFFLINE"] = "1"  # sessions stay on this computer
    # Only errors, no progress reports in the middle of a demo's own messages
    os.environ.setdefault("SVT_LOG", "1")
    os.environ.setdefault("HF_DATASETS_DISABLE_PROGRESS_BARS", "1")
    warnings.filterwarnings("ignore", message="Cannot enable progress bars")
    try:
        try:
            import lerobot.datasets.lerobot_dataset  # noqa: F401  slow, so do it before the first session
        except ImportError as error:
            raise RuntimeError(f"{MISSING} ({error})") from None
        inbox, may_work = queue.SimpleQueue(), threading.Event()
        may_work.set()
        threading.Thread(target=receive, args=(inbox, may_work), daemon=True).start()
        description = inbox.get()
        if not (lock := lock_folder(description["folder"])):
            raise RuntimeError(f"an earlier demo still saves recordings in {description['folder']}, or is still open. "
                               "Wait until it is done, then start again")
        writer = Writer(**description, may_work=may_work)
        answer("ready")
        while (session := inbox.get()) is not None:
            writer.save(**session)
            answer("saved")
        lock.release()
        return 0
    except Exception as error:
        import traceback

        if not isinstance(error, (RuntimeError, ValueError)):
            traceback.print_exc()
        answer("failed", str(error) or type(error).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
