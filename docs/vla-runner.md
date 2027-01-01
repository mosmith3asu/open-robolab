# VLA runner

Lets the [VLA](glossary.md) move the arm: the model gets the two camera pictures, where the arm is and a typed command, and its answers become [motion targets](motion-control.md#targets). It is module S13 of the [modules](modules.md).

## Result

- **SmolVLA moves the simulated arm.** The [chosen model](vla-model.md), as published, ran on a cloud computer without a graphics card and moved the arm around the task area.
- **As published, it can't do a task.** Tuned on 48 recordings, it [did both tasks](vla-training.md#result) in the four scenes tried.
- **The arm stays safe whatever the model says.** All limits and the [collision check](collision-check.md) of motion control hold. This was tested with a model that answers at random.
- **A slow model works too.** The arm then stands still while the model thinks.

To type commands one after another, use the [VLA demo](vla-demo.md). This page is about the part behind it.

## Try it

After [installing the package](../software/README.md#install), add the parts for the VLA. This needs Python 3.12 to 3.14 and about 6 GB on Linux. It includes what [recording](recording.md#install) needs.

```
pip install -e "software[vla]"
python -m open_robolab.vla_runner
```

The first start downloads the model, about 0.9 GB. Loading then took about 20 s on the cloud computer. The arm appears in the browser. Press Ctrl+C in the terminal to stop.

| Option | Meaning |
|---|---|
| `--model FOLDER` | Your tuned model: the `pretrained_model` folder that the [training](vla-training.md) saved |
| `--scene 1001` | Another [numbered scene](vla-tasks.md#scenes), which also sets the command |
| `--task "..."` | Another command. A tuned model needs it [exactly as recorded](vla-model.md#limits) |
| `--device cpu` | Don't use the graphics card. Without this, it is used if PyTorch finds one |
| `--number-format float16` | How to store numbers: `float32` or `float16`. Which is best for your card shows the [graphics card check](vla-check.md) |
| `--steps 5` | Fewer steps per answer, which is faster. SmolVLA's own number is 10 |
| `--rows-used 10` | How much of each answer to follow, in 1/30 s. The default is 15 |
| `--separate-answers` | Let each answer start afresh, as before 2026-12-30. Only useful [to compare](vla-steadiness.md) |
| `--seconds 60`, `--no-browser`, `--settings` | As in the [teleoperation demo](teleoperation.md#other-options) |

**On Windows,** pip installs a PyTorch that can't use the graphics card. Install the NVIDIA version first, with the [command in the quick start](quick-start.md#4-let-the-trained-model-do-it).

At the end it prints how long an answer took and whether the arm had to wait. If something blocks the arm, the program ends and says so.

## Without a graphics card

The model leaves at least one processor core free. Otherwise, a browser that draws the 3D view on the same processor can stop it almost completely: PyTorch's threads wait for each other, so one thread without a core holds up the rest. To set the number yourself, use the environment variable `OMP_NUM_THREADS`.

| Threads, on a cloud computer with 4 cores | Answers in 110 s, 3D view open | Time of the last answer |
|---|---|---|
| 4, PyTorch's choice | 0 | |
| 3, used now | 7 | 8.9 s |
| 2 | 8 | 8.1 s |

Measured once each on 2027-01-01, loading included, with the browser drawing without any graphics hardware. Most computers have at least a small graphics unit that does this, which we haven't measured.

**It can still be slow.** On GitHub's virtual machines, an answer took 2.4 s without a browser, 11 to 12 s with it, and 34 s on Windows with it minimized. That Windows run used one thread, and the same kind of machine now gets two. On one of them, which has an older processor, no answer came within 110 s with the 3D view open, whatever the number of threads. Minimize the browser if that happens.

## How it works

1. **Look.** In one update of the arm's loop, it notes the joint angles, the finger opening and where everything is.
2. **Think.** A second program draws the pictures and runs the model, so the arm's loop keeps its 200 updates per second.
3. **Move.** An answer has 50 rows, 1/30 s apart, each with 6 joint angles and the finger opening. They go to motion control as steered targets.

When the next look happens depends on how fast the model is:

| Model | What happens |
|---|---|
| **Quick**, under about 1 s per answer | The arm keeps moving. It looks again after 15 rows, and the answer continues from the moment of that look, so the rows that passed while thinking are skipped. The change from one answer to the next is blended over 0.1 s. With SmolVLA, each answer is also [joined](vla-steadiness.md#1-joined-answers) to the one before |
| **Slow** | The arm follows 15 rows, stands still, looks, and waits for the answer. Nothing is skipped, because the arm is still where the model saw it |

The runner chooses by the time of the last answer.

## What it does when something goes wrong

| Problem | Reaction |
|---|---|
| An answer comes too late to be useful | It is dropped. The arm stands still and the model looks again |
| A joint angle or opening beyond its range | It is cut to the end of the range |
| An answer with invalid numbers, a crash, or no answer for 60 s | The arm holds, and `failure` says why |
| The scene is reset, or the arm was stopped | Everything from before is forgotten. After `resume`, the model looks again |
| Someone else steers the arm | The model waits until they stop |
| A model for another arm or other cameras | Refused with a reason |

**Something in the way may only slow the arm.** The model starts each answer from where the arm really is, so its targets may stay too close to the arm for motion control to call it blocked. Then the arm keeps pushing lightly and reports that a joint can't keep up.

## Use it in code

```python
import time

from open_robolab.motion_control import MotionControl
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import TASK_DESK
from open_robolab.tasks import task_scene
from open_robolab.vla_runner import VlaRunner

settings, scene = load_settings(), task_scene(1000)
with PhysicsArm(settings.arm_description(), desk=TASK_DESK) as arm:
    make_ready(arm)
    arm.place_objects(scene.poses())
    with MotionControl(arm, settings) as motion, VlaRunner(arm, motion, settings, SimulatedCameras(arm)) as vla:
        motion.reset(arm.reset_scene)
        vla.start(scene.command)
        time.sleep(20)
        print(vla.answers, "answers", vla.failure)
```

- **`VlaRunner(...)` loads the model** and returns when it is ready. It takes the same choices as the options above, such as `number_format="float16"`.
- **`wait=False`** makes it return at once, while the model still loads. `ready` says when it is loaded.
- **`start(task)`** begins or changes the task, and **`stop()`** ends it.
- **A real arm** works the same way, with [real cameras](recording.md#cameras) in place of `SimulatedCameras`. No real arm or camera was tried.

## How it was checked

```
pytest software/tests/test_vla_runner.py
```

On 2026-12-25 on Linux, on a cloud computer with 4 processor cores and no graphics card, with Python 3.13, LeRobot 0.7.1 and MuJoCo 4.2.0:

- **The published SmolVLA, in real time with physics and both cameras:** in 45 s it gave 15 answers, about 2.1 s each, and the grasp point moved along 0.9 m. Every command was inside the joint ranges and speeds, the fastest point of the arm reached 0.245 of the allowed 0.25 m/s, and the arm touched neither the desk nor itself. In a second run of 25 s, the arm's loop made 199.9 updates per second.
- **A stand-in model that answers at random,** quick and slow, with and without physics, for 20 simulated seconds each: no limit broken and nothing touched. These runs had no objects on the desk.
- **Quick and slow answers, a late one, a crash, a hang, a reset, a blocked arm and a person steering,** also with a stand-in model.
- **A model saved by LeRobot's own training,** after a single training step on one short recording, loads and answers.

On 2026-12-28 a person ran it on a Linux laptop with an RTX 3080 and saw the arm move smoothly. The model wasn't tuned. On 2026-12-29 the same laptop ran the [tuned model](vla-training.md#result): 0.30 to 0.36 s per answer, and the arm kept moving.

**Not tested:** other graphics cards, Windows, and a real arm.
