"""Tests for the plain-Boko -> Harshe retranscription pipeline.

Covers the Kaikki+overrides lexicon (`tools/lexicon.py`) and the
retranscription CLI (`tools/boko2harshe.py`).
"""
from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import boko2harshe  # noqa: E402
import lexicon  # noqa: E402
import translit  # noqa: E402


@pytest.fixture(scope="module")
def lex() -> lexicon.Lexicon:
    return lexicon.Lexicon.load_or_build()


# ---------------------------------------------------------------- lexicon
def test_lexicon_builds_with_overrides(lex):
    assert lex.meta.get("entry_count", 0) > 2000
    assert lex.meta.get("override_stems", 0) > 50


def test_override_wins_over_kaikki(lex):
    # "sannu" is in Kaikki; make sure overrides (when present) still take
    # precedence. "da" and "ina" are override-only and must resolve.
    da = lex.best("da")
    assert da is not None
    assert da["source"] == "override"
    ina = lex.best("ina")
    assert ina is not None
    assert ina["source"] == "override"


def test_homograph_candidates_surface(lex):
    # sannu = hello (sàn.nú) vs sannu = carefulness/slowness (sán.nù)
    cands = lex.lookup("sannu")
    harshe_forms = {c["harshe"] for c in cands}
    assert len(harshe_forms) >= 2


def test_best_prefers_ipa_over_canonical(lex):
    # Pick a stem Kaikki has both IPA and canonical for; the IPA form wins.
    stem_with_ipa = next((s for s, c in lex.stems.items()
                          if any(x["source"] == "ipa" for x in c)
                          and any(x["source"] == "canonical" for x in c)), None)
    if not stem_with_ipa:
        pytest.skip("no stem with both ipa and canonical in corpus")
    assert lex.best(stem_with_ipa)["source"] == "ipa"


# ---------------------------------------------------------------- token-level
def test_unknown_word_falls_back_without_inventing_tone(lex):
    # "xyzxyz" is not Hausa; the fallback must not add tone marks.
    result = boko2harshe.transliterate_token("xyzxyz", lex)
    assert result.tag == "fallback"
    for ch in result.harshe:
        assert ch not in {"̀", "́", "̂"}


def test_known_word_gets_dict_tag(lex):
    result = boko2harshe.transliterate_token("ruwa", lex)
    assert result.tag.startswith("dict-")
    assert result.confidence >= 0.75


def test_user_marked_input_is_trusted(lex):
    # If the writer already supplied tone (grave/acute), we trust them.
    result = boko2harshe.transliterate_token("bàabá", lex)
    assert result.tag == "user-marked"
    assert result.confidence >= 0.9


def test_doubled_vowel_counts_as_marked(lex):
    result = boko2harshe.transliterate_token("ruuwa", lex)
    assert result.tag == "user-marked"


# ---------------------------------------------------------------- sentence-level
def test_sentence_confidence_weights_content_words(lex):
    harshe, results = boko2harshe.transliterate_text(
        "Sannu da zuwa Birnin Sokoto.", lex)
    conf = boko2harshe.sentence_confidence(results)
    assert conf >= 0.75
    # Punctuation and whitespace must not reduce confidence.
    word_only = [r.confidence for r in results if r.tag != "passthrough"]
    assert abs(conf - round(sum(word_only) / len(word_only), 3)) < 0.01


def test_output_round_trips_to_boko(lex):
    text = "Zan je asibiti da safe."
    harshe, _ = boko2harshe.transliterate_text(text, lex)
    back = translit.from_harshe(harshe)
    # The round-trip adds tone marks (e.g. "safe" -> "sáafé") and doubles
    # long vowels, so we strip marks before checking and collapse doubled
    # vowels to one so word stems are comparable.
    import re as _re
    folded = unicodedata.normalize("NFKD", back.lower()).encode(
        "ascii", "ignore").decode()
    folded = _re.sub(r"([aeiou])\1+", r"\1", folded)
    for word in ("zan", "je", "da", "safe"):
        assert word in folded, f"missing {word!r} in {folded!r}"


def test_passthrough_tokens_unchanged(lex):
    _, results = boko2harshe.transliterate_text("Ina? 1234, abc.", lex)
    passed = [r for r in results if r.tag == "passthrough"]
    assert any(r.source == "? " for r in passed) or any("?" in r.source for r in passed)
    assert any("1234" in r.source for r in passed)


# ---------------------------------------------------------------- UI report
def test_report_has_tokens_alternates_and_latin(lex):
    report = boko2harshe.transliterate_report("Sannu da zuwa.", lex)
    assert report["boko"] == "Sannu da zuwa."
    assert report["harshe"] == "".join(t["harshe"] for t in report["tokens"])
    assert report["confidence"] == 0.917
    words = [t for t in report["tokens"] if t["tag"] != "passthrough"]
    assert [t["source"] for t in words] == ["Sannu", "da", "zuwa"]
    sannu = words[0]
    assert sannu["latin"] == "sànnú"
    assert sannu["confidence"] == 0.75
    assert sannu["gloss"] == "hello"
    assert any(a["latin"] == "sánnù" and a["gloss"] for a in sannu["alternates"])
    assert words[1]["tag"] == "dict-override"
    assert words[1]["confidence"] == 1.0


def test_report_marks_fallback_tokens(lex):
    report = boko2harshe.transliterate_report("xyzxyz", lex)
    token = next(t for t in report["tokens"] if t["tag"] == "fallback")
    assert token["confidence"] == 0.35
    assert token["alternates"] == []
    assert token["harshe"] == report["harshe"]
    assert token["latin"] == "xyzxyz"


# ---------------------------------------------------------------- corpus pipeline
def test_fleurs_coverage_above_baseline(lex):
    """Stats-mode coverage of the Suda training corpus must stay above 40%."""
    corpus = ROOT.parent / "data" / "processed" / "kano_base" / "metadata.csv"
    if not corpus.exists():
        pytest.skip("Suda FLEURS corpus not present on this machine")
    covered = fallbacks = total_words = 0
    for _, text in boko2harshe._iter_lines(corpus, None):
        _, results = boko2harshe.transliterate_text(text, lex)
        for r in results:
            if r.tag == "passthrough":
                continue
            total_words += 1
            if r.tag.startswith("dict-") or r.tag == "user-marked":
                covered += 1
            elif r.tag == "fallback":
                fallbacks += 1
    assert total_words > 0
    assert covered / total_words >= 0.40, (
        f"FLEURS coverage regressed: {covered/total_words:.3f}")
    # The fallback count should stay close to the covered count; a jump much
    # larger than 1.5x means the override list has regressed badly.
    assert fallbacks <= covered * 1.5, (
        f"fallback count {fallbacks} exceeds 1.5x covered {covered}")
