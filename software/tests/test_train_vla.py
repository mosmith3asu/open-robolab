"""Training the VLA: what it refuses, what it passes to LeRobot, and that small changes aren't rounded away.

A real training step needs the published model on this computer, so it isn't tested here. See docs/vla-training.md.
"""

import importlib.util
import json
import os

import pytest
from test_recorder import needs_lerobot
from test_vla_runner import has_published_model

from open_robolab import train_vla
from open_robolab.playback import PlaybackError
from open_robolab.prepare_training import SMALLEST_OPENING_SPREAD, SMALLEST_SPREAD, widen_spreads
from open_robolab.settings import load_settings
from open_robolab.train_vla import CAMERAS, RECORD, check_arm, lerobot_arguments, main, newest_model, read_copy

HAS_ALL = all(importlib.util.find_spec(name) for name in ("lerobot", "accelerate", "transformers", "num2words"))
needs_training = pytest.mark.skipif(not HAS_ALL, reason="LeRobot's parts for training aren't installed")


def make_folder(path, notes, changed_s=1000):
    (path / "meta").mkdir(parents=True)
    info = path / "meta/info.json"
    info.write_text(json.dumps({"total_episodes": 2, "total_frames": 600, "fps": 30}))
    (path / "meta/open_robolab.json").write_text(json.dumps(notes))
    os.utime(info, (changed_s, changed_s))
    return path


@pytest.fixture
def copy(tmp_path):
    return make_folder(tmp_path / "tasks-training", {"made_from": "tasks", "sessions": [0, 2]})


def test_only_a_fresh_training_copy_is_accepted(tmp_path, copy):
    assert read_copy(copy)["sessions"] == [0, 2]  # also without the recordings
    recordings = make_folder(tmp_path / "tasks", {"about": "recordings"}, changed_s=500)
    assert read_copy(copy)["sessions"] == [0, 2]
    with pytest.raises(PlaybackError, match="isn't a training copy"):
        read_copy(recordings)
    os.utime(recordings / "meta/info.json", (2000, 2000))
    with pytest.raises(PlaybackError, match="newer sessions"):
        read_copy(copy)
    with pytest.raises(PlaybackError, match="no recorded sessions"):
        read_copy(tmp_path / "nothing")


def test_the_newest_model_is_found_by_its_number(tmp_path):
    assert newest_model(tmp_path) is None
    for step in ("005000", "010000", "last"):
        (tmp_path / "checkpoints" / step / "pretrained_model").mkdir(parents=True)
    (tmp_path / "checkpoints/015000").mkdir()  # stopped while saving
    assert newest_model(tmp_path).parent.name == "010000"


def test_a_model_of_another_arm_is_refused(tmp_path):
    model, settings = tmp_path / "checkpoints/020000/pretrained_model", load_settings()
    model.mkdir(parents=True)
    check_arm(model, settings)  # nothing is known about it
    check_arm("someone/some-model", settings)
    for arm, fits in ((settings.arm["name"], True), ("another", False), (None, False)):  # None: before arms had names
        (tmp_path / RECORD).write_text(json.dumps({"data": {"arm": arm} if arm else {}}))
        if fits:
            check_arm(model, settings)
        else:
            with pytest.raises(ValueError, match="the-first-arm"):
                check_arm(model, settings)


def test_tiny_spreads_are_widened(tmp_path):
    (tmp_path / "meta").mkdir()
    numbers = {"mean": [0.0] * 7, "std": [0.3, 0.2, 0.2, 0.0002, 0.2, 0.3, 0.0]}
    file = tmp_path / "meta/stats.json"
    file.write_text(json.dumps({"observation.state": numbers, "action": numbers, "joint_velocity": numbers}))
    widen_spreads(tmp_path)
    stats = json.loads(file.read_text())
    for name in ("observation.state", "action"):
        assert stats[name] == {"mean": [0.0] * 7,
                               "std": [0.3, 0.2, 0.2, SMALLEST_SPREAD, 0.2, 0.3, SMALLEST_OPENING_SPREAD]}
    assert stats["joint_velocity"] == numbers


@pytest.mark.skipif(HAS_ALL, reason="LeRobot is installed")
def test_without_lerobot_it_says_what_to_install(copy):
    assert "software[vla]" in main([str(copy)])


@needs_training
def test_the_command_refuses_what_cannot_work(tmp_path, copy, monkeypatch):
    import torch

    monkeypatch.setattr(train_vla, "_train", lambda *_: pytest.fail("it started"))
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    run = tmp_path / "run"
    assert "no NVIDIA graphics card" in main([str(copy), "--to", str(run)])
    assert "no saved model" in main(["--to", str(run), "--resume"])
    assert "at least 1" in main([str(copy), "--to", str(run), "--steps", "0"])
    run.mkdir()
    assert "exists already" in main([str(copy), "--to", str(run), "--device", "cpu"])


@needs_training
def test_the_command_starts_and_resumes(tmp_path, copy, monkeypatch, capsys):
    run, started = tmp_path / "run", []
    model = run / "checkpoints/000040/pretrained_model"

    def train(*what):
        started.append(what)
        model.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(train_vla, "_train", train)
    assert main([str(copy), "--to", str(run), "--device", "cpu", "--steps", "40"]) == 0
    arguments, _, record, penalty = started[0]
    assert penalty == record["jerk_penalty"] == train_vla.JERK_PENALTY
    assert "--steps=40" in arguments and record["lerobot_train"] == arguments
    assert record["data"] == {"made_from": "tasks", "sessions": [0, 2], "rows": 600, "arm": "placeholder"}
    shown = {"whole_tasks": 2, "corrections": 1}  # from `demonstrations`, for the labels of the comparison
    assert read_copy(make_folder(tmp_path / "smooth-training", {"made_from": "smooth", "sessions": [0], "automatic": shown}
                                 ))["automatic"] == shown
    assert str(model) in capsys.readouterr().out
    assert main(["--to", str(run), "--resume"]) == 0
    assert started[1][0] == ["--resume=true", f"--config_path={model / 'train_config.json'}"]
    assert started[1][2] is None  # the record of the start stays
    assert started[1][3] == 0  # the run had no penalty, or no record of one
    (run / train_vla.RECORD).write_text(json.dumps({"jerk_penalty": 0.5}))
    assert main(["--to", str(run), "--resume"]) == 0
    assert started[2][3] == 0.5
    assert "negative" in main([str(copy), "--to", str(run), "--jerk-penalty", "-1"])


@needs_training
def test_lerobot_knows_every_option(copy, tmp_path):
    import draccus
    import lerobot.policies  # noqa: F401  so that it knows SmolVLA
    from lerobot.configs.train import TrainPipelineConfig

    arguments = lerobot_arguments(copy, tmp_path / "run", 40, 8, 10, "cpu")
    # --policy.path stands for the published model's own settings, which LeRobot reads from the internet
    arguments = ["--policy.type=smolvla" if a.startswith("--policy.path=") else a for a in arguments]
    settings = draccus.parse(TrainPipelineConfig, args=arguments)
    assert settings.rename_map == CAMERAS
    assert (settings.steps, settings.batch_size, settings.save_freq) == (40, 8, 10)
    assert not settings.policy.push_to_hub and not settings.trackio.enable
    assert settings.accelerator.mixed_precision == "bf16"


@needs_lerobot
@pytest.mark.skipif(not HAS_ALL or not has_published_model(), reason="the published model isn't on this computer")
def test_what_training_changes_is_stored_in_float32(monkeypatch):
    import torch
    from lerobot.configs.policies import PreTrainedConfig
    from lerobot.policies.factory import get_policy_class
    from lerobot.policies.smolvla.smolvlm_with_expert import SmolVLMWithExpertModel

    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(SmolVLMWithExpertModel, "__init__", SmolVLMWithExpertModel.__init__)  # put back afterward
    train_vla.keep_small_changes()
    config = PreTrainedConfig.from_pretrained(train_vla.BASE_MODEL)
    config.device, config.load_vlm_weights = "cpu", False
    policy = get_policy_class(config.type).from_pretrained(train_vla.BASE_MODEL, config=config)
    changing = {part.dtype for part in policy.parameters() if part.requires_grad}
    assert changing == {torch.float32}
    assert torch.bfloat16 in {part.dtype for part in policy.parameters()}  # the rest stays small


@needs_training
def test_only_sudden_changes_of_the_joints_are_penalized(monkeypatch):
    import torch
    from lerobot.policies.smolvla.modeling_smolvla import VLAFlowMatching

    class Simple(torch.nn.Module):
        """Stands in for SmolVLA. It always calculates the same answer, whatever the noise."""

        def __init__(self, answer):
            super().__init__()
            self.action_out_proj, self.answer = torch.nn.Identity(), answer

        def sample_noise(self, shape, device):
            return torch.randn(shape)

        def sample_time(self, count, device):
            return torch.rand(count) * 0.9 + 0.05

        def forward(self, images, img_masks, lang_tokens, lang_masks, state, actions, noise=None, time=None):
            part = time.reshape(-1, 1, 1)
            noisy = part * noise + (1 - part) * actions
            self.action_out_proj((noisy - self.answer) / part)
            return torch.zeros_like(actions)

    monkeypatch.setattr(VLAFlowMatching, "forward", Simple.forward)  # put back afterward
    train_vla.penalize_jerk(0.1)

    def penalty(answer):
        return VLAFlowMatching.forward(Simple(answer), None, None, None, None, None, torch.randn(answer.shape))

    places = torch.linspace(0, 1, 50)
    even = torch.zeros(2, 50, 32)
    even[:, :, :6] = (places + 3 * places ** 2).reshape(1, 50, 1)  # speeds up evenly
    assert penalty(even).max() < 1e-8
    jump = even.clone()
    jump[1, 20:, 2] += 1
    found = penalty(jump)
    assert found[0].max() < 1e-8
    assert found[1, :, 2].nonzero().flatten().tolist() != [] and found[1, 21, 2] == pytest.approx(0.4, rel=1e-3)
    assert found[1, :20, 2].max() < 1e-8 and found[1, 23:, 2].max() < 1e-8  # only at the rows of the jump
    fingers = even.clone()
    fingers[:, 20:, 6] += 1
    assert penalty(fingers).max() < 1e-8
    train_vla.penalize_jerk(0)
    assert VLAFlowMatching.forward is Simple.forward
