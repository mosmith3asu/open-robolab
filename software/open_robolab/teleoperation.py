"""The teleoperation demo: steer the simulated arm with a gamepad or the keyboard.

    python -m open_robolab.teleoperation
    python -m open_robolab.teleoperation --record
    python -m open_robolab.teleoperation --vla-tasks --record

Explained in docs/teleoperation.md, and the VLA's tasks in docs/vla-tasks.md. What it starts, and the buttons, are in launcher.py.
"""

import argparse
import sys

from open_robolab.launcher import Launcher, add_options, first_scene_for, launch
from open_robolab.tasks import FIRST_TEST_SCENE

RECORD_TO = "recordings/teleoperation"
RECORD_TASKS_TO = "recordings/vla-tasks"
TASK = "pick up the green block and put it down somewhere else"


def steer(demo: Launcher) -> None:
    while (target := demo.read()) is not None:
        demo.motion.send(target)


def main(arguments=None):
    """Steer the simulated arm with a gamepad or the keyboard, and watch it in the web browser."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.teleoperation", description=main.__doc__)
    add_options(parser, RECORD_TO, TASK)
    parser.add_argument("--vla-tasks", action="store_true",
                        help="do the tasks that the VLA learns, one numbered scene after another. They replace --task, "
                             f"and recordings go to {RECORD_TASKS_TO} unless you name a folder")
    parser.add_argument("--scene", type=int, help="the first scene. Without it, recording goes on where the folder ends")
    options = parser.parse_args(arguments)
    if not options.vla_tasks:
        return "--scene needs --vla-tasks" if options.scene is not None else launch(options, steer)
    if options.record == RECORD_TO:
        options.record = RECORD_TASKS_TO
    scene = first_scene_for(options.record) if options.scene is None else options.scene
    if scene < 0:
        return "scene numbers start at 0"
    if options.record and scene >= FIRST_TEST_SCENE:
        return f"scenes from {FIRST_TEST_SCENE} are for testing the model, so they can't be recorded"
    return launch(options, steer, scene)


if __name__ == "__main__":
    sys.exit(main())
