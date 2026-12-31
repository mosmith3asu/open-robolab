# Open RoboLab project spec

Confirmed by the project owner on December 24, 2026. The payload and the wrist motors were changed with their approval on December 30, 2026 ([D-190 and D-191](decisions.md)).

This spec records what limits the project and what the finished result looks like. It contains no design.

## Motivation

- **Purpose:** show what a low-cost, open desktop robot can do. When goals conflict, demo quality comes before breadth.
- **Audience:** robot learning teams and human-robot interaction teams, equally.
- **Users:** students and hobbyists who want a low-cost desktop robot, or only its simulation.
- **What sets it apart:** an original, low-cost, stepper-driven arm with interchangeable modules and a matching simulation. Existing open arms such as the SO-101 are the comparison point.

## Final outcome

The finished project supports five applications, each with its own demo of equal weight: teleoperation, vision-language-action (VLA) models, digital twin, agentic control, and classical sensing and control.

### Simulation release, about January 23, 2027

- A simulated arm with a lightweight viewer and full physics.
- Teleoperation by gamepad or keyboard.
- An open VLA model driving the simulated arm.

### Arm release, about March 23, 2027

- The real arm, two working grippers, and a small leader arm for teleoperation.
- The VLA demo on the real arm.
- The digital twin demo.
- A mock force sensor module that mounts between links, to show that the connector accepts one. It has no working electronics and is described as a mock-up everywhere.

### Later releases

- Agentic control and classical control demos.
- A 7th joint module.
- Working force sensing, leader-arm force feedback, and a browser demo, if wanted.

### What gets published

- Public repository, printable files, parts list and a tested build guide.
- One video for each demo and a project page.
- A paper or preprint. It follows the arm release by four to six weeks, so it does not hold up the March date.

## Demo requirements

| Demo | It is done when |
| --- | --- |
| Teleoperation | The leader arm drives the real arm and gripper, and the same software drives the simulated arm. Sessions can be recorded as training data. |
| VLA | An open model drives the arm from language commands, on video, in simulation and on hardware. No success rate is required, and the videos make no claim about one. |
| Digital twin | The simulated arm follows the real arm live, the real arm can follow the simulated one, and tagged tabletop objects appear in the simulation. |

## Constraints

### Arm

| Item | Requirement |
| --- | --- |
| Design | Original |
| Joints | 6 plus gripper. The connector must later accept a 7th. |
| Reach | About 500 mm. 400 mm is an acceptable fallback if 500 mm can't be met. |
| Payload | About 0.5 kg |
| Motors | NEMA-17 as the main motor. One NEMA-23 is allowed at the shoulder. Pancake or NEMA-14 steppers are allowed on smaller joints. Servo motors are allowed in the three wrist joints (J4 to J6) and in the end effectors. |
| Printing | Every printed part fits a 220 mm bed and prints in PLA |
| Footprint | Fits on a desk |

### Drivetrain

- Torque comes from gearing, so NEMA-17 stays the main motor. The shoulder may use a NEMA-23.
- Direct or geared drives are preferred over belts, to reduce parts cost. A belt needs a stated reason.
- Gears are 3D printed wherever feasible.
- A printed planetary gearbox is the starting candidate, because it is compact for its gear ratio. Other simple options stay open if they do better on slack, strength, size or cost.

### Wiring

- The wiring harness is one tidy, mostly self-contained bundle. It may run outside the arm to bypass the gearboxes, which keeps the joints simple.
- The harness splits at the module connectors, so a module can be swapped without rewiring the arm.
- Outside sections are clipped or covered, with enough slack for each joint's full range and nothing that can snag.

### Testbed system

- The testbed is the whole desk setup: arm, leader arm, cameras, task area, computer, power and emergency stop.
- **Budget:** about $670 for the whole testbed at single-unit prices, before shipping and tax, including the arm with one gripper, leader arm, cameras, lighting, mounts, power and emergency stop. The 3D printer, computer and monitor are not included, and the project does not source them.
- Its layout and module structure are set before the simulation is built.
- **Testbed diagram:** shows the full setup with dimensions, including camera positions.
- **Block diagram:** shows every hardware and software module with its scope, purpose, inputs and outputs.
- Software modules run without ROS 2. Each one that needs it can also run as a ROS 2 node.

### Modularity

- Links, grippers and add-on modules share one common mechanical and electrical connector.
- Modules are swapped with the power off, using common bolts and plugs. The user then edits a config file.
- Swapping under power and automatic detection are out of scope.

### Software

- Simulation installs with Python on Windows and Linux, and uses MuJoCo for physics.
- ROS 2 is an optional layer for Linux and the real arm.
- Every demo has a simulated version.
- The VLA must run on an 8 GB NVIDIA card. Larger training jobs can use rented GPUs.

### Safety

- A physical emergency stop, software limits on speed and joint range, and a defined behavior when power is lost.

### Licensing

- Apache 2.0 for code and CC BY 4.0 for designs and documentation.

## Schedule and priorities

- Simulation comes first, then hardware.
- If the arm release runs late, the date moves. The specs and demos stay.

## Paper

- **Claim:** an open, modular, low-cost arm with a matching simulation.
- **Evidence:** measured accuracy, payload and cost, plus demonstrated module swaps.
- A review of related papers comes before the claim is fixed.

## Risks

| Risk | Why it matters | Response |
| --- | --- | --- |
| Printed gears may have too much slack or wear, or may break at the shoulder | [Forte](https://arxiv.org/html/2507.15693v1), a similar arm, uses NEMA-23 at the shoulder and elbow, so our NEMA-17 elbow needs a higher gear ratio. At 500 mm, half a degree of slack at the shoulder moves the gripper about 4 mm. | Calculate joint loads, compare gearbox types, then test one printed shoulder gearbox before designing the full arm |
| Open VLA models rarely work on an arm they were not trained on | Both releases depend on this demo | Plan to fine-tune on a small set of demonstrations. In January these come from the simulation. |
| January scope is large for one month | The arm model, teleoperation and VLA all have to land | Build teleoperation first, so there is something to release if the VLA is late |
| An original arm in three months leaves room for one or two redesigns | Late faults move the March date | Test the shoulder joint before building the full arm |

## Left for later

- Go through the motors, sensors and parts already on hand, at the start of design.
- Split the testbed budget between the arm, leader arm, cameras and other hardware.
- Choose the VLA model, gearbox type for each joint, motor drivers, joint sensing and connector.
