# Parts on hand

Parts already available for the build. The testbed budget still counts each one at full price. This is not the arm's parts list.

- **Source** says where the specs come from: `datasheet`, `label`, `measured`, or `unconfirmed`.
- Lengths are in millimeters, torque in N·m, current in amperes per phase.

## Motors

| Model | Size | Count | Holding torque (N·m) | Rated current (A) | Body length (mm) | Shaft | Source |
|---|---|---|---|---|---|---|---|
| 17HS19-2004S1 (StepperOnline) | NEMA-17 | 3 | 0.59 | 2.0 | 48 | 5 mm, 24 mm long, 15 mm flat | [datasheet][m1], [maker's page][m1p] |
| 17HS4401 (maker not on label) | NEMA-17 | 1 | 0.40 to 0.43 | 1.7 | 40 | 5 mm | unconfirmed: [listing A][m2a], [listing B][m2b] |

- Model numbers were read from the motor labels, and both motors turn 1.8 degrees per step. Nothing has been measured.
- 17HS19-2004S1: 1.6 ohm and 3.0 mH per phase, 390 g. No torque-speed curve found yet.
- 17HS4401: 1.5 ohm and about 2.8 mH per phase (the inductance is from the 17HS4401S listing), 220 g. Several makers use this number; [one version][m2c] is only 0.14 N·m at 0.7 A. Measure the coil resistance before relying on it: about 1.5 ohm fits the values above, about 4 ohm fits the weaker version.
- No NEMA-14 or NEMA-23 on hand.

[m1]: https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/17HS19-2004S1_Full_Datasheet.pdf
[m1p]: https://www.omc-stepperonline.com/5pcs-of-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-and-connector.html
[m2a]: https://www.datasheetcafe.com/17hs4401-datasheet-stepper-motor/
[m2b]: https://datasheetspdf.com/datasheet/17HS4401S.html
[m2c]: https://www.digikey.ca/en/products/detail/olimex-ltd/SM-17HS4401/25823679

## Motor drivers and control boards

| Model | Count | Key specs | Source |
|---|---|---|---|
| Model not known yet | 1 | To be checked against the [candidate](parts-to-buy.md#checking-a-part-already-owned) | unconfirmed |

## Power supplies

| Model | Count | Voltage (V) | Current (A) | Source |
|---|---|---|---|---|
| Model not known yet | 1 | 24 | Not known yet | unconfirmed |

## Servos

| Model | Count | Key specs | Source |
|---|---|---|---|
| Model not known yet, from a [RoboGrok](https://robogrok.com/Parts.php) course kit | Not known yet | The kit page lists five actuators but no servo model | unconfirmed |

## Cameras and sensors

| Model | Count | Key specs | Source |
|---|---|---|---|
| USB webcam, model not known yet | Not known yet | 1080p | unconfirmed |

## Bearings, fasteners and other parts

| Part | Count | Key specs | Source |
|---|---|---|---|
