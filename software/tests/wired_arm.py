"""A stand-in for the real arm and its driver, to test that the interface fits hardware.

It copies what makes a real arm awkward: its own clock, messages of whole numbers that arrive late,
answers that stop when the power is cut, and a gripper that doesn't report its opening. The message
format is made up. The real one comes with the choice of motor drivers.
"""

import queue
import struct
import threading
import time

import numpy as np

from open_robolab.robot import ArmRequest, ArmState, ArmStatus, JointState, JointStatus, RobotArm, RobotError

COUNTS_PER_RAD = 16384 / (2 * np.pi)
DELAY_S = 0.008
REQUEST_CODES = {request: code for code, request in enumerate(ArmRequest)}
STATE_CODES = [ArmState.OFF, ArmState.ON, ArmState.HOMING, ArmState.READY]


class Firmware(threading.Thread):
    """The arm's side. Knows only bytes, and keeps the speed limits itself."""

    def __init__(self, joint_count, max_velocity_rad_s, rate_hz):
        super().__init__(daemon=True)
        self.inbox, self.outbox = queue.Queue(), queue.Queue()
        self.powered = True
        self.running = True
        self.count = joint_count
        self.step_s = 1 / rate_hz
        self.reach = max_velocity_rad_s * COUNTS_PER_RAD / rate_hz
        self.true_counts = np.full(joint_count, 500.0)  # where the arm happens to stand
        self.restart()

    def restart(self):
        self.state, self.target, self.homed_at = 0, None, 0.0

    def run(self):
        due = time.perf_counter()
        while self.running:
            due += self.step_s
            time.sleep(max(0.0, due - time.perf_counter()))
            if not self.powered:
                self.restart()
            while not self.inbox.empty() and self.inbox.queue[0][0] <= time.perf_counter():
                message = self.inbox.get()[1]
                if self.powered:
                    self.receive(message)
            if self.powered:
                self.move()

    def receive(self, message):
        if message[0] == 1:
            self.target = np.array(struct.unpack(f"<{self.count}i", message[1:])) if self.state == 3 else None
            return
        request = message[1]
        self.target = None
        self.state = {0: 1, 1: 2, 2: 0, 3: 0}[request]  # on, home, clear, off
        self.homed_at = time.perf_counter() + 0.1

    def move(self):
        before = self.true_counts
        if self.state == 2 and time.perf_counter() >= self.homed_at:
            self.state = 3
        if self.target is not None:
            self.true_counts = before + np.clip(self.target - before, -self.reach, self.reach)
        speed = (self.true_counts - before) / self.step_s
        reply = struct.pack(f"<B{2 * self.count}i", self.state, *np.rint(self.true_counts).astype(int),
                            *np.rint(speed).astype(int))
        self.outbox.put((time.perf_counter() + DELAY_S, reply))


class WiredArm(RobotArm):
    """The computer's side, as the real arm's driver would be."""

    def __init__(self, description):
        super().__init__(description)
        self.firmware = Firmware(description.joint_count, description.max_velocity_rad_s, description.update_rate_hz)
        self._opening = 0.0
        self._status_state, self._reason = ArmState.OFF, ""
        self._closed = False
        n = description.joint_count
        self._state = JointState(time.perf_counter(), np.zeros(n), np.zeros(n), 0.0, False, False)
        self._last_reply_s = time.perf_counter()
        self._new = threading.Condition()
        self.firmware.start()
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def next_state(self):
        with self._new:
            self._check_open()
            old = self._state
            self._new.wait_for(lambda: self._state is not old or self._closed, timeout=1.0)
            self._check_open()
            return self._state

    def latest_state(self):
        self._check_open()
        return self._state

    def status(self):
        self._check_open()
        joint = JointStatus(self._status_state, self._reason)
        return ArmStatus(time.perf_counter(), self._status_state, self._reason, (joint,) * self.description.joint_count)

    def close(self):
        with self._new:
            self._closed = True
            self._new.notify_all()
        self.firmware.running = False
        self._reader.join()

    def _send_command(self, command):
        self._opening = command.finger_opening_m
        counts = np.rint(command.position_rad * COUNTS_PER_RAD).astype(int)
        self._write(b"\x01" + struct.pack(f"<{len(counts)}i", *counts))

    def _request(self, request):
        if request is ArmRequest.CLEAR_FAULT:
            with self._new:
                self._status_state, self._reason = ArmState.OFF, ""
                self._last_reply_s = time.perf_counter()  # a fault again soon if there is still no reply
        self._write(bytes([2, REQUEST_CODES[request]]))

    def _write(self, message):
        self.firmware.inbox.put((time.perf_counter() + DELAY_S, message))

    def _read(self):
        n = self.description.joint_count
        step_s = 1 / self.description.update_rate_hz
        while not self._closed:
            try:
                due, reply = self.firmware.outbox.get(timeout=step_s)
                time.sleep(max(0.0, due - time.perf_counter()))
            except queue.Empty:
                reply = None
            now_s = time.perf_counter()
            with self._new:
                counts, speed = self._state.position_rad * COUNTS_PER_RAD, np.zeros(n)
                if reply:
                    self._last_reply_s = now_s
                    code, *numbers = struct.unpack(f"<B{2 * n}i", reply)
                    counts, speed = np.array(numbers[:n]), np.array(numbers[n:])
                    if self._status_state is not ArmState.FAULT:
                        self._status_state = STATE_CODES[code]
                elif now_s - self._last_reply_s > 0.1:
                    self._status_state, self._reason = ArmState.FAULT, "no reply from the arm: is its power on?"
                self._state = JointState(now_s, counts / COUNTS_PER_RAD, speed / COUNTS_PER_RAD, self._opening,
                                         self._status_state is ArmState.READY, False)
                self._new.notify_all()

    def _check_open(self):
        if self._closed:
            raise RobotError("the connection to the arm is closed")
