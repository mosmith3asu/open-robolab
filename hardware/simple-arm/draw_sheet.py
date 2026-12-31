"""Draw the three-view sheet of the simplified arm from arm_parts.py, without hidden lines.

    python hardware/simple-arm/draw_sheet.py [output.png]

Needs matplotlib. Blue sizes are given (data sheets, joint layout, approved test joint), orange ones are our choice.
"""

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle

from arm_parts import FLANGE, GRASP, J2, J3, J5, Z, bounds, build

COLOR = {"base": "#c9d1da", "bearing": "#8f9aa6", "gearbox": "#cfe0a4", "motor": "#bdbdbd", "link": "#9cc7e8", "servo": "#f3b77a", "connector": "#e58fa0", "gripper": "#d9c7ee"}
NAMES = {"base": "Base", "bearing": "Turntable", "gearbox": "Gearbox shell", "motor": "Motor", "link": "Link", "servo": "Servo", "connector": "Connector", "gripper": "Gripper"}
GIVEN, OURS = "#1f5fbf", "#c23b00"
# view: horizontal axis, vertical axis, depth axis, sign of depth toward the viewer
VIEWS = {"side": ("x", "z", "y", -1), "front": ("y", "z", "x", 1), "top": ("x", "y", "z", 1)}


def view(ax, parts, name):
    h, v, depth, toward = VIEWS[name]
    order = sorted(parts, key=lambda p: max(toward * e for e in bounds(p)[depth]))
    for p in order:
        b = bounds(p)
        style = dict(fc=COLOR[p["kind"]], ec="#222", lw=0.9)
        if p["shape"] == "cylinder" and p["axis"] == depth:
            ax.add_patch(Circle((sum(b[h]) / 2, sum(b[v]) / 2), p["radius"], **style))
        else:
            ax.add_patch(Rectangle((b[h][0], b[v][0]), b[h][1] - b[h][0], b[v][1] - b[v][0], **style))
    ax.set_aspect("equal")
    ax.axis("off")


def dim(ax, a, b, at, color, vertical=True, text=None, ext=None):
    label = text or f"{abs(b - a):.0f}"
    p, q = ((at, a), (at, b)) if vertical else ((a, at), (b, at))
    ax.annotate("", p, q, arrowprops=dict(arrowstyle="<->", color=color, lw=1, shrinkA=0, shrinkB=0))
    middle = (a + b) / 2
    box = dict(fc="white", ec="none", pad=1)
    ax.text(*((at, middle) if vertical else (middle, at)), label, color=color, ha="center", va="center", bbox=box, fontsize=10.5)
    if ext is not None:
        for end in (a, b):
            ax.plot(*(([ext, at], [end, end]) if vertical else ([end, end], [ext, at])), color=color, lw=0.6, alpha=0.7)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "simple-arm-views.png"
    parts = build()
    fig, axes = plt.subplots(1, 3, figsize=(19, 14), gridspec_kw={"width_ratios": [1.05, 1.35, 1.0], "wspace": 0.02})
    side, front, top = axes
    view(side, parts, "side")
    view(front, parts, "front")
    view(top, parts, "top")
    wide = lambda text: [f(bounds(p)["y"][k] for p in parts if p["name"].startswith(text)) for f, k in ((min, 0), (max, 1))]
    r = lambda pair: [round(v, 1) for v in pair]

    side.set_title("From the right side", fontsize=14, fontweight="bold")
    x = -125
    for a, b in ((0, J2), (J2, J3), (J3, J5), (J5, FLANGE), (FLANGE, GRASP)):
        dim(side, a, b, x, GIVEN, ext=-60)
    dim(side, *Z["base"]["x"], -25, OURS, vertical=False, ext=0)
    dim(side, -55, 55, 272, GIVEN, vertical=False, text="Ø110", ext=J2)
    dim(side, 0, Z["base"]["height"], 115, OURS, ext=90)
    for z, text in ((J2, "J2"), (J3, "J3"), (J5, "J5")):
        side.plot(0, z, "+", color="#b03030", ms=12, mew=1.6, zorder=50)
        side.text(8, z + 6, text, color="#b03030", fontsize=11, fontweight="bold", zorder=50)
    side.set_xlim(-150, 150)

    front.set_title("From the front", fontsize=14, fontweight="bold")
    for name, y in (("upper arm fork", 18), ("forearm fork", 300)):
        dim(front, *r(wide(name)), {"upper arm fork": -25, "forearm fork": 283}[name], OURS, vertical=False, ext={"upper arm fork": 170, "forearm fork": 320}[name])
    dim(front, *r((-55, 55)), 700, OURS, vertical=False, ext=628)
    notes = [("Tool connector", (30, 580), (150, 585)), ("J6 servo", (-30, 555), (150, 555)), ("J5 servo", (0, 500), (150, 520)), ("J4 servo", (-20, 445), (150, 455)),
             ("Forearm connector, Ø63", (31, 417), (150, 425)), ("Elbow gearbox, 80%\nof the shoulder's", (45, 380), (150, 380)), ("Upper arm neck", (45, 292), (150, 300)),
             ("Upper arm connector, Ø63", (31, 261), (150, 266)), ("Shoulder motor", (50, 190), (150, 205)), ("Room for the axle stub", (80, 150), (150, 150)),
             ("Turntable bearing", (45, 76), (150, 95)), ("J1 motor, gears and\ndrivers inside", (60, 35), (150, 40))]
    for text, at, to in notes:
        front.annotate(text, at, to, va="center", fontsize=11, arrowprops=dict(arrowstyle="-", color="#444", lw=0.8))
    front.annotate("Shoulder\ngearbox", (-40, 170), (-150, 215), va="center", ha="center", fontsize=11, arrowprops=dict(arrowstyle="-", color="#444", lw=0.8))
    front.annotate("Elbow\nmotor", (-40, 345), (-140, 365), va="center", ha="center", fontsize=11, arrowprops=dict(arrowstyle="-", color="#444", lw=0.8))
    front.set_xlim(-175, 285)

    top.set_title("From above", fontsize=14, fontweight="bold")
    dim(top, *Z["base"]["x"], -125, OURS, vertical=False, ext=-90)
    dim(top, *r(wide("upper arm fork")), 125, OURS, ext=34)
    top.text(0, 128, "Left side of the arm", ha="center", fontsize=10.5, color="#555")
    top.annotate("Forward", (70, -150), (-20, -150), va="center", fontsize=10.5, color="#555", arrowprops=dict(arrowstyle="->", color="#555"))
    top.set_xlim(-140, 160)
    for ax in (side, front):
        ax.plot([-140, 140], [0, 0], color="#555", lw=1.5)
        ax.set_ylim(-45, 715)
    top.set_ylim(-420, 340)
    fig.suptitle("Fork arm, simplified, straight up. Millimeters", fontsize=17, y=0.94)
    kinds = [Rectangle((0, 0), 1, 1, fc=COLOR[k], ec="#222") for k in COLOR]
    first = fig.legend(kinds, NAMES.values(), loc="lower right", bbox_to_anchor=(0.9, 0.17), ncol=2, frameon=False, fontsize=12)
    fig.add_artist(first)
    fig.text(0.69, 0.14, "Blue: from a data sheet, the joint layout or the test joint", color=GIVEN, fontsize=12)
    fig.text(0.69, 0.12, "Orange: our choice, open to change", color=OURS, fontsize=12)
    fig.savefig(out, dpi=110, bbox_inches="tight", facecolor="white")
    print("Wrote", out)


if __name__ == "__main__":
    main()
