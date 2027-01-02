# VLA training

Tunes the [VLA](glossary.md) on your own recordings, so that it can do the [VLA tasks](vla-tasks.md). It starts from the published [SmolVLA](vla-model.md) and ends with a model that the [VLA runner](vla-runner.md) can use. It is part of module S14 of the [modules](modules.md).

## Result

**The first full run gave a model that does both tasks.** It was made on 2026-12-29 on a Linux laptop with an RTX 3080 laptop card, from a person's 48 recordings, about 8.6 minutes of motion.

- **Tasks:** it finished all four scenes that were tried, 1000 to 1003, and scene 1000 twice. They are one of each kind, and none was used in training.
- **Training:** 20,000 steps took 1 hour 41 minutes and up to 4.1 GB of the card's memory, as PyTorch counts it.
- **Running:** the model needed 17 to 20 answers per task, at 0.30 to 0.36 s each, and the arm kept moving.

Four scenes are too few for a success rate. The [test over many scenes](vla-steadiness.md#test-one-model) measures it. In use, this model trembled and sometimes missed the object. [VLA steadiness](vla-steadiness.md) describes what was changed since.

**The arm has changed since.** These results are from the [first arm](redraw.md#the-first-arm). On 2027-01-01, two models were trained for the present one on the same laptop, as described next. In 40 unseen scenes, the one from a person's recordings finished 35, and the one from automatic demonstrations all 40. [All results](vla-steadiness.md#result).

## Two sets of training data

For the present arm there is one model from each. Each is trained like its forerunner on the first arm, so that the two can be compared as before:

| Data | Make it with | Penalty for sudden changes | Train into |
|---|---|---|---|
| A person's 48 recordings of the first arm, [repeated on this one](redraw.md) | `python -m open_robolab.redraw recordings/vla-tasks --training` | No | `outputs/vla-person` |
| 300 [automatic demonstrations](vla-steadiness.md#2-smooth-demonstrations) | `python -m open_robolab.demonstrations recordings/vla-automatic --training` | Yes | `outputs/vla-automatic` |

Then train on each copy, and compare both models in the same 40 scenes:

```
python -m open_robolab.train_vla recordings/vla-tasks-redrawn-training --to outputs/vla-person --jerk-penalty 0
python -m open_robolab.train_vla recordings/vla-automatic-training --to outputs/vla-automatic
python -m open_robolab.compare_vla --before outputs/vla-person --after outputs/vla-automatic --to outputs/vla-comparison-new-arm
```

**The two differ in more than the data.** The second also has the [penalty](vla-steadiness.md#4-a-penalty-for-sudden-changes), and the comparison runs it with [joined answers](vla-steadiness.md#1-joined-answers). The first is tested both with and without these. So the result compares two whole recipes, not only a person with a program.

**Space:** about 20 GB for both, of which 17 GB are the saved models.

**Use new folders,** as here. Recordings, models and tests of the first arm must not be mixed with new ones.

## Before you start

- **Recordings:** all 48 scenes good in the [session check](session-check.md).
- **A graphics card** that passes the [graphics card check](vla-check.md). An RTX 3080 laptop card with 8 GB does.
- **About 10 GB of free disk space** for four saved models of 2.1 GB each, and about 1 GB for the download.
- **On a laptop,** plug in the charger and switch off automatic sleep.
- **The parts for training,** from the repository root. Run this again if you installed `software[vla]` before 2026-12-29, because it now includes more:

  ```
  pip install -e "software[vla]"
  ```

## Train

1. **Make the training copy.** Do this again after every change to the recordings.

   ```
   python -m open_robolab.prepare_training recordings/vla-tasks
   ```
2. **Train.** The remaining time is shown on the way.

   ```
   python -m open_robolab.train_vla recordings/vla-tasks-training
   ```
3. **Try the model** on scenes that it has never seen, 1000 and up. The end of the training shows the command, such as:

   ```
   python -m open_robolab.vla_runner --model outputs/vla/checkpoints/020000/pretrained_model --scene 1000
   ```

   It prints *Done* when the task is finished. To type the commands yourself, use the [VLA demo](vla-demo.md). Try several scenes, because one success or failure says little. Any four scenes in a row are the four kinds.

**How long it takes:** 1 hour 41 minutes on the RTX 3080 laptop card, at 0.30 s per step.

**If you have to stop it,** press Ctrl+C. This goes on from the last saved model, with the same settings, and repeats the steps since then:

```
python -m open_robolab.train_vla --resume
```

| Option | Meaning |
|---|---|
| `--to outputs/second` | Another folder for the result. An existing one is never overwritten. Name it with `--resume` too |
| `--steps 30000` | Train longer |
| `--batch 4` | Fewer recorded moments per step, if the card's memory is too small |
| `--jerk-penalty 0` | Train without the [penalty for sudden changes](vla-steadiness.md#4-a-penalty-for-sudden-changes), as in the first run |
| `--save-every 2000` | Save more often. Each saved model takes 2.1 GB |

Everything stays on your computer. Only the published model is downloaded.

## What the numbers mean

A line appears every 100 steps, and is also saved in `outputs/vla/training.log`.

- **`loss`** is how far the model's actions are from yours. It should fall quickly at first and then slowly. The first full run ended at 0.033. It doesn't say whether the arm can do the task. Only step 3 shows that.
- **`mem_gb`** is the memory that PyTorch uses on the card, in units of 1.07 GB. The card needs somewhat more.
- **`data_s`** is the time spent waiting for pictures. If it is a large part of `step_s`, the processor is the slow part, not the card.

## If the model isn't good enough

| What you see | Try |
|---|---|
| It goes to the wrong object | More recordings, up to [about 100](vla-model.md#limits) |
| It trembles, or comes close but misses | [VLA steadiness](vla-steadiness.md#do-it-yourself). Otherwise an earlier or later saved model, then more steps, then more recordings |
| It stands still at some place | Look for that place in the recordings with [playback](recording.md) |

These are starting points, not tested on this arm.

## Settings

| Setting | Value | Why |
|---|---|---|
| Steps | 20,000 | [LeRobot's example][smolvla-doc] for about 50 demonstrations. It uses 64 moments per step, which doesn't fit 8 GB. With 8, each recorded moment was seen about 10 times in the first run, which was enough |
| Moments per step | 8 | Measured to fit the card |
| Parts that learn | The action part, 100 of 450 million numbers | SmolVLA's default |
| Learning rate | Up to 0.0001, falling to 0.0000025 | SmolVLA's default. LeRobot fits the fall to the number of steps |
| Random start | 1000 | The same order of moments and the same noise in each run |
| Sessions held back | None | 48 are few, and the scenes from 1000 on are the test |

### Two corrections

**Small changes are kept.** LeRobot stores the numbers that learn in bfloat16, which has only 8 significant bits. Most changes in a step are smaller than that and get rounded away. [A 2026 study][rounding] found this in SmolVLA and other models. In simulated tasks, SmolVLA succeeded 69.5% of the time without the rounding and 59.3% with it. Our program stores these numbers in float32 and still calculates in bfloat16. We compared both for 40 steps on sample recordings:

| Learning rate | Numbers that changed, LeRobot's way | Our way |
|---|---|---|
| 0.000098, near the start | 42% | 100% |
| 0.000051, middle | 14% | 100% |
| 0.0000049, near the end | 3% | 99.9% |

The study puts the extra memory below 1 GB, and the first full run stayed at 4.1 GB. These 40 steps were far too few to show a difference in the loss or in what the arm does, and we made no full run with LeRobot's way.

**Joints that hardly turn don't confuse the model.** It gets each joint angle as the distance from the average, divided by the usual spread. With the keyboard, J4 stays at 0: in sample recordings its spread was 0.0002 rad. A deviation of 0.1 degrees would then look nine times larger than usual. `prepare_training` uses at least 0.01 rad, and 1 mm for the finger opening.

[smolvla-doc]: https://huggingface.co/docs/lerobot/smolvla
[rounding]: https://arxiv.org/abs/2610.31859

## Repeat a run

`outputs/vla/training.json` holds what a run used: the numbers of the sessions, every option, the versions of the libraries and the card. To repeat it, use the same recordings, install the same versions and give the same options. The version of the published model is fixed in [`train_vla.py`](../software/open_robolab/train_vla.py).

The result will be close, but not identical to the last digit, because a graphics card adds numbers in a varying order.

## How it was checked

```
pytest software/tests/test_train_vla.py
```

On 2026-12-29 on Linux, on a cloud computer with 4 processor cores and no graphics card, with Python 3.13, LeRobot 0.7.1 and PyTorch 2.15, on four sample recordings made by a program that presses keys:

- **Training** ran for 6 steps with 2 moments each and saved models on the way.
- **Stopping with Ctrl+C and going on** worked, from step 3 to step 8.
- **The saved model moved the simulated arm** through the VLA runner. After so few steps, its motions meant nothing.

The full run on a graphics card is under [Result](#result).

Not tested: a second full run, other graphics cards, Windows, resuming on a graphics card, how often the model succeeds, and a real arm.
