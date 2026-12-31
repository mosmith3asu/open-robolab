# VLA demo

Type what the simulated arm should do, and a tuned [VLA](glossary.md) model does it from the two camera pictures. One command starts everything.

![The window for typing beside the 3D view, where the arm carries the blue cylinder](images/vla-demo.png)

*The window and the 3D view, put side by side for this picture. A stand-in program that knows where the objects are moved the arm here, not the VLA model.*

## Before you start

- **The parts for the VLA.** After [installing the package](../software/README.md#install), run `pip install -e "software[vla]"`. This needs Python 3.12 to 3.14 and about 6 GB.
- **A tuned model.** The project doesn't offer one for download yet. To make your own, [record the 48 scenes](vla-tasks.md#try-and-record) and [train on them](vla-training.md). The published model alone can't do these tasks.
- **An NVIDIA graphics card** that passes the [graphics card check](vla-check.md). Without one, the arm stands still between answers.

## Run it

From the folder where you trained the model:

```
python -m open_robolab.vla_demo
```

1. Wait until the window says *Ready*. You can type before that, and the arm starts once the model is loaded.
2. Click the window, type `put the red block on the yellow square` and press Enter. The Up and Down keys fill in the known commands.
3. Watch the arm in the browser. The window says *Done* when the object stands on the square.
4. Type the next command. It starts in the next [scene](vla-tasks.md#scenes), with the objects in other places.

**Escape stops the arm,** and so does typing `stop`. Close the window to end the demo.

## What you can type

The model learned two sentences and [does poorly with other wording](vla-model.md#limits). So the demo replaces what you type with the learned sentence it means, and shows that sentence.

| You type | What happens |
|---|---|
| `put the blue cylinder on the yellow square` | The arm does it |
| `Please move the blue cylindr onto the yellow square!` | The same: small typing errors and a few other words are fine |
| `put the red block next to the yellow square` | Refused, because the arm can't do that. The window says what it can do |
| `put the red cylinder on the yellow square` | Refused, because it could mean either object |

If you type a text that is refused while the arm works, it goes on with what it was doing.

**Every command starts from the beginning of a scene,** also when you change your mind halfway. The model has only seen recordings that start there.

## Options

| Option | Meaning |
|---|---|
| `"put the red block on the yellow square"` | Start with this command right away |
| `--model FOLDER` | Another tuned model. Without it, the [steadier model](vla-steadiness.md) in `outputs/vla-steady` is used, or else the newest one in `outputs/vla` |
| `--scene 1005` | Start with this scene. The default is 1000, the first that is never used for training |

`--device`, `--number-format`, `--steps` and `--rows-used` are those of the [VLA runner](vla-runner.md#try-it), and `--settings`, `--no-browser` and `--seconds` those of the [teleoperation demo](teleoperation.md#other-options).

## When it doesn't work

| What you see | What to do |
|---|---|
| *There is no tuned model in outputs/vla* | Change to the folder that has `outputs` in it, or name the model with `--model` |
| *Stopped: ... is blocked* | The arm pushed against something. Type a command to start over |
| *Gave up after 60 answers* | The task wasn't done in time. Type it again, or see [if the model isn't good enough](vla-training.md#if-the-model-isnt-good-enough) |

## How it was checked

```
pytest software/tests/test_vla_demo.py
```

On 2026-12-30 on Linux, on a cloud computer with 4 processor cores and no graphics card, with Python 3.13:

- **The arm followed typed commands** with the stand-in program in place of the model: the blue cylinder, then the red block in the next scene, each on the square with the other object left alone. It answers only to the exact sentences.
- **The same in a real window** on a virtual screen, with keys sent through the window system: a misspelled command, the arrow keys, Escape and closing the window. The arm got 200 of 200 updates per second.
- **The published SmolVLA** in the same window, untuned and with `--steps 5`: the arm followed 18 answers, about 2.8 s each without a graphics card, at 199.9 updates per second. Its motions mean nothing.
- **What it means and refuses,** stopping, a blocked arm, a fault, giving up, a model that doesn't load, and closing the window while it loads.

On 2026-12-29, the first tuned model did scenes 1000 to 1003 on a laptop [through the VLA runner](vla-training.md#result), which this demo uses too.

**Not tested:** this demo with a tuned model, a graphics card, Windows and a real arm.
