# Cycloidal or planetary gearbox for the shoulder

A printed cycloidal gearbox, sized for the same motor, load and stand as the planetary one in the [shoulder test joint](test-joint.md), and compared with it. **Neither has been built.** Sizes, loads and losses are calculated, and test results come from other people's builds. Read on 2026-12-27.

In a [cycloidal gearbox](gearbox-comparison.md#terms), the motor turns an off-center cam. The cam makes a lobed disk wobble around a ring of pins, so the disk turns slowly backward. Pins through oversized holes in the disk pass that slow turn to the joint.

## Result

**Keep the planetary gearbox for the first test joint.** The cycloidal one is 34 mm shorter, but it costs more, wastes more of the motor's power, and has the weaker durability record in PLA. Try it on the same stand if the arm needs the shorter shoulder. Otherwise a [split ring](gearing-alternatives.md#at-the-shoulder) is the better second test.

| | Planetary, 36:1 | Cycloidal, 35:1 | Better |
|---|---|---|---|
| **Cost of the gears** | $28 to buy, $39 with plastic | $87 to buy, $95 with plastic. About $61 with printed ring pins | Planetary |
| **Efficiency** | 87 to 91% calculated. [78 to 95%][htm] in a home test | 71 to 81% calculated. [60 to 66%][htm] in the same home test, [about 90%][berkeley] in a lab at 15:1 | Planetary |
| **Motor margin,** heavy arm at full speed (target 1.5) | 1.8 to 1.9 | 1.4 to 1.6 | Planetary |
| **Slack** | 0.4° calculated. [0.5 to 1.0°][htm] in a home test | 0.55° calculated. [1.0 to 2.5°][htm] in the same home test | Planetary |
| **Assembly** | 17 printed and about 23 bought parts | 7 printed and about 70 bought parts, with tighter fits | Planetary |
| **Length,** motor face to lever front | 126 mm | 92 mm | Cycloidal |
| **Length with motor and driver** | About 205 mm | About 171 mm | Cycloidal |
| **Diameter** | 110 mm | 110 mm | Same |
| **Plastic in the gears,** if solid | 0.59 kg | 0.37 kg | Cycloidal |
| **PLA durability** | [Ran 8 hours longer in the same test][htm], slack doubled | [Worn out after about 2 hours][htm]. A lighter lab test [ran 60 hours][berkeley] | Planetary, on thin evidence |

## The cycloidal design

![Section through the cycloidal version, and one disk from the front](images/cycloidal-gearbox-section.png)

This is a 2D proposal. Its sizes are in [`cycloidal_gearbox.json`](../hardware/cycloidal-gearbox/cycloidal_gearbox.json). There is no 3D model or print file yet.

- **Ratio:** 36 ring pins and 35 lobes give 35:1 in one stage. An odd ratio lets both disks be the same printed part.
- **Two disks,** each 10 mm wide and set half a turn apart, so that their wobble cancels.
- **Cam:** 0.9 mm off center. It is in two parts, because a bearing can't slide past the second off-center step.
- **Steel where it rubs most:** the ring pins, and the output pins with lined sleeves. The disks are PLA.
- **Fits the test joint:** it reuses the motor, hub, stand, centering ring, front housing, output bearings, lever and sensor bracket. Only the gears, their ring and four shorter screws change.

## Cost

Whole packs, without shipping, for the parts between the hub and the output bearings. Everything else is shared.

| Planetary | Cost | Cycloidal | Cost |
|---|---|---|---|
| 9 × 608 bearings | [$6.97][b608] for 10 | 3 × 6806 bearings | [$4.05][b6806] each |
| 3 pins, 8 × 20 mm | $3.79 for 10, the price of [8 × 18 mm][pin18] | 1 × 608 bearing | [$6.97][b608] for 10 |
| 3 pins, 8 × 40 mm | $13.85 for 10, the price of [8 × 36 mm][pin36] | 36 ring pins, 5 × 24 mm | [$33.21][pin5] for 100 |
| Screws and nuts | $3, estimate | 7 pins, 8 × 36 mm | [$13.85][pin36] for 10 |
| | | 12 lined sleeves, 8 × 10 × 10 mm | [$1.29][sleeve] each, in sevens |
| | | Screws, nuts and inserts | $3, estimate |
| **Bought** | **$27.61** | **Bought** | **$87.24** |
| Plastic, $20 per kg | $11.80 | Plastic, $20 per kg | $7.45 |

- **Counting only what one gearbox uses,** the bought parts come to about $15 and $53. The gap stays when several joints share the packs.
- **The ring pins are the biggest item.** Printing them as part of the ring saves $33. A lab found this [just as good][twente] in carbon-filled nylon at 11:1. It is untested here in PLA, and wear would then ruin the whole ring instead of loose pins.
- **Others found the same order.** One lab's 30:1 designs cost [€133 cycloidal and €83 split-ring planetary][bezzini], and a home builder paid [$28 and $23][htm] for smaller ones.

## Effectiveness

- **Both are strong enough on paper** for the 13 N·m working load and the 38 N·m of a blocked motor.
- **Efficiency decides it.** The cycloidal gearbox needs at least 75% to reach the motor margin of 1.5. Our estimate is 71 to 81%, and one careful home build got 60 to 66%, which would leave a margin of 1.2 to 1.3. The planetary one passes in every case we calculated.
- **It would hurt more at the elbow,** where the [margin is already 1.1](motor-choice.md#elbow).
- **The cycloidal strength advantage depends on fit.** With perfect parts, 17 or 18 of the 36 pins share the load. With a 0.075 mm gap on each side, only 4 or 5 do.
- **Slack is worse in most tests.** In one lab, [1.85° against 0.53°][bezzini] at 30:1. Cycloidal drives can be tight, though: [0.2 to 0.35°][twente] in carbon-filled nylon.
- **Neither holds the arm without power.** At 30:1, both types [turned backward at about 0.7 N·m][bezzini].

## Assembly

| | Planetary | Cycloidal |
|---|---|---|
| Hardest step | Meshing three planets with the sun and ring, twice | Sliding the second disk over six sleeves, a bearing and 36 pins at once |
| Must be accurate | Tooth gaps and 6 pin holes | 36 pin seats, 12 disk holes, both lobe shapes and the cam |
| If the print is slightly off | More slack, or stiff | It may not go together, or binds once per motor turn |

The builder who tested both called the cycloidal drive [the hardest to assemble][htm], and had to change its tooth count and print again.

## Footprint

- **The 34 mm comes from the gears alone,** 42 mm long instead of 76 mm. It helps with the [shoulder's length](test-joint.md#what-this-means-for-the-arm), but doesn't solve it: the joint is still 171 mm long with its motor and driver.
- **The diameter stays 110 mm.** Smaller pins or lobes would raise the pressure on the plastic, which is already high.

## PLA durability

| At the 13 N·m working load, calculated | Planetary | Cycloidal |
|---|---|---|
| Peak contact pressure | 30 MPa | 64 MPa |
| The same when blocked | 51 MPa | 98 MPa |
| Tooth bending | 9 MPa | Small. Lobes are short and wide |
| Rubbing work per mm² of the most rubbed surface, against the first sun gear | 1.0 | 0.8 |

- **Pressure is about double in the cycloidal drive,** because its pins are thin and few of them touch. We expect PLA to start denting at about 100 MPa, an estimate, so a blocked motor is close to that limit.
- **Rubbing alone doesn't explain the test results.** By our numbers, wear would add slack only about 1.2 times as fast as in the planetary one. Pressure, fit and print quality probably matter more.
- **They fail in different ways.** A cycloidal drive slowly gets loose. A planetary one [strips its small sun gear][bipath], which is a cheap part to reprint. That happened after 37 minutes with peaks of 28 N·m, and not within 12 hours at 8 N·m.
- **Heat hurts the cycloidal drive more,** because its cam and disk bearings sit in the middle of the plastic. A nylon disk [failed around its bearing][rtf] after 48 minutes at 32 N·m and a fast 2000 motor turns per minute, with the housing at 70 °C. PLA [softens near 60 °C](gearbox-comparison.md#what-to-test-on-one-joint).

| Test of a printed cycloidal drive | Material | Load | Result |
|---|---|---|---|
| [Home build, 15:1][htm] | PLA | Sudden reversals | Unusable after about 2 hours |
| [Berkeley, 15:1][berkeley] | PLA | About 2.5 N·m | 60 hours, slack grew slowly |
| [Twente, 11:1][twente] | Carbon-filled nylon | Over 15 N·m | 10 hours, slack about doubled |

**No test we found ran a PLA cycloidal drive for hours at our 13 N·m.** Nylon would help, but the [spec](spec.md) asks for PLA or PETG.

## If we build it

1. Print one disk, the pin ring and the cam first. They show whether the printer can hold the fit.
2. Measure efficiency early. Below 75%, it can't replace the planetary gearbox at the shoulder.
3. Run both on the same stand with the same weight, and measure slack before, during and after.

## How it was checked

Run from the repository root. It needs `numpy` and `matplotlib`.

```
python hardware/cycloidal-gearbox/check_cycloidal_gearbox.py
```

It passed on 2026-12-27 on Linux. It turns the disk once around and checks that it never cuts into a pin, checks the gaps between parts, and calculates every estimate above for both gearboxes with the same formulas.

What is uncertain:

- **Friction is assumed,** 0.08 to 0.18 for greased plastic. It drives the efficiency result.
- **Contact stiffness and gaps are assumed.** They set how many pins share the load.
- **The formulas** treat plastic as solid and perfectly elastic. Layers, heat, creep and vibration are left out.
- **Not designed in detail:** the cam's screws, how the plates are held along the axis, and grease.
- **The home test and shop pages** were read through a summarizing tool. The papers were read directly.

[htm]: https://howtomechatronics.com/how-it-works/what-is-the-best-3d-printed-drive-for-your-next-robotic-project/
[berkeley]: https://arxiv.org/abs/2504.17249
[twente]: https://files.energiazero.org/cartelle/meccanica/riduttori/2023_cycloidal_drive_nonpinwheel.pdf
[bezzini]: https://www.mdpi.com/2218-6581/13/11/168
[bipath]: https://arxiv.org/abs/2611.24142
[rtf]: https://www.mdpi.com/2076-3417/16/6/2866
[b608]: https://ebay.com/itm/204366987316
[b6806]: https://thebigbearingstore.com/6806-2rs-6806-zz-radial-ball-bearing-30x42x7/
[pin18]: https://www.zoro.com/zoro-select-standard-dowel-pin-8-mm-nominal-dia-18-mm-l-steel-10-pk-m390700800018/i/G3424045/
[pin36]: https://www.zoro.com/zoro-select-standard-dowel-pin-8-mm-nominal-dia-36-mm-l-steel-10-pk-m390700800036/i/G3423981/
[pin5]: https://business.walmart.com/ip/Manufacturer-Varies-Dowel-Pin-Plain-5mm-Dia-x-24mm-L-PK100-M39080-050-0024/736879630
[sleeve]: https://www.zoro.com/isostatic-sleeve-bearing-8mm-nominal-bore-10mm-nominal-outside-diameter-10mm-length-thru-bore-m0810tu/i/G112502444/
