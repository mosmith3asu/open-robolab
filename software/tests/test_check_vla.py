"""The graphics card check for the VLA: its advice and its verdict. The model itself isn't loaded here."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
check_vla = pytest.importorskip("check_vla", reason="needs the repository")


def row(**changes):
    return {"format": "float32", "steps": 10, "worst_s": 0.2, "needed_gb": 3.0, "finite": True, **changes}


@pytest.mark.parametrize("cards, words", [
    (None, "No NVIDIA driver"),
    ("", "No NVIDIA driver"),
    ("NVIDIA GeForce RTX 2080 SUPER, 535.183.01", "580 or newer is needed"),
    ("NVIDIA GeForce RTX 2080 SUPER, 595.71", "PyTorch can't use the card"),
])
def test_says_what_is_wrong_with_the_driver(cards, words):
    assert words in check_vla.driver_problem(cards)


def test_picks_the_first_setting_that_is_good_enough():
    slow, invalid, large = row(worst_s=0.4), row(finite=False), row(needed_gb=9.0)
    good, also_good = row(steps=5), row(worst_s=0.1)
    assert check_vla.verdict([slow, invalid, large, good, also_good], 8.0) is good
    assert check_vla.verdict([slow, invalid, large], 8.0) is None


def test_drawing_the_pictures_counts():
    assert check_vla.verdict([row(worst_s=0.3)], 8.0, drawing_s=0.01)
    assert check_vla.verdict([row(worst_s=0.3)], 8.0, drawing_s=0.05) is None


def test_counts_memory_that_no_longer_fits_the_card():
    """Windows moves it to the main memory, where only PyTorch's own count shows it."""
    cuda = SimpleNamespace(mem_get_info=lambda: (7.0e9, 8.0e9), max_memory_reserved=lambda: 7.5e9)
    card = check_vla.Card(SimpleNamespace(cuda=cuda, zeros=lambda *a, **k: None), SimpleNamespace(type="cuda"))
    assert card.before_gb == pytest.approx(1.0)
    assert card.needed_gb() == pytest.approx(8.5)


def test_a_crash_while_drawing_is_reported(monkeypatch, tmp_path):
    crash = "import os, sys; sys.stderr.write('Fatal Python error: Segmentation fault'); sys.stderr.flush(); os.abort()"
    program = tmp_path / "crash.py"
    program.write_text(crash, encoding="utf-8")
    monkeypatch.setattr(check_vla, "__file__", str(program))
    report = check_vla.try_drawing(tmp_path / "scene.npz")
    assert "Segmentation fault" in report and ("SIGABRT" in report or "code" in report)
    pictures, state, command, drawing_s, _ = check_vla.scene_pictures(tmp_path)
    assert pictures[0].shape == (512, 512, 3) and len(state) == 7 and command and drawing_s is None


def test_names_how_a_program_ended():
    if sys.platform != "win32":
        assert check_vla.ending(-11) == "crashed with SIGSEGV"
    assert check_vla.ending(3221225477) == "ended with code 0xc0000005"
