# Supporting hardware and budget

What the [testbed](glossary.md) needs around the arm: computer, power, emergency stop, light and mounts, with sizes, positions and prices. It also splits the [testbed budget](spec.md#testbed-system) of about $670.

Nothing here has been bought, built or measured. Prices were read from shop pages on 2026-12-25, in US dollars, many from saved copies of the page. Check them before ordering.

## Result

- **The arm's own items fit** on and under the pegboard of the [desk layout](desk-layout.md). The leader arm and monitor stand beside it.
- **The testbed costs about $670** before shipping and tax, at the prices we found. The first budget of $400 [was raised](decisions.md) to match. There is no reserve for price changes.
- **About $388 of the $670 is in rows that are at least partly estimates,** and the gearing is the largest at $110. The total can move by tens of dollars.

## Budget

Every part counts at full price, including parts already on hand. The computer, monitor and 3D printer are not included. You supply those yourself. *Listed* uses prices we found, for one testbed. *Low* is what each part might cost with cheaper choices. It is a list of possible savings, not a target, and is unproven. The rows are in [`budget.csv`](../hardware/supporting-hardware/budget.csv).

| Item | Listed | Low | Basis of the listed price |
|---|---|---|---|
| Motors | $55.07 | $55.07 | [Motor choice](motor-choice.md#cost) |
| Joint drivers | $76.64 | $76.64 | [Parts to buy](../hardware/parts-to-buy.md) |
| Gearing: bearings, screws and filament | $110.00 | $80.00 | [Rough estimate](motor-choice.md#cost) |
| Connectors and wiring | $44.97 | $28.00 | [Power wire][w18], [data wire][w22], [10 pairs of plugs][xt30], and $5 of ties, estimated |
| Gripper: servo, small board, converter | $36.81 | $30.00 | [Servo][servo], [controller][pico], [CAN board][canb], [converter][buck] |
| Filament for links and base | $27.98 | $20.00 | 2 kg, estimated, at [$13.99 a kg][petg]. Low: [about $10 a kg in a four-pack][petg4], a sale price from March 2026 |
| Screws and metal inserts | $15.00 | $10.00 | Estimate |
| Joint homing sensors | $10.00 | $5.00 | Estimate |
| Power-loss relays | $10.00 | $5.00 | Estimate, for the [slow sinking](motor-choice.md#when-power-is-lost) |
| **Arm** | **$386.47** | **$309.71** | |
| 24 V supply | $23.83 | $23.83 | [Parts to buy](../hardware/parts-to-buy.md) |
| USB-to-CAN adapter | $12.49 | $12.49 | [Shop page][can] |
| Emergency stop in a box | $10.99 | $10.99 | [Shop page][stop] |
| Mains inlet, cord and fuse | $10.08 | $10.08 | [Inlet with switch][inlet], [cord][cord], and a $1 fuse, estimated |
| Cutoff relay with socket | $8.99 | $8.99 | [Shop page][relay] |
| USB cables | $6.00 | $4.00 | Estimate |
| 10 A fuse and holder | $4.00 | $3.00 | Estimate |
| Start button and diodes | $3.00 | $3.00 | Estimate |
| Screws for the power box | $3.00 | $2.00 | Estimate |
| **Power and safety** | **$82.38** | **$78.38** | |
| Three 3-inch C-clamps | $17.94 | $17.94 | [$5.98 each][clamp] |
| Lamp and bulb | $25.98 | $25.98 | [Lamp][lamp] and [bulbs][bulb] |
| **Mounts and light** | **$43.92** | **$43.92** | |
| **Leader arm** | **$56.80** | **$35.00** | The parts cost of [U-Arm][uarm] with seven sensed axes. Low: our estimate with [potentiometers][pots] |
| **Cameras and mounts** | **$97.00** | **$68.00** | $59 for the scene camera and $38 for the wrist camera, from [the cameras](cameras.md). Low: a homemade post, and one USB extension fewer |
| **Total** | **$666.57** | **$535.01** | |

- **The arm with its power, safety parts and two clamps** is about $481 of the total.
- **Not counted yet: the [pegboard table top, walls and brace](desk-layout.md#enclosure).** Three sheets at [$13.29][pegboard] are $39.87. Paint and wood strips come on top and aren't priced. With them the total passes $670, until the prices of the [cheaper arm](decisions.md) are in this table.
- **Also not counted:** shipping, tax, a control board for the arm if one turns out to be needed (about $11), and spare parts. The relay alone adds $3.50 in shipping.
- **A leader arm built from bus servos doesn't fit.** The [SO-101][so101] uses six at $13.89 each, $83 before a seventh for the gripper.

## Positions and sizes

Positions use the arm's base frame, as in the [desk layout](desk-layout.md#positions-and-sizes): x points away from the operator, y points left. Numbers for code are in [`supporting_hardware.json`](../hardware/supporting-hardware/supporting_hardware.json).

| Item | x (mm) | y (mm) | Size, x × y × height (mm) | Gap to the moving arm (mm) |
|---|---|---|---|---|
| Emergency stop | −60 to 20 | −714.6 to −614.6 | 80 × 100 × 80, outside the right wall | 216 |
| Power box, **under** the table | −20 to 110 | 125 to 445 | 130 × 320 × 70 | Under the table |
| USB-to-CAN adapter, **under** the table | 120 to 200 | 125 to 165 | 80 × 40 × 30, estimate | Under the table |
| Arm clamps, two | −130 to −60 | 30 to 55 and −55 to −30 | 70 × 25, 35 above the pegboard | **1** |
| Leader arm clamp | −145 to −75 | −1012.5 to −987.5 | 70 × 25, 6 above the pegboard | 602 |
| Lamp arm | 475 to 499.6 | −382.5 to −357.5 | 25 × 25, from 560 to 660 above the pegboard | 178 |
| Lamp head | 310 to 490 | −460 to −280 | 180 across, 660 to 810 above the pegboard | 111 |
| Monitor stand | 300 to 500 | −1120 to −880 | 200 × 240, on the table | Outside the walls |
| Monitor, 24-inch | 410 to 470 | −1270 to −730 | 60 × 540, 76 to 426 above the pegboard | 314 |

- **Sizes:** the stop, supply and lamp shade come from their pages. The power box, clamps' outer shape, lamp arm, adapter and monitor are estimates.
- **The leader arm and monitor stand on the table,** whose top is 24 mm below the pegboard's. They need about 660 mm of table to the right of the board.

## Computer

- **Not part of the budget, and neither is the monitor.** The layout only reserves space for one. The VLA needs an [8 GB NVIDIA card](spec.md#software). A desktop PC goes on the floor to the right.
- **A laptop fits only with its front edge at x = 300 mm or farther back,** or the operator's hand on the leader arm hits it. A 240 mm deep one then sticks out 40 mm behind the table.
- **Two USB connections:** the USB-to-CAN adapter for the arm and the leader arm's own board, plus one for each camera.
- The adapter is the non-isolated version, so the computer and the arm share a ground.

## Power

Order of parts: wall, grounded cord, switched and fused inlet, 24 V supply, 10 A fuse, cutoff relay, arm.

- **Power box:** the [supply][psu] is 215 × 115 × 30 mm. A printed PETG cover closes its terminal end, and holds the inlet, 10 A fuse, relay and start button. A wall inside separates the mains side from the 24 V side.
- **Leave the vents and fan open.** The supply cools itself with a fan.
- **Mounting:** two printed brackets, screwed into the underside of the table with screws shorter than its top is thick.
- **A closed power brick would be safer to build,** with no mains wiring. A [220 W one][brick] costs $72.40 plus a cord, about $45 more than this supply with its inlet and cord.

**Warning: mains voltage can kill.** Unplug the cord before opening the cover, connect the ground wire to the supply's case, and set the supply's input switch to your local voltage before the first use.

## Emergency stop

The stop button has to cut 24 V to the [whole arm](connector-requirements.md#electrical-requirements), up to 10 A. The button is rated for less in use, so it switches a relay instead.

- **Pressing the button** opens its normally closed contact. The relay drops out and the arm loses power. A broken wire to the button does the same.
- **Releasing the button does not restart the arm.** Someone has to press the start button on the power box, which keeps the relay on through its own contact.
- **The arm sinks slowly when stopped.** It doesn't freeze. See [when power is lost](motor-choice.md#when-power-is-lost).
- **Bolt the button's box to the outer side of the right wall,** so it can't slide when hit. It sits by the operator's left hand, and nobody has to reach past the arm. Check that the wall doesn't give way when the button is hit.
- The leader arm runs on USB power and doesn't move by itself, so the stop doesn't cut it.
- Diodes protect the button from the relay coil and keep the start button from feeding the arm. The circuit is designed with the arm's wiring, and has not been tested.

## Clamps

| Load | Largest pull on one arm clamp (N) |
|---|---|
| Worst calculated load, 13 N·m | 83 |
| [Connector's limit](connector-requirements.md#loads), 40 N·m | 256 |

- **One clamp can carry most of the load.** When the arm turns sideways, the far clamp does most of the work. The [desk layout](desk-layout.md#clamping-the-base) gives 72 and 222 N for both clamps together, with the arm pointing straight ahead.
- **A [3-inch C-clamp][clamp] is listed at 740 lb,** about 3,290 N, so the printed base plate gives way first. Put a metal washer or plate under the clamp.
- **The table needs** a top up to about 40 mm thick and 40 mm of free underside along the front edge. The clamps also grip the base plate, pegboard and strips.
- **Keep the clamps close to the middle.** The gripper can fold back to within about 1 mm of them at the far ends of its [working limits](desk-layout.md#working-limits). The software treats them as [obstacles](collision-check.md) and stays 5 mm away.
- **The leader arm needs one clamp,** and a 40 mm lip from its base to the front edge.

## Light

One lamp with a 7-inch shade and an 800 lumen, 5000 K bulb, fixed to the top of the rear wall on the right, and pointed at the task area. We estimate 180 to 330 lux from the lamp alone, added to normal room light. The camera's exposure decides whether that is enough. The left side is kept for the [scene camera](cameras.md). Whether the lamp's reflection on the board disturbs it hasn't been checked for the new places. A 1600 lumen bulb doubles it, for about $5 more.

The [lamp's page][lamp] doesn't give its arm length. Check that its head reaches 720 mm above the pegboard, and that its clamp holds on a 5 mm board with a strip behind it.

## How it was checked

Run the check from the repository root. It needs numpy and takes a few seconds.

```
python hardware/supporting-hardware/check_supporting_hardware.py
```

It passed on 2027-01-01 on Linux. It tests that items don't overlap, stay clear of about 130,000 sampled arm poses, and that the clamps hold. It also adds up the budget.

What it leaves out:

- **Arm and leader arm shapes are estimates,** the same ones as in the [desk layout](desk-layout.md#how-it-was-checked). Cables, held objects and the wrist camera aren't included, so the gripper may even touch the arm clamps.
- **Clamp forces assume a stiff base plate** and ignore the arm's weight, which helps.
- **Light is a simple calculation** that treats the lamp as a flat disc and assumes the shade passes 80% of the bulb's light.

[pegboard]: https://www.doitbest.com/product/196567/alexandria-moulding-2-ft-x-4-ft-x-3-16-in-brown-mdf-pegboard-196567/
[w18]: https://www.studica.com/18-awg-redblack-flexible-silicone-bonded-wire-8m
[w22]: https://www.studica.com/22-awg-twisted-greenyellow-can-flexible-silicone-wire-8m
[xt30]: https://www.ebay.com/itm/276536849230
[servo]: https://www.robotshop.com/products/sunfounder-sf3218mg-metal-gear-digital-servo-20kg-high-torque
[pico]: https://www.sparkfun.com/raspberry-pi-pico-2.html
[canb]: https://www.waveshare.com/product/iot-communication/wired-comm-converter/rs232-rs485-can-dali2/sn65hvd230-can-board.htm
[buck]: https://www.newegg.com/p/2B7-003A-00009
[petg]: https://www.walmart.com/ip/10767806848
[petg4]: https://slickdeals.net/f/19263460-39-91-4kg-4x-1kg-elegoo-rapid-1-75mm-petg-3d-printer-filament-black-at-amazon
[can]: https://www.walmart.com/ip/CANable-USB-to-CAN-Module-CAN-Debug-Adapter-CAN-Bus-Analyzer-Debugging-Assistant-Non-Isolated-Version/10381457312
[stop]: https://www.walmart.com/ip/Red-Sign-Mushroom-Emergency-Stop-Pushbutton-Switch-Station-Twist-Release-1-NO-NC/499270214
[inlet]: https://www.jameco.com/z/IEC-GS-1-100-Adam-Technologies-Power-Entry-Module-C14-Unfiltered-Male-3-Position-250VAC-15A-Switch-Fused-for-1mm-Panel-Thickness_2095525.html
[cord]: https://p.monoprice.com/shop/electric-power-cord-afa84
[relay]: https://www.ebay.com/itm/234848654312
[clamp]: https://homedepot.com/p/Husky-3-in-Drop-Forged-C-Clamp-97891/205132116
[lamp]: https://www.ikea.com/us/en/p/tertial-work-lamp-dark-gray-20355434/
[bulb]: https://www.ikea.com/us/en/cat/led-bulbs-20514/f/e26-led-bulbs-ba004
[uarm]: https://arxiv.org/html/2509.02437v3
[pots]: https://www.taydaelectronics.com/catalogsearch/result/?q=b10k
[so101]: https://github.com/TheRobotStudio/SO-ARM100
[psu]: https://www.solosatoshi.com/wp-content/uploads/2025/11/mean-well-lrs-350-series-datasheet.pdf
[brick]: https://www.jameco.com/z/GST220A24-R7B-MEAN-WELL-221W-24V-9200mA-3-Wire-AC-DC-High-Reliability-Industrial-Desktop-Power-Adapter-DIN4-Plug-Level-VI_2226505.html
