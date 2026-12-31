# Cost review

What the whole arm costs, part by part, and how to bring it down. Prices were read from shop pages or saved copies of them in December 2026, some from October and November, in US dollars. Tax is left out, and so is shipping unless a row says so. **Nothing has been bought, built or measured.** The [arm's joints](motor-choice.md) other than the shoulder have no detailed design yet, so their bearings, hubs and screws are our estimate of what they need.

The full list with shop links is in [`parts.csv`](../hardware/arm-parts/parts.csv).

**A cheaper design is proposed in [A $300 arm](low-cost-arm.md).** Don't order anything until the choice between the two is made.

## Result

| | Every part bought new | Left to buy, using parts on hand |
|---|---|---|
| Motors | $63.66 | $25.67 |
| Drivers and control | $109.94 | $96.02 |
| Gears and bearings | $154.02 | $125.62 |
| Structure and fasteners | $77.59 | $67.59 |
| Wiring | $44.97 | $21.99 |
| Gripper | $31.82 | $13.24 |
| Power and safety | $100.35 | $55.48 |
| **Arm with one gripper** | **$582.35** | **$405.61** |
| Sensor for the test joint | $3.50 | $3.50 |
| Leader arm, cameras and light | $185.94 | $106.00 |
| **Whole testbed** | **$771.79** | **$515.11** |

- **The testbed is about $102 over its [$670 budget](spec.md#testbed-system).** The first budget had one round number for the gearing, $110. Listed part by part, gears and bearings come to $154. It also left out the base bearing, grease and a bought box for the mains side.
- **The savings below that keep the design's targets take off about $76.** That gives $695 with every part new, and $439 left to buy.
- **The drivers are the largest risk.** Five small ones cost $59 at the [shop used here][d42], which says "as low as $11.79" and doesn't say which version you get. Another shop that [names the CAN version][abra] asks $27.07, or $76 more for five.
- **About $117 of the arm is in rows that are at least partly estimates.** Allow for shipping too: the driver shop's page gives $35 as the base price for express, and contradicts itself on when shipping is free.

## What to buy first

Only the [shoulder test joint](test-joint.md) needs parts now, about $118. These are needed whichever savings below are chosen, **but the [$300 arm](low-cost-arm.md) changes them.** With gears, only the driver ($18) is dropped, and the steel hubs if printed ones pass a test. With belts, the motor, its driver, the two 6810 bearings and the hubs go, about $65.

| Part | Cost |
|---|---|
| Shoulder motor, 23HS22-2804D | $17.68 |
| Shoulder driver, SERVO57D, CAN version | $17.69 |
| Two CAN boards, one for the gripper | $9.38 |
| Two 6810 bearings, with shipping | $14.58 |
| Hubs for the 8 mm shaft, two in a pack | $15.49 |
| Screws in M2, M5 and M8, metal inserts, and grease | $39.59, partly estimated |
| Angle sensor for the test | $3.50 |

- **Buy the shoulder motor only if the arm keeps its gears.** Two were in stock on December 30.
- **It isn't urgent.** The longer [23HS30-2804D][n23l] has the same 8 mm shafts at both ends, for $24.31, with 87 in stock. It weighs 1.07 kg, is 20 mm longer, and would need its current limited further.
- **Hold the rest until the choices below are made,** above all the five small drivers and the J6 motor.

## Ways to save

*Saves* is the change in what is left to buy. *Elbow* is the effect on the weakest motor margin, now 1.0 with heavy masses at full load and speed. The [cross-check](motor-choice.md#how-good-the-numbers-are) with a weaker motor graph gives 0.9.

### Recommended

| Idea | Saves | Elbow | What it gives up |
|---|---|---|---|
| **Cut the gear pins from 8 mm rod** | $21, already counted above | None | An hour with a cutting disc. The rod must be round and fit a 608 bearing |
| **Hold J2, J3 and J5 on both sides:** one thin bearing at the gearbox, and a stub of 8 mm rod in a 608 bearing opposite | $12 | A little more printed weight, not calculated | A wider joint, and the wrist has little room. In return it is stiffer |
| **Let the small J4, J5 and J6 gears turn straight on greased pins,** without bearings | $20 | None | More friction and wear. Even at 65% efficiency, their motor margins stay at 1.6 or more |
| **Print the motor hubs at J1, J4 and J5** | $11 | None | The shaft's flat presses on the plastic with 12 to 21 MPa. Keep metal hubs at J2 and J3, where it is 42 MPa or more |
| **Read the leader arm's joints with potentiometers** | $22, estimate | None | Less exact than magnetic sensors, and they wear |
| **Leave out one USB extension** | $11 | None | The computer has to stand closer |
| **Total not yet counted** | **About $76** | | |

- **Test before relying on them:** the pin fit on the shoulder test joint, and one printed hub and one bearing-free gear on a wrist gearbox.
- **Order the six drivers together,** and the two motors together, so that shipping is paid once.
- **Plugs may be cheaper too.** One [shop][xtcheap] shows $3.10 for the four-contact plugs against $17 here, but doesn't say for how many. Not counted.

### The option that helps the elbow most

**Replace the motors, gearboxes and drivers of J5 and J6 with small bus servos:** two [Waveshare ST3215][st] at J5 and one at J6. Each has its motor, metal gears, driver and output sensor in one 70 g case, for about $21.

| | Steppers, as planned | Servos at J5 and J6 |
|---|---|---|
| Elbow margin, heavy masses, with cross-check | 1.0 and 0.9 | **1.3 and 1.1** |
| Elbow margin, middle masses, with cross-check | 1.2 and 1.1 | **1.6 and 1.4** |
| Shoulder margin, heavy masses, with cross-check | 1.5 and 1.6 | 1.8 and 2.0 |
| Cost left to buy | Base | **About $17 more,** or $31 more once the savings above are used |
| Printed gearboxes | 5 | 3 |
| Load on J5 | Margin 2.0 | 92% of the servos' rated torque in the worst pose, 16% with the gripper straight down |

- **It costs a little more, but it is the only idea here that fixes the elbow.** It also frees one NEMA-17 as a spare and saves two homing switches.
- **It needs the owner's approval,** because the [spec](spec.md#arm) allows servos only in the gripper.
- **It gives up** part of the stepper-driven design, a 12 V supply line is needed in the wrist, and the servos use their own data wire behind the gripper's board. J6 can turn 360° at most, with nothing to spare.
- **The servo weights with brackets are our estimates:** 0.22 kg at J5 and 0.11 kg at J6, against 0.47 and 0.25 kg now.

### Not recommended

| Idea | Saves | Why not |
|---|---|---|
| Run the NEMA-17s from the simple A4988 drivers on hand | Up to $59 | The arm can't notice lost steps, needs four wires per motor through every connector, and does nothing for the elbow ([numbers](../hardware/parts-on-hand.md#motor-drivers-and-control-boards)) |
| NEMA-17 at the shoulder | About $24 for the driver and motor, if a spare motor is free | Margin 0.8 with heavy masses. Even with a servo wrist and 0.5 kg, it is 1.1 |
| Shorten the arm to 400 mm | Almost nothing | The same parts are needed, and the elbow gets worse, 0.9, because it has to turn faster |
| Lower the payload to 0.5 kg | Almost nothing by itself | The elbow gains only 0.1 |
| Leave out J4, for five joints like the SO-101 | About $30 | The gripper can no longer point in every direction, the software and trained model expect six joints, and the elbow gains only 0.1 |
| Print the large bearings, with 6 mm steel balls | About $8 after the savings above | Balls cost [$12][balls]. One builder [gave up on them][lucas] because tight ones used up the motor's torque |
| 8 mm rod as the only axle of the base | Nothing | It bends 0.6°, or 5 mm at the gripper. Rod works only where both ends are held |

### Buying in bundles

| Bundle | Price | Against single parts |
|---|---|---|
| Five [17HS19 motors][m5] | $41.90 | Saves $6. Useful for other builders, but these motors are on hand |
| [Motor and CAN driver as a kit][kit] | Up to $27.59 | Costs $6 more than buying them apart |
| [100 608 bearings][b608] | $24.19 | Not needed, they are on hand |
| Four 1 kg spools of [PLA][pla] | $30.00 | About $6 less than four of the cheapest single spools. Already counted |

## How cheaper printed arms do it

Costs count different things in each project, so compare them with care.

| Arm | Claimed reach and payload | Cost | How it stays cheap |
|---|---|---|---|
| **Ours** | 500 mm, 0.75 kg, calculated | $582, or $482 without power and safety parts | |
| [Forte][forte] | 467 mm, 0.63 kg, tested | $212 each **in a batch of 25** | $0.71 step drivers and a $1.86 control board, no position sensing. Rope and belt drives instead of gearboxes. Bearings at $1 to $3. 1.1 kg of PLA |
| [AM-ARM][amarm] | 520 mm, 1 kg, claimed | About $243 | Seven bus servos, so no gearboxes, drivers or home switches. Counts its large servos at $50, but [a US shop][s3095] asks $136 |
| [SO-101][so101] | [About 410 mm](arm-survey.md#reach), 0.15 kg | $122 | Six equal servos at $14 each, five joints |
| [Open6X][open6x] | About 500 mm, 0.5 kg, tested | About £400 | Printed planetary gears like ours, one Arduino, no position sensing |
| [PAROL6][parol] | 408 mm to the flange, 0.5 kg | [About $970][parol] in parts | Not cheap: bought gearboxes and its own control board |

What this says about our design:

- **Our extra cost is in three places:** a driver with a position sensor on every motor ($77), bearings and pins for five multi-part gearboxes ($154 with hubs), and the power and safety parts ($100), which other projects often leave out.
- **Forte's price can't be reached with one arm.** Its drivers and bearings cost several times more in single packs. Its main idea still helps: light links. It cut its upper arm from 337 to 181 g.
- **Servo arms are cheap because one part does five jobs.** That is why servos make sense at our wrist, where torque is low and weight counts most. At the shoulder they don't: the largest one above is rated at 2.2 N·m, and our shoulder has to hold 10 to 12 N·m.
- **Every arm here except ours leaves out something we chose to keep:** lost-step detection, single-connector modules, or steppers.

## How it was checked

Run from the repository root. The first needs only Python. The second needs `numpy` and takes under a minute.

```
python hardware/arm-parts/check_arm_parts.py
python hardware/arm-parts/check_savings.py
```

Both ran on 2026-12-31 on Linux. The first adds up whole packs. The second repeats the [joint loads](joint-loads.md) and [motor margins](motor-choice.md) with changed masses, and gives the same numbers as before for the present design.

What is uncertain:

- **Bearings, hubs and pins for J1 and J3 to J6** follow the test joint's pattern. Their real design comes later.
- **Shop pages** were read through a summarizing tool. One page gives a single price for bearings in packs of 2, 5 and 10. We took it as the price of two. Check each price, and the CAN version, before ordering.
- **A cheap turntable bearing at the base** may be loose when the arm tilts it. Its page rates only the weight it carries.
- **Parts on hand** are counted as usable. The rod's shape, the clamp sizes, the camera stand's height and the MG995 servo's force still have to be checked. The MG995 is planned at half the gripper's first force.

[d42]: https://electropeak.com/mks-servo42d-nema17-closed-loop-stepper-motor-driver
[abra]: https://abra-electronics.com/electromechanical/motors/motor-controllers/mot-servo42d-can-mks-servo42d-can-mb-closed-loop-stepper-motor-board-without-motor.html
[n23l]: https://www.omc-stepperonline.com/dual-shaft-nema-23-bipolar-1-9nm-269oz-in-2-8a-3-2v-57x57x76mm-4-wires-23hs30-2804d
[xtcheap]: https://sologood.net/products/5-10pairs-amass-xt302-2-female-xt30pb2-2-male-gold-plated-plug-with-signal-pin-xt30u-aapter-for-rc-drone-aircraft-model
[st]: https://www.waveshare.com/st3215-servo.htm?sku=22414
[s3095]: https://aifitlab.com/products/feetech-sts3095-servo-motor
[balls]: https://www.walmart.com/ip/Uxcell-6mm-Carbon-Steel-Bearing-Balls-Precision-Polished-200-Pack/1132545603
[lucas]: https://lucaskrippendorff.com/robotic-arm
[m5]: https://www.omc-stepperonline.com/5pcs-of-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-and-connector.html
[kit]: https://diycncmart.com/?product=makerbase-mks-servo42d-nema17-closed-loop-stepper-motor-driver
[b608]: https://ebay.com/itm/375033607652
[pla]: https://filamenthound.com/material/pla
[forte]: https://arxiv.org/html/2507.15693v1
[amarm]: https://github.com/liyiteng/AM-ARM
[so101]: https://github.com/TheRobotStudio/SO-ARM100
[open6x]: https://hackaday.io/project/181875-open6x-robot-arm
[parol]: https://dreamingofrobots.com/diy/parol6
