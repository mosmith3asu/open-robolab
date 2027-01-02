# VLA steadiness

The first [tuned VLA](vla-training.md#result) trembled and sometimes closed the fingers beside the object. This page describes four changes against that, a test that measures whether they help, and a program that shows the old and the new model side by side. It is part of module S14 of the [modules](modules.md), and the first change is part of S13.

## Result

**On the present arm, the model with all four changes finished every scene, and its jitter is a fifth lower.** Measured on 2027-01-01 in simulation, with the [designed arm](physics-model.md) in the pegboard enclosure, in all 40 unseen scenes, 1000 to 1039:

| Measure | A person's 48 recordings | The same, with joined answers | Automatic demonstrations, with all four changes |
|---|---|---|---|
| Tasks finished | 35 of 40 | 38 of 40 | 40 of 40 |
| Missed grasps | 8 of 44 | 6 of 44 | 0 of 40 |
| Jitter | 35.4 m/s³ | 35.9 m/s³ | 28.1 m/s³ |
| Time per finished task | 9.9 s | 9.7 s | 5.7 s |

- **Jitter** fell by 20%, and was lower in 38 of the 40 scenes. It is still far from the 3.8 m/s³ of a smooth automatic demonstration.
- **Joined answers alone** didn't reduce the jitter.
- **The tasks finished** may still differ by chance: 5 scenes speak for the new model and none against it (p = 0.06). 40 of 40 means a true rate of probably 91% or more.
- **Wrong object:** in 2 of 40 scenes, the model from a person's recordings picked up the block when it was told to move the cylinder, with and without joined answers. The test counts this as a missed grasp. The new model never did it.
- **The training data differ too,** so this compares [two whole recipes](vla-training.md#two-sets-of-training-data), not single changes.

![The model from a person's recordings on the left and the one with all four changes on the right, in the same two scenes](images/vla-side-by-side.gif)

*Left: trained on a person's recordings. Right: with all four changes. Scene 1021 was picked because the left model failed in it: it takes the block instead of the cylinder. Scene 1006 was picked because its jitter is typical. The view is from the scene camera's place, but wider.*

The model on the right is the one we use for now.

### With the first arm

The same comparison was made on 2026-12-30 with the [first arm](redraw.md#the-first-arm), a red block and no walls:

| Measure | First tuned model | With joined answers | New training, with all four changes |
|---|---|---|---|
| Tasks finished | 37 of 40 | 37 of 40 | 38 of 40 |
| Missed grasps | 5 of 45 | 6 of 46 | 2 of 40 |
| Jitter | 35.7 m/s³ | 35.6 m/s³ | 28.2 m/s³ |
| Time per finished task | 9.9 s | 9.6 s | 5.7 s |

- **Jitter** fell by about a fifth. It is still far from the 3.8 m/s³ of a smooth automatic demonstration.
- **Joined answers alone** changed almost nothing.
- **The tasks finished** differ by one, which is within chance.
- **Missed grasps** fell from 5 to 2, both in scene 1012. These are too few to be sure.
- **Two scenes failed,** 1012 and 1021. [What still goes wrong](#what-still-goes-wrong) shows why.

A third training with more corrections [didn't improve it](#what-still-goes-wrong).

**Don't compare the two tables as if only the training had changed.** The arm, the camera's place and the scene differ.

## Do it yourself

For the present arm, the [two sets of training data](vla-training.md#two-sets-of-training-data) have their own folders. The steps are the same.

You need the same things as for the [training](vla-training.md#before-you-start), and the old model in `outputs/vla`. Run everything from the repository root.

1. **Record the demonstrations.** No person is needed. If you stop it with Ctrl+C, the same command goes on.

   ```
   python -m open_robolab.demonstrations recordings/vla-smooth
   ```

   Lines that begin with `[mp4 @` come from the video library and are normal.
2. **Make the training copy.**

   ```
   python -m open_robolab.prepare_training recordings/vla-smooth
   ```
3. **Train the new model** in a folder of its own, so that the old one stays.

   ```
   python -m open_robolab.train_vla recordings/vla-smooth-training --to outputs/vla-steady
   ```
4. **Compare both.** If you stop it, the same command goes on.

   ```
   python -m open_robolab.compare_vla --before outputs/vla --after outputs/vla-steady
   ```

**You can run step 4 first.** Without a new model, it compares the old model with and without [joined answers](#1-joined-answers), which needs no training. Later it only tests the new model. A third model works the same way: name it with `--after`, and the tests of the others are kept. The GIFs and tables are replaced, but running the earlier command again brings them back without new tests.

**How long it takes:** the training took 1 hour 41 minutes on an RTX 3080 laptop card with the same number of steps. Step 1 took 24 s per session on a cloud computer with 4 processor cores and no graphics card, so about 2 hours for all 300, and step 2 about 5 to 7 s per session, so 25 to 35 minutes. Step 4 wasn't timed on a graphics card.

## What you get

Step 4 writes to `outputs/vla-comparison`:

| File | What it shows |
|---|---|
| `before.gif`, `after.gif` | Each model at work at real speed, with its success rate, missed grasps and jitter. The new one also lists the methods that were used |
| `side-by-side.gif` | Both at the same time, in the same scenes |
| `results.md` | A table with all measures, and which scenes the GIFs show and why |
| `results.json` | The same for programs, with the result of every scene |

**The numbers in the GIFs come from all scenes of the test,** not only from the ones shown. The view is from the scene camera's place on the wall, but wider, so that more of the arm is visible. The line behind the gripper is its path so far.

**Which scenes are shown:** first one that the old model failed or missed in and the new one didn't, if there is one. Then the one with the most typical jitter. The first is picked to show the difference, so say so when you show the GIF to others. To choose yourself, add `--gif-scenes 1003 1007`. The tests aren't repeated for that.

**The methods in the GIF** come from the notes that the training saved, so a method that wasn't used isn't listed.

| Option | Meaning |
|---|---|
| `--scenes 100` | Test more scenes. The ones already tested are kept |
| `--skip 1021` | Leave scenes out of the numbers and the GIFs, for every model. The GIFs and `results.md` say so, and `results.md` also gives the numbers of all scenes. Leaving out a scene because a model failed there favors that model |
| `--to FOLDER` | Another folder for the results |
| `--longest 60` | Give up on a task later than after 40 s |

## What is measured

Both models do the same [numbered scenes](vla-tasks.md#scenes), from 1000 on, which no model is trained on.

| Measure | Meaning |
|---|---|
| **Success** | The share of scenes in which the object ends up on the square and let go, within 40 s |
| **Missed grasps** | How often the fingers closed and opened again, or the scene ended, without the object rising by 10 mm |
| **Jitter** | The typical jerk of the grasp point while it moves faster than 5 mm/s, in m/s³. Jerk is how suddenly the acceleration changes. The number is the middle of all scenes. A smooth automatic demonstration gets about 4 |
| **Jump between two answers** | How far apart two answers in a row put the grasp point for the same moment |

**Jitter values from before the correction on 2026-12-30 are wrong.** The position was noted up to 5 ms late, which alone gave a smooth demonstration 25 instead of 4 m/s³. Run the same command again: it corrects saved tests from their saved motions, without repeating them.

**Look at the list of problem scenes too.** `results.md` names every scene with a missed grasp or a task that wasn't done. One scene in which the model misses again and again can add many missed grasps. If the object falls off the desk, the scene ends and counts as not done, because closing on nothing says little about the model's aim.

**The success rate is an estimate.** With 40 scenes, 36 successes mean that the true rate is probably between 77% and 96%. The program prints this range. If the ranges of two models overlap a lot, test more scenes.

**The arm's clock stands still while the model thinks,** and every answer counts as if it took 0.33 s, as on the RTX 3080 laptop card. So the result doesn't depend on how fast your computer is.

### Test one model

```
python -m open_robolab.vla_test --model outputs/vla/checkpoints/020000/pretrained_model
```

It takes the same choices as the [VLA runner](vla-runner.md#try-it), such as `--separate-answers`. For a second model, name another folder for the results with `--to`.

## The four changes

### 1. Joined answers

The model answers about twice a second with the next 1.7 s of motion. Until now, each answer started afresh from random numbers. Two answers could choose different ways, and the arm jerked at the change.

Now the model gets the rest of its last answer and goes on from there. In each step of its calculation, the first rows are pulled toward the old answer: fully for the time that it thinks, then less and less over 10 rows. This is called [convex blending][blend]. It works with SmolVLA and needs no new training. The 10 rows are chosen, not tuned.

### 2. Smooth demonstrations

A model moves the way its demonstrations do. With the keyboard, a person starts and stops all the time. So [`demonstrations.py`](../software/open_robolab/demonstrations.py) does 200 scenes by itself. It knows where the objects are, which only the simulation can tell. Each stroke has the least possible jerk, and one flows into the next.

**The new model learns only from these,** not from the 48 recordings by a person, because those would teach the stops again.

### 3. Corrections near the grasp

The model has only seen grasps that went well, so it doesn't know what to do when it is a little beside the object. 100 more sessions begin there: 8 to 25 mm off, and in about 40% of them with the fingers closed on nothing above the object. They show the way to a good grasp. How the arm got to the wrong place isn't recorded.

**100 more begin farther away,** 30 to 110 mm beside the object and still above it, mostly off toward the middle of the desk. They were added after [two failures](#what-still-goes-wrong) of the first model that was trained with corrections. **They didn't help,** so they are off by default. `--wide-corrections 100` adds them.

**These mistakes are made up.** The model's own mistakes may look different.

### 4. A penalty for sudden changes

During training, the model is scored by how close it comes to the demonstration. Now sudden changes from row to row count against it too: the square of the jerk of each joint, times 0.01. The weight is a guess. The fingers are left out, because they should close quickly.

[blend]: https://arxiv.org/abs/2612.10747

## Limits

- **The comparison can't tell which change helped how much,** except for the joined answers, which it also tests alone with the old model. The other three come with one new training.
- **Everything is in simulation.** The automatic demonstrations need exact positions of the objects, which the real arm doesn't have. There, a person has to demonstrate.
- **Smooth in simulation isn't proof for the real arm.** Real motors, gears and cameras add errors of their own.

## What still goes wrong

**With the present arm, no scene failed in the test.** What follows is from the [first arm](#with-the-first-arm).

We looked at the two scenes that the first steady model didn't finish, 1012 and 1021. In both, the gripper moved toward the object, swung back toward the middle of the desk and came down 60 to 70 mm beside it. A finger then hit the object. In two scenes that went well, it came down within 5 mm. The [corrections](#3-corrections-near-the-grasp) begin at most 25 mm beside the object, so they never showed a way back from there. 

**Corrections from farther away didn't fix this.** A third model, trained with 100 more that begin 30 to 110 mm away, was measured in the same 40 scenes on 2026-12-30:

| Measure | 200 demonstrations, 100 corrections | The same and 100 from farther away |
|---|---|---|
| Tasks finished | 38 of 40 | 35 of 40 |
| Missed grasps | 2 of 40 | 34 of 75 |
| Jitter | 28.2 m/s³ | 29.2 m/s³ |

Its missed grasps are in 4 scenes, in which it tried again and again. The two models disagree about 5 scenes, 4 of them against the third model, which is within chance. So it isn't proven worse, but there is no reason to use it. We don't know why it didn't help. All three models were trained for the same number of steps, so with more sessions, each moment was seen less often.

## How it was checked

```
pytest software/tests/test_vla_test.py software/tests/test_demonstrations.py
```

On 2026-12-30 on Linux, on a cloud computer with 4 processor cores and no graphics card, with Python 3.13, LeRobot 0.7.1, PyTorch 2.15 and MuJoCo 4.2.0:

- **Demonstrations:** all 200 whole tasks, 100 corrections and 100 corrections from farther away succeeded, without pictures. 6, 6 and 4 of them were recorded with pictures, and the [session check](session-check.md) found all 16 good.
- **Making the training copy** used up to 1.6 GB of memory and stayed level over 72 sessions. Before 2026-12-30 it grew by about 120 MB per session, and Linux stopped it (*Killed*) at session 86 of 300 on a laptop.
- **Training with the penalty** ran for 6 steps on 12 of these and saved a model.
- **The comparison** ran from start to end with that model, in one scene for 1.5 s. The jump between two answers fell from 41.9 mm to 2.7 mm with joined answers. The jitter hardly changed, 16.8 and 16.6 m/s³. This model can't do a task yet, so it says little about a trained one.
- **The jitter** of 40 smooth automatic demonstrations was 3.8 m/s³ in the middle, both measured at exact times and with the correction, and 24.7 without it.
- **The measures** were checked with motions whose result is known, and with a stand-in program that knows where the objects are. The same test gives the same result twice.

The full training and the comparisons under [Result](#result) ran on a Linux laptop with an RTX 3080 laptop card.

Not tested: each of the last three changes alone, a second training with another random start, other graphics cards, Windows, and a real arm.
