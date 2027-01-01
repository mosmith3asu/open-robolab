"""VLA runner (module S13): lets a vision-language-action model move the arm.

    with MotionControl(arm, settings) as motion, \\
            VlaRunner(arm, motion, settings, SimulatedCameras(arm), model="outputs/my_model") as vla:
        vla.start("put the green block on the yellow square")
        while not vla.failure:
            time.sleep(0.1)

To try the published model, which wasn't tuned on this arm, run `python -m open_robolab.vla_runner`. Explained
in docs/vla-runner.md. Needs `pip install -e "software[vla]"`. Units are SI and radians.

The model looks at the cameras and the arm, thinks, and answers with the next 50 rows of joint angles and finger
openings, 1/30 s apart. A second program, vla_model.py, draws the pictures and runs the model. This one asks it,
and passes the rows to motion control at the right times. So all limits and the collision check hold.
"""

import argparse
import json
import math
import os
import pickle
import queue
import subprocess
import sys
import threading
import time
import webbrowser
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from open_robolab.motion_control import THREAD_SWITCH_S, MotionControl
from open_robolab.motion_target import JointTarget
from open_robolab.recorder import ROWS_PER_S
from open_robolab.robot import RobotError, make_ready
from open_robolab.settings import Settings, SettingsError, load_settings
from open_robolab.train_vla import check_arm
from open_robolab.vla_model import BASE_MODEL, NUMBER_FORMATS

SENDER = "vla_runner"
ROWS_USED = 15  # of the 50 in an answer, then look again. Using all of them made SmolVLA fail more often
BLEND_S = 0.1  # to change over from one answer to the next
STILL_RAD_S = 0.02  # slower than this counts as standing still
LONGEST_SETTLING_S = 1.0  # look then anyway
LONGEST_THINKING_S = 60.0


class VlaError(Exception):
    """The model can't be loaded, or stopped working."""


def check_model(model, settings) -> None:
    """Raise VlaError if `model` was tuned on another arm than this one."""
    try:
        check_arm(model, settings)
    except ValueError as error:
        raise VlaError(str(error)) from None


@dataclass(eq=False)
class _Plan:
    """An answer of the model, fixed to the arm's clock."""

    rows: np.ndarray
    start_s: float  # one row before the first
    looked_s: float
    taken_s: float  # when the arm began to follow it
    until_s: float  # stand still there

    def rest(self, time_s):
        """The rows after this time, also those that the arm wasn't meant to follow. The first is 1/30 s later."""
        places = np.arange((time_s - self.start_s) * ROWS_PER_S, len(self.rows) - 1 + 1e-6)
        return np.column_stack([np.interp(places, np.arange(len(self.rows)), column) for column in self.rows.T])

    def at(self, time_s):
        """The row for this time, or in between two rows."""
        place = (min(time_s, self.until_s) - self.start_s) * ROWS_PER_S - 1
        place = min(max(place, 0.0), len(self.rows) - 1.0)
        before = int(place)
        after = min(before + 1, len(self.rows) - 1)
        return self.rows[before] + (place - before) * (self.rows[after] - self.rows[before])


class VlaRunner:
    """Moves the arm as the model says. Any thread may call the methods.

    cameras: a source of pictures like SimulatedCameras, as in recorder.py. They must be the ones that the
        model was tuned with.
    model, device, number_format, steps: as in vla_model.Model.
    rows_used: how many rows of an answer to follow before the next look.
    join: whether each answer goes on from the one before. Otherwise the model starts afresh every time, and two
        answers in a row may disagree. Only works with SmolVLA, others always start afresh.
    thinking_s: take every answer this long after the look, on the arm's clock, however long it really took. For a
        simulation that doesn't run in real time. `tick` then waits for the model.
    seed: a number that makes the model's random numbers the same in every run.
    wait: False returns at once, while the model still loads. Until `ready`, only `start`, `stop`, `failure` and
        `close` make sense.

    Making one loads the model, which takes some seconds, or minutes when it has to be downloaded first. Use it
    with `with`, which calls `tick` in a second thread. Or call `tick` yourself about 30 times per second of the
    arm's clock, for example in a simulation that doesn't run in real time.
    """

    _model_command = (sys.executable, "-m", "open_robolab.vla_model")  # the tests use another one

    def __init__(self, arm, motion: MotionControl, settings: Settings, cameras, model: str = BASE_MODEL,
                 device: str | None = None, number_format: str | None = None, steps: int | None = None,
                 rows_used: int = ROWS_USED, join: bool = True, thinking_s: float | None = None,
                 seed: int | None = None, wait: bool = True):
        check_model(model, settings)
        self._motion, self._cameras = motion, cameras
        about = arm.description
        self._low = np.append(about.min_position_rad, 0.0)
        self._high = np.append(about.max_position_rad, settings.max_finger_opening_m)
        self._rows_used, self._used_s = rows_used, rows_used / ROWS_PER_S
        self._join, self._set_thinking_s = join, thinking_s
        self.jumps = []  # for each answer that followed another: what both say for the moment of the change
        self._lock = threading.Lock()
        self._task = ""
        self._answers = self._dropped = 0
        self._failure, self._closed = "", False
        self._state, self._looks, self._reset_seen = arm.latest_state(), queue.SimpleQueue(), False
        self._number = 0
        self._forget()

        flags = {}
        if sys.platform == "win32":  # Ctrl+C is for this program
            flags["creationflags"] = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            flags["start_new_session"] = True
        package_folder = str(Path(__file__).resolve().parents[1])
        path = os.pathsep.join(filter(None, [package_folder, os.environ.get("PYTHONPATH")]))
        self._program = subprocess.Popen(self._model_command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         env={**os.environ, "PYTHONPATH": path}, **flags)
        self._outbox, self._inbox, self._ready = queue.SimpleQueue(), queue.SimpleQueue(), threading.Event()
        self._threads = [threading.Thread(target=work, name=f"VLA runner {work.__name__}", daemon=True)
                         for work in (self._post, self._listen)]
        for thread in self._threads:
            thread.start()
        self._ticking = None
        self._outbox.put({
            "model": str(model), "device": device, "number_format": number_format, "steps": steps,
            "seed": seed,
            "cameras": tuple(cameras.names), "painter": cameras.painter(), "moment": cameras.capture(),
            "state": self._numbers(self._state),
        })
        try:
            if wait:
                self._ready.wait()
        except BaseException:  # Ctrl+C while the model loads
            self._end_program()
            raise
        if wait and self._failure:
            self._end_program()
            raise VlaError(self._failure)
        motion.watch(self._note)

    # For demos and the launcher

    def start(self, task: str) -> None:
        """Do this. Write it exactly as in the recordings that the model was tuned on.

        It also replaces the present task. The arm then stands still until the model has thought about it.
        """
        if not task.strip():
            raise ValueError("say what to do")
        with self._lock:
            self._task = task.strip()
            self._forget()

    def stop(self) -> None:
        """Stop sending targets. The arm slows down and holds, and others can steer it."""
        with self._lock:
            self._task = ""
            self._forget()

    @property
    def task(self) -> str:
        """What it is doing, or ""."""
        return self._task

    @property
    def ready(self) -> bool:
        """Whether the model is loaded and works."""
        return self._ready.is_set() and not self._failure

    @property
    def failure(self) -> str:
        """Why the model stopped working, or "". The arm then holds."""
        return self._failure

    @property
    def answers(self) -> int:
        """How many answers of the model the arm has followed."""
        return self._answers

    @property
    def dropped(self) -> int:
        """How many answers came too late, or were for a task or scene from before."""
        return self._dropped

    @property
    def thinking_s(self) -> float:
        """How long the last answer took, from looking to getting it."""
        return self._thinking_s

    @property
    def takes_turns(self) -> bool:
        """Whether the model is too slow to think while the arm moves. Then the arm waits for each answer."""
        return self._thinking_s + self._used_s + BLEND_S > self._rows / ROWS_PER_S

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._ticking:
            self._ticking.join()
        self._motion.unwatch(self._note)
        self._end_program()

    def __enter__(self):
        self._ticking = threading.Thread(target=self._run, name="VLA runner", daemon=True)
        self._ticking.start()
        return self

    def __exit__(self, *_):
        self.close()

    # About 30 times a second

    def tick(self) -> None:
        """Send the target for this moment, and ask the model when it's time. Only waits if `thinking_s` is set."""
        if not self.ready:
            return
        with self._lock:
            state = self._state
            now_s = state.time_s
            status = self._motion.status()
            if self._reset_seen or status.needs_resume:  # the arm isn't where the model thinks
                self._reset_seen = False
                self._forget()
            self._take_answer(now_s)
            if not self._task or self._failure or status.needs_resume:
                return
            if self._asked and now_s - self._asked_s > LONGEST_THINKING_S:
                self._fail(f"the model hasn't answered for {LONGEST_THINKING_S:.0f} s")
                return
            if self._plan and not self._motion.send(self._target(now_s)):
                self._forget()  # someone else is steering, or the arm was stopped a moment ago
                return
            if not self._asked:
                self._ask_if_time(now_s, state)

    def _target(self, now_s):
        row = self._plan.at(now_s)
        share = (now_s - self._plan.taken_s) / BLEND_S
        if self._last_plan and share < 1:
            row = share * row + (1 - share) * self._last_plan.at(now_s)
        row = np.clip(row, self._low, self._high)
        return JointTarget(now_s, SENDER, tuple(row[:-1].tolist()), float(row[-1]))

    def _ask_if_time(self, now_s, state):
        if self._plan and not self.takes_turns and now_s < self._plan.until_s:
            if now_s >= self._plan.looked_s + self._used_s:
                self._ask(now_s, still=False)
            return
        # Otherwise look only once the arm stands still, because it will still be there when the answer comes
        if self._plan and now_s < self._plan.until_s:
            return
        if self._rests_since_s is None:
            self._rests_since_s = now_s
        rested_s = now_s - self._rests_since_s
        if (rested_s > 0.1 and np.abs(state.velocity_rad_s).max() < STILL_RAD_S) or rested_s > LONGEST_SETTLING_S:
            self._ask(now_s, still=True)

    def _ask(self, now_s, still):
        self._number += 1
        self._asked, self._asked_s, self._asked_still = self._number, now_s, still
        self._rests_since_s = None
        previous, kept = None, 0
        if self._join and self._plan:
            previous = self._plan.rest(min(now_s, self._plan.until_s))
            kept = 0 if still else math.ceil(self._thinking_s * ROWS_PER_S)
        # The arm's loop looks, so that the pictures and the angles are of the same moment
        self._looks.put({"number": self._number, "task": self._task, "previous": previous, "kept": kept})

    def _take_answer(self, now_s):
        if self._set_thinking_s is not None and self._asked:
            if now_s < self._asked_s + self._set_thinking_s - 1e-6:
                return
            end_s = time.perf_counter() + LONGEST_THINKING_S
            while self._inbox.empty() and not self._failure and time.perf_counter() < end_s:
                time.sleep(0.0005)
        while not self._inbox.empty():
            number, rows = self._inbox.get()
            if number != self._asked:
                self._dropped += 1
                continue
            self._asked = None
            self._thinking_s = now_s - self._asked_s
            # The first row is for 1/30 s after the look (D-070). If the arm has waited, that moment is now
            start_s = now_s if self._asked_still else self._asked_s
            until_s = start_s + len(rows) / ROWS_PER_S
            if until_s - now_s <= BLEND_S:
                self._dropped += 1
                continue
            if self.takes_turns:
                until_s = min(until_s, now_s + self._used_s)
            self._last_plan = self._plan
            self._plan = _Plan(rows, start_s, self._asked_s, now_s, until_s)
            self._answers += 1
            if self._last_plan:
                self.jumps.append((self._last_plan.at(now_s), self._plan.at(now_s)))

    def _forget(self):
        """Drop the answers so far, and the one that the model still thinks about."""
        self._plan = self._last_plan = self._asked = self._rests_since_s = None

    def _run(self):
        due_s = time.perf_counter()
        try:
            while not self._closed:
                self.tick()
                due_s = max(due_s + 1 / ROWS_PER_S, time.perf_counter())
                time.sleep(max(0.0, due_s - time.perf_counter()))
        except Exception as error:  # the arm holds by itself when targets stop
            self._fail(f"the VLA runner failed: {error}")

    # In the arm's loop

    def _note(self, state, command):
        # Without our lock: `tick` holds it while it waits for the lock of the arm's loop
        self._state = state
        if command is None:  # the scene was reset, or the arm isn't ready
            self._reset_seen = True
        elif not self._looks.empty():
            self._outbox.put({**self._looks.get(), "state": self._numbers(state), "moment": self._cameras.capture()})

    @staticmethod
    def _numbers(state):
        return np.append(state.position_rad, state.finger_opening_m)

    # Working with the model's program

    def _fail(self, reason):
        self._failure = self._failure or reason

    def _end_program(self):
        self._closed = True
        self._outbox.put(None)
        try:
            self._program.wait(timeout=2)
        except subprocess.TimeoutExpired:  # still thinking, or loading
            self._program.terminate()
            self._program.wait()
        for thread in self._threads:
            thread.join()

    def _post(self):
        try:
            with self._program.stdin as pipe:
                while (message := self._outbox.get()) is not None:
                    pickle.dump(message, pipe, protocol=pickle.HIGHEST_PROTOCOL)
                    pipe.flush()
        except OSError:
            pass  # the program ended early. `_listen` finds out why

    def _listen(self):
        with self._program.stdout as pipe:
            for line in pipe:
                kind, content = json.loads(line)
                if kind == "ready":
                    self._rows, self._thinking_s = content["rows"], self._set_thinking_s or content["seconds"]
                    self.device, self.tuned = content["device"], content["tuned"]
                    if not 1 <= self._rows_used <= self._rows:
                        self._fail(f"rows_used must be 1 to {self._rows}")
                    self._ready.set()
                elif kind == "actions":
                    self._inbox.put((content["number"], np.array(content["rows"])))
                else:
                    self._fail(content)
        if not self._closed:
            self._fail("the model's program ended unexpectedly")
        self._ready.set()


def add_model_options(parser: argparse.ArgumentParser, model: str | None = BASE_MODEL, instead: str = BASE_MODEL) -> None:
    """The options about the model, for every program that runs it. instead: what is used without --model, in words."""
    parser.add_argument("--model", default=model,
                        help=f"a folder with a tuned model, or a name on huggingface.co (default: {instead})")
    parser.add_argument("--device", help="cuda for an NVIDIA graphics card, or cpu (default: the card if there is one)")
    parser.add_argument("--number-format", choices=NUMBER_FORMATS, help="how to store numbers (default: the model's own)")
    parser.add_argument("--steps", type=int, help="steps per answer. Fewer are faster (default: the model's own)")
    parser.add_argument("--rows-used", type=int, default=ROWS_USED,
                        help=f"how much of each answer to follow, in 1/30 s (default: {ROWS_USED})")
    parser.add_argument("--separate-answers", action="store_true",
                        help="let the model start afresh each time, instead of going on from its answer before")


def main(arguments=None):
    """Let a VLA model move the simulated arm, with physics, and watch it in the web browser."""
    # Only needed here, so that other programs don't load them
    from open_robolab.sim.cameras import SimulatedCameras
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.sim.scene import TASK_DESK
    from open_robolab.tasks import FIRST_TEST_SCENE, task_scene
    from open_robolab.viewer import Viewer

    parser = argparse.ArgumentParser(prog="python -m open_robolab.vla_runner", description=main.__doc__)
    add_model_options(parser)
    parser.add_argument("--scene", type=int, default=FIRST_TEST_SCENE,
                        help=f"the numbered scene, which also sets the command (default: {FIRST_TEST_SCENE})")
    parser.add_argument("--task", help="another command than the scene's")
    parser.add_argument("--settings", help="your settings file, if you have one")
    parser.add_argument("--no-browser", action="store_true", help="only print the address of the 3D view")
    parser.add_argument("--seconds", type=float, default=math.inf, help="stop after this time")
    options = parser.parse_args(arguments)

    sys.setswitchinterval(THREAD_SWITCH_S)
    try:
        settings, scene = load_settings(options.settings), task_scene(options.scene)
        with (PhysicsArm(settings.arm_description(), desk=TASK_DESK) as arm,
              Viewer(arm, settings, arm.object_poses, desk=TASK_DESK) as viewer):
            make_ready(arm)
            arm.place_objects(scene.poses())
            with MotionControl(arm, settings) as motion:
                print("Loading the model. The first time, it is downloaded, about 0.9 GB.", flush=True)
                with VlaRunner(arm, motion, settings, SimulatedCameras(arm), options.model, options.device,
                               options.number_format, options.steps, options.rows_used, not options.separate_answers) as vla:
                    motion.reset(arm.reset_scene)
                    print(f"The 3D view is at {viewer.url}. Press Ctrl+C to stop.", flush=True)
                    if not options.no_browser:
                        webbrowser.open(viewer.url)
                    if not vla.tuned:
                        print("This model wasn't tuned on this arm, so its motions mean nothing.", flush=True)
                    task = options.task or scene.command
                    vla.start(task)
                    print(f"Scene {scene.number}: {task}", flush=True)
                    return _follow(vla, arm, motion, scene, options.seconds)
    except (VlaError, SettingsError, RobotError, ValueError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        print("Stopped")
    return 0


def _follow(vla, arm, motion, scene, seconds):
    end_s, told = time.perf_counter() + seconds, ""
    try:
        while time.perf_counter() < end_s and motion.running:
            time.sleep(0.05)
            status = motion.status()
            if vla.failure:
                raise VlaError(vla.failure)
            if status.needs_resume:
                return f"Stopped: {status.reason}"
            if status.reason != told and status.reason:
                print(f"{status.state.value.capitalize()}: {status.reason}", flush=True)
            told = status.reason
            if not scene.missing(arm.object_poses(), arm.latest_state().finger_opening_m):
                print("Done", flush=True)
                break
    finally:
        turns = "The arm waited for each answer" if vla.takes_turns else "The arm kept moving while the model thought"
        print(f"{vla.answers} answers, the last one in {vla.thinking_s:.2f} s on {vla.device}. {turns}.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
