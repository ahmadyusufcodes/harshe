"""Check that base letter shapes are mutually distinct, also when mirrored
or rotated 180 degrees (orientation is a potential second encoding channel).

Metric: symmetric 95th-percentile Hausdorff distance between the outlines,
sampled at regular intervals. Two shapes are confusable when both directed
distances are below a threshold (in font units).

Run: .venv/bin/python tools/check_confusability.py [threshold]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from shapely.affinity import scale

sys.path.insert(0, str(Path(__file__).resolve().parent))
from design import LETTERS, CELL

THRESHOLD = float(sys.argv[1]) if len(sys.argv) > 1 else 100.0


def sample_points(geom, step=25.0):
    pts = []
    for poly in geom.geoms if hasattr(geom, "geoms") else [geom]:
        for ring in [poly.exterior] + list(poly.interiors):
            length = ring.length
            n = max(2, int(length / step))
            for i in range(n):
                pts.append(ring.interpolate(i / n, normalized=True).coords[0])
    return np.array(pts)


def directed(pts, geom):
    from shapely.geometry import Point
    d = [geom.distance(Point(p)) for p in pts]
    return float(np.percentile(d, 95))


def variants(geom):
    mirrored = scale(geom, xfact=-1, origin=(CELL / 2, 0))
    rot180 = scale(mirrored, yfact=-1, origin=(CELL / 2, 500))
    return {"id": geom, "mirror": mirrored, "rot180": rot180}


def main():
    names = list(LETTERS)
    shapes = {n: variants(LETTERS[n]) for n in names}
    samples = {n: {v: sample_points(g) for v, g in vs.items()} for n, vs in shapes.items()}
    problems = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            best = None
            for va in shapes[a]:
                for vb in shapes[b]:
                    d1 = directed(samples[a][va], shapes[b][vb])
                    d2 = directed(samples[b][vb], shapes[a][va])
                    d = max(d1, d2)
                    if best is None or d < best[0]:
                        best = (d, va, vb)
            if best[0] < THRESHOLD:
                problems.append((round(best[0], 1), a, best[1], b, best[2]))
    problems.sort()
    for p in problems:
        print(p)
    print(f"{len(problems)} confusable pairs at threshold {THRESHOLD}")


if __name__ == "__main__":
    main()
