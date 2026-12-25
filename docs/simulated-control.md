# Simulated control

The [simulated scene](simulated-scene.md) behind the [robot interface](robot-interface.md), so that a demo can drive the simulated arm as it would the real one. Motor torques and masses are calculated or estimated. Nothing has been compared with a real arm.

The code is `PhysicsArm` in [`physics.py`](../software/open_robolab/sim/physics.py).

## Result

- **Every joint moves to its target,** within 0.001 rad, in the full scene with gripper and objects.
- **The arm carries 0.75 kg at the full 0.25 m/s,** even with the heavy mass estimates. The tool stayed within 2 mm of its path.
- **The elbow has the least to spare.** At worst it used 68% of the torque it had at that speed, or 83% with heavy masses. That is a margin of 1.5 or 1.2. We aim for 1.5.
- **Python keeps up 200 updates per second** on the one computer tried, a Linux cloud machine. See [speed](#speed-on-your-computer).

## Try it

After [installing the package](../software/README.md), run:

```
python -m open_robolab.sim.check_arm
```

It moves each joint to a target and back in real time, which takes about 25 seconds. It reports how close each joint came and whether your computer kept up. Add `--view` to watch it in the [viewer](viewer.md).

In your own code, replace `NoPhysicsArm` in the [interface example](robot-interface.md#example):

```python
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm

with PhysicsArm(load_settings().arm_description()) as arm:
    state = make_ready(arm)
    print(state.position_rad, arm.object_poses())
```

- **`model`** takes another MuJoCo model, such as `load_scene(desk=None)[0]` for the arm and gripper alone.
- **`real_time=False`** runs as fast as the computer can, for tests and recordings.
- **`object_poses()`** and **`copy_scene()`** give the objects and the whole scene to a viewer or camera. They aren't part of the robot interface, so demos don't use them.

## Reset the scene

`arm.reset_scene()` puts the arm and all objects back where they started, at once and at rest. It works while the simulation runs, from any thread. It is the "reset the scene" part of signal C5 in the [module list](module-io.md).

- **Every reset gives exactly the same scene,** whatever happened before. The same commands sent after it, one per update, then give exactly the same motion. Count the updates instead of comparing times, because the clock's sums are rounded and could give one update more or less. In real time, a late update changes the motion slightly.
- **A ready arm stays ready** and holds still in the start pose. There is no need to home it again.
- **A fault stays a fault,** such as a simulated emergency stop. Clear it as usual, then reset, because the arm sinks a little without power.
- **The clock goes on,** so readings never go back in time.
- **Stop sending old targets first.** The reset drops the arm's target, but a program that keeps sending its own moves the arm away again. So stop the motion, reset, then start again from the reading that `reset_scene()` returns.
- **Reset before the first attempt too.** The gripper and objects settle by a tiny amount while the arm homes.
- **For other places of the objects,** call `arm.place_objects(poses)` before the reset, with positions and quaternions in the form that `arm.object_poses()` returns. Every reset from then on goes back to those places.

The simulated arm without physics has the same method, for its arm and gripper. A real arm doesn't have it: there, a person puts the objects back.

## Motors

A stepper motor gives less torque as it turns faster. The simulated arm works out each motor's limit in every physics step:

- **From standstill to full speed,** the limit falls in a straight line between the two values in the [physics model](physics-model.md#torque-limits). The elbow goes from 8.6 to 4.8 N·m.
- **The line is on the safe side.** Up to full speed it never lies above the calculated motor torque. In the middle of the range, the calculation gives the elbow up to about half more.
- **Beyond full speed,** the limit falls in step with speed.
- **J1, J4, J5 and J6** keep one value, because their motors don't get weaker below full speed.

A real stepper that is overloaded can lose its position. The simulated one only lags, and catches up when it can.

## Between commands

The simulated arm also does what we expect of the real motor drivers:

- **Smooth commands are followed closely.** Send a position and the matching velocity 200 times per second.
- **A far target** is approached with a ramp of 0.25 s to full speed, and a slowdown before the end.
- **Each change is spread over the two physics steps** of an update, because the joints are stiff.
- **A joint that can't keep up is waited for,** so it doesn't rush afterward.
- **Without power,** after switching off or in a fault, the arm sinks slowly, as planned for the [real arm](motor-choice.md#when-power-is-lost). The gripper also lets go.
- **A blocked joint doesn't cause a fault yet.** What the real drivers do then isn't known.

## Speed on your computer

Measured on 2026-12-25 on a **Linux cloud machine**: 4 threads of an Intel Xeon at 2.1 GHz, Python 3.13, MuJoCo 4.2.0, with nothing else running.

| What | Result |
|---|---|
| Updates | 200.0 per second for 21.7 s |
| Physics for one update, typical | 0.43 ms of the 5 ms available |
| Slowest 1% | 0.71 ms or more |
| Slowest of 4,332 | 2.07 ms |
| Kinematics, there and back | 0.19 ms |

With the [viewer](viewer.md) and a browser open on the same machine, it still made 200.0 per second. The slowest update took 3.6 ms.

Two things can still spoil it:

- **Other busy Python threads in the same program.** One thread that calculated nonstop cut the rate to 4 per second, because Python hands over between threads only every 5 ms. Calling `sys.setswitchinterval(0.001)` at the start of the program raised the rate to about 197. **Don't go below 0.001.** Windows rounds shorter times down to 0, and the threads then hold each other up: with the viewer and motion control, 0.0005 gave 60 to 123 updates per second there, and 0.001 gave 200. Or run heavy work as a separate program.
- **Waits that end late.** The program waits for the start of each update, and the system decides how exactly it wakes up. This is why Python 3.10 isn't supported: on Windows its waiting is coarser than in [3.11 and later][sleep], and it made only 73 updates per second.

### Windows

Measured on 2026-12-25 on [GitHub's shared virtual machines](../software/README.md#where-it-was-tested). **No laptop was timed.**

| Machine | Updates per second | Physics, typical | Start of an update, typically late by |
|---|---|---|---|
| Windows, 2 threads, Python 3.15 | 200.0 | 0.46 ms | 0.33 ms |
| Windows, 2 threads, Python 3.11 | 199.9, and 193 in another run | 0.30 ms | 0.32 ms |

- **Windows keeps up.** The run with 193 had pauses of up to 90 ms, which can happen on a shared machine.
- **A slow computer still moves the arm correctly.** With Python 3.10, every joint reached its target at 73 updates per second, in fewer and larger steps.

If a program pauses, the simulation catches up by at most 0.1 s, and the arm stands still for the rest.

[sleep]: https://docs.python.org/3/whatsnew/3.11.html#time

## How it was checked

Run `pytest software`. The tests of this part are in [`test_physics_arm.py`](../software/tests/test_physics_arm.py) and [`test_reset.py`](../software/tests/test_reset.py). They passed on 2026-12-25 on Linux, with MuJoCo 3.3.0 and 4.2.0.

- **The [shared tests](robot-interface.md#adding-an-arm) for every arm** pass with and without a gripper.
- **Carrying the payload:** the tests follow the 8 of 150 random straight lines in the working area where the elbow turns fastest, at 0.25 m/s and 1 m/s², with the gripper straight down. The percentages above are from a longer run with 400 lines.
- **The loss of torque matters.** With fixed limits, the elbow would seem to use only 52% instead of 83%.
- **Overload:** with 3 kg the arm lags and never goes over its torque limits by more than 2%.
- **Resetting:** the complete physics state is the same, to the last digit, after the arm grabs an object, pushes the objects around or is switched off. This was also tested in real time, with the control loop in another thread. A reset typically took 0.6 ms of the 5 ms per update, and 0.8 ms at most, in 2,000 tries on a Linux cloud machine.
- **Lifting:** through the interface, the arm picks up the 0.75 kg weight and holds it 100 mm higher.

The [motor calculation](motor-choice.md#elbow) gives lower elbow margins, 1.3 and 1.1. It combines the largest torque with the highest speed, which didn't happen together on these lines. Plan with the lower values.

What this leaves out: friction in the joints, slack in the gears, bending, delays in the USB link, and motor heat.
