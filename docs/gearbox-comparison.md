# Gearbox comparison

Which gearbox types suit each joint, given the [joint loads](joint-loads.md). Sources were read on 2026-12-25. This project has built and measured nothing yet, so test results below come from other people's builds, and sizes are our estimates.

## Result

- **Use a printed two-stage planetary gearbox at the shoulder (J2) and elbow (J3).** It wastes the least power of the compact printed types, and the elbow is short of power.
- **Test a split-ring planetary gearbox as the alternative.** It had the least slack in lab tests and gives a high ratio in one unit, but we estimate it wastes more power.
- **Use a single planetary stage, or a plain gear pair, at the lightly loaded joints.** J6 could almost do without gears.
- **No belt is needed so far.**
- **A NEMA-23 at the shoulder has enough margin on 24 V.** With the short motor and a 36:1 gearbox, it is 1.9 to 2.4.
- **The elbow falls a little short on a NEMA-17.** Its best margin at 0.25 m/s is 1.1 to 1.3, against our target of 1.5. See [Ratio](#ratio).
- **Plan a brake or another way to hold the arm.** None of the recommended types can be trusted to hold it when power is lost.

The motor and ratio chosen for each joint, checked with closer motor data, are in [motors and gearing](motor-choice.md). Use its margins where they differ from the ones here, which come from example motors.

## Terms

- **Planetary:** a center gear (sun) turns several gears (planets) inside a toothed ring. Two stages in a row multiply their ratios.
- **Split ring:** a planetary gearbox with two rings that differ by a few teeth. The small difference gives a high ratio. Also called Wolfrom or 3K.
- **Cycloidal:** a wobbling disk rolls around a ring of pins.
- **Strain wave:** a thin flexible gear is bent inside a rigid one. Also called harmonic.
- **Worm:** a screw turns a gear wheel.
- **Efficiency:** the share of the motor's power that reaches the joint.

## Comparison

Slack is at the gearbox output. At 500 mm reach, 1° of slack at the shoulder moves the gripper 8.7 mm.

| Type | Ratio | Slack (degrees) | Slack at gripper (mm) | Efficiency | Strength seen in tests | Size | Cost |
|---|---|---|---|---|---|---|---|
| **Printed planetary, two stages** | About 16 to 50 | [0.5 to 1.0][htm] | 4 to 9 | [78 to 95%][htm] | [3.5 N·m, limited by the motor][htm] | Medium | [About $23][htm] |
| **Printed split ring** | About 15 to 60 | [0.11][cfb] to [0.53][bipath] | 1 to 5 | Not found. We estimate 55 to 85% | [Loaded to 25 N·m][cfb] | Compact: [90 mm across, 48 mm long][cfb] at 30:1 | Not found |
| Printed planetary, one stage | Up to about 7 | [0.6][compact] | 5 | [60 to 80%][compact] | [57 hours of walking motion][embir] | Small | Not found |
| Printed cycloidal | About 10 to 30 | [0.35 to 1.9][bipath], home builds [1.0 to 2.5][htm] | 3 to 22 | Home build [60 to 66%][htm], lab [about 90%][berkeley] at 15:1 | [Over 36 N·m in labs][bipath]. A home build [wore out after 2 hours][htm] | Most compact | [About $28][htm] |
| Printed strain wave | 25 in the test | [About 3, including bending][harm] | About 26 | [65%][harm] | [Flexible gear broke][harm] | Compact | Not found |
| Printed plain gears | About 3 to 8 per pair | Not found. Adjustable by moving the gears closer | - | Not found | [Pairs broke at 29 to 47 N·m][gears] | Large: about 158 mm long at J2 | Lowest part count |
| Worm | [280 in a bought unit][worm] | Not found | - | Not found | [5 N·m, bought][worm] | Medium | [£35 with motor][worm] |
| Direct drive | 1 | 0 | 0 | No gear loss | About 22 NEMA-17 motors to hold J2 | Not feasible at J2 | [$10 a motor][motor] |
| Bought planetary | [5 to 100][mg] | [Up to 0.75][mg] | Up to 7 | [80%][mg50] | [10 N·m limit][mg50] | [42 mm square, 51 mm long][mg50] | [$14 to $18][mg] |
| Belt, two stages | 16 in the test | [0.4 to 0.75][htm] | 3 to 7 | [95 to 97% when tight][htm] | [3.6 N·m, limited by the motor][htm] | Large | [About $7.50][htm] |

- **Compare the numbers with care.** Each source used its own motor, load and way of measuring slack.
- **The costs in the home tests** seem to cover bought parts only. The source doesn't list them.
- **A bought gearbox costs no more than a printed one.** The case for printing is being able to change, repair and share the design, not saving money.
- **Print quality can matter more than type.** One lab published the same 14:1 gear design twice. It measured [2.6° and about 60%][compact] the first time, and [0.31° and 91%][bipath] the second, with a different test method. Expect our own first print to be anywhere in that range.

## Type for each joint

| Joint | Suggested type | Why |
|---|---|---|
| J1 Base turn | One planetary stage, or a plain gear pair with adjustable spacing | Little torque, and the base has room. Gravity doesn't press the teeth to one side here, so slack shows directly at the gripper. |
| J2 Shoulder | Two-stage planetary. Test a split ring | Most torque and power |
| J3 Elbow | The same design as J2, with smaller teeth | Next most torque and power. One design to print and maintain. |
| J4 Forearm roll | One planetary stage with a full-size NEMA-17, or two with a small motor | Under 2 N·m. Slack shows directly here too. |
| J5 Wrist pitch | As J4 | Under 2 N·m. A small motor saves weight at the wrist, but needs a higher ratio. |
| J6 Tool roll | One small planetary stage. Direct drive is a fallback | 0.2 N·m. Everything must fit in [60 mm](joint-layout.md#what-the-arm-design-must-respect). |

At J2 and J3, the arm's weight keeps the teeth pressed to one side in most poses. Slack appears when the load passes over the joint and changes direction, and when the arm shakes.

### Why not the others

- **Cycloidal:** the most compact, and strong in labs with careful printing. The home build lost a third of its power and wore out in 2 hours, and it needs accurately placed pins. It is the third choice to test. [A full design and comparison](cycloidal-gearbox.md) is separate, and so are designs of [split-ring, stepped-planet and rope drives](gearing-alternatives.md).
- **Strain wave:** the thin flexible gear breaks in PLA.
- **Plain gears at J2 and J3:** too large, because one pair of teeth carries the whole load.
- **Worm:** it can hold the arm without power, but the steady rubbing wastes a lot of power. We found no test of a printed one.
- **Bought planetary:** the fallback for J3 to J5 if printing fails. Its 10 N·m limit is too low for J2, which needs up to 13.0 N·m.
- **Belt:** cheap and efficient, but [gears are preferred](decisions.md) and a belt needs a reason. One would be moving a wrist motor back toward the elbow to take weight off the shoulder.

## Ratio

A stepper loses torque as it turns faster. A higher ratio multiplies torque but makes the motor turn faster, so each joint has a best ratio in between. This is calculated for example motors from one maker, a [0.48 N·m NEMA-17][stm] and two NEMA-23 motors of [0.88][stm23a] and [1.48 N·m][stm23b], with torque read by eye from their graphs.

*Margin* is the motor's torque divided by the torque needed, at the worse of the [two cases](joint-loads.md#two-cases-for-each-motor). Below 1 the motor stalls. We aim for 1.5, a common rule of thumb. Gearbox efficiency is taken as 80%.

### Shoulder (J2)

The spec allows a NEMA-23 here. These are the margins on 24 V at 0.25 m/s, for a 500 mm reach:

| Motor | Ratio | Middle masses | Heavy masses | Heavy masses, with a 7th joint |
|---|---|---|---|---|
| NEMA-17, 0.48 N·m | 45:1, its best | 1.12 | **0.90** | **0.64** |
| NEMA-23, 0.88 N·m | 30:1 | 1.96 | 1.62 | 1.16 |
| **NEMA-23, 0.88 N·m** | **36:1** | **2.36** | **1.94** | **1.39** |
| NEMA-23, 0.88 N·m | 45:1 | 2.63 | 2.10 | 1.51 |
| NEMA-23, 1.48 N·m | 25:1 | 2.68 | 2.21 | 1.58 |

- **A NEMA-23 solves the shoulder on 24 V.** The short one reaches a margin of 1.5 with heavy masses from 28:1 up, which two planetary stages can do. Even a poor gearbox, 65% efficient, needs only 35:1.
- **Don't gear it too high.** The shoulder's stall torque must stay below the connector's [40 N·m](connector-requirements.md#loads). That limits the 0.88 N·m motor to about 46:1, and the 1.48 N·m motor to about 27:1, if the gearbox loses nothing.
- **A longer motor adds little.** At 24 V it loses its extra torque above about 10 turns per second.
- **It costs about $14 more and weighs about 0.3 to 0.4 kg more** than a NEMA-17 with its driver: [$18][n23] and 0.72 kg against [$10][motor] and 0.29 to 0.39 kg for the motor, and [$18][drv57] against [$12][drv42] for the driver. The weight sits at the shoulder, so only the base joint moves it.

### Elbow (J3)

The elbow stays on a NEMA-17, and a shorter arm doesn't help it. Margins at the best ratio:

| Reach | Supply | Tool speed (m/s) | Best ratio | Middle masses | Heavy masses |
|---|---|---|---|---|---|
| 500 mm | 24 V | 0.25 | 26:1 | 1.34 | **1.09** |
| 500 mm | 24 V | 0.15 | 43:1 | 2.23 | 1.82 |
| 500 mm | 48 V | 0.25 | 57:1 | 2.70 | 2.20 |
| 400 mm | 24 V | 0.25 | 18:1 | 1.31 | **1.05** |
| 400 mm | 24 V | 0.15 | 30:1 | 2.18 | 1.75 |

- **The elbow is now the limit.** It moves the full payload at 0.25 m/s, but with less margin than we want.
- **With a 1.5 margin, the arm can carry the full payload at about 0.22 m/s,** or 0.18 m/s if the parts turn out heavy.
- **Other ways out** are a NEMA-17 that keeps more torque at speed, or a 48 V supply.
- **A 400 mm arm needs less torque but turns faster** for the same tool speed, so the margin stays the same.

### Fallback reach

For a 400 mm arm at 0.25 m/s on 24 V, the short NEMA-23 reaches a 1.5 margin at the shoulder from 22:1 up with heavy masses. One NEMA-17 there reaches 1.26 with middle masses and 1.00 with heavy ones, so it still falls short.

### Ratios to plan for

- **Two planetary stages reach about 36:1 to 50:1.** That covers J2 and J3.
- **J1, J4 and J5** need, with 1.5 margin, about 6:1 to 8:1 with a NEMA-17, or 18:1 to 22:1 with a small 0.16 N·m motor. J6 needs about 2.4:1 with the small motor. J1 includes 0.4 N·m for an unlevel desk.

## Tooth strength

We turned published tests of printed PLA gears into bending stress at the root of the tooth, with the standard Lewis formula:

| Test | Stress (MPa) | Outcome |
|---|---|---|
| [14:1 planetary, 8 N·m][bipath] | 18 | No failure in 12 hours |
| [Plain gears, 1.5 N·m][rpla] | 17 | Broke after 1.18 million load cycles |
| [14:1 planetary, peaks of 28 N·m][bipath] | 63 | Center gear stripped after 37 minutes |

So we size teeth for **15 MPa**. Short bumps can go higher. In one [home test][gears], PETG gears broke at about 25% less load than PLA.

Estimated size with that limit, for heavy masses:

| Joint | Type | Tooth width (mm) | Ring across the teeth (mm) |
|---|---|---|---|
| J2, 13.0 N·m | Two-stage planetary, 36:1 | 18 in the last stage | 94 |
| J2, 13.0 N·m | Split ring, 40:1 | 18 on each of two rings | 98 |
| J3, 6.2 N·m | Two-stage planetary, 36:1 | 14 in the last stage | 75 |
| J3, 6.2 N·m | Split ring, 40:1 | 14 on each of two rings | 78 |

- **Both types are about equally strong for their size.** The housing adds roughly 10 mm to the diameter.
- **The J3 gearbox is a tight fit.** The [joint layout](joint-layout.md#how-it-was-checked) assumed a 90 mm wide upper arm.
- **The first stage needs little width.** 3 mm would carry the load, but print it wider so that it meshes well.
- **The center gear is the weak point.** It failed first in both 14:1 tests.
- **A NEMA-23 can overload the teeth.** At 36:1 it can push with about 25 N·m when the arm is blocked, twice the load these teeth are sized for. Limit the motor current, or make the teeth wider.

## Holding the arm without power

- J2 has to hold [9.9 N·m, or 12.1 N·m if heavy](joint-loads.md#holding-still).
- Tested printed split-ring gearboxes at 30:1 turned backward at only [0.4 to 1.2 N·m][cfb], and a 14:1 planetary at [0.5 N·m][bipath]. The arm would drop.
- A stepper without power adds some resistance, which we haven't calculated.
- By our estimate, a 40:1 split ring would hold by itself only if it were a very lossy one, about 47% efficient. Don't rely on it.

## What to test on one joint

1. **Slack,** new and after hours of running.
2. **Efficiency,** by lifting a known weight. It decides whether the split ring is usable.
3. **Holding a load for hours.** Plastic slowly gives way under steady load, and no test we found covers this.
4. **Heat.** PLA [softens near 60 °C][petg], and steppers run hot.

## How it was checked

Run the calculation from the repository root. It needs only Python.

```
python hardware/gearbox-comparison/gearbox_sizing.py
```

- It ran on 2026-12-25 on Linux. It prints the ratio, strength, size and efficiency estimates above.
- The split-ring ratio matches a separate calculation from the gear speeds, and its efficiency is 100% with frictionless teeth, as it should be.
- Most web pages were read through a summarizing fetch tool. Read a source again before quoting it in the paper.

What it leaves out:

- **The real motor.** Repeat it with the chosen motor's curve. The example NEMA-23 runs at 5 A. The $18 motor is rated 2.8 A and may lose torque sooner, and its maker gives no curve.
- **Uneven load between planets.** We assume the busiest carries 30% more than average.
- **Wear, heat and long-term sagging of plastic.**
- **The motor's own spinning mass.** It is small here: about 0.03 kg·m² at J2 through a 36:1 gearbox for the [0.88 N·m NEMA-23][stm23a], which adds about 0.2 N·m when speeding up.

[htm]: https://howtomechatronics.com/how-it-works/what-is-the-best-3d-printed-drive-for-your-next-robotic-project/
[berkeley]: https://arxiv.org/abs/2504.17249
[harm]: https://howtomechatronics.com/how-it-works/harmonic-vs-cycloidal-drive-designing-3d-printing-testing
[gears]: https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/
[bipath]: https://arxiv.org/abs/2611.24142
[compact]: https://arxiv.org/abs/2510.07197
[embir]: https://arxiv.org/abs/2202.12395
[cfb]: https://www.iris.santannapisa.it/retrieve/c966b2af-40d9-4f00-ae12-674c9b95831b/md-25-1816.pdf
[rpla]: https://assets-eu.researchsquare.com/files/rs-5284212/v1/78c3f940-9ca9-4f49-b36d-e65bf4a40aad.pdf
[petg]: https://pmc.ncbi.nlm.nih.gov/articles/PMC9147857/
[worm]: https://astesj.com/v08/i05/p09
[motor]: https://www.omc-stepperonline.com/nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-and-connector.html
[mg]: https://www.omc-stepperonline.com/nema-17-mg-series-planetary-gearbox
[mg50]: https://www.omc-stepperonline.com/nema-17-stepper-motor-l-40mm-gear-ratio-50-1-plm-series-planetary-gearbox.html
[n23]: https://www.omc-stepperonline.com/p-series-nema-23-bipolar-1-8deg-1-26nm-178-4oz-in-2-8a-2-5v-57x57x56mm-4-wires.html
[drv57]: https://electropeak.com/mks-servo57d-nema17-closed-loop-stepper-motor-driver
[drv42]: https://electropeak.com/mks-servo42d-nema17-closed-loop-stepper-motor-driver
[stm23a]: https://s3.amazonaws.com/applied-motion-pdf/STM23R-2NE.pdf
[stm23b]: https://s3.amazonaws.com/applied-motion-pdf/STM23R-3ND.pdf
[stm]: https://s3.amazonaws.com/applied-motion-pdf/STM17R-3NN.pdf
