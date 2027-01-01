# The simplified zigzag arm

**The owner chose this shape as the basis for the detailed parts** ([D-229](decisions.md)). It follows the fork arm, the earlier [simplified whole arm](simple-arm.md). The joints, link lengths, motors and gears are the same. **The sizes are a first design. The masses are estimated and the torques are calculated. Nothing has been printed, bought or measured.**

![The zigzag arm with a bent elbow from the motor side, from the slab side, seen through in a working pose, and taken apart at its connectors](images/zigzag-arm.png)

From left to right: from the motor side, from the slab side, seen through in a working pose, and taken apart at the connectors. Gearboxes are yellow-green, wires orange, plugs yellow and the connectors inside pink.

## How it differs from the fork arm

| | Fork arm | Zigzag arm |
|---|---|---|
| Upper arm | A fork that holds the shoulder and elbow on both sides | A flat, straight slab beside them, 28 mm thick, held on one side |
| Shoulder and elbow motors | On opposite sides, bare | Both on the left, under vented black covers |
| Elbow gearbox and motor | In the upper arm | **In the forearm, and they turn with it** |
| Width at the shoulder, with motor | 174 mm | 195 mm |
| Width at the elbow, with motor | 146 mm | 166 mm |
| Planned elbow range (J3) | -90° to +130° | ±135°, as in the [joint layout](joint-layout.md) |
| Printed rings that turn around the motors | 2 | none |
| Connectors | Middle of the upper arm, forearm, tool | Shoulder and elbow gearbox outputs, forearm, tool |
| Wrist bend servo (J5) | In the middle of the wrist | In one side of a fork, under a cover |
| Open wire loops | 1, at the wrist | none |

- **The gripper stays centered over the base.** The upper arm steps to the right, and the forearm steps back.
- **Each gearbox output carries a connector half** that sits 8 mm deep in the slab. Round caps on the outside cover the connector bolts.
- **A module added at the shoulder or elbow shifts the arm sideways** by its thickness, instead of making it longer.

## Colors and rings

The shells are white. The flat upper arm, the motor covers, the wrist fork in front of the forearm, the tool connector and the fingers are black. Nine red rings mark the joints, so that people and a camera can follow the arm's pose ([D-228](decisions.md)):

| Ring | Width | Groove depth | Wall left behind it, median |
|---|---|---|---|
| Base | 7 mm | 1.2 mm | 1.6 mm |
| Shoulder | 7 mm | 1.5 mm | 2.7 mm |
| Elbow, open where the forearm leaves the housing | 6 mm | 1.5 mm | 3.4 mm |
| Forearm, over the connector seam | 7 mm | 1.5 mm | 8 mm |
| Tool, over the connector seam | 6 mm | 1.2 mm | over 2 mm |
| Around both round caps of the upper arm | 3.2 mm | 1.2 mm | over 15 mm |
| Wrist bend, servo side | 3.5 mm | 1.0 mm | 1.2 mm |
| Wrist bend, free side | 3 mm | 0.8 mm | 7.7 mm |

- **Each ring is a separate red part** that lies flush in its groove. The forearm and tool rings are held when the connector is bolted together. The base and shoulder rings must be split to go on. The model has no gap for glue or a snap fit yet.
- **Plain rings look the same however far their joint has turned.** They show where a joint is, not its angle.
- **Whether the rings help a vision model is untested.** They have nearly the same red as the red block that the trained vision model picks up, and a model trained on pictures of the present arm needs new pictures.

## Wires

| Where | Wires | How they pass |
|---|---|---|
| J1 | 15 | Straight up through the middle of the turntable. They twist with the joint |
| J2 | 9 | A slack loop around the gearbox output, between the shoulder and the slab |
| Upper arm | 9 | Through the slab. A plug for each end sits behind a flat cover |
| J3 | 7 | The same kind of loop. **The elbow motor's four wires now cross the elbow** |
| Forearm | 3 | Through the connector and beside the J4 servo |
| J4 and J6 | 3 | Slack loops, as in the fork arm |
| J5 | 3 | Through a hollow pivot, along the joint's axis. They twist by up to 100° |

The loops were followed through each joint's full range and touch nothing. The least room is 1.7 mm at J2, 0.9 mm at J3, 1.3 mm at J4 and 0.1 mm at J6. The twists at J1 and J5 aren't modeled.

## Joint ranges

Checked in 1° steps, one joint at a time with the others straight. The parked, working, folded and reaching-out poses are also free. In 250 random poses, the arm hit itself only where its forearm, wrist or gripper reached down into the base or shoulder. **That is a sample, not a full search.**

| Joint | Planned range | Free in the model | Stopped by |
|---|---|---|---|
| J1 base | ±170° | all | |
| J2 shoulder | ±110° | ±122° | Forearm on the base |
| J3 elbow | ±135° | ±141° | Wrist fork on the shoulder |
| J4 forearm roll | ±170° | all | |
| J5 wrist bend | **±100°** | ±103° | Hand on the wrist fork |
| J6 tool roll | ±180° | all | |

The joint layout still has ±110° for J5, as with the fork arm ([D-223](decisions.md)).

## Weight and torque

The moving parts weigh an estimated 3.78 kg without the gripper, about the same as the fork arm. Largest torque to hold still in any pose, with 0.5 kg held 20 mm off center:

| Joint | Needed (N·m) | Available (N·m) | Ratio |
|---|---|---|---|
| J2 shoulder | 7.2 | 9.3 | **1.3** |
| J3 elbow | 3.0 | 6.6 | 2.2 |
| J4 and J5 | 1.05 | 1.96 | 1.9 |

The shoulder stays below the goal of 1.5, as with the fork arm.

## Open points

- **Sway:** with the load on one side, the two output bearings take a constant side moment of about 1.2 N·m at the shoulder and at the elbow with the arm straight up. Those bearings sit only 11 mm apart at the shoulder, so 0.05 mm of slack there would let the tool lean about 2 mm. The [test joint](test-joint.md) is also held on one side, and will show the real slack.
- **Stiffness of the slab** isn't calculated. The wires' opening and the seats for the connectors weaken it.
- **Connector bolts:** they are wider apart than the gearbox's output carrier, so the gearbox side needs an adapter between its six screws and the four connector bolts.
- **Thin walls behind rings:** 1.3 mm at the base and 1.2 mm in the wrist cover at the thinnest places that matter. Thicken them if a test print is weak.
- **Motor heat:** the covers hold heat in, which matters for PLA. Their vents aren't checked. The arm works without them.
- **Wrist servo:** one round end of the wrist cover is only about 1 mm thick. Measure a real servo first.
- **Desk space:** the base and its four feet fit the 200 mm square kept free in the [desk layout](desk-layout.md). When the arm turns, the shoulder motor's cover sweeps to 114 mm from the center, at 135 to 205 mm height.

## Change and rebuild it

All sizes are in [`zigzag_arm.json`](../hardware/simple-arm/zigzag/zigzag_arm.json). The checks, simulation model and viewer use the fork arm's scripts with `--zigzag` added. Run these from the repository's main folder, in this order:

1. `uv run --python 3.12 --with build123d==0.15.0 python hardware/simple-arm/zigzag/zigzag_arm_model.py`
2. `uv run --python 3.12 --with trimesh --with python-fcl --with numpy --with scipy --with rtree python hardware/simple-arm/check_simple_arm.py --zigzag`
3. `uv run --with trimesh --with mujoco --with numpy --with scipy python hardware/simple-arm/build_sim_model.py --zigzag`
4. `uv run --with mujoco --with numpy python hardware/simple-arm/check_sim_model.py --zigzag`
5. `uv run --with trimesh --with numpy --with scipy python hardware/simple-arm/viewer/build_viewer.py --zigzag`

To look at it, run `python -m http.server -d hardware/simple-arm/zigzag/viewer` and open <http://localhost:8000>.
