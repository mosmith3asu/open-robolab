# Teleoperation demo

Steer the simulated arm with the keyboard or a gamepad, pick up objects, and record what you do if you like. One command starts everything. The program behind it is the demo launcher, module S2 of the [modules](modules.md), which later demos use too.

![The controls window beside the 3D view, with an orange line from the gripper down to the object below it](images/teleoperation.png)

*The controls window and the 3D view, put side by side for this picture.*

## Run it

After [installing the package](../software/README.md#install):

```
python -m open_robolab.teleoperation
```

The 3D view opens in your browser, and the controls window in front of it. **Click the controls window,** because keys count only there. Close it to stop.

## Pick up the green block

Keys are given here. The window lists the gamepad's inputs beside them.

1. Hold `A`, then `W`, until the orange line stands on the green block. `S` and `D` go back, and `Shift` held as well makes the arm slow.
2. Hold `F` until the fingers are around the block. The arm stops by itself before the desk.
3. Hold `C` for a second to close the fingers.
4. Hold `R` to lift it, and steer to a free place.
5. Hold `F` until the block is on the desk, then `O` to let go, and `R` to move away.

- **The orange line** shows what the gripper is above. Drag in the 3D view to look from another side, then click the controls window again.
- **What you have used turns green** in the window, so you can see whether every key and stick works.
- **All motions** are in [controls](gamepad-input.md#controls).

## Buttons

| Button | Key | Gamepad | What it does |
|---|---|---|---|
| Reset the scene | Backspace | Back | Puts the arm and objects back where they started |
| Go on after a stop | Space | A | Lets the arm move again after something blocked it |
| Start recording, then save | Enter | Start | The first press resets the scene and starts, the second saves |
| Discard the recording | Delete | X | Ends the recording without saving it |

The gamepad names are those of an Xbox gamepad. Newer ones have symbols on *Back* and *Start*.

The bottom of the window says what the arm is doing and what to do next:

- **Slowed:** a limit, the desk or the arm itself is in the way. Steer elsewhere.
- **Stopped:** the arm pushed against an object for half a second. Press Space, then steer away, or reset the scene.

## Record

Recording needs [a larger install](recording.md#install). Then:

```
python -m open_robolab.teleoperation --record
```

- **To record for the VLA,** use its [tasks](vla-tasks.md#try-and-record), which set up the scenes and the text for you.
- **Say what you do** with `--task "put the green block on the green area"`. The text is saved with each recording, and the [VLA](glossary.md) learns from it.
- **Recordings go to** `recordings/teleoperation`. Name another folder after `--record` if you like.
- **A reset is refused while recording,** so that you can't lose a recording by accident.
- **Only what you save is kept.** Closing the window discards an unfinished recording.
- **After closing, wait** until the terminal says that all recordings are saved. Without a graphics card this can take [several times as long](recording.md#cameras) as the recordings did.
- **To watch them again,** use the command that the terminal prints at the end.

## Other options

- `--vla-tasks` does the [VLA's tasks](vla-tasks.md), one scene after another.
- `--settings my_testbed.json` uses your own [settings file](settings.md).
- `--no-browser` only prints the address of the 3D view.
- `--seconds 60` stops after that time.

At the end, the terminal prints how many updates per second the arm got. It should be close to 200. If it isn't, see [speed](simulated-control.md#speed-on-your-computer).

## Build your own demo

The whole demo is a few lines, because the launcher does the rest:

```python
from open_robolab.launcher import Launcher
from open_robolab.settings import load_settings

with Launcher(load_settings()) as demo:
    while (target := demo.read()) is not None:
        demo.motion.send(target)
```

- **`read()`** returns what the operator asks for, 50 times a second, and does what the buttons say. It returns `None` when the demo should end.
- **A demo that finds its own targets** still calls `read()`, but sends its own [targets](motion-control.md#targets) instead. Work that takes longer than 0.02 s belongs in a second thread, or the window reacts late.
- **`demo.arm`, `demo.motion`, `demo.viewer`, `demo.operator` and `demo.recorder`** are the running parts. `recorder` is `None` without recording.
- **`add_options` and `launch`** give your demo the same command line options, as in [`teleoperation.py`](../software/open_robolab/teleoperation.py).
- **A demo that takes typed commands** passes `typed=True`. The window is then for typing, and `read()` returns the text just entered, or an empty one. The [VLA demo](vla-demo.md) works this way.
- **It starts only the simulated arm so far.** The choice of a real arm comes with its driver.

## How it was checked

```
pytest software/tests/test_teleoperation.py
```

On 2026-12-25, on a Linux cloud computer:

- **Picking and placing works with the controls alone.** A program held down keys, or the sticks of a virtual gamepad, and moved the green block by 100 mm. The block stood on the desk afterward, and the other objects hadn't moved.
- **The same with a real window and browser** on a virtual screen, with keys sent through the window system, recorded with LeRobot and played back.
- **A real blockage:** pressing the closed fingers onto the weight stopped the arm. Space and *up* freed it.
- **Speed:** 198 to 200 updates per second, with the browser drawing on the same computer without a graphics card.

The tests also pass on [GitHub's Windows and Linux machines](../software/README.md#where-it-was-tested), with a made-up screen instead of a real one.

Later, a person placed the block by hand on an Ubuntu laptop, and a program did it in a [real window on Windows](quick-start.md#where-this-was-tested).

**Not tested:** a real gamepad, and a normal Windows computer.
