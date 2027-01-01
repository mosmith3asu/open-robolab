# Open RoboLab

Low-cost desktop robot arm testbed with a matching simulation. Simulation comes first, then hardware.

## Where things are

- `docs/spec.md`: requirements. Read only the sections your task needs.
- `docs/decisions.md`: what was decided and why. Search it before reopening a choice.
- `docs/glossary.md`: project terms.
- `software/`, `firmware/`, `hardware/`: each has a README. Area rules in `.claude/rules/` load when you open files there.

## Always

- Do one task per session, with one output. Stop and report if it grows beyond that.
- Don't change a requirement in `docs/spec.md` without the owner's approval. If work shows one can't be met, report it with the numbers.
- Record each lasting choice as a new row in `docs/decisions.md`.
- State what you tested and what you didn't. Never present an estimate as a measurement.
- Use SI units and radians in code and data. Use millimeters in CAD. Put the unit in the name when it isn't obvious, such as `reach_m`.
- Call the force sensor module a mock-up everywhere. It has no working electronics.
- This repository will become public. Keep personal details, credentials and private notes out of files and commit messages.

## Git

- Work on a branch, keep each change to one task, and open a pull request only when asked.

## Commands

- Check the joint layout and redraw its plot: `python hardware/joint-layout/check_layout.py`. Needs `numpy` and `matplotlib`; `mujoco` is optional.
- Check the desk layout and redraw its plot: `python hardware/desk-layout/check_desk_layout.py`. Needs `numpy` and `matplotlib`.
- Check the cameras and redraw their views: `python hardware/cameras/check_cameras.py`. Needs `numpy` and `matplotlib`.
- Check the supporting hardware and add up the budget: `python hardware/supporting-hardware/check_supporting_hardware.py`. Needs `numpy`.
- Draw the full testbed and check the layout tables: `python hardware/testbed-diagram/draw_testbed.py`. Needs `numpy` and `matplotlib`.
- Check that module inputs and outputs fit together: `python docs/module-io/check_module_io.py`. Add `--write` to refresh the tables in `docs/module-io.md`.
- Draw the block diagram and check it against the module list: `python docs/block-diagram/draw_block_diagram.py`. Needs `matplotlib`.
- Install the Python package: `pip install -e "software[dev]"`. Test it: `pytest software`.
- Check that the package installs and works without the repository: `python software/scripts/check_install.py`. Needs internet, takes about two minutes. GitHub runs it on Linux and Windows after a push to `main`, or when started by hand. While the repository is private, each run uses the account's included minutes, so start one only when needed.
- Rebuild the simulated arm after a change to its design in `hardware/simple-arm/zigzag/sim/`: `python software/scripts/build_arm_model.py`. Rebuild the testbed settings after that or a change to the data files in `hardware/`: `python software/scripts/build_settings.py`. Both need only Python.
- Rebuild the simulated gripper and desk after a change to the gripper, layout, masses, desk or cameras: `python software/scripts/build_scene.py`. Needs only Python.
- Move every simulated joint and time the updates: `python -m open_robolab.sim.check_arm`. Needs the installed package.
- Lift an object in the simulation: `python software/scripts/lift_object.py`. Needs the installed package.
- Check a settings file: `python -m open_robolab.settings my_testbed.json`. Needs the installed package.
- Run the teleoperation demo: `python -m open_robolab.teleoperation`. Needs `pip install -e software` and a screen. Add `--record` to offer recording, and `--vla-tasks` for the VLA's numbered scenes.
- Steer a simulated arm with a gamepad or the keyboard: `python -m open_robolab.motion_control`. Needs `pip install -e software`.
- Run the VLA demo, where a tuned model follows typed commands: `python -m open_robolab.vla_demo`. Needs `pip install -e "software[vla]"`, a screen and a tuned model in `outputs/vla`.
- Play back recorded sessions on the simulated arm: `python -m open_robolab.playback <folder>`. Recording and playback need `pip install -e "software[record]"` (up to 6 GB, Python 3.12 to 3.14).
- Repeat recorded sessions after the arm or the scene changed, and draw their pictures again: `python -m open_robolab.redraw <folder>`. Needs the same install as recording. Try it with `--sessions 0 1`. See `docs/redraw.md`.
- Check recorded sessions of the VLA's tasks before training: `python -m open_robolab.check_sessions <folder>`. Copy the good ones without their pauses, for training: `python -m open_robolab.prepare_training <folder>`. Both need the same install as recording.
- Let the VLA model move the simulated arm: `python -m open_robolab.vla_runner`. Needs `pip install -e "software[vla]"` (up to 6 GB, Python 3.12 to 3.14) and downloads the model.
- Make the training data from good sessions, then tune the VLA on it: `python -m open_robolab.prepare_training recordings/vla-tasks` and `python -m open_robolab.train_vla recordings/vla-tasks-training`. Needs `pip install -e "software[vla]"` and a graphics card. See `docs/vla-training.md`.
- Record smooth demonstrations and corrections by itself, for training: `python -m open_robolab.demonstrations`. Needs the same install as recording. Try it with `--tasks 2 --corrections 2 --wide-corrections 2` and another folder.
- Test a tuned VLA in 40 unseen scenes, or compare an old and a new one with GIFs: `python -m open_robolab.vla_test --model <folder>` and `python -m open_robolab.compare_vla`. Both need `pip install -e "software[vla]"` and should have a graphics card. See `docs/vla-steadiness.md`.
- Watch a simulated arm in the web browser: `python -m open_robolab.viewer`. Needs `pip install -e software`.
- Check whether the graphics card can run the VLA: `uv run software/scripts/check_vla.py`. Needs `uv` and an NVIDIA card, and downloads several gigabytes.
- Try the gamepad and keyboard in a window: `python -m open_robolab.gamepad_input`. Needs `pip install -e software` and a screen.

Add build, test and run commands here when they exist.
