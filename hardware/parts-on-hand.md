# Parts on hand

Parts already available for the build. The testbed budget still counts each one at full price. This is not the arm's parts list.

- **Source** says where the specs come from: `datasheet`, `label`, `measured`, or `unconfirmed`.
- Lengths are in millimeters, torque in N·m, current in amperes per phase.

## Motors

| Model | Size | Count | Holding torque (N·m) | Rated current (A) | Body length (mm) | Shaft | Source |
|---|---|---|---|---|---|---|---|
| 17HS19-2004S1 (StepperOnline) | NEMA-17 | 3 | 0.59 | 2.0 | 48 | 5 mm, 24 mm long, 15 mm flat | [datasheet][m1], [maker's page][m1p] |
| 17HS4401 (maker not on label) | NEMA-17 | 1 | 0.40 to 0.43 | 1.7 | 40 | 5 mm | unconfirmed: [listing A][m2a], [listing B][m2b] |

- Model numbers were read from the motor labels, and both motors turn 1.8 degrees per step.
- 17HS19-2004S1: 1.6 ohm and 3.0 mH per phase, 390 g. No torque-speed curve found yet.
- 17HS4401: 1.5 ohm and about 2.8 mH per phase (the inductance is from the 17HS4401S listing), 220 g. Several makers use this number, and [one version][m2c] is only 0.14 N·m at 0.7 A with 4 ohm coils. The owner measured 1.5 ohm on this one, which fits the stronger version. Its torque hasn't been measured.
- No NEMA-14 or NEMA-23 on hand.

[m1]: https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/17HS19-2004S1_Full_Datasheet.pdf
[m1p]: https://www.omc-stepperonline.com/5pcs-of-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-and-connector.html
[m2a]: https://www.datasheetcafe.com/17hs4401-datasheet-stepper-motor/
[m2b]: https://datasheetspdf.com/datasheet/17HS4401S.html
[m2c]: https://www.digikey.ca/en/products/detail/olimex-ltd/SM-17HS4401/25823679

## Motor drivers and control boards

| Model | Count | Key specs | Source |
|---|---|---|---|
| A4988-type plug-in driver, red, marked HW-134 | 4 | Step and direction inputs, 8 to 35 V, about 1 A per phase without cooling and 2 A at most | photo; specs from [the same chip on another board][a1] |
| A4988-type plug-in driver, green, no model marking | 4 | Probably the same as above. Its parts and layout match, but the heat sink hides the chip | photo, unconfirmed |
| CNC Shield V3.00 | 1 | Holds four plug-in drivers, 12 to 36 V | label |
| Arduino Uno style board, under the shield | 1 | Model not visible | photo, unconfirmed |
| ESP32-S3 board | 1 | Use a XIAO ESP32-S3, which the [joint firmware](../docs/test-joint-firmware.md) is written for | as reported by the owner |
| ULN2003 board, marked 2PH64011A | 1 | 5 to 12 V, for small 5-wire steppers | label |

- **None of these can replace the [planned drivers](../docs/driver-choice.md).** They have no CAN connection, can't read the motor's position, and need four motor wires each through the arm. The shoulder also needs 2.4 A, more than an A4988 can give.
- **The shield and A4988 drivers can turn a NEMA-17 on the bench,** for example to check that the motors on hand work or to run a printed gearbox lightly. At about 1 A, a 17HS19-2004S1 gives roughly half its torque.
- **One runs the [shoulder test joint](../docs/test-joint.md#driver-cooling-and-relay)** since D-192, with a heat sink and fan, at a lower current than first planned.
- **Using them only at the NEMA-17 joints isn't recommended either.** Calculated margins at 0.25 m/s with the heavy masses, where below 1 the motor stalls and we aim for 1.5:

  | Joint | A4988 at 1.0 A, no fan | A4988 at 1.5 A, with cooling | Planned driver |
  |---|---|---|---|
  | J1 | 0.9 to 1.3 | 1.4 | 1.4 to 1.8 |
  | J3 | 0.95 to 1.0 | 0.95 to 1.1 | 0.95 to 1.1 |
  | J4 | 1.3 to 1.7 | 1.7 to 1.9 | 1.7 to 2.0 |
  | J5, J6 | 1.7 to 2.3 | Not needed | The same |

  - **Torque isn't the main problem.** Without a position sensor, the arm can't notice lost steps, and every position after that is wrong.
  - **It saves nothing.** In the base, they need four wires per motor through the arm, against the [connector rules](../docs/connector-requirements.md#why-each-module-has-its-own-driver). In each module, they need a small CAN controller, about $12, which is what a SERVO42D costs.
  - The numbers come from [`motor_choice.py`](motor-choice/motor_choice.py) with a lower current limit.
- **The ULN2003 board doesn't fit any motor in this project.**
- Before use, set each driver's current limit, and never plug or unplug a motor while the power is on.

[a1]: https://www.pololu.com/product/1182

## Power supplies

| Model | Count | Voltage (V) | Current (A) | Source |
|---|---|---|---|---|
| 360-24, maker not known yet | 1 | 24 | 15 | label |

- **It replaces the [supply to buy](parts-to-buy.md#power-supply).** The arm is planned for 8.0 A, and 10 A is the most its connector may carry.
- **Safety mark:** it has an ETL label, as reported by its owner.
- **Output:** the owner measured 24 V. The drivers take 24 V at most, so don't turn its adjustment up.
- Many makers sell a similar supply as S-360-24. [One of them][ps] lists overload and short-circuit protection, an adjustment range of 23.5 to 24.5 V, and a size of 215 x 115 x 50 mm. That is 20 mm taller than the supply the power box is planned around. Whether this one matches is unconfirmed.
- **Cover:** a closed steel cover hides its terminals, as reported by its owner, so it needs no extra box. Whether it is grounded is still to be [tested](../docs/bench-supply.md#3-measure-with-the-cord-unplugged).
- It still needs a fuse on the 24 V side: 3 A for the test joint, 10 A for the arm.

[ps]: https://www.handsontec.com/dataspecs/power%20supply/360W-24V-15A-SMPS.pdf

## Servos

| Model | Count | Stall torque at 6 V (N·m) | Gears | Weight (g) | Source |
|---|---|---|---|---|---|
| TowerPro MG995 | 2 | 1.0 to 1.3 | Metal | 55 | [listing A][s1a], [listing B][s1b] |
| Futaba S3003 | 2 | 0.40 | Not listed | 37 | [listing][s2] |
| Parallax Standard Servo | 2 | 0.30 | Plastic | 44 | [datasheet][s3] |
| Team Associated S1903 | 1 | 0.29 | Plastic | 46 | [listing][s4] |
| DXW90 micro servo | 2 | 0.15 at 4.8 V | Not listed | 9, from its label | [listing][s5] |

- Models and counts were read from a photo. All nine have a three-wire plug, and none is known to report its position. Nothing has been tested or measured.
- *Stall torque* is the most a servo can push before it stops. Holding near it overheats the motor.
- MG995 listings disagree on torque, and copies are common.
- **Only the MG995 is a candidate for the gripper.** Rough estimate, for a rack-and-pinion gripper that opens 80 mm in half a turn and loses half its force to friction:

| Force of each finger | Servo torque needed (N·m) | What it means |
|---|---|---|
| 20 N, the [planned value](../docs/simulated-scene.md#gripper) | 1.0 | At the MG995's limit |
| 10 N | 0.5 | Within its reach, and holds 0.75 kg with a margin of about 2 |

The gripper design makes the final choice. The [servo in the budget](../docs/supporting-hardware.md#budget) is stronger.

[s1a]: https://belchip.by/sitedocs/28845.pdf
[s1b]: https://www.tinyosshop.com/index.php?route=product%2Fproduct&product_id=583
[s2]: https://recreationid.com/futaba-rc/s3003-standard-analog-airplane-servo-mpn-fut01102164-1.html
[s3]: https://cs.umb.edu/cs341/Lab09/900-00005-StdServo-v2.0.pdf
[s4]: https://servodatabase.com/servo/associated-electronics/s1903
[s5]: https://www.ebay.com/itm/264059889165

## Cameras and sensors

| Model | Count | Key specs | Source |
|---|---|---|---|
| Logitech C920S Pro HD webcam | 2 | 1080p at 30 frames per second, 78° diagonal view, autofocus | [maker's page][c1]. Model and count are assumed for planning |

- **One fits the scene camera's place.** It has the same view as the webcam used in the [camera calculations](../docs/cameras.md#assumed-webcam), so nothing there changes. Before use, check that its focus can be locked.
- **It is probably too heavy for the wrist.** The similar C920e weighs 162 g, and the wrist has room for about 70 g. The small camera board in the [camera costs](../docs/cameras.md#cost) stays the plan there, and the second webcam is a spare.
- **Any webcam that passes the [same checks](../docs/cameras.md#check-a-webcam-you-own) can replace it.** The design must not depend on this model.

[c1]: https://www.logitech.com/en-us/products/webcams/c920s-pro-hd-webcam.960-001257.html

## Bearings, fasteners and other parts

| Part | Count | Key specs | Source |
|---|---|---|---|
| 608 bearings, with mounts | Plenty | 8 mm bore, 22 mm outside, 7 mm wide. The [test joint](../docs/test-joint.md#parts-to-order) needs 9 | as reported by the owner |
| 8 mm linear rail | Not counted | Assumed to be round steel rod. Cut to length, it may replace the test joint's 8 mm pins: three of 20 mm and three of 40 mm | as reported by the owner, shape unconfirmed |
| PLA filament | Enough for the test joint | All printed parts use PLA (D-180) | as reported by the owner |
| Small lever switches | Not counted | One per joint, six in all. Measure them before printing the test joint's front housing, which holds one | as reported by the owner |
| Power cord and inlet | 1 | Must have a ground wire. The [planned inlet](../docs/supporting-hardware.md#budget) is rated 15 A, with a switch and fuse | as reported by the owner, rating unconfirmed |
| 18 AWG wire, twisted pair wire, XT30 plugs | Not counted | The planned plug is the [XT30(2+2)](../docs/connector-requirements.md#a-plug-that-would-fit), with two extra data pins. These have two pins, so they suit power only, such as between the supply and the arm | as reported by the owner |
| C-clamps, lamps and camera stand | Not counted | The desk needs three 3-inch clamps. The stand must hold the camera about 750 mm above the desk | as reported by the owner, sizes unconfirmed |
| M4 screws and nuts | Many, also 90 mm long | The default size (D-204). Other lengths not known yet. The test joint needs [these](../docs/test-joint.md#parts-to-order) | as reported by the owner |
| M3 and M6 bolts and nuts | Plenty | Lengths not known yet | as reported by the owner |
| Small fan | 1 | Voltage not known yet. Cools the driver of the test joint | as reported by the owner |
| Petroleum jelly | 1 | For the gear teeth of the test joint | as reported by the owner |

- **Try the rod before cutting it:** it should slide into a 608 bearing by hand without play. Such rod is often hardened, so it needs a cutting disc instead of a hacksaw. Wear eye protection, and round the cut edges.
