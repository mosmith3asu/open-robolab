# Open RoboLab

An open-source, low-cost desktop robotics testbed: an original 3D-printed 6-joint arm with interchangeable modules, a matching simulation, and demos that run with or without the hardware. Its main uses are teleoperation, vision-language-action (VLA) models and digital twins.

![The simulated arm picks up a 0.75 kg weight from the desk](docs/images/lift-weight.gif)

*The arm lifts its full 0.75 kg payload in the MuJoCo simulation. A script moves it here.*

**Status:** the simulation works, including a VLA model trained on demonstrations recorded in it. The physical arm is being designed and isn't built yet.

## VLA: from demonstrations to a trained model

The arm follows a typed command, such as "put the blue cylinder on the yellow square", using two camera pictures and the positions of its joints and fingers. The whole path runs on one laptop:

1. **Record:** a person steered the arm by keyboard through 48 numbered scenes, saved in [LeRobot](https://github.com/huggingface/lerobot) format. A [program checks](docs/session-check.md) each recording.
2. **Train:** [SmolVLA](docs/vla-model.md), an open model with 450 million parameters, was [fine-tuned](docs/vla-training.md) in 1 hour 41 minutes on a laptop RTX 3080 with 8 GB.
3. **Run:** the model drives the arm through the [same interface](docs/robot-interface.md) that the real arm will use, inside its speed, joint and collision limits.

![Four moments of a task, from the scene camera and the wrist camera](docs/images/vla-tasks.png)

*The pictures the model gets: scene camera on top, wrist camera below. A script moves the arm in this example.*

**First result:** the model finished all four unseen scenes tried. That is too few for a success rate, and in further use it trembled and sometimes missed the object.

**In progress:** [four changes](docs/vla-steadiness.md) for steadier motion and better grasps, and a test over 40 unseen scenes that measures success, missed grasps and jitter. They are built, but the new model isn't trained yet.

## Teleoperation

Steer the arm by keyboard or gamepad while a 3D view runs in the browser. This is also how the demonstrations are recorded. The gamepad hasn't been tried with a real one yet.

![The controls window beside the 3D view of the arm](docs/images/teleoperation.png)

## Hardware design

The goal is a 500 mm reach, a 0.75 kg payload and about $670 for the whole testbed. The first piece is a full-size shoulder joint with a printed 36:1 planetary gearbox, to measure before the rest of the arm is designed. It is modeled and ready to print, and its firmware has only run in simulation.

| Shoulder test joint | Planned testbed |
|---|---|
| ![Exploded view of the shoulder test joint](docs/images/test-joint-exploded.png) | ![The planned desk with arm, leader arm, cameras and monitor](docs/images/testbed-overview.png) |

## Status and plans

| Stage | State |
|---|---|
| Simulated arm, desk, cameras and browser view | Done |
| Teleoperation, recording and playback | Done |
| VLA in simulation | Works, being improved |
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
