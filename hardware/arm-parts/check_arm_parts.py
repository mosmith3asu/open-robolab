"""Add up the arm's parts list. Needs only Python.

Reads parts.csv and prints the cost of each group, with whole packs, before and
after the parts on hand. Explained in docs/cost-review.md.
"""

import csv
import math
from collections import OrderedDict
from pathlib import Path

NOT_ARM = ("Test joint only", "Rest of the testbed")


def main():
    rows = list(csv.DictReader((Path(__file__).parent / "parts.csv").open(encoding="utf-8")))
    groups, when = OrderedDict(), {}
    estimated = 0.0
    for r in rows:
        packs = math.ceil(int(r["needed"]) / int(r["pack"]))
        cost = packs * float(r["pack_usd"])
        buy = 0.0 if r["on_hand"] == "yes" else cost
        if r["basis"] not in ("priced", "estimate", "part estimate") or (r["basis"] == "priced" and not r["source"]):
            raise SystemExit(f"FAIL  {r['part']}: a price needs a source, or the word estimate")
        total = groups.setdefault(r["group"], [0.0, 0.0])
        total[0] += cost
        total[1] += buy
        if r["group"] not in NOT_ARM:
            estimated += cost if r["basis"] != "priced" else 0.0
            if buy:
                when[r["when"]] = when.get(r["when"], 0.0) + buy
        print(f"  {r['part']:<46}{packs:>3} x {float(r['pack_usd']):6.2f} = {cost:7.2f}   to buy {buy:7.2f}")
    print()
    for name, (cost, buy) in groups.items():
        print(f"{name:<28}{cost:8.2f}{buy:8.2f}")
    arm = [sum(v[i] for k, v in groups.items() if k not in NOT_ARM) for i in (0, 1)]
    everything = [sum(v[i] for v in groups.values()) for i in (0, 1)]
    print(f"{'Arm':<28}{arm[0]:8.2f}{arm[1]:8.2f}")
    print(f"{'Arm, test sensor, testbed':<28}{everything[0]:8.2f}{everything[1]:8.2f}")
    print(f"\nArm rows that are at least partly estimates: {estimated:.2f}")
    for name, cost in when.items():
        print(f"  to buy {name}: {cost:.2f}")


if __name__ == "__main__":
    main()
