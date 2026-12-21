"""Transliteration between standard Boko (tone-marked Latin Hausa) and Harshe.

Harshe letters are encoded in the Private Use Area (see docs/SPEC.md):
  consonants U+EA00..  vowels U+EA40..  tone marks U+0300/0301/0302.

Boko input may carry tone marks (grave = low, acute = high, circumflex =
falling) and doubled vowels for length. Tone and length are always written
in Harshe.

Usage:
  python tools/translit.py "Hàusá"       # Boko -> Harshe (PUA)
  python tools/translit.py --back "..."  # Harshe -> Boko
"""
from __future__ import annotations

import sys
import unicodedata

CONSONANTS = ["ʔ", "b", "ɓ", "c", "d", "ɗ", "f", "g", "gw", "gy", "h", "j",
              "k", "kw", "ky", "ƙ", "ƙw", "ƙy", "l", "m", "n", "p", "r", "ɽ",
              "s", "sh", "t", "ts", "w", "y", "ʔy", "z"]
SHORT_VOWELS = ["a", "e", "i", "o", "u"]

CP_CONS = {c: 0xEA00 + i for i, c in enumerate(CONSONANTS)}
CP_SHORT = {v: 0xEA40 + i for i, v in enumerate(SHORT_VOWELS)}
CP_LONG = {v: 0xEA45 + i for i, v in enumerate(SHORT_VOWELS)}
CP_TONE = {"H": 0x0301, "L": 0x0300, "F": 0x0302}
TONE_MARKS = {"\u0300": "L", "\u0301": "H", "\u0302": "F"}
TONE_TO_MARK = {v: k for k, v in TONE_MARKS.items()}

# Boko spellings accepted on input (longest first).
BOKO_CONS = {
    "sh": "sh", "ts": "ts", "kw": "kw", "gw": "gw", "ƙw": "ƙw",
    "ky": "ky", "gy": "gy", "ƙy": "ƙy", "'y": "ʔy", "ʼy": "ʔy", "ƴ": "ʔy",
    "b'": "ɓ", "d'": "ɗ", "k'": "ƙ", "ɓ": "ɓ", "ɗ": "ɗ", "ƙ": "ƙ",
    "c": "c", "j": "j", "z": "z", "s": "s", "f": "f", "h": "h", "g": "g",
    "k": "k", "l": "l", "m": "m", "n": "n", "p": "p", "r": "r", "r̃": "ɽ", "ɽ": "ɽ", "ʔ": "ʔ",
    "w": "w", "y": "y", "t": "t", "d": "d", "b": "b",
    "'": "ʔ", "’": "ʔ", "ʼ": "ʔ",
}


def _tokens(text: str):
    """Split NFD Boko into ('C', c) / ('V', v) / ('T', tone) / ('O', ch).

    Harshe is unicase, so input is case-folded first.
    """
    text = unicodedata.normalize("NFD", text).lower()
    toks = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in TONE_MARKS:
            toks.append(("T", TONE_MARKS[ch]))
            i += 1
            continue
        if ch in ("\u0304", "\u02D0"):          # macron / length mark
            toks.append(("LEN", ch))
            i += 1
            continue
        if ch in SHORT_VOWELS:
            toks.append(("V", ch))
            i += 1
            continue
        for ln in (3, 2, 1):
            cand = text[i:i + ln]
            if cand in BOKO_CONS:
                toks.append(("C", BOKO_CONS[cand]))
                i += ln
                break
        else:
            toks.append(("O", ch))
            i += 1
    return toks


def _merge_length(toks):
    """Turn doubled vowels / macron / length mark into a single long vowel.

    [V a, V a] -> [VL a]; [V a, T H, V a] -> [VL a, T H];
    [V a, LEN] -> [VL a]; [V a, T H, LEN] -> [VL a, T H].
    """
    out = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t[0] == "V":
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            nxt2 = toks[i + 2] if i + 2 < len(toks) else None
            if nxt == t:                                   # aa
                out.append(("VL", t[1]))
                i += 2
                continue
            if nxt and nxt[0] == "T" and nxt2 == t:         # áa
                out.append(("VL", t[1], nxt[1]))
                i += 3
                continue
            if nxt and nxt[0] == "LEN":                     # ā
                out.append(("VL", t[1]))
                i += 2
                continue
            if nxt and nxt[0] == "T" and nxt2 and nxt2[0] == "LEN":  # ā́
                out.append(("VL", t[1], nxt[1]))
                i += 3
                continue
        out.append(t)
        i += 1
    return out


def to_harshe(text: str) -> str:
    """Boko (optionally tone-marked) -> Harshe PUA string."""
    toks = _tokens(text)
    merged = _merge_length(toks)
    out = []
    for t in merged:
        if t[0] == "C":
            out.append(chr(CP_CONS[t[1]]))
        elif t[0] == "V":
            out.append(chr(CP_SHORT[t[1]]))
        elif t[0] == "VL":
            out.append(chr(CP_LONG[t[1]]))
            if len(t) > 2:
                out.append(chr(CP_TONE[t[2]]))
        elif t[0] == "T":
            out.append(chr(CP_TONE[t[1]]))
        else:
            out.append(t[1])
    return "".join(out)


def from_harshe(text: str) -> str:
    """Harshe PUA string -> Boko (tone marks on the first vowel of a long pair)."""
    inv_cons = {v: k for k, v in CP_CONS.items()}
    inv_short = {v: k for k, v in CP_SHORT.items()}
    inv_long = {v: k for k, v in CP_LONG.items()}
    inv_tone = {v: k for k, v in CP_TONE.items()}
    chars = list(unicodedata.normalize("NFD", text))
    out = []
    i = 0
    while i < len(chars):
        ch = chars[i]
        cp = ord(ch)
        tone = ""
        if i + 1 < len(chars) and ord(chars[i + 1]) in inv_tone:
            tone = TONE_TO_MARK[inv_tone[ord(chars[i + 1])]]
        if cp in inv_cons:
            c = inv_cons[cp]
            out.append("'y" if c == "ʔy" else ("'" if c == "ʔ" else c))
        elif cp in inv_short:
            out.append(inv_short[cp] + tone)
        elif cp in inv_long:
            v = inv_long[cp]
            out.append(v + tone + v)
        elif cp in inv_tone:
            out.append(ch)  # orphan tone mark
        else:
            out.append(ch)
        i += 2 if tone else 1
    return unicodedata.normalize("NFC", "".join(out))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--back":
        print(from_harshe(sys.argv[2]))
    elif len(sys.argv) > 1:
        print(to_harshe(sys.argv[1]))
    else:
        print(to_harshe(sys.stdin.read()))
