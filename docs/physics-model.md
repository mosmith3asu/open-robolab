# Physics model of the arm

A [MuJoCo](https://mujoco.org) model of the 500 mm arm, made of simple shapes. Masses are estimates and motor torques are calculated, so the simulated arm is only as accurate as those. Nothing has been compared with a real arm.

The model is [`arm.xml`](../software/open_robolab/sim/arm.xml). It is generated, so don't edit it by hand. It holds the arm only. The [simulated scene](simulated-scene.md) adds the gripper, desk and objects.

![The simulated arm in the zero pose and in a working pose](images/arm-model.png)

*Left: the zero pose. Right: a working pose. Blue shapes are motors with gearing, and the orange dot is the grasp point.*

## Result

- **It holds the full 0.75 kg within the torque limits,** in the worst pose for every joint, even with the heavy mass estimates.
- **The elbow and forearm roll have the least to spare.** With heavy masses they hold with a margin of 1.5, which is just the target.
- **This is for holding still.** Motors get weaker with speed, and the fixed limits don't show that. See [torque limits](#torque-limits).

Torque to hold 0.75 kg and a gripper, in each joint's worst pose:

| Joint | Limit (N·m) | Middle masses (N·m) | Margin | Heavy masses (N·m) | Margin |
|---|---|---|---|---|---|
| J1 | 1.92 | 0 | - | 0 | - |
| J2 | 21.54 | 9.93 | 2.2 | 12.10 | 1.8 |
| J3 | 8.64 | 4.78 | 1.8 | 5.67 | 1.5 |
| J4 | 2.50 | 1.49 | 1.7 | 1.64 | 1.5 |
| J5 | 3.46 | 1.49 | 2.3 | 1.64 | 2.1 |
| J6 | 0.38 | 0.15 | 2.6 | 0.15 | 2.6 |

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

Each actuator takes a target angle in radians. Its `forcerange` is the most torque it can use, at the joint, after the current limit and 80% gearbox efficiency from [motors and gearing](motor-choice.md).

| Joint | Limit in the model (N·m) | Left at full speed (N·m) | Full speed (rad/s) |
|---|---|---|---|
| J1 | 1.92 | 2.75 | 1.56 |
| J2 | 21.54 | 17.17 | 1.76 |
| J3 | 8.64 | **4.77** | 3.03 |
| J4 | 2.50 | 3.57 | 1.57 |
| J5 | 3.46 | 4.15 | 1.76 |
| J6 | 0.38 | 0.38 | 1.57 |

- **The limit in the model** is the least the motor gives from standstill up to the joint's speed with the arm stretched out.
- **The fixed limits are too generous for a fast shoulder or elbow.** [Simulated control](simulated-control.md#motors) lowers them as speed rises. The last two columns are in the model as `full_speed_torque_nm` and `full_speed_rad_s`.

## Other choices

- **Masses** are the middle [estimates](joint-loads.md#masses). The motors' own spinning mass is included.
- **The actuators are stiff:** 0.003 rad of error brings full torque. This stands in for a stepper with a position loop. It is a choice, not a measured value.
- **The time step is 2.5 ms,** two for each of the 200 joint commands per second.
- **Shapes can touch,** except where links meet at a joint: base with shoulder and upper arm, upper arm with forearm, and forearm with tool. The simple shapes overlap there. Their sizes are estimates.
- **Friction in the joints is left out,** apart from the 80% gearbox efficiency.

## Rebuild and check

After a change to the layout, masses or motors, run from the repository root:

```
pip install -e "software[dev]"
python software/scripts/build_arm_model.py
python software/scripts/build_scene.py
python software/scripts/build_settings.py
pytest software
```

The checks passed on 2026-12-25 on Linux, with MuJoCo 3.3.0 and 4.2.0, and on [Windows and Mac](../software/README.md#where-it-was-tested). They cover:

- The file matches the hardware data.
- Positions match the joint layout's own calculation in 500 random poses.
- Torques match the joint load calculation in 200 random motions, for each set of masses.
- No shapes touch in about 16,600 random poses that the joint layout calls clear.
- The arm holds 0.75 kg for 2 s in each worst pose, with less than 0.2° of error. It sinks with 3 kg, so the limits work.
- A sudden change of target settles.
