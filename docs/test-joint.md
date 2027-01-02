# Shoulder test joint

One full-size shoulder joint (J2) on a stand, to measure the printed gearbox before the arm is designed around it. **The owner approved the 2D design on 2026-12-25, and the 3D model and print files follow it.** On 2026-12-31 it got a printed motor hub and a simple A4988 driver, for the [$300 arm](low-cost-arm.md). On 2027-01-02 its screws became M4, without metal inserts. Only the holes in the other printed parts changed. The same day it got a stronger motor ([D-280](decisions.md)), which changed the first gear and the hub slightly. Nothing has been printed, bought or measured yet.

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

- **Motor to gears:** a printed hub clamps the 8 mm motor shaft, and the first gear is screwed onto the hub. See [the printed hub](#the-printed-hub).
- **Planets** run on 608 bearings and 8 mm steel pins. Small loose washers keep them off the carriers, so the carriers print flat. Stage 2 has two bearings in each planet, and its pins are held at both ends.
- **Output:** two 6810 bearings, 11 mm apart, center to center.
- **Angle sensor:** an AS5600 board on a bracket reads a magnet in the middle of the lever. It sees the output directly, so comparing it with the counted motor steps gives the slack and shows lost steps. It resolves 0.09°, against an expected slack of 0.3° or more.
- **Home switch:** a raised track behind the lever presses it from level up to +110°, so its edge is at 0°. Positive is counterclockwise, seen from the front, which matches the firmware. **The edge gives the position directly,** because the switch sits on the joint. The motor has no sensor of its own, so how well the position repeats depends on the switch. The [bench check](test-joint-firmware.md#bench-check) measures that with the angle sensor.
- **Range:** ±110° from level, like J2, with hard stops at ±115°. They are a backup to the firmware's limits.

## The printed hub

![First gear, hub with its screws, and motor](images/test-joint-hub.png)

- **It is a split clamp.** One M4 screw squeezes it onto the shaft and onto the shaft's flat.
- **The clamp has to do the work.** By calculation it grips with 2.8 N·m when tight, and with 0.7 N·m if the plastic relaxes until a quarter of the tension is left. The motor gives at most 0.67 N·m at the 1.4 A limit below. This assumes 900 N in the screw and a friction of 0.2, both our estimates.
- **The flat alone isn't enough.** It would press on the plastic with about 49 MPa, close to what PLA can take.
- **A [steel hub][hub8] is the fallback.** It has the same length. Its screw holes may differ, so the first gear is printed again to match.

**It passes if it hasn't slipped after all of this,** first at a 1.0 A limit with 3.7 kg, then at 1.4 A:

1. Before assembly, draw a thin line across the motor shaft and the hub's rear face.
2. Lift and lower 4.6 kg at 200 mm thirty times.
3. Block the lever ten times, with the luggage scale.
4. Hold 4.6 kg for 30 minutes, then measure the motor's temperature.
5. Take the motor out. The line must be unbroken, the hub without cracks, and the clamp screw still tight.

Lost motor steps look the same as a slipping hub while it runs, so only the line tells them apart. Repeat the test if the current limit is raised later.

## Driver, cooling and relay

**The driver is one of the A4988 boards [on hand](../hardware/parts-on-hand.md#motor-drivers-and-control-boards).** The pins between it and the control board are in the [firmware guide](test-joint-firmware.md#bench-check).

| Current limit | Motor torque | Joint can lift, 200 mm from the axis | Blocked, a scale there reads at most | Cooling |
|---|---|---|---|---|
| 1.0 A | 0.48 N·m | 13.8 N·m, 7.0 kg | 9 kg | Heat sink |
| 1.25 A | 0.60 N·m | 17.3 N·m, 8.7 kg | 11 kg | Heat sink and fan |
| 1.4 A, **the most to use with the printed hub** | 0.67 N·m | 19.3 N·m, 9.8 kg | 12 kg | Heat sink and fan |

These are calculated at low speed, with 80% gearbox efficiency.

- **Don't go above 1.4 A until the printed hub has passed its test.** The driver [could give 2.0 A][a4988], but then a clamp that has relaxed would slip. At the motor's full rated current, a blocked joint could break its teeth.
- **The limit is a peak.** In small steps the driver shapes the current like a sine wave, so the motor gets about 70% of the torque that the same number means in the motor's data.
- **Set the limit before connecting the motor.** Measure the voltage between the small adjusting screw and ground. It is 8 × limit × sense resistor, so 0.80 V for 1.0 A and 1.12 V for 1.4 A with 0.1 Ω resistors. Read the two resistors next to the chip: R100 means 0.1 Ω, R050 0.05 Ω and R068 0.068 Ω.
- **Cooling:** stick the heat sink on the chip, touching nothing else, and point a small fan at it from close by. Check the voltage on its label: a 24 V fan can run from the same 24 V as the driver, a 12 V or 5 V fan needs its own supply. Start the fan before the motor.
- **If the chip overheats, it switches off by itself and doesn't report it,** then on again once it has cooled. The lever falls meanwhile. Test every higher limit with the lever supported first.
- **Power the driver's logic (VDD) from 3.3 V,** also on the CNC shield, where it is the pin marked 5V. With 5 V it needs [at least 3.5 V][a4988d] on its inputs, so it may not recognize the control board's signals.
- **Put a 100 µF, 50 V capacitor** across the motor supply, next to the driver. The CNC shield may already have one.
- **Never plug or unplug the motor while the power is on.** It can destroy the driver.

### Relay

**The relay shorts both motor windings whenever the driver isn't holding the lever,** so that the lever sinks instead of falling. The control board switches it, because the driver also lets go when the USB cable is unplugged or the computer sleeps.

| Connect | To |
|---|---|
| 24 V, after the emergency stop | Zener diode, the end with the stripe |
| Zener diode, other end | Relay coil |
| Relay coil, other end | Transistor, collector |
| Transistor, emitter | Ground |
| Control board, relay pin D10 | 1 kΩ to the transistor's base, and 10 kΩ to ground |
| Diode (1N4007), across the relay coil | Stripe toward the Zener diode |
| Relay, first pole: common and normally closed contact | The two wires of one motor winding |
| Relay, second pole: common and normally closed contact | The two wires of the other winding |
| Driver's ENABLE pin | 10 kΩ to 3.3 V, so that it is off while the board restarts |

- **Before the motor is connected,** check with a multimeter that both contacts are closed without power, and open after `on`.
- **Wait for the firmware.** It opens the relay before it switches the driver on, and does the reverse to switch off. Don't bridge the relay pin by hand while the driver is on, because that shorts its outputs.
- **The sinking speed is only calculated,** about 3° per second. Support the lever the first time you use `off`, unplug USB or press the emergency stop.

## Testing with it

Build and check the [bench supply](bench-supply.md) first. The control board runs the [test joint firmware](test-joint-firmware.md).

| Torque | Weight 200 mm from the axis |
|---|---|
| 7.4 N·m, the arm's largest load while moving 0.5 kg, middle masses | 3.7 kg |
| 9.1 N·m, the same with heavy masses | 4.6 kg |

These follow the [$300 arm's loads](low-cost-arm.md#how-it-was-checked). The joint was designed for up to 13 N·m, from the earlier 0.75 kg payload, so its gears have room to spare.

- **A water container on a kitchen scale** makes a cheap adjustable weight. Hang it on at least 250 mm of cord, and keep the lever within about 60° of level, so that it can't hit the gearbox.
- **For the blocked test,** hold the lever with a luggage scale. It should read no more than 12 kg at 200 mm with a 1.4 A limit.
- **Keep hands and feet clear of the lever and weight.** The lever can fall if a gear breaks or the power goes. Wear eye protection.

## Print

**Start with one `planet-1-x3`.** Check that a 608 bearing presses in by hand or with light force, and that a steel pin fits the bearing. If not, change the fits at the top of the model script and export again.

| File | Count | Material | Notes |
|---|---|---|---|
| `sun-1-shaft-8` | 1 | PLA | The first gear |
| `motor-hub` | 1 | PLA | 100% infill. Try it on the motor shaft: it should slide on by hand |
| `planet-1-x3`, `planet-2-x3` | 3 each | PLA | |
| `ring`, `carrier-1`, `carrier-2-rear`, `carrier-2-front` | 1 each | PLA | `carrier-1` holds the second sun, which carries the most stress. Print it slowly |
| `spacer`, and `washer-1-x3`, `washer-2-x3` | 1, and 3 each | PLA | |
| `stand`, `centering-ring`, `front-housing`, `lever`, `sensor-bracket` | 1 each | PLA | `front-housing` needs support under its inner edge |

- **Gears:** at least 4 walls and 60% infill, our suggestion. They are the parts under test, so write down the settings you use.
- **Filament:** the parts are about 1.7 kg of PLA if solid. With infill, expect about 1.1 kg, a guess.
- **Keep the motor cool.** PLA softens near 60 °C. On this driver the windings make only 2 to 4 W by calculation, but the hub sits on the shaft, close to the heat. On the bench, before the motor goes into the stand, run it at the test current and measure its front face and shaft. Above 50 °C, lower the current while it stands still, add a heat sink or fan, or put a metal plate between motor and stand. Check it again during long holding tests.

## Parts to order

**About $66 to buy, of which $22 is for a safe [bench supply](bench-supply.md).** The motor, the relay, one bearing and the power parts are used again in the arm, so only about $11 is spent on the test alone. Prices marked *estimate* were not read from a shop page. The others are from the [arm's parts list](../hardware/arm-parts/parts.csv), without tax.

| Part | Count | Cost |
|---|---|---|
| Motor, [23HS30-2804S2][motor], with one 8 mm shaft, 76.5 mm long | 1 | $18.26 |
| [6810 bearings][b6810], 50 × 65 × 7 mm | 2 | $14.58 with shipping |
| AS5600 board with a 6 × 2.5 mm magnet | 1 | $3.50 |
| 12 V relay with **two** changeover contacts, such as the [G2RL-2][relay], with a 12 V, 1 W Zener diode, a 1N4007 diode, an NPN transistor such as a 2N2222, and resistors: 1 kΩ and two of 10 kΩ | 1 set | $8, estimate |
| Emergency stop in a box | 1 | $10.99 |
| [Fuses, fuse holder, crimp terminals and cable grip](bench-supply.md#parts) | 1 set | $11, estimate |
| [Steel hub][hub8] for an 8 mm shaft, 32 mm across, 13 mm long, four holes 24 mm apart. **Only if the printed hub fails** | 1 | $15.49 for two |

**On hand, as reported by the owner,** in the [list](../hardware/parts-on-hand.md). If you start from nothing, expect about $85 more plus the supply, partly an estimate.

| Part | Count |
|---|---|
| A4988 driver with heat sink, and the CNC shield | 1 |
| XIAO ESP32-S3 | 1 |
| Small lever switch | 1. Measure it before printing the front housing |
| 608 bearings, 8 × 22 × 7 mm | 9 |
| 8 mm steel rod, cut to 3 × 20 mm and 3 × 40 mm for the gear pins | Try it in a 608 bearing first |
| PLA | About 1.1 kg, a guess |
| 24 V, 15 A supply, with mains inlet and cord. One joint needs 3 A at most, so 15 A is plenty. A closed steel cover hides its mains terminals, as reported by its owner. Add a 3 A fuse and check it as the [bench supply guide](bench-supply.md) shows. A supply with open terminals also needs a [closed box](bench-supply.md#parts), about $41 | 1 |
| Small fan for the driver, needed above 1.0 A | 1. A 24 V fan can share the supply. Any other fan needs its own |
| Petroleum jelly for the gear teeth | A thin film |

**Every screw is M4 with a socket head.** Eight of them cut their own thread in the plastic, so no metal inserts are needed.

| Screws and nuts | Count | For |
|---|---|---|
| M4 × 90 | 4 | Stand, ring and front housing |
| M4 × 40 | 9 | Lever (4), carrier 2 (3), core of the second sun (1), hanging the weight (1) |
| M4 × 20 | 5 | Motor (4), hub clamp (1) |
| M4 × 16 | 2 | Sensor bracket |
| M4 × 12 | 3 | Hub to the first gear |
| M4 nut | 15 | Ring (4), lever (4), motor (4), and one each for the core, the clamp and the weight |
| Cable tie, 2.5 mm wide | 1 | Home switch |

- **Keep to these lengths.** A longer screw can jam a gear, mainly the three M4 × 12 and the three M4 × 40 in carrier 2.
- **Eight screws go straight into plastic:** the three M4 × 12, the three M4 × 40 in carrier 2, and the two M4 × 16. Turn them in slowly and straight, and stop when the head touches. If you take one out, start it in its old thread by turning it backward until it clicks in. If a screw won't start, open its hole with a 3.5 mm drill.
- **A steel hub needs its own first gear.** Measure the hub's holes, change the gear's holes in the model, and print that 17 mm part again.

## Put it together

![The parts in the order they go together](images/test-joint-exploded.png)

1. **First gear and hub.** Screw the hub onto the first gear with the three M4 × 12 screws. Put an M4 nut into the hub's slot and the M4 × 20 screw in loosely. Turn the hub's flat to the shaft's flat and slide both on, with the hub 2 mm from the motor's face. Tighten the clamp screw firmly by hand with the short end of the key, about 0.7 N·m. Draw the [test line](#the-printed-hub). Do this before mounting the motor, because the stand covers the screw later.
2. **Motor.** Push the motor's gear through the stand from behind. Fasten it from the front with the M4 screws, with the nuts behind the motor's flange. Lay the centering ring in its groove.
3. **Carrier 1.** Put an M4 × 40 screw and nut through the second sun. Press in the three short pins, flush at the front. Add the taller washers and the stage 1 planets with their bearings, bearing side toward the carrier.
4. **Carrier 2.** Put the four output nuts in the front half. Press the long pins into the rear half. Add the stage 2 planets with two bearings each and the thinner washers. Close it with the front half, and screw it together from behind with three M4 × 40 screws.
5. **Output bearings.** Press one 6810 into the front housing from behind and one from the front, with the spacer between them. Push carrier 2 in from behind.
6. **Close it.** Put a thin film of petroleum jelly on the teeth. Mesh carrier 1 with the first gear, put the ring over it, then slide on carrier 2 with the front housing. Fasten with the M4 × 90 screws.
7. **Lever, switch and sensor.** Screw on the lever with four M4 × 40 screws and glue in the magnet. Tie the switch to its wall with the cable tie through the slots, slide it until the track presses it, and fix it with a drop of hot glue. Add the sensor bracket with the M4 × 16 screws. Turn the joint by hand through its range before connecting power.

## What this means for the arm

- **The gearbox is long.** From the motor's face to the lever's front it is 126 mm, and with the motor about 203 mm. The [joint layout](joint-layout.md#lengths) puts the arm in the middle of the base, so most of that length would stick out on one side. The base and shoulder design has to shorten it or move the arm sideways.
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

All passed on 2027-01-02 on Linux. The first checks the tooth counts, gaps between parts, print sizes and stress, tests the drawn teeth for overlap, calculates the hub and the motor's torque, and redraws the section. It also writes the three-view sheet that the 3D model will be compared with.

- **The model has no overlapping parts,** including simplified bought parts, with either hub, and with the lever at seven angles from -114.5° to 114.5°. The hard stops catch it at 115°.
- **The gears turn without overlapping.** This was checked on the 2D tooth outlines of one stage, over three teeth of the ring. The 3D gears were checked in one position.
- **The outside matches the approved drawing** in overall size and in every circle. That comparison left out the gear teeth, which are hidden there. Compared with the drawing, the stage 2 pins became 40 mm long instead of 45 mm, to keep them clear of a bearing.

What is not settled:

- **Slack** is estimated at 0.4° from a 0.15 mm gap at each pair of teeth. Real prints vary widely, and loose pins add to it.
- **Fits** for bearings, pins and screws are first guesses. Printed holes usually come out small.
- **Stress** uses a simple formula and leaves out heat, wear and slow sagging. The motor may get hot enough to soften the PLA hub or stand, so measure it first, as described under [Print](#print).
- **The switch and sensor board** differ between sellers. Measure them before printing the parts that hold them.
- **Threads in the plastic** have not been tested. They are meant for this test joint only, because they wear when a screw is taken out often.
- **Petroleum jelly** gets thin when warm, so look at the teeth after long runs and add more if they look dry.
- **The printed hub** is calculated with a simple lever model and an assumed friction. PLA slowly gives way under a steady load, more so when warm, so its test matters.
- **The relay circuit and the cooling** have not been built.

[hub8]: https://www.walmart.com/ip/710290168
[b6810]: https://www.ebay.com/itm/385461738198
[motor]: https://www.omc-stepperonline.com/nema-23-bipolar-1-9nm-269-06oz-in-2-8a-57x57x76mm-4-wires-8mm-shaft-23hs30-2804s2
[relay]: https://www.digikey.ca/en/products/detail/omron-electronics-inc-emc-div/G2RL-2-DC12/368870
[a4988d]: https://cdn.shopify.com/s/files/1/0903/0218/5736/files/A4988.pdf
[a4988]: https://www.pololu.com/product/1182
