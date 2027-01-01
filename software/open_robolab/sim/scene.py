"""Put the arm, a gripper and the desk with its objects into one MuJoCo model.

    model, data = load_scene()              # everything
    model, data = load_scene(desk=False)    # the arm with its gripper
    model, data = load_scene(gripper=None)  # the arm and the desk
    model, data = load_scene(desk=TASK_DESK)  # everything for the VLA's tasks

In every case the arm's joints and actuators come first, in the order J1 to J6,
so qpos[:6] and ctrl[:6] are the arm. The gripper's actuator, "gripper", is
next. Its target is the opening between the pads, in meters. Explained in
docs/simulated-scene.md.

To look at the scene, run: python -m open_robolab.sim.scene
"""

import warnings
from contextlib import contextmanager
from pathlib import Path

import mujoco

SIM = Path(__file__).resolve().parent
ARM, GRIPPER, DESK = SIM / "arm.xml", SIM / "gripper.xml", SIM / "desk.xml"
TASK_DESK = SIM / "task_desk.xml"  # for the tasks in tasks.py

# Folded back with the task area in full view, from hardware/cameras/cameras.json.
PARK_POSE_RAD = (0.0, -0.175, 1.920, 0.0, 1.396, 0.0)


def build_spec(gripper=GRIPPER, desk=DESK):
    """The scene as an editable mujoco.MjSpec, for adding things before compiling.

    gripper: MuJoCo file of the gripper, or None. Its origin goes on the flange.
    desk: MuJoCo file of the surroundings, in the arm's base frame, or None/False.
    """
    spec = mujoco.MjSpec.from_file(str(ARM))
    if gripper:
        spec.attach(mujoco.MjSpec.from_file(str(gripper)), site="flange", prefix="")
    if desk:
        spec.attach(mujoco.MjSpec.from_file(str(desk)), frame=spec.worldbody.add_frame(), prefix="")
    # Room for pictures as large as the cameras'.
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1920, 1080
    spec.visual.headlight.ambient[:] = [0.35, 0.35, 0.35]  # so that shadows aren't black
    spec.visual.map.shadowscale = 0.9  # the part of the lamp's cone that has shadows. Its edge shows as speckles
    # Without these two, a held object slowly slides out of the fingers.
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 50
    # Without this, a standing cylinder touches the desk at one point and sinks in 2 mm.
    # Newer versions of MuJoCo, such as 4.2, always do it unless told not to.
    if hasattr(mujoco.mjtEnableBit, "mjENBL_MULTICCD"):
        spec.option.enableflags |= int(mujoco.mjtEnableBit.mjENBL_MULTICCD)
    return spec


@contextmanager
def without_name_warnings():
    """Hides a warning about names that doesn't matter here, while joining and compiling."""
    # Newer versions of MuJoCo warn that parts without a name prefix may not save
    # correctly, and also write that to a log file in the working folder.
    handler = mujoco.get_mju_user_warning()
    mujoco.set_mju_user_warning(lambda message: None)
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=".*empty prefix.*")
            yield
    finally:
        mujoco.set_mju_user_warning(handler)


def load_scene(gripper=GRIPPER, desk=DESK):
    """The compiled model, and its data with the arm parked and the gripper open."""
    with without_name_warnings():
        model = build_spec(gripper, desk).compile()
    data = mujoco.MjData(model)
    reset(model, data)
    return model, data


def reset(model, data):
    """Park the arm, open the gripper and put the objects back."""
    mujoco.mj_resetData(model, data)
    data.qpos[:6] = data.ctrl[:6] = PARK_POSE_RAD
    for name in ("left_finger", "right_finger"):
        if mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, name) >= 0:
            data.joint(name).qpos[0] = model.joint(name).range[1]
    if mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, "gripper") >= 0:
        data.actuator("gripper").ctrl[0] = model.actuator("gripper").ctrlrange[1]
    mujoco.mj_forward(model, data)


if __name__ == "__main__":
    import mujoco.viewer

    mujoco.viewer.launch(*load_scene())
