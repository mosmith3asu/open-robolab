# A $300 arm

**Decided on December 30, 2026: this arm with printed gears and a NEMA-23 shoulder** ([D-190 to D-193](decisions.md)). Belts were compared and not chosen. Prices are from December 2026 shop pages or saved copies, without tax, and without shipping except where a price includes it. **Nothing has been bought, built or measured.** "Present design" below means the one before this decision, priced in the [cost review](cost-review.md).

## Result

| | Present design | $300 design | $300 design, with motor position sensors |
|---|---|---|---|
| **Arm and gripper, all new** | **$482** | **$289** | **$317** |
| Power and safety, all new | $100 | $94 | $94 |
| Total, all new | $582 | $383 | $411 |
| Left to buy, using parts on hand | $406 | $252 | $292 |

- **The arm itself can be under $300. With the power and safety parts it can't,** unless it becomes a much smaller arm like the [SO-101](cost-review.md#how-cheaper-printed-arms-do-it).
- **The whole testbed costs about $618 new with the chosen geared arm,** a driver fan and the pegboard table, see the [budget table](supporting-hardware.md#budget). The earlier design came to about $772.
- **There is only $11 to spare.** About $71 of the $289 is our estimate, and shipping comes on top.
- **Don't save on the power and safety parts.** They are the emergency stop, its relay, the fuses, the mains box, the supply and the clamps.

## The same design with printed gears

**Gears are slightly cheaper than belts, and were chosen.** All other changes below stay: servo wrist, simple drivers and 0.5 kg.

| Shoulder and elbow | Arm itself, all new | With power and safety | Left to buy | Shoulder margin, heavy masses, 0.5 kg |
|---|---|---|---|---|
| Gears, NEMA-17 shoulder at 45:1 | **$279** | $373 | $242 | 1.3 and 1.2 |
| **Gears, NEMA-23 shoulder at 36:1, chosen** | **$287** | $381 | $260 | 1.4 and 2.0 |
| The same with a steel hub on the shoulder motor | $303 | $396 | $275 | 1.4 and 2.0 |
| Belts, NEMA-17 shoulder at 45:1 | $289 | $383 | $252 | 1.6 and 1.5 |

- **It keeps the approved [shoulder test joint](test-joint.md),** its motor and its print files.
- **The shoulder sinks when power is lost** instead of falling, at about 3° per second by calculation.
- **The elbow margin is 1.6 and 1.4** with heavy masses, against 1.8 and 1.6 with belts, because gears waste more power.
- **Correction on December 31, 2026: the shoulder margins above are too high for an A4988 set to 1.5 A.** That limit is the peak of a sine, which gives about 70% of the torque assumed here. With heavy masses, the shoulder's margin becomes 1.0 and 1.4, or 1.3 and 1.9 at the driver's 2.0 A maximum. J1 stays above 1.9, and J3 is 1.5 and 1.4. The [test joint](test-joint.md#driver-cooling-and-relay) shows which driver the shoulder needs ([D-203](decisions.md)).
- **Stronger shoulder motor since January 2, 2027: the 23HS30-2804S2** ([D-280](decisions.md)), for $0.58 more, which the table above leaves out. With heavy masses, its calculated margin on an A4988 is 1.5 at a 1.0 A peak and 2.0 at 1.4 A, from the [maker's graph][s2curve]. At full speed, a cross-check with another maker's motor gives only 1.1, so the test joint has to settle that.
- **With that motor and an MG995 in the gripper** ([D-281](decisions.md)), the chosen arm adds up to about $282 all new, or $376 with power and safety, and $247 is left to buy.
- **With the first motor, an A4988 at 1.5 A runs the NEMA-23 below its 2.8 A rating.** At 1.0 A the margin falls to about 1.0, so cooling is a must. A larger driver at 2.0 A costs about $12 more and gives 1.9 and 2.5.
- **The $287 needs a printed hub on the shoulder motor.** [D-101](decisions.md) chose a steel one, so test a printed hub first. $279 also needs a new 45:1 gearbox.
- **It assumes the [recommended savings](cost-review.md#recommended):** gear pins cut from an 8 mm rod, and one thin bearing at each joint with a small bearing opposite. The small J3 planets keep their bearings.
- **Motor sensors added later cost about $46,** with the larger driver for the NEMA-23.
- **Leaving out J4 would save about $25 more,** but the gripper could no longer point in every direction.

The rest of this page describes the belt version.

## Do belts help?

**Yes, but mostly by making the arm lighter. They don't save money.**

| At the shoulder and elbow | Bought parts |
|---|---|
| Printed gears, as planned | About $79 |
| Printed gears, with the [recommended savings](cost-review.md#recommended) and steel motor hubs | About $65 |
| The same with printed motor hubs | About $51 |
| Belts with printed pulleys | About $60 |

- **The elbow motor can sit next to the shoulder.** The arm no longer lifts it. Together with a light servo wrist, this cuts the shoulder's load from about 14 to 10 N·m with heavy masses.
- **Belts waste less power.** One [test][drives] measured 95 to 97% when tight, against 78 to 95% for printed planetary gears.
- **A belt joint can turn on a plain 8 mm rod** in two 608 bearings. The large thin bearings go away.
- **Belts need more room.** 45:1 takes two steps of about 6.7:1, so the last shoulder pulley is about 140 mm across.
- **Belts hold less when power is lost.** The motor resists less, and with heavy masses the shoulder would fall in the worst pose instead of sinking. It needs a spring, a parked rest pose or a brake.

These points are the reason the [spec](spec.md#drivetrain) asks for before using a belt.

## The design

| Joint | Drive |
|---|---|
| J1 base | 17HS19 motor, printed gears, 8:1, as planned |
| J2 shoulder | 17HS19 motor, two belt steps, 45:1 |
| J3 elbow | 17HS19 motor beside the shoulder, two belt steps, 36:1, the last along the upper arm |
| J4, J5 and J6 | One [Waveshare ST3215][st] servo each |
| Gripper | An MG995 servo with its own 6 V converter, since January 2, 2027 ([D-281](decisions.md)) |
| Control | One ESP32-S3 board and simple A4988 step drivers in the base. The servos share one data line |

The parts and prices are in [`low_cost_arm.csv`](../hardware/arm-parts/low_cost_arm.csv).

## What has to change

| Change | Why | What it gives up |
|---|---|---|
| **Payload 0.5 kg instead of 0.75 kg** | One servo per wrist joint, and a NEMA-17 at the shoulder | A third of the payload. Reach stays 500 mm |
| **Servos in the wrist** | Replaces three motors, gearboxes and drivers. The gripper loses its own board | The spec allows servos only in the gripper |
| **NEMA-17 at the shoulder** | Saves $8, and an A4988 can run it | Little motor reserve |
| **Belts at the shoulder and elbow** | See above | The spec prefers gears |
| **Simple step drivers in the base** | $12 for four, against $77 for six with sensors | Lost steps go unnoticed until a sensor is added |
| **Shoulder, upper arm and elbow become one unit** | The elbow belt runs through the upper arm | Only the wrist and gripper parts can be swapped, through the servos' own 3-pin plugs. The [common connector](connector-requirements.md) has to be redesigned |

## Will the motors be strong enough?

Motor margin at 500 mm reach and 1.5 A per motor. The arm stalls below 1, and we aim for 1.5. The second number is the [cross-check](motor-choice.md#how-good-the-numbers-are) with another motor graph.

| Payload | Masses | J2 shoulder | J3 elbow | Highest wrist load |
|---|---|---|---|---|
| **0.5 kg** | Middle | 1.9 and 1.8 | 2.3 and 2.0 | 1.2 N·m |
| **0.5 kg** | Heavy | 1.6 and 1.5 | 1.8 and 1.6 | 1.4 N·m |
| 0.75 kg | Middle | 1.6 and 1.6 | 1.9 and 1.7 | 1.6 N·m |
| 0.75 kg | Heavy | 1.4 and 1.3 | 1.6 and 1.4 | 1.8 N·m |

- **The elbow gets better than today,** where it is 1.0 and 0.9 with heavy masses at 0.75 kg.
- **The drivers need heat sinks and a fan** for 1.5 A. At 1.0 A without a fan, the shoulder falls to 1.1 with heavy masses.
- **The wrist servos are the limit at 0.75 kg.** The ST3215 is rated at 0.98 N·m. One [test][st-test] held 1.47 N·m for over an hour at 48 °C, and saw the servo cut its force at 1.96 N·m. With the gripper pointing down, the load is only 0.3 N·m.
- **The same test measured 0.87° of slack** in the servo. That moves the gripper about 2 mm at J5.
- **For 0.75 kg at the shoulder,** a NEMA-23 and a larger driver add about $22 and raise the margin to 2.4. The wrist limit stays.

## Adding sensors later

- **Motor sensors:** screw a [SERVO42D](driver-choice.md) onto the back of each of the three motors. Buying them later costs $40 with a CAN board. The motors have the rear shaft it needs, the belts stay the same, and an earlier version of the firmware, in the Git history before D-210, talks to this type of driver. They notice lost motor steps.
- **Joint sensors:** a $3.50 AS5600 on each axle also notices a belt that jumps a tooth, which a motor sensor can't. Leave a pocket for it in the first print.
- **The servos already report their position.**
- **Until then,** home the arm at every start, and check a home switch between tasks.

## Other designs we priced roughly

| Design | Arm itself, all new | Why not |
|---|---|---|
| Simple steppers at all six joints | About $303 | Heavier wrist, so it still needs the NEMA-23, and four wires per wrist motor |
| Servos at all joints, belts at the shoulder and elbow | About $278 | Two servos would hold the shoulder above their rated torque, and it is slower |

These two are sums of the same prices and estimates, without a parts list in the repository.

## How it was checked

```
python hardware/arm-parts/check_low_cost_arm.py
```

It needs `numpy`, takes under a minute and ran on 2026-12-31 on Linux. It adds up the parts and repeats the [joint loads](joint-loads.md) and [motor margins](motor-choice.md) with this design's masses.

What is uncertain:

- **The masses are our estimates.** There is no drawing of this arm yet.
- **The first shoulder belt is close to its limit.** It pulls with about 42 N. One [data sheet][gt2] gives 27 N for a 6 mm belt, so about 46 N for the 10 mm belt used here. A wider belt or a larger motor pulley fixes this.
- **The last belt pulls with about 120 N.** We found no rating for the exact 5M belt priced here.
- **Printed motor pulleys are untested.** They press on the motor shaft's small flat, so test one under load first. A tooth can also jump if the belt is loose.
- **A small fan for the drivers is not in any of these prices.**
- **The belt lengths are not chosen,** and the price for each length was not checked.

[drives]: https://howtomechatronics.com/how-it-works/what-is-the-best-3d-printed-drive-for-your-next-robotic-project/
[s2curve]: https://files.omc-stepperonline.com/23HS30-2804S2_Torque_Curve.pdf
[st]: https://www.waveshare.com/st3215-servo.htm?sku=22414
[st-test]: https://robonine.com/testing-of-feetech-sts3215-servomotor-backlash-repeatability-and-torque/
[gt2]: https://www.handsontec.com/dataspecs/gt2-belt-B.pdf
