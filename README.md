# Harshe

## Harshe Lab

Run `make lab` after installing the speech dependencies below. Open
[the studio](http://127.0.0.1:8766/lab) in Chrome and grant microphone access
when recording. The [playground](http://127.0.0.1:8766/) shares its archive.
`make play` also serves both pages on port 8765.

### A first recording session

1. Choose a speaker alias and dialect. Wear headphones and keep the microphone
   in one position. Record in a quiet room. Use a new alias for each person.
2. Work through **Starter**. Say each word naturally three times, stopping
   after each take. Pause briefly at both ends. Review the waveform and sound.
   The gold line estimates pitch. A blank pitch trace can be normal for
   unvoiced sounds. F1/F2 are rough medians over voiced frames; interpret
   them on isolated vowels only. Quiet and clipping warnings are heuristics.
3. Compare **Play model** to your own pronunciation. Rate the model, flag
   errors and add notes. Use **Needs correction** to revisit flags. A poor
   model score can coexist with an excellent approved human take.
4. Check the spelling, including tone, length, both r sounds and glottal stops.
   In marked Boko type e.g. `bàabá` (father), `báabà` (paternal aunt), `báabáa`
   (indigo). The two letters in a long vowel share a single tone on the first.
   The IPA display is the original dictionary source. Changing the spelling
   updates the Harshe label and clears previous approval.
5. Select the cleanest matching take and approve it. Return to the playground,
   select that speaker, and try the same spelling. Reload the playground after
   new approvals. A whole phrase takes priority over joined words. Joined words
   have pauses and lack natural connected speech. **Send to lab** lets you
   record a complete phrase. Training a neural model is a separate future step.
6. Try the listening test with your recordings. Reserve some new sentences for
   testing before collecting a large training set. The score is exact spelling
   agreement on the attempted prompts, not a general accuracy estimate.

**Prompt sources:** 7 starter readings, 62 sound drills, 160 practice
combinations, 13 sentence drafts, 200 curated corpus sentences retranscribed
from Standard Kano Hausa text via `tools/boko2harshe.py`, 2,271 dictionary
prompts from 2,193 records (2,224 IPA variants plus 47 records without
phonemic IPA), and 769 HausaDictionary.com prompts for words the Kaikki dump
lacks (38 fully toned marked headwords and 731 editable drafts carrying the
dictionary meaning until tone is supplied). The dictionary now preserves
tone-marked long vowels. `fʲ`, `bʷ`, `t͡ʃʷ` are approximated by `fy`, `bw`,
`cw`. Check dialect and meaning before approval. Skip unnatural syllables.
Sentences and entries without IPA need manual tone and length annotation.
Record isolated consonants as reference material; filter these out of
sentence training by `source.kind`.

The **Coverage** tab in the top navigation shows, per dialect and speaker,
how many minutes have been recorded and how often each Harshe segment and
tone appears in approved takes against its frequency in the catalogue.
Prioritise the red rows in your next session.

**Storage:** `.harshe-lab/lab.sqlite3` contains private, unencrypted audio,
notes, transcriptions and listening results. Back up the whole folder with
the server stopped. Audio is mono PCM16 at the browser audio context rate
(about 346 MB/hour at 48 kHz). Allow extra disk space for export. To remove
a take, revoke its approval if needed, then select **Delete take**. Existing
exports and backups remain separate. Never share recordings without consent.

**Export approved** creates WAV files and `train.jsonl` / `test.jsonl`.
Each row links audio, speaker, dialect, measured features, reviewed Harshe,
marked Boko and source prompt. Identical Harshe strings stay together if
one is reserved for testing. Unapproved takes, model output and private
review notes are excluded. The export is a dataset, not a full backup.

### Verification

```sh
.venv/bin/python -m pytest tests -q
.voice/bin/python -m pytest tests/test_lab.py tests/test_voice.py -q
# Browser tests require Playwright in .voice and Google Chrome.
.voice/bin/python tests/lab_browser.py  # temporary archive, simulated microphone
HARSHE_URL=http://127.0.0.1:8766 .voice/bin/python tests/play_browser.py
```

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

# retranscribe untoned Boko text at scale (for TTS training corpora)
.venv/bin/python tools/boko2harshe.py "Sannu da zuwa Birnin Sokoto."
.venv/bin/python tools/boko2harshe.py --file metadata.csv --out metadata.harshe.tsv
.venv/bin/python tools/boko2harshe.py --stats metadata.csv

# rebuild the Kaikki+overrides lexicon used by boko2harshe
.venv/bin/python tools/lexicon.py --build
.venv/bin/python tools/lexicon.py --lookup ruwa ina sannu

# enrich the lexicon from HausaDictionary.com (polite crawl, resumable)
.venv/bin/python tools/hausadict.py --fetch
.venv/bin/python tools/hausadict.py --stats
.venv/bin/python tools/hausadict.py --lookup amfani ruwa sannu

# curate a sentence corpus for the Lab from any Hausa text source
.venv/bin/python tools/make_sentences.py --from metadata.csv --limit 200
```

## Boko to Harshe at corpus scale

Standard Boko spellings like `sannu`, `daga` and `ruwa` are ambiguous: tone
and vowel length are not written, so one spelling can correspond to several
words. For TTS training this ambiguity degrades pronunciation. The tools
below retranscribe a Boko corpus into Harshe so each word carries its
pronunciation unambiguously.

- `tools/lexicon.py` builds a canonical Boko → Harshe lexicon from the
  Kaikki dump, a hand-curated overrides file (`data/overrides-ha.json`)
  for high-frequency function words Kaikki does not cover, and marked
  headwords from [HausaDictionary.com](https://hausadictionary.com/). The
  build output (`data/lexicon-ha.json`) holds every candidate per base
  form, so homographs like `sànnú` "hello" vs `sánnù` "carefulness" are
  retrievable.
- `tools/hausadict.py` fetches the Hausa lemma pages from
  HausaDictionary.com into `data/hausadictionary-ha.jsonl` — English and
  Hausa definitions, examples, categories and, where the page provides one,
  a tone/length-marked Boko headword such as `àbinci`, `àmfā̀nī`,
  `lī̀mâm`, `dāgā` or `kamfàs`. The site's notation (grave = low,
  circumflex = falling, macron = long, unmarked = high) is converted into
  fully toned Boko, and `lexicon.py` merges new pronunciations that Kaikki
  and the overrides do not already have (provenance `dict-hausadict`).
  Unmarked headwords stay in the JSONL for definitions and future review.
  The fetch honours `robots.txt` (one request per second), sends the
  site's `botcheck=1` consent cookie, uses `?action=raw`, caches raw
  wikitext in `.hausadict-cache/` (ignored) and resumes where it stopped.
  The checked-in snapshot has 1,485 lemmas (475 with marked headwords and
  369 further marked forms found in pronunciation notes, plurals and
  examples); rerun `--fetch` to continue towards the full ~6,400-page
  `Category:Hausa_lemmas` list, or `--reparse` to rebuild from the cache
  offline after editing the parser. `tools/lexicon.py` also copies each
  entry's gloss into the lexicon's fallback `glosses` map, so unknown or
  unmarked words still show a meaning in the Boko panel.
- `tools/boko2harshe.py` consumes the lexicon and transliterates a token, a
  sentence or a whole corpus. A confidence score accompanies each token:
  `1.0` for an exact dictionary hit, `0.95` when the writer already supplied
  tone or length, `0.75` for an ambiguous homograph, `0.35` for a
  conservative fallback that preserves segments but not tone. Fallback
  tokens still show the HausaDictionary meaning when the word has no
  tone-marked entry, without raising the pronunciation confidence.

On the 1,568-sentence Suda training corpus the current lexicon tags
roughly half of all word tokens with a confident Harshe spelling. The
remainder fall back to a conservative segmentation that is no worse than
plain Boko and leaves tone/length to be added by hand or a bigger lexicon.

In the browser, `tools/playground.py` exposes the same lookup as a
**Write in Boko** panel (see *Speech playground* below). The Lab's
**+ My prompt** button and its listening-test answer box also accept plain
Boko and resolve it through the lexicon before saving or scoring.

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

The playground also has a **Write in Boko** panel above the Harshe editor.
Type or paste plain Boko and press **Transcribe to Harshe** (or ⌘/Ctrl +
Enter): the server looks each word up in the Kaikki+overrides lexicon
(`/boko2harshe`, backed by `tools/boko2harshe.py`) and shows the Harshe
result with average confidence. The word-by-word table lists each token's
confidence, source (`dict-ipa`, `dict-override`, `user-marked` or
`fallback`) and meaning. Homographs such as `sannu` list their alternatives
as buttons; click one to swap the chosen sense. Fallback words are
highlighted and get segments only, without invented tone. **Use in editor ↓**
copies the result into the Harshe editor so it can be played, saved or sent
to the Lab.

![Speech playground](docs/images/playground.png)

The MMS model is **CC BY-NC 4.0** (noncommercial) and reads Boko, not Harshe.
Tone alignment, consonants and intelligibility still need native-speaker
evaluation.

## Verification

`.venv/bin/python -m pytest tests -q` → **75 passed, 3 skipped** (the voice
tests need the `.voice` environment; the JS test needs node; the FLEURS
coverage floor needs the optional Suda corpus). The suite checks:

- encoding injectivity (letters ↔ code points),
- IPA coverage over every phonemic transcription in the Wiktionary data,
- Boko → Harshe → Boko stability over the lexicon,
- no two distinct words collapse to one spelling,
- 17 minimal-pair contrasts,
- the font contains every letter, every glyph is non-empty, GPOS is present,
- the JavaScript transliterator agrees with the Python one,
- HausaDictionary.com wikitext parsing, tone-mark notation and lexicon merge.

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
data/overrides-ha.json          curated overrides for high-frequency words
data/hausadictionary-ha.jsonl   Hausa lemma entries from HausaDictionary.com
data/lexicon-ha.json            built lexicon used by boko2harshe
data/sentences-ha.jsonl          curated corpus for Harshe Lab prompts
data/golden-101.json            the verified 101-word list
tools/design.py                 letter shapes as geometry (design source)
tools/geometry.py               stroke/shape primitives
tools/build_font.py             geometry → TrueType font
tools/translit.py               Boko ↔ Harshe
tools/ipa2harshe.py             IPA → Harshe + coverage check
tools/hausadict.py              HausaDictionary.com fetch/parse + tone marks
tools/lexicon.py                 Kaikki+overrides+HausaDictionary lexicon builder
tools/boko2harshe.py             untoned-Boko → Harshe at corpus scale
tools/make_sentences.py          curate a sentence corpus for the Lab
tools/coverage.py                phoneme/tone/dialect coverage for the dashboard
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
- **HausaDictionary.com** ([hausadictionary.com](https://hausadictionary.com/)):
  definitions, examples and tone-marked headwords fetched by
  `tools/hausadict.py` into `data/hausadictionary-ha.jsonl`. Each row keeps
  its `url` back to the source page. Content remains the property of the
  site's authors; check the site's terms before redistributing the dataset.
- **Speech model** (not bundled): Meta MMS Hausa, **CC BY-NC 4.0**.

Phonology follows Schuh & Yalwa 1993, Newman 2000, Newman & Newman 2001 and
Caron 2015; orthography notes draw on r12a, ACALAN 2010, Bargery 1934, Newman
2022 and prior Hausa script proposals. Details and citations live in
[`docs/research/`](docs/research/).

## Contributing

Issues and pull requests are welcome. Run `make all` before sending a PR; the
figure and test steps are deterministic.
