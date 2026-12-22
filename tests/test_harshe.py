"""Tests for the Harshe script: encoding completeness, unambiguity, the font.

Run: .venv/bin/python -m pytest tests -q
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import ipa2harshe  # noqa: E402
import translit  # noqa: E402

KAIKKI = ROOT / "data" / "kaikki-hausa.jsonl"
FONT = ROOT / "dist" / "Harshe-Regular.ttf"


def kaikki_entries():
    if not KAIKKI.exists():
        pytest.skip("kaikki data not downloaded")
    return [json.loads(line) for line in open(KAIKKI, encoding="utf-8")]


def phonemic_ipa(entries):
    for e in entries:
        for s in e.get("sounds", []):
            ipa = s.get("ipa", "")
            if ipa.startswith("/"):
                yield e.get("word"), ipa


# ------------------------------------------------------------------ encoding
def test_every_letter_has_a_unique_codepoint():
    from translit import CP_CONS, CP_SHORT, CP_LONG
    cps = list(CP_CONS.values()) + list(CP_SHORT.values()) + list(CP_LONG.values())
    assert len(cps) == len(set(cps))


def test_tone_marks_are_distinct():
    assert len(set(translit.CP_TONE.values())) == 3


def test_ipa_coverage():
    """Every phonemic IPA segment in the Wiktionary Hausa data maps to Harshe."""
    entries = kaikki_entries()
    unknown = {}
    for word, ipa in phonemic_ipa(entries):
        _, unk = ipa2harshe.ipa_to_harshe(ipa)
        for u in unk:
            unknown.setdefault(u, []).append((word, ipa))
    assert not unknown


def test_ipa_lengths_affricates_and_spacing():
    text, unknown = ipa2harshe.ipa_to_harshe("/(d)ʒáː (t)sʼà/")
    assert not unknown
    assert text == translit.to_harshe("jáa tsà")


def test_every_letter_is_attested():
    """Every consonant the script defines occurs in the data (or is explained)."""
    entries = kaikki_entries()
    inv = {v: k for k, v in translit.CP_CONS.items()}
    used = set()
    for _, ipa in phonemic_ipa(entries):
        text, _ = ipa2harshe.ipa_to_harshe(ipa)
        for ch in text:
            if ord(ch) in inv:
                used.add(inv[ord(ch)])
    # letters in the alphabet that the ~2,000-word Wiktionary sample happens
    # not to contain, with an example word each
    rare = {"p": "pila", "ʔy": "'ya", "ɽ": "r̃ana", "gy": "gyada",
            "ƙy": "ƙyama"}
    missing = set(translit.CP_CONS) - used - set(rare)
    assert not missing, missing


GOLDEN = ROOT / "data" / "golden-101.json"


def test_golden_word_list():
    """101 verified Hausa words (tone-marked Boko + phonemic IPA) convert to
    exactly the recorded Harshe spellings."""
    if not GOLDEN.exists():
        pytest.skip("run tools/make_figures.py first")
    import json as _json
    rows = _json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert len(rows) == 101
    for row in rows:
        h, unknown = ipa2harshe.ipa_to_harshe(row["ipa"])
        assert not unknown, row
        assert h == row["harshe"], row


# ------------------------------------------------------------------ unambiguity
def test_boko_roundtrip():
    """Tone-marked Boko -> Harshe -> Boko is the identity (modulo NFC/NFD)."""
    entries = kaikki_entries()
    checked = 0
    for e in entries:
        head = None
        for form in e.get("forms", []):
            if "canonical" in form.get("tags", []):
                head = form["form"]
        if not head or any(c in head for c in "()[]/,;"):
            continue
        if not all(c.isalpha() or c in " 'ɓɗƙƴ" or unicodedata.combining(c) for c in head):
            continue
        back = translit.from_harshe(translit.to_harshe(head))
        # Boko -> Harshe -> Boko -> Harshe is stable: no information is lost
        # (macrons are canonicalised to doubled vowels, uppercase is folded)
        assert translit.to_harshe(back) == translit.to_harshe(head), head
        checked += 1
    assert checked > 100


def test_no_two_words_collapse():
    """Distinct headwords must never produce the same Harshe spelling."""
    entries = kaikki_entries()
    seen = {}
    for e in entries:
        for form in e.get("forms", []):
            if "canonical" not in form.get("tags", []):
                continue
            head = form["form"]
            if any(c in head for c in "()[]/,;"):
                continue
            h = translit.to_harshe(head)
            # canonical spelling of this word (ƴ = 'y, macron = doubled vowel...)
            canon = unicodedata.normalize("NFC", translit.from_harshe(h)).casefold()
            if h in seen and seen[h][1] != canon:
                pytest.fail(f"{seen[h][0]!r} and {head!r} both -> {h!r}")
            seen[h] = (head, canon)


MINIMAL_PAIRS = [
    # (word A, word B, contrast that must be visible)
    ("bàba", "ɓàba", "b vs ɓ"),
    ("dàga", "ɗàga", "d vs ɗ"),
    ("kà", "ƙà", "k vs ƙ"),
    ("sá", "tsá", "s vs ts"),
    ("ya", "'ya", "y vs ʼy"),
    ("ráná", "ɽáná", "r vs ɽ"),
    ("bá", "bà", "high vs low tone"),
    ("bá", "bâ", "high vs falling tone"),
    ("da", "daa", "short vs long vowel"),
    ("sha", "sa", "sh vs s"),
    ("za", "ja", "z vs j"),
    ("ta", "ca", "t vs c"),
    ("ka", "kwa", "k vs kw"),
    ("ka", "kya", "k vs ky"),
    ("ga", "gwa", "g vs gw"),
    ("ga", "gya", "g vs gy"),
    ("ƙa", "ƙwa", "ƙ vs ƙw"),
]


@pytest.mark.parametrize("a,b,contrast", MINIMAL_PAIRS)
def test_minimal_pair(a, b, contrast):
    assert translit.to_harshe(a) != translit.to_harshe(b), contrast


def test_tone_is_mandatory():
    """Dropping tone is what the script is designed to prevent: the same
    letters with different tones must differ only by the tone mark."""
    a, b = translit.to_harshe("bá"), translit.to_harshe("bà")
    assert a[:-1] == b[:-1]
    assert a[-1] != b[-1]


# ------------------------------------------------------------------ font
def test_font_exists():
    assert FONT.exists(), "run tools/build_font.py first"


def test_font_has_every_letter():
    font = TTFont(str(FONT))
    cmap = font.getBestCmap()
    for cp in (list(translit.CP_CONS.values()) + list(translit.CP_SHORT.values())
               + list(translit.CP_LONG.values()) + list(translit.CP_TONE.values())):
        assert cp in cmap, hex(cp)


def test_font_glyphs_are_filled():
    font = TTFont(str(FONT))
    glyf = font["glyf"]
    empty = [g for g in font.getGlyphOrder()
             if g != "space" and not glyf[g].numberOfContours]
    assert not empty


def test_font_has_mark_positioning():
    font = TTFont(str(FONT))
    assert "GPOS" in font and "GDEF" in font
