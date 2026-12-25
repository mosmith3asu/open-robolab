# Shoulder test joint

One full-size shoulder joint (J2) on a stand, to measure the printed gearbox before the arm is designed around it. **This is a proposal in 2D, waiting for the owner's approval.** No 3D model or print files exist yet, and nothing has been built, bought or measured.

The sizes are in [`test_joint.json`](../hardware/test-joint/test_joint.json), in millimeters.

## Result

- **It is a 36:1 two-stage [planetary](gearbox-comparison.md#terms) gearbox** with a lever on the front to hang weights from. The stand is clamped to a desk, and the gearbox hangs over the front edge, so the lever turns freely.
- **Both stages use the same teeth and share one ring:** 15-tooth center gear (sun), three 30-tooth planets, 75-tooth ring, module 1.25 mm (the tooth size).
- **Every part fits a 220 mm bed.** The largest are the stand, 200 × 125 × 120 mm, and the lever, which lies along the bed's diagonal.
- **Tooth stress is about 9 MPa at the working 13 N·m,** and 27 MPa when blocked at 38 N·m. These are estimates. Printed teeth in [published tests](gearbox-comparison.md#tooth-strength) ran at 18 MPa and failed at 63 MPa.

![Section through the gearbox, and the gears from the front](images/test-joint-section.png)

![Front, top and right views with sizes](images/test-joint-views.png)

Blue sizes come from the motor's drawing. Orange ones with a question mark are our choice.

## Three ways to build it

![Three concepts side by side](images/test-joint-concepts.png)

| Option | For | Against |
|---|---|---|
| **A: One-sided, suggested** | Fewest parts, room for the angle sensor, and closest to a gearbox the arm could reuse | The two front bearings carry the whole side load |
| B: Held on both sides | Stiffest | Another post and bearing, and the angle sensor has no place |
| C: Flat, with a pulley | Low | Friction in the pulley, and it can't show how the arm sinks when power is lost |

## How it works

- **Motor to gears:** a steel hub is fixed to the motor shaft with set screws, and the first sun is screwed onto the hub. A plastic hole alone would be overloaded by the shaft's shallow flat.
- **Either shoulder motor fits.** Both have the [same mounting face][n23d]. If the motor with the [8 mm shaft][duald] is needed, only the hub and the first sun change. An [8 mm hub][hub8] is larger, but still passes through the stand's 38 mm hole. The drawing shows the 6.35 mm version.
- **Planets** run on 608 bearings and 8 mm steel pins. Stage 2 has two bearings in each planet, and its pins are held at both ends.
- **Output:** two 6810 bearings, 11 mm apart, center to center.
- **Angle sensor:** an AS5600 board on a bracket reads a magnet in the middle of the lever. It sees the output directly, so comparing it with the driver's sensor gives the slack. It resolves 0.09°, against an expected slack of 0.3° or more.
- **Home switch:** a raised track behind the lever presses it over half the range, as in the [driver choice](driver-choice.md#finding-the-position).
- **Range:** ±110° from level, like J2, with hard stops at ±115°. They are a backup to the firmware's limits.

## Testing with it

| Torque | Weight 200 mm from the axis |
|---|---|
| 9.9 N·m, holding with middle masses | 5.0 kg |
| 12.1 N·m, holding with heavy masses | 6.1 kg |
| 13.0 N·m, the largest while moving | 6.5 kg |

- **A water container on a kitchen scale** makes a cheap adjustable weight. Hang it on at least 250 mm of cord, and keep the lever within about 60° of level, so that it can't hit the gearbox.
- **For the blocked test,** hold the lever with a luggage scale. It should read up to 19 kg at 200 mm.
- **Keep hands and feet clear of the lever and weight.** The lever can fall if a gear breaks or the power goes. Wear eye protection.

## Parts to order

Prices marked *estimate* were not read from a shop page. Check that a hub's hole pattern matches before ordering.

| Part | Count | Cost |
|---|---|---|
| Motor, driver, control board and home switches | 1 each | $47.32, in the [motor](motor-choice.md#cost) and [driver](driver-choice.md#result) choices |
| 608 bearing, 8 × 22 × 7 mm | 9, sold in tens | $8, estimate |
| 6810 bearing, 50 × 65 × 7 mm | 2 | $15, estimate. Shops differ a lot, from [£10.84][b6810] to [$39.99][b6810x] each |
| Steel pins 8 × 20 mm and 8 × 45 mm | 3 each, sold in tens | $10, estimate. Ten of [8 × 18 mm][pin] cost $3.79 |
| Steel flange hub, 6.35 mm bore, 22 mm flange, four holes on 16 mm | 1 | $5, estimate. Sizes from a [4 mm version][hub4] |
| AS5600 board with magnet | 1 | [€3.00][as5600] |
| M3, M4, M5 and M8 screws, nuts and inserts | | $10, estimate |
| Relay with 12 V Zener diode | 1 | $5, estimate |
| Filament, PLA for gears and PETG for the rest | About 0.7 kg, a guess | $10, estimate |

**About $113 in all, of which about $66 is not in the motor and driver choices.** The [budget](motor-choice.md#cost) has $23 for each two-stage gearbox. The bearings, pins and hub alone come to about $38 here, partly because of pack sizes. Desk clamps are in the testbed budget.

## What this means for the arm

- **The gearbox is long.** From the motor's face to the lever's front it is 126 mm, and with the motor and its driver about 205 mm. The [joint layout](joint-layout.md#lengths) puts the arm in the middle of the base, so most of that length would stick out on one side. The base and shoulder design has to shorten it or move the arm sideways.
- **It is 110 mm across, or about 130 mm at its bolts.** The desk layout assumed a 60 mm radius for the base.

## How it was checked

Run from the repository root. It needs `numpy` and `matplotlib`.

```
python hardware/test-joint/check_test_joint.py
```

It passed on 2026-12-25 on Linux. It checks the tooth counts, gaps between parts, print sizes and stress, tests the drawn teeth for overlap, and redraws the section. It also writes the three-view sheet that the 3D model will be compared with.

What is not settled:

- **Slack** is estimated at 0.4° from a 0.15 mm gap at each pair of teeth. Real prints vary widely, and loose pins add to it.
- **Stress** uses a simple formula and leaves out heat, wear and slow sagging. The motor may get hot enough to soften PLA, so the stand is planned in PETG.
- **The hub, switch and sensor board** differ between sellers. Measure them before printing the parts that hold them.
- **The driver's height** isn't given by its shop. The stand leaves 40 mm behind the longest rear shaft.

[n23d]: https://files.omc-stepperonline.com/23HE22-2804S_Full_Datasheet.pdf
[duald]: https://files.omc-stepperonline.com/23HS22-2804D_Full_Datasheet.pdf
[hub8]: https://www.walmart.com/ip/710290168
[hub4]: https://openelab.io/products/wheeltec-steel-flange-coupling-10mm
[b6810]: https://simplybearings.co.uk/shop/p170210/68102RS-Budget-Rubber-Sealed-Thin-Section-Deep-Groove-Ball-Bearing-50x65x7mm/product_info.html
[b6810x]: https://vxb.com/products/6810-2rs-bearing-6810-2rs
[pin]: https://www.zoro.com/zoro-select-standard-dowel-pin-8-mm-nominal-dia-18-mm-l-steel-10-pk-m390700800018/i/G3424045/
[as5600]: https://www.tinytronics.nl/en/sensors/magnetic-field/as5600-magnetic-angle-sensor-encoder-module
