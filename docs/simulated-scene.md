# Simulated scene

The [simulated arm](physics-model.md) with a gripper, on the [pegboard](desk-layout.md), with three objects to pick up. It runs in [MuJoCo](https://mujoco.org). Sizes, forces and masses are estimates, and nothing has been compared with real hardware.

![The arm parked over the objects, and holding the 0.5 kg weight](images/simulated-scene.png)

*Left: the start. Right: the arm holding the 0.5 kg weight. The green area is the task area.*

## Result

- **The arm lifts all three objects by script,** including the full 0.5 kg payload, and holds them without dropping.
- **It also works from other places.** In 30 lifts from random places in the task area, with the object turned at random, none failed.
- **The motors have room to spare in this slow, smooth lift.** With the weight, the most used joint is the base, at 75% of its low-speed torque limit, and the shoulder uses 49%.

## Use it

After [installing the package](../software/README.md), run from the repository root:

```
python software/scripts/lift_object.py weight
python -m open_robolab.sim.scene
```

The first line lifts an object: `green_block` (the default), `blue_cylinder` or `weight`. Add `--view` to watch it. The second line opens the scene in MuJoCo's own viewer.

In your own code:

```python
from open_robolab.sim.scene import load_scene

model, data = load_scene()            # arm, gripper, desk and objects
model, data = load_scene(desk=None)   # arm and gripper only
model, data = load_scene(desk=TASK_DESK)  # the VLA's tasks. Import TASK_DESK too
data.actuator("gripper").ctrl[0] = 0  # close the fingers
```

- **The arm comes first.** `qpos[:6]` and `ctrl[:6]` are J1 to J6, whatever else is loaded.
- **To fit another gripper,** give `load_scene` the path of its MuJoCo file. The file's origin goes on the `flange` site, with z out of the tool. `lift_object.py` expects this gripper's names.

## Gripper

Two fingers that move together, driven by one servo. Its body and connector have the look of the [designed arm](physics-model.md), from the surfaces in [`meshes`](../hardware/gripper/meshes). The mechanism isn't designed yet, so these values are provisional. They are in [`gripper.json`](../hardware/gripper/gripper.json).

| Property | Value | Why |
|---|---|---|
| Widest opening | 80 mm | Fits the payload's 70 mm with 5 mm on each side, and is what the [wrist camera](cameras.md#wrist-camera) was checked for. A [similar printed gripper][gripper] opens 84 mm |
| Force of each finger | 20 N | Holds 0.5 kg with a margin of about 6 at this friction. The similar gripper lists up to 120 N |
| Speed of each finger | 50 mm/s | Closes fully in 0.8 s. The similar gripper lists 14 mm/s, so ours may turn out slower |
| Pad friction | 0.8 | Assumes rubber pads |
| Mass | 0.25 kg | The middle [estimate](joint-loads.md#masses) |

- **The `gripper` actuator's target is the opening in meters,** from 0 to 0.08. If an object is in the way, the fingers keep pushing with up to 20 N.
- **The fingers move along the tool's y axis,** so the wrist camera looks between them.
- **They end 8 mm past the grasp point.** The lowest grasp in the desk layout is 10 mm above the desk.
- **An object can reach 45 mm above the grasp point** before it touches the gripper's body.
- **The gripper's body hides the top quarter** of the wrist camera's picture. The fingertips and the object stay in view.
- **The wrist camera's view is in the model, its body isn't.** So nothing notices if the camera would hit something.

[gripper]: https://raw.githubusercontent.com/roboninecom/SO-ARM100-101-Parallel-Gripper/main/docs/specifications.md

## Desk and objects

The pegboard, its [three walls and brace](desk-layout.md#enclosure), the base plate and the task area come from the [desk layout](desk-layout.md). The leader arm, screen and emergency stop aren't in the scene.

- **The holes are only a picture.** Nothing falls into them or catches on them ([D-264](decisions.md)).
- **The walls and brace are solid,** so the arm and objects can hit them.
- **The lamp and the scene camera's mount are only drawn.** The arm can't reach them.

| Object | Size (mm) | Mass (kg) | Start x, y (mm) |
|---|---|---|---|
| `green_block` | 50 × 50 × 40 | 0.05 | 220, 100 |
| `blue_cylinder` | 50 across, 60 high | 0.06 | 220, −100 |
| `weight` | 70 across, 80 high | 0.5 | 250, 0 |

The [VLA's tasks](vla-tasks.md#scenes) use another desk file, `task_desk.xml`, with the two light objects and a yellow square.

The two light objects have tops large enough for the [tags](cameras.md#tags), and their masses are estimates for printed parts. The weight has the size of the [payload](joint-loads.md) used to size the motors, and the 0.5 kg that the arm is meant to carry.

## Things to know

- **The open fingers reach past the space assumed for the hand.** The [joint layout](joint-layout.md#how-it-was-checked) and desk layout checks assume a hand of 40 mm radius. The open fingers reach 50 mm to each side, and the gripper's body 55 mm. In about 4% of the random poses that those checks allow, the hand or gripper touches the base or the lower arm. The [collision check](collision-check.md#the-open-fingers) finds these.
- **Move the targets smoothly.** A joint pushes with its full torque at an error of 0.003 rad. Targets that jump 200 times per second drove the shoulder and elbow to their torque limits. Spreading each change over the two physics steps cut that to 37% or less.
- **Contact settings differ from MuJoCo's defaults.** With the defaults, a held object slowly slides out of the fingers, and a standing cylinder sinks 2 mm into the desk. `scene.py` sets both right.
- **The lift script reads object positions from the simulation.** A real arm would need the cameras for that.

## Rebuild and check

After a change to the gripper, desk, arm lengths or masses:

```
python software/scripts/build_scene.py
python software/scripts/build_settings.py
pytest software
```

The checks passed on 2027-01-01 on Linux, with MuJoCo 4.2.0. They cover:

- The files match the hardware data, and the arm is the same with and without the scene.
- Objects stay still on the desk, and the fingers move together at the set speed.
- The three lifts, the 30 random ones, and letting go again.
- A 4 kg object slips, so the grip isn't unlimited.
