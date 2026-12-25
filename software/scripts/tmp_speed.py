"""Temporary: which part of the demo slows the arm's loop on Windows."""
import contextlib, ctypes, math, os, platform, sys, time
os.environ["SDL_VIDEODRIVER"] = "dummy"
import numpy as np
from open_robolab.gamepad_input import GamepadInput
from open_robolab.motion_control import MotionControl
from open_robolab.motion_target import GripperVelocity
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm
from open_robolab import viewer as v

S = load_settings()
none = contextlib.nullcontext


def run(name, interval, window, view, hz=60.0, seconds=4.0):
    sys.setswitchinterval(interval)
    v.VIEW_RATE_HZ = hz
    times, busy = [], []
    with PhysicsArm(S.arm_description()) as arm, (v.Viewer(arm, S, arm.object_poses, for_steering=True) if view else none()):
        make_ready(arm)
        motion = MotionControl(arm, S)
        inner = motion._update

        def timed(state):
            t = time.perf_counter()
            result = inner(state)
            busy.append(time.perf_counter() - t)
            times.append(t)
            return result

        motion._update = timed
        reads = []
        with motion, (GamepadInput(0.08, 0.08) if window else none()) as operator:
            start = time.perf_counter()
            while (now := time.perf_counter()) < start + seconds:
                if operator:
                    operator.read()
                    reads.append(time.perf_counter() - now)
                motion.send(GripperVelocity(now, "x", (0, 0.05 * math.sin(3 * now), 0), (0, 0, 0), 0.08))
                time.sleep(0.02)
    gaps, busy = 1000 * np.diff(times), 1000 * np.array(busy)
    print(f"{name:34s} {(len(times) - 1) / (times[-1] - times[0]):6.1f}/s  gap max {gaps.max():6.1f} ms  "
          f"motion {np.median(busy):5.2f} / {np.percentile(busy, 99):6.2f} ms  "
          f"window {1000 * np.median(reads) if reads else 0:6.2f} / {1000 * max(reads, default=0):6.2f} ms", flush=True)


print(platform.platform(), platform.python_version(), os.cpu_count(), "threads")
for ms in (5, 1, 0.5):
    run(f"{ms} ms: motion only", ms / 1000, 0, 0)
run("0.5 ms: + window", 0.0005, 1, 0)
run("0.5 ms: + viewer", 0.0005, 0, 1)
for ms in (5, 2, 1, 0.5, 0.1):
    run(f"{ms} ms: all", ms / 1000, 1, 1)
run("0.5 ms: all, viewer 30 Hz", 0.0005, 1, 1, 30.0)
run("1 ms: all, viewer 30 Hz", 0.001, 1, 1, 30.0)
if sys.platform == "win32":
    ctypes.windll.winmm.timeBeginPeriod(1)
    for ms in (5, 2, 1, 0.5):
        run(f"{ms} ms: all, 1 ms system timer", ms / 1000, 1, 1)
