# Reusing recorded sessions

Repeats recorded sessions in the simulation as it is now, and draws both camera pictures again. Use it after the arm, the objects or the desk changed, so that nobody has to record again. It is part of module S12 of the [modules](modules.md).

## Result

- **All 64 test sessions still finished their task on the new arm.** They were recorded with the first arm: 56 by a program that presses the keys of the keyboard, and 8 [automatic demonstrations](vla-steadiness.md#2-smooth-demonstrations).
- **The gripper stayed within 1.1 mm of its recorded path,** and the objects ended within 0.5 mm of their old places.
- **Recordings by a person work too.** A [model trained on 48 of them](vla-steadiness.md#result), repeated on the new arm, finished 35 of 40 unseen scenes.
- **Not tested:** Windows.

## Use it

It needs the same install as [recording](recording.md#install). Try a few sessions first:

```
python -m open_robolab.redraw recordings/vla-tasks --sessions 0 1 2
```

Then all of them, and the [training copy](session-check.md#make-the-training-data) right after:

```
python -m open_robolab.redraw recordings/vla-tasks --training
```

- **Your recordings stay as they are.** The new sessions go to `recordings/vla-tasks-redrawn`, and the training copy to `recordings/vla-tasks-redrawn-training`. Running it again replaces only those.
- **If you stop it with Ctrl+C,** the same command goes on from there. It begins anew if the recordings, the simulation or the options changed in between.
- **Sessions that no longer work are left out,** and the program says why: the arm would touch something, a joint would go past its limit, or the task isn't finished at the end.
- **It takes a few times as long as the recordings,** about a minute for a session of 12 s on a cloud computer with 4 processor cores and no graphics card. Most of that is drawing.
- **Watch the result** with [playback](recording.md#play-back): `python -m open_robolab.playback recordings/vla-tasks-redrawn`.

| Option | Meaning |
|---|---|
| `--sessions 0 1 2` | Only these, counted from 0 |
| `--to FOLDER` | Another folder for the result |
| `--training` | Also make the training copy |

## How it works

1. The arm and the objects go to where the session began.
2. The arm gets every recorded joint command again, 200 times per second, and physics decides what happens to the objects.
3. The cameras look at the scene again, 30 times per second, and the session is saved like a new recording.

**The joint commands also repeat the gripper's path,** because the new arm has the same lengths between its joints as the first one. The position and angle of the gripper agreed in 1,000 random poses. If the lengths ever change, this program isn't enough: the joint angles would have to be calculated again from the gripper's path.

**Names are updated.** The block was red and is now green, so `put the red block on the yellow square` becomes `put the green block on the yellow square`.

`meta/open_robolab.json` in the new folder says which sessions were kept and how far the gripper was from its recorded path.

## The first arm

The simulation had a simpler arm and a red block until 2027-01-01. A model that was tuned on its pictures would do badly with the present arm, so the programs refuse it. To use such a model, get the old version of the code beside this one. From the repository root:

```
git worktree add ../open-robolab-first-arm 683b92d
cd ../open-robolab-first-arm/software
python -m open_robolab.vla_demo --model ../../open-robolab/outputs/vla-steady/checkpoints/020000/pretrained_model
```

- **Start programs from that `software` folder.** Python then takes the code from there, and the installed package isn't changed.
- **Without `--model`,** the old VLA demo downloads the model that was published for that arm.
- **To remove it again,** run `git worktree remove ../open-robolab-first-arm` from this repository.

**Keep the recordings of both arms in different folders.** New recordings in an old folder would mix two arms in one training.

## How it was checked

```
pytest software/tests/test_redraw.py
```

Stopping with Ctrl+C and going on was tried with six sessions of the first arm, at full size.

On 2027-01-01 on Linux, on a cloud computer without a graphics card, with Python 3.13, MuJoCo 4.2.0 and LeRobot 0.7.1:

- **64 sessions were repeated without pictures.** Two were also redrawn with pictures at full size, passed the [session check](session-check.md) and became a training copy.
- **The files of the recordings** were the same before and after, to the last bit.
- **The tests** also cover motions that the new arm can't make, sessions that fail, and folders that must not be overwritten.
