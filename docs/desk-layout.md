# Desk layout

Where everything in the [testbed](glossary.md) sits, for the [500 mm arm](joint-layout.md) on a pegboard with walls on three sides. All results are calculated. Nothing has been built or measured.

The numbers for code are in [`desk_layout.json`](../hardware/desk-layout/desk_layout.json), in meters and radians. If you change them, update the tables here too.

## Result

- **The robot's part fits on a 1200 × 600 mm table,** a common size ([example](https://www.ikea.com/de/en/p/lagkapten-adils-desk-white-s29416758)). The pegboard reaches about 10 mm past it on three sides.
- **The leader arm and a monitor need about 660 mm more table to the right,** or a second table. The keyboard or a gamepad needs none.
- **The arm reaches the whole task area,** 300 × 140 mm, with the gripper straight down, from 10 to 100 mm above the pegboard.
- **The mock sensor still fits.** With its 30 mm added to the arm, the whole task area stays in reach.
- **The arm must be clamped down,** and its joints need tighter [working limits](#working-limits) here.

![Desk layout from above](images/desk-layout.png)

## Positions and sizes

Positions are in the arm's base frame: the origin is on top of the pegboard under the J1 axis, x points forward, away from the open front, and y points left. The table's top is 24 mm lower.

| Item | x (mm) | y (mm) | Size, x × y × height (mm) | Basis |
|---|---|---|---|---|
| Pegboard | −110 to 499.6 | −609.6 to 609.6 | 609.6 × 1219.2 | Common sheet, 24 × 48 inches |
| Arm base plate | −100 to 100 | −100 to 100 | 200 × 200, shoulder axis at 170 | Estimate, fits a 220 mm print bed |
| **Task area** | 150 to 290 | −150 to 150 | 140 × 300 × 100 | Set by the arm's reach |
| Leader arm base | −60 to 60 | −1060 to −940 | 120 × 120 × 85, on the table | Estimate, half the arm's scale |
| Emergency stop | −60 to 20 | −714.6 to −614.6 | 80 × 100 × 80, outside the right wall | [Supporting hardware](supporting-hardware.md#positions-and-sizes) |
| Screen | 410 to 500 | −1270 to −730 | 90 × 540 × 450, on the table | [Supporting hardware](supporting-hardware.md#positions-and-sizes) |
| Electronics | −20 to 110 | 125 to 445 | 130 × 320 × 70, **under** the table | [Power box](supporting-hardware.md#power) |

The clamps, lamp, monitor stand and power are in [supporting hardware](supporting-hardware.md), and the [cameras](cameras.md) have their own page.

## Enclosure

The owner chose a brown pegboard as the table top, gray pegboard walls on three sides, and a brace between the tops of the side walls ([D-260](decisions.md)). Cameras, lights and other items can then be attached anywhere. **Nothing has been built, and how stiff the walls are is untested.**

| Part | x (mm) | y (mm) | Size, x × y × height (mm) |
|---|---|---|---|
| Rear wall | 499.6 to 504.6 | −609.6 to 609.6 | 5 × 1219 × 610 |
| Left wall | −110 to 499.6 | 609.6 to 614.6 | 610 × 5 × 610 |
| Right wall | −110 to 499.6 | −614.6 to −609.6 | 610 × 5 × 610 |
| Brace | −129 to −110 | −633.6 to 633.6 | 19 × 1267 × 38 |

- **Three sheets of 48 × 24 inches are enough:** the table top, the rear wall, and one sheet cut in half for the side walls.
- **Hardboard with 1/4 inch holes, 1 inch apart.** The walls are painted matte gray ([D-261](decisions.md)), so they don't shine into the camera.
- **Wood strips, 19 mm high, lift the board off the table,** so that pegs and bolts fit under it. More strips stiffen the walls from outside. They aren't designed yet.
- **The arm can reach the rear wall and the brace** when it is stretched far forward or leans back. The [collision check](collision-check.md) refuses those poses. While it works in the task area it stays at least 70 mm away.

## Clearances

| Clearance | Value |
|---|---|
| Area the moving arm can sweep, x | −193 to 533 mm |
| Area the moving arm can sweep, y | −453 to 453 mm |
| Highest point of the arm | 703 mm |
| Arm to leader arm base | 511 mm |
| Arm to emergency stop | 216 mm |
| Arm to screen | 314 mm |
| Arm to the operator's hand on the leader arm, both arms in the same pose | 709 mm |
| Same, with the leader's base turn 20° ahead | 657 mm |
| Operator's hand on the leader arm to the emergency stop | 54 mm |
| Operator's hand on the leader arm to the screen | 114 mm |
| Operator's hand on the leader arm to the right wall | 129 mm |
| Arm to the side walls | 157 mm |

What this means when you set up:

- **Leave 50 mm free behind the desk.** The stretched arm passes the rear edge by 33 mm.
- **Keep the space up to 750 mm above the desk clear** of shelves and lamps. The [scene camera](cameras.md) stands in the rear left corner, which the arm can't reach.
- **Leave about 150 mm free to the right of the desk.** The operator's hand passes that edge.
- **Don't stand or lean behind the arm base.** The folded arm can pass the front edge by 83 mm there. The operator sits to the right, behind the leader arm.
- **Keep hands out of the enclosure when the arm runs by itself.** The right wall now separates the operator's hand on the leader arm from the arm, but the front is open.

## Working limits

The arm's [full joint limits](joint-layout.md#joints) would let it reach past the front and into the walls. Here, use these narrower limits:

| Joint | Limits (degrees) | Needed for the task area, gripper straight down |
|---|---|---|
| J1 | ±50 | −45 to 45 |
| J2 | −20 to 100 | 1 to 71 |
| J3 | 20 to 135 | 32 to 129 |
| J4 | ±90 | 0 |
| J5 | 0 to 110 | 22 to 88 |
| J6 | ±120 | 0 |

- J6 stops at ±120° so that the [wrist camera](cameras.md#wrist-camera) can't hit the forearm. That still covers every direction for a two-finger gripper, which looks the same after half a turn.
- They belong in the config file, so that another setup can use others.
- Teleoperation must also stop the arm when it falls more than 20° behind the leader's base turn. [Motion control](motion-control.md#safety-rules) can do this. The leader arm's program has to ask for it.

## Why this layout

- **The arm and the leader arm face the same way.** Pushing the leader forward then moves the arm forward, so nothing is mirrored. An arm at the rear, facing the operator, would also reach toward them.
- **The arm sits at the front edge.** Stretched forward, it tries to lift that edge of its base plate, and that is where the desk lets you clamp it.
- **The leader arm is outside on the right** ([D-262](decisions.md)), with the emergency stop on the outer side of the right wall, by the operator's left hand. Inside, the leader arm's reach would overlap the arm's or hit the wall. A left-handed operator can mirror the whole layout, because the arm is symmetric.
- **The task area is close to the largest that fits.** Its corners are 326 mm from the base axis, and the arm allows 340 mm. With the mock sensor, that drops to 332 mm.
- **The electronics go under the table,** out of the arm's way.

## Clamping the base

The largest calculated shoulder load is 13.0 N·m, [with heavy parts](joint-loads.md#result). With the clamps 180 mm behind the front of the plate, they must hold about 72 N in total. At the [connector's 40 N·m limit](connector-requirements.md), that is 222 N. One clamp alone can carry [most of it](supporting-hardware.md#clamps) when the arm turns sideways. This ignores the arm's own weight, which helps.

## Limits of this layout

- **Full speed isn't available everywhere.** The motors were sized for 0.25 m/s between 160 and 280 mm from the base axis. Within the same joint speeds, 93% of the task area allows 0.25 m/s in every direction. The rest needs less, down to 0.15 m/s.
- **Higher up, the reach shrinks.** At 150 mm the arm covers 99% of the task area with the gripper straight down, and at 200 mm 89%.
- **The [400 mm fallback arm](joint-layout.md#the-400-mm-fallback) covers only 53% of the task area.** It would need a smaller one.

## How it was checked

Run the check from the repository root. It takes about 15 seconds and also redraws the plot.

```
pip install numpy matplotlib
python hardware/desk-layout/check_desk_layout.py
```

It passed on 2027-01-01 on Linux:

- Every point on a 10 mm grid of the task area, at 10 heights, has an allowed straight-down pose inside the working limits.
- The sweep and clearances come from about 200,000 sampled poses, with extra ones at the joint limits. A second sample changed the clearances by 1 mm at most.

What the check leaves out:

- **The link sizes are estimates,** the same ones as in the [joint layout](joint-layout.md#how-it-was-checked). Held objects, wiring and the base plate aren't included.
- **The leader arm isn't designed yet.** The check assumes half the arm's scale, the same joints and limits, and a hand of 50 mm radius.
- **Cameras** aren't part of this check. They have [their own](cameras.md#how-it-was-checked).
- **The lamp, clamps and monitor stand** are checked in [supporting hardware](supporting-hardware.md#how-it-was-checked).
