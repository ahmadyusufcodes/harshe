"""Render Harshe text to PNG the way a text engine would: shape with
HarfBuzz (so GPOS mark placement applies), then draw the glyph outlines.

Usage:
  python tools/render_text.py "Harshe text (Boko)" out.png [--size 64] [--boko]

Without --boko the argument is treated as a Harshe PUA string; with --boko
it is transliterated first.
"""
from __future__ import annotations

import sys
from pathlib import Path

import uharfbuzz as hb
from PIL import Image, ImageDraw
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen

sys.path.insert(0, str(Path(__file__).resolve().parent))
import translit

FONT = Path(__file__).resolve().parent.parent / "dist" / "Harshe-Regular.ttf"


class PolyPen(BasePen):
    """Flatten glyph outlines to closed polylines."""

    def __init__(self, glyphSet):
        super().__init__(glyphSet)
        self.contours = []
        self.cur = []

    def _moveTo(self, pt):
        self.cur = [pt]

    def _lineTo(self, pt):
        self.cur.append(pt)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, 13):
            t = i / 12
            mt = 1 - t
            self.cur.append((mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0],
                             mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, 9):
            t = i / 8
            mt = 1 - t
            self.cur.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                             mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))

    def _closePath(self):
        if len(self.cur) > 2:
            self.contours.append(self.cur)
        self.cur = []

    def _endPath(self):
        self._closePath()


def glyph_contours(ttfont, glyph_order, gid):
    name = glyph_order[gid]
    glyph = ttfont["glyf"][name]
    pen = PolyPen(ttfont.getGlyphSet())
    glyph.draw(pen, ttfont["glyf"])
    return pen.contours


def render(text: str, out: str, size: int = 64, margin: int = 20, colour=(20, 20, 20)):
    data = FONT.read_bytes()
    face = hb.Face(data)
    font = hb.Font(face)
    upem = face.upem
    font.scale = (upem, upem)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"mark": True, "kern": True})
    infos, positions = buf.glyph_infos, buf.glyph_positions

    ttfont = TTFont(str(FONT))
    glyph_order = ttfont.getGlyphOrder()

    scale = size / upem
    x = margin
    y = int((900) * scale) + margin
    width = margin * 2 + int(sum(p.x_advance for p in positions) * scale)
    height = margin * 2 + int(1200 * scale)
    img = Image.new("RGB", (max(width, 1), max(height, 1)), "white")
    d = ImageDraw.Draw(img)

    for info, pos in zip(infos, positions):
        contours = glyph_contours(ttfont, glyph_order, info.codepoint)
        ox = x + pos.x_offset * scale
        oy = y - pos.y_offset * scale
        exteriors, holes = [], []
        for c in contours:
            poly = [(ox + px * scale, oy - py * scale) for px, py in c]
            # TrueType: outer contours clockwise in y-up = counter-clockwise in y-down.
            area = sum((poly[i][0] * poly[(i + 1) % len(poly)][1]
                        - poly[(i + 1) % len(poly)][0] * poly[i][1])
                       for i in range(len(poly))) / 2
            (exteriors if area > 0 else holes).append(poly)
        for poly in exteriors:
            d.polygon(poly, fill=colour)
        for poly in holes:
            d.polygon(poly, fill="white")
        x += pos.x_advance * scale

    img.save(out)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    size = 64
    if "--size" in args:
        k = args.index("--size")
        size = int(args[k + 1])
        del args[k:k + 2]
    boko = False
    if "--boko" in args:
        args.remove("--boko")
        boko = True
    text, out = args[0], args[1]
    if boko:
        text = translit.to_harshe(text)
    print(render(text, out, size=size))
