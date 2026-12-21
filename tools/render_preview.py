"""Render glyphs to a PNG sheet (PIL) for quick visual review.

Each row: one variant of the design - letters, then marks at the base
position, then a few sample syllables.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as G
from PIL import Image, ImageDraw
from shapely.affinity import translate, scale

from design import LETTERS


def draw_geom(draw: ImageDraw.ImageDraw, geom, ox: float, oy: float, s: float, fill=0):
    exteriors, holes = [], []
    for poly in G.polys(geom):
        exteriors.append(poly.exterior)
        holes.extend(poly.interiors)
    for ring, colour in [(r, fill) for r in exteriors] + [(r, 255) for r in holes]:
        pts = [(ox + x * s, oy - y * s) for x, y in ring.coords]
        if len(pts) > 2:
            draw.polygon(pts, fill=colour)


def main(out="preview.png", scale_px=0.12):
    letters = list(LETTERS.items())
    ncols = 13
    rows = (len(letters) + ncols - 1) // ncols
    W = 600 * scale_px
    cell_w, cell_h = 1100 * scale_px, 1400 * scale_px
    img = Image.new("L", (int(ncols * cell_w) + 20, int(rows * cell_h) + 20), 255)
    d = ImageDraw.Draw(img)
    for i, (name, geom) in enumerate(letters):
        r, c = divmod(i, ncols)
        ox = 20 + c * cell_w + 150 * scale_px
        oy = 20 + (r + 1) * cell_h - 150 * scale_px
        draw_geom(d, geom, ox, oy, scale_px)
        d.text((20 + c * cell_w, 20 + r * cell_h), f"{name}", fill=128)
    img.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
