# Viewer

Shows the arm, live, in your web browser: a 3D picture and the position of every joint. It is module S11 of the [modules](modules.md). It only reads from the arm and never moves it.

![The viewer with the arm inside the pegboard walls, and the joint positions beside it](images/viewer.png)

## Try it

After [installing the package](../software/README.md):

```
python -m open_robolab.viewer
```

Your browser opens and shows a simulated arm that moves all its joints. Drag to turn the view, right-drag to shift it and scroll to zoom. Press Ctrl+C in the terminal to stop.

- **No page opened?** Copy the address from the terminal into a browser.
- **With your own [settings file](settings.md):** `python -m open_robolab.viewer my_testbed.json`

## What it shows

- **The arm where it says it is,** from the same [robot interface](robot-interface.md) for every arm, simulated or real. Pictures are sent 60 times a second, numbers 10 times.
- **A pale arm and no numbers** when the joint positions aren't known, such as before homing or after a fault. The reason is above the table.
- **"Stopped"** when the connection to the arm has ended. If the whole program ends, the panel turns gray, with red dots at the top.
- **The pegboard** in the size from the [testbed settings](settings.md), drawn without its holes. The walls, brace, lamp, base plate, task area and gripper come from the [simulated scene](simulated-scene.md), so the gripper's shape is provisional.

It calculates no physics. The arm in the example passes through objects, and nothing falls.

## Use it in your code

Add one line around your control loop. The loop itself doesn't change.

```python
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.no_physics import NoPhysicsArm
from open_robolab.viewer import Viewer

settings = load_settings()
with NoPhysicsArm(settings.arm_description()) as arm, Viewer(arm, settings) as viewer:
    print("Open", viewer.url)
    start = make_ready(arm)
    while arm.next_state().time_s - start.time_s < 30:
        pass  # send commands here
```

**To show objects,** pass `get_objects`, a function that returns where they are. It is called for every picture, from the viewer's own thread, so it must not read data that another thread is changing.

```python
def get_objects():  # body name in the scene: position in m, and direction as a quaternion w, x, y, z
    return {"green_block": ((0.22, 0.10, 0.02), (1, 0, 0, 0))}

Viewer(arm, settings, get_objects=get_objects)
```

Objects that the function leaves out aren't shown. Without the function there are none, because the viewer can't know where they are.

**For steering,** pass `for_steering=True`. The picture is then taken from closer above the arm's base instead of from outside the open front, so nothing is mirrored. An orange line from the grasp point down to the desk shows what the gripper is above, which is hard to judge in a flat picture.

## Good to know

- **It is a web page from your own computer.** It works without internet, and other computers can't open it.
- **Why the browser:** the same command works on every system with a browser. The page is drawn by [viser](https://pypi.org/project/viser/), a Python library for 3D views.
- **It draws boxes and cylinders only,** like the present models. Another gripper with other shapes gives an error that names the shape.
- **It has six joints built in,** from the arm's model. A 7th joint needs a new model first.

## How it was checked

On 2026-12-25, on one Linux computer without a graphics card:

- **Position:** in 10 random poses the grasp point matched the [kinematics](../software/open_robolab/kinematics.py) within 0.001 mm.
- **Read-only:** the tests use an arm that has no way to be moved.
- **In a real browser (Chromium):** the picture and numbers followed the arm, with about 60 updates a second received. Nothing was loaded from the internet.
- **Load:** the example, with the simulated arm, used about 15% of one processor core and 90 MB of memory, without the browser.

It also starts on [Windows](../software/README.md#where-it-was-tested), where no browser was opened.

**Not tested:** a browser on Windows, a laptop, other browsers, or a real arm.
