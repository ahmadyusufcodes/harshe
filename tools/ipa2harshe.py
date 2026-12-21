"""Convert phonemic Hausa IPA (Wiktionary style) to Harshe PUA text.

Segments are matched longest-first. Vowel length (ː) and tone marks
(grave/acute/circumflex) are folded into the Harshe vowel letters/marks.

Usage:
  python tools/ipa2harshe.py "/ʔà.bà.dâː/"      # prints PUA text
  python tools/ipa2harshe.py --check data/kaikki-hausa.jsonl   # coverage report
"""
from __future__ import annotations

import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from translit import CP_CONS, CP_SHORT, CP_LONG, CP_TONE, SHORT_VOWELS

# IPA segment -> Harshe letter name.
# The two rhotics: the plain letter is the retroflex flap /ɽ/ (Boko r) and the
# wave-marked letter is the trill /r/ (Boko r̃). Wiktionary's IPA uses r/ɽ
# inconsistently, so we follow the phonetic values.
IPA_CONS = {
    "t͡ʃ": "c", "tʃ": "c", "d͡ʒ": "j", "dʒ": "j", "ʒ": "j",
    "ʃ": "sh", "sʼ": "ts", "t͡sʼ": "ts", "kʼ": "ƙ", "kʷʼ": "ƙw",
    "kʷ": "kw", "ɡʷ": "gw", "ɡ": "g", "g": "g",
    "ʔj": "ʔy", "j̰": "ʔy", "ʔ": "ʔ", "j": "y", "c": "ky",
    "ɽ": "r", "r": "ɽ", "ɓ": "ɓ", "ɗ": "ɗ",
    "b": "b", "d": "d", "f": "f", "h": "h", "k": "k", "l": "l", "m": "m",
    "n": "n", "p": "p", "s": "s", "t": "t", "w": "w", "z": "z",
}
TONE = {"\u0300": "L", "\u0301": "H", "\u0302": "F"}


def ipa_to_harshe(ipa: str) -> tuple[str, list[str]]:
    """Return (harshe_text, unknown_segments)."""
    s = unicodedata.normalize("NFD", ipa.strip().strip("/[]"))
    out: list[str] = []
    unknown: list[str] = []
    i = 0
    pending_tone = None
    while i < len(s):
        ch = s[i]
        if ch in TONE:
            pending_tone = TONE[ch]
            if out:
                out.append(chr(CP_TONE[pending_tone]))
                pending_tone = None
            i += 1
            continue
        if ch == "ː":
            # lengthen the previous vowel
            if out and out[-1] in [chr(c) for c in CP_SHORT.values()]:
                prev = out.pop()
                short = {v: k for k, v in CP_SHORT.items()}[ord(prev)]
                out.append(chr(CP_LONG[short]))
            i += 1
            continue
        if ch in SHORT_VOWELS:
            out.append(chr(CP_SHORT[ch]))
            i += 1
            continue
        if ch in ".-() ":
            i += 1
            continue
        for ln in (3, 2, 1):
            seg = s[i:i + ln]
            if seg in IPA_CONS:
                out.append(chr(CP_CONS[IPA_CONS[seg]]))
                i += ln
                break
        else:
            unknown.append(ch)
            i += 1
    return "".join(out), unknown


def check(path: str):
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    unknowns = Counter()
    n = 0
    for r in recs:
        for snd in r.get("sounds", []):
            ipa = snd.get("ipa", "")
            if ipa.startswith("/"):
                n += 1
                _, unk = ipa_to_harshe(ipa)
                unknowns.update(unk)
    print(f"{n} phonemic transcriptions checked")
    print("unmapped segments:", unknowns.most_common())


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        check(sys.argv[2])
    else:
        text, unknown = ipa_to_harshe(sys.argv[1])
        print(" ".join(f"U+{ord(c):04X}" for c in text))
        if unknown:
            print("unknown:", unknown)
