# Robot interface

The one set of commands and readings that every arm answers to, simulated or real. A demo written for it runs on both, because it never asks which arm it has.

The code is in [`robot.py`](../software/open_robolab/robot.py). It carries signals C4, C8, C9 and C10 of the [module inputs and outputs](module-io.md#between-programs-on-the-computer), which give their units and rates.

## Result

- **One class, `RobotArm`.** The simulated testbed (S3) and the real arm driver (S4) each fill it in.
- **The same tests run on every arm.** Today they pass on the simulated arm, [with physics](simulated-control.md) and without, and on a [stand-in for the real one](#how-it-was-checked). No real arm exists yet.

## Example

This moves J1 to 0.3 rad. Run it from any folder after [installing the package](../software/README.md).

```python
import math

import numpy as np

from open_robolab.robot import JointCommand, make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.no_physics import NoPhysicsArm


def turn_base(arm):  # works for any arm
    start = make_ready(arm)
    state = start
    while state.time_s - start.time_s < 2.0:
        part = (1 - math.cos(math.pi * min(state.time_s - start.time_s, 1.0))) / 2
        position = np.array(start.position_rad)
        position[0] += part * (0.3 - start.position_rad[0])
        arm.send_command(JointCommand(state.time_s, position, np.zeros(6), finger_opening_m=0.04))
        state = arm.next_state()
    print("J1 is at", round(float(state.position_rad[0]), 3), "rad")


with NoPhysicsArm(load_settings().arm_description()) as arm:
    turn_base(arm)
```

Demos don't send joint commands like this themselves. They send motion targets to motion control (S6), which is the only sender of joint commands.

## Calls

| Call | What it does | Who uses it |
|---|---|---|
| `description` | Joint names, limits in force, widest finger opening, update rate. Built from the [testbed settings](settings.md) | Anyone |
| `next_state()` | Waits for the next reading (C9) and returns it. Sets the pace of the control loop | One loop only: S6 |
| `latest_state()` | Newest reading, without waiting | Anyone |
| `status()` | Newest arm status (C10), without waiting | Anyone |
| `send_command()` | New target for all joints and the fingers (C8) | S6 |
| `request()` | Switch on, home, clear a fault or switch off (C4) | The demo launcher (S2) |
| `close()` | Ends the connection. The arm holds still | S2 |

`make_ready(arm)` switches the arm on, homes it and waits. **A real arm may move while homing.**

## Messages

Joint values are arrays with one value per joint, from the base to the tool. A 7th joint makes them longer.

| Message | Field | Meaning |
|---|---|---|
| All | `time_s` | When it was made |
| `JointCommand` | `position_rad` | Where each joint should go |
| | `velocity_rad_s` | Speed at which the joint should pass that position. A hint for smoother motion |
| | `finger_opening_m` | Gap between the fingertips. 0 if no gripper is fitted |
| `JointState` | `position_rad`, `velocity_rad_s`, `finger_opening_m` | Where the arm is |
| | `position_known` | False until the arm is homed. Don't use the angles before that |
| | `finger_opening_measured` | False if the opening is only the last one commanded |
| `ArmStatus` | `state`, `reason` | State of the whole arm. The reason is text for a person |
| | `joints` | State and reason of each joint |

## States

| State | Meaning | Requests it accepts |
|---|---|---|
| Off | Motors have no current, so the arm can sink | Switch on, switch off |
| On | Motors hold, but the joint angles aren't known yet | Home, switch off |
| Homing | Finding the joint angles | Switch off |
| Ready | Follows joint commands | Home, switch off |
| Fault | Stopped by a problem, and may have lost its power | Clear a fault, switch off |

- **Clearing a fault leads to off,** so the arm is always switched on and homed again. If the cause is still there, the fault comes back.
- **Switching off during a fault** keeps the fault, so that nobody misses it.

## Rules for every arm

1. **Positions decide.** A command replaces the last one, and the arm never goes past its position, whatever the velocity says.
2. **When commands stop, the arm goes to the last position and holds it.** That includes a crashed program and `close()`. To let go of the arm, switch it off.
3. **A far target isn't refused.** Each joint goes there no faster than its limit, and not in step with the others. Avoiding jumps is S6's job.
4. **A bad command is refused whole.** It raises an error and the arm keeps its last target. Bad means outside a position, speed or opening limit, the wrong number of joints, or not a number.
5. **Leaving *ready* drops the target.** The arm never goes back to an old one.
6. **Readings never stop.** In a fault, `next_state()` keeps its pace and returns the last known angles with `position_known` false.
7. **Calls return at once,** except `next_state()`. After a request, watch `status()`.
8. **Time belongs to the arm.** It is the computer's `time.perf_counter()` clock, unless a simulation runs faster than real time and counts its own. Take times from the readings, and don't compare two arms unless both run in real time.

## Not part of it

- **Pictures, objects and resetting the scene.** S3 and the real cameras (S9) offer those separately.
- **Force or torque.** Nothing on the arm measures them, and the [mock sensor](glossary.md) is a mock-up.
- **Gripper poses.** S5 and S6 turn them into joint angles.

## Adding an arm

Subclass `RobotArm`, then test it by subclassing `RobotArmContract` from [`robot_contract.py`](../software/tests/robot_contract.py). [`test_robot.py`](../software/tests/test_robot.py) shows two examples. On a real arm those tests make large moves, so they need a clear desk, a person at the emergency stop, and limits chosen for it.

## How it was checked

- **The same tests, unchanged, pass on three arms.** One is the [simulated arm without physics](../software/open_robolab/sim/no_physics.py), with 6 and 7 joints. The second is the [one with physics](simulated-control.md), with and without a gripper. The third is a [stand-in for the real arm](../software/tests/wired_arm.py): its own clock, whole-number messages that arrive 8 ms late, power that can be cut, and a gripper that doesn't report its opening.
- **The tests catch mistakes.** Breaking rule 3's speed limit, rule 5, the meaning of `position_known` or the joint order made them fail.

What this leaves out:

- **No real arm, motor driver or USB link was used.** The stand-in's message format, delay and homing time are made up.
- **What the drivers do when messages stop is unknown.** Rule 2 has to be checked when they are chosen.
- **200 updates per second** held on Linux and Windows machines, [with physics too](simulated-control.md#speed-on-your-computer). It didn't on hosted Macs, and no real Mac or laptop was tried.
