"""Session recorder (module S12): saves what the arm did as training data, in LeRobot's format.

    with MotionControl(arm, settings) as motion, \\
            Recorder("recordings/blocks", motion, settings, SimulatedCameras(arm)) as recorder:
        recorder.begin("pick up the green block")
        ...                                      # steer the arm
        recorder.keep()                          # or recorder.drop()

Explained in docs/recording.md. Needs `pip install -e "software[record]"`. To play a session back, see
playback.py. Units are SI and radians.

During a session this only takes notes, 30 times a second. Drawing the pictures and saving them is done
afterward by a second program, session_writer.py, which waits while a session is being recorded. So the
arm's loop stays fast.
"""

import json
import os
import pickle
import queue
import subprocess
import sys
import threading
from dataclasses import asdict
from pathlib import Path

import numpy as np

from open_robolab.settings import Settings

ROWS_PER_S = 30
LONGEST_GAP_S = 0.1  # between two readings. After a longer one, the recording ends


class RecordingError(Exception):
    """A session can't be recorded or saved."""


class Recorder:
    """Records what one MotionControl does. Any thread may call the methods.

    folder: where the sessions go. If it already holds sessions of the same testbed and cameras, new ones
        are added.
    cameras: a source of pictures with `names`, `width_px`, `height_px`, `capture()` and `painter()`, such
        as SimulatedCameras. `capture` runs in the arm's loop, so it must be quick. `painter` returns
        something that turns what was captured into one picture per name, or None if `capture` already
        returns a dictionary of pictures.
    get_objects: a function that returns where the scene's objects are, such as PhysicsArm.object_poses. It
        runs in the arm's loop. Playback needs it to put the objects back where they started.
    """

    _writer_command = (sys.executable, "-m", "open_robolab.session_writer")  # the tests use another one

    def __init__(self, folder, motion, settings: Settings, cameras=None, get_objects=None):
        self._motion, self._cameras, self._get_objects = motion, cameras, get_objects or dict
        self._lock = threading.Lock()
        self._rows, self._task, self._interruption = None, "", ""
        self._kept = self._saved = 0
        self._failure, self._closed = "", False
        self._news = threading.Condition()

        flags = {}
        if sys.platform == "win32":  # Ctrl+C is for this program. The writer then finishes and ends by itself
            flags["creationflags"] = subprocess.IDLE_PRIORITY_CLASS | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            flags["start_new_session"] = True
        package_folder = str(Path(__file__).resolve().parents[1])
        path = os.pathsep.join(filter(None, [package_folder, os.environ.get("PYTHONPATH")]))
        self._writer = subprocess.Popen(self._writer_command,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        env={**os.environ, "PYTHONPATH": path}, **flags)
        self._outbox = queue.SimpleQueue()
        self._ready = False
        self._threads = [threading.Thread(target=work, name=f"recorder {work.__name__}", daemon=True)
                         for work in (self._post, self._listen)]
        for thread in self._threads:
            thread.start()
        self._outbox.put({
            "folder": str(Path(folder).resolve()),
            "rows_per_s": ROWS_PER_S,
            "joint_names": list(settings.position_limits_rad),
            "settings": json.loads(json.dumps(asdict(settings))),
            "cameras": {name: (cameras.height_px, cameras.width_px, 3) for name in cameras.names} if cameras else {},
            "objects": list(self._get_objects()),
            "painter": cameras.painter() if cameras else None,
            "example": cameras.capture() if cameras else None,
        })
        with self._news:
            self._news.wait_for(lambda: self._ready or self._failure)
        if self._failure:
            self._finish()
            raise RecordingError(self._failure)
        motion.watch(self._note)

    # For demos and the launcher

    def begin(self, task: str) -> None:
        """Start a session. `task` says in words what is being done, such as "pick up the green block".

        To be able to replay it with objects, reset the scene first.
        """
        if not task.strip():
            raise ValueError("say in a few words what the task is")
        self._check_writer()
        with self._lock:
            if self._rows is not None:
                raise RecordingError("a session is already being recorded. Keep or drop it first")
            self._rows, self._task, self._interruption = [], task.strip(), ""
            self._outbox.put("pause")

    def keep(self) -> float:
        """End the session and save it, without waiting for that. Returns its length in seconds."""
        self._check_writer()
        rows, task = self._end()
        if len(rows) < 2:
            raise RecordingError("nothing was recorded. Is the arm ready?")
        # The action of a row is the command one row later: where the arm goes from here
        now, later = rows[:-1], rows[1:]
        with self._news:
            self._kept += 1
        self._outbox.put({
            "task": task,
            "position": np.array([[*state.position_rad, state.finger_opening_m] for state, *_ in now]),
            "velocity": np.array([state.velocity_rad_s for state, *_ in now]),
            "opening_measured": np.array([state.finger_opening_measured for state, *_ in now]),
            "command": np.array([[*command.position_rad, command.finger_opening_m] for _, command, *_ in later]),
            "command_velocity": np.array([command.velocity_rad_s for _, command, *_ in later]),
            "moments": [moment for _, _, moment, _ in now],
            "objects": np.array([[value for pose in objects.values() for part in pose for value in part]
                                 for *_, objects in now]),
        })
        return len(now) / ROWS_PER_S

    def drop(self) -> None:
        """End the session and forget it."""
        self._end()

    @property
    def recording(self) -> bool:
        """Whether a session was begun and neither kept nor dropped yet."""
        return self._rows is not None

    @property
    def interruption(self) -> str:
        """Why the session stopped growing by itself, or "". What came before can still be kept."""
        return self._interruption

    @property
    def waiting(self) -> int:
        """How many kept sessions aren't saved yet."""
        return self._kept - self._saved

    @property
    def failure(self) -> str:
        """Why saving failed, or ""."""
        return self._failure

    def close(self) -> None:
        """Drop an unfinished session and wait until the kept ones are saved."""
        if self._closed:
            return
        self._motion.unwatch(self._note)
        self._finish()
        if self._failure:
            raise RecordingError(self._failure)

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        try:
            self.close()
        except RecordingError as error:
            if kind is None:
                raise
            print(f"Not all sessions were saved: {error}", file=sys.stderr)

    # In the arm's loop

    def _note(self, state, command):
        with self._lock:
            rows = self._rows
            if rows is None or self._interruption:
                return
            if command is None:
                if rows:
                    self._interruption = "the arm stopped following commands, or the scene was reset"
                return
            if not rows:
                self._start_s = self._last_s = state.time_s
            gap_s, self._last_s = state.time_s - self._last_s, state.time_s
            if gap_s > LONGEST_GAP_S:
                self._interruption = f"the computer paused for {gap_s:.1f} s"
                return
            row = None
            # After a short pause, repeat the row, because the rows have to be evenly spaced
            while state.time_s >= self._start_s + len(rows) / ROWS_PER_S - 1e-6:
                row = row or (state, command, self._cameras.capture() if self._cameras else None,
                              self._get_objects())
                rows.append(row)

    # Working with the writer

    def _end(self):
        with self._lock:
            if self._rows is None:
                raise RecordingError("no session is being recorded")
            rows, self._rows = self._rows, None
            self._outbox.put("go on")
            return rows, self._task

    def _check_writer(self):
        if self._closed:
            raise RecordingError("the recorder is closed")
        if self._failure:
            raise RecordingError(self._failure)

    def _finish(self):
        self._closed = True
        self._outbox.put(None)
        for thread in self._threads:
            thread.join()
        self._writer.wait()

    def _post(self):
        try:
            with self._writer.stdin as pipe:
                while (message := self._outbox.get()) is not None:
                    pickle.dump(message, pipe, protocol=pickle.HIGHEST_PROTOCOL)
                    pipe.flush()
        except OSError:
            pass  # the writer ended early. `_listen` finds out why

    def _listen(self):
        with self._writer.stdout as pipe:
            for line in pipe:
                kind, text = json.loads(line)
                with self._news:
                    if kind == "ready":
                        self._ready = True
                    elif kind == "saved":
                        self._saved += 1
                    else:
                        self._failure = text
                    self._news.notify_all()
        with self._news:
            if not self._failure and (not self._ready or self._saved < self._kept):
                self._failure = "the program that saves the sessions ended unexpectedly"
            self._news.notify_all()
