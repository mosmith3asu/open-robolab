"""Lift an object off the simulated desk with a fixed sequence of moves.

    python software/scripts/lift_object.py               # the red block
    python software/scripts/lift_object.py weight        # the full 0.75 kg payload
    python software/scripts/lift_object.py --view        # watch it (on a Mac, start it with mjpython)

It writes joint targets straight to the MuJoCo model, 200 times per second, and
reads the object's position from the simulation. It is a check of the scene, not
an example of how to control the arm: demos go through the robot interface.
Run it from the repository, because it reads the files in hardware/.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "software"))
from open_robolab.kinematics import Kinematics, load_layout  # noqa: E402
from open_robolab.sim.scene import load_scene  # noqa: E402

OBJECTS = ("red_block", "blue_cylinder", "weight")
COMMAND_PERIOD_S = 0.005
TOP_SPEED_M_S = 0.25     # of the grasp point, from docs/spec.md
APPROACH_HEIGHT_M = 0.120  # grasp point above the desk while moving over the objects
LIFT_M = 0.100
GRIP_TIME_S = 1.2        # the fingers need up to 0.8 s to close
HOLD_TIME_S = 2.0


def smooth(t):
    """0 to 1 with no jump in speed or acceleration. The top speed is 1.875 times the average."""
    return t**3 * (10 - 15 * t + 6 * t * t)


def tool_down(yaw):
    """Quaternion (w, x, y, z) with the tool straight down and the fingers moving along `yaw` + 90 degrees."""
    return np.array([0.0, -math.sin(yaw / 2), math.cos(yaw / 2), 0.0])


class Lift:
    """One lift. `on_step` is called with the model and data after each command period."""

    def __init__(self, model, data, on_step=None):
        self.model, self.data, self.on_step = model, data, on_step
        desk = json.loads((REPO / "hardware/desk-layout/desk_layout.json").read_text(encoding="utf-8"))
        self.arm = Kinematics(load_layout(), desk["working_limits_rad"])
        self.steps = round(COMMAND_PERIOD_S / model.opt.timestep)
        self.target = data.ctrl[:6].copy()
        self.peak_torque_nm = np.zeros(6)

    def command(self, q):
        # Spread over the physics steps. A jump to the new target would make the stiff joints jerk.
        before, self.target = self.target, q
        for k in range(1, self.steps + 1):
            self.data.ctrl[:6] = before + (q - before) * k / self.steps
            mujoco.mj_step(self.model, self.data)
            self.peak_torque_nm = np.maximum(self.peak_torque_nm, np.abs(self.data.actuator_force[:6]))
        if self.on_step:
            self.on_step(self.model, self.data)

    def wait(self, seconds):
        for _ in range(round(seconds / COMMAND_PERIOD_S)):
            self.command(self.target)

    def follow(self, path, length_m, speed_m_s):
        """Follow path(0 to 1), a function giving joint angles, keeping its top speed below speed_m_s."""
        count = math.ceil(1.875 * length_m / speed_m_s / COMMAND_PERIOD_S)
        for k in range(1, count + 1):
            self.command(path(smooth(k / count)))

    def solve(self, position, yaw):
        """Joint angles for the tool straight down, turned by `yaw` or half a turn more."""
        found = [self.arm.inverse(position, tool_down(yaw + turn), near=self.target) for turn in (0.0, math.pi)]
        found = [q for q in found if q is not None]
        if not found:
            raise ValueError(f"the arm can't reach {np.round(position, 3)} m with the tool straight down")
        return min(found, key=lambda q: np.abs(q - self.target).max())

    def move_over(self, position, yaw):
        start, end = self.target, self.solve(position, yaw)
        points = self.arm.points(np.linspace(start, end, 50))[0]["grasp"]
        length = np.linalg.norm(np.diff(points, axis=0), axis=1).sum()
        self.follow(lambda s: start + s * (end - start), length, TOP_SPEED_M_S)

    def move_straight(self, position, yaw):
        start = self.arm.points(self.target)[0]["grasp"]
        self.follow(lambda s: self.solve(start + s * (position - start), yaw),
                    np.linalg.norm(position - start), TOP_SPEED_M_S / 2)

    def run(self, name):
        """Lift the object. Returns how far it rose (m), and how far it slipped in the fingers while held (m)."""
        body = self.data.body(name)
        self.wait(0.2)
        self.peak_torque_nm[:] = 0  # leave out the jolt when the simulation starts
        start = body.xpos.copy()
        side = body.xmat.reshape(3, 3)[:, 0]
        yaw = math.atan2(side[1], side[0])
        above = np.array([start[0], start[1], APPROACH_HEIGHT_M])
        grasp = start  # the object's middle

        self.move_over(above, yaw)
        self.move_straight(grasp, yaw)
        self.wait(0.2)
        self.data.actuator("gripper").ctrl[0] = 0.0
        self.wait(GRIP_TIME_S)
        self.move_straight(grasp + [0, 0, LIFT_M], yaw)
        self.wait(0.2)
        held = self.in_gripper(name)
        self.wait(HOLD_TIME_S)
        return body.xpos[2] - start[2], np.linalg.norm(self.in_gripper(name) - held)

    def in_gripper(self, name):
        grasp = self.data.site("grasp")
        return grasp.xmat.reshape(3, 3).T @ (self.data.body(name).xpos - grasp.xpos)


def touching(model, data, name):
    """Names of everything that touches an object."""
    pairs = [{model.geom(g).name for g in contact.geom} for contact in data.contact]
    return set().union(*(p - {name} for p in pairs if name in p))


def main():
    parser = argparse.ArgumentParser(description="Lift an object off the simulated desk.")
    parser.add_argument("object", nargs="?", choices=OBJECTS, default=OBJECTS[0])
    parser.add_argument("--view", action="store_true", help="show it in a window, in real time")
    args = parser.parse_args()
    model, data = load_scene()

    if args.view:
        import mujoco.viewer

        with mujoco.viewer.launch_passive(model, data) as viewer:
            began = time.perf_counter()

            def show(_, data):
                viewer.sync()
                time.sleep(max(0.0, data.time - (time.perf_counter() - began)))

            lift = Lift(model, data, show)
            rise, slip = lift.run(args.object)
    else:
        lift = Lift(model, data)
        rise, slip = lift.run(args.object)

    lifted = rise > 0.9 * LIFT_M and touching(model, data, args.object) == {"left_pad", "right_pad"}
    print(f"{'Lifted' if lifted else 'FAILED to lift'} the {args.object}: up {rise * 1000:.0f} mm, "
          f"slipped {slip * 1000:.2f} mm in {HOLD_TIME_S:.0f} s of holding")
    share = lift.peak_torque_nm / model.actuator_forcerange[:6, 1]
    print("Largest torque, as a share of each joint's low-speed limit: "
          + ", ".join(f"J{i + 1} {s:.0%}" for i, s in enumerate(share)))
    return 0 if lifted else 1


if __name__ == "__main__":
    sys.exit(main())
