"""Check the camera positions and draw their views.

Reads cameras.json, desk_layout.json and the arm's layout.json. Prints the
results used in docs/cameras.md and writes docs/images/cameras.png.

Needs numpy and matplotlib. Cameras are ideal pinholes without lens distortion,
and the arm is made of rounded cylinders of estimated size.
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / name) for name in ("desk-layout", "joint-loads", "joint-layout")]
from check_desk_layout import along_links, footprint, sample_poses, task_poses  # noqa: E402
from check_layout import clear, forward  # noqa: E402
from joint_loads import build_parts, torques, working_area  # noqa: E402

PLOT = HERE.parents[1] / "docs/images/cameras.png"
FINGER_RADIUS_M = 0.015
HALF_OPENING_M = 0.040  # assumed half of the gripper's opening
HELD_RADIUS_M = 0.050   # points this close to the grasp point count as held


# --- Camera model -----------------------------------------------------------

def look_at(lens, aim, up=(0, 0, 1)):
    """Rotation whose rows are the image's right, down and forward directions."""
    ahead = np.asarray(aim, float) - lens
    ahead /= np.linalg.norm(ahead)
    right = np.cross(ahead, up)
    right /= np.linalg.norm(right)
    return np.array([right, np.cross(ahead, right), ahead])


def focal(webcam, hfov=None):
    """Focal length in pixels, across and down. A different width keeps square pixels."""
    if hfov is not None:
        return np.full(2, webcam["width_px"] / 2 / np.tan(hfov / 2))
    return np.array([webcam["width_px"] / 2 / np.tan(webcam["hfov_rad"] / 2),
                     webcam["height_px"] / 2 / np.tan(webcam["vfov_rad"] / 2)])


def project(points, lens, turn, f):
    """Pixels from the image center, and depth."""
    seen = (np.asarray(points) - lens) @ turn.T
    return seen[..., :2] / seen[..., 2:] * f, seen[..., 2]


def frame_use(points, lens, turn, f, webcam):
    """How much of the half-frame the points use. 1 is the frame's edge."""
    px, depth = project(points, lens, turn, f)
    if (depth <= 0).any():
        return np.inf
    return (np.abs(px) / [webcam["width_px"] / 2, webcam["height_px"] / 2]).max()


def flat_scale(points, lens, turn, f):
    """Smallest pixels per meter for a flat surface lying level at each point."""
    step = 1e-5
    moved = [(project(points + np.eye(3)[i] * step, lens, turn, f)[0] - project(points, lens, turn, f)[0]) / step
             for i in (0, 1)]
    return np.linalg.svd(np.stack(moved, -1), compute_uv=False)[..., -1]


# --- What the arm hides -----------------------------------------------------

def segment_gap(p, q, a, b):
    """Smallest distance between segments p-q and a-b."""
    d1, d2, r = q - p, b - a, p - a
    aa, ee, bb = (d1 * d1).sum(-1), (d2 * d2).sum(-1), (d1 * d2).sum(-1)
    c, f = (d1 * r).sum(-1), (d2 * r).sum(-1)
    s = np.clip((bb * f - c * ee) / np.maximum(aa * ee - bb * bb, 1e-12), 0, 1)
    t = np.clip((bb * s + f) / ee, 0, 1)
    s = np.clip((bb * t - c) / aa, 0, 1)
    return np.linalg.norm(p + d1 * s[..., None] - a - d2 * t[..., None], axis=-1)


def capsules(layout, points):
    """The arm as (start, end, radius), from the shoulder to the fingertips."""
    c = layout["clearance_estimates_m"]
    along = points["grasp"] - points["wrist"]
    along /= np.linalg.norm(along, axis=-1, keepdims=True)
    # A cylinder's rounded end would bulge past the real hand, so stop one radius early.
    hand_end = points["grasp"] - along * (c["finger_length"] + c["hand_radius"])
    return [(np.zeros_like(points["shoulder"]), points["shoulder"], c["base_radius"]),
            (points["shoulder"], points["elbow"], c["upper_arm_radius"]),
            (points["elbow"], points["wrist"], c["forearm_radius"]),
            (points["wrist"], hand_end, c["hand_radius"]),
            (points["grasp"] - along * c["finger_length"], points["grasp"], FINGER_RADIUS_M)]


def visible(solids, lens, targets):
    """For every pose and target, whether the line from the lens is free."""
    free = np.ones(np.broadcast_shapes(solids[0][0].shape[:1] + (1,), targets.shape[:-1]), bool)
    for start, end, radius in solids:
        free &= segment_gap(np.asarray(lens)[..., None, :] if np.ndim(lens) > 1 else lens, targets,
                            start[:, None], end[:, None]) > radius
    return free


# --- Object position error --------------------------------------------------

def square(center, size, z):
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * size / 2
    return np.column_stack([corners + center, np.full(4, z)])


def small_turn(v):
    x, y, z = v
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    angle = max(np.linalg.norm(v), 1e-12)
    return np.eye(3) + np.sin(angle) / angle * skew + (1 - np.cos(angle)) / angle**2 * skew @ skew


def fit_camera(world, px, lens, turn, f, rounds=6):
    """Camera pose that best explains the reference tags, starting from a guess."""
    for _ in range(rounds):
        error = (px - project(world, lens, turn, f)[0]).ravel()
        columns = []
        for k in range(6):
            step = np.zeros(6)
            step[k] = 1e-6
            moved = project(world, lens + step[:3], small_turn(step[3:]) @ turn, f)[0]
            columns.append((moved - project(world, lens, turn, f)[0]).ravel() / 1e-6)
        change = np.linalg.lstsq(np.stack(columns, -1), error, rcond=None)[0]
        lens, turn = lens + change[:3], small_turn(change[3:]) @ turn
    return lens, turn


def position_errors(cameras, places, lens, turn, f, rounds=300, seed=0):
    """Simulated errors in object position on the desk, in meters."""
    tags, noise = cameras["tags"], cameras["error_model"]
    rng = np.random.default_rng(seed)
    height = tags["object_height_m"]
    found = []
    for _ in range(rounds):
        shifts = rng.normal(0, noise["reference_placement_m"], (len(tags["reference_centers_m"]), 2))
        real = np.concatenate([square(np.array(c) + s, tags["reference_size_m"], 0)
                               for c, s in zip(tags["reference_centers_m"], shifts)])
        world = np.concatenate([square(np.array(c), tags["reference_size_m"], 0) for c in tags["reference_centers_m"]])
        px = project(real, lens, turn, f)[0]
        lens2, turn2 = fit_camera(world, px + rng.normal(0, noise["corner_noise_px"], px.shape), lens, turn, f)
        place = places[rng.integers(len(places))]
        true_height = height + rng.normal(0, noise["object_height_error_m"])
        px = project(square(place, tags["object_size_m"], true_height), lens, turn, f)[0]
        px = px + rng.normal(0, noise["corner_noise_px"], px.shape)
        rays = np.column_stack([px / f, np.ones(4)]) @ turn2
        hits = lens2 + rays * ((height - lens2[2]) / rays[:, 2])[:, None]
        found.append(np.linalg.norm(hits.mean(0)[:2] - place))
    return np.array(found)


# --- Wrist camera -----------------------------------------------------------

def wrist_lens(wrist, points, rot):
    return points["flange"] - rot[..., :, 0] * wrist["offset_m"] + rot[..., :, 2] * wrist["along_m"]


def point_gap(points, start, end):
    line = end - start
    t = np.clip(((points - start) * line).sum(-1) / (line * line).sum(-1), 0, 1)
    return np.linalg.norm(points - start - line * t[..., None], axis=-1)


def wrist_arm_gap(layout, wrist, q, turns):
    """Smallest gap between the wrist camera and the rest of the arm, with J6 at each of `turns`."""
    worst = np.inf
    for turn in turns:
        moved = q.copy()
        moved[:, 5] = turn
        points, rot = forward(layout, moved)
        lens = wrist_lens(wrist, points, rot)
        worst = min(worst, *(point_gap(lens, a, b).min() - r for a, b, r in capsules(layout, points)[:3]))
    return worst - wrist["camera_radius_m"]


# --- Plot -------------------------------------------------------------------

def desk_edge_of_view(lens, turn, f, webcam):
    """Where the edges of the image meet the desk."""
    w, h = webcam["width_px"] / 2, webcam["height_px"] / 2
    corners = np.array([[-w, -h], [w, -h], [w, h], [-w, h]])
    rays = np.column_stack([corners / f, np.ones(4)]) @ turn
    return (lens + rays * (-lens[2] / rays[:, 2])[:, None])[:, :2]


def draw(layout, desk, cameras, swept, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Polygon, Rectangle

    ink, muted, blue, orange = "#191919", "#666666", "#257de0", "#f47230"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": ink,
                         "axes.edgecolor": "#cccccc", "axes.labelcolor": muted,
                         "xtick.color": muted, "ytick.color": muted})
    fig = plt.figure(figsize=(12.5, 7.2), layout="constrained")
    grid = fig.add_gridspec(2, 2, width_ratios=[1.45, 1])
    top, scene_ax, wrist_ax = fig.add_subplot(grid[:, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, 1])
    webcam, scene, tags = cameras["assumed_webcam"], cameras["scene"], cameras["tags"]
    f = focal(webcam)
    lens = np.array(scene["lens_m"])
    turn = look_at(lens, scene["aim_m"])

    def flip(xy):
        """Desk position to plot position, with the operator's right on the right."""
        xy = np.asarray(xy) * 1000
        return np.stack([-xy[..., 1], xy[..., 0]], -1)

    def box(zone):
        (x0, y0), (x1, y1) = zone["min_m"][:2], zone["max_m"][:2]
        return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])

    top.add_patch(Polygon(flip(box(desk["desk"])), fc="#f7f7f5", ec=ink, lw=1.5))
    centers, covered = swept
    top.pcolormesh(-centers[::-1] * 1000, centers * 1000, np.where(covered[:, ::-1], 1.0, np.nan),
                   cmap=ListedColormap(["#dcebfb"]), rasterized=True)
    for name, zone in desk["zones"].items():
        if name == "electronics":
            continue
        task = name == "task area"
        top.add_patch(Polygon(flip(box(zone)), fc="#8fbff2" if task else "#e2e2de", ec=blue if task else muted, lw=1))
        top.text(*flip(box(zone).mean(0)), {"emergency stop": "stop"}.get(name, name.replace(" base", "\nbase")),
                 ha="center", va="center")
    top.add_patch(Polygon(flip(desk_edge_of_view(lens, turn, f, webcam)), fc="none", ec=orange, lw=2))
    for center in tags["reference_centers_m"]:
        top.add_patch(Polygon(flip(square(np.array(center), tags["reference_size_m"], 0)[:, :2]), fc=ink, lw=0))
    top.plot(*flip(lens[:2]), "o", color=orange, ms=10, mec="white", mew=1.5)
    top.annotate("scene camera,\n750 mm high", flip(lens[:2]), xytext=(-425, 535), va="bottom",
                 arrowprops={"arrowstyle": "-", "color": muted})
    top.text(130, 470, "area the arm can sweep", color="#1b5fae", ha="center")
    top.annotate("reference\ntag (4)", flip([0.315, -0.215]), xytext=(300, 268), va="center",
                 arrowprops={"arrowstyle": "-", "color": muted})
    top.text(-560, -345, "Orange outline: what the scene camera sees at desk height", va="center")
    top.set(xlim=(-640, 800), ylim=(-380, 640), aspect="equal", xlabel="Right of the arm's base axis (mm)  =  −y",
            ylabel="Forward of the arm's base axis (mm)  =  x")
    top.set_title("From above", loc="left", fontsize=11)
    top.spines[["top", "right"]].set_visible(False)

    q, ok, target = task_poses(layout, desk, desk["zones"]["task area"]["max_m"][2])
    pick = np.linalg.norm(target - [0.22, -0.10, 0.03], axis=-1).argmin()
    points, rot = forward(layout, q[pick:pick + 1])

    def show(ax, lens, turn, title, skip=0):
        def outline(corners, **style):
            corners = np.concatenate([a + (b - a) * np.linspace(0, 1, 30)[:, None]
                                      for a, b in zip(corners, np.roll(corners, -1, 0))])
            depth = (corners - lens) @ turn[2]
            if (depth > 0.01).all():
                ax.add_patch(Polygon(project(corners, lens, turn, f)[0], **style))
        flat = np.column_stack([box(desk["zones"]["task area"]), np.zeros(4)])
        outline(flat, fc="#cfe3fa", ec=blue, lw=1.5)
        for center in tags["reference_centers_m"]:
            outline(square(np.array(center), tags["reference_size_m"], 0), fc=ink, lw=0)
        size, height = tags["object_size_m"], tags["object_height_m"]
        for place in ((0.18, 0.09), (0.26, 0.0), (0.22, -0.10)):
            low, high = square(np.array(place), size, 0), square(np.array(place), size, height)
            sides = [np.array([low[i], low[i - 1], high[i - 1], high[i]]) for i in range(4)]
            for face in sorted(sides, key=lambda s: -np.linalg.norm(s.mean(0) - lens)):
                outline(face, fc="#f9b492", ec="white", lw=0.8)
            outline(high, fc=orange, ec="white", lw=0.8)
        for start, end, radius in capsules(layout, points)[skip:]:
            line = start[0] + (end[0] - start[0]) * np.linspace(0, 1, 60)[:, None]
            px, depth = project(line, lens, turn, f)
            for p, d in zip(px, depth):
                if d > 0.02:
                    ax.add_patch(plt.Circle(p, radius / d * f[0], color="#8a8a86", lw=0))
        w, h = webcam["width_px"] / 2, webcam["height_px"] / 2
        ax.add_patch(Rectangle((-w, -h), 2 * w, 2 * h, fill=False, ec=muted, lw=1))
        ax.set(xlim=(-w, w), ylim=(h, -h), aspect="equal", xticks=[], yticks=[])
        ax.set_title(title, loc="left", fontsize=11)

    show(scene_ax, lens, turn, "Scene camera's view, arm working")
    lens = wrist_lens(cameras["wrist"], points, rot)[0]
    show(wrist_ax, lens, look_at(lens, points["grasp"][0], rot[0, :, 0]), "Wrist camera's view, same moment", skip=4)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)


# --- Checks -----------------------------------------------------------------

def main():
    cameras = json.loads((HERE / "cameras.json").read_text())
    desk = json.loads((HERE.parent / "desk-layout/desk_layout.json").read_text())
    layout = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
    loads = json.loads((HERE.parent / "joint-loads/loads.json").read_text())
    webcam, scene, wrist, tags = (cameras[k] for k in ("assumed_webcam", "scene", "wrist", "tags"))
    failures = []

    def report(name, ok, detail):
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)

    f, zone = focal(webcam), desk["zones"]["task area"]
    lens = np.array(scene["lens_m"])
    turn = look_at(lens, scene["aim_m"])
    corners = np.array(list(itertools.product(*zip(zone["min_m"], zone["max_m"]))))
    reference = np.concatenate([square(np.array(c), tags["reference_size_m"], 0) for c in tags["reference_centers_m"]])
    q, _, target = task_poses(layout, desk, zone["max_m"][2])
    points, _ = forward(layout, q)
    hand = np.concatenate([points["grasp"], points["flange"]])

    print("Scene camera")
    print(f"      lens to the middle of the task area: {np.linalg.norm(lens - scene['aim_m']) * 1000:.0f} mm, "
          f"looking {np.degrees(np.arcsin(-turn[2, 2])):.0f} deg below level")
    need = np.concatenate([corners, reference])
    use = frame_use(need, lens, turn, f, webcam)
    report("task area up to 100 mm high and the reference tags are in frame", use <= 0.95, f"{use:.0%} of the half-frame used")
    use = frame_use(hand, lens, turn, f, webcam)
    report("gripper is in frame in every task pose", use <= 1, f"{use:.0%}")

    gx, gy = np.meshgrid(np.linspace(zone["min_m"][0], zone["max_m"][0], 5),
                         np.linspace(zone["min_m"][1], zone["max_m"][1], 9), indexing="ij")
    places = np.column_stack([gx.ravel(), gy.ravel()])
    tops = np.column_stack([places, np.full(len(places), tags["object_height_m"])])
    cell = tags["object_size_m"] / tags["cells"]
    seen = flat_scale(tops, lens, turn, f).min() * cell
    report("object tags are large enough everywhere", seen >= tags["min_cell_px"], f"{seen:.1f} px per tag cell at worst")
    seen = flat_scale(reference, lens, turn, f).min() * tags["reference_size_m"] / tags["cells"]
    report("reference tags are large enough", seen >= tags["min_cell_px"], f"{seen:.1f} px per tag cell at worst")
    scale = flat_scale(tops, lens, turn, f).min()
    # A model gets a square picture: the smallest square holding the task area and the gripper.
    px = project(np.concatenate([corners, hand]), lens, turn, f)[0]
    crop = np.ptp(px, axis=0).max()
    print(f"      square crop around the task area and gripper: {crop:.0f} px")
    cut = cameras["model_pictures"]["scene"]
    crop = cut["side_px"]
    from_corner = px + [webcam["width_px"] / 2 - cut["left_px"], webcam["height_px"] / 2 - cut["top_px"]]
    margin = min(from_corner.min(), (crop - from_corner).min())
    report("the VLA's picture holds the task area and gripper", margin >= 0,
           f"square of {crop} px, {margin:.0f} px to spare")
    for width in (512, 224):
        print(f"      a 40 mm object in that crop, shrunk to {width} px: at least {0.04 * scale * width / crop:.0f} px across")

    def diagonal(hfov_deg):
        ratio = np.hypot(webcam["width_px"], webcam["height_px"]) / webcam["width_px"]
        return 2 * np.degrees(np.arctan(np.tan(np.radians(hfov_deg) / 2) * ratio))

    def tag_needed(hfov_deg):
        """Object tag size that still gives the smallest allowed cell."""
        return tags["min_cell_px"] * tags["cells"] / flat_scale(tops, lens, turn, focal(webcam, np.radians(hfov_deg))).min()

    angles = range(30, 131)
    fits = [d for d in angles if frame_use(need, lens, turn, focal(webcam, np.radians(d)), webcam) <= 0.95
            and frame_use(hand, lens, turn, focal(webcam, np.radians(d)), webcam) <= 1]
    sharp = [d for d in angles if tag_needed(d) <= tags["object_size_m"]]
    print(f"      a 1080p webcam works from here with a horizontal view of {fits[0]} to {sharp[-1]} deg "
          f"({diagonal(fits[0]):.0f} to {diagonal(sharp[-1]):.0f} deg diagonal)")
    for d in angles:
        if round(diagonal(d)) in (90, 110) and round(diagonal(d - 1)) not in (90, 110):
            print(f"      with {diagonal(d):.0f} deg diagonal, object tags must be at least {tag_needed(d) * 1000:.0f} mm")

    # Every 7th pose is enough: the shares change by less than 1% with all of them.
    some = {k: v[::7] for k, v in points.items()}
    solids = capsules(layout, some)
    free = visible(solids, lens, tops[None])
    away = np.linalg.norm(some["grasp"][:, None, :2] - places[None], axis=-1) > HELD_RADIUS_M
    share = np.array([free[away[:, j], j].mean() for j in range(len(places))])
    print(f"      share of working poses in which a waiting object is visible: {free[away].mean():.0%} on average, "
          f"{share.min():.0%} at the worst place")
    grip = visible(solids[:4], lens, some["grasp"][:, None])[:, 0]
    print(f"      grasp point visible past the arm in {grip.mean():.0%} of working poses")
    print("      other places for the scene camera, objects visible on average and at the worst place:")
    for name, other in {"rear right corner": (0.44, -0.39, 0.75), "rear edge, middle": (0.48, 0.0, 0.78),
                        "straight above": (0.22, 0.0, 0.80), "same corner, 450 mm high": (0.44, 0.39, 0.45)}.items():
        view = visible(solids, np.array(other), tops[None])
        worst = min(view[away[:, j], j].mean() for j in range(len(places)))
        print(f"        {name}: {view[away].mean():.0%}, {worst:.0%}")
    park = np.array([cameras["park_pose_rad"]])
    parked = forward(layout, park)[0]
    everything = np.concatenate([tops, reference])
    share = visible(capsules(layout, parked), lens, everything[None]).mean()
    lo, hi = np.array(list(desk["working_limits_rad"].values())).T
    allowed = bool(clear(layout, parked)[0] and (park >= lo - 1e-3).all() and (park <= hi + 1e-3).all())
    report("with the arm parked, every object place and reference tag is visible", share == 1 and allowed, f"{share:.0%}")

    gap = wrist_arm_gap(layout, wrist, park, [0.0])
    report("the wrist camera is clear of the arm when parked", gap >= 0.01, f"{gap * 1000:.0f} mm")

    errors = position_errors(cameras, places, lens, turn, f)
    print(f"      simulated object position error: {np.median(errors) * 1000:.1f} mm typical, "
          f"{np.percentile(errors, 95) * 1000:.1f} mm in the worst 5%")

    swept_q, swept = sample_poses(layout, desk)
    post = np.array([[*scene["post_m"], 0.0], [*scene["post_m"], scene["lens_m"][2]]])
    gap = min(point_gap(p, post[0], post[1]).min() - r for p, r in along_links(layout, swept)) - scene["post_radius_m"]
    report("arm stays clear of the camera post", gap >= desk["zone_clearance_m"], f"{gap * 1000:.0f} mm")
    gap = min(np.linalg.norm(p - lens, axis=-1).min() - r for p, r in along_links(layout, swept)) - scene["camera_radius_m"]
    report("arm stays clear of the scene camera", gap >= desk["zone_clearance_m"], f"{gap * 1000:.0f} mm")

    print("\nWrist camera")
    rest = np.zeros((1, 6))
    rest_points, rest_rot = forward(layout, rest)
    eye = wrist_lens(wrist, rest_points, rest_rot)[0]
    grasp, axes = rest_points["grasp"][0], rest_rot[0]
    view = look_at(eye, grasp, axes[:, 0])
    tips = np.array([grasp + axes[:, 1] * s * HALF_OPENING_M - axes[:, 2] * back for s in (-1, 1) for back in (0, 0.03)])
    use = frame_use(tips, eye, view, f, webcam)
    print(f"      lens to the grasp point: {np.linalg.norm(eye - grasp) * 1000:.0f} mm, "
          f"tilted {np.degrees(np.arccos(view[2] @ axes[:, 2])):.0f} deg from the tool axis")
    report("both fingertips, 80 mm apart, are in frame", use <= 0.95, f"{use:.0%} of the half-frame used")
    blocked = ~visible(capsules(layout, rest_points)[:4], eye, np.concatenate([tips, [grasp]])[None])
    report("the hand doesn't block the grasp point or fingertips", not blocked.any(), "at any joint angle")
    for height in (0.01, 0.10):
        # Straight down over the desk: the desk is a plane `height` past the grasp point.
        w, h = webcam["width_px"] / 2, webcam["height_px"] / 2
        rays = np.column_stack([np.array([[-w, -h], [w, -h], [w, h], [-w, h]]) / f, np.ones(4)]) @ view
        reach = ((grasp - eye) @ axes[:, 2] + height) / (rays @ axes[:, 2])
        hits = (eye + rays * reach[:, None] - grasp) @ axes
        print(f"      desk seen with the gripper {height * 1000:.0f} mm up: {np.ptp(hits[:, 0]) * 1000:.0f} mm deep, "
              f"{np.ptp(hits[:, 1][hits[:, 0] < hits[:, 0].mean()]) * 1000:.0f} to {np.ptp(hits[:, 1][hits[:, 0] > hits[:, 0].mean()]) * 1000:.0f} mm wide")
    limit = desk["working_limits_rad"]["J6"][1]
    gap = wrist_arm_gap(layout, wrist, q, np.linspace(-limit, limit, 17))
    report(f"camera stays clear of the arm in the task area, J6 within {np.degrees(limit):.0f} deg", gap >= 0.01, f"{gap * 1000:.0f} mm")
    print(f"      same with J6 at 180 deg: {wrist_arm_gap(layout, wrist, q, [np.pi]) * 1000:.0f} mm")
    moved, rot = forward(layout, swept_q)
    eyes = wrist_lens(wrist, moved, rot)
    for name in ("leader base", "emergency stop", "screen"):
        lo, hi = np.array(desk["zones"][name]["min_m"]), np.array(desk["zones"][name]["max_m"])
        gap = np.linalg.norm(np.maximum(np.maximum(lo - eyes, eyes - hi), 0), axis=-1).min() - wrist["camera_radius_m"]
        report(f"wrist camera stays clear of the {name}", gap >= desk["zone_clearance_m"], f"{gap * 1000:.0f} mm")
    gap = point_gap(eyes, post[0], post[1]).min() - wrist["camera_radius_m"] - scene["post_radius_m"]
    report("wrist camera stays clear of the camera post", gap >= desk["zone_clearance_m"], f"{gap * 1000:.0f} mm")
    print(f"      lowest the wrist camera gets in the sweep: {(eyes[:, 2].min() - wrist['camera_radius_m']) * 1000:.0f} mm; "
          "below 0 the software must keep it off the desk")

    parts = build_parts(layout, loads, "heavy")
    camera = (5, wrist["mass_kg"], np.array([-wrist["offset_m"], 0, layout["lengths_m"]["wrist_to_flange"] + wrist["along_m"]]),
              0.02, 0.03)
    work = working_area(layout, loads["motion"])[0]
    level = np.radians([[0, 90, 0, 0, 0, 0]])
    for name, poses in (("working area", work), ("arm stretched level", level)):
        before, after = (np.abs(torques(layout, p, poses)).max(0) for p in (parts, parts + [camera]))
        print(f"      extra holding torque from {wrist['mass_kg'] * 1000:.0f} g, {name}: " + ", ".join(
            f"J{j + 1} {after[j] - before[j]:+.2f} N*m ({after[j] / before[j] - 1:+.0%})" for j in (1, 2)))

    draw(layout, desk, cameras, footprint(layout, swept), PLOT)
    print(f"\nPlot: {PLOT}")
    raise SystemExit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
