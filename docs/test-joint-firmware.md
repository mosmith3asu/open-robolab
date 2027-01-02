# Test joint firmware

The first version of the [joint firmware](modules.md#firmware-modules) (F1), for one joint. It runs on a XIAO ESP32-S3 and moves the shoulder motor of the [test joint](test-joint.md) through an A4988 step driver. **It has only run with a simulated motor and in an emulated board. No real board, driver or motor was used.**

The code is in [`firmware/joint/`](../firmware/joint/).

## Result

- **All commands and readings work with the simulated joint:** switching on, homing, moves, limits, lost steps, lost power.
- **It compiles for the control board** and keeps 200 updates per second in an emulator, with the motor off.
- **The driver can't report lost steps.** The test joint notices them with its angle sensor. The arm has no such sensors yet, so there [they go unnoticed](#lost-steps) until the next homing.
- **The [bench check](#bench-check) is still to do.** One program leads through it and saves the results.

## Try it without hardware

This builds the firmware's logic for your computer, connects it to a simulated joint, and runs the bench check on it. It takes about a minute and a half and needs Python and a C++ compiler (`g++` or `clang++`).

```
python firmware/joint/bench/bench_check.py --virtual
```

## Bench check

**The owner of the hardware must be present, with the emergency stop in reach.** Start with the motor and driver alone on the table. Repeat it once the joint is built.

### 1. Wire it, with the power off

The 24 V comes from the [bench supply](bench-supply.md). Finish its own checklist first, and connect it last, with the emergency stop pressed.

| Control board (XIAO ESP32-S3) | To |
|---|---|
| D0 | Driver, STEP |
| D1 | Driver, DIR |
| D3 | Driver, ENABLE, with 10 kΩ to 3.3 V |
| D4, D5 | Angle sensor (AS5600), SDA and SCL |
| D8 | Home switch, which connects it to ground when pressed |
| D9 | Middle of a divider: 100 kΩ to the 24 V after the emergency stop, 10 kΩ to ground |
| D10 | [Relay circuit](test-joint.md#relay), with 10 kΩ to ground |
| 3V3 | Driver's VDD, and the angle sensor |
| GND | Ground of the driver, sensor, switch and 24 V supply, all joined |

- **Never leave out the 10 kΩ of the divider.** Without it, about 24 V reaches D9 through the other resistor. Measure D9 before you connect it: about 2.2 V.
- **Driver:** connect MS1, MS2 and MS3 to 3.3 V for 1/16 steps, and SLEEP to RESET.
- **Current limit, heat sink, fan and capacitor:** follow [the test joint's guide](test-joint.md#driver-cooling-and-relay), and set the limit before connecting the motor. Start at 1.0 A.
- **Relay:** connect it before the motor holds any load.

### 2. Load the firmware

Leave the 24 V off. Build it with [ESP-IDF][idf] 5.5, in the folder `firmware/joint`. `PORT` is the board's serial port, such as `COM5` or `/dev/ttyACM0`.

```
idf.py build
idf.py -p PORT flash
```

### 3. Run the check

```
pip install pyserial
python firmware/joint/bench/bench_check.py --port PORT --bare --current-a 1.0
```

Leave out `--bare` once the motor is in the joint. It asks before the steps that need you, and saves the results in `bench-check.json`. `--current-a` only notes the limit you set on the driver. The firmware can't read or change it.

| Check | What it settles |
|---|---|
| Board answers, home switch, angle sensor | Wiring. The supply must read 23 to 25 V |
| Switching on, homing, limits, moves | The basic commands and readings |
| Zero position | Whether the switch's edge repeats within 0.002 rad, from both sides. Only in the joint |
| Smooth motion | Listen and feel, while it swings and while it creeps |
| **Full speed** | **Whether steps get lost,** at 0.5, 1.0 and 1.76 rad/s. The bare motor uses a tape flag on its shaft, the joint its home switch |
| Silence | That it returns to the last target when the computer stops sending |
| Blocked joint | That it notices, stops and asks for homing. Only in the joint, with the lever clamped |
| Emergency stop | That the motor stays off when the power returns |
| Stuck control board | That it restarts with the motor off |

**Then try three things by hand,** in the joint, with a light weight and the lever supported from below:

1. **Unplug the USB cable** while the motor holds. The lever must sink slowly, not fall. This tests the relay.
2. **Press the emergency stop** while it holds. The same must happen.
3. **Hold the weight for 30 minutes,** and check the temperatures as in the [test joint's guide](test-joint.md#the-printed-hub). An overheated driver lets go without a warning.

Repeat everything after raising the limit to 1.5 A.

## Commands

One line of text each, over the board's USB port. Any serial terminal works. Angles are in rad.

| Command | What it does |
|---|---|
| `on`, `off` | Switch the motor on, or off. **Off releases the joint, and the lever sinks** |
| `limits -1 1` | Position limits, needed before homing. They can only be narrower than the built-in ±1.92 |
| `home` | Find the position with the home switch |
| `target 0.5` or `target 0.5 0.2` | Go to a position. The second number is the speed (rad/s) at which the joint should pass it, for a stream of targets. It answers only if refused |
| `speed 0.3` | Speed limit in rad/s, up to 1.76 |
| `clear` | Clear a fault. **This releases the joint too** |
| `zero` | The joint is at its zero mark now. Saves the switch's place |
| `watch 0`, `watch 1` | Ignore the angle sensor, as if the joint had none, or use it again |
| `state`, `stream 50`, `info` | One reading, 50 readings a second (0 stops them), and the settings |
| `hang` | Test: get stuck until the watchdog restarts the board. **The motor lets go** |

- **States:** those of the [robot interface](robot-interface.md#states).
- **In a reading,** `position_rad` is counted from the steps sent, `output_rad` is measured by the angle sensor, and `apart_rad` is the difference: slack, bending and lost steps.

## How it moves

- **Planning:** every 5 ms the firmware works out where the joint should be, with the same rules as the [simulated arm](simulated-control.md#between-commands), and spreads the steps evenly over the next 5 ms. The board's pulse hardware sends them.
- **Step size:** 0.00005 rad at the joint. At full speed that is about 32,000 steps per second.
- **Never faster than the motor can follow:** the speed never changes quicker than from full speed to standstill in 0.125 s, not even for a wild target. That time is our choice, and the full speed check tests it.
- **Always able to stop** before a position limit.
- **Stopping from a stream:** if targets stop coming at full speed, the joint passes the last one by about 0.07 rad before it returns, in the simulation. Motion control always slows down first, so this only happens when the computer fails.
- **Homing:** it finds the switch's edge while leaving the pressed side, so slack acts the same way each time. The edge gives the position directly. `edge_shift_rad` in `info` shows how far the edge was from where the steps put it.

The joint's numbers are in [`config.h`](../firmware/joint/core/config.h).

## When something goes wrong

| Event | What the firmware does |
|---|---|
| The angle sensor and the counted steps are more than 0.05 rad apart for 0.1 s | Stops, holds, reports `lost_steps=1`, and refuses targets until `home` |
| No targets from the computer | Goes to the last one and holds |
| Motor supply below 18 V for 15 ms, such as after the emergency stop | Fault. Motor off, windings shorted. **It stays off when the power returns** |
| The angle sensor stops answering for 0.1 s | Fault. The motor stops and holds |
| Homing doesn't find the edge | Fault. The motor stops and holds |
| The control board gets stuck | A watchdog restarts it after 0.5 s |
| The control board restarts or loses USB power | Motor off, windings shorted. It needs `on` and `home` again |

**Whenever the motor is off, the relay shorts its windings,** so the lever should sink instead of fall. How fast is only [calculated](test-joint.md#relay). Support the load first.

### Lost steps

The earlier CAN drivers noticed a blocked motor themselves. An A4988 doesn't, so the firmware's position is only what it asked for.

- **With the angle sensor,** as on the test joint, the firmware notices within about 0.1 s of being 0.05 rad (3°) off. Smaller errors show up only at the next homing.
- **Without a sensor,** as planned for the [$300 arm](low-cost-arm.md), a blocked joint keeps being pushed and then carries on from the wrong place. **The position limits are then wrong by the same amount.** Only homing puts it right.
- **An overheated driver** looks the same: it lets go, and grips again later in another place.
- **To see what the arm would do,** use `watch 0` on the test joint.

## How it was checked

On 2026-12-31, on Linux:

```
python firmware/joint/tests/run_tests.py
```

- **17 of 17 tests pass** with the simulated joint. They also pass with the compiler's checks for memory errors.
- **Moving targets** were followed within 0.0001 rad, counted in steps sent.
- **The bench check passes in its rehearsal:** 13 checks, and the 2 that need hands are skipped.
- **The board's program** was compiled with ESP-IDF 5.5.7. In Espressif's emulator it started and kept 200 updates per second with the motor off. The supply reading had to be replaced by a fixed value there.

What this leaves out:

- **The simulated motor follows every step** unless a test blocks it. So these tests say nothing about lost steps at speed, smoothness, noise, force or heat.
- **The step pulses, supply reading, relay, angle sensor, USB and watchdog** were never exercised on a board or in the emulator.
- **Windows** wasn't tried.

[idf]: https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32s3/get-started/index.html
