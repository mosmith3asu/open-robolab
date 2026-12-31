# Motor drivers and joint sensing

> **Partly out of date since December 30, 2026.** The arm now carries 0.5 kg, has servos in the wrist and simple step drivers in the base, see [D-190 to D-193](decisions.md) and the [$300 arm](low-cost-arm.md). The drivers below were chosen before that.

Which board drives each motor, what runs the [joint firmware](modules.md#firmware-modules), and how each joint finds its position. **The owner accepted it for the single-joint test.** The other joints are decided after its measurements. It is based on manuals, shop pages and calculation. Nothing has been bought, connected or measured.

Prices were read on 2026-12-25, some from saved copies of the page, in US dollars before shipping. The numbers are in [`driver_choice.json`](../hardware/driver-choice/driver_choice.json).

## Result

| Job | Choice | Cost |
|---|---|---|
| Drive J1, J3, J4, J5, J6 | [MKS SERVO42D][d42], CAN version, with its maker's firmware | 5 × $11.79 |
| Drive J2 | [MKS SERVO57D][d57], CAN version, with its maker's firmware | $17.69 |
| Run our joint firmware (F1) | One control board in the arm's base: [XIAO ESP32-S3][xiao] with a [CAN board][canb] | $11.99 |
| Find each joint's position | The driver's magnet sensor on the motor, plus one [small switch][switch] per joint | $6.92 for ten |
| **Total** | | **$95.55** |

- **It costs $3.58 less than the [budget](supporting-hardware.md#budget)** has for the same jobs. The control board replaces the $12.49 USB-to-CAN adapter.
- **It fits the [connector](connector-requirements.md).** 24 V, ground and the two data wires reach every driver, and the home switch plugs into the driver next to it.
- **The drivers alone aren't enough.** Their manuals describe no joint limits in software, and their own blocked-motor protection lets the arm drop. The control board covers both.
- **J6 needs a decision in part design.** The 47 of 52 mm estimated for it leave out the driver behind the motor. See [the wrist](#wrist-space).

## Why a control board

F1 has to do four things. This is what the drivers' firmware offers, from the [CAN manual for V1.0.5][man5], the [RS-485 manual for V1.0.6][man6] and the maker's [list of changes up to V1.0.9][changes]. We couldn't open the V1.0.9 manual itself.

| F1's job | Driver by itself | With the control board |
|---|---|---|
| Refuse positions beyond the joint limits | **No.** Limits only through end switches, and the SERVO42D has one switch input | Yes, built in |
| Take narrower limits at each start ([D-046](decisions.md)) | **No** | Yes, over USB |
| Find the joint's position after a restart | Partly. It can run to a switch, one motor at a time | Yes, all joints in a safe order |
| Handle lost messages | **Unclear.** V1.0.9 adds a time limit between messages, but we don't know what the motor does then | Yes, see [below](#what-happens-when-something-goes-wrong) |

- **The computer could send CAN messages directly,** as the budget assumed. Then a crashed program would leave no limits in force, which breaks our firmware rule.
- **Writing our own driver firmware** would also work, but we found none ready for these boards, and it means controlling the motor's current ourselves. It is the fallback if the maker's firmware moves too roughly.
- **Why an ESP32-S3:** it has a [built-in CAN controller][twai]. The Raspberry Pi Pico 2 planned for the gripper has none, and the usual software replacement, [can2040, is under GPLv3][can2040], which doesn't fit our Apache 2.0 code well. Consider the same board for the gripper.

## Other drivers

| Driver | Price | Why not |
|---|---|---|
| **MKS SERVO42D and 57D** | **$11.79 and $17.69** | **Chosen: CAN, sits on the motor, enough current, one family for both motor sizes** |
| [Ultralight N17][n17] | $60 | Sold out, doesn't read the motor's position, and costs about five times as much |
| [CLN17][cln] | No shop found | Up to 2 A peak, too little for J1, and its software isn't finished |
| Step and direction drivers in the base | Not priced | Needs 4 wires per motor through the arm, which the [connector rules](connector-requirements.md#why-each-module-has-its-own-driver) exclude |

**Prices differ a lot between shops.** The CAN version of the SERVO42D is $11.79 at the shop above, whose page doesn't say which version you get, and [$27.07 at another][abra] that names it clearly. At that price, the five small drivers would cost $76 more.

## Does it fit the motors

| Joint | Current set, of the driver's limit (A) | Motor at full speed (rpm) | Switch must repeat within |
|---|---|---|---|
| J1 | 2.0 of 3.0 | 119 | ±22° |
| J2 | 2.4 of 5.2 | 605 | ±5° |
| J3 | 1.6 of 3.0 | 1,042 | ±5° |
| J4 | 1.7 of 3.0 | 240 | ±11° |
| J5 | 1.0 of 3.0 | 605 | ±5° |
| J6 | 1.0 of 3.0 | 60 | ±45° |

- **Speed is no limit.** The drivers allow 3,000 rpm with the magnet.
- **The data bus is 48% full** at 1 Mbit/s with 200 updates a second for six joints and the gripper, or 55% with a 7th joint. **The drivers arrive set to 500 kbit/s,** where the bus would be 97% full, so each one has to be changed.
- **24 V is the top of the drivers' range.** Set the supply to 24.0 V, and measure the voltage while the joint brakes.
- **The manuals don't say how the driver counts its current,** peak or average. Measure it before trusting the 85% limit at the shoulder.

## Finding the position

The driver's sensor sees the motor within one turn, but not which turn after a restart. A switch at the joint supplies the missing part.

1. A raised track on the joint presses the switch over half of the joint's range. So the switch always tells which way its edge is.
2. The joint moves to that edge. This says which motor turn it is on.
3. The magnet sensor gives the exact angle within that turn.

- **A cheap switch is enough.** It has to be right only to half a motor turn, ±5° at the tightest joints. The magnet sensor does the rest, after one calibration.
- **Raise the shoulder first,** so that an arm that has sunk onto the desk lifts off before the other joints move. The order and the place of each edge need a collision check.
- **It can't measure gearbox slack,** because the sensor sits before the gears. A sensor on the output of every joint would need another small board per joint, so we leave it out. The single-joint test should have one, to measure slack.
- **Running against a hard stop instead of a switch** is built into the driver, but the desk is in the way of most stops.

## What happens when something goes wrong

These are rules for F1, to be tested on the single joint.

| Event | What the arm does |
|---|---|
| **A joint is blocked:** more than 0.1 rad behind for 0.5 s | Sets that joint's target to where it is, stops the others, and reports *blocked*. The motors keep holding |
| **The computer goes silent** for 0.2 s | Goes to the last target and holds |
| **A driver doesn't answer** for 3 updates, 15 ms | Stops the other joints, holds, and reports a fault |
| **The control board stops** | The drivers finish their last target, which is never more than 50 ms ahead (about 13 mm at full speed). They should then hold. A watchdog restarts the board |
| **Emergency stop or power loss** | A relay shorts the windings and the arm sinks slowly. Homing is needed afterward |

- **Never switch on the drivers' own blocked-motor protection.** The manual says the motor is then released. The relay doesn't act, because the power is still on, so the shoulder and elbow would drop. This replaces the earlier advice to cut power when a joint is blocked. The current limit keeps the shoulder's push at 30 to 38 N·m meanwhile.
- **The simulation already behaves this way.** [Motion control](motion-control.md) uses the same 0.1 rad and 0.5 s, and a blocked joint causes no fault. It needs no change.
- **The power-loss relay has a trap.** A falling arm turns its motors, and they generate voltage. An ordinary 24 V relay may stay on down to 2.4 V. By calculation, the shoulder makes that much at 19° per second and the elbow at 29°. If the arm gets that fast before the relay lets go, it may keep falling. A 12 V relay in series with a 12 V Zener diode lets go near 13 V, which takes 74° and 111° per second. Test it before relying on it.

## If the motors' rear shafts can't be reached

**The shoulder's 23HE22-2804S is closed at the back,** so the 23HS22-2804D replaces it ([D-181](decisions.md)). The 17HS08-1004S is closed too. So J5 uses the 17HS4401, J4 the spare 17HS19-2004S1, and J6 runs without a magnet ([D-182](decisions.md)).

The driver reads a magnet glued to the back end of the motor shaft. The three 17HS19-2004S1 on hand have a reachable one. The maker's drawings of the [23HE22-2804S][n23d] and [17HS08-1004S][m08d] don't show the back, so they don't settle it.

| Motor | If it is open at the back | If it is closed |
|---|---|---|
| **Shoulder,** 23HE22-2804S | No change | Buy the [23HS22-2804D][dual] for $17.68, $6.96 more. [Its drawing][duald] shows a 13.5 mm rear shaft. It has the same current and 3% less torque. Its front shaft is 8 mm instead of 6.35 mm, so the first gear changes, and the driver needs spacers |
| **Wrist pitch (J5),** 17HS08-1004S | No change | Use the spare 17HS19-2004S1. It adds 0.25 kg, or 0.43 N·m at the elbow, about 7% more load at the weakest joint |
| **Tool roll (J6),** 17HS08-1004S | No change | Run the same driver without a magnet. J6 needs 60 rpm, and that mode allows 400. It can't notice lost steps. J5 is too fast for this mode |

**The drivers, control board and switches stay the same either way.** Only the shoulder answer matters for the single-joint test.

## If a driver or supply is already on hand

| What is on hand | Single-joint test | Full arm |
|---|---|---|
| SERVO57D, CAN | Use it, saves $17.69 | Use it at J2 |
| SERVO42D, CAN | Its 3.0 A covers the shoulder's 2.4 A, but it doesn't bolt onto a NEMA-23, so it needs a printed holder | Use it at a NEMA-17 joint, saves $11.79 |
| Either one, RS-485 version | Works with an RS-485 board on the control board | No, all drivers must share one bus |
| Step and direction driver, 24 V and 2.4 A or more | Can test torque and heat, but not the driver, its messages or homing | No |
| 24 V supply, 3 A or more | Enough for one joint | Needs 10 A |

**The recommendation holds in every row.** A part on hand only changes what has to be ordered. The test firmware should keep the driver's messages in one file, so that another driver can replace it.

## Wrist space

The [motor choice](motor-choice.md#wrist) estimates 47 mm for J6: 21.5 mm of motor and 25 mm of gearing and mounting. The driver on the back isn't included. No page we could read gives its height; [a similar board][cln] is 10 mm with its plugs. That makes about 57 mm of the 52 mm available.

**Suggestion:** mount J6's driver beside the motor and run it without a magnet, as in the table above. J6 is the slowest motor and carries the least load. The wrist design decides, once a real driver has been measured.

## What the single-joint test must show

1. **Smooth motion** with a new position 200 times a second. This is the largest risk. The driver takes whole rpm only, and a moving target was added in V1.0.5. If it is rough, try speed commands, then our own driver firmware.
2. **What the driver does when messages stop,** with and without its V1.0.9 time limit.
3. **Homing** repeats, from both sides of the switch.
4. **A blocked joint** holds, and its force stays below the connector's 40 N·m.
5. **Power loss** makes the joint sink at the calculated 3.5 to 5° per second at the shoulder, and the relay lets go.
6. **Supply voltage** while braking, and the real motor current.

Read the firmware version of each driver on arrival. We need V1.0.6 or newer for the exact motor angle, and V1.0.9 for the time limit. We don't know which version shops deliver.

## How it was checked

Run from the repository root. It needs only Python.

```
python hardware/driver-choice/check_driver_choice.py
```

It passed on 2026-12-25 on Linux. It checks current, speed, bus load and cost, and calculates the relay and weight numbers above.

- **The bus load** assumes one 8-byte command, one 2-byte question and one 8-byte answer per joint and update, all at their longest. The gripper is counted like a joint.
- **The relay numbers** assume that it lets go at 10% of its voltage and that two diodes take 1.4 V. The real relay's data sheet may differ.
- **The manuals** were read through a summarizing tool, and partly for the RS-485 version, which has a similar command set.

[d42]: https://electropeak.com/mks-servo42d-nema17-closed-loop-stepper-motor-driver
[d57]: https://electropeak.com/mks-servo57d-nema17-closed-loop-stepper-motor-driver
[xiao]: https://makezine.com/products/boards/seeed-xiao-esp32s3
[canb]: https://www.waveshare.com/product/iot-communication/wired-comm-converter/rs232-rs485-can-dali2/sn65hvd230-can-board.htm
[switch]: https://www.walmart.com/ip/14862000596
[man5]: https://osoyoo.com/picture/2023003000/user_manual.pdf
[man6]: https://darxton.ru/local/1cfiles/f73/2b60/ed4621f7-1463-11f0-aa2b-000c29f5eb60/servo42&57d_rs485.pdf
[changes]: https://github.com/makerbase-motor/MKS-SERVO42D-57D/blob/master/README.md
[twai]: https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/twai.html
[can2040]: https://www.cnx-software.com/2022/07/14/can2040-software-can-bus-raspberry-pi-rp2040/
[n17]: https://www.tindie.com/products/mnb/ultralight-n17
[cln]: https://hackaday.io/project/192759-cln17-v2-12-bom-closed-loop-driver-for-nema17
[abra]: https://abra-electronics.com/electromechanical/motors/motor-controllers/mot-servo42d-can-mks-servo42d-can-mb-closed-loop-stepper-motor-board-without-motor.html
[n23d]: https://files.omc-stepperonline.com/23HE22-2804S_Full_Datasheet.pdf
[m08d]: https://files.omc-stepperonline.com/17HS08-1004S_Full_Datasheet.pdf
[dual]: https://www.omc-stepperonline.com/dual-shaft-nema-23-bipolar-1-2nm-169-9oz-in-2-8a-57x57x56mm-4-wires-23hs22-2804d
[duald]: https://files.omc-stepperonline.com/23HS22-2804D_Full_Datasheet.pdf
