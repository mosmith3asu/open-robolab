# Joint layout

The arm's joint order, link lengths and joint limits, set for the [reach and payload in the spec](spec.md#arm). All results are calculated. Nothing has been built or measured.

The numbers for code are in [`layout.json`](../hardware/joint-layout/layout.json), in meters and radians. If you change them, update the tables here too.

## Result

- **Reach is 550 mm** from the shoulder axis to the grasp point, with the arm straight.
- **With the gripper straight down, it reaches 153 to 400 mm** from the base axis, 20 mm above the desk. This matters most for picking things up.
- **The gripper can point straight down up to about 280 mm above the desk.** Higher than that, it has to tilt.

![Side and top views of the workspace](images/joint-layout-workspace.png)

## Joints

The order is the common industrial one: three joints place the wrist, and three turn the gripper.

| Joint | Motion | Turns about | Limits (degrees) | Limits (rad) |
|---|---|---|---|---|
| J1 | Base turn | Vertical axis | ±170 | ±2.967 |
| J2 | Shoulder pitch | Sideways axis | ±110 | ±1.920 |
| J3 | Elbow pitch | Sideways axis | ±135 | ±2.356 |
| J4 | Forearm roll | Forearm's length | ±170 | ±2.967 |
| J5 | Wrist pitch | Sideways axis | ±110 | ±1.920 |
| J6 | Tool roll | Tool's length | ±180 | ±3.142 |

- **Zero pose:** the arm points straight up.
- **Base frame:** on the desk under the J1 axis, with x forward, y left and z up.
- **Positive direction:** J2, J3 and J5 bend the arm forward. J1, J4 and J6 turn counterclockwise, seen from above in the zero pose.
- **Example:** (0, 90, 0, 0, 0, 0) degrees is the straight arm in the plot. (0, 31, 87, 0, 63, 0) is the working pose, rounded.

## Lengths

| From | To | Length (mm) |
|---|---|---|
| Desk | Shoulder axis (J2) | 170 |
| Shoulder axis (J2) | Elbow axis (J3) | 200 |
| Elbow axis (J3) | Wrist center | 200 |
| Wrist center | Tool flange | 60 |
| Tool flange | Grasp point | 90 |

- The wrist center is where the J4, J5 and J6 axes cross.
- There are no sideways offsets. In the zero pose, every length lies on the J1 axis.
- The 170, 60 and 90 mm lengths are estimates of the space the motors and gripper need.

## Why this layout

- **The last three axes cross at one point.** Most commercial arms do this. It lets software solve the joint angles for a gripper position [with direct equations](https://en.wikipedia.org/wiki/Donald_L._Pieper), without searching for them.
- **Upper arm and forearm are equal.** This gives the widest straight-down range at desk height. A 20 mm difference either way costs about 6 mm, so there is room to adjust.
- **Shoulder height is close to the tool's length.** The wrist is then near shoulder height when the gripper is at the desk, where the arm reaches farthest.
- **The limits are symmetric.** The arm can also lean over backward, so it covers the narrow gap behind it that J1 can't turn to.

This table shows the straight-down range in mm for other choices. Only the listed value changes.

| Option | 20 mm above desk | 100 mm | 200 mm |
|---|---|---|---|
| **Chosen** | 153–400 | 131–391 | 80–353 |
| Upper arm 180, forearm 220 | 158–399 | 136–391 | 80–353 |
| Upper arm 220, forearm 180 | 158–399 | 136–391 | 80–354 |
| Tool 30 mm longer, both links 185 | 139–368 | 100–353 | 80–286 |
| Shoulder 140 high | 150–398 | 107–384 | 61–329 |
| Shoulder 200 high | 150–398 | 145–396 | 87–370 |
| J3 limit ±120° | 200–400 | 184–391 | 87–353 |
| J3 limit ±150° | 104–400 | 101–391 | 80–353 |
| J5 limit ±90° | 153–400 | 131–383 | 113–287 |
| J5 limit ±120° | 153–400 | 131–391 | 80–357 |

- **J3 stops at ±135°** because folding further brings the links together near the elbow. ±150° would reach 49 mm closer to the base, but needs links set side by side.
- **J5 stops at ±110°.** ±90° loses range higher up, and ±120° adds almost nothing.
- **J1, J4 and J6** stop short of endless turning so that the wiring can follow them.

For comparison, [PAROL6](https://source-robotics.github.io/PAROL-docs/page2_2) has 250° of travel at its base, 141° at the shoulder and 180° at the elbow. Ours is 340°, 220° and 270°. That is ambitious, and the joint designs have to confirm it.

## What the arm design must respect

- **Elbow:** at ±135°, the two link center lines are only 77 mm apart at 100 mm from the elbow. With the link sizes assumed below, the first 97 mm of each link must be narrower or sit beside the other.
- **Wrist:** at ±110°, the forearm and hand need about 54 mm from the wrist center to clear each other. The flange is at 60 mm, so there is little to spare.
- **Wrist length:** the J6 motor, its gearing and half a connector must fit in 60 mm. Each extra millimeter comes off the links, or adds to the reach and the load.
- **Printing:** 200 mm between axes, plus the joint housings, is likely to be longer than the 220 mm bed. Plan each link as at least two parts.
- **Added modules:** a mock sensor or 7th joint makes the arm longer than 550 mm by its own thickness. The load grows with it.

## How it was checked

Run the check from the repository root. It takes about 20 seconds and also redraws the plot. `mujoco` is optional.

```
pip install numpy matplotlib mujoco
python hardware/joint-layout/check_layout.py
```

It passed on 2026-12-25 on Linux with Python 3.13:

- The straight arm measures 550 mm, and none of 300,000 random poses goes past that.
- Random poses of all six joints land on the plotted area.
- Positions and gripper angles match a separate model in MuJoCo for 2,000 random poses.
- Every straight-down pose puts the grasp point on its target.

What the check leaves out:

- **Clearances use rough shapes with estimated sizes.** Radii are 60 mm for the base, 45 mm for the upper arm, 35 mm for the forearm and 40 mm for the hand, with 50 mm fingers. Real parts will change the inner edge of the workspace.
- **Neighboring links are not compared.** Their clearances above are worked out by hand from the same estimates.
- **Wiring and objects on the desk** are not included.
- **Loads** are not covered. The joint load calculation comes next, and may change the lengths.
