# Open RoboLab

An open-source, low-cost desktop robotics testbed: an original 3D-printed 6-joint arm with interchangeable modules, a matching simulation, and demos that run with or without the hardware. Its main uses are teleoperation, vision-language-action (VLA) models and digital twins.

![The VLA model before and after the work on its jitter, side by side in the same two simulated scenes](docs/images/vla-side-by-side.gif)

*Left: a VLA model that I fine-tuned on my own demonstrations. Right: the model after my work on its jitter. The numbers come from 40 scenes that neither model saw in training. Of the two shown, scene 1007 was picked because the first model missed a grasp in it.*

**Status:** the arm works in simulation and does its first tasks with a fine-tuned VLA. Its jitter is down by about a fifth, and I am still working on it. The physical arm is being designed and isn't built yet.

## Fine-tuning a VLA on demonstrations

The arm follows a typed command, "put the red block on the yellow square" or "put the blue cylinder on the yellow square". The model sees two camera pictures and the positions of the joints and fingers. The whole path runs on one laptop:

1. **Demonstrate:** I steered the arm by keyboard through 48 numbered scenes, saved in [LeRobot](https://github.com/huggingface/lerobot) format. A [program checks](docs/session-check.md) each recording.
2. **Fine-tune:** I trained [SmolVLA](docs/vla-model.md), an open model with 450 million parameters, on them. [Training](docs/vla-training.md) took 1 hour 41 minutes on a laptop RTX 3080 with 8 GB.
3. **Run:** the model drives the arm through the [same interface](docs/robot-interface.md) that the real arm will use, inside its speed, joint and collision limits.

![Four moments of a task, from the scene camera and the wrist camera](docs/images/vla-tasks.png)

*The pictures the model gets: scene camera on top, wrist camera below. A script moves the arm in this example.*

### Results so far

| In 40 unseen scenes | First model | With joined answers | Trained again, with all four changes |
|---|---|---|---|
| Tasks finished | 37 | 37 | 38 |
| Missed grasps | 5 of 45 | 6 of 46 | 2 of 40 |
| Jitter, as jerk of the gripper | 35.7 m/s³ | 35.6 m/s³ | 28.2 m/s³ |
| Time per finished task | 9.9 s | 9.6 s | 5.7 s |

- **The new training cut the jitter by about a fifth,** and tasks take a little over half the time. A perfectly smooth demonstration gets 3.8 m/s³, so there is more to do.
- **Missed grasps fell from 5 to 2,** which is too few to be sure.
- **The success rates differ only within chance.** With 40 scenes, 38 finished means a true rate of probably 83% to 99%.

All of this is in simulation. The project uses the newest model in this table.

### Reducing the jitter

The first model trembled as it moved and sometimes closed the fingers beside the object. I tested [four changes](docs/vla-steadiness.md):

| Change | Result |
|---|---|
| **Joined answers:** each answer of the model continues the one before | Alone, almost no difference |
| **Smooth demonstrations:** 200 generated ones instead of the 48 by keyboard, which start and stop often | Tested together: a fifth less jitter, faster tasks |
| **Corrections:** 100 demonstrations that start slightly beside the object | As above |
| **Jerk penalty:** sudden changes count against the model in training | As above |

In the two scenes that still fail, the arm [comes down beside the object](docs/vla-steadiness.md#what-still-goes-wrong).

## Teleoperation

Steer the arm by keyboard or gamepad while a 3D view runs in the browser. This is also how the demonstrations are recorded. The gamepad hasn't been tried with a real one yet.

![The controls window beside the 3D view of the arm](docs/images/teleoperation.png)

## Hardware design

The arm is designed for a 500 mm reach and a 0.5 kg payload. The parts for the whole testbed are priced at about $618 new, partly estimated, before shipping and tax. The first piece is a full-size shoulder joint with a printed 36:1 planetary gearbox, to measure before the rest of the arm is designed. It is modeled and ready to print, and its firmware has only run in simulation.

![The simulated arm picks up a 0.75 kg weight from the desk](docs/images/lift-weight.gif)

*An earlier version of the simulated arm lifts 0.75 kg, moved by a script.*

| Shoulder test joint | Planned testbed |
|---|---|
| ![Exploded view of the shoulder test joint](docs/images/test-joint-exploded.png) | ![The planned desk with arm, leader arm, cameras and monitor](docs/images/testbed-overview.png) |

## Status and plans

| Stage | State |
|---|---|
| Simulated arm, desk, cameras and browser view | Done |
| Teleoperation, recording and playback | Done |
| VLA fine-tuned on demonstrations, in simulation | Works, jitter being reduced |
| Simulation release, with a trained model | Next |
| Printed shoulder joint | Designed, to be built and measured |
| Full arm and leader arm | Planned |
| Teleoperation, VLA and digital twin on the real arm, with a ROS 2 layer | Planned |
| Agentic control, classical control and a 7th joint | Later |

## Try it

You need Windows or Linux and Python 3.11 or newer. From the repository root:

```
pip install -e software
python -m open_robolab.teleoperation
```

The [install guide](software/README.md#install) has more detail. The [VLA demo](docs/vla-demo.md) also needs an NVIDIA graphics card and a model you train yourself, until one is released.

## Repository layout

| Folder | Contents |
|---|---|
| `software/` | Python package: simulation, control, teleoperation, demos |
| `firmware/` | Code that runs on the arm's control board |
| `hardware/` | CAD, print files, wiring and parts lists |
| `docs/` | [Spec](docs/spec.md), [decisions](docs/decisions.md), [glossary](docs/glossary.md) and guides |

To propose a change, read the [contributing guide](CONTRIBUTING.md).

## License

Code is under [Apache 2.0](LICENSE). Hardware designs and documentation are under [CC BY 4.0](LICENSE-DESIGNS).
