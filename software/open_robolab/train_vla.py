"""Tunes the VLA model on recorded sessions (part of module S14).

    python -m open_robolab.prepare_training recordings/vla-tasks
    python -m open_robolab.train_vla recordings/vla-tasks-training

The training itself is LeRobot's. This chooses its settings, corrects how it stores the numbers that change, and
notes what is needed to repeat the run. Explained in docs/vla-training.md.
"""

import argparse
import functools
import json
import logging
import os
import platform
import sys
import time
from importlib.metadata import version
from pathlib import Path

from open_robolab.playback import PlaybackError, count_sessions
from open_robolab.session_writer import NOTES
from open_robolab.vla_model import BASE_MODEL, MISSING

# The published model may change. This is the version of it that every run starts from
BASE_REVISION = "5e8d12a6e2975b0e5e5fce7c8caf47c371d257b6"
STEPS = 20_000
BATCH = 8  # recorded moments per step
SAVE_EVERY = 5_000  # steps
LOG_EVERY = 100
SEED = 1000
CAMERAS = {"observation.images.scene": "observation.images.camera1",  # ours, and what the model calls them
           "observation.images.wrist": "observation.images.camera2"}
JOINTS = 6  # the first numbers of an action. The finger opening follows
JERK_PENALTY = 0.01  # weight of `penalize_jerk`. Small, so that following the demonstrations stays more important
FIRST_ARM = "placeholder"  # of recordings from before the arm had a name
RECORD, LOG = "training.json", "training.log"  # in the folder of the run


def read_copy(folder) -> dict:
    """The notes of a training copy. Raises PlaybackError if `folder` isn't one, or is older than its recordings."""
    folder = Path(folder)
    count_sessions(folder)  # says so if there are none
    try:
        notes = json.loads((folder / NOTES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        notes = {}
    if "made_from" not in notes:
        raise PlaybackError(f"{folder} isn't a training copy. Make one, then train on that folder: "
                            f'python -m open_robolab.prepare_training "{folder}"')
    recordings, info = folder.with_name(notes["made_from"]), "meta/info.json"
    if (recordings / info).exists() and (recordings / info).stat().st_mtime > (folder / info).stat().st_mtime:
        raise PlaybackError(f"{recordings} has newer sessions than the copy. Make it again: "
                            f'python -m open_robolab.prepare_training "{recordings}"')
    return notes


def newest_model(run) -> Path | None:
    """The folder of the model that was saved last in this run, for vla_runner's --model."""
    saved = [path / "pretrained_model" for path in Path(run).glob("checkpoints/*") if path.name.isdigit()]
    return max((path for path in saved if path.is_dir()), key=lambda path: int(path.parent.name), default=None)


def check_arm(model, settings) -> None:
    """Raise ValueError if `model` was tuned here on recordings of another arm.

    The pictures and objects are different then, so it would do badly, and a test of it would be misleading. Nothing is
    known about a model without the notes that the training saves, such as a downloaded one.
    """
    try:
        data = json.loads((Path(model).resolve().parents[2] / RECORD).read_text(encoding="utf-8"))["data"]
    except (OSError, ValueError, IndexError, KeyError):
        return
    tuned_on, ours = data.get("arm", FIRST_ARM), settings.arm["name"]
    if tuned_on != ours:
        raise ValueError(f"{model} was tuned on the {tuned_on} arm, and this is the {ours} arm. Use a model that was "
                         "tuned on this one, or the version of the code with that arm: docs/redraw.md#the-first-arm")


def lerobot_arguments(folder, run, steps, batch, save_every, device) -> list[str]:
    """The options for LeRobot's lerobot-train."""
    folder = Path(folder).resolve()
    return [
        f"--policy.path={BASE_MODEL}",
        f"--policy.pretrained_revision={BASE_REVISION}",
        "--policy.load_vlm_weights=false",  # they are in the model itself, so don't download them again
        f"--policy.device={device}",
        "--policy.push_to_hub=false",  # recordings and model stay on this computer
        "--trackio.enable=false",
        f"--dataset.repo_id=local/{folder.name}",
        f"--dataset.root={folder}",
        f"--rename_map={json.dumps(CAMERAS)}",
        "--accelerator.mixed_precision=bf16",  # calculate in bfloat16, see keep_small_changes
        f"--batch_size={batch}",
        f"--steps={steps}",
        f"--save_freq={save_every}",
        f"--log_freq={LOG_EVERY}",
        f"--seed={SEED}",
        f"--output_dir={Path(run)}",
    ]


def keep_small_changes():
    """Let LeRobot store the numbers that training changes in float32.

    It keeps them in bfloat16, which has only 8 significant bits. Most steps change a number by less than that, so
    the change is rounded away. Calculating in bfloat16 is fine.
    """
    from lerobot.policies.smolvla.smolvlm_with_expert import SmolVLMWithExpertModel

    make = SmolVLMWithExpertModel.__init__
    if hasattr(make, "__wrapped__"):  # done already
        return

    @functools.wraps(make)
    def make_in_float32(self, *args, **options):
        make(self, *args, **options)
        self.lm_expert.float()  # the published numbers are put in afterward

    SmolVLMWithExpertModel.__init__ = make_in_float32


def penalize_jerk(weight):
    """Add a small penalty for sudden changes within an answer to SmolVLA's training.

    From each noisy training example, the model's result also says what its finished answer would be. The penalty is
    the square of how much the acceleration of each joint changes there from row to row (the jerk). The fingers are
    left out, because they should open and close quickly. 0 turns it off.
    """
    from lerobot.policies.smolvla.modeling_smolvla import VLAFlowMatching

    forward = getattr(VLAFlowMatching.forward, "__wrapped__", VLAFlowMatching.forward)

    @functools.wraps(forward)
    def forward_and_penalize(self, images, img_masks, lang_tokens, lang_masks, state, actions, noise=None, time=None):
        noise = self.sample_noise(actions.shape, actions.device) if noise is None else noise
        time = self.sample_time(actions.shape[0], actions.device) if time is None else time
        seen = []
        hook = self.action_out_proj.register_forward_hook(lambda part, given, result: seen.append(result))
        try:
            losses = forward(self, images, img_masks, lang_tokens, lang_masks, state, actions, noise, time)
        finally:
            hook.remove()
        part = time.reshape(-1, 1, 1)  # of noise, from 0 to 1
        joints = slice(0, JOINTS)
        answer = (part * noise + (1 - part) * actions - part * seen[-1])[:, :, joints]
        jerk = answer.diff(n=3, dim=1)
        added = losses.new_zeros(losses.shape)
        added[:, 3:, joints] = jerk.square().to(losses.dtype)  # per row, so that rows after a session's end don't count
        return losses + weight * added

    VLAFlowMatching.forward = forward_and_penalize if weight else forward


def _train(arguments, run, record, jerk_penalty):
    """Run LeRobot's training here, with our corrections, and write `record` and a log to the folder `run`."""
    from lerobot.scripts import lerobot_train
    from lerobot.utils.utils import init_logging

    keep_small_changes()
    penalize_jerk(jerk_penalty)

    def start_log(**options):  # LeRobot calls this once it has accepted the settings and the empty folder
        run.mkdir(parents=True, exist_ok=True)
        if record:
            (run / RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        init_logging(log_file=run / LOG, file_level="INFO", **options)

    def link_newest(folder, link=lerobot_train.update_last_checkpoint):
        try:
            link(folder)
        except OSError:  # Windows allows links only in its developer mode. newest_model works without
            logging.info("Couldn't make the link named last")

    lerobot_train.init_logging, lerobot_train.update_last_checkpoint = start_log, link_newest
    before, sys.argv = sys.argv, ["lerobot-train", *arguments]
    try:
        lerobot_train.train()
    finally:
        sys.argv = before


def main(arguments=None):
    """Tune the published VLA model on a training copy of your recordings."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.train_vla", description=main.__doc__)
    parser.add_argument("folder", nargs="?", default="recordings/vla-tasks-training",
                        help="the copy that prepare_training made (default: %(default)s)")
    parser.add_argument("--to", metavar="FOLDER", default="outputs/vla",
                        help="a new folder for the tuned model (default: %(default)s)")
    parser.add_argument("--steps", type=int, default=STEPS, help="how long to train (default: %(default)s)")
    parser.add_argument("--batch", type=int, default=BATCH,
                        help="recorded moments per step. More need more memory (default: %(default)s)")
    parser.add_argument("--save-every", type=int, default=SAVE_EVERY, metavar="STEPS",
                        help="how often to save the model on the way (default: %(default)s)")
    parser.add_argument("--jerk-penalty", type=float, default=JERK_PENALTY, metavar="WEIGHT",
                        help="how much sudden changes in an answer count against it, 0 for not at all "
                             "(default: %(default)s)")
    parser.add_argument("--device", help="cpu to try it without a graphics card, which is far too slow for a real run")
    parser.add_argument("--resume", action="store_true", help="go on with an interrupted run in the folder of --to, "
                                                              "with its own settings and from its last saved model")
    options = parser.parse_args(arguments)
    if min(options.steps, options.batch, options.save_every) < 1:
        return "--steps, --batch and --save-every must be at least 1"
    if options.jerk_penalty < 0:
        return "--jerk-penalty can't be negative"
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_DATASETS_DISABLE_PROGRESS_BARS", "1")
    run = Path(options.to)
    try:
        import accelerate  # noqa: F401
        import num2words  # noqa: F401  SmolVLA's extra parts
        import torch
        import transformers  # noqa: F401
        import lerobot.scripts.lerobot_train  # noqa: F401
    except ImportError as error:
        return f"Training {MISSING.removeprefix('the VLA ')} ({error})"

    if options.resume:
        model = newest_model(run)
        if not model:
            return f"{run} holds no saved model to go on from. Delete the folder and start without --resume"
        try:  # runs from before the penalty existed had none
            before = json.loads((run / RECORD).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            before = {}
        jerk_penalty = before.get("jerk_penalty", 0.0)
        record, settings = None, ["--resume=true", f"--config_path={model / 'train_config.json'}"]
        print(f"Going on after step {int(model.parent.name)}", flush=True)
    else:
        try:
            notes = read_copy(options.folder)
        except PlaybackError as error:
            return str(error)
        if run.exists():
            return f"{run} exists already. Choose a new folder with --to, or go on with that run with --resume"
        device, jerk_penalty = options.device or "cuda", options.jerk_penalty
        if device.startswith("cuda") and not torch.cuda.is_available():
            return "PyTorch finds no NVIDIA graphics card. See docs/vla-check.md"
        settings = lerobot_arguments(options.folder, run, options.steps, options.batch, options.save_every, device)
        info = json.loads((Path(options.folder) / "meta/info.json").read_text(encoding="utf-8"))
        record = {
            "about": "What Open RoboLab's train_vla started. To repeat it, see docs/vla-training.md",
            "started": time.strftime("%Y-%m-%d %H:%M:%S"),
            "data": {"made_from": notes["made_from"], "sessions": notes["sessions"], "rows": info["total_frames"],
                     "arm": notes.get("settings", {}).get("arm", {}).get("name", FIRST_ARM),
                     **{key: notes[key] for key in ("automatic", "redrawn_from") if key in notes}},
            "lerobot_train": settings,
            "jerk_penalty": jerk_penalty,
            "versions": {"python": platform.python_version(),
                         **{name: version(name) for name in ("lerobot", "torch", "transformers", "accelerate")}},
            "device": torch.cuda.get_device_name() if device.startswith("cuda") else device,
        }
        passes = options.steps * options.batch / info["total_frames"]
        print(f"Training on {info['total_episodes']} sessions, {info['total_frames'] / info['fps']:.0f} s of motion: "
              f"{options.steps} steps, which see each moment about {passes:.1f} times.", flush=True)
        print("The first time, it downloads about 1 GB. Ctrl+C stops it.", flush=True)
    try:
        _train(settings, run, record, jerk_penalty)
    except KeyboardInterrupt:
        if not newest_model(run):
            return "\nStopped before the first model was saved"
        return f'\nStopped. To go on: python -m open_robolab.train_vla --to "{run}" --resume'
    except torch.OutOfMemoryError:
        return "The graphics card's memory was too small. Close other programs that use it, or try --batch 4"
    print(f"\nDone. The log is {run / LOG}. Try the model on a scene that it hasn't seen:\n"
          f'  python -m open_robolab.vla_runner --model "{newest_model(run)}" --scene 1000')
    return 0


if __name__ == "__main__":
    sys.exit(main())
