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
- Add up the arm's parts list: `python hardware/arm-parts/check_arm_parts.py`. Check what the cost-saving ideas do to the motors: `python hardware/arm-parts/check_savings.py`, which needs `numpy`. Price and check the $300 arm: `python hardware/arm-parts/check_low_cost_arm.py`, which also needs `numpy`.
- Draw the full testbed and check the layout tables: `python hardware/testbed-diagram/draw_testbed.py`. Needs `numpy` and `matplotlib`.
- Check the motor drivers, control board and home switches: `python hardware/driver-choice/check_driver_choice.py`. Needs only Python.
- Check the shoulder test joint and redraw its section: `python hardware/test-joint/check_test_joint.py`. Needs `numpy` and `matplotlib`.
- Check the bench supply's wiring and redraw it: `python hardware/bench-supply/draw_bench_supply.py`. Needs `matplotlib`.
- Check the proposed cycloidal gearbox, compare it with the planetary one and redraw it: `python hardware/cycloidal-gearbox/check_cycloidal_gearbox.py`. Needs `numpy` and `matplotlib`.
- Compare other printed gearing for each joint and redraw it: `python hardware/gearing-alternatives/check_gearing_alternatives.py`. Needs `numpy` and `matplotlib`.
- Rebuild the print files of the shoulder test joint after changing its sizes: `uv run --python 3.12 --with build123d==0.15.0 --with matplotlib python hardware/test-joint/test_joint_model.py`. Check them with `check_test_joint_model.py` in the same folder, run the same way.
- Rebuild and check the simplified whole arm and its separate simulation model: run the five commands in `docs/simple-arm.md`, in that order. They need `uv`. For the zigzag arm, use the five in `docs/zigzag-arm.md`.
- Check that module inputs and outputs fit together: `python docs/module-io/check_module_io.py`. Add `--write` to refresh the tables in `docs/module-io.md`.
- Draw the block diagram and check it against the module list: `python docs/block-diagram/draw_block_diagram.py`. Needs `matplotlib`.
- Install the Python package: `pip install -e "software[dev]"`. Test it: `pytest software`.
- Check that the package installs and works without the repository: `python software/scripts/check_install.py`. Needs internet, takes about two minutes. GitHub runs it on Linux and Windows after a push to `main`, or when started by hand. While the repository is private, each run uses the account's included minutes, so start one only when needed.
- Rebuild the simulated arm after a change to the layout, masses or motors: `python software/scripts/build_arm_model.py`. Needs `numpy`.
- Rebuild the arm model and the testbed settings after a change to the data files in `hardware/`: `python software/scripts/build_arm_model.py` and `python software/scripts/build_settings.py`. Both need `numpy`.
- Rebuild the simulated gripper and desk after a change to the gripper, layout, masses, desk or cameras: `python software/scripts/build_scene.py`. Needs only Python.
- Move every simulated joint and time the updates: `python -m open_robolab.sim.check_arm`. Needs the installed package.
- Lift an object in the simulation: `python software/scripts/lift_object.py`. Needs the installed package.
- Check a settings file: `python -m open_robolab.settings my_testbed.json`. Needs the installed package.
- Run the teleoperation demo: `python -m open_robolab.teleoperation`. Needs `pip install -e software` and a screen. Add `--record` to offer recording.
- Steer a simulated arm with a gamepad or the keyboard: `python -m open_robolab.motion_control`. Needs `pip install -e software`.
- Play back recorded sessions on the simulated arm: `python -m open_robolab.playback <folder>`. Recording and playback need `pip install -e "software[record]"` (up to 6 GB, Python 3.12 to 3.14).
- Watch a simulated arm in the web browser: `python -m open_robolab.viewer`. Needs `pip install -e software`.
- Try the gamepad and keyboard in a window: `python -m open_robolab.gamepad_input`. Needs `pip install -e software` and a screen.
- Test the joint firmware on this computer: `python firmware/joint/tests/run_tests.py`. Needs a C++ compiler.
- Rehearse the bench check of the joint firmware without hardware: `python firmware/joint/bench/bench_check.py --virtual`. Needs a C++ compiler, takes about a minute and a half.
- Compile the joint firmware for the control board: `idf.py build` in `firmware/joint`. Needs ESP-IDF 5.5.

Add build, test and run commands here when they exist.
