# Graphics card check for the VLA

Measures whether your computer can run [SmolVLA](vla-model.md), the [VLA](glossary.md) chosen here: how long an answer takes, how much of the graphics card's memory it needs, and whether the card can also tune it.

## Result

**An RTX 3080 laptop card with 8 GB is fast enough and has plenty of memory left.** Measured on 2026-12-28, on Linux with driver 620.73 and PyTorch 2.15. An answer must take less than 333 ms, together with drawing the pictures, which took 2 ms.

| Format | Steps | Typical (ms) | Worst (ms) | All on card (GB) | Largest difference |
|---|---|---|---|---|---|
| float32 | 10 | 299 | 348, too slow | 2.17 | 0 |
| float32 | 5 | 235 | 247 | 2.17 | 0 |
| float16 | 10 | 217 | 221 | 1.31 | 0.003 |
| float16 | 5 | 130 | 132 | 1.31 | 0.003 |
| **default** | **10** | **212** | **215** | **1.24** | **0.022** |
| default | 5 | 128 | 129 | 1.24 | 0.026 |

- **Use the default format with 10 steps on this card.** It keeps the published number of steps and leaves about a third of the time free. The program itself names the first setting that is fast enough, in the order of the table, which here is float32 with 5 steps.
- **It can also tune the model,** 8 recorded moments at a time: 0.43 s per step and 3.5 GB with the default, or 1.77 s and 5.2 GB with float32.
- **The RTX 2080 Super, the project's target, isn't measured yet.** It has no fast hardware for bfloat16, so the default may do worse there.

## Before you start

- An NVIDIA card of the GTX 16 or RTX 20 series, or newer. This PyTorch version can't use older ones.
- About 15 GB of free space, by our estimate, and a good internet connection. The model alone is 3 GB.
- [uv](https://docs.astral.sh/uv/), installed as in [the software's guide](../software/README.md#if-you-have-no-suitable-python). Only its first step is needed.
- On a laptop, plug in the charger, because a card is slower on battery.

## Run it

1. **Check the driver.** In a terminal, on Ubuntu or Windows:

   ```
   nvidia-smi
   ```

   It should show your card and a driver version of 580 or newer. If so, go on with step 3.
2. **If not, install the driver** and restart the computer.
   - Ubuntu: `sudo ubuntu-drivers install`. [Ubuntu's guide][ubuntu] explains more. If it asks for a password for Secure Boot, choose one, and after the restart pick *Enroll MOK* and type it.
   - Windows: get it from [NVIDIA's driver page][nvidia].
3. **Close games and other programs that use the card.** Then, from the repository root:

   ```
   uv run software/scripts/check_vla.py
   ```

It installs what it needs in a place of its own, so your other Python environments stay as they are. The first run takes longest, because of the downloads. The results stay on your computer. Warnings along the way are normal. The results are printed at the end, between two marked lines.

[ubuntu]: https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/
[nvidia]: https://www.nvidia.com/drivers

## What it measures

The model gets what it will get in the demo: two 512 × 512 pictures of [test scene](vla-tasks.md#scenes) 1000, the arm's state and the command. It isn't tuned for this arm yet, so its answers mean nothing and the arm doesn't move.

| Column | Meaning |
|---|---|
| `format` | How numbers are stored. `default` is as published, mostly bfloat16. `float16` changes only those parts. [Why it matters](vla-model.md#settings-to-start-with) |
| `steps` | Rounds of calculation per answer. Fewer are faster |
| `typical ms`, `worst ms` | Time per answer, over 30 answers, from pictures in the main memory to actions there |
| `model GB` | Memory that PyTorch took |
| `all on card GB` | The same with everything else on the card, such as the screen |
| `largest difference` | How far any action is from the one with float32, where the published model's actions typically vary by about 1. Close to 0 is good |

- **Fast enough** means that the worst answer, plus drawing the two pictures, takes less than 0.33 s. That is how long 10 actions last at 30 per second, and the next answer has to be ready by then.
- **Tuning** is timed on made-up actions, with 8 recorded moments per step, and then thrown away.
- **Drawing** the pictures is tried in up to four ways, each in a program of its own, because a graphics driver can crash there. If it fails, the model gets random pictures, which take it as long, and the time to draw is left out of the verdict.
- **Not measured:** the arm's program running at the same time, and whether the model does the task.

If it says that no NVIDIA driver was found or that yours is too old, do step 2. To try the program without a card, add `--processor`. This takes a few minutes and says nothing about a card.

## How it was checked

On 2026-12-25 on Linux, on a cloud computer with 4 processor cores and no graphics card:

- With `--processor`, the whole program ran, and all three formats gave valid numbers. The largest difference from float32 was 0.005 with float16 and 0.06 with the default. An answer took 1.7 to 2.1 s with float32.
- Without a card, it stopped and said that no driver was found.
- `pytest software/tests/test_check_vla.py` passed. It covers the advice about drivers, the verdict, the sum of the memory, and a crash while drawing.

On 2026-12-28, an earlier version ended without a message on a laptop with an RTX 3080 and driver 620.73, before it loaded the model. The cause isn't known. Since then a crash is reported with its place, and the check ran through on the same laptop, with all four ways of drawing.

Not tested: any card but the one above, and Windows.
