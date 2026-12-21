"""Emit the machine-readable keyboard layout for Harshe.

Run: .venv/bin/python tools/make_keyboard.py
Out: dist/harshe-keyboard.json
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "dist" / "harshe-keyboard.json"

BASE = {
    "w": "w", "e": "e", "r": "r", "t": "t", "y": "y", "u": "u", "i": "i",
    "o": "o", "p": "p", "a": "a", "s": "s", "d": "d", "f": "f", "g": "g",
    "h": "h", "j": "j", "k": "k", "l": "l", "c": "c", "b": "b", "n": "n",
    "m": "m", "z": "z",
}
SHIFT = {
    "w": "kw", "e": "ee", "r": "ɽ", "t": "ts", "y": "ʔy", "u": "uu", "i": "ii",
    "o": "oo", "a": "aa", "s": "sh", "d": "ɗ", "g": "gw", "h": "ʔ", "k": "ƙ",
    "b": "ɓ",
}
ALT = {
    "w": "ƙw", "y": "ƙy", "k": "ky", "g": "gy",
    "/": "tone-H", "-": "tone-L", "\\": "tone-F",
}


def layer(d):
    return {f"{k}": v for k, v in d.items()}


def main():
    layout = {"name": "Harshe", "layers": {"base": layer(BASE),
                                          "shift": layer(SHIFT),
                                          "alt": layer(ALT)}}
    keys = {}
    for name, d in layout["layers"].items():
        mod = {"base": "", "shift": "Shift+", "alt": "Alt+"}[name]
        for key, ch in d.items():
            keys[ch] = mod + key.upper() if len(key) == 1 and key.isalpha() else mod + key
    layout["mapping"] = dict(sorted(keys.items()))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, f"({len(keys)} characters)")


if __name__ == "__main__":
    main()
