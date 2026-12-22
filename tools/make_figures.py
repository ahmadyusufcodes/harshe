"""Generate the figures in docs/images from the verified 101-word Hausa list.

The list is the table in docs/research/HAUSA-PHONOLOGY-REFERENCE.md §7.2:
tone-marked Boko + phonemic IPA verified against Wiktionary's Module:ha-IPA.

Run: .venv/bin/python tools/make_figures.py
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ipa2harshe  # noqa: E402
import translit  # noqa: E402
from render_text import render  # noqa: E402

REF = ROOT / "docs" / "research" / "HAUSA-PHONOLOGY-REFERENCE.md"
IMAGES = ROOT / "docs" / "images"


def load_words():
    rows = []
    pat = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*([^|]+?)\s*\|\s*/\s*([^|]+?)\s*/")
    for line in REF.read_text(encoding="utf-8").splitlines():
        m = pat.match(line)
        if m and 1 <= int(m.group(1)) <= 101:
            rows.append({"n": int(m.group(1)), "boko": m.group(2),
                         "tone": m.group(3), "gloss": m.group(4),
                         "ipa": "/" + m.group(5) + "/"})
    return rows


def stack(lines, out, size=56, gap=0):
    with tempfile.TemporaryDirectory() as tmp:
        imgs = [Image.open(render(ln, str(Path(tmp)/"line.png"), size=size)).copy() for ln in lines]
    W = max(im.width for im in imgs)
    H = sum(im.height for im in imgs) + gap * (len(imgs) - 1)
    img = Image.new("RGB", (W, H), "white")
    y = 0
    for im in imgs:
        img.paste(im, (0, y))
        y += im.height + gap
    img.save(out)
    return out


def main():
    rows = load_words()
    golden = []
    converted = []
    for r in rows:
        h, unknown = ipa2harshe.ipa_to_harshe(r["ipa"])
        assert not unknown, (r, unknown)
        r["harshe"] = h
        golden.append(r)
        converted.append(h)
    (ROOT / "data" / "golden-101.json").write_text(
        json.dumps(golden, ensure_ascii=False, indent=1), encoding="utf-8")

    # word grid, 35 words per figure, 5 per line
    chunks = [converted[i:i + 35] for i in range(0, 70, 35)]
    for k, chunk in enumerate(chunks):
        lines = ["    ".join(chunk[i:i + 5]) for i in range(0, len(chunk), 5)]
        stack(lines, IMAGES / f"words-{k + 1}.png")

    # minimal pairs figure: same letters, one contrast
    pairs = [
        ("bàba", "ɓàba"), ("dàga", "ɗàga"), ("kà", "ƙà"), ("sá", "tsá"),
        ("ya", "ʼya"), ("ráná", "r̃áná"),
        ("bá", "bà"), ("bá", "bâ"), ("da", "dā"),
    ]
    lines = []
    for a, b in pairs:
        lines.append(translit.to_harshe(a) + "     " + translit.to_harshe(b))
    stack(lines, IMAGES / "minimal-pairs.png", size=64)
    print("figures written to", IMAGES)


if __name__ == "__main__":
    main()
