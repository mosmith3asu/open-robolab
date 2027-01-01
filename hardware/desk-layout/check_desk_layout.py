"""Check the desk layout and draw it from above.

Reads desk_layout.json and the arm's layout.json. Prints the results used in
docs/desk-layout.md and writes docs/images/desk-layout.png.

Needs numpy and matplotlib. Arm sizes and shapes are the estimates in layout.json.
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "joint-loads"), str(HERE.parent / "joint-layout")]
from check_layout import clear, forward, limits, tool_down, tool_down_range, variant  # noqa: E402
from joint_loads import frames  # noqa: E402

PLOT = HERE.parents[1] / "docs/images/desk-layout.png"
LINKS = [("shoulder", "elbow", "upper_arm_radius"), ("elbow", "wrist", "forearm_radius"),
         ("wrist", "grasp", "hand_radius")]
CELL_M = 0.01


def working_limits(desk):
    return np.array(list(desk["working_limits_rad"].values())).T


def sample_poses(layout, desk, count=200_000, seed=0):
    """Clear poses inside the working limits, with extra ones at the limits."""
    lo, hi = working_limits(desk)
    rng = np.random.default_rng(seed)
    q, pick = rng.uniform(lo, hi, (count, 6)), rng.random((count, 6))
    q = np.where(pick < 0.15, lo, np.where(pick > 0.85, hi, q))
    q = np.concatenate([q, list(itertools.product(*zip(lo, (lo + hi) / 2, hi)))])
    points, _ = forward(layout, q)
    ok = clear(layout, points)
    return q[ok], {k: v[ok] for k, v in points.items()}


def along_links(layout, points, steps=9):
    """Points along each link's center line, with the link's estimated radius."""
    for start, end, radius in LINKS:
        for t in np.linspace(0, 1, steps):
            yield points[start] + (points[end] - points[start]) * t, layout["clearance_estimates_m"][radius]


def box_gap(layout, points, box):
    """Smallest distance from the moving links to a box."""
    lo, hi = np.array(box["min_m"]), np.array(box["max_m"])
    return min(np.linalg.norm(np.maximum(np.maximum(lo - p, p - hi), 0), axis=-1).min() - radius
               for p, radius in along_links(layout, points))


def overlap(a, b):
    return all(a["min_m"][i] < b["max_m"][i] - 1e-9 and b["min_m"][i] < a["max_m"][i] - 1e-9 for i in range(3))


def task_grid(desk, bottom, top):
    zone = desk["zones"]["task area"]
    axes = [np.linspace(zone["min_m"][i], zone["max_m"][i], n) for i, n in ((0, 15), (1, 31))]
    return [g.ravel() for g in np.meshgrid(*axes, np.linspace(bottom, top, 10), indexing="ij")]


def task_poses(layout, desk, top):
    """Straight-down poses over the task area up to height `top`, and which are allowed."""
    x, y, z = task_grid(desk, desk["lowest_grasp_m"], top)
    q, ok = tool_down(layout, np.hypot(x, y), z)
    q[:, 0] = np.arctan2(y, x)
    lo, hi = working_limits(desk)
    within = np.all((q >= lo - 1e-3) & (q <= hi + 1e-3), axis=-1)
    return q, ok & within, np.stack([x, y, z], -1)


def allowed_speed(layout, loads, q):
    """Tool speed at each pose that keeps J1 to J3 within the joint speeds the motors were sized for."""
    from joint_loads import joint_speeds
    motion = loads["motion"]
    sized = joint_speeds(layout, motion)
    origins, _, axes = frames(layout, q)
    grasp = forward(layout, q)[0]["grasp"]
    jacobian = np.stack([np.concatenate([np.cross(a, grasp - o), a], -1) for a, o in zip(axes, origins)], -1)
    inverse = np.linalg.pinv(jacobian, rcond=1e-9)
    needed = np.linalg.norm(inverse[:, :3, :3], axis=-1)
    return np.minimum((sized[:3] / needed).min(-1), motion["tool_speed_m_s"])


def leader_gap(layout, desk, q, points, lag_rad):
    """Smallest gap between the arm and the operator's hand on the leader arm.

    The leader copies the arm at a smaller scale. `lag_rad` is how far the
    leader's base turn is ahead of the arm's, in either direction.
    """
    leader = desk["leader"]
    worst = np.inf
    for ahead in {lag_rad, -lag_rad}:
        moved = q.copy()
        moved[:, 0] = np.clip(q[:, 0] + ahead, *working_limits(desk)[:, 0])
        hand = forward(layout, moved)[0]["grasp"] * leader["scale"] + np.array([*leader["base_axis_m"], 0])
        for p, radius in along_links(layout, points):
            worst = min(worst, np.linalg.norm(p - hand, axis=-1).min() - radius - leader["hand_radius_m"])
    return worst


def footprint(layout, points):
    """Top-view grid cells the moving links can cover, as cell centers and a mask."""
    centers = np.arange(-70, 71) * CELL_M
    covered = np.zeros((141, 141), bool)
    for start, end, radius in LINKS:
        line = np.zeros_like(covered)
        for t in np.linspace(0, 1, 9):
            p = points[start] + (points[end] - points[start]) * t
            i = np.round(p[:, :2] / CELL_M).astype(int) + 70
            line[i[:, 0], i[:, 1]] = True
        r = layout["clearance_estimates_m"][radius]
        n = int(np.ceil(r / CELL_M))
        for i, j in itertools.product(range(-n, n + 1), repeat=2):
            if np.hypot(i, j) * CELL_M <= r:
                covered |= np.roll(line, (i, j), (0, 1))
    return centers, covered


def draw(desk, centers, covered, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Rectangle

    ink, muted, blue = "#191919", "#666666", "#257de0"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": ink,
                         "axes.edgecolor": "#cccccc", "axes.labelcolor": muted,
                         "xtick.color": muted, "ytick.color": muted})
    fig, ax = plt.subplots(figsize=(12.5, 6.0), layout="constrained")

    # The plot's horizontal axis is -y, so the operator's right is on the right.
    def box(lo, hi, **style):
        ax.add_patch(Rectangle((-hi[1] * 1000, lo[0] * 1000), (hi[1] - lo[1]) * 1000, (hi[0] - lo[0]) * 1000, **style))

    lo, hi = desk["desk"]["min_m"], desk["desk"]["max_m"]
    box(lo, hi, fc="#e3d3c1", ec=ink, lw=1.5)
    for wall in desk["enclosure"]["walls"].values():
        box(wall["min_m"], wall["max_m"], fc="#8f9499", ec=ink, lw=0.8)
    brace = desk["enclosure"]["brace"]
    box(brace["min_m"], brace["max_m"], fc="#cba877", ec=ink, lw=0.8)
    shown = np.where(covered[:, ::-1], 1.0, np.nan)
    ax.pcolormesh(-centers[::-1] * 1000, centers * 1000, shown, cmap=matplotlib.colors.ListedColormap(["#dcebfb"]),
                  rasterized=True)
    labels = {"arm base": "arm\nbase", "task area": "task area\n300 × 140", "leader base": "leader\nbase",
              "emergency stop": "stop", "electronics": "electronics\n(under the table)", "screen": "screen"}
    for name, zone in desk["zones"].items():
        task = name == "task area"
        under = zone["max_m"][2] <= 0
        box(zone["min_m"], zone["max_m"], fc="#8fbff2" if task else "none" if under else "#e2e2de",
            ec=blue if task else muted, lw=1, ls=(0, (4, 3)) if under else "-")
        ax.text(-(zone["min_m"][1] + zone["max_m"][1]) * 500, (zone["min_m"][0] + zone["max_m"][0]) * 500,
                labels[name], ha="center", va="center")
    leader = desk["leader"]
    ax.add_patch(Circle((-leader["base_axis_m"][1] * 1000, 0), leader["scale"] * 500, fill=False, ec=muted, lw=1,
                        ls=(0, (4, 3))))
    ax.text(-leader["base_axis_m"][1] * 1000, 262, "leader arm's reach", ha="center", color=muted)
    ax.text(0, 345, "area the arm can sweep", ha="center", color="#1b5fae")
    ax.text(0, -165, "brace, above the open front", ha="center", va="center", color=muted)
    ax.text(-leader["base_axis_m"][1] * 1000, -160, "operator sits here", ha="center", va="center", color=muted)
    ax.set(xlim=(-680, 1310), ylim=(-280, 580), aspect="equal", xlabel="Right of the arm's base axis (mm)  =  −y",
           ylabel="Forward of the arm's base axis (mm)  =  x")
    ax.set_title("Desk layout from above: pegboard of 1219 × 610 mm with walls on three sides", loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)


def main():
    layout = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
    loads = json.loads((HERE.parent / "joint-loads/loads.json").read_text())
    desk = json.loads((HERE / "desk_layout.json").read_text())
    zones, failures = desk["zones"], []

    def report(name, ok, detail):
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)

    lo, hi = np.array(desk["desk"]["min_m"]), np.array(desk["desk"]["max_m"])
    beside = desk["beside_the_board"]
    report("every other zone is on the pegboard",
           all((np.array(z["min_m"][:2]) >= lo - 1e-9).all() and (np.array(z["max_m"][:2]) <= hi + 1e-9).all()
               for name, z in zones.items() if name not in beside), f"{(hi - lo)[1] * 1000:.0f} x {(hi - lo)[0] * 1000:.0f} mm")
    barriers = {**desk["enclosure"]["walls"], "brace": desk["enclosure"]["brace"]}
    clashes = [f"{a} and {b}" for a in barriers for b in zones if overlap(barriers[a], zones[b])]
    report("no zone overlaps a wall or the brace", not clashes, ", ".join(clashes) or f"{len(barriers)} checked")
    clashes = [f"{a} and {b}" for a, b in itertools.combinations(zones, 2) if overlap(zones[a], zones[b])]
    report("no two zones overlap", not clashes, ", ".join(clashes) or f"{len(zones)} zones")
    joint_lo, joint_hi = limits(layout)
    work_lo, work_hi = working_limits(desk)
    report("working limits are inside the joint limits",
           bool((work_lo >= joint_lo).all() and (work_hi <= joint_hi).all()), "6 joints")

    top = zones["task area"]["max_m"][2]
    q, ok, target = task_poses(layout, desk, top)
    report("gripper reaches the whole task area straight down", bool(ok.all()),
           f"{ok.mean():.1%} of {len(ok)} points, up to {top * 1000:.0f} mm high")
    error = np.abs(forward(layout, q)[0]["grasp"] - target).max()
    report("those poses hit their targets", error < 1e-9, f"{error:.1e} m")
    r = np.hypot(target[:, 0], target[:, 1])
    inner, outer = zip(*(tool_down_range(layout, z) for z in np.unique(target[:, 2])))
    print(f"      nearest and farthest point {r.min() * 1000:.0f} and {r.max() * 1000:.0f} mm from the axis; "
          f"the arm allows {max(inner) * 1000:.0f} to {min(outer) * 1000:.0f} mm at every height")
    print("      joint angles used (deg):", ", ".join(
        f"J{i + 1} {a:.0f} to {b:.0f}" for i, (a, b) in enumerate(np.degrees([q.min(0), q.max(0)]).T)))
    longer = variant(layout, {"flange_to_grasp": layout["lengths_m"]["flange_to_grasp"] + desk["mock_sensor_length_m"]})
    ok = task_poses(longer, desk, top)[1]
    report("same with the mock sensor added", bool(ok.all()), f"{ok.mean():.1%}")
    for height in (0.15, 0.20):
        print(f"      share of the task area reached at {height * 1000:.0f} mm high: "
              f"{task_poses(layout, desk, height)[1][target[:, 2] == target[:, 2].max()].mean():.0%}")
    print(f"      400 mm fallback arm reaches {task_poses(variant(layout, layout['fallback_lengths_m']), desk, top)[1].mean():.0%}")

    speed = allowed_speed(layout, loads, q)
    print(f"      tool speed within the joint speeds the motors were sized for: full in {np.mean(speed > 0.2499):.0%} "
          f"of the task area, lowest {speed.min():.2f} m/s")

    q, points = sample_poses(layout, desk)
    other = sample_poses(layout, desk, seed=1)[1]
    for name in zones:
        if name in ("arm base", "task area") or zones[name]["max_m"][2] <= 0:
            continue
        gaps = [box_gap(layout, p, zones[name]) for p in (points, other)]
        report(f"arm stays clear of the {name}", min(gaps) >= desk["zone_clearance_m"],
               f"{min(gaps) * 1000:.0f} mm (two samples differ by {abs(gaps[0] - gaps[1]) * 1000:.0f} mm)")
    working = forward(layout, task_poses(layout, desk, top)[0])[0]
    for name, box in barriers.items():
        gap = box_gap(layout, working, box)
        report(f"working arm stays clear of the {name.replace('_', ' ')}", gap >= desk["zone_clearance_m"],
               f"{gap * 1000:.0f} mm; {box_gap(layout, points, box) * 1000:.0f} mm over the whole sweep, "
               "where the collision check has to refuse what touches")
    scale = desk["leader"]["scale"]
    small = {"clearance_estimates_m": {k: v * scale for k, v in layout["clearance_estimates_m"].items()}}
    small["clearance_estimates_m"]["hand_radius"] = desk["leader"]["hand_radius_m"]
    leader_points = {k: v * scale + np.array([*desk["leader"]["base_axis_m"], zones["leader base"]["min_m"][2]]) for k, v in points.items()}
    for name, box in {"emergency stop": zones["emergency stop"], "screen": zones["screen"],
                      "right wall": barriers["right_wall"]}.items():
        gap = box_gap(small, leader_points, box)
        report(f"leader arm and hand stay clear of the {name}", gap >= 0, f"{gap * 1000:.0f} mm")
    everywhere = [(p.min(0) - radius, p.max(0) + radius) for p, radius in along_links(layout, points)]
    low, high = np.min([a for a, _ in everywhere], 0), np.max([b for _, b in everywhere], 0)
    print("      the arm sweeps, in mm: " + ", ".join(
        f"{axis} {a * 1000:.0f} to {b * 1000:.0f}" for axis, a, b in zip("xy", low, high)) + f", up to {high[2] * 1000:.0f} high")

    for lag in (0.0, desk["leader"]["stop_lag_rad"]):
        gap = leader_gap(layout, desk, q, points, lag)
        report(f"arm stays clear of the hand on the leader arm, {np.degrees(lag):.0f} deg apart", gap >= 0.05,
               f"{gap * 1000:.0f} mm")
    clamp = desk["clamp"]
    print(f"      clamps must hold {clamp['worst_moment_nm'] / clamp['lever_m']:.0f} N at the worst calculated load, "
          f"{clamp['connector_moment_nm'] / clamp['lever_m']:.0f} N at the connector's limit")

    draw(desk, *footprint(layout, points), PLOT)
    print(f"\nPlot: {PLOT}")
    raise SystemExit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
