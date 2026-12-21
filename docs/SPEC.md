# Harshe — a fully phonemic writing system for Hausa

**Status:** v0.1 working draft · 2026-12-21
**Contents of this repo:** specification (this file), font (`dist/Harshe-Regular.ttf`),
design sources (`tools/`), tests (`tests/`), figures (`docs/images/`), research
(`docs/research/`).

---

## 1. Goals and design principles

Hausa is written today in two scripts: **Boko** (Latin) and **Ajami** (Arabic-derived).
Both are functional, but both leave phonemic information out of the written form.
The best-known examples: standard Boko does not write **tone**, **vowel length**,
or the **second rhotic**, so `/dàɡà/` "from" and `/dáːɡáː/` "battle" are both
written *daga*.

Harshe is a new script designed around a single promise:

> **Every contrastive sound is always written, and only contrastive information
> is written. A word's pronunciation is recoverable from its spelling alone,
> and two different words never share a spelling.**

Design principles:

1. **Phonemic, not phonetic.** One letter per phoneme; predictable allophones
   (aspiration, palatalisation of velars before front vowels, nasal assimilation
   before a coda nasal, …) are not written.
2. **Full segmental explicitness.** Consonants, vowels and vowel length are
   letters. Tone is a mark on every vowel, and it is mandatory.
3. **Compositional letters.** The alphabet is built from a small set of base
   shapes plus *contrast marks* for secondary articulations and laryngeal
   settings (the "strict consonants" of the design). Marks live in a dedicated
   column so that a marked letter is the same letter plus one visible element.
4. **Distinct silhouettes first, features second.** Marks are systematic, but no
   letter relies on a hair-thin difference: letters differ in their overall
   shape, not just in a dot.
5. **No orientation tricks.** No letter is the mirror image or 180° rotation of
   another; the script does not use orientation as an encoding channel.
6. **Unicase.** There are no capital letters; word boundaries are spaces.
7. **Dialect-neutral core, extensible edges.** The core alphabet is Standard
   (Kano) Hausa; dialectal sounds are written compositionally (see §6).

---

## 2. Hausa phonology the script encodes

Condensed from the project's research file `docs/research/HAUSA-PHONOLOGY-REFERENCE.md`
(which cites Schuh & Yalwa 1993, Newman 2000, Newman & Newman 2001, Caron 2015 and others).

- **Consonants.** ~25 base consonants plus labialised/palatalised velars, e.g.
  /b ɓ d ɗ t k ƙ ɡ f s z h m n l r ɽ w j ʔ t͡ʃ dʒ ʃ (t)sʼ kʷ ɡʷ kʷʼ kʲ ɡʲ kʲʼ/.
  Contrasts include plain vs implosive stops (`b/ɓ`, `d/ɗ`), plain vs ejective
  (`k/ƙ`, `s/ts`), the glottalized palatal `'y /ʔʲ/`, labialized and palatalized
  velars (`kw/gw/ƙw`, `ky/gy/ƙy`), and two rhotics (`r /ɽ/` vs `r̃ /r/`).
- **Vowels.** Five qualities `/a e i o u/`, each short or long (10 vowels).
  There is no ATR harmony and nasalisation is not contrastive. Two diphthongs
  `/ai/` and `/au/`.
- **Tone.** Three tones: High, Low and Falling (a contour on heavy syllables
  only). No mid or rising tone.
- **Syllables.** CV, CVV, CVC; geminates are contrastive; no clusters within a
  syllable.

---

## 3. The alphabet

### 3.1 Consonants (32)

| Letter | IPA | Boko | Code point | How the shape is built |
|---|---|---|---|---|
| ʔ | /ʔ/ | ' | U+EA00 | hook: stem + quarter arc |
| b | /b/ | b | U+EA01 | notched gate |
| ɓ | /ɓ/ | ɓ | U+EA02 | b + **glottal hook** |
| c | /t͡ʃ/ | c | U+EA03 | square C |
| d | /d/ | d | U+EA04 | diamond + right ascender |
| ɗ | /ɗ/ | ɗ | U+EA05 | d + **glottal hook** |
| f | /ɸ/ | f | U+EA06 | tall stem + double bar |
| g | /ɡ/ | g | U+EA07 | diamond + descender hook |
| gw | /ɡʷ/ | gw | U+EA08 | g + **labial ring** |
| gy | /ɡʲ/ | gy | U+EA09 | g + **palatal stroke** |
| h | /h/ | h | U+EA0A | stem + arch |
| j | /d͡ʒ/ | j | U+EA0B | z + **palatal stroke** |
| k | /k/ | k | U+EA0C | stem + right triangle |
| kw | /kʷ/ | kw | U+EA0D | k + **labial ring** |
| ky | /kʲ/ | ky | U+EA0E | k + **palatal stroke** |
| ƙ | /kʼ/ | ƙ | U+EA0F | k + **ejective wedge** |
| ƙw | /kʷʼ/ | ƙw | U+EA10 | k + wedge + ring |
| ƙy | /kʲʼ/ | ƙy | U+EA11 | k + wedge + stroke |
| l | /l/ | l | U+EA12 | tall stem + top-left bar |
| m | /m/ | m | U+EA13 | double arch |
| n | /n/ | n | U+EA14 | arch |
| p | /p/ | p | U+EA15 | stem + bowl (descender) |
| r | /ɽ/ | r | U+EA16 | stem + shoulder |
| ɽ | /r/ | r̃ | U+EA17 | r + **rhotic wave** |
| s | /s/ | s | U+EA18 | two half-arcs + spine |
| sh | /ʃ/ | sh | U+EA19 | s + **palatal stroke** |
| t | /t/ | t | U+EA1A | stem + crossbar |
| ts | /(t)sʼ/ | ts | U+EA1B | s + **ejective wedge** |
| w | /w/ | w | U+EA1C | double chevron |
| y | /j/ | y | U+EA1D | chevron + descender |
| ʔy | /ʔʲ/ | 'y (ƴ) | U+EA1E | y + **glottal hook** |
| z | /z/ | z | U+EA1F | zigzag |

Note on the rhotics: Boko `r` is phonetically the retroflex flap [ɽ] and `r̃` the
trill [r]. The script has a letter for each; ⟨r⟩ is the plain shape and ⟨ɽ⟩
(code point U+EA17, displayed R̃) is the flap/trill partner with the wave mark.

### 3.2 Vowels (10)

Five qualities × two lengths. The long vowel is the short letter plus a
**length mark** (two short parallel bars at the right):

| Short | IPA | Code point | Long | IPA | Code point |
|---|---|---|---|---|---|
| a | /a/ | U+EA40 | aa | /aː/ | U+EA45 |
| e | /e/ | U+EA41 | ee | /eː/ | U+EA46 |
| i | /i/ | U+EA42 | ii | /iː/ | U+EA47 |
| o | /o/ | U+EA43 | oo | /oː/ | U+EA48 |
| u | /u/ | U+EA44 | uu | /uː/ | U+EA49 |

Vowels are *open* shapes (the only enclosed vowel is ⟨o⟩, a diamond), in contrast
with the consonant letter style.

### 3.3 Tone marks (3, combining)

Written above the vowel letter, one per syllable nucleus:

| Tone | Mark | Shape | Code point |
|---|---|---|---|
| High | H | rising stroke `/` | U+0301 |
| Low | L | level bar `−` | U+0300 |
| Falling | F | falling stroke `\` | U+0302 |

The three marks are three orientations of the same stroke, mnemonic of the pitch
contour. Standard combining accents are used as code points so that tone marks
behave as real combining marks in text engines and degrade gracefully in fonts
that don't know Harshe.

### 3.4 The compositional ("featural") design

Hausa consonants contrast along a small number of dimensions: place, manner,
voicing, and the "strict" settings — ejectivity, glottalization, labialization,
palatalization. Harshe gives the strict settings one mark each, always drawn in
the same right-hand column:

| Mark | Meaning | Letters it builds |
|---|---|---|
| glottal hook | glottalization / implosion | ɓ, ɗ, ʔy |
| ejective wedge | ejectivity | ƙ, ƙw, ƙy, ts |
| labial ring | labialization | kw, gw, ƙw |
| palatal stroke | palatalization | ky, gy, ƙy, sh, j |
| rhotic wave | rhotic variant | ɽ |

So ⟨ƙ⟩ is ⟨k⟩ + wedge, ⟨ƙw⟩ is ⟨k⟩ + wedge + ring, and a reader who knows the
system can decompose an unfamiliar letter. Voicing is expressed by partner
shapes rather than a single reusable mark, because the design prioritizes
distinct silhouettes (principle 4).

---

## 4. Writing rules

### 4.1 Letters and sequences

Every phoneme is one letter. Letters are written left to right, each in its own
cell; there are no ligatures and no context-dependent letter forms.

- **Geminates** are written as two identical consonant letters: `/bàb.bá/` → b a H b a H.
- **Codas** are ordinary consonant letters: `/kál.màː/` → k a H l m aa L.
- **Diphthongs** `/ai/` and `/au/` are two vowel letters: a + i, a + u.
- **Vowel sequences (hiatus)** are also two vowel letters, but each vowel carries
  its own tone mark, whereas a diphthong has a single tone mark on its first
  element. This makes diphthong vs. hiatus explicit.

### 4.2 The glottal stop

⟨ʔ⟩ is written wherever /ʔ/ is phonemic: word-medially (`sa'a`, `jama'a`) and in
`'y`. It is also written word-initially before a vowel, although Boko omits it
there: Harshe writes every segment. (A vowel-initial word therefore begins with ʔ.)

### 4.3 Tone

- Every vowel letter carries exactly one tone mark: H, L or F.
- A long vowel is one letter with one tone mark.
- A diphthong is two letters; the tone mark is on the first, and the second is
  left unmarked (it belongs to the same syllable).
- In hiatus, each vowel has its own tone mark.
- F occurs only on heavy syllables (long vowels, diphthongs, closed syllables),
  as in the phonology.

### 4.4 Vowel length

Length is a property of the vowel letter (short vs long forms, §3.2). A long
vowel with a tone mark carries the mark above the whole letter.

### 4.5 Word structure, case and punctuation

- Words are separated by spaces; clitics (`-n`, `-r`, subject pronouns) are
  written attached or separate exactly as in the standard Boko segmentation.
- **Unicase:** no capitals. Proper nouns are not distinguished.
- Punctuation: `.` `,` `?` `!` `:` `;` `-` `(` `)` `“ ” ‘ ’` `…` are used with
  their usual values. Numerals are European digits (Hausa uses them); a native
  numeral design is future work.

### 4.6 Loanwords

Loanwords are written phonemically as pronounced in Hausa. Sounds outside the
core inventory (e.g. /v/, labialised alveolars) use the extension mechanism (§6).

---

## 5. Why it cannot be read wrongly

What Boko merges, and what Harshe separates:

| Contrast | Boko | Harshe |
|---|---|---|
| High / Low / Falling tone | usually unmarked | always marked, 3 distinct marks |
| Short / long vowel | usually unmarked | 10 vowel letters |
| `b` / `ɓ` | ɓ may be written b | 2 letters |
| `d` / `ɗ` | ɗ may be written d | 2 letters |
| `k` / `ƙ` | ƙ may be written k | 2 letters |
| `s` / `ts` | distinct, but `ts` is an ejective written without a mark | 2 letters |
| `y` / `ʼy` | ʼy may be written y | 2 letters |
| `r` / `r̃` | never distinguished | 2 letters |
| `kw` / `k` + `w` | ambiguous | 1 letter vs 2 |
| diphthong / hiatus | ambiguous | tone placement decides |

The test suite checks these mechanically: every minimal pair in
`tests/test_harshe.py` must map to different Harshe strings, and no two distinct
headwords in the Wiktionary Hausa lexicon may collapse to the same spelling.

---

## 6. Dialects and extensions

The core alphabet is Standard (Kano) Hausa. Dialectal sounds are written
compositionally with the same marks:

- **Sokoto/Katsina labialized alveolars** (tʷ dʷ ɗʷ sʷ zʷ lʷ nʷ): base letter +
  labial ring.
- **Niger Hausa** [ʒ] for /d͡ʒ/: the same letter ⟨j⟩ (allophone).
- **Ejective palatal** [t͡ʃʼ] (some dialects): ⟨c⟩ + ejective wedge.
- **`fy` /fʲ/**: ⟨f⟩ + palatal stroke.
- **Velar implosive** (if a dialect has it): ⟨g⟩ + glottal hook.

---

## 7. Encoding and implementation

- **Code points:** letters are in the Private Use Area (U+EA00–U+EA1F consonants,
  U+EA40–U+EA49 vowels); tone marks use U+0300/0301/0302. This is a working
  encoding for fonts and demos, not a Unicode proposal.
- **Font:** `dist/Harshe-Regular.ttf`, a monospaced TrueType font with GPOS
  mark-to-base positioning for the tone marks.
- **Tools:** `tools/translit.py` (Boko ↔ Harshe), `tools/ipa2harshe.py`
  (IPA → Harshe), `tools/build_font.py` (font builder), `tools/design.py`
  (letter shapes as geometry), `tools/render_text.py` (HarfBuzz + PIL renderer).
- **Keyboard:** see `docs/KEYBOARD.md`.

---

## 8. Verification

` .venv/bin/python -m pytest tests -q` runs:

- encoding injectivity (letters ↔ code points),
- IPA coverage over all 2,224 phonemic transcriptions in the Wiktionary data,
- Boko → Harshe → Boko stability over the lexicon,
- no two distinct words collapse to one spelling,
- 17 minimal-pair contrasts,
- the font contains every letter, every glyph is non-empty, GPOS is present.

---

## 9. Limitations and future work

- The letter shapes are a first draft; the design system (mark column,
  vowel/consonant style split) is the stable part.
- No native numerals yet.
- No Unicode proposal; PUA only.
- The dialect extensions are specified but not yet drawn as font glyphs.
- A keyman/Keylayout keyboard for desktop and mobile would be the next step.

---

## 10. Sources

- Phonology: `docs/research/HAUSA-PHONOLOGY-REFERENCE.md` (Schuh & Yalwa 1993,
  Newman 2000, Newman & Newman 2001, Caron 2015, Abubakar 1982, PHOIBLE).
- Orthography & prior scripts: `docs/research/HAUSA-ORTHOGRAPHY-NOTES.md`
  (r12a Boko notes, ACALAN 2010 harmonized orthography, Bargery 1934,
  Newman 2022, Adamu 2025 on Hausa syllabaries, Unicode L2/18-094, L2/22-073).
- Lexical data: Wiktionary Hausa entries via kaikki.org (CC BY-SA 4.0).
