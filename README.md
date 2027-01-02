# Open RoboLab

An open-source, low-cost desktop robotics testbed: an original 3D-printed 6-joint arm with interchangeable modules, a matching simulation, and demos that run with or without the hardware. Its main uses are teleoperation, vision-language-action (VLA) models and digital twins.

![The VLA model before and after the work on its jitter, side by side in the same two simulated scenes inside the pegboard enclosure](docs/images/vla-side-by-side.gif)

*Left: a VLA model that I fine-tuned on my own 48 demonstrations. Right: the present model, after my work on its jitter. The numbers come from 40 scenes that neither model saw in training. Of the two shown, scene 1021 was picked because the first model failed in it: it takes the block instead of the cylinder.*

**Status:** in simulation, the arm follows typed commands with a fine-tuned VLA. It finished all 40 unseen test scenes, with a fifth less jitter than the first version. The [trained model](https://huggingface.co/mosmith3/open-robolab-smolvla) is public. The physical arm is being designed and isn't built yet.

**Watch the [demo video](https://youtu.be/M4iC0jjBtzQ)** (2 minutes): steering the arm, typed commands, and the work on the jitter.

<a href="https://youtu.be/M4iC0jjBtzQ"><img src="docs/images/demo-video.jpg" alt="Demo video on YouTube: I type it, the arm does it" width="480"></a>

## Fine-tuning a VLA on demonstrations

The arm follows a typed command, "put the green block on the yellow square" or "put the blue cylinder on the yellow square". The model sees two camera pictures and the positions of the joints and fingers. The whole path runs on one laptop:

1. **Demonstrate:** I steered the arm by keyboard through 48 numbered scenes, saved in [LeRobot](https://github.com/huggingface/lerobot) format. A [program checks](docs/session-check.md) each recording. For the present model, a script made 300 smoother demonstrations.
2. **Fine-tune:** I trained [SmolVLA](docs/vla-model.md), an open model with 450 million parameters, once on each set. The first [training](docs/vla-training.md) took 1 hour 41 minutes on a laptop RTX 3080 with 8 GB.
3. **Run:** the model drives the arm through the [same interface](docs/robot-interface.md) that the real arm will use, inside its speed, joint and collision limits.

![Four moments of a task, from the scene camera and the wrist camera](docs/images/vla-tasks.png)

*The pictures the model gets: scene camera on top, wrist camera below. A script moves the arm in this example.*

### Results so far

| In 40 unseen scenes | First model, my 48 demonstrations | The same, with joined answers | Present model, 300 automatic ones and all four changes |
|---|---|---|---|
| Tasks finished | 35 | 38 | 40 |
| Missed grasps | 8 of 44 | 6 of 44 | 0 of 40 |
| Jitter, as jerk of the gripper | 35.4 m/s³ | 35.9 m/s³ | 28.1 m/s³ |
| Time per finished task | 9.9 s | 9.7 s | 5.7 s |

- **The new training cut the jitter by a fifth,** and tasks take a little over half the time. A perfectly smooth demonstration gets 3.8 m/s³, so there is more to do.
- **It finished all 40 scenes.** That means a true success rate of probably 91% or more. The lead over the first model could still be chance (p = 0.06).
- **The first model sometimes took the wrong object,** in 2 of 40 scenes. The new one never did.

All of this is in simulation, with the [arm as designed](docs/physics-model.md). Both models were trained for it, the first one on my demonstrations [repeated on the new arm](docs/redraw.md). An [earlier arm](docs/vla-steadiness.md#with-the-first-arm) gave a similar drop in jitter.

### Reducing the jitter

The first model trembled as it moved and sometimes closed the fingers beside the object. I tested [four changes](docs/vla-steadiness.md):

| Change | Result |
|---|---|
| **Joined answers:** each answer of the model continues the one before | Alone, almost no difference |
| **Smooth demonstrations:** 200 generated ones instead of the 48 by keyboard, which start and stop often | Tested together: a fifth less jitter, faster tasks |
| **Corrections:** 100 demonstrations that start slightly beside the object | As above |
| **Jerk penalty:** sudden changes count against the model in training | As above |

## Teleoperation

Steer the arm by keyboard or gamepad while a 3D view runs in the browser. This is also how the demonstrations are recorded. The gamepad hasn't been tried with a real one yet.

![The controls window beside the 3D view of the arm](docs/images/teleoperation.png)

## Hardware design

The arm is designed for a 500 mm reach and a 0.5 kg payload. The parts for the whole testbed are priced at about $618 new, partly estimated, before shipping and tax. The first piece is a full-size shoulder joint with a printed 36:1 planetary gearbox, to measure before the rest of the arm is designed. It is modeled and ready to print, and its firmware has only run in simulation.

![The simulated arm picks up a weight inside the pegboard walls](docs/images/lift-weight.gif)

*The arm lifts 0.5 kg in simulation, moved by a script.*

| Shoulder test joint | Planned testbed |
|---|---|
| ![Exploded view of the shoulder test joint](docs/images/test-joint-exploded.png) | ![The planned desk with arm, leader arm, cameras and monitor](docs/images/testbed-overview.png) |

## Status and plans

| Stage | State |
|---|---|
| Simulated arm, desk, cameras and browser view | Done |
| Teleoperation, recording and playback | Done |
| VLA fine-tuned on demonstrations, in simulation | Done, [model](https://huggingface.co/mosmith3/open-robolab-smolvla) public, jitter still to improve |
| First numbered release of the simulation | Next |
| Printed shoulder joint | Designed, to be built and measured |
| Full arm and leader arm | Planned |
| Teleoperation, VLA and digital twin on the real arm, with a ROS 2 layer | Planned |
| Agentic control, classical control and a 7th joint | Later |

## Try it

Follow the [quick start](docs/quick-start.md). It goes from an empty Windows or Linux computer to both demos: steering the arm yourself, and typing a command for the trained VLA model.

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
