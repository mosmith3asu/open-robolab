"""The testbed settings (module S1): one description of the arm, its limits, the gripper, the desk and obstacles.

    settings = load_settings()                   # the testbed as designed
    settings = load_settings("my_testbed.json")  # the same, with the changes in your file
    arm = NoPhysicsArm(settings.arm_description())

The files are explained in docs/settings.md. To check yours, run
`python -m open_robolab.settings my_testbed.json`. Units are SI and radians.
"""

import difflib
import json
import math
import sys
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from open_robolab.robot import ArmDescription

# Larger values are surely millimeters
_LARGEST_OPENING_M = 0.5
_LARGEST_DESK_M = 10.0


class SettingsError(ValueError):
    """A settings file has mistakes. The message lists all of them."""


@dataclass(frozen=True)
class Settings:
    """Dictionaries are by joint name, from the base to the tool."""

    arm: dict  # the arm as designed: "lengths_m" and "joints", in the form that Kinematics takes
    position_limits_rad: dict[str, tuple[float, float]]
    speed_limits_rad_s: dict[str, float]
    tool_speed_limit_m_s: float  # for the grasp point and every joint on the way to it
    max_finger_opening_m: float  # 0 if no gripper is fitted
    desk_min_m: tuple[float, float]  # x and y in the arm's base frame
    desk_max_m: tuple[float, float]
    obstacles_m: dict[str, tuple[tuple, tuple]]  # boxes that the arm must not touch: lowest and highest x, y, z
    provisional: dict[str, str]  # values that are only assumed so far, and why

    def arm_description(self) -> ArmDescription:
        """What the robot interface needs to know, with the limits in force on this desk."""
        low, high = zip(*self.position_limits_rad.values())
        return ArmDescription(
            joint_names=tuple(self.position_limits_rad),
            min_position_rad=low,
            max_position_rad=high,
            max_velocity_rad_s=list(self.speed_limits_rad_s.values()),
            max_finger_opening_m=self.max_finger_opening_m,
        )


def load_settings(path=None) -> Settings:
    """The testbed as designed, with the changes in the file at `path` if there is one.

    Raises SettingsError if that file has mistakes.
    """
    data = json.loads(resources.files("open_robolab").joinpath("testbed.json").read_text(encoding="utf-8"))
    problems = []
    top_tool_speed = data["limits"]["tool_speed_m_s"]
    if path is not None:
        changes = _read(path)
        changes.pop("about", None)
        if "arm" in changes:
            del changes["arm"]
            problems.append("arm: can't be changed here, because the simulated arm wouldn't follow. "
                            "See docs/settings.md")
        provisional = data.pop("provisional")
        changed = _merge(data, changes, "", problems)
        data["provisional"] = {name: why for name, why in provisional.items() if name not in changed}
    _check(data, top_tool_speed, problems)
    if problems:
        raise SettingsError(f"{path or 'testbed.json'} has mistakes:\n" + "\n".join(f"- {p}" for p in problems))

    limits, desk = data["limits"], data["desk"]
    return Settings(
        arm=data["arm"],
        position_limits_rad={name: tuple(limit) for name, limit in limits["position_rad"].items()},
        speed_limits_rad_s=limits["speed_rad_s"],
        tool_speed_limit_m_s=limits["tool_speed_m_s"],
        max_finger_opening_m=data["gripper"]["max_opening_m"],
        desk_min_m=tuple(desk["min_m"]),
        desk_max_m=tuple(desk["max_m"]),
        obstacles_m={name: (tuple(box["min_m"]), tuple(box["max_m"])) for name, box in data["obstacles"].items()},
        provisional=data["provisional"],
    )


def _read(path):
    def no_repeats(pairs):
        names = [name for name, _ in pairs]
        for name in names:
            if names.count(name) > 1:
                raise SettingsError(f"{path}: {name!r} is given twice in the same place")
        return dict(pairs)

    try:
        # Some Windows editors put a mark at the start of the file, which "utf-8-sig" skips
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=no_repeats)
    except json.JSONDecodeError as error:
        raise SettingsError(f"{path}, line {error.lineno}, column {error.colno}: not valid JSON. {error.msg}") from None
    except UnicodeDecodeError:
        raise SettingsError(f"{path}: not a UTF-8 text file") from None
    if not isinstance(data, dict):
        raise SettingsError(f"{path}: must start with {{ and end with }}")
    return data


def _merge(base, changes, place, problems):
    """Put the changes into `base`, which also sets the allowed names and forms. Returns the changed names."""
    changed = set()
    for name, new in changes.items():
        full_name = place + name
        if name not in base:
            close = difflib.get_close_matches(name, base, n=1)
            hint = f"Did you mean {close[0]}?" if close else f"Known here: {', '.join(base)}"
            problems.append(f"{full_name}: unknown name. {hint}")
            continue
        old = base[name]
        if isinstance(old, dict):
            if isinstance(new, dict):
                changed |= _merge(old, new, full_name + ".", problems)
            else:
                problems.append(f"{full_name}: must be a group in {{ }} with any of: {', '.join(old)}")
        elif isinstance(old, list) and not (isinstance(new, list) and len(new) == len(old) and all(map(_is_number, new))):
            problems.append(f"{full_name}: must be {len(old)} numbers in [ ], not {json.dumps(new)}")
        elif not isinstance(old, list) and not _is_number(new):
            problems.append(f"{full_name}: must be a number, not {json.dumps(new)}")
        else:
            base[name] = new
            changed.add(full_name)
    return changed


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check(data, top_tool_speed, problems):
    """Add a line to `problems` for each value that can't be right."""
    limits = data["limits"]
    for joint in data["arm"]["joints"]:
        name = joint["name"]
        low, high = limits["position_rad"][name]
        if not low < high:
            problems.append(f"limits.position_rad.{name}: the first value must be below the second, not {[low, high]}")
        elif not joint["min_rad"] <= low < high <= joint["max_rad"]:
            problems.append(f"limits.position_rad.{name}: {[low, high]} is outside the joint's range, "
                            f"{joint['min_rad']} to {joint['max_rad']} rad")
        speed, top = limits["speed_rad_s"][name], joint["max_speed_rad_s"]
        if not 0 < speed <= top:
            problems.append(f"limits.speed_rad_s.{name}: {speed} must be above 0 and at most {top} rad/s")
    speed = limits["tool_speed_m_s"]
    if not 0 < speed <= top_tool_speed:
        problems.append(f"limits.tool_speed_m_s: {speed} must be above 0 and at most {top_tool_speed} m/s")
    opening = data["gripper"]["max_opening_m"]
    if not 0 <= opening <= _LARGEST_OPENING_M:
        problems.append(f"gripper.max_opening_m: {opening} must be from 0 to {_LARGEST_OPENING_M}, in meters")
    low, high = data["desk"]["min_m"], data["desk"]["max_m"]
    if max(map(abs, low + high)) > _LARGEST_DESK_M:
        problems.append(f"desk: {low} to {high} must be in meters")
    elif not all(a < 0 < b for a, b in zip(low, high)):
        problems.append(f"desk: {low} to {high} must have the arm's base, [0, 0], between min_m and max_m")
    for name, box in data["obstacles"].items():
        low, high = box["min_m"], box["max_m"]
        if max(map(abs, low + high)) > _LARGEST_DESK_M:
            problems.append(f"obstacles.{name}: {low} to {high} must be in meters")
        elif not all(a < b for a, b in zip(low, high)):
            problems.append(f"obstacles.{name}: each value of min_m, {low}, must be below the one in max_m, {high}")


def main(arguments):
    """Check a settings file and show the values in force."""
    if len(arguments) > 1:
        return "usage: python -m open_robolab.settings [file]"
    try:
        settings = load_settings(*arguments)
    except (SettingsError, OSError) as error:
        return str(error)
    print("No mistakes found. Values in force:")
    for name, (low, high) in settings.position_limits_rad.items():
        print(f"  {name}: {low} to {high} rad, up to {settings.speed_limits_rad_s[name]} rad/s")
    print(f"  Tool: up to {settings.tool_speed_limit_m_s} m/s")
    print(f"  Gripper opens to {settings.max_finger_opening_m} m")
    print(f"  Desk from {settings.desk_min_m} to {settings.desk_max_m} m")
    for name, (low, high) in settings.obstacles_m.items():
        print(f"  Obstacle {name} from {low} to {high} m")
    for name, why in settings.provisional.items():
        print(f"Provisional: {name} is {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
