# Hardware

CAD sources, print files, wiring and parts lists.

- [`joint-layout/`](joint-layout/): the arm's lengths and joint limits, and the script that checks them. Explained in [the joint layout](../docs/joint-layout.md).
- [`joint-loads/`](joint-loads/): the masses and motion assumed for the arm, and the script that calculates each joint's torque and speed. Explained in [the joint loads](../docs/joint-loads.md).
- [`gearbox-comparison/`](gearbox-comparison/): the script that checks gearbox types for strength, size and ratio. Explained in [the gearbox comparison](../docs/gearbox-comparison.md).
- [`motor-choice/`](motor-choice/): the motor and gear ratio chosen for each joint, and the script that checks them. Explained in [motors and gearing](../docs/motor-choice.md).
- [`driver-choice/`](driver-choice/): the proposed motor drivers, control board and home switches, and the script that checks them. Explained in [motor drivers and joint sensing](../docs/driver-choice.md).
- [`connector/`](connector/): the inputs and script behind the common connector's requirements. Explained in [the connector requirements](../docs/connector-requirements.md).
- [`gripper/`](gripper/): the first gripper's sizes and strength, assumed until it is designed. Explained in [the simulated scene](../docs/simulated-scene.md#gripper).
- [`desk-layout/`](desk-layout/): where the arm, task area, leader arm and other items sit on the desk, and the script that checks them. Explained in [the desk layout](../docs/desk-layout.md).
- [`cameras/`](cameras/): where the cameras go, and the script that checks what they see. Explained in [the cameras](../docs/cameras.md).
- [`supporting-hardware/`](supporting-hardware/): the supporting hardware's sizes and positions, the budget, and the script that checks them. Explained in [supporting hardware](../docs/supporting-hardware.md).
- [`testbed-diagram/`](testbed-diagram/): the script that draws the full testbed from the files above. Shown in [the testbed diagram](../docs/testbed.md).
- [`test-joint/`](test-joint/): the single shoulder joint to be tested first: its sizes, 3D model, print files and the scripts that check them. Explained in [the shoulder test joint](../docs/test-joint.md).
- [`bench-supply/`](bench-supply/): the wiring of the test joint's 24 V supply as data, and the script that checks and draws it. Explained in [the bench supply](../docs/bench-supply.md).
- [`simple-arm/`](simple-arm/): the whole arm in its outer shape, with its sizes, 3D model, viewer, simulation model and checks. Explained in [the simplified whole arm](../docs/simple-arm.md). Its `zigzag/` folder holds the chosen shape, [the zigzag arm](../docs/zigzag-arm.md), which the detailed parts start from.
- [`cycloidal-gearbox/`](cycloidal-gearbox/): a proposed cycloidal gearbox for the same joint, and the script that compares it with the planetary one. Explained in [the cycloidal gearbox](../docs/cycloidal-gearbox.md).
- [`gearing-alternatives/`](gearing-alternatives/): split-ring, stepped-planet and rope drives sized for the joints, and the script that compares them with the planned gearing. Explained in [other printed gearing](../docs/gearing-alternatives.md).
- [`arm-parts/`](arm-parts/): every part of the arm with its price, and the scripts that add them up and check the cost-saving ideas. Explained in [the cost review](../docs/cost-review.md). `low_cost_arm.csv` prices the chosen [$300 arm](../docs/low-cost-arm.md).
