"""Makes the training data: a copy of the good sessions without their pauses (part of module S14).

    python -m open_robolab.prepare_training recordings/vla-tasks

It writes to recordings/vla-tasks-training and leaves the recordings as they are. Run it again after recording
more; it then replaces its earlier copy. Explained in docs/session-check.md. Units are SI and radians.
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

from open_robolab.check_sessions import Report, check_sessions, rows_to_keep
from open_robolab.playback import PlaybackError, count_sessions, open_dataset, split_sessions
from open_robolab.session_writer import NOTES, give_back_memory, lock_folder

# A model gets each number as its distance from the average, divided by its spread. With the keyboard, J4 hardly turns:
# its spread was 0.0002 rad, so a deviation too small to see would look huge to the model. In rad, and m for the opening
SMALLEST_SPREAD, SMALLEST_OPENING_SPREAD = 0.01, 0.001
AUTOMATIC = {"timestamp", "frame_index", "episode_index", "index", "task_index"}  # LeRobot adds these columns


def widen_spreads(target):
    """Raise tiny spreads in the dataset's statistics, which training uses and saves with the model."""
    file = Path(target) / "meta/stats.json"
    stats = json.loads(file.read_text(encoding="utf-8"))
    for name in ("observation.state", "action"):
        *joints, opening = stats[name]["std"]
        stats[name]["std"] = [max(value, SMALLEST_SPREAD) for value in joints] + [max(opening, SMALLEST_OPENING_SPREAD)]
    file.write_text(json.dumps(stats, indent=4), encoding="utf-8")


def prepare(folder, target) -> tuple[list[Report], float, float]:
    """Write the good sessions of `folder` to `target`. Returns all reports, and the seconds before and after."""
    folder, target = Path(folder).resolve(), Path(target).resolve()
    if target == folder:
        raise PlaybackError("the copy needs a folder of its own")
    if target.exists():
        try:
            ours = "made_from" in json.loads((target / NOTES).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ours = False
        if not ours:
            raise PlaybackError(f"{target} exists and isn't an earlier copy. Choose another folder with --to")
    reports, dataset = check_sessions(folder)
    good = [report.number for report in reports if report.good]
    if not good:
        raise PlaybackError(f"{folder} holds no good session yet. See: python -m open_robolab.check_sessions")

    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    unfinished = target.with_name(target.name + ".unfinished")  # so that a crash never leaves half a copy
    if unfinished.exists():
        shutil.rmtree(unfinished)
    features = {name: feature for name, feature in dataset.meta.features.items() if name not in AUTOMATIC}
    cameras = dataset.meta.camera_keys
    # What the video encoder found out about the recordings' videos doesn't belong to the new ones
    features |= {name: {part: features[name][part] for part in ("dtype", "shape", "names")} for name in cameras}
    copy = LeRobotDataset.create(f"local/{target.name}", dataset.fps, features, root=unfinished,
                                 robot_type="open_robolab", streaming_encoding=True, encoder_drop_on_full=False)
    numbers = dataset.hf_dataset.with_format("numpy")
    first_row, before, after = 0, 0, 0
    for number, session in enumerate(split_sessions(dataset)):
        count = len(session.position)
        if number in good:
            rows = rows_to_keep(session)
            print(f"Session {number}: {count / dataset.fps:.0f} s, {len(rows) / dataset.fps:.0f} s without pauses",
                  flush=True)
            for row in first_row + rows:
                values, pictures = numbers[int(row)], dataset[int(row)]
                copy.add_frame({
                    "task": session.task,
                    **{name: np.asarray(values[name], feature["dtype"]).reshape(feature["shape"])
                       for name, feature in features.items() if name not in cameras},
                    **{name: (pictures[name].permute(1, 2, 0) * 255).round().byte().numpy() for name in cameras},
                })
            copy.save_episode()
            give_back_memory()
            before, after = before + count, after + len(rows)
        first_row += count
    copy.finalize()
    widen_spreads(unfinished)
    notes = json.loads((folder / NOTES).read_text(encoding="utf-8"))
    notes |= {"about": "Made by Open RoboLab's prepare_training: good sessions without their pauses. "
                       "The testbed settings are those of the recordings. SI units and radians.",
              "made_from": folder.name, "sessions": good}
    (unfinished / NOTES).write_text(json.dumps(notes, indent=2) + "\n", encoding="utf-8")
    if target.exists():
        shutil.rmtree(target)
    unfinished.rename(target)
    return reports, before / dataset.fps, after / dataset.fps


def main(arguments=None):
    """Copy the good sessions, without their pauses, for training. The recordings stay as they are."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.prepare_training", description=main.__doc__)
    parser.add_argument("folder", nargs="?", default="recordings/vla-tasks",
                        help="the folder with the sessions (default: %(default)s)")
    parser.add_argument("--to", metavar="FOLDER", help="where the copy goes (default: the same name with -training)")
    options = parser.parse_args(arguments)
    target = options.to or str(Path(options.folder)) + "-training"
    os.environ["HF_HUB_OFFLINE"] = "1"  # everything stays on this computer
    os.environ.setdefault("SVT_LOG", "1")
    os.environ.setdefault("HF_DATASETS_DISABLE_PROGRESS_BARS", "1")
    try:
        if count_sessions(options.folder) and not (lock := lock_folder(options.folder)):
            return f"Recordings in {options.folder} are still being saved, or the demo is still open. Try again later"
        reports, before_s, after_s = prepare(options.folder, target)
    except (PlaybackError, OSError) as error:
        return str(error)
    lock.release()
    good = sum(report.good for report in reports)
    print(f"\nCopied {good} of {len(reports)} sessions to {target}: {after_s:.0f} s of motion, "
          f"{before_s - after_s:.0f} s of pauses cut.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
