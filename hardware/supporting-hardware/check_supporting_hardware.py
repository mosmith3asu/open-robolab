"""Check where the supporting hardware sits, what the clamps must hold, and the budget.

Reads supporting_hardware.json and budget.csv from this folder, and the desk
layout and arm sizes. Prints the results used in docs/supporting-hardware.md.

Needs numpy. Arm sizes and shapes are the estimates in the joint layout.
"""

import csv
import itertools
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "desk-layout"))
from check_desk_layout import box_gap, overlap, sample_poses  # noqa: E402

BUDGET_USD = 670


def clamp_force(clamp, moment_nm, j1_limit_rad):
    """Largest pull on one clamp while the arm turns, for a stiff base plate.

    The forward and sideways parts of the moment are added. Forward, both
    clamps share. Sideways, each clamp pulls in step with its distance from
    the plate's far side.
    """
    turn = np.linspace(0, j1_limit_rad, 200)
    forward = moment_nm * np.cos(turn) / (2 * (clamp["tip_front_m"] - clamp["grip_x_m"]))
    far, near = clamp["tip_side_m"] + clamp["grip_y_m"], clamp["tip_side_m"] - clamp["grip_y_m"]
    sideways = moment_nm * np.sin(turn) * far / (far**2 + near**2)
    return (forward + sideways).max()


def light_on_desk(lamp, x, y):
    """Light on the desk in lux from the lamp alone, spread evenly like a matte disc."""
    head = np.array(lamp["head_m"])
    aim = np.array(lamp["aim_m"]) - head
    ray = np.array([x, y, 0.0]) - head
    distance = np.linalg.norm(ray)
    straight = lamp["lumens"] * lamp["shade_efficiency"] / np.pi
    return straight * (ray @ aim) / (distance * np.linalg.norm(aim)) * (-ray[2] / distance) / distance**2


def main():
    layout = json.loads((HERE.parent / "joint-layout/layout.json").read_text())
    desk = json.loads((HERE.parent / "desk-layout/desk_layout.json").read_text())
    here = json.loads((HERE / "supporting_hardware.json").read_text())
    zones, failures = here["zones"], []

    def report(name, ok, detail):
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
        if not ok:
            failures.append(name)

    lo, hi = np.array(desk["desk"]["min_m"]), np.array(desk["desk"]["max_m"])
    outside = [n for n, z in zones.items() if n not in here["may_overhang"] + here["beside_the_board"]
               and ((np.array(z["min_m"][:2]) < lo - 1e-9).any() or (np.array(z["max_m"][:2]) > hi + 1e-9).any())]
    report("items stay on the pegboard", not outside, ", ".join(outside) or "all but the ones meant to overhang or stand beside it")

    others = {n: z for n, z in desk["zones"].items() if n not in here["replaces"]}
    clashes = [f"{a} and {b}" for a, b in itertools.combinations({**zones, **others}, 2)
               if overlap({**zones, **others}[a], {**zones, **others}[b])
               and not (a.startswith("arm clamp") and b == "arm base") and {a, b} != {"monitor", "monitor stand"}]
    report("no two items overlap", not clashes, ", ".join(clashes) or "the arm clamps grip the base plate")

    barriers = {**desk["enclosure"]["walls"], "brace": desk["enclosure"]["brace"]}
    clashes = [f"{a} and {b}" for a in barriers for b in zones if overlap(barriers[a], zones[b])]
    report("no item overlaps a wall or the brace", not clashes, ", ".join(clashes) or "the lamp and stop touch their walls")

    q, points = sample_poses(layout, desk)
    scale = desk["leader"]["scale"]
    small = {"clearance_estimates_m": {k: v * scale for k, v in layout["clearance_estimates_m"].items()}}
    small["clearance_estimates_m"]["hand_radius"] = desk["leader"]["hand_radius_m"]
    leader_points = {k: v * scale + np.array([*desk["leader"]["base_axis_m"], desk["zones"]["leader base"]["min_m"][2]]) for k, v in points.items()}
    for name, zone in zones.items():
        if zone["max_m"][2] <= 0:
            continue
        arm, hand = box_gap(layout, points, zone), box_gap(small, leader_points, zone)
        need = here["close_items"].get(name, here["clearance_m"])
        report(f"{name} is clear of both arms", arm >= need and hand >= 0,
               f"{arm * 1000:.0f} mm to the arm, {hand * 1000:.0f} mm to the leader arm and hand")

    limit = desk["working_limits_rad"]["J1"][1]
    for label, moment in (("worst calculated load", desk["clamp"]["worst_moment_nm"]),
                          ("connector's limit", desk["clamp"]["connector_moment_nm"])):
        force = clamp_force(here["clamp"], moment, limit)
        report(f"one arm clamp holds the {label}", force * 3 <= here["clamp"]["rated_force_n"],
               f"{force:.0f} N of {here['clamp']['rated_force_n']} N")

    task = desk["zones"]["task area"]
    light = [light_on_desk(here["lamp"], x, y) for x in np.linspace(task["min_m"][0], task["max_m"][0], 8)
             for y in np.linspace(task["min_m"][1], task["max_m"][1], 16)]
    print(f"      lamp alone gives {min(light):.0f} to {max(light):.0f} lux on the task area")

    listed, low, estimated = defaultdict(float), defaultdict(float), 0.0
    with open(HERE / "budget.csv", newline="") as file:
        for row in csv.DictReader(file):
            listed[row["group"]] += float(row["listed_usd"])
            low[row["group"]] += float(row["low_usd"])
            estimated += float(row["listed_usd"]) * (row["basis"] != "priced")
    print("\nBudget in US dollars, before shipping and tax: listed prices, then possible low prices")
    for group in listed:
        print(f"  {group:18}{listed[group]:9.2f}{low[group]:9.2f}")
    print(f"  {'Total':18}{sum(listed.values()):9.2f}{sum(low.values()):9.2f}")
    report("listed prices fit the budget", sum(listed.values()) <= BUDGET_USD, f"${BUDGET_USD}")
    print(f"  Rows that are at least partly estimates: {estimated:.2f} of the listed total")
    raise SystemExit(f"{len(failures)} checks failed" if failures else 0)


if __name__ == "__main__":
    main()
