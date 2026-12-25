"""Bench check of the joint firmware: does the real driver do what the firmware expects?

It asks before each step that moves the motor, and writes what it measured to a file.

    python firmware/joint/bench/bench_check.py --virtual          rehearsal without hardware
    python firmware/joint/bench/bench_check.py --port COM5 --bare motor alone, home switch worked by hand
    python firmware/joint/bench/bench_check.py --port COM5        motor in the finished test joint
"""

import argparse
import datetime
import json
import math
import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

JOINT = Path(__file__).resolve().parents[1]
LIMITS_RAD = (-1.0, 1.0)  # narrower than the joint's range, to stay away from the hard stops
FULL_SPEED_RAD_S = 1.76

# What counts as passed. Set by judgment, not from a requirement
REACHED_RAD = 0.002
FOLLOWED_RAD = 0.03
HELD_RAD = 0.002
SAME_HOME_RAD = 0.002


class Skip(Exception):
    pass


class Failed(Exception):
    pass


def need(condition, problem):
    if not condition:
        raise Failed(problem)


class Link:
    """Sends lines to the firmware and keeps its answers. `open_port` returns read-line, write and close functions."""

    def __init__(self, open_port):
        self._open_port = open_port
        self._write_lock = threading.Lock()
        self.connect()

    def connect(self):
        self._read, self._write, self._close = self._open_port()
        self.lines, self.states = queue.Queue(), []
        self.lost = False
        threading.Thread(target=self._listen, args=(self._read,), daemon=True).start()

    def _listen(self, read):
        while True:
            try:
                line = read()
            except Exception:  # the port is gone, which one check does on purpose
                line = None
            if line is None:
                self.lost = True
                return
            text = line.decode(errors="replace").strip()
            if text.startswith("state "):
                self.states.append((time.perf_counter(), read_values(text)))
            elif text:
                self.lines.put(text)

    def send(self, text):
        with self._write_lock:
            self._write((text + "\n").encode())

    def wait_for(self, start, seconds=1.0):
        """The next line that starts with one of these, or None."""
        end = time.perf_counter() + seconds
        while (left := end - time.perf_counter()) > 0:
            try:
                line = self.lines.get(timeout=left)
            except queue.Empty:
                break
            if line.startswith(start):
                return line
        return None

    def ask(self, text):
        """Send a command and return None if accepted, or the reason why not."""
        name = text.split()[0]
        while not self.lines.empty():
            self.lines.get()
        self.send(text)
        line = self.wait_for((f"ok {name}", f"error {name}"))
        need(line, f"no answer to '{text}'")
        return None if line.startswith("ok") else line.split(": ", 1)[1]

    def do(self, text):
        problem = self.ask(text)
        need(problem is None, f"'{text}' was refused: {problem}")

    def state(self):
        before = len(self.states)
        self.send("state")
        end = time.perf_counter() + 1
        while len(self.states) == before:
            need(time.perf_counter() < end, "the control board doesn't answer")
            time.sleep(0.002)
        return self.states[-1][1]

    def info(self):
        self.send("info")
        line = self.wait_for("info ")
        need(line, "the control board doesn't answer")
        return read_values(line)

    def wait_state(self, wanted, seconds):
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            state = self.state()
            if state["state"] == wanted:
                return state
            if state["state"] == "fault" and wanted != "fault":
                raise Failed(f"fault: {state['reason']}")
            time.sleep(0.02)
        raise Failed(f"not {wanted} after {seconds} s, but {state['state']}: {state['reason']}")

    def close(self):
        self._close()


def read_values(line):
    """'state a=1 reason=two words' as a dictionary. The reason comes last and may hold spaces."""
    line, _, reason = line.partition(" reason=")
    values = {"reason": reason}
    for part in line.split()[1:]:
        name, _, value = part.partition("=")
        try:
            values[name] = float(value) if "." in value or value == "nan" else int(value)
        except ValueError:
            values[name] = value
    return values


def open_serial(port):
    import serial  # pyserial

    def connect():
        device = serial.Serial()
        device.port, device.baudrate, device.timeout, device.write_timeout = port, 115200, None, 1
        device.dtr = device.rts = False  # these lines can restart the board
        device.open()
        return lambda: device.readline() or None, device.write, device.close
    return connect


def open_virtual(folder):
    sys.path.insert(0, str(JOINT / "tests"))
    from run_tests import build
    program = build(JOINT / "tests" / "virtual_joint.cpp", folder)

    def connect():
        process = subprocess.Popen([str(program)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

        def write(data):
            process.stdin.write(data)
            process.stdin.flush()

        def close():
            process.stdin.close()
            process.wait(5)
        return lambda: process.stdout.readline() or None, write, close
    return connect


class Check:
    def __init__(self, link, virtual, bare, current_ma):
        self.link, self.virtual, self.bare, self.current_ma = link, virtual, bare, current_ma
        self.measured = {}

    def person(self, text):
        """Ask the person to do something. The rehearsal goes on by itself."""
        if self.virtual:
            print(f"    (you would be asked: {text})")
            return
        answer = input(f"    {text}\n    Press Enter when done, s to skip, q to stop: ").strip().lower()
        if answer == "s":
            raise Skip
        if answer == "q":
            raise KeyboardInterrupt

    def still_holds(self):
        """Ask whether the motor holds. The answer counts at the end of the check, so that the check can tidy up."""
        answer = input("    Does the motor still hold? y or n: ").strip().lower()
        self.measured["motor_still_holds"] = answer.startswith("y")

    def move(self, goal_rad, seconds=5.0):
        self.link.send(f"target {goal_rad:.5f}")
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            state = self.link.state()
            need(state["state"] == "ready" and not state["blocked"], f"stopped: {state['reason']}")
            if abs(state["position_rad"] - goal_rad) < REACHED_RAD and abs(state["velocity_rad_s"]) < 0.01:
                return state
            time.sleep(0.02)
        raise Failed(f"at {state['position_rad']} rad instead of {goal_rad}")

    def follow(self, path, seconds):
        """Send a moving target 200 times a second. Returns how far the joint was from it at each reading."""
        self.link.do("stream 200")
        first = len(self.link.states)
        start = due = time.perf_counter()
        while (now := time.perf_counter()) - start < seconds:
            position, speed = path(now - start)
            self.link.send(f"target {position:.5f} {speed:.4f}")
            due = max(due + 0.005, now)
            time.sleep(max(0.0, due - time.perf_counter()))
        readings = self.link.states[first:]
        self.link.do("stream 0")
        need(len(readings) > seconds * 100, f"only {len(readings)} readings in {seconds} s")
        return [(at - start, state["position_rad"] - path(at - start)[0], state) for at, state in readings
                if at - start < seconds]

    # ---- The checks, in order ----

    def driver_answers(self):
        """The driver answers at 1 Mbit/s"""
        state = self.link.state()
        if state["state"] == "fault":
            self.person(f"The board reports: {state['reason']}. Clearing it RELEASES the motor. Support the load")
            self.link.do("clear")
            time.sleep(0.5)
        elif state["state"] != "off":
            self.link.do("off")
            time.sleep(0.5)
        if not self.link.state()["driver"]:
            self.person("No answer. A new driver talks at 500 kbit/s. Change that setting in the driver now?")
            self.link.do("bus 500000")
            time.sleep(0.3)
            answers = self.link.state()["driver"]
            if answers:
                self.link.do("raw 8A 03")
                time.sleep(0.5)
            self.link.do("bus 1000000")
            time.sleep(0.3)
            need(answers, "no answer at either speed. Check 24 V, the two data wires, and the 120 ohm resistors")
        need(self.link.state()["driver"], "answers at 500 kbit/s only. Restart the driver and try again")

    def exact_angle(self):
        """The driver reports the magnet's angle (firmware V1.0.6 or newer)"""
        self.link.send("raw 35")
        line = self.link.wait_for("raw 35")
        need(line, "no answer to message 35. Update the driver's firmware")
        self.measured["raw_angle_message"] = line

    def home_switch(self):
        """The home switch is read"""
        if self.virtual:
            raise Skip
        self.person("Leave the home switch open")
        opened = self.link.state()
        self.person("Press the home switch and keep it pressed")
        pressed = self.link.state()
        changed = opened["inputs"] ^ pressed["inputs"]
        self.measured.update(inputs_open=opened["inputs"], inputs_pressed=pressed["inputs"])
        need(changed, "nothing changed in the driver's inputs")
        need(bin(changed).count("1") == 1, f"more than one input changed: {changed:#04x}")
        bit = changed.bit_length() - 1
        need(pressed["switch"] and not opened["switch"],
             f"set switch_bit = {bit} and switch_pressed_level = {(pressed['inputs'] >> bit) & 1} in config.h")

    def switch_on(self):
        """The motor switches on and holds still"""
        self.link.do(f"current {self.current_ma}")
        self.person("The motor switches on next. Keep hands clear, and one hand at the emergency stop")
        self.link.do("on")
        before = self.link.wait_state("on", 3)
        time.sleep(1)
        drift = abs(self.link.state()["position_rad"] - before["position_rad"])
        self.measured["drift_rad"] = drift
        need(drift < HELD_RAD, f"moved {drift:.4f} rad")

    def homing(self):
        """Homing finds the switch"""
        if self.bare:
            self.person("Release the switch. After Enter the motor turns: press and hold the switch. "
                        "When the motor turns back slowly, release it within 3 s")
        else:
            self.person("The joint moves to its home switch next, slowly. Check that its way is free")
        self.link.do(f"limits {LIMITS_RAD[0]} {LIMITS_RAD[1]}")
        self.link.do("home")
        self.link.wait_state("ready", 60)

    def limits(self):
        """Targets outside the limits are refused"""
        self.link.send(f"target {LIMITS_RAD[1] + 0.01}")
        need(self.link.wait_for("error target"), "a target beyond the limit was accepted")

    def moves(self):
        """Single moves arrive"""
        self.person("The joint moves up to 0.3 rad to both sides next")
        errors = []
        for goal in (0.3, -0.3, 0.0):
            errors.append(abs(self.move(goal)["position_rad"] - goal))
        self.measured["largest_error_rad"] = max(errors)

    def zero(self):
        """The zero position is saved, and homing repeats"""
        if self.bare:
            raise Skip
        self.person("Is the joint at its zero mark? If not, stop here, set edge_rad in config.h and start again")
        self.link.do("zero")
        errors, exact = [], []
        for start in (0.5, -0.5, 0.2, -0.2):  # from both sides of the switch
            self.move(start)
            self.link.do("home")
            self.link.wait_state("ready", 60)
            info = self.link.info()
            errors.append(info["edge_error_rad"])
            exact.append(self.move(0.0)["output_rad"])
        self.measured.update(switch_errors_rad=errors, output_at_zero_rad=exact)
        spread = max(errors) - min(errors)
        need(spread < SAME_HOME_RAD, f"the switch closed {spread:.4f} rad apart")

    def smooth(self):
        """A target sent 200 times a second is followed smoothly"""
        self.person("The joint swings 0.3 rad to both sides next. LISTEN and FEEL whether it runs smoothly. "
                    "This is the most important check")
        self.move(0.0)
        for ramp in (255, 240, 0):
            self.link.do(f"ramp {ramp}")
            readings = self.follow(lambda t: (0.3 * math.sin(t) ** 3, 0.9 * math.sin(t) ** 2 * math.cos(t)), 6.0)
            self.measured[f"ramp_{ramp}_largest_distance_rad"] = max(abs(error) for _, error, _ in readings)
            self.move(0.0)
            slow = self.follow(lambda t: (0.02 * t, 0.02), 4.0)  # about 7 rpm at the motor
            speeds = [state["velocity_rad_s"] for t, _, state in slow if t > 1]
            self.measured[f"ramp_{ramp}_slow_speed_range_rad_s"] = [min(speeds), max(speeds)]
            self.move(0.0)
            if not self.virtual:
                words = input(f"    How did it run with ramp {ramp}? ")
                self.measured[f"ramp_{ramp}_impression"] = words
        self.link.do("ramp 255")
        worst = self.measured["ramp_255_largest_distance_rad"]
        need(worst < FOLLOWED_RAD, f"{worst:.3f} rad behind")
        need(self.link.state()["refused"] == 0, "the driver refused some moves")

    def silence(self):
        """What the driver does when messages stop"""
        self.person("The joint moves, and the control board goes silent for 0.5 s and 2 s")
        for length_ms in (500, 2000):
            self.move(-0.3)
            self.link.send("target 0.3 0")
            time.sleep(0.25)
            self.link.do(f"mute {length_ms}")
            line = self.link.wait_for("after silence", 4)
            need(line, "no report")
            self.measured[f"silence_{length_ms}_ms"] = line
            apart = abs(float(line.split("ended ")[1].split()[0]))
            need(apart < 0.01, f"it didn't stop at its last target: {line}")
            state = self.link.state()
            need(state["state"] == "ready", f"fault: {state['reason']}")

    def blocked(self):
        """A blocked joint holds, and waits for resume"""
        if self.virtual:
            self.move(0.0)
            self.link.send("wall on")
        elif self.bare:
            raise Skip
        else:
            self.move(0.0)
            self.person("Clamp the lever to the stand, then keep clear. The motor pushes against it for a second")
        self.link.send("target 0.5")
        time.sleep(2.5)
        state = self.link.state()
        need(state["blocked"] and state["state"] == "ready", f"not reported as blocked: {state}")
        self.link.send("target 0")
        need(self.link.wait_for("error target"), "a target was accepted while blocked")
        self.measured["pushes_afterward_rad"] = abs(state["planned_rad"] - state["position_rad"])
        if self.virtual:
            self.link.send("wall off")
        else:
            self.person("Remove the clamp. The joint must stay where it is")
        self.link.do("resume")
        self.move(0.0)

    def unplugged(self):
        """An unplugged driver is a fault, and it goes on holding"""
        if self.virtual:
            raise Skip
        self.person("Unplug the driver's DATA wires only, not its power")
        state = self.link.wait_state("fault", 5)
        self.measured["unplugged_reason"] = state["reason"]
        self.still_holds()
        self.person("Plug the data wires in again. Clearing the fault RELEASES the motor. Support the load")
        self.link.do("clear")
        self.link.wait_state("off", 3)
        self.link.do("on")
        self.link.wait_state("on", 3)
        need(self.measured["motor_still_holds"], "the motor let go")

    def board_restarts(self):
        """The watchdog restarts a stuck control board, and the motor goes on holding"""
        if self.virtual:
            raise Skip
        self.person("The control board stops working on purpose next, while the motor holds")
        self.link.do("hang")
        start = time.perf_counter()
        time.sleep(2)
        self.link.close()
        while True:
            try:
                self.link.connect()
                break
            except Exception:
                need(time.perf_counter() - start < 20, "the USB port didn't come back")
                time.sleep(0.5)
        state = self.link.wait_state("fault", 5)
        need("restarted" in state["reason"], f"another fault: {state['reason']}")
        self.still_holds()
        need(self.measured["motor_still_holds"], "the motor let go")

    def switch_off(self):
        """The motor switches off"""
        self.person("The motor is RELEASED next. Support the load")
        self.link.do("clear" if self.link.state()["state"] == "fault" else "off")
        time.sleep(0.5)
        state = self.link.state()
        need(state["state"] == "off", f"{state['state']}: {state['reason']}")


CHECKS = ["driver_answers", "exact_angle", "home_switch", "switch_on", "homing", "limits", "moves", "zero", "smooth",
          "silence", "blocked", "unplugged", "board_restarts", "switch_off"]
NEEDED = {"driver_answers", "exact_angle", "home_switch", "switch_on", "homing"}  # the rest makes no sense without


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--port", help="serial port of the control board, such as COM5 or /dev/ttyACM0")
    where.add_argument("--virtual", action="store_true", help="simulated driver, no hardware")
    parser.add_argument("--bare", action="store_true", help="motor without gearbox, home switch worked by hand")
    parser.add_argument("--current-ma", type=int, default=800, help="motor current (default 800, low for safety)")
    parser.add_argument("--save", type=Path, default=Path("bench-check.json"), help="file for the results")
    options = parser.parse_args()

    with tempfile.TemporaryDirectory() as folder:
        link = Link(open_virtual(Path(folder)) if options.virtual else open_serial(options.port))
        try:
            return run(link, options)
        finally:
            link.close()


def run(link, options):
    if not options.virtual:
        print("This moves a real motor. The owner must be present, with the emergency stop in reach.")
        if input("Type yes to go on: ").strip().lower() != "yes":
            return 1
    check = Check(link, options.virtual, options.bare, options.current_ma)
    results, stopped = [], False
    try:
        for number, name in enumerate(CHECKS, 1):
            title = getattr(check, name).__doc__
            print(f"{number:2}. {title}")
            check.measured = {}
            result, problem = "passed", ""
            try:
                getattr(check, name)()
            except Skip:
                result = "skipped"
            except Failed as failure:
                result, problem = "FAILED", str(failure)
            print(f"    {result}{': ' + problem if problem else ''}")
            for key, value in check.measured.items():
                print(f"      {key}: {value}")
            results.append({"check": title, "result": result, "problem": problem, "measured": check.measured})
            if result == "FAILED" and name in NEEDED:
                print("The other checks need this one, so the bench check stops here.")
                stopped = True
                break
            if result == "FAILED" and name != "board_restarts" and link.state()["state"] in ("fault", "off"):
                print("The joint isn't switched on any more, so the bench check stops here.")
                stopped = True
                break
    except KeyboardInterrupt:
        print("\nStopped.")
        stopped = True
    if stopped:
        print("The motor may still hold. To release it, support the load, then press the emergency stop.")
    counts = {kind: sum(item["result"] == kind for item in results) for kind in ("passed", "FAILED", "skipped")}
    print(f"{counts['passed']} passed, {counts['FAILED']} failed, {counts['skipped']} skipped, "
          f"{len(CHECKS) - len(results)} not reached")
    options.save.write_text(json.dumps({
        "date": datetime.date.today().isoformat(), "hardware": not options.virtual, "bare_motor": options.bare,
        "current_ma": options.current_ma, "checks": results}, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to {options.save}")
    return 1 if stopped or counts["FAILED"] else 0


if __name__ == "__main__":
    sys.exit(main())
