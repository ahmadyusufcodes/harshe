"""Letter designs for the new Hausa script (working name: Harshe).

Shapes are shapely geometries in font units (1000/em, y up).
Cell: 600 units wide. Base letters live in x [100, 450].
The right margin x [470, 560] is the MARK COLUMN for secondary articulations.
Baseline y=0, x-height 420, ascender 820, descender -260.

Design principles:
- Monoline strokes, one stroke width (72).
- Vowels are simple centred shapes; consonants are built around a spine,
  a closed motif or an appendage.
- Secondary articulations are compositional marks in the mark column:
  glottalisation (hook), ejectivity (wedge), labialisation (ring),
  palatalisation (diagonal), rhotic flap (wave).
"""
from __future__ import annotations

import geometry as G

SW = 80            # stroke width
CELL = 600
XH = 420
CAP = 700
ASC = 820
DESC = -260
MARK_X = 505      # centre of the mark column
RIGHT = 450       # rightmost extent of a base letter (centre-line)
MID = 210         # vertical middle of x-height

# ---------------------------------------------------------------- helpers
def stem(x, y0, y1):
    return G.seg((x, y0), (x, y1), SW)


def bar(x0, x1, y):
    return G.seg((x0, y), (x1, y), SW)


def line(p, q):
    return G.seg(p, q, SW)


def poly(*pts, closed=True):
    pts = list(pts) + ([pts[0]] if closed else [])
    return G.stroke(pts, SW)


def loop(cx, cy, r):
    return G.ring((cx, cy), r, SW)


def arc(cx, cy, r, a0, a1, ry=None):
    return G.arc((cx, cy), r, a0, a1, SW, ry=ry)


def diamond(cx, cy, rx, ry):
    return poly((cx, cy + ry), (cx + rx, cy), (cx, cy - ry), (cx - rx, cy))


# ---------------------------------------------------------------- marks
def mark_hook(y=MID):
    x = MARK_X
    return G.stroke([(x + 40, y + 40), (x - 40, y + 40), (x - 40, y - 40)], 34)


def mark_wedge(y=MID):
    x = MARK_X
    return G.stroke([(x - 46, y - 40), (x + 46, y - 40), (x, y + 48),
                     (x - 46, y - 40)], 28)


def mark_ring(y=MID):
    return G.ring((MARK_X, y), 34, 22)


def mark_diag(y=MID):
    x = MARK_X
    return G.seg((x - 34, y - 40), (x + 34, y + 40), 30)


def mark_wave(y=MID):
    x = MARK_X
    pts = [(x - 34, y), (x - 17, y + 22), (x, y), (x + 17, y - 22), (x + 34, y)]
    return G.stroke(pts, 24)


def marked(base, *marks):
    return G.union([base, *marks])


# ---------------------------------------------------------------- vowels
VOWELS = {}
VOWELS["a"] = G.union([line((150, 0), (275, XH)), line((275, XH), (400, 0)),
                      bar(200, 350, MID)])
VOWELS["e"] = G.union([arc(275, 300, 110, 20, 270), arc(275, 120, 110, 270, 160)])
VOWELS["i"] = stem(275, 0, XH)
VOWELS["o"] = diamond(275, MID, 125, MID)
VOWELS["u"] = G.union([stem(150, XH, 100), stem(400, XH, 100),
                      G.arc((275, 100), 125, 180, 360, SW, ry=100)])

LENGTH_MARK = G.union([bar(450, 545, 170), bar(450, 545, 250)])
for _v in list(VOWELS):
    VOWELS[_v + _v] = G.union([VOWELS[_v], LENGTH_MARK])

# ---------------------------------------------------------------- tone marks
# Combining, zero advance; above x-height, centred on the vowel.
TONE_Y = 540
TONES = {
    "tone-H": G.seg((225, TONE_Y - 35), (325, TONE_Y + 35), 64),   # rising
    "tone-L": bar(225, 325, TONE_Y),                                # level
    "tone-F": G.seg((225, TONE_Y + 35), (325, TONE_Y - 35), 64),   # falling
}

# ---------------------------------------------------------------- consonants
C = {}

# --- stops
C["b"] = poly((150, 0), (150, XH), (400, XH), (400, 140), (275, 140), (275, 0))
C["d"] = G.union([stem(400, 0, ASC), diamond(255, MID, 105, 140)])
C["t"] = G.union([stem(275, 0, CAP), bar(150, 400, XH)])
C["k"] = G.union([stem(150, 0, ASC), poly((400, XH), (150, MID), (400, 0), closed=False)])
C["g"] = G.union([diamond(275, MID, 125, MID), stem(400, MID, -160),
                  G.arc((365, -160), 35, 0, -180, SW)])
C["p"] = G.union([stem(150, DESC, MID), loop(290, MID, 120)])

# --- fricatives
C["s"] = G.union([arc(260, 300, 120, 0, 180), line((140, 300), (210, 120)),
                  arc(340, 120, 120, 180, 360)])
C["z"] = G.union([bar(140, 400, XH), line((400, XH), (140, 0)), bar(140, 400, 0)])
C["f"] = G.union([stem(150, 0, ASC), bar(150, 400, XH), bar(150, 400, 140)])
C["h"] = G.union([stem(150, 0, ASC), G.arc((275, 280), 125, 180, 0, SW)])

# --- nasals
C["m"] = G.union([stem(120, 0, 260), G.arc((190, 260), 70, 180, 0, SW),
                  stem(260, 0, 260), G.arc((330, 260), 70, 180, 0, SW),
                  stem(400, 0, 260)])
C["n"] = G.union([stem(130, 0, 290), G.arc((270, 290), 140, 180, 0, SW),
                  stem(410, 0, 290)])

# --- liquids
C["l"] = poly((275, ASC), (150, ASC), (150, 0))
C["r"] = G.union([stem(170, 0, 300), G.arc((300, 300), 130, 180, 0, SW)])

# --- glides
C["w"] = poly((130, XH), (190, 0), (255, 300), (320, 0), (380, XH), closed=False)
C["y"] = G.union([poly((150, XH), (275, 0), (400, XH), closed=False),
                  stem(275, 0, DESC)])

# --- glottals
C["ʔ"] = G.union([stem(275, XH, 240), G.arc((275, 165), 100, 90, -30, SW)])

# --- marked letters
C["ɓ"] = marked(C["b"], mark_hook(430))
C["ɗ"] = marked(C["d"], mark_hook(430))
C["ƙ"] = marked(C["k"], mark_wedge(300))
C["kw"] = marked(C["k"], mark_ring(300))
C["gw"] = marked(C["g"], mark_ring(300))
C["ƙw"] = marked(C["k"], mark_wedge(380), mark_ring(220))
C["ky"] = marked(C["k"], mark_diag(300))
C["gy"] = marked(C["g"], mark_diag(300))
C["ƙy"] = marked(C["k"], mark_wedge(390), mark_diag(220))
C["ts"] = marked(C["s"], mark_wedge(300))
C["sh"] = marked(C["s"], mark_diag(300))
C["j"] = marked(C["z"], mark_diag(300))
C["c"] = G.union([stem(150, 0, XH), bar(150, 400, XH), bar(150, 400, 0)])
C["ʔy"] = marked(C["y"], mark_hook(300))
C["ɽ"] = marked(C["r"], mark_wave(300))

LETTERS = {**VOWELS, **C}

# vowel + tone combinations, for the preview
for _v in "aeiou":
    for _t, _g in TONES.items():
        LETTERS[f"{_v}+{_t[-1]}"] = G.union([VOWELS[_v], _g])

SAMPLES = []
