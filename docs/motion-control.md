# Motion control

Moves the arm for every demo. A demo says where the arm should go, and motion control turns that into smooth joint commands that stay inside all limits. It is module S6 of the [modules](modules.md), and works the same for a simulated and a real arm. So far it has only moved simulated ones.

## Result

- **No limit was passed** in long runs with random targets, many of them through the desk, the arm itself or out of reach. That covers joint ranges, joint speeds and the tool's 0.25 m/s.
- **The arm touched neither the desk nor itself.** With physics, the closest was 0.4 mm, between a finger and the desk.
- **It keeps up 200 updates per second,** with the 3D view and the input window open, on a cloud computer. No laptop was timed.

## Try it

After [installing the package](../software/README.md):

```
python -m open_robolab.motion_control
```

A window with the controls and a 3D view in the browser open. Click the controls window, then steer with the [keyboard or a gamepad](gamepad-input.md#controls). The terminal says when something limits the arm, such as the desk. Close the controls window to stop.

If the arm presses an object against something for half a second, it stops for good and the program ends. Start it again. The [teleoperation demo](teleoperation.md) does the same, and adds buttons to go on, reset and record.

## Use it in your code

```python
import time

from open_robolab.motion_control import MotionControl
from open_robolab.motion_target import GripperPose
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm

settings = load_settings()
with PhysicsArm(settings.arm_description()) as arm:
    make_ready(arm)
    with MotionControl(arm, settings) as motion:
        motion.send(GripperPose(time.perf_counter(), "example", position_m=(0.22, 0.10, 0.10),
                                quaternion=(0, 0, 1, 0), finger_opening_m=0.04, once=True))
        time.sleep(3)
        print(motion.status())
```

- **`with MotionControl(...)`** runs the arm's loop in a second thread, and slows the arm to a standstill at the end. Nothing else may call the arm's `next_state` or `send_command` meanwhile.
- **`send(target)`** returns at once. It returns `False` if the target is ignored.
- **`status()`** says who is in command, whether the arm is holding, moving, slowed, arrived or stopped, and why.
- **`stop(reason)`** and **`resume()`** stop the arm, and let it follow targets again.
- **`reset(arm.reset_scene)`** resets a [simulated scene](simulated-control.md#reset-the-scene) and drops the old target.
- **`watch(function)`** calls it with every reading and joint command, as the [recorder](recording.md) needs. It runs inside the arm's loop, so it must be quick.
- **`update()`** does one update without a thread, for simulations that don't run in real time.
- **If your program calculates a lot in Python,** call `sys.setswitchinterval(0.0005)` first. See [speed](simulated-control.md#speed-on-your-computer).

## Targets

They are defined in [`motion_target.py`](../software/open_robolab/motion_target.py).

| Target | What the arm does | For example from |
|---|---|---|
| `GripperVelocity` | Moves and turns the gripper at this speed | Gamepad, keyboard |
| `JointTarget` | Goes to these joint angles, all joints arriving together | Leader arm, playback |
| `GripperPose` | Moves the grasp point there in a straight line | VLA, agentic control |

Joint angles and poses are either **steered**, which means renewed 30 to 100 times a second, or a **single move** with `once=True`. A single move has arrived when the arm is there and the fingers have been told their full opening.

- **One sender at a time.** A sender stays in command until its steered targets stop coming, or its single move ends. Others are ignored until then.
- **Steered targets are followed a little late,** by about 0.1 s at full speed, because the arm can only speed up and slow down so fast.
- **It doesn't go around obstacles.** A move that is blocked for 1 s ends, with the reason in the status.

## Safety rules

| When | The arm |
|---|---|
| A limit, the desk, a clamp or the arm itself is in the way | Slows down and stops before it. It can always be steered away again |
| A steered target is older than 0.2 s | Slows down and holds. New targets count at once |
| A steered target starts far away, or jumps | Approaches at 0.05 m/s until it has caught up, then follows normally |
| The leader arm's base turn is too far from the arm's at the start | Waits until the leader arm is brought closer |
| The arm falls too far behind the leader arm's base turn | Stops, and needs `resume` |
| A joint is more than 0.05 rad behind its commands | Slows down |
| A joint is more than 0.1 rad behind for 0.5 s | Stops, stops pushing, and needs `resume` |
| Emergency stop, or any other fault | Drops the target, and needs `resume` after the arm is ready again |

- **Far away** means more than 20 mm, or 0.1 rad in the gripper's direction or any joint. **A jump** is more than 100 mm or 0.35 rad between two targets.
- **The leader arm's limit** is `largest_base_lag_rad` of a `JointTarget`. The [desk layout](desk-layout.md) needs 20°. The leader arm doesn't exist yet, so this was only tested with made-up targets.
- **The numbers are our choice.** The reasons are in the [decisions](decisions.md), D-064 to D-068.
- **This doesn't replace the emergency stop,** or the limits in the arm's own firmware.

## How it stays safe

Before each command, motion control also works out how the arm would stop from there, with all joints slowing down in proportion. It sends the command only if the way there and the whole way to standstill are inside the limits and pass the [collision check](collision-check.md). If not, it tries smaller steps. If none is allowed, it slows down along the way that it checked one update earlier. So a safe way to stop always exists.

Joints and tool go from standstill to full speed in 0.25 s, as in the [load calculation](joint-loads.md). Close to the base or with a straight wrist, a small motion of the gripper needs fast joints. The arm slows down there.

## Heavy loads

The arm has no sensor for the load, so it can't slow down because an object is heavy. It does slow down when a joint can't keep up.

In simulation, the arm kept up with 0.75 kg at 0.25 m/s. To keep the [motor margin we aim for](motor-choice.md#elbow) with that load, lower `limits.tool_speed_m_s` in your [settings file](settings.md) to 0.22, or to 0.18 if the arm's parts come out heavy.

## What it leaves out

- **Objects.** The arm can push them over, and a held object can hit the desk.
- **Sliding along the desk.** Pushing down and sideways at once stops the arm at the desk. Let go of down to go on.
- **People and wiring.**
- **How the real arm differs.** The [skins](collision-check.md#how-close-is-too-close) have to cover its errors, which aren't measured yet.

## How it was checked

```
pytest software/tests/test_motion_control.py
```

It passed on 2026-12-25 on Linux, with Python 3.13 and MuJoCo 4.2.0. No real gamepad was used.

- **Random targets** of all three kinds, with and without physics. Every command was compared with every limit, and the arm's real pose with the collision check. Longer runs covered 40,000 updates without physics and 54,000 with it. Those had no objects, because pushing an object against the desk can block the arm.
- **Each safety rule** has its own test. The tests fail when the check of the way to standstill, the joint ranges, the time limit or the slow approach is taken out.
- **Speed,** over 15 s in real time with the 3D view and the input window: 200 updates per second. Motion control took 0.7 ms of the 5 ms per update typically, 2.5 ms for the slowest 1%, and 7 ms once. A late update delays the arm but doesn't make it unsafe.
