# Motors and gearing

> **Partly out of date since December 30, 2026.** The arm now carries 0.5 kg, has servos in the wrist and simple step drivers in the base, see [D-190 to D-193](decisions.md) and the [$300 arm](low-cost-arm.md). The J4 to J6 motors and all margins below are from before that.

The motor, gearbox and ratio for each joint, for the [500 mm arm](joint-layout.md) and its [joint loads](joint-loads.md). Everything here is calculated. Nothing has been built or measured.

The choices are in [`drives.json`](../hardware/motor-choice/drives.json). Motor and shop pages were read on 2026-12-25.

## Result

> **Changed again on 2027-01-02:** the shoulder motor is the 23HS30-2804S2 ([D-280](decisions.md)).

> **Changed on 2026-12-30:** the shoulder motor became the [23HS22-2804D](https://www.omc-stepperonline.com/dual-shaft-nema-23-bipolar-1-2nm-169-9oz-in-2-8a-57x57x56mm-4-wires-23hs22-2804d) ([D-181](decisions.md)), because the 23HE22-2804S is closed at the back. The numbers below are still for the old motor. For the new one, the same calculation gives a margin of 1.6 (1.5 in the cross-check) with heavy masses, 29 to 37 N·m when blocked, and sinking at 4.3 to 6.0° per second without power. It borrows the old motor's torque graph, scaled by holding torque, and its rotor inertia.

> **Also changed on 2026-12-30:** the 17HS08-1004S is closed at the back too, so three joints change ([D-182](decisions.md)). This is calculated, and the space at the wrist isn't checked.
>
> | Joint | Motor | Ratio | Margin | Cross-check |
> |---|---|---|---|---|
> | J3 Elbow | No change, but it carries more weight | 36:1 | 1.0 | 0.9 |
> | J4 Forearm roll | 17HS19-2004S1, the spare | 16:1 | 3.0 | 2.2 |
> | J5 Wrist pitch | 17HS4401 | 16:1, the same gearing as J4 | 2.0 | 1.7 |
> | J6 Tool roll | 17HS08-1004S, driver without a magnet | 4:1 | 1.9 | 2.2 |
>
> The J5 motor's weight is unconfirmed. At 0.22 to 0.30 kg, the change adds 0.2 to 0.3 N·m at the elbow and 0.65 to 0.75 N·m at the shoulder. The shoulder's margin is then 1.5 (1.4 in the cross-check). The elbow reaches the full speed less easily with 0.75 kg, so it needs to slow down a little more.

| Joint | Motor | Gearing | Ratio | Margin | Cross-check |
|---|---|---|---|---|---|
| J1 Base turn | [17HS19-2004S1][m19], NEMA-17 | Plain gear pair, 15 and 120 teeth | 8:1 | 1.8 | 1.4 |
| **J2 Shoulder** | **[23HE22-2804S][n23], NEMA-23** | Two-stage planetary | 36:1 | 1.7 | 1.7 |
| J3 Elbow | [17HS19-2004S1][m19], NEMA-17 | Two-stage planetary | 36:1 | **1.1** | **0.95** |
| J4 Forearm roll | 17HS4401, NEMA-17 | Two-stage planetary | 16:1 | 2.0 | 1.7 |
| J5 Wrist pitch | [17HS08-1004S][m08], pancake NEMA-17 | Two-stage planetary | 36:1 | 2.3 | 1.7 |
| J6 Tool roll | [17HS08-1004S][m08], pancake NEMA-17 | One planetary stage | 4:1 | 1.9 | 2.2 |

*Margin* is the motor's torque divided by the torque it needs. Below 1 the motor stalls, and we aim for 1.5. This table is for the full 0.75 kg at 0.25 m/s, on 24 V, with the heavy part masses and an 80% efficient gearbox. With the middle masses, the shoulder has 2.0 and the elbow 1.3. *Margin* uses the maker's torque graph. The *cross-check* uses a weaker graph of a similar motor.

- **The arm works on 24 V with one NEMA-23.** The elbow is the weakest joint, and misses the target at full load and full speed. See [Elbow](#elbow).
- **One gear design serves three joints.** J2, J3 and J5 use two 6:1 stages with the same tooth counts. The teeth and widths differ in size.
- **Still to buy:** one 23HS22-2804D and one 17HS08-1004S. The [motors on hand](../hardware/parts-on-hand.md) cover J1, J3, J4 and J5, with none to spare.

## How good the numbers are

The margins use the maker's 24 V torque-speed graphs, read by eye to within about 0.01 N·m for the small motors and 0.02 N·m for the NEMA-23:

| Our motor | Graph | Similar motor for the cross-check |
|---|---|---|
| 23HE22-2804S | [Maker's][g23] | [HT23-598][ht598] |
| 17HS19-2004S1 | [Maker's][g19] | [HT17-275][ht275] |
| 17HS4401 | None. Uses the [17HS16-2004S1's][g16], scaled down by holding torque | [HT17-271][ht271] |
| 17HS08-1004S | [Maker's][g08], at only 0.65 A | [HT17-268][ht268] |

- **The elbow motor's graph stops at 12.5 turns per second,** but the elbow needs 17.4 at 0.25 m/s. We assume that torque keeps falling in step with speed, which gives 0.17 N·m there. This is the least certain margin in the table.
- **Torque dips near 1 turn per second** on the NEMA-17 graphs, from 0.43 to 0.30 N·m for the 17HS19-2004S1. The graphs were made in half steps. Finer steps usually smooth this out, but we haven't checked it.
- **The similar motors** are from Applied Motion, with close electrical values. Their graphs come from the [STR2][str2] and [STR4][str4] drive manuals, and we use the weaker one for each motor. The speed axis is shrunk for a motor with more inductance times current.
- **The two makers' graphs agree within about 15% at the shoulder and elbow,** which gives a feel for how far off these numbers can be.

## Shoulder

- **Why this motor:** the 23HE22-2804S has the same torque, current and size as the similar [23HP22-2804S][n23p] ($18.07) and [23HS22-2804S][n23s] ($13.37), and costs $10.72.
- **Limit its current to about 85%.** At full current and 36:1, a blocked shoulder pushes with 36 to 45 N·m, which can pass the connector's [40 N·m](connector-requirements.md#loads). At 85% it pushes with 30 to 38 N·m. The margins above include this limit.
- **Make the last stage's teeth wider,** about 30 mm instead of [18 mm](gearbox-comparison.md#tooth-strength). A blocked shoulder then loads them to about 21 to 26 MPa. Printed gears have survived 18 MPa for hours and failed at 63 MPa, so this is acceptable for a short time only. The joint firmware should then [stop pushing and hold](driver-choice.md#what-happens-when-something-goes-wrong), because cutting the motor's power would drop the arm.
- **With a [7th joint](connector-requirements.md#loads)** the margin is 1.3 at full current. The arm then moves slower or carries less.

## Elbow

Margin at the elbow for the full payload, at 36:1 with the current limited to 80%:

| Tool speed (m/s) | Middle masses | Heavy masses | Heavy masses, cross-check |
|---|---|---|---|
| **0.25** | 1.32 | 1.08 | 0.95 |
| 0.22 | 1.50 | 1.23 | 1.14 |
| 0.20 | 1.65 | 1.35 | 1.27 |
| 0.18 | 1.84 | 1.50 | 1.33 |
| 0.15 | 1.90 | 1.59 | 1.39 |

- **The top speed is 0.25 m/s, and the arm slows down with heavy loads when it has to.** This is the [owner's choice](decisions.md). With the full 0.75 kg, the target margin allows about 0.22 m/s if the parts come out near the middle masses, and 0.18 m/s if they come out heavy.
- **Lighter objects leave more margin.**
- **The weak spot is the working area close to the base,** where the elbow turns fastest. No ratio from 20:1 to 45:1 does better than 1.14 with heavy masses at 0.25 m/s.
- **36:1 or 25:1?** They are nearly equal at full speed. The higher ratio is better when the arm is stretched out, sinks more slowly without power, and shares the shoulder's design.
- **Gearbox losses matter as much as the motor.** With heavy masses at 0.25 m/s, a 65% efficient gearbox gives 0.9 and a 90% one gives 1.2.
- **At 80% current,** a blocked elbow pushes with 14 to 17 N·m. Its teeth were sized for 6.2 N·m, so make them about twice as wide, 28 mm.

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

- **The rest of the testbed** is priced in the [budget](supporting-hardware.md#budget).
- **The gearing estimate** uses $23 for each two-stage gearbox, the [price of one home build](gearbox-comparison.md#comparison), and $10 for each of the two simple ones. It is the least certain number here.

## Current

| Joint | Motor's rated current per phase (A) | Driver setting (A) |
|---|---|---|
| J1, J3 | 2.0 | J1 2.0, J3 1.6 |
| J2 | 2.8 | 2.4, or 2.8 with a 7th joint |
| J4 | 1.7 | 1.7 |
| J5, J6 | 1.0 | 1.0 |

- **All six motors fit the provisional drivers,** which allow 3.0 A on the NEMA-17 joints and 5.2 A on the NEMA-23.
- **The arm needs about 7.3 A from the 24 V supply** with every joint and the gripper at full load. That is 55 W of motor heat at these settings, plus 72 W of motion, 40 W for the gripper and 8 W of electronics, taken from the [connector's power estimate](connector-requirements.md#power-estimate). It is below the 8.0 A planned there.
- **The drivers read a magnet on the motor's rear shaft end.** Check that each motor has a reachable one before ordering. None of the shop pages settles it.

## How it was checked

Run the calculation from the repository root. It needs only Python.

```
python hardware/motor-choice/motor_choice.py
```

It ran on 2026-12-25 on Linux, and prints every margin, stall torque and sinking speed above.

What it leaves out or assumes:

- **Measured motor torque, gearbox efficiency and part masses.** All three can move the elbow margin by 20% or more.
- **Rotor inertia** comes from the maker for the 23HE22-2804S and 17HS19-2004S1. The others use their matching motor's value.
- **Current limits** assume that low-speed torque falls in step with current. The drivers may state current differently from the motor maker, so check that when setting them.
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
[g23]: https://files.omc-stepperonline.com/23HE22-2804S_Torque_Curve.pdf
[g19]: https://files.omc-stepperonline.com/17HS19-2004S1_Torque_Curve.pdf
[g16]: https://files.omc-stepperonline.com/17HS16-2004S1_Torque_Curve.pdf
[g08]: https://files.omc-stepperonline.com/17HS08-1004S_Torque_Curve.pdf
