# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = ["open-robolab", "lerobot[smolvla]>=0.7,<0.8", "torch>=2.15,<2.16", "torchvision"]
#
# [tool.uv.sources]
# open-robolab = { path = "..", editable = true }
# torch = { index = "pytorch", marker = "sys_platform == 'win32'" }
# torchvision = { index = "pytorch", marker = "sys_platform == 'win32'" }
#
# [[tool.uv.index]]
# name = "pytorch"
# url = "https://download.pytorch.org/whl/cu132"
# explicit = true
# ///
"""Measure whether this computer's graphics card can run the VLA: memory, speed, and memory for tuning.

    uv run software/scripts/check_vla.py

uv reads the lines above and installs everything in a place of its own, so your other Python environments
stay unchanged. The first run downloads several gigabytes. Explained in docs/vla-check.md.

The model gets two pictures of a VLA test scene, the arm's state and the command, as in the demo. It isn't
tuned for this arm yet, so its answers are timed but not used. Nothing moves. The exit code is 1 if no
setting is fast enough within the card's memory, and 2 if the check couldn't run.
"""

import argparse
import gc
import os
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MODEL = "lerobot/smolvla_base"
ROWS_PER_S = 30  # of the recordings, so also the model's actions
ACTIONS_USED = 10  # per answer, of the 50 it gives. The next answer must be ready before they run out
LONGEST_ANSWER_S = ACTIONS_USED / ROWS_PER_S
OLDEST_DRIVER = 580  # for CUDA 13, which the PyTorch version above is built for
BATCH = 8  # recorded moments per tuning step
GB = 1e9
FORMATS = ("float32", "float16", "default")  # default: as published, mostly bfloat16
STEPS = (10, 5)  # rounds of calculation per answer


def driver_problem(cards):
    """What to do if PyTorch can't use the card. cards: what nvidia-smi printed, or None without nvidia-smi."""
    if not cards:
        return "No NVIDIA driver was found. Install one as in docs/vla-check.md, restart, and try again."
    version = cards.splitlines()[0].split(",")[-1].strip()
    if version.split(".")[0].isdigit() and int(version.split(".")[0]) < OLDEST_DRIVER:
        return (f"The NVIDIA driver is version {version}, but {OLDEST_DRIVER} or newer is needed. "
                "Update it as in docs/vla-check.md, restart, and try again.")
    return f"The driver works ({version}), but PyTorch can't use the card. Send this whole output."


def ask_driver():
    program = shutil.which("nvidia-smi")
    if not program:
        return None
    answer = subprocess.run([program, "--query-gpu=name,driver_version", "--format=csv,noheader"],
                            capture_output=True, text=True)
    return answer.stdout.strip() if answer.returncode == 0 else None


def verdict(rows, card_gb, drawing_s=0.0):
    """The setting to use, or None. rows: dicts with worst_s, needed_gb and finite, best quality first."""
    for row in rows:
        if row["finite"] and row["worst_s"] + drawing_s < LONGEST_ANSWER_S and row["needed_gb"] < card_gb:
            return row
    return None


def ending(code):
    """Why a program ended, in words. A crash inside a library gives no Python error, only such a code."""
    if code < 0:
        try:
            return f"crashed with {signal.Signals(-code).name}"
        except ValueError:
            pass
    return f"ended with code {code if abs(code) < 256 else hex(code & 0xFFFFFFFF)}"


def draw(file, beside_model):
    """Save two pictures of a test scene, the arm's state, the command, and the time to draw in seconds."""
    if beside_model:
        import torch

        if torch.cuda.is_available():
            torch.zeros(1, device="cuda")
    import numpy as np

    from open_robolab.robot import make_ready
    from open_robolab.settings import load_settings
    from open_robolab.sim.cameras import SimulatedCameras
    from open_robolab.sim.physics import PhysicsArm
    from open_robolab.sim.scene import TASK_DESK
    from open_robolab.tasks import FIRST_TEST_SCENE, task_scene

    scene = task_scene(FIRST_TEST_SCENE)
    with PhysicsArm(load_settings().arm_description(), desk=TASK_DESK) as arm:
        make_ready(arm)
        arm.place_objects(scene.poses())
        state = arm.reset_scene()
        cameras = SimulatedCameras(arm)
        paint, moment = cameras.painter(), cameras.capture()
        paint(moment)  # the first one also starts the drawing
        times = []
        for _ in range(20):
            start = time.perf_counter()
            pictures = paint(moment)
            times.append(time.perf_counter() - start)
    with open(file, "wb") as target:
        np.savez(target, pictures=np.stack(list(pictures.values())), command=scene.command,
                 state=np.append(state.position_rad, state.finger_opening_m).astype("float32"),
                 drawing_s=statistics.median(times))


def try_drawing(file, opengl=None, beside_model=False):
    """Draw in a program of its own, because a graphics driver can crash the program. Returns what happened."""
    environment = dict(os.environ)
    if opengl:
        environment["MUJOCO_GL"] = opengl
    elif sys.platform == "linux" and not (environment.get("DISPLAY") or environment.get("WAYLAND_DISPLAY")):
        environment.setdefault("MUJOCO_GL", "egl")
    command = [sys.executable, "-X", "faulthandler", __file__, "--draw", str(file)]
    try:
        done = subprocess.run(command + ["--beside-model"] * beside_model, env=environment, timeout=120,
                              capture_output=True, text=True, errors="replace")
    except subprocess.TimeoutExpired:
        return "took longer than 120 s"
    if done.returncode == 0:
        return "works"
    # The innermost lines: a crash report starts with them, an error message ends with them
    lines = done.stderr.strip().splitlines()
    lines = lines[:12] if "Fatal Python error" in done.stderr else lines[-6:]
    return "\n    ".join([ending(done.returncode), *lines])


def scene_pictures(folder):
    """Two pictures, the arm's state, the command, the seconds to draw or None, and what each way of drawing did."""
    import numpy as np

    file, report = Path(folder) / "scene.npz", {}
    ways = {"as usual": None, **({"with EGL": "egl"} if sys.platform == "linux" else {})}
    for name, opengl in ways.items():
        report[name] = try_drawing(file, opengl)
    for name, opengl in ways.items():
        report[f"{name}, in one program with PyTorch"] = try_drawing(Path(folder) / "beside.npz", opengl, True)
    if file.exists():
        with np.load(file) as saved:
            return list(saved["pictures"]), saved["state"], str(saved["command"]), float(saved["drawing_s"]), report
    print("Drawing the scene failed. Using random pictures, which take the model as long.", flush=True)
    pictures = [np.random.default_rng(k).integers(0, 256, (512, 512, 3), "uint8") for k in range(2)]
    return pictures, np.zeros(7, "float32"), "put the green block on the yellow square", None, report


class Model:
    """The published model, set up for this arm's pictures, state and actions."""

    def __init__(self, number_format, device):
        import torch
        from lerobot.configs.policies import PreTrainedConfig
        from lerobot.configs.types import FeatureType, PolicyFeature
        from lerobot.policies.factory import get_policy_class, make_pre_post_processors

        config = PreTrainedConfig.from_pretrained(MODEL)
        config.device = str(device)
        self.cameras = [name for name, feature in config.input_features.items()
                        if feature.type == FeatureType.VISUAL][:2]
        config.input_features = {"observation.state": PolicyFeature(type=FeatureType.STATE, shape=(7,)),
                                 **{name: PolicyFeature(type=FeatureType.VISUAL, shape=(3, 512, 512))
                                    for name in self.cameras}}
        config.output_features = {"action": PolicyFeature(type=FeatureType.ACTION, shape=(7,))}
        self.policy = get_policy_class(config.type).from_pretrained(MODEL, config=config)
        if number_format == "float32":
            self.policy.float()
        elif number_format == "float16":  # only the parts published in bfloat16, the rest stays float32
            for part in self.policy.parameters():
                if part.dtype == torch.bfloat16:
                    part.data = part.data.half()
        self.policy.to(device)
        # Tuning replaces these by the average and spread of the recordings
        unchanged = {name: {"mean": torch.zeros(7), "std": torch.ones(7)} for name in ("observation.state", "action")}
        self.before, self.after = make_pre_post_processors(config, dataset_stats=unchanged)
        self.config, self.device, self.torch = config, device, torch

    def inputs(self, pictures, state, command, copies=1):
        torch = self.torch
        batch = {"observation.state": torch.from_numpy(state).repeat(copies, 1), "task": [command] * copies}
        for name, picture in zip(self.cameras, pictures):
            batch[name] = (torch.from_numpy(picture.copy()).permute(2, 0, 1).float() / 255).repeat(copies, 1, 1, 1)
        return batch

    def answer(self, pictures, state, command, noise):
        """From pictures in the computer's memory to actions there, as the arm's program needs it."""
        batch = self.before(self.inputs(pictures, state, command))
        return self.after(self.policy.predict_action_chunk(batch, noise=noise)).float().cpu()

    def tune(self, pictures, state, command, steps):
        """Seconds per tuning step, on made-up actions. The weights are thrown away afterward."""
        torch, config = self.torch, self.config
        batch = self.inputs(pictures, state, command, BATCH)
        batch["action"] = torch.zeros(BATCH, config.chunk_size, 7)
        batch["action_is_pad"] = torch.zeros(BATCH, config.chunk_size, dtype=torch.bool)
        self.policy.train()
        optimizer = torch.optim.AdamW([p for p in self.policy.parameters() if p.requires_grad], lr=1e-5)
        times = []
        for _ in range(steps):
            start = time.perf_counter()
            loss = self.policy.forward(self.before(dict(batch)))[0]
            loss.backward()
            optimizer.step()
            optimizer.zero_grad()
            loss.item()  # waits for the card
            times.append(time.perf_counter() - start)
        return statistics.median(times[1:])


class Card:
    """Memory of the graphics card. Counts everything on it, also the screen and other programs."""

    def __init__(self, torch, device):
        self.torch, self.on = torch, device.type == "cuda"
        if self.on:
            torch.zeros(1, device=device)  # so that the card's own overhead is there from the start
        self.total_gb = torch.cuda.mem_get_info()[1] / GB if self.on else float("inf")
        self.before_gb = self.used_gb()

    def used_gb(self):
        if not self.on:
            return 0.0
        free, total = self.torch.cuda.mem_get_info()
        return (total - free) / GB

    def clear(self):
        gc.collect()
        if self.on:
            self.torch.cuda.empty_cache()
            self.torch.cuda.reset_peak_memory_stats()

    def model_gb(self):
        """The most that PyTorch held at once since clear(). It keeps that until the next clear()."""
        return self.torch.cuda.max_memory_reserved() / GB if self.on else 0.0

    def needed_gb(self):
        """Everything together. More than total_gb is possible: Windows moves the excess to the slow main memory."""
        return max(self.used_gb(), self.before_gb + self.model_gb())


def main():
    """Do the check in a second program, so that a crash there is reported and not silent."""
    if "--draw" in sys.argv or "--worker" in sys.argv:
        return measure()
    code = subprocess.run([sys.executable, "-X", "faulthandler", __file__, "--worker", *sys.argv[1:]]).returncode
    if code not in (0, 1, 2):
        print(f"\nThe check {ending(code)}. Send this whole output.")
        return 2
    return code


def measure():
    parser = argparse.ArgumentParser(description="Check whether this graphics card can run the VLA.")
    parser.add_argument("--processor", action="store_true",
                        help="try the program without a graphics card. Slow, and says nothing about a card")
    for name in ("--worker", "--beside-model"):  # for the program itself
        parser.add_argument(name, action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--draw", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.draw:
        return draw(options.draw, options.beside_model)
    cards = ask_driver()
    try:
        import torch
    except ImportError:
        sys.exit("PyTorch isn't installed. Start this with: uv run software/scripts/check_vla.py")
    if not options.processor and not torch.cuda.is_available():
        print(driver_problem(cards))
        return 2
    device = torch.device("cpu" if options.processor else "cuda")
    repeats, warm_up = (2, 1) if options.processor else (30, 3)
    print("The first run downloads the model, about 3 GB.", flush=True)
    print("Drawing the scene", flush=True)
    with tempfile.TemporaryDirectory() as folder:
        pictures, state, command, drawing_s, drawing_report = scene_pictures(folder)
    print("Starting the card" if options.processor is False else "Starting without a card", flush=True)
    card = Card(torch, device)
    print("Loading the model", flush=True)
    noise = torch.randn(1, 50, 32, generator=torch.Generator().manual_seed(0))
    rows, reference, failures = [], {}, []
    for number_format in FORMATS[:1] if options.processor else FORMATS:
        model = None
        try:
            card.clear()
            model = Model(number_format, device)
            for steps in STEPS:
                model.config.num_steps = steps
                times = []
                for k in range(warm_up + repeats):
                    start = time.perf_counter()
                    actions = model.answer(pictures, state, command, noise)
                    times.append(time.perf_counter() - start)
                times = times[warm_up:]
                reference.setdefault(steps, actions)
                rows.append({"format": number_format, "steps": steps, "typical_s": statistics.median(times),
                             "worst_s": max(times), "model_gb": card.model_gb(), "needed_gb": card.needed_gb(),
                             "finite": bool(actions.isfinite().all()),
                             "difference": float((actions - reference[steps]).abs().max())})
                print(f"Measured {number_format}, {steps} steps", flush=True)
        except torch.OutOfMemoryError:
            failures.append(f"{number_format}: the card's memory was too small")
    tuning = []
    for number_format in ("float32",) if options.processor else ("float32", "default"):
        model = None  # frees the memory of the last one
        try:
            card.clear()
            model = Model(number_format, device)
            seconds = model.tune(pictures, state, command, 2 if options.processor else 6)
            tuning.append((number_format, f"{seconds:.2f} s per step, {card.needed_gb():.1f} GB on the card"
                           + (", more than it has" if card.needed_gb() > card.total_gb else "")))
        except torch.OutOfMemoryError:
            tuning.append((number_format, "the card's memory was too small"))
        print(f"Measured tuning, {number_format}", flush=True)

    print("\n===== Copy from here =====")
    print(f"System: {platform.system()} {platform.release()}, Python {platform.python_version()}, "
          f"PyTorch {torch.__version__}")
    print(f"Card: {cards or 'none'}" if card.on else "Card: not used, --processor")
    if card.on:
        print(f"Card memory: {card.total_gb:.1f} GB, {card.before_gb:.1f} GB in use before the model")
    print("Drawing two pictures: " + ("failed" if drawing_s is None else f"{drawing_s * 1000:.0f} ms"))
    for way, outcome in drawing_report.items():
        print(f"  {way}: {outcome}")
    print("\nOne answer:")
    print("format    steps  typical ms  worst ms  model GB  all on card GB  largest difference")
    for row in rows:
        print(f"{row['format']:<9} {row['steps']:>5}  {row['typical_s'] * 1000:>10.0f}  {row['worst_s'] * 1000:>8.0f}  "
              f"{row['model_gb']:>8.2f}  {row['needed_gb']:>14.2f}  "
              + (f"{row['difference']:>18.4f}" if row["finite"] else "    invalid numbers"))
    for failure in failures:
        print(failure)
    print(f"\nTuning, {BATCH} moments per step:")
    for number_format, text in tuning:
        print(f"{number_format:<9} {text}")
    best = verdict(rows, card.total_gb, drawing_s or 0.0)
    print()
    if options.processor:
        print("RESULT: none, because no graphics card was used")
    elif best:
        print(f"RESULT: fast enough, with {best['format']} and {best['steps']} steps "
              f"(limit {LONGEST_ANSWER_S * 1000:.0f} ms with drawing)")
    else:
        print(f"RESULT: no setting stayed under {LONGEST_ANSWER_S * 1000:.0f} ms within the card's memory")
    print("===== to here =====")
    return 0 if best or options.processor else 1


if __name__ == "__main__":
    sys.exit(main())
