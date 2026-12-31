# Connector requirements

> **Partly out of date since December 30, 2026.** The arm now carries 0.5 kg, has servos in the wrist and simple step drivers in the base, see [D-190 to D-193](decisions.md) and the [$300 arm](low-cost-arm.md). The loads are now lower, and the elbow motor needs its own four wires, so the plug has to be decided again.

What the common [connector](glossary.md) must carry, fit and pass through, so that links, grippers and added modules can share one design. It covers the [modularity](spec.md#modularity) and [wiring](spec.md#wiring) rules in the spec. The connector itself is designed later.

Loads are calculated from estimated masses. Nothing has been built or measured. The inputs are in [`connector.json`](../hardware/connector/connector.json).

## Summary

| | Requirement |
|---|---|
| **Strength** | 40 N·m bending and 20 N·m twisting |
| **Bolt pattern** | ISO 9409-1-50-4-M6: four M6 bolts on a 50 mm circle, one 6 mm pin |
| **Size** | 63 mm across. The arm-side half is at most 8 mm thick at the wrist. |
| **Power** | 24 V, 10 A continuous |
| **Signals** | One shared two-wire data bus |
| **Plug** | One keyed plug with 4 contacts: 24 V, ground and two data |

- **One size fits every place,** from the shoulder to the gripper. The shoulder sets the strength, and the wrist sets the thickness.
- **Every module that moves carries its own driver or controller.** That is what keeps the plug at 4 contacts.

In this document, the **arm side** is the half nearer the base, and the **module side** is the half that bolts onto it.

## Loads

The largest loads while moving with 0.75 kg, over all joint angles, with the heavy masses from the [joint loads](joint-loads.md#masses). No safety factor is included.

| Setup | Bending at shoulder (N·m) | Twisting at shoulder (N·m) | Bending at elbow (N·m) | Bending at wrist center (N·m) | Bending at tool flange (N·m) |
|---|---|---|---|---|---|
| Arm as designed | 13.0 | 2.0 | 6.2 | 1.8 | 0.9 |
| Mock sensor at the tool | 13.9 | 2.4 | 6.8 | 2.3 | 1.3 |
| Mock sensor at the shoulder | 14.3 | 2.0 | 6.2 | 1.8 | 0.9 |
| 7th joint at the tool | 17.6 | 3.7 | 9.4 | 3.7 | 2.4 |
| 7th joint in the upper arm | 16.7 | 6.3 | 6.2 | 1.8 | 0.9 |
| 7th joint in the upper arm, mock sensor at the tool | 17.6 | **6.9** | 6.8 | 2.3 | 1.4 |
| 7th joint and mock sensor, both in the upper arm | **18.1** | 6.3 | 6.2 | 1.8 | 0.9 |

- **The design load is a little over twice the largest value.** It was set for a 550 mm arm and kept for 500 mm, because a NEMA-23 shoulder can push harder. The factor of 2 is our choice, to cover bumps and sudden stops.
- **Pull and sideways force are small:** 51 N and 54 N at most, before the factor.
- **A 7th joint is assumed to be 80 mm long and 0.75 kg,** like the heavy elbow drive. The mock sensor is assumed 30 mm and 0.1 kg.
- **A 7th joint raises the shoulder load** from 13.0 to between 17 and 18 N·m. A [NEMA-23 shoulder](gearbox-comparison.md#shoulder-j2) can drive that with about our target margin.
- **Check again once the motors are chosen.** A joint pushing against something fixed can load the connector up to that joint's stall torque. The shoulder's must stay below 40 N·m, which limits [how high a NEMA-23 can be geared](gearbox-comparison.md#shoulder-j2).

## Mechanical requirements

1. **Strength:** carry 40 N·m of bending in any direction and 20 N·m of twisting, without cracks or lasting bending. These don't have to act together.
2. **Pattern:** use the [ISO 9409-1-50-4-M6][iso] face: 63 mm outside, four M6 bolts on a 50 mm circle, a 31.5 mm centering recess on the arm side and a [6 mm pin][pin] on the bolt circle. Commercial tools with this pattern can then be bolted on.
3. **One way to fit:** the pin allows only one orientation. Together with the clamped faces, it carries the twisting.
4. **Clamping:** each bolt holds at least 1,000 N, so the faces stay closed at full design load. That is about 1.2 N·m of tightening on a dry M6 bolt, an estimate.
5. **Metal threads:** use captured nuts or metal inserts on the arm side. Bolt heads sit on the module side with washers, and can be reached with a hex key.
6. **Thickness at the wrist:** the arm-side half is at most 8 mm, with nothing sticking out behind it. That leaves **52 mm** between the wrist center and the connector for the J6 motor and gearing. Elsewhere the halves can be thicker behind the same face.
7. **Tilt:** at the largest load without the factor, the two halves tilt by at most 0.1° (0.0017 rad). At the shoulder that moves the gripper about 0.9 mm. This is a working target.
8. **Refitting:** removing and refitting a gripper moves the grasp point by at most 0.5 mm. This is a working target.
9. **Mass:** a complete pair, with bolts and plug, weighs at most 0.12 kg, the heavy value in the joint loads.
10. **Printing:** both halves print in PLA and need no machining.

A smaller pattern would save space, but it loads the print more. This is the pull on one bolt at 40 N·m:

| Bolt circle (mm) | Outside (mm) | Pull on one bolt (N) |
|---|---|---|
| 31.5 | 40 | 1,270 |
| 40 | 50 | 1,000 |
| **50, chosen** | **63** | **800** |

At 1,000 N, the pressure under a 12 mm washer is about 12 MPa. Printed plastic slowly gives way under a steady load, so the test below checks the clamping after a day.

## Where it can go

- **Upper arm:** the 63 mm disc must be at least 81 mm from the elbow axis, or it hits the forearm at full bend.
- **Forearm:** at least 95 mm from the elbow axis. Both distances use the [estimated link sizes](joint-layout.md#how-it-was-checked), and suit links that are printed in two parts anyway. With 175 mm links, that leaves 94 mm to the shoulder axis and 80 mm to the wrist center, which the motor housings share. The [400 mm fallback](joint-layout.md#the-400-mm-fallback) has no room for either.
- **Wrist:** the plug and its wires stay within 40 mm of the tool's axis and at least 52 mm past the wrist center, or they hit the forearm at full bend. There is no room to spare.

## Electrical requirements

1. **Voltage:** 24 V. At 12 V the same power needs twice the current, about 16 A.
2. **Current:** 10 A continuous on the two power contacts.
3. **Data:** one twisted pair, shared by every module, that works at 1 Mbit/s over 2 m. CAN and RS-485 both fit. The choice between them comes with the motor drivers.
4. **Same plug everywhere:** power and data pass through each module to the next one, so adding a module needs no new wires in the arm.
5. **Safe to handle:** the plug fits only one way. The side that carries power from the base has covered contacts.
6. **Stays in:** a clip or cable tie holds the plug, and pulling on the wires doesn't load the contacts.
7. **Swaps:** the plug and threads last at least 100 swaps. This is a working target.
8. **Bus ends:** the 120 Ω end resistor sits on the arm, before the tool connector, so removing a gripper doesn't disturb the bus. The gripper's branch is at most 0.3 m long, the [limit advised for CAN][can].
9. **Stop:** the emergency stop cuts the 24 V at the base, which removes power from every module. Modules then restart, so each joint must be able to find its position again.

### Why each module has its own driver

| Option | Contacts needed near the base | Effect |
|---|---|---|
| Drivers in the base | 4 for each stepper, so 24 for J2 to J6 and a 7th joint, plus the gripper | A new motor needs new wires through the whole arm, which breaks the spec's wiring rule |
| **Driver in each module** | **4 in total** | Any module fits any place. Each one needs a small board. |

[Boards that mount on a NEMA-17 motor][driver] exist for about $12. They take 12 to 24 V and connect by CAN or RS-485. A [version for NEMA-23 motors][driver57] costs about $18. At those prices, the six arm joints need about $78 of the [testbed budget](spec.md#testbed-system). This shows that the option is available, and isn't a choice of driver.

### Power estimate

This is for everything past the base, with all joints at full load at once. It is higher than normal use.

| Use | Power (W) |
|---|---|
| Heat in 5 steppers, 11 W each, and a NEMA-23, 18 W | 73 |
| Moving the arm: 43 W of motion at 60% efficiency | 72 |
| Gripper | 40 |
| Electronics, 1 W for each of 8 devices | 8 |
| **Total** | **193 W, or 8.0 A at 24 V** |

- **Heat per stepper** comes from [listed motors][motors] with both windings at rated current: 9.5 W for a 1.7 A NEMA-17 and 10.8 W for a 1 A pancake. The NEMA-23 value is for a [1.9 N·m motor at 2.8 A][n23].
- **Efficiency** is an assumption. Update it when the gearing is chosen.
- **Wire:** 18 AWG loses about 0.4 V to the tool at 10 A over 1 m.

### Data estimate

Eight drives with a command and a reply each, plus a future 6-axis force sensor, use about 49% of a 1 Mbit/s CAN bus at 200 updates a second.

### A plug that would fit

The [XT30(2+2)][xt30] has two power and two signal contacts. A seller lists it at 15 A continuous, 16 to 20 AWG wire, 1,000 cycles and under €1. It has no latch, so it would need the clip in requirement 6. The final choice belongs to the connector design.

## What each module needs

| Module | How it connects |
|---|---|
| **Servo gripper** | A small board turns 24 V into the servo's voltage, and bus messages into servo commands. The gripper gets at most 40 W, enough for a [12 V servo that draws 2.7 A when stalled][servo]. |
| **Stepper gripper** | A stepper driver on the bus, like the arm's joints, within the same 40 W |
| **Mock sensor** | The same face on both ends, and a cable that passes power and data straight through. It has no working electronics, and is labeled as a mock-up. |
| **7th joint** | The same face on both ends, its own driver on the bus, and a cable with enough slack for its full turn |
| **Commercial tool** | Bolts on directly. Its wiring needs an adapter. |

- **Bolts in thin modules:** there is no room to insert bolts from inside a 30 mm module. The mock sensor therefore has plain holes, and longer bolts of about M6×45 pass through it into the arm side.
- **Thicker modules** leave about 35 mm free behind the bolt heads, or open sides, for the bolts and a hex key. This is an estimate.

## Wiring harness

- The harness splits at every connector, next to the bolted joint, and can run [outside the arm](decisions.md).
- A module can be unplugged and unbolted without opening the arm or cutting a tie that holds other wires.
- Wires that cross J4 or J6 have slack for the full turn in the [joint limits](joint-layout.md#joints).
- The center of the connector may stay closed. No requirement depends on wires passing through it.

## How to test the printed connector

1. Hang a weight on a bar bolted to the connector until it carries 40 N·m, such as 8.2 kg at 0.5 m. Repeat with the bar turned 45° and 90°. Look for cracks and gaps.
2. Twist it with 20 N·m.
3. Measure the tilt at 20 N·m against requirement 7.
4. Leave it at 20 N·m for 24 hours, then check that the bolts are still tight.
5. Remove and refit a gripper ten times, and measure how far the grasp point moves.
6. Run 10 A through the plug for 30 minutes. Stop if it gets too hot to touch.

Keep hands and feet clear of the weight, and wear eye protection.

## How this was checked

Run the calculation from the repository root. It takes about 30 seconds on four cores. `mujoco` is optional.

```
pip install numpy mujoco
python hardware/connector/connector_loads.py
```

It passed on 2026-12-25 on Linux with Python 3.13:

- Joint torques match the [joint loads script](../hardware/joint-loads/joint_loads.py) for 300 random motions.
- With a 7th joint and mock sensor added, they match a separate MuJoCo model for 300 random motions.
- Bending at rest matches the joint loads at all four places.

What is still uncertain:

- **The ISO standard itself was not read.** Its dimensions come from the linked pages. Check the pin position and recess depth against the standard or a real tool before designing the part.
- **Strength, tilt and clamping in printed plastic** are not calculated. The test above settles them.
- **Connectors inside the links are not in the joint loads.** Only the one at the tool is. Add the others once their places are set.
- **Bumps and emergency stops** are covered only by the factor of 2.

[iso]: https://www.graspmonkey.de/en/blogs/news/iso-9409-1-die-schnittstelle-zwischen-roboter-und-werkzeug
[pin]: https://licw-pneumatic.com/iso-9409-1-robot-wrist-flange-adapter-plates-50mm-63mm-80mm-100mm-eoat/
[can]: https://ti.com/document-viewer/lit/html/SLOA101B/the-can-bus-sloa1018223
[n23]: https://www.omc-stepperonline.com/nema-23-bipolar-1-9nm-269-06oz-in-2-8a-57x57x76mm-4-wires-8mm-shaft-23hs30-2804s2
[driver]: https://electropeak.com/mks-servo42d-nema17-closed-loop-stepper-motor-driver
[driver57]: https://electropeak.com/mks-servo57d-nema17-closed-loop-stepper-motor-driver
[motors]: https://www.pololu.com/category/87/stepper-motors
[xt30]: https://bto.pl/en/pakiety-akumulatorow/komponenty-do-pakietow/zlacza-wtyczki-gniazda/657,amass-xt30-f-2-2-female-connector
[servo]: https://www.waveshare.com/st3215-servo.htm?sku=33014
