# VLA model

Which open [VLA](glossary.md) drives the arm, and why. Sources were read on 2026-12-25. Models in this field change quickly, so check again before relying on this comparison later.

## Result

- **Use SmolVLA**, starting from [`lerobot/smolvla_base`][smolvla-weights]. It has 450 million parameters (the numbers a model learns).
- **It fits the 8 GB graphics card.** Other people's tests show 1.4 to 2.0 GB while it runs. Our own count of its numbers, made without a graphics card, gives 0.9 to 1.8 GB.
- **It can also be tuned on an 8 GB card,** so no rented computer is needed to begin with. For the other models, that takes more memory or we found no figure.
- **It fits the project:** Apache 2.0 like our code, included in the LeRobot version that [saves our recordings](recording.md), and it runs on the same Python 3.12 to 3.14.
- **It has to be tuned on our recordings first.** The published model has never seen this arm.
- **Its weak point is language.** Type the commands exactly as they were recorded. See [Limits](#limits).
- **The fallback is X-VLA,** which does better in published tests but needs a rented graphics card for full tuning.

An RTX 3080 laptop card answers in about 0.2 s with 1.2 GB in use, as [measured](vla-check.md#result). Not tested: the RTX 2080 Super, and the other models on any graphics card. Tuned on our recordings, SmolVLA [did both tasks](vla-training.md#result) in the simulation. To test your own card, run [the graphics card check](vla-check.md).

## Terms

- **Tuning:** training a published model further on our own recordings. Also called fine-tuning.
- **Batch:** how many recorded moments the model learns from at once. A larger batch needs more memory.
- **float32, float16 and bfloat16:** ways to store a number, in 4 bytes or 2.

## Comparison

The models that LeRobot 0.7.1 includes, up to about 3 billion parameters, and one add-on. Memory is while running, for one answer.

| Model | Parameters | Memory (GB) | License of the weights | Tuning on 8 GB | Verdict |
|---|---|---|---|---|---|
| **SmolVLA** | 0.45 billion | [1.4][turbovla] to [2.0][evo1] | [Apache 2.0][smolvla-weights] | [Yes, done on an 8 GB laptop card][smallvla] | **Chosen** |
| X-VLA | 0.88 billion | 3.6, our count | [Apache 2.0][xvla-weights] | Not in full: 7.3 GB for a batch of 1, our count, before the card's own overhead | Fallback |
| Evo-1 | 0.78 billion | [1.7][turbovla] to [2.3][evo1] | [Unclear][internvl]: the model it is built on names both MIT and a Qwen license | Not found | No version trained on many robots, so it starts from less |
| NAT VLA | 0.54 billion | Not found | [LFM 1.0][nat]: free commercial use only below $10 million a year | [About 18 GB for a batch of 16][nat] | License limits users of a public project |
| LaWAM | 2.6 billion | Not found, 7.2 for the file | [MIT][lawam] | Not found | Too tight |
| VLA-JEPA | 3.1 billion | [5.3][turbovla] | [Apache 2.0][jepa] | Not found | Fits to run, but little room is left |
| G0.5 | 2.9 billion | Not found, 11.6 for the file | [Its own community license][g05] | Not found | License and size |
| TurboVLA, add-on | 0.2 billion | [0.9][turbovla] | [Apache 2.0 for the add-on][turbo-addon], weights not stated | Not found | Fast and new, but the add-on has [no success rate on a real arm yet][turbo-addon] |

- **Larger models** were left out. π0.5 has 3.6 billion parameters, [a Gemma license][pi05] and [about 7.7 GB][turbovla] in use, so nothing is left for the simulation. MolmoAct2, GR00T N1.7, DM05, Cosmos3, FLUX.3 and Ora are of similar size or larger.
- **Memory figures from different sources** used other cards and settings, so small differences mean nothing. The [1.4, 1.7, 5.3 and 7.7 figures][turbovla] are GiB, which are 7% larger than GB.

## Why SmolVLA and not X-VLA

- **X-VLA is probably the better model.** On the LIBERO simulation test, its makers report [98% against 89% for SmolVLA][xvla]. That SmolVLA figure is for a larger version than ours, which [reached 87%][smolvla].
- **SmolVLA can be tuned at home.** Anyone who copies this project can repeat all of it without paying for a graphics card. That fits the project's aim better than a higher success rate, for which there is no target.
- **SmolVLA knows arms like ours.** It was trained on recordings from [low-cost 3D-printed desktop arms][smolvla], with joint positions as actions. X-VLA learned mostly with gripper positions as actions, from larger robots.
- **Our pictures are the size it uses,** 512 × 512. X-VLA shrinks them to 224 × 224.
- **Changing later is possible.** Both are in LeRobot, which reads our recordings for either one.
- **X-VLA also has a lighter way of tuning** that changes only [about 1% of the model][xvla]. We didn't measure whether that fits 8 GB. Try it before renting.

## Limits

- **It recognizes sentences more than it understands them.** In [one test][listen], a tuned SmolVLA succeeded 88% of the time with the sentences it was tuned on, 29% with the same request in other words, and 16% with one misspelled word per sentence. Given another task's exact sentence, it did that task about 90% of the time. So our [two commands](vla-tasks.md) can work, but free wording will not without extra steps. In the same test, first replacing the typed text with the closest known sentence brought other words back to 88%.
- **Success on low-cost arms varies.** With 100 demonstrations per task on a similar arm, [one study][so101] got 70% for moving a pen, but 5% for sorting blocks by color. The larger models in that study also stayed at 0 to 10% on the sorting. SmolVLA's makers [report 70%][smolvla] for a sorting task of their own.
- **48 demonstrations are a start, not a promise.** LeRobot [advises about 50][smolvla-doc] and found 25 too few for one task. We have two commands, so plan for up to about 100 if the first tuning picks the wrong object.

## Settings to start with

For the tasks that connect, test and tune the model. All of them can change after a test.

| Setting | Start with | Why |
|---|---|---|
| Number format | Compare float32 with the default | The published model uses mostly bfloat16. Cards of the RTX 20 series [have no fast hardware for it][bf16]: on a T4, a card of the same generation, another model ran 4.3 times slower than with float16. The RTX 2080 Super itself was not tested |
| Parts to tune | Default: only the action part | Tuning the picture part too [needs about 15 GB][smallvla] at a batch of 32. It didn't help in that study's 3D-rendered scenes |
| Batch | 8 | 4.7 GB in float32 by our count, before the graphics card's own overhead |
| Actions used per answer | 10 to 15 of the 50 | Using all 50 [lowered success from 80% to 52%][smolvla] in the makers' test. At 30 per second, 10 actions last 0.33 s |
| Steps per answer | 10, then try 5 | 5 steps were [equally good and took 263 ms instead of 685 ms][smallvla] on an RTX 4060 laptop card |

The [VLA runner](vla-runner.md) calculates the next answer while the arm still follows the last one, if the model is quick enough.

## How the memory was counted

The published models were loaded with LeRobot 0.7.1 and PyTorch 2.15 on a cloud computer without a graphics card. They got two 512 × 512 pictures of random colors, 7 state values and one command, and returned 7 values per action as our arm needs. The count adds up every block of numbers PyTorch holds at once.

| Model | Doing what | Number format | Highest count (GB) |
|---|---|---|---|
| SmolVLA | One answer | Default, mostly bfloat16 | 0.93 |
| SmolVLA | One answer | float32 | 1.84 |
| SmolVLA | Tuning, batch of 1, 4 and 8 | Default, mostly bfloat16 | 1.54, 2.17 and 3.01 |
| SmolVLA | Tuning, batch of 8 | float32 | 4.69 |
| X-VLA | One answer | float32 | 3.60 |
| X-VLA | Tuning everything, batch of 1 and 4 | bfloat16 | 7.25 and 10.49 |

- **A graphics card needs more than this,** because its software takes some memory for itself. We estimate 0.5 to 1 GB.
- **These counts say nothing about speed or quality.** The arm didn't move, and random pictures give meaningless actions.

[smolvla-weights]: https://huggingface.co/lerobot/smolvla_base
[smolvla-doc]: https://huggingface.co/docs/lerobot/v0.7.1/en/smolvla
[smolvla]: https://arxiv.org/abs/2506.01844
[xvla-weights]: https://huggingface.co/lerobot/xvla-base
[xvla]: https://arxiv.org/abs/2510.10274
[evo1]: https://arxiv.org/abs/2511.04555
[internvl]: https://huggingface.co/OpenGVLab/InternVL3-1B-hf
[nat]: https://huggingface.co/docs/lerobot/v0.7.1/en/nat_vla
[lawam]: https://huggingface.co/jialei02/lawam-pretrain-lerobot
[jepa]: https://huggingface.co/lerobot/VLA-JEPA-Pretrain
[g05]: https://huggingface.co/lerobot/g05_base
[pi05]: https://huggingface.co/lerobot/pi05_base
[turbovla]: https://arxiv.org/abs/2607.27205
[turbo-addon]: https://pypi.org/project/lerobot-policy-turbovla-so101/0.2.0/
[smallvla]: https://arxiv.org/abs/2612.05650
[so101]: https://arxiv.org/abs/2606.08881
[listen]: https://github.com/nellopai/vla-listen
[bf16]: https://earino.github.io/applied-deep-learning/site/blog/05_bf16_on_t4.html
