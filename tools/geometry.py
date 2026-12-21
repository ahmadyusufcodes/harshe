"""Geometry primitives for building script glyphs as shapely polygons.

All coordinates are font units (1000/em), y up. Glyphs are monoline: every
stroke is buffered to its outline, and the parts of a letter are unioned.
"""
from __future__ import annotations

import math
from shapely.geometry import LineString, Point, Polygon, MultiPolygon
from shapely.ops import unary_union
from shapely.geometry.polygon import orient

ROUND, FLAT, SQUARE = 1, 2, 3


def vec(deg: float) -> tuple[float, float]:
    r = math.radians(deg)
    return (math.cos(r), math.sin(r))


def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def mul(p, k):
    return (p[0] * k, p[1] * k)


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def stroke(points, w, cap=ROUND, join=ROUND):
    """Thick polyline."""
    pts = [tuple(p) for p in points]
    if len(pts) == 1:
        return Point(pts[0]).buffer(w / 2)
    return LineString(pts).buffer(w / 2, cap_style=cap, join_style=join)


def seg(p, q, w, cap=ROUND):
    return stroke([p, q], w, cap=cap)


def arc_points(center, radius, a0, a1, n=None, ry=None):
    """Points on an arc from angle a0 to a1 (degrees, CCW positive)."""
    if n is None:
        n = max(8, int(abs(a1 - a0) / 4) + 2)
    ry = radius if ry is None else ry
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        out.append((center[0] + radius * math.cos(a), center[1] + ry * math.sin(a)))
    return out


def arc(center, radius, a0, a1, w, n=None, ry=None, cap=ROUND):
    return stroke(arc_points(center, radius, a0, a1, n, ry), w, cap=cap)


def dot(center, r):
    return Point(center).buffer(r, quad_segs=24)


def ring(center, r, w):
    """Hollow circle, r = centre-line radius."""
    outer = Point(center).buffer(r + w / 2, quad_segs=32)
    inner = Point(center).buffer(r - w / 2, quad_segs=32)
    return outer.difference(inner)


def pill(center, half_w, half_h, r, w):
    """Stadium / rounded-rectangle ring: centre-line box of half-size
    (half_w, half_h) with corner radius r, stroked with width w."""
    def rr(hw, hh, rad):
        rad = max(1e-6, min(rad, hw, hh))
        pts = []
        for (cx, cy, a0) in ((hw - rad, hh - rad, 0), (-hw + rad, hh - rad, 90),
                             (-hw + rad, -hh + rad, 180), (hw - rad, -hh + rad, 270)):
            pts += arc_points((center[0] + cx, center[1] + cy), rad, a0, a0 + 90, 10)
        pts.append(pts[0])
        return Polygon(pts)
    outer = rr(half_w + w / 2, half_h + w / 2, r + w / 2)
    inner = rr(half_w - w / 2, half_h - w / 2, max(1e-3, r - w / 2))
    return outer.difference(inner)


def union(parts):
    parts = [p for p in parts if p is not None and not p.is_empty]
    if not parts:
        return Polygon()
    return unary_union(parts)


def polys(geom):
    """List of polygons (exterior + holes) of a shapely geometry."""
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    out = []
    for g in getattr(geom, "geoms", []):
        out += polys(g)
    return out


def bounds(geom):
    return geom.bounds  # (minx, miny, maxx, maxy)


def svg_path(geom, precision=1):
    """SVG path data (y flipped: SVG y goes down)."""
    def fmt(x):
        s = f"{x:.{precision}f}"
        return s.rstrip("0").rstrip(".") if "." in s else s
    d = []
    for poly in polys(geom):
        poly = orient(poly, sign=1.0)  # exterior CCW, holes CW (nonzero/evenodd agnostic)
        for ring_ in [poly.exterior] + list(poly.interiors):
            coords = list(ring_.coords)
            if len(coords) > 1 and coords[0] == coords[-1]:
                coords = coords[:-1]
            if not coords:
                continue
            d.append("M" + " L".join(f"{fmt(x)} {fmt(-y)}" for x, y in coords) + " Z")
    return " ".join(d)
