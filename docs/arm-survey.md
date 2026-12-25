# Survey of comparable arms

How existing low-cost arms compare with our target of about 500 mm reach and 0.75 kg payload ([spec](spec.md#arm)). Sources were read on 2026-12-25. Nothing here was measured by this project. Published papers are compared in [related work](related-work.md).

## What it means for our design

- **No arm here is documented as meeting our target with NEMA-17 motors alone.** Our spec now allows a NEMA-23 at the shoulder. The closest NEMA-17 arm is PAROL6: NEMA-17 at every joint, 408 mm reach to the flange, 0.5 kg over its full workspace.
- **Shoulder motors are the main difference.** Forte, Open6X, Arctos and AR4 use NEMA-23 at the shoulder. PAROL6, Thor and the chumpal1 arm stay on NEMA-17, and Thor and chumpal1 use two motors there.
- **Printed planetary gears have been used, but with little test data.** Open6X, Arctos and chumpal1 use them. We found no measured slack for any of them.
- **No arm here documents one connector shared by links and tools.** That part of our design has no direct model to copy.
- **Low-cost arms at this size exist, but cost figures are not comparable.** Each source counts different parts.

## Comparison

Reach is as published, and each source measures it differently (see [Reach](#reach)). Payload is the maker's claim unless marked *tested*. A dash means we found no figure.

| Arm | Joints | Reach (mm) | Payload (kg) | Gearing | Shoulder motor and ratio | Cost | Tool connector |
|---|---|---|---|---|---|---|---|
| **Our target** | 6 | 500 | 0.75 | Printed planetary is the first candidate | NEMA-23 allowed, ratio not set | About $670 for the whole testbed | One for links and tools, not designed |
| [SO-101][so] | 5 | 441 [a][so102] | 0.15 [a][so102] | Geared servos, 1:345 | STS3215 servo, 1:345 | $122 | None documented |
| [SO-ARM102][so102] | 5 | 483 | 0.30 | Geared servos | STS3250 servo, ratio not given | $342 for a leader and follower pair | None documented |
| [Forte][forte] | 6 | 467 | 0.63, *tested* | Capstan (cable), belt and helical gears | NEMA-23, 18.75:1 | About $215 in a batch of 25 | None documented |
| [PAROL6][parol] | 6 | 408 to flange | 0.5 everywhere, 1.0 near base | Bought planetary and belt | NEMA-17, 20:1 | Kit €2,379 [b][parolkit] | [8 mm shaft with set-screw coupler][parolflange], M8 4-pin plug |
| [Open6X][open6x] | 6 | About 500 | 0.5, *tested* [c](#notes) | Printed planetary and belt | NEMA-23, 20:1 | About £400 | None documented |
| [Thor][thor] | 6 | - (625 tall) | 0.75 with tool | Printed gears, belts, bought 5:1 planetary | [Two NEMA-17][thorparts] [d](#notes), 5:1 gearbox, later stages not confirmed | Under €350 | [Adaptable plate][thorlog], no fixed pattern |
| [Arctos][arctos] | 6 | 600 | 2.0 | Belt, cycloidal and compound planetary | NEMA-23, 150:1 cycloidal | About $300 open loop, $500 closed loop | - |
| [AR4 MK5][ar4] | 6 | 629 | 1.9 | [Bought gearmotors][ar4motors] | NEMA-23, 50:1 gearbox | [$1,999 kit][ar4kits] | - |
| [Faze4][faze4] | 6 | - | - | [Printed cycloidal, belt][faze4data] | Stepper, 27:1 | $1,000 to $1,500 | - |
| [chumpal1 arm][chump] | 4 | 455 to fingertips | 0.1, design only | Printed planetary | Two NEMA-17, 16:1 each | - | None documented |

### Notes

- **a:** Figures from Robonine, which sells the SO-ARM102. The SO-101 project page does not state reach or payload.
- **b:** Excludes printed parts and power supply. PAROL6 is open source and can be self-sourced, but we found no official total.
- **c:** Open6X's elbow motor driver was damaged during the 0.5 kg tests. Its author does not call 0.5 kg a reliable limit.
- **d:** An assumption: the parts list gives three motors for joints 2 and 3 together, so we assume two at the shoulder.
- AR4's own pages also give $1,928 for the same kit.
- Arctos and AR4 payloads are makers' claims. We found no independent test.
- The chumpal1 arm was still being assembled when read.

Also checked and left out of the table:

- **[RR1][rr1]** uses printed split-ring planetary gearboxes, about 40:1 at a NEMA-23 shoulder. It weighs 16.8 kg. No reach or payload is stated on its project page.
- **BCN3D Moveo** is another printed stepper arm, but its [project page][moveo] gives no reach, payload or cost.

## Reach

The [glossary](glossary.md) measures reach from the shoulder axis to the gripper's grasp point. Published figures don't:

- PAROL6 measures from the base's vertical axis to the flange.
- Thor's 625 mm is its height when stretched upright, without a tool. It is not a reach.
- Forte measures from the base. AR4, Arctos and Open6X don't say in detail.

For two arms we calculated reach our way, by adding joint-to-joint distances in a straight line. This is an upper estimate, because joint limits may prevent a fully straight arm.

| Arm | Published (mm) | Shoulder axis to tool point (mm) | Input |
|---|---|---|---|
| SO-101 | 441 | 410 | 116 + 135 + 61 + 98, from the [robot model file][sourdf] |
| PAROL6 with pneumatic gripper | 434 | 425 | 180 + 182 + 62, from the [manual][parol] |

So the 500 mm target is about 20% longer than either arm when measured the same way.

## Shoulder strength

Holding 0.75 kg at 0.50 m takes 3.7 N·m at the shoulder (0.75 × 9.81 × 0.50). The arm's own weight comes on top and is not included.

The table multiplies motor torque by gear ratio. It ignores friction and the torque steppers lose with speed, so usable torque is much lower.

| Arm | Motor torque × ratio | Ideal shoulder torque (N·m) | Payload |
|---|---|---|---|
| chumpal1 arm | 2 × 0.38 × 16 | 12.2 | 0.1 kg, design only |
| [PAROL6][paroldrives] | 0.65 × 20 | 13.0 | 0.5 kg everywhere |
| Forte | Stated in the paper | 23.6 | 0.63 kg, tested |
| Open6X | 1.9 × 20 | 38.0 | 0.5 kg, tested |

- The chumpal1 author counts on [half the motor's rated torque and 65% gearbox efficiency][chumpcalc], both assumptions. That turns 12.2 N·m into 4.0 N·m.
- By that rule, our payload alone would use nearly all of it. The [gearbox comparison](gearbox-comparison.md#shoulder-j2) works out the ratio for our own shoulder.

## Gearing

| Type | Used by | What the sources report |
|---|---|---|
| Printed planetary | Open6X, chumpal1, RR1, Arctos (wrist) | RR1's PETG gears could deform or break under load. Polycarbonate with carbon fiber reduced slack, by an [unstated amount][rr1log]. |
| Printed cycloidal | Faze4, Arctos | 11:1 to 27:1 in one Faze4 stage. Faze4 claims low slack, without a figure. |
| Bought planetary | PAROL6, AR4, Thor | PAROL6 reports [10 to 15 arcminutes of slack][parolgears]. At 500 mm that is 1.5 to 2.2 mm. |
| Capstan or belt | Forte | Forte avoided planetary gears because of friction and slack. It measured 0.467 mm average repeatability. |

Most of these arms use a belt on at least one joint. [D-015](decisions.md) prefers gears, so a belt needs a stated reason.

RR1's gear failures matter here, because our parts must print in PLA or PETG.

## Connectors

- Hobby arms attach tools in their own way: a shaft coupler on PAROL6, an adaptable plate on Thor.
- Industrial arms use a standard bolt pattern. [ISO 9409-1-50-4-M6][ur] is used on several Universal Robots arms: four M6 bolts on a 50 mm circle. Smaller [31.5 mm and 40 mm circles][mcmaster] are also sold.
- Matching a standard pattern would let users mount existing tools. It covers bolts only, so power and signals still need a plug.

## What we could not confirm

- PAROL6, Arctos and AR4 total self-build cost with every part at single-unit price.
- AR4 ratios beyond the motors' own gearboxes, and its tool mounting pattern.
- Tool mounting on Arctos and Faze4.
- "None documented" means the pages linked here don't describe one. We did not inspect the CAD files.
- Costs keep their original currency and date. Printed parts are not always included.

[so]: https://github.com/TheRobotStudio/SO-ARM100
[sourdf]: https://github.com/TheRobotStudio/SO-ARM100/blob/main/Simulation/SO101/so101_new_calib.urdf
[so102]: https://github.com/roboninecom/SO-ARM102/blob/main/docs/specifications.md
[forte]: https://arxiv.org/html/2507.15693v1
[parol]: https://docs.source-robotics.com/PAROL-docs/latest/assets/PAROL6-manual.pdf
[paroldrives]: https://docs.source-robotics.com/PAROL-docs/1.1/03-technical-data/drives-and-ratios/
[parolflange]: https://docs.source-robotics.com/PAROL-docs/1.1/end-effectors/flange/
[parolgears]: https://hackaday.io/project/191860/log/222436-parol6-mechanical-structure
[parolkit]: https://source-robotics.com/products/parol6-robotic-arm-kit
[open6x]: https://hackaday.io/project/181875-open6x-robot-arm
[thor]: https://github.com/AngelLM/Thor
[thorparts]: https://github.com/AngelLM/Thor/wiki/Component-list
[thorlog]: https://hackaday.io/project/12989-thor/details
[arctos]: https://arctosrobotics.com/docs/
[ar4]: https://anninrobotics.com/open-source-robot-arm
[ar4motors]: https://www.omc-stepperonline.com/ar4-robot-motor-upgrade-package-ar4-mk2-stepper-motor-only-ar4-mk3m
[ar4kits]: https://anninrobotics.com/robot-kits/
[faze4]: https://github.com/PCrnjak/Faze4-Robotic-arm
[faze4data]: https://faze4-robotic-arm-docs.readthedocs.io/en/latest/I_Robot_data.html
[chump]: https://github.com/chumpal1/desktop-robotic-arm
[chumpcalc]: https://github.com/chumpal1/desktop-robotic-arm/blob/main/mark2/docs/calculations.md
[rr1]: https://hackaday.io/project/196907-rr1-real-robot-one-revision-2
[rr1log]: https://hackaday.io/project/196907-rr1-real-robot-one-revision-2/details
[moveo]: https://github.com/BCN3D/BCN3D-Moveo
[ur]: https://www.universal-robots.com/manuals/EN/HTML/SW10_15/Content/prod-usr-man/complianceG7/H_g5_sections/PTF/ptf_securing_tool.htm
[mcmaster]: https://www.mcmaster.com/robot-adapter-plates
