# Gamepad and keyboard input

Turns keys, buttons and sticks into motion targets for the gripper. It is module S7 of the [modules](modules.md). It doesn't move the arm itself: [motion control](motion-control.md) (S6) follows the targets and keeps the limits. To steer a simulated arm, see [there](motion-control.md#try-it).

![The input window, with the controls in a table and the pressed ones lit in blue](images/gamepad-input.png)

## Try it

After [installing the package](../software/README.md):

```
python -m open_robolab.gamepad_input
```

A window opens. Press every key and gamepad input in the table. Each one lights up blue while pressed, and stays green once you have used it. No arm is involved. Close the window to stop.

## Controls

Directions are as you see them from your seat, behind the arm. The up, down, left and right of the last four turning motions fit a gripper that points down.

| Motion | Key | Gamepad |
|---|---|---|
| Move away from you, toward you | W, S | Left stick up, down |
| Move left, right | A, D | Left stick left, right |
| Move up, down | R, F | Right stick up, down |
| Turn left, right, seen from above | Q, E | Right stick left, right |
| Tip the fingers away from you, toward you | Up, down arrow | D-pad up, down |
| Tip the fingers left, right | Left, right arrow | D-pad left, right |
| Open, close the fingers | O, C | Left, right trigger |
| Slow, while held | Shift | Left shoulder |

- **Full speed** is 0.20 m/s, 1 rad/s for turning, and 0.08 m/s for the finger opening. *Slow* is a quarter of that. The arm is designed for [0.25 m/s](joint-loads.md).
- **Sticks and triggers are gradual.** Their first 15% does nothing, because sticks rarely rest at exactly zero.
- **Turning is about the point between the fingertips,** so that point stays where it is.
- **Four more buttons** belong to the [demos](teleoperation.md#buttons). The rest are free, and show up beside *Pressed*.

## Good to know

- **Keys count only while the input window is the active one.** Clicking another window, such as the [viewer](viewer.md), releases all keys. Click the input window to go on.
- **A gamepad counts whichever window is active.** Put it down where nothing presses on it.
- **Plug the gamepad in at any time.** With more than one, the first counts. When it is unplugged, its motion stops.
- **"Unknown button layout":** the gamepad is connected, but SDL, the library that reads it, doesn't know where its buttons are. Look for a line for your gamepad in the [community list][db] and put it in the environment variable `SDL_GAMECONTROLLERCONFIG` before you start.

## Use it in your code

```python
import time

from open_robolab.gamepad_input import READ_RATE_HZ, GamepadInput
from open_robolab.settings import load_settings

with GamepadInput(load_settings().max_finger_opening_m) as operator:
    while not operator.closed:
        target = operator.read()  # speeds, turn rates and finger opening
        print(target.linear_m_s, target.angular_rad_s, target.finger_opening_m)
        time.sleep(1 / READ_RATE_HZ)
```

- **The target** is a [`GripperVelocity`](../software/open_robolab/motion_target.py), along the axes of the arm's [base frame](joint-layout.md). All zeros means hold still.
- **Read it in the main thread, and run the arm's loop in another.** Windows delivers keys only to the thread that opened the window. Drawing takes about 5 ms, and in the arm's own loop it caused gaps of up to 20 ms between updates.
- **An old target counts as a stop** in motion control. `time_s` says when it was read. Reading can pause while someone drags the window on Windows.
- **For your own buttons,** pass `buttons`, a list of `Button("Reset the scene", "backspace", "back")`. After each `read()`, `pressed` holds the ones just pressed. The window then shows your `messages` instead of the speeds.
- **Give `finger_opening_m`** the present opening. Otherwise the first target opens the fingers fully.

## How it was checked

On 2026-12-25, on one Linux computer without a screen or gamepad:

- **Keyboard:** all 15 keys, pressed through the window system of a virtual screen, reached the program and were released again.
- **Gamepad:** a virtual gamepad, a feature of SDL, pressed every stick direction, trigger and button except the touchpad. It takes the same way through our code as a real one, but skips the USB or Bluetooth driver.
- **Unplugging, a second gamepad, an unknown device, and leaving the window** behave as described above.
- **Speed:** with the simulated arm in a second thread, the arm kept its 200 updates per second.

**Not tested:** a real gamepad, any gamepad model by name, and a real window on Windows.

[db]: https://github.com/mdqinc/SDL_GameControllerDB
