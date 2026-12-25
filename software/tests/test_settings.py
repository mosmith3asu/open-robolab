"""Tests for open_robolab.settings.

The comparisons with the hardware data need the repository.
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from open_robolab.kinematics import Kinematics
from open_robolab.robot import JointCommand, make_ready
from open_robolab.settings import SettingsError, load_settings, main
from open_robolab.sim.no_physics import NoPhysicsArm

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "software/scripts"))
import build_settings as build  # noqa: E402


@pytest.fixture
def write(tmp_path):
    def write_file(content, encoding="utf-8"):
        path = tmp_path / "my_testbed.json"
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding=encoding)
        return path
    return write_file


# --- The testbed as designed --------------------------------------------------

def test_file_matches_the_hardware_data():
    assert build.OUTPUT.read_text(encoding="utf-8") == build.build_text(), "run software/scripts/build_settings.py"


def test_speeds_match_the_published_table():
    text = (REPO / "docs/joint-loads.md").read_text(encoding="utf-8")
    table = re.findall(r"^\| (J\d) [A-Z][^|]*\|[^|]*\|[^|]*\| ([\d.]+) \|", text, flags=re.MULTILINE)
    assert len(table) == 6
    assert load_settings().speed_limits_rad_s == {name: float(speed) for name, speed in table}


def test_simulated_arm_is_built_from_the_settings():
    settings = load_settings()
    with NoPhysicsArm(settings.arm_description(), real_time=False) as arm:
        make_ready(arm)
        limits = np.array(list(settings.position_limits_rad.values())).T
        for target, opening in zip(limits, (0.0, settings.max_finger_opening_m)):
            arm.send_command(JointCommand(0.0, target, np.zeros(6), opening))
            for _ in range(1000):
                state = arm.next_state()
            np.testing.assert_allclose(state.position_rad, target)
            assert state.finger_opening_m == pytest.approx(opening)


def test_kinematics_takes_the_settings():
    settings = load_settings()
    arm = Kinematics(settings.arm, settings.position_limits_rad)
    np.testing.assert_allclose(arm.upper_rad, settings.arm_description().max_position_rad)


# --- Your own file ------------------------------------------------------------

def test_own_file_changes_only_what_it_names(write):
    path = write({"about": "my desk", "limits": {"position_rad": {"J1": [-0.5, 0.6]}, "speed_rad_s": {"J3": 1}},
                  "desk": {"max_m": [0.6, 0.45]}})
    default, mine = load_settings(), load_settings(path)
    assert mine.position_limits_rad == {**default.position_limits_rad, "J1": (-0.5, 0.6)}
    assert mine.speed_limits_rad_s == {**default.speed_limits_rad_s, "J3": 1}
    assert mine.desk_max_m == (0.6, 0.45)
    assert (mine.arm, mine.desk_min_m, mine.provisional) == (default.arm, default.desk_min_m, default.provisional)
    assert mine.arm_description().min_position_rad[0] == -0.5
    assert load_settings() == default


def test_a_value_you_set_is_no_longer_provisional(write):
    settings = load_settings(write({"gripper": {"max_opening_m": 0.05}}))
    assert settings.max_finger_opening_m == 0.05
    assert "gripper.max_opening_m" not in settings.provisional


def test_file_from_a_windows_editor(write):
    assert load_settings(write('{\r\n"gripper": {"max_opening_m": 0}\r\n}', "utf-8-sig")).max_finger_opening_m == 0


@pytest.mark.parametrize("content, words", [
    ({"limit": {}}, "limit: unknown name. Did you mean limits?"),
    ({"limits": {"position_rad": {"J7": [0, 1]}}}, "limits.position_rad.J7: unknown name"),
    ({"limits": {"position_rad": {"J1": [-50, 50]}}}, "limits.position_rad.J1: [-50, 50] is outside"),
    ({"limits": {"position_rad": {"J1": [0.5, -0.5]}}}, "J1: the first value must be below the second"),
    ({"limits": {"position_rad": {"J1": [0.5]}}}, "J1: must be 2 numbers"),
    ({"limits": {"position_rad": {"J1": 0.5}}}, "J1: must be 2 numbers"),
    ({"limits": {"position_rad": {"J1": ["0", 1]}}}, "J1: must be 2 numbers"),
    ({"limits": {"speed_rad_s": {"J3": 9}}}, "limits.speed_rad_s.J3: 9 must be above 0 and at most 3.03"),
    ({"limits": {"speed_rad_s": {"J3": 0}}}, "limits.speed_rad_s.J3"),
    ({"limits": {"speed_rad_s": {"J3": True}}}, "J3: must be a number, not true"),
    ({"limits": {"tool_speed_m_s": 0.3}}, "limits.tool_speed_m_s: 0.3 must be above 0 and at most 0.25 m/s"),
    ({"limits": {"tool_speed_m_s": 0}}, "limits.tool_speed_m_s"),
    ({"limits": 3}, "limits: must be a group"),
    ('{"gripper": {"max_opening_m": NaN}}', "gripper.max_opening_m: must be a number"),
    ({"gripper": {"max_opening_m": 80}}, "gripper.max_opening_m: 80 must be from 0 to 0.5, in meters"),
    ({"gripper": {"max_opening_m": -0.01}}, "gripper.max_opening_m"),
    ({"desk": {"max_m": [500, 450]}}, "must be in meters"),
    ({"desk": {"min_m": [0.1, -0.7]}}, "must have the arm's base"),
    ({"obstacles": {"left_clamp": {"min_m": [-130, 30, -170]}}}, "obstacles.left_clamp: [-130, 30, -170] to"),
    ({"obstacles": {"left_clamp": {"max_m": [-0.2, 0.05, 0.03]}}}, "each value of min_m"),
    ({"obstacles": {"lamp": {}}}, "obstacles.lamp: unknown name"),
    ({"arm": {"lengths_m": {"shoulder_to_elbow": 0.2}}}, "arm: can't be changed here"),
    ('{"gripper": {},\n "desk": {},,}', "line 2"),
    ('{"gripper": {}, "gripper": {}}', "'gripper' is given twice"),
    ("[]", "must start with {"),
    ("", "not valid JSON"),
])
def test_mistakes_are_reported(write, content, words):
    path = write(content)
    with pytest.raises(SettingsError) as error:
        load_settings(path)
    assert words in str(error.value)
    assert str(path) in str(error.value)


def test_all_mistakes_are_reported_at_once(write):
    path = write({"limits": {"speed_rad_s": {"J1": 9, "J2": "fast"}}, "griper": {}})
    with pytest.raises(SettingsError) as error:
        load_settings(path)
    assert all(words in str(error.value) for words in ("J1", "J2", "griper"))


def test_missing_file_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_settings(tmp_path / "missing.json")


def test_check_from_the_command_line(write, capsys):
    assert main([]) == 0
    assert "J1: -0.873 to 0.873 rad, up to 1.56 rad/s" in capsys.readouterr().out
    assert "J3" in main([str(write({"limits": {"speed_rad_s": {"J3": 9}}}))])
