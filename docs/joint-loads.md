# Joint loads

> **Partly out of date since December 30, 2026.** The arm now carries 0.5 kg, has servos in the wrist and simple step drivers in the base, see [D-190 to D-193](decisions.md) and the [$300 arm](low-cost-arm.md). The loads below are for 0.75 kg and the heavier wrist.

The torque and speed each joint needs, for the [joint layout](joint-layout.md) and the [0.75 kg payload in the spec](spec.md#arm). Everything here is calculated from estimated part masses. Nothing has been built or measured.

The assumptions are in [`loads.json`](../hardware/joint-loads/loads.json). If you change them, run the script again and update the tables here.

## Result

- **The shoulder (J2) needs about 10.7 N·m,** or 13.0 N·m if the parts turn out heavy. The payload causes 3.7 N·m of that. The arm's own weight causes the rest.
- **The elbow (J3) needs about 5.2 N·m,** or 6.2 N·m if heavy. It also turns fastest.
- **The other joints need under 2 N·m each.**
- **Speed is as hard as torque.** Moving the full payload at 0.25 m/s takes up to about 11 W at the shoulder and 10 W at the elbow, before gearbox losses.
- **A shorter arm needs less torque but turns faster,** so it needs almost the same power. See [the 400 mm fallback](#the-400-mm-fallback).

Use these values to choose motors and gearing. The heavy column already covers uncertainty in the part masses. It doesn't cover friction or a motor safety margin.

| Joint | Torque, middle masses (N·m) | Torque, heavy masses (N·m) | Full speed (rad/s) | Full speed (rpm) |
|---|---|---|---|---|
| J1 Base turn | 0.9 | 1.1 | 1.56 | 14.9 |
| J2 Shoulder pitch | 10.7 | 13.0 | 1.76 | 16.8 |
| J3 Elbow pitch | 5.2 | 6.2 | 3.03 | 29.0 |
| J4 Forearm roll | 1.7 | 1.8 | 1.57 | 15.0 |
| J5 Wrist pitch | 1.7 | 1.8 | 1.76 | 16.8 |
| J6 Tool roll | 0.2 | 0.2 | 1.57 | 15.0 |

- **Torque** is the largest in any allowed pose, including speeding up. It is measured at the joint, after the gearbox.
- **The largest torque and full speed don't happen together at J2 and J3.** See the next section.
- **J1 carries no weight on a level desk,** so its value is only for speeding up. Bearing friction and an unlevel desk add to it. A 2° tilt adds up to 0.4 N·m.

## Two cases for each motor

Stepper motors lose torque as they turn faster, so check each motor in both cases. Values are for the middle masses, with heavy in brackets.

| Joint | Arm stretched out: torque (N·m) | Speed there (rad/s) | Working area: torque (N·m) | Speed there (rad/s) | Power there (W) |
|---|---|---|---|---|---|
| J2 | 10.7 (13.0) | 0.50 | 7.2 (9.0) | 1.76 | 11.1 (13.8) |
| J3 | 5.2 (6.2) | 0.77 | 3.5 (4.3) | 3.03 | 9.9 (12.2) |

- **Stretched out,** the tool is far from the joint, so a slow joint already moves it at full speed.
- **The working area** is where the gripper points straight down, 160 to 280 mm from the base axis and 20 to 150 mm above the desk.
- **Closer to the edge of the reach,** the elbow is nearly straight and has to turn much faster for the same tool speed. The arm must slow down there.

Power falls almost in step with tool speed, and torque barely changes:

| Tool speed | J2 speed (rpm) | J2 power (W) | J3 speed (rpm) | J3 power (W) |
|---|---|---|---|---|
| **0.25 m/s, used here** | 16.8 | 11.1 | 29.0 | 9.9 |
| 0.15 m/s | 10.1 | 6.8 | 17.4 | 6.0 |
| 0.10 m/s | 6.7 | 4.5 | 11.6 | 4.0 |

## Holding still

This is the torque to hold 0.75 kg without moving, in the worst pose. When power is lost, the gearbox or a brake has to resist it, or the arm drops.

| Masses | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---|---|---|---|---|---|
| Light | 0 | 8.1 | 4.0 | 1.4 | 1.4 | 0.15 |
| Middle | 0 | 9.9 | 4.8 | 1.5 | 1.5 | 0.15 |
| Heavy | 0 | 12.1 | 5.7 | 1.6 | 1.6 | 0.15 |

The worst pose for J2 is the straight, level arm. This shows what the shoulder holds there, with the middle masses:

| Part | Torque at J2 (N·m) |
|---|---|
| Payload | 3.68 |
| J5 drive | 1.20 |
| Gripper | 1.12 |
| J3 drive | 1.03 |
| J6 drive | 0.93 |
| J4 drive | 0.88 |
| Forearm shell | 0.55 |
| Tool connector | 0.32 |
| Upper arm shell | 0.21 |
| **Total** | **9.93** |

Every 100 g saved at the wrist takes 0.34 N·m off the shoulder.

## Other loads

Torque including speeding up, in the worst pose, with the middle masses (N·m):

| Load | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---|---|---|---|---|---|
| No payload | 0.7 | 6.7 | 2.6 | 0.4 | 0.4 | 0.0 |
| 0.5 kg | 0.8 | 9.4 | 4.3 | 1.2 | 1.2 | 0.1 |
| **0.75 kg** | 0.9 | 10.7 | 5.2 | 1.7 | 1.7 | 0.2 |
| 0.75 kg with a [mock sensor](glossary.md) | 1.0 | 11.5 | 5.8 | 2.1 | 2.1 | 0.2 |

The mock sensor is assumed to be 30 mm thick and 0.1 kg. A 7th joint weighs more, and is covered in the [connector requirements](connector-requirements.md#loads).

## The 400 mm fallback

The same calculation with the [shorter fallback links](joint-layout.md#the-400-mm-fallback), middle masses with heavy in brackets. Part masses are kept the same, so the torques are slightly high.

| | 500 mm | 400 mm |
|---|---|---|
| J2 torque, stretched out (N·m) | 10.7 (13.0) | 8.2 (9.9) |
| J2 speed, working area (rad/s) | 1.76 | 2.45 |
| J2 power, working area (W) | 11.1 (13.8) | 10.0 (12.4) |
| J3 torque, stretched out (N·m) | 5.2 (6.2) | 4.2 (5.0) |
| J3 speed, working area (rad/s) | 3.03 | 4.35 |
| J3 power, working area (W) | 9.9 (12.2) | 10.2 (12.6) |

The 400 mm working area is 130 to 180 mm from the base axis, because the arm reaches less far. Both areas stop about 70 mm inside the farthest straight-down point.

## Loads on the connectors

Weight and bending moment at four places along the straight, level arm, holding still with 0.75 kg. Add a margin for bumps and for speeding up.

| Place | Weight, middle (N) | Weight, heavy (N) | Bending, middle (N·m) | Bending, heavy (N·m) |
|---|---|---|---|---|
| Tool flange | 10.6 | 12.0 | 0.8 | 0.8 |
| Wrist center | 16.5 | 19.8 | 1.5 | 1.6 |
| Elbow axis | 28.3 | 35.0 | 4.8 | 5.7 |
| Shoulder axis | 30.7 | 38.5 | 9.9 | 12.1 |

## Assumptions

### Masses

Each value is an estimate in kg. Only the payload is a requirement.

| Part | Light | Middle | Heavy | Basis |
|---|---|---|---|---|
| J2 drive and shoulder | 0.95 | 1.25 | 1.70 | [NEMA-23 motor, 0.72 kg][n23] or [longer, about 1.1 kg][n23long], plus gearing and a housing. Only J1 moves it. |
| Upper arm shell | 0.15 | 0.25 | 0.35 | Guess for a printed part |
| J3 drive | 0.45 | 0.60 | 0.75 | A [tested printed 16:1 planetary drive][drives] weighs about 0.6 kg with its NEMA-17 motor |
| J4 drive | 0.30 | 0.40 | 0.50 | [NEMA-17 motor, 0.285 kg][motors], plus small gearing |
| Forearm shell | 0.12 | 0.20 | 0.30 | Guess for a printed part |
| J5 drive | 0.25 | 0.35 | 0.45 | [NEMA-14 motor, 0.18 kg][motors], plus gearing |
| J6 drive | 0.18 | 0.25 | 0.35 | [Pancake NEMA-17 motor, 0.14 kg][motors], plus gearing |
| Tool connector | 0.05 | 0.08 | 0.12 | Guess |
| Gripper | 0.17 | 0.25 | 0.35 | A [printed parallel gripper for the SO-101][gripper] weighs 0.17 kg |

- **Each motor sits at its own joint.** J4's motor is 50 mm past the elbow. Moving motors toward the base would lower the loads.
- **Wiring** is not a separate item. It is part of the shells.
- **The payload is the held object only.** The gripper's weight comes on top. Its center is assumed to be 20 mm off the tool's axis, which is what loads J6.

[drives]: https://howtomechatronics.com/how-it-works/what-is-the-best-3d-printed-drive-for-your-next-robotic-project/
[motors]: https://www.pololu.com/category/87/stepper-motors
[n23]: https://www.omc-stepperonline.com/p-series-nema-23-bipolar-1-8deg-1-26nm-178-4oz-in-2-8a-2-5v-57x57x56mm-4-wires.html
[n23long]: https://oyostepper.com/goods-77-Nema-23-Stepper-Motor-Bipolar-18-deg-19Nm-269ozin-28A-32V-57x57x76mm-4-Wires.html
[gripper]: https://raw.githubusercontent.com/roboninecom/SO-ARM100-101-Parallel-Gripper/main/docs/specifications.md

### Motion

The spec sets no speed, so these are choices, not requirements.

- **Tool speed is 0.25 m/s,** confirmed by the owner. Where the motors fall short, the arm moves slower with the full payload, and reach and payload stay. See [the elbow's margins](motor-choice.md#elbow). An older robot safety class for small arms used [this speed as its limit][speed]. Citing it here doesn't mean the arm meets any safety standard.
- **Tool acceleration is 1 m/s²,** so it reaches full speed in a quarter of a second.
- **J4, J5 and J6 can turn the tool a quarter turn per second.** This sets the speed of all three.
- **In the worst-pose torques,** one joint speeds up at a time, and no joint alone moves the tool faster than the values above. In the working area, all joints move together.

[speed]: https://www.therobotreport.com/evolving-robot-standards-mean-cobots-implementations/

## How it was checked

Run the calculation from the repository root. It takes about 25 seconds. `mujoco` is optional.

```
pip install numpy mujoco
python hardware/joint-loads/joint_loads.py
```

To try another tool speed, add it in m/s, such as `--tool-speed 0.15`. For the shorter arm, add `--fallback`. To change it for good, edit `tool_speed_m_s` in `loads.json`.

It passed on 2026-12-25 on Linux with Python 3.13:

- The payload alone gives 3.68 N·m at the shoulder at full reach, the same as by hand.
- The whole arm at full reach matches the sum of each part's weight times its distance.
- Torques match a separate model in MuJoCo for 500 random motions.
- The torques in the working area stay below the worst-pose values, for all three sets of masses.

What it leaves out:

- **Gearbox friction, bearing friction and motor margin.** These belong to the motor and gearing choice.
- **The motor's own spinning mass.** It matters more at high gear ratios, so include it once ratios are chosen.
- **Bumps, pushing on objects and emergency stops.** These can load the joints more than normal motion.
- **Real masses.** Weigh the parts, or read them from CAD, and run the script again.
