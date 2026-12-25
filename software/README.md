# Software

Python package for the simulation, control, teleoperation and demos.

- [`open_robolab/robot.py`](open_robolab/robot.py): the [robot interface](../docs/robot-interface.md), the same for a simulated and a real arm.
- [`open_robolab/settings.py`](open_robolab/settings.py): the [testbed settings](../docs/settings.md), such as limits and sizes. The default file, `testbed.json`, is made by [`scripts/build_settings.py`](scripts/build_settings.py).
- [`open_robolab/sim/physics.py`](open_robolab/sim/physics.py): the simulated arm with physics, behind the robot interface. Explained in [simulated control](../docs/simulated-control.md).
- [`open_robolab/sim/no_physics.py`](open_robolab/sim/no_physics.py): a simulated arm without physics.
- [`open_robolab/sim/arm.xml`](open_robolab/sim/arm.xml): the arm's MuJoCo model, made by [`scripts/build_arm_model.py`](scripts/build_arm_model.py). Explained in [the physics model](../docs/physics-model.md).
- [`open_robolab/sim/scene.py`](open_robolab/sim/scene.py): joins the arm, a gripper and the desk with its objects into one MuJoCo model. The gripper and desk files are made by [`scripts/build_scene.py`](scripts/build_scene.py), and [`scripts/lift_object.py`](scripts/lift_object.py) lifts an object. Explained in [the simulated scene](../docs/simulated-scene.md).
- [`open_robolab/viewer.py`](open_robolab/viewer.py): shows the arm live in the web browser. Try it with `python -m open_robolab.viewer`. Explained in [the viewer](../docs/viewer.md).
- [`open_robolab/kinematics.py`](open_robolab/kinematics.py): converts joint angles to the gripper's pose and back. It checks joint limits, but not whether the arm touches the desk or itself.

From the repository root, with Python 3.10 or newer:

```
pip install -e "software[dev]"
pytest software
```
