# The simplified whole arm

A 3D model of the whole [$300 arm](low-cost-arm.md) in its real outer shape. It shows how the links fit together before each one is designed in detail. **The sizes are a first design. The masses are estimated and the torques are calculated. Nothing has been printed, bought or measured.**

![The simplified arm straight up, folded, seen through and taken apart at its connectors](images/simple-arm.png)

From left to right: straight up, working pose, seen through, and taken apart at the three [connectors](glossary.md) (red). Motors and servos are dark, gearboxes are yellow-green.

## What it is for

- **Limits for the detailed design.** The housings, motors, bolt faces and joint heights show how much room each detailed part has.
- **Simulation and pictures.** It comes with its own simulation model, separate from the one that the demos and the trained VLA use.

## How the arm is built up

| Part | Shape |
|---|---|
| Base | Square, 184 × 180 × 72 mm, with J1's motor inside and room for the drivers |
| Turning base | A narrow waist that carries the shoulder housing, a barrel 180 mm wide |
| Upper arm | A **fork**: it holds the shoulder housing on both sides. It narrows from 208 mm to the elbow's 148 mm |
| Elbow housing | A smaller barrel, 146 mm wide, on a neck. The neck is hollowed at the front so that the forearm can fold in |
| Forearm | A second fork. It narrows from 172 mm to the wrist's 80 mm |
| Wrist | Three servos: forearm roll (J4), wrist bend (J5) and tool roll (J6) |
| Gripper | A placeholder with one servo and two sliding fingers |

- **Forks** support each joint on both sides, so the bearing isn't bent by a load hanging from one side.
- **The 63 mm connector sits in the middle of the upper arm, in the forearm and at the tool.** In the arm, a rim around it fills the link's outline, so the faces that meet are as wide as the next joint. The connector's four bolts are meant to carry the load, and the rim only covers.
- **Vents** sit at each motor and in the round end caps. Whether they cool enough for [PLA](decisions.md) is not calculated.

## What is simplified

- The shoulder gearbox is the outer shell of the [test joint](test-joint.md), without gears.
- The elbow gearbox is that shell scaled to 80%, an assumption.
- J1's gears are plain discs. Bearings, wires, plugs, screws (except the connector's holes), drivers and print details are left out.

## Joint ranges

Checked in 1° steps, one joint at a time with the others straight. The parked, working, folded and reaching-out poses are also free. **Other combinations are not checked.**

| Joint | Planned range | Free in the model | Stopped by |
|---|---|---|---|
| J1 base | ±170° | all | |
| J2 shoulder | ±110° | -111° to +115° | Upper arm on the turning base |
| J3 elbow | **-90° to +130°** | -95° to +131° | Forearm on the elbow housing |
| J4 forearm roll | ±170° | all | |
| J5 wrist bend | **±100°** | ±108° | The two wrist servos |
| J6 tool roll | ±180° | all | |

- **The bold ranges are smaller than in the [joint layout](joint-layout.md),** which still has the old ones. The change is proposed, not made there.
- **What it costs:** with the gripper pointing straight down near the desk, the arm can pick up from 148 mm to 349 mm from its center. With an elbow that bends to 135°, that began at 134 mm. This comes from the earlier 2D check with plain shapes.
- **J2 backward and J3 forward have only 1° to spare.** Printed parts need more, so the detailed design has to gain some room there.

## Weight and torque

Masses come from the model's volumes, with our guesses for wall thickness and gears.

| Moving part | Estimated mass (kg) |
|---|---|
| Turning base with shoulder gearbox and motor | 1.88 |
| Upper arm with elbow housing, gearbox and motor | 1.44 |
| Forearm | 0.33 |
| Wrist | 0.22 |
| Gripper | 0.18 |

Largest torque to hold still in any pose, with 0.5 kg held 20 mm off center, against the most the motor can give with an [A4988 at 1.5 A](decisions.md) or a servo:

| Joint | Needed (N·m) | Available (N·m) | Ratio |
|---|---|---|---|
| J2 shoulder | 7.0 | 9.3 | **1.3** |
| J3 elbow | 2.9 | 6.6 | 2.3 |
| J4 and J5 | 1.05 | 1.96 | 1.9 |
| J6 | 0.1 | 1.96 | far above 2 |

**The shoulder is below the goal of 1.5, even without moving.** It is the same open point as in [D-203](decisions.md): the test joint decides if the shoulder needs a larger driver.

## Open points

- **Servo sizes:** the J5 and J6 servos pass each other with about 1 mm to spare, and we assumed that the shaft sits 10 mm from the servo's end. Measure a real servo before designing the wrist.
- **Width:** the upper arm is 208 mm wide. When the arm turns, its shoulder sweeps a little beyond the 200 mm square kept free for the base in the [desk layout](desk-layout.md), above about 136 mm height.
- **Bed size:** every printed part fits a 220 mm bed, but how each one splits and prints is not designed.

## Change and rebuild it

All sizes are in [`simple_arm.json`](../hardware/simple-arm/simple_arm.json). Joint heights come from the joint layout and the shoulder gearbox from the test joint, so a change there is picked up at the next rebuild. The commands need [uv](https://docs.astral.sh/uv/). Run them from the repository's main folder, in this order:

1. Build the 3D model. This also writes `simple_arm.step` for CAD programs:
   `uv run --python 3.12 --with build123d==0.15.0 python hardware/simple-arm/simple_arm_model.py`
2. Check the joint ranges, which takes about a minute:
   `uv run --python 3.12 --with trimesh --with python-fcl --with numpy --with scipy python hardware/simple-arm/check_simple_arm.py`
3. Build the simulation model:
   `uv run --with trimesh --with mujoco --with numpy --with scipy python hardware/simple-arm/build_sim_model.py`
4. Check it with the project's desk and gripper. Add `--show` to open it in a window and drag the joints:
   `uv run --with mujoco --with numpy python hardware/simple-arm/check_sim_model.py`
5. Refresh the browser viewer:
   `uv run --with trimesh --with numpy --with scipy python hardware/simple-arm/viewer/build_viewer.py`

To look at the arm, run `python -m http.server -d hardware/simple-arm/viewer` and open <http://localhost:8000>. It needs internet access for its 3D library.

**The simulation model uses the simulated [gripper](simulated-scene.md#gripper) that the demos already have,** not this model's placeholder.
