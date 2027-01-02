# Parts to buy

> **Out of date since December 30, 2026.** Use the [test joint's order list](../docs/test-joint.md#parts-to-order) and the [$300 arm](../docs/low-cost-arm.md). The shoulder motor is now the 23HS30-2804S2 ([D-280](../docs/decisions.md)).

Candidate purchases, **provisional and not ordered**. Quantities follow the [motor choice](../docs/motor-choice.md). Parts [on hand](parts-on-hand.md) are not repeated here. Prices were read from the shop pages on December 24, 2026, in US dollars. Nothing here has been tested.

| Part | Count | Unit price | Total | Why this one |
|---|---|---|---|---|
| [MKS SERVO42D][d42], **CAN version** | 5 | $11.79 | $58.95 | Driver for the NEMA-17 joints |
| [MKS SERVO57D][d57], **CAN version** | 1 | $17.69 | $17.69 | Driver for the NEMA-23 shoulder |
| [23HS22-2804D][n23], NEMA-23 with a rear shaft | 1 | $17.68 | $17.68 | Shoulder motor (J2) |
| [17HS08-1004S][m08], pancake NEMA-17 | 1 | $7.99 | $7.99 | Tool roll motor (J6) |
| **Total** | | | **$102.31** | Before shipping, tax and duty |

The 24 V supply is no longer on this list, because one is [on hand](parts-on-hand.md#power-supplies). The section below is for builders who need one.

**Stock on December 30:** StepperOnline showed only two 23HS22-2804D, in China. [Another shop](https://www.oyostepper.com/goods-81-Dual-Shaft-Nema-23-Stepper-Motor-Bipolar-126Nm-1784ozin-28A-25V-57x57x56mm-4-Wires.html) lists the same model number for $19.87, without saying whether it is in stock.

## Check before ordering

**Can the driver read each motor?** The driver's magnet is [glued to the end of the shaft][install] at the back of the motor, so the back cover needs an opening there.

| Motor | Shaft end reachable from the back |
|---|---|
| 17HS19-2004S1 | Yes, seen in a photo of one on hand |
| 17HS4401 | Yes, seen in a photo of the one on hand. It sits slightly inside the cover, so check the magnet distance when fitting the driver |
| 23HS22-2804D | Yes, by its shop page: a rear shaft 8 mm across and 13.5 mm long. The driver then needs spacers, to be measured when both parts arrive |
| 23HE22-2804S, the first choice | No, as confirmed by the owner. Not used |
| 17HS08-1004S | No, as confirmed by the owner. Used only at J6, which is slow enough for its driver to run without a magnet ([driver choice](../docs/driver-choice.md)) |

J5 now uses the 17HS4401 on hand, and J4 the spare 17HS19-2004S1 ([D-182](../docs/decisions.md)). Without a magnet, J6's driver can't notice lost steps. The J6 motor isn't needed for the single-joint test, so it can wait.

## Drivers

The [driver choice](../docs/driver-choice.md) checks these and proposes a control board and home switches to go with them. It also lists what to do if a rear shaft can't be reached.

- They mount on the back of the motor, share one CAN bus at up to 1 Mbit/s, and read the motor's position with a magnet on its rear shaft ([manual][manual]). This fits one driver per joint and the 4-contact plug in the [connector requirements](../docs/connector-requirements.md).
- Current limits are 3.0 A and 5.2 A. That covers every chosen motor: at most 2.0 A on the NEMA-17 joints and 2.8 A at the shoulder.
- **The rated input is 12 to 24 V, so 24 V is the top of the range.** Set the supply to 24.0 V and don't turn it up. Check for voltage spikes when the arm brakes, in the single-joint test.
- The shop page says "RS485/CAN" without offering a choice. They are separate versions, so confirm CAN with the seller before ordering.
- The encoder sits on the motor, before the gearbox. It can't see gearbox slack or the joint's position after a restart.

## Power supply

- The arm needs about 7 A in the worst case, as calculated in the [motor choice](../docs/motor-choice.md#current). The connector requirements plan for 8.0 A.
- The 350 W model gives 14.6 A. The [200 W model][psu200] gives 8.8 A, only 10% more than the planned 8.0 A, and saves about $5.
- The supply can deliver more than the connector's 10 A rating, so the arm's 24 V line needs a 10 A fuse.
- Its mains terminals are exposed. It needs a covered enclosure, a grounded power cord and the input switch set to the local voltage. These, and the fuse and USB-to-CAN adapter, are priced in [supporting hardware](../docs/supporting-hardware.md#budget).

## Checking a part already owned

A part on hand can replace one above if it passes every line.

| Part | What to read | Passes if |
|---|---|---|
| Driver | Model and count | One is needed for each joint |
| Driver | Input voltage | Its range includes 24 V |
| Driver | Current per phase, RMS if given | At least the motor's rated current: 2.0 A for a 17HS19 |
| Driver | Connection | CAN. A driver with only step and direction inputs can't share the arm's bus, but may still run the single-joint test |
| Supply | Output voltage | 24 V DC |
| Supply | Output current | At least 10 A for the full arm. A smaller one may still run the single-joint test |
| Supply | Brand, model and safety marks | Has overload and short-circuit protection |

[d42]: https://electropeak.com/mks-servo42d-nema17-closed-loop-stepper-motor-driver
[d57]: https://electropeak.com/mks-servo57d-nema17-closed-loop-stepper-motor-driver
[psu]: https://www.omc-stepperonline.com/lrs-350-24-mean-well-350w-24vdc-14-6a-115-230vac-enclosed-switching-power-supply-lrs-350-24
[psu200]: https://www.omc-stepperonline.com/lrs-200-24-mean-well-200w-24vdc-8-8a-115-230vac-enclosed-switching-power-supply-lrs-200-24
[manual]: https://manualmachine.com/mks/servo57d/28599338-user-manual
[n23]: https://www.omc-stepperonline.com/dual-shaft-nema-23-bipolar-1-2nm-169-9oz-in-2-8a-57x57x56mm-4-wires-23hs22-2804d
[m08]: https://www.omc-stepperonline.com/nema-17-bipolar-1-8deg-16ncm-22-6oz-in-1a-3-7v-42x42x20mm-4-wires.html
[install]: https://github-wiki-see.page/m/makerbase-mks/MKS-SERVO42C/wiki/Install-the-motor
