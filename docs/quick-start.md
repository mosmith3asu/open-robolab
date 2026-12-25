# Quick start

Install Open RoboLab and pick up a block with the simulated arm. You need a computer with Windows or Linux, internet for the install, a web browser and a keyboard. You don't need any robot parts or Python experience.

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

## 3. Start the demo

```
python -m open_robolab.teleoperation
```

Your browser opens with a 3D view of the arm, and a controls window opens in front of it.

1. **Drag the controls window aside** by its title bar, so that you see the arm.
2. **Click the controls window.** Keys count only there.
3. **Hold `A`.** The arm moves to the left, and the letter `A` turns green in the window.
4. **Pick up the red block** with the five steps in [the teleoperation demo](teleoperation.md#pick-up-the-red-block).
5. **Close the controls window** to stop.

At the end, the terminal says how many updates per second the arm made. About 200 of 200 means that your computer keeps up.

## Start it again later

Open a terminal in the `open-robolab` folder, switch the environment on as in step 2, and start the demo as in step 3.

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
| Far fewer than 200 updates per second | See [speed](simulated-control.md#speed-on-your-computer) |

On Windows with an ARM processor, see [this note](../software/README.md#install) first.

## Where this was tested

On 2026-12-25, every command above was run as written:

- **Ubuntu 22.04,** on GitHub's virtual machine: all steps up to the running demo, which kept 200 updates per second.
- **Ubuntu 24.04,** on a cloud computer that already had the tools: steps 2 and 3, with a real window and browser on a virtual screen. Keys sent by a program picked up the red block and put it down.
- **Windows Server 2025,** on GitHub's virtual machine: all steps. The controls window opened and took a key, but a welcome page of the browser covered the 3D view. With the browser drawing without a graphics card, the arm made only 107 of 200 updates per second. Git and Python 3.13 were already there, so their downloads weren't tested.

**Not tested:** a normal Windows 10 or 11 computer, and other kinds of Linux.

## Where to go next

- [All controls](gamepad-input.md#controls), for the keyboard and a gamepad.
- [Record what you do](teleoperation.md#record) and play it back. This needs a larger install.
- [Build your own demo](teleoperation.md#build-your-own-demo) in a few lines of Python.
- [The software](../software/README.md), to see every part or run the tests.
