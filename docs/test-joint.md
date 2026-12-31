# Shoulder test joint

> **Partly out of date since December 30, 2026.** The arm now carries 0.5 kg, has servos in the wrist and simple step drivers in the base, see [D-190 to D-193](decisions.md) and the [$300 arm](low-cost-arm.md). The joint itself stays. Its driver and the hub are being changed, so check the parts list before ordering.

One full-size shoulder joint (J2) on a stand, to measure the printed gearbox before the arm is designed around it. **The owner approved the 2D design on 2026-12-25, and the 3D model and print files follow it.** Nothing has been printed, bought or measured yet.

![The test joint](images/test-joint-model.png)

- **Print files:** [`hardware/test-joint/print/`](../hardware/test-joint/print/), already turned the right way up for printing.
- **Model source:** [`test_joint_model.py`](../hardware/test-joint/test_joint_model.py), which reads its main sizes from [`test_joint.json`](../hardware/test-joint/test_joint.json), in millimeters. It also writes a STEP file for other CAD programs.

## Result

- **It is a 36:1 two-stage [planetary](gearbox-comparison.md#terms) gearbox** with a lever on the front to hang weights from. The stand is clamped to a desk, and the gearbox hangs over the front edge, so the lever turns freely.
- **Both stages use the same teeth and share one ring:** 15-tooth center gear (sun), three 30-tooth planets, 75-tooth ring, module 1.25 mm (the tooth size).
- **Every part fits a 220 mm bed.** The largest are the stand, 200 × 125 × 120 mm, and the lever, which lies along the diagonal and takes 206 × 206 mm. That leaves 7 mm on each side, so check that your brim fits.
- **Tooth stress is about 9 MPa at the working 13 N·m,** and 27 MPa when blocked at 38 N·m. These are estimates. Printed teeth in [published tests](gearbox-comparison.md#tooth-strength) ran at 18 MPa and failed at 63 MPa.

![Section through the gearbox, and the gears from the front](images/test-joint-section.png)

![Front, top and right views with sizes](images/test-joint-views.png)

Blue sizes come from the motor's drawing. Orange ones with a question mark are our choice.

## Three ways to build it

![Three concepts side by side](images/test-joint-concepts.png)

| Option | For | Against |
|---|---|---|
| **A: One-sided, chosen** | Fewest parts, room for the angle sensor, and closest to a gearbox the arm could reuse | The two front bearings carry the whole side load |
| B: Held on both sides | Stiffest | Another post and bearing, and the angle sensor has no place |
| C: Flat, with a pulley | Low | Friction in the pulley, and it can't show how the arm sinks when power is lost |

## How it works

- **Motor to gears:** a steel hub is fixed to the motor shaft with set screws, and the first sun is screwed onto the hub. A plastic hole alone would be overloaded by the shaft's shallow flat.
- **Either shoulder motor fits.** Both have the [same mounting face][n23d]. If the motor with the [8 mm shaft][duald] is needed, only the hub and the first sun change. An [8 mm hub][hub8] is larger, but still passes through the stand's 38 mm hole. The drawing shows the 6.35 mm version.
- **Planets** run on 608 bearings and 8 mm steel pins. Small loose washers keep them off the carriers, so the carriers print flat. Stage 2 has two bearings in each planet, and its pins are held at both ends.
- **Output:** two 6810 bearings, 11 mm apart, center to center.
- **Angle sensor:** an AS5600 board on a bracket reads a magnet in the middle of the lever. It sees the output directly, so comparing it with the driver's sensor gives the slack. It resolves 0.09°, against an expected slack of 0.3° or more.
- **Home switch:** a raised track behind the lever presses it from level up to +110°, so its edge is at 0°. Positive is counterclockwise, seen from the front, which matches the firmware. The method is in the [driver choice](driver-choice.md#finding-the-position).
- **Range:** ±110° from level, like J2, with hard stops at ±115°. They are a backup to the firmware's limits.

## Testing with it

The control board runs the [test joint firmware](test-joint-firmware.md).

| Torque | Weight 200 mm from the axis |
|---|---|
| 9.9 N·m, holding with middle masses | 5.0 kg |
| 12.1 N·m, holding with heavy masses | 6.1 kg |
| 13.0 N·m, the largest while moving | 6.5 kg |

- **A water container on a kitchen scale** makes a cheap adjustable weight. Hang it on at least 250 mm of cord, and keep the lever within about 60° of level, so that it can't hit the gearbox.
- **For the blocked test,** hold the lever with a luggage scale. It should read up to 19 kg at 200 mm.
- **Keep hands and feet clear of the lever and weight.** The lever can fall if a gear breaks or the power goes. Wear eye protection.

## Print

**Start with one `planet-1-x3`.** Check that a 608 bearing presses in by hand or with light force, and that a steel pin fits the bearing. If not, change the fits at the top of the model script and export again.

| File | Count | Material | Notes |
|---|---|---|---|
| `sun-1-shaft-6.35` or `sun-1-shaft-8` | 1 | PLA | Print the 8 mm one, see [parts to order](#parts-to-order) |
| `planet-1-x3`, `planet-2-x3` | 3 each | PLA | |
| `ring`, `carrier-1`, `carrier-2-rear`, `carrier-2-front` | 1 each | PLA | `carrier-1` holds the second sun, which carries the most stress. Print it slowly |
| `spacer`, and `washer-1-x3`, `washer-2-x3` | 1, and 3 each | PLA | |
| `stand`, `centering-ring`, `front-housing`, `lever`, `sensor-bracket` | 1 each | PLA | `front-housing` needs support under its inner edge |

- **Gears:** at least 4 walls and 60% infill, our suggestion. They are the parts under test, so write down the settings you use.
- **Filament:** the parts are about 1.7 kg of PLA if solid. With infill, expect about 1.1 kg, a guess.
- **Keep the motor cool.** PLA softens near 60 °C, and the shoulder motor makes about 10 W of heat at its 2.4 A limit, by calculation. On the bench, before the motor goes into the stand, run it at the test current and measure its front face. Above 50 °C, lower the current while it stands still, add a heat sink or fan, or put a metal plate between motor and stand. Check it again during long holding tests.

## Parts to order

**The motor is the 23HS22-2804D, with an 8 mm shaft** ([D-181](decisions.md)). So print `sun-1-shaft-8`, and order the [8 mm hub][hub8] instead of the 6.35 mm one. The page lists a pack of two for $15.49, 32 mm across, 13 mm tall, with holes 24 mm apart. The first gear needs M3 inserts 3 mm long.

Prices marked *estimate* were not read from a shop page. Check that a hub's hole pattern matches before ordering.

| Part | Count | Cost |
|---|---|---|
| Motor, driver, control board and home switches | 1 each | $47.32, in the [motor](motor-choice.md#cost) and [driver](driver-choice.md#result) choices |
| 608 bearing, 8 × 22 × 7 mm | 9, sold in tens | $8, estimate |
| 6810 bearing, 50 × 65 × 7 mm | 2 | $15, estimate. Shops differ a lot, from [£10.84][b6810] to [$39.99][b6810x] each |
| Steel pins 8 × 20 mm and 8 × 40 mm | 3 each, sold in tens | $10, estimate. Ten of [8 × 18 mm][pin] cost $3.79 |
| Steel flange hub, 6.35 mm bore, 22 mm flange, four 3 mm holes on 16 mm | 1 | $5, estimate. Sizes from a [4 mm version][hub4] |
| AS5600 board with a 6 × 2.5 mm magnet | 1 | [€3.00][as5600] |
| Screws, nuts and inserts, listed below | | $10, estimate |
| 12 V relay with 12 V Zener diode | 1 | $5, estimate |
| Filament | About 1.1 kg | $15, estimate |

| Screws and nuts | Count | For |
|---|---|---|
| M5 × 90 socket head | 4 | Stand, ring and front housing |
| M5 × 40 socket head | 5 | Lever (4), core of the second sun (1) |
| M5 × 40 flat head | 3 | Joining the two halves of carrier 2 |
| M5 nut | 12 | All of the above |
| M4 × 20 socket head, with nut | 4 | Motor |
| M3 × 6 | 4 | Hub to the first gear |
| M3 × 16 | 2 | Sensor bracket |
| M3 heat-set insert, up to 4 mm long, for a 4 mm hole | 6 | First gear (4), front housing (2) |
| M2 × 12, with nut | 2 | Home switch |
| M8 × 40, with nut | 1 | Hanging the weight |

**About $119 in all, of which about $71 is not in the motor and driver choices.** The [budget](motor-choice.md#cost) has $23 for each two-stage gearbox. The bearings, pins and hub alone come to about $38 here, partly because of pack sizes. Desk clamps are in the testbed budget.

If the shoulder motor has the 8 mm shaft, order the [larger hub][hub8] and print the other first gear. Its inserts must be 3 mm long, because that gear's flange is thinner.

## Put it together

![The parts in the order they go together](images/test-joint-exploded.png)

1. **First gear.** Screw the hub onto the first gear, slide both onto the motor shaft with the hub 2 mm from the motor's face, and tighten one set screw on the shaft's flat. Do this before mounting the motor, because the stand covers the set screws later.
2. **Motor.** Push the motor's gear through the stand from behind. Fasten it from the front with the M4 screws, with the nuts behind the motor's flange. Lay the centering ring in its groove.
3. **Carrier 1.** Put the M5 × 40 screw and nut through the second sun. Press in the three short pins, flush at the front. Add the taller washers and the stage 1 planets with their bearings, bearing side toward the carrier.
4. **Carrier 2.** Put the four output nuts in the front half and the three nuts in the rear half. Press the long pins into the rear half. Add the stage 2 planets with two bearings each and the thinner washers. Close it with the front half and the flat-head screws.
5. **Output bearings.** Press one 6810 into the front housing from behind and one from the front, with the spacer between them. Push carrier 2 in from behind.
6. **Close it.** Grease the teeth. Mesh carrier 1 with the first gear, put the ring over it, then slide on carrier 2 with the front housing. Fasten with the M5 × 90 screws.
7. **Lever, switch and sensor.** Screw on the lever, glue in the magnet, and add the switch and the sensor bracket. Turn the joint by hand through its range before connecting power.

## What this means for the arm

- **The gearbox is long.** From the motor's face to the lever's front it is 126 mm, and with the motor and its driver about 205 mm. The [joint layout](joint-layout.md#lengths) puts the arm in the middle of the base, so most of that length would stick out on one side. The base and shoulder design has to shorten it or move the arm sideways.
- **It is 110 mm across, or about 130 mm at its bolts.** The desk layout assumed a 60 mm radius for the base.

## How it was checked

Run from the repository root. It needs `numpy` and `matplotlib`.

```
python hardware/test-joint/check_test_joint.py
```

The 3D model needs [`uv`](https://docs.astral.sh/uv/). The first line writes the print files, the second checks them in about a minute.

```
uv run --python 3.12 --with build123d==0.15.0 --with matplotlib python hardware/test-joint/test_joint_model.py
uv run --python 3.12 --with build123d==0.15.0 --with matplotlib python hardware/test-joint/check_test_joint_model.py
```

All passed on 2026-12-25 on Linux. The first checks the tooth counts, gaps between parts, print sizes and stress, tests the drawn teeth for overlap, and redraws the section. It also writes the three-view sheet that the 3D model will be compared with.

- **The model has no overlapping parts,** including simplified bought parts, with the lever at seven angles from -114.5° to 114.5°. The hard stops catch it at 115°.
- **The gears turn without overlapping.** This was checked on the 2D tooth outlines of one stage, over three teeth of the ring. The 3D gears were checked in one position.
- **The outside matches the approved drawing** in overall size and in every circle. That comparison left out the gear teeth, which are hidden there. Compared with the drawing, the stage 2 pins became 40 mm long instead of 45 mm, to keep them clear of a bearing.

What is not settled:

- **Slack** is estimated at 0.4° from a 0.15 mm gap at each pair of teeth. Real prints vary widely, and loose pins add to it.
- **Fits** for bearings, pins and screws are first guesses. Printed holes usually come out small.
- **Stress** uses a simple formula and leaves out heat, wear and slow sagging. The motor may get hot enough to soften the PLA stand, so measure it first, as described under [Print](#print).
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
