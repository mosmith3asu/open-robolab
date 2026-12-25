# Related work

How our planned paper compares with published work, and which claim it can support. Sources were read on 2026-12-25. Our own numbers are targets: the arm hasn't been built, and nothing here was measured by this project.

## Result

**The claim in the [spec](spec.md#paper) stays as written:** "an open, modular, low-cost arm with a matching simulation". The owner decided this on 2026-12-25 (D-093 in the [decision log](decisions.md)), after a narrower claim was proposed.

- **None of its parts is new by itself.** Published arms already cover each one, and several cover most of them at once. The paper must therefore say plainly what it adds, and not present the combination as a first.
- **[HELENE](#open-low-cost-arms) is the paper reviewers will compare us with:** open, printed, about the same size, with a simulation model and a measured repeatability.
- **The claim depends on results we don't have yet.** See [What we must measure](#what-we-must-measure).
- **A possible addition is measuring what a module swap does to accuracy.** No paper reviewed here reports, for an open low-cost arm, how far the tool moves after a module is removed and refitted. The claim doesn't need it.

Phrases to avoid:

| Avoid | Why |
|---|---|
| "First" or "only" | This review isn't exhaustive. Write "none of the arms we reviewed". |
| "Matching simulation" without a number | It is a claim about error. Give the error. |
| "Modular" without saying what swaps | HELENE uses it for circuit boards, PAPRAS for whole arms, TinyARM-X for joints. |
| "Low-cost" without saying what is counted | Published totals include different parts, and some are batch prices. |

## Closest published arms

*Partly* means the paper covers some of it, explained below. *Not found* means we saw none in the parts we read, which doesn't prove there is none.

| Arm | Open design | Links and tools swap by a common mount | Simulation model | Error between simulation and real arm | Repeatability measured |
|---|---|---|---|---|---|
| **Ours (planned)** | Yes | Yes | Yes | To measure | To measure |
| [HELENE][helene] | Yes | No | Yes, Gazebo | Not found | 0.87 mm, ISO 9283 |
| [TinyARM-X][tinyarm] | Yes | Partly, joints and links | Yes, MuJoCo | Not found | Not found |
| [MECHO][mecho] | Yes | Partly, joints and links | Not found | Not found | Not found |
| [ARMADA][armada] | Yes | No | Yes | Task success only | 2.63 mm, ISO 9283 |
| [Forte][forte] | Not confirmed | No | Not found | Not found | 0.467 mm, own method |
| [NeuralNexus][nexus] | Yes | No | Yes, Simscape | Not found | ±1.3 mm, method not found |
| [SO-101][so101bench] | Yes | No | Yes, Isaac Lab | Task success only | Not found |

The [survey of comparable arms](arm-survey.md) covers hobby projects without papers, such as PAROL6 and AR4. It also found no arm with one connector shared by links and tools.

## Open low-cost arms

Reach and payload are as published, and each source measures them differently.

| Arm | Reach (mm) | Payload (kg) | Published cost | What it means for us |
|---|---|---|---|---|
| [HELENE][helene] | 432, without a tool | 0.5 everywhere, 1.5 in a limited area | Under €1,000 | **Closest competitor.** Six axes, printed in PLA, geared steppers. Accuracy error of 8.4 mm. |
| [Forte][forte] | 467 | 0.63 | $212 in a batch of 25 | Sets the bar for payload and repeatability at a low price |
| [NeuralNexus][nexus] | Not found | 2.0 | $1,512 | Student-built stepper arm with a camera |
| [TinyARM-X][tinyarm] | 210 | 0.0335 at full reach | $347 | Closest on modularity, but about 1/20 of our payload target |
| [OpenEAI-Platform][openeai] | 637 | 2.0 | About $790 | Better published figures than our targets. The paper says files follow after acceptance, and we found no test method for its ±0.03 mm. |
| [EveryDayVLA][everyday] | 382 to the wrist | 0.2 | $312 | Low-cost arm built to run a VLA. States 10 mm repeatability. |
| [TARA][tara] | Not found | Not found | $198 | Teaching arm. States that it wasn't benchmarked. |
| [PARA][para] | 940 | About 2 | About $3,400 | Three joints. ±2.6 mm without load, URDF model for PyBullet. |
| [ARMADA][armada] | Not found | 2.5 | $3,040 for one arm | Shows that an open arm, a simulation and an ISO 9283 test already exist together |
| [MEVION][mevion] | Not found | 7.6 peak, arm stretched out | About $3,500 per arm | One script drives both MuJoCo and the real arm, so our shared [robot interface](robot-interface.md) isn't new |

URDF is a common file format for robot models.

## Modular arms

- **[TinyARM-X][tinyarm]:** 3 to 7 joints. Each link mounts with two screws and one cable, and the program counts the joints. One joint swap took an expert 259 s on average (standard deviation 46 s). It has no figure for position error after a swap.
- **[MECHO][mecho]:** printed arm with swappable joints and links, tested on moving objects and on a standard task board. We could read only the abstract and the project's GitHub page.
- **[ModMan][modman]:** connector without separate male and female halves. Its abstract says repeatability was measured in a six-joint setup and is comparable to ordinary arms. We could read only the abstract. **Read the full paper before submitting:** it is the likeliest one to hold a refitting test.
- **[MOIRs' Mark-2][moirs]:** printed modules around bought Kinova motor units, joined by one cable for power and data. It builds the robot model automatically for each setup. No refitting error found.
- **[PAPRAS][papras]:** a whole arm plugs into a mount at its base, which carries power and data. The follow-up [PAPRLE][paprle] does the same for leader arms and supports MuJoCo.
- **[Hart et al.][hart]:** refitted the wrist and base of a large ABB industrial arm repeatedly and measured with a laser tracker. The best mounts came back to about 0.06 mm on average. Cleaning the contacts, greasing the bolts and tightening them in steps at least halved the shift at the base. **Refitting tests are therefore known for industrial arms, and this is the method to follow.**
- **[Radanovič et al.][radanovic]:** measured a connector between robot tables 30 times and found better than 0.04 mm next to the connector, in height only. One connector pair costs about €1,600.

## Simulation and the real arm

- **[SO-101 Bench][so101bench]** compares five trained models on a real and a simulated SO-101. Both rank them in the same order, but the simulation overstates success by 9 to 31 percentage points. A checked simulation of a low-cost open arm therefore exists, judged by task success, not by motion error.
- **[Duclusaud et al.][friction]** show that the usual friction model in simulators causes large errors for geared servos. Better friction models cut the position error to about half or less on two-joint arms. This is a starting point if our simulated joints don't match.
- **[Oaki et al.][oaki]** identify the masses and friction of one low-cost arm from recorded motion and repeat it 26 days later. They warn that a model can predict torque well and still be physically wrong.
- **[MuJoCo][mujoco]** is the physics engine we use.

## Robot learning and human-robot interaction

- **[ALOHA][aloha]** and **[GELLO][gello]** established copying a leader arm on low-cost hardware. In GELLO's test with 12 people, a leader arm succeeded in 92% of tasks, against 72% with VR controllers and 63% with a 3D mouse.
- **[SmolVLA][smolvla]** is the model planned for our demo.
- **[Yu and Qiu][yuqiu]** tested four models on a real SO-101, with 20 trials per task. SmolVLA succeeded in 32.5% of trials on average. **[VLA-REPLICA][replica]** reports 29% for it on ten other tasks. Expect low success from our demo, and report the number of trials.
- **VLA-REPLICA** is also a whole reproducible test setup, for about $1,050. A complete low-cost testbed isn't new by itself.
- **[OpenChessRobot][chess]** is an open platform for human-robot interaction, but it is built around a Franka Panda arm. It supports the case for a cheaper arm that others can rebuild.

## What we must measure

Input for the paper's experiments. The claim needs accuracy, payload, cost and demonstrated swaps, as the [spec](spec.md#paper) lists. It also needs a figure for the simulation error, because "matching" says the two agree. Rows marked *optional* would strengthen the paper but aren't planned.

| Measurement | How | Compare with |
|---|---|---|
| **Position shift after a swap** (*optional*) | Remove and refit a gripper, and separately a link, at least 30 times. Record position and angle each time, without recalibrating. | Our 0.5 mm target in the [connector requirements](connector-requirements.md), and Hart's method |
| **Swap time** (*optional*) | Time each swap, including the plug and the config file, with more than one person | 259 s for a TinyARM-X joint |
| **Simulation error** | Send the same commands to both arms. Report joint and tool position error, with and without load. | No comparable arm figure found |
| **Accuracy and repeatability** | [ISO 9283][iso] with 30 cycles. State load, speed and measuring instrument. | HELENE 8.4 mm and 0.87 mm |
| **Payload** | Test over the workspace and at full reach, not in one pose | HELENE 0.5 kg everywhere, Forte 0.63 kg |
| **Cost** | Single-unit prices, listing what is and isn't included, for the arm alone and for the testbed | Arm alone: the table above. Testbed: VLA-REPLICA. |

- **The measuring instrument limits the claim.** To show a 0.5 mm shift, it must be several times finer than that. HELENE used a coordinate measuring machine, ARMADA 12 motion-capture cameras, Forte a dial indicator. A dial indicator is the affordable option, but it measures one direction at a time.
- **ISO 9283 can't be claimed from its title.** The standard is sold, and we haven't read it.
- **A mock-up can't support a sensing claim.** The force sensor module is a mock-up and shows only that the connector takes a third kind of module.

## How the sources were checked

| Checked by | Sources |
|---|---|
| Text of the paper's own pages. Long papers were read in part. | TinyARM-X, OpenEAI-Platform, NeuralNexus, Forte, PAPRAS, PAPRLE, TARA, MEVION, ARMADA, SO-101 Bench, VLA-REPLICA, EveryDayVLA, MOIRs, Hart et al., Radanovič et al., Duclusaud et al., Oaki et al., Yu and Qiu, GELLO |
| Publisher's or paper's page, read through a summarizing tool. **Check the figures again before quoting them.** | HELENE, PARA, OpenChessRobot |
| Abstract or catalog entry only | MECHO (and its GitHub page), ModMan, ALOHA, SmolVLA, MuJoCo, ISO 9283 |

- Many of these are preprints, which haven't been peer reviewed. Look for published versions before submitting.
- New low-cost arms appear almost monthly, so repeat the search shortly before submitting.
- The publisher pages for MECHO and MuJoCo wouldn't open. Check those two entries by hand.
- References for LaTeX are in [`references.bib`](related-work/references.bib).

[helene]: https://doi.org/10.3390/hardware3030007
[tinyarm]: https://arxiv.org/abs/2611.24554
[mecho]: https://github.com/kyovchev/educational-robot
[armada]: https://arxiv.org/abs/2502.16908
[forte]: https://arxiv.org/abs/2507.15693
[nexus]: https://arxiv.org/abs/2608.22799
[so101bench]: https://arxiv.org/abs/2610.36420
[openeai]: https://arxiv.org/abs/2606.03392
[everyday]: https://arxiv.org/abs/2511.05397
[tara]: https://arxiv.org/abs/2509.01043
[para]: https://doi.org/10.1016/j.ohx.2021.e00209
[mevion]: https://arxiv.org/abs/2607.17970
[modman]: https://doi.org/10.1109/LRA.2020.2994486
[moirs]: https://arxiv.org/abs/2111.11143
[papras]: https://arxiv.org/abs/2302.09655
[paprle]: https://arxiv.org/abs/2507.05555
[hart]: https://doi.org/10.1016/S0141-6359(03)00071-0
[radanovic]: https://hcr.ijs.si/resources/papers/icar21b.pdf
[friction]: https://arxiv.org/abs/2410.08650
[oaki]: https://doi.org/10.1109/ACCESS.2026.3748094
[mujoco]: https://doi.org/10.1109/IROS.2012.6386109
[aloha]: https://arxiv.org/abs/2304.13705
[gello]: https://arxiv.org/abs/2309.13037
[smolvla]: https://arxiv.org/abs/2506.01844
[yuqiu]: https://arxiv.org/abs/2606.08881
[replica]: https://arxiv.org/abs/2605.20774
[chess]: https://doi.org/10.3389/frobt.2025.1436674
[iso]: https://www.iso.org/standard/22244.html
