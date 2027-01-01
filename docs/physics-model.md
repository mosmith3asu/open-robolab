# Physics model of the arm

A [MuJoCo](https://mujoco.org) model of the 500 mm arm as it is designed, with motors and servos chosen for an arm of about $300. Masses are estimates and motor torques are calculated, so the simulated arm is only as accurate as those. Nothing has been compared with a real arm.

The model is [`arm.xml`](../software/open_robolab/sim/arm.xml). It is generated from the [design's model](../hardware/simple-arm/zigzag/sim/arm.xml), so don't edit it by hand. It holds the arm only. The [simulated scene](simulated-scene.md) adds the gripper, desk and objects.

![The simulated arm in the zero pose and in a working pose](images/arm-model.png)

*Left: the zero pose. Right: a working pose. The orange dot is the grasp point.*

Until 2027-01-01 the simulation had a simpler stand-in arm with the same lengths. [How to use it again](redraw.md#the-first-arm).

## Result

- **It holds the full 0.5 kg within the torque limits,** in the worst pose for every joint.
- **The shoulder has the least to spare.** Its margin is 1.3, and we aim for 1.5. The shoulder test joint has to show what it really gives.
- **This is for holding still.** The elbow's motor gets weaker with speed. See [torque limits](#torque-limits).

Torque to hold 0.5 kg and a gripper, in each joint's worst pose:

| Joint | Limit (N·m) | Needed (N·m) | Margin |
|---|---|---|---|
| J1 | 1.46 | 0 | - |
| J2 | 9.29 | 7.18 | **1.3** |
| J3 | 6.57 | 3.00 | 2.2 |
| J4 | 1.96 | 1.04 | 1.9 |
| J5 | 1.96 | 1.05 | 1.9 |
| J6 | 1.96 | 0.10 | 20 |

## Names

| Name | What it is |
|---|---|
| `J1` to `J6` | Joints, and the actuators that drive them. Order, zero pose, directions and limits are those of the [joint layout](joint-layout.md#joints) |
| `link1` to `link6` | The body that each joint moves |
| `base` | Site at the base frame: on the desk under the J1 axis |
| `flange` | Site on the tool connector's face, where a gripper attaches |
| `grasp` | Site at the grasp point, 90 mm beyond the flange |

In the zero pose, all three sites line up with the base frame. The z axis of `flange` and `grasp` points out of the tool.

## Torque limits

Each actuator takes a target angle in radians. Its `forcerange` is the most torque it can use, at the joint. The values come with the design's model and are calculated, not measured.

| Joint | Limit in the model (N·m) | At full speed (N·m) |
|---|---|---|
| J1 | 1.46 | 1.46 |
| J2 | 9.29 | 9.29 |
| J3 | 6.57 | **4.77** |
| J4 | 1.96 | 1.96 |
| J5 | 1.96 | 1.84 |
| J6 | 1.96 | 1.96 |

**The fixed limits are too generous for a fast elbow.** [Simulated control](simulated-control.md#motors) lowers them as speed rises. The values for full speed are in the model as `full_speed_torque_nm` and `full_speed_rad_s`.

## Other choices

- **What you see isn't what touches.** The printed parts are drawn with their real surfaces. For touching, each link has a few simple shapes instead, which are hidden in the pictures. MuJoCo's viewer shows them when you switch on geom group 3.
- **A few hidden inner parts are left out,** because they can't be seen from outside.
- **Masses** are estimates from the design. The motors' own spinning mass is included.
- **The actuators are stiff:** 0.003 rad of error brings full torque. This stands in for a motor with a position loop. It is a choice, not a measured value.
- **The time step is 2.5 ms,** two for each of the 200 joint commands per second.
- **Links that meet at a joint can't touch each other.** Only the joint limits keep those apart.
- **Friction in the joints is left out.**

## Rebuild and check

After a change to the design's model, run from the repository root:

```
pip install -e "software[dev]"
python software/scripts/build_arm_model.py
python software/scripts/build_scene.py
python software/scripts/build_settings.py
pytest software
```

The checks passed on 2027-01-01 on Linux, with MuJoCo 4.2.0. They cover:

- The files match the design, and the joint limits match the [joint layout](joint-layout.md).
- Positions match the joint layout's own calculation in 500 random poses.
- Each joint turns from end to end without touching anything, with the others at 0.
- The arm holds 0.5 kg in each joint's worst pose of 5,000 random ones, with less than 0.2° of error. It sinks with 3 kg, so the limits work.
- A sudden change of target settles.
