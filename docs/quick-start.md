# Quick start

Install Open RoboLab, pick up a block with the simulated arm, and then let a trained AI model do it from a typed command. You need a computer with Windows or Linux, internet for the install, a web browser and a keyboard. You don't need any robot parts, Python experience or a graphics card.

![The controls window beside the 3D view, with an orange line from the gripper down to the object below it](images/teleoperation.png)

## 1. Install the tools

You need two free tools: [Git](https://git-scm.com/) downloads this project, and [uv](https://docs.astral.sh/uv/) downloads the right Python for it. Any Python that you already have stays as it is.

**Windows:** open *Command Prompt* from the Start menu, not PowerShell, and run:

```
winget install --id=Git.Git -e
winget install --id=astral-sh.uv -e
```

The first time, `winget` asks whether you agree to its terms. Type `Y` and press Enter.

**Ubuntu:** open a terminal and run:

```
sudo apt install git curl
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then **close the terminal and open a new one,** because the old one doesn't find the new tools.

## 2. Download and install Open RoboLab

Run these from the folder where you want to keep the project:

```
git clone https://github.com/mosmith3asu/open-robolab.git
cd open-robolab
uv venv --seed --python 3.13 .venv
```

The last command makes an *environment*: a folder, `.venv`, that keeps this project's Python apart from everything else. Switch it on:

| System | Command |
|---|---|
| Windows, Command Prompt | `.venv\Scripts\activate.bat` |
| Linux | `source .venv/bin/activate` |

The line you type on now starts with `(.venv)`. Install the package, which takes about 240 MB:

```
pip install -e software
```

## 3. Steer the arm yourself

```
python -m open_robolab.teleoperation
```

Your browser opens with a 3D view of the arm, and a controls window opens in front of it.

1. **Drag the controls window aside** by its title bar, so that you see the arm.
2. **Click the controls window.** Keys count only there.
3. **Hold `A`.** The arm moves to the left, and the letter `A` turns green in the window.
4. **Pick up the green block** with the five steps in [the teleoperation demo](teleoperation.md#pick-up-the-green-block).
5. **Close the controls window** to stop.

At the end, the terminal says how many updates per second the arm made. About 200 of 200 means that your computer keeps up.

## 4. Let the trained model do it

> **There is no model to download for the present arm yet.** We have [trained one](vla-steadiness.md#result), but not published it. The simulation has had a new arm and a green block since 2027-01-01, and [our published model](https://huggingface.co/mosmith3/open-robolab-smolvla) was tuned on the [first arm](redraw.md#the-first-arm), which it still works with. **Until there is a new one, this step works only if you [train a model yourself](vla-training.md).**

In this demo, a [VLA](glossary.md) model, which turns camera pictures and a typed command into motions, moves the arm. It needs a larger install and about 12 GB of free space on Linux, or 8 GB on Windows.

**Only on Windows with an NVIDIA graphics card,** run this first. Otherwise the model runs without the card. Leave it out if you have no such card, because this version then crashes:

```
pip install "torch<2.16" "torchvision<0.30" --index-url https://download.pytorch.org/whl/cu132
```

Then, on every computer:

```
pip install -e "software[vla]"
python -m open_robolab.vla_demo
```

The browser and a window for typing open.

1. **Wait for *Ready*** in the window.
2. **Click the window,** type `put the green block on the yellow square` and press Enter.
3. **Watch the arm** until the window says *Done*.
4. **Type `put the blue cylinder on the yellow square`.** The objects are now in other places.
5. **Close the window** to stop. Escape stops only the arm.

**Without an NVIDIA graphics card, the arm moves in short steps** and stands still between them while the model thinks. A command took two to six minutes on our test computers, instead of some seconds. The model also fails now and then: it finished [38 of 40 test scenes](vla-steadiness.md#result). [More about this demo](vla-demo.md).

## Start it again later

Open a terminal in the `open-robolab` folder and switch the environment on as in step 2. Then start the demo you want with its `python -m` line.

## If something goes wrong

| What you see | What to do |
|---|---|
| `git` or `uv` isn't found | Open a new terminal. If that doesn't help, repeat step 1 |
| `No module named open_robolab` | Switch the environment on, as in step 2 |
| `uv venv` says that `.venv` already exists | You have made the environment before. Switch it on, or add `--clear` to the command to start over |
| PowerShell says that running scripts is disabled | Use Command Prompt |
| No 3D view | Copy the address that the terminal prints into your browser |
| Keys do nothing | Click the controls window. If it says *Stopped*, press Space |
| `opening handshake failed` and many lines after it, in the terminal | Nothing, if the 3D view works. The browser opened a connection and didn't use it |
| *Gave up after 60 answers*, or *Not done* | Type the command again. The model doesn't always succeed |
| The model is slow although you have an NVIDIA card | Check that its [driver](vla-check.md#run-it) is version 580 or newer |
| *the model hasn't answered for 60 s* | Close other programs and start again. Minimize the browser while the model works, because drawing the 3D view can slow it down |
| *... can't be downloaded* | Check your internet connection and free space, then start the demo again |
| Far fewer than 200 updates per second | See [speed](simulated-control.md#speed-on-your-computer) |

On Windows with an ARM processor, see [this note](../software/README.md#install) first.

## Where this was tested

On 2027-01-01, with the first arm and its model, a program ran the commands above and pressed real keys in the real windows. In both demos, the block and the cylinder ended where they should.

| Computer | Steer the arm | Trained model |
|---|---|---|
| **Ubuntu 24.04,** empty, on GitHub's virtual machine | Works, 196 of 200 updates per second | Works, 2 minutes per command |
| **Windows Server 2025,** on GitHub's virtual machine | Works with the browser minimized while the arm moves | Works with the browser minimized, 6 minutes per command |

These computers have no graphics hardware, so the browser draws the 3D view with the processor. On Windows that left too little for the arm: with the view open it made only 19 of 200 updates per second and hardly moved. Windows also needed a [graphics library](https://github.com/pal1000/mesa-dist-win) that a normal computer gets with its graphics driver. Git and Python 3.13 were already there, so their downloads weren't tested.

The steps up to the first demo also ran on Ubuntu 22.04 on 2026-12-25.

**Not tested:** a normal Windows 10 or 11 computer, the Windows install for NVIDIA cards with a real card (it installs, but can't run without one), and other kinds of Linux. On Linux, the trained model has [run on a laptop with an NVIDIA card](vla-steadiness.md#result).

## Where to go next

- [All controls](gamepad-input.md#controls), for the keyboard and a gamepad.
- [Record what you do](teleoperation.md#record) and play it back. This needs a larger install.
- [Build your own demo](teleoperation.md#build-your-own-demo) in a few lines of Python.
- [The software](../software/README.md), to see every part or run the tests.
