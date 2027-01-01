"""Runs the VLA model. vla_runner.py starts this as a second program, so that it can't slow the arm's loop.

It reads pickled messages from its input: first a description, then one question at a time, with the task in
words, where the arm is, and what the cameras captured. For each it writes one line of JSON to its output:
ready, actions or failed. It ends when the input ends. Explained in docs/vla-runner.md.
"""

import json
import os
import pickle
import sys
import time
import warnings

import numpy as np

BASE_MODEL = "lerobot/smolvla_base"  # as published, not tuned on this arm
MISSING = 'the VLA needs LeRobot, with Python 3.12 to 3.14: pip install -e "software[vla]"'
NUMBER_FORMATS = ("float32", "float16")  # float16: only the parts that were published in bfloat16

# A model learns with numbers around 0, and its recordings say how to turn those into angles. The published
# model has none for this arm, so it gets the mean and spread of a script that did the tasks in scenes 0 to 11.
# Then its motions, which mean nothing, at least stay around the task area. Joints in rad, then the opening in m
STAND_IN_MEAN = (0.0, 0.49, 1.65, 0.0, 1.0, 0.0, 0.063)
STAND_IN_SPREAD = (0.33, 0.23, 0.16, 0.05, 0.22, 0.33, 0.014)

EASE_ROWS = 10  # a joined answer changes over from the one before to its own within these rows. Chosen, not tuned


def hold_shares(rows, kept, known):
    """How much each row of a joined answer is held to the one before, from 1 to 0.

    kept: the rows that pass while the model thinks. The arm follows the old answer there, so they are held fully.
    known: how many rows the old answer still had.
    """
    shares = np.clip((kept + EASE_ROWS + 1 - np.arange(1, rows + 1)) / (EASE_ROWS + 1), 0, 1)
    return np.where(np.arange(rows) < known, shares, 0.0)


class Model:
    """A SmolVLA model, or another one that LeRobot can load, for an arm with `size` numbers per action.

    model: a name on huggingface.co, or a folder with a model that LeRobot's training saved.
    device: "cuda", "cpu", or None to use a graphics card if there is one.
    number_format: one of NUMBER_FORMATS, or None for the model's own.
    steps: how many steps to calculate per answer, or None for the model's own number.
    """

    def __init__(self, model, size, cameras, device=None, number_format=None, steps=None):
        import torch
        from lerobot.configs.policies import PreTrainedConfig
        from lerobot.policies.factory import get_policy_class, make_pre_post_processors

        self._torch, self._cameras = torch, tuple(cameras)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        if self.device.startswith("cuda") and not torch.cuda.is_available():
            raise ValueError("PyTorch finds no NVIDIA graphics card. See docs/vla-runner.md")
        if self.device == "cpu" and "OMP_NUM_THREADS" not in os.environ:
            # Leave a core for the arm and the browser. PyTorch's threads wait for each other, so a single one
            # without a core makes an answer take many times as long
            torch.set_num_threads(max(1, min(torch.get_num_threads(), os.cpu_count() - 1)))
        config = PreTrainedConfig.from_pretrained(model)
        config.device = self.device
        if hasattr(config, "load_vlm_weights"):
            config.load_vlm_weights = False  # they are in the model itself, so don't download them again
        if steps is not None:
            if not hasattr(config, "num_steps"):
                raise ValueError(f"the number of steps of a {config.type} model can't be set")
            config.num_steps = steps
        self.tuned = model != BASE_MODEL
        if not self.tuned:
            self._fit_to_arm(config, size)
        # Only the actions are compared: training keeps the published model's note of 6 numbers per state, whatever it got
        action = (config.output_features or {}).get("action")
        there = action.shape[0] if action else 0
        if there != size:
            raise ValueError(f"the model gives {there} numbers per action, but this arm needs {size}. "
                             "It has to be tuned on recordings of this arm")

        self._policy = get_policy_class(config.type).from_pretrained(model, config=config)
        if number_format == "float32":
            self._policy.float()
        elif number_format == "float16":  # as measured by scripts/check_vla.py
            for part in self._policy.parameters():
                if part.dtype == torch.bfloat16:
                    part.data = part.data.half()
        if self.tuned:
            self._before, self._after = make_pre_post_processors(
                config, model, preprocessor_overrides={"device_processor": {"device": self.device}})
        else:
            numbers = {"mean": torch.tensor(STAND_IN_MEAN), "std": torch.tensor(STAND_IN_SPREAD)}
            self._before, self._after = make_pre_post_processors(
                config, dataset_stats={"observation.state": numbers, "action": numbers})
        self._noise = self._held = None
        self.can_join = config.type == "smolvla"
        if self.can_join:
            self._policy.model.denoise_step = self._hold_to_previous(self._policy.model.denoise_step)

    def start_again(self, seed):
        """Make the random numbers from now on the same as after any other call with this seed."""
        self._torch.manual_seed(seed)

    def _hold_to_previous(self, denoise_step):
        """Pull each step of SmolVLA's calculation toward the answer before, as far as `hold_shares` says.

        This is "convex blending" from https://arxiv.org/abs/2612.10747. The model still calculates the other rows
        to fit the ones that are held, which mixing two finished answers can't do.
        """
        def step(x_t, timestep, **options):
            velocity = denoise_step(x_t=x_t, timestep=timestep, **options)
            if self._held is None:
                return velocity
            previous, shares = self._held
            time = timestep.reshape(-1, 1, 1)  # from 1, only noise, to 0, the answer
            answer = x_t - time * velocity  # where this step thinks that it will end
            size = previous.shape[-1]
            answer[..., :size] += shares * (previous - answer[..., :size])
            return (x_t - answer) / time

        return step

    def _fit_to_arm(self, config, size):
        """Let the published model take this arm's numbers and the names of our cameras."""
        from lerobot.configs.types import FeatureType, PolicyFeature

        if size != len(STAND_IN_MEAN):
            raise ValueError(f"the published model can only be tried with {len(STAND_IN_MEAN) - 1} joints and a gripper")
        config.input_features = {
            "observation.state": PolicyFeature(type=FeatureType.STATE, shape=(size,)),
            **{f"observation.images.{name}": PolicyFeature(type=FeatureType.VISUAL, shape=(3, 512, 512))
               for name in self._cameras}}
        config.output_features = {"action": PolicyFeature(type=FeatureType.ACTION, shape=(size,))}

    def answer(self, task, state, pictures, previous=None, kept=0) -> np.ndarray:
        """What to do next: one row per 1/30 s, each with the joint angles in rad and the finger opening in m.

        pictures: a height x width x 3 array of 8-bit color per camera name.
        previous: the rows that are left of the answer before, from the row after this moment, to go on from
            there. None to start afresh.
        kept: how many of them the arm will have followed when this answer comes.
        """
        torch = self._torch
        join = self.can_join and previous is not None and len(previous) > 0
        question = self._before({
            "task": task,
            "observation.state": torch.tensor(np.asarray(state), dtype=torch.float32),
            **{f"observation.images.{name}": torch.from_numpy(np.array(pictures[name])).permute(2, 0, 1).float() / 255
               for name in self._cameras},
            **({"action": torch.tensor(np.asarray(previous), dtype=torch.float32)} if join else {}),
        })
        previous = question.pop("action", None)  # now in the model's own numbers
        # A model leaves out cameras that it doesn't get, without saying so
        used = [name for name in self._policy.config.image_features if name in question]
        if len(used) != len(self._cameras):
            raise ValueError(f"the model wants the cameras {', '.join(self._policy.config.image_features)}, "
                             f"but got {', '.join(self._cameras)}")
        options = {}
        if self.can_join:
            config = self._policy.config
            rows, self._held = config.chunk_size, None
            if join:
                previous = previous.reshape(1, -1, previous.shape[-1])[:, :rows].to(self.device, torch.float32)
                known = previous.shape[1]
                # The noise decides which of several good ways the model takes. So each moment keeps its noise
                self._noise = torch.roll(self._noise, known - rows, dims=1)
                shares = torch.tensor(hold_shares(rows, kept, known), dtype=torch.float32, device=self.device)
                self._held = (torch.nn.functional.pad(previous, (0, 0, 0, rows - known)), shares.reshape(1, -1, 1))
            else:
                self._noise = torch.randn(1, rows, config.max_action_dim, device=self.device)
            options["noise"] = self._noise
        with torch.no_grad():
            rows = self._after(self._policy.predict_action_chunk(question, **options))
        return rows[0].float().cpu().numpy()


def main():
    # Libraries print to the output too, so keep it for our messages and send theirs to the error output
    answers = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)

    def answer(kind, content):
        print(json.dumps([kind, content]), file=answers, flush=True)

    if sys.platform == "linux":
        os.nice(10)  # the arm's loop goes first. On Windows, the runner sets this
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            os.environ.setdefault("MUJOCO_GL", "egl")  # draw without a screen
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    warnings.filterwarnings("ignore")
    try:
        about = pickle.load(sys.stdin.buffer)
        try:
            import lerobot.policies.factory  # noqa: F401
            import num2words  # noqa: F401  SmolVLA's extra parts
            import transformers
        except ImportError as error:
            raise RuntimeError(f"{MISSING} ({error})") from None
        transformers.logging.set_verbosity_error()
        painter = about["painter"] or (lambda moment: moment)
        model = Model(about["model"], len(about["state"]), about["cameras"], about["device"], about["number_format"],
                      about["steps"])

        def think(task, state, moment, previous=None, kept=0):
            start_s = time.perf_counter()
            rows = model.answer(task, state, painter(moment), previous, kept)
            return rows, time.perf_counter() - start_s

        # The first answer takes longer, and shows now if something doesn't work here
        for _ in range(2):
            rows, seconds = think("get ready", about["state"], about["moment"])
        if about["seed"] is not None:
            model.start_again(about["seed"])
        answer("ready", {"rows": len(rows), "seconds": seconds, "device": model.device, "tuned": model.tuned})
        while True:
            try:
                question = pickle.load(sys.stdin.buffer)
            except EOFError:
                return 0
            rows, seconds = think(question["task"], question["state"], question["moment"], question["previous"],
                                  question["kept"])
            if not np.isfinite(rows).all():
                raise RuntimeError("the model's answer has numbers that aren't finite. Try another number format")
            answer("actions", {"number": question["number"], "rows": rows.tolist(), "seconds": seconds})
    except EOFError:  # the runner ended before it said what to do
        return 1
    except Exception as error:
        import traceback

        if not isinstance(error, (RuntimeError, ValueError)):
            traceback.print_exc()
        answer("failed", str(error) or type(error).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
