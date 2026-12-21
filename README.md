# Harshe

**A fully phonemic writing system for Hausa** — a new alphabet, a working TrueType
font, transliteration tools, a browser demo and a speech playground.

Hausa is written today in two scripts, **Boko** (Latin) and **Ajami**
(Arabic-derived). Both work, but both leave phonemic information out of the
written form: standard Boko does not write **tone**, **vowel length**, or the
**second rhotic**, so `/dàɡà/` "from" and `/dáːɡáː/` "battle" are both written
*daga*. Harshe is built around one promise:

> Every contrastive sound is always written, and only contrastive information
> is written. A word's pronunciation is recoverable from its spelling alone,
> and two different words never share a spelling.

![The Harshe alphabet](docs/images/alphabet.png)

## What Harshe encodes

- **32 consonant letters**, **10 vowel letters** (5 qualities × short/long) and
  **3 combining tone marks** (High, Low, Falling).
- **Fully phonemic**: consonants, vowels, vowel length and tone on every
  syllable nucleus.
- **Compositional letters**: secondary articulations are marks in a dedicated
  right-hand column, so `ƙ` is `k` + ejective wedge, `ƙw` is `k` + wedge +
  labial ring, and an unfamiliar letter can be decomposed.
- **Unicase**: no capitals.
- **No orientation tricks**: no letter is a mirror image or 180° rotation of
  another (checked by a tool).

Minimal pairs differ by exactly one visible element:

![Minimal pairs](docs/images/minimal-pairs.png)

Real words, IPA → Harshe:

![Words](docs/images/words-1.png)

The full design rationale, letter tables and code points are in
[`docs/SPEC.md`](docs/SPEC.md).

## Quick start

Requires Python 3.10+ and a C toolchain-free install of the packages below.

```bash
python3 -m venv .venv
.venv/bin/pip install fonttools shapely pillow numpy uharfbuzz pytest

# build the font
.venv/bin/python tools/build_font.py          # -> dist/Harshe-Regular.ttf

# run the tests
.venv/bin/python -m pytest tests -q

# transliterate: Boko -> Harshe, and back
.venv/bin/python tools/translit.py "Gaskiyā tā fī kwabō."
.venv/bin/python tools/translit.py --back "<Harshe text>"

# IPA -> Harshe, or check coverage against the lexicon
.venv/bin/python tools/ipa2harshe.py "/ɡás.kí.jáː/"
.venv/bin/python tools/ipa2harshe.py --check data/kaikki-hausa.jsonl
```

`make all` rebuilds the font, runs the tests, regenerates the figures and the
keyboard layout.

Open [`docs/demo.html`](docs/demo.html) in a browser for an interactive demo
(type Hausa in Boko, read it in Harshe):

![Demo](docs/images/demo.png)

## How it is built

The project is a small pipeline, from pure geometry to a shippable font:

```
tools/design.py      letter shapes as shapely geometry (the design source)
      │
tools/geometry.py    stroke / ring / arc / polygon primitives -> outlines
      │
tools/build_font.py  FontBuilder -> TrueType font + GPOS mark positioning
      │
dist/Harshe-Regular.ttf
      │
tools/render_text.py HarfBuzz shaping + PIL drawing (previews, figures)
```

- **Design source** (`tools/design.py`): each letter is a composition of
  shapely polygons in font units (1000/em, y up), on a 600-unit cell with a
  monoline 80-unit stroke. Base letters live on the left; the right margin
  (`x 470–560`) is the **mark column** for secondary articulations.
- **Geometry primitives** (`tools/geometry.py`): buffered strokes, rings,
  arcs and closed polygons, unioned into a single outline per glyph.
- **Font builder** (`tools/build_font.py`): converts the shapely outlines to
  TrueType contours (outer contours clockwise, y-up), assigns Private Use
  Area code points, builds the metrics, and adds a `mark` feature with
  GPOS mark-to-base anchors so tone marks sit above the vowels. Output:
  `dist/Harshe-Regular.ttf`.
- **Renderer** (`tools/render_text.py`): shapes text with uharfbuzz (so the
  GPOS anchors actually apply, exactly as in a text engine) and rasterises
  the result with PIL.
- **Transliterators**: `tools/translit.py` maps tone-marked Boko ↔ Harshe;
  `tools/ipa2harshe.py` maps phonemic IPA (longest segment first) and reports
  coverage over the Wiktionary lexicon.
- **Figures** (`tools/make_figures.py`, `tools/render_preview.py`): regenerate
  everything in `docs/images/` from the verified 101-word list.
- **Demo** (`docs/harshe.js`): a JavaScript transliterator mirroring the Python
  one, tested against it (`tests/test_demo_js.py`, skipped without node).

### Encoding

Harshe is encoded in the **Private Use Area** for now: consonants
`U+EA00–U+EA1F`, vowels `U+EA40–U+EA49`, and standard combining accents for
tone (`U+0300` low, `U+0301` high, `U+0302` falling). It is a working encoding
for fonts and demos, not a Unicode proposal.

### Speech playground

`tools/playground.py` serves a local page where you can click a Harshe
keyboard or paste marked Boko, hear it, and save a WAV. It uses Meta's
[MMS Hausa](https://huggingface.co/facebook/mms-tts-hau) VITS model locally on
CPU; `tools/voice.py` adjusts duration predictions and pitch over estimated
vowel intervals. The model weights are **not** in this repository. Install
the voice extras and fetch them separately:

```bash
python3.12 -m venv .voice
.voice/bin/pip install -r requirements-voice.txt
curl -fL https://huggingface.co/facebook/mms-tts-hau/resolve/f0eb02aa37f7259f35349da63cafe0556cf93e3d/model.safetensors -o dist/model.safetensors
.voice/bin/python tools/playground.py      # then open http://127.0.0.1:8765
```

![Speech playground](docs/images/playground.png)

The MMS model is **CC BY-NC 4.0** (noncommercial) and reads Boko, not Harshe.
Tone alignment, consonants and intelligibility still need native-speaker
evaluation.

## Verification

`.venv/bin/python -m pytest tests -q` → **30 passed, 1 skipped** (the voice
test needs the `.voice` environment; the JS test needs node). The suite checks:

- encoding injectivity (letters ↔ code points),
- IPA coverage over every phonemic transcription in the Wiktionary data,
- Boko → Harshe → Boko stability over the lexicon,
- no two distinct words collapse to one spelling,
- 17 minimal-pair contrasts,
- the font contains every letter, every glyph is non-empty, GPOS is present,
- the JavaScript transliterator agrees with the Python one.

`tools/check_confusability.py` additionally measures pairwise Hausdorff
distance between letter outlines (also mirrored and rotated) to prove no two
letters are visually confusable.

## Repository layout

```
docs/SPEC.md                    the specification (start here)
docs/KEYBOARD.md                keyboard layout
docs/demo.html, harshe.js        interactive transliteration demo
docs/play.html, play.js          speech playground front end
docs/images/                    figures used in this README
docs/research/                  phonology + orthography research, with sources
data/kaikki-hausa.jsonl          Hausa lexicon (headwords, IPA, glosses)
data/golden-101.json            the verified 101-word list
tools/design.py                 letter shapes as geometry (design source)
tools/geometry.py               stroke/shape primitives
tools/build_font.py             geometry → TrueType font
tools/translit.py               Boko ↔ Harshe
tools/ipa2harshe.py             IPA → Harshe + coverage check
tools/render_text.py            HarfBuzz + PIL renderer
tools/make_figures.py           regenerate the figures
tools/make_keyboard.py          emit the keyboard layout JSON
tools/check_confusability.py    prove letters are visually distinct
tools/voice.py                  Harshe → Hausa speech (MMS + Praat)
tools/playground.py             local speech playground server
tests/                          pytest suite
dist/Harshe-Regular.ttf         the font
```

## Status and roadmap

**v0.1** — the alphabet, font, transliteration tools, demo and tests work.

- [x] Alphabet and specification
- [x] TrueType font with tone-mark positioning
- [x] Boko ↔ Harshe and IPA → Harshe
- [x] Browser demo and speech playground
- [ ] Native numerals
- [ ] Dialect-extension glyphs (specified, not yet drawn)
- [ ] Installable keyboard (desktop / mobile)
- [ ] Unicode proposal (currently PUA only)
- [ ] Native-speaker evaluation of the speech output

## Data, sources and licenses

- **Code and font**: MIT (see [`LICENSE`](LICENSE)).
- **Lexical data**: English Wiktionary contributors via
  [Kaikki](https://kaikki.org/dictionary/Hausa/), **CC BY-SA 4.0**.
  `data/kaikki-hausa.jsonl` and derived figures are redistributed under the
  same license.
- **Speech model** (not bundled): Meta MMS Hausa, **CC BY-NC 4.0**.

Phonology follows Schuh & Yalwa 1993, Newman 2000, Newman & Newman 2001 and
Caron 2015; orthography notes draw on r12a, ACALAN 2010, Bargery 1934, Newman
2022 and prior Hausa script proposals. Details and citations live in
[`docs/research/`](docs/research/).

## Contributing

Issues and pull requests are welcome. Run `make all` before sending a PR; the
figure and test steps are deterministic.
