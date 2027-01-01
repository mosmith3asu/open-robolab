# Testbed settings

One description of the testbed that every program reads at its start: the arm's sizes, its limits, the gripper, the pegboard, its walls and the arm's clamps. It is module S1 of the [modules](modules.md).

## Result

- **`load_settings()` gives the testbed as designed.** The values come from the data files in `hardware/`, and ship with the Python package.
- **`load_settings("my_testbed.json")` applies your changes.** Your file holds only the values that differ.
- **Mistakes stop the start.** The message names every wrong value and what is allowed.

**Provisional:** the gripper's widest opening, 80 mm, is an assumption until the gripper is designed. The settings mark it as provisional.

## Use it

This prints the arm's limits. Run it from any folder after [installing the package](../software/README.md).

```python
from open_robolab.settings import load_settings
from open_robolab.sim.no_physics import NoPhysicsArm

settings = load_settings()
with NoPhysicsArm(settings.arm_description()) as arm:
    print(arm.description)
```

## Your own file

For example, on a desk with a wall to the left of the arm, turn the base less far that way and slow the elbow:

```json
{
  "about": "Desk by the wall",
  "limits": {
    "position_rad": {"J1": [-0.873, 0.4]},
    "speed_rad_s": {"J3": 1.5}
  }
}
```

Check it before you use it. This also shows the values in force:

```
python -m open_robolab.settings my_testbed.json
```

| Name | Meaning | Allowed |
|---|---|---|
| `limits.position_rad` | Lowest and highest angle for each joint, in rad | Inside the joint's [full range](joint-layout.md#joints) |
| `limits.speed_rad_s` | Top speed for each joint, in rad/s | Above 0, up to the [full speed](joint-loads.md#result) |
| `limits.tool_speed_m_s` | Top speed of the tool, in m/s, and of every joint on the way to it. Lower it for [heavy loads](motion-control.md#heavy-loads) | Above 0, up to 0.25 |
| `gripper.max_opening_m` | Widest gap between the fingertips, in m. 0 if no gripper is fitted | 0 to 0.5 |
| `desk.min_m`, `desk.max_m` | Two opposite corners of the desk, x and y in m, seen from the arm's base | The base lies between them |
| `obstacles.base_plate`, `.left_clamp`, `.right_clamp`, `.table`, `.rear_wall`, `.left_wall`, `.right_wall`, `.brace` | Boxes that the arm must not touch: lowest and highest x, y and z in m, from the arm's base | `min_m` below `max_m` |
| `about` | A note to yourself | Any |

- **The default limits are the working limits of the [desk layout](desk-layout.md),** not the arm's full range. They were checked for that desk only. Changing `desk` doesn't change the limits, and the settings don't check that the arm stays clear of the desk. [Motion control](motion-control.md) does, while the arm moves.
- **The arm itself can't be changed in this file.** Its lengths, ranges and torques are also built into the [physics model](physics-model.md), and the two would disagree.

## Change the design

The default file, [`testbed.json`](../software/open_robolab/testbed.json), is generated. Change the data files in `hardware/`, then [rebuild and check](physics-model.md#rebuild-and-check). The gripper's values are in [`gripper.json`](../hardware/gripper/gripper.json).

## Not included yet

Cameras (the simulated ones are in the [scene](recording.md#cameras)), calibration offsets, the leader arm, the other zones on the desk and the choice of fitted modules are not in the settings yet. Add each one with the first program that needs it.
