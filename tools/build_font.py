"""Build the Harshe TrueType font from the shapely designs in design.py.

Run: .venv/bin/python tools/build_font.py
Out: dist/Harshe-Regular.ttf
"""
from __future__ import annotations

import sys
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from shapely.geometry.polygon import orient

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design as D
import geometry as G

OUT = Path(__file__).resolve().parent.parent / "dist" / "Harshe-Regular.ttf"

ADVANCE = 640
UPM = 1000
ASCENT, DESCENT = 900, -300          # hhea
TYPO_ASC, TYPO_DESC = 820, -260      # OS/2

# ---------------------------------------------------------------- alphabet
# Consonants, in the traditional order of the script.
CONSONANTS = ["ʔ", "b", "ɓ", "c", "d", "ɗ", "f", "g", "gw", "gy", "h", "j",
              "k", "kw", "ky", "ƙ", "ƙw", "ƙy", "l", "m", "n", "p", "r", "ɽ",
              "s", "sh", "t", "ts", "w", "y", "ʔy", "z"]
SHORT_VOWELS = ["a", "e", "i", "o", "u"]
LONG_VOWELS = [v + v for v in SHORT_VOWELS]
TONE_NAMES = {"tone-H": "tone_H", "tone-L": "tone_L", "tone-F": "tone_F"}

CP_CONSONANTS = {c: 0xEA00 + i for i, c in enumerate(CONSONANTS)}
CP_SHORT = {v: 0xEA40 + i for i, v in enumerate(SHORT_VOWELS)}
CP_LONG = {v: 0xEA45 + i for i, v in enumerate(LONG_VOWELS)}
# Tone marks use the standard combining accents (Mn), drawn with Harshe shapes:
# acute = high, grave = low, circumflex = falling.
CP_TONES = {"tone_H": 0x0301, "tone_L": 0x0300, "tone_F": 0x0302}

PUNCT = {
    "space": 0x0020, "period": 0x002E, "comma": 0x002C, "question": 0x003F,
    "exclam": 0x0021, "colon": 0x003A, "semicolon": 0x003B, "hyphen": 0x002D,
    "parenleft": 0x0028, "parenright": 0x0029, "quotedblleft": 0x201C,
    "quotedblright": 0x201D, "quoteleft": 0x2018, "quoteright": 0x2019,
    "emdash": 0x2014, "ellipsis": 0x2026,
}


def punctuations():
    """Simple geometric punctuation, consistent with the letters."""
    sw = D.SW
    dot = G.dot((300, 100), 45)
    comma = G.union([G.dot((300, 110), 45),
                     G.seg((300, 70), (250, -90), 40)])
    per = {
        "space": G.union([]),
        "period": dot,
        "comma": comma,
        "question": G.union([G.arc((300, 300), 110, 180, -40, sw),
                             G.dot((300, 120), 45)]),
        "exclam": G.union([G.seg((300, 420), (300, 170), sw), G.dot((300, 90), 45)]),
        "colon": G.union([G.dot((300, 270), 40), G.dot((300, 90), 40)]),
        "semicolon": G.union([G.dot((300, 270), 40),
                              G.dot((300, 110), 40),
                              G.seg((300, 70), (250, -90), 36)]),
        "hyphen": G.seg((200, 210), (400, 210), sw),
        "emdash": G.seg((100, 210), (500, 210), sw),
        "parenleft": G.arc((420, 200), 300, 125, 235, sw),
        "parenright": G.arc((180, 200), 300, 55, -55, sw),
        "quotedblleft": G.union([G.seg((250, 380), (210, 280), 44),
                                 G.seg((350, 380), (310, 280), 44)]),
        "quotedblright": G.union([G.seg((210, 380), (250, 280), 44),
                                  G.seg((310, 380), (350, 280), 44)]),
        "quoteleft": G.seg((300, 380), (260, 280), 44),
        "quoteright": G.seg((300, 380), (340, 280), 44),
        "ellipsis": G.union([G.dot((180, 100), 40), G.dot((300, 100), 40),
                            G.dot((420, 100), 40)]),
    }
    return per


# ---------------------------------------------------------------- geometry -> contours
def geom_to_contours(geom, clockwise=True, min_area=1.0):
    """Return a list of contours, outer contours clockwise (TrueType)."""
    contours = []
    for poly in G.polys(geom):
        if poly.area < min_area or not poly.is_valid:
            continue
        poly = orient(poly, sign=-1.0 if clockwise else 1.0)
        for ring in [poly.exterior] + list(poly.interiors):
            pts = [(round(x), round(y)) for x, y in ring.coords]
            # drop the repeated closing point
            if len(pts) > 1 and pts[0] == pts[-1]:
                pts = pts[:-1]
            # drop consecutive duplicates
            clean = []
            for p in pts:
                if not clean or clean[-1] != p:
                    clean.append(p)
            if len(clean) >= 3:
                contours.append(clean)
    return contours


def tt_glyph(contours):
    pen = TTGlyphPen(None)
    for c in contours:
        pen.moveTo(c[0])
        for p in c[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def main():
    letters = {name: geom for name, geom in D.LETTERS.items() if "+" not in name}
    tones = {TONE_NAMES[k]: v for k, v in D.TONES.items()}
    punctuation = punctuations()

    order = [".notdef", "space"]
    order += list(tones)
    order += [f"uni{CP_CONSONANTS[c]:04X}" for c in CONSONANTS]
    order += [f"uni{CP_SHORT[v]:04X}" for v in SHORT_VOWELS]
    order += [f"uni{CP_LONG[v]:04X}" for v in LONG_VOWELS]
    order += [p for p in punctuation if p != "space"]

    shapes = {}
    shapes.update(tones)
    for c in CONSONANTS:
        shapes[f"uni{CP_CONSONANTS[c]:04X}"] = letters[c]
    for v in SHORT_VOWELS:
        shapes[f"uni{CP_SHORT[v]:04X}"] = letters[v]
    for v in LONG_VOWELS:
        shapes[f"uni{CP_LONG[v]:04X}"] = letters[v]
    shapes.update({k: v for k, v in punctuation.items() if k != "space"})
    shapes[".notdef"] = G.union([G.diamond(300, 250, 180, 280) if hasattr(G, "diamond") else G.poly(poly_pts, 60)]) if False else G.union([G.ring((300, 250), 160, 60)])

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    cmap = {}
    cmap.update({cp: f"uni{cp:04X}" for cp in list(CP_CONSONANTS.values())
                 + list(CP_SHORT.values()) + list(CP_LONG.values())})
    cmap.update({cp: name for name, cp in CP_TONES.items()})
    cmap.update({cp: name for name, cp in PUNCT.items()})
    fb.setupCharacterMap(cmap)

    glyf = {}
    hmtx = {}
    for name in order:
        if name == ".notdef":
            geom = shapes[".notdef"]
        elif name == "space":
            geom = None
        else:
            geom = shapes[name]
        contours = geom_to_contours(geom) if geom is not None else []
        glyf[name] = tt_glyph(contours)
        if name in tones.values() or name in ("tone_H", "tone_L", "tone_F"):
            adv = 0
        elif name == "space":
            adv = 600
        else:
            adv = ADVANCE
        xs = [x for c in contours for x, _ in c]
        lsb = min(xs) if xs else 0
        hmtx[name] = (adv, lsb)

    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(hmtx)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=DESCENT)
    fb.setupNameTable({
        "familyName": "Harshe",
        "styleName": "Regular",
        "uniqueFontIdentifier": "Harshe Regular; 0.1",
        "fullName": "Harshe Regular",
        "psName": "Harshe-Regular",
        "version": "Version 0.1",
        "designer": "Harshe script project",
        "designerURL": "",
        "licenseDescription": "Harshe script: open specification; font generated from tools/design.py.",
        "copyright": "Copyright 2026 Harshe script project.",
    })
    fb.setupOS2(sTypoAscender=TYPO_ASC, sTypoDescender=TYPO_DESC,
                usWinAscent=ASCENT, usWinDescent=-DESCENT,
                sxHeight=D.XH, sCapHeight=D.CAP,
                achVendID="HRSH",
                fsSelection=0b01000000,
                usFirstCharIndex=min(cmap), usLastCharIndex=max(cmap))
    fb.setupPost(isFixedPitch=1)
    fb.setupMaxp()

    font = fb.font
    # ---- GPOS: tone marks attach above the preceding vowel letter.
    bases = [f"uni{cp:04X}" for cp in list(CP_SHORT.values()) + list(CP_LONG.values())]
    fea = ["markClass [tone_H tone_L tone_F] <anchor 275 460> @TOP_MARKS;",
           "feature mark {"]
    for b in bases:
        fea.append(f"  pos base {b} <anchor 275 460> mark @TOP_MARKS;")
    fea += ["} mark;"]
    addOpenTypeFeaturesFromString(font, "\n".join(fea))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(OUT))
    print(f"wrote {OUT} ({len(order)} glyphs)")


if __name__ == "__main__":
    main()
