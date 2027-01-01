"""The window for typing commands, used by the demo launcher (module S2) in place of the controls window.

    with CommandInput(["put the green block on the yellow square"]) as operator:
        while not operator.closed:
            if text := operator.read():
                print(text)
            time.sleep(1 / READ_RATE_HZ)

It lists the known commands, and the arrow keys pick one. Letters are typed, so no key steers the arm here. Use
it only from the program's main thread. Explained in docs/vla-demo.md.
"""

import time

import pygame

from open_robolab.gamepad_input import (
    _ACTIVE, _BACKGROUND, _COLUMNS, _FAINT, _KEY_TITLES, _ROW, _SIZE, _TEXT, _WARNING, SCREEN_RATE_HZ, Button,
    GamepadInput, _key_name)

STOP = Button("Stop the arm", "escape", "B")
LONGEST_TEXT = 200
REPEAT_AFTER_MS, REPEAT_EVERY_MS = 400, 40  # for a key that is held, such as Backspace


class CommandInput(GamepadInput):
    """Like GamepadInput, but `read` returns text. `text` is what has been typed so far.

    known: the commands to list.
    """

    _height = 270

    def __init__(self, known, buttons=(STOP,)):
        self._known, self._picked, self.text = tuple(known), None, ""
        super().__init__(0.0, buttons=buttons)
        pygame.key.start_text_input()
        pygame.key.set_repeat(REPEAT_AFTER_MS, REPEAT_EVERY_MS)

    def read(self) -> str:
        """The command that was just entered, or "". Without waiting."""
        entered, down = "", set()
        for event in pygame.event.get():
            if event.type == pygame.TEXTINPUT:
                self.text = (self.text + event.text)[:LONGEST_TEXT]
                self._picked = None
            elif event.type == pygame.KEYDOWN:
                name = _key_name(event.key)
                if name not in self._keys:  # held keys repeat, but a button counts once
                    down.add(name)
                self._keys.add(name)
                if name == "return" and self.text.strip():
                    entered, self.text, self._picked = self.text.strip(), "", None
                elif name == "backspace":
                    self.text = self.text[:-1]
                elif name in ("up", "down") and self._known:
                    self._pick(-1 if name == "up" else 1)
            elif event.type == pygame.KEYUP:
                self._keys.discard(_key_name(event.key))
            elif event.type == pygame.WINDOWFOCUSLOST:
                self._keys.clear()
            elif event.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                self._look_for_gamepad()
            elif event.type == pygame.QUIT:
                self.closed = True
        self.pressed = self._pressed_buttons(down)
        now_s = time.perf_counter()
        if now_s >= self._next_screen_s:
            self._draw()
            self._next_screen_s = now_s + 1 / SCREEN_RATE_HZ
        return "" if self.closed else entered

    def _pick(self, step):
        if self._picked is None:
            self._picked = 0 if step > 0 else len(self._known) - 1
        else:
            self._picked = (self._picked + step) % len(self._known)
        self.text = self._known[self._picked]

    def _draw(self):
        screen, left = self._screen, _COLUMNS[0]
        screen.fill(_BACKGROUND)

        def write(text, x, y, color=_TEXT):
            screen.blit(self._font.render(text, True, color), (x, y))

        focused = pygame.key.get_focused()
        y = 14
        if focused:
            write("Type what the arm should do, then press Enter", left, y)
        else:
            write("Click this window to type", left, y, _WARNING)
        y += _ROW + 4
        box = pygame.Rect(left - 6, y - 6, _SIZE[0] - 2 * left + 12, _ROW + 6)
        pygame.draw.rect(screen, _ACTIVE if focused else _FAINT, box, width=2, border_radius=4)
        shown = self.text + ("|" if focused else "")
        while self._font.size(shown)[0] > box.width - 12:
            shown = shown[1:]  # the end is what is being typed
        write(shown, left, y)
        y += _ROW + 16
        write("Known commands. Up and Down pick one:", left, y, _FAINT)
        for command in self._known:
            y += _ROW
            write(command, left, y)
        y += 10
        for button in self._buttons:
            y += _ROW
            write(f"{button.does}: {_KEY_TITLES.get(button.key, button.key.capitalize())}", left, y, _FAINT)
        y += _ROW + 10
        for text, warning in self.messages:
            for line in self._wrap(text):
                write(line, left, y, _WARNING if warning else _TEXT)
                y += _ROW
        self._window.flip()
