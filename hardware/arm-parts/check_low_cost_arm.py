"""Price the $300 arm and check its motors. Used in docs/low-cost-arm.md.

Needs numpy, takes under a minute on four cores. Reads low_cost_arm.csv and uses
the project's own joint loads and motor graphs, so margins are estimates.
"""

import copy
import csv
import math
from collections import OrderedDict
from multiprocessing import Pool
from pathlib import Path

import check_savings as cs

jl, mc = cs.jl, cs.mc
# Part masses in kg (light, middle, heavy), our estimates. With belts, the elbow
# motor sits at the shoulder, and one 0.07 kg servo each drives J4, J5, J6 and the gripper.
MASSES = {"J3 drive": [0.15, 0.20, 0.28], "J4 drive": [0.10, 0.13, 0.17],
          "J5 drive": [0.12, 0.15, 0.19], "J6 drive": [0.08, 0.11, 0.15]}
# D-280: the shoulder motor bought. Its maker's 24 V graph (turns per second, N*m) and data sheet.
mc.MAKER["23HS30-2804S2"] = {"holding_nm": 1.9, "points": [
    (0.83, 1.85), (3.33, 1.56), (5, 1.05), (6.67, 0.90), (8.33, 0.75), (10, 0.60)]}
cs.MOTORS["23HS30-2804S2"] = dict(cs.MOTORS["23HE22-2804S"], holding_nm=1.9, resistance_ohm=1.13, inductance_mh=4.8,
                                  rotor_inertia_kg_m2=4.4e-5, curve_from="23HS30-2804S2")
BELT, GEAR = 0.95, 0.80  # efficiency of one tight belt stage, and of a plain gear pair
DESIGNS = {  # name: tags of the rows in the parts list that it uses besides "both"
    "Belts, NEMA-17 shoulder": {"simple", "nema17", "belts"},
    "Belts, NEMA-17 shoulder, motor sensors": {"sensors", "nema17", "belts"},
    "Gears, NEMA-17 shoulder": {"simple", "nema17", "gears"},
    "Gears, NEMA-23 shoulder": {"simple", "nema23", "gears"},
    "Gears, NEMA-23 shoulder, steel motor hub": {"simple", "nema23", "gears", "steelhub"},
}
CASES = [(payload, fallback, gears) for gears in (False, True) for payload in (0.75, 0.5) for fallback in (False, True)]
# joint, motor, ratio, efficiency
BELT_DRIVES = [("J1", "17HS19-2004S1", 8, GEAR), ("J2", "17HS19-2004S1", 36, BELT**2), ("J2", "17HS19-2004S1", 45, BELT**2),
          ("J2", "23HS22-2804D", 36, BELT**2), ("J3", "17HS19-2004S1", 25, BELT**2), ("J3", "17HS19-2004S1", 36, BELT**2)]
# With gears, the elbow motor stays at the elbow, with the mass in loads.json.
GEAR_DRIVES = [("J1", "17HS19-2004S1", 8, GEAR), ("J2", "17HS19-2004S1", 45, GEAR), ("J2", "23HS22-2804D", 36, GEAR),
               ("J2", "23HS30-2804S2", 36, GEAR),
               ("J3", "17HS19-2004S1", 36, GEAR)]


def prices():
    rows = list(csv.DictReader((Path(__file__).parent / "low_cost_arm.csv").open(encoding="utf-8")))
    for design, tags in DESIGNS.items():
        groups = OrderedDict()
        estimated = 0.0
        for r in rows:
            if r["design"] != "both" and r["design"] not in tags:
                continue
            if r["basis"] == "priced" and not r["source"]:
                raise SystemExit(f"FAIL  {r['part']}: a price needs a source")
            cost = int(r["packs"]) * float(r["pack_usd"])
            total = groups.setdefault(r["group"], [0.0, 0.0])
            total[0] += cost
            total[1] += 0.0 if r["on_hand"] == "yes" else cost
            estimated += cost if r["basis"] == "estimate" else 0.0
        print(f"{design}: all new, left to buy")
        for name, (new, buy) in groups.items():
            print(f"  {name:<24}{new:8.2f}{buy:8.2f}")
        for name, keep in (("Arm itself", lambda k: k != "Power and safety"), ("With power and safety", lambda k: True)):
            print(f"  {name:<24}" + "".join(f"{sum(v[i] for k, v in groups.items() if keep(k)):8.2f}" for i in (0, 1)))
        print(f"  estimated rows          {estimated:8.2f}")


def evaluate(case):
    payload, fallback, gears = case
    layout, loads = cs.LAYOUT, copy.deepcopy(cs.LOADS)
    loads["payload"]["mass_kg"] = payload
    for part in loads["parts"]:
        if not (gears and part["name"] == "J3 drive"):
            part["mass_kg"] = MASSES.get(part["name"], part["mass_kg"])
    if fallback:
        layout, loads = jl.with_fallback_reach(layout, loads)
    motion, gravity = loads["motion"], loads["gravity_m_s2"]
    speed = jl.joint_speeds(layout, motion)
    text = f"\n{'Gears' if gears else 'Belts'}, {payload} kg at {400 if fallback else 500} mm"
    for name in ("middle", "heavy"):
        parts = jl.build_parts(layout, loads, name)
        moving, pose = jl.worst(layout, lambda q: jl.moving_torque(layout, parts, q, speed, motion, gravity))
        working, _ = jl.working_torque(layout, parts, motion, gravity)
        slow = [jl.capped(layout, pose[i], speed, motion)[0][i] for i in range(6)]
        text += f"\n  {name}: worst torque " + " ".join(f"{t:.1f}" for t in moving) + " N·m, gripper down " \
                + " ".join(f"{t:.1f}" for t in working)
        for joint, motor, ratio, efficiency in GEAR_DRIVES if gears else BELT_DRIVES:
            i = jl.JOINTS.index(joint)
            both = [(moving[i], slow[i]), (working[i], speed[i])]
            limits = (0.253, 0.354, 0.5) if motor == "23HS30-2804S2" else (0.54, 0.7, 0.85) if motor.startswith("23") else (0.5, 0.75, 0.85)
            text += f"\n    {joint} {motor} {ratio}:1  " + "  ".join(
                f"{limit * cs.MOTORS[motor]['current_a']:.1f} A " + "/".join(
                    f"{mc.margin(cs.MOTORS[motor], ratio, both, efficiency, g, limit=limit):.2f}" for g in ("maker", "cross"))
                for limit in limits)
            if joint != "J1":
                peak, sink = mc.sink(cs.MOTORS[motor], ratio, efficiency, moving[i])
                text += f"  power lost: resists {peak:.1f}, " + ("falls" if sink is None else f"sinks {math.degrees(sink):.0f} deg/s")
    return text


def main():
    prices()
    print("\nMotor margins, maker's graph/cross-check, at each driver current. Below 1 stalls, the target is 1.5")
    with Pool() as pool:
        for text in pool.imap(evaluate, CASES):
            print(text, flush=True)
    print("\nBelt pull at 8.6 and 4.4 N·m, last pulley 90 teeth of 5 mm: "
          + ", ".join(f"{t / (90 * 0.005 / 2 / math.pi):.0f} N" for t in (8.6, 4.4)))
    print("First belt at J2, 45:1, 16-tooth GT2 pulley: "
          f"{8.6 / 45 / BELT**2 / (16 * 0.002 / 2 / math.pi):.0f} N, one 10 mm belt is good for about "
          f"{2.8 * 9.81 * 10 / 6:.0f} N by width from the 6 mm data")


if __name__ == "__main__":
    main()
