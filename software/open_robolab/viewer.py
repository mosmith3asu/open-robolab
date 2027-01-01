"""The lightweight viewer (module S11): shows an arm and its joint positions, live, in the web browser.

    with NoPhysicsArm(settings.arm_description()) as arm, Viewer(arm, settings) as viewer:
        print(viewer.url)
        ...  # your control loop, unchanged

It only reads from the arm, in its own thread, and never moves it. It calculates no physics. The
page comes from this computer and works without internet. Explained in docs/viewer.md. To try it,
run `python -m open_robolab.viewer`. Units are SI and radians.
"""

import argparse
import math
import sys
import threading
import time
import webbrowser

import mujoco
import numpy as np
import viser

from open_robolab.robot import JointCommand, RobotArm, RobotError, make_ready
from open_robolab.settings import Settings, SettingsError, load_settings
from open_robolab.sim.no_physics import NoPhysicsArm
from open_robolab.sim.scene import DESK, GRIPPER, load_scene

VIEW_RATE_HZ = 60.0
READINGS_RATE_HZ = 10.0  # faster numbers can't be read
AIM_COLOR = (255, 120, 0)
AIM_RADIUS_M = 0.008
GUESSED_OPACITY = 0.3  # for an arm whose joint angles aren't known
DESK_THICKNESS_M = 0.02  # only for looks
DESK_COLOR = (128, 92, 61)
# Where the picture is taken from and what it looks at, in the arm's base frame
# Through the open front of the enclosure, under the brace
FRONT_VIEW = (-0.85, -0.55, 0.62), (0.15, -0.02, 0.20)
OPERATOR_VIEW = (-0.16, -0.40, 0.48), (0.24, 0.0, 0.05)
# The example's sweep. Each joint has its own pace, so that they can be told apart
EXAMPLE_MIDDLE_RAD = np.array([0.0, 0.1, 1.4, 0.0, 1.0, 0.0])
EXAMPLE_REACH_RAD = np.array([0.7, 0.3, 0.4, 0.8, 0.5, 1.2])
EXAMPLE_PACE_RAD_S = np.array([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])


class Viewer:
    """Shows `arm` until it is closed.

    get_objects: a function that returns where the scene's objects are now, as
        {body name: (position_m, quaternion)}, in the arm's base frame and with
        quaternions as w, x, y, z. The viewer's thread calls it for every
        picture. Objects that it leaves out aren't shown.
    for_steering: look from the operator's side, so that left on the desk is left in the picture, and mark the
        spot on the desk below the grasp point, because a flat picture doesn't show how far away things are.
    desk: MuJoCo file of the desk and objects, the same as the arm's.
    port: the first one to try. `url` has the one in use.
    """

    def __init__(self, arm: RobotArm, settings: Settings, get_objects=None, for_steering: bool = False, port: int = 8080,
                 desk=DESK):
        self._arm, self._get_objects = arm, get_objects or dict
        # MuJoCo only places the shapes here: nothing calls its physics step
        self._has_gripper = arm.description.max_finger_opening_m > 0
        self._model, self._data = load_scene(gripper=GRIPPER if self._has_gripper else None, desk=desk)
        self._shown_groups = mujoco.MjvOption().geomgroup  # as MuJoCo's own viewer shows at first
        self._joint_places = [self._model.joint(name).qposadr[0] for name in arm.description.joint_names]

        # 127.0.0.1 keeps the page private to this computer
        self._server = viser.ViserServer(host="127.0.0.1", port=port, label="Open RoboLab", verbose=False)
        self.url = f"http://127.0.0.1:{self._server.get_port()}"
        self._links, self._objects = {}, {}  # frames to move, by body number and by object name
        self._arm_shapes = []
        self._server.initial_camera.position, self._server.initial_camera.look_at = (
            OPERATOR_VIEW if for_steering else FRONT_VIEW)
        self._add_scene(settings)
        self._aim = self._add_aim() if for_steering else None
        self._add_readings()

        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="viewer", daemon=True)
        self._thread.start()

    def close(self) -> None:
        """Stop showing the arm. The arm itself isn't touched."""
        self._stop.set()
        self._thread.join()
        self._server.stop()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _add_scene(self, settings):
        scene = self._server.scene
        scene.set_up_direction("+z")

        low, high = np.array(settings.desk_min_m), np.array(settings.desk_max_m)
        scene.add_box("/desk", DESK_COLOR, (*(high - low), DESK_THICKNESS_M),
                      position=(*(low + high) / 2, -DESK_THICKNESS_M / 2))
        for number in range(1, self._model.nbody):
            frame = scene.add_frame(self._place(number), show_axes=False)
            if self._is_object(number):
                frame.visible = False
                self._objects[self._model.body(number).name] = frame
            else:
                self._links[number] = frame
        for number in range(self._model.ngeom):
            geom = self._model.geom(number)
            if geom.name in ("desk", "floor"):  # the desk above has the size from the settings
                continue
            if not self._shown_groups[geom.group[0]]:  # simple shapes for touching, inside the real ones
                continue
            shape = self._add_shape(geom)
            if geom.bodyid[0] in self._links:
                self._arm_shapes.append(shape)

    def _is_object(self, body):
        joint = self._model.body_jntadr[body]
        return joint >= 0 and self._model.jnt_type[joint] == mujoco.mjtJoint.mjJNT_FREE

    def _place(self, body):
        return f"/scene/{self._model.body(body).name}"

    def _add_shape(self, geom):
        scene, size = self._server.scene, geom.size
        name = f"{self._place(geom.bodyid[0])}/{geom.name or geom.id}"
        look = dict(color=tuple(round(255 * part) for part in geom.rgba[:3].tolist()),
                    position=geom.pos, wxyz=geom.quat)
        kind = geom.type[0]
        if kind == mujoco.mjtGeom.mjGEOM_CYLINDER:
            return scene.add_cylinder(name, radius=size[0], height=2 * size[1], **look)
        if kind == mujoco.mjtGeom.mjGEOM_BOX:
            return scene.add_box(name, dimensions=tuple(2 * size), **look)
        if kind == mujoco.mjtGeom.mjGEOM_MESH:
            points, corners = self._mesh(geom.dataid[0])
            return scene.add_mesh_simple(name, points, corners, flat_shading=True, **look)
        raise ValueError(f"the viewer can only draw boxes, cylinders and meshes, not {name}")

    def _mesh(self, number):
        """Its points in m, and the three points of each triangle."""
        model = self._model
        first, count = model.mesh_vertadr[number], model.mesh_vertnum[number]
        face, faces = model.mesh_faceadr[number], model.mesh_facenum[number]
        return model.mesh_vert[first:first + count], model.mesh_face[face:face + faces]

    def _add_aim(self):
        """A line from the grasp point straight down, and the spot where it meets the desk."""
        line = self._server.scene.add_line_segments("/aim/line", np.zeros((1, 2, 3)), AIM_COLOR,
                                                     thickness=2.5, thickness_units="screen")
        spot = self._server.scene.add_cylinder("/aim/spot", radius=AIM_RADIUS_M, height=0.001, color=AIM_COLOR)
        return line, spot

    def _add_readings(self):
        gui = self._server.gui
        gui.configure_theme(show_logo=False, show_share_button=False)
        self._readings = gui.add_markdown("Waiting for the arm")

    def _run(self):
        """Read and draw until closed. Drawing always uses the newest reading, so it can't fall behind."""
        next_readings_s = 0.0
        while not self._stop.is_set():
            started_s = time.monotonic()
            try:
                state, status = self._arm.latest_state(), self._arm.status()
                self._draw(state, self._get_objects())
            except Exception as error:
                # Never leave an old picture looking like a live one
                self._readings.content = f"**Stopped:** {error}"
                self._show_as_known(False)
                if isinstance(error, RobotError):  # such as a closed connection
                    return
                raise
            if started_s >= next_readings_s:
                self._readings.content = readings_text(self._arm.description, state, status)
                next_readings_s = started_s + 1 / READINGS_RATE_HZ
            time.sleep(max(0.0, started_s + 1 / VIEW_RATE_HZ - time.monotonic()))

    def _draw(self, state, objects):
        self._data.qpos[self._joint_places] = state.position_rad
        if self._has_gripper:
            for finger in ("left_finger", "right_finger"):
                self._data.joint(finger).qpos[0] = state.finger_opening_m / 2
        mujoco.mj_kinematics(self._model, self._data)
        with self._server.atomic():  # everything moves in the same picture
            for number, frame in self._links.items():
                frame.position, frame.wxyz = self._data.xpos[number], self._data.xquat[number]
            for name, (position_m, quaternion) in objects.items():
                self._objects[name].position, self._objects[name].wxyz = position_m, quaternion
            for name, frame in self._objects.items():
                if frame.visible != (name in objects):
                    frame.visible = name in objects
            if self._aim:
                line, spot = self._aim
                grasp = self._data.site("grasp").xpos
                below = np.array([grasp[0], grasp[1], 0.0])
                line.points = np.array([[grasp, below]], dtype=np.float32)
                spot.position = below
            self._show_as_known(state.position_known)

    def _show_as_known(self, known):
        opacity = None if known else GUESSED_OPACITY
        for shape in self._arm_shapes:
            if shape.opacity != opacity:
                shape.opacity = opacity


def readings_text(description, state, status):
    """The numbers beside the picture, as Markdown."""
    lines = [f"**Arm:** {status.state.value}" + (f". {status.reason}" if status.reason else "")]
    if not state.position_known:
        lines.append("Joint positions are **not known**. The pale arm is only a guess.")
    rows = ["| Joint | rad | degrees |", "|---|--:|--:|"]
    for name, position in zip(description.joint_names, state.position_rad):
        rows.append(f"| {name} | {position:.3f} | {math.degrees(position):.1f} |" if state.position_known
                    else f"| {name} | - | - |")
    lines.append("\n".join(rows))
    if description.max_finger_opening_m > 0:
        source = "" if state.finger_opening_measured else " (commanded, not measured)"
        lines.append(f"**Gripper opening:** {1000 * state.finger_opening_m:.0f} mm{source}")
    return "\n\n".join(lines)


def example_target_rad(description, time_s):
    """A slow, endless sweep of all joints, clear of the desk, inside the limits in force."""
    target = EXAMPLE_MIDDLE_RAD + EXAMPLE_REACH_RAD * np.sin(EXAMPLE_PACE_RAD_S * time_s)
    return np.clip(target, description.min_position_rad, description.max_position_rad)


def main(arguments=None):
    """Show a simulated arm, without physics, that moves all its joints."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.viewer", description=main.__doc__)
    parser.add_argument("settings", nargs="?", help="your settings file, if you have one")
    parser.add_argument("--no-browser", action="store_true", help="only print the address")
    parser.add_argument("--seconds", type=float, default=math.inf, help="stop after this time")
    options = parser.parse_args(arguments)
    try:
        settings = load_settings(options.settings)
    except (SettingsError, OSError) as error:
        return str(error)

    description = settings.arm_description()
    with (NoPhysicsArm(description, start_rad=example_target_rad(description, 0.0)) as arm,
          Viewer(arm, settings) as viewer):
        print(f"The viewer is at {viewer.url}. Press Ctrl+C here to stop.", flush=True)
        if not options.no_browser:
            webbrowser.open(viewer.url)
        try:
            state = start = make_ready(arm)
            while state.time_s - start.time_s < options.seconds:
                time_s = state.time_s - start.time_s
                opening_m = description.max_finger_opening_m * (1 - math.cos(time_s)) / 2
                arm.send_command(JointCommand(state.time_s, example_target_rad(description, time_s),
                                              np.zeros(description.joint_count), opening_m))
                state = arm.next_state()
        except KeyboardInterrupt:
            print("Stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
