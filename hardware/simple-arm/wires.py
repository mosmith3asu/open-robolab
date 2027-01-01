"""Where the wires run when a joint turns. Shared by the 3D model, the checks and the viewer. In mm and degrees.

At J2, J3, J4 and J6 a flat cable lies in a round covered space around the joint. It starts at the
fixed end on one wall ("inside" in the sizes), turns around once, and lies back along the other wall
("outside") to the moving end. The fixed end may also lie on the larger radius. When the joint turns, only the turning point travels. At J5 it is a short free loop.
"""

import math

# Sense in which the moving end's angle grows with the joint angle. J2 and J3 measure from +x toward +z, J4 and J6 from +x toward +y.
SENSE = {"J2": -1, "J3": -1, "J4": 1, "J6": 1}


def loop_size(loop, limits, sense):
    """Length of the cable as radius times degrees, and its turning point at both limits."""
    ends = [loop["to_deg"] + sense * q for q in limits]
    far = max(ends) + loop["spare_deg"]
    size = loop["inside"] * (far - loop["from_deg"]) + loop["outside"] * (far - max(ends))
    return size, [turning_point(loop, size, e) for e in ends], ends


def turning_point(loop, size, end):
    a, b = loop["inside"], loop["outside"]
    return (size + a * loop["from_deg"] + b * end) / (a + b)


def loop_points(loop, size, end, step=6):
    """Points (first, second) in the plane of the loop, from the fixed to the moving end."""
    a, b, turn = loop["inside"], loop["outside"], turning_point(loop, size, end)
    polar = []
    n = max(2, round((turn - loop["from_deg"]) / step))
    polar += [(a, loop["from_deg"] + (turn - loop["from_deg"]) * i / n) for i in range(n + 1)]
    half, mid = (b - a) / 2, (a + b) / 2
    polar += [(mid - half * math.cos(t), turn + math.degrees(abs(half) * math.sin(t) / mid)) for t in (math.pi * i / 6 for i in range(1, 6))]
    n = max(2, round((turn - end) / step))
    polar += [(b, turn + (end - turn) * i / n) for i in range(n + 1)]
    return [(r * math.cos(math.radians(t)), r * math.sin(math.radians(t))) for r, t in polar]


def wrist_points(w, q, count=16):
    """Free loop beside J5, as seen from J5's axis, for joint angle q."""
    s, c = math.sin(math.radians(q)), math.cos(math.radians(q))
    (x0, y0, z0), (x, y1, z) = w["from_mm"], w["to_mm"]
    p0, p3 = (x0, y0, z0), (c * x + s * z, y1, -s * x + c * z)
    up = (s, 0, c)

    def curve(bulge):
        k = 12
        p1, p2 = (p0[0], p0[1] + bulge, p0[2] + k), tuple(p3[i] - k * up[i] + (bulge if i == 1 else 0) for i in range(3))
        pts = []
        for i in range(count + 1):
            t = i / count
            f = ((1 - t)**3, 3 * t * (1 - t)**2, 3 * t * t * (1 - t), t**3)
            pts.append(tuple(sum(f[m] * p[j] for m, p in enumerate((p0, p1, p2, p3))) for j in range(3)))
        return pts

    lo, hi = 0.0, 80.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if length(curve(mid)) < w["length_mm"] else (lo, mid)
    return curve(lo)


def length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))
