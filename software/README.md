# Software

Python package for the simulation, control, teleoperation and demos.

- [`open_robolab/robot.py`](open_robolab/robot.py): the [robot interface](../docs/robot-interface.md), the same for a simulated and a real arm.
- [`open_robolab/settings.py`](open_robolab/settings.py): the [testbed settings](../docs/settings.md), such as limits and sizes. The default file, `testbed.json`, is made by [`scripts/build_settings.py`](scripts/build_settings.py).
- [`open_robolab/sim/physics.py`](open_robolab/sim/physics.py): the simulated arm with physics, behind the robot interface. Explained in [simulated control](../docs/simulated-control.md).
- [`open_robolab/sim/no_physics.py`](open_robolab/sim/no_physics.py): a simulated arm without physics.
- [`open_robolab/sim/arm.xml`](open_robolab/sim/arm.xml): the arm's MuJoCo model, made by [`scripts/build_arm_model.py`](scripts/build_arm_model.py). Explained in [the physics model](../docs/physics-model.md).
- [`open_robolab/sim/scene.py`](open_robolab/sim/scene.py): joins the arm, a gripper and the desk with its objects into one MuJoCo model. The gripper and desk files are made by [`scripts/build_scene.py`](scripts/build_scene.py), and [`scripts/lift_object.py`](scripts/lift_object.py) lifts an object. Explained in [the simulated scene](../docs/simulated-scene.md).
- [`open_robolab/viewer.py`](open_robolab/viewer.py): shows the arm live in the web browser. Try it with `python -m open_robolab.viewer`. Explained in [the viewer](../docs/viewer.md).
- [`open_robolab/gamepad_input.py`](open_robolab/gamepad_input.py): turns gamepad and keyboard input into motion targets. Try it with `python -m open_robolab.gamepad_input`. Explained in [gamepad and keyboard input](../docs/gamepad-input.md).
- [`open_robolab/motion_control.py`](open_robolab/motion_control.py): moves the arm toward a motion target, inside all limits. Every demo uses it. Steer a simulated arm with `python -m open_robolab.motion_control`. Explained in [motion control](../docs/motion-control.md).
- [`open_robolab/motion_target.py`](open_robolab/motion_target.py): the messages that ask motion control for a motion.
- [`open_robolab/recorder.py`](open_robolab/recorder.py): records sessions as training data in LeRobot's format, with pictures from [`open_robolab/sim/cameras.py`](open_robolab/sim/cameras.py). [`open_robolab/playback.py`](open_robolab/playback.py) plays them back. Both need an extra install. Explained in [recording sessions](../docs/recording.md).
- [`open_robolab/teleoperation.py`](open_robolab/teleoperation.py): the teleoperation demo. Run it with `python -m open_robolab.teleoperation`. It starts through [`open_robolab/launcher.py`](open_robolab/launcher.py), which every demo uses. Explained in [the teleoperation demo](../docs/teleoperation.md).
- [`open_robolab/tasks.py`](open_robolab/tasks.py): the tasks, commands and numbered scenes for the VLA. Explained in [VLA tasks](../docs/vla-tasks.md).
- [`scripts/check_vla.py`](scripts/check_vla.py): measures whether your graphics card can run the VLA. Explained in [the graphics card check](../docs/vla-check.md).
- [`open_robolab/check_sessions.py`](open_robolab/check_sessions.py): says which recorded sessions of these tasks are good enough to train on. [`open_robolab/prepare_training.py`](open_robolab/prepare_training.py) copies those without their pauses. Explained in [the session check](../docs/session-check.md).
- [`open_robolab/train_vla.py`](open_robolab/train_vla.py): tunes the VLA model on that copy. It needs an extra install and a graphics card. Explained in [VLA training](../docs/vla-training.md).
- [`open_robolab/vla_runner.py`](open_robolab/vla_runner.py): lets the VLA model move the arm. [`open_robolab/vla_model.py`](open_robolab/vla_model.py) runs the model as a second program. Try it with `python -m open_robolab.vla_runner`. It needs an extra install. Explained in [the VLA runner](../docs/vla-runner.md).
- [`open_robolab/demonstrations.py`](open_robolab/demonstrations.py): records smooth demonstrations by itself. [`open_robolab/vla_test.py`](open_robolab/vla_test.py) tests a tuned model in many unseen scenes, and [`open_robolab/compare_vla.py`](open_robolab/compare_vla.py) compares two models and makes GIFs. Explained in [VLA steadiness](../docs/vla-steadiness.md).
- [`open_robolab/vla_demo.py`](open_robolab/vla_demo.py): the VLA demo. Type a command and a tuned model moves the arm. Run it with `python -m open_robolab.vla_demo`. It starts through the launcher, with the window for typing from [`open_robolab/command_input.py`](open_robolab/command_input.py). Explained in [the VLA demo](../docs/vla-demo.md).
- [`open_robolab/kinematics.py`](open_robolab/kinematics.py): converts joint angles to the gripper's pose and back. It checks joint limits, but not whether the arm touches the desk or itself.
- [`open_robolab/collisions.py`](open_robolab/collisions.py): checks whether a pose or motion makes the arm touch the desk, its clamps or itself. Explained in [the collision check](../docs/collision-check.md).

## Install

You need Python 3.11 or newer on Windows or Linux. From the repository root, make an environment for the project, so that it can't disturb your other Python programs:

```
python -m venv .venv
```

On some Linux computers the command is `python3`. If your Python is older than 3.11, as on Ubuntu 22.04, or you can't install a newer one, [make the environment with uv](#if-you-have-no-suitable-python) instead. Then switch it on, in every new terminal:

| System | Command |
|---|---|
| Windows, PowerShell | `.venv\Scripts\Activate.ps1` |
| Windows, Command Prompt | `.venv\Scripts\activate.bat` |
| Linux | `source .venv/bin/activate` |

Install the package, run its tests, and see whether your computer keeps up:

```
pip install -e "software[dev]"
pytest software
python -m open_robolab.sim.check_arm
```

To record sessions, also run `pip install -e "software[record]"`. It is large and has [its own limits](../docs/recording.md#install).

On Windows with an ARM processor, MuJoCo has no package for ARM Python there. The normal (x64) Python may work, but nobody has tried it.

### If you have no suitable Python

[uv](https://docs.astral.sh/uv/) downloads a newer Python only for this project. The one you have stays as it is, which matters on Ubuntu, because the system itself uses it.

1. Install uv.

   On Ubuntu:

   ```
   sudo apt install curl
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   On Windows, in PowerShell:

   ```
   winget install --id=astral-sh.uv -e
   ```
2. Open a new terminal, go to the repository root and make the environment. This replaces an environment that you already made there:

   ```
   uv venv --clear --seed --python 3.13 .venv
   ```
3. Go on above, from switching the environment on. The rest is the same.

On 2026-12-25 the demo ran this way on a laptop with an older Ubuntu Python. Nobody has tried these steps on Windows yet.

## Where it was tested

[`scripts/check_install.py`](scripts/check_install.py) builds the package, installs it in an empty environment, and from there runs the tests, moves the arm and starts the viewer. This shows that the package works without the repository. [GitHub runs it](../.github/workflows/test-install.yml) on each system after a change reaches `main`.

On 2026-12-25 it installed, and 334 tests passed, on every system below. Two were skipped, because they need LeRobot, need it to be missing, or need a machine that can draw pictures. These are GitHub's shared virtual machines, not laptops. The viewer started, but no browser was opened.

| System | Python | MuJoCo | Updates per second, 200 wanted |
|---|---|---|---|
| Ubuntu, x64 | 3.11, 3.15 | 4.2.0 | 200.0, 200.0 |
| Windows Server 2025, x64 | 3.11, 3.15 | 4.2.0 | 200.0, 200.0 |
| Windows Server 2025, x64, with LeRobot | 3.13 | 4.2.0 | 200.0 |

More on the speeds is in [simulated control](../docs/simulated-control.md#speed-on-your-computer).
