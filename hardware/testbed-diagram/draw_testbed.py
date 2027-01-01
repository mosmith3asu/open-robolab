"""Draw the full testbed and check its dimensions against the tables in the docs.

Reads the desk layout, supporting hardware, cameras and arm sizes from their
JSON files, so a change there shows up here on the next run. Writes
docs/images/testbed-overview.png and docs/images/testbed-dimensions.png.

Needs numpy and matplotlib. Arm and leader arm shapes are the estimates in the joint layout.
"""

import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, Polygon, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent / name) for name in ("cameras", "desk-layout", "joint-loads", "joint-layout")]
from check_cameras import wrist_lens  # noqa: E402
from check_desk_layout import CELL_M, along_links, footprint, sample_poses, task_poses  # noqa: E402
from check_layout import forward  # noqa: E402

PLOTS = ROOT / "docs/images"
PLATE_M = 0.015          # drawn thickness of the base plate, for looks only
NECK_M = 0.050           # drawn width of the monitor's neck, for looks only
SHOWN_GRASP_M = (0.22, -0.10, 0.03)  # where the arm is drawn reaching to

INK, MUTED, FAINT, BLUE, ORANGE, RED = "#191919", "#666666", "#a5a5a0", "#257de0", "#f47230", "#cf3b34"
WALL, WOOD = "#b9bdc1", "#cba877"
PART, ARM, LEADER, DESK, TABLE, SWEEP, TASK = "#e2e2de", "#8a8a86", "#b9b9b4", "#e3d3c1", "#f7f7f5", "#dcebfb", "#8fbff2"


def load():
    """Everything the drawings need, in meters, in the arm's base frame."""
    read = lambda path: json.loads((ROOT / "hardware" / path).read_text())  # noqa: E731
    layout, desk = read("joint-layout/layout.json"), read("desk-layout/desk_layout.json")
    support, cameras = read("supporting-hardware/supporting_hardware.json"), read("cameras/cameras.json")
    zones = {n: z for n, z in desk["zones"].items() if n not in support["replaces"]} | support["zones"]
    bed = {"layout": layout, "desk": desk, "cameras": cameras, "scene": cameras["scene"],
           "zones": {n: (np.array(z["min_m"]), np.array(z["max_m"])) for n, z in zones.items()}}

    q, ok, target = task_poses(layout, desk, desk["zones"]["task area"]["max_m"][2])
    q, target = q[ok], target[ok]
    pick = np.linalg.norm(target - SHOWN_GRASP_M, axis=-1).argmin()
    points, turn = forward(layout, q[pick])
    bed["arm"] = links(layout, points, 1.0, (0, 0, 0))
    leader = desk["leader"]
    bed["leader"] = links(layout, points, leader["scale"], (*leader["base_axis_m"], desk["zones"]["leader base"]["min_m"][2]))
    enclosure = desk["enclosure"]
    corners = lambda z: (np.array(z["min_m"]), np.array(z["max_m"]))  # noqa: E731
    bed["walls"] = {n: corners(z) for n, z in enclosure["walls"].items()}
    bed["brace"], bed["table"] = corners(enclosure["brace"]), corners(enclosure["table"])
    bed["wrist_m"] = wrist_lens(cameras["wrist"], points, turn)
    bed["swept"] = sample_poses(layout, desk)[1]
    ends = [(p.min(0) - r, p.max(0) + r) for p, r in along_links(layout, bed["swept"])]
    bed["sweep_box"] = np.min([a for a, _ in ends], 0), np.max([b for _, b in ends], 0)
    return bed


def links(layout, points, scale, origin):
    """The arm as (start, end, radius) rounded cylinders, base first."""
    c = layout["clearance_estimates_m"]
    p = {k: np.array(v) for k, v in points.items()}
    along = (p["grasp"] - p["wrist"]) / np.linalg.norm(p["grasp"] - p["wrist"])
    palm = p["grasp"] - along * (c["finger_length"] + c["hand_radius"])
    parts = [(np.array([0, 0, c["base_radius"]]), p["shoulder"], c["base_radius"]),
             (p["shoulder"], p["elbow"], c["upper_arm_radius"]), (p["elbow"], p["wrist"], c["forearm_radius"]),
             (p["wrist"], palm, c["hand_radius"]), (palm, p["grasp"] - along * 0.012, 0.012)]
    return [(a * scale + origin, b * scale + origin, r * scale) for a, b, r in parts]


# --- Shapes -----------------------------------------------------------------

def rounded(a, b, r, steps=24):
    """Outline of a rounded bar between two points on the page."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    angle = np.arctan2(d[1], d[0]) if np.linalg.norm(d) > 1e-9 else 0.0
    t = np.linspace(-np.pi / 2, np.pi / 2, steps)
    end = np.column_stack([np.cos(t + angle), np.sin(t + angle)]) * r
    return np.concatenate([b + end, a - end])


def draw_links(ax, parts, page, scale, color):
    for a, b, r in parts:
        ax.add_patch(Polygon(rounded(page(a), page(b), r * scale), fc=color, ec="white", lw=1, zorder=4))


def smooth(covered):
    """Round off the grid steps in the outline of the swept area, by less than one 10 mm cell or so."""
    soft = np.pad(covered.astype(float), 3)
    for _ in range(3):
        soft = sum(np.roll(soft, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
    return soft[3:-3, 3:-3]


def dim(ax, a, b, at, vertical=False, text="{}", start=None, side=None):
    """Dimension line between a and b, drawn at `at`. The number is always the drawn distance.

    `start` is where the thin helper lines begin, one value or one for each end.
    `side` puts the text beside the line instead of on it, for short distances.
    """
    turn = (lambda u, v: (v, u)) if vertical else (lambda u, v: (u, v))
    if start is not None:
        for end, s in zip((a, b), np.broadcast_to(start, 2)):
            ax.plot(*turn([end, end], [s, at + np.sign(at - s) * 8]), color=FAINT, lw=0.6, zorder=5)
    small = abs(b - a) < 60
    ax.annotate("", turn(a, at), turn(b, at), zorder=6, arrowprops={
        "arrowstyle": "|-|,widthA=0.25,widthB=0.25" if small else "<|-|>,head_width=0.13,head_length=0.35",
        "color": INK, "lw": 0.8, "shrinkA": 0, "shrinkB": 0})
    label = text.format(f"{abs(b - a):.0f}")
    if side is None:
        ax.text(*turn((a + b) / 2, at), label, ha="center", va="center", rotation=90 if vertical else 0, zorder=7,
                bbox={"fc": "white", "ec": "none", "pad": 1.2, "alpha": 0.9})
    else:
        ha = {"left": "right", "right": "left"}.get(side, "center")
        va = {"above": "bottom", "below": "top"}.get(side, "center")
        x, y = turn((a + b) / 2, at)
        ax.text(x + {"left": -9, "right": 9}.get(side, 0), y + {"above": 8, "below": -8}.get(side, 0), label,
                ha=ha, va=va, zorder=7)


def note(ax, text, at, to, **style):
    style = {"ha": "center", "va": "center", "zorder": 8, "linespacing": 1.25} | style
    ax.annotate(text, to, xytext=at, arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8, "shrinkB": 0,
                                                 "relpos": style.pop("relpos", (0.5, 0.5))}, **style)


def style_axes(ax, title, xlabel, ylabel):
    ax.set(aspect="equal", xlabel=xlabel, ylabel=ylabel)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)


# --- Top and front views ----------------------------------------------------

def draw_dimensions(bed, path):
    desk_lo, desk_hi = (np.array(bed["desk"]["desk"][k]) * 1000 for k in ("min_m", "max_m"))
    left, right = -desk_hi[1], -desk_lo[1]
    front, rear = desk_lo[0], desk_hi[0]
    zones = {n: (a * 1000, b * 1000) for n, (a, b) in bed["zones"].items()}
    # Both views run left to right as the operator sees the desk, so across = -y.
    across = {n: (-b[1], -a[1]) for n, (a, b) in zones.items()}
    tags = [np.array(c) * 1000 for c in bed["cameras"]["tags"]["reference_centers_m"]]
    tag = bed["cameras"]["tags"]["reference_size_m"] * 1000
    leader = -bed["desk"]["leader"]["base_axis_m"][1] * 1000
    page_lo = min(left - 150, *(a for a, _ in across.values()))
    page_hi = max(right + 100, *(b + 45 for _, b in across.values()), leader + 270)

    fig, (top, face) = plt.subplots(2, 1, figsize=(13.5, 14.6), layout="constrained",
                                    gridspec_kw={"height_ratios": [1010, 1190]}, sharex=True)

    def box(ax, name, axis, **style):
        (u0, u1), (v0, v1) = across[name], (zones[name][0][axis], zones[name][1][axis])
        style = {"fc": PART, "ec": MUTED, "lw": 1, "zorder": 2} | style
        ax.add_patch(Rectangle((u0, v0), u1 - u0, v1 - v0, **style))

    def middle(name, axis):
        return sum(across[name]) / 2, (zones[name][0][axis] + zones[name][1][axis]) / 2

    def sweep(ax, order, shift):
        # footprint() maps the first two columns, so reorder them for the front view.
        moved = {k: v[:, order] - shift for k, v in bed["swept"].items()}
        centers, covered = footprint(bed["layout"], moved)
        u, v = (centers + shift[1]) * 1000, (centers + shift[0]) * 1000
        soft = smooth(covered)
        if order[0] == 2:
            v, soft = v[v > -1], soft[v > -1]
        ax.contourf(-u, v, soft, levels=[0.5, 1.5], colors=[SWEEP], zorder=1)

    # From above
    top.add_patch(Rectangle((left, front), right - left, rear - front, fc=DESK, ec=INK, lw=1.2, zorder=0))
    barriers = [(a * 1000, b * 1000, WALL) for a, b in bed["walls"].values()] + [(*(1000 * v for v in bed["brace"]), WOOD)]
    for a, b, color in barriers:
        top.add_patch(Rectangle((-b[1], a[0]), b[1] - a[1], b[0] - a[0], fc=color, ec=INK, lw=0.8, zorder=3))
    sweep(top, [0, 1, 2], np.zeros(3))
    dashed = {"fc": "none", "ls": (0, (4, 3))}
    for name in ("power box", "USB-to-CAN adapter"):
        box(top, name, 0, **dashed)
    for name in ("arm base", "leader base", "arm clamp, left", "arm clamp, right", "leader clamp", "monitor stand",
                 "monitor", "lamp arm"):
        box(top, name, 0)
    box(top, "task area", 0, fc=TASK, ec=BLUE)
    box(top, "emergency stop", 0, fc=RED, ec=RED)
    page = lambda p: (-p[1] * 1000, p[0] * 1000)  # noqa: E731
    draw_links(top, bed["arm"], page, 1000, ARM)
    draw_links(top, bed["leader"], page, 1000, LEADER)
    for c in tags:
        top.add_patch(Rectangle((-c[1] - tag / 2, c[0] - tag / 2), tag, tag, color=INK, zorder=2))
    top.plot(0, 0, "+", color=INK, ms=12, mew=1.5, zorder=9)

    task = zones["task area"]
    dim(top, left, right, rear + 135, text="pegboard {}", start=rear)
    dim(top, left, 0, rear + 80, start=(rear, rear + 60))
    dim(top, 0, right, rear + 80, start=(rear + 60, rear))
    if across["monitor"][1] > right:
        dim(top, right, across["monitor"][1], rear + 80, start=(rear, zones["monitor"][1][0]))
    dim(top, front, rear, left - 95, vertical=True, text="pegboard {}", start=left)
    steps = [front, 0, task[0][0], task[1][0], rear]
    for a, b in zip(steps, steps[1:]):
        dim(top, a, b, left - 40, vertical=True, start=left)
    for v in steps[1:-1]:
        top.plot([left, -100 if v == 0 else across["task area"][0]], [v, v], color=FAINT, lw=0.6, zorder=2)
    dim(top, *across["task area"], task[1][0] + 32, start=task[1][0])
    ys, xs = sorted({-c[1] for c in tags}), sorted({c[0] for c in tags})
    dim(top, ys[0], ys[-1], xs[-1] + 48, start=xs[-1], text="tags {}")
    dim(top, xs[0], xs[-1], ys[-1] + 58, vertical=True, start=ys[-1], text="tags {}")
    top.text(ys[-1] + 28, xs[0] - 6, f"reference tag,\n{tag:.0f} square (4)", va="top", zorder=7)
    base = zones["arm base"]
    dim(top, 0, middle("emergency stop", 0)[0], front - 120, start=(front - 100, front))
    dim(top, 0, leader, front - 170, text="{} between the two base axes", start=(front - 100, front - 50))
    top.add_patch(Circle((leader, 0), bed["desk"]["leader"]["scale"] * 500, fill=False, ec=MUTED, lw=1,
                         ls=(0, (4, 3)), zorder=2))
    top.text(leader, 170, f"leader arm's reach,\nradius {bed['desk']['leader']['scale'] * 500:.0f}",
             ha="center", color=MUTED, zorder=7)
    dim(top, *across["leader base"], zones["leader base"][1][0] + 22, start=zones["leader base"][1][0])
    top.text(leader - 72, 20, "leader arm\nbase", ha="right", va="center", zorder=7)
    top.text(leader + 18, front - 52, "operator sits here", va="center", color=MUTED, zorder=7)
    dim(top, *across["arm base"], base[0][0] - 25, start=base[0][0])
    top.text(-93, base[1][0] - 22, "arm base", zorder=7, fontsize=9.5)
    note(top, "two C-clamps", (-290, front - 60), (across["arm clamp, left"][0], -120), ha="right")
    top.text(*(np.array(middle("task area", 0)) + [-75, 0]), "task area", ha="center", va="center", zorder=7)
    low, high = (v * 1000 for v in bed["sweep_box"])
    dim(top, rear, high[0], 40, vertical=True, side="right", start=0,
        text="{} past the board, refused there" if high[0] > rear else "{} to the rear wall")
    top.text(0, front - 70, "brace, above the open front", ha="center", va="center", zorder=7)
    top.text(-20, min(rear, high[0]) - 48, "area the arm can sweep", ha="center", color="#1b5fae", zorder=7)
    u, v = across["power box"], (zones["power box"][0][0], zones["power box"][1][0])
    top.text(u[0] + 38, v[1] - 38, f"power box, under\nthe table, {u[1] - u[0]:.0f} × {v[1] - v[0]:.0f}", va="center", zorder=7)
    note(top, "USB-to-CAN\nadapter, under", (-275, 215), middle("USB-to-CAN adapter", 0))
    stop = zones["emergency stop"]
    top.text(across["emergency stop"][0] - 25, front + 70, f"emergency stop,\n{stop[1][1] - stop[0][1]:.0f} × "
             f"{stop[1][0] - stop[0][0]:.0f}", ha="right", va="center", zorder=7)
    a, b = zones["monitor"], zones["monitor stand"]
    top.text(np.mean(across["monitor"]) + 55, middle("monitor", 0)[1], f"24-inch monitor, {a[1][1] - a[0][1]:.0f} wide",
             ha="center", va="center", zorder=7)
    top.text(np.mean(across["monitor stand"]), b[0][0] + 50, f"stand\n{b[1][1] - b[0][1]:.0f} × {b[1][0] - b[0][0]:.0f}",
             ha="center", va="center", zorder=7)
    u, v = middle("lamp head", 0)
    wide = np.diff(across["lamp head"])[0]
    top.add_patch(Circle((u, v), wide / 2, fill=False, ec=INK, lw=1, ls=(0, (4, 3)), zorder=5))
    note(top, f"lamp head, {wide:.0f} across,\noverhead", (u + 130, v - 190), (u, v - wide / 2))
    lens, mount = (np.array(bed["scene"][k]) * 1000 for k in ("lens_m", "mount_m"))
    top.plot([-lens[1], -mount[1]], [lens[0], mount[0]], color=MUTED, lw=4, zorder=5)
    aim = np.array(bed["scene"]["aim_m"]) * 1000
    top.annotate("", (-aim[1], aim[0]), (-lens[1], lens[0]), zorder=5,
                 arrowprops={"arrowstyle": "-|>", "color": ORANGE, "lw": 1.3, "ls": (0, (5, 3)), "shrinkB": 0})
    top.plot(-lens[1], lens[0], "o", color=ORANGE, ms=11, mec="white", mew=1.2, zorder=6)
    dim(top, -lens[1], 0, lens[0] - 25, start=(lens[0], lens[0] - 15), text="lens {}")
    dim(top, 0, lens[0], -lens[1] - 32, vertical=True, start=(0, -lens[1]), text="lens {}")
    top.text(left + 6, rear + 16, "scene camera,\non the rear wall", zorder=7, va="bottom",
             bbox={"fc": "white", "ec": "none", "pad": 1})
    spot = page(bed["wrist_m"])
    top.plot(*spot, "o", color=ORANGE, ms=9, mec="white", mew=1.2, zorder=6)
    note(top, "wrist camera", (345, 262), spot)
    top.set(xlim=(page_lo, page_hi), ylim=(front - 200, rear + 165))
    style_axes(top, "From above", "", "Forward of the arm's base axis (mm)  =  x")
    top.tick_params(labelbottom=True)

    # From the front, where the operator sits
    sweep(face, [2, 1, 0], np.array([0.35, 0, 0]))
    under = min(z[0][2] for z in zones.values())
    a, b = bed["walls"]["rear_wall"]
    face.add_patch(Rectangle((left, a[2] * 1000), right - left, (b - a)[2] * 1000, fc=WALL, ec="none", alpha=0.35, zorder=0))
    for a, b, color in barriers[1:]:
        face.add_patch(Rectangle((-b[1], a[2]), b[1] - a[1], b[2] - a[2], fc=color, ec=INK, lw=0.8, alpha=0.85, zorder=3))
    for name in ("lamp arm", "lamp head", "monitor stand", "monitor"):
        box(face, name, 2)
    face.annotate("", (-aim[1], aim[2]), (-lens[1], lens[2]), zorder=3,
                  arrowprops={"arrowstyle": "-|>", "color": ORANGE, "lw": 1.3, "ls": (0, (5, 3)), "shrinkB": 0})
    face.plot(-lens[1], lens[2], "o", color=ORANGE, ms=11, mec="white", mew=1.2, zorder=6)
    dim(face, 0, lens[2], left - 40, vertical=True, start=(left, -lens[1]), text="lens {}")
    face.text(-lens[1] + 24, lens[2] - 30, "scene camera", zorder=7)
    table = [v * 1000 for v in bed["table"]]
    more = max(b for _, b in across.values()) + 20
    face.add_patch(Rectangle((-table[1][1], table[0][2]), (table[1] - table[0])[1], (table[1] - table[0])[2], fc=TABLE, ec=INK, lw=1.2, zorder=3))
    face.add_patch(Rectangle((-table[0][1], table[0][2]), more + table[0][1], (table[1] - table[0])[2], fc=TABLE, ec=MUTED, lw=1, ls=(0, (4, 3)), zorder=2))
    face.text(more - 10, table[0][2] - 22, "more table, or a second one", ha="right", va="center", color=MUTED, zorder=7)
    face.add_patch(Rectangle((left, table[1][2]), right - left, -table[1][2], fc=DESK, ec=INK, lw=1.2, zorder=3))
    dim(face, 0, barriers[0][1][2], left - 95, vertical=True, start=left, text="walls {}")
    note(face, "brace", (60, barriers[-1][1][2] + 60), (20, barriers[-1][1][2] - 15))
    box(face, "power box", 2)
    box(face, "USB-to-CAN adapter", 2)
    neck = np.mean(across["monitor stand"])
    face.add_patch(Rectangle((neck - NECK_M * 500, zones["monitor stand"][1][2]), NECK_M * 1000,
                             zones["monitor"][0][2] - zones["monitor stand"][1][2], fc=PART, ec=MUTED, zorder=2))
    box(face, "task area", 2, fc="none", ec=BLUE, ls=(0, (4, 3)), zorder=5)
    face.add_patch(Rectangle((across["arm base"][0], 0), np.diff(across["arm base"])[0], PLATE_M * 1000, fc=PART, ec=MUTED, zorder=3))
    page = lambda p: (-p[1] * 1000, p[2] * 1000)  # noqa: E731
    draw_links(face, bed["arm"], page, 1000, ARM)
    draw_links(face, bed["leader"], page, 1000, LEADER)
    box(face, "leader base", 2, zorder=3)
    for name in ("arm clamp, left", "arm clamp, right", "leader clamp"):
        box(face, name, 2, zorder=5)
    box(face, "emergency stop", 2, fc=RED, ec=RED, zorder=5)
    face.plot(*page(bed["wrist_m"]), "o", color=ORANGE, ms=9, mec="white", mew=1.2, zorder=6)
    note(face, "wrist camera", (255, 235), page(bed["wrist_m"]))

    shoulder = bed["layout"]["lengths_m"]["desk_to_shoulder"] * 1000
    dim(face, 0, high[2], -230, vertical=True, start=-60, text="arm's highest point {}")
    face.text(130, high[2] - 220, "area the arm\ncan sweep", color="#1b5fae", ha="center", zorder=7)
    face.plot(0, shoulder, "+", color=INK, ms=12, mew=1.5, zorder=9)
    dim(face, 0, shoulder, -165, vertical=True, start=(-165, 0), text="shoulder {}")
    dim(face, 0, stop[1][2], across["emergency stop"][1] + 25, vertical=True, start=across["emergency stop"][1], text="{}")
    face.text(across["emergency stop"][0] - 30, 100, "emergency\nstop", ha="right", va="center", zorder=7)
    dim(face, table[1][2], zones["leader base"][1][2], across["leader base"][1] + 32, vertical=True,
        start=across["leader base"][1])
    face.text(across["leader base"][0] - 12, 20, "leader arm\nbase", ha="right", va="center", zorder=7)
    note(face, "C-clamp", (leader + 90, -110), (leader, -110))
    a, b = zones["monitor"]
    at = across["monitor"][1] + 25
    dim(face, a[2], b[2], at, vertical=True, start=across["monitor"][1])
    dim(face, 0, a[2], at, vertical=True, start=(right, across["monitor"][1]))
    face.text(*(np.array(middle("monitor", 2)) + [60, 60]), "monitor", ha="center", va="center", zorder=7)
    a, b = zones["lamp head"]
    at = across["lamp head"][1] + 40
    dim(face, a[2], b[2], at, vertical=True, start=across["lamp head"][1])
    dim(face, 0, a[2], at, vertical=True, start=across["lamp head"][1])
    face.text(*middle("lamp head", 2), "lamp\nhead", ha="center", va="center", zorder=7)
    box_lo, box_hi = zones["power box"]
    dim(face, 0, table[0][2], left - 40, vertical=True, side="left", text="board, strips\nand table {}", start=left)
    dim(face, box_lo[2], box_hi[2], across["power box"][0] - 45, vertical=True, side="left",
        start=across["power box"][0])
    face.text(*middle("power box", 2), "power box", ha="center", va="center", zorder=7)
    dim(face, *across["power box"], box_lo[2] - 35, start=box_lo[2])
    note(face, "two C-clamps", (110, under + 20), (across["arm clamp, right"][1], under + 40), ha="left")
    dim(face, table[0][2], under, 330, vertical=True, start=(330, 55), text="{}")
    face.text(right, under - 32, "computer: on the floor to the right, no set position", ha="right", va="center",
              color=MUTED, zorder=7)
    tallest = max(high[2], *(z[1][2] for z in zones.values()), lens[2])
    face.set(xlim=(page_lo, page_hi), ylim=(under - 60, tallest + 70))
    style_axes(face, "From the front, as the operator sees it", "Right of the arm's base axis (mm)  =  −y", "Height above the pegboard (mm)  =  z")
    fig.suptitle(f"Open RoboLab testbed on a pegboard of {right - left:.0f} × {rear - front:.0f} mm, with walls on three sides. All dimensions in mm, "
                 "planned and not yet built.", x=0.01, ha="left", fontsize=11, color=MUTED)
    fig.savefig(path, dpi=160)
    plt.close(fig)


# --- Overview in perspective-free 3D ----------------------------------------

class View:
    """Looks down at the desk from the front right, without perspective."""

    def __init__(self, turn_deg=-34, down_deg=28):
        a, e = np.radians([turn_deg, down_deg])
        self.look = np.array([np.cos(e) * np.cos(a), -np.cos(e) * np.sin(a), -np.sin(e)])
        self.right = np.array([-np.sin(a), -np.cos(a), 0])
        self.up = np.cross(self.right, self.look)

    def __call__(self, p):
        p = np.asarray(p, float) * 1000
        return np.stack([p @ self.right, p @ self.up], -1)

    def faces(self, lo, hi):
        """The three visible faces of a box, with how lit each one is."""
        for axis, light in ((0, 0.86), (1, 0.93), (2, 1.0)):
            i, j = [k for k in range(3) if k != axis]
            corner = np.zeros((4, 3))
            corner[:, axis] = (lo if self.look[axis] > 0 else hi)[axis]
            corner[:, i], corner[:, j] = [lo[i], hi[i], hi[i], lo[i]], [lo[j], lo[j], hi[j], hi[j]]
            yield self(corner), light

    def in_front(self, a, b):
        """Whether solid a could hide part of solid b, from the boxes around them."""
        return not any((a[0][i] >= b[1][i] - 1e-9) if self.look[i] > 0 else (a[1][i] <= b[0][i] + 1e-9) for i in range(3))

    def back_to_front(self, solids):
        left, done = list(solids), []
        while left:
            free = [s for s in left if not any(self.in_front(s, o) and not self.in_front(o, s) for o in left if o is not s)]
            pick = max(free or left, key=lambda s: (np.add(s[0], s[1]) / 2) @ self.look)
            left = [s for s in left if s is not pick]
            done.append(pick)
        return done


def draw_overview(bed, path):
    view, zones = View(), bed["zones"]
    fig, ax = plt.subplots(figsize=(13, 9.6), layout="constrained")
    shade = lambda color, light: np.array(matplotlib.colors.to_rgb(color)) * light  # noqa: E731

    def solid(lo, hi, color, edge=MUTED):
        def paint():
            for face, light in view.faces(lo, hi):
                ax.add_patch(Polygon(face, fc=shade(color, light), ec=edge, lw=0.8, joinstyle="round"))
        return lo, hi, paint

    def drum(a, b, r, z0, z1, color):
        """An upright cylinder at (a, b)."""
        t = np.linspace(0, 2 * np.pi, 61)
        ahead = np.array([*view.look[:2], 0]) / np.linalg.norm(view.look[:2])
        ring = np.array([a, b, 0]) + r * (np.outer(np.cos(t), view.right) + np.outer(np.sin(t), ahead))
        low, high = view(ring + [0, 0, z0]), view(ring + [0, 0, z1])

        def paint():
            ax.add_patch(Polygon(np.concatenate([low[30:], high[:31]]), fc=shade(color, 0.9), ec=MUTED, lw=0.8))
            ax.add_patch(Polygon(high, fc=color, ec=MUTED, lw=0.8))
        return np.array([a - r, b - r, z0]), np.array([a + r, b + r, z1]), paint

    def bar(a, b, r, color):
        return (np.minimum(a, b) - r, np.maximum(a, b) + r,
                lambda: ax.add_patch(Polygon(rounded(view(a), view(b), r * 1000), fc=color, ec="white", lw=1)))

    def flat(corners, **style):
        ax.add_patch(Polygon(view(np.column_stack([corners, np.zeros(len(corners))])), **style))

    def ground(lo, hi):
        return np.array([[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]])

    lo, hi = (np.array(bed["desk"]["desk"][k]) for k in ("min_m", "max_m"))
    under = [n for n, z in zones.items() if z[1][2] <= bed["table"][0][2] + 1e-9]
    for name in ("arm clamp, left", "arm clamp, right", "leader clamp"):
        solid(*zones[name], PART)[2]()
    table, more = bed["table"], min(z[0][1] for z in zones.values()) - 0.02
    solid(np.array([table[0][0], more, table[0][2]]), table[1], TABLE, INK)[2]()
    solid(np.append(lo, table[1][2]), np.append(hi, 0.0), DESK, INK)[2]()
    for name in ("rear_wall", "left_wall"):
        solid(*bed["walls"][name], WALL, INK)[2]()
    centers, covered = footprint(bed["layout"], bed["swept"])
    grid = view(np.stack([*np.meshgrid(centers, centers, indexing="ij"), np.zeros((len(centers),) * 2)], -1))
    on_desk = [np.where((centers >= lo[i]) & (centers <= hi[i]))[0] for i in (0, 1)]
    part = np.ix_(*on_desk)
    ax.contourf(grid[..., 0][part], grid[..., 1][part], smooth(covered)[part], levels=[0.5, 1.5], colors=[SWEEP])
    flat(ground(*zones["task area"]), fc=TASK, ec=BLUE, lw=1.2)
    for name in under:
        for face, _ in view.faces(*zones[name]):
            ax.add_patch(Polygon(face, fill=False, ec=MUTED, lw=0.9, ls=(0, (4, 3))))
    half = bed["cameras"]["tags"]["reference_size_m"] / 2
    for c in bed["cameras"]["tags"]["reference_centers_m"]:
        flat(ground(np.array(c) - half, np.array(c) + half), color=INK, lw=0)

    mid = lambda name: (zones[name][0] + zones[name][1]) / 2  # noqa: E731
    solids = []
    skip = {"task area", "arm base", "lamp head", *under}
    for name, (a, b) in zones.items():
        if name in skip:
            continue
        a = np.maximum(a, [*lo - 2, 0 if "arm" in name else table[1][2]]) if "clamp" in name else a
        solids.append(solid(a, b, {"emergency stop": RED, "monitor": "#c9c9c4"}.get(name, PART)))
    a, b = zones["lamp head"]
    solids.append(drum(*((a + b) / 2)[:2], (b - a)[0] / 2, a[2], b[2], PART))
    screen, foot = zones["monitor"], zones["monitor stand"]
    solids.append(solid(np.array([screen[0][0], mid("monitor stand")[1] - NECK_M / 2, foot[1][2]]),
                        np.array([screen[1][0], mid("monitor stand")[1] + NECK_M / 2, screen[0][2]]), PART))
    base = zones["arm base"]
    solids.append(solid(base[0], np.array([*base[1][:2], PLATE_M]), PART))
    solids += [bar(*p, ARM) for p in bed["arm"]] + [bar(*p, LEADER) for p in bed["leader"]]
    s = bed["scene"]
    lens, mount = np.array(s["lens_m"]), np.array(s["mount_m"])
    solids.append(solid(lens + [0.02, -0.01, -0.01], mount + [0, 0.01, 0.01], PART))
    solids.append(solid(lens - [0.02, 0.04, 0.02], lens + [0.02, 0.04, 0.02], ORANGE, "white"))
    solids.append(solid(bed["wrist_m"] - 0.016, bed["wrist_m"] + 0.016, ORANGE, "white"))
    for _, _, paint in view.back_to_front(solids):
        paint()
    # The right wall is only outlined, so that it doesn't hide the arm
    for face, _ in view.faces(*bed["walls"]["right_wall"]):
        ax.add_patch(Polygon(face, fc="none", ec=INK, lw=0.9, ls=(0, (4, 3))))
    solid(*bed["brace"], WOOD)[2]()
    for corner in ground(*zones["task area"]):
        ax.plot(*np.array([view(lens), view([*corner, 0])]).T, color=ORANGE, lw=0.9, ls=(0, (5, 4)), alpha=0.8)

    def label(text, spot, dx, dy, **style):
        spot = view(spot)
        note(ax, text, spot + [dx, dy], spot, fontsize=11, bbox={"fc": "white", "ec": "none", "pad": 1.5}, **style)

    lengths = bed["layout"]["lengths_m"]
    reach = sum(lengths.values()) - lengths["desk_to_shoulder"]
    task = np.subtract(*zones["task area"][::-1]) * 1000
    size = (hi - lo) * 1000
    label(f"6-joint arm,\n{reach * 1000:.0f} mm reach", bed["arm"][1][1], 190, 130)
    label("wrist camera", bed["wrist_m"], 190, 60)
    label("4 reference tags", [*bed["cameras"]["tags"]["reference_centers_m"][3], 0], 110, 65)
    label(f"task area,\n{task[1]:.0f} × {task[0]:.0f} mm", [zones["task area"][1][0] - 0.05, zones["task area"][0][1] + 0.01, 0], 175, -45)
    label("emergency stop", mid("emergency stop"), -130, -190)
    label("power box and USB-to-CAN\nadapter, under the table", zones["power box"][0] + [0, 0.2, 0], -60, -170)
    label("two C-clamps", zones["arm clamp, right"][0] + [0.03, 0, 0.05], 30, -140)
    label("leader arm, moved by\nthe operator's hand", (zones["leader base"][0] + [0.06, 0, 0.04]), 300, -150)
    label("scene camera", lens, -30, 90)
    label("lamp", [*mid("lamp head")[:2], zones["lamp head"][1][2]], 60, 100)
    ax.text(*view(mid("monitor") + [-0.03, -0.08, 0.04]), "monitor", ha="center", va="center", fontsize=11)
    ax.text(*(view([lo[0], bed["desk"]["leader"]["base_axis_m"][1], 0]) + [70, -190]), "operator sits here", fontsize=11, color=MUTED)
    ax.text(*(view([lo[0], hi[1], 0]) + [30, -150]), f"{size[1]:.0f} × {size[0]:.0f} mm pegboard", ha="center", fontsize=11, color=MUTED)
    ax.set_title("Open RoboLab testbed: planned layout, arm shapes estimated", loc="left", fontsize=13, fontweight="bold")
    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.margins(0.06)
    ax.axis("off")
    fig.savefig(path, dpi=160, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


# --- Check against the tables in the docs -----------------------------------

def table(page):
    """Rows of every table in a docs page, by the first cell."""
    rows = {}
    for line in (ROOT / "docs" / page).read_text().replace("−", "-").replace("**", "").splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows.setdefault(cells[0], cells[1:])
    return rows


def numbers(text):
    return [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text)]


def check_tables(bed):
    """Compare every position and size in the docs tables with the JSON values. Returns (count, differences)."""
    zones, rows, wrong, count = bed["zones"], {}, [], 0
    desk, support, cameras = table("desk-layout.md"), table("supporting-hardware.md"), table("cameras.md")

    def same(name, found, expected):
        nonlocal count
        expected = np.atleast_1d(expected)
        count += len(expected)
        if len(found) != len(expected) or (np.abs(np.array(found) - expected) > 0.51).any():
            wrong.append(f"{name}: docs {found}, JSON {[round(float(v), 1) for v in expected]}")

    def zone(name, cells, z, y_pair=0, sizes=3):
        a, b = (np.array(end) * 1000 for end in (z.values() if isinstance(z, dict) else z))
        same(f"{name}, x", numbers(cells[0]), [a[0], b[0]])
        same(f"{name}, y", numbers(cells[1])[2 * y_pair:2 * y_pair + 2], [a[1], b[1]])
        same(f"{name}, size", numbers(cells[2])[:sizes], (b - a)[:sizes])

    own = bed["desk"]["zones"]
    zone("Pegboard", desk["Pegboard"], bed["desk"]["desk"], sizes=2)
    zone("Arm base plate", desk["Arm base plate"], own["arm base"])
    for row, name in (("Task area", "task area"), ("Leader arm base", "leader base"), ("Emergency stop", "emergency stop"),
                      ("Screen", "screen"), ("Electronics", "electronics")):
        zone(f"desk layout, {row}", desk[row], own[name])
    for row, name, sizes in (("Emergency stop", "emergency stop", 3), ("Power box, under the table", "power box", 3),
                             ("USB-to-CAN adapter, under the table", "USB-to-CAN adapter", 3),
                             ("Leader arm clamp", "leader clamp", 2), ("Lamp arm", "lamp arm", 2), ("Monitor stand", "monitor stand", 2),
                             ("Monitor, 24-inch", "monitor", 2)):
        zone(row, support[row], zones[name], sizes=sizes)
    for pair, name in enumerate(("arm clamp, left", "arm clamp, right")):
        zone(name, support["Arm clamps, two"], zones[name], pair, sizes=2)
    zone("Lamp head", support["Lamp head"], zones["lamp head"], sizes=1)
    mm = lambda name, end: zones[name][end][2] * 1000  # noqa: E731
    same("Lamp head, heights", numbers(support["Lamp head"][2])[1:], [mm("lamp head", 0), mm("lamp head", 1)])
    same("Monitor, heights", numbers(support["Monitor, 24-inch"][2])[2:], [mm("monitor", 0), mm("monitor", 1)])
    same("Lamp arm, heights", numbers(support["Lamp arm"][2])[2:], [mm("lamp arm", 0), mm("lamp arm", 1)])
    same("Arm clamps, top", numbers(support["Arm clamps, two"][2])[2:], mm("arm clamp, left", 1))
    same("Leader clamp, top", numbers(support["Leader arm clamp"][2])[2:], mm("leader clamp", 1))
    scene = bed["scene"]
    same("Scene camera lens", numbers(cameras["Lens"][0]), np.array(scene["lens_m"]) * 1000)
    same("Scene camera aim", numbers(cameras["Aims at"][0]), np.array(scene["aim_m"]) * 1000)
    same("Scene camera mount", numbers(cameras["Mount on the wall"][0]), np.array(scene["mount_m"]) * 1000)
    for name, (a, b) in {**bed["walls"], "brace": bed["brace"]}.items():
        row = name.replace("_", " ").capitalize()
        zone(row, desk[row], (a, b))
    low, high = (v * 1000 for v in bed["sweep_box"])
    same("Sweep, x", numbers(desk["Area the moving arm can sweep, x"][0]), [low[0], high[0]])
    same("Sweep, y", numbers(desk["Area the moving arm can sweep, y"][0]), [low[1], high[1]])
    same("Sweep, top", numbers(desk["Highest point of the arm"][0]), high[2])
    return count, wrong


def main():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.edgecolor": "#cccccc",
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
    bed = load()
    draw_overview(bed, PLOTS / "testbed-overview.png")
    draw_dimensions(bed, PLOTS / "testbed-dimensions.png")
    print(f"Pictures: {PLOTS}/testbed-overview.png and testbed-dimensions.png")
    count, wrong = check_tables(bed)
    for line in wrong:
        print("FAIL ", line)
    print(f"{'FAIL' if wrong else 'pass'}  positions and sizes in the docs tables match the drawing: "
          f"{count} numbers compared, {len(wrong)} entries differ")
    raise SystemExit(1 if wrong else 0)


if __name__ == "__main__":
    main()
