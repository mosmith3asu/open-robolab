"""Check the arm's joint layout and draw its workspace.

Reads layout.json. Prints the results used in docs/joint-layout.md and writes
docs/images/joint-layout-workspace.png.

Needs numpy and matplotlib. If mujoco is installed, positions are also compared
with a MuJoCo model built from the same file.
"""

import copy
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PLOT = HERE.parents[1] / "docs/images/joint-layout-workspace.png"
AXES = {"y": np.array([0.0, 1.0, 0.0]), "z": np.array([0.0, 0.0, 1.0])}
LINKS = ["desk_to_shoulder", "shoulder_to_elbow", "elbow_to_wrist", "wrist_to_flange", "flange_to_grasp"]
GRID_M = 0.005
TOOL_DOWN_HEIGHTS_M = (0.02, 0.10, 0.20)


# --- Kinematics -------------------------------------------------------------

def rotation(axis, angle):
    """Rotation matrices about the y or z axis. `angle` may be an array."""
    c, s = np.cos(angle), np.sin(angle)
    zero, one = np.zeros_like(c), np.ones_like(c)
    if axis == "z":
        rows = [[c, -s, zero], [s, c, zero], [zero, zero, one]]
    else:
        rows = [[c, zero, s], [zero, one, zero], [-s, zero, c]]
    return np.moveaxis(np.array(rows), (0, 1), (-2, -1))


def forward(layout, q):
    """Joint angles (..., 6) to points and tool rotation, in the base frame.

    The base frame sits on the desk under the J1 axis, z up, x forward.
    """
    n = layout["lengths_m"]
    # Fixed distance along the local z axis before each joint.
    before = [0.0, n["desk_to_shoulder"], n["shoulder_to_elbow"], 0.0, n["elbow_to_wrist"], 0.0]
    q = np.asarray(q, dtype=float)
    rot = np.broadcast_to(np.eye(3), q.shape[:-1] + (3, 3))
    pos = np.zeros(q.shape[:-1] + (3,))
    origins = []
    for i, joint in enumerate(layout["joints"]):
        pos = pos + rot[..., :, 2] * before[i]
        origins.append(pos)
        rot = rot @ rotation(joint["axis"], q[..., i])
    points = {"shoulder": origins[1], "elbow": origins[2], "wrist": origins[4]}
    points["flange"] = points["wrist"] + rot[..., :, 2] * n["wrist_to_flange"]
    points["grasp"] = points["flange"] + rot[..., :, 2] * n["flange_to_grasp"]
    return points, rot


def limits(layout):
    lo = np.array([j["min_rad"] for j in layout["joints"]])
    hi = np.array([j["max_rad"] for j in layout["joints"]])
    return lo, hi


# --- Clearance, using rounded cylinders of estimated size -------------------

def segment_distance(p1, q1, p2, q2, samples=25):
    """Smallest distance between two segments, sampled along the first one."""
    t = np.linspace(0, 1, samples)[:, None]
    a = p1[..., None, :] + (q1 - p1)[..., None, :] * t
    d = q2 - p2
    length2 = np.maximum((d * d).sum(-1), 1e-12)
    s = np.clip(((a - p2[..., None, :]) * d[..., None, :]).sum(-1) / length2[..., None], 0, 1)
    nearest = p2[..., None, :] + d[..., None, :] * s[..., None]
    return np.linalg.norm(a - nearest, axis=-1).min(-1)


def clear(layout, points):
    """True where no link touches the desk, the base, or a link it isn't joined to.

    Links joined at the elbow or wrist aren't compared. The joint limits have
    to keep those apart, and the real shapes aren't designed yet.
    """
    c = layout["clearance_estimates_m"]
    shoulder, elbow, wrist, grasp = (points[k] for k in ("shoulder", "elbow", "wrist", "grasp"))
    along = (grasp - wrist) / np.linalg.norm(grasp - wrist, axis=-1, keepdims=True)
    hand_end = grasp - along * c["finger_length"]
    desk = np.zeros_like(shoulder)
    ok = elbow[..., 2] >= c["upper_arm_radius"]
    ok &= wrist[..., 2] >= c["hand_radius"]
    ok &= hand_end[..., 2] >= c["hand_radius"]
    ok &= grasp[..., 2] >= 0
    ok &= segment_distance(elbow, wrist, desk, shoulder) >= c["forearm_radius"] + c["base_radius"]
    ok &= segment_distance(wrist, hand_end, desk, shoulder) >= c["hand_radius"] + c["base_radius"]
    ok &= segment_distance(hand_end, grasp, desk, shoulder) >= c["base_radius"]
    ok &= segment_distance(wrist, grasp, shoulder, elbow) >= c["hand_radius"] + c["upper_arm_radius"]
    return ok


# --- Workspace --------------------------------------------------------------

def tool_down(layout, r, z):
    """Best way to hold the gripper straight down at radius r and height z.

    Returns joint angles (..., 6) and whether that pose is allowed. J1, J4 and
    J6 stay at 0. Tries the elbow on both sides.
    """
    n = layout["lengths_m"]
    a, d = n["shoulder_to_elbow"], n["elbow_to_wrist"]
    r, z = np.broadcast_arrays(np.asarray(r, float), np.asarray(z, float))
    height = z + n["wrist_to_flange"] + n["flange_to_grasp"] - n["desk_to_shoulder"]
    cos_elbow = (r**2 + height**2 - a**2 - d**2) / (2 * a * d)
    possible = np.abs(cos_elbow) <= 1
    lo, hi = limits(layout)
    best_q, best_ok = np.zeros(r.shape + (6,)), np.zeros(r.shape, bool)
    for side in (1, -1):
        q3 = side * np.arccos(np.clip(cos_elbow, -1, 1))
        q2 = np.arctan2(r, height) - np.arctan2(d * np.sin(q3), a + d * np.cos(q3))
        q5 = (np.pi - q2 - q3 + np.pi) % (2 * np.pi) - np.pi
        q = np.zeros(r.shape + (6,))
        q[..., 1], q[..., 2], q[..., 4] = q2, q3, q5
        points, _ = forward(layout, q)
        ok = possible & np.all((q >= lo - 1e-3) & (q <= hi + 1e-3), axis=-1) & clear(layout, points)
        use = ok & ~best_ok
        best_q[use], best_ok = q[use], best_ok | ok
    return best_q, best_ok


def tool_down_range(layout, z):
    """Nearest and farthest radius with the gripper straight down at height z."""
    r = np.arange(0, 0.6, 0.001)
    ok = tool_down(layout, r, np.full_like(r, z))[1]
    if not ok.any():
        return None
    inside = r[ok]
    if np.any(np.diff(inside) > 0.0015):
        raise ValueError(f"tool-down range at {z} m has a gap")
    return inside[0], inside[-1]


def side_view(layout, step_rad=np.radians(3)):
    """Grid of (r, z) cells the grasp point can reach in the arm's own plane.

    The limits are symmetric, so leaning backward mirrors leaning forward and
    only half of J2's range has to be tried.
    """
    lo, hi = limits(layout)
    if not np.allclose(lo, -hi):
        raise ValueError("side_view expects symmetric joint limits")
    r_edges = np.arange(0, 0.6 + GRID_M, GRID_M)
    z_edges = np.arange(0, 0.75 + GRID_M, GRID_M)
    grid = np.zeros((len(r_edges) - 1, len(z_edges) - 1), bool)
    q3, q5 = np.meshgrid(*(np.arange(lo[i], hi[i] + step_rad, step_rad).clip(lo[i], hi[i]) for i in (2, 4)))
    for q2 in np.arange(0, hi[1] + step_rad / 3, step_rad / 3).clip(0, hi[1]):
        q = np.zeros(q3.shape + (6,))
        q[..., 1], q[..., 2], q[..., 4] = q2, q3, q5
        points, _ = forward(layout, q)
        ok = clear(layout, points)
        g = points["grasp"][ok]
        grid |= np.histogram2d(np.abs(g[:, 0]), g[:, 2], [r_edges, z_edges])[0] > 0
    return r_edges, z_edges, grid


# --- Checks -----------------------------------------------------------------

def check_against_mujoco(layout, count=2000):
    """Largest position and rotation difference from MuJoCo, or None if missing."""
    try:
        import mujoco
    except ImportError:
        return None
    n = layout["lengths_m"]
    before = [0.0, n["desk_to_shoulder"], n["shoulder_to_elbow"], 0.0, n["elbow_to_wrist"], 0.0]
    xml = ""
    for joint, offset in zip(layout["joints"], before):
        axis = " ".join(str(v) for v in AXES[joint["axis"]])
        xml += f'<body pos="0 0 {offset}"><joint axis="{axis}"/><geom size="0.01" mass="0.1"/>'
    xml += f'<site name="grasp" pos="0 0 {n["wrist_to_flange"] + n["flange_to_grasp"]}"/>' + "</body>" * 6
    model = mujoco.MjModel.from_xml_string(f"<mujoco><worldbody>{xml}</worldbody></mujoco>")
    data = mujoco.MjData(model)
    q = np.random.default_rng(0).uniform(*limits(layout), (count, 6))
    points, rot = forward(layout, q)
    worst_m = worst_rot = 0.0
    for i in range(count):
        data.qpos[:] = q[i]
        mujoco.mj_kinematics(model, data)
        worst_m = max(worst_m, np.abs(data.site("grasp").xpos - points["grasp"][i]).max())
        worst_rot = max(worst_rot, np.abs(data.site("grasp").xmat.reshape(3, 3) - rot[i]).max())
    return worst_m, worst_rot


def variant(layout, lengths=None, limits_deg=None):
    new = copy.deepcopy(layout)
    new["lengths_m"].update(lengths or {})
    for index, value in (limits_deg or {}).items():
        new["joints"][index]["min_rad"], new["joints"][index]["max_rad"] = -np.radians(value), np.radians(value)
    return new


def print_comparison(layout):
    options = {
        "chosen": layout,
        "upper arm 155, forearm 195": variant(layout, {"shoulder_to_elbow": 0.155, "elbow_to_wrist": 0.195}),
        "upper arm 195, forearm 155": variant(layout, {"shoulder_to_elbow": 0.195, "elbow_to_wrist": 0.155}),
        "tool 30 longer, links 160": variant(
            layout, {"shoulder_to_elbow": 0.160, "elbow_to_wrist": 0.160, "flange_to_grasp": 0.12}),
        "shoulder 140 high": variant(layout, {"desk_to_shoulder": 0.14}),
        "shoulder 200 high": variant(layout, {"desk_to_shoulder": 0.20}),
        "J3 limit 120 deg": variant(layout, limits_deg={2: 120}),
        "J3 limit 150 deg": variant(layout, limits_deg={2: 150}),
        "J5 limit 90 deg": variant(layout, limits_deg={4: 90}),
        "J5 limit 120 deg": variant(layout, limits_deg={4: 120}),
        "fallback, 400 mm reach": variant(layout, layout["fallback_lengths_m"]),
    }
    print("\nGripper straight down, nearest-farthest radius in mm:")
    print(f"{'':30s}" + "".join(f"at {z * 1000:.0f} mm".rjust(13) for z in TOOL_DOWN_HEIGHTS_M))
    for name, option in options.items():
        cells = []
        for z in TOOL_DOWN_HEIGHTS_M:
            found = tool_down_range(option, z)
            cells.append("none" if found is None else f"{found[0] * 1000:.0f}-{found[1] * 1000:.0f}")
        print(f"{name:30s}" + "".join(c.rjust(13) for c in cells))


# --- Plot -------------------------------------------------------------------

def draw(layout, view, near_far, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.lines import Line2D
    from matplotlib.patches import Circle, Patch, Wedge

    ink, muted, blue, orange = "#191919", "#666666", "#257de0", "#f47230"
    pale, mid = "#dcebfb", "#8fbff2"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": ink,
                         "axes.edgecolor": "#cccccc", "axes.labelcolor": muted,
                         "xtick.color": muted, "ytick.color": muted})
    fig, (side, top) = plt.subplots(1, 2, figsize=(11.5, 5.9), layout="constrained")
    n = layout["lengths_m"]
    shoulder_mm = n["desk_to_shoulder"] * 1000
    reach_mm = sum(n[k] for k in LINKS[1:]) * 1000
    r_edges, z_edges, grid = view
    down = tool_down(layout, *np.meshgrid(r_edges[:-1] + GRID_M / 2, z_edges[:-1] + GRID_M / 2, indexing="ij"))[1]

    # Side view
    r_mm, z_mm = r_edges * 1000, z_edges * 1000
    side.pcolormesh(r_mm, z_mm, np.where(grid, 1.0, np.nan).T, cmap=ListedColormap([pale]), rasterized=True)
    side.pcolormesh(r_mm, z_mm, np.where(down, 1.0, np.nan).T, cmap=ListedColormap([mid]), rasterized=True)
    angle = np.linspace(-np.arcsin(shoulder_mm / reach_mm), np.pi / 2, 200)
    side.plot(reach_mm * np.cos(angle), shoulder_mm + reach_mm * np.sin(angle), color=muted, lw=1, ls=(0, (4, 3)))
    ready, _ = tool_down(layout, 0.28, 0.10)
    for q, color in ((np.radians([0, 90, 0, 0, 0, 0]), orange), (ready, blue)):
        points, _ = forward(layout, q)
        chain = np.array([[0, 0, 0]] + [points[k] for k in ("shoulder", "elbow", "wrist", "flange", "grasp")]) * 1000
        side.plot(chain[:, 0], chain[:, 2], color="white", lw=6, solid_capstyle="round")
        side.plot(chain[:, 0], chain[:, 2], color=color, lw=3, solid_capstyle="round")
        side.plot(chain[1:4, 0], chain[1:4, 2], "o", color=color, ms=9, mec="white", mew=1.5)
        side.plot(*chain[5, [0, 2]], "D", color=color, ms=7, mec="white", mew=1.5)
    side.text(reach_mm - 95, shoulder_mm + 16, f"Full reach\n{reach_mm:.0f} mm", ha="center", va="bottom")
    side.legend(handles=[Patch(color=pale, label="Gripper at some angle"),
                         Patch(color=mid, label="Gripper straight down"),
                         Line2D([], [], color=orange, lw=3, label="Straight arm"),
                         Line2D([], [], color=blue, lw=3, label="Working pose")],
                loc="upper right", frameon=False)
    side.axhline(0, color=ink, lw=1.5)
    side.text(598, -10, "desk", ha="right", va="top", color=muted)
    side.set(xlim=(-25, 610), ylim=(-35, 755), aspect="equal", xlabel="Distance from base axis (mm)",
             ylabel="Height above desk (mm)")
    side.set_title("Side view: where the grasp point can go", loc="left", fontsize=11)

    # Top view
    near, far = (v * 1000 for v in near_far)
    height_mm = TOOL_DOWN_HEIGHTS_M[0] * 1000
    top.add_patch(Wedge((0, 0), far, 0, 360, width=far - near, color=mid, lw=0))
    top.add_patch(Circle((0, 0), layout["clearance_estimates_m"]["base_radius"] * 1000, color="#cccccc", lw=0))
    limit = layout["joints"][0]["max_rad"]
    for sign in (1, -1):
        ends = np.array([layout["clearance_estimates_m"]["base_radius"] * 1000, far])
        top.plot(ends * np.cos(limit), sign * ends * np.sin(limit), color=muted, lw=1, ls=(0, (4, 3)))
    top.plot([near, far], [0, 0], color=ink, lw=1.5, marker="|", ms=10)
    top.text((near + far) / 2, 12, f"{near:.0f} to {far:.0f} mm", ha="center", va="bottom")
    top.text(0, 0, "base", ha="center", va="center")
    top.text(-far - 8, 0, "J1 stops", ha="right", va="center", color=muted)
    top.set(xlim=(-520, 440), ylim=(-440, 440), aspect="equal", xlabel="Forward (mm)", ylabel="Left (mm)")
    top.set_title(f"Top view: gripper straight down, {height_mm:.0f} mm above the desk", loc="left", fontsize=11)

    for ax in (side, top):
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_axisbelow(True)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)


def main():
    layout = json.loads((HERE / "layout.json").read_text())
    n = layout["lengths_m"]
    lo, hi = limits(layout)
    failures = []

    def report(name, ok, detail):
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)

    reach = sum(n[k] for k in LINKS[1:])
    points, _ = forward(layout, np.radians([0, 90, 0, 0, 0, 0]))
    straight = np.linalg.norm(points["grasp"] - points["shoulder"])
    report("reach", abs(straight - reach) < 1e-9 and abs(reach - 0.50) < 0.005, f"{straight * 1000:.1f} mm")
    report("straight arm is clear of the desk", bool(clear(layout, points)), "level at shoulder height")

    q = np.random.default_rng(1).uniform(lo, hi, (300_000, 6))
    points, _ = forward(layout, q)
    farthest = np.linalg.norm(points["grasp"] - points["shoulder"], axis=-1).max()
    report("random poses stay inside the reach", farthest <= reach + 1e-9, f"farthest {farthest * 1000:.1f} mm")

    view = side_view(layout)
    r_edges, z_edges, grid = view
    g = points["grasp"][clear(layout, points)]
    ir = np.minimum(np.digitize(np.hypot(g[:, 0], g[:, 1]), r_edges) - 1, grid.shape[0] - 1)
    iz = np.minimum(np.digitize(g[:, 2], z_edges) - 1, grid.shape[1] - 1)
    # A cell counts as mapped if it or a neighbor is filled, to allow for grid edges.
    padded = np.pad(grid, 1)
    near_cells = np.any([np.roll(padded, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
    share = near_cells[1:-1, 1:-1][ir, iz].mean()
    report("random 6-joint poses fall on the plotted area", share > 0.999, f"{share:.2%} of {len(g)} clear poses")

    r, z = np.meshgrid(np.arange(0, 0.6, 0.01), np.arange(0, 0.6, 0.01))
    q, ok = tool_down(layout, r, z)
    points, rot = forward(layout, q[ok])
    target = np.stack([r[ok], np.zeros(ok.sum()), z[ok]], axis=-1)
    error = np.abs(points["grasp"] - target).max()
    tilt = np.abs(rot[..., :, 2] - [0, 0, -1]).max()
    report("tool-down poses hit their targets", max(error, tilt) < 1e-9, f"{ok.sum()} poses, {error:.1e} m")

    mujoco_error = check_against_mujoco(layout)
    if mujoco_error is None:
        print("skip  comparison with MuJoCo: not installed")
    else:
        report("positions agree with MuJoCo", max(mujoco_error) < 1e-9,
               f"2000 poses, {mujoco_error[0]:.1e} m, {mujoco_error[1]:.1e} in rotation")

    print_comparison(layout)
    draw(layout, view, tool_down_range(layout, TOOL_DOWN_HEIGHTS_M[0]), PLOT)
    print(f"\nPlot: {PLOT}")
    raise SystemExit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
