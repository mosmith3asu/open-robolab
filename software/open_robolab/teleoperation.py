"""The teleoperation demo: steer the simulated arm with a gamepad or the keyboard.

    python -m open_robolab.teleoperation
    python -m open_robolab.teleoperation --record

Explained in docs/teleoperation.md. What it starts, and the buttons, are in launcher.py.
"""

import argparse
import sys

from open_robolab.launcher import Launcher, add_options, launch

RECORD_TO = "recordings/teleoperation"
TASK = "pick up the red block and put it down somewhere else"


def steer(demo: Launcher) -> None:
    while (target := demo.read()) is not None:
        demo.motion.send(target)


def main(arguments=None):
    """Steer the simulated arm with a gamepad or the keyboard, and watch it in the web browser."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.teleoperation", description=main.__doc__)
    add_options(parser, RECORD_TO, TASK)
    return launch(parser.parse_args(arguments), steer)


if __name__ == "__main__":
    sys.exit(main())
