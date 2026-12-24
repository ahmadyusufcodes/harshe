"""Tests for the HausaDictionary.com fetch/parse pipeline (tools/hausadict.py)."""
from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import boko2harshe  # noqa: E402
import hausadict  # noqa: E402
import lexicon  # noqa: E402
import translit  # noqa: E402


# ---------------------------------------------------------------- parsing
SAMPLE_NOUN = """\
===Pronunciation===
* [[:Category:Forvo|Hausa pronunciation]] of [[abinci]] <html><audio controls></audio></html>

== Noun ==
{{suna|abinci|none}}
{{noun|food}}
àbinci <abbr title="masculine gender">''m''</abbr>[[Category:Masculine gender Hausa nouns]] [[Category:Foods]]
[[File:--abinci--.jpeg|thumbnail|[[abinci]] <> [[food]]]]
# [[food]], [[edible]], [[provision]]. ''See [[:Category:Foods]] for more.''
#:'''''Abinci''' 7 da za su taimaka <> 7 '''foods''' that helps you lose weight.''

[[Category:Hausa lemmas]]

==Sources==
* Hausa recording: [https://forvo.com/word/abinci/#ha Psayff on Forvo].

[[Category:Terms with audio]][[Category:Forvo]][[Category:Dots]]
"""

SAMPLE_MULTI = """\
{{also|ɗaga}}
== Preposition ==
{{preposition}}
# [[from]], [[among|among,]] [[in]]
<=> kalma mai nuna tsakani
## ''sun yi tafiya '''daga''' Kano zuwa Jigawa <> They traveled '''from''' Kano.''
== Noun 1 ==
{{suna|daga|dagage}}
dagā <abbr title="feminine gender">''f''</abbr> ‎(plural [[dagage]])
# bangle-charm (worn on the upper arm or wrist)
== Noun 2 ==
dāgā <abbr title="feminine gender">''f''</abbr>
# [[struggle]], [[battle]]

== [[:Category:Google Translations|Google translation]] of [[daga]] ==
[[From]].
# {{cx|preposition}} [[from]] <> [[daga]];

[[Category:Hausa lemmas]]
"""

SAMPLE_HAUSA_SECTION = """\
== Hausa ==
===Pronunciation===
* [[:Category:Forvo|Hausa pronunciation]] of [[sannu]]
# kalmar gaisuwa
# kalmar nuna [[haƙuri]] musamman ga maras lafiya

===Kalmomin dake kamar wannan===
# [[salaamu alaikum]]
# [[barka]]

== English ==
===Interjection===
# You say "hello" to greet someone.
#:''Hello! <> Sannu!''

[[Category:Hausa lemmas]]
"""

SAMPLE_REDIRECT = "#REDIRECT [[salamu alaikum]]\n"


def test_parse_marked_noun_and_examples():
    entry = hausadict.parse_wikitext("abinci", SAMPLE_NOUN)
    assert entry is not None
    assert entry["marked"] == ["àbinci"]
    assert entry["pos"] == ["noun"]
    assert entry["gloss"].startswith("food, edible, provision.")
    assert "Hausa lemmas" in entry["categories"]
    assert "Dots" in entry["categories"]
    sense = entry["senses"][0]
    assert sense["pos"] == "noun"
    assert sense["marked"] == "àbinci"
    assert sense["definitions"][0].startswith("food, edible, provision.")
    assert sense["examples"][0].startswith("Abinci 7")


def test_parse_multiple_senses_and_skips_english_and_google():
    entry = hausadict.parse_wikitext("daga", SAMPLE_MULTI)
    assert entry is not None
    assert entry["marked"] == ["dagā", "dāgā"]
    assert entry["pos"] == ["preposition", "noun"]
    senses = entry["senses"]
    assert len(senses) == 3
    assert senses[0]["pos"] == "preposition"
    assert senses[0]["marked"] == ""
    assert senses[0]["definitions"][0].startswith("from, among, in")
    assert senses[1]["marked"] == "dagā"
    assert senses[2]["marked"] == "dāgā"
    # The Google translation section is never included.
    joined = " ".join(senses[0]["definitions"] + senses[2]["definitions"])
    assert "brew" not in joined
    assert "from" in joined.lower()
    assert senses[0]["examples"][0].startswith("sun yi tafiya")


def test_parse_hausa_section_definitions_and_english_skipped():
    entry = hausadict.parse_wikitext("sannu", SAMPLE_HAUSA_SECTION)
    assert entry is not None
    assert entry["marked"] == []
    senses = entry["senses"]
    assert len(senses) == 1
    assert senses[0]["definitions"] == [
        "kalmar gaisuwa",
        "kalmar nuna haƙuri musamman ga maras lafiya",
    ]
    assert "hello" not in " ".join(senses[0]["definitions"]).lower()


def test_parse_redirect_returns_none():
    assert hausadict.parse_wikitext("salaamu alaikum", SAMPLE_REDIRECT) is None


def test_parse_plural_template_gives_definition():
    raw = ("==Noun==\n{{suna|al'ada|al'adu}}\nàl'ā̀dū\n"
           "# {{plural of|al'ada}}\n[[Category:Hausa lemmas]]\n")
    entry = hausadict.parse_wikitext("al'adu", raw)
    assert entry["marked"] == ["àl'ā̀dū"]
    assert entry["gloss"] == "plural of al'ada"


def test_parse_headword_needs_matching_stem_and_diacritics():
    # Marked form must normalise to the page title; a vowel-less page is empty.
    raw = "== Noun ==\n{{suna|x|none}}\nàbinci <abbr>m</abbr>\n# food\n"
    assert hausadict.parse_wikitext("abinci", raw)["marked"] == ["àbinci"]
    assert hausadict.parse_wikitext("other", raw)["marked"] == []
    raw_plain = "== Noun ==\nabinci <abbr>m</abbr>\n# food\n"
    assert hausadict.parse_wikitext("abinci", raw_plain)["marked"] == []


def test_extract_toned_forms_from_examples():
    text = ("àbù (pl. àbūbuwā̀) <html><audio src=\"x\"></audio></html> "
            "Kuma bãbu wani abu; Mũ sun ga amãna; Mariya")
    assert hausadict.extract_toned_forms(text) == ["àbù", "àbūbuwā̀"]


def test_parse_records_prose_forms_and_skips_pronunciation_as_gloss():
    raw = ("===Pronunciation===\nàbù (pl.[[abubuwa|àbūbuwā̀]])\n"
           "src=\"https://audio.example/file.mp3\" type=\"audio/mpeg\">\n"
           "== Noun ==\n{{suna|abu|ababe|abubuwa}}\n"
           "àbù <abbr title=\"masculine gender\">''m''</abbr>\n"
           "# [[something]], [[thing]]\n[[Category:Hausa lemmas]]\n")
    entry = hausadict.parse_wikitext("abu", raw)
    assert entry["marked"] == ["àbù"]
    assert "àbūbuwā̀" in entry["forms"]
    assert entry["gloss"] == "something, thing"
    assert all("src=" not in d for sense in entry["senses"]
               for d in sense["definitions"])


# ---------------------------------------------------------------- tone conversion
@pytest.mark.parametrize("marked, toned", [
    ("àbinci", "àbíncí"),
    ("àmfā̀nī", "àmfàaníi"),
    ("kamfàs", "kámfàs"),
    ("lī̀mâm", "lìimâm"),
    ("dāgā", "dáagáa"),
    ("dagā", "dágáa"),
    ("àl'ādā̀", "àl'áadàa"),
])
def test_toned_boko_adds_explicit_tones(marked, toned):
    result = hausadict.toned_boko(marked)
    assert result == toned
    harshe = translit.to_harshe(result)
    # Every Harshe vowel carries a tone mark (short or long vowel letter).
    i = 0
    while i < len(harshe):
        cp = ord(harshe[i])
        if 0xEA40 <= cp <= 0xEA49:
            assert i + 1 < len(harshe) and ord(harshe[i + 1]) in (0x300, 0x301, 0x302)
            i += 2
        else:
            i += 1


@pytest.mark.parametrize("marked, toned", [
    ("àkwai", "àkwái"),
    ("háusa", "háusá"),
    ("sai", "sái"),
    ("yàushè", "yàushè"),
])
def test_toned_boko_diphthongs_carry_one_tone(marked, toned):
    # ai/au are diphthongs: the tone mark belongs to the first vowel only.
    result = hausadict.toned_boko(marked)
    assert result == toned


def test_toned_boko_preserves_trill_and_rejects_junk():
    assert hausadict.toned_boko("r̃áwáa") == "r̃áwáa"
    assert hausadict.toned_boko("") is None
    assert hausadict.toned_boko("123") is None
    assert hausadict.toned_boko("àb$") is None


# ---------------------------------------------------------------- lexicon merge
def test_hausadict_candidates_merge_into_lexicon(tmp_path):
    data = tmp_path / "hausadictionary-ha.jsonl"
    rows = [
        {"word": "abinci", "url": "https://hausadictionary.com/abinci",
         "gloss": "food", "marked": ["àbinci"],
         "senses": [{"pos": "noun", "marked": "àbinci",
                     "definitions": ["food, edible"]}],
         "categories": ["Hausa lemmas"]},
        {"word": "ruwa", "url": "https://hausadictionary.com/ruwa",
         "gloss": "water", "marked": [],
         "senses": [{"pos": "noun", "marked": "",
                     "definitions": ["water"]}],
         "categories": ["Hausa lemmas"]},
        {"word": "daga", "url": "https://hausadictionary.com/daga",
         "gloss": "from", "marked": ["dagā", "dāgā"],
         "senses": [
             {"pos": "noun", "marked": "dagā", "definitions": ["bangle-charm"]},
             {"pos": "noun", "marked": "dāgā", "definitions": ["struggle, battle"]},
         ], "categories": ["Hausa lemmas"]},
    ]
    data.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                    encoding="utf-8")
    cands = lexicon.hausadict_candidates(data)
    by_stem = {}
    for cand in cands:
        by_stem.setdefault(cand["stem"], []).append(cand)
    # Unmarked headword is not a pronunciation candidate.
    assert "ruwa" not in by_stem
    abinci = by_stem["abinci"][0]
    assert abinci["source"] == "hausadict"
    assert abinci["gloss"] == "food, edible"
    # Harshe writes the word-initial glottal stop before a vowel.
    assert abinci["harshe"] == translit.to_harshe("'àbíncí")
    # Both homographs survive for the same stem.
    assert {c["harshe"] for c in by_stem["daga"]} == {
        translit.to_harshe("dágáa"), translit.to_harshe("dáagáa")}

    # build() merges new marked words and skips unmarked ones.
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    overrides = tmp_path / "overrides.json"
    overrides.write_text('{"entries": []}', encoding="utf-8")
    lex = lexicon.build(empty, overrides, data)
    assert "abinci" in lex["stems"]
    assert "daga" in lex["stems"]
    assert "ruwa" not in lex["stems"]
    assert lex["stems"]["abinci"][0]["source"] == "hausadict"
    assert lex["meta"]["hausadict_stems"] == 2

    # Unmarked dictionary words still provide a fallback meaning without
    # claiming a pronunciation: pronunciation confidence stays at 0.35.
    wrapped = lexicon.Lexicon(lex)
    assert wrapped.meaning("ruwa") == "water"
    result = boko2harshe.transliterate_token("ruwa", wrapped)
    assert result.tag == "fallback" and result.confidence == 0.35
    assert result.gloss == "water"


def test_reparse_reads_cached_wikitext_offline(tmp_path):
    cache = tmp_path / ".hausadict-cache"
    cache.mkdir()
    name = urllib.parse.quote("abinci", safe="") + ".wiki"
    (cache / name).write_text(SAMPLE_NOUN, encoding="utf-8")
    out = tmp_path / "out.jsonl"
    assert hausadict.reparse(out, cache) == 1
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["word"] == "abinci"
    assert rows[0]["marked"] == ["àbinci"]


def test_prose_form_candidates_skip_existing_stems(tmp_path):
    data = tmp_path / "hausadictionary-ha.jsonl"
    rows = [{"word": "abu", "url": "https://hausadictionary.com/abu",
             "gloss": "thing", "marked": [], "forms": ["àbūbuwā̀"],
             "senses": [{"pos": "noun", "marked": "",
                         "definitions": ["thing"]}],
             "categories": ["Hausa lemmas"]}]
    data.write_text(json.dumps(rows[0], ensure_ascii=False) + "\n", encoding="utf-8")
    cands = lexicon.hausadict_candidates(data)
    assert len(cands) == 1
    assert cands[0]["stem"] == "abubuwa" and cands[0]["form"] is True
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    overrides = tmp_path / "overrides.json"
    overrides.write_text('{"entries": []}', encoding="utf-8")
    lex = lexicon.build(empty, overrides, data)
    assert "abubuwa" in lex["stems"]
    # If the stem already has a higher-priority Kaikki entry, the prose form
    # does not create an ambiguity.
    kaikki = tmp_path / "kaikki.jsonl"
    kaikki.write_text(json.dumps({
        "word": "abubuwa",
        "senses": [{"glosses": ["things"]}],
        "sounds": [{"ipa": "/ʔà.bú.bú.wáː/"}],
    }) + "\n", encoding="utf-8")
    lex2 = lexicon.build(kaikki, overrides, data)
    assert [c["source"] for c in lex2["stems"]["abubuwa"]] == ["ipa"]


HAUSADICT_DATA = ROOT / "data" / "hausadictionary-ha.jsonl"


@pytest.mark.skipif(not HAUSADICT_DATA.exists(), reason="run hausadict --fetch")
def test_committed_hausadict_shape():
    entries = hausadict.load(HAUSADICT_DATA)
    assert len(entries) >= 500
    marked = [entry for entry in entries.values() if entry["marked"]]
    assert len(marked) >= 100
    assert sum(len(entry.get("forms", [])) for entry in entries.values()) >= 100
    for entry in list(entries.values())[:250]:
        assert entry["url"].startswith("https://hausadictionary.com/")
        assert isinstance(entry["senses"], list)
        assert isinstance(entry["categories"], list)
    for entry in marked[:250]:
        for form in entry["marked"]:
            assert hausadict.toned_boko(form) is not None, (entry["word"], form)
    for entry in list(entries.values())[:250]:
        for form in entry.get("forms", []):
            assert hausadict.toned_boko(form) is not None, (entry["word"], form)
