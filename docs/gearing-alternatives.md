# Other printed gearing for each joint

Three more kinds of printed gearing, sized for our motors and loads and compared with the planned ones. **Nothing here has been built.** Sizes, loads and losses are calculated, and test results come from other people's builds. Read on 2026-12-27. The cycloidal gearbox has [its own comparison](cycloidal-gearbox.md).

- **Split ring:** each planet has two sets of teeth that run in two rings with slightly different tooth counts. One ring is fixed and the other turns the joint slowly.
- **Stepped planets:** a large gear and a small gear in one piece. The sun drives the large one and the small one rolls inside a fixed ring, which gives a high ratio in one stage.
- **Rope drive:** a thin rope winds from a small drum (the sheave) on the motor to a large drum on the joint. Also called a capstan drive.

## Result

**Keep the planned gearing, and hold two options ready.** No alternative beats it overall at the shoulder, elbow or wrist.

| Joint | Suggestion | Why |
|---|---|---|
| J1 Base turn | Keep the plain gears. **Try the rope drive if slack shows** | The rope has almost no slack, and here [slack shows directly at the gripper](gearbox-comparison.md#type-for-each-joint) |
| J2 Shoulder | Keep the two-stage planetary. **Test the split ring second** | The split ring is 10 mm shorter with 3 fewer printed parts, but its motor margin drops to about 1.5 to 1.6 |
| J3 Elbow | Keep the two-stage planetary | No gearing fixes its [low motor margin](motor-choice.md#elbow). The others also let the elbow fall when power is lost |
| J4 Forearm roll | Keep the two-stage planetary | It is already the shortest |
| J5 Wrist pitch | Keep it. The split ring is the fallback if the wrist gets too wide | 7 mm shorter along the joint's axis, but 8 mm larger across |
| J6 Tool roll | Keep the single planetary stage | A 4:1 ratio needs nothing more |

## The designs

![Front views and sections of four elbow gearboxes, and a rope drive for the base](images/gearing-alternatives.png)

These are 2D proposals. Tooth counts, widths and prices are in [`gearing_alternatives.json`](../hardware/gearing-alternatives/gearing_alternatives.json). There are no 3D models or print files.

## At the elbow

All four are sized by the same rules, for 6.2 N·m and the same motor.

| | Planetary 36:1 (planned) | Planetary 25:1 | Split ring 31:1 | Stepped planets 24:1 |
|---|---|---|---|---|
| **Cost,** whole packs and plastic | $35 | $20 | $31 | $31 |
| **Efficiency** | 87 to 91% | 89 to 93% | 84 to 90% | 91 to 94% |
| **Motor margin** (target 1.5) | 1.2 | 1.2 to 1.3 | 1.1 to 1.2 | 1.2 to 1.3 |
| **Slack** | 0.45° | 0.46° | 0.46° | 0.39° |
| **When power is lost,** middle and heavy masses | Sinks, 9 and 14° per second | Falls | Sinks at 13° per second, falls | Falls |
| **Main printed parts** | 12 | 12 | 9 | 7 |
| **Assembly** | Two easy stages | Two easy stages | Four planets must mesh with both rings at once | Three planets must be turned to the right tooth, and the pins are thin |
| **Length and diameter of the gears** | 44 x 88 mm | 38 x 84 mm | 44 x 90 mm | 52 x 89 mm |
| **Peak contact pressure on PLA,** working and blocked | 34 and 55 MPa | 39 and 54 MPa | 20 and 31 MPa | 38 and 52 MPa |

- **The motor is the limit, not the gearing.** Even a gearbox with no losses would give a margin of only 1.4.
- **25:1 is cheaper and smaller, but the elbow would fall** when power is lost. That is why [36:1 was chosen](motor-choice.md#elbow). It becomes the better choice if the arm gets a brake.
- **The cost gap is mostly one pack of long steel pins** ($13.85), which the 25:1 version doesn't need.

## At the shoulder

At 13 N·m, by the same rules:

| | Planetary 36:1 (planned) | Split ring 33:1 | Stepped planets 29:1 | [Cycloidal 35:1](cycloidal-gearbox.md) |
|---|---|---|---|---|
| **Efficiency** | 87 to 91% | 79 to 87% | 91 to 93% | 71 to 81% |
| **Motor margin** (target 1.5) | 1.8 to 1.9 | 1.5 to 1.6 | 1.5 to 1.6 | 1.4 to 1.6 |
| **Slack** | 0.36° | 0.37° | 0.31° | 0.55° |
| **Length of the gears** | 66 mm | 56 mm | 94 mm | 38 mm |
| **Peak contact pressure on PLA** | 30 MPa | 21 MPa | 33 MPa | 64 MPa |

- **The split ring is a better second test than the cycloidal gearbox,** unless a short shoulder matters most. It wastes less power, has less slack and presses less on the plastic.
- **Stepped planets are too long here.** Their small gears carry the whole load, so they need 62 mm wide teeth.
- **The lengths** leave out the ring's mount and the output bearings, which add about the same to each.

## At the base: a rope drive

| | Plain gears 8:1 (planned) | Rope drive 8:1 |
|---|---|---|
| **Slack** | 0.14°, or 1.2 mm at the gripper | Close to none. It stretches about 0.08° at full torque |
| **Efficiency** | 80% assumed | [95%][sandia] in a lab |
| **Motor margin** | 1.8 | 2.2 |
| **To buy** | Nothing but plastic | A [$20.54 roll][twine] of 1 mm Dyneema rope, which is enough for many drives, and a bearing |
| **Assembly** | Two parts, set the spacing | Thread, tighten, then [tighten again after 10 to 50 movements][sandia] |
| **Space** | About 135 mm long | 128 mm long, 20 mm tall |
| **Wear** | Teeth slowly wear | The rope wears and can be replaced |

- **It turns far enough.** The base needs 340°. The [Forte arm][forte] uses a printed 8:1 rope drive in its base, with 330°, and lifts 0.63 kg.
- **"No slack" is not proven for printed parts.** One [printed 6.5:1 drive][taiwan] with steel wire was off by about 0.5° on average without load.
- **The motor can't hold the sheave alone.** If the joint is blocked, the rope pulls sideways with about 170 N, so the sheave needs a second bearing.
- **A rope is not a gear,** and the project [prefers gears](decisions.md). The reason to allow one is slack at this joint.
- **As the shoulder's last stage** it would work on paper, with 0.05° of slack and a margin of 1.8. But the motor would sit 56 mm to the side, and the sheave would carry about 1600 N when blocked. That is a new arm design, so we don't suggest it.

## PLA durability

| Type | What tests show |
|---|---|
| **Stepped planets** | The best record. A [PLA 14:1 gearbox][bipath] ran 12 hours at 8 N·m without failing and peaked at 36 N·m. Its sun gear stripped after 37 minutes with 28 N·m peaks |
| **Split ring** | [Two][bezzini] [labs' versions][c3d] reached 0.2 to 0.5° of slack at 30:1. We found no test of how long one lasts |
| **Planetary** | [57 hours][embir] in one stage without failing |
| **Rope, synthetic** | [Up to 247,000 cycles][sandia], on polished aluminum drums |
| **Rope, steel wire** | On [printed PETG drums][taiwan], one of three failed after 14,000 cycles and two passed 20,000. A small PLA drum broke during assembly, so test a thick PLA sheave first ([D-180](decisions.md) rules out PETG) |

- **The split ring presses least on its teeth,** because more teeth share the load and most of them run inside a ring. We expect it to wear slowly, but that is a guess until someone tests it.
- **Small teeth are the risk with stepped planets.** They need 0.7 mm module teeth, which are hard to print well with a 0.4 mm nozzle.

## Not worth designing

- **Worm, strain wave, belts and bought gearboxes:** see the [first comparison](gearbox-comparison.md#why-not-the-others).
- **Slanted (herringbone) teeth:** a change to any of these gears, not another type. They run more quietly, but the ring and planets then can't slide together along the axis unless a part is split.
- **Cycloidal and planetary mixes:** one lab got [0.07° of slack at 45:1][bipath], but they have the cycloidal drive's many tight fits.

## How it was checked

Run from the repository root. It needs `numpy` and `matplotlib`.

```
python hardware/gearing-alternatives/check_gearing_alternatives.py
```

It passed on 2026-12-27 on Linux. It checks that the gears mesh and can be assembled, that planets clear each other, that each gearbox fits its joint, and that teeth stay under 18 MPa when working and 31.5 MPa when blocked, the limits of the [test joint](test-joint.md).

What is uncertain:

- **Friction is assumed** at 0.08 to 0.18, as in the cycloidal comparison. It may be optimistic: for a published 14:1 stepped-planet gearbox we get a 2 to 4% loss at the teeth, and the lab [measured 9%][bipath] in total. Expect all the real gearboxes to be less efficient than these tables.
- **Tooth gaps are assumed** at 0.15 mm everywhere. They set the slack, and your printer decides them.
- **Tooth widths of the planned J3 to J5 gearboxes** are set here for the comparison. The [motor choice](motor-choice.md#elbow) suggests a wider last stage at the elbow, which would make every version longer.
- **Main printed parts** leave out washers, housings and brackets.
- **Not designed in detail:** bearings of the split ring's output, screws, the rope's clamps and tightener.
- **Rope strength** at 1 mm is scaled from the [2 mm rope's 1000 lb][rope2], and its stretch is assumed.
- **Shop pages** were read through a summarizing tool, some as stored copies. The papers were read directly.

Prices used: [688 bearings, $9.99 for 10][b688], [8 x 18 mm pins, $3.79 for 10][pin18], [8 x 36 mm pins, $13.85 for 10][pin36], plastic at $20 per kg, screws at $3 (estimate).

[sandia]: https://www.osti.gov/servlets/purl/1340266
[forte]: https://arxiv.org/abs/2507.15693
[taiwan]: https://www.mdpi.com/2673-4591/159/1/52
[bipath]: https://arxiv.org/abs/2611.24142
[bezzini]: https://www.mdpi.com/2218-6581/13/11/168
[c3d]: https://www.iris.santannapisa.it/retrieve/c966b2af-40d9-4f00-ae12-674c9b95831b/md-25-1816.pdf
[embir]: https://arxiv.org/abs/2202.12395
[twine]: https://www.fisheriessupply.com/fse-robline-dyneema-whipping-twine
[rope2]: https://www.velasailingsupply.com/new-england-ropes-2mm-hts-78-dyneema-single-braid
[b688]: https://www.walmart.com/ip/688-2RS-Ball-Bearing-8x16x5mm-Double-Sealed-Chrome-Steel-Bearings-10-Pack/314908247
[pin18]: https://www.zoro.com/zoro-select-standard-dowel-pin-8-mm-nominal-dia-18-mm-l-steel-10-pk-m390700800018/i/G3424045/
[pin36]: https://www.zoro.com/zoro-select-standard-dowel-pin-8-mm-nominal-dia-36-mm-l-steel-10-pk-m390700800036/i/G3423981/
