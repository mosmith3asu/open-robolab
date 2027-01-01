# Supporting hardware and budget

What the [testbed](glossary.md) needs around the arm: computer, power, emergency stop, light and mounts, with sizes, positions and prices. It also splits the [testbed budget](spec.md#testbed-system) of about $670.

Nothing here has been bought, built or measured. Prices were read from shop pages in December 2026, in US dollars, many from saved copies of the page. Check them before ordering.

## Result

- **Everything fits** on the 1200 × 600 mm desk of the [desk layout](desk-layout.md).
- **The testbed costs about $618** before shipping and tax, at the prices we found. That is about $52 under the $670 budget.
- **About $348 of it is in rows that are at least partly estimates.** The total can move by tens of dollars.

## Budget

Every part counts at full price, including parts already on hand. The computer, monitor and 3D printer are not included. You supply those yourself. *Listed* uses prices we found, for one testbed. *Low* is what each part might cost with cheaper choices. It is a list of possible savings, not a target, and is unproven. The rows are in [`budget.csv`](../hardware/supporting-hardware/budget.csv), and the arm's shop links in [`low_cost_arm.csv`](../hardware/arm-parts/low_cost_arm.csv).

| Item | Listed | Low | Basis |
|---|---|---|---|
| Motors | $36.92 | $36.92 | Priced. J1 to J3. Arm prices are from [`low_cost_arm.csv`](../hardware/arm-parts/low_cost_arm.csv) |
| Step drivers with shield | $11.89 | $11.89 | Priced |
| Fan for the drivers | $11.24 | $5.00 | Priced. Pack of four, see the [test joint](test-joint.md). The low price is an estimate for one |
| Control board | $7.00 | $7.00 | Priced |
| Home switches | $6.92 | $6.92 | Priced |
| Power-loss relays | $10.00 | $5.00 | Estimate. Shorts the J2 and J3 windings. See D-036 |
| Wrist and gripper servos | $95.51 | $95.51 | Part estimate. Four servos 82.52, adapter 4.99, converter 8.00 estimated |
| Bearings, rod and base bearing | $58.79 | $58.79 | Priced |
| Filament, 2 kg | $18.00 | $18.00 | Estimate |
| Screws and nuts | $20.00 | $10.00 | Estimate |
| Grease | $6.00 | $6.00 | Estimate |
| Wire and ties | $15.99 | $15.99 | Part estimate. Wire 12.99, ties 3.00 estimated |
| **Arm** | **$298.26** | **$277.02** | |
| 24 V supply | $20.39 | $20.39 | Priced |
| Mains inlet and cord | $9.08 | $9.08 | Priced |
| Box for the mains side | $15.00 | $15.00 | Estimate |
| Emergency stop in a box | $10.99 | $10.99 | [Shop page][stop] |
| Cutoff relay with socket | $12.49 | $12.49 | [Shop page][relay], with $3.50 shipping |
| Fuses, holder, start button, diodes, screws | $11.00 | $8.00 | Estimate |
| USB cable | $3.00 | $3.00 | Estimate |
| **Power and safety** | **$81.95** | **$78.95** | |
| Three 3-inch C-clamps | $17.94 | $17.94 | Priced. Two for the arm and one for the leader arm |
| Lamp and bulb | $25.98 | $25.98 | [Lamp][lamp] and [bulbs][bulb] |
| Pegboard table top and walls | $39.87 | $39.87 | Priced. Three sheets. Paint and wood strips aren't priced yet |
| **Mounts and light** | **$83.79** | **$83.79** | |
| Leader arm | $56.80 | $35.00 | Part estimate. Listed: the parts cost of [U-Arm][uarm] with seven axes. Low: our estimate with [potentiometers][pots] |
| Cameras and mounts | $97.00 | $68.00 | Part estimate. From [the cameras](cameras.md): scene camera 59, wrist camera 38. The low price needs a homemade post and one USB extension fewer |
| **Total** | **$617.80** | **$542.76** | |

- **The switch to the [$300 arm](low-cost-arm.md) brought the total down** from about $772, which was the price of the [earlier arm listed part by part](cost-review.md). The first version of this table said $666.57, because it had a round number for the gearing.
- **Two items were added since:** the driver fan and the pegboard table and walls, together $51.
- **Not counted:** tax, shipping except where noted, paint and wood strips for the pegboard, a spring or brake for the shoulder, and spare parts. A steel hub for the shoulder motor adds $15 if the printed one fails.
- **A leader arm built from bus servos would use most of what is left.** The [SO-101][so101] uses six at $13.89 each. Seven cost $97, about $40 more than planned here.

## Positions and sizes

Positions use the arm's base frame, as in the [desk layout](desk-layout.md#positions-and-sizes): x points away from the operator, y points left. Numbers for code are in [`supporting_hardware.json`](../hardware/supporting-hardware/supporting_hardware.json).

| Item | x (mm) | y (mm) | Size, x × y × height (mm) | Gap to the moving arm (mm) |
|---|---|---|---|---|
| Emergency stop | −100 to −20 | −420 to −340 | 80 × 80 × 100 | 44 |
| Power box, **under** the desktop | −20 to 110 | 125 to 445 | 130 × 320 × 70 | Under the desk |
| USB-to-CAN adapter, **under** the desktop | 120 to 200 | 125 to 165 | 80 × 40 × 30, estimate | Under the desk |
| Arm clamps, two | −130 to −60 | 30 to 55 and −55 to −30 | 70 × 25, 35 above the desk | **11** |
| Leader arm clamp | −145 to −75 | −622 to −598 | 70 × 25, 30 above the desk | 260 |
| Lamp foot | 450 to 500 | −450 to −400 | 50 × 50 × 100 | 73 |
| Lamp pole | 475 to 500 | −435 to −410 | 25 × 25, up to 750 above the desk | 95 |
| Lamp head | 310 to 490 | −490 to −310 | 180 across, 750 to 900 above the desk | 194 |
| Monitor stand | 300 to 500 | −790 to −550 | 200 × 240 | 125 |
| Monitor, 24-inch | 410 to 470 | −940 to −400 | 60 × 540, 100 to 450 above the desk | 40 |

- **Sizes:** the stop, supply and lamp shade come from their pages. The power box, clamps' outer shape, lamp foot and pole, adapter and monitor are estimates.
- **The monitor sticks out 190 mm past the right edge,** and its stand 40 mm. A smaller monitor or stand avoids this. The lamp stands behind it.

## Computer

- **Not part of the budget, and neither is the monitor.** The layout only reserves space for one. The VLA needs an [8 GB NVIDIA card](spec.md#software). A desktop PC goes on the floor to the right.
- **A laptop fits only with its front edge at x = 300 mm or farther back,** or the operator's hand on the leader arm hits it. A 240 mm deep one then sticks out 40 mm behind the desk.
- **Two USB connections:** the USB-to-CAN adapter for the arm and the leader arm's own board, plus one for each camera.
- The adapter is the non-isolated version, so the computer and the arm share a ground.

## Power

Order of parts: wall, grounded cord, switched and fused inlet, 24 V supply, 10 A fuse, cutoff relay, arm.

- **Power box:** the [supply][psu] is 215 × 115 × 30 mm. A cover closes its terminal end, and holds the inlet, 10 A fuse, relay and start button. **Use a bought metal or flame-rated plastic box for the mains side,** not printed PLA, which softens near 60 °C and can burn. It isn't chosen or priced yet. A wall inside separates the mains side from the 24 V side.
- **Leave the vents and fan open.** The supply cools itself with a fan.
- **Mounting:** two printed brackets, screwed into the underside of the desk with screws shorter than the desktop is thick.
- **A closed power brick would be safer to build,** with no mains wiring. A [220 W one][brick] costs $72.40 plus a cord, about $45 more than this supply with its inlet and cord.

**Warning: mains voltage can kill.** Unplug the cord before opening the cover, connect the ground wire to the supply's case, and set the supply's input switch to your local voltage before the first use.

## Emergency stop

The stop button has to cut 24 V to the [whole arm](connector-requirements.md#electrical-requirements), up to 10 A. The button is rated for less in use, so it switches a relay instead.

- **Pressing the button** opens its normally closed contact. The relay drops out and the arm loses power. A broken wire to the button does the same.
- **Releasing the button does not restart the arm.** Someone has to press the start button on the power box, which keeps the relay on through its own contact.
- **The arm sinks slowly when stopped.** It doesn't freeze. See [when power is lost](motor-choice.md#when-power-is-lost).
- **Screw or clamp the button's box to the desk,** so it can't slide when hit. It sits by the operator's left hand.
- The leader arm runs on USB power and doesn't move by itself, so the stop doesn't cut it.
- Diodes protect the button from the relay coil and keep the start button from feeding the arm. The circuit is designed with the arm's wiring, and has not been tested.

## Clamps

| Load | Largest pull on one arm clamp (N) |
|---|---|
| Worst calculated load, 13 N·m | 83 |
| [Connector's limit](connector-requirements.md#loads), 40 N·m | 256 |

- **One clamp can carry most of the load.** When the arm turns sideways, the far clamp does most of the work. The [desk layout](desk-layout.md#clamping-the-base) gives 72 and 222 N for both clamps together, with the arm pointing straight ahead.
- **A [3-inch C-clamp][clamp] is listed at 740 lb,** about 3,290 N, so the printed base plate gives way first. Put a metal washer or plate under the clamp.
- **The desk needs** a top up to about 65 mm thick and 40 mm of free underside along the front edge.
- **Keep the clamps close to the middle.** The gripper can fold back to within 11 mm of them at the far ends of its [working limits](desk-layout.md#working-limits). The software should treat them as part of the base.
- **The leader arm needs one clamp,** and a 40 mm lip from its base to the front edge.

## Light

One lamp with a 7-inch shade and an 800 lumen, 5000 K bulb, clamped to the rear edge on the right, behind the monitor, and pointed at the task area. We estimate 160 to 270 lux from the lamp alone, added to normal room light. The camera's exposure decides whether that is enough. The rear left corner is kept for the [scene camera](cameras.md). Seen from there, the lamp's reflection on a flat desk falls behind the task area. A 1600 lumen bulb doubles it, for about $5 more.

The [lamp's page][lamp] doesn't give its arm length. Check that its head reaches 800 mm above the desk.

## How it was checked

Run the check from the repository root. It needs numpy and takes a few seconds.

```
python hardware/supporting-hardware/check_supporting_hardware.py
```

It passed on 2026-12-25 on Linux. It tests that items don't overlap, stay clear of about 130,000 sampled arm poses, and that the clamps hold. It also adds up the budget.

What it leaves out:

- **Arm and leader arm shapes are estimates,** the same ones as in the [desk layout](desk-layout.md#how-it-was-checked). Cables, held objects and the wrist camera aren't included, so the arm clamps' 11 mm gap may shrink.
- **Clamp forces assume a stiff base plate** and ignore the arm's weight, which helps.
- **Light is a simple calculation** that treats the lamp as a flat disc and assumes the shade passes 80% of the bulb's light.

[stop]: https://www.walmart.com/ip/Red-Sign-Mushroom-Emergency-Stop-Pushbutton-Switch-Station-Twist-Release-1-NO-NC/499270214
[relay]: https://www.ebay.com/itm/234848654312
[clamp]: https://homedepot.com/p/Husky-3-in-Drop-Forged-C-Clamp-97891/205132116
[lamp]: https://www.ikea.com/us/en/p/tertial-work-lamp-dark-gray-20355434/
[bulb]: https://www.ikea.com/us/en/cat/led-bulbs-20514/f/e26-led-bulbs-ba004
[uarm]: https://arxiv.org/html/2509.02437v3
[pots]: https://www.taydaelectronics.com/catalogsearch/result/?q=b10k
[so101]: https://github.com/TheRobotStudio/SO-ARM100
[psu]: https://www.solosatoshi.com/wp-content/uploads/2025/11/mean-well-lrs-350-series-datasheet.pdf
[brick]: https://www.jameco.com/z/GST220A24-R7B-MEAN-WELL-221W-24V-9200mA-3-Wire-AC-DC-High-Reliability-Industrial-Desktop-Power-Adapter-DIN4-Plug-Level-VI_2226505.html
