# Software

Python package for the simulation, control, teleoperation and demos.

- [`open_robolab/sim/arm.xml`](open_robolab/sim/arm.xml): the arm's MuJoCo model, made by [`scripts/build_arm_model.py`](scripts/build_arm_model.py). Explained in [the physics model](../docs/physics-model.md).
- [`open_robolab/kinematics.py`](open_robolab/kinematics.py): converts joint angles to the gripper's pose and back. It checks joint limits, but not whether the arm touches the desk or itself.
