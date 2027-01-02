"""Shows what changed between two VLA models: tests both in the same scenes and makes GIFs of them.

    python -m open_robolab.compare_vla --before outputs/vla --after outputs/vla-steady

It writes to outputs/vla-comparison: before.gif, after.gif, side-by-side.gif, results.md and results.json. The
numbers in the GIFs are from all scenes of the test, not only from the ones shown. Without a model for --after, it
compares the old model with separate and with joined answers. Explained in docs/vla-steadiness.md.
"""

import argparse
import json
import math
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

if sys.platform == "linux" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("MUJOCO_GL", "egl")  # draw without a screen. MuJoCo looks at this when it is loaded

import mujoco
import numpy as np

from open_robolab.recorder import ROWS_PER_S
from open_robolab.robot import RobotError
from open_robolab.settings import SettingsError, load_settings
from open_robolab.tasks import FIRST_TEST_SCENE, HEIGHTS_M, task_scene
from open_robolab.train_vla import RECORD, newest_model
from open_robolab.vla_runner import VlaError
from open_robolab.vla_test import LONGEST_S, SCENES, THINKING_S, Result, Summary, count_grasps, summarize, test_model

SHOWN_SCENES = 2
LONGEST_SHOWN_S = 14.0  # per scene
HOLD_S = 1.0  # at the end of each scene
WIDTH, HEIGHT, HEAD, PANEL = 720, 460, 48, 150  # in pixels: the picture, the line above it and the numbers below
SIDE_SCALE = 0.75  # of each half of the side-by-side GIF
SPEED_AXIS_M_S = 0.25
WIDER_VIEW_DEG = 56  # from top to bottom. The real camera sees 43

INK, QUIET, PAPER, LINE = (28, 32, 38), (98, 106, 117), (250, 250, 248), (214, 217, 220)
COLORS = {"before": (190, 84, 32), "after": (20, 112, 140)}


@dataclass(frozen=True)
class Side:
    """One of the tested combinations of a model and a way to run it."""

    name: str
    title: str
    model: Path
    join: bool
    methods: tuple[str, ...]
    folder: str = ""  # for its tests, if not its name


def used_methods(model, join) -> tuple[str, ...]:
    """What was done against jitter and missed grasps, in words, from the notes that the training saved."""
    try:
        record = json.loads((Path(model).parents[2] / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError, IndexError):
        record = {}
    shown = record.get("data", {}).get("automatic", {})
    methods = ["Joined answers"] if join else []
    if shown.get("whole_tasks"):
        methods.append(f"{shown['whole_tasks']} smooth demonstrations")
    if shown.get("corrections"):
        methods.append(f"{shown['corrections']} corrections near the grasp")
    if shown.get("wide_corrections"):
        methods.append(f"{shown['wide_corrections']} corrections from farther away")
    if record.get("jerk_penalty"):
        methods.append("Jerk penalty in training")
    return tuple(methods)


def find_model(name) -> Path | None:
    """The model in this folder: either the model itself, or the newest one of a training run."""
    folder = Path(name)
    return folder if (folder / "config.json").exists() else newest_model(folder)


def test_folder(folder, name, model) -> str:
    """Where the tests of `model` go. If another model was tested as `name` before, it keeps its tests."""
    for choice in (name, *(f"{name}-{number}" for number in range(2, 1000))):
        try:
            tested = json.loads((Path(folder) / choice / "test.json").read_text(encoding="utf-8"))["conditions"]["model"]
        except (OSError, ValueError, KeyError):
            return choice
        if tested == str(Path(model).resolve()):
            return choice
    raise VlaError(f"{folder} holds too many tests. Choose another folder with --to")


test_folder.__test__ = False  # pytest would take it for a test


def scenes_to_show(before: list[Result], after: list[Result], count: int = SHOWN_SCENES) -> list[tuple[int, str]]:
    """Scene numbers and why each was chosen: first one that the change fixed, then the most typical ones."""
    pairs = {old.scene: (old, new) for old, new in zip(before, after)}
    middle = [np.median([one.jitter_m_s3 for one in side]) for side in (before, after)]

    def unusual(scene):  # how far the jitter of both is from what is usual
        return sum(abs(math.log((one.jitter_m_s3 + 0.1) / (usual + 0.1))) for one, usual in zip(pairs[scene], middle))

    by_typical = sorted(pairs, key=unusual)
    chosen = [(scene, "the old model missed a grasp or failed here, and the new one didn't") for scene in by_typical
              if (pairs[scene][0].misses or not pairs[scene][0].done)
              and pairs[scene][1].done and not pairs[scene][1].misses][:1]
    typical = [(scene, "its jitter is closest to the middle of all scenes") for scene in by_typical
               if scene not in [number for number, _ in chosen]]
    return (chosen + typical)[:count]


# Pictures


class Replay:
    """Draws the saved moments of tests."""

    def __init__(self):
        from open_robolab.sim.scene import TASK_DESK, load_scene

        self._model, self._data = load_scene(desk=TASK_DESK)
        self._renderer = mujoco.Renderer(self._model, HEIGHT, WIDTH)
        self._options = mujoco.MjvOption()
        self._options.sitegroup[:] = 0
        self._camera = mujoco.MjvCamera()
        # From the scene camera's place on the wall, because the walls block a view from outside
        self._camera.type = mujoco.mjtCamera.mjCAMERA_FIXED
        self._camera.fixedcamid = self._model.camera("scene").id
        self._model.camera("scene").fovy = WIDER_VIEW_DEG  # only here, so that the arm isn't cut off at the top

    def look(self, moments, scene):
        """Per moment: the grasp point in m, the finger opening in m and the height of the object above its start."""
        name = scene.task.moves
        places, openings, heights = [], [], []
        for moment in moments:
            self._data.qpos[:] = moment
            mujoco.mj_forward(self._model, self._data)
            places.append(self._data.site("grasp").xpos.copy())
            openings.append(float(self._data.actuator("gripper").length[0]))
            heights.append(self._data.body(name).xpos[2] - HEIGHTS_M[name] / 2)
        return np.array(places), np.array(openings), np.array(heights)

    def draw(self, moment, trail, color):
        """A picture with the way of the grasp point so far, which shows trembling better than the arm does."""
        self._data.qpos[:] = moment
        mujoco.mj_forward(self._model, self._data)
        self._renderer.update_scene(self._data, self._camera, self._options)
        scene, rgba = self._renderer.scene, np.array([*(part / 255 for part in color), 1], np.float32)
        for start, end in zip(trail[:-1], trail[1:]):
            if scene.ngeom >= scene.maxgeom or np.allclose(start, end):
                continue
            geom = scene.geoms[scene.ngeom]
            mujoco.mjv_initGeom(geom, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.zeros(9), rgba)
            mujoco.mjv_connector(geom, mujoco.mjtGeom.mjGEOM_CAPSULE, 0.0012, start, end)
            scene.ngeom += 1
        return self._renderer.render()

    def close(self):
        self._renderer.close()


def _font(size):
    from PIL import ImageFont

    return ImageFont.load_default(size)


def _frame(side_color, title, picture, methods, status, summary, other, speeds, now_row, rows, note):
    """One picture of a GIF. speeds: of the grasp point up to now, in m/s."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (WIDTH, HEAD + HEIGHT + PANEL), PAPER)
    image.paste(Image.fromarray(picture), (0, HEAD))
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rectangle((0, 0, WIDTH, HEAD), fill=side_color)
    draw.text((16, HEAD / 2), title, font=_font(24), fill="white", anchor="lm")
    draw.text((WIDTH - 16, HEAD / 2), status, font=_font(16), fill="white", anchor="rm")

    for k, method in enumerate(methods):  # on top of the animation
        text, top = f"{k + 1}  {method}", HEAD + 12 + 34 * k
        width = draw.textlength(text, font=_font(17))
        draw.rounded_rectangle((12, top, 12 + width + 22, top + 28), 6, fill=(255, 255, 255, 225),
                               outline=(*side_color, 255), width=2)
        draw.text((23, top + 14), text, font=_font(17), fill=INK, anchor="lm")

    top = HEAD + HEIGHT
    tiles = (
        ("Success", f"{summary.success:.0%}", f"{summary.done} of {summary.scenes} scenes",
         other and f"before {other.success:.0%}"),
        ("Grasp misses", f"{summary.misses}", f"in {summary.grasps} grasps", other and f"before {other.misses}"),
        ("Jitter", f"{summary.jitter_m_s3:.1f}", "m/s\u00b3, less is better", other and f"before {other.jitter_m_s3:.1f}"),
    )
    for k, (name, value, about, before) in enumerate(tiles):
        left = 16 + 146 * k
        draw.text((left, top + 14), name, font=_font(16), fill=QUIET)
        draw.text((left, top + 34), value, font=_font(38), fill=side_color)
        unit, cubed, rest = about.partition("\u00b3")  # the built-in font has no raised 3
        draw.text((left, top + 88), unit, font=_font(13), fill=QUIET)
        if cubed:
            at = left + draw.textlength(unit, font=_font(13))
            draw.text((at, top + 86), "3", font=_font(9), fill=QUIET)
            draw.text((at + 6, top + 88), rest, font=_font(13), fill=QUIET)
        if before:
            draw.text((left, top + 110), before, font=_font(15), fill=INK)
        if k:
            draw.line((left - 12, top + 16, left - 12, top + PANEL - 18), fill=LINE)

    left, right, floor, roof = 474, WIDTH - 16, top + 116, top + 38  # the speed so far
    draw.line((left - 14, top + 16, left - 14, top + PANEL - 18), fill=LINE)
    draw.text((left, top + 14), "Gripper speed in this scene", font=_font(14), fill=QUIET)
    draw.line((left, floor, right, floor), fill=LINE)
    draw.line((left, roof, right, roof), fill=LINE)
    draw.text((right, roof + 2), f"{SPEED_AXIS_M_S} m/s", font=_font(11), fill=QUIET, anchor="ra")
    draw.text((right, floor + 3), f"{rows / ROWS_PER_S:.0f} s", font=_font(11), fill=QUIET, anchor="ra")
    draw.text((left, top + 132), note, font=_font(12), fill=QUIET)
    points = [(left + (right - left) * k / max(rows - 1, 1),
               floor - (floor - roof) * min(speed / SPEED_AXIS_M_S, 1)) for k, speed in enumerate(speeds[:now_row + 1])]
    if len(points) > 1:
        draw.line(points, fill=side_color, width=2)
    return image


def animate(replay, side: Side, color, summary: Summary, other: Summary | None, results: dict, folder, scenes,
            rows_shown: dict, note: str = "") -> list:
    """The pictures of one GIF, 15 per second. rows_shown: how long each scene is, the same for both sides."""
    images = []
    for number in scenes:
        scene, result = task_scene(number), results[number]
        moments = np.load(Path(folder) / f"scene-{number}.npz")["moments"]
        places, openings, heights = replay.look(moments, scene)
        speeds = np.append(0, np.linalg.norm(np.diff(places, axis=0), axis=1)) * ROWS_PER_S
        for row in range(0, rows_shown[number], 2):
            at = min(row, len(moments) - 1)
            time_s = at / ROWS_PER_S
            # A grasp counts as missed once the fingers have opened again
            misses = count_grasps(openings[:at + 1], heights[:at + 1])[1] if openings[at] >= 0.06 else None
            missed = misses if misses is not None else missed  # noqa: F821  fingers are open at the start
            status = f"Scene {number}   {time_s:.1f} s"
            if missed:
                status += f"   missed: {missed}"
            if result.done and time_s >= result.seconds:
                status = f"Scene {number}   done in {result.seconds:.1f} s"
            elif row >= rows_shown[number] - 2 * ROWS_PER_S and not result.done:
                status = f"Scene {number}   not done in {result.seconds:.0f} s"
            images.append(_frame(color, side.title, replay.draw(moments[at], places[:at + 1], color), side.methods,
                                 status, summary, other, speeds, at, rows_shown[number], note))
    return images


def save_gif(images, file):
    """At the real speed: 15 pictures per second, as near as GIFs can."""
    from PIL import Image

    # One set of colors for all pictures, so that the unchanged parts take no space and don't flicker
    sample = images[:: max(1, len(images) // 8)]
    sheet = Image.new("RGB", (sample[0].width, sample[0].height * len(sample)))
    for k, image in enumerate(sample):
        sheet.paste(image, (0, k * image.height))
    # Most of these are the most common colors. The rest covers rare ones, such as the objects and the arm's red rings
    colors = []
    for count, method in ((150, Image.Quantize.MEDIANCUT), (100, Image.Quantize.MAXCOVERAGE)):
        colors += sheet.quantize(count, method=method).getpalette()[:3 * count]
    palette = Image.new("P", (1, 1))
    palette.putpalette(colors)
    frames = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in images]
    frames[0].save(file, save_all=True, append_images=frames[1:], loop=0, optimize=True, disposal=1,
                   duration=[(70, 70, 60)[k % 3] for k in range(len(frames))])


def make_gifs(sides, tests, folder, scenes, skipped=()):
    """sides: before and after. tests: their results, in the same order. skipped: scenes that these leave out."""
    from PIL import Image

    folder = Path(folder)
    summaries = [summarize(results) for results in tests]
    by_scene = [{result.scene: result for result in results} for results in tests]
    rows = {number: round((min(max(one[number].seconds for one in by_scene), LONGEST_SHOWN_S) + HOLD_S) * ROWS_PER_S)
            for number in scenes}
    note = f"Without scene{'s' * (len(skipped) > 1)} {', '.join(map(str, skipped))}" if skipped else ""
    replay = Replay()
    try:
        both = [animate(replay, side, COLORS[kind], summary, summaries[0] if kind == "after" else None, results,
                        folder / (side.folder or side.name), scenes, rows, note)
                for side, kind, summary, results in zip(sides, COLORS, summaries, by_scene)]
    finally:
        replay.close()
    for kind, images in zip(COLORS, both):
        save_gif(images, folder / f"{kind}.gif")
    size = [round(SIDE_SCALE * part) for part in both[0][0].size]
    joined = []
    for left, right in zip(*both):
        image = Image.new("RGB", (2 * size[0] + 8, size[1]), "white")
        image.paste(left.resize(size, Image.Resampling.LANCZOS), (0, 0))
        image.paste(right.resize(size, Image.Resampling.LANCZOS), (size[0] + 8, 0))
        joined.append(image)
    save_gif(joined, folder / "side-by-side.gif")


# Words


def problem_lines(sides, tests) -> list[str]:
    """The scenes in which something went wrong, so that good averages don't hide them."""
    lines = []
    for side, results in zip(sides, tests):
        lines.append(f"- **{side.title}:**" + ("" if any(one.misses or not one.done for one in results) else " none"))
        for one in results:
            if one.misses or not one.done:
                end = f"done in {one.seconds:.1f} s" if one.done else f"not done, {one.reason}"
                lines.append(f"  - Scene {one.scene}: {one.misses} of {one.grasps} grasps missed, {end}")
    return lines


def split(tests, skipped) -> tuple[list, list]:
    """The results that count, and all of them."""
    return [[one for one in results if one.scene not in skipped] for results in tests], tests


def results_text(sides, tests, scenes, shown, skipped=()) -> str:
    def percent(part):
        return f"{part:.0%}"

    summaries, complete = ([summarize(results) for results in some] for some in split(tests, skipped))
    head = "| Measure | " + " | ".join(side.title for side in sides) + " |"
    rows = [
        ("Scenes done", [f"{one.done} of {one.scenes} ({percent(one.success)})" for one in summaries]),
        ("Success rate, 95% range", [" to ".join(map(percent, one.success_range)) for one in summaries]),
        ("Scenes done without a missed grasp", [f"{one.clean} of {one.scenes}" for one in summaries]),
        ("Missed grasps", [f"{one.misses} of {one.grasps}" for one in summaries]),
        ("Scenes with a missed grasp", [f"{one.scenes_with_miss}" for one in summaries]),
        ("Jitter: jerk of the gripper, in m/s³", [f"{one.jitter_m_s3:.1f}" for one in summaries]),
        ("Jump between two answers, in mm", [f"{1000 * one.jump_m:.1f}" for one in summaries]),
        ("Time per finished task, in s", [f"{one.seconds:.1f}" for one in summaries]),
    ]
    return "\n".join([
        "# VLA before and after", "",
        f"Measured in simulation, in scenes {scenes[0]} to {scenes[-1]}, which no model was trained on. "
        f"Every answer counts as if it took {THINKING_S} s. What the measures mean: docs/vla-steadiness.md.", "",
        head, "|---" * (len(sides) + 1) + "|",
        *(f"| {name} | " + " | ".join(values) + " |" for name, values in rows), "",
        *([f"**Left out for every model:** scene {', '.join(map(str, skipped))}. It was chosen after seeing the results, "
           "which favors the model that failed there. With all scenes:", "",
           head, "|---" * (len(sides) + 1) + "|",
           "| Scenes done | " + " | ".join(f"{one.done} of {one.scenes}" for one in complete) + " |",
           "| Missed grasps | " + " | ".join(f"{one.misses} of {one.grasps}" for one in complete) + " |",
           "| Jitter, in m/s³ | " + " | ".join(f"{one.jitter_m_s3:.1f}" for one in complete) + " |", ""]
          if skipped else []),
        "What each one is:", "",
        *(f"- **{side.title}:** `{side.model}`. " + (", ".join(side.methods) or "none of the methods") for side in sides),
        "", "Scenes with a missed grasp or a task that wasn't done, of all scenes:", "", *problem_lines(sides, tests),
        "", "The GIFs show:", "", *(f"- **Scene {number}:** {why}" for number, why in shown), ""])


def main(arguments=None):
    """Test an old and a new VLA model in the same scenes, and make GIFs that show the difference."""
    parser = argparse.ArgumentParser(prog="python -m open_robolab.compare_vla", description=main.__doc__)
    parser.add_argument("--before", default="outputs/vla", metavar="FOLDER",
                        help="the old model, or the folder of its training (default: %(default)s)")
    parser.add_argument("--after", default="outputs/vla-steady", metavar="FOLDER",
                        help="the new one. If there is none yet, only joining the answers is tried, with the old model "
                             "(default: %(default)s)")
    parser.add_argument("--to", default="outputs/vla-comparison", metavar="FOLDER",
                        help="where the results go. Tests that are there already aren't repeated (default: %(default)s)")
    parser.add_argument("--scenes", type=int, default=SCENES,
                        help=f"how many scenes, from scene {FIRST_TEST_SCENE} (default: %(default)s)")
    parser.add_argument("--gif-scenes", type=int, nargs="+", metavar="SCENE",
                        help="show these scenes (default: one that the change fixed, if any, and a typical one)")
    parser.add_argument("--skip", type=int, nargs="*", metavar="SCENE", default=[],
                        help="leave these scenes out of the numbers and the GIFs, for every model. The results say so")
    parser.add_argument("--longest", type=float, default=LONGEST_S, metavar="SECONDS",
                        help="when a task counts as failed (default: %(default)s)")
    parser.add_argument("--device", help="cuda for an NVIDIA graphics card, or cpu (default: the card if there is one)")
    parser.add_argument("--settings", help="your settings file, if you have one")
    options = parser.parse_args(arguments)
    scenes = range(FIRST_TEST_SCENE, FIRST_TEST_SCENE + options.scenes)
    if options.scenes < 1:
        return "--scenes must be at least 1"
    if not set(options.gif_scenes or ()) <= set(scenes):
        return f"--gif-scenes must be among the tested ones, {scenes[0]} to {scenes[-1]}"
    skipped = sorted(set(options.skip) & set(scenes))
    if len(skipped) == len(scenes):
        return "--skip leaves no scene"
    if set(skipped) & set(options.gif_scenes or ()):
        return "--gif-scenes names a scene that is skipped"
    before, after = find_model(options.before), find_model(options.after)
    if not before:
        return f"There is no tuned model in {options.before}. Name its folder with --before"
    sides = [Side("before", "Before", before, False, used_methods(before, False)),
             Side("before-joined", "Before, with joined answers", before, True, used_methods(before, True))]
    if after:
        sides.append(Side("after", "After", after, True, used_methods(after, True),
                          test_folder(options.to, "after", after)))
    else:
        print(f"There is no model in {options.after} yet, so this compares only separate and joined answers of the "
              "old one. Run it again after the new training. It then only tests the new model", flush=True)
    folder = Path(options.to)
    try:
        settings, tests = load_settings(options.settings), []
        for side in sides:
            print(f"\n{side.title}: {side.model}", flush=True)
            tests.append(test_model(side.model, folder / (side.folder or side.name), scenes, settings, side.join, THINKING_S,
                                    options.longest, options.device, tell=lambda text: print(text, flush=True)))
        counted, _ = split(tests, skipped)
        shown = ([(number, "chosen by hand") for number in options.gif_scenes] if options.gif_scenes
                 else scenes_to_show(counted[0], counted[-1]))
        text = results_text(sides, tests, scenes, shown, skipped)
        (folder / "results.md").write_text(text, encoding="utf-8")
        (folder / "results.json").write_text(json.dumps({
            side.name: {"model": str(side.model), "methods": side.methods, "summary": asdict(summarize(some)),
                        "success_range": summarize(some).success_range, "skipped": skipped,
                        "summary_with_skipped": asdict(summarize(results)), "scenes": [asdict(one) for one in results]}
            for side, some, results in zip(sides, counted, tests)}, indent=1) + "\n", encoding="utf-8")
        print(f"\n{text}\nDrawing the GIFs", flush=True)
        make_gifs((sides[0], sides[-1]), (counted[0], counted[-1]), folder, [number for number, _ in shown], skipped)
    except (VlaError, RobotError, SettingsError, OSError) as error:
        return str(error)
    except KeyboardInterrupt:
        return "\nStopped. Start it again to go on from here"
    print(f"Done. The GIFs, results.md and results.json are in {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
