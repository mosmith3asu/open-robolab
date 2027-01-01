# The simplified whole arm

A 3D model of the whole [$300 arm](low-cost-arm.md) in its real outer shape, with its wires. It shows how the links fit together before each one is designed in detail. **The sizes are a first design. The masses are estimated and the torques are calculated. Nothing has been printed, bought or measured.**

![The slim arm from the front and from the back, seen through in a working pose, and taken apart at its connectors](images/simple-arm.png)

From left to right: from the front, from the back, seen through in a working pose, and taken apart at the three [connectors](glossary.md) (red). Motors and servos are dark, gearboxes are yellow-green, wires are orange.

This is the second shape. The first enclosed the motors and was 208 mm wide at the shoulder. The owner chose this slimmer one ([D-225](decisions.md)). **It has since been replaced by [the zigzag arm](zigzag-arm.md)**, with both big motors on one side, as the basis for the detailed parts ([D-229](decisions.md)). This page stays for the shared scripts and for comparison.

## What it is for

- **Limits for the detailed design.** The housings, motors, bolt faces, wire paths and joint heights show how much room each detailed part has.
- **Simulation and pictures.** It comes with its own simulation model, separate from the one that the demos and the trained VLA use.

## How the arm is built up

| Part | Shape |
|---|---|
| Base | Round, 190 mm across and 72 mm high, with J1's motor inside and room for the drivers |
| Turning base | A round plate, 150 mm across, that narrows and then carries the shoulder housing |
| Shoulder housing | As wide as the gearbox, 106 mm. The motor sits outside on the left |
| Upper arm | A **fork**: it holds the shoulder housing on both sides, 134 mm wide. It narrows to 109 mm at the connector |
| Elbow housing | As wide as its gearbox, 86 mm. The motor sits outside on the right, opposite the shoulder's |
| Forearm | A second fork, 110 mm wide. It narrows to the wrist's 80 mm |
| Wrist | Three servos: forearm roll (J4), wrist bend (J5) and tool roll (J6) |
| Gripper | A placeholder with one servo and two sliding fingers |

- **With motors and wire covers,** the arm is 174 mm wide at the shoulder and 146 mm at the elbow.
- **Each fork turns on two supports:** the gearbox output on one side, and a printed ring around the motor on the other. The ring is 90 mm across at the shoulder and 68 mm at the elbow. Its friction and slack are unknown.
- **The motors are open to the air,** which cools them better than a closed housing. They can also be touched and bumped.
- **The 63 mm connector sits in the middle of the upper arm, in the forearm and at the tool.** In the arm, a rim around it fills the link's outline. The connector's four bolts are meant to carry the load, and the rim only covers.
- **The neck below the elbow is hollowed at the front** so that the forearm can fold in. A cover at its back opens to reach the connector's bolts and the wires.

## Wires

One bundle runs from the drivers in the base to the gripper, inside the links. The wire counts are planned: four for each motor, two for each home switch, and three for the servos.

| Where | Wires | How they pass |
|---|---|---|
| J1 | 15 | Straight up through the middle of the turntable. They twist with the joint |
| Turning base | 15 | Under the gearbox to the motor side. The shoulder motor and its switch connect here |
| J2 | 9 | A slack loop in a round cover around the motor |
| Upper arm | 9 | Through the fork, then a plug in the middle of the connector |
| Neck | 9 | Under the elbow gearbox to the motor side. The elbow motor and its switch connect here |
| J3 | 3 | A slack loop in a smaller cover around the motor |
| Forearm | 3 | Through the fork, a plug, then beside the J4 servo |
| J4 | 3 | A slack loop under the forearm roll |
| J5 | 3 | **The only open part:** a 59 mm loop beside the wrist |
| J6 | 3 | A slack loop in a groove under the tool connector |

- **How a slack loop works:** a flat cable lies on the inside wall of a round space, turns around once and lies back on the outside wall. When the joint turns, only the turning point moves, so the cable isn't pulled or wound up.
- **The elbow motor's wires never cross the elbow,** because the motor sits on the upper arm.
- **The loops were followed through each joint's full range** and touch nothing. J4 and J6 have only 0.1 to 0.3 mm to spare, so they need thin, flexible cable. J1's twist isn't modeled.
- **The plugs are blocks for now.** The one in the upper arm needs nine contacts, more than the four of the planned [common plug](connector-requirements.md). This has to be settled in the connector design.

## What is simplified

- The shoulder gearbox is the outer shell of the [test joint](test-joint.md), without gears. The arm's housing replaces the test joint's stand.
- The elbow gearbox is that shell scaled to 80%, an assumption.
- J1's gears, small screws, drivers, home switches and print details are left out. Wire bundles are drawn as round tubes with estimated thickness.

## Joint ranges

Checked in 1° steps, one joint at a time with the others straight. The parked, working, folded and reaching-out poses are also free. **Other combinations are not checked.**

| Joint | Planned range | Free in the model | Stopped by |
|---|---|---|---|
| J1 base | ±170° | all | |
| J2 shoulder | ±110° | -116° to +117° | Upper arm on the turning base |
| J3 elbow | **-90° to +130°** | -102° to +132° | Forearm on the elbow housing |
| J4 forearm roll | ±170° | all | |
| J5 wrist bend | **±100°** | ±108° | The two wrist servos |
| J6 tool roll | ±180° | all | |

- **The bold ranges are smaller than in the [joint layout](joint-layout.md),** which still has the old ones. The change is proposed, not made there.
- **What it costs:** with the gripper pointing straight down near the desk, the arm can pick up from 148 mm to 349 mm from its center. With an elbow that bends to 135°, that began at 134 mm. This comes from an earlier 2D check with plain shapes.
- **J3 forward has only 2° to spare.** Printed parts need more, so the detailed design has to gain some room there.

## Weight and torque

Masses come from the model's volumes, with our guesses for wall thickness and gears.

| Moving part | Estimated mass (kg) |
|---|---|
| Turning base with shoulder gearbox and motor | 1.87 |
| Upper arm with elbow housing, gearbox and motor | 1.33 |
| Forearm | 0.32 |
| Wrist | 0.23 |
| Gripper | 0.19 |

Largest torque to hold still in any pose, with 0.5 kg held 20 mm off center, against the most the motor can give with an [A4988 at 1.5 A](decisions.md) or a servo:

| Joint | Needed (N·m) | Available (N·m) | Ratio |
|---|---|---|---|
| J2 shoulder | 7.0 | 9.3 | **1.3** |
| J3 elbow | 2.9 | 6.6 | 2.3 |
| J4 and J5 | 1.05 | 1.96 | 1.9 |
| J6 | 0.1 | 1.96 | far above 2 |

- **The shoulder is below the goal of 1.5, even without moving.** It is the same open point as in [D-203](decisions.md): the test joint decides if the shoulder needs a larger driver.
- **The slim shape hardly changes this.** It is about 0.1 kg lighter than the first shape, because the motors and gearboxes weigh most.
- **Friction in the motor rings and stiffness of the cables are not included.**

## Open points

- **Motor rings:** print one ring and its fork side first, and check how freely it turns.
- **Servo sizes:** the J5 and J6 servos pass each other with about 1 mm to spare, and we assumed that the shaft sits 10 mm from the servo's end. Measure a real servo before designing the wrist.
- **Desk space:** the base fits the 200 mm square kept free in the [desk layout](desk-layout.md). When the arm turns, the shoulder motor sweeps to 111 mm from the center, above about 140 mm height.
- **Bed size:** every printed part fits a 220 mm bed, but how each one splits and prints is not designed.

## Change and rebuild it

All sizes are in [`simple_arm.json`](../hardware/simple-arm/simple_arm.json). Joint heights come from the joint layout and the shoulder gearbox from the test joint, so a change there is picked up at the next rebuild. The commands need [uv](https://docs.astral.sh/uv/). Run them from the repository's main folder, in this order:

1. Build the 3D model, which takes about two minutes. This also writes `simple_arm.step` for CAD programs:
   `uv run --python 3.12 --with build123d==0.15.0 python hardware/simple-arm/simple_arm_model.py`
2. Check the joint ranges and the wires:
   `uv run --python 3.12 --with trimesh --with python-fcl --with numpy --with scipy --with rtree python hardware/simple-arm/check_simple_arm.py`
3. Build the simulation model:
   `uv run --with trimesh --with mujoco --with numpy --with scipy python hardware/simple-arm/build_sim_model.py`
4. Check it with the project's desk and gripper. Add `--show` to open it in a window and drag the joints:
   `uv run --with mujoco --with numpy python hardware/simple-arm/check_sim_model.py`
5. Refresh the browser viewer:
   `uv run --with trimesh --with numpy --with scipy python hardware/simple-arm/viewer/build_viewer.py`

To look at the arm, run `python -m http.server -d hardware/simple-arm/viewer` and open <http://localhost:8000>. It needs internet access for its 3D library.

**The simulation model uses the simulated [gripper](simulated-scene.md#gripper) that the demos already have,** not this model's placeholder. It shows no wires.
