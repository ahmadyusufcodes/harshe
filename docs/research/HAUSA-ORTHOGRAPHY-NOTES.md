# Hausa orthography and prior script proposals — research notes

Condensed from a December 2026 survey of primary sources. Every claim below was
checked against the URL given. Full details in the project conversation and the
sources listed at the end.

## 1. Boko (Latin) today

- **Letter inventory** (standard): `a b ɓ c d ɗ e f g h i j k ƙ l m n o p r s sh t ts u w y (ʼy / ƴ) z`, with `ʼ` for the glottal stop.
  Niger writes the glottalized palatal as `ƴ`, Nigeria as `ʼy`; the ACALAN 2010
  harmonized orthography kept both as national variants.
- **Digraphs**: `sh ts kw ky ƙw gw gy ƙy fy ʼy` (r12a lists `ts kw ky ƙw sh ʼy`).
  There is **no `ng`/`ngw` digraph in Hausa**: /ŋ/ is only an allophone of /n/.
- **Apostrophe**: `ʼ` (U+02BC is the "correct" character) = glottal stop, omitted
  word-initially; also used as an ASCII fallback: `bʼ dʼ kʼ ʼy` for `ɓ ɗ ƙ ƴ`.
  In practice U+0027 and U+2019 are also used, which breaks search and collation.
- **Not written**: tone, vowel length, the r/r̃ distinction. This has been
  deliberate official policy since Government Notice No. 396 (Nigeria Gazette,
  24 March 1938), which mandated hooked letters and abandoned tone and length.
- **Tone in scholarly use**: grave = low, acute = high, circumflex = falling;
  placed on the first vowel of a long vowel/diphthong (`áa`, `âi`).
- **Vowel length** in scholarly use: doubled vowel (`aa`) or macron (`ā`);
  the two conventions are not interchangeable in Wiktionary's IPA module.
- **History**: Vischer's spelling rules (1912); Bargery (1934); 1938 government
  notice; 1966 UNESCO Bamako meeting (Niger adopted tone + length + `aw`/`ay`,
  Nigeria rejected them); 1970–1982 conferences in Zaria/Kano; 1980 OAU/CELHTO
  Niamey harmonization (Niger dropped the Bamako conventions); 1999 Niger
  decision; ACALAN harmonized orthography (Bamako 2010). A rival CASAS/CBAAC
  meeting in Abuja (Oct 2010) shows harmonization is still contested. Bayero
  University's own assessment: "Hausa orthography is now one hundred (100)
  years old … but it is still in disarray with so many versions of styles".

## 2. Ajami (Arabic-based)

- An **abjad with obligatory vocalization**: Hausa text keeps all vowel
  diacritics, unlike Arabic.
- Two traditions: **Warsh** (Sufi schools, Niger) and **Hafs** (Sunni/Ālā, Nigeria).
- Hausa-specific letters were invented for `ɓ` (ݑ / ٻ), `ts` (ڟ), `ƙ` (ࢼ / ق),
  `kw/ky` (ݣ / ڭ), `gw/gy` (ࣃ / ڠ), `f` (ࢻ / ف), `ʼy` (ؿ / ۑ), `p` (ڥ).
- Never standardized top-down; Kano and Sokoto traditions differ.
- Unicode: L2/18-094 (2018) proposes two more Hausa Arabic letters
  (U+08C3, U+08C4) and documents the tradition's needs.

## 3. Prior proposals for new Hausa scripts

There is a long tradition of Hausa script invention (Adamu 2025):

| Script | Creator | Date |
|---|---|---|
| TAFI | Musa D. Abdullahi (Katsina) | 1960s–1977; font and keyboard exist |
| Rubutun Hausa | Ɗan Azimi Baba (Kano) | 1983 |
| Kusugu | Sardar Musa (Kano) | 2021 |
| Hausa Ainihi / Asali | Korao Hamadou (Niger) | 1993, presented 2025 |
| Haujami | Yusuf Muhammad Zakariyya Alkanawi | ~2024 |
| Ihame | Abdulbaƙi Jari | — |
| Salifou / Gobiri | unknown, via CELHTO Niamey | "ancient origin" claim |

Adamu's verdict: "a literal cacophony of Hausa syllabaries, developed as ethnic
pride projects by disparate individuals". None has achieved Unicode encoding
(L2/22-073 lists rudimentary proposals for Raina Kama and Salifou only).

**What Harshe does differently**: it is a *phonemic alphabet* (not a syllabary),
built around the tonal and length contrasts that both Boko and Ajami lose, with a
documented specification, a working font, and an automated test suite.

## 4. The ambiguity problems the design targets

Ranked by how often sources cite them: tone omission (biggest), vowel-length
omission, the two rhotics, hooked letters being replaced by ASCII, apostrophe
encoding chaos, `ts` written without a glottalization mark, `m`/`n` before
abutting consonants, compound segmentation, `f` covering [ɸ f hw p], and general
non-observance of the standard.

## Sources

- r12a, *Latin (Hausa Boko) Orthography Notes*: https://r12a.github.io/scripts/latn/ha.html
- Wikipedia, *Boko alphabet*: https://en.wikipedia.org/wiki/Boko_alphabet
- Wikipedia, *Hausa Ajami*: https://en.wikipedia.org/wiki/Hausa_Ajami
- Newman & Newman, "The Hausa Lexicographic Tradition", *Lexikos* 11 (2001)
- Newman, *A History of the Hausa Language* (CUP 2022)
- Munkaila, BUK inaugural lecture (ACALAN documentation review): https://www.buk.edu.ng/sites/default/files/oer/Inaugural_lecture/26_inaugural_lecture.pdf
- Adamu, "Language, Culture and Identity: Developments of Hausa Syllabary", *New Citizen* (2025): https://newcitizen.ng/language-culture-and-identity-developments-of-hausa-syllabary/
- L2/18-094: https://www.unicode.org/L2/L2018/18094-arabic-hausa.pdf
- L2/22-073: https://www.unicode.org/L2/L2022/22073-african-script-status.pdf
- TAFI: http://www.tafiwriting.com/
