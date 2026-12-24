"""Tests for the pure-Python Lab coverage module and the sentence corpus."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import coverage as cov  # noqa: E402
import translit  # noqa: E402

SENTENCES = ROOT / "data" / "sentences-ha.jsonl"


# ---------------------------------------------------------------- iterators
def test_iter_phonemes_tags_consonants_and_vowel_length():
    text = translit.to_harshe("baaba")  # /b/ /aː/ /b/ /a/  (long then short)
    segs = list(cov.iter_phonemes(text))
    assert segs.count("C:b") == 2
    assert "V:aː" in segs
    assert "V:a" in segs


def test_iter_tones_names_tone_marks_correctly():
    text = translit.to_harshe("bàabá")
    tones = list(cov.iter_tones(text))
    assert tones.count("L") >= 1
    assert tones.count("H") >= 1


# ---------------------------------------------------------------- coverage shape
def _make_prompts(texts: dict[str, str]) -> dict:
    """Helper: build a dict shaped like Lab.prompts for testing."""
    return {k: {"id": k, "text": v, "label": v, "kind": "T", "gloss": "", "ipa": ""}
            for k, v in texts.items()}


def test_coverage_counts_target_and_approved_match():
    text = translit.to_harshe("sànnú")
    prompts = _make_prompts({"p1": text})
    take_id = 100
    state = {
        "takes": [{
            "id": take_id, "prompt": "p1", "speaker": "A",
            "dialect": "Kano", "stats": {"seconds": 1.23},
            "created": "2026-12-24",
        }],
        "reviews": {"p1": {"approved": take_id, "text": text, "holdout": False,
                            "rating": "Perfect", "issues": [], "notes": ""}},
    }
    result = cov.coverage(prompts, state)
    assert result["totals"]["approved"] == 1
    assert result["totals"]["takes"] == 1
    # The prompt text has /s/, /n/, two vowels, and two tones.
    targets = {r["label"]: r for r in result["segments"]}
    assert targets["C:s"]["target"] == 1 and targets["C:s"]["approved"] == 1
    assert targets["C:n"]["target"] == 2 and targets["C:n"]["approved"] == 2
    tones = {r["label"]: r for r in result["tones"]}
    assert tones.get("L", {}).get("approved", 0) >= 1
    assert tones.get("H", {}).get("approved", 0) >= 1
    assert result["dialects"][0]["name"] == "Kano"
    assert result["dialects"][0]["approved"] == 1


def test_coverage_counts_unapproved_takes_separately():
    text = translit.to_harshe("gídáa")
    prompts = _make_prompts({"p1": text})
    state = {
        "takes": [
            {"id": 1, "prompt": "p1", "speaker": "B", "dialect": "Sokoto",
             "stats": {"seconds": 0.8}, "created": "x"},
            {"id": 2, "prompt": "p1", "speaker": "B", "dialect": "Sokoto",
             "stats": {"seconds": 0.9}, "created": "y"},
        ],
        "reviews": {},
    }
    result = cov.coverage(prompts, state)
    assert result["totals"]["takes"] == 2
    assert result["totals"]["approved"] == 0
    seg = {r["label"]: r for r in result["segments"]}
    assert seg["C:g"]["takes"] == 2
    assert seg["C:g"]["approved"] == 0


def test_coverage_handles_empty_state():
    prompts = _make_prompts({"p1": translit.to_harshe("ruwa")})
    result = cov.coverage(prompts, {"takes": [], "reviews": {}})
    assert result["totals"]["approved"] == 0
    assert result["totals"]["takes"] == 0
    assert result["dialects"] == []
    # Target counts are still populated from the catalogue.
    assert any(r["target"] > 0 for r in result["segments"])


# ---------------------------------------------------------------- sentence corpus
@pytest.mark.skipif(not SENTENCES.exists(), reason="run make_sentences first")
def test_sentence_corpus_shape():
    lines = SENTENCES.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(l) for l in lines if l.strip()]
    assert len(rows) >= 100
    required = {"id", "boko", "harshe", "confidence", "source"}
    for row in rows:
        assert required <= set(row), row
    assert all(0.0 <= r["confidence"] <= 1.0 for r in rows)


@pytest.mark.skipif(not SENTENCES.exists(), reason="run make_sentences first")
def test_sentence_corpus_round_trips():
    """Every Harshe sentence must round-trip through from_harshe without raising."""
    for line in SENTENCES.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        back = translit.from_harshe(row["harshe"])
        assert isinstance(back, str) and back
