"""The VLA demo: type what the simulated arm should do, and a tuned model does it.

    python -m open_robolab.vla_demo
    python -m open_robolab.vla_demo "put the green block on the yellow square"

Explained in docs/vla-demo.md. It needs `pip install -e "software[vla]"` and a tuned model. What it starts is in
launcher.py, and how the model moves the arm in vla_runner.py.
"""

import argparse
import sys

from open_robolab.command_input import STOP
from open_robolab.launcher import Launcher, add_options, launch
from open_robolab.settings import load_settings
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.tasks import FIRST_TEST_SCENE, understand
from open_robolab.train_vla import newest_model
from open_robolab.vla_model import MISSING
from open_robolab.vla_runner import VlaError, VlaRunner, add_model_options

STEADY, MODELS = "outputs/vla-automatic", "outputs/vla"  # where docs/vla-training.md and train_vla save them
# A tuned model to download when there is none here: its name on huggingface.co and the commit, so that everyone
# gets the same files. None offers no download. Earlier commits of this model are for
# the first arm and a red block
PUBLISHED: tuple[str, str] | None = ("mosmith3/open-robolab-smolvla", "92cf7843962c40c4fbdee2dd45dc9e0d7443c47e")
STOP_WORDS = ("stop", "halt", "wait")
MOST_ANSWERS = 60  # then give up. The first tuned model needed 17 to 20

UNTUNED = "This model wasn't tuned on this arm, so its motions mean nothing"



def download(name: str, commit: str) -> str:
    """The folder with this model from huggingface.co. It is only downloaded the first time. Raises VlaError."""
    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        raise VlaError(MISSING) from None
    print(f"There is no tuned model here, so {name} from huggingface.co is used. "
          "The first time, it is downloaded, about 1.4 GB.", flush=True)
    try:
        return snapshot_download(name, revision=commit, allow_patterns=["*.json", "*.jinja", "*.safetensors"])
    except Exception as error:  # no internet, a full disk, or the model is gone. There is no common kind for these
        raise VlaError(f"{name} can't be downloaded: {error}") from None


class VlaDemo:
    """What the demo does with each command. Call `step` with every text that the launcher's `read` returns."""

    def __init__(self, demo: Launcher, vla: VlaRunner):
        self._demo, self._vla = demo, vla
        self._next_scene = demo.scene.number
        self._waiting = None  # a task that was typed while the model loaded
        self._before = 0  # answers of the model before this task
        self.doing = False
        self._loaded = False
        self._tell("Loading the model. You can type already")

    def step(self, text: str) -> None:
        demo, vla = self._demo, self._vla
        if vla.failure:
            raise VlaError(vla.failure)
        stop = STOP in demo.operator.pressed or text.lower().rstrip(".! ") in STOP_WORDS
        if text and not stop:
            task, why_not = understand(text)
            if task:
                self._waiting = task
                if not vla.ready:
                    self._tell(f'Loading the model. Then: "{task.command}"')
            else:
                self._tell(why_not + (". The arm goes on with what it was doing" if self.doing else ""), warning=True)
        if stop:
            stopped = self.doing or self._waiting
            self._waiting = None
            self._end()
            if stopped:
                self._tell("Stopped. Type a command to start over")
        if vla.ready and not self._loaded:
            self._loaded = True
            if not vla.tuned:
                self._tell(f"Ready. Type a command. {UNTUNED}", warning=True)
            elif not self._waiting:
                self._tell("Ready. Type a command")
        if vla.ready and self._waiting:
            self._begin(self._waiting)
            self._waiting = None
        elif self.doing:
            self._watch()

    def _begin(self, task):
        # From the start of a scene, because the model has only seen recordings that begin there
        self._vla.stop()
        self._demo.show_scene(self._next_scene, task)
        self._before, self._began_s = self._vla.answers, self._demo.arm.latest_state().time_s
        self.doing = True
        self._vla.start(task.command)
        self._tell(f'Scene {self._next_scene}: "{task.command}"' + ("" if self._vla.tuned else f". {UNTUNED}"),
                   warning=not self._vla.tuned)

    def _watch(self):
        missing, answers = self._demo.missing(), self._vla.answers - self._before
        status = self._demo.motion.status()
        if status.time_s <= self._began_s:  # still from before the reset
            return
        if status.needs_resume:  # the launcher says why
            self._end()
            self._tell("Not done")
        elif not missing:
            self._end()
            self._next_scene += 1
            self._tell(f"Done after {answers} answers of the model, the last one in {self._vla.thinking_s:.2f} s. "
                       "Type a command for the next scene")
        elif answers >= MOST_ANSWERS:
            self._end()
            self._tell(f"Gave up after {answers} answers of the model: {missing}. Type a command to start over",
                       warning=True)

    def _end(self):
        self._vla.stop()  # the arm slows down and holds
        self.doing = False

    def _tell(self, text, warning=False):
        self._demo.progress = (text, warning)
        print(text, flush=True)


def main(arguments=None):
    """Type what the simulated arm should do, and watch a tuned VLA model do it in the web browser."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.vla_demo", description=main.__doc__)
    parser.add_argument("command", nargs="?", default="", help="the first command, to start with it right away")
    add_model_options(parser, None, f"the newest one in {STEADY}, or else in {MODELS}")
    parser.add_argument("--scene", type=int, default=FIRST_TEST_SCENE,
                        help="where the objects are at first, as a scene number (default: %(default)s). "
                             "Each finished command leads to the next scene")
    add_options(parser)
    options = parser.parse_args(arguments)
    if options.scene < 0:
        return "scene numbers start at 0"
    if options.command and not understand(options.command)[0]:
        return understand(options.command)[1]
    model = options.model or newest_model(STEADY) or newest_model(MODELS)
    if not model and PUBLISHED:
        try:
            model = download(*PUBLISHED)
        except VlaError as error:
            return str(error)
    if not model:
        return (f"There is no tuned model in {MODELS}. Name its folder with --model, or tune one as in "
                "docs/vla-training.md. Run this from the folder that has outputs in it")

    def run(demo):
        with VlaRunner(demo.arm, demo.motion, load_settings(options.settings), SimulatedCameras(demo.arm), str(model),
                       options.device, options.number_format, options.steps, options.rows_used,
                       not options.separate_answers, wait=False) as vla:
            steps = VlaDemo(demo, vla)
            text = options.command
            while text is not None:
                steps.step(text)
                text = demo.read()
            if vla.answers:
                print(f"{vla.answers} answers of the model, the last one in {vla.thinking_s:.2f} s on {vla.device}",
                      flush=True)

    print(f"The model is {model}", flush=True)
    try:
        return launch(options, run, options.scene, typed=True)
    except VlaError as error:
        return str(error)


if __name__ == "__main__":
    sys.exit(main())
