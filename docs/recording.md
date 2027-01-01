# Recording sessions

Saves what the arm did as training data, and plays it back. It is module S12 of the [modules](modules.md). Sessions are saved in the format of [LeRobot](https://huggingface.co/docs/lerobot/lerobot-dataset-v3), dataset version 3.0, so its training programs can read them. So far only the simulated arm was recorded.

![A row of a session: the scene camera's and the wrist camera's picture](images/recorded-pictures.png)

*One moment as the recorder draws it: the scene camera and the wrist camera. A script moved the arm here.*

## Result

- **A saved session loads and replays.** After a recorded pick-up of a green block was played back, the block was within 1 mm of where it was after the recording.
- **Recording doesn't slow the arm.** It kept 200 updates per second, also with earlier sessions waiting to be saved. This was on a cloud computer. No laptop was timed.
- **Sessions hold everything the [VLA](glossary.md) needs:** readings, commands, both cameras' pictures and the task in words.

- **Sessions can be used again** after the arm, the objects or the desk changed. See [reusing recorded sessions](redraw.md).

## Install

Recording and playback need LeRobot, which is large, so it is an extra. From the repository root:

```
pip install -e "software[record]"
```

- **Python 3.12, 3.13 or 3.14.** LeRobot 0.7 doesn't support 3.11, and one of its parts has no ready-made package for 3.15.
- **Space:** about 6 GB on Linux, because PyTorch brings its files for NVIDIA graphics cards. PyTorch's package for Windows is much smaller.

The rest of the software works without it.

## Record

The [teleoperation demo](teleoperation.md#record) records with a button. To build recording into your own program, start from this. It records what you do with the keyboard or a gamepad. Close the controls window to end and save the session.

```python
import time

from open_robolab.gamepad_input import GamepadInput
from open_robolab.motion_control import MotionControl
from open_robolab.recorder import Recorder
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.cameras import SimulatedCameras
from open_robolab.sim.physics import PhysicsArm
from open_robolab.viewer import Viewer

settings = load_settings()
with PhysicsArm(settings.arm_description()) as arm, Viewer(arm, settings, arm.object_poses) as viewer:
    make_ready(arm)
    with (MotionControl(arm, settings) as motion,
          Recorder("recordings/blocks", motion, settings, SimulatedCameras(arm), arm.object_poses) as recorder,
          GamepadInput(settings.max_finger_opening_m, settings.max_finger_opening_m) as operator):
        print("Watch at", viewer.url)
        motion.reset(arm.reset_scene)
        recorder.begin("pick up the green block")
        while not operator.closed:
            motion.send(operator.read())
            time.sleep(0.02)
        recorder.keep()
        print("Saving")
```

- **`begin(task)`** starts a session. Say in words what is being done, because the VLA learns from that text.
- **`keep()`** ends and saves it, **`drop()`** ends and forgets it. Neither makes you wait.
- **Reset the scene before `begin`,** or a replay starts with the objects in other places.
- **`interruption`** says why a session stopped growing by itself: the arm stopped following commands, the scene was reset, or the computer paused for more than 0.1 s. The part before can still be kept.
- **`waiting`** is the number of sessions still to be saved, and **`failure`** says if saving went wrong. The end of the `with` block waits until all are saved.
- **If the program is stopped while it saves,** a second program goes on in the background until every kept session is saved. Until then, new recordings and the [session check](session-check.md) refuse the folder.
- **Using the same folder again** adds sessions. It is refused if the cameras or the [testbed settings](settings.md) differ, so that a folder never mixes them.
- **Without pictures,** leave out the cameras.
- **Without objects,** as with a real arm, leave out `arm.object_poses`.

## Play back

```
python -m open_robolab.playback recordings/blocks
```

This plays all sessions on the simulated arm and shows them in the browser. Add `--session 0` for only the first, or `--session -1` for the last. In your own code, use `load_session` and `play` from [`playback.py`](../software/open_robolab/playback.py).

- **The arm first moves to where the session starts,** then repeats its commands through [motion control](motion-control.md), so all limits hold.
- **It follows about 0.1 s late** at full speed, like any steered target.
- **It isn't an exact copy.** In a session with a pick-up, every recorded point was within 1.3 mm of the replayed path. A grasp that only just worked may fail.

## What is in a session

30 rows per second, evenly spaced. Each row holds:

| Column | Content | Units |
|---|---|---|
| `observation.state` | Where the arm was: 6 joint angles and the finger opening | rad, m |
| `action` | Where it was told to be one row later, in the same form | rad, m |
| `observation.images.scene`, `.wrist` | The cameras' pictures, 512 × 512, saved as video | |
| `task` | What is being done, in words | |
| `object_poses` | Where each object was: position, and turn as a quaternion. Simulation only | m |
| `joint_velocity`, `command_velocity` | Speeds belonging to the state and the action | rad/s |
| `finger_opening_measured` | False if the opening is only the last commanded one | |

- **The action is one row ahead on purpose.** Commands go out 200 times a second and are only a few milliseconds ahead of the arm. The command of the same moment would teach a model to stay where it is.
- **A gripped object shows in the difference:** the fingers are told to close, but their opening stays at the object's width.
- **`object_poses` isn't for the model,** which has to find the objects in the pictures. Playback uses the first row to put the objects back, and the last row shows how the task ended.
- **LeRobot treats only `observation.…` and `action` as inputs and outputs of a model.** The speeds are extra.
- **The testbed settings are saved too,** in `meta/open_robolab.json`.
- **Nothing is uploaded.** The files stay in the folder.

## Cameras

The simulated cameras sit where the [camera plan](cameras.md) puts them, with the same angle of view. They come from [`cameras.json`](../hardware/cameras/cameras.json) through [`build_scene.py`](../software/scripts/build_scene.py). Each picture is a square cut from the real camera's view and shrunk to 512 × 512, as set for the [VLA's tasks](vla-tasks.md#camera-pictures).

- **Pictures are drawn after the session,** from notes of where everything was. Drawing takes too long for the arm's loop.
- **Saving takes longer than recording on a computer without a graphics card:** about four times as long as the session, on the cloud computer. It waits while another session is recorded. Between sessions it runs, and there the arm's loop dropped to about 190 updates per second.
- **Real cameras** can be added as an object with the same four names as `SimulatedCameras`, whose `capture()` returns finished pictures. This was tested with made-up pictures. They stay in memory until the session is saved, about 47 MB per second for two real cameras at 512 × 512 and 30 pictures per second.

## How it was checked

```
pytest software/tests/test_recorder.py
```

It passed on 2026-12-25 on Linux, with Python 3.13, LeRobot 0.7.1 and MuJoCo 4.2.0. It also passed on GitHub's Windows machine with Python 3.13, except that **drawing the simulated cameras' pictures was not tested on Windows,** because that machine can't draw. Saving and loading other pictures worked there. Without LeRobot, the tests that need it are skipped.

- **The rows** match the readings and commands of the arm's loop, at the right times.
- **LeRobot itself** opened the folder, and each picture belonged to its row.
- **The whole way,** with physics and both cameras: pick up the block, save, load, reset, play back. This also worked with the network switched off.
- **Speed,** in real time over 12 s each: 200.0 updates per second without the recorder, while recording, and while recording with a session waiting to be saved. The recorder took 0.004 ms of the 5 ms per update typically, and 0.13 ms at most.

What this leaves out: a real gamepad, real cameras, sessions longer than 12 s, and training a model on the result.
