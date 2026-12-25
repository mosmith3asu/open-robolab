# Motors and gearing

The motor, gearbox and ratio for each joint, for the [500 mm arm](joint-layout.md) and its [joint loads](joint-loads.md). Everything here is calculated. Nothing has been built or measured.

The choices are in [`drives.json`](../hardware/motor-choice/drives.json). Motor and shop pages were read on 2026-12-25.

## Result

| Joint | Motor | Gearing | Ratio | Margin, matching graph | Margin, weaker graph |
|---|---|---|---|---|---|
| J1 Base turn | [17HS19-2004S1][m19], NEMA-17 | Plain gear pair, 15 and 120 teeth | 8:1 | 1.6 | 1.4 |
| **J2 Shoulder** | **[23HE22-2804S][n23], NEMA-23** | Two-stage planetary | 36:1 | 1.6 | 1.6 |
| J3 Elbow | [17HS19-2004S1][m19], NEMA-17 | Two-stage planetary | 36:1 | **1.2** | **0.95** |
| J4 Forearm roll | 17HS4401, NEMA-17 | Two-stage planetary | 16:1 | 2.2 | 1.7 |
| J5 Wrist pitch | [17HS08-1004S][m08], pancake NEMA-17 | Two-stage planetary | 36:1 | 1.6 | 1.7 |
| J6 Tool roll | [17HS08-1004S][m08], pancake NEMA-17 | One planetary stage | 4:1 | 2.2 | 2.2 |

*Margin* is the motor's torque divided by the torque it needs. Below 1 the motor stalls, and we aim for 1.5. This table is for the full 0.75 kg at 0.25 m/s, on 24 V, with the heavy part masses and an 80% efficient gearbox. With the middle masses, the shoulder has 2.0 and the elbow 1.5 (1.2 on the weaker graph).

- **The arm works on 24 V with one NEMA-23.** The elbow is the weakest joint. See [Elbow](#elbow).
- **One gear design serves three joints.** J2, J3 and J5 use two 6:1 stages with the same tooth counts. The teeth and widths differ in size.
- **Still to buy:** one 23HE22-2804S and two 17HS08-1004S. The [motors on hand](../hardware/parts-on-hand.md) cover J1, J3 and J4, with one 17HS19-2004S1 to spare.

## How good the numbers are

We could not read a torque-speed graph for any chosen motor. So each one borrows the published 24 V graph of an Applied Motion motor with closely matching electrical values:

| Our motor | Holding torque (N·m) | Current (A) | Inductance (mH) | Borrowed from | Its values |
|---|---|---|---|---|---|
| 23HE22-2804S | 1.24 | 2.8 | 2.6 | [HT23-598][ht598], parallel | 1.12 N·m, 4.24 A, 1.4 mH |
| 17HS19-2004S1 | 0.59 | 2.0 | 3.0 | [HT17-275][ht275], parallel | 0.55 N·m, 1.70 A, 3.2 mH |
| 17HS4401 | 0.40 | 1.7 | 2.8 | [HT17-271][ht271], parallel | 0.37 N·m, 1.70 A, 3.0 mH |
| 17HS08-1004S | 0.16 | 1.0 | 4.5 | [HT17-268][ht268], parallel | 0.22 N·m, 1.34 A, 2.5 mH |

- **The elbow motor's match is the closest.** Its rotor inertia is the same too, 82 g·cm².
- **Two graphs for the same motor differ.** The maker published one with its [STR2 drive][str2] and one with its [STR4 drive][str4]. At 10 turns per second, the HT17-275 gives 0.28 N·m in one and 0.22 N·m in the other. The STR4 graph also covers an older version of the motor. The table shows both, as *matching* and *weaker*.
- **Adjustment:** a motor with more inductance times current loses torque sooner, so its speed axis is shrunk by that ratio. Torque is scaled down when our motor holds less, and never scaled up.
- **Graphs were read by eye,** to within about 1 oz-in (0.007 N·m) for the NEMA-17 motors and 3 oz-in (0.02 N·m) for the NEMA-23.
- **The maker lists a torque graph for the 17HS19-2004S1 and the 17HS08-1004S.** Read those before the first joint test.

## Shoulder

- **Why this motor:** the 23HE22-2804S has the same torque, current and size as the similar [23HP22-2804S][n23p] ($18.07) and [23HS22-2804S][n23s] ($13.37), and costs $10.72.
- **Limit its current to about 60%.** At full current and 36:1, a blocked shoulder pushes with 36 to 45 N·m, over the connector's [40 N·m](connector-requirements.md#loads) and about three times what the [18 mm wide teeth](gearbox-comparison.md#tooth-strength) are sized for. At 60% it pushes with 21 to 27 N·m, about twice that size. The margins above include this limit.
- **Make the last stage's teeth wider as well,** about 30 mm instead of 18 mm. That brings a blocked shoulder's stress close to the 15 to 18 MPa that printed gears have survived for hours.
- **With a [7th joint](connector-requirements.md#loads)** the margin is 1.4, or 1.2 on the weaker graph. The arm then moves slower or carries less.

## Elbow

Margin at the elbow for the full payload, at 36:1 with the current limited to 70%:

| Tool speed (m/s) | Middle masses | Heavy masses | Heavy masses, weaker graph |
|---|---|---|---|
| **0.25** | 1.50 | 1.23 | 0.95 |
| 0.22 | 1.73 | 1.42 | 1.14 |
| 0.20 | 1.89 | 1.54 | 1.27 |
| 0.15 | 2.03 | 1.70 | 1.39 |
| 0.10 | 2.11 | 1.77 | 1.54 |

- **0.25 m/s is realistic if the parts come out near the middle masses.** If they come out heavy, about 0.20 m/s keeps the target margin.
- **This is only for the full 0.75 kg.** Lighter objects leave more margin.
- **The weak spot is the working area close to the base,** where the elbow turns fastest. A higher ratio doesn't help there.
- **Gearbox losses matter as much as the motor.** With heavy masses at 0.25 m/s, a 65% efficient gearbox gives 1.0 and a 90% one gives 1.4.
- **At 70% current,** a blocked elbow pushes with 12 to 15 N·m. Its teeth were sized for 6.2 N·m, so make them about twice as wide, 28 mm.

## Wrist

- **Pancake motors at J5 and J6** save weight where it costs the shoulder most. Each weighs 0.14 kg.
- **J6 should fit, tightly.** The motor is 21.5 mm long. We estimate 25 mm for the gear stage, bearing and mounting, so 47 mm of the [52 mm available](connector-requirements.md#mechanical-requirements).
- **If the 17HS4401 turns out to be the [weaker version](../hardware/parts-on-hand.md#motors),** use the spare 17HS19-2004S1 at J4. It weighs 0.17 kg more.

## When power is lost

None of these gearboxes holds the arm by itself. We suggest **letting it sink slowly instead of adding a brake**. A small relay connects each motor's own windings together when power goes away. A turning motor then resists its own motion.

| Joint | Most it can resist (N·m) | Worst load, middle and heavy (N·m) | Sinking speed at the worst pose (degrees per second) |
|---|---|---|---|
| J2 | 17 | 9.9 and 12.1 | 3.5 to 4.6 |
| J3 | 6.5 | 4.8 and 5.7 | 7 to 10 |

- **The arm does not stop,** it sinks. The gripper reaches the desk gently, but anything under the arm can still be pinched.
- **The elbow has little to spare,** and a more efficient gearbox makes it worse. If a load exceeds the limit, the joint falls instead of sinking.
- **This is an ideal calculation from listed motor values.** Test it on the single joint before relying on it.
- **A brake is the fallback.** It would hold still, but costs more: a [2 N·m brake][brake] is $32.67 and needs a motor with a rear shaft, or [$50.70 with the motor][n23b], with a 45-day wait. A brake on the back of the motor also takes the place where the [provisional driver](../hardware/parts-to-buy.md#drivers) mounts.

## Cost

Single-unit prices without shipping. The [testbed budget](spec.md#testbed-system) counts parts already on hand.

| Item | Count | Each | Total |
|---|---|---|---|
| 23HE22-2804S | 1 | $10.72 | $10.72 |
| 17HS19-2004S1 | 2 | $9.62 | $19.24 |
| 17HS4401, priced as the similar [17HS16-2004S1][m16] | 1 | $9.13 | $9.13 |
| 17HS08-1004S | 2 | $7.99 | $15.98 |
| **Motors** | **6** | | **$55.07** |
| Drivers and 24 V supply, the [provisional picks](../hardware/parts-to-buy.md) | | | $100.47 |
| Bearings, screws and filament for the gearing, estimated | | | About $110 |
| **Total for six drives and the supply** | | | **About $265** |

- **About $135 of $400 is left** for the connectors, wiring, gripper, emergency stop, leader arm, cameras, lighting and mounts, before shipping and tax. That is tight.
- **The gearing estimate** uses $23 for each two-stage gearbox, the [price of one home build](gearbox-comparison.md#comparison), and $10 for each of the two simple ones. It is the least certain number here.

## Current

| Joint | Motor's rated current per phase (A) | Driver setting (A) |
|---|---|---|
| J1, J3 | 2.0 | J1 2.0, J3 1.4 |
| J2 | 2.8 | 1.7, or 2.8 with a 7th joint |
| J4 | 1.7 | 1.7 |
| J5, J6 | 1.0 | 1.0 |

- **All six motors fit the provisional drivers,** which allow 3.0 A on the NEMA-17 joints and 5.2 A on the NEMA-23.
- **The arm needs about 7 A from the 24 V supply** with every joint and the gripper at full load. That is 48 W of motor heat at these settings, plus 72 W of motion, 40 W for the gripper and 8 W of electronics, taken from the [connector's power estimate](connector-requirements.md#power-estimate). It is below the 8.0 A planned there.
- **The drivers read a magnet on the motor's rear shaft end.** Check that each motor has a reachable one before ordering. None of the shop pages settles it.

## How it was checked

Run the calculation from the repository root. It needs only Python.

```
python hardware/motor-choice/motor_choice.py
```

It ran on 2026-12-25 on Linux, and prints every margin, stall torque and sinking speed above.

What it leaves out or assumes:

- **Real torque-speed graphs, gearbox efficiency and part masses.** All three can move the elbow margin by 20% or more.
- **Rotor inertia** comes from the maker only for the 17HS19-2004S1. The others use their matching motor's value.
- **Current limits** assume that torque falls in step with current.
- **Heat.** Motors get hot next to printed parts. The lower current helps, but nobody has checked it here.
- **Most shop pages were read through a summarizing fetch tool.** Check the price and rear shaft before ordering.

[n23]: https://www.omc-stepperonline.com/e-series-nema-23-stepper-motor-bipolar-1-8deg-1-26-nm-178-04oz-in-2-8a-57x57x56mm-4-wires-23he22-2804s
[n23p]: https://www.omc-stepperonline.com/p-series-nema-23-bipolar-1-8deg-1-26nm-178-4oz-in-2-8a-2-5v-57x57x56mm-4-wires.html
[n23s]: https://omc-stepperonline.com/nema-23-bipolar-1-8deg-1-26nm-178-4oz-in-2-8a-2-5v-57x57x56mm-4-wires.html
[n23b]: https://www.omc-stepperonline.com/nema-23-stepper-126nm178ozin-w-brake-friction-torque-20nm283ozin-23hs22-2804d-b200.html
[brake]: https://www.omc-stepperonline.com/dc-electromagnetic-brake-24v-2-0nm-283oz-in-for-nema-23-24-stepper-motor-swb-03
[m19]: https://omc-stepperonline.com/nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-and-connector.html
[m16]: https://www.omc-stepperonline.com/nema-17-bipolar-45ncm-64ozin-2a-42x40mm-4wires-w-1m-cable-and-connector-17hs16-2004s1
[m08]: https://www.omc-stepperonline.com/nema-17-bipolar-1-8deg-16ncm-22-6oz-in-1a-3-7v-42x42x20mm-4-wires.html
[ht598]: https://s3.amazonaws.com/applied-motion-pdf/HT23-598.pdf
[ht275]: https://s3.amazonaws.com/applied-motion-pdf/HT17-275.pdf
[ht271]: https://s3.amazonaws.com/applied-motion-pdf/HT17-271.pdf
[ht268]: https://s3.amazonaws.com/applied-motion-pdf/HT17-268.pdf
[str2]: https://appliedmotion.s3.amazonaws.com/STR2-Hardware-Manual-920-0059C.pdf
[str4]: https://applied-motion.s3.amazonaws.com/documents/Manuals/STR4-8%20Hardware%20Manual%20920-0030L_0.pdf
