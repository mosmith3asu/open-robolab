"""Demo launcher (module S2): starts and stops everything that a demo needs.

    with Launcher(load_settings()) as demo:
        while (target := demo.read()) is not None:  # None once the operator closed the window
            demo.motion.send(target)

That is the whole teleoperation demo. It brings the simulated arm, its 3D view, motion control, the controls
window with buttons, and optionally a recorder. A demo that finds its own targets calls `read` in the same
way, but sends those instead of what `read` returns. With `typed`, the window takes typed commands instead, as
in the VLA demo. Explained in docs/teleoperation.md. Units are SI and radians.
"""

import argparse
import dataclasses
import math
import sys
import time
import webbrowser
from contextlib import ExitStack

from open_robolab.command_input import CommandInput
from open_robolab.gamepad_input import READ_RATE_HZ, Button, GamepadInput, InputError
from open_robolab.motion_control import THREAD_SWITCH_S, MotionControl, MotionState
from open_robolab.motion_target import GripperVelocity
from open_robolab.playback import PlaybackError, count_sessions
from open_robolab.recorder import Recorder, RecordingError
from open_robolab.robot import ArmState, RobotError, make_ready
from open_robolab.settings import Settings, SettingsError, load_settings
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import DESK, TASK_DESK
from open_robolab.tasks import TASKS, Task, task_scene
from open_robolab.viewer import Viewer

RESET = Button("Reset the scene", "backspace", "back")
GO_ON = Button("Go on after a stop", "space", "A")
RECORD = Button("Start recording, then save", "return", "start")
DISCARD = Button("Discard the recording", "delete", "X")


class Launcher:
    """Use it with `with`, from the program's main thread. It has `arm`, `motion`, `viewer` and `operator`.

    record_to: a folder for recorded sessions, or None. If recording can't start, for example because LeRobot
        isn't installed, the demo runs without it and says why.
    task: what is being done, in words. It is saved with each session.
    seconds: end by itself after this time.
    first_scene: start with this numbered scene of the VLA's tasks (docs/vla-tasks.md), which also sets the
        task. Each finished scene leads to the next. None is the usual scene, with any task.
    typed: the operator types commands instead of steering. `read` then returns the text just entered, or "". The
        demo chooses the scenes with `show_scene`, and says in `progress` how it is going.
    """

    def __init__(self, settings: Settings, record_to=None, task="", open_browser=True, seconds=math.inf,
                 first_scene: int | None = None, typed: bool = False):
        self.scene = None if first_scene is None else task_scene(first_scene)
        if self.scene:
            task = self.scene.command
        if record_to is not None and not task.strip():
            raise RecordingError("say in a few words what the task is")
        self._settings, self._record_to, self._task = settings, record_to, task
        self._open_browser, self._seconds = open_browser, seconds
        self._typed = typed
        self.progress = ("", False)  # a text for the window, and whether it is a warning
        self.recorder = None
        self._recording_off = ""  # why
        self._kept = 0
        self._notice, self._stop_told = "", ""
        self._updates, self._first_s, self._last_s = 0, 0.0, 0.0

    def __enter__(self):
        sys.setswitchinterval(THREAD_SWITCH_S)
        with ExitStack() as parts:  # closes them in reverse order, also if a later one fails to start
            desk = TASK_DESK if self.scene else DESK
            self.arm = parts.enter_context(PhysicsArm(self._settings.arm_description(), desk=desk))
            make_ready(self.arm)
            self.viewer = parts.enter_context(
                Viewer(self.arm, self._settings, self.arm.object_poses, for_steering=True, desk=desk))
            self.motion = parts.enter_context(MotionControl(self.arm, self._settings))
            if self._record_to is not None:
                self._start_recorder(parts)
            buttons = (RESET, GO_ON, RECORD, DISCARD) if self.recorder else (RESET, GO_ON)
            print(f"The 3D view is at {self.viewer.url}", flush=True)
            if self._open_browser:
                webbrowser.open(self.viewer.url)
            # Last, so that it opens in front of the browser
            self.operator = parts.enter_context(
                CommandInput([task.command for task in TASKS]) if self._typed else
                GamepadInput(self._settings.max_finger_opening_m, mark_tried=True, buttons=buttons))
            self._put_back()  # the objects settled a little while everything started
            self.motion.watch(self._count)
            print(f"Click the controls window to {'type' if self._typed else 'steer'}. Close it to stop.", flush=True)
            self._end_s = time.perf_counter() + self._seconds
            self._parts = parts.pop_all()
        return self

    def __exit__(self, *error):
        self.motion.unwatch(self._count)
        if self.updates_per_s:
            print(f"The arm made {self.updates_per_s:.1f} of {self.arm.description.update_rate_hz:.0f} "
                  "updates per second.", flush=True)
        self.operator.close()  # now, so that it doesn't stay there without reacting while sessions are saved
        if self.recorder:
            if self.recorder.recording:
                print("The unfinished recording was discarded.", flush=True)
            if self.recorder.waiting:
                print(f"Saving {_count_of(self.recorder.waiting, 'recording')}. This can take several times as long "
                      "as the recordings did. Leave this terminal open.", flush=True)
        ended = self._parts.__exit__(*error)
        if self._kept:  # not reached if saving failed
            print(f"Saved {_count_of(self._kept, 'recording')} in {self._record_to}. To watch: "
                  f'python -m open_robolab.playback "{self._record_to}"', flush=True)
        return ended

    def read(self) -> GripperVelocity | str | None:
        """What the operator asks for now, or None when the demo should end. Waits, to keep the right pace.

        It also does what the buttons say, and keeps the messages in the window up to date.
        """
        time.sleep(1 / READ_RATE_HZ)
        target = self.operator.read()
        if self.operator.closed or not self.motion.running or time.perf_counter() > self._end_s:
            return None
        for button in self.operator.pressed:
            self._do(button)
        self.operator.messages = self._messages()
        if self._typed:
            return target
        # Not the opening from before a reset
        return dataclasses.replace(target, finger_opening_m=self.operator.finger_opening_m)

    def show_scene(self, number: int, task: Task | None = None) -> None:
        """Put everything where this scene starts. task: do this there, instead of the scene's own task."""
        self.scene = task_scene(number)
        if task:
            self.scene = dataclasses.replace(self.scene, task=task)
        self._task = self.scene.command
        self._put_back()

    def missing(self) -> str:
        """What is still to do in this numbered scene, or "" if the task is done."""
        return self._missing()

    @property
    def updates_per_s(self) -> float:
        """How often the arm got a command, on average. 0 if that isn't known yet."""
        return (self._updates - 1) / (self._last_s - self._first_s) if self._updates > 1 else 0.0

    # Buttons

    def _do(self, button):
        recording = self.recorder is not None and self.recorder.recording
        try:
            if button == GO_ON:
                if self._go_on():
                    self._say("")
            elif button == RESET:
                if recording:
                    self._say("Save or discard the recording before you reset the scene")
                else:
                    if not self.recorder:  # with one, session n in the folder should stay scene n
                        self._next_scene_if_done()
                    self._put_back()
                    self._say("The scene was reset")
            elif button == RECORD and not recording:
                self._put_back()  # playback starts from there too
                self.recorder.begin(self._task)
                self._say("The scene was reset, and the recording runs")
            elif button == RECORD and self.scene and self._missing():
                self._say("Not saved. Finish the task, or discard the recording")
            elif button == RECORD:
                seconds = self.recorder.keep()
                self._kept += 1
                self._say(f"Kept {seconds:.0f} s")
                if self._next_scene_if_done():
                    self._put_back()
            elif button == DISCARD and recording:
                self.recorder.drop()
                self._say("The recording was discarded")
        except RecordingError as error:
            if self.recorder.recording:
                self.recorder.drop()
            self._say(f"The recording is lost: {error}")

    def _missing(self):
        """What is still to do in this scene of the VLA's tasks, or ""."""
        if self.recorder and self.recorder.recording and self.recorder.interruption:
            return "the recording ended before the task was done"
        return self.scene.missing(self.arm.object_poses(), self.arm.latest_state().finger_opening_m)

    def _next_scene_if_done(self):
        if not self.scene or self._missing():
            return False
        self.scene = task_scene(self.scene.number + 1)
        self._task = self.scene.command
        return True

    def _put_back(self):
        if self.scene:
            self.arm.place_objects(self.scene.poses())
        self.motion.reset(self.arm.reset_scene)
        self.operator.finger_opening_m = self.arm.latest_state().finger_opening_m
        self._go_on()

    def _go_on(self):
        """Let a stopped arm move again. Not after a fault, which a person has to look at first."""
        if self.arm.status().state is not ArmState.READY:
            return False
        self.motion.resume()
        return True

    # Messages

    def _say(self, text):
        self._notice = text
        if text:
            print(text, flush=True)

    def _messages(self):
        """Signal W14, for the window. What stops the arm also goes to the terminal."""
        status, arm = self.motion.status(), self.arm.status()
        messages = []
        if status.needs_resume:
            go_on = "Type a command to start over" if self._typed else "Press Space or A to go on, or reset the scene"
            then = (go_on if arm.state is ArmState.READY
                    else "Close this window, look at the arm, and start again")
            messages.append((f"Stopped: {status.reason}. {then}", True))
            if self._stop_told != status.reason:
                print(messages[-1][0], flush=True)
        elif status.state is MotionState.SLOWED:
            messages.append((f"Slowed: {status.reason}", True))
        else:
            messages.append((f"Arm: {status.state.value}", False))
        self._stop_told = status.reason if status.needs_resume else ""

        recording = self.recorder is not None and self.recorder.recording
        if self._typed:
            messages.append(self.progress)
        elif self.scene:
            before = "RECORDING scene" if recording else "Scene"
            messages.append((f"{before} {self.scene.number}: {self.scene.command}", recording))
            missing = self._missing()
            done = "Done. Move the gripper up, then save" if recording else "Done"
            messages.append((f"Not done yet: {missing}" if missing else done, False))

        if self.recorder is None:
            if self._recording_off:
                messages.append((f"Recording is off: {self._recording_off}", True))
        elif self.recorder.failure:
            messages.append((f"Recordings can't be saved: {self.recorder.failure}", True))
        elif self.recorder.interruption and recording:
            then = "Discard it" if self.scene else "Save or discard it"
            messages.append((f"The recording ended: {self.recorder.interruption}. {then}", True))
        elif recording:
            if not self.scene:  # it is said above
                messages.append((f"RECORDING: {self._task}", True))
        else:
            waiting = self.recorder.waiting
            messages.append((f"Not recording. Saved: {self._kept - waiting}"
                             + (f", still saving: {waiting}" if waiting else ""), False))
        if self._notice:
            messages.append((self._notice, False))
        return messages

    # Starting

    def _start_recorder(self, parts):
        print("Getting ready to record. This takes some seconds.", flush=True)
        try:
            self.recorder = parts.enter_context(
                Recorder(self._record_to, self.motion, self._settings, SimulatedCameras(self.arm),
                         self.arm.object_poses))
        except RecordingError as error:
            self._recording_off = str(error)
            print(f"Recording is off: {error}", flush=True)

    def _count(self, state, command):
        """Runs in the arm's loop."""
        if state.time_s == self._last_s:
            return  # only a reset, not an update
        if not self._updates:
            self._first_s = state.time_s
        self._updates += 1
        self._last_s = state.time_s


def _count_of(number, name):
    return f"{number} {name}" + ("" if number == 1 else "s")


def first_scene_for(folder) -> int:
    """The scene to go on with, so that session 0 in the folder has scene 0, and so on."""
    try:
        return count_sessions(folder) if folder else 0
    except PlaybackError:
        return 0  # nothing there yet


def add_options(parser: argparse.ArgumentParser, record_to: str | None = None, task: str = "") -> None:
    """The options that every demo has. record_to and task are the defaults. Without record_to, it can't record."""
    if record_to is None:
        parser.set_defaults(record=None, task=task)
    else:
        parser.add_argument("--record", nargs="?", const=record_to, metavar="FOLDER",
                            help=f"offer to record sessions, into this folder (default: {record_to})")
        parser.add_argument("--task", default=task,
                            help=f'what is being done, saved with each recording (default: "{task}")')
    parser.add_argument("--settings", help="your settings file, if you have one")
    parser.add_argument("--no-browser", action="store_true", help="only print the address of the 3D view")
    parser.add_argument("--seconds", type=float, default=math.inf, help="stop after this time")


def launch(options: argparse.Namespace, run, first_scene: int | None = None, typed: bool = False) -> int | str:
    """Start what the options ask for, call run(demo), and stop everything. Returns the program's exit code."""
    try:
        with Launcher(load_settings(options.settings), options.record, options.task, not options.no_browser,
                      options.seconds, first_scene, typed) as demo:
            run(demo)
    except (SettingsError, InputError, RobotError, RecordingError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        print("Stopped" + (". Kept recordings may still be saved in the background" if options.record else ""))
    return 0
