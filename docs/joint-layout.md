# Joint layout

The arm's joint order, link lengths and joint limits, set for the [reach and payload in the spec](spec.md#arm). All results are calculated. Nothing has been built or measured.

The numbers for code are in [`layout.json`](../hardware/joint-layout/layout.json), in meters and radians. If you change them, update the tables here too.

## Result

- **Reach is 500 mm** from the shoulder axis to the grasp point, with the arm straight.
- **With the gripper straight down, it reaches 134 to 349 mm** from the base axis, 20 mm above the desk. This matters most for picking things up.
- **The gripper can point straight down up to about 250 mm above the desk.** Higher than that, it has to tilt.
- **A 400 mm arm is the [fallback](#the-400-mm-fallback),** but it leaves only a narrow ring to pick things up in.

![Side and top views of the workspace](images/joint-layout-workspace.png)

## Joints

The order is the common industrial one: three joints place the wrist, and three turn the gripper.

| Joint | Motion | Turns about | Limits (degrees) | Limits (rad) |
|---|---|---|---|---|
| J1 | Base turn | Vertical axis | ±170 | ±2.967 |
| J2 | Shoulder pitch | Sideways axis | ±110 | ±1.920 |
| J3 | Elbow pitch | Sideways axis | ±135 | ±2.356 |
| J4 | Forearm roll | Forearm's length | ±170 | ±2.967 |
| J5 | Wrist pitch | Sideways axis | ±100 | ±1.745 |
| J6 | Tool roll | Tool's length | ±180 | ±3.142 |

- **Zero pose:** the arm points straight up.
- **Base frame:** on the desk under the J1 axis, with x forward, y left and z up.
- **Positive direction:** J2, J3 and J5 bend the arm forward. J1, J4 and J6 turn counterclockwise, seen from above in the zero pose.
- **Example:** (0, 90, 0, 0, 0, 0) degrees is the straight arm in the plot. (0, 40, 67, 0, 72, 0) is the working pose, rounded.

## Lengths

| From | To | Length (mm) |
|---|---|---|
| Desk | Shoulder axis (J2) | 170 |
| Shoulder axis (J2) | Elbow axis (J3) | 175 |
| Elbow axis (J3) | Wrist center | 175 |
| Wrist center | Tool flange | 60 |
| Tool flange | Grasp point | 90 |

- The wrist center is where the J4, J5 and J6 axes cross.
- There are no sideways offsets. In the zero pose, every length lies on the J1 axis.
- The 170, 60 and 90 mm lengths are estimates of the space the motors and gripper need.

## Why this layout

- **The last three axes cross at one point.** Most commercial arms do this. It lets software solve the joint angles for a gripper position [with direct equations](https://en.wikipedia.org/wiki/Donald_L._Pieper), without searching for them.
- **Upper arm and forearm are equal.** This gives the widest straight-down range at desk height. A 40 mm difference between them costs about 5 mm, so there is room to adjust.
- **Shoulder height is close to the tool's length.** The wrist is then near shoulder height when the gripper is at the desk, where the arm reaches farthest.
- **The limits are symmetric.** The arm can also lean over backward, so it covers the narrow gap behind it that J1 can't turn to.

This table shows the straight-down range in mm for other choices. Only the listed value changes.

| Option | 20 mm above desk | 100 mm | 200 mm |
|---|---|---|---|
| **Chosen** | 134–349 | 108–340 | 82–263 |
| Upper arm 155, forearm 195 | 139–349 | 114–340 | 140–244 |
| Upper arm 195, forearm 155 | 139–349 | 114–340 | 80–273 |
| Tool 30 mm longer, both links 160 | 119–318 | 100–294 | None |
| Shoulder 140 high | 131–348 | 100–328 | None |
| Shoulder 200 high | 131–348 | 125–346 | 87–300 |
| J3 limit ±120° | 175–349 | 156–340 | 82–263 |
| J3 limit ±150° | 101–349 | 100–340 | 82–263 |
| J5 limit ±90° | 134–349 | 108–330 | None |
| J5 limit ±120° | 134–349 | 108–340 | 80–300 |

- **J3 stops at ±135°** because folding further brings the links together near the elbow. ±150° would reach 33 mm closer to the base, but needs links set side by side.
- **J5 stops at ±100°,** because the wrist of the [designed arm](physics-model.md) touches itself beyond that. ±90° loses the range at 200 mm, and ±120° adds 37 mm there.
- **J1, J4 and J6** stop short of endless turning so that the wiring can follow them.

For comparison, [PAROL6](https://source-robotics.github.io/PAROL-docs/page2_2) has 250° of travel at its base, 141° at the shoulder and 180° at the elbow. Ours is 340°, 220° and 270°. That is ambitious, and the joint designs have to confirm it.

## The 400 mm fallback

If 500 mm doesn't work out, shorten the upper arm and forearm to 125 mm each. The other lengths stay, because the motors and gripper need them.

| | 500 mm | 400 mm |
|---|---|---|
| Upper arm and forearm | 175 mm each | 125 mm each |
| Straight-down range, 20 mm above the desk | 134–349 mm | 105–250 mm |
| Straight-down range, 200 mm above the desk | 82–263 mm | None |
| Highest straight-down height | About 250 mm | About 185 mm |
| Room for a [connector](connector-requirements.md#where-it-can-go) inside the links | Tight | None at the present elbow limits |

- **The ring to pick things up in shrinks from 215 to 145 mm wide.**
- **The links get too short for connectors.** A connector must sit at least 81 mm from the elbow on the upper arm, which leaves 44 mm to the shoulder axis, inside the shoulder's housing. On the forearm it must sit at least 95 mm out, where the J5 motor already is. The elbow would have to bend less.
- **The effect on the motors** is in the [gearbox comparison](gearbox-comparison.md#ratio).

## What the arm design must respect

- **Elbow:** at ±135°, the two link center lines are only 77 mm apart at 100 mm from the elbow. With the link sizes assumed below, the first 97 mm of each link must be narrower or sit beside the other.
- **Wrist:** at ±110°, the limit before 2027, the forearm and hand need about 54 mm from the wrist center to clear each other. The flange is at 60 mm, so there is little to spare. At ±100° it is a little easier.
- **Wrist length:** the J6 motor, its gearing and half a connector must fit in 60 mm. Each extra millimeter comes off the links, or adds to the reach and the load.
- **Printing:** 175 mm between axes, plus the joint housings, is likely to be longer than the 220 mm bed. Plan each link as at least two parts.
- **Added modules:** a mock sensor or 7th joint makes the arm longer than 500 mm by its own thickness. The load grows with it.

## How it was checked

Run the check from the repository root. It takes about 20 seconds and also redraws the plot. `mujoco` is optional.

```
pip install numpy matplotlib mujoco
python hardware/joint-layout/check_layout.py
```

It passed on 2027-01-01 on Linux with Python 3.13:

- The straight arm measures 500 mm, and none of 300,000 random poses goes past that.
- Random poses of all six joints land on the plotted area.
- Positions and gripper angles match a separate model in MuJoCo for 2,000 random poses.
- Every straight-down pose puts the grasp point on its target.

What the check leaves out:

- **Clearances use rough shapes with estimated sizes.** Radii are 60 mm for the base, 45 mm for the upper arm, 35 mm for the forearm and 40 mm for the hand, with 50 mm fingers. Real parts will change the inner edge of the workspace.
- **Neighboring links are not compared.** Their clearances above are worked out by hand from the same estimates.
- **Wiring and objects on the desk** are not included.
- **Loads** are not covered here. See the [joint loads](joint-loads.md).
