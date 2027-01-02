# Bench supply for the test joint

How to turn a bare 24 V, 15 A supply (model 360-24) into a safe source for the [test joint](test-joint.md): a closed box, a ground connection, two fuses and an emergency stop. **This is a drawing and a checklist. Nothing has been built or measured.**

**Warning: mains voltage can kill.** If you haven't wired mains before, have someone who has check your work at the two points marked below, or use the [alternative without mains wiring](#alternative-without-mains-wiring).

![Wiring from the wall outlet to the test joint](images/bench-supply-wiring.png)

## Result

- **Every mains part is inside one closed steel box,** and the box, its door and the supply's case are connected to ground. If a live wire comes loose and touches metal, a fuse or breaker cuts the power.
- **A 3 A fuse right after the supply** limits what a fault on the 24 V side can do. The supply alone could push 15 A through it.
- **The emergency stop cuts the 24 V directly.** It doesn't cut the mains. Releasing it brings the 24 V back, but the [firmware](test-joint-firmware.md#bench-check) keeps the motor off until you switch it on again.
- **For one joint only.** The whole arm needs a 10 A fuse, and the [cutoff relay and start button](supporting-hardware.md#emergency-stop), because the button can't switch that much.

## If your supply already has a closed cover

**The supply on hand has one, as reported by its owner: a closed steel cover hides its terminals.** It then needs no box and no mains wiring. The cover takes the place of the box in the drawing, and wires 1 to 5 are already there. Only the 24 V side, wires 6 to 9, has to be added.

- **The cover must really be closed:** no mains screw or bare wire can be seen or touched, nothing larger than the vents is open, and it can't be removed without a tool.
- **The cord has three pins** and is held by a grip or inlet, so that pulling on it doesn't pull on the terminals.
- **Putting the 24 V wires in may mean opening the cover.** Unplug it first, wait 5 minutes, and measure 0 V between L and N. Lead the wires out through a hole with a grip or rubber ring, away from the mains wires, and put the cover back. The 3 A fuse can sit right outside.
- **Look for a mains fuse** in the inlet while it is open. Without one, only a fuse inside the supply, which we haven't confirmed, and the building's breaker protect the cord. The cord must then be rated for 10 A or more.
- **Checklist:** do [step 1](#1-before-you-wire) without the box, the 24 V points of [step 2](#2-wire-it), then steps 3 to 5 in full. Read "cover" for "box" and "door". **Don't skip row 1 of step 3:** it shows whether the cover is really grounded. Skip a check of a fuse or switch that the supply doesn't have. If you can't reach L, N or +V with the cover closed, do rows 2, 3 and 6 while it is open.

The rest of this guide also covers a supply with open terminals.

## Alternative without mains wiring

**A closed power brick is safer, because its maker has already done the mains side.** The 24 V side stays the same: fuse, emergency stop and plug. Skip wires 1 to 5 and the box, and start the checklist at [step 3](#3-measure-with-the-cord-unplugged), rows 6 to 8, measuring from the brick's own plug instead of the supply's terminals.

| Source | Still to buy for the test joint | For the arm later |
|---|---|---|
| Supply on hand, which has a closed cover | Nothing | The same supply, with a 10 A fuse |
| A supply with open terminals, in a box | $40.69 for the box | The same supply and box, plus cooling |
| [24 V, 3.75 A brick][brick90] | $30.80 and a cord | Too small. The supply on hand or a larger brick |
| [24 V, 9.2 A brick](supporting-hardware.md#power) | $72.40 and a cord | The same brick. The arm is planned for 8.0 A |

Shop prices, before tax, shipping and tariffs.

## Parts

| Part | What to look for |
|---|---|
| 24 V supply, model 360-24 | On hand |
| Mains inlet and cord | On hand. Three pins, with a fuse holder in the live wire, and a switch if possible. Check the size of its fuse. The cord must be rated 10 A or more |
| [Steel box, 12 × 8 × 6 inches, with mounting plate][box] | $40.69, only for a supply with open terminals. Measure your supply first: with 215 × 115 × 50 mm, about 75 mm is left for wires and inlet. A bigger box is easier to wire |
| Mains fuse | 6.3 A, time-lag (marked T, or slow-blow), 250 V, ceramic. Most inlets take 5 × 20 mm |
| Blade fuse holder with cap, and 3 A blade fuses | Car type (ATO or ATC), with wires of 16 AWG or thicker. These fuses are [rated for 32 V DC][fuse]. Many small glass fuses are rated for AC only |
| Emergency stop in a box | With a *normally closed* contact (NC), one that is closed until you press |
| Mains wires inside the box | 18 AWG, insulated for 300 V or more. The black, white and green wires from a spare grounded cord work well. Hookup wire may not be rated for mains |
| 24 V wires | 18 AWG, red for plus. For minus use blue, or any color but black, white or green, so that it can't be taken for a mains wire |
| Small parts | Ring or fork crimp terminals that fit the supply's screws, insulated push-on terminals for the inlet, M4 screw with nuts and toothed washers, cable grip, cable ties, [XT30 plug](../hardware/parts-on-hand.md#bearings-fasteners-and-other-parts) |
| Tools | Multimeter rated for mains (CAT II 300 V or better), crimping tool, outlet with GFCI |

- **A GFCI** is the outlet with *Test* and *Reset* buttons, common in bathrooms and kitchens. It cuts the power when current leaks to ground. Plug-in adapters exist. Outside North America it is called an RCD, and may be in your fuse box.
- **The inlet has to fit the box.** The [planned inlet](supporting-hardware.md#budget) snaps into metal of at most 1 mm, and this box is listed as 1.5 mm thick, so there it needs a screw-on type. If yours has no fuse, add a 250 V panel fuse holder in the live wire.

## Wires

| No. | From | To | Color |
|---|---|---|---|
| 1 | Inlet ground pin | Ground bolt | Green |
| 2 | Ground bolt | Supply ground terminal | Green |
| 3 | Ground bolt | Box door | Green |
| 4 | Inlet live out | Supply L | Black |
| 5 | Inlet neutral out | Supply N | White |
| 6 | Supply +V | Fuse holder in | Red |
| 7 | Fuse holder out | Stop NC in | Red |
| 8 | Stop NC out | Output plug + | Red |
| 9 | Supply -V | Output plug - | Blue |

Colors are for North America. In most 230 V countries live is brown, neutral is blue and ground is green and yellow. Mark the 24 V minus differently there.

![Where the parts sit in the box](images/bench-supply-box.png)

- **Follow the letters on your supply, not the drawing.** The ground terminal is marked FG, ⏚ or \#.
- **Many inlets have separate tabs for switch and fuse,** joined by short wires. Follow the drawing that came with yours. Step 3 shows whether it is right.
- **The 24 V minus isn't joined to the box.** The USB cable may connect it to the computer's ground, which is enough.

## Checklist

**If one check fails, stop there.** Don't go on and don't try a bigger fuse. Find the cause with the cord unplugged.

### 1. Before you wire

- [ ] The cord isn't plugged in. Keep the plug where you can see it.
- [ ] The label on the supply says 24 V, 15 A, and lists your mains voltage.
- [ ] If the supply has a 115/230 V switch, often behind a slot in its side, it is set to your voltage. The wrong setting can destroy it. Look for the switch even if the label or a shop page gives one wide range, such as 90 to 265 V: one [similar supply][hs] lists that and still has a switch.
- [ ] Supply and inlet fit the box, with room for the wires and with the vents and fan clear.
- [ ] All holes are drilled and smoothed, and no metal chips are left, before the supply goes in. Holes you don't use are plugged.

### 2. Wire it

- [ ] **Supply:** screwed to the mounting plate. Screws that go too deep can touch live parts inside, so let them reach no deeper than the thread in the case, and measure that first.
- [ ] **Ground first:** scrape the paint off around the bolt. Use ring terminals, toothed washers and a nut that holds nothing else. Connect the door with a wire long enough to open it.
- [ ] **Live and neutral:** every crimp survives a firm pull. No bare wire sticks out, and push-on terminals are insulated.
- [ ] **24 V side:** fuse holder close to +V. Leave the fuse out for now.
- [ ] **Stop:** use its two NC screws. Find them with the multimeter: it beeps while the button is out and stops when you press.
- [ ] **Plug:** use the XT30 half with *sockets*, so that no bare pin carries 24 V. Plus and minus match the marks on the plug.
- [ ] Mains and 24 V wires are tied down separately and can't reach each other. The cable grip holds when you pull.
- [ ] The plastic cover is back on the supply's terminals, if it has one.
- [ ] **Have someone check it here,** before the first measurement.

### 3. Measure with the cord unplugged

Plug the cord into the inlet, but not into the wall. Put in the mains fuse. Set the multimeter to resistance and note what it shows with its probes touching, then subtract that.

| No. | Measure between | Expect |
|---|---|---|
| 1 | Ground pin of the wall plug, and each of: box, door, supply's case | Less than 1 Ω |
| 2 | Live blade of the plug (the narrow one) and the supply's L | Less than 1 Ω switched on. Open when switched off, and open without the mains fuse |
| 3 | Neutral blade (the wide one) and the supply's N | Less than 1 Ω switched on |
| 4 | Ground pin, and each of the other two blades, switched on | Open: over 1 MΩ. It may start lower and climb |
| 5 | Live and neutral blade, switched on | No beep. It may start low and climb |
| 6 | Supply's +V and the plug's plus, with the 3 A fuse in | Less than 1 Ω with the stop released. **Open when pressed,** and open without the fuse |
| 7 | Supply's −V and the plug's minus | Less than 1 Ω |
| 8 | Output plug, plus to minus, stop released | No lasting beep |
| 9 | Box, and each side of the output plug | Open: over 1 MΩ |

- *Open* means that the meter shows no connection, often as OL.
- **If the live blade connects to N instead of L,** wires 4 and 5 are swapped.
- **This doesn't prove the insulation at mains voltage.** That takes a special tester. The GFCI and the ground connection protect you if it fails.

### 4. First power, with nothing attached

- [ ] Both fuses are in. The door is closed and fastened. **It stays closed while the cord is plugged in.**
- [ ] The multimeter is set to DC volts and connected to the output plug, without touching probe to probe.
- [ ] The stop is pressed and the inlet's switch is off. Press *Test* on the GFCI to see that it trips, then *Reset*.
- [ ] Stand to the side, plug in and switch on. Nothing trips, smells or hums loudly. The meter shows 0 V.
- [ ] Release the stop: 23.5 to 24.5 V, without a minus sign.
- [ ] **Press the stop: it drops below 1 V at once.** Repeat this five times.
- [ ] Leave it on for 10 minutes with the stop released. Then unplug it. The outside of the box is at most slightly warm.
- [ ] **Have someone look at these results** if this is your first mains build.

If the GFCI trips, live current is reaching ground. If the mains fuse blows when you switch on, it can be a fault or only the surge of the start, which a similar supply lists as 60 A. Repeat step 3 before you put in a new one of the same size.

### 5. Connect the test joint

- [ ] The [driver, relay circuit and divider](test-joint-firmware.md#bench-check) are wired and checked.
- [ ] The stop is pressed **before** the plug goes in or comes out. The capacitor on the driver can spark otherwise.
- [ ] The stop is fixed where you can hit it without reaching over the joint.

### Every time

- [ ] Press the stop once before you start. The supply reading in the firmware's `state` must drop to about 0 V. A contact can weld shut without showing it.
- [ ] Unplug when you leave. The switch on the inlet may cut only one wire.

**To open the box,** unplug it, wait 5 minutes, and measure that the output and L to N show 0 V. Never open the supply itself: its capacitors stay charged.

## What was checked, and against what

Run from the repository root. It needs `matplotlib`.

```
python hardware/bench-supply/draw_bench_supply.py
```

It passed on 2027-01-02 on Linux. It goes through all 32 combinations of switches and fuses in the [wire list](../hardware/bench-supply/bench_supply.json): no shorts, metal always grounded, and the stop and each fuse always cut their wire. It also redraws both pictures. **It checks the drawing, not your wiring.**

| Point | Source | What it says |
|---|---|---|
| Terminals, size and ground | [Data sheet of one S-360-24][hs], with a connection diagram | L, N, ground, three −V, three +V, as in the box drawing. 215 × 115 × 50 mm, 110/230 V switch on the side next to L. It must be grounded through a 3-pin plug |
| The same | [Mean Well's installation manual][install] and [LRS-350-24 data][lrs] | The same order. The ground terminal must be connected to ground |
| The same | [Manual of another S-360-24][s360] | L, N, \#, +V, −V. Set its 110/220 V switch first |
| Wire size | Mean Well's installation manual | 18 AWG up to 6 A |
| 3 A fuse | [Littelfuse data][fuse] | 32 V DC. Opens within 0.5 s at 3.5 times its rating. The supply can give 5 times |
| Stop contact | [A similar 22 mm button][viox] | 4 A at 24 V DC |
| Ground test | [OSHA][osha] | Test it before first use and after repairs. The 1 Ω limit is ours |

Calculated, with an estimated power factor and heat transfer: at the fuse's limit of 72 W the supply draws about 1.2 A from a 115 V outlet and makes 10 W of heat, which warms the air in the closed box by about 11 °C. The whole arm would warm it by about 30 °C, so its box needs cooling.

**Not confirmed:**

- **The supply's own document.** Its maker isn't known, so its terminal order, voltage switch, size and screw depth come from similar models. Its own label wins.
- **The stop's rating for DC.** [Its page][stop] lists 10 A and 660 V without saying AC or DC. The 4 A above is another maker's.
- **The cover of the supply on hand.** Its owner reports that it is closed. How the cord enters, whether there is a mains fuse or switch, and whether the cover is grounded are not known. Step 3 tests the ground.
- **The box's inside size.** One [page for the same size][box2] gives two different depths, 117 and 132 mm. The cheaper listing has no drawing.
- **Whether the surge blows the 6.3 A fuse.** That needs a try.
- **Local rules.** This wasn't checked against an electrical code or by an electrician.

[brick90]: https://www.jameco.com/z/GST90A24-P1M-MEAN-WELL-24-Volt-3750mA-90-Watt-3-Wire-Regulated-Switching-Desktop-Power-Adapter-2-5mm-Plug-Level-VI_2223494.html
[box]: https://homedepot.com/p/SKYSHALO-NEMA-Steel-Enclosure-12-x-8-x-6in-NEMA-4X-Steel-Electrical-Box-Electrical-Junction-Box-with-Mounting-Plate-DQXJSTCFS30X20X15V0-S307/335416014
[box2]: https://www.homedepot.com/p/VEVOR-Electrical-Enclosure-12-in-x-8-in-x-6-in-NEMA-4X-Carbon-Steel-IP66-Waterproof-Junction-Box-for-Outdoor-Indoor-DQXJSTCFS30X20X15V0/320666806
[fuse]: https://www.mouser.com/catalog/specsheets/littelfuse_littelfuse_atof_datasheet.pdf
[install]: https://www.meanwell.com/Upload/PDF/Enclosed_Type_EN.pdf
[hs]: https://www.handsontec.com/dataspecs/power%20supply/360W-24V-15A-SMPS.pdf
[lrs]: https://www.led-card.com/PDF/LRS-350-24.pdf
[s360]: https://manuals.plus/asin/B0FHGPSKJB
[viox]: https://viox.com/product/la38-22mm-industrial-push-button-switches/
[osha]: https://www.osha.gov/electrical/hazards/aegcp
[stop]: https://www.walmart.com/ip/Red-Sign-Mushroom-Emergency-Stop-Pushbutton-Switch-Station-Twist-Release-1-NO-NC/499270214
