"""Check the bench supply's wiring and draw it.

Reads the wires from bench_supply.json, checks them in every switch position,
compares them with the table in docs/bench-supply.md, and writes
docs/images/bench-supply-wiring.png and docs/images/bench-supply-box.png.
This checks the drawing only. It can't check real wiring.

Needs matplotlib.
"""

import json
from itertools import product
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = json.loads((HERE / "bench_supply.json").read_text())
INK, MUTED = "#191919", "#5c5c5c"
COLORS = {"green": "#1f8f45", "black": "#191919", "white": "#ffffff", "red": "#cf3b34", "blue": "#257de0"}
MAINS, LOW = "#fdeaea", "#eaf3fd"


def reachable(start, closed):
    """Every point joined to `start` when only the contacts named in `closed` conduct."""
    links = [(w["from"], w["to"]) for w in DATA["wires"]]
    links += [(c["from"], c["to"]) for c in DATA["contacts"] if c["name"] in closed]
    found, todo = {start}, [start]
    while todo:
        here = todo.pop()
        for a, b in links:
            for near, far in ((a, b), (b, a)):
                if near == here and far not in found:
                    found.add(far)
                    todo.append(far)
    return found


def check_wiring():
    names = [c["name"] for c in DATA["contacts"]]
    for states in product((False, True), repeat=len(names)):
        on = {n for n, s in zip(names, states) if s}
        ground = reachable("inlet ground pin", on)
        live, neutral = reachable("inlet live pin", on), reachable("inlet neutral pin", on)
        plus, minus = reachable("supply +V", on), reachable("supply -V", on)
        nets = [ground, live, neutral, plus, minus]
        assert all(a.isdisjoint(b) for i, a in enumerate(nets) for b in nets[i + 1:]), f"short circuit with {on}"
        assert set(DATA["ground_metal"]) <= ground, "a metal part isn't grounded"
        assert ("supply L" in live) == ({"mains switch", "mains fuse"} <= on)
        assert ("output plug +" in plus) == ({"24 V fuse", "stop"} <= on)
        assert "output plug -" in minus
    print(f"Wiring: {2 ** len(names)} switch and fuse states, no shorts, metal always grounded, stop and fuses always cut")


def check_ratings():
    amps = {k: v["value"] for k, v in DATA["ratings_a"].items()}
    fuse = amps["24 V fuse"]
    for part in ("stop contact at 24 V DC", "18 AWG wire", "XT30 plug"):
        assert fuse < amps[part], part
    assert amps["supply output"] / fuse >= 3.5  # the fuse's datasheet: open within 0.5 s at 350%
    assert amps["mains fuse"] < amps["mains cord"]
    s, b = DATA["supply"], DATA["box"]
    length, width, height = (x / 1000 for x in b["outside"])
    area = 2 * (length * height + width * height) + length * width  # without the side it lies on
    for name, current in (("test joint at the fuse's limit", fuse), ("whole arm", DATA["arm_current_a"])):
        out = 24 * current
        mains = out / s["efficiency"] / s["power_factor"] / DATA["mains_v"]
        heat = out * (1 / s["efficiency"] - 1)
        assert mains < amps["mains fuse"]
        # 8 W/(m2 K) from steel to room, and the same again from the inside air to the steel: both estimates
        print(f"{name}: {out:.0f} W out, about {mains:.1f} A from the wall, {heat:.0f} W of heat, "
              f"air in the closed box about {2 * heat / (8 * area):.0f} K above the room")
    assert s["length"] <= b["plate_length"] and s["width"] <= b["plate_width"] and s["height"] < b["depth"]


def check_table():
    text = (ROOT / "docs/bench-supply.md").read_text()
    for w in DATA["wires"]:
        row = f"| {w['id']} | {w['from'].capitalize() if w['from'][0].islower() else w['from']} | {w['to'].capitalize()} |"
        assert row.lower() in text.lower(), f"not in docs/bench-supply.md: {row}"
    print(f"Table: all {len(DATA['wires'])} wires match docs/bench-supply.md")


def wire(ax, number, points, tag=None):
    color = COLORS[next(w for w in DATA["wires"] if w["id"] == number)["color"]]
    x, y = zip(*points)
    ax.plot(x, y, color=INK, lw=6 if color == "#ffffff" else 5, solid_capstyle="round", solid_joinstyle="round", zorder=4)
    ax.plot(x, y, color=color, lw=3.6, solid_capstyle="round", solid_joinstyle="round", zorder=5)
    if tag:
        ax.add_patch(Circle(tag, 0.17, fc="white", ec=INK, lw=1.2, zorder=7))
        ax.text(*tag, str(number), ha="center", va="center", fontsize=10, weight="bold", color=INK, zorder=8)


def block(ax, x, y, w, h, title="", fc="white", ec=INK, size=11, dashed=False, top=0.22):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08", fc=fc, ec=ec, lw=1.6,
                                ls="--" if dashed else "-", zorder=2))
    if title:
        ax.text(x + w / 2, y + h - top, title, ha="center", va="top", fontsize=size, weight="bold", color=INK, zorder=6)


def pin(ax, x, y, text, side="right", size=10):
    ax.add_patch(Circle((x, y), 0.09, fc="#d9d9d4", ec=INK, lw=1.2, zorder=6))
    dx = {"right": 0.18, "left": -0.18}[side]
    ax.text(x + dx, y, text, ha="left" if side == "right" else "right", va="center", fontsize=size, color=INK, zorder=6)


def draw_wiring():
    fig, ax = plt.subplots(figsize=(16, 9.2), dpi=150)
    ax.set(xlim=(0, 16), ylim=(0, 9.2))
    ax.axis("off")
    ax.text(0.3, 8.85, "Bench supply wiring for the test joint", fontsize=19, weight="bold", color=INK, va="center")
    ax.text(0.3, 8.42, "Shown switched on, with the stop released. Terminals are drawn apart for clarity: on the real supply they "
            "sit in one row, so follow its printed labels.", fontsize=11, color=MUTED, va="center")

    # the closed box and its two sides
    ax.add_patch(Rectangle((2.3, 1.55), 7.9, 6.35, fc="white", ec=INK, lw=3, zorder=0))
    ax.add_patch(Rectangle((2.36, 1.61), 4.2, 6.23, fc=MAINS, ec="none", zorder=0.5))
    ax.add_patch(Rectangle((6.56, 1.61), 3.58, 6.23, fc=LOW, ec="none", zorder=0.5))
    ax.text(2.5, 7.62, "MAINS SIDE: CAN KILL", fontsize=11.5, weight="bold", color="#a61f19", va="center")
    ax.text(10.0, 7.62, "24 V SIDE", fontsize=11.5, weight="bold", color="#1b5ea8", va="center", ha="right")
    ax.text(6.25, 1.25, "Closed, grounded steel box", fontsize=12, weight="bold", color=INK, ha="center", va="center")

    block(ax, 0.2, 5.3, 1.5, 1.35, "Wall outlet", size=11)
    ax.text(0.95, 5.72, "3 pins, with\nGFCI", fontsize=10, ha="center", va="center", color=INK)
    ax.plot([1.7, 2.5], [5.95, 5.95], color=INK, lw=9, zorder=3, solid_capstyle="butt")
    ax.text(0.95, 4.98, "grounded cord,\n10 A or more", fontsize=10, ha="center", va="top", color=MUTED)

    block(ax, 2.5, 4.15, 1.75, 3.1, "Mains inlet", top=0.12)
    ax.plot([2.62, 2.85], [6.3, 6.3], color=INK, lw=1.6, zorder=6)
    ax.plot([2.85, 3.1], [6.3, 6.45], color=INK, lw=1.6, zorder=6)
    ax.plot([3.1, 3.3], [6.3, 6.3], color=INK, lw=1.6, zorder=6)
    ax.add_patch(Rectangle((3.3, 6.2), 0.5, 0.2, fc="white", ec=INK, lw=1.4, zorder=6))
    ax.plot([3.3, 4.25], [6.3, 6.3], color=INK, lw=1.4, zorder=7)
    ax.text(2.6, 6.62, "switch", fontsize=9, color=INK)
    ax.text(3.26, 6.48, "fuse T6.3 A", fontsize=9, color=INK)
    ax.plot([2.62, 4.25], [5.45, 5.45], color=INK, lw=1.4, zorder=6)
    ax.plot([2.62, 4.25], [4.6, 4.6], color=INK, lw=1.4, zorder=6)
    for y, t in ((6.3, "Live"), (5.45, "Neutral"), (4.6, "Ground")):
        pin(ax, 4.25, y, "")
        ax.text(3.95, y - 0.2, t, fontsize=10, ha="right", va="center", color=INK, zorder=6)

    block(ax, 5.6, 3.7, 2.0, 3.55, "24 V supply\n360-24", fc="#f4f4f1", top=0.12)
    for y, t in ((6.3, "L"), (5.45, "N"), (4.6, "Ground\n(FG)")):
        pin(ax, 5.6, y, t)
    pin(ax, 7.6, 6.3, "+V", "left")
    pin(ax, 7.6, 4.6, "−V", "left")
    ax.text(6.6, 3.98, "first set its 115 / 230 V\nswitch, if it has one", fontsize=9, ha="center", va="center", color="#a61f19")
    wire(ax, 4, [(4.25, 6.3), (5.6, 6.3)], (4.92, 6.3))
    wire(ax, 5, [(4.25, 5.45), (5.6, 5.45)], (4.92, 5.45))

    ax.add_patch(Circle((4.25, 2.75), 0.2, fc="#d9d9d4", ec=INK, lw=1.6, zorder=6))
    ax.text(4.25, 2.38, "Ground bolt: M4 through the\nbare metal of the box", fontsize=10, ha="center", va="top", color=INK, zorder=6)
    block(ax, 2.5, 2.52, 0.95, 0.46, "", fc="white")
    ax.text(2.975, 2.75, "box door", fontsize=10, ha="center", va="center", zorder=6)
    wire(ax, 1, [(4.25, 4.6), (4.25, 2.95)], (4.25, 3.65))
    wire(ax, 2, [(4.45, 2.75), (5.05, 2.75), (5.05, 4.6), (5.6, 4.6)], (5.05, 3.65))
    wire(ax, 3, [(4.05, 2.75), (3.45, 2.75)], (3.75, 2.75))

    block(ax, 8.45, 5.98, 1.15, 0.64, "", fc="white")
    ax.plot([8.55, 9.5], [6.3, 6.3], color=INK, lw=1.4, zorder=6)
    ax.add_patch(Rectangle((8.75, 6.2), 0.55, 0.2, fc="none", ec=INK, lw=1.4, zorder=6))
    ax.text(9.02, 6.78, "3 A blade fuse", fontsize=10.5, weight="bold", ha="center", va="bottom", zorder=6)
    ax.text(9.02, 5.84, "rated for DC,\nclose to +V", fontsize=9.5, ha="center", va="top", color=MUTED, zorder=6)
    wire(ax, 6, [(7.6, 6.3), (8.45, 6.3)], (8.03, 6.3))

    # emergency stop box
    block(ax, 11.1, 4.1, 1.9, 3.0, "Emergency stop", fc="#fff7d6", top=0.12)
    ax.plot([11.1, 11.75], [6.3, 6.3], color=INK, lw=1.8, zorder=6)
    ax.plot([11.75, 12.4], [6.3, 6.22], color=INK, lw=1.8, zorder=6)
    ax.plot([12.35, 12.35], [6.12, 6.3], color=INK, lw=1.8, zorder=6)
    ax.plot([12.35, 13.0], [6.3, 6.3], color=INK, lw=1.8, zorder=6)
    ax.plot([12.05, 12.05], [6.27, 5.95], color=INK, lw=1.2, ls=":", zorder=6)
    ax.add_patch(Rectangle((11.8, 5.72), 0.5, 0.22, fc=COLORS["red"], ec=INK, lw=1.2, zorder=6))
    ax.text(12.05, 5.45, "normally closed\ncontact (NC)", fontsize=9.5, ha="center", va="center", color=INK, zorder=6)
    wire(ax, 7, [(9.6, 6.3), (11.1, 6.3)], (10.65, 6.3))
    wire(ax, 9, [(7.6, 4.6), (14.0, 4.6), (14.0, 5.4)], (8.9, 4.6))
    wire(ax, 8, [(13.0, 6.3), (14.0, 6.3), (14.0, 5.8)], (13.5, 6.3))
    ax.text(12.05, 4.32, "minus passes through", fontsize=9, ha="center", va="center", color=MUTED, zorder=6)
    for y in (6.3, 4.6):
        ax.add_patch(Rectangle((10.06, y - 0.17), 0.3, 0.34, fc="#8c8c86", ec=INK, lw=1.2, zorder=6))
    ax.text(10.35, 5.45, "cable\ngrip", fontsize=9.5, ha="left", va="center", color=MUTED)

    block(ax, 13.75, 5.25, 0.5, 0.7, "", fc="#f5d94c")
    ax.text(14.35, 5.42, "XT30 plug,\nsocket half", fontsize=10, ha="left", va="center", color=INK)
    block(ax, 13.1, 1.75, 2.7, 1.75, "Test joint", dashed=True, top=0.16)
    ax.text(14.45, 2.42, "driver, relay circuit,\nvoltage divider, 24 V fan", fontsize=10, ha="center", va="center", color=INK)
    ax.plot([14.45, 14.45], [3.5, 4.0], color=MUTED, lw=2, ls="--", zorder=1)
    ax.annotate("", (14.45, 4.95), (14.45, 4.0), arrowprops={"arrowstyle": "-|>", "color": MUTED, "lw": 2, "ls": "--"})
    ax.text(14.6, 4.2, "connect last,\nstop pressed", fontsize=10, ha="left", va="center", weight="bold", color="#a61f19")

    y = 0.62
    for x, (name, text) in zip((0.3, 3.9, 6.5, 9.1, 11.6), (("black", "Live (black, 230 V: brown)"), ("white", "Neutral (white)"),
                                                     ("green", "Ground (green)"), ("red", "+24 V (red)"), ("blue", "24 V minus (blue here)"))):
        ax.plot([x, x + 0.45], [y, y], color=INK, lw=6.5)
        ax.plot([x, x + 0.45], [y, y], color=COLORS[name], lw=4)
        ax.text(x + 0.58, y, text, fontsize=10.5, va="center", color=INK)
    ax.text(0.3, 0.22, "Numbers match the wire table. The 24 V minus is not joined to the box on purpose. Drawing only: nothing has been built or "
            "measured.", fontsize=10.5, color=MUTED, va="center")
    fig.savefig(ROOT / "docs/images/bench-supply-wiring.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_box():
    b, s = DATA["box"], DATA["supply"]
    fig, ax = plt.subplots(figsize=(12, 8.6), dpi=150)
    ax.set(xlim=(-75, 375), ylim=(262, -66), aspect="equal")
    ax.axis("off")
    # y runs downward, because L is the lowest terminal when the supply lies on its back with its terminals on the left
    ax.text(-70, -52, "Inside the box, seen from above with the door open", fontsize=16, weight="bold", color=INK, va="center")
    ax.text(-70, -38, "To scale, in mm, for a 12 × 8 × 6 inch steel box. Supply sizes are from a similar model, so measure yours.",
            fontsize=10.5, color=MUTED, va="center")
    ax.add_patch(Rectangle((-4, -4), b["length"] + 8, b["width"] + 8, fc="#8c8c86", ec=INK, lw=1.2))
    ax.add_patch(Rectangle((0, 0), b["length"], b["width"], fc="white", ec=INK, lw=1))
    sx, sy = b["length"] - s["length"] - 8, 42
    ax.add_patch(Rectangle((0, sy + 52), sx, b["width"] - sy - 52, fc=MAINS, ec="none"))
    ax.add_patch(Rectangle((0, 0), sx, sy + 52, fc=LOW, ec="none"))
    ax.add_patch(Rectangle((sx, sy), s["length"], s["width"], fc="#f4f4f1", ec=INK, lw=1.6, zorder=3))
    ax.text(sx + 125, sy + 42, f"24 V supply\n{s['length']} × {s['width']} × {s['height']}", ha="center", va="center", fontsize=12, weight="bold", zorder=4)
    ax.text(sx + 125, sy + 72, "screwed to the mounting plate,\nvents and fan clear", ha="center", va="center", fontsize=10, color=MUTED, zorder=4)
    names = ["L", "N", "FG", "−V", "−V", "−V", "+V", "+V", "+V"]
    spots = [sy + s["width"] - 10 - 11.8 * i for i in range(9)]
    for name, y in zip(names, spots):
        ax.add_patch(Rectangle((sx + 2, y - 4.6), 12, 9.2, fc="#d9d9d4", ec=INK, lw=1, zorder=4))
        ax.text(sx + 18, y, name, fontsize=10, va="center", weight="bold", zorder=5)

    def run(number, points, tag):
        color = COLORS[next(w for w in DATA["wires"] if w["id"] == number)["color"]]
        x, y = zip(*points)
        ax.plot(x, y, color=INK, lw=5, zorder=6, solid_joinstyle="round")
        ax.plot(x, y, color=color, lw=3, zorder=7, solid_joinstyle="round")
        ax.add_patch(Circle(tag, 4.6, fc="white", ec=INK, lw=1, zorder=8))
        ax.text(*tag, str(number), ha="center", va="center", fontsize=8.5, weight="bold", zorder=9)

    ax.add_patch(Rectangle((-16, 138), 12, 54, fc="#3c3c3a", ec=INK, zorder=5))
    ax.add_patch(Rectangle((0, 142), 30, 46, fc="#c9c9c4", ec=INK, lw=1.2, zorder=5))
    ax.text(15, 165, "inlet", ha="center", va="center", fontsize=10, rotation=90, zorder=6)
    run(4, [(30, 180), (62, 180), (62, spots[0]), (sx + 4, spots[0])], (48, 180))
    run(5, [(30, 165), (53, 165), (53, spots[1]), (sx + 4, spots[1])], (53, 152))
    ax.add_patch(Circle((18, 112), 6, fc="#d9d9d4", ec=INK, lw=1.4, zorder=8))
    run(1, [(30, 150), (38, 150), (38, 118), (22, 114)], (38, 133))
    run(2, [(24, 110), (60, 110), (60, spots[2]), (sx + 4, spots[2])], (46, 110))
    ax.annotate("ground bolt,\nand wire 3\nto the door", (13, 110), (-70, 92), fontsize=10, va="center", ha="left",
                arrowprops={"arrowstyle": "-", "color": INK}, zorder=9)
    ax.add_patch(Rectangle((44, 22), 12, 34, fc="#f5d94c", ec=INK, lw=1.2, zorder=8))
    run(6, [(sx + 4, spots[6]), (50, spots[6]), (50, 56)], (50, 66))
    run(7, [(50, 22), (50, 8), (34, 8), (34, -16)], (50, 14))
    run(9, [(sx + 4, spots[5]), (18, spots[5]), (18, -16)], (18, 62))
    ax.add_patch(Rectangle((11, -18), 30, 16, fc="#3c3c3a", ec=INK, zorder=9))
    ax.annotate("3 A fuse,\nin its holder", (45, 40), (-70, 40), fontsize=10, va="center", arrowprops={"arrowstyle": "-", "color": INK}, zorder=9)
    ax.text(48, -18, "cable grip, 24 V cable to the emergency stop", fontsize=10, va="center")
    ax.text(-20, 165, "cord\nplugs in", fontsize=10, ha="right", va="center")
    ax.text(312, 150, "Mains wires\nstay down here", fontsize=10.5, color="#a61f19", weight="bold", va="center")
    ax.text(312, 55, "24 V wires\nstay up here", fontsize=10.5, color="#1b5ea8", weight="bold", va="center")
    ax.text(-70, 238, "The order of the terminals is from the data sheets of two similar supplies. Yours may differ: follow the letters on your supply.\n"
            "The inlet must have room behind it. Tie the two groups of wires down separately, so a loose one can't reach the other group.",
            fontsize=10, color=MUTED, va="center")
    fig.savefig(ROOT / "docs/images/bench-supply-box.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    check_wiring()
    check_ratings()
    draw_wiring()
    draw_box()
    check_table()
