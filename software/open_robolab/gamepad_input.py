"""Gamepad and keyboard input (module S7): turns buttons, sticks and keys into motion targets.

    with GamepadInput(settings.max_finger_opening_m) as operator:
        while not operator.closed:
            target = operator.read()  # a GripperVelocity, for motion control
            time.sleep(1 / READ_RATE_HZ)

It opens a small window that lists the controls and lights up the ones in use. Keys count only while
that window is the active one. A gamepad always counts. Use one `GamepadInput`, only from the
program's main thread. Explained in docs/gamepad-input.md. To try your gamepad or keyboard without
an arm, run `python -m open_robolab.gamepad_input`. Units are SI and radians.
"""

import argparse
import math
import os
import sys
import time
from dataclasses import dataclass

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")  # the 3D view is in another window

import pygame
from pygame._sdl2 import controller

from open_robolab.motion_target import GripperVelocity
from open_robolab.settings import load_settings

READ_RATE_HZ = 50.0
SCREEN_RATE_HZ = 15.0

# Speeds with a stick or key fully pressed. The arm is designed for 0.25 m/s
LINEAR_SPEED_M_S = 0.20
ANGULAR_SPEED_RAD_S = 1.0
FINGER_SPEED_M_S = 0.08
SLOW_FACTOR = 0.25

DEAD_ZONE = 0.15  # sticks rarely rest at exactly 0
LONGEST_STEP_S = 0.1  # after a pause, the fingers don't catch up


class InputError(Exception):
    """The input window can't be opened."""


@dataclass(frozen=True)
class Control:
    does: str
    key: str  # as pygame names it
    pad: str  # a name from read_gamepad
    part: str  # which part of the motion it adds to
    axis: int = 0
    sign: int = 1


@dataclass(frozen=True)
class Button:
    """Something that a demo offers besides motion, such as resetting the scene. It counts once per press."""

    does: str
    key: str  # as pygame names it
    pad: str  # a name from read_gamepad


CONTROLS = (
    Control("Move away from you", "w", "left stick up", "linear", 0, +1),
    Control("Move toward you", "s", "left stick down", "linear", 0, -1),
    Control("Move left", "a", "left stick left", "linear", 1, +1),
    Control("Move right", "d", "left stick right", "linear", 1, -1),
    Control("Move up", "r", "right stick up", "linear", 2, +1),
    Control("Move down", "f", "right stick down", "linear", 2, -1),
    Control("Turn left, seen from above", "q", "right stick left", "angular", 2, +1),
    Control("Turn right, seen from above", "e", "right stick right", "angular", 2, -1),
    # These four are named for a gripper that points down
    Control("Tip the fingers away from you", "up", "D-pad up", "angular", 1, -1),
    Control("Tip the fingers toward you", "down", "D-pad down", "angular", 1, +1),
    Control("Tip the fingers left", "left", "D-pad left", "angular", 0, +1),
    Control("Tip the fingers right", "right", "D-pad right", "angular", 0, -1),
    Control("Open the fingers", "o", "left trigger", "fingers", 0, +1),
    Control("Close the fingers", "c", "right trigger", "fingers", 0, -1),
    Control("Slow, while held", "left shift", "left shoulder", "slow"),
)

_STICKS = {
    pygame.CONTROLLER_AXIS_LEFTX: ("left stick left", "left stick right"),
    pygame.CONTROLLER_AXIS_LEFTY: ("left stick up", "left stick down"),
    pygame.CONTROLLER_AXIS_RIGHTX: ("right stick left", "right stick right"),
    pygame.CONTROLLER_AXIS_RIGHTY: ("right stick up", "right stick down"),
}
_TRIGGERS = {
    pygame.CONTROLLER_AXIS_TRIGGERLEFT: "left trigger",
    pygame.CONTROLLER_AXIS_TRIGGERRIGHT: "right trigger",
}
# In the order of SDL's button numbers. The letters are where an Xbox gamepad has them
_BUTTONS = (
    "A", "B", "X", "Y", "back", "guide", "start", "left stick press", "right stick press",
    "left shoulder", "right shoulder", "D-pad up", "D-pad down", "D-pad left", "D-pad right",
    "extra button", "paddle 1", "paddle 2", "paddle 3", "paddle 4", "touchpad press",
)
PAD_INPUTS = (*(name for pair in _STICKS.values() for name in pair), *_TRIGGERS.values(), *_BUTTONS)


def read_gamepad(pad):
    """How far each input is pressed, from 0 to 1, by its name in PAD_INPUTS."""
    values = {}
    for axis, (negative, positive) in _STICKS.items():
        value = _past_dead_zone(pad.get_axis(axis) / 32767)
        values[negative], values[positive] = max(0.0, -value), max(0.0, value)
    for axis, name in _TRIGGERS.items():
        values[name] = max(0.0, _past_dead_zone(pad.get_axis(axis) / 32767))
    for number, name in enumerate(_BUTTONS):
        values[name] = float(pad.get_button(number))
    return values


def _past_dead_zone(value):
    """0 inside the dead zone, then rising evenly to 1, so that slow motion stays possible."""
    size = min(1.0, max(0.0, abs(value) - DEAD_ZONE) / (1 - DEAD_ZONE))
    return math.copysign(size, value)


def combine(keys, pad_values):
    """The motion asked for: linear and angular as fractions of full speed, and the fingers, from -1 to 1."""
    parts = {"linear": [0.0] * 3, "angular": [0.0] * 3, "fingers": [0.0], "slow": [0.0]}
    for control in CONTROLS:
        pressed = max(float(control.key in keys), pad_values.get(control.pad, 0.0))
        parts[control.part][control.axis] += control.sign * pressed
    factor = SLOW_FACTOR if parts["slow"][0] > 0 else 1.0
    linear, angular = ([factor * value / max(1.0, math.hypot(*parts[name])) for value in parts[name]]
                       for name in ("linear", "angular"))  # diagonals aren't faster
    return linear, angular, factor * parts["fingers"][0]


class GamepadInput:
    """Reads the keyboard and the first gamepad that is plugged in, before or after the start.

    max_finger_opening_m: from the settings. 0 if no gripper is fitted.
    finger_opening_m: where the fingers are now. Left out, the first target opens them fully.
    mark_tried: show in green what has been used at least once.
    buttons: what the demo offers besides motion. After each `read`, `pressed` has the ones just pressed.
        The window then lists them, and shows `messages` in place of the speeds.
    """

    _height = 614  # of the window without buttons

    def __init__(self, max_finger_opening_m, finger_opening_m=None, mark_tried=False, buttons=()):
        self._gone = False
        self.closed = False  # true once the operator closed the window
        self.gamepad_name = None
        self.pressed = ()
        self.messages = ()  # pairs of a text for the operator and whether it is a warning
        self._buttons = tuple(buttons)
        self._widest_m = max_finger_opening_m
        self._opening_m = max_finger_opening_m if finger_opening_m is None else finger_opening_m
        self._mark_tried = mark_tried
        self._keys, self._tried = set(), set()
        self._pad, self._pad_values, self._unknown_pads = None, {}, {}
        self._last_read_s = time.perf_counter()
        self._next_screen_s = 0.0
        height = self._height + len(self._buttons) * _ROW
        try:
            pygame.display.init()
            # On top, so that it stays visible beside the 3D view
            self._window = pygame.Window("Open RoboLab controls", (_SIZE[0], height), always_on_top=True)
            self._screen = self._window.get_surface()
        except pygame.error as error:
            pygame.display.quit()
            raise InputError(f"can't open the input window: {error}") from None
        pygame.font.init()
        self._font = pygame.font.Font(None, 22)
        controller.init()

    def read(self) -> GripperVelocity:
        """The newest target, without waiting. Call it about READ_RATE_HZ times a second."""
        now_s = time.perf_counter()
        step_s, self._last_read_s = min(now_s - self._last_read_s, LONGEST_STEP_S), now_s

        tapped = set()  # so that a key pressed and released between two reads still counts
        for event in pygame.event.get():
            if event.type == pygame.KEYDOWN:
                self._keys.add(_key_name(event.key))
                tapped.add(_key_name(event.key))
            elif event.type == pygame.KEYUP:
                self._keys.discard(_key_name(event.key))
            elif event.type == pygame.WINDOWFOCUSLOST:
                self._keys.clear()
                tapped.clear()
            elif event.type == pygame.JOYDEVICEADDED:
                self._look_for_gamepad()
            elif event.type == pygame.JOYDEVICEREMOVED:
                self._unknown_pads.pop(event.instance_id, None)
                self._look_for_gamepad()
            elif event.type == pygame.QUIT:
                self.closed = True
        if self.closed:
            self._keys.clear()
            tapped.clear()
        self.pressed = self._pressed_buttons(tapped)
        keys = self._keys | tapped
        self._tried |= keys | {name for name, value in self._pad_values.items() if value}

        linear, angular, fingers = combine(keys, self._pad_values)
        self._opening_m += fingers * FINGER_SPEED_M_S * step_s
        self._opening_m = min(max(self._opening_m, 0.0), self._widest_m)
        target = GripperVelocity(
            time_s=now_s,
            sender="gamepad_input",
            linear_m_s=tuple(LINEAR_SPEED_M_S * value for value in linear),
            angular_rad_s=tuple(ANGULAR_SPEED_RAD_S * value for value in angular),
            finger_opening_m=self._opening_m,
        )
        if now_s >= self._next_screen_s:
            self._draw(target, keys)
            self._next_screen_s = now_s + 1 / SCREEN_RATE_HZ
        return target

    def _pressed_buttons(self, tapped):
        """The buttons whose key is in `tapped`, or that the gamepad pressed since the last call. Reads the gamepad."""
        before = self._pad_values
        self._pad_values = read_gamepad(self._pad) if self._pad and not self.closed else {}
        return tuple(button for button in self._buttons
                     if button.key in tapped or (self._pad_values.get(button.pad) and not before.get(button.pad)))

    @property
    def finger_opening_m(self) -> float:
        """The opening asked for. Set it when something else moved the fingers, such as a reset of the scene."""
        return self._opening_m

    @finger_opening_m.setter
    def finger_opening_m(self, opening_m):
        self._opening_m = min(max(opening_m, 0.0), self._widest_m)

    def close(self) -> None:
        self.closed = True
        if self._gone:
            return
        self._gone = True
        # Without this, pygame destroys the window again when Python frees it. By then a new window may be
        # in the same place in memory, and drawing in that one crashes
        self._window.destroy()
        controller.quit()
        pygame.quit()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _look_for_gamepad(self):
        """Keep the gamepad in use while it is connected. Otherwise take the first one that is."""
        if self._pad and self._pad.attached():
            return
        self._pad = self.gamepad_name = None
        for index in range(pygame.joystick.get_count()):
            if controller.is_controller(index):
                self._pad = controller.Controller(index)
                self.gamepad_name = self._pad.name
                return
            device = pygame.joystick.Joystick(index)
            self._unknown_pads[device.get_instance_id()] = device.get_name()

    def _draw(self, target, keys):
        screen = self._screen
        screen.fill(_BACKGROUND)
        focused = pygame.key.get_focused()

        def write(text, x, y, color=_TEXT):
            screen.blit(self._font.render(text, True, color), (x, y))

        def write_input(name, x, y, pressed, title=None):
            if pressed:
                pygame.draw.rect(screen, _ACTIVE, (x - 6, y - 4, _INPUT_WIDTH * min(1.0, pressed), _ROW - 2),
                                 border_radius=4)
            tried = self._mark_tried and name in self._tried
            write(title or name[0].upper() + name[1:], x, y, _TRIED if tried and not pressed else _TEXT)

        y = 14
        for text, x in zip(("Motion", "Key", "Gamepad"), _COLUMNS):
            write(text, x, y, _FAINT)
        for control in CONTROLS:
            y += _ROW
            write(control.does, _COLUMNS[0], y)
            write_input(control.key, _COLUMNS[1], y, float(control.key in keys), _KEY_TITLES.get(control.key))
            write_input(control.pad, _COLUMNS[2], y, self._pad_values.get(control.pad, 0.0))

        y += 10 if self._buttons else 0
        for button in self._buttons:
            y += _ROW
            write(button.does, _COLUMNS[0], y)
            write_input(button.key, _COLUMNS[1], y, float(button.key in keys), _KEY_TITLES.get(button.key))
            write_input(button.pad, _COLUMNS[2], y, self._pad_values.get(button.pad, 0.0))

        y += _ROW + 10
        if focused:
            write("Keyboard: on", _COLUMNS[0], y)
        else:
            write("Keyboard: off. Click this window to use it", _COLUMNS[0], y, _WARNING)
        y += _ROW
        if self.gamepad_name:
            write(f"Gamepad: {self.gamepad_name}", _COLUMNS[0], y)
        elif self._unknown_pads:
            name = next(iter(self._unknown_pads.values()))
            write(f"Gamepad: {name} has an unknown button layout", _COLUMNS[0], y, _WARNING)
        else:
            write("Gamepad: none found", _COLUMNS[0], y)
        y += _ROW
        if self._buttons:
            y += 10
            for text, warning in self.messages:
                for line in self._wrap(text):
                    write(line, _COLUMNS[0], y, _WARNING if warning else _TEXT)
                    y += _ROW
            self._window.flip()
            return
        pressed = [*sorted(keys), *(name for name, value in self._pad_values.items() if value)]
        write("Pressed: " + (", ".join(pressed) or "nothing"), _COLUMNS[0], y)
        y += _ROW + 10
        for name, values, unit in (("Speed x, y, z", target.linear_m_s, "m/s"),
                                   ("Turn x, y, z", target.angular_rad_s, "rad/s")):
            # Adding 0.0 turns -0.0 into 0.0
            write(f"{name}: " + "   ".join(f"{round(value, 3) + 0.0:+.3f}" for value in values) + f" {unit}",
                  _COLUMNS[0], y)
            y += _ROW
        write(f"Finger opening: {1000 * target.finger_opening_m:.0f} mm", _COLUMNS[0], y)
        self._window.flip()

    def _wrap(self, text):
        lines = [""]
        for word in text.split():
            longer = f"{lines[-1]} {word}".strip()
            if self._font.size(longer)[0] <= _SIZE[0] - 2 * _COLUMNS[0]:
                lines[-1] = longer
            else:
                lines.append(word)
        return lines


_SIZE = (620, GamepadInput._height)
_ROW = 24
_COLUMNS = (16, 290, 420)
_INPUT_WIDTH = 124
_KEY_TITLES = {"left shift": "Shift", "return": "Enter", **{name: f"{name.capitalize()} arrow" for name in ("up", "down", "left", "right")}}
_BACKGROUND, _TEXT, _FAINT = (28, 30, 34), (235, 235, 235), (160, 164, 170)
_ACTIVE, _TRIED, _WARNING = (32, 104, 190), (110, 215, 130), (255, 184, 77)


def _key_name(key):
    name = pygame.key.name(key)
    return {"right shift": "left shift", "enter": "return"}.get(name, name)  # both do the same


def main(arguments=None):
    """Try the gamepad and keyboard without an arm. What you have used turns green."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.gamepad_input", description=main.__doc__)
    parser.add_argument("--seconds", type=float, default=math.inf, help="stop after this time")
    options = parser.parse_args(arguments)
    end_s = time.perf_counter() + options.seconds
    try:
        with GamepadInput(load_settings().max_finger_opening_m, mark_tried=True) as operator:
            print("Press each key and gamepad input in the window. Close the window to stop.", flush=True)
            while not operator.closed and time.perf_counter() < end_s:
                operator.read()
                time.sleep(1 / READ_RATE_HZ)
    except InputError as error:
        return str(error)
    except KeyboardInterrupt:
        print("Stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
