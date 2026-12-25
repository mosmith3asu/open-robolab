# Session check

Tells you which recorded demonstrations of the [VLA tasks](vla-tasks.md) are good enough to train on, why the others aren't, and which scenes to record again. The demo already refuses to save an unfinished task. This finds what it can't see, such as long pauses and detours. It is part of module S14 of the [modules](modules.md).

## Use it

```
python -m open_robolab.check_sessions recordings/vla-tasks
```

It needs the same [larger install](recording.md#install) as recording, and changes nothing. The output looks like this:

```
Session 0, scene 0: good (12 s, longest pause 0.6 s, way 1.1 x direct)
Session 1, scene 1: NOT GOOD (19 s, longest pause 4.3 s, way 1.3 x direct)
  - the arm stood still for 4.3 s at the start

1 of 2 sessions are good. 1 of the 48 scenes have a good one.
Record again: scene 1. For each one, start this and close the window after saving:
  python -m open_robolab.teleoperation --vla-tasks --record "recordings/vla-tasks" --scene 1
Not recorded yet: scene 2 to 47. To go on:
  python -m open_robolab.teleoperation --vla-tasks --record "recordings/vla-tasks" --scene 2
Good sessions, for training: [0]
```

1. **Record four scenes and check them** before you record the rest, so that a habit doesn't spoil all of them.
2. **Record the refused scenes again.** You don't have to delete anything. The new session is added at the end, and training uses only the good ones.
3. **Go on with the command it shows.** After a repeat, the demo's own count is ahead of the scenes, so without `--scene` it would skip some.

If you want another number of scenes than 48, add `--scenes 20`. The program's exit code is 0 once all of them have a good session.

## What it refuses

| Problem | Limit | Why it matters |
|---|---|---|
| The arm and fingers stand still | 2 s at a time, or 40% of the session | The model learns to stand still. [OpenVLA's authors][openvla] saw a model freeze after training on demonstrations with motionless steps |
| Long way | 2 times the direct way | The model copies detours |
| Long session | 60 s | Slow, hesitant motion |
| More than one grasp, or none | 1 | The model learns to miss first |
| Object pushed along the desk | 30 mm | The task is to lift it. Closing the fingers moves an object by up to 15 mm |
| Object dropped or fallen | 15 mm above the desk | It can tip over on another try |
| Gripper still at the object at the end | 50 mm between them | The model doesn't learn to let go and leave |
| Task not done, or a scene from 1000 on | | Test scenes must stay unseen |
| Jumps or values that aren't numbers | 2 times the fastest joint's speed | The computer paused, or the file is damaged |
| Pictures unreadable, of a single color, or never changing | | The model learns from the pictures |

- **The limits are chosen, not measured.** No model was trained on sessions near them. They are at the top of [`check_sessions.py`](../software/open_robolab/check_sessions.py), to change once training shows what matters.
- **The direct way** goes along one axis at a time, as the keyboard does, and lifts the object by 50 mm.
- **Pictures can have any size, and cameras any name.** It looks at five moments per session, so a fault between them can go unnoticed.
- **Only the numbered scenes in the simulation** can be checked, because it needs to know where the objects were. Other sessions are refused as unknown. The real arm doesn't record that.
- **It doesn't judge** whether the object is hidden in the pictures, or whether the sessions are enough to train a model.

[openvla]: https://arxiv.org/abs/2406.09246

## Use it in code

```python
from open_robolab.check_sessions import check_folder

reports = check_folder("recordings/vla-tasks")
print([report.number for report in reports if report.good])
```

LeRobot's training takes such a list as its `dataset.episodes` setting.

## How it was checked

```
pytest software/tests/test_check_sessions.py
```

It passed on 2026-12-25 on Linux with Python 3.13, LeRobot 0.7.1 and MuJoCo 4.2.0.

- **Good sessions pass:** scenes 0 to 47, each done by a script with physics, and one steered through the demo by a program that presses keys. That one took 8.5 s, with a longest pause of 0.2 s.
- **Bad ones are refused for the right reason.** The simulated arm pushed, dropped, grasped twice, wandered or stayed on purpose. Pauses, jumps, slow motion, test scenes and broken pictures were made up from good sessions.
- **The whole way:** a session with the simulated cameras was recorded, saved with LeRobot, loaded and accepted.

Not tested: sessions recorded by a person, who will be slower than the script, Windows, and training on the result.
