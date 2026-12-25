# Parts to buy

Candidate purchases, **provisional and not ordered**. Quantities and sizes depend on the motor choice, which is still open. Prices were read from the shop pages on December 24, 2026, in US dollars. Nothing here has been tested.

| Part | Count | Unit price | Total | Why this one |
|---|---|---|---|---|
| [MKS SERVO42D][d42], **CAN version** | 5 | $11.79 | $58.95 | Driver for the NEMA-17 joints |
| [MKS SERVO57D][d57], **CAN version** | 1 | $17.69 | $17.69 | Driver for the NEMA-23 shoulder |
| [Mean Well LRS-350-24][psu] | 1 | $23.83 | $23.83 | 24 V supply. Includes the $4.06 charge for US stock |
| **Total** | | | **$100.47** | About a quarter of the $400 testbed budget, before driver shipping, tax and duty |

## Drivers

- They mount on the back of the motor, share one CAN bus at up to 1 Mbit/s, and read the motor's position with a magnet on its rear shaft ([manual][manual]). This fits one driver per joint and the 4-contact plug in the [connector requirements](../docs/connector-requirements.md).
- Current limits are 3.0 A and 5.2 A. That covers the 2.0 A 17HS19 motors and a 2.8 A NEMA-23.
- **The rated input is 12 to 24 V, so 24 V is the top of the range.** Set the supply to 24.0 V and don't turn it up. Check for voltage spikes when the arm brakes, in the single-joint test.
- The shop page says "RS485/CAN" without offering a choice. They are separate versions, so confirm CAN with the seller before ordering.
- The encoder sits on the motor, before the gearbox. It can't see gearbox slack or the joint's position after a restart.

## Power supply

- The arm needs up to 193 W (8.0 A) past its base, as calculated in the connector requirements. That is a worst case.
- The 350 W model gives 14.6 A. The [200 W model][psu200] gives 8.8 A, only 10% more than the worst case, and saves about $5.
- The supply can deliver more than the connector's 10 A rating, so the arm's 24 V line needs a 10 A fuse.
- Its mains terminals are exposed. It needs a covered enclosure, a grounded power cord and the input switch set to the local voltage. These are not priced yet.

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
