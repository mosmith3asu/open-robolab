"""Gamepad and keyboard input, without a screen or a gamepad.

SDL, the library that reads gamepads, can add a virtual one. It goes through the same code as a real
gamepad, except for the USB or Bluetooth driver.
"""

import ctypes
import os
import time
from pathlib import Path

import pytest

os.environ["SDL_VIDEODRIVER"] = "dummy"  # no window

import pygame

from open_robolab.gamepad_input import (
    ANGULAR_SPEED_RAD_S, CONTROLS, DEAD_ZONE, FINGER_SPEED_M_S, LINEAR_SPEED_M_S, LONGEST_STEP_S, PAD_INPUTS,
    SLOW_FACTOR, Button, GamepadInput, InputError, main,
)

WIDEST_M = 0.08
FULL, STICK_AXES = 32767, {"left stick": (0, 1), "right stick": (2, 3)}
UNPRESSED_TRIGGER = -32768


def load_sdl():
    """The copy of SDL that pygame uses."""
    folder = Path(pygame.__file__).parent
    for pattern in ("SDL2.dll", "../pygame_ce.libs/libSDL2-2*"):
        for path in folder.glob(pattern) if ".." not in pattern else folder.parent.glob(pattern[3:]):
            sdl = ctypes.CDLL(str(path))
            sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
            sdl.SDL_JoystickSetVirtualAxis.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_int16)
            sdl.SDL_JoystickSetVirtualButton.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_uint8)
            sdl.SDL_JoystickClose.argtypes = (ctypes.c_void_p,)
            return sdl
    pytest.skip("this copy of pygame doesn't come with its own SDL")


class VirtualGamepad:
    def __init__(self, kind=1):  # 1 is a gamepad. 0 is a device whose buttons SDL doesn't know
        self.sdl = load_sdl()
        self.index = self.sdl.SDL_JoystickAttachVirtual(kind, 6, 21, 0)
        assert self.index >= 0
        self.joystick = self.sdl.SDL_JoystickOpen(self.index)
        self.release()

    def release(self):
        for axis in range(6):
            self.axis(axis, UNPRESSED_TRIGGER if axis >= 4 else 0)
        for number in range(21):
            self.sdl.SDL_JoystickSetVirtualButton(self.joystick, number, 0)

    def axis(self, number, value):
        assert self.sdl.SDL_JoystickSetVirtualAxis(self.joystick, number, int(value)) == 0

    def press(self, name):
        """Press one of PAD_INPUTS all the way."""
        place, _, direction = name.rpartition(" ")
        if place in STICK_AXES and direction != "press":
            axis = STICK_AXES[place][direction in ("up", "down")]
            self.axis(axis, -32768 if direction in ("up", "left") else FULL)
        elif name.endswith("trigger"):
            self.axis(4 if name == "left trigger" else 5, FULL)
        else:
            number = PAD_INPUTS.index(name) - PAD_INPUTS.index("A")
            assert self.sdl.SDL_JoystickSetVirtualButton(self.joystick, number, 1) == 0

    def unplug(self):
        self.sdl.SDL_JoystickClose(self.joystick)
        assert self.sdl.SDL_JoystickDetachVirtual(self.index) == 0


@pytest.fixture
def operator():
    with GamepadInput(WIDEST_M, finger_opening_m=WIDEST_M / 2) as operator:
        yield operator


@pytest.fixture
def gamepad(operator):
    gamepad = VirtualGamepad()
    operator.read()
    return gamepad


def key(name, down=True):
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP, key=pygame.key.key_code(name)))


def read_after(operator, wait_s=0.02):
    operator.read()
    time.sleep(wait_s)
    return operator.read()


def expected(control):
    linear, angular = [0.0] * 3, [0.0] * 3
    if control.part == "linear":
        linear[control.axis] = control.sign * LINEAR_SPEED_M_S
    elif control.part == "angular":
        angular[control.axis] = control.sign * ANGULAR_SPEED_RAD_S
    return pytest.approx(linear), pytest.approx(angular)


@pytest.mark.parametrize("control", CONTROLS, ids=lambda control: control.does)
@pytest.mark.parametrize("device", ["key", "gamepad"])
def test_each_control_does_what_the_table_says(operator, gamepad, device, control):
    before_m = operator.read().finger_opening_m
    key(control.key) if device == "key" else gamepad.press(control.pad)
    target = read_after(operator)
    assert (target.linear_m_s, target.angular_rad_s) == expected(control)
    change_m = target.finger_opening_m - before_m
    assert change_m * control.sign > 0 if control.part == "fingers" else change_m == 0

    key(control.key, down=False) if device == "key" else gamepad.release()
    target = read_after(operator)
    assert (target.linear_m_s, target.angular_rad_s) == ((0, 0, 0), (0, 0, 0))
    assert read_after(operator).finger_opening_m == target.finger_opening_m


def test_nothing_is_used_twice():
    assert len({control.key for control in CONTROLS}) == len({control.pad for control in CONTROLS}) == len(CONTROLS)


@pytest.mark.parametrize("name", PAD_INPUTS[:-1])  # SDL's virtual gamepad has no touchpad
def test_every_gamepad_input_is_seen_alone(operator, gamepad, name):
    gamepad.press(name)
    operator.read()
    assert [seen for seen, value in operator._pad_values.items() if value] == [name]


def test_stick_is_gradual_with_a_dead_zone(operator, gamepad):
    speeds = []
    for part in (0.0, 0.9 * DEAD_ZONE, DEAD_ZONE + 0.02, 0.5, 1.0):
        gamepad.axis(1, -part * FULL)
        speeds.append(operator.read().linear_m_s[0])
    assert speeds[:2] == [0, 0]
    assert 0 < speeds[2] < 0.03 * LINEAR_SPEED_M_S
    assert speeds[2] < speeds[3] < speeds[4] == pytest.approx(LINEAR_SPEED_M_S)


def test_diagonal_and_both_devices_together_are_not_faster(operator, gamepad):
    for name in ("w", "a", "r"):
        key(name)
    gamepad.press("left stick up")
    speed = sum(value ** 2 for value in operator.read().linear_m_s) ** 0.5
    assert speed == pytest.approx(LINEAR_SPEED_M_S)


def test_slow_applies_to_everything(operator):
    for name in ("w", "q", "right shift"):
        key(name)
    target = operator.read()
    assert target.linear_m_s[0] == pytest.approx(SLOW_FACTOR * LINEAR_SPEED_M_S)
    assert target.angular_rad_s[2] == pytest.approx(SLOW_FACTOR * ANGULAR_SPEED_RAD_S)


def test_short_tap_is_not_missed(operator):
    key("w")
    key("w", down=False)
    assert operator.read().linear_m_s[0] > 0
    assert operator.read().linear_m_s[0] == 0


def test_leaving_the_window_releases_the_keys_but_not_the_gamepad(operator, gamepad):
    key("w")
    gamepad.press("right stick up")
    operator.read()
    pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    target = operator.read()
    assert target.linear_m_s == pytest.approx((0, 0, LINEAR_SPEED_M_S))


def test_unplugging_stops_the_motion_and_plugging_in_works_again(operator, gamepad):
    gamepad.press("left stick up")
    assert operator.read().linear_m_s[0] > 0
    gamepad.unplug()
    assert operator.read().linear_m_s == (0, 0, 0)
    assert operator.gamepad_name is None
    again = VirtualGamepad()
    operator.read()
    again.press("left stick down")
    assert operator.read().linear_m_s[0] < 0


def test_second_gamepad_takes_over_only_when_the_first_is_gone(operator, gamepad):
    second = VirtualGamepad()
    second.press("left stick up")
    assert operator.read().linear_m_s == (0, 0, 0)
    gamepad.unplug()
    assert operator.read().linear_m_s[0] > 0


def test_unknown_device_is_named_and_ignored(operator):
    device = VirtualGamepad(kind=0)
    device.axis(1, FULL)
    assert operator.read().linear_m_s == (0, 0, 0)
    assert operator.gamepad_name is None and len(operator._unknown_pads) == 1
    device.unplug()
    operator.read()
    assert not operator._unknown_pads


def test_fingers_stay_in_range_and_do_not_catch_up_after_a_pause(operator):
    key("c")
    start_m = operator.read().finger_opening_m
    time.sleep(3 * LONGEST_STEP_S)
    assert start_m - operator.read().finger_opening_m <= FINGER_SPEED_M_S * LONGEST_STEP_S + 1e-9
    for _ in range(10):
        time.sleep(LONGEST_STEP_S)
        target = operator.read()
    assert target.finger_opening_m == 0


def test_fingers_start_open_unless_told_and_stay_at_0_without_a_gripper():
    with GamepadInput(WIDEST_M) as operator:
        assert operator.read().finger_opening_m == WIDEST_M
    with GamepadInput(0.0) as operator:
        key("o")
        assert read_after(operator).finger_opening_m == 0


def test_closing_the_window_stops_the_motion(operator, gamepad):
    key("w")
    gamepad.press("right stick up")
    operator.read()
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert operator.read().linear_m_s == (0, 0, 0)
    assert operator.closed


def test_a_closed_window_is_really_gone(monkeypatch):
    """Otherwise Python destroys it later, and then maybe a newer window in the same place in memory."""
    destroyed = []

    class Window(pygame.Window):
        def destroy(self):
            destroyed.append(self)
            super().destroy()

    monkeypatch.setattr(pygame, "Window", Window)
    with GamepadInput(WIDEST_M) as operator:
        operator.read()
    assert destroyed == [operator._window]


def test_buttons_count_once_per_press():
    button, other = Button("Start", "return", "start"), Button("Reset", "backspace", "back")
    with GamepadInput(WIDEST_M, buttons=(button, other)) as operator:
        operator.messages = [("A long text for the operator. " * 10, True), ("", False)]
        gamepad = VirtualGamepad()
        operator.read()
        for press, release in ((lambda: key("return"), lambda: key("return", down=False)),
                               (lambda: gamepad.press("start"), gamepad.release),
                               (lambda: key("enter"), lambda: key("enter", down=False))):
            press()
            assert [operator.read() and operator.pressed for _ in range(3)] == [(button,), (), ()]
            release()
            operator.read()
            assert operator.pressed == ()


def test_finger_opening_can_be_set(operator):
    operator.finger_opening_m = 0.01
    assert operator.read().finger_opening_m == 0.01
    operator.finger_opening_m = 1.0
    assert operator.finger_opening_m == WIDEST_M


def test_test_screen_runs():
    assert main(["--seconds", "0.2"]) == 0


def test_missing_screen_gives_a_clear_message(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "none_such")
    with pytest.raises(InputError, match="can't open the input window"):
        GamepadInput(WIDEST_M)
    assert "can't open the input window" in main(["--seconds", "0.1"])
