"""Draw the block diagram of all modules, and check it against the module list and the signals.

Reads docs/modules.md and docs/module-io/module_io.json. Writes docs/images/block-diagram-*.png:
an overview, six detail pictures and one picture per demo. Every drawn arrow must exist in
module_io.json. Connections that a detail picture doesn't draw are written inside the module's box.

Needs matplotlib. Run from anywhere:

    python docs/block-diagram/draw_block_diagram.py
"""

import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.font_manager import FontProperties, findfont, get_font  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

DOCS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DOCS / "module-io"))
from check_module_io import setup_modules, sources, users  # noqa: E402

plt.rcParams["font.family"] = "DejaVu Sans"  # comes with matplotlib, so every computer draws the same
IMAGES = DOCS / "images"
WIDTH, MARGIN, GUTTER, PAD = 1200, 24, 212, 16   # pixels
COLUMN = (WIDTH - 2 * MARGIN - GUTTER) / 2
BODY, LABEL, HEAD, TITLE = 26, 25, 29, 38        # text heights, pixels
MANY = 8                                          # longer lists of modules are shortened to a count

INK, MUTED, EDGE = "#191919", "#555555", "#8a8a86"
FILL = {"H": "#dcdcd7", "F": "#fbd9c5", "S": "#cfe3fa", "block": "#e4e4f2"}
LINE = {"P": "#4d4d4d", "W": "#c2490c", "C": "#1c66bd"}
REAL_ARM = "Real arm"

# Overview blocks: name, purpose, modules. Each module is in one block.
BLOCKS = {
    "Setup and start": ("Holds the settings, measures offsets, starts each demo", "S1 S2 S16"),
    "Operator controls": ("Turn the operator's hands into motion targets, and show the 3D view",
                          "H16 H11 F3 S7 S8 S11"),
    "Cameras and objects": ("Film the task area and find the tagged objects", "H14 H15 H12 H13 S9 S10"),
    "Demos and learning": ("Decide where the arm should go. Record and train", "S12 S14 S13 S15 S18 S19 S17"),
    "Motion control": ("The only way to move the arm. Keeps every target inside the limits", "S6 S5"),
    "Real arm control": ("Carries commands to the motors and readings back", "S4 H8 F1 F2"),
    "Simulated testbed": ("Stands in for the arm, objects and cameras", "S3"),
    "Arm and power": ("The arm itself, its supply and the emergency stop", "H1 H2 H3 H4 H5 H6 H7 H9 H10"),
}

# Detail pictures. A row is [(box, column)], where the column is L, R or F (full width).
# A box is a module, or a gray (text, members) box for something explained elsewhere.
# An arrow is (from, to, signals, route). Routes: see Picture.arrow.
VIEWS = {
    "1-arm-and-power": {
        "title": "1. Arm and power",
        "note": "P4 joins neighbors only. H6 and H7 are optional and can also go between other arm modules. "
                "H5 takes the place of H4.",
        "rows": [
            [("H9", "L"), (("Wall socket", ["Wall socket"]), "R")],
            [("H10", "L"), (("Operator", ["Operator"]), "R")],
            [("H1", "L"), ("H7", "R")], [("H2", "L")], [("H3", "L"), ("H6", "R")], [("H4", "L"), ("H5", "R")]],
        "arrows": [
            ("Wall socket", "H9", "P1", "h"), ("H9", "H10", "P2", "down"), ("Operator", "H10", "P7", "h"),
            ("H10", "H1", "P3", "down"), ("H1", "H2", "P4", "down"), ("H2", "H3", "P4", "down"),
            ("H3", "H4", "P4", "down")],
        "options": [("H7", "H1"), ("H6", "H3")], "swap": ("H4", "H5")},
    "2-motion": {
        "title": "2. Moving the real or simulated arm",
        "note": "S4 and S3 take the same commands and give the same readings. A demo uses one or the other. "
                "The digital twin uses both.",
        "rows": [
            [("S5", "L"), (("Everything that sends targets: S7, S8, S12, S13, S15, S17, S18, S19",
                            "S7 S8 S12 S13 S15 S17 S18 S19".split()), "R")],
            [("S6", "F")], [("S4", "L"), ("S3", "R")], [("H8", "F")], [("F1", "L"), ("F2", "R")],
            [(("Joint drives in H1, H2, H3 and H7", ["H1", "H2", "H3", "H7"]), "L"),
             (("Gripper H4 or H5", ["H4", "H5"]), "R")]],
        "arrows": [
            ("S6", "S5", "C16", "up"), ("S5", "S6", "C17", "down"), ("Everything", "S6", "C7", "down"),
            ("S6", "S4", "C8", "down"), ("S4", "S6", "C9 C10", "up"),
            ("S6", "S3", "C8", "down"), ("S3", "S6", "C9 C10", "up"),
            ("S4", "H8", "W6", "down"), ("H8", "S4", "W9", "up"),
            ("H8", "F1", "W7", "down"), ("F1", "H8", "W8", "up"),
            ("H8", "F2", "W7", "down"), ("F2", "H8", "W8", "up"),
            ("F1", "Joint", "W1", "down"), ("Joint", "F1", "W2", "up"), ("F2", "Gripper", "W3", "down")]},
    "3-operator": {
        "title": "3. Operator controls",
        "note": "The leader arm and the gamepad are two ways to do the same thing. S6 obeys one at a time.",
        "rows": [
            [(("Operator", ["Operator"]), "L"), ("S11", "R")], [("H11", "L"), ("H16", "R")],
            [("F3", "L"), ("S7", "R")], [("S8", "L")], [(("S6 Motion control", ["S6"]), "F")]],
        "arrows": [
            ("Operator", "H11", "P6", "down"), ("S11", "H16", "W15", "down"),
            ("Operator", "H16", "P8", "side-out"), ("H16", "Operator", "P12", "side-back"),
            ("H16", "H11", "P5", "h-low"), ("H11", "F3", "W4", "down"), ("H16", "S7", "W12", "down"),
            ("F3", "S8", "W5", "down"), ("S7", "S6", "C7", "down"), ("S8", "S6", "C7", "down")]},
    "4-cameras": {
        "title": "4. Cameras and objects",
        "note": "This is the real testbed. In simulation, S3 makes the pictures (C12) in place of S9.",
        "rows": [
            [("H15", "L"), (("Wall socket", ["Wall socket"]), "R")], [("H14", "F")],
            [("H12", "L"), ("H13", "R")], [("S9", "F")],
            [("S10", "L"), (("S12 Recorder, S13 VLA, S16 Calibration, S17 ROS 2", ["S12", "S13", "S16", "S17"]), "R")],
            [(("S15 Digital twin, S17 ROS 2, S18 Agentic control, S19 Classical control",
               ["S15", "S17", "S18", "S19"]), "F")]],
        "arrows": [
            ("Wall socket", "H15", "P1", "h"), ("H15", "H14", "P10", "down"),
            ("H14", "H12", "P11", "down"), ("H14", "H13", "P11", "down"),
            ("H12", "S9", "W10", "down"), ("S9", "H12", "W11", "up"),
            ("H13", "S9", "W10", "down"), ("S9", "H13", "W11", "up"),
            ("S9", "S10", "C12", "down"), ("S9", "S12", "C12", "down"), ("S10", "S15", "C13", "down")]},
    "5-demos": {
        "title": "5. Demos and learning",
        "note": "Each demo has its own program, except teleoperation, which uses picture 3. "
                "All of them move the arm through S6.",
        "rows": [
            [("S14", "F")], [("S12", "L"), ("S13", "R")], [("S15", "L"), ("S17", "R")],
            [("S18", "L"), ("S19", "R")], [(("S6 Motion control", ["S6"]), "F")]],
        "arrows": [("S12", "S14", "C18", "up"), ("S14", "S13", "C19", "down")]
        + [(s, "S6", "C7", "bus") for s in ("S12", "S13", "S15", "S17", "S18", "S19")]},
    "6-setup": {
        "title": "6. Setup and start",
        "note": "Settings (C1) and start and stop (C5) go to almost every program.",
        "rows": [
            [(("Operator", ["Operator"]), "L"), (("H16 Computer: keyboard and screen", ["H16"]), "R")],
            [("S1", "L"), ("S16", "R")], [("S2", "F")],
            [(("S4 Real arm driver or S3 Simulated testbed", ["S4", "S3"]), "L"),
             (("S12 Recorder, S13 VLA, S17 ROS 2, S18 Agentic, S19 Classical",
               ["S12", "S13", "S17", "S18", "S19"]), "R")]],
        "arrows": [
            ("Operator", "S1", "C2", "down"), ("H16", "S16", "W13", "down"), ("S16", "H16", "W14", "up"),
            ("S1", "S16", "C1", "h"), ("S16", "S1", "C3", "h-low"), ("S1", "S2", "C1", "down"),
            ("S2", "S4", "C4 C5", "down"), ("S4", "S2", "C10", "up"), ("S2", "S12", "C5 C6", "down")]},
}
ELSEWHERE = {m: v["title"].split(".")[0] for v in VIEWS.values() for r in v["rows"] for m, _ in r if isinstance(m, str)}

# Demo pictures: for each side, parts of (heading, chain). A chain alternates boxes and
# "signals down | signals up". Several modules in one box are joined by +.
ARM = ["S6", "C8 | C9 C10", REAL_ARM]
SIM = ["S6", "C8 | C9 C10", "S3", "C14", "S11"]
PAD_IN = ["Operator", "P8", "H16", "W12", "S7", "C7"]
SEE = ["H15", "P10", "H14", "P11", "H12", "W10 | W11", "S9", "C12", "S10", "C13"]
TRAIN = ("First: record sessions, then train", ["S12", "C18", "S14", "C19", "S13"])


def typed(program, back=" | C20"):
    return ["Operator", "P8", "H16", "W13", "S2", "C6" + back, program]


def arm_state(source, program):
    return "Know where the arm is", [source, "C9", program]


def planner(program, extra):
    """Agentic and classical control differ only in what the program asks for help."""
    return {
        "real": [("Get the task", typed(program) + extra), ("Find the objects", SEE + [program]),
                 arm_state(REAL_ARM, program),
                 ("Move the arm", [program, "C7 | C11"] + ARM + ["P9", "H14"])],
        "simulation": [("Get the task", typed(program) + extra),
                       ("Find the objects", ["S3", "C12", "S10", "C13", program]),
                       arm_state("S3", program),
                       ("Move the arm", [program, "C7 | C11"] + SIM)]}


DEMOS = {
    "Teleoperation": {
        "real": [("With the leader arm", ["Operator", "P6", "H11", "W4", "F3", "W5", "S8", "C7", "S6", "C8 | C9 C10", "S4",
                                          "W6 | W9", "H8", "W7 | W8", "F1+F2", "W1 W3 | W2", "H1+H2+H3+H4"]),
                 ("Record it", ["S6+S4", "C8 C9", "S12"])],
        "simulation": [("With a gamepad or keyboard", PAD_IN + SIM + ["W15", "H16", "P12", "Operator"]),
                       ("Record it", ["S6+S3", "C8 C9 C12", "S12"])]},
    "VLA": {
        "real": [TRAIN, ("Then: get the task", typed("S13", "")), arm_state(REAL_ARM, "S13"),
                 ("Look and move", ["H15", "P10", "H14", "P11", "H12+H13", "W10 | W11", "S9", "C12", "S13",
                                                 "C7"] + ARM + ["P9", "H14"])],
        "simulation": [TRAIN, ("Then: get the task", typed("S13", "")), arm_state("S3", "S13"),
                       ("Look and move", ["S3", "C12", "S13", "C7"] + SIM)]},
    "Digital twin": {
        "real": [("Move the real arm", PAD_IN + ARM + ["C9", "S15"]), ("Find the objects", SEE + ["S15"]),
                 ("Copy both into the simulation", ["S15", "C15", "S3", "C14", "S11"]),
                 ("Or let the simulated arm lead. Each arm has its own S6", ["S7", "C7", "S6", "C8", "S3", "C9", "S15", "C7"] + ARM)],
        "simulation": [("Move the first simulated arm", PAD_IN + ["S6", "C8 | C9 C10", "S3", "C9", "S15"]),
                       ("Find the objects", ["S3", "C12", "S10", "C13", "S15"]),
                       ("Copy both into the second one", ["S15", "C15", "S3", "C14", "S11"])]},
    "Agentic control": planner("S18", ["C21 | C22", "Language model"]),
    "Classical control": planner("S19", ["C16 | C17", "S5"]),
}
# Modules of a demo that its picture only mentions in a sentence
MENTIONED = {
    ("Teleoperation", "real"): ("S7", "Also possible: S7 in place of the leader arm"),
    ("Teleoperation", "simulation"): ("H11 F3 S8", "Also possible: the leader arm (H11, F3, S8) in place of S7"),
    ("VLA", "real"): ("H11 F3 S8", "Sessions are recorded with the leader arm (H11, F3, S8), as in teleoperation"),
    ("VLA", "simulation"): ("S7", "Sessions are recorded with S7, as in teleoperation"),
    ("Digital twin", "real"): ("H11 F3 S8", "Also possible: the leader arm (H11, F3, S8) in place of S7"),
}


def load():
    data = json.loads((DOCS / "module-io/module_io.json").read_text(encoding="utf-8"))
    modules = {}
    for line in (DOCS / "modules.md").read_text(encoding="utf-8").splitlines():
        cells = [re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", c.strip()) for c in line.strip("|").split(" | ")]
        if re.fullmatch(r"\|? ?[HFS]\d+", cells[0]) and len(cells) == 6:
            key = cells[0].strip("| ")
            modules[key] = dict(zip(("name", "job", "covers", "leaves_out", "first"), (c.strip(" |") for c in cells[1:])))
    if set(modules) != set(data["modules"]):
        raise SystemExit("modules.md and module_io.json list different modules")
    return data, modules


def connects(data, signal, start, end):
    """True if some module in start sends the signal to some module in end."""
    return bool(set(sources(data, signal)) & set(start)) and bool(set(users(data, signal)) & set(end))


def text_width(text, size, bold=False):
    font = get_font(findfont(FontProperties(weight="bold" if bold else "normal")))
    font.set_size(size, 72)
    font.set_text(text)
    return 1.03 * font.get_width_height()[0] / 64  # the drawn text comes out slightly wider


def wrap(text, width, size, bold=False):
    lines = [""]
    for word in re.sub(r"(\d) (V|GB)\b", "\\1\N{NO-BREAK SPACE}\\2", text).split(" "):
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and text_width(longer, size, bold) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


class Picture:
    """A drawing in pixels, with y pointing down. Things are collected first, because the height comes last."""

    def __init__(self, title, note, swatches=True):
        self.todo, self.boxes = [], {}
        self.y = MARGIN
        self.text(MARGIN, self.y, wrap(title, WIDTH - 2 * MARGIN, TITLE, True), TITLE, bold=True)
        self.y += 1.5 * TITLE
        lines = wrap(note, WIDTH - 2 * MARGIN, BODY)
        self.text(MARGIN, self.y, lines, BODY, MUTED)
        self.y += len(lines) * 1.3 * BODY + 14
        self.key(swatches)

    def key(self, swatches):
        """Colors, which also match the first letter of every ID."""
        x = MARGIN
        for kind, name in (("H", "H hardware"), ("F", "F firmware"), ("S", "S software")):
            if swatches:
                self.rect(x, self.y + 2, 28, 24, FILL[kind])
                x += 36
            self.text(x, self.y, [name], 23)
            x += text_width(name, 23) + 20
        for kind, name in (("P", "P physical"), ("W", "W cable"), ("C", "C program")):
            self.line([(x, self.y + 14), (x + 38, self.y + 14)], LINE[kind])
            self.text(x + 46, self.y, [name], 23, LINE[kind])
            x += 46 + text_width(name, 23) + 20
        self.y += 52

    def text(self, x, y, lines, size, color=INK, bold=False, ha="left"):
        for i, line in enumerate(lines):
            self.todo.append(lambda ax, i=i, line=line: ax.text(
                x, y + (i + 0.98) * 1.3 * size - 0.3 * size, line, fontsize=size * 0.72, color=color, ha=ha, va="baseline",
                weight="bold" if bold else "normal", zorder=5))

    def rect(self, x, y, w, h, fill, edge=EDGE, dashed=False, zorder=3):
        self.todo.append(lambda ax: ax.add_patch(Rectangle(
            (x, y), w, h, facecolor=fill, edgecolor=edge, linewidth=1.4, linestyle="--" if dashed else "-", zorder=zorder)))

    def line(self, points, color, head=True, dashed=False):
        def draw(ax):
            xs, ys = zip(*points)
            ax.plot(xs, ys, color=color, linewidth=2.6, linestyle=(0, (4, 3)) if dashed else "-", zorder=2,
                    solid_joinstyle="miter", solid_capstyle="butt")
            if head:
                (x0, y0), (x1, y1) = points[-2:]
                length = max(abs(x1 - x0), abs(y1 - y0))
                ux, uy = (x1 - x0) / length, (y1 - y0) / length
                ax.fill([x1, x1 - 18 * ux - 9 * uy, x1 - 18 * ux + 9 * uy],
                        [y1, y1 - 18 * uy - 9 * ux, y1 - 18 * uy + 9 * ux], color=color, zorder=4, linewidth=0)
        self.todo.append(draw)

    def label(self, x, y, lines, color, ha):
        """A label centered on y, on white so that lines don't run through it."""
        w, h = max(text_width(t, LABEL) for t in lines), len(lines) * 1.3 * LABEL
        left = {"left": x, "right": x - w, "center": x - w / 2}[ha]
        self.todo.append(lambda ax: ax.add_patch(Rectangle((left - 4, y - h / 2), w + 8, h, color="white", zorder=2.5, linewidth=0)))
        self.text(x, y - h / 2, lines, LABEL, color, ha=ha)

    def box(self, name, x, y, w, h, fill, title, body, dashed=False):
        """A colored title strip over plain text. body is [(lines, color)]."""
        head = len(title) * 1.3 * HEAD + PAD
        self.rect(x, y, w, h, "white", dashed=dashed)
        self.rect(x, y, w, head if body else h, fill, dashed=dashed)
        self.text(x + PAD, y + PAD / 2 if body else y + (h - len(title) * 1.3 * HEAD) / 2, title, HEAD, bold=True)
        at = y + head + PAD / 2
        for lines, color in body:
            self.text(x + PAD, at, lines, BODY, color)
            at += len(lines) * 1.3 * BODY + 8
        self.boxes[name] = (x, y, w, h)

    @staticmethod
    def height(title, body):
        return len(title) * 1.3 * HEAD + PAD + (sum(len(b) * 1.3 * BODY + 8 for b, _ in body) + PAD if body else 0)

    def save(self, name):
        height = self.y + MARGIN
        fig = plt.figure(figsize=(WIDTH / 100, height / 100), dpi=100, facecolor="white")
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set(xlim=(0, WIDTH), ylim=(height, 0))
        ax.axis("off")
        for draw in self.todo:
            draw(ax)
        fig.savefig(IMAGES / f"block-diagram-{name}.png", dpi=125)
        plt.close(fig)


def place(column):
    return {"L": (MARGIN, COLUMN), "R": (MARGIN + COLUMN + GUTTER, COLUMN), "F": (MARGIN, WIDTH - 2 * MARGIN)}[column]


def signal_labels(data, signals, width):
    return [line for s in signals for line in wrap(f"{s} {data['signals'][s]['name']}", width, LABEL)]


def route(pic, data, start, end, signals, how, spread):
    """Draw one arrow between two boxes that are already placed.

    down, up: between rows. h, h-low: between the columns, in the upper or lower half.
    side-out, side-back: from the side of a left box to the right box one row lower, and back.
    bus: into the shared line between the columns, down to the end box.
    """
    ax_, ay, aw, ah = start
    bx, by, bw, bh = end
    color, middle = LINE[signals[0][0]], WIDTH / 2
    if how in ("down", "up"):
        thin = start if aw <= bw else end
        x = thin[0] + thin[2] / 2 + {"down": -spread, "up": spread}[how]
        y0, y1 = (ay + ah, by) if how == "down" else (ay, by + bh)
        pic.line([(x, y0), (x, y1)], color)
        lines = signal_labels(data, signals, COLUMN / 2 - 30)
        right = how == "up" or not spread
        gap_end = y1 if how == "down" else y0
        near = gap_end - pic.gap / 2
        pic.label(x + 14 if right else x - 14, near, lines, color, "left" if right else "right")
    elif how in ("h", "h-low"):
        shared = min(ah, bh)
        y = max(ay, by) + shared * (0.72 if how == "h-low" else 0.5 if shared < 200 else 0.3)
        x0, x1 = (ax_ + aw, bx) if ax_ < bx else (ax_, bx + bw)
        pic.line([(x0, y), (x1, y)], color)
        lines = signal_labels(data, signals, GUTTER - 24)
        pic.label(middle, y - 0.65 * LABEL * len(lines) - 14, lines, color, "center")
    elif how == "side-out":
        x, y0, y1 = middle + 30, ay + ah * 0.25, by + 90
        pic.line([(ax_ + aw, y0), (x, y0), (x, y1), (bx, y1)], color)
        pic.label(x - 2, y0 + 78, signal_labels(data, signals, GUTTER / 2 + 20), color, "center")
    elif how == "side-back":
        x, y0, y1 = middle - 30, ay + 150, by + bh * 0.75
        pic.line([(ax_, y0), (x, y0), (x, y1), (bx + bw, y1)], color)
        pic.label(x + 2, ay + 10, signal_labels(data, signals, GUTTER / 2), color, "center")
    elif how == "bus":
        y = ay + ah / 2
        pic.line([(ax_ + aw if ax_ < middle else ax_, y), (middle, y)], color, head=False)
        pic.line([(middle, y), (middle, by)], color)


def draw_view(data, modules, name, view):
    pic = Picture(view["title"], view["note"])
    pic.gap = 124
    members, drawn, problems = {}, set(), []
    for row in view["rows"]:
        for what, _ in row:
            if isinstance(what, str):
                members[what] = [what]
            else:
                members[what[0]] = what[1]

    def find(ref):
        """The box named ref, or else the gray box that holds module ref or starts with ref."""
        for key in members:
            if key == ref:
                return key
        for key, inside in members.items():
            if ref in inside or key.startswith(ref):
                return key
        raise SystemExit(f"{name}: no box for {ref}")

    arrows = [(find(a), find(b), s.split(), how) for a, b, s, how in view["arrows"]]
    for a, b, signals, _ in arrows:
        for s in signals:
            # A gray box may only hold modules that really use the arrow
            for one in members[a]:
                if not connects(data, s, [one], members[b]):
                    problems.append(f"{name}: {s} doesn't go from {one} to {b}")
            for one in members[b]:
                if not connects(data, s, members[a], [one]):
                    problems.append(f"{name}: {s} doesn't go from {a} to {one}")
            drawn |= {(s, x, y) for x in members[a] for y in members[b]}

    def rest(module, keys, others, incoming):
        """Connections of a module that have no arrow here."""
        found = []
        for s in keys:
            if s == "P4":  # the chain, explained in the note
                continue
            left = [o for o in others(data, s) if o != module
                    and ((s, o, module) if incoming else (s, module, o)) not in drawn]
            if left:
                who = ", ".join(left) if len(left) <= MANY else f"{len(left)} modules"
                found.append(f"{s} {data['signals'][s]['name']} ({who})")
        return ", ".join(found)

    rows = []
    for row in view["rows"]:
        cards = []
        for what, column in row:
            x, w = place(column)
            inner = w - 2 * PAD
            if isinstance(what, str):
                m, io = modules[what], data["modules"][what]
                title = wrap(f"{what} {m['name']}" + (" (later)" if m["first"] == "Later" else ""), inner, HEAD, True)
                body = [(wrap(m["job"], inner, BODY), INK), (wrap("Covers: " + m["covers"], inner, BODY), MUTED)]
                for word, keys, others, incoming in (("Also in", io["in"] + io["optional_in"], sources, True),
                                                     ("Also out", io["out"], users, False)):
                    found = rest(what, keys, others, incoming)
                    if found:
                        body.append((wrap(f"{word}: {found}", inner, BODY), INK))
                cards.append((what, x, w, FILL[what[0]], title, body))
            else:
                cards.append((what[0], x, w, "white", wrap(what[0], inner, HEAD, True), []))
        rows.append(cards)
    for i, cards in enumerate(rows):
        h = max(max(pic.height(t, b) for *_, t, b in cards), 80)
        for key, x, w, fill, title, body in cards:
            pic.box(key, x, pic.y, w, h, fill, title, body, dashed=not body)
        pic.y += h + (pic.gap if i < len(rows) - 1 else 0)
    between = {frozenset((a, b)): [] for a, b, *_ in arrows}
    for a, b, _, how in arrows:
        between[frozenset((a, b))].append(how)
    for a, b, signals, how in arrows:
        both = {"up", "down"} <= set(between[frozenset((a, b))])
        route(pic, data, pic.boxes[a], pic.boxes[b], signals, how, 14 if both else 0)
    if any(how == "bus" for *_, how in arrows):
        x, y, *_ = pic.boxes[find("S6")]
        pic.label(WIDTH / 2 + 14, y - pic.gap / 2, signal_labels(data, ["C7"], 400), LINE["C"], "left")
    for option, before in view.get("options", []):
        x, y, w, h = pic.boxes[option]
        bx, by, bw, bh = pic.boxes[before]
        joint = by + bh + 16  # above the arrow's label
        pic.line([(x + w / 2, y + h), (x + w / 2, joint), (bx + bw / 2, joint)], LINE["P"], head=False, dashed=True)
        pic.label(x + w / 2 - 14, joint + 28, ["can go in here"], LINE["P"], "right")
    if "swap" in view:
        x, y, w, h = pic.boxes[view["swap"][0]]
        pic.line([(x + w, y + h / 2), (x + w + GUTTER, y + h / 2)], LINE["P"], head=False, dashed=True)
        pic.label(WIDTH / 2, y + h / 2, ["or"], LINE["P"], "center")
    pic.save(name)
    return problems


OVERVIEW_ROWS = [
    [("Setup and start", "F")], [("Operator controls", "L"), ("Cameras and objects", "R")],
    [("Demos and learning", "R")], [("Motion control", "F")],
    [("Real arm control", "L"), ("Simulated testbed", "R")], [("Arm and power", "L")]]
# from, to, label, signals it stands for, route
OVERVIEW_ARROWS = [
    ("Setup and start", "Operator controls", "settings, start, stop", "C1 C5", "down"),
    ("Setup and start", "Cameras and objects", "settings, start, stop", "C1 C5", "down"),
    ("Cameras and objects", "Demos and learning", "pictures, object positions", "C12 C13", "down"),
    ("Operator controls", "Motion control", "motion targets", "C7", "down"),
    ("Demos and learning", "Motion control", "motion targets", "C7", "down"),
    ("Motion control", "Real arm control", "joint commands", "C8", "down"),
    ("Real arm control", "Motion control", "joint state", "C9 C10", "up"),
    ("Motion control", "Simulated testbed", "joint commands", "C8", "down"),
    ("Simulated testbed", "Motion control", "joint state", "C9 C10", "up"),
    ("Real arm control", "Arm and power", "motor current", "W1 W3", "down"),
    ("Arm and power", "Real arm control", "motor angles", "W2", "up"),
]


def draw_overview(data, modules):
    pic = Picture("Open RoboLab: how the 38 modules fit together",
                  "Planned design, nothing built yet. The number in each box is the picture with its details "
                  "and its other connections.", swatches=False)
    pic.gap = 112
    problems, members = [], {b: ids.split() for b, (_, ids) in BLOCKS.items()}
    listed = sorted(m for ids in members.values() for m in ids)
    if listed != sorted(modules):
        problems.append("overview: a module is missing or drawn twice")
    for a, b, _, signals, _ in OVERVIEW_ARROWS:
        problems += [f"overview: {s} doesn't go from {a} to {b}" for s in signals.split()
                     if not connects(data, s, members[a], members[b])]
    for i, row in enumerate(OVERVIEW_ROWS):
        cards = []
        for block, column in row:
            x, w = place(column)
            inner = w - 2 * PAD
            pages = "/".join(sorted({ELSEWHERE[m] for m in members[block]}))
            short = ", ".join(f"{m} {modules[m]['name']}" for m in members[block])
            cards.append((block, x, w, wrap(f"{block} ({pages})", inner, HEAD, True),
                          [(wrap(BLOCKS[block][0], inner, BODY), INK), (wrap(short, inner, BODY), MUTED)]))
        h = max(pic.height(t, b) for *_, t, b in cards)
        for block, x, w, title, body in cards:
            pic.box(block, x, pic.y, w, h, FILL["block"], title, body)
        pic.y += h + (pic.gap if i < len(OVERVIEW_ROWS) - 1 else 0)
    pairs = {(a, b) for a, b, *_ in OVERVIEW_ARROWS}
    for a, b, label, signals, how in OVERVIEW_ARROWS:
        start, end = pic.boxes[a], pic.boxes[b]
        both = (b, a) in pairs
        thin = min(start, end, key=lambda box: box[2])
        x = thin[0] + thin[2] / 2 + (0 if not both else -14 if how == "down" else 14)
        y0, y1 = (start[1] + start[3], end[1]) if how == "down" else (start[1], end[1] + end[3])
        color = LINE[signals[0]]
        pic.line([(x, y0), (x, y1)], color)
        right = how == "up" or not both
        near = (y1 if how == "down" else y0) - pic.gap / 2
        pic.label(x + 14 if right else x - 14, near, wrap(label, COLUMN / 2 - 30, LABEL), color, "left" if right else "right")
    pic.save("0-overview")
    return problems


def draw_demo(data, modules, number, demo, sides):
    pic = Picture(f"{number}. {demo}", "Follow the arrows down. An arrow up is what comes back.")
    top, bottoms, problems = pic.y, [], []
    arm = data["groups"]["real_arm"]
    for side, column in (("real", "L"), ("simulation", "R")):
        x, w = place(column)
        x, w = (x, w + GUTTER / 2 - 12) if column == "L" else (x - GUTTER / 2 + 12, w + GUTTER / 2 - 12)
        inner = w - 2 * PAD
        y = top
        pic.text(x, y, ["On the real testbed" if side == "real" else "In simulation"], 32, bold=True)
        y += 56
        shown = set()
        for heading, chain in sides[side]:
            lines = wrap(heading, w, BODY)
            pic.text(x, y, lines, BODY, MUTED)
            y += len(lines) * 1.3 * BODY + 10
            nodes = [(n, arm if n == REAL_ARM else n.split("+")) for n in chain[::2]]
            for i, (node, inside) in enumerate(nodes):
                shown |= set(inside) - ({"H9", "H10"} if node == REAL_ARM else set())  # its box doesn't name these
                if node == REAL_ARM:
                    title, fill = [REAL_ARM + " (" + ", ".join(["S4", "H8", "F1", "F2", "H1 to H4"]) + ")"], FILL["H"]
                elif len(inside) > 1:
                    names = {"S6+S4": "S6, S4 Control and arm driver", "S6+S3": "S6, S3 Control and simulation",
                             "F1+F2": "F1, F2 Arm firmware", "H1+H2+H3+H4": "H1 to H4 Arm and gripper",
                             "H12+H13": "H12, H13 Cameras"}
                    title, fill = [names[node]], FILL[node[0]]
                elif node in modules:
                    title, fill = [f"{node} {modules[node]['name']}"], FILL[node[0]]
                else:
                    title, fill = [node], "white"
                title = wrap(title[0], inner, HEAD, True)
                h = len(title) * 1.3 * HEAD + PAD
                pic.box((side, heading, i), x, y, w, h, fill, title, [], dashed=node not in modules and len(inside) == 1)
                y += h
                if i == len(nodes) - 1:
                    break
                down, _, up = chain[2 * i + 1].partition("|")
                after = nodes[i + 1][1]
                for signals, start, end in ((down.split(), inside, after), (up.split(), after, inside)):
                    problems += [f"{demo}, {side}: {s} doesn't go from {start} to {end}" for s in signals
                                 if not connects(data, s, start, end)]
                half = w / 2 - 34
                left = signal_labels(data, down.split(), half if up else w - 90)
                right = signal_labels(data, up.split(), half)
                gap = max(len(left), len(right)) * 1.3 * LABEL + 26
                at = x + w / 2 - 14 if up else x + 60
                pic.line([(at, y), (at, y + gap)], LINE[down.split()[0][0]])
                pic.label(at - 14 if up else at + 14, y + gap / 2, left, LINE[down.split()[0][0]], "right" if up else "left")
                if up:
                    pic.line([(at + 28, y + gap), (at + 28, y)], LINE[up.split()[0][0]])
                    pic.label(at + 42, y + gap / 2, right, LINE[up.split()[0][0]], "left")
                y += gap
            y += 34
        setups = [s for s in data["setups"] if (s["demo"], s["side"]) == (demo, side)]
        used = set().union(*(setup_modules(data, s) for s in setups))
        extra = shown & set(modules) - used
        if extra:
            problems.append(f"{demo}, {side}: drawn but not part of the demo: {sorted(extra)}")
        other, sentence = MENTIONED.get((demo, side), ("", ""))
        other = set(other.split())
        rest = sorted(used - shown - other, key=lambda m: ("HFS".index(m[0]), int(m[1:])))
        always = set(data["groups"]["always"])
        problems += [f"{demo}, {side}: {m} is part of the demo but not drawn" for m in rest if m not in always | set(arm)]
        if rest:
            lines = wrap("Also needed: " + ", ".join(f"{m} {modules[m]['name']}" for m in rest), w, BODY)
            pic.text(x, y, lines, BODY, MUTED)
            y += len(lines) * 1.3 * BODY
        if other:
            lines = wrap(sentence, w, BODY)
            pic.text(x, y + 8, lines, BODY, MUTED)
            y += len(lines) * 1.3 * BODY + 8
        bottoms.append(y)
    pic.y = max(bottoms)
    pic.save(f"{number}-{demo.lower().replace(' ', '-')}")
    return problems


def main():
    data, modules = load()
    problems = [] if sorted(ELSEWHERE) == sorted(modules) and sum(
        isinstance(m, str) for v in VIEWS.values() for r in v["rows"] for m, _ in r) == len(modules) \
        else ["details: a module is missing or drawn twice"]
    if set(DEMOS) != {s["demo"] for s in data["setups"] if s["side"] != "extra"} - {"Module swap"}:
        problems.append("the demo pictures don't match the demos in module_io.json")
    problems += draw_overview(data, modules)
    for name, view in VIEWS.items():
        problems += draw_view(data, modules, name, view)
    for number, (demo, sides) in enumerate(DEMOS.items(), len(VIEWS) + 1):
        problems += draw_demo(data, modules, number, demo, sides)
    for problem in problems:
        print("FAIL", problem)
    if problems:
        raise SystemExit(1)
    print(f"All checks passed: {len(modules)} modules, {1 + len(VIEWS) + len(DEMOS)} pictures")


if __name__ == "__main__":
    main()
