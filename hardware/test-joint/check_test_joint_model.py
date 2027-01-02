"""Check the 3D model of the shoulder test joint.

Looks for parts that overlap, including the bought ones, at rest and with the
lever turned to its limits. Checks that each printed part is one valid solid
that fits the bed. Takes about a minute.

    uv run --python 3.12 --with build123d==0.15.0 --with matplotlib python hardware/test-joint/check_test_joint_model.py
"""

import itertools

from build123d import Pos, Rot

from check_test_joint import D, RANGE
from test_joint_model import PRINT, bought, for_print, printed, steel_hub

TOUCH_MM3 = 0.5           # less shared volume than this is a touching face or rounding
DENSITY = {"PLA": 1.24e-3}     # g per mm3, usual value
failures = []


def shared(a, b):
    ba, bb = a.bounding_box(), b.bounding_box()
    if any(lo >= hi - 1e-6 for lo, hi in ((ba.min.X, bb.max.X), (bb.min.X, ba.max.X), (ba.min.Y, bb.max.Y),
                                          (bb.min.Y, ba.max.Y), (ba.min.Z, bb.max.Z), (bb.min.Z, ba.max.Z))):
        return 0.0
    common = a & b
    return 0.0 if common is None else sum(s.volume for s in ([common] if hasattr(common, "volume") else common))


def compare(first, second=None, title=""):
    pairs = itertools.combinations(first, 2) if second is None else itertools.product(first, second)
    table = {**first, **(second or {})}
    found = 0
    for a, b in pairs:
        volume = shared(table[a], table[b])
        if volume > TOUCH_MM3:
            found += 1
            print(f"   OVERLAP {title}: {a} and {b}, {volume:.1f} mm3")
            failures.append(f"{a}/{b}")
    print(f"   {title}: {'no overlaps' if not found else f'{found} overlaps'}")


if __name__ == "__main__":
    parts, extra = printed(), bought()
    print("1. Print files")
    grams = {"PLA": 0.0}
    for name, (_, count, material) in PRINT.items():
        shape = for_print(name, parts[name])
        size = shape.bounding_box().size
        grams[material] += count * shape.volume * DENSITY[material]
        ok = shape.is_valid and len(shape.solids()) == 1 and max(size.X, size.Y, size.Z) <= D["bed_mm"]
        print(f"   {'ok  ' if ok else 'FAIL'} {name}: {size.X:.0f} x {size.Y:.0f} x {size.Z:.0f} mm, {len(shape.solids())} solid")
        if not ok:
            failures.append(name)
    print(f"        solid weight: PLA {grams['PLA']:.0f} g. Prints with infill use less")

    print("2. Overlaps")
    compare(parts, title="printed parts")
    compare(extra, title="bought parts")
    compare(parts, extra, title="printed against bought")

    print("3. First gear and hub")
    near = {k: v for k, v in parts.items() if k in ("stand", "centering ring", "carrier 1", "sun 1") or k.startswith("planet 1")}
    compare({"steel hub": steel_hub()}, {**near, "motor": extra["motor"]}, "steel hub instead of the printed one")
    turning = {k: v for k, v in {**parts, **extra}.items() if k in ("motor hub", "sun 1") or k.startswith(("M4x12", "M4x20"))}
    for angle in (30, 60):
        compare({k: Rot(0, 0, angle) * v for k, v in turning.items()}, {"stand": parts["stand"], "centering ring": parts["centering ring"]},
                f"hub turned {angle} degrees")
    for s in (5, 10, 25):
        compare({k: Pos(0, 0, -s) * v for k, v in turning.items()}, {"stand": parts["stand"]}, f"hub passing through the stand, {s} mm back")

    print("4. Lever turned")
    moving = {k: v for k, v in parts.items() if k in ("lever", "carrier 2 front")}
    moving.update({k: v for k, v in extra.items() if k.startswith("M4x40 ") and k[-1].isdigit() and "carrier" not in k})
    fixed = {k: v for k, v in parts.items() if k in ("stand", "ring", "front housing", "sensor bracket")}
    fixed.update({k: v for k, v in extra.items() if k.startswith("M4x90") or k == "motor"})
    for angle in (-RANGE["stop_deg"] + 0.5, -RANGE["joint_limit_deg"], -45, 45, RANGE["joint_limit_deg"], RANGE["stop_deg"] - 0.5):
        compare({k: Rot(0, 0, angle) * v for k, v in moving.items()}, fixed, f"{angle:g} degrees")
    beyond = shared(Rot(0, 0, RANGE["stop_deg"] + 1) * parts["lever"], parts["front housing"])
    other = shared(Rot(0, 0, -RANGE["stop_deg"] - 1) * parts["lever"], parts["front housing"])
    print(f"   {'ok  ' if min(beyond, other) > 1 else 'FAIL'} hard stops catch the lever 1 degree past {RANGE['stop_deg']} degrees, both ways")
    if min(beyond, other) <= 1:
        failures.append("hard stops")

    print("\nAll checks passed" if not failures else f"\nFAILED: {', '.join(failures)}")
    raise SystemExit(bool(failures))
