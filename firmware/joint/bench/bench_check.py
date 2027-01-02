"""Bench check of the joint firmware: does the real motor do what the firmware expects?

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
REACHED_RAD = 0.001
SUPPLY_V = (23.0, 25.0)
SAME_EDGE_RAD = 0.002  # about 0.1 degrees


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
        if text.startswith("target "):
            self.last_target = text.split()[1]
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
    def __init__(self, link, virtual, bare):
        self.link, self.virtual, self.bare = link, virtual, bare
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

    def yes(self, name, question):
        """Ask the person what they saw, and keep the answer."""
        if self.virtual:
            print(f"    (you would be asked: {question})")
            return True
        self.measured[name] = input(f"    {question} y or n: ").strip().lower().startswith("y")
        return self.measured[name]

    def move(self, goal_rad, seconds=8.0):
        self.link.send(f"target {goal_rad:.5f}")
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            state = self.link.state()
            need(state["state"] == "ready", f"stopped: {state['reason']}")
            if abs(state["position_rad"] - goal_rad) < REACHED_RAD and state["velocity_rad_s"] == 0:
                return state
            time.sleep(0.02)
        raise Failed(f"at {state['position_rad']} rad instead of {goal_rad}")

    def follow(self, path, seconds):
        """Send a moving target 200 times a second, and return the readings."""
        self.link.do("stream 200")
        first = len(self.link.states)
        start = due = time.perf_counter()
        while (now := time.perf_counter()) - start < seconds:
            position, speed = path(now - start)
            self.link.send(f"target {position:.5f} {speed:.4f}")
            due = max(due + 0.005, now)
            time.sleep(max(0.0, due - time.perf_counter()))
        self.link.do("stream 0")
        return [state for _, state in self.link.states[first:]]

    def home_again(self):
        """Home from where it is, and return how far the switch's edge moved since the last homing."""
        self.link.do("home")
        self.link.wait_state("ready", 60)
        return self.link.info()["edge_shift_rad"]

    def turn_on_and_home(self):
        self.link.do("on")
        self.link.wait_state("on", 3)
        self.link.do("home")
        self.link.wait_state("ready", 60)

    # ---- The checks, in order ----

    def board_answers(self):
        """The control board answers and sees the motor's supply"""
        time.sleep(0.2)  # for the first readings
        state = self.link.state()
        if state["state"] != "off":
            self.person(f"The joint is {state['state']}: {state['reason']}. It is RELEASED next. Support the load")
            self.link.do("clear" if state["state"] == "fault" else "off")
            state = self.link.state()
        self.measured["supply_v"] = state["supply_v"]
        need(SUPPLY_V[0] < state["supply_v"] < SUPPLY_V[1],
             f"{state['supply_v']} V at the motor's supply. Check the emergency stop, the divider and D9")

    def home_switch(self):
        """The home switch is read"""
        if self.virtual:
            raise Skip
        self.person("Leave the home switch open")
        opened = self.link.state()["switch"]
        self.person("Press the home switch and keep it pressed")
        need(not opened and self.link.state()["switch"], "it must read 0 when open and 1 when pressed. Check D8")

    def output_sensor(self):
        """The output sensor is read"""
        if self.bare:
            raise Skip
        angle = self.link.state()["output_rad"]
        self.measured["output_rad"] = angle
        need(not math.isnan(angle), "no answer from the AS5600. Check D4 and D5")

    def switch_on(self):
        """The motor switches on and holds still"""
        self.person("Is the driver's current limit set, as in the guide? The motor switches on next. "
                    "Keep hands clear, and one hand at the emergency stop")
        self.link.do("on")
        self.link.wait_state("on", 3)
        need(self.yes("holds", "Does the motor hold when you try to turn its rear shaft gently?"), "it doesn't hold")

    def homing(self):
        """Homing finds the switch"""
        if self.bare:
            self.person("Release the switch. After Enter the motor turns: press and hold the switch. "
                        "When the motor turns back slowly, release it within 3 s")
        else:
            self.person("The joint moves to its home switch next, slowly. Check that its way is free")
        self.link.do(f"limits {LIMITS_RAD[0]} {LIMITS_RAD[1]}")
        self.link.do("home")
        end = time.perf_counter() + 60
        while (state := self.link.state())["state"] == "homing" and time.perf_counter() < end:
            time.sleep(0.05)
        need(not state["lost_steps"], "stopped as if steps were lost. If the joint moved away from the switch, change "
             "`direction` in config.h. If it moved the right way, change `output_direction`")
        need(state["state"] == "ready", f"{state['state']}: {state['reason']}")

    def limits(self):
        """Targets outside the limits are refused"""
        self.link.send(f"target {LIMITS_RAD[1] + 0.01}")
        need(self.link.wait_for("error target"), "a target beyond the limit was accepted")

    def moves(self):
        """Single moves arrive, slowly"""
        self.person("The joint moves up to 0.3 rad to both sides next")
        self.link.do("speed 0.3")
        apart = [self.move(goal)["apart_rad"] for goal in (0.3, -0.3, 0.0)]
        self.measured["output_sensor_apart_rad"] = apart

    def zero(self):
        """The zero position is saved, and homing repeats"""
        if self.bare:
            raise Skip
        self.person("Is the joint at its zero mark? If not, stop here, set edge_rad in config.h and start again")
        self.link.do("zero")
        shifts = []
        for start in (0.5, -0.5, 0.2, -0.2):  # from both sides of the switch
            self.move(start)
            shifts.append(self.home_again())
        self.measured["edge_shifts_rad"] = shifts
        need(max(map(abs, shifts)) < SAME_EDGE_RAD, "the switch's edge doesn't repeat, or steps were lost")

    def smooth(self):
        """A target sent 200 times a second is followed smoothly"""
        self.person("The joint swings 0.3 rad to both sides, then creeps. LISTEN and FEEL whether it runs smoothly")
        self.link.do(f"speed {FULL_SPEED_RAD_S}")
        self.move(0.0)
        readings = self.follow(lambda t: (0.3 * math.sin(t) ** 3, 0.9 * math.sin(t) ** 2 * math.cos(t)), 6.0)
        need(readings[-1]["state"] == "ready", f"stopped: {readings[-1]['reason']}")
        self.move(0.0)
        self.follow(lambda t: (0.02 * t, 0.02), 4.0)
        self.move(0.0)
        need(self.yes("smooth", "Did it run smoothly?"), "rough motion")

    def full_speed(self):
        """No steps are lost up to full speed"""
        if self.bare:
            self.person("Stick a tape flag on the motor shaft and note where it points. The motor runs fast next")
        else:
            self.person("The joint moves 0.8 rad to both sides, faster each time. Keep clear of the lever")
        for speed in (0.5, 1.0, FULL_SPEED_RAD_S):
            self.link.do(f"speed {speed}")
            for goal in (0.8, -0.8, 0.8, -0.8, 0.0):
                self.move(goal)
            if self.bare:
                need(self.yes(f"same_place_after_{speed}_rad_s", f"{speed} rad/s: does the flag point there again?"),
                     f"steps were lost at {speed} rad/s")
            else:
                shift = self.home_again()
                self.measured[f"edge_shift_after_{speed}_rad_s"] = shift
                need(abs(shift) < SAME_EDGE_RAD, f"steps were lost at {speed} rad/s")
                self.move(0.0)

    def silence(self):
        """If the computer goes silent at full speed, the joint returns to the last target"""
        self.person("The joint moves at full speed and stops suddenly")
        self.move(-0.8)
        self.follow(lambda t: (-0.8 + 1.7 * t, 1.7), 0.8)
        last = float(self.link.last_target)
        time.sleep(1.5)
        state = self.link.state()
        need(state["state"] == "ready" and abs(state["position_rad"] - last) < REACHED_RAD,
             f"{state['state']} at {state['position_rad']} rad instead of {last}")
        if not self.bare:
            shift = self.home_again()
            self.measured["edge_shift_rad"] = shift
            need(abs(shift) < SAME_EDGE_RAD, "steps were lost")

    def blocked(self):
        """A blocked joint stops, holds, and asks for homing"""
        if self.bare:
            raise Skip
        self.move(0.0)
        if self.virtual:
            self.link.send("wall on")
        else:
            self.person("Clamp the lever to the stand, then keep clear. The motor pushes against it for a moment")
        self.link.do("speed 0.3")
        self.link.send("target 0.5")
        time.sleep(2.5)
        state = self.link.state()
        self.measured["output_moved_rad"] = state["output_rad"]
        need(state["lost_steps"] and state["state"] == "on", f"not noticed: {state['state']}, {state['reason']}")
        self.link.send("target 0")
        need(self.link.wait_for("error target"), "a target was accepted without homing")
        if self.virtual:
            self.link.send("wall off")
        else:
            self.person("Remove the clamp. The joint must stay where it is")
        self.link.do("home")
        self.link.wait_state("ready", 60)
        self.move(0.0)

    def emergency_stop(self):
        """After the emergency stop, the motor stays off until someone switches it on"""
        if self.virtual:
            self.link.send("supply off")
        else:
            self.person("Support the load. Press the emergency stop now, then Enter")
        self.link.wait_state("fault", 2)
        if self.virtual:
            self.link.send("supply on")
        else:
            self.person("Release the emergency stop, and press the start button if there is one, so that 24 V is back")
        time.sleep(0.5)
        state = self.link.state()
        need(state["state"] == "fault" and not state["motor"], "the motor switched itself on again")
        need(self.yes("stays_off", "Is the motor still without power?"), "the motor gripped again")
        self.link.do("clear")
        self.turn_on_and_home()

    def board_restarts(self):
        """A stuck control board restarts, with the motor off"""
        if self.virtual:
            raise Skip
        self.person("Support the load. The control board stops working on purpose next. The motor lets go after 0.5 s")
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
        state = self.link.state()
        need(state["state"] == "off" and not state["motor"], f"{state['state']}: {state['reason']}")

    def switch_off(self):
        """The motor switches off"""
        state = self.link.state()["state"]
        if state != "off":
            self.person("The motor is RELEASED next. Support the load")
            self.link.do("clear" if state == "fault" else "off")
        state = self.link.state()
        need(state["state"] == "off" and not state["motor"], f"{state['state']}: {state['reason']}")


CHECKS = ["board_answers", "home_switch", "output_sensor", "switch_on", "homing", "limits", "moves", "zero", "smooth",
          "full_speed", "silence", "blocked", "emergency_stop", "board_restarts", "switch_off"]
NEEDED = {"board_answers", "home_switch", "switch_on", "homing"}  # the rest makes no sense without


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--port", help="serial port of the control board, such as COM5 or /dev/ttyACM0")
    where.add_argument("--virtual", action="store_true", help="simulated driver, no hardware")
    parser.add_argument("--bare", action="store_true", help="motor without gearbox, home switch worked by hand")
    parser.add_argument("--current-a", type=float, help="the driver's current limit you set, for the record")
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
    check = Check(link, options.virtual, options.bare)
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
            if result == "FAILED" and name not in ("board_restarts", "switch_off") and link.state()["state"] in ("fault", "off", "on"):
                print("The joint isn't ready any more, so the bench check stops here.")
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
        "driver_current_a": options.current_a, "checks": results}, indent=2) + "\n", encoding="utf-8")
    print(f"Saved to {options.save}")
    return 1 if stopped or counts["FAILED"] else 0


if __name__ == "__main__":
    sys.exit(main())
