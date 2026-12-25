# Test joint firmware

The first version of the [joint firmware](modules.md#firmware-modules) (F1), for one joint. It runs on the control board of the [driver choice](driver-choice.md) and moves the shoulder motor through its driver. **It has only run with a simulated driver and in an emulated board. No real board, driver or motor was used.**

The code is in [`firmware/joint/`](../firmware/joint/).

## Result

- **All commands and readings work with the simulated driver:** switching on, homing, moves, limits, blocked joint, lost messages.
- **It compiles for the control board** and keeps 200 updates per second in an emulator, without the wires connected.
- **The [bench check](#bench-check) is still to do.** One program leads through it and saves the results.

## Try it without hardware

This builds the firmware's logic for your computer, connects it to a simulated driver, and runs the bench check on it. It takes about a minute and needs Python and a C++ compiler (`g++` or `clang++`).

```
python firmware/joint/bench/bench_check.py --virtual
```

## Bench check

**The owner of the hardware must be present, with the emergency stop in reach.** Start with the motor and driver alone on the table. Repeat it once the joint is built.

### 1. Wire it, with the power off

| From the control board (XIAO ESP32-S3) | To |
|---|---|
| D0 | CAN board, transmit (CTX or CAN TX) |
| D1 | CAN board, receive (CRX or CAN RX) |
| D4 | Output sensor (AS5600), SDA. Optional |
| D5 | Output sensor, SCL. Optional |
| 3V3 and GND | CAN board and output sensor |

- **CAN board to driver:** CANH to H, CANL to L, and ground to ground. The bus needs a 120 Ω resistor at each end. With the power off, measure 60 Ω between the two wires.
- **Home switch:** to the driver's first input, as its manual shows.
- **Power:** 24.0 V to the driver, through the emergency stop. The control board is powered over USB.
- **Magnet:** glued to the motor's rear shaft, and the driver calibrated once from its own menu, with nothing attached to the motor.
- **Write down the firmware version** that the driver shows at start. It needs V1.0.6 or newer.

### 2. Load the firmware

Build it with [ESP-IDF][idf] 5.5, in the folder `firmware/joint`. `PORT` is the board's serial port, such as `COM5` or `/dev/ttyACM0`.

```
idf.py build
idf.py -p PORT flash
```

After loading, the board reports the fault *the control board restarted*. That is on purpose, see [below](#when-something-goes-wrong). The bench check offers to clear it.

### 3. Run the check

```
pip install pyserial
python firmware/joint/bench/bench_check.py --port PORT --bare
```

Leave out `--bare` once the motor is in the joint. It asks before each step that moves the motor, and saves the results in `bench-check.json`. The motor gets 800 mA unless you add `--current-ma`, up to 2,380.

| Check | What it settles |
|---|---|
| Driver answers | Wiring. It also changes a new driver from 500 kbit/s to the 1 Mbit/s we use |
| Exact angle | Whether the driver's firmware is new enough |
| Home switch | Which bit of the driver's message is the switch. The manual is unclear, so expect to correct `config.h` once |
| Switching on, homing, limits, moves | The basic commands and readings |
| Zero position | Whether homing repeats, from both sides of the switch. Only in the joint |
| **Smooth motion** | **The largest risk of the driver choice.** Listen, feel, and compare three ramp settings |
| Silence | What the driver does when messages stop |
| Blocked joint | It holds and waits. Only in the joint, with the lever clamped |
| Unplugged data wires, stuck control board | A fault is reported and the motor goes on holding |

**Three things to try by hand:**

1. **Power on the driver alone,** without the control board. Does the motor hold, or turn freely? The firmware reports *off* then and can't tell.
2. **The driver's own time limit for messages** (firmware V1.0.9). We couldn't read its manual, so the message isn't known. Find it there, set it with `raw`, and repeat the silence check. If the motor lets go when the limit runs out, leave it off.
3. **Press the emergency stop** while the motor holds. The board must report *the driver doesn't answer*.

## Commands

One line of text each, over the board's USB port. Any serial terminal works. Angles are in rad.

| Command | What it does |
|---|---|
| `on`, `off` | Switch the motor on, or off. **Off releases the joint** |
| `limits -1 1` | Position limits, needed before homing. They can only be narrower than the built-in ±1.92 |
| `home` | Find the position with the home switch |
| `target 0.5` or `target 0.5 0.2` | Go to a position. The second number is the speed (rad/s) at which the joint should pass it, for a stream of targets. It answers only if refused |
| `resume` | Go on after a blocked joint |
| `clear` | Clear a fault. **This releases the joint** |
| `zero` | The joint is at its zero mark now. Saves the magnet's angle and the switch's place |
| `state`, `stream 50`, `info` | One reading, 50 readings a second (0 stops them), and the settings |
| `current 800`, `ramp 255` | Motor current in mA, only when off, and the driver's own ramp |
| `bus 500000`, `raw 31` | Speed of the CAN bus, and any driver message in hex, both only when off. Messages that move the motor are refused |
| `mute 500`, `hang` | Tests: stay silent toward the driver for 500 ms, and get stuck until the watchdog restarts the board |

The states are those of the [robot interface](robot-interface.md#states).

## How it moves

- **Planning:** every 5 ms the firmware works out where the joint should be, with the same rules as the [simulated arm](simulated-control.md#between-commands).
- **Moving target:** it sends the driver a position 50 ms ahead and the speed to get there. So the driver never stops between two messages, and its rounding to whole rpm evens out.
- **Stopping from a stream:** if targets stop coming at full speed, the joint passes the last one before it returns. In the simulation that was 0.03 rad. Motion control always slows down first, so this only happens when the computer fails.
- **Homing:** it always finds the switch's edge while leaving the pressed side, so slack acts the same way each time. The switch gives the motor turn, and the magnet the angle within it. If they differ by more than a quarter of a motor turn (2.5° at the joint), it reports a fault.
- **Before `zero` was used once,** homing relies on the switch alone, and `info` shows `calibrated=0`.

The joint's numbers are in [`config.h`](../firmware/joint/core/config.h). Everything the driver understands is in [`mks_driver.cpp`](../firmware/joint/core/mks_driver.cpp), so another driver needs only another version of that file.

## When something goes wrong

These follow the [rules of the driver choice](driver-choice.md#what-happens-when-something-goes-wrong).

| Event | What the firmware does |
|---|---|
| Joint more than 0.1 rad behind for 0.5 s | Stops pushing, holds, reports *blocked*, and refuses targets until `resume`. While homing, it is a fault |
| No targets from the computer | Goes to the last one and holds |
| No answer from the driver for 3 updates, 15 ms | Fault |
| The driver restarted, or released the motor by itself | Fault |
| The control board restarted, for any reason but power-on | Fault. The driver has its own power and may still hold the arm, so nothing is released |
| The control board gets stuck | A watchdog restarts it after 0.5 s |
| The driver doesn't confirm switching off | Fault that asks for the emergency stop |

**In a fault, the motor is told to stop and hold.** It is only released by `off` or `clear`, so support the load first.

## How it was checked

On 2026-12-25, on Linux:

```
python firmware/joint/tests/run_tests.py
```

- **17 of 17 tests pass** with the simulated driver. They include homing from 7 places with every combination of direction and switch side, every seventh message lost, and damaged messages. They also pass with the compiler's checks for memory errors.
- **Moving targets** were followed within 0.001 rad at 200 per second, at up to about 1.6 rad/s.
- **The bench check passes in its rehearsal:** 11 checks, and the 3 that need hands are skipped.
- **The board's program** was compiled with ESP-IDF 5.5.7. In Espressif's emulator it started and kept 200 updates per second.

What this leaves out:

- **The simulated driver follows the manuals,** and how it speeds up inside a move is made up. So these tests say nothing about smoothness, noise, force or heat.
- **CAN, USB, the output sensor and the watchdog** were never exercised. The emulator doesn't have them.
- **The manuals** were read through a summarizing tool. They cover driver firmware up to V1.0.6 and contradict themselves on which way counts as positive. The example messages printed in them match ours.
- **Windows** wasn't tried.

[idf]: https://docs.espressif.com/projects/esp-idf/en/v5.5.7/esp32s3/get-started/index.html
