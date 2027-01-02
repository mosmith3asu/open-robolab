# VLA tasks

What the [VLA](glossary.md) learns to do: two typed commands, numbered scenes, and two camera pictures. A person records demonstrations of these tasks in the simulation, and the model is tuned on them.

![Four moments of scene 5, as the scene camera and the wrist camera see them](images/vla-tasks.png)

*Scene 5, "put the blue cylinder on the yellow square": start, grasp, carry, done. Top: scene camera. Bottom: wrist camera. These are the pictures that the model gets.*

## Result

- **Two commands in the same scene:** "put the green block on the yellow square" and "put the blue cylinder on the yellow square". Both objects are always there, so the model has to use the words.
- **Every scene has a number,** and the number always gives the same scene, on every computer. A reset puts everything back exactly, to the last digit.
- **The arm can do them.** With exact positions and no person or model involved, a script finished all 140 scenes tried: 0 to 99 and 1000 to 1039.

A person has recorded all 48 scenes, and a [model trained on them](vla-training.md#result) did both tasks in four test scenes. That was with the first arm and a red block. The recordings were [used again](redraw.md) for the present arm.

## Try and record

After [installing the package](../software/README.md#install):

```
python -m open_robolab.teleoperation --vla-tasks
```

It is the [teleoperation demo](teleoperation.md) with these scenes. The window shows the command and what is still missing. To record, which needs [a larger install](recording.md#install):

```
python -m open_robolab.teleoperation --vla-tasks --record
```

1. Press Enter. The scene is reset and the recording starts.
2. Do what the window says. Go straight for it, because the model copies detours too.
3. When it says *Done*, move the gripper up and press Enter again. The recording is saved and the next scene appears.
4. If something went wrong, press Delete, then Enter to try the same scene again.

- **Only finished tasks are saved.** Before *Done*, Enter doesn't save.
- **Stop whenever you like.** The next start with the same folder goes on with the next scene. Recordings go to `recordings/vla-tasks`, or to the folder you name after `--record`.
- **Check your recordings** with `python -m open_robolab.check_sessions`, first after four scenes. It says which to [record again](session-check.md).
- **Record 48 scenes to begin with,** 12 of each kind below. LeRobot [recommends about 50][smolvla] as a starting point for [SmolVLA](vla-model.md), the VLA chosen here, and found 25 too few. Two commands may need more.
- **`--scene 7`** starts with scene 7. Without `--record`, a reset after *Done* leads to the next scene.

[smolvla]: https://huggingface.co/docs/lerobot/smolvla

## Scenes

| Item | Size (mm) | Where, x and y (mm) |
|---|---|---|
| Green block | 50 × 50 × 40 | x 180 to 260, y 90 to 120 on one side, turned up to 10° |
| Blue cylinder | 50 across, 60 high | The same on the other side |
| Yellow square, flat | 76 × 76, a 3 inch sticky note | Always 220, 0 |

- **Any four scenes in a row are the four kinds:** each command, with its object left and right. So neither the color nor the side alone tells the model what to do.
- **The places are spread evenly,** not at random, so that few recordings cover the whole range.
- **Scenes from 1000 on are for testing.** The demo refuses to record them. They have the same kinds of places, but not the same ones.
- **The square is something you have at home,** so the same scene can be set up for the real arm.
- **Not in these scenes:** the 0.5 kg weight and the green task area of the [usual scene](simulated-scene.md#desk-and-objects). The weight would be in the way, and a real desk has no green area.
- **The lighting, pegboard, walls and square never change.** A model trained only on these scenes will probably need new recordings for another desk or the real arm.

## When a task is done

All of these must be true:

- The middle of the right object is above the square.
- The object stands upright on the desk.
- The fingers are open by 60 mm or more. Both objects are 50 mm wide.
- The other object is within 10 mm of where it started.

## Camera pictures

Both pictures are 512 × 512, cut as squares from the 1080p pictures of the [two cameras](cameras.md) and then shrunk.

| Picture | Square cut from the 1920 × 1080 picture | Why |
|---|---|---|
| `scene` | 840 px, from x 575, y 52 | Holds the task area up to 100 mm high and the gripper in every working pose, with 28 px to spare |
| `wrist` | 1080 px, from x 420, y 0 | The full height, around the grasp point |

- **Why squares:** cutting away the rest makes the objects larger. A 40 mm object is at least 27 px across, or 12 px if a model shrinks the picture to 224 × 224.
- **At the start,** both objects and the square are visible in the scene picture. While the arm works, it hides some of them [at times](cameras.md#result).
- **The numbers for code** are under `model_pictures` in [`cameras.json`](../hardware/cameras/cameras.json). With real cameras, set the square again after mounting them, because a small turn of the camera shifts the picture.

## Use it in code

```python
from open_robolab.robot import make_ready
from open_robolab.settings import load_settings
from open_robolab.sim.physics import PhysicsArm
from open_robolab.sim.scene import TASK_DESK
from open_robolab.tasks import task_scene

scene = task_scene(1000)
with PhysicsArm(load_settings().arm_description(), desk=TASK_DESK) as arm:
    make_ready(arm)
    arm.place_objects(scene.poses())
    state = arm.reset_scene()
    print(scene.command)
    print(scene.missing(arm.object_poses(), state.finger_opening_m) or "done")
```

- **In a demo,** `Launcher(settings, first_scene=1000)` does this, and `demo.scene` is the present scene.
- **To add or change a task,** edit [`tasks.py`](../software/open_robolab/tasks.py). The shapes and colors are in [`build_scene.py`](../software/scripts/build_scene.py), which makes `task_desk.xml`. Changing the places changes every numbered scene, so do it before recording. Older recordings still play back, because each holds its objects' places.

## How it was checked

```
pytest software/tests/test_tasks.py
```

It passed on 2026-12-25 on Linux with Python 3.13 and MuJoCo 4.2.0. The tests cover:

- **Resets:** the complete physics state is the same each time a scene comes back, after other scenes and after the arm moved objects, and also with a new arm.
- **Doing the task:** 12 scenes with single moves, and one through the demo with key presses. The 140 scenes above were a longer run of the same script.
- **Recording and playback:** a recorded scene, saved with LeRobot and played back, ended with the block on the square again.
- **Pictures:** both squares show what the whole pictures show there, and the objects are visible at the start of 8 scenes.

Not tested: Windows.
